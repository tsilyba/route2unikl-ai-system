# backend/scripts/execute_catalogue_2027_emulator.py
"""
EMULATOR-ONLY migration EXECUTOR for the approved 2027 catalogue plan (Milestone M4-3D4C.1).

It applies ONE previously reviewed and approved plan (M4-3D4B) and nothing else: 34 field-level programme updates
and one status-only archive, in ONE atomic Firestore WriteBatch whose every update carries the exact
last-update-time precondition read in the approved baseline. No create, no set, no delete; T101 stays blocked.

    NOT AUTHORISED TO RUN against any database until the owner separately approves M4-3D4C.2.

Modes (from backend/):

    python -m scripts.execute_catalogue_2027_emulator --plan PLAN --offline
        Validates the saved plan file against the approved evidence and the committed sources. Reads local files
        only; no environment, Firebase or network is touched.
    python -m scripts.execute_catalogue_2027_emulator --plan PLAN
        (default, non-mutating) additionally verifies the emulator environment, connects and reads the `programs`
        collection to report whether the approved baseline is still exactly present. Never writes, never backs up.
    python -m scripts.execute_catalogue_2027_emulator --plan PLAN --execute \
            --approve-plan-fingerprint <approved plan fingerprint> --confirm-project demo-route2unikl \
            --backup-dir <directory outside the repository>
        The only write path: validation, fresh-baseline verification, a lossless local backup verified by read-back,
        batch construction and validation, a final re-read, ONE commit (SDK retries disabled), then read-only
        post-verification or reconciliation. There is no force, bypass or ignore option, and a stale plan is never
        accepted or regenerated automatically.

Binding: the approved fingerprints and the 35 baseline update times are constants of this module (APPROVED). The
saved plan file must match its approved raw SHA-256, and its complete content must equal the plan rebuilt here from
the committed manifest, reviewed artefact, runtime baseline and T101 draft with the planner's own functions. A plan
that carries self-consistent but different checksums is therefore rejected.

Outcomes (machine-readable, printed as JSON; an execution record is also kept next to the backup):
  validation_rejected, stale_plan, backup_failed, commit_rejected, committed_verified,
  committed_verification_failed, commit_outcome_unknown; database state: expected_post_state, original_baseline,
  divergent, unavailable. An ambiguous commit is reconciled READ-ONLY; nothing is retried or rolled back
  automatically. Recovery is manual and separately authorised (docs/CATALOGUE_2027_MIGRATION.md).

Exit codes: 0 = checks passed (offline/check) or committed and verified; 1 = refused, stale or not verified;
            2 = ambiguous or divergent outcome needing manual reconciliation.
"""
import argparse
import base64
import copy
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from types import MappingProxyType
from typing import Any, Callable, Dict, List, Mapping, NamedTuple, Optional, Sequence, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from services import eligibility_schema as schema  # noqa: E402
from services import firestore_storage as storage  # noqa: E402
from services import program_repository as repository  # noqa: E402

EXECUTOR_VERSION = "M4-3D4C-R1.1"
REPOSITORY_ROOT = BACKEND_DIR.parent
REQUIRED_PROJECT_ID = planner.REQUIRED_PROJECT_ID
REQUIRED_FIRESTORE_HOST = planner.REQUIRED_FIRESTORE_HOST
COLLECTION = repository.PROGRAMS_COLLECTION
COMMIT_TIMEOUT_SECONDS = 60.0
MAX_BATCH_WRITES = 500                       # Firestore limit per commit
MAX_REQUEST_BYTES = 9 * 1024 * 1024          # below the 10 MiB Firestore request limit
EXPECTED_UPDATES = 34
EXPECTED_ARCHIVES = 1
T101_ID = "unikl_mestech_diploma_nursing"
M101_ID = "unikl_miat_diploma_aeroplane_maintenance"

# The 35 existing programme documents of the approved baseline and their update times as read in the approved
# M4-3D4B dry run (one M4-2 import batch). Part of the approval, not of the plan file.
_BASELINE_IDS = (
    "unikl_bis_foundation_business", "unikl_bmi_diploma_electrical_electronics", "unikl_bmi_foundation_arts",
    "unikl_mestech_diploma_medical_health_sciences", "unikl_mestech_diploma_medical_lab_tech",
    "unikl_mfi_diploma_automotive_maintenance", "unikl_mfi_diploma_welding", "unikl_miat_diploma_aeroplane_maintenance",
    "unikl_miat_diploma_avionics_maintenance", "unikl_micet_diploma_chemical_engineering",
    "unikl_micet_diploma_chemical_food", "unikl_micet_foundation_science", "unikl_midi_diploma_railway_system",
    "unikl_midi_foundation_creative_art_design", "unikl_midi_foundation_science_tech", "unikl_miit_diploma_animation",
    "unikl_miit_diploma_it", "unikl_miit_diploma_multimedia", "unikl_miit_diploma_networking",
    "unikl_miit_foundation_computer", "unikl_miit_foundation_korean_engineering", "unikl_mimet_diploma_marine_electrical",
    "unikl_mimet_diploma_marine_engineering", "unikl_mimet_diploma_maritime_management",
    "unikl_mimet_diploma_naval_architecture", "unikl_mitec_diploma_industrial_logistics",
    "unikl_msi_diploma_industrial_automation", "unikl_msi_diploma_mechanical_design", "unikl_msi_foundation_science_arts",
    "unikl_rcmp_diploma_medical_imaging", "unikl_rcmp_diploma_nursing", "unikl_rcmp_diploma_pharmacy",
    "unikl_rcmp_diploma_physiotherapy", "unikl_rcmp_foundation_medical_mbbs", "unikl_rcmp_foundation_medical_pharmacy",
)
_BASELINE_UPDATE_TIME = "2026-12-01T01:27:42.837264+00:00"


class ApprovedPlan(NamedTuple):
    plan_fingerprint: str
    plan_file_sha256: str
    reviewed_fingerprint: str
    manifest_fingerprint: str
    baseline_content_fingerprint: str
    baseline_version_fingerprint: str
    operation_set_fingerprint: str
    planner_version: str
    source_checkpoint: str
    update_times: Mapping[str, str]
    expected_post_fingerprint: Optional[str] = None   # when set, the rebuilt expected post-state must match it


BASELINE_UPDATE_TIMES = MappingProxyType({doc_id: _BASELINE_UPDATE_TIME for doc_id in _BASELINE_IDS})

