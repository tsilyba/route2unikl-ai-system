# backend/tests/test_account_access_backfill.py
"""
M5-2: the account-access backfill (scripts/account_access_backfill.py). The classification is pure and tested with
synthetic accounts and records; the apply path and the refusals are tested with the Firebase calls mocked.
The real rehearsal against a disposable emulator is integration_tests/test_account_access_backfill_emulator.py.

Run from the backend directory:
    python -m unittest tests.test_account_access_backfill -v

Safety: no Firebase app, emulator, network or credential.
"""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from scripts import account_access_backfill as backfill  # noqa: E402
from services import account_access_service as access  # noqa: E402

PROJECT = "demo-route2unikl-disposable"
THRESHOLD = datetime(2026, 12, 1, tzinfo=timezone.utc)


def valid(state, version=1, sessions_valid_after=None):
    return access.RecordLookup("valid", access.AccessRecord(state, version, sessions_valid_after))


ACCOUNTS = [
    backfill.Account("student-ok", False, False),
    backfill.Account("student-new", False, False),
    backfill.Account("student-disabled-new", True, False),
    backfill.Account("admin-new", False, True),
    backfill.Account("student-active-but-auth-disabled", True, False),
    backfill.Account("student-disabled-but-auth-enabled", False, False),
    backfill.Account("student-malformed", False, False),
    backfill.Account("student-deleting", True, False),
    backfill.Account("student-reenabled", False, False),
]
RECORDS = {
    "student-ok": valid("active"),
    "student-active-but-auth-disabled": valid("active", 3),
    "student-disabled-but-auth-enabled": valid("disabled", 2),
    "student-malformed": access.RecordLookup("malformed", None, (access.UNKNOWN_FIELD,)),
    "student-deleting": valid("deleting", 5),
    "student-reenabled": valid("active", 4, THRESHOLD),
    "gone-tombstone": valid("deleted", 6),
    "gone-orphan": valid("active", 1),
}
PROFILES = ["student-ok", "student-new", "profile-without-account"]


class PlanTests(unittest.TestCase):
    def plan(self):
        return backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)

    def test_every_account_and_record_is_classified_and_only_missing_records_are_planned(self):
        plan = self.plan()
        counts = plan.summary()["counts"]
        self.assertEqual(counts, {backfill.CREATE: 3, backfill.OK: 2, backfill.INCONSISTENT: 2, backfill.MALFORMED: 1,
                                  backfill.DELETION: 1, backfill.TOMBSTONE: 1, backfill.ORPHANED_RECORD: 1,
                                  backfill.ORPHANED_PROFILE: 1})
        self.assertEqual(sorted(plan.to_create), ["admin-new", "student-disabled-new", "student-new"])
        self.assertEqual(plan.to_create_states, {"active": 2, "disabled": 1}, "a disabled account stays disabled")
        self.assertEqual(plan.administrators, 1)
        self.assertFalse(plan.ready)
        self.assertEqual(plan.summary()["issues"], {access.AUTH_DISABLED_RECORD_ACTIVE: 1,
                                                    access.AUTH_ENABLED_RECORD_DISABLED: 1,
                                                    access.RECORD_MALFORMED: 1, access.DELETION_IN_PROGRESS: 1})

    def test_reports_name_no_uid_email_or_name(self):
        text = json.dumps(self.plan().summary())
        for uid in [a.uid for a in ACCOUNTS] + list(RECORDS) + PROFILES:
            self.assertNotIn(uid, text)
        self.assertIn(backfill.reference("student-new"), text)
        self.assertEqual(len(backfill.reference("x")), 12)

    def test_ready_only_when_every_account_has_a_consistent_record(self):
        accounts = [backfill.Account("a", False, False), backfill.Account("b", True, True)]
        ready = backfill.build_plan(PROJECT, "emulator", accounts, {"a": valid("active"), "b": valid("disabled")}, [])
        self.assertTrue(ready.ready)
        self.assertTrue(ready.summary()["ready_for_hardened_rules"])
        missing = backfill.build_plan(PROJECT, "emulator", accounts, {"a": valid("active")}, [])
        self.assertFalse(missing.ready)


class ApplyTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(backfill, "inspect")
        self.inspect = patcher.start()
        self.addCleanup(patcher.stop)
        self.provision = mock.patch.object(access, "provision_access_record").start()
        self.addCleanup(mock.patch.stopall)
        before = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)
        after = backfill.build_plan(PROJECT, "emulator", ACCOUNTS[:4],
                                    {**RECORDS, "student-new": valid("active"), "student-disabled-new": valid("disabled"),
                                     "admin-new": valid("active")}, PROFILES)
        self.inspect.side_effect = [before, after]

    def test_apply_creates_only_the_missing_records_through_the_create_only_service(self):
        self.provision.side_effect = lambda uid: access.ProvisionResult(uid, True, valid("active"), ())
        result = backfill.apply(PROJECT, PROJECT)
        self.assertEqual(sorted(c.args[0] for c in self.provision.call_args_list),
                         ["admin-new", "student-disabled-new", "student-new"])
        self.assertEqual((result["created"], result["already_present"], result["failed"]), (3, 0, 0))
        self.assertTrue(result["after"]["ready_for_hardened_rules"])

    def test_a_concurrently_created_or_failed_record_is_reported_never_overwritten(self):
        outcomes = {"admin-new": access.ProvisionResult("admin-new", False, valid("active"), ()),
                    "student-new": access.AccountAccessError(access.STORE_UNAVAILABLE)}

        def provision(uid):
            outcome = outcomes.get(uid, access.ProvisionResult(uid, True, valid("disabled"), ()))
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        self.provision.side_effect = provision
        result = backfill.apply(PROJECT, PROJECT)
        self.assertEqual((result["created"], result["already_present"], result["failed"]), (1, 1, 1))

    def test_apply_needs_the_project_confirmed(self):
        for confirm in (None, "", "demo-route2unikl", PROJECT.upper()):
            with self.assertRaises(backfill.BackfillRefused):
                backfill.apply(PROJECT, confirm)
        self.provision.assert_not_called()
        self.inspect.assert_not_called()

    def test_apply_outside_emulator_mode_needs_the_writer_identity(self):
        """M6-3C: staging/production apply refuses without --expect-service-account, before any write."""
        from core import firebase as core_firebase
        with mock.patch.object(core_firebase, "initialized_config",
                               return_value=mock.Mock(project_id=PROJECT, mode="staging")):
            with self.assertRaises(backfill.BackfillRefused) as ctx:
                backfill.apply(PROJECT, PROJECT)
            self.assertIn("--expect-service-account", str(ctx.exception))
            self.provision.assert_not_called()
        writer = "staging-migrator@route2unikl-staging.iam.gserviceaccount.com"
        before = backfill.build_plan(PROJECT, "staging", ACCOUNTS, RECORDS, PROFILES)
        self.inspect.reset_mock()
        self.inspect.side_effect = [before, before]
        self.provision.side_effect = lambda uid: access.ProvisionResult(uid, True, valid("active"), ())
        with mock.patch.object(core_firebase, "initialized_config",
                               return_value=mock.Mock(project_id=PROJECT, mode="staging")):
            backfill.apply(PROJECT, PROJECT, writer)
        self.assertEqual([c.args for c in self.inspect.call_args_list], [(PROJECT, writer), (PROJECT, writer)])
        self.assertEqual(self.provision.call_count, 3)


