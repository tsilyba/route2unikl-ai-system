# backend/core/environment_policy.py
"""
Environment capability policy and CORS allowlist (M5-2). Decided from the explicitly configured Firebase mode
(core/firebase.firebase_mode(): emulator, staging or production; there is no default) and a few explicit settings.
Nothing here initialises Firebase except firebase_ready_for(), and no setting value is ever logged or returned in an
error message (variable names only).

Capabilities (one name per backend-managed workflow that is not available everywhere):

  structured_recommendations  GET /api/me/recommendations and GET /api/me/preparation-plan
  admin_catalogue_writes      admin programme, draft (including publication) and announcement writes
  account_actions             admin Disable / Enable / Delete and the incomplete-deletion list
  registration                trusted backend student registration (creates the account-access record)
  self_deletion               student self-service account deletion
  ocr_simulation              DEVELOPMENT TOOL: the fixed synthetic result-slip reading

Policy:
  emulator    every capability; structured_recommendations additionally needs
              ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled (unchanged since Student Batch 2).
  staging     NOTHING by default. A capability is on only when it is listed in ROUTE2UNIKL_STAGING_CAPABILITIES
              (comma-separated, exact names from STAGING_ALLOWED; an unknown or development-only name disables the
              whole list: fail closed), and structured_recommendations also needs the flag above. Development tools
              (ocr_simulation; the synthetic assessment provider and the OCR demonstration, which their services gate
              to emulator mode themselves) are never available in staging.
  production  NOTHING by default. M6-4 P0A (FYP demonstration): ROUTE2UNIKL_PRODUCTION_CAPABILITIES may list ONLY
              structured_recommendations (any other, unknown, empty or duplicated entry disables the whole list:
              fail closed), and it also needs ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS=enabled. Every other capability
              (catalogue writes, account actions, registration, self-deletion, development tools) stays off.
  invalid     NOTHING (a missing or invalid mode never enables anything).

ROUTE2UNIKL_STAGING_CAPABILITIES is a staging-only setting: core/firebase.py refuses to initialise emulator or
production mode while it is present.

CORS (ROUTE2UNIKL_CORS_ORIGINS, comma-separated exact origins; never a wildcard):
  emulator    optional; default http://localhost:5173 and http://127.0.0.1:5173 (the local workflow). When set,
              every origin must be http(s) on a loopback host with an explicit port.
  staging,    REQUIRED; every origin must be https://<host>[:port] with no path, query, fragment or credentials,
  production  and never a loopback host. Missing or any invalid origin -> no origin is allowed (fail closed).
  local       (ROUTE2UNIKL_LOCAL_STAGING=enabled in staging, M6-3F; ROUTE2UNIKL_LOCAL_PRODUCTION=enabled in production,
  staging /   M6-4 P0A; core/firebase.py refuses the latter on a hosted runtime) REQUIRED; every origin must be an exact
  production  loopback origin WITH a port (http(s)://127.0.0.1:<port>, http(s)://localhost:<port>); only the listed
              origins are allowed (no other port, no LAN or public host, never a wildcard).
"""
import os
import re
from typing import List, Optional, Tuple
from urllib.parse import urlsplit

from core import firebase as core_firebase

STAGING_CAPABILITIES_ENV = "ROUTE2UNIKL_STAGING_CAPABILITIES"
CORS_ORIGINS_ENV = "ROUTE2UNIKL_CORS_ORIGINS"
STRUCTURED_FLAG_ENV = "ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS"
STRUCTURED_FLAG_VALUE = "enabled"

STRUCTURED_RECOMMENDATIONS = "structured_recommendations"
ADMIN_CATALOGUE_WRITES = "admin_catalogue_writes"
ACCOUNT_ACTIONS = "account_actions"
REGISTRATION = "registration"
SELF_DELETION = "self_deletion"
OCR_SIMULATION = "ocr_simulation"

STAGING_ALLOWED = (STRUCTURED_RECOMMENDATIONS, ADMIN_CATALOGUE_WRITES, ACCOUNT_ACTIONS, REGISTRATION, SELF_DELETION)
PRODUCTION_CAPABILITIES_ENV = core_firebase.PRODUCTION_CAPABILITIES_ENV
PRODUCTION_ALLOWED = (STRUCTURED_RECOMMENDATIONS,)                  # M6-4 P0A: nothing else may be enabled in production
DEVELOPMENT_ONLY = (OCR_SIMULATION,)
CAPABILITIES = STAGING_ALLOWED + DEVELOPMENT_ONLY

