# backend/services/legacy_records.py
"""
Legacy student-record compatibility (M6-2). Pure classification plus the one place that preserves a legacy record
before a current workflow would replace it.

The production inspection (M6-1, docs/PROJECT_STATUS.md section 8 AW) found records written before the current
server-owned workflows:
  * assessment_sessions documents of the pre-Student-Batch-2 schema (auto IDs, a `uid` field, no `schemaVersion`,
    stored `answer_index`, Gemini-generated);
  * browser-written ai_assessments/{uid} records (`isDemoMode`, client `isCorrect` flags), some orphaned;
  * results/{uid} records with only the legacy fields (self-asserted `verified` / OCR labels, no academicProfile).

Rules enforced here and by the callers:
  * Only a session that passes `is_current_session` (explicit schema version, the verified uid as both document ID and
    `uid`, a well-formed session ID, a known status, provider provenance and, where its content is used, a complete
    question set) is ever resumed, submitted, scored, shown, counted or used as recommendation evidence. Everything
    else is LEGACY: never a current in-progress or completed assessment, never evidence.
  * An ai_assessments record is a backend MIRROR only when it carries the mirror provenance written since M6-2
    (`source`, `sessionId`, `schemaVersion`, `userId` = document ID). Anything else is a legacy, unverified record.
  * A legacy record is never silently destroyed: before a current workflow replaces the document that holds it
    (a new assessment session at assessment_sessions/{uid}, the server mirror at ai_assessments/{uid}, or a
    reconfirmed academic profile replacing the legacy results fields), the original is copied verbatim into
    legacy_archive/{uid} IN THE SAME ATOMIC BATCH, guarded by update-time preconditions on both documents.

legacy_archive/{uid} (backend only; firestore.rules deny every browser access through the catch-all rule; removed by
the account-deletion batch together with the other student documents):
    schemaVersion 1, uid, createdAt, updatedAt,
    records [{kind ('assessment_session' | 'ai_assessment' | 'results'), sourceCollection, sourceDocumentId,
              sourceUpdateTime (RFC 3339 or null), archivedAt, reason, data (the original fields, verbatim)}]
At most MAX_ARCHIVED_RECORDS records per student AND at most MAX_ARCHIVE_BYTES (estimated Firestore storage size, well
below the 1 MiB document limit); beyond either the replacing workflow is refused (never truncated) and the original
stays in place. A commit that Firestore would reject for size is therefore refused before it is sent.
Archived records are history only: no recommendation, preparation plan or score reads them.
"""
import datetime
import re
from typing import Any, Dict, List, Optional, Sequence

SESSIONS_COLLECTION = "assessment_sessions"
MIRROR_COLLECTION = "ai_assessments"
RESULTS_COLLECTION = "results"
ARCHIVE_COLLECTION = "legacy_archive"
ARCHIVE_SCHEMA_VERSION = 1
MAX_ARCHIVED_RECORDS = 40
# Firestore's maximum document size is 1,048,576 bytes. The estimate below follows Firestore's published storage-size
# rules; the margin covers any rounding in it (M6-2 completion review).
FIRESTORE_MAX_DOCUMENT_BYTES = 1_048_576
MAX_ARCHIVE_BYTES = 900_000

SESSION_SCHEMA_VERSION = 1
SESSION_STATUSES = ("in_progress", "submitted")
SESSION_ID_RE = re.compile(r"[A-Za-z0-9_-]{16,64}")
QUESTION_COUNT = 10
OPTION_COUNT = 4
QUESTION_KEYS = ("field", "skill", "mqf_domain", "question", "options", "correct_index")
# The fields a dashboard or summary needs to classify a session without reading its content.
SESSION_CLASSIFICATION_FIELDS = ("schemaVersion", "uid", "sessionId", "status", "provider", "demonstration")

MIRROR_SOURCE = "assessment_session"
MIRROR_SCHEMA_VERSION = 1
MIRROR_CLASSIFICATION_FIELDS = ("source", "sessionId", "schemaVersion", "userId")

KIND_SESSION = "assessment_session"
KIND_AI_ASSESSMENT = "ai_assessment"
KIND_RESULTS = "results"
KINDS = (KIND_SESSION, KIND_AI_ASSESSMENT, KIND_RESULTS)
# The legacy results fields a reconfirmed academic profile replaces (archived first).
LEGACY_RESULTS_FIELDS = ("userId", "email", "results", "status", "recordType", "verificationMethod", "updatedAt")

ARCHIVE_INVALID = "LEGACY_ARCHIVE_INVALID"
ARCHIVE_FULL = "LEGACY_ARCHIVE_FULL"


class LegacyArchiveError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ------------------------------------------------------------------------------------------------ classification
def _questions_complete(questions: Any) -> bool:
    if not isinstance(questions, list) or len(questions) != QUESTION_COUNT:
        return False
    for question in questions:
        if not isinstance(question, dict) or any(key not in question for key in QUESTION_KEYS):
            return False
        options, correct = question["options"], question["correct_index"]
        if not isinstance(options, list) or len(options) != OPTION_COUNT or type(correct) is not int \
                or not 0 <= correct < OPTION_COUNT:
            return False
    return True


def is_current_session(doc_id: Any, data: Any, *, require_questions: bool = True) -> bool:
    """A server-owned session of the current schema (Student Batch 2+). Pass require_questions=False only when the
    content is not used (counting with a field mask)."""
    if not isinstance(doc_id, str) or not isinstance(data, dict):
        return False
    version = data.get("schemaVersion")
    if type(version) is not int or version != SESSION_SCHEMA_VERSION:
        return False
    if data.get("uid") != doc_id:
        return False
    session_id = data.get("sessionId")
    if not isinstance(session_id, str) or not SESSION_ID_RE.fullmatch(session_id):
        return False
    if data.get("status") not in SESSION_STATUSES:
        return False
    if not isinstance(data.get("provider"), str) or not data["provider"] or type(data.get("demonstration")) is not bool:
        return False
    return _questions_complete(data.get("questions")) if require_questions else True


