# backend/core/firebase.py
"""
Firebase Admin SDK initialization in one of three explicit modes, selected by
ROUTE2UNIKL_FIREBASE_MODE (M3D-0A: staging added; production identity enforced). The variable is REQUIRED
(M3D-0A.2): a missing, empty, whitespace-only or unknown value is refused before anything else happens, so
nothing is ever initialized by default.

- production (ROUTE2UNIKL_FIREBASE_MODE=production): loads backend/serviceAccountKey.json
  and connects to the real Firebase project, which must be exactly
  PRODUCTION_PROJECT_ID (route2unikl). It refuses to start while any emulator
  setting is present: the Admin SDK reads FIREBASE_AUTH_EMULATOR_HOST and
  FIRESTORE_EMULATOR_HOST by itself, and with FIREBASE_AUTH_EMULATOR_HOST set it
  no longer checks ID-token signatures. It also refuses the staging-only settings.

- staging (a separate, real Firebase project with fictional accounts; no staging
  project exists yet): requires ROUTE2UNIKL_STAGING_PROJECT_ID, which must be a
  well-formed project ID that is neither route2unikl nor a demo- project, and
  ROUTE2UNIKL_SERVICE_ACCOUNT_PATH, an absolute path to the staging credential file that
  resolves OUTSIDE this Git repository: a service-account key of the staging project, or (M6-3C) an
  impersonated-service-account credential file (gcloud auth application-default login
  --impersonate-service-account) whose target service account belongs to the staging project, with no
  delegation chain and no foreign quota project. Production accepts only its key.
  HOSTED staging (M6-3D): ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE=attached uses the service account ATTACHED to the
  hosting platform's runtime (Cloud Run), obtained ONLY from the platform metadata server (no key, no file, no
  google.auth.default() fallback chain); ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT names the exact expected
  identity, and the metadata server must report exactly that account and the staging project before any app is
  created. ROUTE2UNIKL_SERVICE_ACCOUNT_PATH must then be unset. A tool identity (…-inspector, …-migrator) is
  refused as a runtime identity. Production refuses these settings. It refuses every emulator setting,
  GOOGLE_APPLICATION_CREDENTIALS and a conflicting GOOGLE_CLOUD_PROJECT /
  GCLOUD_PROJECT. Staging enables no gated workflow by default: since M5-2 each one is
  enabled only when listed in ROUTE2UNIKL_STAGING_CAPABILITIES (core/environment_policy.py), a
  staging-only setting that emulator and production modes refuse.

- emulator (local development and tests only): never loads a service-account
  key or application-default credentials. Requires a demo- project ID
  (ROUTE2UNIKL_EMULATOR_PROJECT_ID) and loopback hosts for both the
  Authentication and Firestore emulators. It refuses the staging-only settings.

Project identity (production and staging): the expected project is known from the
configuration before anything is initialized. The key file's project_id is read
and compared with it BEFORE credentials.Certificate or firebase_admin.initialize_app
is called; a mismatch, or a key that cannot be read as a service-account key, is
refused. The running app's project is compared again after initialization. Only the
"type" and "project_id" fields of the key are examined; nothing from it is ever
logged, returned or put in an error message.

The first successful initialization records an immutable FirebaseConfig (mode,
project, emulator hosts, credential type) and the app it created. Later calls
to initialize_firebase() and check_runtime_configuration() accept only that
app, under an environment that still matches the record; the record is never
overwritten. A failed initialization records nothing and removes any app it
created.

Missing, malformed, conflicting or changed settings raise FirebaseConfigError.
There is no fallback from one mode to the other. Error messages name variables
only, never their values.
"""
import json
import os
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import firebase_admin
from firebase_admin import credentials, firestore
from google.auth.credentials import AnonymousCredentials

