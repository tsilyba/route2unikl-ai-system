# backend/services/admin_dashboard_service.py
"""
Admin dashboard statistics (Admin Batch 2). Read-only; every number is counted from the database at request time.

  * Programmes: catalogue counts and rule states (program_admin_service.list_programs), resources, live drafts.
  * Students: AGGREGATE counts only, from `users` (student type, journey step, progress flags), `results` (record
    status) and assessments. M5-2 (F-2): completed assessments are counted ONLY from the server-owned
    `assessment_sessions` (status `submitted`, scored by the server); an `ai_assessments` record without a submitted
    server session is a legacy, browser-written record and is counted separately as unverified, never as completed.
    Only the counted fields are requested (field masks), and no name, email, uid, grade or answer is read into a
    response. Firebase Authentication accounts are not counted here (Manage Users
    lists them, with its own limits).
  * Announcements by status (M7) and the five most recent programme changes (no administrator uid).
Nothing is estimated: a section that cannot be read is reported as unavailable, never filled with defaults.
"""
import logging
from typing import Any, Dict, Optional

from services import program_admin_service as admin
from services import program_draft_service as drafts
from services import legacy_records as legacy
from services import program_repository as repository
from services import system_service

logger = logging.getLogger(__name__)

STUDENT_TYPES = ("spm_leaver", "form_4_5")
PROGRESS_FLAGS = ("hasCompletedProfile", "hasUploadedResults", "hasViewedRecommendations",
                  "hasCompletedPreparationPlan")
USER_FIELDS = ("role", "currentStep") + PROGRESS_FLAGS
RESULT_STATUSES = ("manual_entry", "verified")


def _select_stream(collection: str, fields):
    """Documents of a collection with only `fields` requested (an empty field mask reads no field values)."""
    return repository._get_db().collection(collection).select(list(fields)).stream()


def _student_summary() -> Dict[str, Any]:
    by_type = {name: 0 for name in STUDENT_TYPES}
    by_type["other"] = 0
    steps = {str(step): 0 for step in range(1, 6)}
    steps["not_recorded"] = 0
    flags = {name: 0 for name in PROGRESS_FLAGS}
    total = 0
    for snapshot in _select_stream("users", USER_FIELDS):
        data = snapshot.to_dict() or {}
        total += 1
        role = data.get("role")
        by_type[role if role in STUDENT_TYPES else "other"] += 1
        step = data.get("currentStep")
        key = str(step) if type(step) is int and 1 <= step <= 5 else "not_recorded"
        steps[key] += 1
        for name in PROGRESS_FLAGS:
            if data.get(name) is True:
                flags[name] += 1
    results = {name: 0 for name in RESULT_STATUSES}
    results["other"] = 0
    confirmation = {"confirmed_profile": 0, "legacy_unconfirmed": 0}
    for snapshot in _select_stream("results", ("status", "recordType", "verificationMethod", "academicProfile.revision")):
        data = snapshot.to_dict() or {}
        status = data.get("status")
        results[status if status in RESULT_STATUSES else "other"] += 1
        if isinstance(data.get("academicProfile"), dict):
            confirmation["confirmed_profile"] += 1
        elif legacy.has_legacy_results(data):
            confirmation["legacy_unconfirmed"] += 1
    return {"profiles": total, "by_student_type": by_type, "by_journey_step": steps, "progress": flags,
            "results_records": results, "results_confirmation": confirmation, "assessments": _assessment_counts()}


def _assessment_counts() -> Dict[str, int]:
    """Server-scored assessments from assessment_sessions; legacy ai_assessments records without a submitted server
    session are unverified (they may have been written by a browser before M5-2) and are never counted as completed.
    M6-2: only sessions passing legacy_records.is_current_session (schema version, uid = document ID, session ID,
    status, provider provenance) are counted as completed or in progress; pre-Batch-2 sessions (production has some
    under auto IDs) and archived legacy records (legacy_archive) are counted separately as legacy. Results records are
    split into confirmed academic profiles and legacy records awaiting the student's reconfirmation."""
    completed: Dict[str, bool] = {}
    in_progress = demonstration = legacy_sessions = 0
    for snapshot in _select_stream(legacy.SESSIONS_COLLECTION, legacy.SESSION_CLASSIFICATION_FIELDS):
        data = snapshot.to_dict() or {}
        if not legacy.is_current_session(snapshot.id, data, require_questions=False):
            legacy_sessions += 1                     # pre-Batch-2 or unrecognised: never current, never completed
        elif data.get("status") == "submitted":
            completed[snapshot.id] = True
            demonstration += data.get("demonstration") is True
        else:
            in_progress += 1
    legacy_records = 0
    for snapshot in _select_stream(legacy.MIRROR_COLLECTION, legacy.MIRROR_CLASSIFICATION_FIELDS):
        data = snapshot.to_dict() or {}
        if not (legacy.is_session_mirror(snapshot.id, data) or snapshot.id in completed):
            legacy_records += 1                      # browser-written (or unmarked): unverified
    for snapshot in _select_stream(legacy.ARCHIVE_COLLECTION, ("schemaVersion", "uid", "records")):
        counts = legacy.archive_counts(snapshot.id, snapshot.to_dict())    # an unreadable archive: section unavailable
        legacy_sessions += counts[legacy.KIND_SESSION]
        legacy_records += counts[legacy.KIND_AI_ASSESSMENT]
    return {"completed": len(completed), "completed_genuine": len(completed) - demonstration,
            "completed_demonstration": demonstration, "in_progress": in_progress,
            "legacy_unverified": legacy_records, "legacy_sessions": legacy_sessions}


def _section(label: str, build) -> Optional[Dict[str, Any]]:
    try:
        return build()
    except Exception as exc:                      # each section fails closed on its own: shown as unavailable
        logger.error("Dashboard %s unavailable: %s", label, type(exc).__name__)
        return None


def _programme_section() -> Dict[str, Any]:
    listing = admin.list_programs()
    resources = admin.resources_overview()
    live_drafts = drafts.list_drafts(include_withdrawn=False)
    return {**listing["counts"], "resources": resources["count"],
            "active_without_resources": len(resources["programmes_without_resources"]),
            "draft_count": len(live_drafts)}


def dashboard_stats(viewer_uid: str) -> Dict[str, Any]:
    return {
        "programmes": _section("programmes", _programme_section),
        "students": _section("students", _student_summary),
        "announcements": _section("announcements", system_service.announcement_counts),
        "recent_changes": _section("recent changes",
                                   lambda: {"entries": admin.list_all_audit(
                                       viewer_uid, extra_titles=drafts.draft_titles())["entries"][:5]}),
    }
