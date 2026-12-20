# backend/tests/test_academic_profile.py
"""
Student Batch 1 (M4-4A): academic profile API and service (routes/student_academic_profile.py,
services/academic_profile_service.py).

Run from the backend directory:
    python -m unittest tests.test_academic_profile -v

Safety: an in-memory Firestore fake (get, create, update with last-update-time preconditions; no set or delete);
token verification patched with the shared fake tokens (tests/test_auth.py); synthetic students and results only.
No Firebase app, emulator, network, credential or AI provider is used.
"""
import copy
import datetime
import json
import logging
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from google.api_core import exceptions as google_exceptions  # noqa: E402
from google.cloud.firestore import DELETE_FIELD, SERVER_TIMESTAMP  # noqa: E402

from routes import student_academic_profile as routes  # noqa: E402
from services import academic_profile_service as profiles  # noqa: E402
from services import recommendation_service as legacy  # noqa: E402
from tests.test_auth import ACTIVE_ACCESS_LOOKUP, STUDENT_UID, bearer, fake_verify_id_token  # noqa: E402

STUDENT = bearer("student-token")
URL = "/api/me/academic-profile"
SECRET = "SECRET-must-not-appear"


# --------------------------------------------------------------------------------------------- Firestore fake
def _resolve(value, now):
    if value is SERVER_TIMESTAMP:
        return now
    if isinstance(value, dict):
        return {k: _resolve(v, now) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve(v, now) for v in value]
    return value


class FakeSnapshot:
    def __init__(self, doc_id, data, update_time):
        self.id, self._data, self.update_time = doc_id, data, update_time
        self.exists = data is not None

    def to_dict(self):
        return copy.deepcopy(self._data) if self._data is not None else None


class FakeRef:
    def __init__(self, db, collection, doc_id):
        self.db, self.collection, self.id = db, collection, doc_id

    def _key(self):
        return (self.collection, self.id)

    def get(self):
        self.db.calls.append(("get", self.collection, self.id))
        if self.db.read_error:
            raise self.db.read_error
        return FakeSnapshot(self.id, self.db.docs.get(self._key()), self.db.times.get(self._key()))

    def _tick(self):
        self.db.clock += 1
        now = datetime.datetime(2026, 12, 4, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=self.db.clock)
        self.db.times[self._key()] = now
        return now

    def create(self, data, retry=None, timeout=None):
        self.db.writes.append(("create", self.collection, self.id))
        if self.db.write_error:
            raise self.db.write_error
        if self._key() in self.db.docs:
            raise google_exceptions.AlreadyExists("exists")
        self.db.docs[self._key()] = _resolve(copy.deepcopy(data), self._tick())

    def update(self, fields, option=None, retry=None, timeout=None):
        self.db.writes.append(("update", self.collection, self.id))
        if self.db.write_error:
            raise self.db.write_error
        if self._key() not in self.db.docs:
            raise google_exceptions.NotFound("missing")
        if option is None or option.last_update_time != self.db.times[self._key()]:
            raise google_exceptions.FailedPrecondition("stale")
        now = self._tick()
        doc = self.db.docs[self._key()]
        for name, value in fields.items():
            if value is DELETE_FIELD:
                doc.pop(name, None)
            else:
                doc[name] = _resolve(copy.deepcopy(value), now)

    def set(self, data, retry=None, timeout=None):        # used only for OCR consent records (Student Batch 1B)
        self.db.writes.append(("set", self.collection, self.id))
        if self.db.write_error:
            raise self.db.write_error
        self.db.docs[self._key()] = _resolve(copy.deepcopy(data), self._tick())


class FakeBatch:
    """An atomic batch over FakeFirestore: every precondition is checked before any write is applied (M6-2)."""

    def __init__(self, db):
        self.db, self.ops = db, []

    def update(self, ref, fields, option=None):
        self.ops.append(("update", ref, fields, option))

    def set(self, ref, data):
        self.ops.append(("set", ref, data, None))

    def create(self, ref, data):
        self.ops.append(("create", ref, data, None))

    def commit(self, retry=None, timeout=None):
        if self.db.write_error:
            raise self.db.write_error
        for kind, ref, fields, option in self.ops:
            if kind == "update" and (ref._key() not in self.db.docs or option is None
                                     or option.last_update_time != self.db.times[ref._key()]):
                raise google_exceptions.FailedPrecondition("stale")
            if kind == "create" and ref._key() in self.db.docs:
                raise google_exceptions.AlreadyExists("exists")
        for kind, ref, fields, option in self.ops:
            getattr(ref, kind)(fields, option=option) if kind == "update" else getattr(ref, kind)(fields)


class FakeCollection:
    def __init__(self, db, name):
        self.db, self.name = db, name

    def document(self, doc_id):
        return FakeRef(self.db, self.name, doc_id)


