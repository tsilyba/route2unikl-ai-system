# backend/routes/assessment.py
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from services.rag_orchestrator import generate_rag_assessment
from services.recommendation_service import (
    MAX_RECOMMENDATIONS,
    ProgramCatalogueEmpty,
    RecommendationDataUnavailable,
    ResultsIncomplete,
    ResultsRequired,
    calculate_program_recommendations,
)
from core.firebase import initialize_firebase
from core.auth import AuthenticatedUser, ensure_same_user
# M3B-3: get_current_user plus, in emulator mode, refusal of accounts being deleted or deleted (JL1).
from core.student_access import require_student_data_access
from services import academic_profile_service as academic_profiles

logger = logging.getLogger("assessment_route")
router = APIRouter()

# M4-3: the programme catalogue (Firestore, through the shared programme repository) could not be read or holds
# no active programme. Answered with 503 and this code; never with fabricated or fallback recommendations.
RECOMMENDATIONS_UNAVAILABLE = "RECOMMENDATIONS_UNAVAILABLE"
# M4-3B: the student's own users / results / ai_assessments documents could not be read. Answered with 503 and this
# code; a read failure is never treated as missing results.
STUDENT_RECORDS_UNAVAILABLE = "STUDENT_RECORDS_UNAVAILABLE"
# Student Batch 1 UAT: questions are generated only for a complete academic profile with a feasible intake decision
# (services/academic_profile_service.assessment_gate). Checked before any provider is called; 409 with this code.
ACADEMIC_PROFILE_NOT_READY = "ACADEMIC_PROFILE_NOT_READY"

# M4-3B: `recommendation_state` of a successful (200) recommendation response.
STATE_MATCHES_FOUND = "MATCHES_FOUND"                      # 1 to MAX_RECOMMENDATIONS eligible programmes
STATE_NO_ELIGIBLE_PROGRAMMES = "NO_ELIGIBLE_PROGRAMMES"    # every programme checked; none eligible
STATE_RESULTS_REQUIRED = "RESULTS_REQUIRED"                # no usable SPM result entered
STATE_RESULTS_INCOMPLETE = "RESULTS_INCOMPLETE"            # none eligible; some programmes need missing results
STATE_MESSAGES = {
    STATE_MATCHES_FOUND: "These are the eligible programmes that best match your entered results, interests "
                         "and assessment.",
    STATE_NO_ELIGIBLE_PROGRAMMES: "The results you entered do not meet the recorded minimum requirements of any "
                                  "currently offered programme.",
    STATE_RESULTS_REQUIRED: "Enter your SPM results to receive programme recommendations.",
    STATE_RESULTS_INCOMPLETE: "Some results needed to check the programme requirements are missing. Add them to "
                              "receive recommendations.",
}
RECOMMENDATION_NOTICE = ("Recommendations are guidance based on the results you entered, which have not been "
                         "verified. They do not guarantee admission; confirm the official entry requirements "
                         "with UniKL.")


class StudentRecordsUnavailable(Exception):
    """The student's own records could not be read from Firestore."""


class MCQOption(BaseModel):
    id: int
    dimension: str
    category: str
    question: str
    options: List[str]
    correctIndex: int
    explanation: Optional[str] = None


USER_ID_FIELD_DESCRIPTION = (
    "Optional, kept for backward compatibility. Identity comes from the Firebase ID token; "
    "if provided, it must match the authenticated user or the request is rejected (403)."
)


class AssessmentRequest(BaseModel):
    interests: Optional[List[str]] = Field(default_factory=list, description="Declared student academic interests")
    userId: Optional[str] = Field(default=None, description=USER_ID_FIELD_DESCRIPTION)


class RecommendationRequest(BaseModel):
    userId: Optional[str] = Field(default=None, description=USER_ID_FIELD_DESCRIPTION)
    interests: Optional[List[str]] = Field(default_factory=list, description="Declared interests")
    grades: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="SPM / exam grades")
    assessmentScore: Optional[float] = Field(default=None, description="Score on AI assessment out of 100")


def require_ready_academic_profile(uid: str) -> None:
    """Refuses question generation (before any ChromaDB or provider call) unless the caller's own academic profile
    allows the assessment. A read failure is 503, never treated as ready."""
    try:
        gate = academic_profiles.assessment_gate(uid)
    except academic_profiles.AcademicProfileError:
        raise HTTPException(status_code=503, detail={
            "code": STUDENT_RECORDS_UNAVAILABLE,
            "message": "Your saved results could not be read right now. Please try again later.",
        }) from None
    if not gate.get("allowed"):
        raise HTTPException(status_code=409, detail={
            "code": ACADEMIC_PROFILE_NOT_READY, "reason": gate.get("reason"),
            "message": "Complete and save your academic results, with a suitable intake, before the assessment.",
        })