DEFAULT_EMULATOR_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")
_LOOPBACK_HOSTS = ("localhost", "127.0.0.1", "[::1]", "::1")
_HOSTNAME = re.compile(r"^(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$")


class PolicyError(ValueError):
    """An invalid policy setting. Messages name variables, never their values."""


def _mode() -> Optional[str]:
    try:
        return core_firebase.firebase_mode()
    except core_firebase.FirebaseConfigError:
        return None


# ------------------------------------------------------------------------------------------------ capabilities
def staging_capabilities() -> frozenset:
    """The capabilities listed in ROUTE2UNIKL_STAGING_CAPABILITIES. Raises PolicyError for any unknown,
    development-only, empty or duplicated entry (the whole list is then refused)."""
    value = os.environ.get(STAGING_CAPABILITIES_ENV)
    if value is None or value == "":
        return frozenset()
    names = [part.strip() for part in value.split(",")]
    if any(not name for name in names):
        raise PolicyError(f"{STAGING_CAPABILITIES_ENV} contains an empty entry.")
    if len(set(names)) != len(names):
        raise PolicyError(f"{STAGING_CAPABILITIES_ENV} lists a capability more than once.")
    unknown = [name for name in names if name not in STAGING_ALLOWED]
    if unknown:
        raise PolicyError(f"{STAGING_CAPABILITIES_ENV} may list only: {', '.join(STAGING_ALLOWED)}.")
    return frozenset(names)


def production_capabilities() -> frozenset:
    """The capabilities listed in ROUTE2UNIKL_PRODUCTION_CAPABILITIES (M6-4 P0A). Only PRODUCTION_ALLOWED
    (structured_recommendations); any other, empty or duplicated entry raises PolicyError (the whole list is refused)."""
    value = os.environ.get(PRODUCTION_CAPABILITIES_ENV)
    if value is None or value == "":
        return frozenset()
    names = [part.strip() for part in value.split(",")]
    if any(not name for name in names):
        raise PolicyError(f"{PRODUCTION_CAPABILITIES_ENV} contains an empty entry.")
    if len(set(names)) != len(names):
        raise PolicyError(f"{PRODUCTION_CAPABILITIES_ENV} lists a capability more than once.")
    if any(name not in PRODUCTION_ALLOWED for name in names):
        raise PolicyError(f"{PRODUCTION_CAPABILITIES_ENV} may list only: {', '.join(PRODUCTION_ALLOWED)}.")
    return frozenset(names)


def capability_enabled(name: str) -> bool:
    """Whether a capability is available in the configured mode (environment only; Firebase is not touched)."""
    if name not in CAPABILITIES:
        return False
    mode = _mode()
    structured_flag = os.environ.get(STRUCTURED_FLAG_ENV) == STRUCTURED_FLAG_VALUE
    if mode == core_firebase.EMULATOR_MODE:
        return structured_flag if name == STRUCTURED_RECOMMENDATIONS else True
    if mode == core_firebase.STAGING_MODE:
        if name not in STAGING_ALLOWED:
            return False
        try:
            listed = name in staging_capabilities()
        except PolicyError:
            return False
        return listed and (structured_flag if name == STRUCTURED_RECOMMENDATIONS else True)
    if mode == core_firebase.PRODUCTION_MODE:
        if name not in PRODUCTION_ALLOWED:
            return False
        try:
            listed = name in production_capabilities()
        except PolicyError:
            return False
        return listed and structured_flag          # the only production capability is structured_recommendations
    return False          # invalid modes: nothing


def enabled_capabilities() -> Tuple[str, ...]:
    return tuple(name for name in CAPABILITIES if capability_enabled(name))


def firebase_ready_for(name: str) -> bool:
    """The capability is enabled AND Firebase is initialised in the configured mode, still matching its recorded
    configuration (so a request never runs against an app initialised for another mode)."""
    if not capability_enabled(name):
        return False
    try:
        core_firebase.initialize_firebase()
        core_firebase.check_runtime_configuration()
    except Exception:
        return False
    config = core_firebase.initialized_config()
    return config is not None and config.mode == _mode()


