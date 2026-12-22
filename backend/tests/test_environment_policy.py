# backend/tests/test_environment_policy.py
"""
M5-2: environment capability policy, CORS allowlist and startup validation (core/environment_policy.py), and the
gates that use them (admin writes, account actions, registration, self-deletion, structured recommendations, OCR
simulation), including the routes main.py mounts in each mode.

Run from the backend directory:
    python -m unittest tests.test_environment_policy -v

Safety: environment variables are patched; Firebase is never initialised (main.py is imported with
initialize_firebase patched); no network.
"""
import contextlib
import importlib
import io
import os
import sys
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from core import environment_policy as policy  # noqa: E402
from core import firebase as core_firebase  # noqa: E402
from routes import (account_self_service, admin_account_actions, admin_programs, registration,  # noqa: E402
                    student_academic_profile, student_recommendations)
from tests.test_firebase_config import (PRODUCTION_ENV, VALID_EMULATOR_ENV, VALID_STAGING_ENV,  # noqa: E402
                                        firebase_env)

POLICY_ENV_NAMES = (policy.CORS_ORIGINS_ENV, policy.STRUCTURED_FLAG_ENV)
GATES = {
    policy.ADMIN_CATALOGUE_WRITES: admin_programs.programme_writes_enabled,
    policy.ACCOUNT_ACTIONS: admin_account_actions.account_actions_enabled,
    policy.REGISTRATION: registration.registration_enabled,
    policy.SELF_DELETION: account_self_service.self_service_enabled,
    policy.STRUCTURED_RECOMMENDATIONS: student_recommendations.structured_recommendations_enabled,
    policy.OCR_SIMULATION: student_academic_profile.ocr_simulation_enabled,
}


@contextmanager
def environment(base, **extra):
    """The Firebase environment `base` plus policy settings (None removes one); everything restored afterwards."""
    with firebase_env(base), mock.patch.dict(os.environ):
        for name in POLICY_ENV_NAMES:
            os.environ.pop(name, None)
        for name, value in extra.items():
            if value is not None:
                os.environ[name] = value
        yield


def staging(capabilities=None, **extra):
    env = dict(VALID_STAGING_ENV)
    if capabilities is not None:
        env[policy.STAGING_CAPABILITIES_ENV] = capabilities
    return environment(env, **extra)


