# backend/scripts/staging_seed.py
"""
Staging seeder (M6-3C): reproduce the SANITISED production structure found by the M6-1 read-only inspection
(docs/PROJECT_STATUS.md section 8 AW) in the staging project with FICTIONAL, deterministic records only, so that the
production cutover (docs/RELEASE_READINESS_RUNBOOK.md section 10) can be rehearsed on a real Firebase project.

Seeded (the M6-1 counts, shapes and relationships; never a production identifier, email, grade or assessment):
  programs 35 (the ORIGINAL pre-2027 catalogue: the retired JSON, no status; content fingerprint 9ba7d591...),
  users 7, results 6, ai_assessments 11 (3 orphaned), assessment_sessions 5 (pre-Batch-2, auto-style IDs),
  spm_results 2, account_access 0; Firebase Authentication 11 accounts (1 administrator with the custom claim
  admin: true and no profile, 7 students with profiles, 3 without), all enabled, password sign-in.
NOT seeded: the migrated catalogue, account_access records, announcements, drafts, audit records, anything copied from
production or from an emulator export.

Modes:
  staging   project EXACTLY route2unikl-staging, database (default); explicit --credentials only (a service-account
            key or an impersonated-service-account ADC file, absolute, outside the repository). plan/verify accept the
            staging inspector or migrator; apply needs EXACTLY the staging migrator. Refuses GOOGLE_APPLICATION_
            CREDENTIALS, every emulator variable and a foreign GOOGLE_CLOUD_PROJECT / GCLOUD_PROJECT.
  emulator  a DISPOSABLE emulator pair only (rehearsal and tests): a demo- project other than the day-to-day
            demo-route2unikl, loopback hosts, never the day-to-day ports 8080 / 9099; no credentials.
  Production (route2unikl) and the day-to-day emulator are refused in every mode.

Usage (from backend/):
  python -m scripts.staging_seed plan   --mode M --project P --database "(default)" [--credentials F] [--report R]
      DRY RUN (default action): reads Firebase Authentication and Firestore, classifies the target (empty / partial /
      complete / conflict) and prints the plan with its fingerprint. Writes nothing to the target.
  python -m scripts.staging_seed apply  --mode M --project P --database "(default)" [--credentials F]
         --approve-plan-fingerprint FP --confirm-project P --confirm-database D
         --passwords-file <file outside the repository> --report <new file outside the repository>
      Creates ONLY the missing planned items (create-only): Auth accounts with fixed fictional uids, the
      administrator claim, then every missing document in ONE atomic Firestore batch; then re-reads and verifies.
  python -m scripts.staging_seed verify --mode M --project P --database "(default)" [--credentials F] [--report R]
      Read-only: exit 0 only when the target holds exactly the complete seed.

Passwords: fictional test passwords are generated with `secrets` on the first apply and written ONCE (create-new) to
--passwords-file, outside the repository, BEFORE any account is created; they are never printed, logged or reported.
A resumed apply must be given the same file. Keep it outside Git; delete it when staging is retired.

Partial failure and recovery (Firebase Authentication and Firestore are not one transaction): accounts are created
one by one with fixed uids; documents are created in one atomic batch AFTER the accounts. Any interruption leaves only
planned, unmodified items. Recovery = run the SAME apply command again with the SAME passwords file: the target is
re-read, every existing planned item must match its fixture exactly, and only the missing ones are created. Anything
unexpected or different (another account or document, a changed field, a subcollection) stops the tool before any
write (exit 3); nothing is ever updated or deleted by this tool.

Exit codes: 0 = planned / seeded and verified / already seeded; 1 = refused, nothing written; 2 = apply stopped
part-way or verification failed (re-run to resume; see the report); 3 = conflict: unexpected data, nothing written.
"""
import argparse
import copy
import datetime
import hashlib
import json
import os
import re
import secrets
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Sequence, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts import catalogue_2027_release as release  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402

SEED_VERSION = "m6-3c-staging-seed-1"
REPOSITORY_ROOT = BACKEND_DIR.parent
MODE_EMULATOR, MODE_STAGING = "emulator", "staging"
MODES = (MODE_EMULATOR, MODE_STAGING)
STAGING_PROJECT = "route2unikl-staging"
STAGING_DATABASE = "(default)"
STAGING_MIGRATOR = f"staging-migrator@{STAGING_PROJECT}.iam.gserviceaccount.com"
STAGING_INSPECTOR = f"staging-inspector@{STAGING_PROJECT}.iam.gserviceaccount.com"
READERS = (STAGING_INSPECTOR, STAGING_MIGRATOR)
PRODUCTION_PROJECT = "route2unikl"
DAY_TO_DAY_PROJECT = "demo-route2unikl"
DAY_TO_DAY_PORTS = ("8080", "9099")
LOOPBACK_HOST_RE = re.compile(r"^(127\.0\.0\.1|localhost):([0-9]{2,5})$")
EMULATOR_VARIABLES = release.EMULATOR_VARIABLES
GOOGLE_PROJECT_VARIABLES = ("GOOGLE_CLOUD_PROJECT", "GCLOUD_PROJECT")
SCOPES = ("https://www.googleapis.com/auth/cloud-platform", "https://www.googleapis.com/auth/datastore",
          "https://www.googleapis.com/auth/firebase", "https://www.googleapis.com/auth/identitytoolkit",
          "https://www.googleapis.com/auth/userinfo.email")

