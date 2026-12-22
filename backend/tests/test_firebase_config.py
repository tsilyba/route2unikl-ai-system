# backend/tests/test_firebase_config.py
"""
M3B-1B-P1-A: Firebase initialization modes, the recorded configuration and the
runtime configuration check (backend/core/firebase.py, backend/core/auth.py).

Run from the backend directory with the other backend tests:
    python -m unittest discover -s tests -t . -v

Safety: no network, emulator or real credential is used. Most tests replace
the Firebase Admin SDK app registry, the service-account loader and the
Firestore client with in-memory fakes. ProductionVerifierTests creates a real
Firebase app with a fake service-account credential (a made-up project, no key
file) so that the real ID-token verifier is exercised; any HTTP request there
fails the test. Every Firebase-related environment variable is replaced for
each test.
"""
import base64
import contextlib
import json
import importlib
import io
import os
import sys
import tempfile
import time
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Test isolation (M3C audit A2): installed by importing the tests package, before any Firebase, Google or
# application import, also when this file is executed directly; the import fails if they cannot be installed.
from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

import firebase_admin  # noqa: E402
import requests  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from firebase_admin import auth as firebase_auth  # noqa: E402
from firebase_admin import credentials  # noqa: E402
from google.auth.credentials import AnonymousCredentials  # noqa: E402

from core import auth as core_auth  # noqa: E402
from core import firebase as core_firebase  # noqa: E402
from routes import admin_users as admin_users_routes  # noqa: E402
from routes import auth_check as auth_check_routes  # noqa: E402

PROJECT = "demo-route2unikl"
# M3D-0A: production must be exactly route2unikl (only fake apps and mocked key reads use it here; nothing is
# contacted). The made-up project of the earlier tests is now the synthetic staging project.
PRODUCTION_PROJECT = core_firebase.PRODUCTION_PROJECT_ID
STAGING_TEST_PROJECT = "route2unikl-unit-test"  # made up for these tests; never contacted
KEY_PATH = str(BACKEND_DIR / "serviceAccountKey.json")
# Used as a configuration value where an error message must not echo it.
SENTINEL = "sentinel-value-7f3a9c"

FIREBASE_ENV_NAMES = (
    core_firebase.MODE_ENV,
    core_firebase.EMULATOR_PROJECT_ENV,
    *core_firebase.EMULATOR_HOST_ENVS,
    *core_firebase.STAGING_ONLY_ENVS,
    *core_firebase.PRODUCTION_ONLY_ENVS,          # M6-4 P0A
    *core_firebase.HOSTED_RUNTIME_ENVS,           # M6-4 P0A
    *core_firebase.GOOGLE_PROJECT_ENVS,
    core_firebase.GOOGLE_CREDENTIALS_ENV,
)

# M3D-0A.2: production must be selected explicitly; an empty environment means "mode missing" and is refused.
PRODUCTION_ENV = {"ROUTE2UNIKL_FIREBASE_MODE": "production"}

VALID_EMULATOR_ENV = {
    "ROUTE2UNIKL_FIREBASE_MODE": "emulator",
    "ROUTE2UNIKL_EMULATOR_PROJECT_ID": PROJECT,
    "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099",
    "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080",
}

PRODUCTION_CONFIG = core_firebase.FirebaseConfig(
    "production", PRODUCTION_PROJECT, None, None, "service_account")
EMULATOR_CONFIG = core_firebase.FirebaseConfig(
    "emulator", PROJECT, "127.0.0.1:9099", "127.0.0.1:8080", "emulator")
STAGING_CONFIG = core_firebase.FirebaseConfig(
    "staging", STAGING_TEST_PROJECT, None, None, "service_account")
# A synthetic staging key location OUTSIDE the repository (the system temp folder). No file is created there:
# the key's project is always mocked, and the real reader is blocked by tests/isolation.py.
OUTSIDE_KEY_PATH = str(Path(tempfile.gettempdir()) / "route2unikl-synthetic-staging-key.json")
VALID_STAGING_ENV = {
    "ROUTE2UNIKL_FIREBASE_MODE": "staging",
    "ROUTE2UNIKL_STAGING_PROJECT_ID": STAGING_TEST_PROJECT,
    "ROUTE2UNIKL_SERVICE_ACCOUNT_PATH": OUTSIDE_KEY_PATH,
}


def staging_env(**changes):
    """The valid staging environment with some variables changed (None removes one)."""
    env = dict(VALID_STAGING_ENV)
    for name, value in changes.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env

# Endpoints protected by get_current_user (student) or require_admin, with a token allowed on each.
PROTECTED_ENDPOINTS = (
    ("/api/auth/me", "student-token"),
    ("/api/admin/verify", "admin-token"),
    ("/api/admin/users", "admin-token"),
    ("/api/admin/users/student-uid", "admin-token"),
)


@contextlib.contextmanager
def firebase_env(values):
    """Remove every Firebase-related variable, then set `values`; restore afterwards."""
    with mock.patch.dict(os.environ):
        for name in FIREBASE_ENV_NAMES:
            os.environ.pop(name, None)
        os.environ.update(values)
        yield


def emulator_env(**changes):
    """The valid emulator environment with some variables changed (None removes one)."""
    env = dict(VALID_EMULATOR_ENV)
    for name, value in changes.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env


def mode_label(env):
    return env.get("ROUTE2UNIKL_FIREBASE_MODE", "missing")


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def fake_claims(token, check_revoked=False, clock_skew_seconds=0, app=None):
    """Stand-in for firebase_admin.auth.verify_id_token keyed by fake token strings."""
    claims = {
        "student-token": {"uid": "student-uid"},
        "admin-token": {"uid": "admin-uid", "admin": True},
        "string-admin-token": {"uid": "string-claim-uid", "admin": "true"},
    }
    if token in claims:
        return dict(claims[token])
    raise firebase_auth.InvalidIdTokenError("Invalid token")


class FakeFirebaseApps:
    """In-memory stand-in for the Firebase Admin SDK's app registry."""

    def __init__(self):
        self.apps = {}

    def initialize_app(self, credential, options=None, name="[DEFAULT]"):
        if name in self.apps:
            raise ValueError("The Firebase app already exists.")
        options = dict(options or {})
        app = SimpleNamespace(name=name, credential=credential, options=options,
                              project_id=options.get("projectId") or getattr(credential, "project_id", None))
        self.apps[name] = app
        return app

    def get_app(self, name="[DEFAULT]"):
        if name not in self.apps:
            raise ValueError("The default Firebase app does not exist.")
        return self.apps[name]

    def delete_app(self, app):
        self.apps.pop(app.name, None)