class TargetedTests(unittest.TestCase):
    """M6-3F LC-1: --only-uid / --expect-email / --expect-create-count. ACCOUNTS has THREE accounts without a record
    (student-new, student-disabled-new, admin-new): a targeted run must never create the other two."""
    EMAIL = "r2u-staging-disposable-1@example.test"

    def setUp(self):
        self.inspect = mock.patch.object(backfill, "inspect").start()
        self.provision = mock.patch.object(access, "provision_access_record").start()
        self.get_user = mock.patch.object(backfill.firebase_auth, "get_user").start()
        self.addCleanup(mock.patch.stopall)
        before = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)
        after = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, {**RECORDS, "student-new": valid("active")}, PROFILES)
        self.inspect.side_effect = [before, after]
        self.get_user.side_effect = lambda uid: mock.Mock(uid=uid, email=self.EMAIL.upper() if uid == "student-new"
                                                          else "someone-else@example.test")
        self.provision.side_effect = lambda uid: access.ProvisionResult(uid, True, valid("active"), ())

    def apply(self, uid="student-new", email=EMAIL, count=1):
        return backfill.apply(PROJECT, PROJECT, None, uid, email, count)

    def test_correct_uid_with_a_missing_record_creates_exactly_that_record_and_no_other(self):
        result = self.apply()
        self.provision.assert_called_once_with("student-new")
        self.assertEqual((result["created"], result["already_present"], result["failed"]), (1, 0, 0))
        self.assertEqual(result["target"]["before"], {"reference": backfill.reference("student-new"),
                                                      "category": backfill.CREATE, "would_create": True})
        self.assertEqual(result["target"]["after"]["category"], backfill.OK)
        self.assertNotIn("student-new", json.dumps(result))
        self.assertNotIn(self.EMAIL, json.dumps(result).lower())

    def test_unrelated_accounts_without_records_are_never_written(self):
        self.apply()
        written = [c.args[0] for c in self.provision.call_args_list]
        self.assertEqual(written, ["student-new"])
        self.assertNotIn("student-disabled-new", written)
        self.assertNotIn("admin-new", written)

    def test_an_unknown_uid_is_refused_before_any_write(self):
        self.get_user.side_effect = backfill.firebase_auth.UserNotFoundError("no user")
        with self.assertRaises(backfill.BackfillRefused) as ctx:
            self.apply(uid="no-such-uid")
        self.assertIn("names no Firebase Authentication account", str(ctx.exception))
        self.provision.assert_not_called()

    def test_an_unreadable_target_is_refused_before_any_write(self):
        self.get_user.side_effect = RuntimeError("network down")
        with self.assertRaises(backfill.BackfillRefused):
            self.apply()
        self.provision.assert_not_called()

    def test_an_email_mismatch_is_refused_before_any_write(self):
        for uid, email in (("student-new", "r2u-staging-disposable-2@example.test"), ("student-disabled-new", self.EMAIL)):
            with self.subTest(uid=uid, email=email):
                self.inspect.side_effect = [backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)]
                with self.assertRaises(backfill.BackfillRefused) as ctx:
                    self.apply(uid=uid, email=email)
                self.assertIn("is not the --expect-email address", str(ctx.exception))
        self.get_user.side_effect = lambda uid: mock.Mock(uid=uid, email=None)
        self.inspect.side_effect = [backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)]
        with self.assertRaises(backfill.BackfillRefused):
            self.apply()
        self.provision.assert_not_called()

    def test_an_incorrect_expected_count_is_refused_before_any_write(self):
        for count in (0, 2, 3):
            with self.subTest(count=count):
                self.inspect.side_effect = [backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)]
                with self.assertRaises(backfill.BackfillRefused) as ctx:
                    self.apply(count=count)
                self.assertIn("not --expect-create-count", str(ctx.exception))
        self.provision.assert_not_called()

    def test_a_target_that_already_has_a_record_is_never_rewritten(self):
        self.get_user.side_effect = lambda uid: mock.Mock(uid=uid, email=self.EMAIL)
        plan = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)
        self.inspect.side_effect = [plan]
        with self.assertRaises(backfill.BackfillRefused):
            self.apply(uid="student-ok", count=1)            # it would create 0, not 1
        self.inspect.side_effect = [plan, plan]
        result = self.apply(uid="student-ok", count=0)       # explicit no-op: nothing is written
        self.assertEqual(result["created"], 0)
        self.assertEqual(result["target"]["before"]["category"], backfill.OK)
        self.provision.assert_not_called()

    def test_incomplete_or_malformed_targeting_is_refused_before_firebase_is_touched(self):
        cases = [("student-new", None, 1), ("student-new", "no-at-sign", 1), ("student-new", self.EMAIL, None),
                 (" student-new", self.EMAIL, 1), ("", self.EMAIL, 1), ("student-new", self.EMAIL, -1),
                 (None, self.EMAIL, None)]
        for uid, email, count in cases:
            with self.subTest(uid=uid, email=email, count=count), self.assertRaises(backfill.BackfillRefused):
                backfill.apply(PROJECT, PROJECT, None, uid, email, count)
        self.inspect.assert_not_called()
        self.get_user.assert_not_called()
        self.provision.assert_not_called()

    def test_expected_count_also_guards_an_untargeted_apply_and_the_general_behaviour_is_unchanged(self):
        self.inspect.side_effect = [backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)]
        with self.assertRaises(backfill.BackfillRefused):
            backfill.apply(PROJECT, PROJECT, None, None, None, 1)
        self.provision.assert_not_called()
        plan = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)
        self.inspect.side_effect = [plan, plan]
        result = backfill.apply(PROJECT, PROJECT)              # no new option: every missing record, as before
        self.assertEqual(result["created"], 3)
        self.assertNotIn("target", result)
        self.get_user.assert_not_called()

    def test_a_targeted_apply_outside_the_emulator_still_needs_the_writer_identity(self):
        from core import firebase as core_firebase
        with mock.patch.object(core_firebase, "initialized_config",
                               return_value=mock.Mock(project_id=PROJECT, mode="staging")):
            with self.assertRaises(backfill.BackfillRefused) as ctx:
                self.apply()
        self.assertIn("--expect-service-account", str(ctx.exception))
        self.provision.assert_not_called()


