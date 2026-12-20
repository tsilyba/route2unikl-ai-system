# backend/scripts/account_access_backfill.py
"""
Account-access backfill (M5-2; finding F-1 / FL5): create the missing account_access/{uid} records that the hardened
Firestore rules (firestore.rules: isActiveOwner) and the backend's student-data check (core/student_access.py)
require, for EXISTING Firebase Authentication accounts. Procedure, backup and rollback:
docs/RELEASE_READINESS_RUNBOOK.md.

From backend/, with the Firebase environment of the target project (CLAUDE.md "Backend Firebase mode"):

    python -m scripts.account_access_backfill --expect-project <project-id> [--report <file outside the repo>]
        DRY RUN (default): reads Firebase Authentication and Firestore, classifies every account, WRITES NOTHING.
    python -m scripts.account_access_backfill --expect-project <project-id> --apply --confirm-project <project-id>
            [--expect-service-account <email>]   (REQUIRED outside emulator mode, M6-3C)
        APPLY: creates ONLY the missing records, one create-only write each, through
        services/account_access_service.provision_access_record (state taken from Firebase Authentication at that
        moment: 'active' for an enabled account, 'disabled' for a disabled one). Then re-reads and reports again.
    Targeted (M6-3F LC-1): add  --only-uid <uid> --expect-email <email> --expect-create-count <n>  (all three are
        required together with --apply; a dry run needs --only-uid with --expect-email): ONLY that Firebase
        Authentication account is considered for a write. Before any write the account must exist and its e-mail must
        equal --expect-email (case-insensitive), and the number of records the run would create must equal
        --expect-create-count; otherwise the run is refused and writes nothing. Records of every other account are
        never created, even when they are missing. --expect-create-count also guards an untargeted apply.

Guarantees:
  * Explicit project identity: the Firebase configuration is validated by core/firebase.py (mode, project, emulator
    or key checks) and the initialised project must equal --expect-project (and --confirm-project for --apply).
  * Explicit writer identity (M6-3C): outside emulator mode an apply needs --expect-service-account, and the
    initialised credential (a key, or in staging an impersonated service account) must be exactly that account. A dry
    run checks it too when given (e.g. the read-only inspector).
  * Never modifies or deletes an existing record (valid, inconsistent, malformed or a deletion tombstone): those are
    REPORTED for a person to decide. Never upgrades a record, never reactivates a disabled account, never writes a
    privilege (account_access has no privilege field; administrators get an ordinary record so the rules do not
    lock them out of their own documents).
  * Safe to re-run: a second apply creates nothing (create-only; an existing record is left unchanged).
  * Output names no email address, name or token; accounts are referenced by a short SHA-256 digest of the uid.

Readiness: the hardened rules may be deployed only when EVERY Firebase Authentication account has a valid record
consistent with its Auth status ("ready_for_hardened_rules": true). Exit codes: 0 = ready (or applied and ready);
3 = completed but NOT ready (records missing or inconsistencies to resolve); 1 = refused or failed, nothing written by
this run (or the apply stopped: see the report).
"""
import argparse
import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from firebase_admin import auth as firebase_auth  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from services import account_access_service as access  # noqa: E402

REPOSITORY_DIR = BACKEND_DIR.parent
EXIT_READY, EXIT_REFUSED, EXIT_NOT_READY = 0, 1, 3

# Categories (one per Firebase Authentication account) and findings (records without an account)
CREATE = "create_missing_record"            # the only category the apply writes
OK = "consistent"
INCONSISTENT = "inconsistent_record"         # valid record that disagrees with Firebase Authentication
MALFORMED = "malformed_record"
DELETION = "deletion_in_progress"
ORPHANED_RECORD = "record_without_auth_account"
TOMBSTONE = "deleted_tombstone"              # 'deleted' record and no Auth account: expected after a deletion
ORPHANED_PROFILE = "profile_without_auth_account"


