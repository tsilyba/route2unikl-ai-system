# backend/routes/registration.py
"""
Trusted student registration endpoint (M3B-1B-P1-B2A): LOCAL EMULATOR TESTING ONLY.

main.py mounts this router only when the backend starts in Firebase emulator
mode (registration_enabled()). Even when mounted, it answers 404 unless the
backend is still in emulator mode (ROUTE2UNIKL_FIREBASE_MODE=emulator, see
core.firebase), and in any other mode it never touches Firebase. Before it can
serve real users it needs HTTPS, rate limiting and abuse protection
(docs/PROJECT_STATUS.md, section 8 I).

M6-2: rate limiting and bot protection (core/registration_protection.py) run BEFORE any Firebase call; outside the
local emulator registration stays unavailable (503) unless App Check verification is configured. The same router
offers profile completion for an existing, active student account without a users/{uid} profile (GET
/profile-status, POST /complete-profile; authenticated, student-data access check, per-account rate limit;
administrators are never asked to create a student profile).

The request body is read and validated here rather than by FastAPI, because
FastAPI's default 422 response repeats the submitted input, which would include
the password. Responses carry a code and invalid field names only; a successful
response carries no uid, email or password.
"""
import json
from typing import List

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, SecretStr, ValidationError
from starlette.concurrency import run_in_threadpool

from core import environment_policy as policy
from core import firebase as core_firebase
from core import registration_protection as protection
from core.auth import AuthenticatedUser
from core.student_access import require_student_data_access
from services import registration_service as registration

router = APIRouter()

MAX_BODY_BYTES = 4096
REQUEST_FIELDS = ("name", "email", "password", "role")
STATUS_BY_CODE = {
    registration.INVALID_REGISTRATION: 422,
    registration.EMAIL_IN_USE: 409,
    registration.REGISTRATION_UNAVAILABLE: 503,
    registration.REGISTRATION_INCOMPLETE: 503,
    registration.PROFILE_EXISTS: 409,
    registration.PROFILE_NOT_REQUIRED: 403,
}
PROFILE_FIELDS = ("name", "role")
PROFILE_LIMIT_PER_HOUR = 5


class RegistrationRequest(BaseModel):
    """Exactly these four string fields; anything else (uid, claims, flags) is refused."""
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str
    email: str
    password: SecretStr
    role: str


class ProfileRequest(BaseModel):
    """Exactly the name and the student type; the email comes from Firebase Authentication, never the client."""
    model_config = ConfigDict(extra="forbid", strict=True)

    name: str
    role: str


def _error(status_code: int, code: str, fields: List[str] = ()) -> JSONResponse:
    content = {"code": code}
    if fields:
        content["fields"] = list(fields)
    return JSONResponse(status_code=status_code, content=content)


def _invalid_fields(exc: ValidationError) -> List[str]:
    """Field names only (never values); unexpected fields are reported generically."""
    names = set()
    for error in exc.errors():
        location = error.get("loc") or ()
        field = location[0] if location else None
        names.add(field if field in REQUEST_FIELDS and error.get("type") != "extra_forbidden" else "unexpected_field")
    return sorted(names)


def registration_enabled() -> bool:
    """The registration capability (core/environment_policy.py, M5-2): emulator mode, or staging when explicitly
    listed; never production. Also used by main.py to decide whether to mount this router at all."""
    return policy.capability_enabled(policy.REGISTRATION)


def _protection() -> protection.Configuration:
    try:
        mode = core_firebase.firebase_mode()
    except core_firebase.FirebaseConfigError:
        mode = None
    return protection.configuration(mode)


def _peer(request: Request) -> str:
    return request.client.host if request.client else None


def _emulator_ready() -> bool:
    """Firebase initialised in the configured mode and the capability still enabled (name kept for callers)."""
    return policy.firebase_ready_for(policy.REGISTRATION)