class FirebaseTestBase(unittest.TestCase):
    def setUp(self):
        self.fake = FakeFirebaseApps()
        self.service_account = SimpleNamespace(project_id=PRODUCTION_PROJECT)
        # The key file is never read in tests (tests/isolation.py blocks the real reader): its project is mocked.
        self.key_project = self.patch("core.firebase.read_service_account_project_id",
                                      return_value=PRODUCTION_PROJECT)
        # Staging reads the credential file's identity first (M6-3C); here it is a key whose project is key_project's.
        self.staging_identity = self.patch(
            "core.firebase.read_staging_credential_identity",
            side_effect=lambda path: core_firebase.StagingCredentialIdentity(core_firebase.KEY_FILE_TYPE,
                                                                             self.key_project(path), None))
        self.certificate = self.patch("core.firebase.credentials.Certificate", return_value=self.service_account)
        self.initialize_app = self.patch("core.firebase.firebase_admin.initialize_app",
                                         side_effect=self.fake.initialize_app)
        self.patch("core.firebase.firebase_admin.get_app", side_effect=self.fake.get_app)
        self.delete_app = self.patch("core.firebase.firebase_admin.delete_app", side_effect=self.fake.delete_app)
        self.firestore_client = self.patch("core.firebase.firestore.client", return_value=mock.sentinel.db)
        # A fresh process: no recorded configuration or app (restored after the test).
        state = mock.patch.multiple(core_firebase, _initialized_config=None, _initialized_app=None)
        state.start()
        self.addCleanup(state.stop)

    def patch(self, target, **kwargs):
        patcher = mock.patch(target, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def reset_mocks(self):
        for m in (self.key_project, self.staging_identity, self.certificate, self.initialize_app, self.delete_app,
                  self.firestore_client):
            m.reset_mock()

    def reset_firebase(self):
        """Forget every app and the recorded configuration, as in a new process."""
        self.fake.apps.clear()
        core_firebase._initialized_config = None
        core_firebase._initialized_app = None
        self.reset_mocks()

    def initialize(self, env):
        with firebase_env(env):
            return core_firebase.initialize_firebase()

    def check(self, env):
        with firebase_env(env):
            core_firebase.check_runtime_configuration()

    def assert_config_error(self, call, env):
        """`call` raises FirebaseConfigError under `env`; the message never contains SENTINEL."""
        with firebase_env(env), self.assertRaises(core_firebase.FirebaseConfigError) as ctx:
            call()
        message = str(ctx.exception)
        self.assertNotIn(SENTINEL, message, "error messages name variables, never values")
        return message

    def assert_refused(self, env):
        """Initialization raises FirebaseConfigError without loading a key or creating an app."""
        self.reset_mocks()
        message = self.assert_config_error(core_firebase.initialize_firebase, env)
        self.key_project.assert_not_called()
        self.certificate.assert_not_called()
        self.initialize_app.assert_not_called()
        self.firestore_client.assert_not_called()
        return message


class ProductionModeTests(FirebaseTestBase):
    def test_production_initialization_loads_the_service_account_and_records_the_configuration(self):
        for env in (PRODUCTION_ENV,):
            with self.subTest(env=env):
                self.reset_firebase()
                self.assertIs(self.initialize(env), mock.sentinel.db)
                self.certificate.assert_called_once_with(KEY_PATH)
                self.initialize_app.assert_called_once_with(self.service_account)
                self.firestore_client.assert_called_once_with()
                self.assertEqual(core_firebase.initialized_config(), PRODUCTION_CONFIG)

    def test_repeated_initialization_reuses_the_recorded_app_without_reloading_the_key(self):
        self.initialize(PRODUCTION_ENV)
        snapshot = core_firebase.initialized_config()
        self.assertIs(self.initialize(PRODUCTION_ENV), mock.sentinel.db)
        self.certificate.assert_called_once_with(KEY_PATH)
        self.initialize_app.assert_called_once()
        self.assertIs(core_firebase.initialized_config(), snapshot)

    def test_refuses_to_start_while_any_emulator_setting_is_present(self):
        for name in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST",
                     "ROUTE2UNIKL_EMULATOR_PROJECT_ID"):
            for value in ("127.0.0.1:9099", "", SENTINEL):
                for mode in (PRODUCTION_ENV,):
                    with self.subTest(name=name, value=value, mode=mode):
                        message = self.assert_refused({**mode, name: value})
                        self.assertIn(name, message)

    def test_an_app_not_created_by_this_module_is_refused(self):
        self.fake.initialize_app(self.service_account)  # created elsewhere
        self.assert_refused(PRODUCTION_ENV)
        self.assert_config_error(core_firebase.check_runtime_configuration, PRODUCTION_ENV)
        self.assertIsNone(core_firebase.initialized_config())

    def test_service_account_is_loaded_only_in_production_mode(self):
        self.initialize(VALID_EMULATOR_ENV)
        self.certificate.assert_not_called()


class ModeSelectionTests(FirebaseTestBase):
    def test_unknown_or_malformed_mode_is_refused_without_fallback(self):
        for mode in ("", "Emulator", "EMULATOR", "emulator ", " production", "prod",
                     "test", "development", "false", SENTINEL):
            # Alone (a fallback to production would load the service account) and with the
            # emulator settings (a fallback to emulator mode would start the emulator app).
            for env in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
                with self.subTest(mode=mode, with_emulator_settings=bool(env)):
                    message = self.assert_refused({**env, "ROUTE2UNIKL_FIREBASE_MODE": mode})
                    self.assertTrue(message.startswith("ROUTE2UNIKL_FIREBASE_MODE must be"), message)

    def test_a_missing_empty_or_blank_mode_is_refused_before_any_initialization(self):
        # M3D-0A.2: no implicit production default. assert_refused also proves that the key's project was not
        # read and that no Certificate, app or Firestore client was created.
        missing = [
            ("unset, nothing else", {}),
            ("empty", {"ROUTE2UNIKL_FIREBASE_MODE": ""}),
            ("space", {"ROUTE2UNIKL_FIREBASE_MODE": " "}),
            ("tab and newline", {"ROUTE2UNIKL_FIREBASE_MODE": "\t\n"}),
            ("unset, complete staging settings", staging_env(ROUTE2UNIKL_FIREBASE_MODE=None)),
            ("unset, complete emulator settings", emulator_env(ROUTE2UNIKL_FIREBASE_MODE=None)),
            ("empty, complete emulator settings", emulator_env(ROUTE2UNIKL_FIREBASE_MODE="")),
        ]
        for label, env in missing:
            with self.subTest(label):
                message = self.assert_refused(env)
                self.assertIn("ROUTE2UNIKL_FIREBASE_MODE must be set explicitly", message)
                self.assert_config_error(core_firebase.check_runtime_configuration, env)

    def test_padded_or_miscased_mode_names_are_not_trimmed_into_a_valid_mode(self):
        for value in ("production ", " production", "Production", "PRODUCTION", "production\n", "\tstaging",
                      "emulator ", "Emulator"):
            with self.subTest(value=value):
                message = self.assert_refused({**VALID_STAGING_ENV, "ROUTE2UNIKL_FIREBASE_MODE": value})
                self.assertIn("ROUTE2UNIKL_FIREBASE_MODE must be 'production', 'staging' or 'emulator'", message)

    def test_explicit_modes_are_each_accepted(self):
        for env, project in ((PRODUCTION_ENV, PRODUCTION_PROJECT), (VALID_STAGING_ENV, STAGING_TEST_PROJECT),
                             (VALID_EMULATOR_ENV, PROJECT)):
            with self.subTest(mode=mode_label(env)):
                self.reset_firebase()
                self.key_project.return_value = project
                self.service_account.project_id = project
                self.initialize(env)
                self.assertEqual((core_firebase.initialized_config().mode, core_firebase.initialized_config().project_id),
                                 (env["ROUTE2UNIKL_FIREBASE_MODE"], project))

    def test_with_the_mode_missing_the_backend_starts_without_firebase_and_mounts_no_lifecycle_route(self):
        from routes import account_self_service, admin_account_actions, registration
        with firebase_env({}):
            self.assertFalse(admin_account_actions.account_actions_enabled())
            self.assertFalse(registration.registration_enabled())
            self.assertFalse(account_self_service.self_service_enabled())
        sys.modules.pop("main", None)
        output = io.StringIO()
        try:
            with firebase_env({}), contextlib.redirect_stdout(output):
                main = importlib.import_module("main")   # main.py's own initialize_firebase() runs and is refused
            paths = sorted(main.app.openapi()["paths"])
        finally:
            sys.modules.pop("main", None)
        self.assertIn("ROUTE2UNIKL_FIREBASE_MODE must be set explicitly", output.getvalue())
        self.assertNotIn("Firebase successfully connected", output.getvalue())
        self.key_project.assert_not_called()
        self.certificate.assert_not_called()
        self.initialize_app.assert_not_called()
        self.assertIsNone(core_firebase.initialized_config())
        self.assertFalse([p for p in paths if p.endswith(("/disable", "/enable", "/delete", "/register", "/access"))
                          or "account-operations" in p])

    def test_emulator_mode_without_its_settings_never_falls_back_to_production(self):
        # No emulator host or project is set, so a fallback would load the service account.
        self.assert_refused({"ROUTE2UNIKL_FIREBASE_MODE": "emulator"})