MODE_ENV = "ROUTE2UNIKL_FIREBASE_MODE"
EMULATOR_PROJECT_ENV = "ROUTE2UNIKL_EMULATOR_PROJECT_ID"
STAGING_PROJECT_ENV = "ROUTE2UNIKL_STAGING_PROJECT_ID"
SERVICE_ACCOUNT_PATH_ENV = "ROUTE2UNIKL_SERVICE_ACCOUNT_PATH"
STAGING_CAPABILITIES_ENV = "ROUTE2UNIKL_STAGING_CAPABILITIES"   # M5-2: core/environment_policy.py
# M6-3D: hosted staging runtime identity (the platform's attached service account; no key or credential file).
STAGING_CREDENTIAL_SOURCE_ENV = "ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE"     # 'file' (default) or 'attached'
STAGING_RUNTIME_ACCOUNT_ENV = "ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT"  # required with 'attached'
CREDENTIAL_SOURCE_FILE, CREDENTIAL_SOURCE_ATTACHED = "file", "attached"
# M6-3F: local development against the REAL staging project (the owner's machine): the only change is that the CORS
# allowlist must then name loopback origins (core/environment_policy.py). Staging + a local credential file only.
LOCAL_STAGING_ENV = "ROUTE2UNIKL_LOCAL_STAGING"
LOCAL_STAGING_VALUE = "enabled"
STAGING_ONLY_ENVS = (STAGING_PROJECT_ENV, SERVICE_ACCOUNT_PATH_ENV, STAGING_CAPABILITIES_ENV,
                     STAGING_CREDENTIAL_SOURCE_ENV, STAGING_RUNTIME_ACCOUNT_ENV, LOCAL_STAGING_ENV)
# M6-4 P0A (production FYP demonstration): an explicit production capability allowlist (core/environment_policy.py;
# structured_recommendations only) and LOCAL production (the owner's machine, local servers: the CORS allowlist must
# then name loopback origins). Both are production-only settings; emulator and staging modes refuse them. Local
# production is refused on a hosted runtime (its platform variables present).
PRODUCTION_CAPABILITIES_ENV = "ROUTE2UNIKL_PRODUCTION_CAPABILITIES"
LOCAL_PRODUCTION_ENV = "ROUTE2UNIKL_LOCAL_PRODUCTION"
LOCAL_PRODUCTION_VALUE = "enabled"
PRODUCTION_ONLY_ENVS = (PRODUCTION_CAPABILITIES_ENV, LOCAL_PRODUCTION_ENV)
HOSTED_RUNTIME_ENVS = ("K_SERVICE", "K_REVISION", "K_CONFIGURATION", "CLOUD_RUN_JOB", "FUNCTION_TARGET", "GAE_SERVICE")
AUTH_EMULATOR_ENV = "FIREBASE_AUTH_EMULATOR_HOST"
FIRESTORE_EMULATOR_ENV = "FIRESTORE_EMULATOR_HOST"
EMULATOR_HOST_ENVS = (AUTH_EMULATOR_ENV, FIRESTORE_EMULATOR_ENV)
GOOGLE_PROJECT_ENVS = ("GOOGLE_CLOUD_PROJECT", "GCLOUD_PROJECT")
GOOGLE_CREDENTIALS_ENV = "GOOGLE_APPLICATION_CREDENTIALS"

PRODUCTION_MODE = "production"
STAGING_MODE = "staging"
EMULATOR_MODE = "emulator"
MODES = (PRODUCTION_MODE, STAGING_MODE, EMULATOR_MODE)
SERVICE_ACCOUNT_CREDENTIAL = "service_account"   # an explicit service-account identity (key or impersonated)
EMULATOR_CREDENTIAL = "emulator"
# Credential file types (the JSON "type" field). Production: the key only. Staging: either (M6-3C).
KEY_FILE_TYPE = "service_account"
IMPERSONATED_FILE_TYPE = "impersonated_service_account"
# The scopes the Firebase Admin SDK requests for its own credentials (firebase_admin.credentials).
ADMIN_SDK_SCOPES = (
    "https://www.googleapis.com/auth/cloud-platform",
    "https://www.googleapis.com/auth/datastore",
    "https://www.googleapis.com/auth/devstorage.read_write",
    "https://www.googleapis.com/auth/firebase",
    "https://www.googleapis.com/auth/identitytoolkit",
    "https://www.googleapis.com/auth/userinfo.email",
)
_SERVICE_ACCOUNT_EMAIL = re.compile(
    r"([a-z][a-z0-9-]{4,28}[a-z0-9])@([a-z][a-z0-9-]{4,28}[a-z0-9])\.iam\.gserviceaccount\.com")
