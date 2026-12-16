# backend/services/program_draft_service.py
"""
Programme drafts (Admin Batch 2): create and edit validated new-programme records WITHOUT publishing them.

Storage decision (every programme reader was inspected first):
  * `programs` cannot hold drafts: firestore.rules make it publicly readable, and AllPrograms.jsx / Dashboard.jsx read
    it directly in the browser (no status filter), besides the repository, the live recommender and the scripts.
  * Drafts therefore live in `programme_drafts/{program_id}`, which the catch-all rule denies to every browser client
    and which no public API, recommender, RAG or ChromaDB code reads. Only this module and the admin routes use it.

Draft document:
  program_id, record (the 18 programme fields + the 2027 catalogue metadata, exactly), eligibility (schema v1 or
  null), draft_status ('draft' | 'withdrawn'), revision, created_at, updated_at. No administrator uid is stored here;
  actors are recorded in programme_audit, in the same atomic batch as each change.

Programme-code uniqueness is ATOMIC (Admin Batch 3): every live draft holds `programme_code_claims/{code}`
({code, draft_id, active}). The claim is created (or re-activated with an update-time precondition) in the SAME batch
as the draft write and its audit record, so of two concurrent requests for one code exactly one commits; the other
batch fails as a whole and leaves no draft, claim or audit record. Withdrawing a draft or changing its code releases
the claim in the same batch. Codes of existing programmes are checked by reading `programs` (they are not editable).

Rules: stable IDs (the draft ID is the future programme ID and never changes); the ID must not exist in `programs`
or as another draft; the programme code must be unique across programmes and live drafts; the record must pass the
programme contract (normalize_program) and the storage checks; alternatives must be existing active programmes;
eligibility uses the same validation, verification, applicability and provenance guards as programme edits;
optimistic concurrency with update-time preconditions; withdrawal instead of deletion.

CONTROLLED PUBLICATION (M5-2). The original blocker (the legacy recommender could not exclude a new programme) is gone
since Student Batch 3. publish_draft() creates programs/{draft_id} from a live draft, in ONE atomic batch with the
draft's transition to 'published' (update-time precondition) and two audit records, only when:
  * the caller confirms the exact programme ID and programme code (explicit confirmation);
  * the record passes the full programme contract and the draft validation (required fields, institute, level,
    category, intake tokens, catalogue source document and date, active alternative pathways, unique code);
  * structured eligibility rules exist, are valid, and are VERIFIED or PROVISIONAL with their sources (unverified,
    incomplete, conflicting or no-SPM-pathway rules stay blocked: they need source verification first);
  * no programme with that ID exists (the create fails atomically if one appears meanwhile);
  * the ID and code are not protected (T101 stays refused; MIMET-2 / R03-R04 are existing programmes and are never
    affected by publication).
The published programme is immediately visible to the student catalogue, recommendations, preparation plans and
assessment retrieval (all read Firestore). The route is a write route: emulator mode, or staging when the
admin_catalogue_writes capability is listed; never production (core/environment_policy.py). `publish_readiness`
reports every blocker. T101 (its ID
and code) is refused here: its record stays the protected T101 draft file, which is not for import.
"""
import copy
import logging
import uuid
from typing import Any, Dict, List, Optional

from google.api_core import exceptions as google_exceptions
from google.cloud.firestore import SERVER_TIMESTAMP

from services import eligibility_schema as schema
from services import firestore_storage as storage
from services import program_admin_service as admin
from services import program_repository as repository

logger = logging.getLogger(__name__)

DRAFTS_COLLECTION = "programme_drafts"
STATUS_DRAFT = "draft"
STATUS_WITHDRAWN = "withdrawn"
STATUS_PUBLISHED = "published"
DRAFT_STATUSES = (STATUS_DRAFT, STATUS_WITHDRAWN, STATUS_PUBLISHED)
PUBLISHABLE_RULE_STATES = schema.POSITIVE_CLAIM_STATES          # verified or provisional rules with their sources
RECORD_FIELDS = repository.PROGRAM_FIELDS + repository.CATALOGUE_FIELDS
PROTECTED_IDS = ("unikl_mestech_diploma_nursing",)          # T101: protected; never created here
PROTECTED_CODES = ("T101",)

