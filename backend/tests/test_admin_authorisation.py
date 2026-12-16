# backend/tests/test_admin_authorisation.py
"""
M5-2 (finding F-4, administrators): require_admin checks the CURRENT administrator status on every request
(core/auth.verify_current_admin): the Firebase Authentication account exists, is enabled and still holds
`admin: true`, and its account_access record is active and well-formed. Unreadable status is 503, never allowed.

Run from the backend directory:
    python -m unittest tests.test_admin_authorisation -v

Safety: token verification, the Firebase Authentication lookup and the account-access read are mocked; no Firebase
app, emulator or network. The real-account equivalent is integration_tests/test_admin_authorisation_emulator.py.
"""
import logging
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from firebase_admin import auth as firebase_auth  # noqa: E402
from firebase_admin import exceptions as firebase_exceptions  # noqa: E402

from core import auth as core_auth  # noqa: E402
from core import student_access  # noqa: E402
from routes import admin_programs, admin_system, auth_check  # noqa: E402
from services import account_access_service as access  # noqa: E402
from tests.test_auth import ADMIN_UID, bearer, fake_verify_id_token  # noqa: E402

VERIFY = "/api/admin/verify"
WRITE = "/api/admin/system/announcements"
THRESHOLD = datetime(2026, 12, 1, tzinfo=timezone.utc)
core_student_access_read_record_or_refuse = student_access.read_record_or_refuse   # the real function


def lookup(state=None, *, status="valid", sessions_valid_after=None):
    if status != "valid":
        return access.RecordLookup(status, None, (access.UNKNOWN_FIELD,) if status == "malformed" else ())
    return access.RecordLookup("valid", access.AccessRecord(state, 1, sessions_valid_after))


def account(disabled=False, claims=None):
    return SimpleNamespace(uid=ADMIN_UID, disabled=disabled, custom_claims={"admin": True} if claims is None else claims)


