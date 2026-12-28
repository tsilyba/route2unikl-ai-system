# backend/services/ocr_service.py
"""
Result-slip OCR pipeline (Student Batch 1B), provider-independent. Used by routes/student_ocr.py.

Order of checks for an upload (each refusal leaves manual entry available and writes nothing):
  1. provider configured AND permitted for student use by its policy (services/ocr_providers.POLICIES) — disabled by
     default (ROUTE2UNIKL_OCR_PROVIDER unset); no provider is permitted today;
  2. the account is an SPM leaver (a result slip is SPM evidence; Form 4/5 school grades are entered manually);
  3. valid server-side consent for the CURRENT notice version, purpose and provider;
  4. per-student and server-wide rate limits;
  5. the image: declared type, size, real format signature and structure, dimensions (checked from the bytes), then a
     full decode with Pillow under pixel and concurrency limits (requirements-ocr.txt; without Pillow reading is
     unavailable), and a re-encode that drops every metadata block (EXIF, GPS, comments) before anything is sent;
  6. the provider call with an overall deadline; 7. strict validation and personal-data filtering of the output.
     A grade the provider reports as unclear or missing, or that is not exactly one valid grade, is stored as
     UNRESOLVED: the student must choose the grade (or remove the row) before the reading can be confirmed;
  8. academic_profile_service.store_ocr_draft(uid, entries, "provider"): an unconfirmed draft only. A confirmed
     academic profile is never changed here; it changes only when the student confirms the checked values.

The uploaded image (and its re-encoded copy) is held in memory for the duration of the request only. It is never
written to Firestore, to disk or to a log by this application. Logs carry the uid, provider, counts and error codes only, never image bytes or
extracted text.

Consent records: ocr_consents/{uid} (server-only; firestore.rules deny every browser access by default):
  {version, purpose, provider, decision 'accepted' | 'declined', recordedAt (server timestamp)}
Consent is necessary, never sufficient: it does not enable a provider that policy does not permit.

Developer demonstration (local FYP demonstration with fictional slips; Student Batch 1B, section AR.3):
  A separate, server-controlled path that is OFF unless ALL of these hold, checked on every request:
  * ROUTE2UNIKL_OCR_DEMO_MODE is exactly "fictional_slips_gemini";
  * the backend initialised Firebase in EMULATOR mode with a demo- project and loopback emulator hosts (so staging,
    production and any cloud deployment can never enable it);
  * the caller's verified uid is listed in ROUTE2UNIKL_OCR_DEMO_DEVELOPER_UIDS (server environment, set by the adult
    developer; never an email, a role, a consent answer or anything the browser sends). Other accounts are not told
    that the demonstration exists: they see the ordinary student status;
  * ROUTE2UNIKL_OCR_DEMO_FIXTURES names an absolute directory OUTSIDE the repository holding the fictional fixtures
    and their manifest (scripts/ocr_dev/make_fictional_fixtures.py); every listed file must match its SHA-256;
  * a valid Gemini key in ROUTE2UNIKL_OCR_GEMINI_API_KEY (server environment only) and Pillow.
  An upload is then accepted only if its bytes are IDENTICAL to one of those fictional fixtures (SHA-256), so no other
  image can reach the provider. Every other check (SPM account, current consent, rate limits, decoding, metadata
  removal, deadline, output filtering, unconfirmed draft, confirmation) applies unchanged. The provider policy
  register still permits no provider for students. The draft is marked origin 'developer_demo'.

Retention (as implemented):
  * image: memory only, for one request; never stored by Route2UniKL;
  * results/{uid}.ocrDraft: until the student confirms it (consumed in the same write), discards it, uploads another
    slip, saves results manually after it expired (removed in that save), or the account is deleted. It cannot be
    confirmed after 14 days (expiresAt). There is no scheduled deletion: a Firestore TTL policy on expiresAt would need
    a deployment decision by the owner;
  * ocr_consents/{uid}: the latest decision only (a new decision overwrites it; withdrawal records 'declined'); deleted
    with the account (services/account_action_service.STUDENT_DATA_COLLECTIONS).
"""
import asyncio
import collections
import functools
import hashlib
import io
import json
import logging
import os
import re
import struct
import threading
import time
import zlib
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, NamedTuple, Optional, Tuple

