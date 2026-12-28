# backend/tests/test_student_ocr.py
"""
Student Batch 1B: result-slip reading (routes/student_ocr.py, services/ocr_service.py, services/ocr_providers.py).

Run from the backend directory:
    python -m unittest tests.test_student_ocr -v

Safety: the in-memory Firestore fake from tests/test_academic_profile.py; token verification patched with fake
tokens; every provider is a local fake or an httpx.MockTransport. No Firebase app, emulator, network, credential,
AI provider or real image is used: test images are synthetic, built here (Pillow for decodable images; hand-built
header-only byte strings to show that decoding refuses what header checks alone would accept).
"""
import asyncio
import datetime
import functools
import io
import json
import logging
import hashlib
import struct
import sys
import tempfile
import threading
import time
import unittest
import zlib
from dataclasses import replace
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

import httpx  # noqa: E402
from PIL import Image, ImageDraw, PngImagePlugin  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from routes import student_academic_profile as profile_routes  # noqa: E402
from routes import student_ocr as ocr_routes  # noqa: E402
from services import ocr_providers as providers  # noqa: E402
from services import ocr_service as ocr  # noqa: E402
from tests.test_academic_profile import TODAY, FakeFirestore, payload  # noqa: E402
from tests.test_auth import ACTIVE_ACCESS_LOOKUP, OTHER_STUDENT_UID, STUDENT_UID, bearer, fake_verify_id_token  # noqa: E402

STATUS_URL, CONSENT_URL, UPLOAD_URL = "/api/me/ocr/status", "/api/me/ocr/consent", "/api/me/ocr/result-slip"
PROFILE_URL = "/api/me/academic-profile"
STUDENT, OTHER = bearer("student-token"), bearer("other-student-token")
SECRET_KEY = "test-placeholder-key-must-never-appear"
PERSONAL = "ALI BIN FIKSYEN"


def verify(token, **kwargs):
    if token == "other-student-token":
        return {"uid": OTHER_STUDENT_UID, "email": "other@example.test"}
    return fake_verify_id_token(token, **kwargs)


# --------------------------------------------------------------------------------------------- synthetic images
METADATA_MARKER = "FIKSYEN-LOKASI-3.1390N-101.6869E"     # stands in for GPS/EXIF/text metadata in an upload


def _picture(width, height):
    image = Image.new("RGB", (width, height), (250, 250, 250))
    draw = ImageDraw.Draw(image)
    for row in range(0, height, 40):
        draw.line([(20, row), (width - 20, row)], fill=(30, 30, 30), width=2)
        draw.text((30, row + 10), f"SUBJEK {row} GRED A", fill=(0, 0, 0))
    return image


@functools.lru_cache(maxsize=None)
def make_png(width=800, height=600, padding=2048):
    """A real, decodable PNG with a text chunk (metadata) of `padding` bytes."""
    info = PngImagePlugin.PngInfo()
    info.add_text("Comment", METADATA_MARKER + "x" * padding)
    out = io.BytesIO()
    _picture(width, height).save(out, format="PNG", pnginfo=info)
    return out.getvalue()


@functools.lru_cache(maxsize=None)
def make_jpeg(width=800, height=600, orientation=1):
    """A real JPEG carrying EXIF (an Artist tag with the marker, and the orientation)."""
    exif = Image.Exif()
    exif[0x013B] = METADATA_MARKER            # Artist
    exif[0x0112] = orientation                # Orientation
    out = io.BytesIO()
    _picture(width, height).save(out, format="JPEG", quality=85, exif=exif.tobytes(), comment=METADATA_MARKER)
    return out.getvalue()


@functools.lru_cache(maxsize=None)
def make_webp(width=800, height=600):
    out = io.BytesIO()
    _picture(width, height).save(out, format="WEBP", quality=80)
    return out.getvalue()