DRAFT_EXISTS = "DRAFT_EXISTS"
DRAFT_NOT_FOUND = "DRAFT_NOT_FOUND"
CODE_IN_USE = "PROGRAMME_CODE_IN_USE"
CLAIMS_COLLECTION = "programme_code_claims"
CONFIRMATION_MISMATCH = "PUBLICATION_CONFIRMATION_MISMATCH"
PUBLICATION_NOTICE = ("Publishing creates the programme immediately: it appears in the student catalogue, recommendations, "
                      "preparation plans and assessment questions. It cannot be undone by withdrawing the draft (archive "
                      "the programme instead).")


def _error(code: str, reasons: Optional[List[str]] = None) -> admin.ProgramAdminError:
    return admin.ProgramAdminError(code, reasons)


def _db():
    try:
        return repository._get_db()
    except Exception as exc:
        raise admin._unavailable("draft store", exc) from None


def _drafts():
    return _db().collection(DRAFTS_COLLECTION)


def _stream(collection_name: str) -> List[Any]:
    try:
        return list(_db().collection(collection_name).stream())
    except admin.ProgramAdminError:
        raise
    except Exception as exc:
        raise admin._unavailable("draft read", exc) from None


def _draft_snapshot(draft_id: str) -> Any:
    if not repository.is_valid_program_id(draft_id):
        raise _error(DRAFT_NOT_FOUND)
    try:
        snapshot = _drafts().document(draft_id).get()
    except admin.ProgramAdminError:
        raise
    except Exception as exc:
        raise admin._unavailable("draft read", exc) from None
    if not getattr(snapshot, "exists", False):
        raise _error(DRAFT_NOT_FOUND)
    return snapshot


# ------------------------------------------------------------------------------------------------ validation
def _clean_record(record: Any) -> Dict[str, Any]:
    """Trimmed text values; exactly the record fields (unknown and missing fields are reported)."""
    if not isinstance(record, dict):
        raise _error(admin.VALIDATION_FAILED, ["record: must be an object"])
    errors = []
    unknown = sorted(set(record) - set(RECORD_FIELDS))
    missing = sorted(set(RECORD_FIELDS) - set(record) - {"program_id"})
    if unknown:
        errors.append(f"record: unknown field(s) {', '.join(unknown)}")
    if missing:
        errors.append(f"record: missing field(s) {', '.join(missing)}")
    if errors:
        raise _error(admin.VALIDATION_FAILED, errors)
    cleaned = copy.deepcopy(record)
    for name, value in cleaned.items():
        if isinstance(value, str):
            cleaned[name] = value.strip()
    cleaned["preparatory_guideline"] = [
        {k: v.strip() if isinstance(v, str) else v for k, v in item.items()} if isinstance(item, dict) else item
        for item in cleaned.get("preparatory_guideline") or []]
    return cleaned


def _validate(draft_id: str, record: Dict[str, Any], programs: Dict[str, Any], drafts: Dict[str, Any]) -> List[str]:
    """Every problem of a draft record (empty when valid). `programs` / `drafts`: raw documents by ID."""
    errors: List[str] = []
    if draft_id in PROTECTED_IDS:
        errors.append("program_id: this ID belongs to a protected record (T101) that cannot be created here")
    if record.get("program_id") not in (None, draft_id):
        errors.append("program_id: must equal the draft ID")
    record["program_id"] = draft_id
    try:
        repository.normalize_program(draft_id, {**record, "status": repository.STATUS_ACTIVE})
    except repository.InvalidProgramDocument as exc:
        errors.append(str(exc))
    for name in repository.CATALOGUE_FIELDS:
        if record.get(name) in (None, "", []):
            errors.append(f"{name}: required for a new programme")
    code = record.get("programme_code")
    if code in PROTECTED_CODES:
        errors.append("programme_code: T101 is protected and cannot be created here")
    if code:
        users = sorted(f"the programme “{data.get('title') or pid}” ({pid})" for pid, data in programs.items()
                       if isinstance(data, dict) and data.get("programme_code") == code)
        users += sorted(f"the draft “{(data.get('record') or {}).get('title') or did}” ({did})"
                        for did, data in drafts.items() if did != draft_id and isinstance(data, dict)
                        and data.get("draft_status") == STATUS_DRAFT
                        and (data.get("record") or {}).get("programme_code") == code)
        if users:
            errors.append(f"programme_code: {code} is already used by {', '.join(users)}")
    tokens = admin.intake_tokens()
    intakes = record.get("application_intakes") or []
    if isinstance(intakes, list):
        unknown = [t for t in intakes if t not in tokens]
        if unknown:
            errors.append(f"application_intakes: unknown intake token(s) {', '.join(map(str, unknown))}")
    as_at = record.get("source_as_at")
    if repository._is_iso_date(as_at) and not admin._is_today_or_earlier(as_at):
        errors.append("source_as_at: cannot be in the future")
    for alternative in record.get("alternative_pathway_ids") or []:
        target = programs.get(alternative)
        if not isinstance(target, dict) or target.get("status") != repository.STATUS_ACTIVE:
            errors.append(f"alternative_pathway_ids: {alternative} is not an existing active programme")
    return errors