class FakeFirestore:
    def __init__(self):
        self.docs, self.times, self.calls, self.writes = {}, {}, [], []
        self.clock = 0
        self.read_error = self.write_error = None

    def collection(self, name):
        if name not in ("results", "users", "ocr_consents", "assessment_sessions", "ai_assessments", "legacy_archive"):
            raise AssertionError(f"unexpected collection {name}")
        return FakeCollection(self, name)

    def batch(self):
        return FakeBatch(self)

    def seed_user(self, uid, role):
        self.docs[("users", uid)] = {"name": "Synthetic Student", "role": role}

    def write_option(self, last_update_time=None):
        return SimpleNamespace(last_update_time=last_update_time)

    def seed(self, uid, data):
        self.docs[("results", uid)] = copy.deepcopy(data)
        self.clock += 1
        self.times[("results", uid)] = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc) + \
            datetime.timedelta(seconds=self.clock)

    def doc(self, uid=STUDENT_UID):
        return copy.deepcopy(self.docs.get(("results", uid)))


def payload(**changes):
    body = {"qualification": "SPM", "exam_year": 2025, "intended_intake": "2027-JUL", "declaration_complete": True,
            "results": [{"subject_id": "BAHASA_MELAYU", "grade": "A"}, {"subject_id": "BAHASA_INGGERIS", "grade": "B+"},
                        {"subject_id": "MATEMATIK", "grade": "A-"}, {"subject_id": "SEJARAH", "grade": "B"},
                        {"subject_id": "FIZIK", "grade": "C+"}]}
    body.update(changes)
    return body


TODAY = datetime.datetime(2026, 12, 4, 9, 0, tzinfo=datetime.timezone.utc)


