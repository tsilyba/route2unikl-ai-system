# backend/services/ocr_providers.py
"""
Result-slip OCR providers (Student Batch 1B). Provider-independent interface, the provider policy register and the
Gemini adapter recovered from the original browser implementation (frontend/src/pages/user/UploadResults.jsx before
35e75d6: model gemini-2.5-flash via @google/generative-ai, the extraction prompt, JSON response mode).

What changed from the original, and why:
  * The call runs on the server only. The key comes from the server environment (ROUTE2UNIKL_OCR_GEMINI_API_KEY, a
    dedicated, rotated key), is sent in the x-goog-api-key header (never in the URL, where it can reach logs) and is
    never returned, logged or placed in a VITE_* variable. The original exposed VITE_GEMINI_API_KEY in the browser.
  * One configured model instead of a browser-side cascade of four (never a silent switch), an overall deadline, and
    at most one retry, for HTTP 503 only.
  * The prompt (PROMPT_VERSION) forbids personal identifiers in the output and, since v2, any inferred or "cleaned up"
    grade: uncertain grades are returned as printed with grade_status "unclear". The output is still validated and
    filtered by services/ocr_service.py, which never trusts the provider.
  * Errors carry a code only: provider response bodies are never logged or returned (they may echo the image text).

Provider policy: a provider may serve STUDENT uploads only if its policy entry permits it. No entry does today:
  * gemini: the Gemini API Additional Terms (effective 23 March 2026) require users to be 18 or older and forbid use in a
    service "directed towards or likely to be accessed by individuals under the age of 18"; Unpaid Services must not
    receive personal information. Route2UniKL serves Form 4/5 students and SPM leavers (often under 18). Consent does
    not override these terms. Blocked for students; usable only in the adult developer harness with fictional slips.
  * google_cloud_vision: evaluated only (docs/PROJECT_STATUS.md); not implemented and not approved.
"""
import asyncio
import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx

GEMINI = "gemini"
CLOUD_VISION = "google_cloud_vision"

# Error codes raised by providers (mapped to HTTP statuses by routes/student_ocr.py).
PROVIDER_FAILED = "OCR_PROVIDER_FAILED"
PROVIDER_TIMEOUT = "OCR_TIMEOUT"
PROVIDER_INVALID_RESPONSE = "OCR_INVALID_RESPONSE"
PROVIDER_NOT_CONFIGURED = "OCR_PROVIDER_NOT_CONFIGURED"


class OcrProviderError(Exception):
    def __init__(self, code: str, status: Optional[int] = None):
        super().__init__(code)
        self.code = code
        self.status = status          # the provider's HTTP status, when there was one (never its body)


@dataclass(frozen=True)
class ProviderPolicy:
    provider_id: str
    label: str
    recipient: str
    terms_url: str
    student_use_permitted: bool
    implemented: bool
    reason: str


POLICIES: Dict[str, ProviderPolicy] = {
    GEMINI: ProviderPolicy(
        GEMINI, "Google Gemini API (Google AI Studio)", "Google", "https://ai.google.dev/gemini-api/terms",
        student_use_permitted=False, implemented=True,
        reason="The Gemini API terms require users to be 18 or older, do not allow use in a service likely to be used "
               "by people under 18, and do not allow personal information in unpaid use. Consent does not change "
               "this, so result-slip reading with Gemini is not available to students."),
    CLOUD_VISION: ProviderPolicy(
        CLOUD_VISION, "Google Cloud Vision API", "Google", "https://cloud.google.com/terms",
        student_use_permitted=False, implemented=False,
        reason="Google Cloud Vision has been evaluated but is not set up or approved for Route2UniKL."),
}

# Version of EXTRACTION_PROMPT, recorded in benchmark reports and logs. v1 was the prompt recovered from the original
# browser implementation (plus the privacy rule). v2 (live benchmark, 6 December 2026): v1 told the model to "strip
# out" text around grades and gave it no way to report uncertainty, so "B?" came back as B and "A/B" as A.
PROMPT_VERSION = "spm-slip-v2-2026-12-06"

# The grade_status values the prompt allows; services/ocr_service.py treats anything but "clear" as unresolved.
GRADE_CLEAR, GRADE_UNCLEAR, GRADE_MISSING = "clear", "unclear", "missing"