from google.cloud.firestore import SERVER_TIMESTAMP

from core import firebase as core_firebase
from core.firebase import initialize_firebase
from services import academic_profile_service as profiles
from services import ocr_providers as providers

logger = logging.getLogger(__name__)

CONSENTS_COLLECTION = "ocr_consents"
CONSENT_VERSION = "ocr-consent-2026-12-10-v3"      # v3: no guarantee of reading accuracy (v2: metadata, retention)
CONSENT_PURPOSE = "spm_result_slip_reading"
DECISION_ACCEPTED, DECISION_DECLINED = "accepted", "declined"
DEFAULT_CANDIDATE_PROVIDER = providers.GEMINI     # named in the notice while no provider is configured

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MIN_IMAGE_BYTES = 1024
MIN_SIDE, MAX_SIDE, MAX_PIXELS = 300, 8000, 24_000_000   # 24 MP: above any phone photo of a slip; bounds decode memory
MAX_PREPARED_BYTES = 2 * MAX_IMAGE_BYTES                  # the re-encoded image sent to the provider
DECODE_SLOTS = 2                                          # concurrent decodes per process (memory bound)
JPEG_QUALITY = 92
IMAGE_TYPES = {"image/jpeg": "jpeg", "image/png": "png", "image/webp": "webp"}
PROVIDER_TIMEOUT_SECONDS = 30.0      # the overall deadline of one provider call, including its one 503 retry
USER_LIMIT, USER_WINDOW_SECONDS = 5, 15 * 60
GLOBAL_LIMIT, GLOBAL_WINDOW_SECONDS = 60, 60 * 60
MAX_SUBJECT_TEXT, MAX_GRADE_TEXT = 60, 20

# Error codes (routes/student_ocr.py maps them to HTTP statuses and messages).
OCR_UNAVAILABLE = "OCR_UNAVAILABLE"
OCR_NOT_APPLICABLE = "OCR_NOT_APPLICABLE"
CONSENT_REQUIRED = "OCR_CONSENT_REQUIRED"
CONSENT_OUTDATED = "OCR_CONSENT_OUTDATED"
RATE_LIMITED = "OCR_RATE_LIMITED"
IMAGE_TOO_LARGE = "OCR_IMAGE_TOO_LARGE"
UNSUPPORTED_TYPE = "OCR_UNSUPPORTED_IMAGE_TYPE"
INVALID_IMAGE = "OCR_INVALID_IMAGE"
IMAGE_DIMENSIONS = "OCR_IMAGE_DIMENSIONS"
NO_RESULTS = "OCR_NO_RESULTS"
CONSENT_UNAVAILABLE = "OCR_CONSENT_UNAVAILABLE"
DEMO_FIXTURE_ONLY = "OCR_DEMO_FIXTURE_ONLY"

# Developer demonstration (see the module docstring).
MODE_STUDENT, MODE_DEMO = "student", "developer_demo"
DEMO_MODE_ENV, DEMO_MODE_VALUE = "ROUTE2UNIKL_OCR_DEMO_MODE", "fictional_slips_gemini"
DEMO_UIDS_ENV = "ROUTE2UNIKL_OCR_DEMO_DEVELOPER_UIDS"
DEMO_FIXTURES_ENV = "ROUTE2UNIKL_OCR_DEMO_FIXTURES"
GEMINI_KEY_ENV = "ROUTE2UNIKL_OCR_GEMINI_API_KEY"
DEMO_MANIFEST = "fictional_manifest.json"
# The fixture file names made by scripts/ocr_dev/make_fictional_fixtures.py (fictional_slips.FIXTURES).
DEMO_FIXTURE_NAMES = frozenset({"fictional_slip_clear.png", "fictional_slip_rotated.png", "fictional_slip_blurry.jpg",
                                "fictional_slip_abbreviated.png", "fictional_slip_ambiguous_grades.png"})
REPO_ROOT = Path(__file__).resolve().parents[2]
_UID = re.compile(r"[A-Za-z0-9_-]{1,128}")        # a Firebase uid; an email (@, .) is never accepted