class CapabilityPolicyTests(unittest.TestCase):
    def enabled(self):
        return {name: gate() for name, gate in GATES.items()}

    def test_emulator_mode_keeps_the_local_workflow(self):
        with environment(VALID_EMULATOR_ENV):
            self.assertEqual(self.enabled(), {**{name: True for name in GATES}, policy.STRUCTURED_RECOMMENDATIONS: False})
        with environment(VALID_EMULATOR_ENV, **{policy.STRUCTURED_FLAG_ENV: "enabled"}):
            self.assertTrue(all(self.enabled().values()))
        for value in ("Enabled", " enabled", "true", "1"):
            with environment(VALID_EMULATOR_ENV, **{policy.STRUCTURED_FLAG_ENV: value}):
                self.assertFalse(student_recommendations.structured_recommendations_enabled(), value)

    def test_staging_enables_nothing_unless_explicitly_listed(self):
        with staging(), mock.patch.dict(os.environ, {policy.STRUCTURED_FLAG_ENV: "enabled"}):
            self.assertFalse(any(self.enabled().values()))
        with staging("admin_catalogue_writes,registration"):
            self.assertEqual({n for n, on in self.enabled().items() if on}, {"admin_catalogue_writes", "registration"})
        listed = ",".join(policy.STAGING_ALLOWED)
        with staging(listed):
            self.assertFalse(student_recommendations.structured_recommendations_enabled(), "the flag is also needed")
        with staging(listed, **{policy.STRUCTURED_FLAG_ENV: "enabled"}):
            self.assertEqual({n for n, on in self.enabled().items() if on}, set(policy.STAGING_ALLOWED))
            self.assertFalse(student_academic_profile.ocr_simulation_enabled(), "development tools never in staging")

    def test_an_invalid_staging_list_enables_nothing(self):
        for value in ("ocr_simulation", "admin_catalogue_writes,ocr_simulation", "everything", "*",
                      "registration,,account_actions", "registration,registration", "Registration", ","):
            with self.subTest(value=value), staging(value, **{policy.STRUCTURED_FLAG_ENV: "enabled"}):
                self.assertFalse(any(self.enabled().values()), value)
                with self.assertRaises(policy.PolicyError) as caught:
                    policy.staging_capabilities()
                self.assertNotIn(value.strip(",") or "x", str(caught.exception).replace(policy.STAGING_CAPABILITIES_ENV, ""))

    def test_production_and_unconfigured_modes_enable_nothing(self):
        for base in (PRODUCTION_ENV, {}, {"ROUTE2UNIKL_FIREBASE_MODE": "Production"}):
            with self.subTest(base=base), environment(base, **{policy.STRUCTURED_FLAG_ENV: "enabled"}):
                self.assertFalse(any(self.enabled().values()))
                self.assertEqual(policy.enabled_capabilities(), ())

    def test_the_staging_list_is_refused_outside_staging_by_the_firebase_configuration(self):
        for base in (VALID_EMULATOR_ENV, PRODUCTION_ENV):
            env = {**base, policy.STAGING_CAPABILITIES_ENV: "registration"}
            with self.subTest(mode=base["ROUTE2UNIKL_FIREBASE_MODE"]), firebase_env(env):
                with self.assertRaises(core_firebase.FirebaseConfigError) as caught:
                    core_firebase._environment_config()
                self.assertIn(policy.STAGING_CAPABILITIES_ENV, str(caught.exception))
                self.assertNotIn("registration", str(caught.exception).replace(policy.STAGING_CAPABILITIES_ENV, ""))
                if base is PRODUCTION_ENV:
                    self.assertFalse(registration.registration_enabled())

    def test_staging_still_refuses_the_production_project_and_emulator_settings(self):
        bad = ({**VALID_STAGING_ENV, "ROUTE2UNIKL_STAGING_PROJECT_ID": "route2unikl"},
               {**VALID_STAGING_ENV, "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"},
               {**VALID_STAGING_ENV, "ROUTE2UNIKL_STAGING_PROJECT_ID": "demo-route2unikl"})
        for env in bad:
            with self.subTest(env=sorted(env)), firebase_env(env):
                with self.assertRaises(core_firebase.FirebaseConfigError):
                    core_firebase._environment_config()

    def test_readiness_requires_firebase_initialised_in_the_same_mode(self):
        with staging("admin_catalogue_writes"), mock.patch("core.firebase.initialize_firebase"), \
                mock.patch("core.firebase.check_runtime_configuration"):
            for recorded, expected in (("staging", True), ("emulator", False), ("production", False)):
                with mock.patch("core.firebase.initialized_config", return_value=mock.Mock(mode=recorded)):
                    self.assertEqual(policy.firebase_ready_for(policy.ADMIN_CATALOGUE_WRITES), expected, recorded)
            with mock.patch("core.firebase.initialized_config", return_value=mock.Mock(mode="staging")):
                self.assertFalse(policy.firebase_ready_for(policy.ACCOUNT_ACTIONS), "not listed")