class ProfileTestCase(unittest.TestCase):
    simulation = True
    student_type = "spm_leaver"

    def setUp(self):
        self.db = FakeFirestore()
        if self.student_type:
            self.db.seed_user(STUDENT_UID, self.student_type)
        for target, kwargs in (("services.academic_profile_service._get_db", {"return_value": self.db}),
                               ("services.academic_profile_service._now", {"return_value": TODAY}),
                               ("core.auth.firebase_auth.verify_id_token", {"side_effect": fake_verify_id_token}),
                               ("core.auth._ensure_firebase_app", {}),
                               ("core.student_access.read_record_or_refuse", {"return_value": ACTIVE_ACCESS_LOOKUP}),
                               ("routes.student_academic_profile.ocr_simulation_enabled",
                                {"return_value": self.simulation})):
            patcher = mock.patch(target, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(routes.router, prefix="/api/me")
        app.include_router(routes.simulation_router, prefix="/api/me")
        self.client = TestClient(app)
        for name in ("services.academic_profile_service", "auth", "core.student_access"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def save(self, body=None, **changes):
        return self.client.put(URL, json=body or payload(**changes), headers=STUDENT)

    def get(self):
        response = self.client.get(URL, headers=STUDENT)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()


# --------------------------------------------------------------------------------------------- identity
class IdentityTests(ProfileTestCase):
    ROUTES = [("get", "/api/me/academic-reference"), ("get", URL), ("put", URL), ("post", f"{URL}/ocr-draft/confirm"),
              ("post", f"{URL}/ocr-draft/discard"), ("post", f"{URL}/ocr-draft/simulate")]

    def test_every_route_needs_a_verified_token_before_firestore(self):
        for method, path in self.ROUTES:
            for headers, expected in ((None, 401), (bearer("expired-token"), 401), (bearer("malformed-token"), 401)):
                with self.subTest(path=path, expected=expected):
                    kwargs = {"headers": headers} if headers else {}
                    if method != "get":
                        kwargs["json"] = payload()
                    self.assertEqual(getattr(self.client, method)(path, **kwargs).status_code, expected)
        self.assertEqual((self.db.calls, self.db.writes), ([], []))

    def test_identity_comes_only_from_the_token(self):
        self.assertEqual(self.save().status_code, 200)
        self.assertEqual([k for k in self.db.docs if k[0] == "results"], [("results", STUDENT_UID)])
        forged = payload(user_id="someone-else")
        self.assertEqual(self.save(forged).status_code, 422)
        self.assertEqual(self.client.get(f"{URL}/someone-else", headers=STUDENT).status_code, 404)
        stored = self.db.doc()
        self.assertEqual((stored["userId"], stored["email"]), (STUDENT_UID, "student@example.test"))

    def test_account_access_guard_applies_in_every_mode(self):
        with mock.patch("core.student_access.read_record_or_refuse", return_value=None), \
                mock.patch("core.student_access.record_access_refusal", return_value="ACCOUNT_ACCESS_DENIED"):
            self.assertEqual(self.save().status_code, 403)
            self.assertEqual(self.client.get(URL, headers=STUDENT).status_code, 403)
        self.assertEqual(self.db.writes, [])


# --------------------------------------------------------------------------------------------- saving and validation
class SaveTests(ProfileTestCase):
    def test_reference_data_comes_from_the_catalogue(self):
        body = self.client.get("/api/me/academic-reference", headers=STUDENT).json()
        self.assertEqual(len(body["subjects"]), 95)
        self.assertIn("BM", next(s for s in body["subjects"] if s["id"] == "BAHASA_MELAYU")["aliases"])
        self.assertEqual((body["absent_grade"], body["required_subject_ids"]), ("TH", ["BAHASA_MELAYU", "SEJARAH"]))
        self.assertEqual(body["intake_tokens"], ["2027-JAN-FEB", "2027-JUL", "2027-OCT"])

    def test_a_complete_save_is_ready_and_mirrors_the_legacy_fields(self):
        response = self.save()
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual((body["readiness"]["state"], body["readiness"]["ready"]), ("ready", True))
        self.assertIn("not the same", json.dumps(body["readiness"]).replace("does not mean", "not the same"))
        stored = self.db.doc()
        profile = stored["academicProfile"]
        self.assertEqual((profile["schemaVersion"], profile["revision"], profile["source"], profile["intendedIntake"]),
                         (1, 1, "manual_entry", "2027-JUL"))
        self.assertIsInstance(profile["updatedAt"], datetime.datetime)
        # M6-4 DATA-03: an SPM leaver's results are self-reported actual SPM results, never predicted grades.
        self.assertEqual((stored["status"], stored["recordType"], stored["verificationMethod"]),
                         ("manual_entry", "SELF_REPORTED_SPM_RESULTS", "MANUAL_ENTRY"))
        self.assertEqual(stored["results"][0], {"subject": "BAHASA MELAYU", "grade": "A"})
        # The current (legacy) recommender reads the mirrored list unchanged.
        self.assertEqual(legacy.resolve_results(stored["results"]),
                         {"BAHASA MELAYU": "A", "BAHASA INGGERIS": "B+", "MATEMATIK": "A-", "SEJARAH": "B", "FIZIK": "C+"})

    def test_incomplete_profiles_can_be_saved_and_say_what_is_missing(self):
        body = self.save(results=[{"subject_id": "MATEMATIK", "grade": "A"}], declaration_complete=False,
                         intended_intake=None).json()
        readiness = body["readiness"]
        self.assertEqual(readiness["state"], "incomplete")
        self.assertEqual(readiness["missing_required_subjects"], ["BAHASA_MELAYU", "SEJARAH"])
        failing = {c["code"] for c in readiness["checks"] if not c["ok"]}
        self.assertEqual(failing, {"required_subjects", "declaration"})       # intake is not a completeness check
        self.assertEqual(readiness["intake"]["state"], "not_selected")
        self.assertEqual(readiness["assessment"], {"allowed": False, "reason": "profile_not_ready"})

    def test_unsupported_qualification_and_exam_year(self):
        self.assertEqual(self.save(qualification="STPM", results=[]).json()["readiness"]["state"],
                         "unsupported_qualification")
        self.assertEqual(self.save(exam_year=2019, expected_revision=1).json()["readiness"]["state"],
                         "unsupported_exam_year")

    def test_absent_grade_th_is_accepted(self):
        response = self.save(results=payload()["results"] + [{"subject_id": "KIMIA", "grade": "TH"}])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["readiness"]["state"], "ready")

    def test_invalid_input_is_refused_and_nothing_is_written(self):
        base = payload()["results"]
        cases = {
            "unknown subject": payload(results=base + [{"subject_id": "MADE_UP", "grade": "A"}]),
            "historical subject": payload(results=base + [{"subject_id": "APPLIED_SCIENCE_HISTORICAL", "grade": "A"}]),
            "duplicate subject": payload(results=base + [{"subject_id": "MATEMATIK", "grade": "B"}]),
            "invalid grade": payload(results=[{"subject_id": "MATEMATIK", "grade": "X"}]),
            "CEFR level": payload(results=[{"subject_id": "BAHASA_INGGERIS", "grade": "B2"}]),
            "too many": payload(results=[{"subject_id": s, "grade": "A"} for s in list(profiles._catalogue().subjects)[:21]]),
            "extra entry field": payload(results=[{"subject_id": "MATEMATIK", "grade": "A", "verified": True}]),
            "non-SPM with grades": payload(qualification="STPM"),
            "unknown qualification": payload(qualification="IGCSE"),
            "exam year too late": payload(exam_year=2099),
            "unknown intake": payload(intended_intake="2027-MAR"),
            "forged readiness": {**payload(), "readiness": {"state": "ready"}},
            "forged source": {**payload(), "source": "ocr_confirmed"},
        }
        for label, body in cases.items():
            with self.subTest(label):
                response = self.save(body)
                self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.db.writes, [])

    def test_revisions_prevent_lost_updates(self):
        self.save()
        self.assertEqual(self.save().json()["detail"]["code"], "PROFILE_CHANGED")           # no expected revision
        self.assertEqual(self.save(expected_revision=5).json()["detail"]["code"], "PROFILE_CHANGED")
        self.assertEqual(self.save(expected_revision=1).json()["profile"]["revision"], 2)

    def test_a_concurrent_write_fails_the_precondition(self):
        self.save()
        real_get = FakeRef.get

        def get_then_interfere(ref):
            snapshot = real_get(ref)
            ref._tick()                                       # another write happens after our read
            return snapshot
        with mock.patch.object(FakeRef, "get", get_then_interfere):
            response = self.save(expected_revision=1)
        self.assertEqual(response.json()["detail"]["code"], "PROFILE_CHANGED")
        self.assertEqual(self.db.doc()["academicProfile"]["revision"], 1)

    def test_firestore_failures_are_503_without_details(self):
        self.db.read_error = google_exceptions.ServiceUnavailable(SECRET)
        for response in (self.client.get(URL, headers=STUDENT), self.save()):
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(SECRET, response.text)