# The M4-3D4B plan approved for M4-3D4C.2. Firestore REJECTED its commit on 3 Dec 2026 (InvalidArgument: "Nested arrays
# are not allowed" in T07's eligibility); nothing was applied. It must never be executed again: it is kept only so
# that it, or any approval naming it, is refused explicitly.
REJECTED_PLAN = ApprovedPlan(
    plan_fingerprint="bbddbf73340f03cc209d7c0990f4962dece3b5a2bea23de6bc193145a467863e",
    plan_file_sha256="c7ff3ad2db210d7487155bc0e9fc86dab7921377fca356d50126b3675fb9e7b3",
    reviewed_fingerprint="f594a3dd4ea09c0afecb9dc5c07d3f048ed10667dc9e10e9145eab819f42a2b6",
    manifest_fingerprint="a4f0ea3022c1573318151975c175a5fa37fe072a51bb73a1b4dfe738ea873716",
    baseline_content_fingerprint="47ed9e182d2417438335e45e532e95f4dc9d52184a8a97bea3d51c12516983d7",
    baseline_version_fingerprint="25f7c86d96cf1c3cf3d264eb32267102b85f8a44a0273e8af3750ae036eaeb17",
    operation_set_fingerprint="44aceb0e9cb96884975b5d0cf1ba9c7e812261fd59e1372e58c0d989fa69410a",
    planner_version="M4-3D4B.1",
    source_checkpoint="1774de4ec1cbefe67f9c29482f7b6369d49def0f",
    update_times=BASELINE_UPDATE_TIMES,
    expected_post_fingerprint="37c8d15065949dd5c6dcc11fb848c496fbba6baefc81be66c710511123c0ce70",
)
REJECTED_REASON = ("rejected by Firestore on 3 Dec 2026 (M4-3D4C.2: InvalidArgument, nested arrays in T07's "
                   "eligibility); it must never be executed again")
REJECTED_IDENTIFIERS = frozenset({REJECTED_PLAN.plan_fingerprint, REJECTED_PLAN.plan_file_sha256,
                                  REJECTED_PLAN.operation_set_fingerprint})

# The corrected M4-3D4C-R1 plan, APPROVED BY THE OWNER FOR EXECUTOR BINDING on 3 Dec 2026 (T07 revision 2; read-only
# dry run against the original baseline). Binding is not authorisation to run: --execute still requires the approved
# plan fingerprint, --confirm-project and a backup directory, and the owner's separate authorisation of the run.
# source_checkpoint is the remediation commit that produced the corrected artefact, manifest and planner.
APPROVED: Optional[ApprovedPlan] = ApprovedPlan(
    plan_fingerprint="589add11f94b18e036a747f10560b3c52498dd9497003067eb76abb60600af01",
    plan_file_sha256="a7da96266a886797bc7ec0b42a761d141032d378a7c9ceb25e6eadaf2f85dc64",
    reviewed_fingerprint="ed9ede0f160db2272d5792ecfbf9147eaebcaaba76e2627d3ada0e81fac9cef3",
    manifest_fingerprint="a87f5cc94875a94171d6595d4090ec9cf20be6942528b97ff576eaa02064e229",
    baseline_content_fingerprint="47ed9e182d2417438335e45e532e95f4dc9d52184a8a97bea3d51c12516983d7",
    baseline_version_fingerprint="25f7c86d96cf1c3cf3d264eb32267102b85f8a44a0273e8af3750ae036eaeb17",
    operation_set_fingerprint="24cf1d1c71358439d7f751d86482fc323389d5edf6c28203ed97b28355c1b5b6",
    planner_version="M4-3D4B.2",
    source_checkpoint="61676fda1c9fbf37398b485cd316d28f447446d7",
    update_times=BASELINE_UPDATE_TIMES,
    expected_post_fingerprint="b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8",
)
NO_APPROVAL = ("no migration plan is approved for this executor: the M4-3D4B plan was " + REJECTED_REASON)

# Outcomes and database states (machine-readable).
VALIDATION_REJECTED = "validation_rejected"
STALE_PLAN = "stale_plan"
BACKUP_FAILED = "backup_failed"
COMMIT_REJECTED = "commit_rejected"
COMMITTED_VERIFIED = "committed_verified"
COMMITTED_VERIFICATION_FAILED = "committed_verification_failed"
COMMIT_OUTCOME_UNKNOWN = "commit_outcome_unknown"
CHECK_PASSED = "check_passed"                 # offline or read-only check: the plan could be executed
STATE_EXPECTED_POST = "expected_post_state"
STATE_ORIGINAL_BASELINE = "original_baseline"
STATE_DIVERGENT = "divergent"
STATE_UNAVAILABLE = "unavailable"
STATE_NOT_READ = "not_read"

# Errors after which the server certainly applied nothing (the batch is atomic). Anything else is ambiguous.
_DEFINITIVE_REJECTIONS = ("FailedPrecondition", "InvalidArgument", "PermissionDenied", "NotFound", "AlreadyExists",
                          "Unauthenticated", "OutOfRange")

EXIT_OK = 0
EXIT_REFUSED = 1
EXIT_MANUAL = 2


class ExecutorRefused(Exception):
    """A check failed before any write. `outcome` is the machine-readable classification."""

    def __init__(self, outcome: str, reasons: Sequence[str]):
        super().__init__("; ".join(reasons))
        self.outcome = outcome
        self.reasons = list(reasons)


class Sources(NamedTuple):
    manifest: Any
    reviewed: Any
    baseline: Any
    draft: Any


class ValidatedPlan(NamedTuple):
    document: Dict[str, Any]                        # the saved plan (as approved)
    writes: Tuple[planner.Operation, ...]           # the 35 approved operations, manifest order
    baseline: Dict[str, Dict[str, Any]]             # approved baseline document contents
    expected_post: Dict[str, Dict[str, Any]]        # exact expected contents after the migration
    expected_post_fingerprint: str


class FreshDocument(NamedTuple):
    data: Any
    update_time: Any        # the SDK timestamp object, full precision (used for the precondition)
    update_time_text: Optional[str]


class QueuedUpdate(NamedTuple):
    doc_id: str
    fields: Dict[str, Any]
    precondition: Any


# --------------------------------------------------------------------------------------------- loading sources
def load_sources() -> Sources:
    return Sources(planner.load_manifest(), planner.load_reviewed(), planner.load_baseline(), planner.load_t101_draft())


def read_plan_file(path: Path) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


def _json_normal(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=True))