def _snapshots_by_id(collection_name: str) -> Dict[str, Any]:
    return {getattr(s, "id", None): (s.to_dict() or {}) for s in _stream(collection_name)}


def _readiness(record: Dict[str, Any], eligibility: Any, errors: List[str]) -> Dict[str, Any]:
    """Every reason a draft cannot be published now (allowed only when there is none)."""
    blockers = []
    summary = admin.rule_summary(eligibility)
    if eligibility is None:
        blockers.append("Structured eligibility rules must be added before this programme can be published.")
    elif summary["errors"]:
        blockers.append("The structured eligibility rules are not valid; correct them before publishing.")
    elif summary["state"] not in PUBLISHABLE_RULE_STATES:
        blockers.append(f"The eligibility rules are not established ({summary['state']}): only verified or provisional "
                        "rules with their sources can be published. Resolve unverified, incomplete or conflicting "
                        "requirements through source verification first.")
    if errors:
        blockers.append("The record does not pass validation.")
    return {"allowed": not blockers, "blockers": blockers}


# ------------------------------------------------------------------------------------------------ reads
def _view(snapshot: Any, programs: Dict[str, Any], drafts: Dict[str, Any]) -> Dict[str, Any]:
    data = snapshot.to_dict() or {}
    draft_id = snapshot.id
    record = copy.deepcopy(data.get("record") or {})
    eligibility = data.get("eligibility")
    live = data.get("draft_status") == STATUS_DRAFT
    errors = _validate(draft_id, copy.deepcopy(record), programs, drafts) if live else []
    if live and draft_id in programs:
        errors.append("program_id: a programme with this ID already exists")
    return {
        "draft_id": draft_id,
        "draft_status": data.get("draft_status") if data.get("draft_status") in DRAFT_STATUSES else STATUS_DRAFT,
        "revision": data.get("revision") if type(data.get("revision")) is int else None,
        "record": record,
        "eligibility": eligibility,
        "rules": admin.rule_summary(eligibility),
        "validation_errors": errors,
        "publish_readiness": _readiness(record, eligibility, errors) if live else
        {"allowed": False, "blockers": ["Only a live draft can be published."]},
        "published_program_id": data.get("published_program_id") if data.get("draft_status") == STATUS_PUBLISHED
        else None,
        "version": admin.version_token(snapshot),
        "created_at": admin._iso(data.get("created_at")),
        "updated_at": admin._iso(data.get("updated_at")),
    }


def list_drafts(include_withdrawn: bool = False) -> List[Dict[str, Any]]:
    programs = _snapshots_by_id(repository.PROGRAMS_COLLECTION)
    snapshots = _stream(DRAFTS_COLLECTION)
    drafts = {s.id: (s.to_dict() or {}) for s in snapshots}
    items = []
    for snapshot in snapshots:
        view = _view(snapshot, programs, drafts)
        if view["draft_status"] != STATUS_DRAFT and not include_withdrawn:     # withdrawn and published drafts
            continue
        items.append({
            "draft_id": view["draft_id"], "draft_status": view["draft_status"],
            "title": view["record"].get("title"), "level": view["record"].get("level"),
            "programme_code": view["record"].get("programme_code"), "institute": view["record"].get("institute"),
            "rule_state": view["rules"]["state"], "rules_present": view["eligibility"] is not None,
            "valid": not view["validation_errors"],
            "updated_at": view["updated_at"],
        })
    items.sort(key=lambda i: (str(i["title"] or "").casefold(), i["draft_id"]))
    return items


