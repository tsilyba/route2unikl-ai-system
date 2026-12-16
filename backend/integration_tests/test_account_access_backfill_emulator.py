# backend/integration_tests/test_account_access_backfill_emulator.py
"""
M5-2 rehearsal of the account-access backfill (scripts/account_access_backfill.py) against a DISPOSABLE emulator pair
(project demo-route2unikl-disposable), with the hardened repository rules (firestore.rules) loaded.

Fixtures (Admin SDK, fictional accounts): an enabled and a disabled student without a record (pre-M3B accounts), an
administrator without a record, a consistent account, an inconsistent one (record 'active', Auth disabled), a record
without an Auth account and a deletion tombstone. Browser access is checked through the Firestore REST API with the
students' real Auth-emulator ID tokens.

Never run this against the main development emulator: the shared set-up (test_auth_emulator) WIPES both emulators.
Refused unless ROUTE2UNIKL_DISPOSABLE_EMULATOR=1, GCLOUD_PROJECT is demo-route2unikl-disposable and the Firestore
emulator port is not 8080. Run like the other disposable modules (firebase emulators:exec from outside the repository).
"""
import io
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from integration_tests.test_admin_student_integration_emulator import (  # noqa: E402
    DISPOSABLE_PROJECT, _refuse_unless_disposable, browser)
from integration_tests.test_auth_emulator import PROJECT_ID, sign_in  # noqa: E402
from integration_tests.test_auth_emulator import setUpModule as auth_set_up  # noqa: E402
from integration_tests.test_auth_emulator import tearDownModule as auth_tear_down  # noqa: E402
from integration_tests.test_local_account_flow import PRODUCTION_RULES, load_rules  # noqa: E402

from firebase_admin import auth as firebase_auth  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from scripts import account_access_backfill as backfill  # noqa: E402
from services import account_access_service as access  # noqa: E402

STATE = {}


def account(label, disabled=False, admin=False):
    email = f"backfill-{label}@example.test"
    password = f"Pw-{label}-0123456789"
    user = firebase_auth.create_user(email=email, password=password, disabled=disabled)
    if admin:
        firebase_auth.set_custom_user_claims(user.uid, {"admin": True})
    return SimpleNamespace(uid=user.uid, email=email, password=password)


def setUpModule():
    _refuse_unless_disposable()
    auth_set_up()                       # emulator mode for this process; both disposable emulators wiped
    load_rules(PRODUCTION_RULES)        # the hardened rules (account-access guard)
    db = core_firebase.initialize_firebase()
    if db.project != DISPOSABLE_PROJECT:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    people = {
        "enabled": account("enabled"), "disabled": account("disabled", disabled=True),
        "admin": account("admin", admin=True), "consistent": account("consistent"),
        "inconsistent": account("inconsistent", disabled=True),
    }
    records = db.collection("account_access")
    records.document(people["consistent"].uid).create({"state": "active", "version": 1})
    records.document(people["inconsistent"].uid).create({"state": "active", "version": 3})
    records.document("orphan-record-uid-0001").create({"state": "active", "version": 1})
    records.document("deleted-tombstone-uid-0001").create({"state": "deleted", "version": 6})
    # Pre-M3B profiles written by the old browser registration (fixtures written with the Admin SDK)
    for key in ("enabled", "disabled", "consistent"):
        db.collection("users").document(people[key].uid).create({"name": "Synthetic", "email": people[key].email,
                                                                 "role": "spm_leaver"})
    STATE.update(db=db, people=people)


def tearDownModule():
    auth_tear_down()


def stored_records():
    return {s.id: (s.to_dict(), s.update_time) for s in STATE["db"].collection("account_access").stream()}