class EmulatorModeTests(FirebaseTestBase):
    def test_valid_configuration_uses_anonymous_emulator_credential_and_demo_project(self):
        self.assertIs(self.initialize(VALID_EMULATOR_ENV), mock.sentinel.db)
        self.certificate.assert_not_called()
        self.initialize_app.assert_called_once()
        credential, options = self.initialize_app.call_args.args
        self.assertIsInstance(credential, core_firebase.EmulatorCredential)
        self.assertIsInstance(credential.get_credential(), AnonymousCredentials)
        self.assertEqual(options, {"projectId": PROJECT, "httpTimeout": 10})
        self.assertEqual(core_firebase.initialized_config(), EMULATOR_CONFIG)

    def test_accepts_loopback_hosts_and_a_matching_google_project(self):
        accepted = [
            emulator_env(FIREBASE_AUTH_EMULATOR_HOST="localhost:9099"),
            emulator_env(FIRESTORE_EMULATOR_HOST="[::1]:8080"),
            emulator_env(FIREBASE_AUTH_EMULATOR_HOST="127.0.0.1:1", FIRESTORE_EMULATOR_HOST="127.0.0.1:65535"),
            emulator_env(GCLOUD_PROJECT=PROJECT, GOOGLE_CLOUD_PROJECT=PROJECT),  # as set by emulators:exec
        ]
        for env in accepted:
            with self.subTest(env=env):
                self.reset_firebase()
                self.initialize(env)
                self.initialize_app.assert_called_once()
                self.certificate.assert_not_called()
                self.check(env)

    def test_existing_emulator_app_is_reused_only_if_this_module_created_it(self):
        self.initialize(VALID_EMULATOR_ENV)
        self.assertIs(self.initialize(VALID_EMULATOR_ENV), mock.sentinel.db)
        self.initialize_app.assert_called_once()

        self.reset_firebase()
        self.fake.initialize_app(core_firebase.EmulatorCredential(), {"projectId": PROJECT})  # created elsewhere
        self.assert_refused(VALID_EMULATOR_ENV)

    def test_refuses_a_missing_or_non_demo_project_id(self):
        for value in (None, "", "route2unikl", "demo-", "demo-Route2UniKL", "demo_route2unikl",
                      "xdemo-route2unikl", "demo-route2unikl ", " demo-route2unikl", "demo-" + "a" * 30,
                      SENTINEL):
            with self.subTest(value=value):
                message = self.assert_refused(emulator_env(ROUTE2UNIKL_EMULATOR_PROJECT_ID=value))
                self.assertIn("ROUTE2UNIKL_EMULATOR_PROJECT_ID", message)

    def test_refuses_missing_or_non_loopback_emulator_hosts(self):
        invalid_hosts = (None, "", "0.0.0.0:9099", "192.168.1.10:9099", "10.0.0.5:9099", "127.0.0.2:9099",
                         "example.com:9099", "localhost.example.test:9099", "http://127.0.0.1:9099",
                         "127.0.0.1", "127.0.0.1:", "127.0.0.1:0", "127.0.0.1:65536", "127.0.0.1:9099/path",
                         " 127.0.0.1:9099", "127.0.0.1:9099 ", "[::]:9099", "::1:9099", SENTINEL)
        for name in ("FIREBASE_AUTH_EMULATOR_HOST", "FIRESTORE_EMULATOR_HOST"):
            for value in invalid_hosts:
                with self.subTest(name=name, value=value):
                    message = self.assert_refused(emulator_env(**{name: value}))
                    self.assertIn(name, message)

    def test_refuses_application_default_credentials(self):
        for value in (SENTINEL, ""):
            with self.subTest(value=value):
                message = self.assert_refused(emulator_env(GOOGLE_APPLICATION_CREDENTIALS=value))
                self.assertIn("GOOGLE_APPLICATION_CREDENTIALS", message)

    def test_refuses_a_conflicting_google_project(self):
        for name in ("GOOGLE_CLOUD_PROJECT", "GCLOUD_PROJECT"):
            for value in ("route2unikl", "demo-other", "", SENTINEL):
                with self.subTest(name=name, value=value):
                    message = self.assert_refused(emulator_env(**{name: value}))
                    self.assertIn(name, message)


class InitializationLifecycleTests(FirebaseTestBase):
    def test_configuration_is_recorded_after_success_and_is_immutable(self):
        self.assertIsNone(core_firebase.initialized_config())
        self.initialize(VALID_EMULATOR_ENV)
        snapshot = core_firebase.initialized_config()
        self.assertEqual(snapshot, EMULATOR_CONFIG)
        with self.assertRaises(FrozenInstanceError):
            snapshot.auth_emulator_host = "127.0.0.1:9100"

    def test_a_failure_after_creating_the_app_removes_it_and_can_be_retried(self):
        for env in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
            with self.subTest(mode=mode_label(env)):
                self.reset_firebase()
                self.firestore_client.side_effect = RuntimeError("Firestore client unavailable")
                with firebase_env(env), self.assertRaises(RuntimeError):
                    core_firebase.initialize_firebase()
                self.delete_app.assert_called_once()
                self.assertEqual(self.fake.apps, {}, "the half-initialized app is removed")
                self.assertIsNone(core_firebase.initialized_config())
                self.assert_config_error(core_firebase.check_runtime_configuration, env)

                self.firestore_client.side_effect = None
                self.assertIs(self.initialize(env), mock.sentinel.db)
                self.assertIsNotNone(core_firebase.initialized_config())
                self.check(env)

    def test_an_unreadable_key_or_unknown_project_records_nothing_and_can_be_retried(self):
        self.certificate.side_effect = FileNotFoundError("serviceAccountKey.json")
        with firebase_env(PRODUCTION_ENV), self.assertRaises(FileNotFoundError):
            core_firebase.initialize_firebase()
        self.initialize_app.assert_not_called()
        self.assertIsNone(core_firebase.initialized_config())

        self.certificate.side_effect = None
        self.service_account.project_id = None
        self.assert_config_error(core_firebase.initialize_firebase, PRODUCTION_ENV)
        self.assertEqual(self.fake.apps, {}, "the app with an unknown project is removed")
        self.assertIsNone(core_firebase.initialized_config())

        self.service_account.project_id = PRODUCTION_PROJECT
        self.initialize(PRODUCTION_ENV)
        self.assertEqual(core_firebase.initialized_config(), PRODUCTION_CONFIG)

    def test_recreating_a_removed_app_requires_the_recorded_configuration(self):
        self.initialize(VALID_EMULATOR_ENV)
        snapshot = core_firebase.initialized_config()
        self.fake.apps.clear()  # the app was torn down, as in a test
        for env in (emulator_env(FIREBASE_AUTH_EMULATOR_HOST="127.0.0.1:9100"),
                    emulator_env(FIRESTORE_EMULATOR_HOST="127.0.0.1:8081"),
                    emulator_env(ROUTE2UNIKL_EMULATOR_PROJECT_ID="demo-other"),
                    {}):
            with self.subTest(env=env):
                self.assert_refused(env)
                self.assertIs(core_firebase.initialized_config(), snapshot, "never overwritten")
        self.initialize(VALID_EMULATOR_ENV)
        self.assertIs(core_firebase.initialized_config(), snapshot)
        self.check(VALID_EMULATOR_ENV)

    def test_a_recreated_production_app_must_have_the_recorded_project(self):
        self.initialize(PRODUCTION_ENV)
        snapshot = core_firebase.initialized_config()
        self.fake.apps.clear()
        self.service_account.project_id = "another-project"
        self.assert_config_error(core_firebase.initialize_firebase, PRODUCTION_ENV)
        self.assertEqual(self.fake.apps, {})
        self.assertIs(core_firebase.initialized_config(), snapshot)


class RuntimeConfigurationTests(FirebaseTestBase):
    def test_uninitialized_state_is_refused(self):
        for env in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
            with self.subTest(mode=mode_label(env)):
                self.assert_config_error(core_firebase.check_runtime_configuration, env)

    def test_the_recorded_configuration_passes(self):
        for env in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
            with self.subTest(mode=mode_label(env)):
                self.reset_firebase()
                self.initialize(env)
                self.check(env)

    def test_production_refuses_emulator_settings_introduced_after_initialization(self):
        self.initialize(PRODUCTION_ENV)
        for name, value in (("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099"),
                            ("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8080"),
                            ("ROUTE2UNIKL_EMULATOR_PROJECT_ID", PROJECT),
                            ("FIREBASE_AUTH_EMULATOR_HOST", SENTINEL)):
            for call in (core_firebase.check_runtime_configuration, core_firebase.initialize_firebase):
                with self.subTest(name=name, value=value, call=call.__name__):
                    self.assertIn(name, self.assert_config_error(call, {**PRODUCTION_ENV, name: value}))
        self.check(PRODUCTION_ENV)

    def test_mode_changes_after_initialization_are_refused(self):
        self.initialize(PRODUCTION_ENV)
        for env in (VALID_EMULATOR_ENV, {"ROUTE2UNIKL_FIREBASE_MODE": SENTINEL}):
            with self.subTest(initialized="production", env=env):
                self.assert_config_error(core_firebase.check_runtime_configuration, env)

        self.reset_firebase()
        self.initialize(VALID_EMULATOR_ENV)
        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"},
                    emulator_env(ROUTE2UNIKL_FIREBASE_MODE="production"),
                    emulator_env(ROUTE2UNIKL_FIREBASE_MODE=SENTINEL)):
            with self.subTest(initialized="emulator", env=env):
                self.assert_config_error(core_firebase.check_runtime_configuration, env)

    def test_emulator_settings_removed_or_changed_after_initialization_are_refused(self):
        self.initialize(VALID_EMULATOR_ENV)
        cases = {
            "Auth emulator host removed": emulator_env(FIREBASE_AUTH_EMULATOR_HOST=None),
            "Firestore emulator host removed": emulator_env(FIRESTORE_EMULATOR_HOST=None),
            "emulator project removed": emulator_env(ROUTE2UNIKL_EMULATOR_PROJECT_ID=None),
            "Auth emulator host changed (port)": emulator_env(FIREBASE_AUTH_EMULATOR_HOST="127.0.0.1:9100"),
            "Auth emulator host changed (name)": emulator_env(FIREBASE_AUTH_EMULATOR_HOST="localhost:9099"),
            "Auth emulator host changed (IPv6)": emulator_env(FIREBASE_AUTH_EMULATOR_HOST="[::1]:9099"),
            "Auth emulator host made non-loopback": emulator_env(FIREBASE_AUTH_EMULATOR_HOST="0.0.0.0:9099"),
            "Firestore emulator host changed": emulator_env(FIRESTORE_EMULATOR_HOST="127.0.0.1:8081"),
            "emulator project changed": emulator_env(ROUTE2UNIKL_EMULATOR_PROJECT_ID="demo-other"),
            "conflicting Google project": emulator_env(GCLOUD_PROJECT="demo-other"),
            "application-default credentials added": emulator_env(GOOGLE_APPLICATION_CREDENTIALS=SENTINEL),
        }
        for label, env in cases.items():
            for call in (core_firebase.check_runtime_configuration, core_firebase.initialize_firebase):
                with self.subTest(label, call=call.__name__):
                    self.assert_config_error(call, env)
        self.check(VALID_EMULATOR_ENV)

    def test_a_credential_mismatch_is_refused(self):
        self.initialize(VALID_EMULATOR_ENV)
        self.fake.get_app().credential = self.service_account
        self.assert_config_error(core_firebase.check_runtime_configuration, VALID_EMULATOR_ENV)

        self.reset_firebase()
        self.initialize(PRODUCTION_ENV)
        self.fake.get_app().credential = core_firebase.EmulatorCredential()
        self.assert_config_error(core_firebase.check_runtime_configuration, PRODUCTION_ENV)

    def test_a_removed_or_replaced_app_is_refused(self):
        for env in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
            with self.subTest(mode=mode_label(env)):
                self.reset_firebase()
                self.initialize(env)
                recorded = self.fake.get_app()
                self.fake.apps.clear()
                self.assert_config_error(core_firebase.check_runtime_configuration, env)
                # An identical-looking app created elsewhere is still refused.
                self.fake.initialize_app(recorded.credential, recorded.options)
                self.assert_config_error(core_firebase.check_runtime_configuration, env)
                self.assert_config_error(core_firebase.initialize_firebase, env)