# --------------------------------------------------------------------------------------------- legacy records
class LegacyTests(ProfileTestCase):
    LEGACY = {"userId": STUDENT_UID, "email": "student@example.test", "status": "manual_entry",
              "recordType": "PREDICTED_GRADES", "verificationMethod": "MANUAL_ENTRY",
              "results": [{"subject": "BAHASA MELAYU", "grade": "A"}, {"subject": "PEND. ISLAM", "grade": "B"}],
              "updatedAt": datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)}

    def test_legacy_results_are_offered_for_review_and_never_back_filled(self):
        self.db.seed(STUDENT_UID, self.LEGACY)
        body = self.get()
        self.assertIsNone(body["profile"])
        self.assertEqual(body["readiness"]["state"], "not_started")
        entries = body["legacy_results"]["entries"]
        self.assertEqual((entries[0]["subject_id"], entries[1]["subject_id"]), ("BAHASA_MELAYU", None))
        self.assertEqual(entries[1]["match"], "unknown_subject")       # left for the student; nothing is assigned
        self.assertEqual(entries[1]["suggested_subject_ids"], ["PENDIDIKAN_ISLAM"])  # a suggestion only
        self.assertEqual(self.db.writes, [], "reading never writes")
        self.assertEqual(self.db.doc(), self.LEGACY)

    def test_saving_over_a_legacy_record_replaces_the_mirror_and_adds_the_profile(self):
        self.db.seed(STUDENT_UID, self.LEGACY)
        self.assertEqual(self.save().status_code, 200)
        stored = self.db.doc()
        self.assertEqual(stored["academicProfile"]["revision"], 1)
        self.assertEqual(len(stored["results"]), 5)
        # M6-2: the legacy fields are archived verbatim in the same atomic batch before they are replaced
        self.assertEqual(self.db.writes, [("create", "legacy_archive", STUDENT_UID), ("update", "results", STUDENT_UID)])
        archive = self.db.docs[("legacy_archive", STUDENT_UID)]
        self.assertEqual((archive["schemaVersion"], archive["uid"], len(archive["records"])), (1, STUDENT_UID, 1))
        record = archive["records"][0]
        self.assertEqual((record["kind"], record["sourceCollection"], record["reason"]),
                         ("results", "results", "replaced_by_confirmed_academic_profile"))
        self.assertEqual(record["data"]["results"], self.LEGACY["results"])
        self.assertEqual(record["data"]["status"], self.LEGACY.get("status", record["data"].get("status")))

    def test_a_second_save_archives_nothing_more(self):
        self.db.seed(STUDENT_UID, self.LEGACY)
        self.assertEqual(self.save().status_code, 200)
        self.assertEqual(self.save(expected_revision=1).status_code, 200)
        self.assertEqual(len(self.db.docs[("legacy_archive", STUDENT_UID)]["records"]), 1)

    def test_a_legacy_record_changed_concurrently_is_neither_archived_nor_replaced(self):
        self.db.seed(STUDENT_UID, self.LEGACY)
        original = FakeRef.get

        def changed_after_read(ref):
            snapshot = original(ref)
            if ref.collection == "legacy_archive":
                self.db.seed(STUDENT_UID, {**self.LEGACY, "status": "manual_entry"})   # a concurrent writer
            return snapshot
        with mock.patch.object(FakeRef, "get", changed_after_read):
            self.assertEqual(self.save().status_code, 409)
        self.assertNotIn(("legacy_archive", STUDENT_UID), self.db.docs)
        self.assertNotIn("academicProfile", self.db.doc())

    def test_self_asserted_legacy_labels_are_never_trusted_or_treated_as_consent(self):
        self.db.seed(STUDENT_UID, {**self.LEGACY, "status": "verified", "recordType": "OFFICIAL_SPM_CERT",
                                   "verificationMethod": "AI_OCR_GEMINI"})
        body = self.get()
        self.assertIsNone(body["profile"], "a legacy record is never a confirmed profile")
        self.assertNotIn(("ocr_consents", STUDENT_UID), self.db.docs)