def get_draft(draft_id: str) -> Dict[str, Any]:
    snapshot = _draft_snapshot(draft_id)
    return _view(snapshot, _snapshots_by_id(repository.PROGRAMS_COLLECTION), _snapshots_by_id(DRAFTS_COLLECTION))


def draft_template() -> Dict[str, Any]:
    """An empty record with every field, for the creation form (values are placeholders the admin must replace)."""
    return {
        "program_id": "", "title": "", "level": "Diploma", "campuses": "", "major_category": "",
        "pathway_category": "", "specialisation": "", "min_spm_credits": 0, "min_math_grade": "NONE",
        "min_bm_grade": "NONE", "min_bi_grade": "NONE", "requires_science": False, "min_requirements_text": "",
        "short_description": "", "knowledge_context": "", "link": "", "alternative_pathway_ids": [],
        "preparatory_guideline": [], "programme_code": "", "institute": "", "application_intakes": [],
        "source_document": "", "source_as_at": "",
    }


# ------------------------------------------------------------------------------------------------ writes
def _audit(db, batch, operation: str, draft_id: str, actor_uid: str, reason: str, before: Dict[str, Any],
           after: Dict[str, Any], previous_version: Optional[str]) -> str:
    operation_id = uuid.uuid4().hex
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    audit = {
        "operationId": operation_id, "programId": draft_id, "target": "draft", "operation": operation,
        "actorUid": actor_uid, "reason": reason, "changedFields": changed,
        "before": {k: copy.deepcopy(before.get(k)) for k in changed},
        "after": {k: copy.deepcopy(after.get(k)) for k in changed},
        "statusBefore": before.get("draft_status"), "statusAfter": after.get("draft_status"),
        "ruleStateBefore": admin.rule_summary(before.get("eligibility"))["state"] if before else None,
        "ruleStateAfter": admin.rule_summary(after.get("eligibility"))["state"],
        "previousVersion": previous_version,
    }
    issues = storage.document_issues(audit, operation_id, admin.AUDIT_COLLECTION)
    if issues:
        raise _error(admin.VALIDATION_FAILED, storage.describe(issues, "audit record"))
    batch.create(db.collection(admin.AUDIT_COLLECTION).document(operation_id), {**audit, "recordedAt": SERVER_TIMESTAMP})
    return operation_id


def _claim_ref(db, code: str):
    return db.collection(CLAIMS_COLLECTION).document(code)


def _claim(db, batch, code: str, draft_id: str) -> None:
    """Queue the claim of `code` for `draft_id` (no-op if the draft already holds it). Refuses a live claim of another
    draft; the atomic create / precondition makes a concurrent claim fail the whole batch."""
    snapshot = _claim_ref(db, code).get()
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else None
    if data is None:
        batch.create(_claim_ref(db, code), {"code": code, "draft_id": draft_id, "active": True,
                                            "updated_at": SERVER_TIMESTAMP})
    elif data.get("active") is True and data.get("draft_id") != draft_id:
        holder = data.get("draft_id")
        try:
            title = ((_drafts().document(holder).get().to_dict() or {}).get("record") or {}).get("title")
        except Exception:
            title = None
        raise _error(CODE_IN_USE, [f"programme_code: {code} is already used by the draft “{title or holder}” ({holder})"])
    elif data.get("active") is not True:
        batch.update(_claim_ref(db, code), {"draft_id": draft_id, "active": True, "updated_at": SERVER_TIMESTAMP},
                     option=db.write_option(last_update_time=snapshot.update_time))


def _release(db, batch, code: Optional[str], draft_id: str) -> None:
    """Queue the release of the draft's claim on `code` (nothing to release for a claim held by another draft)."""
    if not code:
        return
    snapshot = _claim_ref(db, code).get()
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else None
    if data and data.get("active") is True and data.get("draft_id") == draft_id:
        batch.update(_claim_ref(db, code), {"active": False, "updated_at": SERVER_TIMESTAMP},
                     option=db.write_option(last_update_time=snapshot.update_time))