def make_animated_png(width=800, height=600):
    out = io.BytesIO()
    _picture(width, height).save(out, format="PNG", save_all=True,
                                 append_images=[Image.new("RGB", (width, height), (0, 0, 0))])
    return out.getvalue()


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def header_png(width=800, height=600, padding=2048):
    """Valid PNG structure (signature, IHDR with CRC, IEND) but pixel data that cannot be decoded."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"tEXt", b"Comment\x00" + b"x" * padding)
            + _chunk(b"IDAT", zlib.compress(b"\x00" * 64)) + _chunk(b"IEND", b""))


def header_jpeg(width=800, height=600, padding=2048):
    """Valid JPEG markers and frame header, but no decodable scan."""
    comment = b"\xff\xfe" + struct.pack(">H", padding + 2) + b"y" * padding
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 17, 8, height, width, 3) + b"\x01\x22\x00\x02\x11\x01\x03\x11\x01"
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + comment + sof + \
        b"\xff\xda\x00\x08\x01\x01\x00\x00\x3f\x00" + b"\x12" * 64 + b"\xff\xd9"


def header_webp(width=800, height=600, padding=2048):
    """A RIFF/WEBP container with a VP8X header but no image data."""
    body = b"WEBP" + b"VP8X" + struct.pack("<I", 10) + b"\x00\x00\x00\x00" + \
        (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little") + b"JUNK" + struct.pack("<I", padding) + \
        b"z" * padding
    return b"RIFF" + struct.pack("<I", len(body)) + body


class FakeProvider:
    def __init__(self, output=None, error=None, delay=0.0):
        self.output, self.error, self.delay, self.calls, self.images = output, error, delay, [], []

    async def extract(self, image, mime_type):
        self.calls.append((len(image), mime_type))
        self.images.append(image)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.output


GOOD_OUTPUT = [
    {"subject": "BAHASA MELAYU", "grade": "A"}, {"subject": "SEJARAH", "grade": "B"},
    {"subject": "PEND. ISLAM", "grade": "B+"}, {"subject": "MATEMATIK", "grade": "A-", "confidence": 0.4},
    {"subject": f"NAMA: {PERSONAL}", "grade": ""}, {"subject": "NO. K/P 010101-14-1234", "grade": ""},
    {"subject": "FIZIK", "grade": "C+ 123456"}, {"name": PERSONAL},
]


class OcrTestCase(unittest.TestCase):
    provider_env = ""
    permitted = False

    def setUp(self):
        self.db = FakeFirestore()
        self.db.seed_user(STUDENT_UID, "spm_leaver")
        self.db.seed_user(OTHER_STUDENT_UID, "spm_leaver")
        self.provider = FakeProvider(output=list(GOOD_OUTPUT))
        self.build = mock.Mock(return_value=self.provider)
        policies = dict(providers.POLICIES)
        if self.permitted:        # a provider permitted for students: never true of a real provider today
            policies[providers.GEMINI] = replace(policies[providers.GEMINI], student_use_permitted=True)
        for target, kwargs in (("services.academic_profile_service._get_db", {"return_value": self.db}),
                               ("services.ocr_service._get_db", {"return_value": self.db}),
                               ("services.academic_profile_service._now", {"return_value": TODAY}),
                               ("services.ocr_service.build_provider", {"new": self.build}),
                               ("services.ocr_providers.POLICIES", {"new": policies}),
                               ("core.auth.firebase_auth.verify_id_token", {"side_effect": verify}),
                               ("core.auth._ensure_firebase_app", {}),
                               ("core.student_access.read_record_or_refuse", {"return_value": ACTIVE_ACCESS_LOOKUP})):
            patcher = mock.patch(target, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = mock.patch.dict("os.environ", {"ROUTE2UNIKL_OCR_PROVIDER": self.provider_env,
                                             "ROUTE2UNIKL_OCR_GEMINI_API_KEY": SECRET_KEY})
        env.start()
        self.addCleanup(env.stop)
        ocr.RATE_LIMITER.reset()
        app = FastAPI()
        app.include_router(ocr_routes.router, prefix="/api/me/ocr")
        app.include_router(profile_routes.router, prefix="/api/me")
        self.client = TestClient(app)
        for name in ("services.academic_profile_service", "services.ocr_service", "auth", "core.student_access"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def consent(self, headers=STUDENT, accepted=True, **changes):
        notice = ocr.consent_notice()
        body = {"version": notice["version"], "purpose": notice["purpose"], "provider": notice["provider"],
                "accepted": accepted, **changes}
        return self.client.post(CONSENT_URL, json=body, headers=headers)

    def upload(self, data=None, content_type="image/png", headers=STUDENT):
        return self.client.post(UPLOAD_URL, content=make_png() if data is None else data,
                                headers={**headers, "Content-Type": content_type})

    def code(self, response):
        return response.json()["detail"]["code"]

    def results_doc(self, uid=STUDENT_UID):
        return self.db.docs.get(("results", uid))


# --------------------------------------------------------------------------------------------- provider policy
class DisabledByDefaultTests(OcrTestCase):
    def test_no_provider_configured_means_no_upload(self):
        status = self.client.get(STATUS_URL, headers=STUDENT).json()
        self.assertEqual((status["enabled"], status["reason"]), (False, "Result-slip reading is switched off on this server."))
        self.assertEqual(self.consent().status_code, 200)          # consent can be given, but it enables nothing
        response = self.upload()
        self.assertEqual((response.status_code, self.code(response)), (503, "OCR_UNAVAILABLE"))
        self.assertIn("manually", response.json()["detail"]["message"])
        self.build.assert_not_called()
        self.assertIsNone(self.results_doc())

    def test_unknown_provider_value_is_disabled(self):
        with mock.patch.dict("os.environ", {"ROUTE2UNIKL_OCR_PROVIDER": "Gemini"}):
            self.assertFalse(self.client.get(STATUS_URL, headers=STUDENT).json()["enabled"])


class GeminiBlockedForStudentsTests(OcrTestCase):
    provider_env = "gemini"

    def test_gemini_with_a_key_is_still_refused_for_students(self):
        status = self.client.get(STATUS_URL, headers=STUDENT).json()
        self.assertFalse(status["enabled"])
        self.assertIn("18", status["reason"])
        self.assertEqual(status["notice"]["provider_label"], "Google Gemini API (Google AI Studio)")
        self.assertNotIn(SECRET_KEY, json.dumps(status))
        self.consent()
        self.assertEqual(self.code(self.upload()), "OCR_UNAVAILABLE")
        self.build.assert_not_called()

    def test_real_policy_register_blocks_gemini_and_permits_cloud_vision(self):
        self.assertFalse(providers.POLICIES[providers.GEMINI].student_use_permitted)
        self.assertTrue(providers.POLICIES[providers.CLOUD_VISION].student_use_permitted)
        self.assertTrue(providers.POLICIES[providers.CLOUD_VISION].implemented)


# --------------------------------------------------------------------------------------------- consent
class ConsentTests(OcrTestCase):
    provider_env = "gemini"
    permitted = True

    def test_accepted_consent_is_recorded_server_side_with_a_server_timestamp(self):
        response = self.consent()
        self.assertEqual(response.status_code, 200, response.text)
        stored = self.db.docs[("ocr_consents", STUDENT_UID)]
        self.assertEqual({k: stored[k] for k in ("version", "purpose", "provider", "decision")},
                         {"version": ocr.CONSENT_VERSION, "purpose": "spm_result_slip_reading", "provider": "gemini",
                          "decision": "accepted"})
        self.assertIsInstance(stored["recordedAt"], datetime.datetime)
        self.assertEqual(set(stored), {"version", "purpose", "provider", "decision", "recordedAt"})
        self.assertTrue(response.json()["consent"]["valid"])

    def test_the_browser_cannot_supply_the_timestamp_or_other_fields(self):
        for extra in ({"recordedAt": "2020-01-01"}, {"uid": OTHER_STUDENT_UID}, {"decision": "accepted"}):
            with self.subTest(extra=extra):
                self.assertEqual(self.consent(**extra).status_code, 422)
        self.assertEqual(self.db.writes, [])

    def test_declined_consent_is_recorded_and_blocks_upload(self):
        self.assertEqual(self.consent(accepted=False).status_code, 200)
        self.assertEqual(self.db.docs[("ocr_consents", STUDENT_UID)]["decision"], "declined")
        self.assertEqual(self.code(self.upload()), "OCR_CONSENT_REQUIRED")
        self.assertEqual(self.provider.calls, [])

    def test_missing_consent_blocks_upload(self):
        response = self.upload()
        self.assertEqual((response.status_code, self.code(response)), (409, "OCR_CONSENT_REQUIRED"))

    def test_consent_for_another_notice_is_refused_and_old_consent_is_outdated(self):
        response = self.consent(version="ocr-consent-2020-01-01-v0")
        self.assertEqual((response.status_code, self.code(response)), (409, "OCR_CONSENT_OUTDATED"))
        self.assertEqual(self.consent(provider="google_cloud_vision").status_code, 409)
        self.assertEqual(self.db.writes, [])
        self.db.docs[("ocr_consents", STUDENT_UID)] = {"version": "ocr-consent-2020-01-01-v0", "purpose": ocr.CONSENT_PURPOSE,
                                                       "provider": "gemini", "decision": "accepted",
                                                       "recordedAt": TODAY}
        self.assertTrue(self.client.get(STATUS_URL, headers=STUDENT).json()["consent"]["outdated"])
        self.assertEqual(self.code(self.upload()), "OCR_CONSENT_OUTDATED")

    def test_notice_does_not_guarantee_accuracy_and_v2_consent_is_outdated(self):
        self.assertEqual(ocr.CONSENT_VERSION, "ocr-consent-2026-12-10-v3")
        notice = " ".join(section["text"] for section in ocr.consent_notice()["sections"])
        self.assertNotIn("never guessed", notice)
        for statement in ("automated and can be wrong", "check every subject and grade"):
            self.assertIn(statement, notice)
        self.db.docs[("ocr_consents", STUDENT_UID)] = {"version": "ocr-consent-2026-12-06-v2", "purpose": ocr.CONSENT_PURPOSE,
                                                       "provider": "gemini", "decision": "accepted",
                                                       "recordedAt": TODAY}
        self.assertTrue(self.client.get(STATUS_URL, headers=STUDENT).json()["consent"]["outdated"])

    def test_a_provider_change_makes_consent_outdated(self):
        self.consent()
        with mock.patch.dict("os.environ", {"ROUTE2UNIKL_OCR_PROVIDER": "google_cloud_vision"}):
            self.assertFalse(self.client.get(STATUS_URL, headers=STUDENT).json()["consent"]["valid"])

    def test_manual_entry_needs_no_consent(self):
        self.assertEqual(self.client.put(PROFILE_URL, json=payload(), headers=STUDENT).status_code, 200)
        self.consent(accepted=False)
        self.assertEqual(self.client.put(PROFILE_URL, json=payload(expected_revision=1), headers=STUDENT).status_code, 200)


# --------------------------------------------------------------------------------------------- uploads
class UploadTests(OcrTestCase):
    provider_env = "gemini"
    permitted = True

    def setUp(self):
        super().setUp()
        self.consent()

    def test_unauthenticated_requests_are_401_before_any_read(self):
        self.db.calls.clear()
        for method, url in (("get", STATUS_URL), ("post", CONSENT_URL), ("post", UPLOAD_URL)):
            with self.subTest(url=url):
                self.assertEqual(getattr(self.client, method)(url).status_code, 401)
        self.assertEqual(self.db.calls, [])

    def test_successful_reading_creates_an_unconfirmed_draft_without_personal_data(self):
        with self.assertLogs("services.ocr_service", level="INFO") as logs:
            logging.getLogger("services.ocr_service").setLevel(logging.INFO)
            response = self.upload()
        self.assertEqual(response.status_code, 200, response.text)
        draft = self.results_doc()["ocrDraft"]
        self.assertEqual((draft["status"], draft["origin"]), ("ocr_unconfirmed", "provider"))
        texts = [e["text"] for e in draft["entries"]]
        self.assertEqual(texts, ["BAHASA MELAYU", "SEJARAH", "PEND. ISLAM", "MATEMATIK", "FIZIK"])
        self.assertEqual(draft["entries"][4], {"text": "FIZIK", "grade": "", "gradeUnresolved": True},
                         "a grade with a long number is dropped and left for the student")
        self.assertNotIn(PERSONAL, json.dumps(self.results_doc(), default=str))
        self.assertNotIn("010101", json.dumps(self.results_doc(), default=str))
        self.assertIsNone(response.json()["profile"], "a reading is never the profile")
        entries = response.json()["ocr_draft"]["entries"]
        self.assertEqual(entries[2]["suggested_subject_ids"], ["PENDIDIKAN_ISLAM"])
        [(size, mime)] = self.provider.calls
        self.assertEqual(mime, "image/png")
        self.assertNotIn(METADATA_MARKER.encode(), self.provider.images[0], "metadata is removed before sending")
        log_text = "\n".join(logs.output)
        for forbidden in (PERSONAL, "SEJARAH", "PEND. ISLAM", "IHDR", SECRET_KEY, METADATA_MARKER):
            self.assertNotIn(forbidden, log_text)

    def test_the_image_is_not_stored(self):
        self.upload()
        stored = json.dumps({str(k): v for k, v in self.db.docs.items()}, default=str)
        self.assertNotIn("IHDR", stored)
        self.assertNotIn("xxxxxxxx", stored)
        self.assertEqual({w[1] for w in self.db.writes}, {"ocr_consents", "results"})

    def test_an_existing_profile_is_preserved_until_confirmation(self):
        self.assertEqual(self.client.put(PROFILE_URL, json=payload(), headers=STUDENT).status_code, 200)
        before = self.results_doc()["academicProfile"]
        mirror = self.results_doc()["results"]
        self.assertEqual(self.upload().status_code, 200)
        after = self.results_doc()
        self.assertEqual((after["academicProfile"], after["results"]), (before, mirror))
        self.assertIn("ocrDraft", after)
        confirmed = self.client.post(f"{PROFILE_URL}/ocr-draft/confirm", headers=STUDENT,
                                     json=payload(expected_revision=1))
        self.assertEqual(confirmed.json()["profile"]["source"], "ocr_confirmed")

    def test_formats_sizes_and_dimensions_are_checked_before_the_provider(self):
        cases = {
            "gif": (b"GIF89a" + b"\x00" * 2000, "image/gif", 415, "OCR_UNSUPPORTED_IMAGE_TYPE"),
            "no type": (make_png(), "application/octet-stream", 415, "OCR_UNSUPPORTED_IMAGE_TYPE"),
            "jpeg sent as png": (make_jpeg(), "image/png", 422, "OCR_INVALID_IMAGE"),
            "png sent as webp": (make_png(), "image/webp", 422, "OCR_INVALID_IMAGE"),
            "png headers, undecodable pixels": (header_png(), "image/png", 422, "OCR_INVALID_IMAGE"),
            "jpeg headers, no scan data": (header_jpeg(), "image/jpeg", 422, "OCR_INVALID_IMAGE"),
            "webp container, no image": (header_webp(), "image/webp", 422, "OCR_INVALID_IMAGE"),
            "animated png": (make_animated_png(), "image/png", 422, "OCR_INVALID_IMAGE"),
            "text as png": (b"not an image " * 200, "image/png", 422, "OCR_INVALID_IMAGE"),
            "truncated png": (make_png()[:-12], "image/png", 422, "OCR_INVALID_IMAGE"),
            "tiny png": (make_png(100, 100), "image/png", 422, "OCR_IMAGE_DIMENSIONS"),
            "huge png": (header_png(9000, 400), "image/png", 422, "OCR_IMAGE_DIMENSIONS"),
            "too many pixels": (header_png(6000, 5000), "image/png", 422, "OCR_IMAGE_DIMENSIONS"),
            "oversized": (header_png(padding=ocr.MAX_IMAGE_BYTES), "image/png", 413, "OCR_IMAGE_TOO_LARGE"),
        }
        for label, (data, content_type, status, code) in cases.items():
            with self.subTest(label):
                ocr.RATE_LIMITER.reset()
                response = self.upload(data, content_type)
                self.assertEqual((response.status_code, self.code(response)), (status, code))
        self.assertEqual(self.provider.calls, [])
        self.assertIsNone(self.results_doc())

    def test_jpeg_and_webp_are_accepted(self):
        for data, content_type in ((make_jpeg(), "image/jpeg"), (make_webp(), "image/webp")):
            with self.subTest(content_type):
                self.assertEqual(self.upload(data, content_type).status_code, 200)

    def test_provider_timeout_failure_and_invalid_output(self):
        cases = (
            (FakeProvider(delay=1.0), 504, "OCR_TIMEOUT"),
            (FakeProvider(error=providers.OcrProviderError(providers.PROVIDER_FAILED, 500)), 502, "OCR_PROVIDER_FAILED"),
            (FakeProvider(output="not a list"), 502, "OCR_INVALID_RESPONSE"),
            (FakeProvider(output={"text": "x"}), 502, "OCR_INVALID_RESPONSE"),
            (FakeProvider(output=[]), 422, "OCR_NO_RESULTS"),
            (FakeProvider(output=[{"subject": f"NAMA {PERSONAL}"}, {"subject": "999999-99-9999"}]), 422, "OCR_NO_RESULTS"),
        )
        with mock.patch.object(ocr, "PROVIDER_TIMEOUT_SECONDS", 0.05):
            for provider, status, code in cases:
                with self.subTest(code=code):
                    ocr.RATE_LIMITER.reset()
                    self.build.return_value = provider
                    response = self.upload()
                    self.assertEqual((response.status_code, self.code(response)), (status, code))
                    self.assertIn("manually", response.json()["detail"]["message"])
        self.assertIsNone(self.results_doc())

    def test_identity_comes_from_the_token_only(self):
        response = self.upload(headers=OTHER)                       # the other student has not consented
        self.assertEqual(self.code(response), "OCR_CONSENT_REQUIRED")
        self.assertEqual(self.upload().status_code, 200)
        self.assertIsNone(self.results_doc(OTHER_STUDENT_UID))
        self.assertNotIn(("ocr_consents", OTHER_STUDENT_UID), self.db.docs)
        self.assertEqual(self.client.post(f"{UPLOAD_URL}/{OTHER_STUDENT_UID}", headers=STUDENT).status_code, 404)

    def test_school_grade_accounts_cannot_upload_a_result_slip(self):
        self.db.seed_user(STUDENT_UID, "form_4_5")
        self.assertEqual(self.code(self.upload()), "OCR_NOT_APPLICABLE")

    def test_rate_limit(self):
        self.build.return_value = FakeProvider(output=[{"subject": "SEJARAH", "grade": "A"}])
        statuses = [self.upload().status_code for _ in range(ocr.USER_LIMIT + 1)]
        self.assertEqual(statuses, [200] * ocr.USER_LIMIT + [429])
        limiter = ocr.RateLimiter()
        for i in range(ocr.USER_LIMIT):
            self.assertTrue(limiter.allow("u", now=0.0 + i))
        self.assertFalse(limiter.allow("u", now=10.0))
        self.assertTrue(limiter.allow("u", now=ocr.USER_WINDOW_SECONDS + 1.0))


# --------------------------------------------------------------------------------------------- units
class ImageInspectionTests(unittest.TestCase):
    def test_dimensions_from_the_bytes(self):
        self.assertEqual(ocr.inspect_image(header_png(800, 600), "image/png"), ("image/png", 800, 600))
        self.assertEqual(ocr.inspect_image(header_jpeg(1024, 768), "image/jpeg; charset=x"), ("image/jpeg", 1024, 768))
        self.assertEqual(ocr.inspect_image(header_webp(640, 480), "image/webp"), ("image/webp", 640, 480))
        self.assertEqual(ocr.inspect_image(make_webp(640, 480), "image/webp"), ("image/webp", 640, 480))

    def test_corrupted_headers_are_refused(self):
        png = bytearray(header_png())
        png[20] ^= 0xFF                                            # IHDR changed: CRC mismatch
        for data, mime in ((bytes(png), "image/png"), (header_webp()[:-10], "image/webp"),
                           (header_jpeg()[:-2], "image/jpeg")):
            with self.subTest(mime=mime), self.assertRaises(ocr.OcrError) as ctx:
                ocr.inspect_image(data, mime)
            self.assertEqual(ctx.exception.code, "OCR_INVALID_IMAGE")


class OutputFilterTests(unittest.TestCase):
    def test_only_subject_and_grade_strings_survive(self):
        entries, removed = ocr.clean_provider_output({"subjects": GOOD_OUTPUT, "student_name": PERSONAL})
        self.assertEqual(len(entries), 5)
        self.assertEqual(removed, 3)
        self.assertNotIn(PERSONAL, json.dumps(entries))
        for text in ("ANGKA GILIRAN AB123", "john@example.test", "SEKOLAH MENENGAH FIKSYEN", "1234567"):
            self.assertTrue(ocr.looks_like_personal_data(text), text)
        for text in ("BAHASA MELAYU", "MATEMATIK TAMBAHAN 3472", "PEND. ISLAM"):
            self.assertFalse(ocr.looks_like_personal_data(text), text)

    def test_unusable_shapes(self):
        for raw in ("text", None, 5, {"results": []}):
            with self.subTest(raw=raw), self.assertRaises(providers.OcrProviderError):
                ocr.clean_provider_output(raw)


class PrepareImageTests(unittest.TestCase):
    """Actual decoding (Pillow, requirements-ocr.txt) after the header checks, and a metadata-free re-encode."""

    def test_real_images_are_decoded_and_re_encoded_without_metadata(self):
        for data, mime, sent in ((make_png(), "image/png", "image/png"), (make_jpeg(), "image/jpeg", "image/jpeg"),
                                 (make_webp(), "image/webp", "image/png")):
            with self.subTest(mime=mime):
                prepared = ocr.prepare_image(data, mime)
                self.assertEqual((prepared.mime, prepared.width, prepared.height), (sent, 800, 600))
                self.assertNotIn(METADATA_MARKER.encode(), prepared.data)
                with Image.open(io.BytesIO(prepared.data)) as decoded:
                    self.assertEqual(decoded.size, (800, 600))
                    self.assertFalse(decoded.getexif(), "no EXIF in what is sent")
                    self.assertNotIn("Comment", decoded.info)

    def test_exif_orientation_is_applied_before_sending(self):
        prepared = ocr.prepare_image(make_jpeg(800, 600, orientation=6), "image/jpeg")   # rotate 90 degrees
        self.assertEqual((prepared.width, prepared.height), (600, 800))

    def test_header_valid_but_undecodable_images_are_refused(self):
        truncated = bytearray(make_png())
        idat = truncated.index(b"IDAT")
        truncated[idat + 40:idat + 60] = b"\x00" * 20            # pixel data damaged (chunk CRC now wrong)
        for data, mime in ((header_png(), "image/png"), (header_jpeg(), "image/jpeg"), (header_webp(), "image/webp"),
                           (bytes(truncated), "image/png"), (make_animated_png(), "image/png")):
            with self.subTest(mime=mime, size=len(data)):
                ocr.inspect_image(data, mime)                    # the header checks alone accept it
                with self.assertRaises(ocr.OcrError) as ctx:
                    ocr.prepare_image(data, mime)
                self.assertEqual(ctx.exception.code, "OCR_INVALID_IMAGE")

    def test_without_pillow_reading_is_unavailable_never_unchecked(self):
        with mock.patch.object(ocr, "_pillow", return_value=None):
            self.assertFalse(ocr.image_decoder_available())
            with self.assertRaises(ocr.OcrError) as ctx:
                ocr.prepare_image(make_png(), "image/png")
            self.assertEqual(ctx.exception.code, "OCR_UNAVAILABLE")
            policies = dict(providers.POLICIES)
            policies[providers.GEMINI] = replace(policies[providers.GEMINI], student_use_permitted=True)
            with mock.patch.dict("os.environ", {"ROUTE2UNIKL_OCR_PROVIDER": "gemini"}), \
                    mock.patch.object(providers, "POLICIES", policies):
                self.assertEqual(ocr.provider_status(),
                                 {"enabled": False, "reason": "Image checking is not available on this server."})

    def test_decoding_is_limited_to_a_few_at_a_time(self):
        for _ in range(ocr.DECODE_SLOTS):
            ocr._DECODE_SEMAPHORE.acquire()
        done = threading.Event()
        worker = threading.Thread(target=lambda: (ocr.prepare_image(make_png(), "image/png"), done.set()))
        try:
            worker.start()
            self.assertFalse(done.wait(0.2), "a decode waits while every slot is in use")
        finally:
            for _ in range(ocr.DECODE_SLOTS):
                ocr._DECODE_SEMAPHORE.release()
        self.assertTrue(done.wait(5))
        worker.join()


class UnresolvedGradeTests(OcrTestCase):
    """Correction 2 and 7: uncertain grades are never accepted, never cleaned up, and block confirmation."""
    provider_env = "gemini"
    permitted = True

    AMBIGUOUS = [
        {"subject": "BAHASA MELAYU", "grade": "A", "grade_status": "clear"},
        {"subject": "BAHASA INGGERIS", "grade": "", "grade_status": "missing"},
        {"subject": "PENDIDIKAN MORAL", "grade": "B?", "grade_status": "unclear"},
        {"subject": "SEJARAH", "grade": "TH", "grade_status": "clear"},
        {"subject": "MATEMATIK", "grade": "A/B", "grade_status": "unclear"},
        {"subject": "MATEMATIK TAMBAHAN", "grade": "C", "grade_status": "clear"},
    ]

    def test_filter_marks_every_uncertain_grade_and_strips_nothing(self):
        cases = (
            ({"subject": "SAINS", "grade": "B?", "grade_status": "unclear"}, ("B?", True)),
            ({"subject": "SAINS", "grade": "B", "grade_status": "unclear"}, ("B", True)),     # status wins
            ({"subject": "SAINS", "grade": "A/B"}, ("A/B", True)),                            # no status: strict
            ({"subject": "SAINS", "grade": "B?"}, ("B?", True)),
            ({"subject": "SAINS", "grade": "A (CEMERLANG)"}, ("A (CEMERLANG)", True)),
            ({"subject": "SAINS", "grade": "", "grade_status": "missing"}, ("", True)),
            ({"subject": "SAINS"}, ("", True)),
            ({"subject": "SAINS", "grade": "A-", "grade_status": "clear"}, ("A-", False)),
            ({"subject": "SAINS", "grade": "th", "grade_status": "clear"}, ("th", False)),
            ({"subject": "SAINS", "grade": "B+"}, ("B+", False)),                              # v1 output shape
            ({"subject": "SAINS", "grade": "A", "grade_status": "certain"}, ("A", True)),       # unknown status
        )
        for item, expected in cases:
            with self.subTest(item=item):
                [entry], _removed = ocr.clean_provider_output([item])
                self.assertEqual((entry.grade, entry.unresolved), expected)

    def test_rows_with_unresolved_grades_are_kept_and_mathematics_stays_distinct(self):
        entries, removed = ocr.clean_provider_output(self.AMBIGUOUS)
        self.assertEqual(removed, 0)
        self.assertEqual([(e.subject, e.grade, e.unresolved) for e in entries], [
            ("BAHASA MELAYU", "A", False), ("BAHASA INGGERIS", "", True), ("PENDIDIKAN MORAL", "B?", True),
            ("SEJARAH", "TH", False), ("MATEMATIK", "A/B", True), ("MATEMATIK TAMBAHAN", "C", False)])

    def test_review_highlights_unresolved_grades_and_confirmation_needs_a_correction(self):
        self.consent()
        self.build.return_value = FakeProvider(output=list(self.AMBIGUOUS))
        response = self.upload()
        self.assertEqual(response.status_code, 200, response.text)
        draft = response.json()["ocr_draft"]
        self.assertEqual(draft["grades_needing_correction"], 3)
        view = {e["text"]: (e["normalised_grade"], e["grade_needs_correction"], e["grade"]) for e in draft["entries"]}
        self.assertEqual(view["PENDIDIKAN MORAL"], (None, True, "B?"))
        self.assertEqual(view["MATEMATIK"], (None, True, "A/B"))
        self.assertEqual(view["BAHASA INGGERIS"], (None, True, ""))
        self.assertEqual(view["SEJARAH"], ("TH", False, "TH"))
        self.assertEqual(view["MATEMATIK TAMBAHAN"], ("C", False, "C"))
        stored = self.results_doc()["ocrDraft"]["entries"]
        self.assertEqual([e.get("gradeUnresolved", False) for e in stored], [False, True, True, False, True, False])

        confirm_url = f"{PROFILE_URL}/ocr-draft/confirm"
        unchanged = payload(results=[{"subject_id": "BAHASA_MELAYU", "grade": "A"},
                                     {"subject_id": "MATEMATIK", "grade": "A/B"}])
        refused = self.client.post(confirm_url, headers=STUDENT, json=unchanged)
        self.assertEqual(refused.status_code, 422)
        self.assertNotIn("academicProfile", self.results_doc())
        self.assertIn("ocrDraft", self.results_doc(), "the reading stays for correction")
        corrected = payload(results=[{"subject_id": "BAHASA_MELAYU", "grade": "A"},
                                     {"subject_id": "MATEMATIK", "grade": "B"}])
        accepted = self.client.post(confirm_url, headers=STUDENT, json=corrected)
        self.assertEqual(accepted.status_code, 200, accepted.text)
        self.assertNotIn("ocrDraft", self.results_doc())


class RetentionTests(OcrTestCase):
    """Correction 6: what happens to an expired reading (no scheduled deletion; removed with the next save)."""
    provider_env = "gemini"
    permitted = True

    def expire(self):
        self.results_doc()["ocrDraft"]["expiresAt"] = TODAY - datetime.timedelta(days=1)

    def test_an_expired_reading_cannot_be_confirmed_and_goes_with_the_next_manual_save(self):
        self.consent()
        self.assertEqual(self.upload().status_code, 200)
        self.expire()
        view = self.client.get(PROFILE_URL, headers=STUDENT).json()["ocr_draft"]
        self.assertTrue(view["expired"])
        confirm = self.client.post(f"{PROFILE_URL}/ocr-draft/confirm", headers=STUDENT, json=payload())
        self.assertEqual(confirm.json()["detail"]["code"], "OCR_DRAFT_EXPIRED")
        self.assertIn("ocrDraft", self.results_doc(), "not deleted by reading it or by a refused confirmation")
        saved = self.client.put(PROFILE_URL, json=payload(), headers=STUDENT)
        self.assertEqual(saved.status_code, 200, saved.text)
        self.assertNotIn("ocrDraft", self.results_doc())
        self.assertIsNone(saved.json()["ocr_draft"])

    def test_a_current_reading_survives_a_manual_save_and_an_expired_one_can_be_discarded(self):
        self.consent()
        self.upload()
        self.assertEqual(self.client.put(PROFILE_URL, json=payload(), headers=STUDENT).status_code, 200)
        self.assertIn("ocrDraft", self.results_doc(), "only an expired reading is removed by a save")
        self.expire()
        self.assertEqual(self.client.post(f"{PROFILE_URL}/ocr-draft/discard", headers=STUDENT).status_code, 200)
        self.assertNotIn("ocrDraft", self.results_doc())

    def test_consent_records_are_part_of_account_deletion(self):
        from services import account_action_service as actions
        self.assertIn(ocr.CONSENTS_COLLECTION, actions.STUDENT_DATA_COLLECTIONS)
        notice = " ".join(section["text"] for section in ocr.consent_notice()["sections"])
        for statement in ("does not save your image", "removed when you next save", "not deleted automatically",
                          "Deleting your account deletes both", "location"):
            self.assertIn(statement, notice)


class DeveloperDemoTests(OcrTestCase):
    """AR.3: the local developer demonstration. Off by default; emulator only; listed developer uids only; consent
    still required; only the approved fictional fixtures (byte-identical) ever reach the provider."""
    provider_env = ""

    def setUp(self):
        super().setUp()
        ocr._load_fixture_hashes.cache_clear()
        self.addCleanup(ocr._load_fixture_hashes.cache_clear)
        self.fixtures = self.make_fixtures()
        self.environment_ok = mock.patch.object(ocr, "_demo_environment_ok", return_value=True)
        self.environment_ok.start()
        self.addCleanup(self.environment_ok.stop)

    def make_fixtures(self):
        temp = tempfile.TemporaryDirectory()            # the system temp directory: outside the repository
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        manifest = {}
        for index, name in enumerate(sorted(ocr.DEMO_FIXTURE_NAMES)):
            data = make_jpeg(820 + index, 600) if name.endswith(".jpg") else make_png(800 + index, 600)
            (directory / name).write_bytes(data)
            manifest[name] = {"sha256": hashlib.sha256(data).hexdigest()}
        (directory / ocr.DEMO_MANIFEST).write_text(json.dumps({"images": manifest}), encoding="utf-8")
        return directory

    def demo_env(self, **changes):
        env = {ocr.DEMO_MODE_ENV: ocr.DEMO_MODE_VALUE, ocr.DEMO_UIDS_ENV: STUDENT_UID,
               ocr.DEMO_FIXTURES_ENV: str(self.fixtures), ocr.GEMINI_KEY_ENV: SECRET_KEY}
        env.update(changes)
        return mock.patch.dict("os.environ", env)

    def fixture(self, name="fictional_slip_clear.png"):
        return (self.fixtures / name).read_bytes()

    def status(self, headers=STUDENT):
        return self.client.get(STATUS_URL, headers=headers).json()

    def test_off_by_default_even_for_a_listed_developer(self):
        with mock.patch.dict("os.environ", {ocr.DEMO_UIDS_ENV: STUDENT_UID, ocr.DEMO_FIXTURES_ENV: str(self.fixtures)}):
            status = self.status()
            self.assertEqual((status["enabled"], status["mode"]), (False, None))
            self.consent()
            self.assertEqual(self.code(self.upload(self.fixture())), "OCR_UNAVAILABLE")
        for wrong in ("1", "true", "fictional_slips_gemini ", "FICTIONAL_SLIPS_GEMINI"):
            with self.subTest(value=wrong), self.demo_env(**{ocr.DEMO_MODE_ENV: wrong}):
                self.assertFalse(self.status()["enabled"])
        self.build.assert_not_called()

    def test_only_listed_developers_and_others_are_not_told_it_exists(self):
        with self.demo_env():
            developer = self.status()
            self.assertEqual((developer["enabled"], developer["mode"], developer["reason"]),
                             (True, "developer_demo", None))
            other = self.status(OTHER)
            self.assertEqual((other["enabled"], other["mode"], other["reason"]),
                             (False, None, "Result-slip reading is switched off on this server."))
            self.consent(headers=OTHER)
            self.assertEqual(self.code(self.upload(self.fixture(), headers=OTHER)), "OCR_UNAVAILABLE")
        for listed in ("student@example.test", "", " , ", f"{STUDENT_UID}x"):
            with self.subTest(listed=listed), self.demo_env(**{ocr.DEMO_UIDS_ENV: listed}):
                self.assertFalse(self.status()["enabled"], "never by email, never by a near match")
        self.build.assert_not_called()

    def test_consent_is_still_required(self):
        with self.demo_env():
            self.assertEqual(self.code(self.upload(self.fixture())), "OCR_CONSENT_REQUIRED")
            self.consent(accepted=False)
            self.assertEqual(self.code(self.upload(self.fixture())), "OCR_CONSENT_REQUIRED")
        self.assertEqual(self.provider.calls, [])

    def test_an_approved_fictional_slip_becomes_an_unconfirmed_demonstration_draft(self):
        self.assertEqual(self.client.put(PROFILE_URL, json=payload(), headers=STUDENT).status_code, 200)
        before = self.results_doc()["academicProfile"]
        self.build.return_value = FakeProvider(output=list(UnresolvedGradeTests.AMBIGUOUS))
        with self.demo_env():
            self.consent()
            response = self.upload(self.fixture())
        self.assertEqual(response.status_code, 200, response.text)
        self.build.assert_called_once_with("gemini")
        draft = response.json()["ocr_draft"]
        self.assertEqual((draft["origin"], draft["grades_needing_correction"]), ("developer_demo", 3))
        self.assertEqual(self.results_doc()["academicProfile"], before, "never the profile before confirmation")

    def test_any_other_image_is_refused_before_the_provider(self):
        with self.demo_env():
            self.consent()
            for data, mime in ((make_png(1000, 700), "image/png"), (make_jpeg(), "image/jpeg"),
                               (self.fixture()[:-1] + b"\x00", "image/png")):
                with self.subTest(size=len(data)):
                    ocr.RATE_LIMITER.reset()
                    response = self.upload(data, mime)
                    self.assertEqual((response.status_code, self.code(response)), (422, "OCR_DEMO_FIXTURE_ONLY"))
                    self.assertIn("manually", response.json()["detail"]["message"])
        self.assertEqual(self.provider.calls, [])
        self.assertIsNone(self.results_doc())

    def test_rate_limit_and_school_accounts_still_apply(self):
        self.build.return_value = FakeProvider(output=[{"subject": "SEJARAH", "grade": "A", "grade_status": "clear"}])
        with self.demo_env():
            self.consent()
            statuses = [self.upload(self.fixture()).status_code for _ in range(ocr.USER_LIMIT + 1)]
            self.assertEqual(statuses, [200] * ocr.USER_LIMIT + [429])
            ocr.RATE_LIMITER.reset()
            self.db.seed_user(STUDENT_UID, "form_4_5")
            self.assertEqual(self.code(self.upload(self.fixture())), "OCR_NOT_APPLICABLE")

    def test_misconfiguration_fails_closed_with_a_reason_for_the_developer(self):
        inside = BACKEND_DIR / "scripts" / "ocr_dev"
        cases = {
            "relative fixture path": ({ocr.DEMO_FIXTURES_ENV: "fixtures"}, "fictional demonstration slips"),
            "fixtures inside the repository": ({ocr.DEMO_FIXTURES_ENV: str(inside)}, "fictional demonstration slips"),
            "no key": ({ocr.GEMINI_KEY_ENV: ""}, "API key"),
            "key with a pasted control character": ({ocr.GEMINI_KEY_ENV: "\x16" + SECRET_KEY}, "API key"),
            "key with a trailing newline": ({ocr.GEMINI_KEY_ENV: SECRET_KEY + "\n"}, "API key"),
            "another provider configured": ({"ROUTE2UNIKL_OCR_PROVIDER": "unknown_provider"}, "another provider"),
        }
        for label, (changes, reason) in cases.items():
            with self.subTest(label), self.demo_env(**changes):
                status = self.status()
                self.assertEqual((status["enabled"], status["mode"]), (False, "developer_demo"))
                self.assertIn(reason, status["reason"])
                self.assertNotIn(SECRET_KEY, json.dumps(status))
        with self.demo_env(), mock.patch.object(ocr, "_pillow", return_value=None):
            self.assertIn("Image checking", self.status()["reason"])
        self.build.assert_not_called()

    def test_a_tampered_or_unknown_fixture_set_is_refused(self):
        tampered = self.make_fixtures()
        (tampered / "fictional_slip_clear.png").write_bytes(make_png(900, 700))
        unknown = self.make_fixtures()
        manifest = json.loads((unknown / ocr.DEMO_MANIFEST).read_text(encoding="utf-8"))
        manifest["images"]["real_slip.png"] = manifest["images"]["fictional_slip_clear.png"]
        (unknown / ocr.DEMO_MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")
        for directory in (tampered, unknown, self.fixtures / "missing"):
            with self.subTest(directory=directory.name), self.demo_env(**{ocr.DEMO_FIXTURES_ENV: str(directory)}):
                self.assertIsNone(ocr.demo_fixture_hashes())
                self.assertFalse(self.status()["enabled"])

    def test_emulator_mode_only(self):
        self.environment_ok.stop()
        emulator = core_firebase.FirebaseConfig("emulator", "demo-route2unikl", "127.0.0.1:9099", "127.0.0.1:8080",
                                                "emulator")
        cases = {
            "not initialised": (None, False),
            "production": (core_firebase.FirebaseConfig("production", "route2unikl", None, None, "service_account"),
                           False),
            "staging": (core_firebase.FirebaseConfig("staging", "route2unikl-staging", None, None, "service_account"),
                        False),
            "emulator, non-demo project": (replace(emulator, project_id="route2unikl"), False),
            "emulator, remote host": (replace(emulator, firestore_emulator_host="10.0.0.5:8080"), False),
            "local emulators": (emulator, True),
        }
        for label, (config, expected) in cases.items():
            with self.subTest(label), mock.patch.object(core_firebase, "initialized_config", return_value=config):
                self.assertIs(ocr._demo_environment_ok(), expected)
        with self.demo_env(), mock.patch.object(core_firebase, "initialized_config", return_value=cases["production"][0]):
            status = self.status()
        self.assertEqual((status["enabled"], status["reason"]),
                         (False, "The developer demonstration runs only with the local Firebase emulators."))
        self.environment_ok.start()

    def test_students_remain_blocked_and_the_fixture_names_match_the_generator(self):
        self.assertFalse(providers.POLICIES["gemini"].student_use_permitted)
        sys.path.insert(0, str(BACKEND_DIR / "scripts" / "ocr_dev"))
        import fictional_slips
        self.assertEqual(ocr.DEMO_FIXTURE_NAMES, frozenset(f[1] for f in fictional_slips.FIXTURES))
        for value in ("AIza" + "x" * 35, SECRET_KEY):
            self.assertTrue(providers.valid_api_key(value))
        for value in ("", "short", "AIza" + "x" * 35 + "\r\n", "AIza x" + "x" * 30, "\x16AIza" + "x" * 35, None):
            self.assertFalse(providers.valid_api_key(value), repr(value))


class GeminiAdapterTests(unittest.TestCase):
    """The recovered Gemini call, against an httpx.MockTransport (no network)."""

    def provider(self, handler):
        return providers.GeminiOcrProvider(SECRET_KEY, transport=httpx.MockTransport(handler))

    def run_extract(self, provider):
        return asyncio.run(provider.extract(make_png(), "image/png"))

    def test_request_shape_key_in_header_not_url(self):
        seen = {}

        def handler(request):
            seen["url"], seen["key"] = str(request.url), request.headers.get("x-goog-api-key")
            seen["body"] = json.loads(request.content)
            text = json.dumps([{"subject": "SEJARAH", "grade": "A"}])
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": text}]}}]})
        self.assertEqual(self.run_extract(self.provider(handler)), [{"subject": "SEJARAH", "grade": "A"}])
        self.assertTrue(seen["url"].endswith("/models/gemini-3.5-flash-lite:generateContent"))
        self.assertNotIn(SECRET_KEY, seen["url"])
        self.assertEqual(seen["key"], SECRET_KEY)
        parts = seen["body"]["contents"][0]["parts"]
        self.assertEqual(parts[0]["text"], providers.EXTRACTION_PROMPT)
        self.assertEqual(parts[1]["inline_data"]["mime_type"], "image/png")
        self.assertEqual(seen["body"]["generationConfig"]["responseMimeType"], "application/json")
        self.assertNotIn(SECRET_KEY, repr(self.provider(handler)))

    def test_errors_carry_codes_only(self):
        def failing(request):
            return httpx.Response(429, text=f"quota exceeded for {PERSONAL}")

        def garbage(request):
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "not json"}]}}]})

        def slow(request):
            raise httpx.ReadTimeout("timeout", request=request)
        for handler, code in ((failing, "OCR_PROVIDER_FAILED"), (garbage, "OCR_INVALID_RESPONSE"), (slow, "OCR_TIMEOUT")):
            with self.subTest(code=code), self.assertRaises(providers.OcrProviderError) as ctx:
                self.run_extract(self.provider(handler))
            self.assertEqual(ctx.exception.code, code)
            self.assertNotIn(PERSONAL, str(ctx.exception))

    def test_no_key_no_provider(self):
        with self.assertRaises(providers.OcrProviderError):
            providers.GeminiOcrProvider("")


class GeminiReliabilityTests(unittest.TestCase):
    """Correction 3: one bounded retry for HTTP 503 only, one overall deadline, no model switching."""

    def setUp(self):
        self.calls = []

    def provider(self, statuses, timeout=30.0, delay=0.0, slow_after=None):
        async def handler(request):
            self.calls.append(str(request.url))
            if slow_after is not None and len(self.calls) > slow_after:
                await asyncio.sleep(5)
            status = statuses[min(len(self.calls), len(statuses)) - 1]
            if status != 200:
                return httpx.Response(status, text="temporarily unavailable")
            text = json.dumps([{"subject": "SEJARAH", "grade": "A", "grade_status": "clear"}])
            return httpx.Response(200, json={"modelVersion": "gemini-3.5-flash-lite-001",
                                             "candidates": [{"content": {"parts": [{"text": text}]}}]})
        return providers.GeminiOcrProvider(SECRET_KEY, timeout_seconds=timeout, transport=httpx.MockTransport(handler),
                                           retry_delay_seconds=delay)

    def extract(self, provider):
        return asyncio.run(provider.extract(make_png(), "image/png"))

    def test_one_retry_after_a_503(self):
        provider = self.provider([503, 200])
        self.assertEqual(self.extract(provider)[0]["subject"], "SEJARAH")
        self.assertEqual(provider.last_call, {"attempts": 2, "http_statuses": [503, 200],
                                              "model_version": "gemini-3.5-flash-lite-001"})
        self.assertEqual(len(set(self.calls)), 1, "the same model both times")

    def test_at_most_one_retry(self):
        provider = self.provider([503, 503, 200])
        with self.assertRaises(providers.OcrProviderError) as ctx:
            self.extract(provider)
        self.assertEqual((ctx.exception.code, ctx.exception.status, len(self.calls)), ("OCR_PROVIDER_FAILED", 503, 2))

    def test_permanent_errors_are_never_retried(self):
        for status in (400, 401, 403, 404, 429, 500):
            with self.subTest(status=status):
                self.calls.clear()
                with self.assertRaises(providers.OcrProviderError) as ctx:
                    self.extract(self.provider([status, 200]))
                self.assertEqual((ctx.exception.status, len(self.calls)), (status, 1))

    def test_no_retry_when_it_would_not_fit_in_the_deadline(self):
        with self.assertRaises(providers.OcrProviderError):
            self.extract(self.provider([503, 200], timeout=6.0, delay=2.0))     # 4 s would be left: under 5 s
        self.assertEqual(len(self.calls), 1)

    def test_one_deadline_covers_every_attempt_and_the_wait(self):
        with mock.patch.object(providers, "MIN_ATTEMPT_SECONDS", 0.0):
            provider = self.provider([503, 200], timeout=0.4, delay=0.1, slow_after=1)
            started = time.monotonic()
            with self.assertRaises(providers.OcrProviderError) as ctx:
                self.extract(provider)
        self.assertEqual(ctx.exception.code, "OCR_TIMEOUT")
        self.assertLess(time.monotonic() - started, 2.0, "the overall deadline, not a per-attempt one")
        self.assertEqual(provider.last_call["attempts"], 2)

    def test_the_model_is_configurable_but_never_silently_replaced(self):
        with mock.patch.dict("os.environ", {"ROUTE2UNIKL_OCR_GEMINI_API_KEY": SECRET_KEY}):
            self.assertEqual(providers.gemini_from_environment().model, "gemini-3.5-flash-lite")
            self.assertEqual(providers.gemini_from_environment(model="gemini-9-test").model, "gemini-9-test")
            with mock.patch.dict("os.environ", {"ROUTE2UNIKL_OCR_GEMINI_MODEL": "gemini-2.5-flash"}):
                self.assertEqual(providers.gemini_from_environment().model, "gemini-2.5-flash")
            for bad in ("../v1/files", "gemini 3", "Gemini-3.5", "gemini-3.5:generateContent?x=1"):
                with self.subTest(model=bad), self.assertRaises(providers.OcrProviderError):
                    providers.gemini_from_environment(model=bad)

    def test_the_prompt_forbids_inferred_or_cleaned_up_grades(self):
        prompt = providers.EXTRACTION_PROMPT
        for rule in ('"unclear"', '"missing"', 'INCLUDING "?" and "/"', "Never infer", "Include EVERY subject row",
                     '"MATEMATIK TAMBAHAN"', "never move or copy a grade"):
            self.assertIn(rule, prompt)
        self.assertNotIn("Strip out", prompt)
        self.assertEqual(providers.PROMPT_VERSION, "spm-slip-v2-2026-12-06")


class DeveloperHarnessTests(unittest.TestCase):
    """The developer harness (scripts/ocr_dev) in offline mock mode: no network, no files, no Firebase."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(BACKEND_DIR / "scripts" / "ocr_dev"))
        import fictional_slips
        import run_ocr_dev_harness
        cls.slips, cls.harness = fictional_slips, run_ocr_dev_harness

    def test_fixture_expectations_use_catalogue_subjects_and_grades(self):
        catalogue = ocr.profiles._catalogue()
        for fixture_id, _name, rows, _variant in self.slips.FIXTURES:
            for _code, _printed, _grade, sid, expected in rows:
                with self.subTest(fixture=fixture_id, subject=sid):
                    self.assertIn(sid, catalogue.subjects)
                    self.assertIn(expected, (*catalogue.grades, "TH", None))

    def prepared(self):
        return ocr.prepare_image(make_png(), "image/png")

    def test_mock_run_detects_the_deliberate_errors_and_removes_identifiers(self):
        fixtures = [(f, self.prepared()) for f in self.slips.FIXTURES]
        summary = self.harness.summarise(asyncio.run(self.harness.run(self.harness.MockProvider(), fixtures, 5)))
        ok = summary["successful_requests"]
        self.assertEqual((summary["requests"]["succeeded"], ok["subjects_missing"]), (5, ["blurry: SEJARAH printed 'B'"]))
        self.assertEqual((ok["subjects_exact"], ok["subjects_via_suggestion"], ok["subjects_found"]), (33, 6, "39/40"))
        self.assertEqual(ok["readable_grades_wrong"], ["blurry: BAHASA MELAYU printed 'A' -> read as B"])
        self.assertEqual((ok["readable_grades_correct"], ok["unresolved_grades_left_for_student"]), ("35/37", "3/3"))
        self.assertEqual(summary["privacy"]["identifiers_after_filter"], [])

    def test_failed_requests_count_in_overall_coverage_and_total_duration(self):
        """The live Flash-Lite run: one 503, and two ambiguous grades resolved. Both must be visible."""
        harness = self.harness

        class LiveLike(harness.MockProvider):
            model = "gemini-3.5-flash-lite"

            async def extract(self, image, mime_type):
                if self.fixture == "clear":
                    self.last_call = {"attempts": 2, "http_statuses": [503, 503], "model_version": None}
                    raise providers.OcrProviderError(providers.PROVIDER_FAILED, 503)
                output = await super().extract(image, mime_type)
                self.last_call["model_version"] = "gemini-3.5-flash-lite-001"
                if self.fixture == "ambiguous":       # what v1 of the prompt produced
                    output[2].update(grade="B", grade_status="clear")
                    output[4].update(grade="A", grade_status="clear")
                return output

        provider = LiveLike()
        report = asyncio.run(harness.run(provider, [(f, self.prepared()) for f in self.slips.FIXTURES], 5))
        summary = harness.summarise(report)
        self.assertTrue(summary["requests"]["failed_requests"][0].startswith(
            "clear: OCR_PROVIDER_FAILED (HTTP 503) after 2 attempt(s), HTTP [503, 503]"))
        ok, overall = summary["successful_requests"], summary["overall_coverage"]
        self.assertEqual((ok["subjects_found"], overall["subjects_found"]), ("30/31", "30/40"))
        self.assertEqual((ok["readable_grades_correct"], overall["readable_grades_correct"]), ("26/28", "26/37"))
        self.assertEqual(ok["unresolved_grades_left_for_student"], "1/3")
        self.assertEqual(ok["unresolved_grades_wrongly_resolved"],
                         ["ambiguous: PENDIDIKAN MORAL printed 'B?' -> resolved to B",
                          "ambiguous: MATEMATIK printed 'A/B' -> resolved to A"])
        self.assertEqual((summary["latency_ms"]["successful_requests"]["count"],
                          summary["latency_ms"]["total_request_duration"]["count"]), (4, 5))
        document = harness.build_report("gemini", provider, 30.0, report)
        self.assertEqual((document["model_requested"], document["prompt_version"], document["model_versions_reported"]),
                         ("gemini-3.5-flash-lite", providers.PROMPT_VERSION, ["gemini-3.5-flash-lite-001"]))
        self.assertEqual(document["retry_policy"]["retry_on_http"], [503])

    def test_live_mode_needs_every_confirmation_and_a_dedicated_key(self):
        source = (BACKEND_DIR / "scripts" / "ocr_dev" / "run_ocr_dev_harness.py").read_text(encoding="utf-8")
        self.assertIn("args.live and args.confirm_adult_developer and args.confirm_fictional_only", source)
        self.assertEqual(self.harness.DEV_KEY_VARIABLE, "ROUTE2UNIKL_OCR_DEV_GEMINI_API_KEY")
        self.assertFalse(self.harness.outside_repository(BACKEND_DIR / "anything"))
        self.assertIn('open(args.report, "x"', source, "an existing report is never overwritten")
        self.assertIn("already exists. Existing reports are preserved", source)
        parser_default = "default=ocr.PROVIDER_TIMEOUT_SECONDS"
        self.assertIn(parser_default, source, "the harness deadline defaults to the backend's (it was 60 s)")


class MountTests(unittest.TestCase):
    def test_main_mounts_the_ocr_routes_and_no_route_takes_a_user_id(self):
        main = (BACKEND_DIR / "main.py").read_text(encoding="utf-8")
        self.assertIn('app.include_router(student_ocr_router, prefix="/api/me/ocr"', main)
        self.assertNotIn("{uid}", (BACKEND_DIR / "routes" / "student_ocr.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
