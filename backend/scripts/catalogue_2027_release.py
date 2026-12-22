# backend/scripts/catalogue_2027_release.py
"""
Cloud-capable 2027 catalogue release migration (M6-2). Extends the approved M4-3D4 migration architecture
(scripts/migrate_catalogue_2027_emulator.py planner, scripts/execute_catalogue_2027_emulator.py executor) to the
production-shaped source found by the M6-1 read-only inspection: 35 legacy programme documents identical to the
retired JSON, WITHOUT `status`.

Transformation (built from the committed, approval-bound sources; nothing else is ever written):
  * the executor's approved operation set (rebuild_approved_plan: approved manifest and reviewed-artefact
    fingerprints, T101 blocked), unchanged, plus `status: active` on the 34 updates (the emulator baseline had it
    already) and `status: archived` on Foundation in Science and Arts;
  * applied to the legacy source (content fingerprint LEGACY_SOURCE_CONTENT_FINGERPRINT) it must produce EXACTLY the
    accepted migrated catalogue (M4-3D5 snapshot content fingerprint EXPECTED_POST_FINGERPRINT): 34 active +
    1 archived, all 35 IDs and legacy fields preserved except M101's approved title correction; no T101; no MIMET-2
    or other unverified criteria (rules stay provisional / incomplete as reviewed).

Modes and isolation (checked before any client is created; no default project, database or credential):
  emulator    FIRESTORE_EMULATOR_HOST must be a loopback host:port; project must be a demo- project; no credentials.
  staging     a real, separate project (never route2unikl, never demo-); --credentials: an explicit service-account
              or impersonated credential file, absolute, outside the repository, belonging to that project.
  production  project exactly route2unikl, explicit credentials as for staging. APPLY AND ROLLBACK ARE LOCKED: they
              need PRODUCTION_RELEASE_AUTHORISATION (None in this repository), which only a separately approved and
              committed release change can set (M6-4 P0B: strictly validated, fail closed): exactly
              {id, plan_fingerprint, writer_service_account, expires_at}; the writer must be a route2unikl service
              account and equal --expect-service-account; expires_at is UTC, in the future and at most 48 hours
              ahead; --release-authorisation must repeat the id. Outside production mode --release-authorisation is
              refused. A separate re-lock commit (back to None) follows the production release.
  Every mode refuses GOOGLE_APPLICATION_CREDENTIALS (no implicit credentials), emulator variables outside emulator
  mode, an unconfirmed project or database, and a client that does not target exactly the checked endpoint.

Commands (from backend/):
  python -m scripts.catalogue_2027_release plan --mode M --project P --database "(default)" [--credentials F]
         --plan-out <new file outside the repository>
      DRY RUN (default kind of run): reads `programs` only, classifies it (source / migrated / divergent) and writes
      a plan bound to the exact source content, the document update times and the transformation fingerprints.
  python -m scripts.catalogue_2027_release apply --plan F --approve-plan-fingerprint FP --confirm-project P
         --confirm-database D --backup-dir <directory outside the repository> [--credentials F]
         [--release-authorisation ID]
      Re-reads; already migrated -> no write (idempotent); exactly the planned source (contents AND update times) ->
      lossless backup verified by read-back, ONE atomic batch of 35 field-level updates each with its document's
      update-time precondition, one commit (no SDK retry), read-only post-verification against the accepted
      catalogue; anything else -> refused. An ambiguous commit is reconciled read-only, never retried.
  python -m scripts.catalogue_2027_release rollback --backup F --approve-backup-sha256 SHA --confirm-project P
         --confirm-database D [--credentials F] [--release-authorisation ID]
  apply and rollback outside emulator mode also need --expect-service-account <email> (M6-3E): the credentials must be
  EXACTLY that writer identity (the migration account), never another account of the project that can write.
      Only when the collection is EXACTLY the migrated catalogue (no later edits): one atomic batch restoring each
      changed field (added fields removed, M101's title restored) with update-time preconditions, verified against
      the backup's content. Restored documents get new update times (content is identical).
      Production rollback is PLAN-BOUND (M6-4 P0B): the valid, unexpired committed authorisation must name the plan
      recorded in the backup, and the backup's provenance is checked (its own content fingerprint and update times,
      and the apply record written next to it: committed_verified, the same plan, backup name and SHA-256).

Outcomes (JSON on stdout; apply and rollback also keep a never-overwritten record next to the backup):
  planned, already_migrated, refused, stale_plan, divergent, backup_failed, commit_rejected, committed_verified,
  committed_verification_failed, not_applied, outcome_unknown, rolled_back_verified, rollback_verification_failed,
  already_restored.
Exit codes: 0 success (or nothing to do), 1 refused / rejected with nothing applied, 2 manual reconciliation needed.
"""
import argparse
import copy
import datetime
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts import execute_catalogue_2027_emulator as executor  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from services import eligibility_schema as schema  # noqa: E402
from services import firestore_storage as storage  # noqa: E402
from services import program_repository as repository  # noqa: E402

TOOL_VERSION = "M6-4.1"          # M6-4 P0B: strict production authorisation (writer, expiry), plan-bound rollback
PLAN_FORMAT = "route2unikl-catalogue-release-plan/1"
BACKUP_FORMAT = "route2unikl-catalogue-release-backup/1"
RECORD_FORMAT = "route2unikl-catalogue-release-record/1"
COLLECTION = repository.PROGRAMS_COLLECTION
REPOSITORY_ROOT = BACKEND_DIR.parent
MODE_EMULATOR, MODE_STAGING, MODE_PRODUCTION = "emulator", "staging", "production"
MODES = (MODE_EMULATOR, MODE_STAGING, MODE_PRODUCTION)
PRODUCTION_PROJECT = "route2unikl"
DATABASE_RE = re.compile(r"^\(default\)$|^[a-z][a-z0-9-]{2,61}[a-z0-9]$")
PROJECT_RE = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
LOOPBACK_HOST_RE = re.compile(r"^(127\.0\.0\.1|localhost):([0-9]{2,5})$")
EMULATOR_VARIABLES = ("FIRESTORE_EMULATOR_HOST", "FIREBASE_AUTH_EMULATOR_HOST", "FIREBASE_STORAGE_EMULATOR_HOST",
                      "FIREBASE_DATABASE_EMULATOR_HOST")