def _commit(batch, label: str, draft_id: str, previous_version: Optional[str] = None) -> None:
    """Commit atomically. A rejected batch wrote nothing; the cause is diagnosed by re-reading the draft."""
    try:
        batch.commit(retry=None, timeout=admin.WRITE_TIMEOUT_SECONDS)
        return
    except (google_exceptions.AlreadyExists, google_exceptions.Conflict, google_exceptions.FailedPrecondition,
            google_exceptions.Aborted):
        pass
    except Exception as exc:
        logger.error("Draft %s %s outcome unknown: %s", draft_id, label, type(exc).__name__)
        raise _error(admin.WRITE_OUTCOME_UNKNOWN) from None
    try:
        current = _drafts().document(draft_id).get()
    except Exception:
        raise _error(admin.PROGRAM_CHANGED) from None
    if previous_version is None:                     # creating: the ID or the code was taken concurrently
        raise _error(DRAFT_EXISTS if getattr(current, "exists", False) else CODE_IN_USE,
                     [] if getattr(current, "exists", False) else
                     ["programme_code: claimed by another draft at the same time; nothing was saved"])
    if admin.version_token(current) != previous_version:
        raise _error(admin.PROGRAM_CHANGED)
    raise _error(CODE_IN_USE, ["programme_code: claimed by another draft at the same time; nothing was saved"])


def _prepare_document(draft_id: str, record: Any, eligibility: Any, existing: Optional[Dict[str, Any]],
                      programs: Dict[str, Any], drafts: Dict[str, Any]) -> Dict[str, Any]:
    cleaned = _clean_record(record)
    errors = _validate(draft_id, cleaned, programs, drafts)
    if errors:
        raise _error(admin.VALIDATION_FAILED, errors)
    stored_eligibility = (existing or {}).get("eligibility")
    if eligibility is not None:
        candidate, blocked = None, []
        try:
            candidate, blocked = admin._eligibility_candidate({"eligibility": stored_eligibility}, eligibility, True)
        except admin.ProgramAdminError as exc:
            if exc.code != admin.NO_CHANGES:
                raise
            candidate = stored_eligibility                    # unchanged rules
        if blocked:
            raise _error(admin.OPERATION_BLOCKED, blocked)
        stored_eligibility = candidate
    document = {"program_id": draft_id, "record": cleaned, "eligibility": stored_eligibility,
                "draft_status": STATUS_DRAFT}
    issues = storage.document_issues(document, draft_id, DRAFTS_COLLECTION)
    if issues:
        raise _error(admin.VALIDATION_FAILED, storage.describe(issues, draft_id))
    return document


def create_draft(actor_uid: str, draft_id: Any, record: Any, eligibility: Any, reason: Any) -> str:
    text = admin._check_reason(reason)
    if not repository.is_valid_program_id(draft_id):
        raise _error(admin.VALIDATION_FAILED, ["program_id: must be a lowercase ID such as unikl_miit_diploma_x"])
    programs = _snapshots_by_id(repository.PROGRAMS_COLLECTION)
    drafts = _snapshots_by_id(DRAFTS_COLLECTION)
    if draft_id in programs:
        raise _error(admin.VALIDATION_FAILED, ["program_id: a programme with this ID already exists"])
    if draft_id in drafts:
        raise _error(DRAFT_EXISTS)
    document = _prepare_document(draft_id, record, eligibility, None, programs, drafts)
    db = _db()
    try:
        batch = db.batch()
        _claim(db, batch, document["record"]["programme_code"], draft_id)
        batch.create(db.collection(DRAFTS_COLLECTION).document(draft_id),
                     {**document, "revision": 1, "created_at": SERVER_TIMESTAMP, "updated_at": SERVER_TIMESTAMP})
        operation_id = _audit(db, batch, "create_draft", draft_id, actor_uid, text, {}, document, None)
    except admin.ProgramAdminError:
        raise
    except Exception as exc:
        raise admin._unavailable("draft write preparation", exc) from None
    _commit(batch, "create", draft_id, None)
    logger.info("Draft %s created (operation_id=%s)", draft_id, operation_id)
    return operation_id