class OcrError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _get_db():
    return initialize_firebase()


# ------------------------------------------------------------------------------------------------ provider status
def configured_provider_id() -> Optional[str]:
    value = os.environ.get("ROUTE2UNIKL_OCR_PROVIDER", "")
    return value if value in providers.POLICIES else None


def consent_provider_id() -> str:
    """The provider named in the consent notice: the configured one, or the planned candidate."""
    return configured_provider_id() or DEFAULT_CANDIDATE_PROVIDER


def provider_status() -> Dict[str, Any]:
    """Whether student uploads are possible, and why not. Never reveals credentials."""
    raw = os.environ.get("ROUTE2UNIKL_OCR_PROVIDER", "")
    pid = configured_provider_id()
    if not raw:
        return {"enabled": False, "reason": "Result-slip reading is switched off on this server."}
    if pid is None:
        return {"enabled": False, "reason": "Result-slip reading is not configured correctly on this server."}
    policy = providers.POLICIES[pid]
    if not (policy.implemented and policy.student_use_permitted):
        return {"enabled": False, "reason": policy.reason}
    if not image_decoder_available():
        return {"enabled": False, "reason": "Image checking is not available on this server."}
    return {"enabled": True, "reason": None}


class Access(NamedTuple):
    enabled: bool
    reason: Optional[str]
    mode: Optional[str]            # MODE_STUDENT, MODE_DEMO, or None when nothing is available
    provider_id: Optional[str]


def demo_developer_uids() -> FrozenSet[str]:
    raw = os.environ.get(DEMO_UIDS_ENV, "")
    return frozenset(part.strip() for part in raw.split(",") if _UID.fullmatch(part.strip()))


def _demo_environment_ok() -> bool:
    """Local Firebase emulators only: the configuration this process actually initialised (never the request)."""
    try:
        _get_db()
    except Exception:
        return False
    config = core_firebase.initialized_config()
    return (config is not None and config.mode == core_firebase.EMULATOR_MODE
            and core_firebase.is_demo_project_id(config.project_id)
            and core_firebase.is_loopback_host_port(config.auth_emulator_host)
            and core_firebase.is_loopback_host_port(config.firestore_emulator_host))


@functools.lru_cache(maxsize=8)
def _load_fixture_hashes(directory: str, manifest_mtime_ns: int, manifest_size: int) -> Optional[FrozenSet[str]]:
    try:
        images = json.loads((Path(directory) / DEMO_MANIFEST).read_text(encoding="utf-8"))["images"]
        hashes = set()
        for name, info in images.items():
            if name not in DEMO_FIXTURE_NAMES:
                return None
            digest = hashlib.sha256((Path(directory) / name).read_bytes()).hexdigest()
            if digest != info["sha256"]:
                return None
            hashes.add(digest)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return frozenset(hashes) or None


def demo_fixture_hashes() -> Optional[FrozenSet[str]]:
    """SHA-256 digests of the approved fictional fixtures, or None if the directory is missing, inside the repository,
    or does not match its manifest."""
    raw = os.environ.get(DEMO_FIXTURES_ENV, "")
    if not raw or not Path(raw).is_absolute():
        return None
    directory = Path(raw).resolve()
    if directory == REPO_ROOT or REPO_ROOT in directory.parents:
        return None
    try:
        stat = (directory / DEMO_MANIFEST).stat()
    except OSError:
        return None
    return _load_fixture_hashes(str(directory), stat.st_mtime_ns, stat.st_size)


def demo_access(uid: str) -> Optional[Access]:
    """The developer demonstration for this caller, or None (not requested, or not a listed developer)."""
    if os.environ.get(DEMO_MODE_ENV, "") != DEMO_MODE_VALUE or uid not in demo_developer_uids():
        return None

    def off(reason: str) -> Access:
        return Access(False, reason, MODE_DEMO, None)
    if not _demo_environment_ok():
        return off("The developer demonstration runs only with the local Firebase emulators.")
    if os.environ.get("ROUTE2UNIKL_OCR_PROVIDER", "") not in ("", providers.GEMINI):
        return off("The developer demonstration uses Gemini; ROUTE2UNIKL_OCR_PROVIDER names another provider.")
    if demo_fixture_hashes() is None:
        return off("The fictional demonstration slips are not set up on this server.")
    if not providers.valid_api_key(os.environ.get(GEMINI_KEY_ENV, "")):
        return off("The Gemini API key is missing or invalid on this server.")
    if not image_decoder_available():
        return off("Image checking is not available on this server.")
    return Access(True, None, MODE_DEMO, providers.GEMINI)