# --------------------------------------------------------------------------------------------- OCR drafts
class OcrDraftTests(ProfileTestCase):
    def test_simulated_reading_review_correct_and_confirm(self):
        body = self.client.post(f"{URL}/ocr-draft/simulate", headers=STUDENT).json()
        draft = body["ocr_draft"]
        self.assertEqual((draft["status"], draft["origin"], draft["expired"]), ("ocr_unconfirmed", "simulated", False))
        unmatched = [e for e in draft["entries"] if e["subject_id"] is None]
        self.assertEqual([e["text"] for e in unmatched], ["PEND. ISLAM"])
        self.assertEqual(unmatched[0]["suggested_subject_ids"], ["PENDIDIKAN_ISLAM"])  # suggested, never assigned
        self.assertIsNone(body["profile"], "a reading is never the profile")
        confirmed = self.client.post(f"{URL}/ocr-draft/confirm", headers=STUDENT, json=payload(
            results=payload()["results"] + [{"subject_id": "PENDIDIKAN_ISLAM", "grade": "A"}])).json()
        self.assertEqual((confirmed["profile"]["source"], confirmed["ocr_draft"]), ("ocr_confirmed", None))
        stored = self.db.doc()
        self.assertNotIn("ocrDraft", stored)
        self.assertEqual(stored["status"], "manual_entry", "a confirmed reading is still self-reported, never verified")

    def test_confirmation_needs_a_live_draft_and_valid_values(self):
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/confirm", headers=STUDENT, json=payload()).status_code, 404)
        self.client.post(f"{URL}/ocr-draft/simulate", headers=STUDENT)
        bad = payload(results=[{"subject_id": "PEND. ISLAM", "grade": "A"}])
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/confirm", headers=STUDENT, json=bad).status_code, 422)
        self.assertIn("ocrDraft", self.db.doc(), "a refused confirmation keeps the draft")
        self.db.docs[("results", STUDENT_UID)]["ocrDraft"]["expiresAt"] = datetime.datetime(
            2020, 1, 1, tzinfo=datetime.timezone.utc)
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/confirm", headers=STUDENT, json=payload()).json()["detail"]["code"],
                         "OCR_DRAFT_EXPIRED")

    def test_discard(self):
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/discard", headers=STUDENT).status_code, 404)
        self.client.post(f"{URL}/ocr-draft/simulate", headers=STUDENT)
        self.assertIsNone(self.client.post(f"{URL}/ocr-draft/discard", headers=STUDENT).json()["ocr_draft"])
        self.assertNotIn("ocrDraft", self.db.doc())


# --------------------------------------------------------------------------------------------- UAT corrections
class EvidenceClassificationTests(ProfileTestCase):
    def test_spm_leaver_results_are_classified_as_actual_spm_by_the_server(self):
        body = self.save().json()
        self.assertEqual((body["profile"]["evidence_type"], body["account_evidence_type"]), ("actual_spm", "actual_spm"))
        self.assertEqual(self.db.doc()["academicProfile"]["evidenceType"], "actual_spm")
        self.assertEqual(self.save({**payload(expected_revision=1), "evidence_type": "actual_spm"}).status_code, 422)

    def test_spm_results_cannot_come_from_a_future_examination_year(self):
        response = self.save(exam_year=2027, intended_intake=profiles.INTAKE_NOT_LISTED)
        self.assertEqual(response.status_code, 422)
        self.assertIn("future examination year", json.dumps(response.json()))
        self.assertEqual(self.db.writes, [])

    def test_no_or_unknown_student_type_refuses_the_save(self):
        for role in (None, "admin", "SPM_LEAVER"):
            with self.subTest(role=role):
                self.db.docs.pop(("users", STUDENT_UID), None)
                if role:
                    self.db.seed_user(STUDENT_UID, role)
                response = self.save()
                self.assertEqual((response.status_code, response.json()["detail"]["code"]), (409, "STUDENT_TYPE_UNKNOWN"))
        self.assertEqual(self.db.writes, [])

    def test_a_profile_saved_before_classification_is_reported_never_reclassified(self):
        stored = profiles.validate_submission(payload(), "actual_spm")
        stored.pop("evidenceType")
        self.db.seed(STUDENT_UID, {"academicProfile": {**stored, "revision": 1, "schemaVersion": 1}})
        body = self.get()
        self.assertEqual((body["profile"]["evidence_type"], body["readiness"]["state"]), (None, "incomplete"))
        self.assertIn({"code": "evidence_type", "ok": False}, body["readiness"]["checks"])
        self.assertFalse(body["readiness"]["assessment"]["allowed"])
        self.assertEqual(self.db.writes, [])

    def test_a_classification_that_no_longer_matches_the_account_needs_correction(self):
        self.save()
        self.db.seed_user(STUDENT_UID, "form_4_5")
        readiness = self.get()["readiness"]
        self.assertEqual((readiness["state"], readiness["assessment"]["allowed"]), ("needs_correction", False))


