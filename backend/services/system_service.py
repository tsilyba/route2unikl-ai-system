# backend/services/system_service.py
"""
M7 — System Information and announcements (Admin Batch 2).

Approved scope (docs/PROJECT_STATUS.md, sections 6 and 8 Q): "system information and announcements", with
announcements in their own collection. Nothing else (no settings store, no notifications, no email).

System information (read-only): the backend's Firebase mode and write capability, and the versions of the reference
data the system runs on (subject catalogue, eligibility schema and shared policy, 2027 catalogue manifest), plus the
state of the gated features. No project ID, key, path or environment value is returned.

Announcements: `announcements/{id}` with title, body, status ('draft' | 'published' | 'archived'), revision and
timestamps. Admins create, edit, publish, unpublish, archive and restore; nothing is ever deleted. Every change carries
an update-time precondition and is audited in `announcement_audit/{operationId}` in the same atomic batch (the actor's
uid is kept there only). Writes are offered only in Firebase emulator mode (routes/admin_system.py). The public
endpoint returns published announcements only; displaying them on student pages belongs to the Student Module.
Both collections are denied to browser clients by the catch-all rule in firestore.rules.
"""
import json
import logging
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from google.api_core import exceptions as google_exceptions
from google.cloud.firestore import SERVER_TIMESTAMP

from core import firebase as core_firebase
from services import eligibility_schema as schema
from services import firestore_storage as storage
from services import program_admin_service as admin
from services import program_repository as repository

logger = logging.getLogger(__name__)

ANNOUNCEMENTS_COLLECTION = "announcements"
ANNOUNCEMENT_AUDIT_COLLECTION = "announcement_audit"
STATUSES = ("draft", "published", "archived")
TRANSITIONS = {"publish": ("draft", "published"), "unpublish": ("published", "draft"),
               "archive": (("draft", "published"), "archived"), "restore": ("archived", "draft")}
MIN_TITLE, MAX_TITLE, MAX_BODY = 3, 120, 2000
PAST_TENSE = {"publish": "published", "unpublish": "unpublished", "archive": "archived", "restore": "restored"}
MAX_PUBLIC = 20
ANNOUNCEMENT_ID_PATTERN = r"^[a-f0-9]{32}$"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

ANNOUNCEMENT_NOT_FOUND = "ANNOUNCEMENT_NOT_FOUND"


def _error(code: str, reasons: Optional[List[str]] = None) -> admin.ProgramAdminError:
    return admin.ProgramAdminError(code, reasons)


def _collection(name: str):
    try:
        return repository._get_db().collection(name)
    except Exception as exc:
        raise admin._unavailable("announcement store", exc) from None


# ------------------------------------------------------------------------------------------------ system information
@lru_cache(maxsize=1)
def _reference_versions() -> Dict[str, Any]:
    def read(*parts):
        with open(DATA_DIR.joinpath(*parts), "r", encoding="utf-8") as handle:
            return json.load(handle)
    catalogue = read("subjects", "spm_subject_catalogue.json")
    policy = read("eligibility", "general_spm_policy.json")
    manifest = read("catalogue", "unikl_catalogue_2027_manifest.json")
    return {
        "subject_catalogue": {"name": catalogue["catalogue"], "version": catalogue["catalogue_version"],
                              "subjects": len(catalogue["subjects"])},
        "eligibility_schema": {"version": schema.SCHEMA_VERSION},
        "general_policy": {"id": policy["policy_id"], "version": policy["policy_version"]},
        "catalogue_manifest": {"name": manifest["manifest"], "version": manifest["manifest_version"],
                               "catalogue_year": manifest["catalogue_year"],
                               "source_document": manifest["source_document"],
                               "source_as_at": manifest["source_as_at"],
                               "intake_tokens": list(manifest["intake_convention"]["tokens"])},
    }