# -------------------------------------------------------------------------------------------- plan validation
def rebuild_approved_plan(sources: Sources, approved: Optional[ApprovedPlan] = APPROVED):
    """The approved plan rebuilt from the committed sources and the approved baseline update times, with the
    planner's own functions. Returns (plan, plan document, baseline documents)."""
    approved = _approval(approved)
    errors = planner.validate_manifest(sources.manifest)
    if errors:
        raise ExecutorRefused(VALIDATION_REJECTED, ["the committed manifest is not valid"] + errors[:5])
    if planner.fingerprint(sources.manifest) != approved.manifest_fingerprint:
        raise ExecutorRefused(VALIDATION_REJECTED, ["the committed manifest differs from the approved manifest"])
    errors = planner.validate_reviewed(sources.reviewed, sources.manifest)
    if errors:
        raise ExecutorRefused(VALIDATION_REJECTED, ["the reviewed artefact is not valid"] + errors[:5])
    if planner.fingerprint(sources.reviewed) != approved.reviewed_fingerprint:
        raise ExecutorRefused(VALIDATION_REJECTED, ["the reviewed artefact differs from the approved artefact"])
    errors = planner.validate_baseline(sources.baseline)
    if errors:
        raise ExecutorRefused(VALIDATION_REJECTED, ["the planning baseline is not valid"] + errors[:5])
    records = {record["program_id"]: record for record in sources.baseline}
    if set(records) != set(approved.update_times):
        raise ExecutorRefused(VALIDATION_REJECTED, ["the baseline documents differ from the approved document IDs"])
    documents = {doc_id: planner.StoredDocument({**copy.deepcopy(records[doc_id]), "status": repository.STATUS_ACTIVE},
                                                approved.update_times[doc_id]) for doc_id in sorted(records)}
    blockers, t101_document = planner.assess_t101(sources.draft, planner.t101_entry(sources.manifest), sources.reviewed)
    if not blockers or t101_document is not None:
        raise ExecutorRefused(VALIDATION_REJECTED, ["T101 is no longer blocked: creating it needs a separately "
                                                    "approved plan; this executor never creates documents"])
    plan = planner.build_plan(sources.manifest, sources.reviewed, documents, blockers, None, sources.baseline)
    snap = planner.snapshot(documents)
    document = planner.plan_document(plan, project_id=REQUIRED_PROJECT_ID, manifest=sources.manifest,
                                     reviewed=sources.reviewed, before=snap, after=snap)
    return plan, _json_normal(document), {doc_id: stored.data for doc_id, stored in documents.items()}


def _approval(approved: Optional[ApprovedPlan]) -> ApprovedPlan:
    """The approval to use; refuses when none exists or when it names the rejected plan."""
    if approved is None:
        raise ExecutorRefused(VALIDATION_REJECTED, [NO_APPROVAL])
    if {approved.plan_fingerprint, approved.plan_file_sha256, approved.operation_set_fingerprint} & REJECTED_IDENTIFIERS:
        raise ExecutorRefused(VALIDATION_REJECTED, ["the approval names the M4-3D4B plan, which was " + REJECTED_REASON])
    return approved


def storage_problems(validated: "ValidatedPlan") -> List[str]:
    """Firestore storage problems of every update payload and of the whole expected post-migration collection."""
    problems: List[str] = []
    for operation in validated.writes:
        label = f"{operation.program_id} ({operation.programme_code or 'archive'}) not storable in Firestore"
        problems.extend(storage.describe(storage.fields_issues(dict(operation.changes)), f"{label}, update payload"))
    for doc_id in sorted(validated.expected_post):
        problems.extend(storage.describe(storage.document_issues(validated.expected_post[doc_id], doc_id),
                                         f"{doc_id} not storable in Firestore, expected post-state"))
    return problems


def validate_plan(raw: bytes, sources: Sources, approved: Optional[ApprovedPlan] = APPROVED) -> ValidatedPlan:
    """Every check that needs no database. Raises ExecutorRefused(VALIDATION_REJECTED) on any failure."""
    approved = _approval(approved)
    reasons: List[str] = []
    if hashlib.sha256(raw).hexdigest() in REJECTED_IDENTIFIERS:
        raise ExecutorRefused(VALIDATION_REJECTED, ["this is the M4-3D4B plan file, which was " + REJECTED_REASON])
    if hashlib.sha256(raw).hexdigest() != approved.plan_file_sha256:
        reasons.append("the plan file is not the approved file (raw SHA-256 differs)")
    try:
        saved = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ExecutorRefused(VALIDATION_REJECTED, reasons + ["the plan file is not valid JSON"]) from None
    if not isinstance(saved, dict) or saved.get("planner_version") != approved.planner_version:
        raise ExecutorRefused(VALIDATION_REJECTED, reasons + ["the plan is not an approved planner plan"])

    if saved.get("plan_fingerprint") in REJECTED_IDENTIFIERS:
        raise ExecutorRefused(VALIDATION_REJECTED, ["this is the M4-3D4B plan, which was " + REJECTED_REASON])
    substantive = {key: value for key, value in saved.items() if key != "plan_fingerprint"}
    if planner.fingerprint(substantive) != saved.get("plan_fingerprint"):
        reasons.append("the plan's own fingerprint does not match its content")
    if saved.get("plan_fingerprint") != approved.plan_fingerprint:
        reasons.append("the plan fingerprint is not the approved plan fingerprint")
    plan, rebuilt, baseline = rebuild_approved_plan(sources, approved)
    if rebuilt.get("plan_fingerprint") != approved.plan_fingerprint:
        reasons.append("the committed sources no longer reproduce the approved plan")
    if saved != rebuilt:
        differing = sorted(key for key in set(saved) | set(rebuilt) if saved.get(key) != rebuilt.get(key))
        reasons.append("the plan content differs from the approved plan rebuilt from the committed sources: "
                       + ", ".join(differing))

    writes = tuple(planner.transaction_operations(plan))
    reasons.extend(_check_operations(plan, writes, saved, sources, approved))
    expected_post = {doc_id: copy.deepcopy(data) for doc_id, data in baseline.items()}
    for operation in writes:
        for name, value in operation.changes:
            expected_post[operation.program_id][name] = copy.deepcopy(value)
    post_fingerprint = planner.snapshot({doc_id: planner.StoredDocument(data, None)
                                         for doc_id, data in expected_post.items()}).content_fingerprint
    validated = ValidatedPlan(saved, writes, baseline, expected_post, post_fingerprint)
    if approved.expected_post_fingerprint is not None and post_fingerprint != approved.expected_post_fingerprint:
        reasons.append("the expected post-migration state differs from the approved expected post-state fingerprint")
    reasons.extend(storage_problems(validated))   # M4-3D4C-R1: refuse anything Firestore would reject
    if reasons:
        raise ExecutorRefused(VALIDATION_REJECTED, reasons)
    return validated