SEED_COLLECTIONS = ("programs", "users", "results", "ai_assessments", "assessment_sessions", "spm_results")
TARGET_COUNTS = {"programs": 35, "users": 7, "results": 6, "ai_assessments": 11, "assessment_sessions": 5,
                 "spm_results": 2, "account_access": 0}
TARGET_ACCOUNTS = {"total": 11, "administrators": 1, "students_with_profile": 7, "students_without_profile": 3}
MAX_BATCH_WRITES = 500

STATE_EMPTY, STATE_PARTIAL, STATE_COMPLETE, STATE_CONFLICT = "empty", "partial", "complete", "conflict"
PLANNED, ALREADY_SEEDED, SEEDED_VERIFIED = "planned", "already_seeded", "seeded_verified"
REFUSED, CONFLICT, VERIFIED = "refused", "conflict", "verified"
STOPPED_AUTH, STOPPED_FIRESTORE, VERIFICATION_FAILED = ("stopped_during_auth", "stopped_during_firestore",
                                                        "verification_failed")
EXIT_OK, EXIT_REFUSED, EXIT_PARTIAL, EXIT_CONFLICT = 0, 1, 2, 3


class Refused(Exception):
    def __init__(self, outcome: str, reasons: Sequence[str]):
        super().__init__(outcome)
        self.outcome = outcome
        self.reasons = list(reasons)


# ================================================================================================ fixtures
def _ts(year: int, month: int, day: int, hour: int = 9) -> datetime.datetime:
    return datetime.datetime(year, month, day, hour, 0, 0, tzinfo=datetime.timezone.utc)


def fictional_uid(label: str) -> str:
    """A fixed, obviously fictional 28-character uid (the length of a Firebase uid); never a production uid."""
    return ("r2uStagingFict" + label.upper()).ljust(28, "0")


def fictional_email(label: str) -> str:
    return f"r2u-staging-{label}@example.test"       # RFC 2606 reserved domain: nothing is ever delivered


@dataclass(frozen=True)
class FixtureAccount:
    label: str
    uid: str
    email: str
    admin: bool
    email_verified: bool
    profile: bool


@dataclass(frozen=True)
class Fixtures:
    accounts: Tuple[FixtureAccount, ...]
    documents: Dict[str, Dict[str, Dict[str, Any]]]
    orphan_uids: Tuple[str, ...]

    def account(self, label: str) -> FixtureAccount:
        return next(a for a in self.accounts if a.label == label)


STUDENTS_WITH_PROFILE = ("s1", "s2", "s3", "s4", "s5", "s6", "s7")
STUDENTS_WITHOUT_PROFILE = ("n1", "n2", "n3")
ORPHANS = ("orphan1", "orphan2", "orphan3")
SUBJECTS = ("BAHASA MELAYU", "BAHASA INGGERIS", "MATEMATIK", "SEJARAH", "PENDIDIKAN MORAL", "SAINS", "FIZIK",
            "KIMIA", "BIOLOGI", "MATEMATIK TAMBAHAN")
GRADES = ("A+", "A", "A-", "B+", "B", "C+", "C")
PATHWAY_LABELS = ("General Logic", "Problem Solving", "Pattern Recognition", "Time Management",
                  "Teamwork & Ethics", "Learning Agility", "Logical Deduction")


def _subjects(seed: int, count: int) -> List[Dict[str, str]]:
    return [{"subject": SUBJECTS[i], "grade": GRADES[(seed + 2 * i) % len(GRADES)]} for i in range(count)]


def _assessment(uid: str, role: str, seed: int, snapshot: int, answers: int, completed: datetime.datetime):
    answer_list = [{"category": PATHWAY_LABELS[(seed + i) % len(PATHWAY_LABELS)],
                    "question": f"Fictional legacy question {i + 1}?", "selectedOption": "ABCD"[(seed + i) % 4],
                    "isCorrect": (seed + i) % 3 != 0} for i in range(answers)]
    scores: Dict[str, int] = {}
    for category in sorted({a["category"] for a in answer_list}):
        group = [a for a in answer_list if a["category"] == category]
        scores[category] = round(100 * sum(a["isCorrect"] for a in group) / len(group))
    return {"userId": uid, "userRole": role, "isDemoMode": True, "completedAt": completed,
            "academicSnapshot": _subjects(seed, snapshot), "answers": answer_list, "scoresByPathway": scores}