class CorsTests(unittest.TestCase):
    def test_emulator_defaults_to_the_local_dev_server(self):
        with environment(VALID_EMULATOR_ENV):
            self.assertEqual(policy.cors_configuration(), (policy.DEFAULT_EMULATOR_ORIGINS, []))
        with environment(VALID_EMULATOR_ENV, **{policy.CORS_ORIGINS_ENV: "http://127.0.0.1:5174"}):
            self.assertEqual(policy.cors_origins(), ("http://127.0.0.1:5174",))

    def test_cloud_modes_require_explicit_https_origins(self):
        for make in (lambda **e: staging(**e), lambda **e: environment(PRODUCTION_ENV, **e)):
            with make():
                origins, problems = policy.cors_configuration()
                self.assertEqual(origins, ())
                self.assertIn("is required", problems[0])
            with make(**{policy.CORS_ORIGINS_ENV: "https://app.example.edu.my, https://admin.example.edu.my:8443"}):
                self.assertEqual(policy.cors_origins(), ("https://app.example.edu.my", "https://admin.example.edu.my:8443"))

    def test_unsafe_or_malformed_origins_allow_nothing(self):
        cloud_bad = ("*", "https://*.example.edu.my", "http://app.example.edu.my", "https://localhost:5173",
                     "https://127.0.0.1", "https://app.example.edu.my/", "https://app.example.edu.my/path",
                     "https://user:pw@app.example.edu.my", "https://app.example.edu.my?x=1", "app.example.edu.my",
                     "https://app.example.edu.my,", "ftp://app.example.edu.my", "https://app.example.edu.my:99999",
                     "https://app.example.edu.my, *")
        for value in cloud_bad:
            with self.subTest(value=value), staging(**{policy.CORS_ORIGINS_ENV: value}):
                origins, problems = policy.cors_configuration()
                self.assertEqual(origins, ())
                self.assertTrue(problems)
                self.assertNotIn("example.edu.my", " ".join(problems), "values are never echoed")
        for value in ("https://app.example.edu.my", "http://localhost", "http://192.168.1.5:5173"):
            with self.subTest(value=value), environment(VALID_EMULATOR_ENV, **{policy.CORS_ORIGINS_ENV: value}):
                self.assertEqual(policy.cors_origins(), (), "emulator origins must be loopback with a port")

    def test_startup_report_names_problems_without_values(self):
        with staging("registration,ocr_simulation", **{policy.CORS_ORIGINS_ENV: "https://app.example.edu.my/x"}):
            report = "\n".join(policy.startup_report())
        self.assertIn("mode: staging", report)
        self.assertIn("CONFIGURATION PROBLEM", report)
        self.assertIn("Enabled capabilities: none", report)
        for secret in ("example.edu.my", VALID_STAGING_ENV["ROUTE2UNIKL_STAGING_PROJECT_ID"],
                       VALID_STAGING_ENV["ROUTE2UNIKL_SERVICE_ACCOUNT_PATH"]):
            self.assertNotIn(secret, report)
        with environment({}):
            self.assertIn("NOT CONFIGURED", "\n".join(policy.startup_report()))


class MountedRoutesTests(unittest.TestCase):
    """main.py mounts each gated router only where the policy enables it."""

    GATED = ("/api/admin/programs/{program_id}/details", "/api/admin/programme-drafts/{draft_id}/withdraw",
             "/api/admin/system/announcements/{announcement_id}", "/api/admin/users/{uid}/disable", "/api/account/register",
             "/api/account/delete", "/api/me/academic-profile/ocr-draft/simulate")

    def mounted(self, env_context):
        sys.modules.pop("main", None)
        try:
            with env_context, mock.patch("core.firebase.initialize_firebase", return_value=None), \
                    contextlib.redirect_stdout(io.StringIO()):
                paths = importlib.import_module("main").app.openapi()["paths"]
            return {path for path in self.GATED if path in paths}
        finally:
            sys.modules.pop("main", None)

    def test_mounts_per_mode(self):
        self.assertEqual(self.mounted(environment(VALID_EMULATOR_ENV)), set(self.GATED))
        self.assertEqual(self.mounted(environment(PRODUCTION_ENV)), set())
        self.assertEqual(self.mounted(staging()), set())
        self.assertEqual(self.mounted(staging(",".join(policy.STAGING_ALLOWED))),
                         set(self.GATED) - {"/api/me/academic-profile/ocr-draft/simulate"})
        self.assertEqual(self.mounted(staging("registration")), {"/api/account/register"})



class HostingReadinessTests(unittest.TestCase):
    """M6-3D: health probes and the App Check header in the CORS allowlist (main.py)."""

    def client(self):
        from fastapi.testclient import TestClient
        sys.modules.pop("main", None)
        self.addCleanup(sys.modules.pop, "main", None)
        with environment(VALID_EMULATOR_ENV), mock.patch("core.firebase.initialize_firebase", return_value=None),                 contextlib.redirect_stdout(io.StringIO()):
            return TestClient(importlib.import_module("main").app)

    def test_liveness_and_readiness_reveal_nothing_and_call_no_service(self):
        client = self.client()
        self.assertEqual((client.get("/api/health").status_code, client.get("/api/health").json()), (200, {"status": "ok"}))
        with mock.patch("core.firebase.check_runtime_configuration",
                        side_effect=core_firebase.FirebaseConfigError("ROUTE2UNIKL_FIREBASE_MODE must be set")):
            response = client.get("/api/health/ready")
        self.assertEqual((response.status_code, response.json()), (503, {"status": "not_ready"}))
        with mock.patch("core.firebase.check_runtime_configuration", return_value=None):
            response = client.get("/api/health/ready")
        self.assertEqual((response.status_code, response.json()), (200, {"status": "ready"}))
        paths = client.app.openapi()["paths"]
        self.assertNotIn("/api/health", paths)

    def test_the_app_check_header_passes_the_cors_preflight_and_others_do_not(self):
        client = self.client()
        preflight = {"Origin": "http://localhost:5173", "Access-Control-Request-Method": "POST"}
        ok = client.options("/api/account/register",
                            headers={**preflight, "Access-Control-Request-Headers": "content-type,x-firebase-appcheck"})
        self.assertEqual(ok.status_code, 200)
        self.assertIn("x-firebase-appcheck", ok.headers["access-control-allow-headers"].lower())
        refused = client.options("/api/account/register",
                                 headers={**preflight, "Access-Control-Request-Headers": "x-forwarded-for"})
        self.assertEqual(refused.status_code, 400)
        other_origin = client.options("/api/account/register", headers={
            **preflight, "Origin": "https://evil.example", "Access-Control-Request-Headers": "x-firebase-appcheck"})
        self.assertEqual(other_origin.status_code, 400)



