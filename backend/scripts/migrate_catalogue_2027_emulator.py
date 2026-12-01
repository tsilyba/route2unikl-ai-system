# backend/scripts/migrate_catalogue_2027_emulator.py
"""
EMULATOR-ONLY, READ-ONLY migration PLANNER for the approved 2027 programme catalogue (Milestone M4-3C Phase B2).

Usage, from backend/, in a terminal set up for emulator mode (see CLAUDE.md, "Backend Firebase mode"):

    python -m scripts.migrate_catalogue_2027_emulator
        Reads the approved manifest (backend/data/catalogue/unikl_catalogue_2027_manifest.json), the T101 draft
        and the emulator's `programs` collection, and prints a deterministic migration plan. Writes nothing.

WRITE EXECUTION IS DISABLED in this phase. `--apply` is refused before anything is contacted, apply_plan()
always raises WritesDisabled, and this module contains no Firestore write call. The plan is shaped for a later,
separately approved execution step: ONE atomic Firestore transaction that re-reads every planned document and
applies its operation only if the document's update_time still equals the precondition recorded in the plan
(and create() for T101, which fails if the document exists). The M4-2 create-only importer is not used.

What the plan checks (fail-closed; any finding blocks the migration):
  * the manifest: 35 unique codes and IDs, 9 Foundation and 26 Diploma, 33 keep / 1 title change (M101) /
    1 new (T101) and 1 proposed archive, valid codes and institutes, the approved source;
  * every existing document: present, valid under the Phase A repository schema, title equal to the expected
    current title (or already migrated), campuses `UniKL <institute>`, level, status active;
  * programme codes: none held by two documents, none held by a document the manifest does not assign it to,
    no existing metadata that disagrees with the manifest;
  * missing programmes, unexpected documents, an existing T101 document (it must be created, never overwritten);
  * the future documents: each must still be valid under the repository schema with the new metadata;
  * alternative pathways: in the planned state every active programme points only to active programmes;
  * T101: the draft must be complete (no draft marker, every field resolved and confirmed, no open questions).
    While it is not, the full migration is refused.

Safety: emulator only (ROUTE2UNIKL_FIREBASE_MODE exactly "emulator", project exactly demo-route2unikl,
FIRESTORE_EMULATOR_HOST exactly 127.0.0.1:8080, FIREBASE_AUTH_EMULATOR_HOST exactly 127.0.0.1:9099, plus every
emulator check in core/firebase.py), validated before Firebase is initialised. Firebase is reached only through
core.firebase.initialize_firebase() with the anonymous emulator credential, verified again after initialisation.
Nothing is contacted at import. Output names programme IDs, codes and public titles only.

Exit codes: 0 = no conflicts and T101 complete: the full migration would be permitted (nothing is written);
            1 = plan produced, but the migration is blocked (conflicts, or T101 incomplete), or the emulator's
                programmes could not be read;
            2 = refused: arguments, environment, manifest or emulator connection (nothing was planned).
"""
import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core import firebase as core_firebase  # noqa: E402
from services import program_repository as repository  # noqa: E402

REQUIRED_PROJECT_ID = "demo-route2unikl"
REQUIRED_FIRESTORE_HOST = "127.0.0.1:8080"
REQUIRED_AUTH_HOST = "127.0.0.1:9099"

CATALOGUE_DIR = BACKEND_DIR / "data" / "catalogue"
MANIFEST_PATH = CATALOGUE_DIR / "unikl_catalogue_2027_manifest.json"
T101_DRAFT_PATH = CATALOGUE_DIR / "drafts" / "T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json"

MANIFEST_VERSION = 1
CATALOGUE_YEAR = 2027
SOURCE_DOCUMENT = "UniKL List of Programmes Offered for Year 2027"
SOURCE_AS_AT = "2026-11-26"
EXPECTED_PROGRAMMES = 35
EXPECTED_LEVELS = {"Foundation": 9, "Diploma": 26}
ACTION_KEEP = "keep"
ACTION_RENAME = "rename_title"
ACTION_CREATE = "create_pending_verification"
ACTION_ARCHIVE = "archive"
EXPECTED_ACTIONS = {ACTION_KEEP: 33, ACTION_RENAME: 1, ACTION_CREATE: 1}
EXPECTED_ARCHIVES = 1
T101_CODE = "T101"
MANIFEST_ENTRY_FIELDS = ("programme_code", "program_id", "title", "institute", "level", "source_document",
                         "source_as_at", "migration_action", "current_title")