class CommandLineTests(unittest.TestCase):
    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = backfill.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_dry_run_writes_nothing_and_reports_readiness(self):
        plan = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)
        with mock.patch.object(backfill, "inspect", return_value=plan), \
                mock.patch.object(access, "provision_access_record") as provision:
            code, out, _ = self.run_main("--expect-project", PROJECT)
        provision.assert_not_called()
        self.assertEqual(code, backfill.EXIT_NOT_READY)
        self.assertEqual(json.loads(out)["action"], "dry_run")

    def test_identity_mismatch_and_configuration_errors_are_refused(self):
        from core import firebase as core_firebase
        with mock.patch.object(core_firebase, "initialize_firebase", return_value=mock.Mock(project="other-project")), \
                mock.patch.object(core_firebase, "initialized_config",
                                  return_value=mock.Mock(project_id="other-project", mode="staging")):
            code, out, err = self.run_main("--expect-project", PROJECT)
        self.assertEqual((code, out), (backfill.EXIT_REFUSED, ""))
        self.assertIn("not the --expect-project project", err)
        with mock.patch.object(core_firebase, "initialize_firebase",
                               side_effect=core_firebase.FirebaseConfigError("ROUTE2UNIKL_FIREBASE_MODE must be set")):
            code, _, err = self.run_main("--expect-project", PROJECT)
        self.assertEqual(code, backfill.EXIT_REFUSED)
        self.assertIn("Nothing was written", err)

    def test_a_credential_that_is_not_the_expected_service_account_is_refused(self):
        from core import firebase as core_firebase
        writer = "staging-migrator@route2unikl-staging.iam.gserviceaccount.com"
        for actual in ("staging-inspector@route2unikl-staging.iam.gserviceaccount.com", None):
            with self.subTest(actual),                     mock.patch.object(core_firebase, "initialize_firebase", return_value=mock.Mock(project=PROJECT)),                     mock.patch.object(core_firebase, "initialized_config",
                                      return_value=mock.Mock(project_id=PROJECT, mode="staging")),                     mock.patch.object(core_firebase, "credential_service_account_email", return_value=actual),                     mock.patch.object(access, "provision_access_record") as provision:
                code, out, err = self.run_main("--expect-project", PROJECT, "--apply", "--confirm-project", PROJECT,
                                               "--expect-service-account", writer)
            self.assertEqual((code, out), (backfill.EXIT_REFUSED, ""))
            self.assertIn("not the --expect-service-account identity", err)
            provision.assert_not_called()

    def test_targeted_dry_run_and_apply_from_the_command_line(self):
        email = TargetedTests.EMAIL
        before = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, RECORDS, PROFILES)
        after = backfill.build_plan(PROJECT, "emulator", ACCOUNTS, {**RECORDS, "student-new": valid("active")}, PROFILES)
        get_user = lambda uid: mock.Mock(uid=uid, email=email)
        with mock.patch.object(backfill, "inspect", return_value=before), \
                mock.patch.object(backfill.firebase_auth, "get_user", side_effect=get_user), \
                mock.patch.object(access, "provision_access_record") as provision:
            code, out, _ = self.run_main("--expect-project", PROJECT, "--only-uid", "student-new",
                                         "--expect-email", email, "--expect-create-count", "1")
            provision.assert_not_called()
            report = json.loads(out)
            self.assertEqual((report["action"], report["planned_creates"]), ("dry_run", 1))
            self.assertEqual(report["target"]["would_create"], True)
            self.assertNotIn("student-new", out)
            self.assertNotIn(email, out)
            code, out, err = self.run_main("--expect-project", PROJECT, "--only-uid", "student-new",
                                           "--expect-email", email, "--expect-create-count", "2")
            self.assertEqual((code, out), (backfill.EXIT_REFUSED, ""))
            self.assertIn("not --expect-create-count 2", err)
            code, _, err = self.run_main("--expect-project", PROJECT, "--expect-email", email)
            self.assertEqual(code, backfill.EXIT_REFUSED)
            self.assertIn("only valid together with --only-uid", err)
            provision.assert_not_called()
        with mock.patch.object(backfill, "inspect", side_effect=[before, after]), \
                mock.patch.object(backfill.firebase_auth, "get_user", side_effect=get_user), \
                mock.patch.object(access, "provision_access_record",
                                  side_effect=lambda uid: access.ProvisionResult(uid, True, valid("active"), ())) as provision:
            code, out, _ = self.run_main("--expect-project", PROJECT, "--apply", "--confirm-project", PROJECT,
                                         "--only-uid", "student-new", "--expect-email", email, "--expect-create-count", "1")
        provision.assert_called_once_with("student-new")
        self.assertEqual(json.loads(out)["created"], 1)
        with mock.patch.object(backfill, "inspect") as inspect, \
                mock.patch.object(access, "provision_access_record") as provision:
            code, _, err = self.run_main("--expect-project", PROJECT, "--apply", "--confirm-project", PROJECT,
                                         "--only-uid", "student-new", "--expect-email", email)
        self.assertEqual(code, backfill.EXIT_REFUSED)
        self.assertIn("needs --expect-create-count", err)
        inspect.assert_not_called()
        provision.assert_not_called()

    def test_reports_go_outside_the_repository_and_never_overwrite(self):
        code, _, err = self.run_main("--expect-project", PROJECT, "--report", str(BACKEND_DIR / "report.json"))
        self.assertEqual(code, backfill.EXIT_REFUSED)
        self.assertIn("outside the Route2UniKL repository", err)
        with tempfile.TemporaryDirectory() as folder:
            existing = Path(folder) / "existing.json"
            existing.write_text("{}", encoding="utf-8")
            code, _, _ = self.run_main("--expect-project", PROJECT, "--report", str(existing))
            self.assertEqual(code, backfill.EXIT_REFUSED)
            self.assertEqual(existing.read_text(encoding="utf-8"), "{}")


if __name__ == "__main__":
    unittest.main()