class LocalStagingTests(unittest.TestCase):
    """M6-3F: local servers against the REAL staging project. Only the CORS allowlist changes (loopback origins with a
    port); everything else stays staging. Never with the hosted attached identity, never in emulator or production."""

    LOCAL = {"ROUTE2UNIKL_LOCAL_STAGING": "enabled",
             "ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT":
                 f"staging-runtime@{VALID_STAGING_ENV['ROUTE2UNIKL_STAGING_PROJECT_ID']}.iam.gserviceaccount.com",
             policy.CORS_ORIGINS_ENV: "http://localhost:5174,http://127.0.0.1:5174"}

    def test_local_staging_allows_exact_loopback_origins_only(self):
        with staging(**self.LOCAL):
            self.assertTrue(core_firebase.local_staging_enabled())
            self.assertEqual(policy.cors_configuration(), (("http://localhost:5174", "http://127.0.0.1:5174"), []))
            self.assertIn("LOCAL STAGING", " ".join(policy.startup_report()))
        for origins in ("https://route2unikl-staging.web.app", "http://localhost", "http://localhost:5174/x", "*",
                        "http://localhost:5174,https://route2unikl-staging.web.app"):
            with self.subTest(origins), staging(**{**self.LOCAL, policy.CORS_ORIGINS_ENV: origins}):
                allowed, problems = policy.cors_configuration()
                self.assertEqual(allowed, ())
                self.assertTrue(problems)
        with staging(**{**self.LOCAL, policy.CORS_ORIGINS_ENV: None}):
            self.assertEqual(policy.cors_origins(), (), "still required: no default origin")
        with staging(**{**self.LOCAL, "ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT": None}):
            self.assertFalse(core_firebase.local_staging_enabled(), "local staging needs the pinned runtime identity")
            self.assertEqual(policy.cors_origins(), ())

    def test_hosted_staging_is_unchanged_without_the_flag(self):
        with staging(**{policy.CORS_ORIGINS_ENV: "http://localhost:5174"}):
            self.assertFalse(core_firebase.local_staging_enabled())
            self.assertEqual(policy.cors_origins(), ())
        with staging(**{policy.CORS_ORIGINS_ENV: "https://app.example.edu.my"}):
            self.assertEqual(policy.cors_origins(), ("https://app.example.edu.my",))

    def test_the_flag_is_refused_with_attached_credentials_other_values_and_other_modes(self):
        attached = {"ROUTE2UNIKL_SERVICE_ACCOUNT_PATH": None, "ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE": "attached",
                    "ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT":
                        f"staging-runtime@{VALID_STAGING_ENV['ROUTE2UNIKL_STAGING_PROJECT_ID']}.iam.gserviceaccount.com"}
        for extra in ({**self.LOCAL, **attached}, {**self.LOCAL, "ROUTE2UNIKL_LOCAL_STAGING": "true"}):
            env = {k: v for k, v in {**VALID_STAGING_ENV, **extra}.items() if v is not None}
            with self.subTest(extra), environment(env):
                with self.assertRaises(core_firebase.FirebaseConfigError):
                    core_firebase.staging_project_id()
                self.assertFalse(core_firebase.local_staging_enabled())
                self.assertEqual(policy.cors_origins(), ())
        for base in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
            with self.subTest(mode=base["ROUTE2UNIKL_FIREBASE_MODE"]), environment(base, **self.LOCAL):
                self.assertFalse(core_firebase.local_staging_enabled())
                with self.assertRaises(core_firebase.FirebaseConfigError):
                    core_firebase._environment_config()