EXTRACTION_PROMPT = """
You are an expert reader of Malaysian SPM result slips. Extract every subject row and its grade exactly as printed.

Subjects:
1. Include EVERY subject row, including rows whose grade is missing, unreadable or ambiguous. Never drop a row because
   its grade is uncertain.
2. Subject separation (CRITICAL): "MATHEMATICS" / "MATEMATIK" is "MATEMATIK". "ADDITIONAL MATHEMATICS" /
   "MATEMATIK TAMBAHAN" is "MATEMATIK TAMBAHAN". They are two distinct subjects with separate grades: never merge them
   and never move or copy a grade from one to the other.
3. Language normalisation: give subject names in standardised uppercase Bahasa Melayu:
   "ENGLISH" / "BAHASA INGGERIS (CEFR)" -> "BAHASA INGGERIS"; "MALAY" / "BAHASA MALAYSIA" -> "BAHASA MELAYU";
   "PHYSICS" -> "FIZIK"; "CHEMISTRY" -> "KIMIA"; "BIOLOGY" -> "BIOLOGI".

Grades (each row gets "grade" and "grade_status"):
4. "clear": exactly ONE complete grade is printed and fully legible: A+, A, A-, B+, B, C+, C, D, E, G, or TH
   (TIDAK HADIR). Put only that grade in "grade" (a printed word such as "(CEMERLANG)" may be left out).
5. "unclear": anything else printed in the grade position: partially visible, cut off, blurred, smudged or crossed out;
   two or more grades (for example "A/B"); a grade with a question mark or any other uncertainty mark (for example
   "B?"); or anything you are not certain of. Copy the printed characters exactly into "grade", INCLUDING "?" and "/".
   Never choose one of several grades, never remove an uncertainty mark, never complete a partial grade.
6. "missing": no grade is printed for that subject. Use "grade": "".
7. Never infer, guess or reconstruct a grade from other rows, typical results, the subject or any other context. An
   unresolved grade is corrected by the student; a guessed grade is an error.

Privacy:
8. Output ONLY subjects and grades. Never output names, identity card numbers, index or candidate numbers, school names,
   addresses or any other personal information, even if they are visible.

Return strictly a JSON array, one object per subject row, in the order printed:
[{"subject": "...", "grade": "...", "grade_status": "clear" | "unclear" | "missing"}]
""".strip()

# The preferred model from the developer benchmark (6 December 2026: gemini-2.5-flash returned HTTP 404 for every
# request; gemini-3.8-flash timed out on 4 of 5; gemini-3.5-flash-lite read 4 of 5 with every readable grade correct).
# ROUTE2UNIKL_OCR_GEMINI_MODEL overrides it. Exactly one model is used per call: there is no fallback model.
GEMINI_DEFAULT_MODEL = "gemini-3.5-flash-lite"
GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
# An API key is printable ASCII with no spaces or control characters (a pasted key can carry invisible control
# characters, which would otherwise fail later as an invalid HTTP header). The key is never logged or returned.
_API_KEY = re.compile(r"^[!-~]{20,256}$")


def valid_api_key(value: object) -> bool:
    return isinstance(value, str) and _API_KEY.fullmatch(value) is not None


_MODEL_NAME = re.compile(r"^[a-z0-9][a-z0-9.\-]{0,63}$")   # a model ID only: it is placed in the URL path

# Reliability: at most ONE retry, only for HTTP 503 (temporarily unavailable), and only if it fits within the call's
# overall deadline. 400, 401, 403, 404, 429 and every other status fail at once (permanent, or quota: retrying could
# add cost). Every attempt, any wait between attempts and reading the response share one deadline.
RETRYABLE_STATUSES = frozenset({503})
MAX_ATTEMPTS = 2
RETRY_DELAY_SECONDS = 2.0
MIN_ATTEMPT_SECONDS = 5.0          # a retry is skipped if less than this would remain after the wait