# Fields the migration sets on existing documents, in this order. application_intakes is never invented: it is
# set only from verified data (today: none for the existing programmes).
MIGRATED_FIELDS = ("title", "programme_code", "institute", "source_document", "source_as_at")
METADATA_FIELDS = MIGRATED_FIELDS[1:]
# Draft field statuses that count as confirmed for T101.
CONFIRMED_STATUSES = ("approved", "derived", "verified")
T101_METADATA_FIELDS = ("programme_code", "institute", "application_intakes", "source_document", "source_as_at")

OP_UPDATE = "UPDATE"
OP_ARCHIVE = "ARCHIVE"
OP_CREATE = "CREATE"
OP_NO_CHANGE = "NO CHANGE"
CREATE_PRECONDITION = "document must not exist"

EXIT_READY = 0
EXIT_BLOCKED = 1
EXIT_REFUSED = 2
MAX_LISTED = 40


class PlannerRefused(Exception):
    """The arguments, environment or manifest are not acceptable. Messages name settings, never values."""


class WritesDisabled(RuntimeError):
    """Write execution is not authorised in this phase."""


class StoredDocument(NamedTuple):
    data: Any
    update_time: Optional[str]


class Operation(NamedTuple):
    kind: str                           # UPDATE, ARCHIVE, CREATE or NO CHANGE
    program_id: str
    programme_code: Optional[str]
    changes: Tuple[Tuple[str, Any], ...]  # (field, new value) in a fixed order
    previous_title: Optional[str]
    precondition: Optional[str]         # update_time as read, or CREATE_PRECONDITION
    blocked_by: Tuple[str, ...]


class Plan(NamedTuple):
    operations: Tuple[Operation, ...]
    conflicts: Tuple[str, ...]
    t101_blockers: Tuple[str, ...]
    documents_read: int
    planned_active: int
    planned_archived: int

    @property
    def permitted_without_t101(self) -> bool:
        return not self.conflicts

    @property
    def full_migration_ready(self) -> bool:
        return not self.conflicts and not self.t101_blockers


# ------------------------------------------------------------------------------------------------- environment
def check_emulator_environment() -> str:
    """Refuse anything but the local emulator for demo-route2unikl. Contacts nothing; initialises nothing."""
    try:
        mode = core_firebase.firebase_mode()
        if mode != core_firebase.EMULATOR_MODE:
            raise PlannerRefused(
                f"{core_firebase.MODE_ENV} must be '{core_firebase.EMULATOR_MODE}': this planner never reads "
                "production or staging.")
        project_id = core_firebase.emulator_project_id()
    except core_firebase.FirebaseConfigError as exc:
        raise PlannerRefused(str(exc)) from None
    if project_id != REQUIRED_PROJECT_ID:
        raise PlannerRefused(f"{core_firebase.EMULATOR_PROJECT_ENV} must be {REQUIRED_PROJECT_ID}.")
    if os.environ.get(core_firebase.FIRESTORE_EMULATOR_ENV) != REQUIRED_FIRESTORE_HOST:
        raise PlannerRefused(f"{core_firebase.FIRESTORE_EMULATOR_ENV} must be {REQUIRED_FIRESTORE_HOST}.")
    if os.environ.get(core_firebase.AUTH_EMULATOR_ENV) != REQUIRED_AUTH_HOST:
        raise PlannerRefused(f"{core_firebase.AUTH_EMULATOR_ENV} must be {REQUIRED_AUTH_HOST}.")
    return project_id


def connect():
    """The emulator Firestore client through core/firebase.py, verified to be exactly the required emulator."""
    db = core_firebase.initialize_firebase()
    core_firebase.check_runtime_configuration()
    config = core_firebase.initialized_config()
    if (config is None
            or config.mode != core_firebase.EMULATOR_MODE
            or config.project_id != REQUIRED_PROJECT_ID
            or config.firestore_emulator_host != REQUIRED_FIRESTORE_HOST
            or config.auth_emulator_host != REQUIRED_AUTH_HOST
            or config.credential != core_firebase.EMULATOR_CREDENTIAL):
        raise PlannerRefused("Firebase is not initialised for the local emulator project demo-route2unikl.")
    return db


# ---------------------------------------------------------------------------------------------------- manifest
def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_manifest() -> Any:
    return load_json(MANIFEST_PATH)