class BackfillRefused(RuntimeError):
    """Refused before anything was written (the message names no value or secret)."""


def reference(uid: str) -> str:
    """A short, stable, non-reversible reference for reports (never the uid, email or name)."""
    return hashlib.sha256(uid.encode("utf-8")).hexdigest()[:12]


@dataclass
class Account:
    uid: str
    disabled: bool
    admin: bool


@dataclass
class Plan:
    project_id: str
    mode: str
    accounts: int = 0
    administrators: int = 0
    by_category: Dict[str, List[str]] = field(default_factory=dict)       # category -> references
    issues: Dict[str, List[str]] = field(default_factory=dict)            # issue code -> references
    to_create: List[str] = field(default_factory=list)                    # uids (never printed)
    to_create_states: Dict[str, int] = field(default_factory=lambda: {"active": 0, "disabled": 0})

    def add(self, category: str, uid: str) -> None:
        self.by_category.setdefault(category, []).append(reference(uid))

    @property
    def ready(self) -> bool:
        return self.accounts == len(self.by_category.get(OK, []))

    def summary(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id, "mode": self.mode, "auth_accounts": self.accounts,
            "administrator_accounts": self.administrators,
            "counts": {name: len(refs) for name, refs in sorted(self.by_category.items())},
            "missing_records_by_auth_state": dict(self.to_create_states),
            "issues": {code: len(refs) for code, refs in sorted(self.issues.items())},
            "references": {name: sorted(refs) for name, refs in sorted(self.by_category.items()) if name != OK},
            "ready_for_hardened_rules": self.ready,
        }


# ------------------------------------------------------------------------------------------------ reading
def list_auth_accounts() -> List[Account]:
    accounts = []
    page = firebase_auth.list_users()
    while page is not None:
        for user in page.users:
            claims = user.custom_claims or {}
            accounts.append(Account(user.uid, bool(user.disabled), claims.get("admin") is True))
        page = page.get_next_page()
    return accounts


def read_access_records(db) -> Dict[str, access.RecordLookup]:
    return {snapshot.id: access.validate_access_record(snapshot.to_dict())
            for snapshot in db.collection(access.COLLECTION).stream()}


def read_profile_ids(db) -> List[str]:
    return [snapshot.id for snapshot in db.collection("users").select([]).stream()]


def build_plan(project_id: str, mode: str, accounts: Iterable[Account], records: Dict[str, access.RecordLookup],
               profile_ids: Iterable[str]) -> Plan:
    """Classify every account and record. PURE: no Firebase access (tests pass synthetic data)."""
    plan = Plan(project_id, mode)
    known = set()
    for account in accounts:
        known.add(account.uid)
        plan.accounts += 1
        plan.administrators += account.admin
        auth_status = access.AUTH_DISABLED if account.disabled else access.AUTH_ENABLED
        lookup = records.get(account.uid, access.RecordLookup("missing"))
        issues = access.consistency_issues(auth_status, lookup)
        if lookup.status == "missing":
            plan.add(CREATE, account.uid)
            plan.to_create.append(account.uid)
            plan.to_create_states["disabled" if account.disabled else "active"] += 1
        elif lookup.status != "valid":
            plan.add(MALFORMED, account.uid)
        elif lookup.record.state == "deleting":
            plan.add(DELETION, account.uid)
        elif issues:
            plan.add(INCONSISTENT, account.uid)
        else:
            plan.add(OK, account.uid)
        for code in issues:
            if code != access.RECORD_MISSING:
                plan.issues.setdefault(code, []).append(reference(account.uid))
    for uid, lookup in records.items():
        if uid in known:
            continue
        deleted = lookup.status == "valid" and lookup.record.state == "deleted"
        plan.add(TOMBSTONE if deleted else ORPHANED_RECORD, uid)
    for uid in profile_ids:
        if uid not in known:
            plan.add(ORPHANED_PROFILE, uid)
    return plan