def run(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = backfill.main(["--expect-project", PROJECT_ID, *argv])
    return code, (json.loads(out.getvalue()) if out.getvalue() else None)


def token(person):
    response = sign_in(person)
    assert response.status_code == 200, response.text
    return response.json()["idToken"]


class BackfillRehearsalTests(unittest.TestCase):
    """Ordered: each test leaves the state the next expects."""

    def test_01_dry_run_classifies_and_writes_nothing(self):
        before = stored_records()
        code, report = run()
        self.assertEqual(code, backfill.EXIT_NOT_READY)
        self.assertEqual(report["counts"], {backfill.CREATE: 3, backfill.OK: 1, backfill.INCONSISTENT: 1,
                                            backfill.ORPHANED_RECORD: 1, backfill.TOMBSTONE: 1})
        self.assertEqual((report["auth_accounts"], report["administrator_accounts"]), (5, 1))
        self.assertEqual(report["missing_records_by_auth_state"], {"active": 2, "disabled": 1})
        self.assertEqual(stored_records(), before, "a dry run writes nothing")
        text = json.dumps(report)
        for person in STATE["people"].values():
            self.assertNotIn(person.uid, text)
            self.assertNotIn(person.email, text)

    def test_02_before_the_backfill_the_hardened_rules_lock_out_an_account_without_a_record(self):
        people = STATE["people"]
        self.assertEqual(browser(token(people["enabled"]), "GET", f"users/{people['enabled'].uid}"), 403)
        self.assertEqual(browser(token(people["consistent"]), "GET", f"users/{people['consistent'].uid}"), 200)

    def test_03_apply_needs_confirmation_then_creates_only_the_missing_records(self):
        before = stored_records()
        code, _ = run("--apply")
        self.assertEqual(code, backfill.EXIT_REFUSED)
        code, _ = run("--apply", "--confirm-project", "demo-route2unikl")
        self.assertEqual(code, backfill.EXIT_REFUSED)
        self.assertEqual(stored_records(), before, "nothing written when refused")
        code, report = run("--apply", "--confirm-project", PROJECT_ID)
        self.assertEqual((report["created"], report["already_present"], report["failed"]), (3, 0, 0))
        self.assertEqual(code, backfill.EXIT_NOT_READY, "the inconsistent record still needs a decision")
        after = stored_records()
        people = STATE["people"]
        states = {key: after[people[key].uid][0]["state"] for key in ("enabled", "disabled", "admin")}
        self.assertEqual(states, {"enabled": "active", "disabled": "disabled", "admin": "active"},
                         "state from Firebase Authentication: no reactivation, no privilege field")
        for uid, (data, update_time) in before.items():
            self.assertEqual(after[uid], (data, update_time), f"existing record {backfill.reference(uid)} unchanged")
        self.assertEqual(set(after[people["admin"].uid][0]), {"state", "version"})

    def test_04_a_rerun_creates_nothing(self):
        before = stored_records()
        code, report = run("--apply", "--confirm-project", PROJECT_ID)
        self.assertEqual((report["created"], report["already_present"], report["failed"]), (0, 0, 0))
        self.assertEqual(code, backfill.EXIT_NOT_READY)
        self.assertEqual(stored_records(), before)

    def test_05_after_the_backfill_existing_students_and_administrators_keep_browser_access(self):
        people = STATE["people"]
        self.assertEqual(browser(token(people["enabled"]), "GET", f"users/{people['enabled'].uid}"), 200)
        admin_status = browser(token(people["admin"]), "GET", f"users/{people['admin'].uid}")
        self.assertEqual(admin_status, 404, "allowed by the rules; the administrator simply has no profile")
        self.assertEqual(sign_in(people["disabled"]).status_code, 400, "a disabled account still cannot sign in")

    def test_06_readiness_after_the_inconsistency_is_resolved_by_the_downgrade_only_reconciliation(self):
        inconsistent = STATE["people"]["inconsistent"]
        result = access.reconcile_access_record(inconsistent.uid)
        self.assertTrue(result.downgraded)
        code, report = run()
        self.assertEqual(code, backfill.EXIT_READY)
        self.assertTrue(report["ready_for_hardened_rules"])
        self.assertEqual(report["counts"][backfill.ORPHANED_RECORD], 1, "orphans are reported, never deleted")
        self.assertEqual(PROJECT_ID, DISPOSABLE_PROJECT)
        self.assertNotIn("ROUTE2UNIKL_STAGING_CAPABILITIES", os.environ)


if __name__ == "__main__":
    unittest.main()
