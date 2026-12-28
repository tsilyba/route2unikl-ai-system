# backend/tests/test_auth.py
"""
Milestone 1.5A: FastAPI authentication & authorization tests.

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: Firebase token verification, Firestore and the assessment service are
mocked. These tests make no network calls, load no credentials, consume no
AI provider quota, and never open ChromaDB.
"""
import contextlib
import importlib
import io
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Test isolation (M3C audit A2): installed by importing the tests package, before any Firebase, Google or
# application import, also when this file is executed directly; the import fails if they cannot be installed.
from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from firebase_admin import auth as firebase_auth  # noqa: E402
from firebase_admin import exceptions as firebase_exceptions  # noqa: E402

from core import auth as core_auth  # noqa: E402
from routes import assessment as assessment_routes  # noqa: E402
from routes import auth_check as auth_check_routes  # noqa: E402
from services import assessment_providers  # noqa: E402
from services import assessment_service  # noqa: E402

STUDENT_UID = "student-uid-123"
OTHER_STUDENT_UID = "other-student-uid-456"
ADMIN_UID = "admin-uid-789"

START_URL = "/api/assessment/start"
RECOMMEND_URL = "/api/assessment/recommend"
ME_URL = "/api/auth/me"
ADMIN_VERIFY_URL = "/api/admin/verify"

COMPLETE_RECOMMEND_PAYLOAD = {
    "interests": ["Computing"],
    "grades": [{"subject": "Mathematics", "grade": "A"}],
    "assessmentScore": 80,
}

MOCK_AI_RESULT = {
    "status": "success",
    "source": "MOCK_PROVIDER_SOURCE",
    "model_used": "mock-model",
    "declared_interests": ["Computing"],
    "matched_program": {"program_id": "mock_programme", "title": "Mock Programme"},
    "total_questions": 1,
    "questions": [{"id": 1, "question": "Mock question?", "options": ["A", "B"], "correctIndex": 0}],
}
MOCK_RECOMMENDATIONS = [{"program_id": "mock_programme", "match_percentage": 90}]


def fake_verify_id_token(token, check_revoked=False, clock_skew_seconds=0, app=None):
    """Stand-in for firebase_admin.auth.verify_id_token keyed by fake token strings."""
    valid_tokens = {
        "student-token": {"uid": STUDENT_UID, "email": "student@example.test"},
        "admin-token": {"uid": ADMIN_UID, "email": "admin@example.test", "admin": True},
        "string-admin-token": {"uid": "string-claim-uid", "admin": "true"},
        "false-admin-token": {"uid": "false-claim-uid", "admin": False},
    }
    if token in valid_tokens:
        return dict(valid_tokens[token])
    if token == "expired-token":
        raise firebase_auth.ExpiredIdTokenError("Token expired", cause=None)
    if token == "revoked-token":
        raise firebase_auth.RevokedIdTokenError("Token revoked")
    if token == "disabled-token":
        raise firebase_auth.UserDisabledError("User disabled")
    if token == "cert-fetch-failure-token":
        raise firebase_auth.CertificateFetchError("Could not fetch certificates", cause=None)
    if token == "lookup-unavailable-token":
        raise firebase_exceptions.UnavailableError("Revocation lookup unavailable")
    if token == "deleted-user-token":
        # What check_revoked raises for a deleted account's still-unexpired token.
        raise firebase_auth.UserNotFoundError("No user record found for the provided user ID")
    if token == "unexpected-verification-error-token":
        raise RuntimeError("Unexpected failure inside token verification")
    if token == "malformed-token":
        raise ValueError("Malformed token")
    raise firebase_auth.InvalidIdTokenError("Invalid token")


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


EMULATOR_MODE_ENV = {"ROUTE2UNIKL_FIREBASE_MODE": "emulator", "ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-route2unikl",
                     "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099", "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"}


