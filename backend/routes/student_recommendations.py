# backend/routes/student_recommendations.py
"""
Structured student recommendations and the personalised preparation plan (Student Batches 2 and 3).

Both endpoints answer 404 STRUCTURED_RECOMMENDATIONS_DISABLED unless BOTH hold (core/environment_policy.py):
  * ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS is exactly "enabled" (server environment), and
  * the configured Firebase mode allows the structured_recommendations capability:
      emulator    always;
      staging     only when ROUTE2UNIKL_STAGING_CAPABILITIES lists structured_recommendations;
      production  only when ROUTE2UNIKL_PRODUCTION_CAPABILITIES lists structured_recommendations (M6-4 P0A; the only
                  capability production may enable; nothing by default);
      a missing or invalid mode: never.
They are the ONLY recommendation path: the legacy /api/assessment/recommend endpoint is retired (410) and nothing
falls back to it or to bundled JSON.

  GET /api/me/recommendations                    services/structured_recommendation.recommend()
  GET /api/me/preparation-plan?programId=<id>    services/preparation_plan.build_plan() for one ACTIVE programme
                                                 (404 PROGRAMME_NOT_AVAILABLE for an invalid, unknown or archived ID)

Inputs are read on the server for the verified uid only, never from the request, on every request (so a plan or a
recommendation can never be computed from outdated evidence):
  * results/{uid}.academicProfile (the CONFIRMED profile; an OCR draft is never used) and its server readiness:
    anything but `ready` is 409 ACADEMIC_PROFILE_NOT_READY (completeness is not eligibility);
  * users/{uid}.chosenInterests (only the eight canonical categories are used; others are reported as ignored);
  * assessment_sessions/{uid}: only a server-scored, submitted session counts, only if it was taken for the current
    interests, and a synthetic demonstration score only in the local demonstration workflow (decided here, on the
    server: emulator mode AND the synthetic provider configured);
  * programmes: Firestore `programs` through the repository (admin edits, archiving and rule revisions apply
    immediately; drafts are never read).
Each response carries `evidence` (profile revision, interests, assessment session) so the page can show what it is
based on.
"""
import datetime
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from core import environment_policy as policy
from core import firebase as core_firebase  # noqa: F401  (tests patch core.firebase through this name)
from core.auth import AuthenticatedUser
from core.student_access import require_student_data_access
from services import academic_profile_service as academic_profiles
from services import assessment_service
from services import preparation_plan
from services import program_repository as repo
from services import recommendation_service as legacy
from services import structured_recommendation as sr

logger = logging.getLogger(__name__)
router = APIRouter()

FLAG_ENV = policy.STRUCTURED_FLAG_ENV
FLAG_VALUE = policy.STRUCTURED_FLAG_VALUE
DISABLED = "STRUCTURED_RECOMMENDATIONS_DISABLED"
NOT_READY = "ACADEMIC_PROFILE_NOT_READY"
RECORDS_UNAVAILABLE = "STUDENT_RECORDS_UNAVAILABLE"
PROGRAMMES_UNAVAILABLE = "RECOMMENDATIONS_UNAVAILABLE"
PROGRAMME_NOT_AVAILABLE = "PROGRAMME_NOT_AVAILABLE"


def structured_recommendations_enabled() -> bool:
    """The structured_recommendations capability (core/environment_policy.py, M5-2): FLAG_ENV exactly "enabled" AND
    emulator mode, or staging when also explicitly listed; never production."""
    return policy.capability_enabled(policy.STRUCTURED_RECOMMENDATIONS)


def _require_enabled() -> None:
    if not structured_recommendations_enabled():
        raise HTTPException(status_code=404, detail={"code": DISABLED,
                                                     "message": "Structured recommendations are not enabled."})


def _stored_interests(uid: str) -> list:
    try:
        snapshot = academic_profiles._get_db().collection(academic_profiles.USERS_COLLECTION).document(uid).get()
    except Exception as exc:
        logger.error("Interest read failed (uid=%s): %s", uid, type(exc).__name__)
        raise HTTPException(status_code=503, detail={"code": RECORDS_UNAVAILABLE,
                                                     "message": "Your saved information could not be read."}) from None
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else {}
    value = data.get("chosenInterests")
    items = value if isinstance(value, list) else []
    return [i for i in items if isinstance(i, str) and i.strip() and len(i) <= 100][:sr.MAX_INTERESTS]