# ------------------------------------------------------------------------------------------------ CORS
def _origin(value: str, cloud: bool, label: str = "emulator mode") -> str:
    """The canonical origin, or PolicyError. Exact origins only: scheme://host[:port]."""
    if value == "*" or "*" in value:
        raise PolicyError(f"{CORS_ORIGINS_ENV} must not contain a wildcard.")
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password \
            or parts.path not in ("",) or parts.query or parts.fragment or value.endswith("/"):
        raise PolicyError(f"{CORS_ORIGINS_ENV} entries must be exact origins (scheme://host[:port]).")
    try:
        port = parts.port
    except ValueError:
        raise PolicyError(f"{CORS_ORIGINS_ENV} contains an invalid port.") from None
    host = parts.hostname.lower()
    loopback = host in _LOOPBACK_HOSTS
    if cloud:
        if parts.scheme != "https":
            raise PolicyError(f"{CORS_ORIGINS_ENV} must use https in staging and production.")
        if loopback or not _HOSTNAME.match(host):
            raise PolicyError(f"{CORS_ORIGINS_ENV} must name public hosts in staging and production.")
    elif not loopback or port is None:
        raise PolicyError(f"{CORS_ORIGINS_ENV} must name loopback origins with a port in {label}.")
    shown_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    return f"{parts.scheme}://{shown_host}" + (f":{port}" if port is not None else "")


def _parse_origins(value: str, cloud: bool, label: str = "emulator mode") -> Tuple[str, ...]:
    origins: List[str] = []
    for part in value.split(","):
        part = part.strip()
        if not part:
            raise PolicyError(f"{CORS_ORIGINS_ENV} contains an empty entry.")
        origin = _origin(part, cloud, label)
        if origin not in origins:
            origins.append(origin)
    return tuple(origins)


def cors_configuration() -> Tuple[Tuple[str, ...], List[str]]:
    """(allowed origins, problems). Any problem -> no origin is allowed."""
    mode = _mode()
    if mode is None:
        return (), ["The Firebase mode is not configured, so no browser origin is allowed."]
    value = os.environ.get(CORS_ORIGINS_ENV)
    cloud = mode != core_firebase.EMULATOR_MODE
    # M6-3F local staging / M6-4 P0A local production (real Firebase, local servers): loopback origins with a port
    # ONLY, still required. Hosted runtimes cannot enable local production (core/firebase.py).
    local_label = None
    if mode == core_firebase.STAGING_MODE and core_firebase.local_staging_enabled():
        local_label = "local staging"
    elif mode == core_firebase.PRODUCTION_MODE and core_firebase.local_production_enabled():
        local_label = "local production"
    if value is None or not value.strip():
        if cloud:
            return (), [f"{CORS_ORIGINS_ENV} is required in {mode} mode; no browser origin is allowed."]
        return DEFAULT_EMULATOR_ORIGINS, []
    try:
        if local_label:
            return _parse_origins(value, False, local_label), []
        return _parse_origins(value, cloud), []
    except PolicyError as exc:
        return (), [f"{exc} No browser origin is allowed."]


def cors_origins() -> Tuple[str, ...]:
    return cors_configuration()[0]


# ------------------------------------------------------------------------------------------------ startup report
def startup_report() -> List[str]:
    """Plain lines for the server log at startup: mode, enabled capabilities and configuration problems. No setting
    value, project ID, path or secret is included."""
    lines: List[str] = []
    mode = _mode()
    lines.append(f"Route2UniKL backend mode: {mode or 'NOT CONFIGURED (nothing is enabled)'}"
                 + (" (LOCAL STAGING: real staging Firebase, loopback browser origins only)"
                    if mode == core_firebase.STAGING_MODE and core_firebase.local_staging_enabled() else "")
                 + (" (LOCAL PRODUCTION: real production Firebase, loopback browser origins only)"
                    if mode == core_firebase.PRODUCTION_MODE and core_firebase.local_production_enabled() else ""))
    if mode == core_firebase.STAGING_MODE:
        try:
            staging_capabilities()
        except PolicyError as exc:
            lines.append(f"CONFIGURATION PROBLEM: {exc} No staging capability is enabled.")
    if mode == core_firebase.PRODUCTION_MODE:
        try:
            production_capabilities()
        except PolicyError as exc:
            lines.append(f"CONFIGURATION PROBLEM: {exc} No production capability is enabled.")
    origins, problems = cors_configuration()
    lines.append(f"Allowed browser origins: {len(origins)}")
    lines.extend(f"CONFIGURATION PROBLEM: {problem}" for problem in problems)
    enabled = enabled_capabilities()
    lines.append("Enabled capabilities: " + (", ".join(enabled) if enabled else "none"))
    return lines