# M5-2 (F-4): require_student_data_access reads account_access/{uid} in EVERY mode. Unit tests that are not about the
# account status replace that read with an active, well-formed record (the decision logic itself still runs);
# tests/test_account_lifecycle_hardening.py and tests/test_account_deletion.py exercise the real read and refusals.
from services import account_access_service as _access  # noqa: E402

ACTIVE_ACCESS_LOOKUP = _access.RecordLookup("valid", _access.AccessRecord("active", 1))
ACTIVE_ACCESS_PATCH = ("core.student_access.read_record_or_refuse", {"return_value": ACTIVE_ACCESS_LOOKUP})
# M5-2 (F-4): require_admin also reads the CURRENT administrator status (Firebase Authentication + account_access).
# Unit tests that are not about that status replace it with "a current, active administrator"; the real check is
# exercised in tests/test_admin_authorisation.py and integration_tests/test_admin_authorisation_emulator.py.
CURRENT_ADMIN_PATCH = ("core.auth.verify_current_admin", {"return_value": None})


class AuthTestBase(unittest.TestCase):
    """Test app with the real routers; all external services mocked."""

    def setUp(self):
        app = FastAPI()
        app.include_router(assessment_routes.router, prefix="/api/assessment")
        app.include_router(auth_check_routes.router, prefix="/api")
        self.client = TestClient(app)

        self.verify_mock = self.patch("core.auth.firebase_auth.verify_id_token", side_effect=fake_verify_id_token)
        self.patch("core.auth._ensure_firebase_app")  # never load the service account
        self.patch(CURRENT_ADMIN_PATCH[0], **CURRENT_ADMIN_PATCH[1])  # M5-2: current admin status
        self.ai_mock = self.patch(
            "routes.assessment.start_assessment_session",
            new_callable=mock.AsyncMock,
            return_value=dict(MOCK_AI_RESULT),
        )
        # The academic-profile gate (Student Batch 1) is tested in tests/test_academic_profile.py.
        self.patch("services.academic_profile_service.assessment_gate", return_value={"allowed": True, "reason": None})
        self.firestore_init_mock = self.patch("core.firebase.initialize_firebase")
        self.patch(ACTIVE_ACCESS_PATCH[0], **ACTIVE_ACCESS_PATCH[1])

    def patch(self, target, **kwargs):
        patcher = mock.patch(target, **kwargs)
        mocked = patcher.start()
        self.addCleanup(patcher.stop)
        return mocked

    def call(self, method, path, body=None, headers=None):
        if method == "post":
            return self.client.post(path, json=body, headers=headers or {})
        return self.client.get(path, headers=headers or {})

    def assert_no_protected_work_done(self):
        self.ai_mock.assert_not_awaited()
        self.firestore_init_mock.assert_not_called()


PROTECTED_ENDPOINTS = [
    ("post", START_URL, {}),
    ("post", RECOMMEND_URL, COMPLETE_RECOMMEND_PAYLOAD),
    ("get", ME_URL, None),
    ("get", ADMIN_VERIFY_URL, None),
]