def _check_operations(plan, writes, saved, sources: Sources, approved: ApprovedPlan) -> List[str]:
    """Explicit checks of the approved operation set (defence in depth beyond the full-content comparison)."""
    reasons: List[str] = []
    operation_set = planner.fingerprint([planner._operation_key(operation) for operation in writes])
    if operation_set != approved.operation_set_fingerprint:
        reasons.append("the rebuilt operation set is not the approved operation set")
    if saved.get("execution_preconditions", {}).get("operation_set_fingerprint") != approved.operation_set_fingerprint:
        reasons.append("the plan's operation-set fingerprint is not the approved one")
    expected_inputs = {"reviewed": approved.reviewed_fingerprint, "manifest": approved.manifest_fingerprint}
    inputs = saved.get("inputs", {})
    if inputs.get("reviewed_catalogue", {}).get("fingerprint_sha256") != expected_inputs["reviewed"] \
            or inputs.get("manifest", {}).get("fingerprint_sha256") != expected_inputs["manifest"]:
        reasons.append("the plan's input fingerprints are not the approved ones")
    snap = saved.get("snapshot", {})
    if snap.get("before", {}).get("content_fingerprint") != approved.baseline_content_fingerprint \
            or snap.get("before", {}).get("version_fingerprint") != approved.baseline_version_fingerprint:
        reasons.append("the plan's baseline fingerprints are not the approved ones")
    environment = saved.get("environment", {})
    if environment.get("project_id") != REQUIRED_PROJECT_ID or environment.get("collection") != COLLECTION:
        reasons.append("the plan targets another project or collection")
    if plan.conflicts or plan.drift or saved.get("conflicts") or saved.get("drift"):
        reasons.append("the plan contains conflicts or drift")
    kinds = [operation.kind for operation in writes]
    if kinds.count(planner.OP_UPDATE) != EXPECTED_UPDATES or kinds.count(planner.OP_ARCHIVE) != EXPECTED_ARCHIVES \
            or len(writes) != EXPECTED_UPDATES + EXPECTED_ARCHIVES:
        reasons.append("the plan must contain exactly 34 updates and 1 archive")
    ids = [operation.program_id for operation in writes]
    if len(set(ids)) != len(ids) or set(ids) != set(approved.update_times):
        reasons.append("the affected documents must be exactly the 35 approved document IDs, once each")
    if any(operation.kind not in (planner.OP_UPDATE, planner.OP_ARCHIVE) for operation in writes):
        reasons.append("only UPDATE and ARCHIVE operations may be executed")
    creates = [operation for operation in plan.operations if operation.kind == planner.OP_CREATE]
    if [operation.program_id for operation in creates] != [T101_ID] or not creates[0].blocked_by or creates[0].changes:
        reasons.append("T101 must remain a blocked create with no changes")
    if any(op.get("kind") not in ("UPDATE", "ARCHIVE", "CREATE") for op in saved.get("operations", [])):
        reasons.append("the plan contains an operation kind that is never authorised")
    reviewed = planner.reviewed_by_id(sources.reviewed)
    for operation in writes:
        fields = [name for name, _ in operation.changes]
        if operation.kind == planner.OP_ARCHIVE:
            if operation.changes != (("status", repository.STATUS_ARCHIVED),):
                reasons.append(f"{operation.program_id}: the archive may change status only")
            continue
        if any(name not in planner.UPDATE_FIELDS for name in fields) or not fields:
            reasons.append(f"{operation.program_id}: changes outside the approved field allowlist")
        if ("title" in fields) != (operation.program_id == M101_ID):
            reasons.append(f"{operation.program_id}: title may change for M101 only")
        changes = dict(operation.changes)
        entry = reviewed[operation.program_id]
        if changes.get("eligibility") != entry["eligibility"] \
                or changes.get("application_intakes") != entry["catalogue_metadata"]["application_intakes"]:
            reasons.append(f"{operation.program_id}: eligibility or intakes differ from the reviewed artefact")
        if changes.get("eligibility", {}).get("verification", {}).get("status") not in ("provisional", "incomplete"):
            reasons.append(f"{operation.program_id}: a rule may only be provisional or incomplete")
        if operation.precondition != approved.update_times.get(operation.program_id):
            reasons.append(f"{operation.program_id}: precondition differs from the approved baseline update time")
    return reasons


# ----------------------------------------------------------------------------------------- environment / client
def verify_client(db: Any) -> None:
    """The connected client must target exactly the local emulator project (not only the environment)."""
    if getattr(db, "project", None) != REQUIRED_PROJECT_ID or getattr(db, "_emulator_host", None) != REQUIRED_FIRESTORE_HOST:
        raise ExecutorRefused(VALIDATION_REJECTED, ["the Firestore client does not target the local emulator project "
                                                    "demo-route2unikl at 127.0.0.1:8080"])


def check_approval(fingerprint_value: Optional[str], project: Optional[str],
                   approved: Optional[ApprovedPlan] = APPROVED) -> None:
    approved = _approval(approved)
    if fingerprint_value != approved.plan_fingerprint:
        raise ExecutorRefused(VALIDATION_REJECTED, ["--approve-plan-fingerprint must be the approved plan fingerprint"])
    if project != REQUIRED_PROJECT_ID:
        raise ExecutorRefused(VALIDATION_REJECTED, [f"--confirm-project must be {REQUIRED_PROJECT_ID}"])


# ------------------------------------------------------------------------------------------------ fresh state
def read_collection(db: Any) -> Dict[str, FreshDocument]:
    """Every document of `programs` only, with its full-precision update time. Read-only."""
    documents: Dict[str, FreshDocument] = {}
    for item in db.collection(COLLECTION).stream():
        stamp = getattr(item, "update_time", None)
        documents[item.id] = FreshDocument(item.to_dict(), stamp, planner._timestamp(stamp))
    return documents


def _stored(fresh: Dict[str, FreshDocument]) -> Dict[str, planner.StoredDocument]:
    return {doc_id: planner.StoredDocument(doc.data, doc.update_time_text) for doc_id, doc in fresh.items()}