class AdminAuthorisationTests(unittest.TestCase):
    def setUp(self):
        def patch(target, **kwargs):
            patcher = mock.patch(target, **kwargs)
            mocked = patcher.start()
            self.addCleanup(patcher.stop)
            return mocked
        patch("core.auth.firebase_auth.verify_id_token", side_effect=fake_verify_id_token)
        patch("core.auth._ensure_firebase_app")
        self.get_user = patch("core.auth.firebase_auth.get_user", return_value=account())
        self.record = patch("core.student_access.read_record_or_refuse", return_value=lookup("active"))
        patch("routes.admin_programs.programme_writes_enabled", return_value=True)
        patch("routes.admin_programs._emulator_ready", return_value=True)
        self.create = patch("services.system_service.create_announcement",
                            return_value={"operation_id": "op", "announcement_id": "a" * 32})
        app = FastAPI()
        app.include_router(auth_check.router, prefix="/api")
        app.include_router(admin_system.write_router, prefix="/api/admin/system")
        self.client = TestClient(app)
        for name in ("auth", "student_access"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def call(self, path=VERIFY, token="admin-token"):
        if path == WRITE:
            return self.client.post(WRITE, json={"title": "Notice", "body": "Body."}, headers=bearer(token))
        return self.client.get(path, headers=bearer(token))

    def code(self, response):
        detail = response.json().get("detail")
        return response.status_code, detail.get("code") if isinstance(detail, dict) else detail

    def test_a_current_active_administrator_is_allowed_on_reads_and_writes(self):
        self.assertEqual(self.call().status_code, 200)
        self.assertEqual(self.call(WRITE).status_code, 200)
        self.create.assert_called_once()
        self.get_user.assert_called_with(ADMIN_UID)

    def test_a_token_without_the_claim_is_refused_before_any_status_lookup(self):
        for token in ("student-token", "string-admin-token", "false-admin-token"):
            self.assertEqual(self.call(token=token).status_code, 403, token)
        self.get_user.assert_not_called()
        self.record.assert_not_called()

    def test_the_current_auth_account_must_exist_be_enabled_and_still_hold_the_claim(self):
        cases = {
            "deleted account": (dict(side_effect=firebase_auth.UserNotFoundError("gone")), 401),
            "disabled account": (dict(return_value=account(disabled=True)), 403),
            "claim removed (older token still says admin)": (dict(return_value=account(claims={})), 403),
            "claim no longer a strict boolean": (dict(return_value=account(claims={"admin": "true"})), 403),
            "claims missing": (dict(return_value=SimpleNamespace(uid=ADMIN_UID, disabled=False, custom_claims=None)), 403),
        }
        for label, (settings, status_code) in cases.items():
            with self.subTest(label):
                self.get_user.reset_mock(side_effect=True, return_value=True)
                self.get_user.configure_mock(**settings)
                self.assertEqual(self.call().status_code, status_code)
                self.assertEqual(self.call(WRITE).status_code, status_code)
        self.create.assert_not_called()

    def test_the_account_access_record_must_be_active_and_well_formed(self):
        cases = {
            "missing": (lookup(status="missing"), (403, "ACCOUNT_ACCESS_DENIED")),
            "malformed": (lookup(status="malformed"), (403, "ACCOUNT_ACCESS_DENIED")),
            "disabled": (lookup("disabled"), (403, "ACCOUNT_ACCESS_DENIED")),
            "deleting": (lookup("deleting"), (403, "ACCOUNT_DELETED")),
            "deleted": (lookup("deleted"), (403, "ACCOUNT_DELETED")),
            "re-enabled after this session started": (lookup("active", sessions_valid_after=THRESHOLD),
                                                      (401, "SESSION_TOO_OLD")),
        }
        for label, (record, expected) in cases.items():
            with self.subTest(label):
                self.record.return_value = record
                self.assertEqual(self.code(self.call()), expected)
                self.assertEqual(self.code(self.call(WRITE)), expected)
        self.create.assert_not_called()

    def test_unreadable_auth_status_is_503_never_allowed_and_never_a_permission_denial(self):
        for error in (firebase_exceptions.UnavailableError("auth down"), RuntimeError("unexpected")):
            with self.subTest(type(error).__name__):
                self.get_user.side_effect = error
                self.assertEqual(self.code(self.call()), (503, core_auth.AUTH_SERVICE_UNAVAILABLE))
                self.assertEqual(self.code(self.call(WRITE)), (503, core_auth.AUTH_SERVICE_UNAVAILABLE))
        self.record.assert_not_called()
        self.create.assert_not_called()

    def test_an_unreadable_account_access_record_is_503(self):
        patcher = mock.patch("core.student_access.read_record_or_refuse",
                             new=core_student_access_read_record_or_refuse)
        patcher.start()
        self.addCleanup(patcher.stop)
        with mock.patch("services.account_access_service.read_access_record", side_effect=RuntimeError("firestore down")):
            self.assertEqual(self.code(self.call()), (503, "ACCOUNT_STATUS_UNAVAILABLE"))
            self.assertEqual(self.code(self.call(WRITE)), (503, "ACCOUNT_STATUS_UNAVAILABLE"))
        self.create.assert_not_called()

    def test_status_is_read_on_every_request_without_caching(self):
        self.assertEqual(self.call().status_code, 200)
        self.get_user.return_value = account(claims={})          # the claim is removed between two requests
        self.assertEqual(self.call(WRITE).status_code, 403)
        self.assertEqual(self.get_user.call_count, 2)
        self.assertEqual(self.record.call_count, 1, "the record is read only after the Auth checks pass")
        self.create.assert_not_called()

    def test_every_admin_route_uses_the_same_dependency(self):
        self.assertIs(admin_programs.require_admin, core_auth.require_admin)
        source = Path(core_auth.__file__).read_text(encoding="utf-8")
        self.assertIn("verify_current_admin(user)", source.split("def require_admin")[1])


if __name__ == "__main__":
    unittest.main()