def _programmes_unavailable(uid: str, exc: Exception) -> HTTPException:
    logger.error("Structured recommendations unavailable (uid=%s): %s", uid, type(exc).__name__)
    return HTTPException(status_code=503, detail={"code": PROGRAMMES_UNAVAILABLE,
                                                  "message": "Programme information is temporarily unavailable."})


def _iso(value: Any) -> Optional[str]:
    return value.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z") \
        if isinstance(value, datetime.datetime) else None


def _recommendation(uid: str, programs=None) -> Dict[str, Any]:
    """The caller's recommendation response from their current stored evidence (see module docstring)."""
    try:
        loaded = academic_profiles.load_confirmed_profile(uid)
    except academic_profiles.AcademicProfileError:
        raise HTTPException(status_code=503, detail={"code": RECORDS_UNAVAILABLE,
                                                     "message": "Your saved results could not be read."}) from None
    readiness = loaded["readiness"]
    if not readiness.get("ready"):
        raise HTTPException(status_code=409, detail={
            "code": NOT_READY, "readiness": readiness.get("state"),
            "message": "Complete, check and save your academic results first. A complete profile is not an "
                       "eligibility decision."})
    profile = loaded["profile"]
    interests = _stored_interests(uid)
    assessment = assessment_service.trusted_evidence(uid)
    demonstration = assessment_service.demonstration_workflow_active()
    try:
        response = sr.recommend(uid=uid, student_input=academic_profiles.evaluator_input(profile),
                                interests=interests, intended_intake=profile.get("intendedIntake"),
                                assessment_record=assessment, evidence_type=profile.get("evidenceType"),
                                programs=programs, allow_demonstration=demonstration)
    except (legacy.RecommendationDataUnavailable, legacy.ProgramCatalogueEmpty) as exc:
        raise _programmes_unavailable(uid, exc) from None
    response["profile"] = {"revision": profile.get("revision"), "source": profile.get("source"),
                           "evidence_type": profile.get("evidenceType"), "readiness": readiness.get("state"),
                           "intended_intake": profile.get("intendedIntake"),
                           "updated_at": _iso(profile.get("updatedAt"))}
    provenance = response["assessment"].get("provenance") or {}
    response["evidence"] = {"profile_revision": profile.get("revision"),
                            "interests": list(response["interests"]["canonical"]),
                            "assessment_session_id": provenance.get("session_id"),
                            "assessment_status": response["assessment"]["status"],
                            "demonstration_workflow": demonstration,
                            "computed_at": _iso(datetime.datetime.now(datetime.timezone.utc))}
    return response


@router.get("/recommendations")
def structured_recommendations(user: AuthenticatedUser = Depends(require_student_data_access)):
    _require_enabled()
    return _recommendation(user.uid)


@router.get("/preparation-plan")
def personalised_preparation_plan(programId: str = Query(..., max_length=repo.MAX_PROGRAM_ID_LENGTH),
                                  user: AuthenticatedUser = Depends(require_student_data_access)):
    """The caller's preparation plan for one ACTIVE programme. Unknown, invalid and archived IDs are one 404."""
    _require_enabled()
    not_available = HTTPException(status_code=404, detail={
        "code": PROGRAMME_NOT_AVAILABLE, "message": "This programme is not available. Choose a programme from your "
                                                    "recommendations."})
    if not repo.is_valid_program_id(programId):
        raise not_available
    try:
        programs = sr.load_structured_programs()           # the same current, active records as the recommendation
    except (legacy.RecommendationDataUnavailable, legacy.ProgramCatalogueEmpty) as exc:
        raise _programmes_unavailable(user.uid, exc) from None
    programme = next((p for p in programs if p["program_id"] == programId), None)
    if programme is None:
        raise not_available
    response = _recommendation(user.uid, programs)
    try:
        plan = preparation_plan.build_plan(response, programme)
    except preparation_plan.ProgrammeNotInResponse:
        raise not_available from None
    plan["evidence"] = response["evidence"]
    plan["profile"] = response["profile"]
    plan["recommendation_status"] = response["recommendation_status"]
    plan["evidence_type"] = response["evidence_type"]
    return plan
