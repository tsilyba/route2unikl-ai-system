# backend/integration_tests/test_account_access_backfill_targeted_emulator.py
"""
M6-3F LC-1 rehearsal of the TARGETED account-access backfill (scripts/account_access_backfill.py: --only-uid,
--expect-email, --expect-create-count) against a DISPOSABLE emulator pair (project demo-route2unikl-disposable), with
the hardened repository rules (firestore.rules) loaded.

Fixtures (Admin SDK, fictional accounts): three enabled students WITHOUT an access record (the target and two others)
and one student WITH a record. Only the target may ever receive a record; every refusal writes nothing; an existing
record is never overwritten; Firebase Authentication accounts are never modified.

Never run this against the main development emulator: the shared set-up (test_auth_emulator) WIPES both emulators.
Refused unless ROUTE2UNIKL_DISPOSABLE_EMULATOR=1, GCLOUD_PROJECT is demo-route2unikl-disposable and the Firestore
emulator port is not 8080. Run like the other disposable modules (firebase emulators:exec from outside the repository).
"""
import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from integration_tests.test_admin_student_integration_emulator import (  # noqa: E402
    DISPOSABLE_PROJECT, _refuse_unless_disposable)
from integration_tests.test_auth_emulator import PROJECT_ID  # noqa: E402
from integration_tests.test_auth_emulator import setUpModule as auth_set_up  # noqa: E402
from integration_tests.test_auth_emulator import tearDownModule as auth_tear_down  # noqa: E402
from integration_tests.test_local_account_flow import PRODUCTION_RULES, load_rules  # noqa: E402

from firebase_admin import auth as firebase_auth  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from scripts import account_access_backfill as backfill  # noqa: E402

STATE = {}


def account(label):
    email = f"targeted-{label}@example.test"
    user = firebase_auth.create_user(email=email, password=f"Pw-{label}-0123456789")
    return SimpleNamespace(uid=user.uid, email=email)


def setUpModule():
    _refuse_unless_disposable()
    auth_set_up()                       # emulator mode for this process; both disposable emulators wiped
    load_rules(PRODUCTION_RULES)
    db = core_firebase.initialize_firebase()
    if db.project != DISPOSABLE_PROJECT:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    people = {label: account(label) for label in ("target", "other-1", "other-2", "existing")}
    db.collection("account_access").document(people["existing"].uid).create({"state": "active", "version": 1})
    STATE.update(db=db, people=people)


def tearDownModule():
    auth_tear_down()


def records():
    return {s.id: (s.to_dict(), s.update_time) for s in STATE["db"].collection("account_access").stream()}


def auth_state():
    return {u.uid: (u.email, bool(u.disabled), u.custom_claims or {}, u.tokens_valid_after_timestamp)
            for u in firebase_auth.list_users().iterate_all()}


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = backfill.main(["--expect-project", PROJECT_ID, *argv])
    return code, (json.loads(out.getvalue()) if out.getvalue() else None), err.getvalue()


def targeted(person, email=None, count="1", apply=True):
    args = (["--apply", "--confirm-project", PROJECT_ID] if apply else []) + [
        "--only-uid", person.uid, "--expect-email", email or person.email]
    return run(*args, *(["--expect-create-count", count] if count is not None else []))