def is_session_mirror(doc_id: Any, data: Any) -> bool:
    """An ai_assessments record written by the backend from a current session (M6-2 provenance)."""
    return (isinstance(doc_id, str) and isinstance(data, dict) and data.get("source") == MIRROR_SOURCE
            and type(data.get("schemaVersion")) is int and data.get("schemaVersion") == MIRROR_SCHEMA_VERSION
            and isinstance(data.get("sessionId"), str) and SESSION_ID_RE.fullmatch(data["sessionId"]) is not None
            and data.get("userId") == doc_id)


def has_legacy_results(data: Any) -> bool:
    """results/{uid} still holding legacy fields that no confirmed academic profile has replaced."""
    return (isinstance(data, dict) and not isinstance(data.get("academicProfile"), dict)
            and any(name in data for name in ("results", "status", "recordType", "verificationMethod")))


# ------------------------------------------------------------------------------------------------ archive
def _rfc3339(value: Any) -> Optional[str]:
    rfc = getattr(value, "rfc3339", None)
    if callable(rfc):
        return rfc()
    if isinstance(value, datetime.datetime):
        return value.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    return None


def archive_entry(kind: str, collection: str, doc_id: str, update_time: Any, data: Dict[str, Any], reason: str,
                  now: datetime.datetime) -> Dict[str, Any]:
    if kind not in KINDS:
        raise ValueError("unknown legacy record kind")
    return {"kind": kind, "sourceCollection": collection, "sourceDocumentId": doc_id,
            "sourceUpdateTime": _rfc3339(update_time), "archivedAt": now, "reason": reason, "data": dict(data)}


def validate_archive(uid: str, data: Any) -> List[Dict[str, Any]]:
    """The archived records of an existing legacy_archive/{uid} document. Raises LegacyArchiveError(ARCHIVE_INVALID)
    for anything unexpected: an archive that cannot be understood is never extended or replaced."""
    if not isinstance(data, dict) or type(data.get("schemaVersion")) is not int \
            or data.get("schemaVersion") != ARCHIVE_SCHEMA_VERSION or data.get("uid") != uid \
            or not isinstance(data.get("records"), list) \
            or not all(isinstance(r, dict) and r.get("kind") in KINDS for r in data["records"]):
        raise LegacyArchiveError(ARCHIVE_INVALID)
    return list(data["records"])


def _string_size(value: str) -> int:
    return len(value.encode("utf-8")) + 1


def _value_size(value: Any) -> int:
    """Storage size of one Firestore value (https://firebase.google.com/docs/firestore/storage-size)."""
    if value is None or isinstance(value, bool):
        return 1
    if isinstance(value, (int, float, datetime.datetime)):
        return 8
    if isinstance(value, str):
        return _string_size(value)
    if isinstance(value, (bytes, bytearray)):
        return len(value)
    if isinstance(value, dict):
        return sum(_string_size(str(key)) + _value_size(item) for key, item in value.items())
    if isinstance(value, (list, tuple)):
        return sum(_value_size(item) for item in value)
    return _string_size(str(value)) + 16      # references, geo points, sentinels: a conservative over-estimate


def estimated_document_size(collection: str, doc_id: str, data: Dict[str, Any]) -> int:
    """Estimated stored size of `collection/doc_id` holding `data`: name + fields + 32 bytes."""
    return _string_size(collection) + _string_size(doc_id) + 16 + _value_size(data) + 32


def queue_archive(db: Any, batch: Any, uid: str, archive_snapshot: Any, entries: Sequence[Dict[str, Any]],
                  now: datetime.datetime) -> None:
    """Adds the archive write to `batch`: create-only when no archive exists, otherwise an append guarded by the
    archive's update time. The caller's batch also carries the precondition on the document being replaced, so the
    original and its archived copy can never diverge."""
    if not entries:
        return
    ref = db.collection(ARCHIVE_COLLECTION).document(uid)
    if getattr(archive_snapshot, "exists", False):
        records = validate_archive(uid, archive_snapshot.to_dict())
        if len(records) + len(entries) > MAX_ARCHIVED_RECORDS:
            raise LegacyArchiveError(ARCHIVE_FULL)
        _check_size(uid, {**archive_snapshot.to_dict(), "records": records + list(entries), "updatedAt": now})
        batch.update(ref, {"records": records + list(entries), "updatedAt": now},
                     option=db.write_option(last_update_time=archive_snapshot.update_time))
    else:
        if len(entries) > MAX_ARCHIVED_RECORDS:
            raise LegacyArchiveError(ARCHIVE_FULL)
        document = {"schemaVersion": ARCHIVE_SCHEMA_VERSION, "uid": uid, "records": list(entries),
                    "createdAt": now, "updatedAt": now}
        _check_size(uid, document)
        batch.create(ref, document)


def _check_size(uid: str, document: Dict[str, Any]) -> None:
    if estimated_document_size(ARCHIVE_COLLECTION, uid, document) > MAX_ARCHIVE_BYTES:
        raise LegacyArchiveError(ARCHIVE_FULL)


def archive_counts(uid: str, data: Any) -> Dict[str, int]:
    """Archived records by kind (0 for an unreadable archive is never returned: it raises)."""
    counts = {kind: 0 for kind in KINDS}
    for record in validate_archive(uid, data):
        counts[record["kind"]] += 1
    return counts