CLOUD_TARGET = "firestore.googleapis.com"
SCOPES = ("https://www.googleapis.com/auth/datastore",)

# The production-shaped source (M6-1: the retired JSON, no status) and the accepted migrated catalogue (M4-3D5).
LEGACY_SOURCE_CONTENT_FINGERPRINT = "9ba7d591f6af4c5d8183580e72f0c69655b215cd2c85cce813f43be07a420f2d"
EXPECTED_POST_FINGERPRINT = "b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8"
EXPECTED_DOCUMENTS, EXPECTED_ACTIVE, EXPECTED_ARCHIVED = 35, 34, 1
T101_ID = executor.T101_ID
M101_ID = executor.M101_ID
RELEASE_FIELDS = planner.UPDATE_FIELDS + ("status",)

# LOCKED. A production apply or rollback needs this to be set, in a separately approved and committed release
# change (M6-4 P1b), to EXACTLY these four strings (anything else keeps the lock closed; validate_authorisation):
#   {"id": "<release ID>", "plan_fingerprint": "<64 hex: the reviewed production plan>",
#    "writer_service_account": "<account>@route2unikl.iam.gserviceaccount.com",
#    "expires_at": "<YYYY-MM-DDTHH:MM:SSZ, UTC, at most 48 hours after the authorisation commit>"}
# A separate re-lock commit sets it back to None immediately after the release (M6-4 P1e). Never set it through an
# environment variable, a command-line option or a file: only this committed constant is read.
PRODUCTION_RELEASE_AUTHORISATION: Optional[Dict[str, str]] = None
AUTHORISATION_FIELDS = frozenset({"id", "plan_fingerprint", "writer_service_account", "expires_at"})
RELEASE_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{2,63}")
FINGERPRINT_RE = re.compile(r"[0-9a-f]{64}")
WRITER_RE = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]@" + re.escape(PRODUCTION_PROJECT) + r"\.iam\.gserviceaccount\.com")
EXPIRES_AT_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
MAX_AUTHORISATION_WINDOW = datetime.timedelta(hours=48)

PLANNED, ALREADY_MIGRATED, REFUSED, STALE_PLAN, DIVERGENT = "planned", "already_migrated", "refused", "stale_plan", "divergent"
BACKUP_FAILED, COMMIT_REJECTED, COMMITTED_VERIFIED = "backup_failed", "commit_rejected", "committed_verified"
COMMITTED_VERIFICATION_FAILED, NOT_APPLIED, OUTCOME_UNKNOWN = "committed_verification_failed", "not_applied", "outcome_unknown"
ROLLED_BACK_VERIFIED, ROLLBACK_VERIFICATION_FAILED, ALREADY_RESTORED = ("rolled_back_verified", "rollback_verification_failed",
                                                                         "already_restored")
STATE_SOURCE, STATE_MIGRATED, STATE_DIVERGENT = "source", "migrated", "divergent"
EXIT_OK, EXIT_REFUSED, EXIT_MANUAL = 0, 1, 2


class Refused(Exception):
    def __init__(self, outcome: str, reasons: Sequence[str]):
        super().__init__(outcome)
        self.outcome = outcome
        self.reasons = list(reasons)


class ReleaseOperation(NamedTuple):
    program_id: str
    programme_code: Optional[str]
    kind: str                                   # UPDATE or ARCHIVE
    changes: Tuple[Tuple[str, Any], ...]         # (field, new value), sorted by field
    previous: Tuple[Tuple[str, Any], ...]        # (field, legacy value or planner.ABSENT)


class Transformation(NamedTuple):
    source: Dict[str, Dict[str, Any]]
    operations: Tuple[ReleaseOperation, ...]
    expected_post: Dict[str, Dict[str, Any]]
    operation_set_fingerprint: str
    inputs: Dict[str, str]


class Target(NamedTuple):
    mode: str
    project: str
    database: str
    emulator_host: Optional[str]
    credentials_path: Optional[str]


class Fresh(NamedTuple):
    data: Any
    update_time: Any


def _content(documents: Dict[str, Any]) -> str:
    return planner.snapshot({k: planner.StoredDocument(v, None) for k, v in documents.items()}).content_fingerprint


def _versions(fresh: Dict[str, Fresh]) -> Dict[str, str]:
    return {doc_id: executor._rfc3339(fresh[doc_id].update_time) for doc_id in sorted(fresh)}


def _encode_changes(pairs: Sequence[Tuple[str, Any]]) -> Dict[str, Any]:
    return {name: ({"absent": True} if value is planner.ABSENT else executor.encode_value(value)) for name, value in pairs}


