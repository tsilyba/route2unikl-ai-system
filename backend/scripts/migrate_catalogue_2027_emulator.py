# backend/scripts/migrate_catalogue_2027_emulator.py
"""
EMULATOR-ONLY, READ-ONLY migration PLANNER for the approved 2027 programme catalogue
(Milestones M4-3C Phase B2 and M4-3D4B).

Usage, from backend/, in a terminal set up for emulator mode (see CLAUDE.md, "Backend Firebase mode"):

    python -m scripts.migrate_catalogue_2027_emulator            human-readable plan
    python -m scripts.migrate_catalogue_2027_emulator --json     complete machine-readable plan (JSON, stdout)

Inputs (all read-only): the approved manifest (data/catalogue/unikl_catalogue_2027_manifest.json); the reviewed
2027 catalogue PREPARATION artefact (data/catalogue/reviewed/...PREPARATION_NOT_FOR_IMPORT.json), read explicitly
for planning only and accepted only if its canonical fingerprint equals the one approved in the manifest; the T101
DRAFT (data/catalogue/drafts/..., read only to report why T101 is blocked); the runtime programme JSON (the approved
planning baseline, used to detect data drift); and the emulator's `programs` collection, read twice (before and
after planning) so an unchanged collection fingerprint is part of the evidence.

WRITE EXECUTION IS DISABLED. `--apply` is refused before anything is contacted, apply_plan() always raises
WritesDisabled, and this module contains no Firestore write call and writes no file (the JSON plan goes to stdout).
The plan is shaped for a later, separately approved execution step (M4-3D4C) that must refuse a stale plan: see
`execution_preconditions` in the JSON plan.

Approved field-level policy for the 34 existing programmes (owner, M4-3D4A.3): an explicit allowlist
(UPDATE_FIELDS) of the approved 2027 metadata, the approved title correction (M101 only), the approved application
intakes and the reviewed structured `eligibility` object. Every other field (legacy eligibility fields, resources,
descriptions, knowledge context, pathways and relationships, unknown unrelated fields) is preserved; nothing is
derived from the structured rules and nothing is deleted. Registration dates are NOT migrated: the programme record
contract has no field for them (they stay in the reviewed artefact). The archive is a `status` change only. T101 stays
a BLOCKED create while its draft carries any protection.

What the plan checks (fail-closed; any finding blocks the migration):
  * the manifest (35 programmes, 9 Foundation / 26 Diploma, 33 keep / 1 rename / 1 create, 1 archive, the intake
    convention, expected intake and rule-state counts, the reviewed-artefact binding);
  * the reviewed artefact: preparation status, schema version, exact programme coverage and identities agreeing with
    the manifest, unique codes and IDs, intake tokens and counts, separate registration dates, every eligibility
    object valid under the schema, provisional or incomplete only (never verified), applicability unconfirmed and
    equal to the programme's intakes, the archive, the expected operations and the legacy-field policy;
  * every existing document: present, all legacy fields present, valid under the repository schema, identity (title,
    campuses, level, status) as approved, no drift from the baseline, no conflicting code, intakes or eligibility;
  * missing programmes, unexpected documents, an existing T101 document, alternative pathways in the planned state.

Safety: emulator only (ROUTE2UNIKL_FIREBASE_MODE exactly "emulator", project exactly demo-route2unikl,
FIRESTORE_EMULATOR_HOST exactly 127.0.0.1:8080, FIREBASE_AUTH_EMULATOR_HOST exactly 127.0.0.1:9099, plus every
emulator check in core/firebase.py), validated before Firebase is initialised. Nothing is contacted at import.

Exit codes: 0 = no conflicts, no drift and T101 complete: the full migration would be permitted (nothing is written);
            1 = plan produced, but the migration is blocked (conflicts, drift, a changed collection or T101), or the
                emulator's programmes could not be read;
            2 = refused: arguments, environment, manifest, reviewed artefact, baseline or emulator connection.
"""
import argparse
import copy
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core import firebase as core_firebase  # noqa: E402
from services import eligibility_schema as schema  # noqa: E402
from services import firestore_storage as storage  # noqa: E402
from services import program_repository as repository  # noqa: E402

# M4-3D4B.2 (M4-3D4C-R1): Firestore storage-compatibility checks of every reviewed rule, the T101 proposal and every
# projected document and update payload (a non-storable operation is a blocking conflict, never "safe").
PLANNER_VERSION = "M4-3D4B.2"
REQUIRED_PROJECT_ID = "demo-route2unikl"
REQUIRED_FIRESTORE_HOST = "127.0.0.1:8080"
REQUIRED_AUTH_HOST = "127.0.0.1:9099"

CATALOGUE_DIR = BACKEND_DIR / "data" / "catalogue"
MANIFEST_PATH = CATALOGUE_DIR / "unikl_catalogue_2027_manifest.json"
T101_DRAFT_PATH = CATALOGUE_DIR / "drafts" / "T101_unikl_mestech_diploma_nursing.DRAFT_NOT_FOR_IMPORT.json"
REVIEWED_RELATIVE_PATH = "backend/data/catalogue/reviewed/unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json"
REVIEWED_PATH = BACKEND_DIR.parent / REVIEWED_RELATIVE_PATH
BASELINE_PATH = BACKEND_DIR.parent / "frontend" / "src" / "assets" / "unikl_foundation_testplan.json"
REVIEWED_STATUS = "PREPARATION - NOT FOR IMPORT"
FINGERPRINT_METHOD = "sha256 of canonical JSON (sorted keys, compact separators, UTF-8)"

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
# INT-1 (owner, 2 Dec 2026): one token per intake column of the 2027 list; registration dates never derive tokens.
INTAKE_TOKENS = ("2027-JAN-FEB", "2027-JUL", "2027-OCT")
EXPECTED_INTAKE_COUNTS = {"2027-JAN-FEB": 14, "2027-JUL": 35, "2027-OCT": 1}
EXPECTED_RULE_STATES = {"provisional": 32, "incomplete": 3, "verified": 0}
ALLOWED_RULE_STATES = {"provisional": schema.RULES_PROVISIONAL, "incomplete": schema.RULES_INCOMPLETE}