def classify_state(fresh: Dict[str, FreshDocument], validated: ValidatedPlan,
                   approved: Optional[ApprovedPlan] = APPROVED) -> Tuple[str, List[str]]:
    """Compare a complete read with the approved baseline and the expected post-state (never counts alone)."""
    reasons: List[str] = []
    ids = set(fresh)
    expected_ids = set(approved.update_times)
    if ids != expected_ids:
        missing, extra = sorted(expected_ids - ids), sorted(ids - expected_ids)
        if missing:
            reasons.append("missing documents: " + ", ".join(missing))
        if extra:
            reasons.append("unexpected documents: " + ", ".join(extra))
        return STATE_DIVERGENT, reasons
    contents = {doc_id: doc.data for doc_id, doc in fresh.items()}
    if contents == validated.expected_post:
        return STATE_EXPECTED_POST, []
    snap = planner.snapshot(_stored(fresh))
    if contents == validated.baseline and snap.content_fingerprint == approved.baseline_content_fingerprint:
        if snap.version_fingerprint == approved.baseline_version_fingerprint and _precise(fresh):
            return STATE_ORIGINAL_BASELINE, []
        return STATE_DIVERGENT, ["the baseline content is present but update times differ from the approved "
                                 "baseline (changed and restored, or rewritten): stale"]
    changed = sorted(doc_id for doc_id in ids
                     if contents[doc_id] not in (validated.baseline[doc_id], validated.expected_post[doc_id]))
    partial = sorted(doc_id for doc_id in ids if contents[doc_id] == validated.expected_post[doc_id]
                     and contents[doc_id] != validated.baseline[doc_id])
    if changed:
        reasons.append("documents matching neither the baseline nor the expected post-state: " + ", ".join(changed))
    if partial:
        reasons.append(f"{len(partial)} document(s) already in the expected post-state while others are not")
    return STATE_DIVERGENT, reasons


def _precise(fresh: Dict[str, FreshDocument]) -> bool:
    """The approved update times were recorded to the microsecond: a timestamp with extra nanoseconds is not proven
    equal to the approved one."""
    return all(getattr(doc.update_time, "nanosecond", 0) % 1000 == 0 for doc in fresh.values())


def verify_fresh_baseline(fresh: Dict[str, FreshDocument], validated: ValidatedPlan, sources: Sources,
                          approved: Optional[ApprovedPlan] = APPROVED) -> None:
    """Raise ExecutorRefused(STALE_PLAN) unless the database is EXACTLY the approved baseline (identities, contents,
    update times) and the planner, run on this fresh read, produces exactly the approved operations."""
    state, reasons = classify_state(fresh, validated, approved)
    if state == STATE_EXPECTED_POST:
        raise ExecutorRefused(STALE_PLAN, ["the database already matches the complete expected post-migration state; "
                                           "the approved plan must not be applied again"])
    if state != STATE_ORIGINAL_BASELINE:
        raise ExecutorRefused(STALE_PLAN, ["the database is not the approved baseline"] + reasons)
    if T101_ID in fresh:
        raise ExecutorRefused(STALE_PLAN, ["T101 exists"])
    if sum(1 for doc in fresh.values() if isinstance(doc.data, dict) and doc.data.get("status") == "active") != 35:
        raise ExecutorRefused(STALE_PLAN, ["the baseline must hold exactly 35 active documents"])
    blockers, _ = planner.assess_t101(sources.draft, planner.t101_entry(sources.manifest), sources.reviewed)
    plan = planner.build_plan(sources.manifest, sources.reviewed, _stored(fresh), blockers, None, sources.baseline)
    fresh_writes = [planner._operation_key(op) for op in planner.transaction_operations(plan)]
    if plan.conflicts or plan.drift or fresh_writes != [planner._operation_key(op) for op in validated.writes]:
        raise ExecutorRefused(STALE_PLAN, ["the operations planned from the fresh read differ from the approved plan"])


# ----------------------------------------------------------------------------------------------------- backup
def encode_value(value: Any) -> Dict[str, Any]:
    """Lossless, type-tagged encoding of a Firestore value (never a lossy string conversion)."""
    if value is None:
        return {"t": "null"}
    if isinstance(value, bool):
        return {"t": "bool", "v": value}
    if isinstance(value, int):
        return {"t": "int", "v": str(value)}
    if isinstance(value, float):
        return {"t": "float", "v": repr(value)}
    if isinstance(value, str):
        return {"t": "string", "v": value}
    if isinstance(value, bytes):
        return {"t": "bytes", "v": base64.b64encode(value).decode("ascii")}
    if isinstance(value, list):
        return {"t": "array", "v": [encode_value(item) for item in value]}
    if isinstance(value, dict):
        return {"t": "map", "v": {str(key): encode_value(item) for key, item in value.items()}}
    if isinstance(value, datetime.datetime):
        return {"t": "timestamp", "v": _rfc3339(value)}
    if hasattr(value, "latitude") and hasattr(value, "longitude"):
        return {"t": "geopoint", "v": [repr(float(value.latitude)), repr(float(value.longitude))]}
    path = getattr(value, "path", None)
    if isinstance(path, str) and hasattr(value, "parent"):
        return {"t": "reference", "v": path}
    raise BackupError(f"unsupported value type {type(value).__name__}")


def decode_value(encoded: Dict[str, Any]) -> Any:
    kind, value = encoded["t"], encoded.get("v")
    if kind == "null":
        return None
    if kind == "bool":
        return bool(value)
    if kind == "int":
        return int(value)
    if kind == "float":
        return float(value)
    if kind == "string":
        return value
    if kind == "bytes":
        return base64.b64decode(value)
    if kind == "array":
        return [decode_value(item) for item in value]
    if kind == "map":
        return {key: decode_value(item) for key, item in value.items()}
    if kind == "timestamp":
        return _from_rfc3339(value)
    if kind == "geopoint":
        return {"__geopoint__": [float(value[0]), float(value[1])]}
    if kind == "reference":
        return {"__reference__": value}
    raise BackupError(f"unknown encoded type {kind}")


def _rfc3339(value: Any) -> str:
    rfc = getattr(value, "rfc3339", None)
    if callable(rfc):
        return rfc()
    return value.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _from_rfc3339(text: str) -> Any:
    try:
        from google.api_core.datetime_helpers import DatetimeWithNanoseconds
        return DatetimeWithNanoseconds.from_rfc3339(text)
    except ImportError:  # pragma: no cover - the SDK is a backend dependency
        return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=datetime.timezone.utc)


class BackupError(Exception):
    """The backup could not be written or verified; no write may happen."""


def _inside_repository(path: Path) -> bool:
    try:
        path.resolve().relative_to(REPOSITORY_ROOT.resolve())
        return True
    except ValueError:
        return False


def backup_document(fresh: Dict[str, FreshDocument], validated: ValidatedPlan, created_at: str,
                    approved: Optional[ApprovedPlan] = APPROVED) -> Dict[str, Any]:
    snap = planner.snapshot(_stored(fresh))
    return {
        "backup_format": "route2unikl-programs-backup/1",
        "executor_version": EXECUTOR_VERSION,
        "created_at": created_at,
        "project_id": REQUIRED_PROJECT_ID, "firestore_emulator_host": REQUIRED_FIRESTORE_HOST, "collection": COLLECTION,
        "content_fingerprint": snap.content_fingerprint,
        "version_fingerprint": snap.version_fingerprint,
        "approved_plan_fingerprint": approved.plan_fingerprint,
        "manifest_fingerprint": approved.manifest_fingerprint,
        "reviewed_fingerprint": approved.reviewed_fingerprint,
        "source_checkpoint": approved.source_checkpoint,
        "documents": [{"id": doc_id,
                       "update_time": {"rfc3339": _rfc3339(fresh[doc_id].update_time),
                                       "isoformat": fresh[doc_id].update_time_text},
                       "data": encode_value(fresh[doc_id].data)} for doc_id in sorted(fresh)],
    }


