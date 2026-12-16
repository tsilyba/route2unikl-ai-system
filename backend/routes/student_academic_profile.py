# backend/routes/student_academic_profile.py
"""
Student academic profile endpoints (Student Batch 1: M4-4A). Identity comes ONLY from the verified Firebase ID token
(require_student_data_access: get_current_user plus, in emulator mode, the account-access guard); no route accepts a
user ID, so a student can never read or write another student's record.

  GET  /api/me/academic-reference                     subjects (canonical catalogue), grades, qualifications,
                                                      exam-year limits, intake tokens
  GET  /api/me/academic-profile                       own profile, server-computed readiness, legacy results to
                                                      review, OCR draft
  PUT  /api/me/academic-profile                       save (manual entry) {qualification, exam_year, intended_intake,
                                                      results [{subject_id, grade}], declaration_complete,
                                                      expected_revision}
  POST /api/me/academic-profile/ocr-draft/confirm     the checked and corrected OCR values become the profile
  POST /api/me/academic-profile/ocr-draft/discard     remove the OCR draft
Emulator only (mounted by main.py only in Firebase emulator mode; 404 otherwise):
  POST /api/me/academic-profile/ocr-draft/simulate    store a fixed synthetic OCR draft to exercise the review flow
                                                      (no image, no provider, no student data)

There is no endpoint that uploads a result slip: OCR remains disabled pending the provider-terms, privacy, age and
consent review (docs/PROJECT_STATUS.md, OCR status).
"""
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from core import environment_policy as policy
from core.auth import AuthenticatedUser
from core.student_access import require_student_data_access
from services import academic_profile_service as profiles

router = APIRouter()

STATUS_BY_CODE = {
    profiles.VALIDATION_FAILED: 422,
    profiles.PROFILE_CHANGED: status.HTTP_409_CONFLICT,
    profiles.DRAFT_NOT_FOUND: status.HTTP_404_NOT_FOUND,
    profiles.DRAFT_EXPIRED: status.HTTP_409_CONFLICT,
    profiles.UNAVAILABLE: status.HTTP_503_SERVICE_UNAVAILABLE,
    profiles.STUDENT_TYPE_UNKNOWN: status.HTTP_409_CONFLICT,
}
MESSAGES = {
    profiles.VALIDATION_FAILED: "Some entries are not valid. Nothing was saved.",
    profiles.PROFILE_CHANGED: "Your results were changed elsewhere since this page was opened. Reload and try again. "
                              "Nothing was saved.",
    profiles.DRAFT_NOT_FOUND: "There is no result-slip reading to confirm.",
    profiles.DRAFT_EXPIRED: "This result-slip reading has expired. Please enter or check your results again.",
    profiles.UNAVAILABLE: "Your academic profile is temporarily unavailable. Please try again.",
    profiles.STUDENT_TYPE_UNKNOWN: "Your student type (SPM leaver or Form 4/5) could not be found on your account, so "
                                   "your results cannot be saved. Nothing was saved.",
}


def _error(exc: profiles.AcademicProfileError) -> HTTPException:
    detail: Dict[str, Any] = {"code": exc.code, "message": MESSAGES.get(exc.code, MESSAGES[profiles.UNAVAILABLE])}
    if exc.reasons:
        detail["reasons"] = exc.reasons
    return HTTPException(status_code=STATUS_BY_CODE.get(exc.code, 503), detail=detail)


def ocr_simulation_enabled() -> bool:
    """Development tool: emulator mode only (core/environment_policy.py never enables ocr_simulation in staging or
    production). Decided from the environment without touching Firebase (also used by main.py)."""
    return policy.capability_enabled(policy.OCR_SIMULATION)


def require_local_emulator() -> None:
    if not ocr_simulation_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")


simulation_router = APIRouter(dependencies=[Depends(require_local_emulator)])

class ResultEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    subject_id: str = Field(..., min_length=1, max_length=60)
    grade: str = Field(..., min_length=1, max_length=4)


class ProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    qualification: str = Field(..., max_length=20)
    exam_year: Optional[int] = None
    intended_intake: Optional[str] = Field(default=None, max_length=40)
    results: List[ResultEntry] = Field(default_factory=list, max_length=profiles.MAX_RESULTS + 10)
    declaration_complete: bool = False
    expected_revision: Optional[int] = None


def _payload(body: ProfileRequest) -> Dict[str, Any]:
    data = body.model_dump()
    data["results"] = [{"subject_id": r["subject_id"], "grade": r["grade"]} for r in data["results"]]
    return data


@router.get("/academic-reference")
def academic_reference(_user: AuthenticatedUser = Depends(require_student_data_access)):
    try:
        return profiles.reference_data()
    except Exception:
        raise _error(profiles.AcademicProfileError(profiles.UNAVAILABLE)) from None


@router.get("/academic-profile")
def get_academic_profile(user: AuthenticatedUser = Depends(require_student_data_access)):
    try:
        return profiles.get_profile(user.uid)
    except profiles.AcademicProfileError as exc:
        raise _error(exc) from None


@router.put("/academic-profile")
def save_academic_profile(body: ProfileRequest, user: AuthenticatedUser = Depends(require_student_data_access)):
    try:
        return profiles.save_profile(user.uid, user.email, _payload(body))
    except profiles.AcademicProfileError as exc:
        raise _error(exc) from None


@router.post("/academic-profile/ocr-draft/confirm")
def confirm_ocr_draft(body: ProfileRequest, user: AuthenticatedUser = Depends(require_student_data_access)):
    try:
        return profiles.confirm_ocr_draft(user.uid, user.email, _payload(body))
    except profiles.AcademicProfileError as exc:
        raise _error(exc) from None


@router.post("/academic-profile/ocr-draft/discard")
def discard_ocr_draft(user: AuthenticatedUser = Depends(require_student_data_access)):
    try:
        return profiles.discard_ocr_draft(user.uid)
    except profiles.AcademicProfileError as exc:
        raise _error(exc) from None


@simulation_router.post("/academic-profile/ocr-draft/simulate")
def simulate_ocr_draft(user: AuthenticatedUser = Depends(require_student_data_access)):
    """Development only: a fixed synthetic reading, so the review and confirmation flow can be exercised."""
    try:
        return profiles.store_ocr_draft(user.uid, list(profiles.SIMULATED_OCR_ENTRIES), "simulated")
    except profiles.AcademicProfileError as exc:
        raise _error(exc) from None