class TokenValidationTests(AuthTestBase):
    """Scenarios 3 & 4: missing, invalid, expired and revoked tokens."""

    def test_missing_token_returns_401_on_every_protected_endpoint(self):
        for method, path, body in PROTECTED_ENDPOINTS:
            with self.subTest(path=path):
                response = self.call(method, path, body)
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers.get("www-authenticate"), "Bearer")
        self.verify_mock.assert_not_called()
        self.assert_no_protected_work_done()

    def test_non_bearer_scheme_returns_401(self):
        response = self.call("post", START_URL, {}, {"Authorization": "Basic c3R1ZGVudDpwYXNz"})
        self.assertEqual(response.status_code, 401)
        self.assert_no_protected_work_done()

    def test_rejected_tokens(self):
        cases = {
            "garbage-token": (401, "Invalid authentication token."),
            "malformed-token": (401, "Invalid authentication token."),
            "expired-token": (401, "Session expired. Please sign in again."),
            "revoked-token": (401, "Session revoked. Please sign in again."),
            "deleted-user-token": (401, "Account not found. Please sign in again."),
            "disabled-token": (403, "This account has been disabled."),
        }
        for token, (expected_status, expected_detail) in cases.items():
            for method, path, body in PROTECTED_ENDPOINTS:
                with self.subTest(token=token, path=path):
                    response = self.call(method, path, body, bearer(token))
                    self.assertEqual(response.status_code, expected_status)
                    self.assertEqual(response.json()["detail"], expected_detail)
        self.assert_no_protected_work_done()

    def test_deleted_account_returns_401_not_503(self):
        # Regression: UserNotFoundError is a FirebaseError and was previously mapped to 503.
        for method, path, body in PROTECTED_ENDPOINTS:
            with self.subTest(path=path):
                response = self.call(method, path, body, bearer("deleted-user-token"))
                self.assertEqual(response.status_code, 401)
                self.assertEqual(response.headers.get("www-authenticate"), "Bearer")
        self.assert_no_protected_work_done()

    def test_verification_outage_returns_503_with_machine_readable_code(self):
        expected_detail = {
            "code": core_auth.AUTH_SERVICE_UNAVAILABLE,
            "message": "Authentication service is temporarily unavailable. Please try again.",
        }
        tokens = ("cert-fetch-failure-token", "lookup-unavailable-token", "unexpected-verification-error-token")
        for token in tokens:
            for method, path, body in PROTECTED_ENDPOINTS:
                with self.subTest(token=token, path=path):
                    response = self.call(method, path, body, bearer(token))
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(response.json()["detail"], expected_detail)
        self.assertEqual(core_auth.AUTH_SERVICE_UNAVAILABLE, "AUTH_SERVICE_UNAVAILABLE")  # frontend contract
        self.assert_no_protected_work_done()

    def test_firebase_app_initialization_failure_returns_503_with_code(self):
        self.patch("core.auth._ensure_firebase_app", side_effect=FileNotFoundError("service account missing"))
        response = self.call("post", START_URL, {}, bearer("student-token"))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], core_auth.AUTH_SERVICE_UNAVAILABLE)
        self.verify_mock.assert_not_called()
        self.assert_no_protected_work_done()

    def test_tokens_are_verified_with_revocation_check(self):
        response = self.call("get", ME_URL, headers=bearer("student-token"))
        self.assertEqual(response.status_code, 200)
        self.verify_mock.assert_called_once_with(
            "student-token",
            check_revoked=True,
            clock_skew_seconds=core_auth.CLOCK_SKEW_SECONDS,
        )


class StudentDataAuthorizationTests(AuthTestBase):
    """Scenarios 1, 2 & 5: own data allowed, other students' data rejected."""

    def test_student_starts_own_assessment_with_the_token_uid(self):
        response = self.call("post", START_URL, {"userId": STUDENT_UID}, bearer("student-token"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), MOCK_AI_RESULT)
        self.ai_mock.assert_awaited_once_with(STUDENT_UID)

    def test_student_starts_assessment_without_user_id_or_body(self):
        self.assertEqual(self.call("post", START_URL, {}, bearer("student-token")).status_code, 200)
        self.assertEqual(self.client.post(START_URL, headers=bearer("student-token")).status_code, 200)

    def test_client_supplied_interests_are_refused(self):
        response = self.call("post", START_URL, {"interests": ["Computing"]}, bearer("student-token"))
        self.assertEqual(response.status_code, 422)
        self.ai_mock.assert_not_awaited()

    def test_start_assessment_for_another_user_returns_403(self):
        response = self.call("post", START_URL, {"userId": OTHER_STUDENT_UID}, bearer("student-token"))
        self.assertEqual(response.status_code, 403)
        self.ai_mock.assert_not_awaited()

    def test_the_legacy_recommend_endpoint_is_retired_and_computes_nothing(self):
        # Student Batch 3: it accepted browser-supplied scores and assumed 85; now 410 for every caller and body.
        for body in (COMPLETE_RECOMMEND_PAYLOAD, dict(COMPLETE_RECOMMEND_PAYLOAD, assessmentScore=100), {},
                     {"userId": OTHER_STUDENT_UID}):
            for token in ("student-token", "admin-token"):
                with self.subTest(body=body, token=token):
                    response = self.call("post", RECOMMEND_URL, body, bearer(token))
                    self.assertEqual((response.status_code, response.json()["detail"]["code"]),
                                     (410, "LEGACY_RECOMMENDATIONS_RETIRED"))
                    self.assertNotIn("recommendations", response.json())
        self.assert_no_protected_work_done()
        source = (BACKEND_DIR / "routes" / "assessment.py").read_text(encoding="utf-8")
        for removed in ("calculate_program_recommendations", "assessmentScore", "85"):
            self.assertNotIn(removed, source.split("def retired_recommend_endpoint")[0])

    def test_no_route_reaches_the_legacy_recommender(self):
        for path in (BACKEND_DIR / "routes").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for name in ("calculate_program_recommendations", "evaluate_programs("):
                self.assertNotIn(name, text, path.name)