def load_t101_draft() -> Any:
    """The T101 draft, or None if it does not exist."""
    try:
        return load_json(T101_DRAFT_PATH)
    except FileNotFoundError:
        return None


def validate_manifest(manifest: Any) -> List[str]:
    """Every reason the manifest cannot be used (empty if it is the approved 2027 catalogue shape)."""
    if not isinstance(manifest, dict):
        return ["the manifest must be an object"]
    errors: List[str] = []
    if manifest.get("manifest_version") != MANIFEST_VERSION:
        errors.append(f"manifest_version must be {MANIFEST_VERSION}")
    if manifest.get("catalogue_year") != CATALOGUE_YEAR:
        errors.append(f"catalogue_year must be {CATALOGUE_YEAR}")
    if manifest.get("source_document") != SOURCE_DOCUMENT or manifest.get("source_as_at") != SOURCE_AS_AT:
        errors.append("the manifest source must be the approved 2027 list as at 2026-11-26")
    entries = manifest.get("programmes")
    archives = manifest.get("proposed_archive")
    if not isinstance(entries, list) or not isinstance(archives, list):
        return errors + ["programmes and proposed_archive must be lists"]

    valid: List[Dict[str, Any]] = []
    for index, entry in enumerate(entries):
        label = entry.get("programme_code") if isinstance(entry, dict) else None
        label = label if repository.is_valid_programme_code(label) else f"entry {index}"
        if not isinstance(entry, dict) or any(name not in entry for name in MANIFEST_ENTRY_FIELDS):
            errors.append(f"{label}: must have the fields {', '.join(MANIFEST_ENTRY_FIELDS)}")
            continue
        problems = []
        if not repository.is_valid_programme_code(entry["programme_code"]):
            problems.append("programme_code is not an official code")
        if not repository.is_valid_program_id(entry["program_id"]):
            problems.append("program_id is not a valid programme ID")
        if not isinstance(entry["title"], str) or not entry["title"].strip():
            problems.append("title must be a non-empty string")
        if entry["institute"] not in repository.INSTITUTES:
            problems.append("institute is not a known institute")
        if entry["level"] not in repository.LEVELS:
            problems.append("level must be Foundation or Diploma")
        if entry["source_document"] != SOURCE_DOCUMENT or entry["source_as_at"] != SOURCE_AS_AT:
            problems.append("source must be the approved 2027 list")
        action = entry["migration_action"]
        if action == ACTION_KEEP and entry["current_title"] != entry["title"]:
            problems.append("keep requires current_title to equal title")
        elif action == ACTION_RENAME and (not isinstance(entry["current_title"], str)
                                          or entry["current_title"] == entry["title"]):
            problems.append("rename_title requires a different current_title")
        elif action == ACTION_CREATE and entry["current_title"] is not None:
            problems.append("a new programme has no current_title")
        elif action not in EXPECTED_ACTIONS:
            problems.append("migration_action is not allowed")
        if problems:
            errors.append(f"{label}: {'; '.join(problems)}")
        else:
            valid.append(entry)

    codes = Counter(entry["programme_code"] for entry in valid)
    ids = Counter(entry["program_id"] for entry in valid)
    for code in sorted(code for code, count in codes.items() if count > 1):
        errors.append(f"programme code {code} appears more than once")
    for program_id in sorted(pid for pid, count in ids.items() if count > 1):
        errors.append(f"{program_id} is assigned more than one code")
    if len(entries) != EXPECTED_PROGRAMMES or len(codes) != EXPECTED_PROGRAMMES or len(ids) != EXPECTED_PROGRAMMES:
        errors.append(f"the manifest must list exactly {EXPECTED_PROGRAMMES} distinct, valid programmes")
    if dict(Counter(entry["level"] for entry in valid)) != EXPECTED_LEVELS:
        errors.append("the manifest must list 9 Foundation and 26 Diploma programmes")
    if dict(Counter(entry["migration_action"] for entry in valid)) != EXPECTED_ACTIONS:
        errors.append("the manifest must have 33 keep, 1 rename_title and 1 create_pending_verification actions")
    creates = [entry for entry in valid if entry["migration_action"] == ACTION_CREATE]
    if [entry["programme_code"] for entry in creates] != [T101_CODE]:
        errors.append("T101 must be the only new programme")

    if len(archives) != EXPECTED_ARCHIVES:
        errors.append(f"the manifest must propose exactly {EXPECTED_ARCHIVES} archive")
    for archive in archives:
        if (not isinstance(archive, dict) or archive.get("migration_action") != ACTION_ARCHIVE
                or not repository.is_valid_program_id(archive.get("program_id"))
                or not isinstance(archive.get("current_title"), str)
                or archive.get("level") not in repository.LEVELS
                or archive.get("institute") not in repository.INSTITUTES):
            errors.append("each proposed archive needs program_id, current_title, level, institute and action archive")
        elif archive["program_id"] in ids:
            errors.append(f"{archive['program_id']} cannot be both offered and archived")
    return errors