@router.post("/generate-questions")
async def generate_questions_endpoint(
    payload: AssessmentRequest,
    user: AuthenticatedUser = Depends(require_student_data_access),
):
    """
    RAG Orchestration Endpoint (requires a valid Firebase ID token):
    1. Reads declared interests from payload.
    2. Queries ChromaDB for matching Foundation programme in unikl_foundation_testplan.json.
    3. Calls the configured cloud LLM providers with the retrieved context
       (static fallback questions if all providers fail — see `source` / `model_used`).
    4. Returns 10 MCQs covering Cognitive & Strengths dimensions.
    """
    ensure_same_user(user, payload.userId)
    require_ready_academic_profile(user.uid)
    try:
        interests = payload.interests or []
        result = await generate_rag_assessment(interests)
        return result
    except Exception as exc:
        # Log only the exception type: provider errors can embed request URLs/keys.
        logger.error("Assessment generation failed for uid=%s: %s", user.uid, type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to generate assessment. Please try again later.")


def _read_student_documents(uid: str, need_interests: bool, need_grades: bool, need_assessment: bool):
    """The authenticated student's own documents that are needed (None for a document that does not exist).

    Reads only the uid from the verified token. Any Firestore or configuration failure raises
    StudentRecordsUnavailable; it is never turned into empty data."""
    wanted = (("users", need_interests), ("results", need_grades), ("ai_assessments", need_assessment))
    documents = {name: None for name, _ in wanted}
    try:
        db = initialize_firebase()
        for collection, needed in wanted:
            if needed:
                snapshot = db.collection(collection).document(uid).get()
                documents[collection] = snapshot.to_dict() if snapshot.exists else None
    except Exception as exc:
        raise StudentRecordsUnavailable(type(exc).__name__) from None
    return documents


def _field(document, name):
    return document.get(name) if isinstance(document, dict) else None


def _stored_interests(document) -> List[str]:
    value = _field(document, "chosenInterests")
    return [i for i in value if isinstance(i, str)] if isinstance(value, list) else []


def _stored_grades(document) -> List[Dict[str, Any]]:
    value = _field(document, "results")
    return [g for g in value if isinstance(g, dict)] if isinstance(value, list) else []


def _stored_assessment_score(document) -> Optional[float]:
    answers = _field(document, "answers")
    if not isinstance(answers, list) or not answers:
        return None
    correct_cnt = sum(1 for a in answers if isinstance(a, dict) and a.get("isCorrect") is True)
    return (correct_cnt / len(answers)) * 100


def _recommendation_response(uid, interests, state, recommendations, missing_results=()):
    return {
        "status": "success",
        "userId": uid,
        "declared_interests": interests,
        "total_recommendations": len(recommendations),
        "recommendations": recommendations,
        "recommendation_state": state,
        "max_recommendations": MAX_RECOMMENDATIONS,
        "missing_results": list(missing_results),
        "message": STATE_MESSAGES[state],
        "notice": RECOMMENDATION_NOTICE,
    }


@router.post("/recommend")
async def recommend_endpoint(
    payload: RecommendationRequest,
    user: AuthenticatedUser = Depends(require_student_data_access),
):
    """
    Recommendation & Preparation Plan Endpoint (requires a valid Firebase ID token):
    1. Takes the interests, SPM grades and assessment score from the payload; any that are missing are read
       from the authenticated student's own Firestore records (503 STUDENT_RECORDS_UNAVAILABLE if they cannot
       be read).
    2. Checks every active programme in Firestore (shared programme repository; 503
       RECOMMENDATIONS_UNAVAILABLE if they cannot be read or none exist) against its recorded minimum
       requirements, and ranks the eligible ones with the multi-factor match score.
    3. Returns at most MAX_RECOMMENDATIONS eligible programmes, with preparatory learning guidelines, and a
       `recommendation_state`: MATCHES_FOUND, NO_ELIGIBLE_PROGRAMMES, RESULTS_REQUIRED or RESULTS_INCOMPLETE
       (with `missing_results`). Never padded with ineligible programmes; never a guarantee of admission.

    Students can only obtain their own recommendations: Firestore records are
    always read for the uid in the verified token, never a client-supplied ID.
    """
    ensure_same_user(user, payload.userId)
    uid = user.uid

    try:
        interests = payload.interests or []
        grades = payload.grades or []
        assessment_score = payload.assessmentScore

        # Read the authenticated user's own records from Firestore for anything missing from the payload
        if not interests or not grades or assessment_score is None:
            documents = _read_student_documents(uid, need_interests=not interests, need_grades=not grades,
                                                need_assessment=assessment_score is None)
            if not interests:
                interests = _stored_interests(documents["users"])
            if not grades:
                grades = _stored_grades(documents["results"])
            if assessment_score is None:
                assessment_score = _stored_assessment_score(documents["ai_assessments"])

        try:
            recommendations = calculate_program_recommendations(
                interests=interests,
                grades=grades,
                assessment_score=assessment_score
            )
        except ResultsRequired:
            return _recommendation_response(uid, interests, STATE_RESULTS_REQUIRED, [])
        except ResultsIncomplete as incomplete:
            return _recommendation_response(uid, interests, STATE_RESULTS_INCOMPLETE, [], incomplete.missing)

        state = STATE_MATCHES_FOUND if recommendations else STATE_NO_ELIGIBLE_PROGRAMMES
        return _recommendation_response(uid, interests, state, recommendations)
    except StudentRecordsUnavailable as exc:
        # Log only the exception type (kept in args by _read_student_documents), never its message.
        logger.error("Student records unavailable for uid=%s: %s", uid, exc.args[0] if exc.args else "")
        raise HTTPException(status_code=503, detail={
            "code": STUDENT_RECORDS_UNAVAILABLE,
            "message": "Your saved information could not be read right now, so recommendations cannot be "
                       "calculated. Please try again later.",
        }) from None
    except (RecommendationDataUnavailable, ProgramCatalogueEmpty) as exc:
        logger.error("Recommendations unavailable for uid=%s: %s", uid, type(exc).__name__)
        raise HTTPException(status_code=503, detail={
            "code": RECOMMENDATIONS_UNAVAILABLE,
            "message": "Programme information is temporarily unavailable, so recommendations cannot be "
                       "calculated. Please try again later.",
        }) from None
    except Exception as exc:
        logger.error("Recommendation generation failed for uid=%s: %s", uid, type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to generate recommendations. Please try again later.")
