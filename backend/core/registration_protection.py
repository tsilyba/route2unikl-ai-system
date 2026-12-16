# backend/core/registration_protection.py
"""
Registration abuse protection (M6-2): rate limiting and bot-protection verification for the trusted backend
registration (POST /api/account/register) and profile completion (POST /api/account/complete-profile).

Configuration (environment; names only are ever logged):
  ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION     'none' or 'app_check'
      emulator: default 'none' (local development);
      staging / production: REQUIRED to be 'app_check'. Anything else (missing, 'none', unknown) leaves registration
      and profile completion UNAVAILABLE (503 REGISTRATION_PROTECTION_NOT_CONFIGURED): fail closed.
      'app_check' verifies the Firebase App Check token sent in the X-Firebase-AppCheck header with the Firebase
      Admin SDK (firebase_admin.app_check.verify_token) for the initialised project. Enabling App Check (and choosing
      its attestation provider, e.g. reCAPTCHA Enterprise) is an OWNER DECISION and is not done by this code.
  ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR   integer 1..100, default 5
  ROUTE2UNIKL_REGISTRATION_MAX_PER_HOUR              integer 1..10000, default 30 (all clients together)
      An invalid value disables registration (fail closed), never a silent default.

The rate limiter is an in-memory sliding window per backend PROCESS. A deployment with several instances multiplies
the effective limit by the instance count; a shared limiter (or the hosting platform's own rate limiting) is an owner
infrastructure decision recorded in docs/RELEASE_READINESS_RUNBOOK.md. The client key is the connection's peer
address (no X-Forwarded-For is trusted); it is hashed and never logged. Every attempt that reaches the limiter
counts, valid or not, so the limit also slows enumeration.
"""
import hashlib
import os
import threading
import time
from collections import deque
from typing import Callable, Deque, Dict, NamedTuple, Optional, Tuple

ENV_BOT_PROTECTION = "ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION"
ENV_PER_CLIENT = "ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR"
ENV_GLOBAL = "ROUTE2UNIKL_REGISTRATION_MAX_PER_HOUR"
BOT_NONE, BOT_APP_CHECK = "none", "app_check"
BOT_MODES = (BOT_NONE, BOT_APP_CHECK)
DEFAULT_PER_CLIENT, DEFAULT_GLOBAL = 5, 30
PER_CLIENT_RANGE, GLOBAL_RANGE = (1, 100), (1, 10000)
WINDOW_SECONDS = 3600
APP_CHECK_HEADER = "X-Firebase-AppCheck"
MAX_TOKEN_LENGTH = 4096

NOT_CONFIGURED = "REGISTRATION_PROTECTION_NOT_CONFIGURED"
RATE_LIMITED = "REGISTRATION_RATE_LIMITED"
VERIFICATION_FAILED = "REGISTRATION_VERIFICATION_FAILED"


class Configuration(NamedTuple):
    bot_protection: Optional[str]
    per_client: Optional[int]
    global_limit: Optional[int]
    problems: Tuple[str, ...]

    @property
    def ready(self) -> bool:
        return not self.problems


def _limit(name: str, default: int, bounds: Tuple[int, int], problems: list) -> Optional[int]:
    raw = os.environ.get(name)
    if raw is None:
        return default
    if not raw.isdigit() or not bounds[0] <= int(raw) <= bounds[1]:
        problems.append(f"{name} must be an integer from {bounds[0]} to {bounds[1]}")
        return None
    return int(raw)


def configuration(mode: Optional[str]) -> Configuration:
    """The protection configuration for the backend's Firebase mode ('emulator', 'staging', 'production')."""
    problems: list = []
    raw = os.environ.get(ENV_BOT_PROTECTION)
    if raw is None:
        bot = BOT_NONE if mode == "emulator" else None
    elif raw in BOT_MODES:
        bot = raw
    else:
        bot = None
        problems.append(f"{ENV_BOT_PROTECTION} must be one of {', '.join(BOT_MODES)}")
    if mode != "emulator" and bot != BOT_APP_CHECK and not problems:
        problems.append(f"{ENV_BOT_PROTECTION} must be '{BOT_APP_CHECK}' outside the local emulator")
    if mode not in ("emulator", "staging", "production"):
        problems.append("the Firebase mode is not configured")
    per_client = _limit(ENV_PER_CLIENT, DEFAULT_PER_CLIENT, PER_CLIENT_RANGE, problems)
    global_limit = _limit(ENV_GLOBAL, DEFAULT_GLOBAL, GLOBAL_RANGE, problems)
    return Configuration(bot, per_client, global_limit, tuple(problems))


class RateLimiter:
    """Thread-safe sliding-window limiter (per client key and global). check() records the attempt when allowed."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self._clock = clock
        self._lock = threading.Lock()
        self._clients: Dict[str, Deque[float]] = {}
        self._all: Deque[float] = deque()

    @staticmethod
    def _trim(window: Deque[float], now: float) -> None:
        while window and window[0] <= now - WINDOW_SECONDS:
            window.popleft()

    def check(self, key: str, per_client: int, global_limit: int) -> bool:
        now = self._clock()
        with self._lock:
            self._trim(self._all, now)
            window = self._clients.setdefault(key, deque())
            self._trim(window, now)
            if len(window) >= per_client or len(self._all) >= global_limit:
                return False
            window.append(now)
            self._all.append(now)
            if len(self._clients) > 10000:                     # bounded memory: drop idle keys
                for idle in [k for k, w in self._clients.items() if not w]:
                    del self._clients[idle]
            return True

    def reset(self) -> None:
        with self._lock:
            self._clients.clear()
            self._all.clear()


LIMITER = RateLimiter()


def client_key(peer_host: Optional[str], scope: str) -> str:
    """A hashed key for the limiter (never logged). Unknown peers share one key (stricter, never looser)."""
    return scope + ":" + hashlib.sha256((peer_host or "unknown").encode("utf-8")).hexdigest()[:24]


def verify_bot_token(config: Configuration, token: Optional[str],
                     verifier: Optional[Callable[[str], object]] = None) -> bool:
    """True when the configured bot protection accepts the request. 'none' (emulator only) always accepts."""
    if config.bot_protection == BOT_NONE:
        return True
    if config.bot_protection != BOT_APP_CHECK:
        return False
    if not isinstance(token, str) or not token or len(token) > MAX_TOKEN_LENGTH:
        return False
    if verifier is None:
        from firebase_admin import app_check  # imported lazily: only staging/production with App Check enabled
        verifier = app_check.verify_token
    try:
        verifier(token)
    except Exception:
        return False
    return True