def system_info(writes_enabled: bool, recommendations_enabled: bool = False) -> Dict[str, Any]:
    try:
        mode = core_firebase.firebase_mode()
    except core_firebase.FirebaseConfigError:
        mode = "not_configured"
    try:
        versions = _reference_versions()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise admin._unavailable("reference data", exc) from None
    return {
        "backend_firebase_mode": mode,
        "admin_writes_enabled": writes_enabled,
        "reference_data": versions,
        # States: available | not_active | restricted | unavailable | read_only (plain-language notes for admins).
        "features": [
            # M5-1: the original minimum-grade recommendations are retired (Student Batch 3); the eligibility rules
            # edited here are the only recommendation path, switched on only on the local development setup.
            {"name": "Student recommendations and preparation plans",
             "state": "available" if recommendations_enabled else "not_active",
             "note": "Recommendations and preparation plans use the eligibility rules edited here; the original "
                     "minimum-grade recommendations are retired. "
                     + ("They are switched on for this server." if recommendations_enabled else
                        "They are switched off on this server: they run on the local development setup when switched "
                        "on, or on an approved staging setup when listed; never in production yet.")},
            {"name": "Publishing programme drafts", "state": "available" if writes_enabled else "read_only",
             "note": "A draft with complete, valid and verified or provisional rules can be published after you "
                     "confirm its programme ID and code. The programme then appears immediately in the student "
                     "catalogue, recommendations, preparation plans and assessment questions. Only on the local "
                     "development setup (or an approved staging setup)."},
            {"name": "Reading SPM results from an uploaded image", "state": "unavailable",
             "note": "Postponed pending a privacy and provider-terms review; students enter their results manually."},
            {"name": "Admin changes (programmes, drafts, announcements)",
             "state": "available" if writes_enabled else "read_only",
             "note": "Changes can be saved only where the server allows them: the local development setup "
                     "(Firebase emulators) or an approved staging setup. Production is read-only here."},
            {"name": "Student announcements", "state": "available",
             "note": "Published announcements are shown to signed-in students: the three latest on the student "
                     "dashboard and all of them on the Announcements page. Drafts and archived announcements are "
                     "never shown."},
        ],
    }


# ------------------------------------------------------------------------------------------------ announcements
def _clean(title: Any, body: Any) -> Dict[str, str]:
    errors = []
    title_text = " ".join(title.split()) if isinstance(title, str) else ""
    body_text = body.strip() if isinstance(body, str) else ""
    if not MIN_TITLE <= len(title_text) <= MAX_TITLE:
        errors.append(f"title: must be {MIN_TITLE} to {MAX_TITLE} characters")
    if not 1 <= len(body_text) <= MAX_BODY:
        errors.append(f"body: must be 1 to {MAX_BODY} characters")
    if errors:
        raise _error(admin.VALIDATION_FAILED, errors)
    return {"title": title_text, "body": body_text}


def _view(snapshot: Any) -> Dict[str, Any]:
    data = snapshot.to_dict() or {}
    return {
        "announcement_id": snapshot.id,
        "title": data.get("title") if isinstance(data.get("title"), str) else "",
        "body": data.get("body") if isinstance(data.get("body"), str) else "",
        "status": data.get("status") if data.get("status") in STATUSES else "draft",
        "revision": data.get("revision") if type(data.get("revision")) is int else None,
        "created_at": admin._iso(data.get("created_at")),
        "updated_at": admin._iso(data.get("updated_at")),
        "published_at": admin._iso(data.get("published_at")),
        "version": admin.version_token(snapshot),
    }


def _stream_all() -> List[Any]:
    try:
        return list(_collection(ANNOUNCEMENTS_COLLECTION).stream())
    except admin.ProgramAdminError:
        raise
    except Exception as exc:
        raise admin._unavailable("announcement read", exc) from None


def list_announcements(status: Optional[str] = None) -> List[Dict[str, Any]]:
    items = [_view(s) for s in _stream_all()]
    if status:
        items = [i for i in items if i["status"] == status]
    items.sort(key=lambda i: (i["updated_at"] or ""), reverse=True)
    return items


def announcement_counts() -> Dict[str, int]:
    items = list_announcements()
    return {status: sum(1 for i in items if i["status"] == status) for status in STATUSES}


def published_announcements_page(offset: int = 0, limit: int = MAX_PUBLIC) -> Dict[str, Any]:
    """Public: published announcements only (never drafts or archived ones), public fields only, newest first with a
    deterministic order (publication time descending, then announcement ID), one page at a time (M5-2). The data model
    has no audience or scheduling fields: every published announcement is for every student."""
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= MAX_PUBLIC:
        raise _error(admin.VALIDATION_FAILED, [f"offset must be 0 or more and limit from 1 to {MAX_PUBLIC}"])
    items = sorted(list_announcements("published"), key=lambda i: i["announcement_id"])
    items.sort(key=lambda i: (i["published_at"] or ""), reverse=True)     # stable: ties keep the ID order
    page = items[offset:offset + limit]
    next_offset = offset + limit if offset + limit < len(items) else None
    return {"items": [{"announcement_id": i["announcement_id"], "title": i["title"], "body": i["body"],
                       "published_at": i["published_at"]} for i in page],
            "total": len(items), "next_offset": next_offset}


def published_announcements() -> List[Dict[str, Any]]:
    """Public: the first page of published announcements (see published_announcements_page)."""
    return published_announcements_page(0, MAX_PUBLIC)["items"]