def access_for(uid: str) -> Access:
    """What this caller may use: the student path (permitted providers only; none today), else the developer
    demonstration for a listed developer, else nothing (with the student-facing reason)."""
    student = provider_status()
    if student["enabled"]:
        return Access(True, None, MODE_STUDENT, configured_provider_id())
    demo = demo_access(uid)
    if demo is not None:
        if not demo.enabled:
            logger.warning("OCR developer demonstration unavailable (uid=%s): %s", uid, demo.reason)
        return demo
    return Access(False, student["reason"], None, None)


def build_provider(provider_id: str):
    """The provider client for an enabled provider (credentials read from the server environment only)."""
    if provider_id == providers.GEMINI:
        return providers.gemini_from_environment(timeout_seconds=PROVIDER_TIMEOUT_SECONDS)
    if provider_id == providers.CLOUD_VISION:
        return providers.cloud_vision_from_environment(timeout_seconds=PROVIDER_TIMEOUT_SECONDS)
    raise providers.OcrProviderError(providers.PROVIDER_NOT_CONFIGURED)


# ------------------------------------------------------------------------------------------------ consent
def consent_notice(provider_id: Optional[str] = None) -> Dict[str, Any]:
    """The notice shown in the consent modal. The browser renders it as sent, so what is recorded is what was shown."""
    policy = providers.POLICIES[provider_id or consent_provider_id()]
    provider_terms = {
        providers.GEMINI: "Under the Gemini API terms, Google does not use content from paid use to improve its products "
                          "but logs it for a limited period to detect abuse; content from unpaid use may be used to "
                          "improve Google's products and may be read by human reviewers.",
        providers.CLOUD_VISION: "Google's Cloud Vision documentation states that images sent for immediate reading are "
                                "processed in memory and not stored, and are not used to train its models.",
    }[policy.provider_id]
    return {
        "version": CONSENT_VERSION, "purpose": CONSENT_PURPOSE, "provider": policy.provider_id,
        "provider_label": policy.label, "terms_url": policy.terms_url,
        "sections": [
            {"heading": "Why your result slip is read",
             "text": "To read the subjects and grades on your SPM result slip so you do not have to type them. You "
                     "check and correct every subject and grade before anything is saved as your results."},
            {"heading": "What is extracted",
             "text": "Subject names and grades only. Other text on the slip is not kept, and anything that looks like "
                     "a name, identity card number, index number, email or school is removed before saving. The reading "
                     "is automated and can be wrong: a grade that is not read clearly should be marked for you to "
                     "choose, but you must check every subject and grade against your slip."},
            {"heading": "Who receives the image",
             "text": f"Your image is sent to {policy.recipient} ({policy.label}) to be read. Details stored inside "
                     f"the photo file (such as location and camera information) are removed before it is sent, but "
                     f"everything visible in the picture is sent. {provider_terms} "
                     f"Route2UniKL cannot change how the provider handles it. Terms: {policy.terms_url}"},
            {"heading": "How the results are used",
             "text": "The subjects and grades are kept as an unconfirmed reading in your Route2UniKL record. They are "
                     "not used for anything until you check and confirm them, and confirming does not verify them "
                     "against official records."},
            {"heading": "Before you upload",
             "text": "Crop or cover your name, identity card number, index number and school name. Only the table of "
                     "subjects and grades is needed."},
            {"heading": "Your choice",
             "text": "You can decline and enter your results manually; manual entry works the same way and needs no "
                     "consent. You can withdraw your consent later."},
            {"heading": "How long data is kept",
             "text": "Route2UniKL does not save your image: it is held only in server memory while it is read. The "
                     "unconfirmed reading stays in your record until you confirm it, discard it or upload another "
                     "slip. It can no longer be confirmed after 14 days; an expired reading is removed when you next "
                     "save your results, and is not deleted automatically before then. Your latest consent decision "
                     "is kept with its version, purpose, provider and time. Deleting your account deletes both."},
        ],
    }