def t101_entry(manifest: Dict[str, Any]) -> Dict[str, Any]:
    return next(entry for entry in manifest["programmes"] if entry["migration_action"] == ACTION_CREATE)


# -------------------------------------------------------------------------------------------------------- T101
def assess_t101(draft: Any, entry: Dict[str, Any]) -> Tuple[List[str], Optional[Dict[str, Any]]]:
    """(blocking conditions, the document T101 would be created with). The document is None while blocked."""
    if draft is None:
        return ["the T101 draft record was not found"], None
    if not isinstance(draft, dict):
        return ["the T101 draft record is malformed"], None
    blockers: List[str] = []
    if "DRAFT_STATUS" in draft:
        blockers.append("the draft is marked DRAFT - NOT FOR IMPORT")

    fields = draft.get("programme_fields")
    if not isinstance(fields, dict) or tuple(fields) != repository.PROGRAM_FIELDS \
            or not all(isinstance(value, dict) for value in fields.values()):
        blockers.append("the draft does not describe exactly the 18 programme fields")
        fields = None
    if fields is not None:
        unresolved = [name for name in repository.PROGRAM_FIELDS if fields[name].get("value") is None]
        if unresolved:
            blockers.append("unresolved fields: " + ", ".join(unresolved))
        pending = [name for name in repository.PROGRAM_FIELDS
                   if name not in unresolved and fields[name].get("status") not in CONFIRMED_STATUSES]
        if pending:
            blockers.append("fields awaiting owner confirmation: " + ", ".join(pending))
        for name, expected in (("program_id", entry["program_id"]), ("title", entry["title"]),
                               ("level", entry["level"]), ("campuses", f"UniKL {entry['institute']}")):
            if fields[name].get("value") not in (None, expected):
                blockers.append(f"the draft's {name} does not match the approved catalogue")

    metadata = draft.get("catalogue_metadata")
    if not isinstance(metadata, dict) or any(not isinstance(metadata.get(name), dict) for name in T101_METADATA_FIELDS):
        blockers.append("the draft's catalogue metadata is incomplete")
        metadata = None
    else:
        for name, expected in (("programme_code", entry["programme_code"]), ("institute", entry["institute"]),
                               ("source_document", entry["source_document"]), ("source_as_at", entry["source_as_at"])):
            if metadata[name].get("value") != expected:
                blockers.append(f"the draft's {name} does not match the approved catalogue")
        pending = [name for name in T101_METADATA_FIELDS if metadata[name].get("status") not in CONFIRMED_STATUSES]
        if pending:
            blockers.append("catalogue metadata awaiting owner confirmation: " + ", ".join(pending))

    questions = draft.get("open_questions_for_owner")
    if questions:
        blockers.append(f"{len(questions) if isinstance(questions, list) else 'some'} open question(s) for the owner")
    if blockers:
        return blockers, None

    document = {
        **{name: fields[name]["value"] for name in repository.PROGRAM_FIELDS},
        "status": repository.STATUS_ACTIVE,
        **{name: metadata[name]["value"] for name in T101_METADATA_FIELDS},
    }
    try:
        repository.normalize_program(entry["program_id"], document)
    except repository.InvalidProgramDocument as exc:
        return [f"the T101 record would be invalid ({exc})"], None
    return [], document


# --------------------------------------------------------------------------------------------- Firestore (read)
def _timestamp(value: Any) -> Optional[str]:
    if value is None:
        return None
    isoformat = getattr(value, "isoformat", None)
    return isoformat() if callable(isoformat) else str(value)


def read_programmes(db) -> Dict[str, StoredDocument]:
    """Every document in `programs` with its update_time (read-only)."""
    documents: Dict[str, StoredDocument] = {}
    for snapshot in db.collection(repository.PROGRAMS_COLLECTION).stream():
        documents[snapshot.id] = StoredDocument(snapshot.to_dict(), _timestamp(getattr(snapshot, "update_time", None)))
    return documents