def _snapshot(announcement_id: str) -> Any:
    try:
        snapshot = _collection(ANNOUNCEMENTS_COLLECTION).document(announcement_id).get()
    except admin.ProgramAdminError:
        raise
    except Exception as exc:
        raise admin._unavailable("announcement read", exc) from None
    if not getattr(snapshot, "exists", False):
        raise _error(ANNOUNCEMENT_NOT_FOUND)
    return snapshot


def _commit_with_audit(db, batch, operation: str, announcement_id: str, actor_uid: str, before: Dict[str, Any],
                       after: Dict[str, Any]) -> str:
    operation_id = uuid.uuid4().hex
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    audit = {"operationId": operation_id, "announcementId": announcement_id, "operation": operation,
             "actorUid": actor_uid, "changedFields": changed,
             "before": {k: before.get(k) for k in changed}, "after": {k: after.get(k) for k in changed}}
    if storage.document_issues(audit, operation_id, ANNOUNCEMENT_AUDIT_COLLECTION):
        raise _error(admin.VALIDATION_FAILED, ["audit record: not storable"])
    batch.create(db.collection(ANNOUNCEMENT_AUDIT_COLLECTION).document(operation_id),
                 {**audit, "recordedAt": SERVER_TIMESTAMP})
    try:
        batch.commit(retry=None, timeout=admin.WRITE_TIMEOUT_SECONDS)
    except (google_exceptions.FailedPrecondition, google_exceptions.Aborted):
        raise _error(admin.PROGRAM_CHANGED) from None
    except Exception as exc:
        logger.error("Announcement %s %s outcome unknown: %s", announcement_id, operation, type(exc).__name__)
        raise _error(admin.WRITE_OUTCOME_UNKNOWN) from None
    logger.info("Announcement %s %s (operation_id=%s)", announcement_id, operation, operation_id)
    return operation_id


def create_announcement(actor_uid: str, title: Any, body: Any) -> Dict[str, str]:
    content = _clean(title, body)
    announcement_id = uuid.uuid4().hex
    db = repository._get_db()
    batch = db.batch()
    batch.create(db.collection(ANNOUNCEMENTS_COLLECTION).document(announcement_id),
                 {**content, "status": "draft", "revision": 1, "created_at": SERVER_TIMESTAMP,
                  "updated_at": SERVER_TIMESTAMP, "published_at": None})
    operation_id = _commit_with_audit(db, batch, "create", announcement_id, actor_uid, {},
                                      {**content, "status": "draft"})
    return {"announcement_id": announcement_id, "operation_id": operation_id}


def _update(announcement_id: str, expected_version: Any, actor_uid: str, operation: str, build) -> str:
    snapshot = _snapshot(announcement_id)
    if not isinstance(expected_version, str) or expected_version != admin.version_token(snapshot):
        raise _error(admin.PROGRAM_CHANGED)
    current = snapshot.to_dict() or {}
    changes = build(current)
    before = {k: current.get(k) for k in ("title", "body", "status")}
    after = {**before, **{k: v for k, v in changes.items() if k in before}}
    if before == after:
        raise _error(admin.NO_CHANGES)
    revision = current.get("revision") if type(current.get("revision")) is int else 0
    db = repository._get_db()
    batch = db.batch()
    batch.update(db.collection(ANNOUNCEMENTS_COLLECTION).document(announcement_id),
                 {**changes, "revision": revision + 1, "updated_at": SERVER_TIMESTAMP},
                 option=db.write_option(last_update_time=snapshot.update_time))
    return _commit_with_audit(db, batch, operation, announcement_id, actor_uid, before, after)


def update_announcement(announcement_id: str, expected_version: Any, actor_uid: str, title: Any, body: Any) -> str:
    def build(current):
        if current.get("status") == "archived":
            raise _error(admin.OPERATION_BLOCKED, ["Restore an archived announcement before editing it."])
        return _clean(title, body)
    return _update(announcement_id, expected_version, actor_uid, "update", build)


def change_status(announcement_id: str, expected_version: Any, actor_uid: str, action: str) -> str:
    if action not in TRANSITIONS:
        raise _error(admin.VALIDATION_FAILED, ["action: unknown"])
    allowed_from, target = TRANSITIONS[action]
    allowed_from = allowed_from if isinstance(allowed_from, tuple) else (allowed_from,)

    def build(current):
        if current.get("status") not in allowed_from:
            raise _error(admin.OPERATION_BLOCKED, [f"Only a {' or '.join(allowed_from)} announcement can be "
                                                   f"{PAST_TENSE[action]}."])
        changes: Dict[str, Any] = {"status": target}
        if action == "publish":
            changes["published_at"] = SERVER_TIMESTAMP
        return changes
    return _update(announcement_id, expected_version, actor_uid, action, build)