class ProductionDemonstrationPolicyTests(unittest.TestCase):
    """M6-4 P0A: production may enable ONLY structured_recommendations, explicitly (allowlist + flag); local production
    allows exact loopback origins only, never on a hosted runtime; emulator and staging refuse both settings."""

    CAPS = core_firebase.PRODUCTION_CAPABILITIES_ENV
    LOCAL = core_firebase.LOCAL_PRODUCTION_ENV
    ON = {core_firebase.PRODUCTION_CAPABILITIES_ENV: "structured_recommendations", policy.STRUCTURED_FLAG_ENV: "enabled"}

    def enabled(self):
        return {name for name, gate in GATES.items() if gate()}

    def test_production_default_enables_nothing(self):
        for extra in ({}, {policy.STRUCTURED_FLAG_ENV: "enabled"}, {self.CAPS: "structured_recommendations"}):
            with self.subTest(extra=sorted(extra)), environment(PRODUCTION_ENV, **extra):
                self.assertEqual(self.enabled(), set(), "both the allowlist and the flag are required")
                self.assertEqual(policy.enabled_capabilities(), ())

    def test_explicit_production_configuration_enables_structured_recommendations_only(self):
        with environment(PRODUCTION_ENV, **self.ON):
            self.assertEqual(self.enabled(), {policy.STRUCTURED_RECOMMENDATIONS})
            self.assertEqual(policy.enabled_capabilities(), (policy.STRUCTURED_RECOMMENDATIONS,))
            for other in (policy.ADMIN_CATALOGUE_WRITES, policy.ACCOUNT_ACTIONS, policy.REGISTRATION,
                          policy.SELF_DELETION, policy.OCR_SIMULATION):
                self.assertFalse(policy.capability_enabled(other), other)

    def test_any_other_or_malformed_production_list_fails_closed(self):
        for value in ("registration", "structured_recommendations,registration", "account_actions",
                      "admin_catalogue_writes", "self_deletion", "ocr_simulation", "*", "everything",
                      "structured_recommendations,structured_recommendations", "Structured_Recommendations",
                      ",", "structured_recommendations,", " "):
            with self.subTest(value=value), environment(PRODUCTION_ENV, **{**self.ON, self.CAPS: value}):
                self.assertEqual(self.enabled(), set(), value)
                if value.strip():
                    with self.assertRaises(policy.PolicyError) as caught:
                        policy.production_capabilities()
                    self.assertNotIn("registration", str(caught.exception).replace("structured_recommendations", "")
                                     .replace(self.CAPS, ""))
        for value in ("Enabled", "true", "1"):
            with self.subTest(flag=value), environment(PRODUCTION_ENV, **{**self.ON, policy.STRUCTURED_FLAG_ENV: value}):
                self.assertEqual(self.enabled(), set())

    def test_production_settings_are_refused_in_emulator_and_staging(self):
        for base in (VALID_EMULATOR_ENV, VALID_STAGING_ENV):
            for extra in ({self.CAPS: "structured_recommendations"}, {self.LOCAL: "enabled"}):
                env = {**base, **extra}
                with self.subTest(mode=base["ROUTE2UNIKL_FIREBASE_MODE"], extra=sorted(extra)), firebase_env(env):
                    with self.assertRaises(core_firebase.FirebaseConfigError):
                        core_firebase._environment_config()
                    self.assertFalse(core_firebase.local_production_enabled())

    def test_local_production_allows_exact_listed_loopback_origins_only(self):
        listed = "http://localhost:5175,http://127.0.0.1:5175"
        with environment(PRODUCTION_ENV, **{self.LOCAL: "enabled", policy.CORS_ORIGINS_ENV: listed}):
            self.assertTrue(core_firebase.local_production_enabled())
            self.assertEqual(policy.cors_configuration(), (("http://localhost:5175", "http://127.0.0.1:5175"), []))
            self.assertIn("LOCAL PRODUCTION", " ".join(policy.startup_report()))
        for origins in ("http://localhost", "http://192.168.1.20:5175", "http://10.0.0.5:5175", "http://0.0.0.0:5175",
                        "http://example.com:5175", "https://route2unikl.web.app", "*", "http://localhost:5175/x",
                        "http://localhost:5175,https://route2unikl.web.app", "http://*.localhost:5175"):
            with self.subTest(origins=origins), environment(PRODUCTION_ENV, **{self.LOCAL: "enabled",
                                                                                policy.CORS_ORIGINS_ENV: origins}):
                allowed, problems = policy.cors_configuration()
                self.assertEqual(allowed, (), origins)
                self.assertTrue(problems)
        with environment(PRODUCTION_ENV, **{self.LOCAL: "enabled"}):
            self.assertEqual(policy.cors_origins(), (), "still required: no default origin")

    def test_unlisted_ports_and_other_origins_are_refused_by_the_running_app(self):
        from fastapi import FastAPI
        from fastapi.middleware.cors import CORSMiddleware
        from fastapi.testclient import TestClient
        with environment(PRODUCTION_ENV, **{self.LOCAL: "enabled", policy.CORS_ORIGINS_ENV: "http://127.0.0.1:5175"}):
            app = FastAPI()
            app.add_middleware(CORSMiddleware, allow_origins=list(policy.cors_origins()), allow_methods=["GET"],
                               allow_headers=["Authorization"])
            app.get("/x")(lambda: {"ok": True})
            client = TestClient(app)
            ok = client.get("/x", headers={"Origin": "http://127.0.0.1:5175"})
            self.assertEqual(ok.headers.get("access-control-allow-origin"), "http://127.0.0.1:5175")
            for origin in ("http://127.0.0.1:5176", "http://localhost:5175", "http://192.168.1.20:5175", "https://evil.example"):
                r = client.get("/x", headers={"Origin": origin})
                self.assertIsNone(r.headers.get("access-control-allow-origin"), origin)
                self.assertNotEqual(r.headers.get("access-control-allow-origin"), "*")

    def test_production_without_the_local_flag_still_requires_https_public_origins(self):
        for origins in ("http://localhost:5175", "http://127.0.0.1:5175"):
            with self.subTest(origins=origins), environment(PRODUCTION_ENV, **{policy.CORS_ORIGINS_ENV: origins}):
                self.assertFalse(core_firebase.local_production_enabled())
                self.assertEqual(policy.cors_origins(), ())
        with environment(PRODUCTION_ENV, **{policy.CORS_ORIGINS_ENV: "https://app.example.edu.my"}):
            self.assertEqual(policy.cors_origins(), ("https://app.example.edu.my",))

    def test_local_production_is_refused_on_hosted_runtimes_and_with_other_values(self):
        for extra in ({"K_SERVICE": "route2unikl-api"}, {"K_REVISION": "r1"}, {"FUNCTION_TARGET": "x"},
                      {"GAE_SERVICE": "default"}, {"CLOUD_RUN_JOB": "j"}):
            env = {**PRODUCTION_ENV, self.LOCAL: "enabled", **extra}
            with self.subTest(extra=sorted(extra)), environment(env, **{policy.CORS_ORIGINS_ENV: "http://127.0.0.1:5175"}):
                with self.assertRaises(core_firebase.FirebaseConfigError):
                    core_firebase._environment_config()
                self.assertFalse(core_firebase.local_production_enabled())
                self.assertEqual(policy.cors_origins(), ())
        for value in ("true", "Enabled", "1", ""):
            with self.subTest(value=value), environment({**PRODUCTION_ENV, self.LOCAL: value},
                                                        **{policy.CORS_ORIGINS_ENV: "http://127.0.0.1:5175"}):
                with self.assertRaises(core_firebase.FirebaseConfigError):
                    core_firebase._environment_config()
                self.assertEqual(policy.cors_origins(), ())

    def test_staging_and_emulator_behaviour_is_unchanged(self):
        with environment(VALID_EMULATOR_ENV):
            self.assertEqual(policy.cors_origins(), policy.DEFAULT_EMULATOR_ORIGINS)
        with staging("registration"):
            self.assertEqual(self.enabled(), {policy.REGISTRATION})
        with staging(**{policy.CORS_ORIGINS_ENV: "https://app.example.edu.my"}):
            self.assertEqual(policy.cors_origins(), ("https://app.example.edu.my",))


if __name__ == "__main__":
    unittest.main()