# ------------------------------------------------------------------------------------------------ transformation
def build_transformation(sources: Optional[executor.Sources] = None) -> Transformation:
    """The release transformation from the committed sources. Raises Refused on any deviation from the approval."""
    sources = sources or executor.load_sources()
    try:
        plan, document, emulator_baseline = executor.rebuild_approved_plan(sources)
    except executor.ExecutorRefused as exc:
        raise Refused(REFUSED, exc.reasons) from None
    writes = planner.transaction_operations(plan)
    reasons = executor._check_operations(plan, writes, document, sources, executor.APPROVED)
    source = {record["program_id"]: copy.deepcopy(record) for record in sources.baseline}
    if _content(source) != LEGACY_SOURCE_CONTENT_FINGERPRINT:
        reasons.append("the committed legacy catalogue is not the inspected production source")
    if any(emulator_baseline[doc_id] != {**source[doc_id], "status": repository.STATUS_ACTIVE} for doc_id in source):
        reasons.append("the approved emulator baseline is not the legacy source plus status")
    operations: List[ReleaseOperation] = []
    expected = copy.deepcopy(source)
    for op in writes:
        changes = dict(op.changes)
        if op.kind == planner.OP_UPDATE:
            changes["status"] = repository.STATUS_ACTIVE
        elif op.kind != planner.OP_ARCHIVE or changes != {"status": repository.STATUS_ARCHIVED}:
            reasons.append(f"{op.program_id}: unexpected operation {op.kind}")
        if any(name not in RELEASE_FIELDS for name in changes):
            reasons.append(f"{op.program_id}: a change is outside the approved field allowlist")
        legacy_changed = [n for n in changes if n in source[op.program_id] and changes[n] != source[op.program_id][n]]
        if legacy_changed not in ([], ["title"]) or (legacy_changed == ["title"]) != (op.program_id == M101_ID):
            reasons.append(f"{op.program_id}: only M101's approved title may change an existing field")
        ordered = tuple(sorted(changes.items()))
        previous = tuple((name, copy.deepcopy(source[op.program_id].get(name, planner.ABSENT))) for name, _ in ordered)
        operations.append(ReleaseOperation(op.program_id, op.programme_code, op.kind, ordered, previous))
        expected[op.program_id].update(copy.deepcopy(changes))
        reasons.extend(storage.describe(storage.fields_issues(changes), f"{op.program_id} update payload"))
    reasons.extend(validate_catalogue(expected))
    if _content(expected) != EXPECTED_POST_FINGERPRINT:
        reasons.append("the transformation does not produce the accepted migrated catalogue")
    if reasons:
        raise Refused(REFUSED, reasons)
    fingerprint = planner.fingerprint([[o.program_id, o.kind, [[n, planner._canonical(v)] for n, v in o.changes]]
                                       for o in operations])
    inputs = {"approved_plan_fingerprint": executor.APPROVED.plan_fingerprint,
              "manifest_fingerprint": executor.APPROVED.manifest_fingerprint,
              "reviewed_fingerprint": executor.APPROVED.reviewed_fingerprint,
              "source_content_fingerprint": LEGACY_SOURCE_CONTENT_FINGERPRINT,
              "expected_post_fingerprint": EXPECTED_POST_FINGERPRINT}
    return Transformation(source, tuple(operations), expected, fingerprint, inputs)


def validate_catalogue(documents: Dict[str, Dict[str, Any]]) -> List[str]:
    """Programme-level checks of a complete migrated collection: identities, codes, statuses, schema, rules."""
    reasons: List[str] = []
    if len(documents) != EXPECTED_DOCUMENTS or T101_ID in documents:
        reasons.append("the catalogue must hold exactly the 35 approved documents and no T101")
    codes: Dict[str, List[str]] = {}
    statuses = {"active": 0, "archived": 0}
    for doc_id, data in sorted(documents.items()):
        try:
            repository.normalize_program(doc_id, data)
        except repository.InvalidProgramDocument as exc:
            reasons.append(f"{doc_id}: invalid programme document ({exc})")
            continue
        statuses[data["status"]] += 1
        if "programme_code" in data:
            codes.setdefault(data["programme_code"], []).append(doc_id)
        if data["status"] == repository.STATUS_ACTIVE:
            if schema.validate_eligibility(data.get("eligibility")):
                reasons.append(f"{doc_id}: structured eligibility is not valid")
            elif data["eligibility"]["verification"]["status"] not in ("provisional", "incomplete"):
                reasons.append(f"{doc_id}: a rule may only be provisional or incomplete")
        reasons.extend(storage.describe(storage.document_issues(data, doc_id), f"{doc_id} not storable"))
    duplicates = sorted(code for code, ids in codes.items() if len(ids) > 1)
    if duplicates:
        reasons.append("duplicate programme codes: " + ", ".join(duplicates))
    if (statuses["active"], statuses["archived"]) != (EXPECTED_ACTIVE, EXPECTED_ARCHIVED):
        reasons.append("the catalogue must hold exactly 34 active and 1 archived programmes")
    return reasons


def classify(fresh: Dict[str, Fresh], transformation: Transformation) -> Tuple[str, List[str]]:
    contents = {doc_id: doc.data for doc_id, doc in fresh.items()}
    if contents == transformation.expected_post:
        return STATE_MIGRATED, []
    if contents == transformation.source:
        return STATE_SOURCE, []
    reasons: List[str] = []
    expected_ids = set(transformation.source)
    if set(fresh) != expected_ids:
        missing, extra = sorted(expected_ids - set(fresh)), sorted(set(fresh) - expected_ids)
        if missing:
            reasons.append("missing documents: " + ", ".join(missing))
        if extra:
            reasons.append("unexpected documents: " + ", ".join(extra))
    common = sorted(expected_ids & set(fresh))
    migrated = [d for d in common if contents[d] == transformation.expected_post[d]]
    original = [d for d in common if contents[d] == transformation.source[d]]
    other = [d for d in common if d not in migrated and d not in original]
    if migrated and original:
        reasons.append(f"partially migrated: {len(migrated)} migrated, {len(original)} original")
    if other:
        reasons.append("documents matching neither the source nor the migrated catalogue: " + ", ".join(other))
    return STATE_DIVERGENT, reasons or ["the collection differs from both the source and the migrated catalogue"]


# ------------------------------------------------------------------------------------------------ target / client
def _outside_repository(path: Path) -> bool:
    try:
        path.resolve().relative_to(REPOSITORY_ROOT.resolve())
        return False
    except ValueError:
        return True


