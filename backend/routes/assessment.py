# backend/routes/assessment.py
"""
AI assessment (Student Batches 2 and 3). The legacy recommendation endpoint POST /recommend is retired (410).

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
from typing import Any, List, Optional
from services.assessment_service import (
    AssessmentError,
    current_session as current_assessment_session,
    save_progress as save_assessment_progress,
    start_session as start_assessment_session,
    submit_answers as submit_assessment_answers,
)
from services import assessment_service
from core.auth import AuthenticatedUser, ensure_same_user
# M3B-3: get_current_user plus, in emulator mode, refusal of accounts being deleted or deleted (JL1).
from core.student_access import require_student_data_access

logger = logging.getLogger("assessment_route")
router = APIRouter()

# Student Batch 3: the legacy recommendation endpoint is retired (410); GET /api/me/recommendations replaces it.
LEGACY_RECOMMENDATIONS_RETIRED = "LEGACY_RECOMMENDATIONS_RETIRED"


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
    assessment_service.CONTEXT_UNAVAILABLE: (503, "The programme information for your assessment could not be "
                                                  "prepared right now. Please try again later."),
    assessment_service.PROGRESS_STALE: (409, "Your answers were changed in another window. The latest saved answers "
                                             "are shown."),
}


def _assessment_http_error(error: AssessmentError) -> HTTPException:
    status, message = ASSESSMENT_ERRORS.get(error.code, (500, "The assessment failed. Please try again later."))
    return HTTPException(status_code=status, detail={"code": error.code, "message": message, **error.detail})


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


@router.post("/recommend", status_code=410)
async def retired_recommend_endpoint(user: AuthenticatedUser = Depends(require_student_data_access)):
    """RETIRED (Student Batch 3). The legacy endpoint accepted browser-supplied scores and assumed 85 for a missing
    assessment. It now always answers 410 LEGACY_RECOMMENDATIONS_RETIRED (after authentication) and computes nothing;
    use GET /api/me/recommendations."""
    raise HTTPException(status_code=410, detail={
        "code": LEGACY_RECOMMENDATIONS_RETIRED,
        "message": "This recommendation service has been retired. Use your recommendations page."})