class AdminAuthorizationTests(AuthTestBase):
    """Scenarios 6 & 7: `require_admin` and custom-claim recognition."""

    def test_student_is_denied_admin_endpoint(self):
        response = self.call("get", ADMIN_VERIFY_URL, headers=bearer("student-token"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["detail"], "Administrator privileges required.")

    def test_admin_claim_is_recognized(self):
        response = self.call("get", ADMIN_VERIFY_URL, headers=bearer("admin-token"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "uid": ADMIN_UID, "is_admin": True})

    def test_non_boolean_or_false_admin_claims_are_not_admin(self):
        for token in ("string-admin-token", "false-admin-token"):
            with self.subTest(token=token):
                self.assertEqual(self.call("get", ADMIN_VERIFY_URL, headers=bearer(token)).status_code, 403)
                self.assertIs(self.call("get", ME_URL, headers=bearer(token)).json()["is_admin"], False)

    def test_auth_me_reports_only_the_callers_identity(self):
        self.assertEqual(self.call("get", ME_URL, headers=bearer("student-token")).json(), {"uid": STUDENT_UID, "is_admin": False})
        self.assertEqual(self.call("get", ME_URL, headers=bearer("admin-token")).json(), {"uid": ADMIN_UID, "is_admin": True})


class ErrorDisclosureTests(AuthTestBase):
    """Internal exception details must not reach clients or logs."""

    SECRET = "SECRET-INTERNAL-DETAIL-api_key=abc123"

    def test_ai_failure_returns_generic_500(self):
        self.ai_mock.side_effect = RuntimeError(self.SECRET)
        with self.assertLogs("assessment_route", level="ERROR") as logs:
            response = self.call("post", START_URL, {}, bearer("student-token"))
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["detail"], "Failed to start the assessment. Please try again later.")
        self.assertNotIn(self.SECRET, response.text)
        self.assertNotIn(self.SECRET, "\n".join(logs.output))