def check_target(mode: str, project: str, database: str, credentials: Optional[str],
                 environ: Optional[Dict[str, str]] = None) -> Target:
    """Every environment and identity check, before any client exists. Raises Refused(REFUSED)."""
    env = os.environ if environ is None else environ
    reasons: List[str] = []
    if mode not in MODES:
        raise Refused(REFUSED, ["--mode must be emulator, staging or production"])
    if not isinstance(project, str) or not PROJECT_RE.match(project):
        reasons.append("--project must be a valid Google Cloud project ID")
    if not isinstance(database, str) or not DATABASE_RE.match(database):
        reasons.append("--database must be '(default)' or a valid database ID")
    if env.get("GOOGLE_APPLICATION_CREDENTIALS"):
        reasons.append("GOOGLE_APPLICATION_CREDENTIALS is set: implicit credentials are never used")
    host = None
    if mode == MODE_EMULATOR:
        host = env.get("FIRESTORE_EMULATOR_HOST")
        if not host or not LOOPBACK_HOST_RE.match(host):
            reasons.append("emulator mode needs FIRESTORE_EMULATOR_HOST on a loopback address")
        if not str(project).startswith("demo-"):
            reasons.append("emulator mode accepts only a demo- project")
        if credentials:
            reasons.append("emulator mode uses no credentials")
    else:
        present = [name for name in EMULATOR_VARIABLES if env.get(name)]
        if present:
            reasons.append(f"{mode} mode refuses emulator variables: {', '.join(present)}")
        if mode == MODE_STAGING and (project == PRODUCTION_PROJECT or str(project).startswith("demo-")):
            reasons.append("staging must be a separate real project: never route2unikl, never demo-")
        if mode == MODE_PRODUCTION and project != PRODUCTION_PROJECT:
            reasons.append("production mode targets exactly route2unikl")
        if not credentials:
            reasons.append(f"{mode} mode needs --credentials (an explicit credential file)")
        else:
            path = Path(credentials)
            if not path.is_absolute() or not path.is_file():
                reasons.append("--credentials must be an absolute path to an existing file")
            elif not _outside_repository(path):
                reasons.append("--credentials must be outside the repository")
    if reasons:
        raise Refused(REFUSED, reasons)
    return Target(mode, project, database, host, credentials)


def load_credentials(target: Target, loader: Optional[Callable] = None, expected_identity: Optional[str] = None):
    """Explicit credentials that belong to the target project (service account or impersonated service account) and,
    when `expected_identity` is given, are exactly that service account."""
    if target.mode == MODE_EMULATOR:
        from google.auth.credentials import AnonymousCredentials
        return AnonymousCredentials()
    import google.auth
    loader = loader or google.auth.load_credentials_from_file
    try:
        credentials, _ = loader(target.credentials_path, scopes=list(SCOPES))
    except Exception as exc:
        raise Refused(REFUSED, [f"the credential file could not be loaded ({type(exc).__name__})"]) from None
    email = getattr(credentials, "service_account_email", None)
    if not isinstance(email, str) or not email.endswith(f"@{target.project}.iam.gserviceaccount.com"):
        raise Refused(REFUSED, ["the credentials must be a service account of the target project"])
    if getattr(credentials, "quota_project_id", None) not in (None, target.project):
        raise Refused(REFUSED, ["the credentials name another quota project"])
    if expected_identity is not None and email != expected_identity:
        raise Refused(REFUSED, ["the credentials are not the --expect-service-account identity"])
    return credentials


def connect(target: Target, client_factory: Optional[Callable] = None, loader: Optional[Callable] = None,
            expected_identity: Optional[str] = None):
    credentials = load_credentials(target, loader, expected_identity)
    if client_factory is None:
        from google.cloud import firestore
        client_factory = firestore.Client
    client = client_factory(project=target.project, credentials=credentials, database=target.database)
    verify_client(client, target)
    return client


def verify_client(client: Any, target: Target) -> None:
    reasons = []
    if getattr(client, "project", None) != target.project:
        reasons.append("the client targets another project")
    if getattr(client, "_database", target.database) != target.database:
        reasons.append("the client targets another database")
    if getattr(client, "_emulator_host", None) != target.emulator_host:
        reasons.append("the client does not target the checked endpoint (emulator host mismatch)")
    if target.mode != MODE_EMULATOR and not str(getattr(client, "_target", CLOUD_TARGET)).startswith(CLOUD_TARGET):
        reasons.append("the client does not target firestore.googleapis.com")
    if reasons:
        raise Refused(REFUSED, reasons)


def read_programs(client: Any) -> Dict[str, Fresh]:
    return {item.id: Fresh(item.to_dict(), getattr(item, "update_time", None))
            for item in client.collection(COLLECTION).stream()}


# ------------------------------------------------------------------------------------------------ files
def _write_new(path: Path, text: str) -> None:
    try:
        executor._write_new_file(path, text)
    except executor.BackupError as exc:
        raise Refused(BACKUP_FAILED, [str(exc)]) from None


def _require_outside(path: Path, label: str) -> None:
    if not path.is_absolute() or not _outside_repository(path):
        raise Refused(REFUSED, [f"{label} must be an absolute path outside the repository"])