@router.post("/register", status_code=201)
async def register_student(request: Request):
    if not registration_enabled():
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    config = _protection()
    if not config.ready:
        return _error(503, protection.NOT_CONFIGURED)
    if not protection.LIMITER.check(protection.client_key(_peer(request), "register"), config.per_client,
                                    config.global_limit):
        return JSONResponse(status_code=429, content={"code": protection.RATE_LIMITED},
                            headers={"Retry-After": str(protection.WINDOW_SECONDS)})

    declared_length = request.headers.get("content-length")
    if declared_length is not None and (not declared_length.isdigit() or int(declared_length) > MAX_BODY_BYTES):
        return _error(413, registration.INVALID_REGISTRATION)
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        return _error(413, registration.INVALID_REGISTRATION)
    try:
        payload = json.loads(body)
    except ValueError:
        return _error(422, registration.INVALID_REGISTRATION)
    if not isinstance(payload, dict):
        return _error(422, registration.INVALID_REGISTRATION)
    try:
        data = RegistrationRequest.model_validate(payload)
    except ValidationError as exc:
        return _error(422, registration.INVALID_REGISTRATION, _invalid_fields(exc))

    if not await run_in_threadpool(_emulator_ready):
        return _error(503, registration.REGISTRATION_UNAVAILABLE)
    if not await run_in_threadpool(protection.verify_bot_token, config, request.headers.get(protection.APP_CHECK_HEADER)):
        return _error(403, protection.VERIFICATION_FAILED)
    try:
        await run_in_threadpool(registration.register_student, name=data.name, email=data.email,
                                password=data.password.get_secret_value(), role=data.role)
    except registration.RegistrationError as exc:
        return _error(STATUS_BY_CODE[exc.code], exc.code, list(exc.fields))
    return JSONResponse(status_code=201, content={"status": "registered"})


# ------------------------------------------------------------------------------------- profile completion (M6-2)
@router.get("/profile-status")
async def get_profile_status(user: AuthenticatedUser = Depends(require_student_data_access)):
    if not registration_enabled():
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    try:
        state = await run_in_threadpool(registration.profile_status, user.uid, user.is_admin)
    except registration.RegistrationError as exc:
        return _error(STATUS_BY_CODE.get(exc.code, 503), exc.code)
    return {"profile": state}


@router.post("/complete-profile", status_code=201)
async def complete_profile(request: Request, user: AuthenticatedUser = Depends(require_student_data_access)):
    if not registration_enabled():
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    if user.is_admin:
        return _error(403, registration.PROFILE_NOT_REQUIRED)
    if not protection.LIMITER.check(protection.client_key(user.uid, "profile"), PROFILE_LIMIT_PER_HOUR,
                                    protection.GLOBAL_RANGE[1]):
        return JSONResponse(status_code=429, content={"code": protection.RATE_LIMITED},
                            headers={"Retry-After": str(protection.WINDOW_SECONDS)})
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        return _error(413, registration.INVALID_REGISTRATION)
    try:
        payload = json.loads(body)
        data = ProfileRequest.model_validate(payload) if isinstance(payload, dict) else None
    except ValueError:
        data = None
    except ValidationError as exc:
        names = sorted({(e.get("loc") or ("unexpected_field",))[0] if (e.get("loc") or ("",))[0] in PROFILE_FIELDS
                        and e.get("type") != "extra_forbidden" else "unexpected_field" for e in exc.errors()})
        return _error(422, registration.INVALID_REGISTRATION, names)
    if data is None:
        return _error(422, registration.INVALID_REGISTRATION)
    if not await run_in_threadpool(_emulator_ready):
        return _error(503, registration.REGISTRATION_UNAVAILABLE)
    try:
        await run_in_threadpool(registration.complete_profile, user.uid, user.is_admin, name=data.name, role=data.role)
    except registration.RegistrationError as exc:
        return _error(STATUS_BY_CODE.get(exc.code, 503), exc.code, list(exc.fields))
    return JSONResponse(status_code=201, content={"status": "profile_completed"})