class LegacyMirrorRecordTypeTests(ProfileTestCase):
    """M6-4 DATA-03: the legacy mirror's recordType follows academicProfile.evidenceType; status and
    verificationMethod stay the self-reported manual-entry values; the seven-field mirror shape is unchanged."""
    MIRROR_FIELDS = {"userId", "email", "results", "updatedAt", "status", "recordType", "verificationMethod"}
    OFFICIAL = {"userId": STUDENT_UID, "email": "student@example.test", "status": "verified",
                "recordType": "OFFICIAL_SPM_CERT", "verificationMethod": "AI_OCR_GEMINI",
                "results": [{"subject": "BAHASA MELAYU", "grade": "A"}],
                "updatedAt": datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)}

    def mirror(self, stored):
        return (stored["status"], stored["recordType"], stored["verificationMethod"])

    def test_actual_spm_manual_entry_is_self_reported_spm_results(self):
        self.assertEqual(self.save().status_code, 200)
        stored = self.db.doc()
        self.assertEqual(stored["academicProfile"]["evidenceType"], "actual_spm", "canonical value unchanged")
        self.assertEqual(self.mirror(stored), ("manual_entry", "SELF_REPORTED_SPM_RESULTS", "MANUAL_ENTRY"))
        self.assertNotEqual(stored["recordType"], "PREDICTED_GRADES")
        self.assertEqual(set(stored), self.MIRROR_FIELDS | {"academicProfile"}, "the seven mirror fields, nothing else")

    def test_form_4_5_school_grades_remain_predicted_grades(self):
        self.db.seed_user(STUDENT_UID, "form_4_5")
        self.assertEqual(self.save(exam_year=2027, intended_intake=profiles.INTAKE_NOT_LISTED).status_code, 200)
        stored = self.db.doc()
        self.assertEqual(stored["academicProfile"]["evidenceType"], "current_school_grades")
        self.assertEqual(self.mirror(stored), ("manual_entry", "PREDICTED_GRADES", "MANUAL_ENTRY"))
        self.assertEqual(set(stored), self.MIRROR_FIELDS | {"academicProfile"})

    def test_the_mirror_is_built_from_the_evidence_type_only(self):
        cleaned = profiles.validate_submission(payload(), "actual_spm")
        self.assertEqual(profiles._legacy_mirror(STUDENT_UID, "s@example.test", cleaned)["recordType"],
                         "SELF_REPORTED_SPM_RESULTS")
        school = profiles.validate_submission(payload(exam_year=2027, intended_intake=None), "current_school_grades")
        self.assertEqual(profiles._legacy_mirror(STUDENT_UID, "s@example.test", school)["recordType"], "PREDICTED_GRADES")
        self.assertEqual(profiles.RECORD_TYPE_BY_EVIDENCE, {"actual_spm": "SELF_REPORTED_SPM_RESULTS",
                                                            "current_school_grades": "PREDICTED_GRADES"})

    def test_an_unsupported_evidence_type_is_refused_never_defaulted_to_predicted_grades(self):
        for evidence in (None, "", "other", "ACTUAL_SPM", "official_spm"):
            with self.subTest(evidence=evidence):
                cleaned = {**profiles.validate_submission(payload(), "actual_spm"), "evidenceType": evidence}
                with self.assertRaises(profiles.AcademicProfileError) as ctx:
                    profiles._legacy_mirror(STUDENT_UID, "s@example.test", cleaned)
                self.assertEqual(ctx.exception.code, profiles.STUDENT_TYPE_UNKNOWN)
        original = profiles.validate_submission
        with mock.patch.object(profiles, "validate_submission",
                               side_effect=lambda p, e: {**original(p, e), "evidenceType": "other"}):
            response = self.save()
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (409, "STUDENT_TYPE_UNKNOWN"))
        self.assertEqual(self.db.writes, [], "refused before anything was written")

    def test_official_certificate_legacy_labels_are_archived_verbatim_and_never_reused(self):
        self.db.seed(STUDENT_UID, self.OFFICIAL)
        self.assertIsNone(self.get()["profile"])
        self.assertEqual(self.db.doc(), self.OFFICIAL, "reading never relabels a legacy record")
        self.assertEqual(self.save().status_code, 200)
        archived = self.db.docs[("legacy_archive", STUDENT_UID)]["records"][0]["data"]
        self.assertEqual(self.mirror(archived), ("verified", "OFFICIAL_SPM_CERT", "AI_OCR_GEMINI"), "kept verbatim")
        self.assertEqual(self.mirror(self.db.doc()), ("manual_entry", "SELF_REPORTED_SPM_RESULTS", "MANUAL_ENTRY"),
                         "the confirmed profile never claims official verification")

    def test_a_later_save_keeps_the_archive_revision_and_concurrency_rules(self):
        self.db.seed(STUDENT_UID, self.OFFICIAL)
        self.assertEqual(self.save().status_code, 200)
        archive = copy.deepcopy(self.db.docs[("legacy_archive", STUDENT_UID)])
        self.assertEqual(self.save(expected_revision=0).status_code, 409, "a stale revision is refused")
        writes = list(self.db.writes)
        self.assertEqual(self.save(expected_revision=1).status_code, 200)
        stored = self.db.doc()
        self.assertEqual((stored["academicProfile"]["revision"], stored["recordType"]), (2, "SELF_REPORTED_SPM_RESULTS"))
        self.assertEqual(self.db.docs[("legacy_archive", STUDENT_UID)], archive, "the archive is never rewritten")
        self.assertEqual(self.db.writes[len(writes):], [("update", "results", STUDENT_UID)])
        self.assertEqual([r["grade"] for r in stored["academicProfile"]["results"]],
                         [r["grade"] for r in payload()["results"]], "academic data preserved unchanged")

    def test_a_confirmed_result_slip_reading_is_self_reported_spm_results_too(self):
        self.client.post(f"{URL}/ocr-draft/simulate", headers=STUDENT)
        self.client.post(f"{URL}/ocr-draft/confirm", headers=STUDENT, json=payload())
        stored = self.db.doc()
        self.assertEqual(stored["academicProfile"]["source"], "ocr_confirmed")
        self.assertEqual(self.mirror(stored), ("manual_entry", "SELF_REPORTED_SPM_RESULTS", "MANUAL_ENTRY"),
                         "verificationMethod unchanged: OCR behaviour is not altered by DATA-03")