def _session(uid: str, index: int, status: str, model: str, created: datetime.datetime,
             completed: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    fields = ("Chemical", "Health Sciences")
    questions = [{"id": f"q{i}", "field": fields[(i - 1) // 5], "skill": "Fictional reasoning",
                  "question": f"Fictional legacy session {index} question {i}?",
                  "options": ["Option A", "Option B", "Option C", "Option D"], "answer_index": (i + index) % 4}
                 for i in range(1, 11)]
    data = {"uid": uid, "status": status, "attempts": 1, "model": model, "generation_ms": 900 + 37 * index,
            "interests": ["Chemical & Food Technology", "Health & Medical Sciences"], "created_at": created,
            "questions": questions}
    if status == "completed":
        answers = {f"q{i}": (i + index + (1 if i % 4 == 0 else 0)) % 4 for i in range(1, 11)}
        correct = {name: sum(1 for q in questions if q["field"] == name and answers[q["id"]] == q["answer_index"])
                   for name in fields}
        data.update(answers=answers, completed_at=completed, correct=sum(correct.values()),
                    scores={name: {"correct": correct[name], "total": 5, "percent": correct[name] * 20}
                            for name in fields})
    return data


def build_fixtures() -> Fixtures:
    """The deterministic fictional seed. Same input, same output: no randomness, no clock, no production value."""
    accounts = [FixtureAccount("admin", fictional_uid("admin"), fictional_email("admin"), True, True, False)]
    for label in STUDENTS_WITH_PROFILE + STUDENTS_WITHOUT_PROFILE:
        accounts.append(FixtureAccount(label, fictional_uid(label), fictional_email(label), False,
                                       label in ("s1", "s2", "s3"), label in STUDENTS_WITH_PROFILE))
    by = {a.label: a for a in accounts}
    uid = {label: a.uid for label, a in by.items()}
    orphan_uids = tuple(fictional_uid(label) for label in ORPHANS)

    # users (7): the four M6-1 field sets; long boolean flags on the 5 full profiles (3 with the plan flag).
    full = {"chosenInterests": ["Computing & Digital Technology", "Engineering & Technology"],
            "hasCompletedProfile": True, "hasUploadedResults": True, "hasViewedRecommendations": True}
    users = {}
    for label, role, created, extra in (
            ("s1", "spm_leaver", _ts(2026, 4, 14), {**full, "currentStep": 4, "hasCompletedPreparationPlan": True,
                                                   "updatedAt": _ts(2026, 11, 2)}),
            ("s2", "form_4_5", _ts(2026, 5, 6), {**full, "currentStep": 3, "updatedAt": _ts(2026, 10, 20),
                                                 "chosenInterests": ["Business Management & Logistics",
                                                                     "Creative, Arts, Design & Multimedia"]}),
            ("s3", "spm_leaver", _ts(2026, 5, 9), {**full, "currentStep": 4, "hasCompletedPreparationPlan": True,
                                                  "updatedAt": _ts(2026, 11, 4),
                                                  "chosenInterests": ["Chemical & Food Technology",
                                                                      "Health & Medical Sciences"]}),
            ("s4", "spm_leaver", _ts(2026, 5, 21), {**full, "currentStep": 4, "updatedAt": _ts(2026, 11, 6),
                                                   "interests": ["Computing", "Engineering"],
                                                   "latestAssessmentId": "fictional-legacy-assessment-s4",
                                                   "chosenInterests": ["Computing & Digital Technology",
                                                                       "Marine & Maritime"]}),
            ("s5", "form_4_5", _ts(2026, 10, 15), {}),
            ("s6", "spm_leaver", _ts(2026, 11, 3), {"currentStep": 2, "hasUploadedResults": True}),
            ("s7", "form_4_5", _ts(2026, 11, 8), {**full, "currentStep": 4, "hasCompletedPreparationPlan": True,
                                                 "updatedAt": _ts(2026, 11, 9),
                                                 "chosenInterests": ["Aviation, Automotive & Transportation",
                                                                     "Engineering & Technology"]})):
        users[uid[label]] = {"name": f"Fictional Student {label.upper()}", "email": by[label].email, "role": role,
                             "createdAt": created, **copy.deepcopy(extra)}

    # results (6): legacy list only; 3 self-asserted verified/OCR, 3 manual; 1 without a profile (n1); 33 entries.
    results = {}
    for label, verified, count, updated in (("s1", True, 6, _ts(2026, 5, 2)), ("s2", False, 5, _ts(2026, 10, 21)),
                                            ("s3", False, 6, _ts(2026, 11, 4)), ("s4", True, 5, _ts(2026, 11, 6)),
                                            ("s6", True, 6, _ts(2026, 11, 3)), ("n1", False, 5, _ts(2026, 11, 12))):
        results[uid[label]] = {
            "userId": uid[label], "email": by[label].email, "updatedAt": updated,
            "results": _subjects(len(results), count),
            **({"status": "verified", "recordType": "OFFICIAL_SPM_CERT", "verificationMethod": "AI_OCR_GEMINI"}
               if verified else {"status": "manual_entry", "recordType": "PREDICTED_GRADES",
                                 "verificationMethod": "MANUAL_ENTRY"})}

    # ai_assessments (11): browser-written legacy records keyed by owner; 3 orphaned (no Auth account);
    # 6 spm_leaver / 5 form_4_5; 61 snapshot entries, 75 answers in total.
    owners = (("s1", "spm_leaver", 6, 7, _ts(2026, 5, 3)), ("s2", "form_4_5", 6, 7, _ts(2026, 5, 8)),
              ("s3", "spm_leaver", 6, 7, _ts(2026, 5, 10)), ("s4", "spm_leaver", 5, 7, _ts(2026, 5, 22)),
              ("s5", "form_4_5", 5, 7, _ts(2026, 10, 16)), ("s7", "form_4_5", 6, 7, _ts(2026, 11, 9)),
              ("n1", "spm_leaver", 5, 7, _ts(2026, 11, 12)), ("n2", "form_4_5", 6, 7, _ts(2026, 11, 13)),
              ("orphan1", "spm_leaver", 5, 6, _ts(2026, 5, 11)), ("orphan2", "spm_leaver", 5, 6, _ts(2026, 5, 12)),
              ("orphan3", "form_4_5", 6, 7, _ts(2026, 11, 14)))
    assessments = {}
    for seed, (label, role, snapshot, answer_count, completed) in enumerate(owners):
        owner = uid.get(label) or fictional_uid(label)
        assessments[owner] = _assessment(owner, role, seed, snapshot, answer_count, completed)

    # assessment_sessions (5): pre-Batch-2 schema, auto-style IDs (not the uid), one owner (s3) with an account;
    # 4 in_progress, 1 completed; two fictional legacy model labels (3 / 2).
    sessions = {}
    for index, (status, model, created) in enumerate((
            ("in_progress", "fictional-legacy-model-a", _ts(2026, 10, 2)),
            ("in_progress", "fictional-legacy-model-a", _ts(2026, 10, 5)),
            ("completed", "fictional-legacy-model-a", _ts(2026, 10, 8)),
            ("in_progress", "fictional-legacy-model-b", _ts(2026, 10, 11)),
            ("in_progress", "fictional-legacy-model-b", _ts(2026, 11, 1))), start=1):
        sessions[f"StgLegacySession{index:04d}"] = _session(
            uid["s3"], index, status, model, created, _ts(2026, 10, 8, 10) if status == "completed" else None)

    # spm_results (2): obsolete, keyed by owner; 9 entries each.
    spm = {uid[label]: {"userId": uid[label], "email": by[label].email, "status": "verified",
                        "results": _subjects(seed, 9), "updatedAt": _ts(2026, 5, 4 + seed)}
           for seed, label in enumerate(("s1", "s6"))}

    # programs (35): the ORIGINAL pre-2027 catalogue (the retired JSON, exactly; no status).
    programs = {record["program_id"]: copy.deepcopy(record) for record in planner.load_baseline()}

    return Fixtures(tuple(accounts), {"programs": programs, "users": users, "results": results,
                                      "ai_assessments": assessments, "assessment_sessions": sessions,
                                      "spm_results": spm}, orphan_uids)


def _canonical(value: Any) -> Any:
    if isinstance(value, datetime.datetime):
        return {"__timestamp__": value.astimezone(datetime.timezone.utc).isoformat()}
    if isinstance(value, dict):
        return {k: _canonical(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [_canonical(v) for v in value]
    return value


def _sha256(value: Any) -> str:
    return hashlib.sha256(json.dumps(_canonical(value), sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf-8")).hexdigest()


def fixture_fingerprint(fixtures: Fixtures) -> str:
    accounts = [{"uid": a.uid, "email": a.email, "admin": a.admin, "email_verified": a.email_verified,
                 "profile": a.profile} for a in fixtures.accounts]
    return _sha256({"seed_version": SEED_VERSION, "accounts": accounts, "documents": fixtures.documents})


def catalogue_fingerprint(programs: Dict[str, Dict[str, Any]]) -> str:
    return release._content(programs)


def plan_fingerprint(mode: str, project: str, database: str, fixtures: Fixtures) -> str:
    return _sha256({"seed_version": SEED_VERSION, "mode": mode, "project": project, "database": database,
                    "fixtures": fixture_fingerprint(fixtures)})


def reference(uid: str) -> str:
    return hashlib.sha256(uid.encode("utf-8")).hexdigest()[:12]


# ================================================================================================ target / clients
class Target(NamedTuple):
    mode: str
    project: str
    database: str
    firestore_host: Optional[str]
    auth_host: Optional[str]
    credentials_path: Optional[str]


def _outside_repository(path: Path) -> bool:
    try:
        path.resolve().relative_to(REPOSITORY_ROOT.resolve())
        return False
    except ValueError:
        return True


def check_target(mode: str, project: str, database: str, credentials: Optional[str],
                 environ: Optional[Dict[str, str]] = None) -> Target:
    """Every environment and project check, before any client or credential exists. Raises Refused(REFUSED)."""
    env = os.environ if environ is None else environ
    reasons: List[str] = []
    if mode not in MODES:
        raise Refused(REFUSED, ["--mode must be emulator or staging (production is never seeded)"])
    if project in (PRODUCTION_PROJECT, DAY_TO_DAY_PROJECT):
        reasons.append("the production project and the day-to-day emulator project are never seeded")
    if env.get("GOOGLE_APPLICATION_CREDENTIALS"):
        reasons.append("GOOGLE_APPLICATION_CREDENTIALS is set: implicit credentials are never used")
    for name in GOOGLE_PROJECT_VARIABLES:
        if env.get(name) and env.get(name) != project:
            reasons.append(f"{name} names another project")
    firestore_host = auth_host = None
    if mode == MODE_EMULATOR:
        if not isinstance(project, str) or not project.startswith("demo-"):
            reasons.append("emulator mode accepts only a disposable demo- project")
        if database != "(default)":
            reasons.append("emulator mode uses the (default) database")
        if credentials:
            reasons.append("emulator mode uses no credentials")
        firestore_host, auth_host = env.get("FIRESTORE_EMULATOR_HOST"), env.get("FIREBASE_AUTH_EMULATOR_HOST")
        for name, host in (("FIRESTORE_EMULATOR_HOST", firestore_host), ("FIREBASE_AUTH_EMULATOR_HOST", auth_host)):
            match = LOOPBACK_HOST_RE.match(host or "")
            if not match:
                reasons.append(f"emulator mode needs {name} on a loopback address")
            elif match.group(2) in DAY_TO_DAY_PORTS:
                reasons.append(f"{name} is the day-to-day emulator (port {match.group(2)}): disposable emulators only")
    else:
        present = [name for name in EMULATOR_VARIABLES if env.get(name)]
        if present:
            reasons.append(f"staging mode refuses emulator variables: {', '.join(present)}")
        if project != STAGING_PROJECT:
            reasons.append(f"staging mode targets exactly {STAGING_PROJECT}")
        if database != STAGING_DATABASE:
            reasons.append(f"staging mode targets exactly the {STAGING_DATABASE} database")
        if not credentials:
            reasons.append("staging mode needs --credentials (an explicit credential file)")
        else:
            path = Path(credentials)
            if not path.is_absolute() or not path.is_file():
                reasons.append("--credentials must be an absolute path to an existing file")
            elif not _outside_repository(path):
                reasons.append("--credentials must be outside the repository")
    if reasons:
        raise Refused(REFUSED, reasons)
    return Target(mode, project, database, firestore_host, auth_host, credentials)


def load_credentials(target: Target, allowed: Sequence[str], loader: Optional[Callable] = None):
    """Explicit staging credentials (key or impersonated service account) of EXACTLY one allowed identity."""
    if target.mode == MODE_EMULATOR:
        from google.auth.credentials import AnonymousCredentials
        return AnonymousCredentials()
    if loader is None:
        import google.auth
        loader = google.auth.load_credentials_from_file
    try:
        credentials, _ = loader(target.credentials_path, scopes=list(SCOPES))
    except Exception as exc:
        raise Refused(REFUSED, [f"the credential file could not be loaded ({type(exc).__name__})"]) from None
    email = getattr(credentials, "service_account_email", None)
    if email not in allowed:
        raise Refused(REFUSED, ["the credentials are not an identity allowed for this action "
                                f"(allowed: {', '.join(allowed)})"])
    if getattr(credentials, "quota_project_id", None) not in (None, target.project):
        raise Refused(REFUSED, ["the credentials name another quota project"])
    return credentials


class AuthAdapter:
    """The few Firebase Authentication operations the seeder uses, on a NAMED app it owns (never the default app)."""

    def __init__(self, app):
        from firebase_admin import auth as firebase_auth
        self._auth, self._app = firebase_auth, app

    def list_all(self) -> List[Any]:
        users, page = [], self._auth.list_users(app=self._app)
        while page is not None:
            users.extend(page.users)
            page = page.get_next_page()
        return users

    def create(self, account: FixtureAccount, password: str) -> None:
        self._auth.create_user(uid=account.uid, email=account.email, password=password,
                               email_verified=account.email_verified, disabled=False, app=self._app)

    def set_admin(self, uid: str) -> None:
        self._auth.set_custom_user_claims(uid, {"admin": True}, app=self._app)


class Clients(NamedTuple):
    db: Any
    auth: Any
    identity: Optional[str]
    close: Callable[[], None]


def connect(target: Target, allowed: Sequence[str], loader: Optional[Callable] = None) -> Clients:
    import firebase_admin
    from firebase_admin import credentials as fb_credentials
    from google.cloud import firestore
    credentials = load_credentials(target, allowed, loader)

    class _Explicit(fb_credentials.Base):
        def get_credential(self):
            return credentials

    app = firebase_admin.initialize_app(_Explicit(), {"projectId": target.project},
                                        name=f"r2u-staging-seed-{secrets.token_hex(4)}")
    try:
        db = firestore.Client(project=target.project, credentials=credentials, database=target.database)
        release.verify_client(db, release.Target(target.mode, target.project, target.database,
                                                 target.firestore_host, target.credentials_path))
        if app.project_id != target.project:
            raise Refused(REFUSED, ["the Firebase app targets another project"])
    except Exception:
        firebase_admin.delete_app(app)
        raise
    identity = getattr(credentials, "service_account_email", None) if target.mode == MODE_STAGING else None
    return Clients(db, AuthAdapter(app), identity, lambda: firebase_admin.delete_app(app))


# ================================================================================================ inventory
@dataclass
class Inventory:
    accounts: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    collections: List[str] = field(default_factory=list)
    documents: Dict[str, Dict[str, Dict[str, Any]]] = field(default_factory=dict)
    subcollections: Dict[str, List[str]] = field(default_factory=dict)


def read_inventory(clients: Clients) -> Inventory:
    inventory = Inventory()
    for user in clients.auth.list_all():
        inventory.accounts[user.uid] = {"email": user.email, "disabled": bool(user.disabled),
                                        "email_verified": bool(user.email_verified),
                                        "claims": dict(user.custom_claims or {})}
    for collection in clients.db.collections():
        inventory.collections.append(collection.id)
        documents = {}
        for snapshot in collection.stream():
            documents[snapshot.id] = snapshot.to_dict()
            children = [child.id for child in snapshot.reference.collections()]
            if children:
                inventory.subcollections[f"{collection.id}/{reference(snapshot.id)}"] = sorted(children)
        inventory.documents[collection.id] = documents
    inventory.collections.sort()
    return inventory


@dataclass
class Classification:
    state: str
    reasons: List[str]
    missing_accounts: List[FixtureAccount]
    missing_claims: List[FixtureAccount]
    missing_documents: Dict[str, List[str]]
    existing_planned_accounts: int
    existing_planned_documents: int


def classify(inventory: Inventory, fixtures: Fixtures) -> Classification:
    reasons: List[str] = []
    planned_accounts = {a.uid: a for a in fixtures.accounts}
    missing_accounts, missing_claims, existing_accounts = [], [], 0
    for uid, state in sorted(inventory.accounts.items()):
        account = planned_accounts.get(uid)
        if account is None:
            reasons.append(f"unexpected Authentication account {reference(uid)}")
            continue
        existing_accounts += 1
        if (state["email"], state["disabled"], state["email_verified"]) != (account.email, False,
                                                                             account.email_verified):
            reasons.append(f"Authentication account {account.label} differs from its fixture")
        if account.admin:
            if state["claims"] == {}:
                missing_claims.append(account)
            elif state["claims"] != {"admin": True}:
                reasons.append(f"Authentication account {account.label} has unexpected custom claims")
        elif state["claims"]:
            reasons.append(f"Authentication account {account.label} has unexpected custom claims")
    missing_accounts = [a for a in fixtures.accounts if a.uid not in inventory.accounts]

    missing_documents: Dict[str, List[str]] = {}
    existing_documents = 0
    for name in inventory.collections:
        if name not in SEED_COLLECTIONS:
            reasons.append(f"unexpected collection {name}")
    for name in SEED_COLLECTIONS:
        planned, present = fixtures.documents[name], inventory.documents.get(name, {})
        for doc_id, data in sorted(present.items()):
            if doc_id not in planned:
                reasons.append(f"unexpected document in {name}: {reference(doc_id)}")
            elif data != planned[doc_id]:
                reasons.append(f"document in {name} differs from its fixture: {reference(doc_id)}")
            else:
                existing_documents += 1
        missing = sorted(set(planned) - set(present))
        if missing:
            missing_documents[name] = missing
    for path, children in sorted(inventory.subcollections.items()):
        reasons.append(f"unexpected subcollection(s) under {path}: {', '.join(children)}")

    if reasons:
        state = STATE_CONFLICT
    elif not inventory.accounts and not existing_documents:
        state = STATE_EMPTY
    elif not missing_accounts and not missing_claims and not missing_documents:
        state = STATE_COMPLETE
    else:
        state = STATE_PARTIAL
    return Classification(state, reasons, missing_accounts, missing_claims, missing_documents, existing_accounts,
                          existing_documents)


def verify_seed(inventory: Inventory, fixtures: Fixtures) -> List[str]:
    """Independent checks of a COMPLETE seed: counts, relationships and the original catalogue fingerprint."""
    problems: List[str] = []
    counts = {name: len(inventory.documents.get(name, {})) for name in TARGET_COUNTS}
    if counts != TARGET_COUNTS:
        problems.append(f"collection counts {counts} differ from {TARGET_COUNTS}")
    accounts = inventory.accounts
    admins = [uid for uid, s in accounts.items() if s["claims"].get("admin") is True]
    profiles = set(inventory.documents.get("users", {}))
    summary = {"total": len(accounts), "administrators": len(admins),
               "students_with_profile": len([u for u in accounts if u in profiles and u not in admins]),
               "students_without_profile": len([u for u in accounts if u not in profiles and u not in admins])}
    if summary != TARGET_ACCOUNTS:
        problems.append(f"account summary {summary} differs from {TARGET_ACCOUNTS}")
    if any(s["disabled"] for s in accounts.values()):
        problems.append("a seeded account is disabled")
    if set(admins) & profiles:
        problems.append("the administrator has a student profile")
    orphans = [uid for uid in inventory.documents.get("ai_assessments", {}) if uid not in accounts]
    if sorted(orphans) != sorted(fixtures.orphan_uids):
        problems.append(f"{len(orphans)} orphaned ai_assessments (expected {len(fixtures.orphan_uids)})")
    for name in ("users", "results", "spm_results"):
        if not set(inventory.documents.get(name, {})) <= set(accounts):
            problems.append(f"{name} documents without an account")
    owners = {d.get("uid") for d in inventory.documents.get("assessment_sessions", {}).values()}
    if len(owners) != 1 or not owners <= set(accounts) or set(inventory.documents.get("assessment_sessions", {})) & owners:
        problems.append("legacy sessions must have one owner with an account and auto-style IDs")
    programs = inventory.documents.get("programs", {})
    if catalogue_fingerprint(programs) != release.LEGACY_SOURCE_CONTENT_FINGERPRINT:
        problems.append("the programme catalogue is not the original pre-2027 catalogue")
    if any("status" in p for p in programs.values()):
        problems.append("a programme carries a status (the migrated catalogue must not be seeded)")
    return problems


# ================================================================================================ passwords
def _require_outside(path: Path, label: str) -> None:
    if not path.is_absolute():
        raise Refused(REFUSED, [f"{label} must be an absolute path"])
    if not _outside_repository(path):
        raise Refused(REFUSED, [f"{label} must be outside the repository"])
    if not path.parent.is_dir():
        raise Refused(REFUSED, [f"{label}: its folder does not exist"])


def _write_new(path: Path, text: str) -> None:
    descriptor = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)


def generate_password() -> str:
    return "Stg-" + secrets.token_urlsafe(18)


def prepare_passwords(path_text: Optional[str], target: Target, fixtures: Fixtures, accounts_exist: bool,
                      generator: Callable[[], str] = generate_password) -> Dict[str, str]:
    """The fictional accounts' passwords: generated and written ONCE before any account exists, or read back to
    resume. Never printed or reported. Raises Refused on any mismatch."""
    if not path_text:
        raise Refused(REFUSED, ["apply needs --passwords-file (a file outside the repository)"])
    path = Path(path_text)
    _require_outside(path, "--passwords-file")
    expected = {a.label: (a.uid, a.email) for a in fixtures.accounts}
    if not path.exists():
        if accounts_exist:
            raise Refused(REFUSED, ["planned accounts already exist: resume with the passwords file of the run that "
                                    "created them (a new file would not match their passwords)"])
        passwords = {a.label: generator() for a in fixtures.accounts}
        document = {"purpose": "FICTIONAL Route2UniKL staging test accounts. Keep outside Git; never share.",
                    "seed_version": SEED_VERSION, "project": target.project,
                    "accounts": [{"label": a.label, "uid": a.uid, "email": a.email, "administrator": a.admin,
                                  "password": passwords[a.label]} for a in fixtures.accounts]}
        _write_new(path, json.dumps(document, indent=2))
        return passwords
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
        accounts = {item["label"]: (item["uid"], item["email"], item["password"]) for item in document["accounts"]}
    except Exception:
        raise Refused(REFUSED, ["--passwords-file cannot be read as a seeder passwords file"]) from None
    if document.get("seed_version") != SEED_VERSION or document.get("project") != target.project:
        raise Refused(REFUSED, ["--passwords-file belongs to another seed version or project"])
    if {label: value[:2] for label, value in accounts.items()} != expected or \
            not all(isinstance(value[2], str) and len(value[2]) >= 12 for value in accounts.values()):
        raise Refused(REFUSED, ["--passwords-file does not match the planned accounts"])
    return {label: value[2] for label, value in accounts.items()}


# ================================================================================================ actions
def _summary(target: Target, fixtures: Fixtures, classification: Classification) -> Dict[str, Any]:
    return {
        "seed_version": SEED_VERSION, "mode": target.mode, "project": target.project, "database": target.database,
        "plan_fingerprint": plan_fingerprint(target.mode, target.project, target.database, fixtures),
        "fixture_fingerprint": fixture_fingerprint(fixtures),
        "catalogue_source_fingerprint": catalogue_fingerprint(fixtures.documents["programs"]),
        "target_counts": TARGET_COUNTS, "target_accounts": TARGET_ACCOUNTS,
        "state": classification.state, "reasons": classification.reasons,
        "to_create": {"accounts": [{"label": a.label, "uid_ref": reference(a.uid), "administrator": a.admin}
                                   for a in classification.missing_accounts],
                      "administrator_claims": [a.label for a in classification.missing_claims],
                      "documents": {k: len(v) for k, v in classification.missing_documents.items()}},
        "existing_planned": {"accounts": classification.existing_planned_accounts,
                             "documents": classification.existing_planned_documents},
    }


def run_plan(target: Target, clients: Clients, fixtures: Fixtures) -> Tuple[int, Dict[str, Any]]:
    classification = classify(read_inventory(clients), fixtures)
    report = {"action": "plan", "identity": clients.identity, **_summary(target, fixtures, classification)}
    if classification.state == STATE_CONFLICT:
        return EXIT_CONFLICT, {**report, "outcome": CONFLICT}
    return EXIT_OK, {**report, "outcome": ALREADY_SEEDED if classification.state == STATE_COMPLETE else PLANNED}


def run_verify(target: Target, clients: Clients, fixtures: Fixtures) -> Tuple[int, Dict[str, Any]]:
    inventory = read_inventory(clients)
    classification = classify(inventory, fixtures)
    problems = verify_seed(inventory, fixtures) if classification.state == STATE_COMPLETE else []
    report = {"action": "verify", "identity": clients.identity, **_summary(target, fixtures, classification),
              "verification_problems": problems,
              "counts": {name: len(inventory.documents.get(name, {})) for name in TARGET_COUNTS},
              "auth_accounts": len(inventory.accounts)}
    ok = classification.state == STATE_COMPLETE and not problems
    return (EXIT_OK if ok else EXIT_PARTIAL if classification.state != STATE_CONFLICT else EXIT_CONFLICT,
            {**report, "outcome": VERIFIED if ok else classification.state})


def run_apply(target: Target, clients: Clients, fixtures: Fixtures, approve: Optional[str],
              confirm_project: Optional[str], confirm_database: Optional[str], passwords_file: Optional[str],
              generator: Callable[[], str] = generate_password) -> Tuple[int, Dict[str, Any]]:
    expected_fp = plan_fingerprint(target.mode, target.project, target.database, fixtures)
    if confirm_project != target.project or confirm_database != target.database:
        raise Refused(REFUSED, ["apply needs --confirm-project and --confirm-database equal to the target"])
    if approve != expected_fp:
        raise Refused(REFUSED, ["--approve-plan-fingerprint does not match this plan (run plan and review it)"])
    if target.mode == MODE_STAGING and clients.identity != STAGING_MIGRATOR:
        raise Refused(REFUSED, [f"apply in staging needs exactly {STAGING_MIGRATOR}"])
    before = classify(read_inventory(clients), fixtures)
    report: Dict[str, Any] = {"action": "apply", "identity": clients.identity,
                              "before": _summary(target, fixtures, before)}
    if before.state == STATE_CONFLICT:
        return EXIT_CONFLICT, {**report, "outcome": CONFLICT, "written": False}
    if before.state == STATE_COMPLETE:
        return EXIT_OK, {**report, "outcome": ALREADY_SEEDED, "written": False}

    passwords = prepare_passwords(passwords_file, target, fixtures, before.existing_planned_accounts > 0, generator)
    created_accounts: List[str] = []
    claims_set: List[str] = []
    try:
        for account in before.missing_accounts:
            clients.auth.create(account, passwords[account.label])
            created_accounts.append(account.label)
        for account in [a for a in fixtures.accounts if a.admin and
                        (a in before.missing_accounts or a in before.missing_claims)]:
            clients.auth.set_admin(account.uid)
            claims_set.append(account.label)
    except Exception as exc:
        return EXIT_PARTIAL, {**report, "outcome": STOPPED_AUTH, "error": type(exc).__name__,
                              "created_accounts": created_accounts, "claims_set": claims_set,
                              "recovery": "re-run the same apply command with the same --passwords-file"}

    writes = sum(len(v) for v in before.missing_documents.values())
    committed = 0
    if writes:
        if writes > MAX_BATCH_WRITES:
            raise Refused(REFUSED, [f"{writes} documents exceed one atomic batch ({MAX_BATCH_WRITES})"])
        batch = clients.db.batch()
        for name, doc_ids in before.missing_documents.items():
            for doc_id in doc_ids:
                batch.create(clients.db.collection(name).document(doc_id),
                             copy.deepcopy(fixtures.documents[name][doc_id]))
        try:
            batch.commit()
            committed = writes
        except Exception as exc:
            return EXIT_PARTIAL, {**report, "outcome": STOPPED_FIRESTORE, "error": type(exc).__name__,
                                  "created_accounts": created_accounts, "claims_set": claims_set,
                                  "documents_committed": "none or all (one atomic batch; outcome not confirmed)",
                                  "recovery": "the document batch is atomic; re-run the same apply command with "
                                              "the same --passwords-file (it re-reads the target first)"}
    inventory = read_inventory(clients)
    after = classify(inventory, fixtures)
    problems = verify_seed(inventory, fixtures) if after.state == STATE_COMPLETE else [f"state {after.state}"]
    report.update(created_accounts=created_accounts, claims_set=claims_set, documents_committed=committed,
                  after=_summary(target, fixtures, after), verification_problems=problems,
                  counts={name: len(inventory.documents.get(name, {})) for name in TARGET_COUNTS},
                  auth_accounts=len(inventory.accounts))
    if problems:
        return EXIT_PARTIAL, {**report, "outcome": VERIFICATION_FAILED}
    return EXIT_OK, {**report, "outcome": SEEDED_VERIFIED}


# ================================================================================================ command line
def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Route2UniKL staging seeder (fictional data; dry run by default).")
    parser.add_argument("action", nargs="?", default="plan", choices=("plan", "apply", "verify"))
    parser.add_argument("--mode", required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--database", required=True)
    parser.add_argument("--credentials")
    parser.add_argument("--report")
    parser.add_argument("--approve-plan-fingerprint")
    parser.add_argument("--confirm-project")
    parser.add_argument("--confirm-database")
    parser.add_argument("--passwords-file")
    return parser.parse_args(argv)


def _check_report_path(path_text: Optional[str], required: bool) -> Optional[Path]:
    if not path_text:
        if required:
            raise Refused(REFUSED, ["apply needs --report (a new file outside the repository)"])
        return None
    path = Path(path_text)
    _require_outside(path, "--report")
    if path.exists():
        raise Refused(REFUSED, ["--report must name a new file (an existing report is never overwritten)"])
    return path


def run(argv: Optional[Sequence[str]] = None, loader: Optional[Callable] = None,
        connector: Callable = connect, out=None) -> int:
    out = out or sys.stdout
    try:
        args = parse_args(argv)
    except SystemExit:
        return EXIT_REFUSED
    clients = None
    try:
        target = check_target(args.mode, args.project, args.database, args.credentials)
        report_path = _check_report_path(args.report, required=args.action == "apply")
        if args.action == "apply" and args.passwords_file and \
                report_path is not None and Path(args.passwords_file).resolve() == report_path.resolve():
            raise Refused(REFUSED, ["--report and --passwords-file must be different files"])
        fixtures = build_fixtures()
        allowed = (STAGING_MIGRATOR,) if args.action == "apply" else READERS
        clients = connector(target, allowed, loader)
        if args.action == "apply":
            code, report = run_apply(target, clients, fixtures, args.approve_plan_fingerprint, args.confirm_project,
                                     args.confirm_database, args.passwords_file)
        elif args.action == "verify":
            code, report = run_verify(target, clients, fixtures)
        else:
            code, report = run_plan(target, clients, fixtures)
    except Refused as exc:
        print(json.dumps({"outcome": exc.outcome, "reasons": exc.reasons, "written": False}, indent=1), file=out)
        return EXIT_REFUSED
    finally:
        if clients is not None:
            clients.close()
    report["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    text = json.dumps(report, indent=1, sort_keys=True)
    if report_path is not None:
        _write_new(report_path, text)
    print(text, file=out)
    return code


def main() -> int:
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