# The approved field-level update ALLOWLIST for existing programmes, in this order. `title` changes only for the
# approved rename (M101); the manifest supplies the metadata, the reviewed artefact the intakes and eligibility.
UPDATE_FIELDS = ("title", "programme_code", "institute", "application_intakes", "source_document", "source_as_at",
                 "eligibility")
MANIFEST_FIELDS = ("title", "programme_code", "institute", "source_document", "source_as_at")
METADATA_FIELDS = ("programme_code", "institute", "source_document", "source_as_at")
REVIEWED_FIELDS = ("application_intakes", "eligibility")
ARCHIVE_FIELDS = ("status",)
# Legacy eligibility fields: preserved unchanged, never derived from structured eligibility, never deleted.
LEGACY_ELIGIBILITY_FIELDS = ("min_spm_credits", "min_math_grade", "min_bm_grade", "min_bi_grade", "requires_science",
                             "min_requirements_text")
KNOWN_FIELDS = repository.PROGRAM_FIELDS + ("status",) + repository.CATALOGUE_FIELDS + ("eligibility",)
REVIEWED_ENTRY_FIELDS = ("program_id", "programme_code", "title", "institute", "level", "migration_action",
                         "catalogue_metadata", "registration_dates", "eligibility")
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
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


class PlannerRefused(Exception):
    """The arguments, environment or inputs are not acceptable. Messages name settings, never values."""


class WritesDisabled(RuntimeError):
    """Write execution is not authorised in this phase."""


class _Absent:
    """Marks a field that is not present in a stored document (distinct from a stored null)."""

    def __repr__(self) -> str:
        return "<absent>"

    def __copy__(self) -> "_Absent":
        return self

    def __deepcopy__(self, _memo: Any) -> "_Absent":
        return self


ABSENT = _Absent()


class StoredDocument(NamedTuple):
    data: Any
    update_time: Optional[str]


class Operation(NamedTuple):
    kind: str                           # UPDATE, ARCHIVE, CREATE or NO CHANGE
    program_id: str
    programme_code: Optional[str]
    changes: Tuple[Tuple[str, Any], ...]  # (field, new value) in allowlist order
    previous_title: Optional[str]
    precondition: Optional[str]         # update_time as read, or CREATE_PRECONDITION
    blocked_by: Tuple[str, ...]
    previous: Tuple[Tuple[str, Any], ...] = ()   # (field, value as read or ABSENT) for every changed field
    preserved: Tuple[str, ...] = ()              # stored fields left exactly as they are
    unrelated: Tuple[str, ...] = ()              # stored fields outside the programme schema (preserved)
    rule: Optional[Dict[str, Any]] = None        # summary of the reviewed eligibility object


class Plan(NamedTuple):
    operations: Tuple[Operation, ...]
    conflicts: Tuple[str, ...]
    t101_blockers: Tuple[str, ...]
    documents_read: int
    planned_active: int
    planned_archived: int
    drift: Tuple[str, ...] = ()         # unexpected differences from the approved planning baseline

    @property
    def permitted_without_t101(self) -> bool:
        return not self.conflicts and not self.drift

    @property
    def full_migration_ready(self) -> bool:
        return self.permitted_without_t101 and not self.t101_blockers


class Snapshot(NamedTuple):
    document_ids: Tuple[str, ...]
    content_fingerprint: str            # document IDs and contents
    version_fingerprint: str            # document IDs and update times
    counts: Dict[str, int]