# -------------------------------------------------------------------------------------------------------- plan
def build_plan(manifest: Dict[str, Any], documents: Dict[str, StoredDocument], t101_blockers: Sequence[str],
               t101_document: Optional[Dict[str, Any]] = None) -> Plan:
    """The deterministic migration plan (manifest order). Pure: reads only its arguments."""
    conflicts: List[str] = []
    operations: List[Operation] = []
    entries = manifest["programmes"]
    archives = manifest["proposed_archive"]
    known = {entry["program_id"] for entry in entries} | {archive["program_id"] for archive in archives}

    current: Dict[str, Dict[str, Any]] = {}
    for doc_id in sorted(documents):
        try:
            current[doc_id] = repository.normalize_program(doc_id, documents[doc_id].data)
        except repository.InvalidProgramDocument as exc:
            conflicts.append(f"{doc_id}: invalid programme document ({exc})")
    for doc_id in sorted(set(documents) - known):
        conflicts.append(f"{doc_id}: unexpected document, not in the approved catalogue")

    assigned = {entry["programme_code"]: entry["program_id"] for entry in entries}
    holders: Dict[str, List[str]] = {}
    for doc_id, program in current.items():
        if "programme_code" in program:
            holders.setdefault(program["programme_code"], []).append(doc_id)
    for code in sorted(holders):
        if len(holders[code]) > 1:
            conflicts.append(f"programme code {code} is held by more than one document: {', '.join(holders[code])}")
        for doc_id in holders[code]:
            if assigned.get(code) != doc_id:
                conflicts.append(f"{doc_id}: holds programme code {code}, which the approved catalogue assigns to "
                                 f"{assigned.get(code, 'no programme')}")

    planned: Dict[str, Dict[str, Any]] = {doc_id: program for doc_id, program in current.items() if doc_id not in known}
    for entry in entries:
        doc_id = entry["program_id"]
        if entry["migration_action"] == ACTION_CREATE:
            if doc_id in documents:
                conflicts.append(f"{doc_id}: already exists; {entry['programme_code']} must be created, never overwritten")
            changes = tuple(sorted(t101_document.items())) if t101_document is not None else ()
            operations.append(Operation(OP_CREATE, doc_id, entry["programme_code"], changes, None,
                                        CREATE_PRECONDITION, tuple(t101_blockers)))
            if t101_document is not None and doc_id not in documents:
                planned[doc_id] = repository.normalize_program(doc_id, t101_document)
            continue
        if doc_id not in documents:
            conflicts.append(f"{doc_id}: missing ({entry['programme_code']} expected as an existing programme)")
            continue
        if doc_id not in current:
            continue  # invalid: already reported
        operation, issues, future = _plan_existing(entry, documents[doc_id], current[doc_id])
        conflicts.extend(issues)
        operations.append(operation)
        planned[doc_id] = future

    for archive in archives:
        doc_id = archive["program_id"]
        if doc_id not in documents:
            conflicts.append(f"{doc_id}: missing (proposed for archive)")
            continue
        if doc_id not in current:
            continue
        program = current[doc_id]
        if program["title"] != archive["current_title"]:
            conflicts.append(f"{doc_id}: title differs from the expected current title (stale or changed document)")
        if program["level"] != archive["level"] or program["campuses"] != f"UniKL {archive['institute']}":
            conflicts.append(f"{doc_id}: level or campuses differ from the approved catalogue")
        already = program["status"] == repository.STATUS_ARCHIVED
        stamp = documents[doc_id].update_time
        if not already and stamp is None:
            conflicts.append(f"{doc_id}: no update time was read, so no write precondition can be formed")
        operations.append(Operation(OP_NO_CHANGE if already else OP_ARCHIVE, doc_id, None,
                                    () if already else (("status", repository.STATUS_ARCHIVED),),
                                    program["title"], stamp, ()))
        planned[doc_id] = {**program, "status": repository.STATUS_ARCHIVED}

    for doc_id in sorted(planned):
        program = planned[doc_id]
        if program["status"] != repository.STATUS_ACTIVE:
            continue
        for alternative in program["alternative_pathway_ids"]:
            target = planned.get(alternative)
            if target is None:
                conflicts.append(f"{doc_id}: alternative pathway {alternative} would not exist")
            elif target["status"] != repository.STATUS_ACTIVE:
                conflicts.append(f"{doc_id}: alternative pathway {alternative} would be archived")

    active = sum(1 for program in planned.values() if program["status"] == repository.STATUS_ACTIVE)
    archived = sum(1 for program in planned.values() if program["status"] == repository.STATUS_ARCHIVED)
    return Plan(tuple(operations), tuple(conflicts), tuple(t101_blockers), len(documents), active, archived)