def _consent_ref(uid: str):
    return _get_db().collection(CONSENTS_COLLECTION).document(uid)


def read_consent(uid: str) -> Optional[Dict[str, Any]]:
    try:
        snapshot = _consent_ref(uid).get()
    except Exception as exc:
        logger.error("OCR consent read failed (uid=%s): %s", uid, type(exc).__name__)
        raise OcrError(CONSENT_UNAVAILABLE) from None
    return snapshot.to_dict() if getattr(snapshot, "exists", False) else None


def consent_state(record: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(record, dict):
        return {"decision": None, "valid": False, "outdated": False, "recorded_at": None}
    current = (record.get("version") == CONSENT_VERSION and record.get("purpose") == CONSENT_PURPOSE
               and record.get("provider") == consent_provider_id())
    accepted = record.get("decision") == DECISION_ACCEPTED
    recorded = record.get("recordedAt")
    return {"decision": record.get("decision"), "valid": accepted and current, "outdated": accepted and not current,
            "recorded_at": recorded.isoformat() if hasattr(recorded, "isoformat") else None}


def record_consent(uid: str, version: str, purpose: str, provider: str, accepted: bool) -> Dict[str, Any]:
    """Records the student's decision for the notice they were shown. A decision about any other version, purpose or
    provider is refused (CONSENT_OUTDATED): the page must show the current notice first."""
    if (version, purpose, provider) != (CONSENT_VERSION, CONSENT_PURPOSE, consent_provider_id()):
        raise OcrError(CONSENT_OUTDATED)
    record = {"version": version, "purpose": purpose, "provider": provider,
              "decision": DECISION_ACCEPTED if accepted else DECISION_DECLINED, "recordedAt": SERVER_TIMESTAMP}
    try:
        _consent_ref(uid).set(record)
    except Exception as exc:
        logger.error("OCR consent write failed (uid=%s): %s", uid, type(exc).__name__)
        raise OcrError(CONSENT_UNAVAILABLE) from None
    logger.info("OCR consent recorded (uid=%s, decision=%s, version=%s, provider=%s)", uid, record["decision"],
                version, provider)
    return status(uid)


def status(uid: str) -> Dict[str, Any]:
    access = access_for(uid)
    return {"enabled": access.enabled, "reason": access.reason, "mode": access.mode,
            "consent": consent_state(read_consent(uid)), "notice": consent_notice(),
            "limits": {"max_bytes": MAX_IMAGE_BYTES, "types": sorted(IMAGE_TYPES), "min_side": MIN_SIDE,
                       "max_side": MAX_SIDE}}


# ------------------------------------------------------------------------------------------------ rate limits
class RateLimiter:
    """In-memory sliding windows (per process). Enough for one backend process; a multi-instance deployment needs a
    shared store (documented limitation)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._users: Dict[str, collections.deque] = collections.defaultdict(collections.deque)
        self._all: collections.deque = collections.deque()

    @staticmethod
    def _trim(window: collections.deque, now: float, seconds: float) -> None:
        while window and now - window[0] >= seconds:
            window.popleft()

    def allow(self, uid: str, now: Optional[float] = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            mine = self._users[uid]
            self._trim(mine, now, USER_WINDOW_SECONDS)
            self._trim(self._all, now, GLOBAL_WINDOW_SECONDS)
            if len(mine) >= USER_LIMIT or len(self._all) >= GLOBAL_LIMIT:
                return False
            mine.append(now)
            self._all.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._users.clear()
            self._all.clear()


RATE_LIMITER = RateLimiter()


# ------------------------------------------------------------------------------------------------ image checks
def _png_size(data: bytes) -> Tuple[int, int]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n") or data[12:16] != b"IHDR" or len(data) < 45:
        raise OcrError(INVALID_IMAGE)
    length = struct.unpack(">I", data[8:12])[0]
    ihdr = data[12:16 + length]
    crc = struct.unpack(">I", data[16 + length:20 + length])[0]
    if length != 13 or zlib.crc32(ihdr) & 0xFFFFFFFF != crc or not data.endswith(b"IEND\xaeB`\x82"):
        raise OcrError(INVALID_IMAGE)
    return struct.unpack(">II", data[16:24])


def _jpeg_size(data: bytes) -> Tuple[int, int]:
    if not data.startswith(b"\xff\xd8\xff") or not data.rstrip(b"\x00").endswith(b"\xff\xd9"):
        raise OcrError(INVALID_IMAGE)
    index = 2
    while index + 4 <= len(data):
        if data[index] != 0xFF:
            raise OcrError(INVALID_IMAGE)
        marker = data[index + 1]
        if marker == 0xFF:                       # fill byte
            index += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            index += 2
            continue
        length = struct.unpack(">H", data[index + 2:index + 4])[0]
        if length < 2:
            raise OcrError(INVALID_IMAGE)
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            if index + 9 > len(data):
                raise OcrError(INVALID_IMAGE)
            height, width = struct.unpack(">HH", data[index + 5:index + 9])
            return width, height
        if marker == 0xDA:                       # start of scan before any frame header
            break
        index += 2 + length
    raise OcrError(INVALID_IMAGE)


def _webp_size(data: bytes) -> Tuple[int, int]:
    if len(data) < 30 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise OcrError(INVALID_IMAGE)
    if struct.unpack("<I", data[4:8])[0] + 8 != len(data):
        raise OcrError(INVALID_IMAGE)
    chunk = data[12:16]
    if chunk == b"VP8 " and data[23:26] == b"\x9d\x01\x2a":
        width, height = struct.unpack("<HH", data[26:30])
        return width & 0x3FFF, height & 0x3FFF
    if chunk == b"VP8L" and data[20] == 0x2F:
        bits = struct.unpack("<I", data[21:25])[0]
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if chunk == b"VP8X":
        return int.from_bytes(data[24:27], "little") + 1, int.from_bytes(data[27:30], "little") + 1
    raise OcrError(INVALID_IMAGE)


def inspect_image(data: bytes, content_type: str) -> Tuple[str, int, int]:
    """(mime type, width, height) after checking that the declared type is allowed, the size is within limits, the
    bytes really are that format (signature and structure) and the dimensions are reasonable. Header-level checks:
    the pixels are not decoded on our server."""
    mime = (content_type or "").split(";")[0].strip().lower()
    if mime not in IMAGE_TYPES:
        raise OcrError(UNSUPPORTED_TYPE)
    if len(data) > MAX_IMAGE_BYTES:
        raise OcrError(IMAGE_TOO_LARGE)
    if len(data) < MIN_IMAGE_BYTES:
        raise OcrError(INVALID_IMAGE)
    width, height = {"png": _png_size, "jpeg": _jpeg_size, "webp": _webp_size}[IMAGE_TYPES[mime]](data)
    if min(width, height) < MIN_SIDE or max(width, height) > MAX_SIDE or width * height > MAX_PIXELS:
        raise OcrError(IMAGE_DIMENSIONS)
    return mime, width, height


class PreparedImage(NamedTuple):
    mime: str          # the type of `data` (what the provider receives)
    width: int
    height: int
    data: bytes        # decoded and re-encoded: no metadata blocks survive


_PIL_FORMATS = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
_DECODE_SEMAPHORE = threading.BoundedSemaphore(DECODE_SLOTS)


def _pillow():
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    return Image, ImageOps


def image_decoder_available() -> bool:
    return _pillow() is not None


def prepare_image(data: bytes, content_type: str) -> PreparedImage:
    """inspect_image(), then a FULL decode with Pillow and a re-encode for the provider. Synchronous and CPU-bound:
    the endpoint runs it in a worker thread. Limits: the header checks run first (type, 5 MB, 300-8000 px per side,
    24 MP), so Pillow only ever decodes an image of known, bounded size; only the declared format's decoder is used;
    the decoded size must equal the header's; animated or multi-frame images are refused; at most DECODE_SLOTS decodes
    run at once. Truncated or corrupt pixel data is refused (Pillow's LOAD_TRUNCATED_IMAGES is never enabled).
    The EXIF orientation is applied, then the pixels are re-encoded without EXIF, GPS, XMP, ICC or text chunks:
    JPEG stays JPEG (quality 92); PNG and WebP become PNG (lossless)."""
    mime, width, height = inspect_image(data, content_type)
    pil = _pillow()
    if pil is None:
        raise OcrError(OCR_UNAVAILABLE)                  # fail closed: never send an image that was not decoded
    Image, ImageOps = pil
    with _DECODE_SEMAPHORE:
        try:
            with Image.open(io.BytesIO(data), formats=[_PIL_FORMATS[mime]]) as image:
                if image.format != _PIL_FORMATS[mime] or image.size != (width, height):
                    raise OcrError(INVALID_IMAGE)
                if getattr(image, "n_frames", 1) != 1 or getattr(image, "is_animated", False):
                    raise OcrError(INVALID_IMAGE)
                image.load()                             # the actual decode of every pixel
                upright = ImageOps.exif_transpose(image)
            if upright.mode in ("RGBA", "LA", "PA") or (upright.mode == "P" and "transparency" in upright.info):
                rgba = upright.convert("RGBA")
                flattened = Image.new("RGB", rgba.size, (255, 255, 255))
                flattened.paste(rgba, mask=rgba.getchannel("A"))
                upright = flattened
            elif upright.mode not in ("RGB", "L"):
                upright = upright.convert("RGB")
            upright.info = {}                            # no ICC profile, text, EXIF or XMP carried into the copy
            out = io.BytesIO()
            if mime == "image/jpeg":
                upright.save(out, format="JPEG", quality=JPEG_QUALITY)
                prepared_mime = "image/jpeg"
            else:
                upright.save(out, format="PNG")
                prepared_mime = "image/png"
        except OcrError:
            raise
        except Exception as exc:                          # corrupt, truncated, bomb, unsupported variant, memory
            logger.info("OCR image refused by the decoder: %s", type(exc).__name__)
            raise OcrError(INVALID_IMAGE) from None
    prepared = out.getvalue()
    if len(prepared) > MAX_PREPARED_BYTES:
        raise OcrError(IMAGE_TOO_LARGE)
    return PreparedImage(prepared_mime, upright.width, upright.height, prepared)


# ------------------------------------------------------------------------------------------------ output checks
_IDENTIFIER_PATTERNS = (
    re.compile(r"\d{6}\s*-?\s*\d{2}\s*-?\s*\d{4}"),          # Malaysian identity card number
    re.compile(r"\d{5,}"),                                  # long numbers (index, candidate, IC); SPM codes have 4
    re.compile(r"[^\s@]+@[^\s@]+"),                         # email addresses
    re.compile(r"\b(NAMA|NAME|KAD PENGENALAN|NO\.? ?K/?P|MYKAD|IC NO|ANGKA GILIRAN|INDEX|SEKOLAH|SCHOOL|ALAMAT|"
               r"ADDRESS|TARIKH LAHIR|DATE OF BIRTH)\b", re.IGNORECASE),
)
# Printed grade text kept for the student's review (letters, +, -, ?, /, *, ., brackets, spaces). Digits are never kept.
_GRADE_TEXT = re.compile(r"^[A-Za-z+\-?/*.() ]{0,%d}$" % MAX_GRADE_TEXT)
_ABSENT_TEXT = ("TH", "TIDAK HADIR")


class ReadEntry(NamedTuple):
    subject: str
    grade: str              # as read (may be "", "B?" or "A/B")
    unresolved: bool        # True: the student must choose the grade before the reading can be confirmed


def grade_is_resolved(grade: str, grade_status: Any = None) -> bool:
    """True only for exactly one valid grade (or TH) that the provider did not mark as unclear or missing. Nothing is
    stripped to make a grade valid: "B?", "A/B", "A (CEMERLANG)" and "" are all unresolved."""
    if grade_status is not None and grade_status != providers.GRADE_CLEAR:
        return False
    text = grade.strip().upper()
    return profiles._catalogue().normalize_grade(text) is not None or text in _ABSENT_TEXT


def looks_like_personal_data(text: str) -> bool:
    return any(p.search(text) for p in _IDENTIFIER_PATTERNS)


def clean_provider_output(raw: Any) -> Tuple[List[ReadEntry], int]:
    """(entries, removed count). Accepts the prompt's JSON array (or an object with a 'subjects' array). Only the
    subject, grade and grade_status are used; entries that look like personal data are removed; anything else in the
    output is ignored. Every row with a subject is kept even when its grade is unresolved. Raises
    OcrProviderError(OCR_INVALID_RESPONSE) for an unusable shape."""
    items = raw.get("subjects") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise providers.OcrProviderError(providers.PROVIDER_INVALID_RESPONSE)
    entries: List[ReadEntry] = []
    removed = 0
    for item in items[:100]:
        if not isinstance(item, dict) or not isinstance(item.get("subject"), str):
            removed += 1
            continue
        subject = " ".join(item["subject"].split())[:MAX_SUBJECT_TEXT]
        grade = item.get("grade") if isinstance(item.get("grade"), str) else ""
        grade = " ".join(grade.split())
        if not subject or looks_like_personal_data(subject):
            removed += 1
            continue
        status = item.get("grade_status")
        if not _GRADE_TEXT.match(grade) or looks_like_personal_data(grade):
            grade, status = "", providers.GRADE_UNCLEAR
        entries.append(ReadEntry(subject, grade, not grade_is_resolved(grade, status)))
    return entries[:profiles.MAX_DRAFT_ENTRIES], removed


# ------------------------------------------------------------------------------------------------ pipeline
def preflight(uid: str) -> Access:
    """Checks 1–4 (before the image is read). Returns the caller's enabled access (student or demonstration)."""
    access = access_for(uid)
    if not access.enabled:
        raise OcrError(OCR_UNAVAILABLE)
    if profiles._account_evidence(uid) != profiles.EVIDENCE_SPM:
        raise OcrError(OCR_NOT_APPLICABLE)
    consent = consent_state(read_consent(uid))
    if not consent["valid"]:
        raise OcrError(CONSENT_OUTDATED if consent["outdated"] else CONSENT_REQUIRED)
    if not RATE_LIMITER.allow(uid):
        raise OcrError(RATE_LIMITED)
    return access


async def read_result_slip(uid: str, access: Access, data: bytes, content_type: str) -> Dict[str, Any]:
    """Checks 5–8. Returns the student's academic-profile view with the new unconfirmed draft."""
    provider_id = access.provider_id
    if access.mode == MODE_DEMO:
        approved = demo_fixture_hashes()
        if approved is None or hashlib.sha256(data).hexdigest() not in approved:
            logger.warning("OCR developer demonstration: upload is not an approved fictional fixture (uid=%s)", uid)
            raise OcrError(DEMO_FIXTURE_ONLY)          # never sent to the provider
    image = await asyncio.to_thread(prepare_image, data, content_type)
    started = time.monotonic()
    provider = build_provider(provider_id)
    try:
        raw = await asyncio.wait_for(provider.extract(image.data, image.mime), timeout=PROVIDER_TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        raise providers.OcrProviderError(providers.PROVIDER_TIMEOUT) from None
    finally:
        call = getattr(provider, "last_call", None) or {}
        logger.info("OCR provider call (uid=%s, provider=%s, model=%s, prompt=%s, attempts=%s, statuses=%s, ms=%d)",
                    uid, provider_id, getattr(provider, "model", None), getattr(provider, "prompt_version", None),
                    call.get("attempts"), call.get("http_statuses"), int((time.monotonic() - started) * 1000))
    entries, removed = clean_provider_output(raw)
    logger.info("OCR read (uid=%s, mode=%s, provider=%s, %dx%d, entries=%d, unresolved=%d, removed=%d)", uid,
                access.mode, provider_id, image.width, image.height, len(entries), sum(e.unresolved for e in entries),
                removed)
    if not entries:
        raise OcrError(NO_RESULTS)
    return profiles.store_ocr_draft(uid, entries, "developer_demo" if access.mode == MODE_DEMO else "provider")
