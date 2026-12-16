# backend/integration_tests/test_staging_seed_disposable_emulator.py
"""
M6-3C: the staging seeder (scripts/staging_seed.py) against a DISPOSABLE emulator pair (demo-route2unikl-disposable)
with FICTIONAL data only. Proves, end to end through the real Firebase Admin SDK and Firestore client: unsafe targets
refused; a dry run writes nothing; partial failures in Authentication and in the document batch are recovered by
re-running with the same passwords file; the result has the M6-1 counts and relationships and the ORIGINAL catalogue
fingerprint; a rerun writes nothing; unexpected data stops the tool; the seeded catalogue is a valid source for the
catalogue release tool and the backfill sees 11 accounts to provision; the fictional passwords sign in.

Never run this against the main development emulator: the shared set-up (test_auth_emulator) WIPES both emulators.
Refused unless ROUTE2UNIKL_DISPOSABLE_EMULATOR=1, GCLOUD_PROJECT is demo-route2unikl-disposable and the Firestore
emulator port is not 8080. Run through scripts/run_disposable_integration.py (RELEASE_READINESS_RUNBOOK.md §14).
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from integration_tests.test_admin_student_integration_emulator import (  # noqa: E402
    DISPOSABLE_PROJECT, _refuse_unless_disposable)
from integration_tests.test_auth_emulator import PROJECT_ID, reset_emulators, sign_in  # noqa: E402
from integration_tests.test_auth_emulator import setUpModule as auth_set_up  # noqa: E402
from integration_tests.test_auth_emulator import tearDownModule as auth_tear_down  # noqa: E402

from firebase_admin import auth as firebase_auth  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from scripts import account_access_backfill as backfill  # noqa: E402
from scripts import catalogue_2027_release as release  # noqa: E402
from scripts import staging_seed as seed  # noqa: E402

STATE = {}
BASE = ("--mode", "emulator", "--project", DISPOSABLE_PROJECT, "--database", "(default)")


def setUpModule():
    _refuse_unless_disposable()
    auth_set_up()                        # emulator mode for this process; both disposable emulators wiped
    db = core_firebase.initialize_firebase()
    if db.project != DISPOSABLE_PROJECT:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    STATE.update(db=db, folder=Path(tempfile.mkdtemp(prefix="m63c-seed-")), fixtures=seed.build_fixtures())
    STATE["fp"] = seed.plan_fingerprint("emulator", DISPOSABLE_PROJECT, "(default)", STATE["fixtures"])


def tearDownModule():
    try:
        shutil.rmtree(STATE.get("folder", ""), ignore_errors=True)
    finally:
        auth_tear_down()


def cli(*argv, connector=seed.connect):
    out = io.StringIO()
    code = seed.run(list(argv), connector=connector, out=out)
    return code, json.loads(out.getvalue())


def apply_args(passwords, report):
    return ("apply", *BASE, "--approve-plan-fingerprint", STATE["fp"], "--confirm-project", DISPOSABLE_PROJECT,
            "--confirm-database", "(default)", "--passwords-file", str(passwords), "--report", str(report))


def new_path(name):
    return STATE["folder"] / name


def counts():
    return {name: len(list(STATE["db"].collection(name).stream())) for name in seed.TARGET_COUNTS}


def auth_uids():
    return sorted(user.uid for user in firebase_auth.list_users().iterate_all())


def update_times():
    return {(c.id, s.id): s.update_time for c in STATE["db"].collections() for s in c.stream()}


class FailingAuth:
    """Wraps the real AuthAdapter; the n-th account creation fails (an interrupted run)."""

    def __init__(self, real, fail_on):
        self.real, self.fail_on, self.calls = real, fail_on, 0

    def list_all(self):
        return self.real.list_all()

    def create(self, account, password):
        self.calls += 1
        if self.calls == self.fail_on:
            raise ConnectionError("injected interruption")
        self.real.create(account, password)

    def set_admin(self, uid):
        self.real.set_admin(uid)


class FailingDb:
    """Wraps the real Firestore client; batch commits fail before anything is sent."""

    def __init__(self, real):
        self.real = real

    def __getattr__(self, name):
        return getattr(self.real, name)

    def batch(self):
        batch = self.real.batch()
        batch.commit = mock.Mock(side_effect=ConnectionError("injected interruption"))
        return batch


class StagingSeedDisposableTests(unittest.TestCase):
    """Ordered (alphabetical): each test leaves the state the next expects."""

    def test_01_unsafe_targets_are_refused_before_any_connection(self):
        connector = mock.Mock(side_effect=AssertionError("no connection may be made"))
        disposable = {"FIRESTORE_EMULATOR_HOST": os.environ["FIRESTORE_EMULATOR_HOST"]}
        cases = [
            ("the day-to-day Firestore port", {"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"}, BASE),
            ("the day-to-day Auth port", {"FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"}, BASE),
            ("the day-to-day project", {"GCLOUD_PROJECT": "demo-route2unikl"},
             ("--mode", "emulator", "--project", "demo-route2unikl", "--database", "(default)")),
            ("production", {}, ("--mode", "staging", "--project", "route2unikl", "--database", "(default)",
                                "--credentials", str(new_path("none.json")))),
            ("staging with emulator variables", disposable,
             ("--mode", "staging", "--project", "route2unikl-staging", "--database", "(default)",
              "--credentials", __file__)),
        ]
        for label, env, argv in cases:
            with self.subTest(label), mock.patch.dict(os.environ, env):
                code, report = cli(*argv, connector=connector)
                self.assertEqual((code, report["outcome"], report["written"]), (seed.EXIT_REFUSED, seed.REFUSED,
                                                                                False))
        connector.assert_not_called()
        self.assertEqual(auth_uids(), [])

    def test_02_a_dry_run_on_the_empty_target_writes_nothing(self):
        code, report = cli("plan", *BASE)
        self.assertEqual((code, report["outcome"], report["state"]), (seed.EXIT_OK, seed.PLANNED, seed.STATE_EMPTY))
        self.assertEqual(report["plan_fingerprint"], STATE["fp"])
        self.assertEqual(report["catalogue_source_fingerprint"], release.LEGACY_SOURCE_CONTENT_FINGERPRINT)
        self.assertEqual(len(report["to_create"]["accounts"]), 11)
        self.assertEqual(sum(report["to_create"]["documents"].values()), 66)
        self.assertEqual((auth_uids(), sum(counts().values())), ([], 0))

    def test_03_an_interrupted_authentication_step_is_resumed(self):
        passwords = new_path("passwords-a.json")

        def interrupted(target, allowed, loader):
            clients = seed.connect(target, allowed, loader)
            return clients._replace(auth=FailingAuth(clients.auth, fail_on=6))
        code, report = cli(*apply_args(passwords, new_path("apply-a1.json")), connector=interrupted)
        self.assertEqual((code, report["outcome"]), (seed.EXIT_PARTIAL, seed.STOPPED_AUTH))
        self.assertEqual(len(auth_uids()), 5)
        self.assertEqual(sum(counts().values()), 0, "no document is written before every account exists")
        code, report = cli("plan", *BASE)
        self.assertEqual((code, report["state"]), (seed.EXIT_OK, seed.STATE_PARTIAL))
        code, report = cli(*apply_args(passwords, new_path("apply-a2.json")))
        self.assertEqual((code, report["outcome"]), (seed.EXIT_OK, seed.SEEDED_VERIFIED), report)
        self.assertEqual(len(report["created_accounts"]), 6)
        STATE["passwords"] = passwords

    def test_04_the_seed_has_the_production_structure_and_the_original_catalogue(self):
        code, report = cli("verify", *BASE)
        self.assertEqual((code, report["outcome"], report["verification_problems"]), (seed.EXIT_OK, seed.VERIFIED, []))
        self.assertEqual(counts(), seed.TARGET_COUNTS)
        fixtures = STATE["fixtures"]
        self.assertEqual(auth_uids(), sorted(a.uid for a in fixtures.accounts))
        users = [firebase_auth.get_user(a.uid) for a in fixtures.accounts]
        self.assertTrue(all(not u.disabled for u in users))
        self.assertEqual([u.uid for u in users if (u.custom_claims or {}).get("admin") is True],
                         [fixtures.account("admin").uid])
        db = STATE["db"]
        programs = {s.id: s.to_dict() for s in db.collection("programs").stream()}
        self.assertEqual(release._content(programs), release.LEGACY_SOURCE_CONTENT_FINGERPRINT)
        profiles = {s.id for s in db.collection("users").stream()}
        assessments = {s.id for s in db.collection("ai_assessments").stream()}
        self.assertEqual(len(assessments - set(auth_uids())), 3, "three orphaned ai_assessments")
        self.assertNotIn(fixtures.account("admin").uid, profiles)
        # The fictional passwords (from the passwords file only) sign in.
        stored = json.loads(STATE["passwords"].read_text(encoding="utf-8"))["accounts"]
        for item in (stored[0], stored[1]):
            response = sign_in(SimpleNamespace(email=item["email"], password=item["password"]))
            self.assertEqual(response.status_code, 200, response.text)
        # The evidence report holds no password or email.
        text = new_path("apply-a2.json").read_text(encoding="utf-8")
        self.assertFalse(any(item["password"] in text or item["email"] in text for item in stored))

    def test_05_a_rerun_writes_nothing(self):
        before = update_times()
        code, report = cli(*apply_args(STATE["passwords"], new_path("apply-a3.json")))
        self.assertEqual((code, report["outcome"], report["written"]), (seed.EXIT_OK, seed.ALREADY_SEEDED, False))
        self.assertEqual(update_times(), before)

    def test_06_unexpected_data_stops_the_tool_before_any_write(self):
        db = STATE["db"]
        extra = db.collection("account_access").document(STATE["fixtures"].account("s1").uid)
        extra.create({"status": "active"})
        changed = db.collection("users").document(STATE["fixtures"].account("s2").uid)
        try:
            before = update_times()
            code, report = cli("plan", *BASE)
            self.assertEqual((code, report["outcome"]), (seed.EXIT_CONFLICT, seed.CONFLICT))
            code, report = cli(*apply_args(STATE["passwords"], new_path("apply-a4.json")))
            self.assertEqual((code, report["outcome"], report["written"]), (seed.EXIT_CONFLICT, seed.CONFLICT, False))
            self.assertEqual(update_times(), before)
            extra.delete()
            changed.update({"currentStep": 1})
            code, report = cli("plan", *BASE)
            self.assertEqual((code, report["state"]), (seed.EXIT_CONFLICT, seed.STATE_CONFLICT))
            self.assertTrue(any("differs from its fixture" in r for r in report["reasons"]))
        finally:
            extra.delete()
            changed.update({"currentStep": 3})
        self.assertEqual(cli("verify", *BASE)[0], seed.EXIT_OK)

    def test_07_the_seeded_catalogue_is_a_valid_release_source_and_the_backfill_sees_11_accounts(self):
        target = release.check_target("emulator", PROJECT_ID, "(default)", None)
        client = release.connect(target)
        state, reasons = release.classify(release.read_programs(client), release.build_transformation())
        self.assertEqual((state, reasons), (release.STATE_SOURCE, []))
        plan = backfill.inspect(PROJECT_ID)
        summary = plan.summary()
        self.assertEqual((summary["auth_accounts"], summary["administrator_accounts"]), (11, 1))
        self.assertEqual(summary["counts"], {backfill.CREATE: 11})

    def test_08_an_interrupted_document_batch_writes_nothing_and_is_resumed(self):
        reset_emulators()
        passwords = new_path("passwords-b.json")

        def interrupted(target, allowed, loader):
            clients = seed.connect(target, allowed, loader)
            return clients._replace(db=FailingDb(clients.db))
        code, report = cli(*apply_args(passwords, new_path("apply-b1.json")), connector=interrupted)
        self.assertEqual((code, report["outcome"]), (seed.EXIT_PARTIAL, seed.STOPPED_FIRESTORE))
        self.assertEqual((len(auth_uids()), sum(counts().values())), (11, 0))
        code, report = cli(*apply_args(passwords, new_path("apply-b2.json")))
        self.assertEqual((code, report["outcome"], report["created_accounts"]),
                         (seed.EXIT_OK, seed.SEEDED_VERIFIED, []))
        self.assertEqual(counts(), seed.TARGET_COUNTS)

    def test_09_no_production_identifier_or_email_was_seeded(self):
        emails = {user.email for user in firebase_auth.list_users().iterate_all()}
        self.assertTrue(all(e.startswith("r2u-staging-") and e.endswith("@example.test") for e in emails))
        for name in ("users", "results", "ai_assessments", "assessment_sessions", "spm_results"):
            for snapshot in STATE["db"].collection(name).stream():
                data = snapshot.to_dict()
                owner = data.get("userId") or data.get("uid") or snapshot.id
                self.assertTrue(owner.startswith("r2uStagingFict"), name)
                if "email" in data:
                    self.assertTrue(data["email"].endswith("@example.test"))


if __name__ == "__main__":
    unittest.main()
