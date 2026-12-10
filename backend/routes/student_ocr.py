# backend/routes/student_ocr.py
"""
Result-slip reading (OCR) endpoints for students (Student Batch 1B). Identity comes ONLY from the verified Firebase ID
token (require_student_data_access); no route accepts a user ID.

  GET  /api/me/ocr/status        whether reading is available (and why not), the consent notice to show, the
                                 student's consent state, upload limits
  POST /api/me/ocr/consent       {version, purpose, provider, accepted}: records the decision for the CURRENT notice
  POST /api/me/ocr/result-slip   the image as the raw request body (Content-Type image/jpeg, image/png or image/webp);
                                 stores an unconfirmed reading (ocrDraft) and returns the academic-profile view

Uploads are refused unless a provider is configured AND permitted for students by policy (none is today) or the
caller is a listed developer in the local developer demonstration (services/ocr_service.demo_access), the account
is an SPM leaver, current consent is recorded and the rate limits allow it. Every refusal says that manual entry is
available. Refusals use 409/413/415/422/429/502/503/504, never 401/403, which mean an authentication problem.
"""
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from core.auth import AuthenticatedUser
from core.student_access import require_student_data_access
from services import academic_profile_service as profiles
from services import ocr_providers as providers
from services import ocr_service as ocr

router = APIRouter()

MANUAL = " You can enter your results manually instead."
ERRORS: Dict[str, tuple] = {
    ocr.OCR_UNAVAILABLE: (503, "Reading result slips is not available."),
    ocr.OCR_NOT_APPLICABLE: (409, "Result-slip reading is only for SPM results."),
    ocr.CONSENT_REQUIRED: (409, "Please read and accept the privacy notice before uploading."),
    ocr.CONSENT_OUTDATED: (409, "The privacy notice has changed. Please read and accept the current notice."),
    ocr.CONSENT_UNAVAILABLE: (503, "Your privacy choice could not be read or saved right now."),
    ocr.RATE_LIMITED: (429, "Too many uploads. Please wait a few minutes before trying again."),
    ocr.IMAGE_TOO_LARGE: (413, "The image is too large (maximum 5 MB)."),
    ocr.UNSUPPORTED_TYPE: (415, "Please upload a JPEG, PNG or WebP image."),
    ocr.INVALID_IMAGE: (422, "The file is not a readable image."),
    ocr.IMAGE_DIMENSIONS: (422, "The image is too small or too large to read. Use a clear photo of the slip."),
    ocr.NO_RESULTS: (422, "No subjects and grades could be read from this image."),
    ocr.DEMO_FIXTURE_ONLY: (422, "In the developer demonstration only the approved fictional result slips can be read."),
    providers.PROVIDER_TIMEOUT: (504, "Reading the result slip took too long."),
    providers.PROVIDER_FAILED: (502, "The result slip could not be read right now."),
    providers.PROVIDER_INVALID_RESPONSE: (502, "The result slip could not be read reliably."),
    providers.PROVIDER_NOT_CONFIGURED: (503, "Reading result slips is not available."),
    profiles.UNAVAILABLE: (503, "Your academic profile is temporarily unavailable."),
    profiles.VALIDATION_FAILED: (422, "This reading could not be stored."),
}


def _error(code: str) -> HTTPException:
    http_status, message = ERRORS.get(code, (503, "Reading result slips is not available."))
    return HTTPException(status_code=http_status, detail={"code": code, "message": message + MANUAL})


class ConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = Field(..., max_length=80)
    purpose: str = Field(..., max_length=80)
    provider: str = Field(..., max_length=40)
    accepted: bool


@router.get("/status")
def ocr_status(user: AuthenticatedUser = Depends(require_student_data_access)) -> Dict[str, Any]:
    try:
        return ocr.status(user.uid)
    except ocr.OcrError as exc:
        raise _error(exc.code) from None


@router.post("/consent")
def ocr_consent(body: ConsentRequest, user: AuthenticatedUser = Depends(require_student_data_access)):
    try:
        return ocr.record_consent(user.uid, body.version, body.purpose, body.provider, body.accepted)
    except ocr.OcrError as exc:
        raise _error(exc.code) from None


async def _read_capped(request: Request) -> bytes:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > ocr.MAX_IMAGE_BYTES:
        raise _error(ocr.IMAGE_TOO_LARGE)
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > ocr.MAX_IMAGE_BYTES:
            raise _error(ocr.IMAGE_TOO_LARGE)
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/result-slip")
async def upload_result_slip(request: Request, user: AuthenticatedUser = Depends(require_student_data_access)):
    try:
        access = ocr.preflight(user.uid)                 # availability, SPM account, consent, rate limit
    except ocr.OcrError as exc:
        raise _error(exc.code) from None
    except profiles.AcademicProfileError as exc:
        raise _error(exc.code) from None
    if (request.headers.get("content-type") or "").split(";")[0].strip().lower() not in ocr.IMAGE_TYPES:
        raise _error(ocr.UNSUPPORTED_TYPE)
    data = await _read_capped(request)
    try:
        return await ocr.read_result_slip(user.uid, access, data, request.headers.get("content-type", ""))
    except ocr.OcrError as exc:
        raise _error(exc.code) from None
    except providers.OcrProviderError as exc:
        raise _error(exc.code) from None
    except profiles.AcademicProfileError as exc:
        raise _error(exc.code) from None
    finally:
        del data                                          # the image is never kept

