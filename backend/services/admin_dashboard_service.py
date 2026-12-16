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
    for snapshot in _select_stream("results", ("status",)):
        status = (snapshot.to_dict() or {}).get("status")
        results[status if status in RESULT_STATUSES else "other"] += 1
    return {"profiles": total, "by_student_type": by_type, "by_journey_step": steps, "progress": flags,
            "results_records": results, "assessments": _assessment_counts()}


def _assessment_counts() -> Dict[str, int]:
    """Server-scored assessments from assessment_sessions; legacy ai_assessments records without a submitted server
    session are unverified (they may have been written by a browser before M5-2) and are never counted as completed."""
    completed: Dict[str, bool] = {}
    in_progress = demonstration = other = 0
    for snapshot in _select_stream("assessment_sessions", ("status", "demonstration")):
        data = snapshot.to_dict() or {}
        if data.get("status") == "submitted":
            completed[snapshot.id] = True
            demonstration += data.get("demonstration") is True
        elif data.get("status") == "in_progress":
            in_progress += 1
        else:
            other += 1
    legacy = sum(1 for snapshot in _select_stream("ai_assessments", ()) if snapshot.id not in completed)
    return {"completed": len(completed), "completed_genuine": len(completed) - demonstration,
            "completed_demonstration": demonstration, "in_progress": in_progress, "other": other,
            "legacy_unverified": legacy}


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