# ------------------------------------------------------------------------------------------------ running
def _connect(expect_project: str, expect_service_account: Optional[str] = None):
    if not isinstance(expect_project, str) or not expect_project:
        raise BackfillRefused("--expect-project is required.")
    try:
        db = core_firebase.initialize_firebase()
    except core_firebase.FirebaseConfigError as exc:
        raise BackfillRefused(f"The Firebase configuration was refused: {exc}") from None
    config = core_firebase.initialized_config()
    if config is None or config.project_id != expect_project or getattr(db, "project", None) != expect_project:
        raise BackfillRefused("The initialised Firebase project is not the --expect-project project.")
    if expect_service_account is not None and             core_firebase.credential_service_account_email() != expect_service_account:
        raise BackfillRefused("The initialised credential is not the --expect-service-account identity.")
    return db, config


def inspect(expect_project: str, expect_service_account: Optional[str] = None) -> Plan:
    db, config = _connect(expect_project, expect_service_account)
    return build_plan(config.project_id, config.mode, list_auth_accounts(), read_access_records(db),
                      read_profile_ids(db))


def _check_target_arguments(only_uid: Optional[str], expect_email: Optional[str],
                            expect_create_count: Optional[int], applying: bool) -> None:
    """Fail closed on an incomplete or malformed targeting request, before Firebase is touched."""
    if only_uid is None:
        if expect_email is not None:
            raise BackfillRefused("--expect-email is only valid together with --only-uid.")
    else:
        if not isinstance(only_uid, str) or not only_uid.strip() or only_uid != only_uid.strip():
            raise BackfillRefused("--only-uid must be a non-empty uid without surrounding spaces.")
        if not isinstance(expect_email, str) or "@" not in expect_email:
            raise BackfillRefused("--only-uid needs --expect-email (the approved e-mail of that account).")
        if applying and expect_create_count is None:
            raise BackfillRefused("A targeted --apply needs --expect-create-count.")
    if expect_create_count is not None and (type(expect_create_count) is not int or expect_create_count < 0):
        raise BackfillRefused("--expect-create-count must be a whole number of 0 or more.")


def _verify_target(only_uid: str, expect_email: str) -> None:
    """Read-only: the target exists in Firebase Authentication and carries the approved e-mail."""
    try:
        user = firebase_auth.get_user(only_uid)
    except firebase_auth.UserNotFoundError:
        raise BackfillRefused("--only-uid names no Firebase Authentication account.") from None
    except Exception as exc:
        raise BackfillRefused(f"The --only-uid account could not be read ({type(exc).__name__}).") from None
    if not isinstance(user.email, str) or user.email.strip().lower() != expect_email.strip().lower():
        raise BackfillRefused("The --only-uid account's e-mail is not the --expect-email address.")


def planned_creates(plan: Plan, only_uid: Optional[str]) -> List[str]:
    """The uids this run may write: every missing record, or only the target's when --only-uid is given."""
    return list(plan.to_create) if only_uid is None else [uid for uid in plan.to_create if uid == only_uid]


def target_summary(plan: Plan, only_uid: str) -> Dict[str, Any]:
    ref = reference(only_uid)
    category = next((name for name, refs in sorted(plan.by_category.items()) if ref in refs), None)
    return {"reference": ref, "category": category, "would_create": only_uid in plan.to_create}


def _guarded_plan(plan: Plan, only_uid: Optional[str], expect_email: Optional[str],
                  expect_create_count: Optional[int]) -> List[str]:
    """Verify the target (if any) and the expected count; return the uids to create. Raises BackfillRefused."""
    if only_uid is not None:
        _verify_target(only_uid, expect_email)
    planned = planned_creates(plan, only_uid)
    if expect_create_count is not None and len(planned) != expect_create_count:
        raise BackfillRefused(f"The run would create {len(planned)} record(s), not --expect-create-count "
                              f"{expect_create_count}.")
    return planned