def _write_existing(draft_id: str, expected_version: Any, actor_uid: str, reason: Any, operation: str,
                    build) -> str:
    text = admin._check_reason(reason)
    snapshot = _draft_snapshot(draft_id)
    if not isinstance(expected_version, str) or expected_version != admin.version_token(snapshot):
        raise _error(admin.PROGRAM_CHANGED)
    current = snapshot.to_dict() or {}
    if current.get("draft_status") != STATUS_DRAFT:
        raise _error(admin.OPERATION_BLOCKED, ["Only a live draft can be changed (it was withdrawn or published)."])
    updates = build(current)
    before = {k: current.get(k) for k in ("record", "eligibility", "draft_status")}
    after = {**before, **updates}
    if after == before:
        raise _error(admin.NO_CHANGES)
    db = _db()
    try:
        batch = db.batch()
        revision = current.get("revision") if type(current.get("revision")) is int else 0
        old_code = (current.get("record") or {}).get("programme_code")
        if updates.get("draft_status") == STATUS_WITHDRAWN:
            _release(db, batch, old_code, draft_id)
        elif "record" in updates:
            new_code = updates["record"].get("programme_code")
            _claim(db, batch, new_code, draft_id)
            if new_code != old_code:
                _release(db, batch, old_code, draft_id)
        batch.update(db.collection(DRAFTS_COLLECTION).document(draft_id),
                     {**updates, "revision": revision + 1, "updated_at": SERVER_TIMESTAMP},
                     option=db.write_option(last_update_time=snapshot.update_time))
        operation_id = _audit(db, batch, operation, draft_id, actor_uid, text, before, after,
                              admin.version_token(snapshot))
    except admin.ProgramAdminError:
        raise
    except Exception as exc:
        raise admin._unavailable("draft write preparation", exc) from None
    _commit(batch, operation, draft_id, admin.version_token(snapshot))
    logger.info("Draft %s %s (operation_id=%s)", draft_id, operation, operation_id)
    return operation_id


def update_draft(draft_id: str, expected_version: Any, actor_uid: str, reason: Any, record: Any,
                 eligibility: Any) -> str:
    def build(current: Dict[str, Any]) -> Dict[str, Any]:
        programs = _snapshots_by_id(repository.PROGRAMS_COLLECTION)
        drafts = _snapshots_by_id(DRAFTS_COLLECTION)
        document = _prepare_document(draft_id, record, eligibility, current, programs, drafts)
        return {"record": document["record"], "eligibility": document["eligibility"]}
    return _write_existing(draft_id, expected_version, actor_uid, reason, "update_draft", build)


def withdraw_draft(draft_id: str, expected_version: Any, actor_uid: str, reason: Any) -> str:
    return _write_existing(draft_id, expected_version, actor_uid, reason, "withdraw_draft",
                           lambda current: {"draft_status": STATUS_WITHDRAWN})