# Identities of the data tools (read-only inspection, migration): never a backend runtime identity.
_TOOL_IDENTITY = re.compile(r".*-(inspector|migrator)")
METADATA_HOST = "metadata.google.internal"
METADATA_TIMEOUT_SECONDS = 3
_IMPERSONATION_URL = re.compile(
    r"https://iamcredentials\.googleapis\.com/v1/projects/-/serviceAccounts/"
    r"([a-z][a-z0-9-]{4,28}[a-z0-9])@([a-z][a-z0-9-]{4,28}[a-z0-9])\.iam\.gserviceaccount\.com:generateAccessToken")

# The one real production project. Production mode accepts no other.
PRODUCTION_PROJECT_ID = "route2unikl"
BACKEND_DIR = Path(__file__).resolve().parent.parent
REPOSITORY_DIR = BACKEND_DIR.parent
# The production key's location (unchanged; ignored by Git). Staging keys must live outside the repository.
PRODUCTION_SERVICE_ACCOUNT_PATH = BACKEND_DIR / "serviceAccountKey.json"

_DEMO_PROJECT_ID = re.compile(r"demo-[a-z0-9][a-z0-9-]{0,24}")
# Google Cloud project ID format: 6-30 characters, lowercase letters, digits and hyphens, starting with a letter
# and not ending with a hyphen.
_PROJECT_ID = re.compile(r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
_LOOPBACK_HOST_PORT = re.compile(r"(?:127\.0\.0\.1|localhost|\[::1\]):([0-9]{1,5})")


class FirebaseConfigError(RuntimeError):
    """The Firebase configuration is missing, malformed, conflicting or has changed."""


class EmulatorCredential(credentials.Base):
    """Anonymous credential for the local emulators. Never reads a key file."""

    def get_credential(self):
        return AnonymousCredentials()


@dataclass(frozen=True)
class StagingCredentialIdentity:
    """What a staging credential file claims to be, read before any credential object exists (no secret)."""
    file_type: str                      # KEY_FILE_TYPE or IMPERSONATED_FILE_TYPE
    project_id: str
    service_account_email: Optional[str]  # the impersonation target (None for a key: its project is what is checked)


def _load_impersonated_credentials(path: str, scopes):
    """google-auth loader for an impersonated credential file (a seam: blocked in tests by tests/isolation.py)."""
    import google.auth
    credentials_object, _ = google.auth.load_credentials_from_file(path, scopes=list(scopes))
    return credentials_object


class ImpersonatedServiceAccountCredential(credentials.Base):
    """Firebase Admin SDK credential for an impersonated staging service account (M6-3C; no key file).

    The google-auth object is created from the named file only (never Application Default Credentials) and must
    impersonate exactly `service_account_email`; tokens are minted by Google's IAM Credentials API on use.
    """

    def __init__(self, path: str, service_account_email: str, project_id: str):
        from google.auth import impersonated_credentials
        loaded = _load_impersonated_credentials(path, ADMIN_SDK_SCOPES)
        if not isinstance(loaded, impersonated_credentials.Credentials):
            raise FirebaseConfigError("The staging credential file is not an impersonated service-account credential.")
        if getattr(loaded, "service_account_email", None) != service_account_email:
            raise FirebaseConfigError("The staging credential impersonates an unexpected service account.")
        if getattr(loaded, "quota_project_id", None) not in (None, project_id):
            raise FirebaseConfigError("The staging credential names another quota project.")
        self._credential = loaded
        self.project_id = project_id
        self.service_account_email = service_account_email

    def get_credential(self):
        return self._credential


def _read_metadata(path: str) -> str:
    """One value from the hosting platform's metadata server (a seam: blocked in tests by tests/isolation.py).

    Plain HTTP to the link-local metadata host with the required header, NO proxy (environment proxies are ignored),
    a short timeout and no retry. Raises FirebaseConfigError when unreachable (e.g. not running on Google Cloud).
    """
    import urllib.request
    request = urllib.request.Request(f"http://{METADATA_HOST}/computeMetadata/v1/{path}",
                                     headers={"Metadata-Flavor": "Google"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=METADATA_TIMEOUT_SECONDS) as response:
            if response.headers.get("Metadata-Flavor") != "Google":
                raise FirebaseConfigError("The runtime metadata server answered without its identifying header.")
            return response.read(4096).decode("utf-8").strip()
    except FirebaseConfigError:
        raise
    except Exception:
        raise FirebaseConfigError(
            "The runtime metadata server is unreachable: attached credentials work only on the hosting platform.") \
            from None


class AttachedServiceAccountCredential(credentials.Base):
    """Firebase Admin SDK credential for the service account ATTACHED to the hosting runtime (M6-3D; no key).

    Tokens come only from the platform metadata server (google.auth.compute_engine) for the instance's 'default'
    account, which _create_app has just verified to be exactly the expected account (the attached account cannot change
    within a running instance); Application Default Credentials' other sources (key files, gcloud logins) are never
    consulted. 'default' is the alias every Google Cloud runtime's metadata server serves.
    """

    def __init__(self, service_account_email: str, project_id: str):
        from google.auth import compute_engine
        self._credential = compute_engine.Credentials(service_account_email="default")
        self.project_id = project_id
        self.service_account_email = service_account_email

    def get_credential(self):
        return self._credential


@dataclass(frozen=True)
class FirebaseConfig:
    """The Firebase configuration of this process (immutable)."""
    mode: str
    project_id: Optional[str]
    auth_emulator_host: Optional[str]
    firestore_emulator_host: Optional[str]
    credential: str


# Recorded by the first successful initialize_firebase(); never overwritten.
_lock = threading.RLock()
_initialized_config: Optional[FirebaseConfig] = None
_initialized_app = None


def is_demo_project_id(value) -> bool:
    return isinstance(value, str) and _DEMO_PROJECT_ID.fullmatch(value) is not None


def is_loopback_host_port(value) -> bool:
    match = _LOOPBACK_HOST_PORT.fullmatch(value) if isinstance(value, str) else None
    return match is not None and 1 <= int(match.group(1)) <= 65535


def is_project_id(value) -> bool:
    return isinstance(value, str) and _PROJECT_ID.fullmatch(value) is not None


def firebase_mode() -> str:
    """Return the explicitly configured mode (M3D-0A.2: there is no default).

    A missing, empty or whitespace-only value is refused, and so is anything other than exactly one of MODES
    (no trimming or case folding): nothing falls back to production, staging or emulator mode.
    """
    mode = os.environ.get(MODE_ENV)
    if mode is None or not mode.strip():
        raise FirebaseConfigError(
            f"{MODE_ENV} must be set explicitly to '{PRODUCTION_MODE}', '{STAGING_MODE}' or '{EMULATOR_MODE}'.")
    if mode in MODES:
        return mode
    raise FirebaseConfigError(
        f"{MODE_ENV} must be '{PRODUCTION_MODE}', '{STAGING_MODE}' or '{EMULATOR_MODE}'.")


def _refuse_present(names, mode: str, hint: str) -> None:
    present = [name for name in names if name in os.environ]
    if present:
        raise FirebaseConfigError(
            f"{mode.capitalize()} Firebase mode refuses to start while these settings are present: "
            f"{', '.join(present)}. {hint}")


def emulator_project_id() -> str:
    """Validate the complete emulator environment and return its demo- project ID."""
    project_id = os.environ.get(EMULATOR_PROJECT_ENV)
    if not is_demo_project_id(project_id):
        raise FirebaseConfigError(
            f"{EMULATOR_PROJECT_ENV} must be a demo- project ID, for example demo-route2unikl.")
    for name in EMULATOR_HOST_ENVS:
        if not is_loopback_host_port(os.environ.get(name)):
            raise FirebaseConfigError(
                f"{name} must be a loopback host and port, for example 127.0.0.1:9099.")
    if GOOGLE_CREDENTIALS_ENV in os.environ:
        raise FirebaseConfigError(f"{GOOGLE_CREDENTIALS_ENV} must not be set in emulator mode.")
    for name in GOOGLE_PROJECT_ENVS:
        if name in os.environ and os.environ[name] != project_id:
            raise FirebaseConfigError(f"{name} conflicts with {EMULATOR_PROJECT_ENV}.")
    _refuse_present(STAGING_ONLY_ENVS, EMULATOR_MODE, "They are used only in staging mode.")
    _refuse_present(PRODUCTION_ONLY_ENVS, EMULATOR_MODE, "They are used only in production mode.")
    return project_id


def _validate_local_production() -> None:
    """ROUTE2UNIKL_LOCAL_PRODUCTION (production mode only): exactly 'enabled', and never on a hosted runtime."""
    if LOCAL_PRODUCTION_ENV not in os.environ:
        return
    if os.environ[LOCAL_PRODUCTION_ENV] != LOCAL_PRODUCTION_VALUE:
        raise FirebaseConfigError(f"{LOCAL_PRODUCTION_ENV} must be exactly '{LOCAL_PRODUCTION_VALUE}' when set.")
    hosted = [name for name in HOSTED_RUNTIME_ENVS if name in os.environ]
    if hosted:
        raise FirebaseConfigError(
            f"{LOCAL_PRODUCTION_ENV} is for a backend on the owner's machine, never a hosted runtime "
            f"({', '.join(hosted)} present).")


def local_production_enabled() -> bool:
    """True only for a valid local production configuration (production mode, exact value, not hosted)."""
    try:
        if firebase_mode() != PRODUCTION_MODE:
            return False
        _environment_config()
        return os.environ.get(LOCAL_PRODUCTION_ENV) == LOCAL_PRODUCTION_VALUE
    except FirebaseConfigError:
        return False


def _refuse_emulator_settings_in_production():
    present = [name for name in (*EMULATOR_HOST_ENVS, EMULATOR_PROJECT_ENV) if name in os.environ]
    if present:
        raise FirebaseConfigError(
            "Production Firebase mode refuses to start while emulator settings are present: "
            f"{', '.join(present)}. Unset them, or set {MODE_ENV}={EMULATOR_MODE} for the local emulators.")


def _refuse_conflicting_google_project(project_id: str, source: str) -> None:
    for name in GOOGLE_PROJECT_ENVS:
        if name in os.environ and os.environ[name] != project_id:
            raise FirebaseConfigError(f"{name} conflicts with {source}.")


def staging_project_id() -> str:
    """Validate the staging environment (except the key file itself) and return its project ID."""
    _refuse_present((*EMULATOR_HOST_ENVS, EMULATOR_PROJECT_ENV), STAGING_MODE,
                    f"Unset them, or set {MODE_ENV}={EMULATOR_MODE} for the local emulators.")
    if GOOGLE_CREDENTIALS_ENV in os.environ:
        raise FirebaseConfigError(f"{GOOGLE_CREDENTIALS_ENV} must not be set in staging mode.")
    project_id = os.environ.get(STAGING_PROJECT_ENV)
    if not is_project_id(project_id):
        raise FirebaseConfigError(f"{STAGING_PROJECT_ENV} must be a valid Firebase project ID.")
    if project_id == PRODUCTION_PROJECT_ID:
        raise FirebaseConfigError(f"{STAGING_PROJECT_ENV} must not be the production project.")
    if project_id.startswith("demo-"):
        raise FirebaseConfigError(f"{STAGING_PROJECT_ENV} must not be a demo- (emulator) project.")
    _refuse_conflicting_google_project(project_id, STAGING_PROJECT_ENV)
    _refuse_present(PRODUCTION_ONLY_ENVS, STAGING_MODE, "They are used only in production mode.")
    if staging_credential_source() == CREDENTIAL_SOURCE_ATTACHED:
        if LOCAL_STAGING_ENV in os.environ:
            raise FirebaseConfigError(
                f"{LOCAL_STAGING_ENV} is for a local backend with a credential file, never a hosted (attached) one.")
        staging_runtime_service_account(project_id)
    else:
        staging_service_account_path()  # the path must be valid too; the key itself is checked before use
        if STAGING_RUNTIME_ACCOUNT_ENV in os.environ:
            _expected_runtime_account(project_id)
    if LOCAL_STAGING_ENV in os.environ:
        if os.environ[LOCAL_STAGING_ENV] != LOCAL_STAGING_VALUE:
            raise FirebaseConfigError(f"{LOCAL_STAGING_ENV} must be exactly '{LOCAL_STAGING_VALUE}' when set.")
        if STAGING_RUNTIME_ACCOUNT_ENV not in os.environ:
            raise FirebaseConfigError(
                f"{LOCAL_STAGING_ENV} needs {STAGING_RUNTIME_ACCOUNT_ENV} (the exact runtime identity of the credential file).")
    return project_id


def local_staging_enabled() -> bool:
    """True only for a valid local staging configuration (staging mode, credential file, exact value)."""
    try:
        return (firebase_mode() == STAGING_MODE and staging_project_id() is not None
                and os.environ.get(LOCAL_STAGING_ENV) == LOCAL_STAGING_VALUE)
    except FirebaseConfigError:
        return False


def staging_credential_source() -> str:
    """'file' (default: a key or impersonated file at ROUTE2UNIKL_SERVICE_ACCOUNT_PATH) or 'attached' (M6-3D)."""
    value = os.environ.get(STAGING_CREDENTIAL_SOURCE_ENV)
    if value is None:
        return CREDENTIAL_SOURCE_FILE
    if value not in (CREDENTIAL_SOURCE_FILE, CREDENTIAL_SOURCE_ATTACHED):
        raise FirebaseConfigError(
            f"{STAGING_CREDENTIAL_SOURCE_ENV} must be '{CREDENTIAL_SOURCE_FILE}' or '{CREDENTIAL_SOURCE_ATTACHED}'.")
    return value


def staging_runtime_service_account(project_id: str) -> str:
    """The expected attached runtime identity: a service account of the staging project, never a tool identity."""
    if SERVICE_ACCOUNT_PATH_ENV in os.environ:
        raise FirebaseConfigError(
            f"{SERVICE_ACCOUNT_PATH_ENV} must not be set with {STAGING_CREDENTIAL_SOURCE_ENV}={CREDENTIAL_SOURCE_ATTACHED}.")
    return _expected_runtime_account(project_id)


def _expected_runtime_account(project_id: str) -> str:
    """ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT: a service account of the staging project, never a tool identity.
    Required for the attached identity and for local staging; optional (but then enforced) for a credential file."""
    email = os.environ.get(STAGING_RUNTIME_ACCOUNT_ENV)
    match = _SERVICE_ACCOUNT_EMAIL.fullmatch(email) if isinstance(email, str) else None
    if match is None:
        raise FirebaseConfigError(f"{STAGING_RUNTIME_ACCOUNT_ENV} must be a service-account email address.")
    if match.group(2) != project_id:
        raise FirebaseConfigError(f"{STAGING_RUNTIME_ACCOUNT_ENV} must belong to {STAGING_PROJECT_ENV}.")
    if _TOOL_IDENTITY.fullmatch(match.group(1)):
        raise FirebaseConfigError(
            f"{STAGING_RUNTIME_ACCOUNT_ENV} names a data-tool identity (inspector or migrator), not a runtime identity.")
    return email


def staging_service_account_path() -> Path:
    """The staging key path: absolute, and resolving outside this Git repository (no file access needed)."""
    value = os.environ.get(SERVICE_ACCOUNT_PATH_ENV)
    if not isinstance(value, str) or not value.strip():
        raise FirebaseConfigError(f"{SERVICE_ACCOUNT_PATH_ENV} must be set in staging mode.")
    path = Path(value)
    if not path.is_absolute():
        raise FirebaseConfigError(f"{SERVICE_ACCOUNT_PATH_ENV} must be an absolute path.")
    resolved = path.resolve()
    repository = REPOSITORY_DIR.resolve()
    if resolved == repository or repository in resolved.parents:
        raise FirebaseConfigError(
            f"{SERVICE_ACCOUNT_PATH_ENV} must point outside the Route2UniKL repository.")
    return resolved


def _environment_config() -> FirebaseConfig:
    """The configuration the current environment requires. Raises if the environment is invalid."""
    mode = firebase_mode()
    if mode == EMULATOR_MODE:
        project_id = emulator_project_id()
        return FirebaseConfig(EMULATOR_MODE, project_id, os.environ[AUTH_EMULATOR_ENV],
                              os.environ[FIRESTORE_EMULATOR_ENV], EMULATOR_CREDENTIAL)
    if mode == STAGING_MODE:
        return FirebaseConfig(STAGING_MODE, staging_project_id(), None, None, SERVICE_ACCOUNT_CREDENTIAL)
    _refuse_emulator_settings_in_production()
    _refuse_present(STAGING_ONLY_ENVS, PRODUCTION_MODE,
                    f"They are used only with {MODE_ENV}={STAGING_MODE}.")
    _refuse_conflicting_google_project(PRODUCTION_PROJECT_ID, "the production project")
    _validate_local_production()
    return FirebaseConfig(PRODUCTION_MODE, PRODUCTION_PROJECT_ID, None, None, SERVICE_ACCOUNT_CREDENTIAL)


def _service_account_path(mode: str) -> Path:
    return staging_service_account_path() if mode == STAGING_MODE else PRODUCTION_SERVICE_ACCOUNT_PATH


def read_service_account_project_id(path: Path) -> str:
    """The project_id of a service-account key file, read BEFORE any Firebase initialization.

    Only the "type" and "project_id" fields are examined; nothing from the file is logged, returned (except the
    project ID) or put into an error message, and the file's location is not echoed either.
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        raise FirebaseConfigError("The service-account key file was not found.") from None
    except (OSError, ValueError):
        raise FirebaseConfigError("The service-account key file could not be read as JSON.") from None
    if not isinstance(data, dict) or data.get("type") != "service_account":
        raise FirebaseConfigError("The service-account key file is not a service-account key.")
    project_id = data.get("project_id")
    if not is_project_id(project_id):
        raise FirebaseConfigError("The service-account key file has no valid project ID.")
    return project_id


def read_staging_credential_identity(path: Path) -> StagingCredentialIdentity:
    """The identity a staging credential file claims, read BEFORE any credential object or app exists (M6-3C).

    A service-account key: its project (read_service_account_project_id, unchanged). An impersonated
    service-account file: the target service account from the IAM Credentials URL, whose project is the project;
    a delegation chain or a foreign quota project is refused. Only "type", the impersonation URL, "delegates" and
    "quota_project_id" are examined; nothing (no token, no source identity) is logged or put into an error message.
    """
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        raise FirebaseConfigError("The staging credential file was not found.") from None
    except (OSError, ValueError):
        raise FirebaseConfigError("The staging credential file could not be read as JSON.") from None
    file_type = data.get("type") if isinstance(data, dict) else None
    if file_type == KEY_FILE_TYPE:
        return StagingCredentialIdentity(KEY_FILE_TYPE, read_service_account_project_id(path), None)
    if file_type != IMPERSONATED_FILE_TYPE:
        raise FirebaseConfigError(
            "The staging credential file is neither a service-account key nor an impersonated service account.")
    url = data.get("service_account_impersonation_url")
    match = _IMPERSONATION_URL.fullmatch(url) if isinstance(url, str) else None
    if match is None:
        raise FirebaseConfigError("The staging credential file does not name a valid service account to impersonate.")
    if data.get("delegates"):
        raise FirebaseConfigError("The staging credential file uses a delegation chain, which is not accepted.")
    project_id = match.group(2)
    if data.get("quota_project_id") not in (None, project_id):
        raise FirebaseConfigError("The staging credential file names another quota project.")
    return StagingCredentialIdentity(IMPERSONATED_FILE_TYPE, project_id,
                                     f"{match.group(1)}@{project_id}.iam.gserviceaccount.com")


def credential_service_account_email(app=None) -> Optional[str]:
    """The service account of the running (or given) app's explicit credential, or None (emulator / unknown)."""
    app = app if app is not None else _initialized_app
    credential = getattr(app, "credential", None)
    if credential is None or isinstance(credential, EmulatorCredential):
        return None
    email = getattr(credential, "service_account_email", None)
    return email if isinstance(email, str) and email else None


def _app_config(app, required: FirebaseConfig) -> FirebaseConfig:
    """The configuration of a running app, which must have the credential and project `required` asks for."""
    credential = EMULATOR_CREDENTIAL if isinstance(app.credential, EmulatorCredential) else SERVICE_ACCOUNT_CREDENTIAL
    if credential != required.credential:
        raise FirebaseConfigError("The Firebase app's credential does not match the configured mode.")
    try:
        project_id = app.project_id
    except Exception:
        project_id = None
    if not isinstance(project_id, str) or not project_id:
        raise FirebaseConfigError("The Firebase app's project cannot be determined.")
    if project_id != required.project_id:
        raise FirebaseConfigError("The Firebase app's project does not match the configuration.")
    return required


def _check_recorded_app(app, required: FirebaseConfig) -> None:
    """`app` must be the app this module created, under the recorded configuration."""
    if _initialized_config is None or app is not _initialized_app:
        raise FirebaseConfigError("The Firebase app was not initialized by this module.")
    if _app_config(app, required) != _initialized_config:
        raise FirebaseConfigError("The Firebase configuration changed after initialization.")


def _default_app():
    try:
        return firebase_admin.get_app()
    except ValueError:
        return None


def _create_app(required: FirebaseConfig):
    """Create the default app. The configuration is recorded only after everything has succeeded."""
    global _initialized_config, _initialized_app
    if _initialized_config is not None and required != _initialized_config:
        raise FirebaseConfigError(
            "The Firebase configuration differs from the one this process was initialized with.")

    if required.mode == EMULATOR_MODE:
        app = firebase_admin.initialize_app(EmulatorCredential(),
                                            {"projectId": required.project_id, "httpTimeout": 10})
    elif required.mode == STAGING_MODE and staging_credential_source() == CREDENTIAL_SOURCE_ATTACHED:
        # M6-3D: the hosting platform's attached identity, verified with the metadata server BEFORE any credential
        # object or app is created: exactly the expected account, in exactly the staging project.
        expected = staging_runtime_service_account(required.project_id)
        if _read_metadata("project/project-id") != required.project_id:
            raise FirebaseConfigError("The hosting runtime belongs to a different project than staging mode requires.")
        if _read_metadata("instance/service-accounts/default/email") != expected:
            raise FirebaseConfigError(
                f"The hosting runtime's service account is not {STAGING_RUNTIME_ACCOUNT_ENV}.")
        cred = AttachedServiceAccountCredential(expected, required.project_id)
        app = firebase_admin.initialize_app(cred, {"projectId": required.project_id})
    elif required.mode == STAGING_MODE:
        key_path = _service_account_path(required.mode)
        # Project identity is verified BEFORE any credential object or app is created (M3D-0A; M6-3C).
        identity = read_staging_credential_identity(key_path)
        if identity.project_id != required.project_id:
            raise FirebaseConfigError(
                "The staging credential belongs to a different Firebase project than staging mode requires.")
        # M6-3F: when the runtime identity is pinned (always in local staging), the file must impersonate exactly it.
        if STAGING_RUNTIME_ACCOUNT_ENV in os.environ and \
                identity.service_account_email != _expected_runtime_account(required.project_id):
            raise FirebaseConfigError(f"The staging credential file is not {STAGING_RUNTIME_ACCOUNT_ENV}.")
        if identity.file_type == IMPERSONATED_FILE_TYPE:
            cred = ImpersonatedServiceAccountCredential(str(key_path), identity.service_account_email,
                                                        required.project_id)
            app = firebase_admin.initialize_app(cred, {"projectId": required.project_id})
        else:
            cred = credentials.Certificate(str(key_path))
            app = firebase_admin.initialize_app(cred)
    else:
        key_path = _service_account_path(required.mode)
        # Project identity is verified BEFORE any credential object or app is created (M3D-0A).
        # Production accepts only its service-account key (never an impersonated or other credential file).
        if read_service_account_project_id(key_path) != required.project_id:
            raise FirebaseConfigError(
                f"The service-account key belongs to a different Firebase project than {required.mode} mode requires.")
        cred = credentials.Certificate(str(key_path))
        app = firebase_admin.initialize_app(cred)

    try:
        actual = _app_config(app, required)
        if _initialized_config is not None and actual != _initialized_config:
            raise FirebaseConfigError(
                "The Firebase configuration differs from the one this process was initialized with.")
        db = firestore.client()
    except Exception:
        # Leave no half-initialized app behind for a later call to trust.
        firebase_admin.delete_app(app)
        raise

    _initialized_app = app
    if _initialized_config is None:
        _initialized_config = actual
    return db


def initialize_firebase():
    """
    Initializes the Firebase app for the configured mode (see the module docstring),
    or validates the app this module already initialized.
    Returns the Firestore database client so we can save and read data.
    """
    with _lock:
        required = _environment_config()
        app = _default_app()
        if app is None:
            return _create_app(required)
        _check_recorded_app(app, required)
        return firestore.client()


def check_runtime_configuration() -> None:
    """Raise FirebaseConfigError unless the running Firebase app is the one this module
    initialized and the current environment still matches the recorded configuration.

    Call before trusting any Firebase result that depends on the environment, such as
    ID-token verification."""
    with _lock:
        if _initialized_config is None:
            raise FirebaseConfigError("Firebase has not been initialized by this module.")
        required = _environment_config()
        app = _default_app()
        if app is None:
            raise FirebaseConfigError("The Firebase app is not available.")
        _check_recorded_app(app, required)


def initialized_config() -> Optional[FirebaseConfig]:
    """The configuration recorded at the first successful initialization (read-only), or None."""
    return _initialized_config