def plan_document(target: Target, transformation: Transformation, fresh: Dict[str, Fresh],
                  created_at: str) -> Dict[str, Any]:
    body = {
        "plan_format": PLAN_FORMAT, "tool_version": TOOL_VERSION, "created_at": created_at,
        "target": {"mode": target.mode, "project": target.project, "database": target.database,
                   "collection": COLLECTION},
        "transformation": {**transformation.inputs,
                           "operation_set_fingerprint": transformation.operation_set_fingerprint},
        "source": {"content_fingerprint": _content({k: v.data for k, v in fresh.items()}),
                   "update_times": _versions(fresh)},
        "counts": {"documents": len(fresh), "updates": sum(o.kind == planner.OP_UPDATE for o in transformation.operations),
                   "archives": sum(o.kind == planner.OP_ARCHIVE for o in transformation.operations), "creates": 0,
                   "expected_active": EXPECTED_ACTIVE, "expected_archived": EXPECTED_ARCHIVED},
        "operations": [{"program_id": o.program_id, "programme_code": o.programme_code, "kind": o.kind,
                        "fields": [n for n, _ in o.changes], "previous": _encode_changes(o.previous),
                        "new": _encode_changes(o.changes)} for o in transformation.operations],
        "not_included": ["T101 (creation blocked until its record is verified)",
                         "no criteria beyond the reviewed artefact (MIMET-2 / R03-R04 stay as reviewed)"],
    }
    return {**body, "plan_fingerprint": planner.fingerprint(body)}


def load_plan(path: Path, approve: str, target: Target, transformation: Transformation) -> Dict[str, Any]:
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Refused(REFUSED, [f"the plan cannot be read ({type(exc).__name__})"]) from None
    reasons = []
    body = {k: v for k, v in plan.items() if k != "plan_fingerprint"} if isinstance(plan, dict) else {}
    if not isinstance(plan, dict) or plan.get("plan_format") != PLAN_FORMAT:
        raise Refused(REFUSED, ["not a catalogue release plan"])
    if planner.fingerprint(body) != plan.get("plan_fingerprint"):
        reasons.append("the plan's fingerprint does not match its content (edited plan)")
    if plan.get("plan_fingerprint") != approve:
        reasons.append("--approve-plan-fingerprint is not this plan's fingerprint")
    if plan.get("target") != {"mode": target.mode, "project": target.project, "database": target.database,
                              "collection": COLLECTION}:
        reasons.append("the plan was made for another mode, project or database")
    expected = plan_document(target, transformation, {}, plan.get("created_at", ""))
    if plan.get("transformation") != expected["transformation"] or plan.get("operations") != expected["operations"]:
        reasons.append("the plan's operations differ from the transformation rebuilt from the committed sources")
    if (plan.get("source") or {}).get("content_fingerprint") != LEGACY_SOURCE_CONTENT_FINGERPRINT \
            or len((plan.get("source") or {}).get("update_times") or {}) != EXPECTED_DOCUMENTS:
        reasons.append("the plan does not bind the inspected legacy source")
    if reasons:
        raise Refused(REFUSED, reasons)
    return plan