class AuthenticationEndpointTests(FirebaseTestBase):
    """The real get_current_user and require_admin, with a fake app registry and token verifier."""

    def setUp(self):
        super().setUp()
        self.verify = self.patch("core.auth.firebase_auth.verify_id_token", side_effect=fake_claims)
        app = FastAPI()
        app.include_router(auth_check_routes.router, prefix="/api")
        app.include_router(admin_users_routes.router, prefix="/api/admin/users")
        self.client = TestClient(app)

    def get(self, path, token, env):
        with firebase_env(env):
            return self.client.get(path, headers=bearer(token))

    def assert_unavailable(self, response):
        self.assertEqual(response.status_code, 503, response.text)
        self.assertEqual(response.json()["detail"]["code"], "AUTH_SERVICE_UNAVAILABLE")

    def test_the_recorded_configuration_authenticates_and_admin_claims_are_still_enforced(self):
        for env in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
            with self.subTest(mode=mode_label(env)):
                self.reset_firebase()
                self.verify.reset_mock()
                self.initialize(env)
                response = self.get("/api/auth/me", "student-token", env)
                self.assertEqual(response.status_code, 200, response.text)
                self.assertEqual(response.json(), {"uid": "student-uid", "is_admin": False})
                # M5-2: the current administrator status (Auth account + account_access) is checked separately
                # (tests/test_admin_authorisation.py); here it is "a current, active administrator".
                with self.assertLogs("auth", level="WARNING"), \
                        mock.patch("core.auth.verify_current_admin", return_value=None):
                    for token, status_code in (("student-token", 403), ("string-admin-token", 403),
                                               ("admin-token", 200)):
                        self.assertEqual(self.get("/api/admin/verify", token, env).status_code, status_code)
                self.verify.assert_called_with("admin-token", check_revoked=True,
                                               clock_skew_seconds=core_auth.CLOCK_SKEW_SECONDS)

    def test_a_configuration_mismatch_returns_503_on_every_protected_endpoint_without_verifying(self):
        scenarios = [
            ("production, Auth emulator host injected", PRODUCTION_ENV,
             {**PRODUCTION_ENV, "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"}),
            ("production, Firestore emulator host injected", PRODUCTION_ENV,
             {**PRODUCTION_ENV, "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"}),
            ("production, switched to emulator mode", PRODUCTION_ENV, VALID_EMULATOR_ENV),
            ("production, mode removed", PRODUCTION_ENV, {}),
            ("emulator, Auth host changed", VALID_EMULATOR_ENV,
             emulator_env(FIREBASE_AUTH_EMULATOR_HOST="127.0.0.1:9100")),
            ("emulator, Firestore host changed", VALID_EMULATOR_ENV,
             emulator_env(FIRESTORE_EMULATOR_HOST="127.0.0.1:8081")),
            ("emulator, project changed", VALID_EMULATOR_ENV,
             emulator_env(ROUTE2UNIKL_EMULATOR_PROJECT_ID="demo-other")),
            ("emulator, settings removed", VALID_EMULATOR_ENV, {}),
            ("emulator, unknown mode", VALID_EMULATOR_ENV, emulator_env(ROUTE2UNIKL_FIREBASE_MODE=SENTINEL)),
        ]
        for label, initial, changed in scenarios:
            self.reset_firebase()
            self.initialize(initial)
            for path, token in PROTECTED_ENDPOINTS:
                with self.subTest(label, path=path), self.assertLogs("auth", level="ERROR") as logs:
                    self.assert_unavailable(self.get(path, token, changed))
                self.assertTrue(all("FirebaseConfigError" in line and SENTINEL not in line for line in logs.output))
            self.assert_config_error(core_firebase.check_runtime_configuration, changed)
            self.check(initial)  # nothing was recorded or replaced by the refused requests
        self.verify.assert_not_called()

    def test_an_invalid_configuration_before_initialization_returns_503_without_loading_credentials(self):
        cases = {
            "production mode with the Auth emulator host set": {**PRODUCTION_ENV, "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"},
            "mode missing (M3D-0A.2)": {},
            "mode empty (M3D-0A.2)": {"ROUTE2UNIKL_FIREBASE_MODE": ""},
            "mode whitespace only (M3D-0A.2)": {"ROUTE2UNIKL_FIREBASE_MODE": "   "},
            "emulator mode with the production project": emulator_env(ROUTE2UNIKL_EMULATOR_PROJECT_ID="route2unikl"),
            "emulator mode with a non-loopback host": emulator_env(FIREBASE_AUTH_EMULATOR_HOST="0.0.0.0:9099"),
            "emulator mode without the Firestore emulator": emulator_env(FIRESTORE_EMULATOR_HOST=None),
            "unknown mode": {**VALID_EMULATOR_ENV, "ROUTE2UNIKL_FIREBASE_MODE": SENTINEL},
        }
        for label, env in cases.items():
            for path, token in PROTECTED_ENDPOINTS:
                with self.subTest(label, path=path), self.assertLogs("auth", level="ERROR") as logs:
                    self.assert_unavailable(self.get(path, token, env))
                self.assertTrue(all("FirebaseConfigError" in line and SENTINEL not in line for line in logs.output))
        self.verify.assert_not_called()
        self.certificate.assert_not_called()
        self.initialize_app.assert_not_called()

    def test_a_configuration_change_during_verification_rejects_the_verified_identity(self):
        changes = [
            ("production, Auth emulator host injected", PRODUCTION_ENV, {"FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"}),
            ("emulator, Auth host changed", VALID_EMULATOR_ENV, {"FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9100"}),
            ("emulator, switched to production", VALID_EMULATOR_ENV, {"ROUTE2UNIKL_FIREBASE_MODE": "production"}),
        ]
        for label, env, change in changes:
            self.reset_firebase()
            self.initialize(env)

            def verify_then_change(token, change=change, **kwargs):
                claims = fake_claims(token, **kwargs)
                os.environ.update(change)  # the environment changes while the SDK verifies
                return claims

            self.verify.side_effect = verify_then_change
            for path, token in (("/api/auth/me", "student-token"), ("/api/admin/verify", "admin-token")):
                self.verify.reset_mock()
                with self.subTest(label, path=path), self.assertLogs("auth", level="ERROR") as logs:
                    self.assert_unavailable(self.get(path, token, env))
                self.verify.assert_called_once()
                self.assertTrue(any("changed during token verification" in line for line in logs.output))
        self.verify.side_effect = fake_claims


class FakeServiceAccount(credentials.Base):
    """Stands in for the service-account key: a made-up project and anonymous credentials."""
    project_id = STAGING_TEST_PROJECT

    def get_credential(self):
        return AnonymousCredentials()