class GeminiOcrProvider:
    """Calls the Gemini API generateContent endpoint with the image inline. Constructed only with an explicit key.

    `timeout_seconds` is the OVERALL deadline of one extract() call (all attempts, the retry wait and reading the
    response), enforced with asyncio.timeout. httpx's own timeout is per operation (connect, each read, write, pool):
    a slow response that keeps sending data can outlast it, so it is only a secondary limit here.
    After each call, `last_call` records attempts, HTTP statuses and the model version the API reported (no content).
    """

    provider_id = GEMINI

    def __init__(self, api_key: str, model: str = GEMINI_DEFAULT_MODEL, timeout_seconds: float = 30.0,
                 transport: Optional[httpx.AsyncBaseTransport] = None, retry_delay_seconds: float = RETRY_DELAY_SECONDS):
        if not valid_api_key(api_key) or not isinstance(model, str) or not _MODEL_NAME.fullmatch(model):
            raise OcrProviderError(PROVIDER_NOT_CONFIGURED)
        self._api_key = api_key
        self.model = model
        self.prompt_version = PROMPT_VERSION
        self._timeout = timeout_seconds
        self._retry_delay = retry_delay_seconds
        self._transport = transport                 # tests only: an httpx.MockTransport (no network)
        self.last_call: Dict[str, Any] = {}

    def __repr__(self) -> str:                      # never show the key
        return f"GeminiOcrProvider(model={self.model!r})"

    def request_body(self, image: bytes, mime_type: str) -> Dict[str, Any]:
        import base64
        return {
            "contents": [{"role": "user", "parts": [
                {"text": EXTRACTION_PROMPT},
                {"inline_data": {"mime_type": mime_type, "data": base64.b64encode(image).decode("ascii")}},
            ]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
        }

    async def extract(self, image: bytes, mime_type: str) -> Any:
        """The provider's parsed JSON output (not yet validated). Raises OcrProviderError with a code only."""
        self.last_call = {"attempts": 0, "http_statuses": [], "model_version": None}
        try:
            async with asyncio.timeout(self._timeout) as deadline:
                response = await self._post_with_retry(image, mime_type, deadline)
        except TimeoutError:
            raise OcrProviderError(PROVIDER_TIMEOUT) from None
        if response.status_code != 200:
            raise OcrProviderError(PROVIDER_FAILED, response.status_code)
        try:
            body = response.json()
            version = body.get("modelVersion")
            self.last_call["model_version"] = version if isinstance(version, str) and len(version) <= 80 else None
            candidates = body.get("candidates") or []
            text = "".join(p.get("text", "") for p in candidates[0]["content"]["parts"])
            return json.loads(text)
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise OcrProviderError(PROVIDER_INVALID_RESPONSE) from None

    async def _post_with_retry(self, image: bytes, mime_type: str, deadline: "asyncio.Timeout") -> httpx.Response:
        url = GEMINI_ENDPOINT.format(model=self.model)
        headers = {"Content-Type": "application/json", "x-goog-api-key": self._api_key}
        body = self.request_body(image, mime_type)
        loop = asyncio.get_running_loop()
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                self.last_call["attempts"] = attempt
                try:
                    response = await client.post(url, headers=headers, json=body)
                except httpx.TimeoutException:
                    raise TimeoutError from None
                except httpx.HTTPError:
                    raise OcrProviderError(PROVIDER_FAILED) from None
                self.last_call["http_statuses"].append(response.status_code)
                remaining = deadline.when() - loop.time()
                if (response.status_code not in RETRYABLE_STATUSES or attempt == MAX_ATTEMPTS
                        or remaining - self._retry_delay < MIN_ATTEMPT_SECONDS):
                    return response
                await asyncio.sleep(self._retry_delay)
        return response  # pragma: no cover  (the loop always returns)


def gemini_from_environment(key_variable: str = "ROUTE2UNIKL_OCR_GEMINI_API_KEY", timeout_seconds: float = 30.0,
                            model: Optional[str] = None) -> GeminiOcrProvider:
    """The adapter with the key from `key_variable`. The model is `model`, else ROUTE2UNIKL_OCR_GEMINI_MODEL, else
    GEMINI_DEFAULT_MODEL; an invalid model ID is refused (PROVIDER_NOT_CONFIGURED), never replaced by another."""
    chosen = model or os.environ.get("ROUTE2UNIKL_OCR_GEMINI_MODEL", "").strip() or GEMINI_DEFAULT_MODEL
    return GeminiOcrProvider(os.environ.get(key_variable, ""), model=chosen, timeout_seconds=timeout_seconds)