def apply(expect_project: str, confirm_project: Optional[str],
          expect_service_account: Optional[str] = None, only_uid: Optional[str] = None,
          expect_email: Optional[str] = None, expect_create_count: Optional[int] = None) -> Dict[str, Any]:
    """Create the missing records (create-only). Returns {created, already_present, failed, before, after}.
    With only_uid, only that account's record can be created (see the module docstring)."""
    if confirm_project != expect_project:
        raise BackfillRefused("--apply needs --confirm-project equal to --expect-project.")
    _check_target_arguments(only_uid, expect_email, expect_create_count, applying=True)
    before = inspect(expect_project, expect_service_account)
    config = core_firebase.initialized_config()
    if config is not None and config.mode != core_firebase.EMULATOR_MODE and not expect_service_account:
        raise BackfillRefused("--apply outside emulator mode needs --expect-service-account (the writer identity).")
    planned = _guarded_plan(before, only_uid, expect_email, expect_create_count)
    created, already_present, failed = 0, 0, 0
    for uid in planned:
        try:
            result = access.provision_access_record(uid)
        except access.AccountAccessError as exc:
            failed += 1
            before.issues.setdefault(f"PROVISION_{exc.code}", []).append(reference(uid))
            continue
        if result.created:
            created += 1
        else:
            already_present += 1           # created concurrently by another writer: left unchanged
    after = inspect(expect_project, expect_service_account)
    result = {"created": created, "already_present": already_present, "failed": failed,
              "before": before.summary(), "after": after.summary()}
    if only_uid is not None:
        result["target"] = {"before": target_summary(before, only_uid), "after": target_summary(after, only_uid)}
    return result


def _write_report(path: Optional[str], report: Dict[str, Any]) -> None:
    if not path:
        return
    target = Path(path).resolve()
    if target == REPOSITORY_DIR.resolve() or REPOSITORY_DIR.resolve() in target.parents:
        raise BackfillRefused("--report must be outside the Route2UniKL repository.")
    if target.exists():
        raise BackfillRefused("--report must name a new file (an existing report is never overwritten).")
    target.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Account-access backfill (dry run unless --apply).")
    parser.add_argument("--expect-project", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-project")
    parser.add_argument("--report")
    parser.add_argument("--expect-service-account")
    parser.add_argument("--only-uid")
    parser.add_argument("--expect-email")
    parser.add_argument("--expect-create-count", type=int)
    args = parser.parse_args(argv)
    try:
        if args.report:
            _write_report_check = Path(args.report).resolve()
            if REPOSITORY_DIR.resolve() in _write_report_check.parents or _write_report_check.exists():
                raise BackfillRefused("--report must be a new file outside the Route2UniKL repository.")
        if args.apply:
            result = apply(args.expect_project, args.confirm_project, args.expect_service_account,
                           args.only_uid, args.expect_email, args.expect_create_count)
            report = {"action": "apply", **result}
            ready = result["after"]["ready_for_hardened_rules"] and result["failed"] == 0
        else:
            _check_target_arguments(args.only_uid, args.expect_email, args.expect_create_count, applying=False)
            plan = inspect(args.expect_project, args.expect_service_account)
            planned = _guarded_plan(plan, args.only_uid, args.expect_email, args.expect_create_count)
            report = {"action": "dry_run", **plan.summary(), "planned_creates": len(planned)}
            if args.only_uid is not None:
                report["target"] = target_summary(plan, args.only_uid)
            ready = plan.ready
        _write_report(args.report, report)
    except BackfillRefused as exc:
        print(f"REFUSED: {exc} Nothing was written.", file=sys.stderr)
        return EXIT_REFUSED
    print(json.dumps(report, indent=2, sort_keys=True))
    return EXIT_READY if ready else EXIT_NOT_READY


if __name__ == "__main__":
    sys.exit(main())