def _plan_existing(entry: Dict[str, Any], stored: StoredDocument, program: Dict[str, Any]):
    doc_id = entry["program_id"]
    issues: List[str] = []
    if program["title"] not in (entry["current_title"], entry["title"]):
        issues.append(f"{doc_id}: title differs from the expected current title (stale or changed document)")
    if program["campuses"] != f"UniKL {entry['institute']}":
        issues.append(f"{doc_id}: campuses differ from 'UniKL {entry['institute']}'")
    if program["level"] != entry["level"]:
        issues.append(f"{doc_id}: level differs from the approved catalogue")
    if program["status"] != repository.STATUS_ACTIVE:
        issues.append(f"{doc_id}: is not active, but {entry['programme_code']} is an approved 2027 programme")
    for name in METADATA_FIELDS:
        if name in program and program[name] != entry[name]:
            issues.append(f"{doc_id}: existing {name} conflicts with the approved catalogue")

    changes = tuple((name, entry[name]) for name in MIGRATED_FIELDS if program.get(name) != entry[name])
    future = program
    try:
        future = repository.normalize_program(doc_id, {**stored.data, **dict(changes)})
    except repository.InvalidProgramDocument as exc:
        issues.append(f"{doc_id}: the migrated document would be invalid ({exc})")
    if changes and stored.update_time is None:
        issues.append(f"{doc_id}: no update time was read, so no write precondition can be formed")
    operation = Operation(OP_UPDATE if changes else OP_NO_CHANGE, doc_id, entry["programme_code"], changes,
                          program["title"], stored.update_time, ())
    return operation, issues, future


def transaction_operations(plan: Plan) -> List[Operation]:
    """The operations a future, separately approved transaction would apply (the plan's writes, in order).

    Each one must re-read its document inside the transaction and apply only if update_time still equals
    `precondition` (CREATE: only if the document does not exist). A blocked operation (T101 while its record is
    incomplete) is never included. Returns data only; nothing is executed."""
    return [operation for operation in plan.operations
            if operation.kind != OP_NO_CHANGE and not operation.blocked_by]


def apply_plan(*_args: Any, **_kwargs: Any) -> None:
    """Write execution is disabled until a separately approved milestone implements it."""
    raise WritesDisabled("Write execution is disabled in M4-3C Phase B2: this planner never writes.")


# ------------------------------------------------------------------------------------------------------ output
def _describe(operation: Operation) -> str:
    code = operation.programme_code or "-"
    head = f"    {operation.kind:<9} {code:<5} {operation.program_id}"
    if operation.kind == OP_CREATE:
        if operation.blocked_by:
            return f"{head}: BLOCKED until the T101 record is complete ({CREATE_PRECONDITION})"
        return f"{head}: create with {len(operation.changes)} fields ({CREATE_PRECONDITION})"
    if operation.kind == OP_NO_CHANGE:
        return f"{head}: nothing to change"
    parts = []
    for name, value in operation.changes:
        if name == "title":
            parts.append(f"title '{operation.previous_title}' -> '{value}'")
        elif name == "status":
            parts.append(f"status 'active' -> '{value}'")
        else:
            parts.append(f"{name} = {value}")
    return f"{head}: {'; '.join(parts)} [precondition update_time {operation.precondition}]"


