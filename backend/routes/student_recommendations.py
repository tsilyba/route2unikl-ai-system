# backend/routes/student_recommendations.py
"""
Structured student recommendations (Student Batch 2, M4-4C). DISABLED BY DEFAULT.

GET /api/me/recommendations answers 404 STRUCTURED_RECOMMENDATIONS_DISABLED unless BOTH hold:
  * ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS is exactly "enabled" (server environment), and
  * the backend runs in Firebase emulator mode (staging and production can never enable it in this batch).
The current recommendation page keeps using /api/assessment/recommend (legacy) until the Batch 3 cut-over.

Inputs are read on the server for the verified uid only, never from the request:
  * results/{uid}.academicProfile (the CONFIRMED profile; an OCR draft is never used) and its server readiness:
    anything but `ready` is 409 ACADEMIC_PROFILE_NOT_READY (completeness is not eligibility);
  * users/{uid}.chosenInterests (only the eight canonical categories are used; others are reported as ignored);
  * assessment_sessions/{uid}: only a server-scored, submitted session counts as assessment evidence;
  * programmes: Firestore `programs` through the repository, read on every request (admin edits, archiving and
    rule revisions apply immediately; drafts are never read).
"""
import logging
import os

from fastapi import APIRouter, Depends, HTTPException

from core import firebase as core_firebase
from core.auth import AuthenticatedUser
from core.student_access import require_student_data_access
from services import academic_profile_service as academic_profiles
from services import assessment_service
from services import recommendation_service as legacy
from services import structured_recommendation as sr

logger = logging.getLogger(__name__)
router = APIRouter()

FLAG_ENV = "ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS"
FLAG_VALUE = "enabled"
DISABLED = "STRUCTURED_RECOMMENDATIONS_DISABLED"
NOT_READY = "ACADEMIC_PROFILE_NOT_READY"
RECORDS_UNAVAILABLE = "STUDENT_RECORDS_UNAVAILABLE"
PROGRAMMES_UNAVAILABLE = "RECOMMENDATIONS_UNAVAILABLE"


def structured_recommendations_enabled() -> bool:
    if os.environ.get(FLAG_ENV) != FLAG_VALUE:
        return False
    try:
        return core_firebase.firebase_mode() == core_firebase.EMULATOR_MODE
    except core_firebase.FirebaseConfigError:
        return False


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


@router.get("/recommendations")
def structured_recommendations(user: AuthenticatedUser = Depends(require_student_data_access)):
    if not structured_recommendations_enabled():
        raise HTTPException(status_code=404, detail={"code": DISABLED,
                                                     "message": "Structured recommendations are not enabled."})
    uid = user.uid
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
    try:
        response = sr.recommend(uid=uid, student_input=academic_profiles.evaluator_input(profile),
                                interests=interests, intended_intake=profile.get("intendedIntake"),
                                assessment_record=assessment, evidence_type=profile.get("evidenceType"))
    except (legacy.RecommendationDataUnavailable, legacy.ProgramCatalogueEmpty) as exc:
        logger.error("Structured recommendations unavailable (uid=%s): %s", uid, type(exc).__name__)
        raise HTTPException(status_code=503, detail={"code": PROGRAMMES_UNAVAILABLE,
                                                     "message": "Programme information is temporarily unavailable."}) from None
    response["profile"] = {"revision": profile.get("revision"), "source": profile.get("source"),
                           "evidence_type": profile.get("evidenceType"), "readiness": readiness.get("state")}
    return response