# =====================================================================================================
# M3D-0A: explicit staging mode, strict project identity and credential-path isolation. Synthetic values
# only: the key's project is always mocked (the real reader is blocked by tests/isolation.py), and the app
# registry, Certificate and Firestore client are the fakes of FirebaseTestBase.
# =====================================================================================================
class StagingModeTests(FirebaseTestBase):
    def setUp(self):
        super().setUp()
        self.service_account.project_id = STAGING_TEST_PROJECT
        self.key_project.return_value = STAGING_TEST_PROJECT

    def test_valid_staging_configuration_verifies_the_key_project_first_then_initializes(self):
        order = []
        self.key_project.side_effect = lambda path: (order.append("read key project"), STAGING_TEST_PROJECT)[1]
        self.certificate.side_effect = lambda path: (order.append("Certificate"), self.service_account)[1]
        self.assertIs(self.initialize(VALID_STAGING_ENV), mock.sentinel.db)
        self.assertEqual(order, ["read key project", "Certificate"], "identity is checked before any credential")
        resolved = Path(OUTSIDE_KEY_PATH).resolve()
        self.key_project.assert_called_once_with(resolved)
        self.certificate.assert_called_once_with(str(resolved))
        self.initialize_app.assert_called_once_with(self.service_account)
        self.assertEqual(core_firebase.initialized_config(), STAGING_CONFIG)
        self.check(VALID_STAGING_ENV)

    def test_staging_never_falls_back_to_the_production_key(self):
        self.initialize(VALID_STAGING_ENV)
        self.assertNotIn(KEY_PATH, [str(c.args[0]) for c in self.certificate.call_args_list])
        self.assertNotIn(Path(KEY_PATH), [c.args[0] for c in self.key_project.call_args_list])

    def test_a_missing_or_malformed_staging_project_is_refused_before_initialization(self):
        for value in (None, "", "Route2UniKL-Staging", "staging project", "x", "abc12", "a" * 31, "-route2unikl",
                      "route2unikl-", "1route2unikl", "route2unikl_staging", " route2unikl-staging"):
            with self.subTest(value=value):
                message = self.assert_refused(staging_env(ROUTE2UNIKL_STAGING_PROJECT_ID=value))
                self.assertIn("ROUTE2UNIKL_STAGING_PROJECT_ID", message)

    def test_staging_refuses_the_production_project(self):
        message = self.assert_refused(staging_env(ROUTE2UNIKL_STAGING_PROJECT_ID=PRODUCTION_PROJECT))
        self.assertIn("must not be the production project", message)

    def test_staging_refuses_demo_projects(self):
        for value in ("demo-route2unikl", "demo-staging", "demo-route2unikl-staging"):
            with self.subTest(value=value):
                message = self.assert_refused(staging_env(ROUTE2UNIKL_STAGING_PROJECT_ID=value))
                self.assertIn("demo-", message)

    def test_staging_refuses_every_emulator_setting_and_application_default_credentials(self):
        for name, value in (("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099"),
                            ("FIRESTORE_EMULATOR_HOST", "127.0.0.1:8080"),
                            ("ROUTE2UNIKL_EMULATOR_PROJECT_ID", PROJECT),
                            ("FIREBASE_AUTH_EMULATOR_HOST", SENTINEL),
                            ("GOOGLE_APPLICATION_CREDENTIALS", SENTINEL),
                            ("GOOGLE_APPLICATION_CREDENTIALS", "")):
            with self.subTest(name=name, value=value):
                self.assertIn(name, self.assert_refused(staging_env(**{name: value})))

    def test_staging_refuses_a_conflicting_google_project_and_accepts_a_matching_one(self):
        for name in ("GOOGLE_CLOUD_PROJECT", "GCLOUD_PROJECT"):
            for value in (PRODUCTION_PROJECT, "demo-route2unikl", "", SENTINEL):
                with self.subTest(name=name, value=value):
                    self.assertIn(name, self.assert_refused(staging_env(**{name: value})))
        self.initialize(staging_env(GOOGLE_CLOUD_PROJECT=STAGING_TEST_PROJECT))
        self.assertEqual(core_firebase.initialized_config(), STAGING_CONFIG)

    def test_staging_changes_after_initialization_are_refused(self):
        self.initialize(VALID_STAGING_ENV)
        cases = {
            "staging project changed": staging_env(ROUTE2UNIKL_STAGING_PROJECT_ID="route2unikl-other"),
            "switched to production": PRODUCTION_ENV,
            "switched to emulator": VALID_EMULATOR_ENV,
            "key path removed": staging_env(ROUTE2UNIKL_SERVICE_ACCOUNT_PATH=None),
            "emulator host injected": staging_env(FIREBASE_AUTH_EMULATOR_HOST="127.0.0.1:9099"),
        }
        for label, env in cases.items():
            for call in (core_firebase.check_runtime_configuration, core_firebase.initialize_firebase):
                with self.subTest(label, call=call.__name__):
                    self.assert_config_error(call, env)
        self.check(VALID_STAGING_ENV)


class ProjectIdentityTests(FirebaseTestBase):
    def assert_identity_refused(self, env, key_project):
        """Refused after reading the key's project, BEFORE Certificate or initialize_app is called."""
        self.reset_firebase()
        self.key_project.return_value = key_project
        message = self.assert_config_error(core_firebase.initialize_firebase, env)
        self.key_project.assert_called_once()
        self.certificate.assert_not_called()
        self.initialize_app.assert_not_called()
        self.firestore_client.assert_not_called()
        self.assertIsNone(core_firebase.initialized_config())
        self.assertNotIn(key_project, message, "the key's project is not echoed")
        return message

    def test_production_accepts_exactly_the_production_project(self):
        self.initialize(PRODUCTION_ENV)
        self.key_project.assert_called_once_with(Path(KEY_PATH))
        self.assertEqual(core_firebase.initialized_config().project_id, "route2unikl")
        self.assertEqual(PRODUCTION_PROJECT, "route2unikl")

    def test_production_refuses_a_key_for_any_other_project(self):
        for key_project in ("route2unikl-staging", STAGING_TEST_PROJECT, "demo-route2unikl", SENTINEL):
            with self.subTest(key_project=key_project):
                message = self.assert_identity_refused(PRODUCTION_ENV, key_project)
                self.assertIn("different Firebase project", message)

    def test_staging_refuses_a_key_for_another_project_including_production(self):
        for key_project in (PRODUCTION_PROJECT, "route2unikl-other", "demo-route2unikl", SENTINEL):
            with self.subTest(key_project=key_project):
                self.assert_identity_refused(VALID_STAGING_ENV, key_project)

    def test_an_unreadable_or_invalid_key_is_refused_before_initialization(self):
        self.key_project.side_effect = core_firebase.FirebaseConfigError("The service-account key file was not found.")
        for env in (PRODUCTION_ENV, VALID_STAGING_ENV):
            with self.subTest(mode=mode_label(env)):
                self.reset_firebase()
                self.assert_config_error(core_firebase.initialize_firebase, env)
                self.certificate.assert_not_called()
                self.initialize_app.assert_not_called()
                self.assertIsNone(core_firebase.initialized_config())

    def test_the_running_app_must_still_have_the_expected_project(self):
        # Defence in depth: even if the key's project matched, an app reporting another project is refused.
        self.service_account.project_id = "route2unikl-other"
        self.assert_config_error(core_firebase.initialize_firebase, PRODUCTION_ENV)
        self.assertEqual(self.fake.apps, {}, "the app is removed")
        self.assertIsNone(core_firebase.initialized_config())

    def test_production_refuses_the_staging_only_settings(self):
        for name, value in (("ROUTE2UNIKL_STAGING_PROJECT_ID", "route2unikl-staging"),
                            ("ROUTE2UNIKL_SERVICE_ACCOUNT_PATH", OUTSIDE_KEY_PATH),
                            ("ROUTE2UNIKL_SERVICE_ACCOUNT_PATH", SENTINEL)):
            for mode in (PRODUCTION_ENV,):
                with self.subTest(name=name, mode=mode):
                    self.assertIn(name, self.assert_refused({**mode, name: value}))

    def test_production_refuses_a_conflicting_google_project(self):
        for name in ("GOOGLE_CLOUD_PROJECT", "GCLOUD_PROJECT"):
            for value in ("route2unikl-staging", "demo-route2unikl", SENTINEL):
                with self.subTest(name=name, value=value):
                    self.assertIn(name, self.assert_refused({**PRODUCTION_ENV, name: value}))
        self.initialize({**PRODUCTION_ENV, "GOOGLE_CLOUD_PROJECT": PRODUCTION_PROJECT})

    def test_emulator_mode_refuses_the_staging_only_settings(self):
        for name in ("ROUTE2UNIKL_STAGING_PROJECT_ID", "ROUTE2UNIKL_SERVICE_ACCOUNT_PATH"):
            with self.subTest(name=name):
                self.assertIn(name, self.assert_refused(emulator_env(**{name: OUTSIDE_KEY_PATH})))

    def test_unknown_mode_names_are_refused_and_staging_is_listed(self):
        for mode in ("Staging", "STAGING", "stage", "staging ", "prod-staging", "staging,production"):
            with self.subTest(mode=mode):
                message = self.assert_refused({**VALID_STAGING_ENV, "ROUTE2UNIKL_FIREBASE_MODE": mode})
                self.assertIn("'staging'", message)