class SchoolGradesTests(ProfileTestCase):
    student_type = "form_4_5"

    def test_form_4_5_grades_are_current_school_grades_never_an_spm_qualification(self):
        body = self.save(exam_year=2027, intended_intake=profiles.INTAKE_NOT_LISTED).json()
        self.assertEqual(body["profile"]["evidence_type"], "current_school_grades")
        self.assertIn("not SPM results", body["readiness"]["notice"])
        self.assertEqual(self.save(qualification="STPM", results=[], expected_revision=1).status_code, 422)
        self.assertEqual(self.save(exam_year=2025, expected_revision=1).status_code, 422)   # a past SPM year

    def test_uat_case_expected_spm_2027_with_july_2027_intake_is_refused(self):
        response = self.save(exam_year=2027, intended_intake="2027-JUL")
        self.assertEqual(response.status_code, 422)
        self.assertIn("in or before the SPM examination year 2027", json.dumps(response.json()))
        self.assertEqual(self.db.writes, [])

    def test_a_not_yet_listed_intake_saves_grades_for_guidance_without_an_admission_claim(self):
        readiness = self.save(exam_year=2027, intended_intake=profiles.INTAKE_NOT_LISTED).json()["readiness"]
        self.assertEqual((readiness["state"], readiness["intake"]["state"]), ("ready", "not_listed"))
        self.assertEqual(readiness["assessment"], {"allowed": True, "reason": None})
        self.assertIn("nothing is said about admission", readiness["intake"]["message"])

    def test_a_later_listed_intake_is_only_possible(self):
        readiness = self.save(exam_year=2026, intended_intake="2027-JUL").json()["readiness"]
        self.assertEqual(readiness["intake"]["state"], "possible")
        self.assertIn("not checked here", readiness["intake"]["message"])

    def test_a_stored_incompatible_intake_blocks_the_assessment_but_not_completeness(self):
        stored = profiles.validate_submission(payload(exam_year=2027, intended_intake=None), "current_school_grades")
        stored["intendedIntake"] = "2027-JUL"                     # saved before the feasibility check existed
        self.db.seed(STUDENT_UID, {"academicProfile": {**stored, "revision": 1, "schemaVersion": 1}})
        readiness = self.get()["readiness"]
        self.assertEqual((readiness["state"], readiness["intake"]["state"]), ("ready", "incompatible"))
        self.assertEqual(readiness["assessment"], {"allowed": False, "reason": "intake_incompatible"})

    def test_no_result_slip_reading_for_school_grades(self):
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/simulate", headers=STUDENT).status_code, 422)
        self.assertEqual(self.db.writes, [])