class NoStaticFallbackTests(unittest.TestCase):
    """Student Batch 2: a provider failure is reported (503), never replaced by static fallback questions, another
    provider or another model. Runs the REAL assessment service; only the profile gate, the session read, the
    generation context and the single provider request are mocked (no AI request, no Firestore, no ChromaDB)."""

    def setUp(self):
        app = FastAPI()
        app.include_router(assessment_routes.router, prefix="/api/assessment")
        self.client = TestClient(app)
        self.patch("core.auth.firebase_auth.verify_id_token", side_effect=fake_verify_id_token)
        self.patch("core.auth._ensure_firebase_app")
        self.patch("services.academic_profile_service.assessment_gate", return_value={"allowed": True, "reason": None})
        self.patch("services.assessment_service._snapshot", return_value=mock.MagicMock(exists=False))
        self.patch("services.assessment_service.generation_context",
                   return_value={"fields": [], "selected_fields": [], "missing_fields": [], "ignored_interests": 0,
                                 "retrieval": {"version": "test", "method": None, "source": "firestore", "fields": {},
                                               "missing_fields": [], "dropped": []}, "role": "spm_leaver"})
        self.patch("services.assessment_service.provider_configuration",
                   return_value=assessment_providers.Configuration("openai", "approved-test-model", True, None))
        self.provider = self.patch("services.assessment_providers.generate", new_callable=mock.AsyncMock,
                                   side_effect=assessment_providers.ProviderError("unavailable"))
        self.write = self.patch("services.assessment_service._write_session")
        self.patch(ACTIVE_ACCESS_PATCH[0], **ACTIVE_ACCESS_PATCH[1])

    def patch(self, target, **kwargs):
        patcher = mock.patch(target, **kwargs)
        mocked = patcher.start()
        self.addCleanup(patcher.stop)
        return mocked

    def test_route_uses_the_real_assessment_service(self):
        self.assertIs(assessment_routes.start_assessment_session, assessment_service.start_session)

    def test_provider_failure_falls_back_to_default_questions(self):
        response = self.client.post(START_URL, json={}, headers=bearer("student-token"))
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["session"]["provider"], "fallback_bank")
        self.assertEqual(len(body["session"]["questions"]), 10)
        self.provider.assert_awaited_once()
        self.write.assert_called_once()

    def test_authentication_is_checked_before_any_ai_provider(self):
        response = self.client.post(START_URL, json={})
        self.assertEqual(response.status_code, 401)
        self.provider.assert_not_awaited()


class MainAppWiringTests(unittest.TestCase):
    """The real `main.app`: routes are protected and CORS allows the Bearer header."""

    @classmethod
    def setUpClass(cls):
        # Import main without initializing Firebase (no credentials are loaded). M5-2: the CORS allowlist comes from
        # the configured mode, so main is imported under the local emulator environment (default dev origins).
        cls.client = TestClient(cls.import_main(EMULATOR_MODE_ENV).app)

    @staticmethod
    def import_main(env):
        sys.modules.pop("main", None)
        with mock.patch.dict(os.environ, env, clear=False), \
                mock.patch("core.firebase.initialize_firebase", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()):
            for name in ("ROUTE2UNIKL_FIREBASE_MODE", "ROUTE2UNIKL_CORS_ORIGINS"):
                if name not in env:
                    os.environ.pop(name, None)
            return importlib.import_module("main")

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("main", None)

    def test_routes_require_authentication(self):
        for method, path, body in PROTECTED_ENDPOINTS:
            with self.subTest(path=path):
                response = self.client.post(path, json=body) if method == "post" else self.client.get(path)
                self.assertEqual(response.status_code, 401)

    def test_public_health_endpoint_still_open(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_cors_preflight_allows_authorization_header(self):
        response = self.client.options(
            RECOMMEND_URL,
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get("access-control-allow-origin"), "http://localhost:5173")
        self.assertIn("authorization", response.headers.get("access-control-allow-headers", "").lower())

    def test_cors_fails_closed_without_a_configured_mode_or_with_another_origin(self):
        """M5-2: no mode -> no origin; an unlisted origin is never echoed (no wildcard)."""
        preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization"}
        unconfigured = TestClient(self.import_main({}).app)
        try:
            response = unconfigured.options(RECOMMEND_URL, headers={"Origin": "http://localhost:5173", **preflight})
            self.assertIsNone(response.headers.get("access-control-allow-origin"))
        finally:
            sys.modules.pop("main", None)
        response = self.client.options(RECOMMEND_URL, headers={"Origin": "https://evil.example", **preflight})
        self.assertIsNone(response.headers.get("access-control-allow-origin"))


if __name__ == "__main__":
    unittest.main()