class CredentialPathTests(FirebaseTestBase):
    def setUp(self):
        super().setUp()
        self.key_project.return_value = STAGING_TEST_PROJECT
        self.service_account.project_id = STAGING_TEST_PROJECT

    def test_a_staging_key_inside_the_repository_is_refused(self):
        repository = core_firebase.REPOSITORY_DIR
        for value in (KEY_PATH,                                            # the production key itself
                      str(repository / "staging-key.json"),
                      str(repository / "backend" / "keys" / "staging.json"),
                      str(repository / "frontend" / ".." / "backend" / "x.json"),
                      # starts outside (the temp folder), climbs to the drive root, then descends into the repository
                      str(Path(tempfile.gettempdir()).joinpath(*[".."] * len(Path(tempfile.gettempdir()).resolve().parts[1:]))
                          / repository.relative_to(repository.anchor) / "k.json"),
                      str(repository)):
            with self.subTest(value=value):
                message = self.assert_refused(staging_env(ROUTE2UNIKL_SERVICE_ACCOUNT_PATH=value))
                self.assertIn("outside the Route2UniKL repository", message)
                self.assertNotIn(value, message, "the path is not echoed")

    def test_a_missing_empty_or_relative_staging_key_path_is_refused(self):
        for value in (None, "", "   ", "serviceAccountKey.json", "keys/staging.json", "..\\staging.json"):
            with self.subTest(value=value):
                self.assertIn("ROUTE2UNIKL_SERVICE_ACCOUNT_PATH",
                              self.assert_refused(staging_env(ROUTE2UNIKL_SERVICE_ACCOUNT_PATH=value)))

    def test_an_absolute_path_outside_the_repository_is_accepted_without_reading_it(self):
        self.assertEqual(core_firebase.staging_service_account_path.__name__, "staging_service_account_path")
        with firebase_env(VALID_STAGING_ENV):
            path = core_firebase.staging_service_account_path()
        self.assertEqual(path, Path(OUTSIDE_KEY_PATH).resolve())
        self.assertFalse(path.exists(), "a synthetic location: no file is created or read")
        self.key_project.assert_not_called()


class ServiceAccountReaderTests(unittest.TestCase):
    """The real key-project reader, exercised ONLY on synthetic files in a temporary folder outside the
    repository (it is blocked everywhere else in the test process by tests/isolation.py)."""

    def setUp(self):
        self.reader = isolation._real["read_service_account_project_id"]
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def write(self, content):
        path = Path(self.folder.name) / "synthetic-key.json"
        path.write_text(content, encoding="utf-8")
        return path

    def test_the_real_reader_is_blocked_in_tests(self):
        with self.assertRaises(isolation.IsolationError):
            core_firebase.read_service_account_project_id(Path(KEY_PATH))

    def test_reads_only_the_project_of_a_service_account_key(self):
        path = self.write(json.dumps({"type": "service_account", "project_id": "route2unikl-staging",
                                      "private_key": SENTINEL, "client_email": SENTINEL}))
        self.assertEqual(self.reader(path), "route2unikl-staging")

    def test_invalid_keys_are_refused_without_echoing_their_contents(self):
        cases = {
            "not JSON": SENTINEL,
            "not an object": json.dumps([SENTINEL]),
            "not a service-account key": json.dumps({"type": "authorized_user", "project_id": "route2unikl",
                                                     "refresh_token": SENTINEL}),
            "missing project": json.dumps({"type": "service_account", "private_key": SENTINEL}),
            "invalid project": json.dumps({"type": "service_account", "project_id": SENTINEL + " x",
                                           "private_key": SENTINEL}),
        }
        for label, content in cases.items():
            with self.subTest(label):
                path = self.write(content)
                with self.assertRaises(core_firebase.FirebaseConfigError) as ctx:
                    self.reader(path)
                self.assertNotIn(SENTINEL, str(ctx.exception))
                self.assertNotIn(str(path), str(ctx.exception))
        with self.assertRaises(core_firebase.FirebaseConfigError) as ctx:
            self.reader(Path(self.folder.name) / "missing.json")
        self.assertIn("not found", str(ctx.exception))


class LifecycleGateTests(unittest.TestCase):
    """Account-lifecycle features stay emulator-only: staging and production enable nothing."""

    def test_the_lifecycle_gates_are_closed_outside_emulator_mode(self):
        from routes import account_self_service, admin_account_actions, registration
        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"}, VALID_STAGING_ENV):
            with self.subTest(mode=mode_label(env)), firebase_env(env):
                self.assertFalse(admin_account_actions.account_actions_enabled())
                self.assertFalse(registration.registration_enabled())
                self.assertFalse(account_self_service.self_service_enabled())
        with firebase_env(VALID_EMULATOR_ENV):
            self.assertTrue(admin_account_actions.account_actions_enabled())

    def test_the_strict_student_data_check_has_no_mode_exemption(self):
        """M5-2 (F-4): the account-access check is enforced in every mode, staging and production included."""
        from core import student_access
        self.assertFalse(hasattr(student_access, "_emulator_mode"))
        self.assertIn("every mode", student_access.require_student_data_access.__doc__)

    def test_main_mounts_no_lifecycle_route_in_staging_or_production(self):
        def lifecycle_paths(env):
            sys.modules.pop("main", None)
            try:
                with firebase_env(env), mock.patch("core.firebase.initialize_firebase", return_value=None), \
                        contextlib.redirect_stdout(io.StringIO()):
                    main = importlib.import_module("main")
                return sorted(p for p in main.app.openapi()["paths"]
                              if p.endswith(("/access", "/disable", "/enable", "/delete", "/register"))
                              or "account-operations" in p)
            finally:
                sys.modules.pop("main", None)

        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"}, VALID_STAGING_ENV):
            with self.subTest(mode=mode_label(env)):
                self.assertEqual(lifecycle_paths(env), [])
        self.assertTrue(lifecycle_paths(VALID_EMULATOR_ENV), "control: emulator mode still mounts them")