def _write_new_file(path: Path, text: str) -> None:
    """Atomic, never-overwriting write: a fully written and synced temporary file is hard-linked to the final name
    (which fails if the name exists), then the temporary name is removed."""
    if path.exists():
        raise BackupError(f"{path.name} already exists; a backup or record is never overwritten")
    temporary = path.with_name(path.name + ".partial")
    try:
        with open(temporary, "x", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    except FileExistsError:
        raise BackupError(f"{path.name} already exists; a backup or record is never overwritten") from None
    finally:
        if temporary.exists():
            temporary.unlink()


def write_backup(directory: Path, fresh: Dict[str, FreshDocument], validated: ValidatedPlan,
                 clock: Callable[[], datetime.datetime], approved: Optional[ApprovedPlan] = APPROVED) -> Path:
    """Write the backup outside the repository and verify it by reading it back. Raises BackupError."""
    if not directory.is_absolute() or _inside_repository(directory):
        raise BackupError("the backup directory must be an absolute path outside the Git working tree")
    if not directory.is_dir():
        raise BackupError("the backup directory does not exist")
    now = clock().astimezone(datetime.timezone.utc)
    created_at = now.isoformat()
    document = backup_document(fresh, validated, created_at, approved)
    path = directory / f"programs-backup-{approved.plan_fingerprint[:12]}-{now:%Y%m%dT%H%M%S%fZ}.json"
    _write_new_file(path, json.dumps(document, ensure_ascii=True, indent=1, sort_keys=True) + "\n")
    verify_backup(path, fresh, approved)
    return path


def verify_backup(path: Path, fresh: Dict[str, FreshDocument], approved: Optional[ApprovedPlan] = APPROVED) -> None:
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BackupError(f"the backup cannot be read back ({type(exc).__name__})") from None
    if [entry["id"] for entry in stored["documents"]] != sorted(fresh):
        raise BackupError("the backup does not list exactly the read documents")
    decoded = {entry["id"]: planner.StoredDocument(decode_value(entry["data"]), entry["update_time"]["isoformat"])
               for entry in stored["documents"]}
    snap = planner.snapshot(decoded)
    original = planner.snapshot(_stored(fresh))
    if (snap.content_fingerprint, snap.version_fingerprint) != (original.content_fingerprint, original.version_fingerprint) \
            or (stored["content_fingerprint"], stored["version_fingerprint"]) != (original.content_fingerprint,
                                                                                  original.version_fingerprint):
        raise BackupError("the backup read back does not reproduce the collection fingerprints")
    for entry in stored["documents"]:
        if entry["data"] != encode_value(fresh[entry["id"]].data) or decoded[entry["id"]].data != fresh[entry["id"]].data \
                or entry["update_time"]["rfc3339"] != _rfc3339(fresh[entry["id"]].update_time):
            raise BackupError(f"the backup of {entry['id']} does not reproduce the document exactly")
    if stored["approved_plan_fingerprint"] != approved.plan_fingerprint:
        raise BackupError("the backup does not record the approved plan")


# ------------------------------------------------------------------------------------------------------ batch
def build_batch(db: Any, validated: ValidatedPlan, fresh: Dict[str, FreshDocument]):
    """ONE WriteBatch with 35 field-level updates, each with the exact last-update-time precondition read now."""
    batch = db.batch()
    queued: List[QueuedUpdate] = []
    collection = db.collection(COLLECTION)
    for operation in validated.writes:
        fields = {name: copy.deepcopy(value) for name, value in operation.changes}
        precondition = fresh[operation.program_id].update_time
        batch.update(collection.document(operation.program_id), fields,
                     option=db.write_option(last_update_time=precondition))
        queued.append(QueuedUpdate(operation.program_id, fields, precondition))
    return batch, queued


def validate_batch(batch: Any, queued: Sequence[QueuedUpdate], validated: ValidatedPlan,
                   fresh: Dict[str, FreshDocument], approved: Optional[ApprovedPlan] = APPROVED) -> List[str]:
    """Every reason the queued batch must not be committed (empty if it matches the approved operations exactly)."""
    reasons: List[str] = []
    expected = {op.program_id: dict(op.changes) for op in validated.writes}
    if len(queued) != EXPECTED_UPDATES + EXPECTED_ARCHIVES or len(queued) > MAX_BATCH_WRITES:
        reasons.append("the batch must hold exactly 35 updates")
    if [q.doc_id for q in queued] != [op.program_id for op in validated.writes]:
        reasons.append("the batch targets are not exactly the approved documents in plan order")
    for item in queued:
        if item.doc_id not in expected or item.fields != expected[item.doc_id]:
            reasons.append(f"{item.doc_id}: queued fields differ from the approved changes")
        reasons.extend(storage.describe(storage.fields_issues(item.fields),
                                        f"{item.doc_id} not storable in Firestore, queued update"))
        if item.precondition is None or item.precondition is not fresh[item.doc_id].update_time \
                or fresh[item.doc_id].update_time_text != approved.update_times.get(item.doc_id):
            reasons.append(f"{item.doc_id}: missing or unapproved update-time precondition")
    pbs = getattr(batch, "_write_pbs", None)
    if pbs is not None:  # the real SDK batch: inspect the encoded writes themselves
        if len(pbs) != len(queued):
            reasons.append("the encoded batch does not hold one write per queued update")
        for pb, item in zip(pbs, queued):
            mask = sorted(pb.update_mask.field_paths)
            if not pb.update.name.endswith(f"/documents/{COLLECTION}/{item.doc_id}") or mask != sorted(item.fields) \
                    or not pb._pb.current_document.HasField("update_time") or pb._pb.HasField("delete") \
                    or not pb._pb.HasField("update_mask"):
                reasons.append(f"{item.doc_id}: the encoded write is not a field-level update with an update-time "
                               "precondition")
        size = sum(pb._pb.ByteSize() for pb in pbs)
    else:
        size = len(json.dumps([[q.doc_id, planner._canonical(q.fields)] for q in queued]).encode("utf-8")) * 2
    if size > MAX_REQUEST_BYTES:
        reasons.append("the batch exceeds the request size limit")
    return reasons


MAX_ERROR_MESSAGE = 500
_SECRET_PATTERN = re.compile(r"(?i)\b(bearer|authorization|token|api[_-]?key|secret|password|credential\w*)\b"
                             r"(\s*[:=]\s*|\s+)\S+")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")


def safe_error(exc: BaseException) -> Dict[str, Optional[str]]:
    """The exception type, the server status code (when available) and a sanitised, bounded server message.
    Credential-like values are redacted, control characters removed and the text truncated."""
    status = getattr(exc, "grpc_status_code", None)
    code = getattr(status, "name", None) or (str(getattr(exc, "code", "")) or None)
    message = getattr(exc, "message", None)
    if not isinstance(message, str) or not message:
        message = str(exc)
    message = _SECRET_PATTERN.sub(lambda m: f"{m.group(1)}{m.group(2)}[redacted]", _CONTROL.sub(" ", message)).strip()
    if len(message) > MAX_ERROR_MESSAGE:
        message = message[:MAX_ERROR_MESSAGE] + " [truncated]"
    return {"type": type(exc).__name__, "code": code, "message": message or None}


def commit_once(batch: Any) -> Tuple[str, Any, Optional[Dict[str, Optional[str]]]]:
    """Commit exactly once with SDK retries disabled. Returns (status, write results, error details or None), status
    'committed', 'rejected' (the server certainly applied nothing) or 'unknown' (timeout, lost acknowledgement, other).
    The classification depends on the exception type only; the details are evidence, never control flow."""
    try:
        results = batch.commit(retry=None, timeout=COMMIT_TIMEOUT_SECONDS)
    except Exception as exc:  # classified, never retried
        name = type(exc).__name__
        return ("rejected" if name in _DEFINITIVE_REJECTIONS else "unknown"), None, safe_error(exc)
    return "committed", results, None


# ------------------------------------------------------------------------------------------ post verification
def verify_post_state(fresh: Dict[str, FreshDocument], validated: ValidatedPlan) -> List[str]:
    """Every difference from the exact expected post-migration collection (empty if identical)."""
    reasons: List[str] = []
    expected_ids = set(validated.expected_post)
    if set(fresh) != expected_ids:
        reasons.append(f"documents differ: missing {sorted(expected_ids - set(fresh))}, "
                       f"unexpected {sorted(set(fresh) - expected_ids)}")
    if T101_ID in fresh:
        reasons.append("T101 exists")
    for doc_id in sorted(expected_ids & set(fresh)):
        actual, expected = fresh[doc_id].data, validated.expected_post[doc_id]
        if actual != expected:
            fields = sorted(name for name in set(actual or {}) | set(expected)
                            if (actual or {}).get(name, planner.ABSENT) != expected.get(name, planner.ABSENT))
            reasons.append(f"{doc_id}: differs from the expected post-state in: {', '.join(fields)}")
    statuses = [doc.data.get("status") for doc in fresh.values() if isinstance(doc.data, dict)]
    if (statuses.count(repository.STATUS_ACTIVE), statuses.count(repository.STATUS_ARCHIVED), len(fresh)) != (34, 1, 35):
        reasons.append("the collection must hold exactly 34 active and 1 archived programmes")
    for doc_id, doc in fresh.items():
        if isinstance(doc.data, dict) and doc.data.get("status") == repository.STATUS_ACTIVE:
            if schema.validate_eligibility(doc.data.get("eligibility")):
                reasons.append(f"{doc_id}: structured eligibility is not valid")
    content = planner.snapshot(_stored(fresh)).content_fingerprint
    if not reasons and content != validated.expected_post_fingerprint:
        reasons.append("the post-migration content fingerprint differs from the expected fingerprint")
    return reasons


# ---------------------------------------------------------------------------------------------- orchestration
class Dependencies(NamedTuple):
    connect: Callable[[], Any]
    sources: Callable[[], Sources]
    clock: Callable[[], datetime.datetime]


DEFAULT_DEPENDENCIES = Dependencies(planner.connect, load_sources,
                                    lambda: datetime.datetime.now(datetime.timezone.utc))


def _record(outcome: str, state: str, reasons: Sequence[str], **extra: Any) -> Dict[str, Any]:
    return {"executor_version": EXECUTOR_VERSION, "outcome": outcome, "database_state": state,
            "reasons": list(reasons), "approved_plan_fingerprint": extra.pop("approved_fp", None),
            "writes_attempted": extra.pop("writes_attempted", False), **extra}


def execute(plan_path: Path, *, mode: str, approve: Optional[str] = None, confirm_project: Optional[str] = None,
            backup_dir: Optional[Path] = None, deps: Dependencies = DEFAULT_DEPENDENCIES,
            approved: Optional[ApprovedPlan] = APPROVED) -> Dict[str, Any]:
    """mode: 'offline' (files only), 'check' (read-only database check) or 'execute' (the only write path)."""
    try:
        approved = _approval(approved)   # refuses before anything else when no plan is approved
    except ExecutorRefused as exc:
        return _record(exc.outcome, STATE_NOT_READ, exc.reasons, approved_fp=None)

    def _rec(outcome: str, state: str, reasons: Sequence[str], **extra: Any) -> Dict[str, Any]:
        return _record(outcome, state, reasons, approved_fp=approved.plan_fingerprint, **extra)

    # 1. arguments, approval and environment: before any file, Firebase or database access
    try:
        if mode == "execute":
            check_approval(approve, confirm_project, approved)
            if backup_dir is None:
                raise ExecutorRefused(VALIDATION_REJECTED, ["--backup-dir is required with --execute"])
        if mode in ("check", "execute"):
            try:
                planner.check_emulator_environment()
            except planner.PlannerRefused as exc:
                raise ExecutorRefused(VALIDATION_REJECTED, [str(exc)]) from None
        # 2. the approved plan, offline
        try:
            raw = read_plan_file(plan_path)
            sources = deps.sources()
        except (OSError, ValueError) as exc:
            raise ExecutorRefused(VALIDATION_REJECTED, [f"the plan or its sources could not be read "
                                                        f"({type(exc).__name__})"]) from None
        validated = validate_plan(raw, sources, approved)
    except ExecutorRefused as exc:
        return _rec(exc.outcome, STATE_NOT_READ, exc.reasons)
    summary = {"plan": {"updates": EXPECTED_UPDATES, "archives": EXPECTED_ARCHIVES, "creates": 0, "deletions": 0,
                        "expected_post_fingerprint": validated.expected_post_fingerprint}}
    if mode == "offline":
        return _rec(CHECK_PASSED, STATE_NOT_READ, [], **summary)

    # 3. connect to exactly the emulator and verify the fresh baseline
    try:
        db = deps.connect()
        verify_client(db)
        fresh = read_collection(db)
    except ExecutorRefused as exc:
        return _rec(exc.outcome, STATE_NOT_READ, exc.reasons, **summary)
    except Exception as exc:  # unreachable emulator or SDK failure: nothing was written
        return _rec(VALIDATION_REJECTED, STATE_UNAVAILABLE, [f"the emulator could not be read ({type(exc).__name__})"],
                       **summary)
    try:
        verify_fresh_baseline(fresh, validated, sources, approved)
    except ExecutorRefused as exc:
        state, _ = classify_state(fresh, validated, approved)
        return _rec(exc.outcome, state, exc.reasons, **summary)
    if mode == "check":
        return _rec(CHECK_PASSED, STATE_ORIGINAL_BASELINE, [], **summary)

    # 4. backup (outside the repository, verified by read-back) before any write
    try:
        backup_path = write_backup(Path(backup_dir), fresh, validated, deps.clock, approved)
    except (BackupError, OSError) as exc:
        return _rec(BACKUP_FAILED, STATE_ORIGINAL_BASELINE, [str(exc) or type(exc).__name__], **summary)
    summary["backup"] = backup_path.name

    # 5. build and validate the single batch; final re-read immediately before the commit
    try:
        problems = storage_problems(validated)    # never construct a batch Firestore would reject
        if problems:
            raise ExecutorRefused(VALIDATION_REJECTED, problems)
        batch, queued = build_batch(db, validated, fresh)
        problems = validate_batch(batch, queued, validated, fresh, approved)
        if problems:
            raise ExecutorRefused(VALIDATION_REJECTED, problems)
        final = read_collection(db)
        if planner.snapshot(_stored(final)) != planner.snapshot(_stored(fresh)):
            raise ExecutorRefused(STALE_PLAN, ["the collection changed after the baseline was verified"])
    except ExecutorRefused as exc:
        return _keep(backup_dir, _rec(exc.outcome, STATE_ORIGINAL_BASELINE, exc.reasons, **summary), deps, approved)
    except Exception as exc:
        return _keep(backup_dir, _rec(VALIDATION_REJECTED, STATE_UNAVAILABLE,
                                         [f"the batch could not be prepared ({type(exc).__name__})"], **summary), deps, approved)

    # 6. ONE commit, never retried
    status, results, error = commit_once(batch)
    summary["commit"] = {"status": status, "error_type": error and error["type"], "error_code": error and error["code"],
                         "error_message": error and error["message"],
                         "write_results": [planner._timestamp(getattr(r, "update_time", None)) for r in results or []]}

    # 7. read-only verification / reconciliation (no writes, no rollback)
    try:
        after = read_collection(db)
    except Exception as exc:
        outcome = COMMIT_OUTCOME_UNKNOWN if status != "rejected" else COMMIT_REJECTED
        if status == "committed":
            outcome = COMMITTED_VERIFICATION_FAILED
        return _keep(backup_dir, _rec(outcome, STATE_UNAVAILABLE, [f"verification read failed ({type(exc).__name__})"],
                                         writes_attempted=True, **summary), deps, approved)
    state, reasons = classify_state(after, validated, approved)
    summary["post_update_times"] = sorted({doc.update_time_text for doc in after.values()})
    if status == "committed":
        problems = verify_post_state(after, validated)
        outcome = COMMITTED_VERIFIED if not problems else COMMITTED_VERIFICATION_FAILED
        return _keep(backup_dir, _rec(outcome, state, problems, writes_attempted=True, **summary), deps, approved)
    outcome = COMMIT_REJECTED if status == "rejected" else COMMIT_OUTCOME_UNKNOWN
    return _keep(backup_dir, _rec(outcome, state, reasons, writes_attempted=True, **summary), deps, approved)


def _keep(directory: Optional[Path], record: Dict[str, Any], deps: Dependencies,
          approved: Optional[ApprovedPlan] = APPROVED) -> Dict[str, Any]:
    """Preserve the execution record next to the backup (never overwritten). Failure to save is reported."""
    if directory is None:
        return record
    stamp = deps.clock().astimezone(datetime.timezone.utc)
    path = Path(directory) / f"execution-record-{approved.plan_fingerprint[:12]}-{stamp:%Y%m%dT%H%M%S%fZ}.json"
    try:
        _write_new_file(path, json.dumps(record, ensure_ascii=True, indent=1, sort_keys=True) + "\n")
        record["execution_record"] = path.name
    except (BackupError, OSError) as exc:
        record["execution_record_error"] = type(exc).__name__
    return record


# -------------------------------------------------------------------------------------------------- command
def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.execute_catalogue_2027_emulator",
        description="Emulator-only executor for the approved 2027 catalogue plan (non-mutating by default).")
    parser.add_argument("--plan", required=True, help="the approved, saved M4-3D4B plan file")
    parser.add_argument("--offline", action="store_true", help="validate the plan file only (no database)")
    parser.add_argument("--execute", action="store_true", help="the only write path (requires all approvals)")
    parser.add_argument("--approve-plan-fingerprint", default=None)
    parser.add_argument("--confirm-project", default=None)
    parser.add_argument("--backup-dir", default=None)
    args = parser.parse_args(argv)
    if args.offline and args.execute:
        parser.error("--offline and --execute cannot be combined")
    if not args.execute and (args.approve_plan_fingerprint or args.confirm_project or args.backup_dir):
        parser.error("approval and backup options are only used with --execute")
    return args


def run(argv: Optional[Sequence[str]] = None, *, deps: Dependencies = DEFAULT_DEPENDENCIES,
        out: Callable[[str], None] = print) -> int:
    args = parse_args(argv)
    mode = "execute" if args.execute else "offline" if args.offline else "check"
    record = execute(Path(args.plan), mode=mode, approve=args.approve_plan_fingerprint,
                     confirm_project=args.confirm_project,
                     backup_dir=Path(args.backup_dir) if args.backup_dir else None, deps=deps,
                     approved=APPROVED)
    out(json.dumps(record, indent=2, ensure_ascii=True, sort_keys=True))
    if record["outcome"] in (CHECK_PASSED, COMMITTED_VERIFIED):
        return EXIT_OK
    if record["outcome"] in (COMMIT_OUTCOME_UNKNOWN, COMMITTED_VERIFICATION_FAILED) or \
            (record["database_state"] == STATE_DIVERGENT and record.get("writes_attempted")):
        return EXIT_MANUAL
    return EXIT_REFUSED


def main() -> int:
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