class SuggestionTests(unittest.TestCase):
    def test_abbreviations_are_suggested_never_matched(self):
        self.assertEqual(profiles.abbreviation_suggestions("PEND. ISLAM"), ["PENDIDIKAN_ISLAM"])
        self.assertEqual(profiles.abbreviation_suggestions("Mate. Tamb."), ["MATEMATIK_TAMBAHAN"])
        self.assertEqual(profiles.abbreviation_suggestions("B. MELAYU"), ["BAHASA_MELAYU"])
        self.assertEqual(profiles.abbreviation_suggestions("SEJ."), ["SEJARAH"])
        for text in ("XYZ", "P. I.", "", None, "MA"):
            with self.subTest(text=text):
                self.assertEqual(profiles.abbreviation_suggestions(text), [])
        self.assertEqual(profiles._catalogue().match_subject("PEND. ISLAM").status, "unknown_subject")


class AssessmentGateTests(ProfileTestCase):
    def setUp(self):
        super().setUp()
        from routes import assessment as assessment_routes
        app = FastAPI()
        app.include_router(assessment_routes.router, prefix="/api/assessment")
        self.assessment = TestClient(app)
        # Student Batch 2: the gate runs inside the real assessment service before any question source is used.
        from services import assessment_providers, assessment_service
        for target, kwargs in (
                ("services.assessment_service.provider_configuration",
                 {"return_value": assessment_providers.Configuration("synthetic_demo", "synthetic-question-bank-v1",
                                                                     True, None)}),
                ("services.assessment_service.generation_context",
                 {"return_value": {"fields": [], "selected_fields": [], "missing_fields": [], "ignored_interests": 0,
                                   "retrieval": {"version": "test", "method": None, "source": "firestore",
                                                 "fields": {}, "missing_fields": [], "dropped": []},
                                   "role": "spm_leaver"}}),
                ("services.assessment_service._write_session", {}),
                ("services.assessment_service._get_db", {"return_value": self.db})):
            patcher = mock.patch(target, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch("services.assessment_providers.synthetic_questions",
                             wraps=assessment_providers.synthetic_questions)
        self.ai = patcher.start()
        self.addCleanup(patcher.stop)
        self.assertIs(assessment_service.profiles, profiles)

    def generate(self):
        return self.assessment.post("/api/assessment/start", json={}, headers=STUDENT)

    def test_no_question_generation_without_a_ready_profile(self):
        for setup in (lambda: None, lambda: self.save(declaration_complete=False)):
            setup()
            response = self.generate()
            self.assertEqual((response.status_code, response.json()["detail"]["code"]),
                             (409, "ACADEMIC_PROFILE_NOT_READY"))
        self.ai.assert_not_called()

    def test_generation_with_a_ready_profile_and_feasible_intake(self):
        self.save()
        self.assertEqual(self.generate().status_code, 200)
        self.ai.assert_called_once()

    def test_an_unreadable_profile_is_503_never_ready(self):
        self.db.read_error = google_exceptions.ServiceUnavailable(SECRET)
        response = self.generate()
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(SECRET, response.text)
        self.ai.assert_not_called()


class NoSimulationOutsideEmulatorTests(ProfileTestCase):
    simulation = False

    def test_simulation_route_is_404_outside_emulator_mode(self):
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/simulate", headers=STUDENT).status_code, 404)
        self.assertEqual(self.db.writes, [])


class MainMountTests(unittest.TestCase):
    def test_profile_routes_always_and_simulation_only_in_emulator_mode(self):
        import contextlib
        import importlib
        import io
        from tests.test_firebase_config import VALID_EMULATOR_ENV, firebase_env

        def paths(env):
            sys.modules.pop("main", None)
            try:
                with firebase_env(env), mock.patch("core.firebase.initialize_firebase", return_value=None), \
                        contextlib.redirect_stdout(io.StringIO()):
                    main = importlib.import_module("main")
                return set(main.app.openapi()["paths"])
            finally:
                sys.modules.pop("main", None)
        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"}):
            mounted = paths(env)
            self.assertIn(URL, mounted)
            self.assertNotIn(f"{URL}/ocr-draft/simulate", mounted)
        self.assertIn(f"{URL}/ocr-draft/simulate", paths(VALID_EMULATOR_ENV))

    def test_no_route_accepts_a_user_id_and_the_service_never_deletes_documents(self):
        source = (BACKEND_DIR / "routes" / "student_academic_profile.py").read_text(encoding="utf-8")
        self.assertNotIn("{uid}", source)
        service = (BACKEND_DIR / "services" / "academic_profile_service.py").read_text(encoding="utf-8")
        for forbidden in (".set(", ".delete(", "recursive_delete"):
            self.assertNotIn(forbidden, service)


if __name__ == "__main__":
    unittest.main()