def format_plan(plan: Plan, project_id: str, manifest: Dict[str, Any]) -> List[str]:
    kinds = Counter(operation.kind for operation in plan.operations)
    titles = sum(1 for operation in plan.operations for name, _ in operation.changes
                 if name == "title" and operation.kind == OP_UPDATE)
    lines = [
        "2027 catalogue migration PLAN (read-only: nothing will be written; write execution is disabled)",
        f"  Target: Firestore emulator {REQUIRED_FIRESTORE_HOST}, project {project_id}, collection "
        f"'{repository.PROGRAMS_COLLECTION}'",
        f"  Manifest: version {manifest['manifest_version']}, {len(manifest['programmes'])} programmes "
        f"(Foundation {EXPECTED_LEVELS['Foundation']}, Diploma {EXPECTED_LEVELS['Diploma']}), "
        f"{len(manifest['proposed_archive'])} proposed archive; source '{SOURCE_DOCUMENT}' as at {SOURCE_AS_AT}",
        f"  Documents read: {plan.documents_read}",
        "  Operations (manifest order):",
    ]
    lines.extend(_describe(operation) for operation in plan.operations)
    lines.append(f"  Summary: {OP_UPDATE} {kinds[OP_UPDATE]} (title changes {titles}), {OP_NO_CHANGE} "
                 f"{kinds[OP_NO_CHANGE]}, {OP_CREATE} {kinds[OP_CREATE]}"
                 f"{' (blocked)' if plan.t101_blockers else ''}, {OP_ARCHIVE} {kinds[OP_ARCHIVE]}; "
                 "document IDs changed: 0; deletions: 0")
    lines.append(f"  Planned state: {plan.planned_active} active, {plan.planned_archived} archived, "
                 f"{plan.planned_active + plan.planned_archived} documents "
                 f"(full 2027 target: {EXPECTED_PROGRAMMES} active, {EXPECTED_ARCHIVES} archived, "
                 f"{EXPECTED_PROGRAMMES + EXPECTED_ARCHIVES} documents)")
    lines.append(f"  Conflicts: {len(plan.conflicts)}")
    lines.extend(f"    - {conflict}" for conflict in plan.conflicts[:MAX_LISTED])
    if len(plan.conflicts) > MAX_LISTED:
        lines.append(f"    - ... and {len(plan.conflicts) - MAX_LISTED} more")
    lines.append(f"  T101 blocking conditions: {len(plan.t101_blockers)}")
    lines.extend(f"    - {blocker}" for blocker in plan.t101_blockers)
    lines.append(f"  Migration without T101 (updates and archive only): "
                 f"{'no conflicts' if plan.permitted_without_t101 else 'BLOCKED by conflicts'}")
    lines.append(f"  FULL MIGRATION: {'READY' if plan.full_migration_ready else 'BLOCKED'} "
                 "(execution stays disabled until separately approved)")
    return lines


# ----------------------------------------------------------------------------------------------------- command
def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.migrate_catalogue_2027_emulator",
        description="Emulator-only, read-only migration planner for the approved 2027 catalogue.")
    parser.add_argument("--apply", action="store_true",
                        help="NOT AVAILABLE: write execution is disabled in this phase")
    args = parser.parse_args(argv)
    if args.apply:
        raise PlannerRefused("write execution is disabled in M4-3C Phase B2; --apply is not available.")
    return args


def run(argv: Optional[Sequence[str]] = None, *,
        connect_fn: Callable[[], Any] = connect,
        manifest_fn: Callable[[], Any] = load_manifest,
        draft_fn: Callable[[], Any] = load_t101_draft,
        out: Callable[[str], None] = print) -> int:
    try:
        parse_args(argv)
        project_id = check_emulator_environment()
    except PlannerRefused as exc:
        out(f"Refused: {exc}")
        return EXIT_REFUSED

    try:
        manifest = manifest_fn()
    except (OSError, ValueError) as exc:
        out(f"Refused: the approved manifest could not be read ({type(exc).__name__}).")
        return EXIT_REFUSED
    errors = validate_manifest(manifest)
    if errors:
        out("Refused: the approved manifest is not valid:")
        for error in errors[:MAX_LISTED]:
            out(f"  - {error}")
        return EXIT_REFUSED

    try:
        draft = draft_fn()
    except (OSError, ValueError):
        draft = "unreadable"
    t101_blockers, t101_document = assess_t101(draft, t101_entry(manifest))

    try:
        db = connect_fn()
    except PlannerRefused as exc:
        out(f"Refused: {exc}")
        return EXIT_REFUSED
    except Exception as exc:  # emulator unreachable or SDK failure: report the type only
        out(f"Refused: the Firestore emulator could not be used ({type(exc).__name__}).")
        return EXIT_REFUSED
    try:
        documents = read_programmes(db)
    except Exception as exc:
        out(f"Not permitted: the programmes could not be read ({type(exc).__name__}).")
        return EXIT_BLOCKED

    plan = build_plan(manifest, documents, t101_blockers, t101_document)
    for line in format_plan(plan, project_id, manifest):
        out(line)
    return EXIT_READY if plan.full_migration_ready else EXIT_BLOCKED


def main() -> int:
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