def publish_draft(draft_id: str, expected_version: Any, actor_uid: str, reason: Any, confirm_program_id: Any,
                  confirm_programme_code: Any) -> str:
    """Controlled publication (see the module docstring). Returns the operation ID of the programme audit record."""
    text = admin._check_reason(reason)
    snapshot = _draft_snapshot(draft_id)
    version = admin.version_token(snapshot)
    if not isinstance(expected_version, str) or expected_version != version:
        raise _error(admin.PROGRAM_CHANGED)
    current = snapshot.to_dict() or {}
    if current.get("draft_status") != STATUS_DRAFT:
        raise _error(admin.OPERATION_BLOCKED, ["Only a live draft can be published."])
    record = copy.deepcopy(current.get("record") or {})
    eligibility = copy.deepcopy(current.get("eligibility"))
    if confirm_program_id != draft_id or confirm_programme_code != record.get("programme_code"):
        raise _error(CONFIRMATION_MISMATCH, ["Type the programme ID and programme code exactly to confirm publication."])
    programs = _snapshots_by_id(repository.PROGRAMS_COLLECTION)
    drafts = _snapshots_by_id(DRAFTS_COLLECTION)
    errors = _validate(draft_id, record, programs, drafts)
    if draft_id in programs:
        errors.append("program_id: a programme with this ID already exists")
    readiness = _readiness(record, eligibility, errors)
    if not readiness["allowed"]:
        raise _error(admin.OPERATION_BLOCKED, readiness["blockers"] + errors)
    programme = {**record, "program_id": draft_id, "status": repository.STATUS_ACTIVE, "eligibility": eligibility}
    try:
        repository.normalize_program(draft_id, programme, include_eligibility=True)
    except repository.InvalidProgramDocument as exc:
        raise _error(admin.VALIDATION_FAILED, [str(exc)]) from None
    issues = storage.document_issues(programme, draft_id, repository.PROGRAMS_COLLECTION)
    if issues:
        raise _error(admin.VALIDATION_FAILED, storage.describe(issues, draft_id))
    rule_state = admin.rule_summary(eligibility)["state"]
    db = _db()
    try:
        batch = db.batch()
        batch.create(db.collection(repository.PROGRAMS_COLLECTION).document(draft_id),
                     {**programme, "created_at": SERVER_TIMESTAMP, "updated_at": SERVER_TIMESTAMP})
        revision = current.get("revision") if type(current.get("revision")) is int else 0
        batch.update(db.collection(DRAFTS_COLLECTION).document(draft_id),
                     {"draft_status": STATUS_PUBLISHED, "published_program_id": draft_id, "revision": revision + 1,
                      "updated_at": SERVER_TIMESTAMP},
                     option=db.write_option(last_update_time=snapshot.update_time))
        before = {k: current.get(k) for k in ("record", "eligibility", "draft_status")}
        _audit(db, batch, "publish_draft", draft_id, actor_uid, text, before,
               {**before, "draft_status": STATUS_PUBLISHED}, version)
        operation_id = uuid.uuid4().hex
        audit = {"operationId": operation_id, "programId": draft_id, "target": "programme", "operation": "publish",
                 "actorUid": actor_uid, "reason": text, "changedFields": ["status"], "before": {"status": None},
                 "after": {"status": repository.STATUS_ACTIVE}, "statusBefore": None,
                 "statusAfter": repository.STATUS_ACTIVE, "ruleStateBefore": None, "ruleStateAfter": rule_state,
                 "previousVersion": None}
        audit_issues = storage.document_issues(audit, operation_id, admin.AUDIT_COLLECTION)
        if audit_issues:
            raise _error(admin.VALIDATION_FAILED, storage.describe(audit_issues, "audit record"))
        batch.create(db.collection(admin.AUDIT_COLLECTION).document(operation_id),
                     {**audit, "recordedAt": SERVER_TIMESTAMP})
    except admin.ProgramAdminError:
        raise
    except Exception as exc:
        raise admin._unavailable("publication preparation", exc) from None
    try:
        batch.commit(retry=None, timeout=admin.WRITE_TIMEOUT_SECONDS)
    except (google_exceptions.AlreadyExists, google_exceptions.Conflict, google_exceptions.FailedPrecondition,
            google_exceptions.Aborted):
        # Nothing was written. Diagnose: a programme with the ID appeared, or the draft changed meanwhile.
        try:
            exists = getattr(db.collection(repository.PROGRAMS_COLLECTION).document(draft_id).get(), "exists", False)
        except Exception:
            exists = False
        if exists:
            raise _error(admin.VALIDATION_FAILED, ["program_id: a programme with this ID was created meanwhile; "
                                                   "nothing was published"]) from None
        raise _error(admin.PROGRAM_CHANGED) from None
    except Exception as exc:
        logger.error("Draft %s publication outcome unknown: %s", draft_id, type(exc).__name__)
        raise _error(admin.WRITE_OUTCOME_UNKNOWN) from None
    logger.info("Draft %s published as an active programme (operation_id=%s)", draft_id, operation_id)
    return operation_id


def check_draft_eligibility(draft_id: Optional[str], proposed: Any) -> Dict[str, Any]:
    """Dry run for a draft's rules (a new draft when draft_id is None). Drafts are never public, so no positive-claim
    acknowledgement is needed; every other guard is the programme one. Writes nothing."""
    stored = None
    if draft_id is not None:
        stored = (_draft_snapshot(draft_id).to_dict() or {}).get("eligibility")
    return admin.check_result({"eligibility": stored}, proposed, True)


def draft_titles() -> Dict[str, str]:
    """Draft ID -> title (withdrawn drafts included), for change-history display only."""
    return {s.id: ((s.to_dict() or {}).get("record") or {}).get("title") or s.id for s in _stream(DRAFTS_COLLECTION)}
