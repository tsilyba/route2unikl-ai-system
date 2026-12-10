# backend/routes/assessment.py
"""
AI assessment (Student Batch 2) and the legacy recommendation endpoint.

Assessment: explicit, server-owned sessions (services/assessment_service.py). POST /start generates (or resumes) the
caller's session after the academic-profile gate; the browser receives questions without answer keys. POST /submit
sends option indices only (no score; extra fields are refused); the server scores once. PUT /progress autosaves
the selections so far (revision-checked; a stale tab never overwrites newer progress). GET /current returns the
caller's session and the provider configuration (never a key). The previous /generate-questions endpoint (answer keys
sent to the browser, provider fallback chain, static fallback questions, browser scoring) was removed.
"""
import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional, Dict, Any
from services.assessment_service import (
    AssessmentError,
    current_session as current_assessment_session,
    save_progress as save_assessment_progress,
    start_session as start_assessment_session,
    submit_answers as submit_assessment_answers,
)
from services import assessment_service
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


USER_ID_FIELD_DESCRIPTION = (
    "Optional, kept for backward compatibility. Identity comes from the Firebase ID token; "
    "if provided, it must match the authenticated user or the request is rejected (403)."
)


class StartAssessmentRequest(BaseModel):
    """Interests are read from the student's own profile on the server, never from the request."""
    model_config = ConfigDict(extra="forbid")
    userId: Optional[str] = Field(default=None, description=USER_ID_FIELD_DESCRIPTION)


class SubmitAssessmentRequest(BaseModel):
    """Option indices only. A score, answer key or any other field is refused (422)."""
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(description="The session ID returned by /start")
    answers: List[Any] = Field(description="One option index (0-3) per question, in question order")
    revision: Optional[Any] = Field(default=None, description="The progress revision this tab last saw (optional)")
    userId: Optional[str] = Field(default=None, description=USER_ID_FIELD_DESCRIPTION)


class SaveProgressRequest(BaseModel):
    """Selections so far (option index or null per question) and the progress revision this tab last saw."""
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(description="The session ID returned by /start")
    answers: List[Any] = Field(description="One option index (0-3) or null per question, in question order")
    revision: Any = Field(description="The progress revision this tab last saw")
    userId: Optional[str] = Field(default=None, description=USER_ID_FIELD_DESCRIPTION)


ASSESSMENT_ERRORS = {
    assessment_service.PROFILE_NOT_READY: (409, "Complete and save your academic results, with a suitable intake, "
                                                "before the assessment."),
    assessment_service.RECORDS_UNAVAILABLE: (503, "Your saved information could not be read right now. Please try "
                                                  "again later."),
    assessment_service.NOT_CONFIGURED: (503, "The assessment is not available yet: no question provider is "
                                             "configured."),
    assessment_service.NOT_PERMITTED: (503, "The assessment is not available: the configured question provider is "
                                            "not permitted for students."),
    assessment_service.PROVIDER_UNAVAILABLE: (503, "The question provider did not respond. Please try again later."),
    assessment_service.INVALID_OUTPUT: (502, "The question provider returned questions that failed validation. "
                                             "Please try again later."),
    assessment_service.MODEL_MISMATCH: (502, "The question provider answered with a different model than "
                                             "configured, so the questions were not used."),
    assessment_service.RATE_LIMITED: (429, "You have started the assessment too many times today. Please try again "
                                           "tomorrow."),
    assessment_service.SESSION_NOT_FOUND: (404, "This assessment session was not found."),
    assessment_service.SESSION_EXPIRED: (409, "This assessment session has expired. Start a new one."),
    assessment_service.ALREADY_SUBMITTED: (409, "This assessment has already been submitted."),
    assessment_service.ANSWERS_INVALID: (422, "Answer every question with one of its options."),
    assessment_service.SESSION_CHANGED: (409, "Your assessment changed in another window. Reload and try again."),
    assessment_service.PROGRESS_STALE: (409, "Your answers were changed in another window. The latest saved answers "
                                             "are shown."),
}


def _assessment_http_error(error: AssessmentError) -> HTTPException:
    status, message = ASSESSMENT_ERRORS.get(error.code, (500, "The assessment failed. Please try again later."))
    return HTTPException(status_code=status, detail={"code": error.code, "message": message, **error.detail})


class RecommendationRequest(BaseModel):
    userId: Optional[str] = Field(default=None, description=USER_ID_FIELD_DESCRIPTION)
    interests: Optional[List[str]] = Field(default_factory=list, description="Declared interests")
    grades: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="SPM / exam grades")
    assessmentScore: Optional[float] = Field(default=None, description="Score on AI assessment out of 100")


@router.post("/start")
async def start_assessment_endpoint(
    payload: Optional[StartAssessmentRequest] = None,
    user: AuthenticatedUser = Depends(require_student_data_access),
):
    """Starts (or resumes) the caller's assessment session: academic-profile gate (409 ACADEMIC_PROFILE_NOT_READY)
    before any provider call; one configured provider, validated questions, no fallback. Questions are returned
    WITHOUT answer keys."""
    ensure_same_user(user, payload.userId if payload else None)
    try:
        return await start_assessment_session(user.uid)
    except AssessmentError as error:
        raise _assessment_http_error(error) from None
    except Exception as exc:
        # Log only the exception type: provider errors can embed request URLs/keys.
        logger.error("Assessment start failed for uid=%s: %s", user.uid, type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to start the assessment. Please try again later.")


@router.post("/submit")
async def submit_assessment_endpoint(
    payload: SubmitAssessmentRequest,
    user: AuthenticatedUser = Depends(require_student_data_access),
):
    """Scores the caller's own in-progress session once, on the server."""
    ensure_same_user(user, payload.userId)
    try:
        return submit_assessment_answers(user.uid, payload.session_id, payload.answers, payload.revision)
    except AssessmentError as error:
        raise _assessment_http_error(error) from None
    except Exception as exc:
        logger.error("Assessment submission failed for uid=%s: %s", user.uid, type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to submit the assessment. Please try again later.")


@router.put("/progress")
async def save_assessment_progress_endpoint(
    payload: SaveProgressRequest,
    user: AuthenticatedUser = Depends(require_student_data_access),
):
    """Autosave: the caller's selections so far for their own in-progress session (not scored; no answer keys)."""
    ensure_same_user(user, payload.userId)
    try:
        return save_assessment_progress(user.uid, payload.session_id, payload.answers, payload.revision)
    except AssessmentError as error:
        raise _assessment_http_error(error) from None
    except Exception as exc:
        logger.error("Assessment progress save failed for uid=%s: %s", user.uid, type(exc).__name__)
        raise HTTPException(status_code=500, detail="Failed to save your answers. Please try again.")


@router.get("/current")
async def current_assessment_endpoint(user: AuthenticatedUser = Depends(require_student_data_access)):
    """The caller's current session (answer keys only after submission) and the provider configuration."""
    try:
        return current_assessment_session(user.uid)
    except AssessmentError as error:
        raise _assessment_http_error(error) from None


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