def validate_authorisation(authorisation: Any, now: Optional[datetime.datetime]) -> List[str]:
    """Problems with a production release authorisation (M6-4 P0B); an empty list means it is well-formed and valid
    at `now` (a timezone-aware time). Every deviation is a problem: the lock stays closed (fail closed)."""
    if not isinstance(authorisation, dict):
        return ["it must be a dictionary"]
    reasons: List[str] = []
    missing, extra = sorted(AUTHORISATION_FIELDS - set(authorisation)), sorted(map(str, set(authorisation) - AUTHORISATION_FIELDS))
    if missing:
        reasons.append("missing fields: " + ", ".join(missing))
    if extra:
        reasons.append("unknown fields: " + ", ".join(extra))
    value = lambda name: authorisation.get(name) if isinstance(authorisation.get(name), str) else None  # noqa: E731
    if not value("id") or not RELEASE_ID_RE.fullmatch(value("id")):
        reasons.append("id must be a release ID (3-64 letters, digits, '.', '_' or '-')")
    if not value("plan_fingerprint") or not FINGERPRINT_RE.fullmatch(value("plan_fingerprint")):
        reasons.append("plan_fingerprint must be 64 lowercase hexadecimal characters")
    if not value("writer_service_account") or not WRITER_RE.fullmatch(value("writer_service_account")):
        reasons.append(f"writer_service_account must be a service account of {PRODUCTION_PROJECT}")
    expires = None
    if value("expires_at") and EXPIRES_AT_RE.fullmatch(value("expires_at")):
        try:
            expires = datetime.datetime.strptime(value("expires_at"), "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=datetime.timezone.utc)
        except ValueError:
            expires = None
    if expires is None:
        reasons.append("expires_at must be a UTC time written YYYY-MM-DDTHH:MM:SSZ")
    elif not isinstance(now, datetime.datetime) or now.tzinfo is None or now.utcoffset() is None:
        reasons.append("the current time is not timezone-aware: expiry cannot be checked")
    elif now >= expires:
        reasons.append("it has expired")
    elif expires - now > MAX_AUTHORISATION_WINDOW:
        reasons.append("expires_at is more than 48 hours ahead")
    return reasons


def _production_lock(target: Target, release_id: Optional[str], writer: Optional[str], plan_fingerprint: Any,
                     now: Optional[datetime.datetime]) -> None:
    """Production apply and rollback: the committed authorisation must be valid now and name exactly this release,
    writer identity and plan. Other modes: nothing is checked, but a release authorisation is refused there."""
    if target.mode != MODE_PRODUCTION:
        if release_id is not None:
            raise Refused(REFUSED, ["--release-authorisation is used only in production mode"])
        return
    if target.project != PRODUCTION_PROJECT:
        raise Refused(REFUSED, [f"a production release authorisation applies only to {PRODUCTION_PROJECT}"])
    authorisation = PRODUCTION_RELEASE_AUTHORISATION
    if authorisation is None:
        raise Refused(REFUSED, ["production apply and rollback are LOCKED: no production release authorisation exists "
                                "(PRODUCTION_RELEASE_AUTHORISATION is None; it needs a separately approved release)"])
    problems = validate_authorisation(authorisation, now)
    if problems:
        raise Refused(REFUSED, ["the production release authorisation is invalid, so the lock stays closed: "
                                + "; ".join(problems)])
    reasons = []
    if release_id != authorisation["id"]:
        reasons.append("--release-authorisation does not name the committed release")
    if writer is None or writer != authorisation["writer_service_account"]:
        reasons.append("--expect-service-account is not the writer identity named by the committed release authorisation")
    if plan_fingerprint != authorisation["plan_fingerprint"]:
        reasons.append("the plan is not the one named by the committed release authorisation")
    if reasons:
        raise Refused(REFUSED, reasons)


def check_backup_provenance(backup_path: Path, document: Dict[str, Any], sha: str, restored: Dict[str, Any]) -> None:
    """Production rollback (M6-4 P0B): the backup must be internally consistent and be the one recorded by a verified
    apply of its plan (the apply record written next to it). Raises Refused(REFUSED)."""
    reasons = []
    if document.get("content_fingerprint") != _content(restored) \
            or document.get("content_fingerprint") != LEGACY_SOURCE_CONTENT_FINGERPRINT:
        reasons.append("the backup's recorded content fingerprint is not its content (the inspected legacy source)")
    if set((document.get("update_times") or {})) != set(restored) or len(restored) != EXPECTED_DOCUMENTS:
        reasons.append("the backup's update times do not cover exactly its 35 documents")
    record_path = backup_path.with_name(backup_path.stem + "-apply-record.json")
    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise Refused(REFUSED, reasons + [f"the apply record of this backup cannot be read ({type(exc).__name__})"]) from None
    expected = {"record_format": RECORD_FORMAT, "operation": "apply", "outcome": COMMITTED_VERIFIED,
                "plan_fingerprint": document.get("plan_fingerprint"), "backup": backup_path.name,
                "backup_sha256": sha, "target": document.get("target")}
    if not isinstance(record, dict) or any(record.get(key) != value for key, value in expected.items()):
        reasons.append("the apply record does not show a verified apply of this backup's plan with this backup")
    if reasons:
        raise Refused(REFUSED, reasons)


def backup_document(target: Target, fresh: Dict[str, Fresh], plan_fingerprint: str, created_at: str) -> Dict[str, Any]:
    return {
        "backup_format": BACKUP_FORMAT, "tool_version": TOOL_VERSION, "created_at": created_at,
        "target": {"mode": target.mode, "project": target.project, "database": target.database, "collection": COLLECTION},
        "plan_fingerprint": plan_fingerprint,
        "content_fingerprint": _content({k: v.data for k, v in fresh.items()}),
        "update_times": _versions(fresh),
        "documents": [{"id": doc_id, "data": executor.encode_value(fresh[doc_id].data)} for doc_id in sorted(fresh)],
    }


def write_backup(directory: Path, target: Target, fresh: Dict[str, Fresh], plan_fingerprint: str,
                 now: datetime.datetime) -> Tuple[Path, str]:
    _require_outside(directory, "--backup-dir")
    if not directory.is_dir():
        raise Refused(BACKUP_FAILED, ["the backup directory does not exist"])
    document = backup_document(target, fresh, plan_fingerprint, now.isoformat())
    path = directory / f"catalogue-release-backup-{target.mode}-{plan_fingerprint[:12]}-{now:%Y%m%dT%H%M%S%fZ}.json"
    _write_new(path, json.dumps(document, ensure_ascii=True, indent=1, sort_keys=True) + "\n")
    raw = path.read_bytes()
    restored = read_backup_documents(json.loads(raw.decode("utf-8")))
    if restored != {k: v.data for k, v in fresh.items()}:
        raise Refused(BACKUP_FAILED, ["the backup read back does not reproduce the collection exactly"])
    return path, hashlib.sha256(raw).hexdigest()


def read_backup_documents(document: Dict[str, Any]) -> Dict[str, Any]:
    return {entry["id"]: executor.decode_value(entry["data"]) for entry in document["documents"]}


# ------------------------------------------------------------------------------------------------ batches
def _queue(client: Any, fresh: Dict[str, Fresh], fields_by_id: Dict[str, Dict[str, Any]]):
    batch = client.batch()
    collection = client.collection(COLLECTION)
    for doc_id in sorted(fields_by_id):
        batch.update(collection.document(doc_id), fields_by_id[doc_id],
                     option=client.write_option(last_update_time=fresh[doc_id].update_time))
    return batch


def check_batch(batch: Any, fields_by_id: Dict[str, Dict[str, Any]]) -> List[str]:
    """The encoded writes (real SDK batch): exactly one field-level update per intended programme, each with an
    update-time precondition, masks equal to the intended fields, nothing else."""
    pbs = getattr(batch, "_write_pbs", None)
    if pbs is None:
        return []
    reasons = []
    if len(pbs) != len(fields_by_id):
        reasons.append("the encoded batch does not hold exactly one write per intended programme")
    for pb, doc_id in zip(pbs, sorted(fields_by_id)):
        if not pb.update.name.endswith(f"/documents/{COLLECTION}/{doc_id}") \
                or sorted(pb.update_mask.field_paths) != sorted(fields_by_id[doc_id]) \
                or not pb._pb.current_document.HasField("update_time") or pb._pb.HasField("delete"):
            reasons.append(f"{doc_id}: the encoded write is not a guarded field-level update of that programme")
    return reasons


def _commit_and_verify(client: Any, batch: Any, expected: Dict[str, Any], ok: str, failed: str,
                       baseline: Dict[str, Any]) -> Tuple[str, List[str], Dict[str, Fresh]]:
    status, _, error = executor.commit_once(batch)
    after = read_programs(client)
    contents = {k: v.data for k, v in after.items()}
    if status == "committed":
        if contents == expected:
            return ok, [], after
        return failed, ["the committed collection differs from the expected result"], after
    detail = [f"commit {status}: {error.get('type')} {error.get('code') or ''}".strip()] if error else []
    if status == "rejected":                 # definitive: Firestore applied nothing from this batch (atomic)
        changed = [] if contents == baseline else ["the collection was changed by another writer: re-plan after review"]
        return COMMIT_REJECTED, detail + ["nothing was applied by this run"] + changed, after
    if contents == baseline:
        return (COMMIT_REJECTED if status == "rejected" else NOT_APPLIED), detail + ["nothing was applied"], after
    if contents == expected:
        return ok, detail + ["the commit outcome was reconciled read-only: applied"], after
    return OUTCOME_UNKNOWN, detail + ["the collection matches neither state: manual reconciliation needed"], after


# ------------------------------------------------------------------------------------------------ commands
def _clock() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def run_plan(target: Target, out: Path, client: Any, transformation: Transformation,
             now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    _require_outside(out, "--plan-out")
    fresh = read_programs(client)
    state, reasons = classify(fresh, transformation)
    if state == STATE_MIGRATED:
        return {"outcome": ALREADY_MIGRATED, "reasons": ["the collection already is the accepted migrated catalogue"]}
    if state != STATE_SOURCE:
        raise Refused(DIVERGENT, reasons)
    document = plan_document(target, transformation, fresh, (now or _clock()).isoformat())
    _write_new(out, json.dumps(document, ensure_ascii=True, indent=1, sort_keys=True) + "\n")
    return {"outcome": PLANNED, "plan": str(out), "plan_fingerprint": document["plan_fingerprint"],
            "counts": document["counts"], "source_content_fingerprint": document["source"]["content_fingerprint"]}


def run_apply(target: Target, plan_path: Path, approve: str, confirm_project: str, confirm_database: str,
              backup_dir: Path, client: Any, transformation: Transformation, release_id: Optional[str] = None,
              now: Optional[datetime.datetime] = None, before_commit: Optional[Callable[[], None]] = None,
              writer: Optional[str] = None) -> Dict[str, Any]:
    if (confirm_project, confirm_database) != (target.project, target.database):
        raise Refused(REFUSED, ["--confirm-project and --confirm-database must repeat the target exactly"])
    plan = load_plan(plan_path, approve, target, transformation)
    _production_lock(target, release_id, writer, plan["plan_fingerprint"], now or _clock())
    _require_outside(backup_dir, "--backup-dir")
    fresh = read_programs(client)
    state, reasons = classify(fresh, transformation)
    if state == STATE_MIGRATED:
        return {"outcome": ALREADY_MIGRATED, "reasons": ["already the accepted migrated catalogue; nothing written"]}
    if state != STATE_SOURCE:
        raise Refused(DIVERGENT, reasons)
    if _versions(fresh) != plan["source"]["update_times"]:
        raise Refused(STALE_PLAN, ["the source documents changed since the plan was made (update times differ)"])
    now = now or _clock()
    backup_path, backup_sha = write_backup(backup_dir, target, fresh, plan["plan_fingerprint"], now)
    fields = {o.program_id: {n: copy.deepcopy(v) for n, v in o.changes} for o in transformation.operations}
    batch = _queue(client, fresh, fields)
    problems = check_batch(batch, fields)
    if problems:
        raise Refused(REFUSED, problems)
    if before_commit:
        before_commit()                          # test hook: inject a concurrent change or failure
    if _versions(read_programs(client)) != plan["source"]["update_times"]:
        raise Refused(STALE_PLAN, ["a source document changed after the backup; nothing was written"])
    outcome, notes, after = _commit_and_verify(client, batch, transformation.expected_post, COMMITTED_VERIFIED,
                                               COMMITTED_VERIFICATION_FAILED, transformation.source)
    if outcome == COMMITTED_VERIFIED:
        problems = validate_catalogue({k: v.data for k, v in after.items()})
        if problems:
            outcome, notes = COMMITTED_VERIFICATION_FAILED, notes + problems
    record = {"record_format": RECORD_FORMAT, "tool_version": TOOL_VERSION, "operation": "apply", "outcome": outcome,
              "notes": notes, "target": plan["target"], "plan_fingerprint": plan["plan_fingerprint"],
              "backup": backup_path.name, "backup_sha256": backup_sha, "recorded_at": _clock().isoformat(),
              "post_content_fingerprint": _content({k: v.data for k, v in after.items()}),
              "post_update_times": _versions(after)}
    _write_new(backup_dir / (backup_path.stem + "-apply-record.json"), json.dumps(record, indent=1, sort_keys=True) + "\n")
    return {**record, "backup_path": str(backup_path)}


def run_rollback(target: Target, backup_path: Path, approve_sha: str, confirm_project: str, confirm_database: str,
                 client: Any, transformation: Transformation, release_id: Optional[str] = None,
                 before_commit: Optional[Callable[[], None]] = None, writer: Optional[str] = None,
                 now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    if (confirm_project, confirm_database) != (target.project, target.database):
        raise Refused(REFUSED, ["--confirm-project and --confirm-database must repeat the target exactly"])
    try:
        raw = backup_path.read_bytes()
        document = json.loads(raw.decode("utf-8"))
        restored = read_backup_documents(document)
    except (OSError, ValueError, KeyError, executor.BackupError) as exc:
        raise Refused(REFUSED, [f"the backup cannot be read ({type(exc).__name__})"]) from None
    sha = hashlib.sha256(raw).hexdigest()
    if sha != approve_sha:
        raise Refused(REFUSED, ["--approve-backup-sha256 is not this backup's SHA-256"])
    if document.get("backup_format") != BACKUP_FORMAT or document.get("target") != {
            "mode": target.mode, "project": target.project, "database": target.database, "collection": COLLECTION}:
        raise Refused(REFUSED, ["the backup belongs to another mode, project or database"])
    if restored != transformation.source or _content(restored) != LEGACY_SOURCE_CONTENT_FINGERPRINT:
        raise Refused(REFUSED, ["the backup is not the inspected legacy source"])
    # Production: plan-bound (M6-4 P0B) — the committed authorisation must name the plan recorded in this backup, and
    # the backup's provenance is checked; the SHA-256 approved at run time was already checked above.
    _production_lock(target, release_id, writer, document.get("plan_fingerprint"), now or _clock())
    if target.mode == MODE_PRODUCTION:
        check_backup_provenance(backup_path, document, sha, restored)
    fresh = read_programs(client)
    state, reasons = classify(fresh, transformation)
    if state == STATE_SOURCE:
        return {"outcome": ALREADY_RESTORED, "reasons": ["the collection already is the backed-up source"]}
    if state != STATE_MIGRATED:
        raise Refused(DIVERGENT, reasons + ["rollback restores only an unchanged migrated catalogue; records changed "
                                            "after the migration need a targeted, reviewed correction"])
    from google.cloud.firestore import DELETE_FIELD
    fields = {o.program_id: {n: (DELETE_FIELD if v is planner.ABSENT else copy.deepcopy(v)) for n, v in o.previous}
              for o in transformation.operations}
    batch = _queue(client, fresh, fields)
    problems = check_batch(batch, fields)
    if problems:
        raise Refused(REFUSED, problems)
    if before_commit:
        before_commit()
    outcome, notes, after = _commit_and_verify(client, batch, transformation.source, ROLLED_BACK_VERIFIED,
                                               ROLLBACK_VERIFICATION_FAILED, transformation.expected_post)
    record = {"record_format": RECORD_FORMAT, "tool_version": TOOL_VERSION, "operation": "rollback", "outcome": outcome,
              "notes": notes, "target": document["target"], "backup": backup_path.name, "backup_sha256": sha,
              "recorded_at": _clock().isoformat(), "post_content_fingerprint": _content({k: v.data for k, v in after.items()})}
    _write_new(backup_path.parent / (backup_path.stem + f"-rollback-record-{_clock():%Y%m%dT%H%M%S%fZ}.json"),
               json.dumps(record, indent=1, sort_keys=True) + "\n")
    return record


EXIT_BY_OUTCOME = {PLANNED: EXIT_OK, ALREADY_MIGRATED: EXIT_OK, COMMITTED_VERIFIED: EXIT_OK, ALREADY_RESTORED: EXIT_OK,
                   ROLLED_BACK_VERIFIED: EXIT_OK, REFUSED: EXIT_REFUSED, STALE_PLAN: EXIT_REFUSED,
                   BACKUP_FAILED: EXIT_REFUSED, COMMIT_REJECTED: EXIT_REFUSED, NOT_APPLIED: EXIT_REFUSED,
                   DIVERGENT: EXIT_MANUAL, COMMITTED_VERIFICATION_FAILED: EXIT_MANUAL, OUTCOME_UNKNOWN: EXIT_MANUAL,
                   ROLLBACK_VERIFICATION_FAILED: EXIT_MANUAL}


def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="2027 catalogue release migration (dry run by default).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("plan", "apply", "rollback"):
        p = sub.add_parser(name)
        p.add_argument("--mode", required=True, choices=MODES)
        p.add_argument("--project", required=True)
        p.add_argument("--database", required=True)
        p.add_argument("--credentials")
        if name == "plan":
            p.add_argument("--plan-out", required=True)
        else:
            p.add_argument("--confirm-project", required=True)
            p.add_argument("--confirm-database", required=True)
            p.add_argument("--release-authorisation")
            p.add_argument("--expect-service-account")
        if name == "apply":
            p.add_argument("--plan", required=True)
            p.add_argument("--approve-plan-fingerprint", required=True)
            p.add_argument("--backup-dir", required=True)
        if name == "rollback":
            p.add_argument("--backup", required=True)
            p.add_argument("--approve-backup-sha256", required=True)
    return parser.parse_args(argv)


def run(argv: Optional[Sequence[str]] = None, client_factory: Optional[Callable] = None,
        loader: Optional[Callable] = None) -> Tuple[int, Dict[str, Any]]:
    args = parse_args(argv)
    try:
        target = check_target(args.mode, args.project, args.database, args.credentials)
        transformation = build_transformation()
        if args.command == "plan":
            _require_outside(Path(args.plan_out), "--plan-out")
        elif args.command == "apply":
            _require_outside(Path(args.backup_dir), "--backup-dir")
        expected = getattr(args, "expect_service_account", None)
        if args.command != "plan":
            if target.mode == MODE_EMULATOR and expected:
                raise Refused(REFUSED, ["emulator mode uses no credentials (no --expect-service-account)"])
            if target.mode != MODE_EMULATOR and not expected:
                raise Refused(REFUSED, [f"{args.command} in {target.mode} mode needs --expect-service-account "
                                        "(the exact writer identity)"])
            if target.mode != MODE_PRODUCTION and args.release_authorisation is not None:
                raise Refused(REFUSED, ["--release-authorisation is used only in production mode"])
        client = connect(target, client_factory, loader, expected)
        if args.command == "plan":
            result = run_plan(target, Path(args.plan_out), client, transformation)
        elif args.command == "apply":
            result = run_apply(target, Path(args.plan), args.approve_plan_fingerprint, args.confirm_project,
                               args.confirm_database, Path(args.backup_dir), client, transformation,
                               args.release_authorisation, writer=expected)
        else:
            result = run_rollback(target, Path(args.backup), args.approve_backup_sha256, args.confirm_project,
                                  args.confirm_database, client, transformation, args.release_authorisation,
                                  writer=expected)
    except Refused as exc:
        result = {"outcome": exc.outcome, "reasons": exc.reasons}
    return EXIT_BY_OUTCOME.get(result["outcome"], EXIT_MANUAL), result


def main() -> int:
    code, result = run()
    print(json.dumps(result, indent=1, sort_keys=True, default=str))
    return code


if __name__ == "__main__":
    sys.exit(main())