class TargetedBackfillTests(unittest.TestCase):
    """Ordered: each test leaves the state the next expects."""

    def assertNothingWritten(self, before_records, before_auth):
        self.assertEqual(records(), before_records, "no account_access document created or changed")
        self.assertEqual(auth_state(), before_auth, "no Firebase Authentication account changed")

    def test_01_targeted_dry_run_reports_exactly_the_target_and_writes_nothing(self):
        people = STATE["people"]
        before, auth = records(), auth_state()
        code, report, _ = targeted(people["target"], apply=False)
        self.assertEqual(report["action"], "dry_run")
        self.assertEqual(report["planned_creates"], 1)
        self.assertEqual(report["counts"][backfill.CREATE], 3, "three accounts lack a record")
        self.assertEqual(report["target"], {"reference": backfill.reference(people["target"].uid),
                                            "category": backfill.CREATE, "would_create": True})
        self.assertEqual(code, backfill.EXIT_NOT_READY)
        text = json.dumps(report)
        for person in people.values():
            self.assertNotIn(person.uid, text)
            self.assertNotIn(person.email, text)
        self.assertNothingWritten(before, auth)

    def test_02_an_incorrect_email_is_refused_and_writes_nothing(self):
        people = STATE["people"]
        before, auth = records(), auth_state()
        for email in (people["other-1"].email, "r2u-staging-disposable-1@example.test"):
            code, report, err = targeted(people["target"], email=email)
            self.assertEqual((code, report), (backfill.EXIT_REFUSED, None))
            self.assertIn("is not the --expect-email address", err)
        code, _, err = targeted(people["other-1"], email=people["target"].email)    # right e-mail, wrong account
        self.assertEqual(code, backfill.EXIT_REFUSED)
        self.assertNothingWritten(before, auth)

    def test_03_an_unexpected_count_is_refused_and_writes_nothing(self):
        people = STATE["people"]
        before, auth = records(), auth_state()
        for count in ("0", "2", "3"):
            code, report, err = targeted(people["target"], count=count)
            self.assertEqual((code, report), (backfill.EXIT_REFUSED, None))
            self.assertIn(f"not --expect-create-count {count}", err)
        code, _, err = targeted(people["target"], count=None)
        self.assertEqual(code, backfill.EXIT_REFUSED)
        self.assertIn("needs --expect-create-count", err)
        code, _, err = run("--apply", "--confirm-project", PROJECT_ID, "--expect-create-count", "1")
        self.assertEqual(code, backfill.EXIT_REFUSED, "an untargeted apply that would create 3 is refused")
        self.assertNothingWritten(before, auth)

    def test_04_an_unknown_uid_is_refused_and_writes_nothing(self):
        before, auth = records(), auth_state()
        ghost = SimpleNamespace(uid="noSuchUidInTheDisposableEmulator01", email="ghost@example.test")
        code, report, err = targeted(ghost)
        self.assertEqual((code, report), (backfill.EXIT_REFUSED, None))
        self.assertIn("names no Firebase Authentication account", err)
        self.assertNothingWritten(before, auth)

    def test_05_the_targeted_apply_creates_only_the_target_record(self):
        people = STATE["people"]
        before, auth = records(), auth_state()
        code, report, _ = targeted(people["target"])
        self.assertEqual((report["created"], report["already_present"], report["failed"]), (1, 0, 0))
        self.assertEqual(report["target"]["before"]["category"], backfill.CREATE)
        self.assertEqual(report["target"]["after"]["category"], backfill.OK)
        self.assertEqual(code, backfill.EXIT_NOT_READY, "the two other accounts still lack a record")
        after = records()
        self.assertEqual(set(after) - set(before), {people["target"].uid}, "exactly one new record: the target's")
        self.assertEqual(after[people["target"].uid][0], {"state": "active", "version": 1})
        for uid, value in before.items():
            self.assertEqual(after[uid], value, "an existing record is unchanged (content and update time)")
        for label in ("other-1", "other-2"):
            self.assertNotIn(people[label].uid, after, f"{label} was not written")
        self.assertEqual(auth_state(), auth, "Firebase Authentication unchanged")
        STATE["target_record"] = after[people["target"].uid]

    def test_06_a_repeated_apply_with_count_1_is_refused_and_writes_nothing(self):
        people = STATE["people"]
        before, auth = records(), auth_state()
        code, report, err = targeted(people["target"])
        self.assertEqual((code, report), (backfill.EXIT_REFUSED, None))
        self.assertIn("would create 0 record(s), not --expect-create-count 1", err)
        self.assertEqual(records()[people["target"].uid], STATE["target_record"], "the new record is not rewritten")
        self.assertNothingWritten(before, auth)

    def test_07_an_existing_record_is_never_overwritten(self):
        people = STATE["people"]
        before, auth = records(), auth_state()
        code, _, _ = targeted(people["existing"])
        self.assertEqual(code, backfill.EXIT_REFUSED, "it would create 0, not 1")
        code, report, _ = targeted(people["existing"], count="0")
        self.assertEqual((report["created"], report["already_present"], report["failed"]), (0, 0, 0))
        self.assertEqual(report["target"]["before"]["category"], backfill.OK)
        self.assertNothingWritten(before, auth)

    def test_08_the_other_accounts_remain_without_records_and_unchanged(self):
        people = STATE["people"]
        code, report, _ = run()
        self.assertEqual(report["counts"][backfill.CREATE], 2)
        stored = records()
        self.assertNotIn(people["other-1"].uid, stored)
        self.assertNotIn(people["other-2"].uid, stored)
        self.assertEqual(len(stored), 2, "the existing record and the target's only")
        self.assertEqual(PROJECT_ID, DISPOSABLE_PROJECT)


if __name__ == "__main__":
    unittest.main()