def make_jwt(header, payload, signature=""):
    def encode(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()
    return f"{encode(header)}.{encode(payload)}.{signature}"


class NonEmulatorVerifierTests(unittest.TestCase):
    """The real Admin SDK verifier, reached through non-emulator initialization, rejects forged and invalid
    tokens. Since M3D-0A production must be exactly route2unikl, and the test-isolation guards (correctly) refuse
    even a fake app for that project, so this runs in STAGING mode with a made-up project: the same
    service-account code path and the same real verifier. A real app is created with FakeServiceAccount (no key
    file; the key's project is mocked); any HTTP request fails the test, so nothing reaches Google."""

    def setUp(self):
        if firebase_admin._apps:
            self.fail("a Firebase app already exists in this process")
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(mock.patch.multiple(core_firebase, _initialized_config=None, _initialized_app=None))
        stack.enter_context(firebase_env(staging_env()))
        stack.enter_context(mock.patch("core.firebase.read_staging_credential_identity",
                                       return_value=self.staging_identity()))
        stack.enter_context(mock.patch("core.firebase.credentials.Certificate", return_value=FakeServiceAccount()))
        stack.enter_context(mock.patch("core.firebase._load_impersonated_credentials",
                                       return_value=fake_impersonated(IMPERSONATED_TEST_ACCOUNT)))
        stack.enter_context(mock.patch("core.firebase.firestore.client", return_value=mock.sentinel.db))
        stack.enter_context(mock.patch.object(requests.Session, "send",
                                              side_effect=AssertionError("network request attempted")))
        core_firebase.initialize_firebase()
        stack.callback(firebase_admin.delete_app, firebase_admin.get_app())
        app = FastAPI()
        app.include_router(auth_check_routes.router, prefix="/api")
        self.client = TestClient(app)

    @staticmethod
    def staging_identity():
        return core_firebase.StagingCredentialIdentity(core_firebase.KEY_FILE_TYPE, STAGING_TEST_PROJECT, None)

    def test_forged_and_invalid_tokens_are_rejected_without_any_network_request(self):
        self.assertEqual(core_firebase.initialized_config(), STAGING_CONFIG)
        now = int(time.time())
        claims = {"iss": f"https://securetoken.google.com/{STAGING_TEST_PROJECT}", "aud": STAGING_TEST_PROJECT,
                  "sub": "admin-uid", "iat": now, "exp": now + 3600, "auth_time": now, "admin": True}
        other_project = {**claims, "aud": "another-project", "iss": "https://securetoken.google.com/another-project"}
        tokens = {
            "unsigned (alg none), as the Auth emulator issues": make_jwt({"alg": "none", "typ": "JWT"}, claims),
            "wrong algorithm (HS256)": make_jwt({"alg": "HS256", "kid": "k1", "typ": "JWT"}, claims, "c2ln"),
            "RS256 for another project": make_jwt({"alg": "RS256", "kid": "k1", "typ": "JWT"}, other_project, "c2ln"),
            "not a JWT": "not-a-jwt",
        }
        for label, token in tokens.items():
            for path in ("/api/auth/me", "/api/admin/verify"):
                with self.subTest(label, path=path):
                    response = self.client.get(path, headers=bearer(token))
                    self.assertEqual(response.status_code, 401, response.text)
                    self.assertEqual(response.json()["detail"], "Invalid authentication token.")



# =====================================================================================================
# M6-3C: staging accepts an impersonated service-account credential file (no key); production does not.
# Synthetic values only: the reader and the google-auth loader are mocked (both blocked by tests/isolation.py),
# except in StagingCredentialReaderTests, which reads synthetic files in a temporary folder.
# =====================================================================================================
IMPERSONATED_TEST_ACCOUNT = f"staging-runtime@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com"


def fake_impersonated(email, quota_project=None):
    from google.auth import impersonated_credentials
    fake = mock.MagicMock(spec=impersonated_credentials.Credentials)
    fake.service_account_email = email
    fake.quota_project_id = quota_project
    return fake


def impersonated_identity(email=IMPERSONATED_TEST_ACCOUNT, project=STAGING_TEST_PROJECT):
    return core_firebase.StagingCredentialIdentity(core_firebase.IMPERSONATED_FILE_TYPE, project, email)


class ImpersonatedStagingCredentialTests(FirebaseTestBase):
    def setUp(self):
        super().setUp()
        self.staging_identity.side_effect = None
        self.staging_identity.return_value = impersonated_identity()
        self.loader = self.patch("core.firebase._load_impersonated_credentials",
                                 return_value=fake_impersonated(IMPERSONATED_TEST_ACCOUNT))

    def test_an_impersonated_staging_credential_initializes_with_the_explicit_project(self):
        self.assertIs(self.initialize(VALID_STAGING_ENV), mock.sentinel.db)
        resolved = Path(OUTSIDE_KEY_PATH).resolve()
        self.staging_identity.assert_called_once_with(resolved)
        self.loader.assert_called_once_with(str(resolved), core_firebase.ADMIN_SDK_SCOPES)
        self.certificate.assert_not_called()
        self.key_project.assert_not_called()
        credential, options = self.initialize_app.call_args.args
        self.assertIsInstance(credential, core_firebase.ImpersonatedServiceAccountCredential)
        self.assertEqual(options, {"projectId": STAGING_TEST_PROJECT})
        self.assertEqual(core_firebase.initialized_config(), STAGING_CONFIG)
        self.assertEqual(core_firebase.credential_service_account_email(), IMPERSONATED_TEST_ACCOUNT)
        self.check(VALID_STAGING_ENV)

    def test_a_target_in_another_project_is_refused_before_any_credential_is_created(self):
        for project in (PRODUCTION_PROJECT, "route2unikl-other-test", "demo-route2unikl"):
            with self.subTest(project):
                self.reset_firebase()
                self.staging_identity.return_value = impersonated_identity(
                    f"staging-runtime@{project}.iam.gserviceaccount.com", project)
                self.assert_config_error(core_firebase.initialize_firebase, VALID_STAGING_ENV)
                self.loader.assert_not_called()
                self.initialize_app.assert_not_called()
                self.assertIsNone(core_firebase.initialized_config())

    def test_a_loaded_credential_that_differs_from_the_file_is_refused_and_creates_no_app(self):
        from google.oauth2 import credentials as user_credentials
        cases = {
            "another service account": fake_impersonated(f"other@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com"),
            "a foreign quota project": fake_impersonated(IMPERSONATED_TEST_ACCOUNT, quota_project=PRODUCTION_PROJECT),
            "not impersonated (a user credential)": mock.MagicMock(spec=user_credentials.Credentials),
        }
        for label, loaded in cases.items():
            with self.subTest(label):
                self.reset_firebase()
                self.loader.return_value = loaded
                self.assert_config_error(core_firebase.initialize_firebase, VALID_STAGING_ENV)
                self.initialize_app.assert_not_called()
                self.assertIsNone(core_firebase.initialized_config())

    def test_production_never_reads_a_staging_credential_identity(self):
        self.reset_firebase()
        self.initialize(PRODUCTION_ENV)
        self.staging_identity.assert_not_called()
        self.loader.assert_not_called()
        self.certificate.assert_called_once()
        self.assertIsNone(core_firebase.credential_service_account_email(SimpleNamespace(
            credential=core_firebase.EmulatorCredential())))


class StagingCredentialReaderTests(unittest.TestCase):
    """The real staging-credential reader on synthetic files outside the repository (blocked elsewhere)."""

    def setUp(self):
        self.reader = isolation._real["read_staging_credential_identity"]
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def write(self, content):
        path = Path(self.folder.name) / "synthetic-adc.json"
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    @staticmethod
    def impersonated(email=f"staging-migrator@route2unikl-staging.iam.gserviceaccount.com", **extra):
        return {"type": "impersonated_service_account", "delegates": [],
                "service_account_impersonation_url": "https://iamcredentials.googleapis.com/v1/projects/-/"
                                                     f"serviceAccounts/{email}:generateAccessToken",
                "source_credentials": {"type": "authorized_user", "refresh_token": SENTINEL,
                                       "client_secret": SENTINEL, "account": SENTINEL}, **extra}

    def test_the_real_reader_is_blocked_in_tests(self):
        with self.assertRaises(isolation.IsolationError):
            core_firebase.read_staging_credential_identity(Path(OUTSIDE_KEY_PATH))

    def test_reads_the_impersonation_target_and_its_project(self):
        identity = self.reader(self.write(self.impersonated()))
        self.assertEqual(identity, core_firebase.StagingCredentialIdentity(
            core_firebase.IMPERSONATED_FILE_TYPE, "route2unikl-staging",
            "staging-migrator@route2unikl-staging.iam.gserviceaccount.com"))
        self.assertEqual(self.reader(self.write(self.impersonated(quota_project_id="route2unikl-staging"))).project_id,
                         "route2unikl-staging")

    def test_a_key_file_is_delegated_to_the_unchanged_key_reader(self):
        real_key_reader = isolation._real["read_service_account_project_id"]
        path = self.write({"type": "service_account", "project_id": "route2unikl-staging", "private_key": SENTINEL})
        with mock.patch("core.firebase.read_service_account_project_id", side_effect=real_key_reader):
            self.assertEqual(self.reader(path), core_firebase.StagingCredentialIdentity(
                core_firebase.KEY_FILE_TYPE, "route2unikl-staging", None))

    def test_unsafe_or_invalid_files_are_refused_without_echoing_their_contents(self):
        url = "https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/"
        cases = {
            "not JSON": SENTINEL,
            "a user credential": {"type": "authorized_user", "refresh_token": SENTINEL},
            "external account": {"type": "external_account", "audience": SENTINEL},
            "a delegation chain": self.impersonated(delegates=[f"x@{SENTINEL}.iam.gserviceaccount.com"]),
            "a foreign quota project": self.impersonated(quota_project_id="route2unikl"),
            "another host": {**self.impersonated(), "service_account_impersonation_url":
                             "https://example.test/v1/projects/-/serviceAccounts/a@route2unikl-staging.iam."
                             "gserviceaccount.com:generateAccessToken"},
            "not a service account": {**self.impersonated(), "service_account_impersonation_url":
                                      f"{url}someone@example.test:generateAccessToken"},
            "another method": {**self.impersonated(), "service_account_impersonation_url":
                               f"{url}a@route2unikl-staging.iam.gserviceaccount.com:signBlob"},
            "no URL": {"type": "impersonated_service_account", "source_credentials": {"refresh_token": SENTINEL}},
        }
        for label, content in cases.items():
            with self.subTest(label):
                path = self.write(content)
                with self.assertRaises(core_firebase.FirebaseConfigError) as ctx:
                    self.reader(path)
                self.assertNotIn(SENTINEL, str(ctx.exception))
                self.assertNotIn(str(path), str(ctx.exception))

    def test_production_still_refuses_an_impersonated_credential_file(self):
        real_key_reader = isolation._real["read_service_account_project_id"]
        with self.assertRaises(core_firebase.FirebaseConfigError) as ctx:
            real_key_reader(self.write(self.impersonated(
                email="runtime@route2unikl.iam.gserviceaccount.com")))
        self.assertIn("not a service-account key", str(ctx.exception))


class ImpersonatedNonEmulatorVerifierTests(NonEmulatorVerifierTests):
    """The same real verifier behind an impersonated staging credential (no key; nothing reaches Google)."""

    @staticmethod
    def staging_identity():
        return impersonated_identity()



# =====================================================================================================
# M6-3D: hosted staging with the platform's ATTACHED service account (no key, no credential file). The metadata
# server is mocked (the real reader is blocked by tests/isolation.py); the credential object is real but never
# refreshed (no token request).
# =====================================================================================================
RUNTIME_ACCOUNT = f"staging-runtime@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com"


def attached_env(**changes):
    env = staging_env(ROUTE2UNIKL_SERVICE_ACCOUNT_PATH=None, ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE="attached",
                      ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=RUNTIME_ACCOUNT)
    for name, value in changes.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env


class AttachedRuntimeIdentityTests(FirebaseTestBase):
    def setUp(self):
        super().setUp()
        self.metadata_values = {"project/project-id": STAGING_TEST_PROJECT,
                                "instance/service-accounts/default/email": RUNTIME_ACCOUNT}
        self.metadata = self.patch("core.firebase._read_metadata",
                                   side_effect=lambda path: self.metadata_values[path])

    def test_the_attached_identity_is_verified_then_used_without_any_file(self):
        self.assertIs(self.initialize(attached_env()), mock.sentinel.db)
        self.assertEqual(sorted(c.args[0] for c in self.metadata.call_args_list),
                         ["instance/service-accounts/default/email", "project/project-id"])
        credential, options = self.initialize_app.call_args.args
        self.assertIsInstance(credential, core_firebase.AttachedServiceAccountCredential)
        from google.auth import compute_engine
        self.assertIsInstance(credential.get_credential(), compute_engine.Credentials)
        self.assertEqual(credential.get_credential().service_account_email, "default",
                         "tokens for the verified default account only; never a key or another source")
        self.assertEqual(credential.service_account_email, RUNTIME_ACCOUNT)
        self.assertEqual(options, {"projectId": STAGING_TEST_PROJECT})
        for loader in (self.staging_identity, self.key_project, self.certificate):
            loader.assert_not_called()
        self.assertEqual(core_firebase.initialized_config(), STAGING_CONFIG)
        self.assertEqual(core_firebase.credential_service_account_email(), RUNTIME_ACCOUNT)
        self.check(attached_env())
        self.assertEqual(self.metadata.call_count, 2, "per-request checks never call the metadata server")

    def test_a_runtime_in_another_project_or_with_another_identity_is_refused(self):
        for path, value in (("project/project-id", PRODUCTION_PROJECT),
                            ("project/project-id", "route2unikl-other-test"),
                            ("instance/service-accounts/default/email",
                             f"staging-migrator@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com"),
                            ("instance/service-accounts/default/email",
                             f"{STAGING_TEST_PROJECT}@appspot.gserviceaccount.com")):
            with self.subTest(path=path, value=value):
                self.reset_firebase()
                original = dict(self.metadata_values)
                self.metadata_values[path] = value
                try:
                    message = self.assert_config_error(core_firebase.initialize_firebase, attached_env())
                finally:
                    self.metadata_values.update(original)
                self.assertNotIn(value, message)
                self.initialize_app.assert_not_called()
                self.assertIsNone(core_firebase.initialized_config())

    def test_an_unreachable_metadata_server_is_refused_without_fallback(self):
        self.metadata.side_effect = core_firebase.FirebaseConfigError("The runtime metadata server is unreachable.")
        self.assert_config_error(core_firebase.initialize_firebase, attached_env())
        self.initialize_app.assert_not_called()
        self.certificate.assert_not_called()
        self.staging_identity.assert_not_called()

    def test_unsafe_attached_configurations_are_refused_before_any_metadata_request(self):
        cases = {
            "no runtime account": attached_env(ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=None),
            "not an email": attached_env(ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=SENTINEL),
            "another project": attached_env(
                ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT="staging-runtime@route2unikl.iam.gserviceaccount.com"),
            "the migrator": attached_env(
                ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=f"staging-migrator@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com"),
            "the inspector": attached_env(
                ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=f"staging-inspector@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com"),
            "a credential file as well": attached_env(ROUTE2UNIKL_SERVICE_ACCOUNT_PATH=OUTSIDE_KEY_PATH),
            "unknown source": attached_env(ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE="metadata"),
            "application default credentials": attached_env(GOOGLE_APPLICATION_CREDENTIALS=SENTINEL),
            "emulator settings": attached_env(FIRESTORE_EMULATOR_HOST="127.0.0.1:8080"),
            "a conflicting Google project": attached_env(GOOGLE_CLOUD_PROJECT=PRODUCTION_PROJECT),
        }
        for label, env in cases.items():
            with self.subTest(label):
                self.reset_firebase()
                self.assert_refused(env)
                self.metadata.assert_not_called()

    def test_production_and_emulator_refuse_the_hosted_identity_settings(self):
        for name, value in (("ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE", "attached"),
                            ("ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT", RUNTIME_ACCOUNT)):
            for env in (PRODUCTION_ENV, VALID_EMULATOR_ENV):
                with self.subTest(name=name, mode=env["ROUTE2UNIKL_FIREBASE_MODE"]):
                    self.reset_firebase()
                    self.assert_refused({**env, name: value})
                    self.metadata.assert_not_called()

    def test_the_file_based_staging_path_is_unchanged(self):
        self.key_project.return_value = STAGING_TEST_PROJECT
        self.service_account.project_id = STAGING_TEST_PROJECT
        self.assertIs(self.initialize(staging_env(ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE="file")), mock.sentinel.db)
        self.metadata.assert_not_called()
        self.staging_identity.assert_called_once()



class PinnedFileIdentityTests(FirebaseTestBase):
    """M6-3F: with a credential FILE the runtime identity can be pinned (and must be in local staging): the impersonated
    file must target exactly that account; a key file (no impersonation target) or another account is refused."""

    def setUp(self):
        super().setUp()
        self.staging_identity.side_effect = None
        self.staging_identity.return_value = impersonated_identity(RUNTIME_ACCOUNT)
        self.patch("core.firebase._load_impersonated_credentials", return_value=fake_impersonated(RUNTIME_ACCOUNT))
        self.pinned = staging_env(ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=RUNTIME_ACCOUNT)

    def test_a_file_impersonating_exactly_the_pinned_account_initialises(self):
        self.assertIs(self.initialize(self.pinned), mock.sentinel.db)
        self.assertIs(self.initialize({**self.pinned, "ROUTE2UNIKL_LOCAL_STAGING": "enabled"}), mock.sentinel.db)

    def test_another_account_a_key_file_or_a_tool_identity_is_refused(self):
        for identity in (impersonated_identity(f"staging-migrator@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com"),
                         core_firebase.StagingCredentialIdentity(core_firebase.KEY_FILE_TYPE, STAGING_TEST_PROJECT, None)):
            with self.subTest(identity=identity):
                self.reset_firebase()
                self.staging_identity.return_value = identity
                self.assert_config_error(core_firebase.initialize_firebase, self.pinned)
                self.initialize_app.assert_not_called()
        for account in (f"staging-migrator@{STAGING_TEST_PROJECT}.iam.gserviceaccount.com", "not-an-email"):
            with self.subTest(account=account):
                self.reset_firebase()
                self.assert_refused(staging_env(ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT=account))

    def test_local_staging_requires_the_pin(self):
        self.reset_firebase()
        self.assert_refused(staging_env(ROUTE2UNIKL_LOCAL_STAGING="enabled"))


class MetadataReaderTests(unittest.TestCase):
    """The real metadata reader with a fake opener (no network): header required, failures refused."""

    def setUp(self):
        self.reader = isolation._real["read_metadata"]

    def opener(self, body=b"value", header="Google", error=None):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.headers = {"Metadata-Flavor": header} if header else {}
        response.read.return_value = body
        opener = mock.Mock()
        opener.open.side_effect = error or (lambda request, timeout: response)
        return opener

    def test_the_real_reader_is_blocked_in_tests(self):
        with self.assertRaises(isolation.IsolationError):
            core_firebase._read_metadata("project/project-id")

    def test_reads_with_the_metadata_header_and_no_proxy(self):
        opener = self.opener(b"route2unikl-unit-test\n")
        with mock.patch("urllib.request.build_opener", return_value=opener) as build:
            self.assertEqual(self.reader("project/project-id"), "route2unikl-unit-test")
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, "http://metadata.google.internal/computeMetadata/v1/project/project-id")
        self.assertEqual(request.get_header("Metadata-flavor"), "Google")
        self.assertEqual(build.call_args.args[0].proxies, {}, "environment proxies are ignored")

    def test_a_missing_header_or_an_unreachable_server_is_refused(self):
        for opener in (self.opener(header=None), self.opener(error=OSError("no route"))):
            with self.subTest(opener=opener), mock.patch("urllib.request.build_opener", return_value=opener):
                with self.assertRaises(core_firebase.FirebaseConfigError):
                    self.reader("instance/service-accounts/default/email")


if __name__ == "__main__":
    unittest.main()
