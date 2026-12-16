# backend/integration_tests/test_admin_authorisation_emulator.py
"""
M5-2 (finding F-4, administrators): administrator authorisation with REAL Firebase Authentication emulator tokens
through the real application (main.app, emulator mode), against a DISPOSABLE emulator pair
(demo-route2unikl-disposable). Every administrator is a fictional account created here.

require_admin must refuse, for a PREVIOUSLY ISSUED token that still carries `admin: true`: a disabled or deleted
Firebase Authentication account, a removed admin claim (with or without revocation, including a same-second
revocation), and a missing, malformed, disabled or deleted account-access record; and answer 503 when the status
cannot be read. Refused writes leave no trace. The Firestore rules grant the admin claim nothing, so a stale admin
token has no direct Firestore privilege either.

Refused unless ROUTE2UNIKL_DISPOSABLE_EMULATOR=1, GCLOUD_PROJECT is demo-route2unikl-disposable and Firestore is not on
port 8080 (the shared set-up wipes its emulators). Run like the other disposable modules.
"""
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from integration_tests.test_admin_student_integration_emulator import (  # noqa: E402
    DISPOSABLE_PROJECT, PROFILE, _refuse_unless_disposable, browser)
from integration_tests.test_auth_emulator import bearer, new_student, sign_in  # noqa: E402
from integration_tests.test_auth_emulator import setUpModule as auth_set_up  # noqa: E402
from integration_tests.test_auth_emulator import tearDownModule as auth_tear_down  # noqa: E402
from integration_tests.test_local_account_flow import (  # noqa: E402
    PRODUCTION_RULES, REGISTER_URL, import_main, load_rules, registration_body)

from fastapi.testclient import TestClient  # noqa: E402
from firebase_admin import auth as firebase_auth  # noqa: E402
from firebase_admin import exceptions as firebase_exceptions  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from services import account_access_service as access  # noqa: E402

STATE = {}
ANNOUNCEMENTS = "/api/admin/system/announcements"


def setUpModule():
    _refuse_unless_disposable()
    auth_set_up()
    load_rules(PRODUCTION_RULES)
    db = core_firebase.initialize_firebase()
    if db.project != DISPOSABLE_PROJECT:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    db.collection("programs").document("unikl_miit_diploma_authz").create(
        {"program_id": "unikl_miit_diploma_authz", "title": "Synthetic", "status": "active"})   # rules fixture only
    STATE["db"] = db


def tearDownModule():
    auth_tear_down()


def token_of(account):
    response = sign_in(account)
    assert response.status_code == 200, response.text
    return response.json()["idToken"]


class AdminAuthorisationEmulatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(import_main().app)
        body = registration_body(name="Synthetic Student")
        assert cls.client.post(REGISTER_URL, json=body).status_code == 201
        student = type("S", (), {"email": body["email"], "password": body["password"],
                                 "uid": firebase_auth.get_user_by_email(body["email"]).uid})()
        cls.student, cls.student_token = student, token_of(student)
        saved = cls.client.put("/api/me/academic-profile", json=dict(PROFILE), headers=bearer(cls.student_token))
        assert saved.status_code == 200, saved.text

    # ------------------------------------------------------------------ helpers
    def admin(self, record=True):
        """A fictional administrator with a token that carries admin: true (and an active access record)."""
        account = new_student()
        firebase_auth.set_custom_user_claims(account.uid, {"admin": True})
        if record:
            access.provision_access_record(account.uid)
        return account, token_of(account)

    def announcements(self):
        return sorted(s.id for s in STATE["db"].collection("announcements").stream())

    def admin_results(self, token):
        before = self.announcements()
        results = {
            "programs": self.client.get("/api/admin/programs", headers=bearer(token)).status_code,
            "users": self.client.get("/api/admin/users", headers=bearer(token)).status_code,
            "verify": self.client.get("/api/admin/verify", headers=bearer(token)).status_code,
            "write": self.client.post(ANNOUNCEMENTS, headers=bearer(token),
                                      json={"title": "Authorisation probe", "body": "Probe."}).status_code,
        }
        if results["write"] != 200:
            self.assertEqual(self.announcements(), before, "a refused write leaves no trace")
        return results

    def assert_refused(self, token, status_code):
        self.assertEqual(self.admin_results(token), dict.fromkeys(("programs", "users", "verify", "write"), status_code))

    def set_record(self, uid, data):
        STATE["db"].collection("account_access").document(uid).set(data)

    # ------------------------------------------------------------------ tests
    def test_01_an_active_administrator_with_an_active_record_is_allowed(self):
        _, token = self.admin()
        self.assertEqual(self.admin_results(token), {"programs": 200, "users": 200, "verify": 200, "write": 200})

    def test_02_a_disabled_or_deleted_auth_account_is_refused_with_an_earlier_token(self):
        account, token = self.admin()
        firebase_auth.update_user(account.uid, disabled=True)
        self.assert_refused(token, 403)
        account, token = self.admin()
        firebase_auth.delete_user(account.uid)
        self.assert_refused(token, 401)

    def test_03_removing_the_claim_takes_effect_on_the_next_request_without_revocation(self):
        """Before M5-2: 200 on every admin route until the token expired (up to one hour)."""
        account, token = self.admin()
        self.assertEqual(self.admin_results(token)["verify"], 200)
        firebase_auth.set_custom_user_claims(account.uid, {})
        self.assert_refused(token, 403)
        firebase_auth.set_custom_user_claims(account.uid, {"admin": "true"})        # not a strict boolean
        self.assert_refused(token, 403)

    def test_04_removing_the_claim_with_a_same_second_revocation_is_refused(self):
        """Before M5-2: a token issued in the same second as the revocation kept working."""
        account, token = self.admin()
        firebase_auth.set_custom_user_claims(account.uid, {})
        firebase_auth.revoke_refresh_tokens(account.uid)
        self.assert_refused(token, 403)

    def test_05_the_access_record_must_be_active_and_well_formed(self):
        cases = (("disabled", {"state": "disabled", "version": 2}, 403),
                 ("deleting", {"state": "deleting", "version": 2}, 403),
                 ("deleted", {"state": "deleted", "version": 3}, 403),
                 ("malformed", {"state": "active", "version": 1, "role": "admin"}, 403),
                 ("bad state", {"state": "superuser", "version": 1}, 403))
        for label, data, status_code in cases:
            with self.subTest(label):
                account, token = self.admin()
                self.set_record(account.uid, data)
                self.assert_refused(token, status_code)
        _, token = self.admin(record=False)
        self.assert_refused(token, 403)

    def test_06_a_non_administrator_cannot_perform_administrator_operations(self):
        self.assert_refused(self.student_token, 403)
        other = new_student()
        firebase_auth.set_custom_user_claims(other.uid, {"admin": "true"})
        access.provision_access_record(other.uid)
        self.assert_refused(token_of(other), 403)

    def test_07_status_that_cannot_be_read_is_503_and_changes_nothing(self):
        _, token = self.admin()
        with mock.patch("core.auth.firebase_auth.get_user",
                        side_effect=firebase_exceptions.UnavailableError("auth unavailable")):
            self.assert_refused(token, 503)
        with mock.patch("services.account_access_service.read_access_record", side_effect=RuntimeError("down")):
            self.assert_refused(token, 503)
        self.assertEqual(self.admin_results(token)["verify"], 200, "allowed again once readable")

    def test_08_stale_admin_tokens_have_no_direct_firestore_privilege(self):
        account, token = self.admin()
        STATE["db"].collection("users").document(account.uid).create({"name": "Synthetic Admin", "role": "spm_leaver"})
        for label, current in (("claim still held", token), ("claim removed", None)):
            if current is None:
                firebase_auth.set_custom_user_claims(account.uid, {})
                current = token                              # the earlier token still carries admin: true
            with self.subTest(label):
                self.assertEqual(browser(current, "PATCH", "programs/unikl_miit_diploma_authz",
                                         {"title": {"stringValue": "X"}}), 403)
                self.assertEqual(browser(current, "GET", f"users/{self.student.uid}"), 403)
                self.assertEqual(browser(current, "GET", f"results/{self.student.uid}"), 403)
                self.assertEqual(browser(current, "GET", f"account_access/{account.uid}"), 403)
                for collection in ("programme_drafts", "announcements", "programme_audit", "assessment_sessions"):
                    self.assertEqual(browser(current, "GET", f"{collection}/x"), 403, collection)
                self.assertEqual(browser(current, "GET", f"users/{account.uid}"), 200, "own profile only, as any user")
        self.set_record(account.uid, {"state": "disabled", "version": 2})
        self.assertEqual(browser(token, "GET", f"users/{account.uid}"), 403, "the guard applies to administrators too")
        self.assertEqual(STATE["db"].collection("programs").document("unikl_miit_diploma_authz").get().to_dict()["title"],
                         "Synthetic", "nothing written")

    def test_09_administrators_cannot_disable_or_delete_other_administrators(self):
        _, token = self.admin()
        other, _ = self.admin()
        for action, body in (("disable", None), ("delete", {"confirm_uid": other.uid})):
            response = self.client.post(f"/api/admin/users/{other.uid}/{action}", headers=bearer(token),
                                        **({"json": body} if body else {}))
            self.assertEqual((response.status_code, response.json()["detail"]["code"]), (403, "ADMIN_TARGET_FORBIDDEN"))
        self.assertFalse(firebase_auth.get_user(other.uid).disabled)
        self.assertEqual(access.read_access_record(other.uid).record.state, "active")

    def test_10_student_access_is_unchanged(self):
        self.assertEqual(self.client.get("/api/me/academic-profile", headers=bearer(self.student_token)).status_code, 200)
        self.assertEqual(browser(self.student_token, "GET", f"users/{self.student.uid}"), 200)
        self.assertEqual(self.client.get("/api/admin/verify", headers=bearer(self.student_token)).status_code, 403)


if __name__ == "__main__":
    unittest.main()