# ------------------------------------------------------------------------------------------------ fingerprints
def _canonical(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _canonical(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    isoformat = getattr(value, "isoformat", None)
    text = isoformat() if callable(isoformat) else str(value)
    return {"__type__": type(value).__name__, "value": text}


def fingerprint(value: Any) -> str:
    """Deterministic content fingerprint (FINGERPRINT_METHOD): independent of key order and line endings."""
    text = json.dumps(_canonical(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snapshot(documents: Dict[str, StoredDocument]) -> Snapshot:
    ids = tuple(sorted(documents))
    statuses = Counter((documents[doc_id].data or {}).get("status") if isinstance(documents[doc_id].data, dict)
                       else None for doc_id in ids)
    counts = {"documents": len(ids), "active": statuses.get(repository.STATUS_ACTIVE, 0),
              "archived": statuses.get(repository.STATUS_ARCHIVED, 0)}
    counts["other_status"] = counts["documents"] - counts["active"] - counts["archived"]
    return Snapshot(ids, fingerprint([[doc_id, documents[doc_id].data] for doc_id in ids]),
                    fingerprint([[doc_id, documents[doc_id].update_time] for doc_id in ids]), counts)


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


# ------------------------------------------------------------------------------------------------------ inputs
def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def load_manifest() -> Any:
    return load_json(MANIFEST_PATH)


def load_reviewed() -> Any:
    """The reviewed preparation artefact, read explicitly for PLANNING ONLY (never imported, never at runtime)."""
    return load_json(REVIEWED_PATH)


def load_baseline() -> Any:
    """The approved planning baseline: the runtime programme JSON the emulator was imported from (M4-2)."""
    return load_json(BASELINE_PATH)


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
    errors.extend(_validate_manifest_reconciliation(manifest))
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


def _validate_manifest_reconciliation(manifest: Dict[str, Any]) -> List[str]:
    """M4-3D4B: the intake convention, expected counts and the binding to the approved reviewed artefact."""
    errors: List[str] = []
    convention = manifest.get("intake_convention")
    if not isinstance(convention, dict) or convention.get("tokens") != list(INTAKE_TOKENS):
        errors.append(f"intake_convention.tokens must be exactly {', '.join(INTAKE_TOKENS)}")
    counts = manifest.get("expected_counts")
    if not isinstance(counts, dict) or counts.get("application_intakes") != EXPECTED_INTAKE_COUNTS:
        errors.append("expected_counts.application_intakes must be Jan/Feb 14, July 35, October 1")
    if not isinstance(counts, dict) or counts.get("rule_states") != EXPECTED_RULE_STATES:
        errors.append("expected_counts.rule_states must be 32 provisional, 3 incomplete and 0 verified")
    binding = manifest.get("reviewed_catalogue")
    if (not isinstance(binding, dict) or binding.get("path") != REVIEWED_RELATIVE_PATH
            or binding.get("artefact_status") != REVIEWED_STATUS
            or binding.get("schema_version") not in schema.SUPPORTED_SCHEMA_VERSIONS
            or binding.get("fingerprint_method") != FINGERPRINT_METHOD
            or not isinstance(binding.get("fingerprint_sha256"), str)
            or not _SHA256_RE.fullmatch(binding["fingerprint_sha256"])):
        errors.append("reviewed_catalogue must bind the approved preparation artefact (path, status, schema version, "
                      "fingerprint)")
    return errors


def t101_entry(manifest: Dict[str, Any]) -> Dict[str, Any]:
    return next(entry for entry in manifest["programmes"] if entry["migration_action"] == ACTION_CREATE)


# ------------------------------------------------------------------------------------------ reviewed artefact
def validate_reviewed(reviewed: Any, manifest: Dict[str, Any]) -> List[str]:
    """Every reason the reviewed preparation artefact cannot be used for planning (empty if it can).
    `manifest` must already be valid."""
    if not isinstance(reviewed, dict):
        return ["the reviewed artefact must be an object"]
    errors: List[str] = []
    binding = manifest["reviewed_catalogue"]
    if reviewed.get("artefact_status") != REVIEWED_STATUS:
        errors.append(f"the reviewed artefact must keep the status '{REVIEWED_STATUS}'")
    if reviewed.get("schema_version") not in schema.SUPPORTED_SCHEMA_VERSIONS \
            or reviewed.get("schema_version") != binding["schema_version"]:
        errors.append("the reviewed artefact has an unsupported schema version")
    if fingerprint(reviewed) != binding["fingerprint_sha256"]:
        errors.append("the reviewed artefact differs from the version approved in the manifest (fingerprint)")

    programmes = reviewed.get("programmes")
    if not isinstance(programmes, list):
        return errors + ["the reviewed artefact must list its programmes"]
    expected = {entry["program_id"]: entry for entry in manifest["programmes"]}
    seen_ids = Counter(str(p.get("program_id")) for p in programmes if isinstance(p, dict))
    seen_codes = Counter(str(p.get("programme_code")) for p in programmes if isinstance(p, dict))
    for program_id in sorted(pid for pid, count in seen_ids.items() if count > 1):
        errors.append(f"reviewed: {program_id} appears more than once")
    for code in sorted(code for code, count in seen_codes.items() if count > 1):
        errors.append(f"reviewed: programme code {code} appears more than once")
    for program_id in sorted(set(expected) - set(seen_ids)):
        errors.append(f"reviewed: {program_id} ({expected[program_id]['programme_code']}) is missing")
    for program_id in sorted(set(seen_ids) - set(expected)):
        errors.append(f"reviewed: {program_id} is not in the approved manifest")

    intake_counts = Counter()
    states = Counter()
    validation = reviewed.get("validation", {}).get("programmes", {}) if isinstance(reviewed.get("validation"), dict) else {}
    for index, programme in enumerate(programmes):
        if not isinstance(programme, dict) or set(programme) != set(REVIEWED_ENTRY_FIELDS):
            errors.append(f"reviewed: entry {index} must have exactly the fields {', '.join(REVIEWED_ENTRY_FIELDS)}")
            continue
        entry = expected.get(programme["program_id"]) if isinstance(programme["program_id"], str) else None
        if entry is None:
            continue
        code = entry["programme_code"]
        for name in ("programme_code", "title", "institute", "level", "migration_action"):
            if programme[name] != entry[name]:
                errors.append(f"reviewed: {code} {name} disagrees with the manifest")
        metadata = programme["catalogue_metadata"]
        if not isinstance(metadata, dict) or tuple(metadata) != repository.CATALOGUE_FIELDS:
            errors.append(f"reviewed: {code} catalogue_metadata must have exactly {', '.join(repository.CATALOGUE_FIELDS)}")
            continue
        for name in METADATA_FIELDS:
            if metadata[name] != entry[name]:
                errors.append(f"reviewed: {code} catalogue_metadata.{name} disagrees with the manifest")
        intakes = metadata["application_intakes"]
        if (not isinstance(intakes, list) or not intakes or len(set(intakes)) != len(intakes)
                or any(token not in INTAKE_TOKENS for token in intakes)
                or intakes != [token for token in INTAKE_TOKENS if token in intakes]):
            errors.append(f"reviewed: {code} application_intakes must be approved tokens in canonical order")
            continue
        for token in intakes:
            intake_counts[token] += 1
        dates = programme["registration_dates"]
        if (not isinstance(dates, dict) or list(dates) != intakes
                or not all(isinstance(value, str) and _ISO_DATE_RE.fullmatch(value) for value in dates.values())):
            errors.append(f"reviewed: {code} registration_dates must map each intake (and only its intakes) to a date")
        errors.extend(_validate_reviewed_rule(code, programme["eligibility"], intakes, validation.get(code), states))
        errors.extend(storage.describe(storage.value_issues(programme["eligibility"], "eligibility"),
                                       f"reviewed: {code} ({programme['program_id']}) not storable in Firestore"))

    if dict(intake_counts) != {token: count for token, count in EXPECTED_INTAKE_COUNTS.items() if count}:
        errors.append("reviewed: intake counts must be Jan/Feb 14, July 35, October 1")
    if {name: states.get(name, 0) for name in EXPECTED_RULE_STATES} != EXPECTED_RULE_STATES:
        errors.append("reviewed: rule states must be 32 provisional, 3 incomplete and 0 verified")

    archive = reviewed.get("archive")
    if (not isinstance(archive, list) or [a.get("program_id") if isinstance(a, dict) else None for a in archive]
            != [a["program_id"] for a in manifest["proposed_archive"]]
            or any(a.get("migration_action") != ACTION_ARCHIVE for a in archive)):
        errors.append("reviewed: the archive must equal the manifest's proposed archive")
    kinds = Counter(entry["migration_action"] for entry in manifest["programmes"])
    operations = {"update": kinds[ACTION_KEEP] + kinds[ACTION_RENAME], "create": kinds[ACTION_CREATE],
                  "archive": len(manifest["proposed_archive"]), "delete": 0,
                  "active_after": EXPECTED_PROGRAMMES, "archived_after": EXPECTED_ARCHIVES,
                  "total_after": EXPECTED_PROGRAMMES + EXPECTED_ARCHIVES}
    if reviewed.get("expected_operations") != operations:
        errors.append("reviewed: expected_operations must be 34 updates, 1 create, 1 archive and 0 deletions")
    policy = reviewed.get("migration_policy")
    if (not isinstance(policy, dict) or tuple(policy.get("legacy_eligibility_fields", ())) != LEGACY_ELIGIBILITY_FIELDS
            or policy.get("deletions") != 0):
        errors.append("reviewed: migration_policy must preserve the legacy eligibility fields and allow no deletion")
    proposal = reviewed.get("t101_programme_record_proposal")
    fields = proposal.get("fields") if isinstance(proposal, dict) else None
    t101 = next((p for p in programmes if isinstance(p, dict) and p.get("programme_code") == T101_CODE), None)
    if (not isinstance(fields, dict) or "NOT FOR IMPORT" not in str(proposal.get("status_note", ""))
            or fields.get("program_id") != t101_entry(manifest)["program_id"]
            or t101 is None or fields.get("application_intakes") != t101.get("catalogue_metadata", {}).get("application_intakes")):
        errors.append("reviewed: the T101 record proposal must stay NOT FOR IMPORT and match T101's identity and intakes")
    if isinstance(fields, dict) and t101 is not None:
        proposed = {**fields, "eligibility": t101.get("eligibility")}
        errors.extend(storage.describe(storage.document_issues(proposed, str(fields.get("program_id"))),
                                       "reviewed: T101 proposed document not storable in Firestore"))
    return errors


def _validate_reviewed_rule(code: str, eligibility: Any, intakes: List[str], validation: Any, states: Counter) -> List[str]:
    errors = [f"reviewed: {code} eligibility: {error}" for error in schema.validate_eligibility(eligibility)[:3]]
    if errors:
        return errors
    status = eligibility["verification"]["status"]
    if status not in ALLOWED_RULE_STATES:
        states["verified" if status == "verified" else status] += 1
        return [f"reviewed: {code} verification must stay provisional or incomplete (a verified rule needs a separate, "
                f"approved verification)"]
    states[status] += 1
    if schema.rule_state(eligibility).state != ALLOWED_RULE_STATES[status]:
        errors.append(f"reviewed: {code} rule state disagrees with its verification status")
    applicability = eligibility["applicability"]
    if applicability.get("status") != "unconfirmed" or applicability.get("intakes") != intakes:
        errors.append(f"reviewed: {code} applicability must stay unconfirmed for exactly its intakes")
    expected_validation = "reconciled_incomplete" if status == "incomplete" else "reconciled_provisional"
    if not isinstance(validation, dict) or validation.get("status") != expected_validation:
        errors.append(f"reviewed: {code} validation record disagrees with its rule status")
    return errors


def reviewed_by_id(reviewed: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    return {programme["program_id"]: programme for programme in reviewed["programmes"]}


def rule_summary(eligibility: Dict[str, Any]) -> Dict[str, Any]:
    return {"schema_version": eligibility["schema_version"], "revision": eligibility["revision"],
            "verification_status": eligibility["verification"]["status"],
            "applicability_status": eligibility["applicability"]["status"],
            "applicability_intakes": list(eligibility["applicability"].get("intakes", [])),
            "rule_state": schema.rule_state(eligibility).state,
            "pathways": [pathway["id"] for pathway in eligibility["pathways"]],
            "unresolved": [item["id"] for item in eligibility.get("unresolved", [])]}


def validate_baseline(baseline: Any) -> List[str]:
    if not isinstance(baseline, list) or not all(isinstance(r, dict) and repository.is_valid_program_id(r.get("program_id"))
                                                 for r in baseline):
        return ["the planning baseline must be a list of programme records"]
    ids = Counter(record["program_id"] for record in baseline)
    return [f"the planning baseline lists {pid} more than once" for pid, count in sorted(ids.items()) if count > 1]


# -------------------------------------------------------------------------------------------------------- T101
def assess_t101(draft: Any, entry: Dict[str, Any],
                reviewed: Optional[Dict[str, Any]] = None) -> Tuple[List[str], Optional[Dict[str, Any]]]:
    """(blocking conditions, the document T101 would be created with). The document is None while blocked.
    With `reviewed`, the draft must also agree with the reviewed record proposal, and the document carries the
    reviewed eligibility object."""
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

    eligibility = None
    if reviewed is not None:
        proposal = reviewed["t101_programme_record_proposal"]["fields"]
        different = []
        if fields is not None:
            different += [name for name in repository.PROGRAM_FIELDS if fields[name].get("value") != proposal.get(name)]
        if metadata is not None:
            different += [name for name in T101_METADATA_FIELDS if metadata[name].get("value") != proposal.get(name)]
        if different:
            blockers.append("the draft disagrees with the reviewed record proposal: " + ", ".join(different))
        eligibility = reviewed_by_id(reviewed)[entry["program_id"]]["eligibility"]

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
    if eligibility is not None:
        document["eligibility"] = copy.deepcopy(eligibility)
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
    for item in db.collection(repository.PROGRAMS_COLLECTION).stream():
        documents[item.id] = StoredDocument(item.to_dict(), _timestamp(getattr(item, "update_time", None)))
    return documents


# -------------------------------------------------------------------------------------------------------- plan
def build_plan(manifest: Dict[str, Any], reviewed: Dict[str, Any], documents: Dict[str, StoredDocument],
               t101_blockers: Sequence[str], t101_document: Optional[Dict[str, Any]] = None,
               baseline: Sequence[Dict[str, Any]] = ()) -> Plan:
    """The deterministic migration plan (manifest order). Pure: reads only its arguments. `manifest` and
    `reviewed` must already be valid; `baseline` is the approved planning baseline (runtime JSON records)."""
    conflicts: List[str] = []
    drift: List[str] = []
    operations: List[Operation] = []
    entries = manifest["programmes"]
    archives = manifest["proposed_archive"]
    known = {entry["program_id"] for entry in entries} | {archive["program_id"] for archive in archives}
    rules = reviewed_by_id(reviewed)
    base = {record["program_id"]: record for record in baseline}

    current: Dict[str, Dict[str, Any]] = {}
    for doc_id in sorted(documents):
        data = documents[doc_id].data
        missing = [name for name in repository.PROGRAM_FIELDS if not isinstance(data, dict) or name not in data]
        if missing and doc_id in known:
            conflicts.append(f"{doc_id}: missing expected legacy fields: {', '.join(missing)}")
            continue
        try:
            current[doc_id] = repository.normalize_program(doc_id, data)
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
        rule = rules[doc_id]["eligibility"]
        if entry["migration_action"] == ACTION_CREATE:
            if doc_id in documents:
                conflicts.append(f"{doc_id}: already exists; {entry['programme_code']} must be created, never overwritten")
            changes = tuple(sorted(t101_document.items())) if t101_document is not None else ()
            if t101_document is not None:
                conflicts.extend(storage.describe(storage.document_issues(t101_document, doc_id),
                                                  f"{doc_id} (T101) not storable in Firestore, proposed document"))
            operations.append(Operation(OP_CREATE, doc_id, entry["programme_code"], changes, None,
                                        CREATE_PRECONDITION, tuple(t101_blockers), rule=rule_summary(rule)))
            if t101_document is not None and doc_id not in documents:
                planned[doc_id] = repository.normalize_program(doc_id, t101_document)
            continue
        if doc_id not in documents:
            conflicts.append(f"{doc_id}: missing ({entry['programme_code']} expected as an existing programme)")
            continue
        if doc_id not in current:
            continue  # invalid or incomplete: already reported
        drift.extend(_drift(doc_id, current[doc_id], base))
        target = {**{name: entry[name] for name in MANIFEST_FIELDS},
                  "application_intakes": list(rules[doc_id]["catalogue_metadata"]["application_intakes"]),
                  "eligibility": rule}
        operation, issues, future = _plan_existing(entry, documents[doc_id], current[doc_id], target)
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
        stored = documents[doc_id]
        drift.extend(_drift(doc_id, program, base))
        if program["title"] != archive["current_title"]:
            conflicts.append(f"{doc_id}: title differs from the expected current title (stale or changed document)")
        if program["level"] != archive["level"] or program["campuses"] != f"UniKL {archive['institute']}":
            conflicts.append(f"{doc_id}: level or campuses differ from the approved catalogue")
        if "eligibility" in stored.data:
            conflicts.append(f"{doc_id}: unexpected structured eligibility on a programme proposed for archive")
        already = program["status"] == repository.STATUS_ARCHIVED
        stamp = stored.update_time
        if not already and stamp is None:
            conflicts.append(f"{doc_id}: no update time was read, so no write precondition can be formed")
        changes = () if already else (("status", repository.STATUS_ARCHIVED),)
        operations.append(Operation(OP_NO_CHANGE if already else OP_ARCHIVE, doc_id, None, changes,
                                    program["title"], stamp, (),
                                    previous=tuple((name, stored.data.get(name, ABSENT)) for name, _ in changes),
                                    preserved=tuple(sorted(name for name in stored.data if name not in ARCHIVE_FIELDS)),
                                    unrelated=_unrelated(stored.data)))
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
    return Plan(tuple(operations), tuple(conflicts), tuple(t101_blockers), len(documents), active, archived,
                tuple(drift))


def _unrelated(data: Dict[str, Any]) -> Tuple[str, ...]:
    return tuple(sorted(name for name in data if name not in KNOWN_FIELDS))


def _drift(doc_id: str, program: Dict[str, Any], base: Dict[str, Dict[str, Any]]) -> List[str]:
    """Unexpected differences between a stored programme and the approved planning baseline. The title and status
    are checked against the manifest instead; approved metadata and eligibility are not baseline fields."""
    record = base.get(doc_id)
    if record is None:
        return [f"{doc_id}: not in the approved planning baseline"]
    try:
        expected = repository.normalize_program(doc_id, {**record, "status": repository.STATUS_ACTIVE})
    except repository.InvalidProgramDocument:
        return [f"{doc_id}: the planning baseline record is invalid"]
    fields = [name for name in repository.PROGRAM_FIELDS if name != "title" and program.get(name) != expected.get(name)]
    return [f"{doc_id}: differs from the approved planning baseline in: {', '.join(fields)}"] if fields else []


def _plan_existing(entry: Dict[str, Any], stored: StoredDocument, program: Dict[str, Any], target: Dict[str, Any]):
    doc_id = entry["program_id"]
    data = stored.data
    issues: List[str] = []
    if program["title"] not in (entry["current_title"], entry["title"]):
        issues.append(f"{doc_id}: title differs from the expected current title (stale or changed document)")
    if program["campuses"] != f"UniKL {entry['institute']}":
        issues.append(f"{doc_id}: campuses differ from 'UniKL {entry['institute']}'")
    if program["level"] != entry["level"]:
        issues.append(f"{doc_id}: level differs from the approved catalogue")
    if program["status"] != repository.STATUS_ACTIVE:
        issues.append(f"{doc_id}: is not active, but {entry['programme_code']} is an approved 2027 programme")
    for name in METADATA_FIELDS + ("application_intakes",):
        if name in program and program[name] != target[name]:
            issues.append(f"{doc_id}: existing {name} conflicts with the approved catalogue")
    if "eligibility" in data and data["eligibility"] != target["eligibility"]:
        stored_revision = data["eligibility"].get("revision") if isinstance(data["eligibility"], dict) else None
        issues.append(f"{doc_id}: existing eligibility differs from the reviewed object (stored revision "
                      f"{stored_revision}, reviewed revision {target['eligibility']['revision']}); never overwritten")

    changes = tuple((name, copy.deepcopy(target[name])) for name in UPDATE_FIELDS
                    if data.get(name, ABSENT) != target[name])
    if any(name not in UPDATE_FIELDS for name, _ in changes) or any(name in LEGACY_ELIGIBILITY_FIELDS for name, _ in changes):
        issues.append(f"{doc_id}: a planned change is outside the approved field allowlist")
    previous = tuple((name, copy.deepcopy(data.get(name, ABSENT))) for name, _ in changes)
    changed = {name for name, _ in changes}
    projected = {**data, **dict(changes)}
    preserved = tuple(sorted(name for name in data if name not in changed))
    if any(projected[name] != data[name] for name in preserved) or not set(data) <= set(projected):
        issues.append(f"{doc_id}: the planned update would not preserve every existing field")
    label = f"{doc_id} ({entry['programme_code']}) not storable in Firestore"
    issues.extend(storage.describe(storage.fields_issues(dict(changes)), f"{label}, update payload"))
    issues.extend(storage.describe(storage.document_issues(projected, doc_id), f"{label}, projected document"))
    future = program
    try:
        future = repository.normalize_program(doc_id, projected)
    except repository.InvalidProgramDocument as exc:
        issues.append(f"{doc_id}: the migrated document would be invalid ({exc})")
    if changes and stored.update_time is None:
        issues.append(f"{doc_id}: no update time was read, so no write precondition can be formed")
    operation = Operation(OP_UPDATE if changes else OP_NO_CHANGE, doc_id, entry["programme_code"], changes,
                          program["title"], stored.update_time, (), previous, preserved, _unrelated(data),
                          rule_summary(target["eligibility"]))
    return operation, issues, future


def transaction_operations(plan: Plan) -> List[Operation]:
    """The operations a future, separately approved execution would apply (the plan's writes, in order).

    Each one must re-read its document and apply only if update_time still equals `precondition` (CREATE: only if
    the document does not exist), and only the listed fields (field-level, never a replacement document). A blocked
    operation (T101 while its record is protected) is never included. Returns data only; nothing is executed."""
    return [operation for operation in plan.operations
            if operation.kind != OP_NO_CHANGE and not operation.blocked_by]


def apply_plan(*_args: Any, **_kwargs: Any) -> None:
    """Write execution is disabled until a separately approved milestone implements it."""
    raise WritesDisabled("Write execution is disabled in M4-3D4B: this planner never writes.")


# --------------------------------------------------------------------------------------------- plan document
def _json_value(value: Any) -> Any:
    if value is ABSENT:
        return {"present": False}
    return {"present": True, "value": _canonical(value)}


def operation_document(operation: Operation) -> Dict[str, Any]:
    changed = [name for name, _ in operation.changes]
    return {
        "kind": operation.kind, "program_id": operation.program_id, "programme_code": operation.programme_code,
        "current_title": operation.previous_title,
        "changed_fields": changed,
        "changes": {name: _canonical(value) for name, value in operation.changes},
        "previous": {name: _json_value(value) for name, value in operation.previous},
        "preserved_fields": list(operation.preserved),
        "legacy_eligibility_fields_preserved": [name for name in LEGACY_ELIGIBILITY_FIELDS
                                                if name in operation.preserved],
        "unrelated_fields_preserved": list(operation.unrelated),
        "rule": operation.rule,
        "precondition": operation.precondition,
        "blocked_by": list(operation.blocked_by),
        "executable": operation.kind != OP_NO_CHANGE and not operation.blocked_by,
    }


def _operation_key(operation: Operation) -> List[Any]:
    return [operation.kind, operation.program_id, operation.programme_code,
            [[name, value] for name, value in operation.changes], operation.precondition, list(operation.blocked_by)]


def plan_document(plan: Plan, *, project_id: str, manifest: Dict[str, Any], reviewed: Dict[str, Any],
                  before: Snapshot, after: Snapshot) -> Dict[str, Any]:
    """The complete machine-readable plan. Deterministic: no generation time; identical inputs give identical
    output and identical fingerprints."""
    kinds = Counter(operation.kind for operation in plan.operations)
    writes = transaction_operations(plan)
    blocked_creates = sum(1 for op in plan.operations if op.kind == OP_CREATE and op.blocked_by)
    intakes = Counter(token for p in reviewed["programmes"] for token in p["catalogue_metadata"]["application_intakes"])
    states = Counter(p["eligibility"]["verification"]["status"] for p in reviewed["programmes"])
    manifest_fp = fingerprint(manifest)
    reviewed_fp = fingerprint(reviewed)
    operation_set = fingerprint([_operation_key(operation) for operation in writes])
    unchanged = (before.content_fingerprint, before.version_fingerprint) == (after.content_fingerprint,
                                                                            after.version_fingerprint)
    substantive = {
        "planner_version": PLANNER_VERSION,
        "environment": {"mode": "emulator", "project_id": project_id, "firestore_emulator_host": REQUIRED_FIRESTORE_HOST,
                        "auth_emulator_host": REQUIRED_AUTH_HOST, "collection": repository.PROGRAMS_COLLECTION},
        "inputs": {
            "manifest": {"path": "backend/data/catalogue/unikl_catalogue_2027_manifest.json",
                         "manifest_version": manifest["manifest_version"], "fingerprint_sha256": manifest_fp},
            "reviewed_catalogue": {"path": REVIEWED_RELATIVE_PATH, "artefact_status": reviewed["artefact_status"],
                                   "schema_version": reviewed["schema_version"], "fingerprint_sha256": reviewed_fp,
                                   "rule_states": {name: states.get(name, 0) for name in EXPECTED_RULE_STATES},
                                   "application_intakes": {token: intakes.get(token, 0) for token in INTAKE_TOKENS}},
            "fingerprint_method": FINGERPRINT_METHOD,
        },
        "snapshot": {"before": before._asdict(), "after": after._asdict(), "unchanged": unchanged},
        "summary": {
            "documents_read": plan.documents_read, "updates": kinds[OP_UPDATE], "archives": kinds[OP_ARCHIVE],
            "creates": kinds[OP_CREATE], "blocked_creates": blocked_creates, "no_change": kinds[OP_NO_CHANGE],
            "deletions": 0, "document_ids_changed": 0, "conflicts": len(plan.conflicts), "drift": len(plan.drift),
            "executable_operations": len(writes),
        },
        "field_policy": {"update_allowlist": list(UPDATE_FIELDS), "archive_allowlist": list(ARCHIVE_FIELDS),
                         "legacy_eligibility_fields": list(LEGACY_ELIGIBILITY_FIELDS),
                         "registration_dates": "not migrated: the programme record contract has no field for them"},
        "operations": [operation_document(operation) for operation in plan.operations],
        "conflicts": list(plan.conflicts),
        "drift": list(plan.drift),
        "t101_blockers": list(plan.t101_blockers),
        "projected_state": {
            "intermediate_t101_blocked": {"active": plan.planned_active, "archived": plan.planned_archived,
                                          "documents": plan.planned_active + plan.planned_archived},
            "final_target_after_approved_t101": {"active": EXPECTED_PROGRAMMES, "archived": EXPECTED_ARCHIVES,
                                                 "documents": EXPECTED_PROGRAMMES + EXPECTED_ARCHIVES},
        },
        "readiness": {
            "planning": "complete",
            "updates_and_archive": "no conflicts or drift" if plan.permitted_without_t101 else "BLOCKED",
            "t101_create": "BLOCKED" if plan.t101_blockers else "complete",
            "execution": "NOT IMPLEMENTED: a separately approved executor (M4-3D4C) must verify the preconditions",
        },
        "execution_preconditions": {
            "project_id": project_id, "firestore_emulator_host": REQUIRED_FIRESTORE_HOST,
            "reviewed_catalogue_fingerprint": reviewed_fp, "manifest_fingerprint": manifest_fp,
            "expected_document_ids": list(before.document_ids),
            "baseline_content_fingerprint": before.content_fingerprint,
            "baseline_version_fingerprint": before.version_fingerprint,
            "operation_set_fingerprint": operation_set,
            "rules": ["refuse if any fingerprint, document ID or update_time differs from this plan",
                      "apply only the listed fields of each operation (field-level; never a replacement document)",
                      "never create a blocked operation; never delete"],
        },
    }
    return {**substantive, "plan_fingerprint": fingerprint(substantive)}


# ------------------------------------------------------------------------------------------------------ output
def _short(name: str, value: Any) -> str:
    if name == "eligibility" and isinstance(value, dict):
        applicability = value.get("applicability", {})
        return (f"reviewed revision {value.get('revision')} ({value.get('verification', {}).get('status')}; "
                f"applicability {applicability.get('status')}: {', '.join(applicability.get('intakes', []))})")
    if isinstance(value, list):
        return "[" + ", ".join(str(item) for item in value) + "]"
    return str(value)


def _describe(operation: Operation) -> str:
    code = operation.programme_code or "-"
    head = f"    {operation.kind:<9} {code:<5} {operation.program_id}"
    if operation.kind == OP_CREATE:
        if operation.blocked_by:
            return f"{head}: BLOCKED until the T101 record is accepted for import ({CREATE_PRECONDITION})"
        return f"{head}: create with {len(operation.changes)} fields ({CREATE_PRECONDITION})"
    if operation.kind == OP_NO_CHANGE:
        return f"{head}: nothing to change"
    previous = dict(operation.previous)
    parts = []
    for name, value in operation.changes:
        if name == "title":
            parts.append(f"title '{operation.previous_title}' -> '{value}'")
        elif name == "status":
            parts.append(f"status 'active' -> '{value}'")
        elif previous.get(name, ABSENT) is ABSENT:
            parts.append(f"{name} = {_short(name, value)}")
        else:
            parts.append(f"{name} {_short(name, previous[name])} -> {_short(name, value)}")
    kept = sum(1 for name in operation.preserved if name in LEGACY_ELIGIBILITY_FIELDS)
    return (f"{head}: {'; '.join(parts)} [preserved {len(operation.preserved)} fields incl. {kept} legacy eligibility"
            f"{', unrelated ' + ', '.join(operation.unrelated) if operation.unrelated else ''}; "
            f"precondition update_time {operation.precondition}]")


def format_plan(document: Dict[str, Any], plan: Plan) -> List[str]:
    summary, inputs, snap = document["summary"], document["inputs"], document["snapshot"]
    reviewed = inputs["reviewed_catalogue"]
    titles = sum(1 for operation in plan.operations for name, _ in operation.changes
                 if name == "title" and operation.kind == OP_UPDATE)
    states, intakes = reviewed["rule_states"], reviewed["application_intakes"]
    lines = [
        "2027 catalogue migration PLAN (read-only: nothing will be written; write execution is disabled)",
        f"  Planner: {document['planner_version']}; plan fingerprint {document['plan_fingerprint']}",
        f"  Target: Firestore emulator {REQUIRED_FIRESTORE_HOST}, project {document['environment']['project_id']}, "
        f"collection '{repository.PROGRAMS_COLLECTION}'",
        f"  Manifest: version {inputs['manifest']['manifest_version']}, {EXPECTED_PROGRAMMES} programmes "
        f"(Foundation {EXPECTED_LEVELS['Foundation']}, Diploma {EXPECTED_LEVELS['Diploma']}), {EXPECTED_ARCHIVES} "
        f"proposed archive; source '{SOURCE_DOCUMENT}' as at {SOURCE_AS_AT}; fingerprint {inputs['manifest']['fingerprint_sha256']}",
        f"  Reviewed catalogue ({reviewed['artefact_status']}, schema version {reviewed['schema_version']}): "
        f"fingerprint {reviewed['fingerprint_sha256']}; rules {states['provisional']} provisional, "
        f"{states['incomplete']} incomplete, {states['verified']} verified; intakes "
        + ", ".join(f"{token} {count}" for token, count in intakes.items()),
        f"  Documents read: {summary['documents_read']} (active {snap['before']['counts']['active']}, archived "
        f"{snap['before']['counts']['archived']})",
        f"  Snapshot before: content {snap['before']['content_fingerprint']}, versions {snap['before']['version_fingerprint']}",
        f"  Snapshot after:  content {snap['after']['content_fingerprint']}, versions {snap['after']['version_fingerprint']}"
        f" -> {'UNCHANGED' if snap['unchanged'] else 'CHANGED DURING PLANNING'}",
        f"  Update allowlist: {', '.join(UPDATE_FIELDS)}; archive: status only; registration dates not migrated",
        "  Operations (manifest order):",
    ]
    lines.extend(_describe(operation) for operation in plan.operations)
    lines.append(f"  Summary: {OP_UPDATE} {summary['updates']} (title changes {titles}), {OP_NO_CHANGE} "
                 f"{summary['no_change']}, {OP_CREATE} {summary['creates']}"
                 f"{' (blocked)' if plan.t101_blockers else ''}, {OP_ARCHIVE} {summary['archives']}; "
                 "document IDs changed: 0; deletions: 0")
    lines.append(f"  Planned state: {plan.planned_active} active, {plan.planned_archived} archived, "
                 f"{plan.planned_active + plan.planned_archived} documents "
                 f"(full 2027 target: {EXPECTED_PROGRAMMES} active, {EXPECTED_ARCHIVES} archived, "
                 f"{EXPECTED_PROGRAMMES + EXPECTED_ARCHIVES} documents)")
    lines.append(f"  Conflicts: {len(plan.conflicts)}")
    lines.extend(f"    - {conflict}" for conflict in plan.conflicts[:MAX_LISTED])
    if len(plan.conflicts) > MAX_LISTED:
        lines.append(f"    - ... and {len(plan.conflicts) - MAX_LISTED} more")
    lines.append(f"  Unexpected differences from the approved planning baseline: {len(plan.drift)}")
    lines.extend(f"    - {item}" for item in plan.drift[:MAX_LISTED])
    if len(plan.drift) > MAX_LISTED:
        lines.append(f"    - ... and {len(plan.drift) - MAX_LISTED} more")
    lines.append(f"  T101 blocking conditions: {len(plan.t101_blockers)}")
    lines.extend(f"    - {blocker}" for blocker in plan.t101_blockers)
    lines.append(f"  Migration without T101 (updates and archive only): "
                 f"{'no conflicts' if plan.permitted_without_t101 else 'BLOCKED by conflicts or drift'}")
    lines.append(f"  FULL MIGRATION: {'READY' if plan.full_migration_ready else 'BLOCKED'} "
                 "(execution stays disabled until separately approved)")
    lines.append("  Planning readiness is not execution readiness: no executor exists (M4-3D4C).")
    return lines


# ----------------------------------------------------------------------------------------------------- command
def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.migrate_catalogue_2027_emulator",
        description="Emulator-only, read-only migration planner for the approved 2027 catalogue.")
    parser.add_argument("--apply", action="store_true",
                        help="NOT AVAILABLE: write execution is disabled in this phase")
    parser.add_argument("--json", action="store_true",
                        help="print the complete machine-readable plan (JSON) instead of the summary")
    args = parser.parse_args(argv)
    if args.apply:
        raise PlannerRefused("write execution is disabled in M4-3D4B; --apply is not available.")
    return args


def _refuse(out: Callable[[str], None], message: str, errors: Sequence[str] = ()) -> int:
    out(f"Refused: {message}")
    for error in list(errors)[:MAX_LISTED]:
        out(f"  - {error}")
    return EXIT_REFUSED


def run(argv: Optional[Sequence[str]] = None, *,
        connect_fn: Callable[[], Any] = connect,
        manifest_fn: Callable[[], Any] = load_manifest,
        reviewed_fn: Callable[[], Any] = load_reviewed,
        baseline_fn: Callable[[], Any] = load_baseline,
        draft_fn: Callable[[], Any] = load_t101_draft,
        out: Callable[[str], None] = print) -> int:
    try:
        args = parse_args(argv)
        project_id = check_emulator_environment()
    except PlannerRefused as exc:
        return _refuse(out, str(exc))

    try:
        manifest = manifest_fn()
    except (OSError, ValueError) as exc:
        return _refuse(out, f"the approved manifest could not be read ({type(exc).__name__}).")
    errors = validate_manifest(manifest)
    if errors:
        return _refuse(out, "the approved manifest is not valid:", errors)
    try:
        reviewed = reviewed_fn()
    except (OSError, ValueError) as exc:
        return _refuse(out, f"the reviewed catalogue could not be read ({type(exc).__name__}).")
    errors = validate_reviewed(reviewed, manifest)
    if errors:
        return _refuse(out, "the reviewed catalogue is not valid for planning:", errors)
    try:
        baseline = baseline_fn()
    except (OSError, ValueError) as exc:
        return _refuse(out, f"the planning baseline could not be read ({type(exc).__name__}).")
    errors = validate_baseline(baseline)
    if errors:
        return _refuse(out, "the planning baseline is not valid:", errors)

    try:
        draft = draft_fn()
    except (OSError, ValueError):
        draft = "unreadable"
    t101_blockers, t101_document = assess_t101(draft, t101_entry(manifest), reviewed)

    try:
        db = connect_fn()
    except PlannerRefused as exc:
        return _refuse(out, str(exc))
    except Exception as exc:  # emulator unreachable or SDK failure: report the type only
        return _refuse(out, f"the Firestore emulator could not be used ({type(exc).__name__}).")
    try:
        documents = read_programmes(db)
        before = snapshot(documents)
        plan = build_plan(manifest, reviewed, documents, t101_blockers, t101_document, baseline)
        after = snapshot(read_programmes(db))
    except Exception as exc:
        out(f"Not permitted: the programmes could not be read ({type(exc).__name__}).")
        return EXIT_BLOCKED
    if (before.content_fingerprint, before.version_fingerprint) != (after.content_fingerprint,
                                                                    after.version_fingerprint):
        plan = plan._replace(conflicts=plan.conflicts + (
            "the programmes collection changed while the plan was produced; the plan is stale",))

    document = plan_document(plan, project_id=project_id, manifest=manifest, reviewed=reviewed,
                             before=before, after=after)
    if args.json:
        out(json.dumps(document, indent=2, ensure_ascii=True))
    else:
        for line in format_plan(document, plan):
            out(line)
    return EXIT_READY if plan.full_migration_ready else EXIT_BLOCKED


def main() -> int:
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
