# backend/integration_tests/test_student_profile_disposable_emulator.py
"""
Student Batch 1 (M4-4A/B): academic-profile WRITE integration tests against a DISPOSABLE, separately isolated
Firestore emulator. They exercise what the unit fake cannot prove: real create/update preconditions, DELETE_FIELD,
server timestamps, the account-access guard reading a real record, and per-student document ownership.

Never run this against the main development emulator (127.0.0.1:8080, demo-route2unikl). The module refuses to run
unless ALL of these hold (checked before anything is written):
  * ROUTE2UNIKL_DISPOSABLE_EMULATOR=1 (explicit opt-in; without it every test is skipped);
  * the backend is in emulator mode for the project demo-route2unikl-disposable (never demo-route2unikl);
  * FIRESTORE_EMULATOR_HOST is a loopback address on a port other than 8080;
  * the collections this module touches (results, account_access, users, ocr_consents, assessment_sessions,
    ai_assessments, programs) are empty at the start.

How to run: exactly as integration_tests/test_admin_writes_disposable_emulator.py (Firebase CLI from a directory
OUTSIDE the repository, `firebase emulators:exec --only firestore --project demo-route2unikl-disposable --config
<scratch firebase.json>`), with the module name integration_tests.test_student_profile_disposable_emulator.
Token verification is replaced by the shared fake tokens (no Auth emulator, no account is created); synthetic students
and results only; no AI provider or result slip is involved (test_09 uploads a synthetic image built here).
Student Batch 2: test_10 runs an assessment session with the emulator-only synthetic question bank (no AI provider);
test_11 writes SYNTHETIC programmes (legacy JSON records plus test eligibility fixtures) to this disposable project only
and checks that the structured endpoint reflects Firestore changes on the next request.
"""
import datetime
import io
import logging
import os
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Importing the integration_tests package installs the emulator-mode guards (also when run directly).
import integration_tests  # noqa: E402,F401
from tests import isolation  # noqa: E402

isolation.require_guards(isolation.EMULATOR)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from routes import student_academic_profile as routes  # noqa: E402
from routes import student_ocr as ocr_routes  # noqa: E402
from services import academic_profile_service as profiles  # noqa: E402
from services import ocr_providers as ocr_providers  # noqa: E402
from services import ocr_service as ocr  # noqa: E402
from services import recommendation_service as legacy  # noqa: E402
from routes import assessment as assessment_routes  # noqa: E402
from routes import student_recommendations as recommendation_routes  # noqa: E402
from services import assessment_service  # noqa: E402
from tests.test_auth import STUDENT_UID, OTHER_STUDENT_UID, bearer, fake_verify_id_token  # noqa: E402

PROJECT = "demo-route2unikl-disposable"
MAIN_PROJECT = "demo-route2unikl"
COLLECTIONS = ("results", "account_access", "users", "ocr_consents", "assessment_sessions", "ai_assessments", "programs")
URL = "/api/me/academic-profile"
DISABLED_UID = "disabled-student-uid-321"
LEGACY_UID = "legacy-student-uid-654"
SCHOOL_UID = "form45-student-uid-987"
TOKENS = {"school-student-token": {"uid": SCHOOL_UID, "email": "form45@example.test"},"other-student-token": {"uid": OTHER_STUDENT_UID, "email": "other@example.test"},
          "disabled-student-token": {"uid": DISABLED_UID, "email": "disabled@example.test"},
          "legacy-student-token": {"uid": LEGACY_UID, "email": "legacy@example.test"}}
STUDENT, OTHER, DISABLED, LEGACY, SCHOOL = (bearer("student-token"), bearer("other-student-token"),
                                            bearer("disabled-student-token"), bearer("legacy-student-token"),
                                            bearer("school-student-token"))
STATE = {}


def verify(token, **kwargs):
    return dict(TOKENS[token]) if token in TOKENS else fake_verify_id_token(token, **kwargs)


def setUpModule():
    if os.environ.get("ROUTE2UNIKL_DISPOSABLE_EMULATOR") != "1":
        raise unittest.SkipTest("disposable emulator not enabled (ROUTE2UNIKL_DISPOSABLE_EMULATOR=1)")
    host = os.environ.get("FIRESTORE_EMULATOR_HOST", "")
    problems = []
    if os.environ.get("ROUTE2UNIKL_FIREBASE_MODE") != "emulator":
        problems.append("ROUTE2UNIKL_FIREBASE_MODE must be emulator")
    if os.environ.get("ROUTE2UNIKL_EMULATOR_PROJECT_ID") != PROJECT:
        problems.append(f"the project must be {PROJECT}")
    if not core_firebase.is_loopback_host_port(host) or host.rsplit(":", 1)[-1] == "8080":
        problems.append("FIRESTORE_EMULATOR_HOST must be a loopback address on a port other than 8080")
    if problems:
        raise RuntimeError("refusing to run: " + "; ".join(problems))
    db = core_firebase.initialize_firebase()
    config = core_firebase.initialized_config()
    if config is None or config.mode != "emulator" or config.project_id != PROJECT or db.project != PROJECT \
            or getattr(db, "_emulator_host", None) != host:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    if db.project == MAIN_PROJECT:
        raise RuntimeError("refusing to run against the main development project")
    for name in COLLECTIONS:
        if any(True for _ in db.collection(name).limit(1).stream()):
            raise RuntimeError(f"refusing to run: collection {name} is not empty (not a fresh disposable emulator)")
    # Test seeding only: account-access records (the real guard reads them) and one pre-Batch-1 legacy results record.
    for uid, state, role in ((STUDENT_UID, "active", "spm_leaver"), (OTHER_STUDENT_UID, "active", "spm_leaver"),
                             (LEGACY_UID, "active", "spm_leaver"), (DISABLED_UID, "disabled", "spm_leaver"),
                             (SCHOOL_UID, "active", "form_4_5")):
        db.collection("account_access").document(uid).create({"state": state, "version": 1})
        db.collection("users").document(uid).create({"name": "Synthetic Student", "role": role})
    db.collection("results").document(LEGACY_UID).create({
        "userId": LEGACY_UID, "email": "legacy@example.test", "status": "verified",
        "results": [{"subject": "BAHASA MELAYU", "grade": "A"}, {"subject": "SEJARAH", "grade": "B"},
                    {"subject": "PEND. ISLAM", "grade": "A-"}]})
    STATE["db"] = db


def stored(uid):
    snapshot = STATE["db"].collection("results").document(uid).get()
    return snapshot.to_dict() if snapshot.exists else None


def payload(**changes):
    body = {"qualification": "SPM", "exam_year": 2025, "intended_intake": "2027-JUL", "declaration_complete": True,
            "expected_revision": None,
            "results": [{"subject_id": "BAHASA_MELAYU", "grade": "A"}, {"subject_id": "BAHASA_INGGERIS", "grade": "B+"},
                        {"subject_id": "MATEMATIK", "grade": "A-"}, {"subject_id": "SEJARAH", "grade": "B"},
                        {"subject_id": "FIZIK", "grade": "TH"}]}
    body.update(changes)
    return body


# Student Batch 2 (test_10, test_11): synthetic programmes for the disposable project only (legacy JSON records with the
# A01 test eligibility fixture: provisional rules, minimum three credits, documented 2027-JUL baseline).
import copy  # noqa: E402
import json  # noqa: E402

COMPUTING = "Computing & Digital Technology"
IT_ID, NURSING_ID, MULTIMEDIA_ID = ("unikl_miit_diploma_it", "unikl_rcmp_diploma_nursing", "unikl_miit_diploma_multimedia")
_LEGACY = {r["program_id"]: r for r in json.loads(
    (BACKEND_DIR.parent / "frontend" / "src" / "assets" / "unikl_foundation_testplan.json").read_text(encoding="utf-8"))}
_A01 = next(f["eligibility"] for f in json.loads(
    (BACKEND_DIR / "tests" / "fixtures" / "eligibility_schema_fixtures.json").read_text(encoding="utf-8"))["fixtures"]
    if f["fixture_id"] == "A01-MIN-CREDITS")


def synthetic_programme(pid):
    return dict(copy.deepcopy(_LEGACY[pid]), status="active", eligibility=copy.deepcopy(_A01),
                application_intakes=["2027-JUL"])


class StudentProfileDisposableEmulatorTests(unittest.TestCase):
    """Ordered (unittest runs methods alphabetically): each test leaves the state the next expects."""

    def setUp(self):
        for target, kwargs in (("core.auth.firebase_auth.verify_id_token", {"side_effect": verify}),
                               ("core.auth._ensure_firebase_app", {})):
            patcher = mock.patch(target, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(routes.router, prefix="/api/me")
        app.include_router(routes.simulation_router, prefix="/api/me")
        app.include_router(ocr_routes.router, prefix="/api/me/ocr")
        app.include_router(assessment_routes.router, prefix="/api/assessment")
        app.include_router(recommendation_routes.router, prefix="/api/me")
        self.client = TestClient(app)
        for name in ("services.academic_profile_service", "auth", "core.student_access"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def test_01_first_save_creates_only_the_callers_document(self):
        response = self.client.put(URL, json=payload(), headers=STUDENT)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual((body["readiness"]["state"], body["profile"]["revision"]), ("ready", 1))
        doc = stored(STUDENT_UID)
        profile = doc["academicProfile"]
        self.assertEqual((profile["revision"], profile["source"], profile["examYear"]), (1, "manual_entry", 2025))
        self.assertIsInstance(profile["updatedAt"], datetime.datetime)          # real server timestamp
        self.assertEqual((doc["userId"], doc["email"], doc["status"]), (STUDENT_UID, "student@example.test",
                                                                        "manual_entry"))
        # M6-4 DATA-03: an SPM leaver's mirror is labelled as self-reported SPM results, never predicted grades.
        self.assertEqual((doc["recordType"], doc["verificationMethod"]), ("SELF_REPORTED_SPM_RESULTS", "MANUAL_ENTRY"))
        self.assertEqual(set(doc) - {"academicProfile"}, {"userId", "email", "results", "updatedAt", "status",
                                                          "recordType", "verificationMethod"})
        self.assertEqual(doc["results"][0], {"subject": "BAHASA MELAYU", "grade": "A"})
        self.assertIsNone(stored(OTHER_STUDENT_UID))
        # The legacy recommender still reads the mirrored fields.
        self.assertEqual(legacy.resolve_results(doc["results"])["MATEMATIK"], "A-")

    def test_02_another_student_sees_and_writes_only_their_own_record(self):
        before = stored(STUDENT_UID)
        response = self.client.get(URL, headers=OTHER)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((response.json()["profile"], response.json()["readiness"]["state"]), (None, "not_started"))
        forged = payload(user_id=STUDENT_UID)                                   # extra fields are refused outright
        self.assertEqual(self.client.put(URL, json=forged, headers=OTHER).status_code, 422)
        response = self.client.put(URL, json=payload(results=[{"subject_id": "MATEMATIK", "grade": "C"}],
                                                     declaration_complete=False), headers=OTHER)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["readiness"]["state"], "incomplete")
        self.assertEqual(stored(OTHER_STUDENT_UID)["userId"], OTHER_STUDENT_UID)
        self.assertEqual(stored(STUDENT_UID), before)

    def test_03_stale_revisions_and_real_preconditions_prevent_lost_updates(self):
        before = stored(STUDENT_UID)
        self.assertEqual(self.client.put(URL, json=payload(expected_revision=None), headers=STUDENT).status_code, 409)
        self.assertEqual(self.client.put(URL, json=payload(expected_revision=7), headers=STUDENT).status_code, 409)
        self.assertEqual(stored(STUDENT_UID), before)
        # A write that lands between the read and the commit fails Firestore's last-update-time precondition.
        ref = STATE["db"].collection("results").document(STUDENT_UID)
        old_snapshot = ref.get()
        ok = self.client.put(URL, json=payload(expected_revision=1, intended_intake="2027-OCT"), headers=STUDENT)
        self.assertEqual(ok.status_code, 200, ok.text)
        with self.assertRaises(profiles.AcademicProfileError) as ctx:
            profiles._commit(old_snapshot, ref, {"academicProfile": {"revision": 99}}, STUDENT_UID, "test")
        self.assertEqual(ctx.exception.code, profiles.PROFILE_CHANGED)
        self.assertEqual(stored(STUDENT_UID)["academicProfile"]["revision"], 2)
        # A create that races another create fails with AlreadyExists, reported the same way.
        missing = STATE["db"].collection("results").document("race-uid").get()
        STATE["db"].collection("results").document("race-uid").create({"userId": "race-uid"})
        with self.assertRaises(profiles.AcademicProfileError) as ctx:
            profiles._commit(missing, STATE["db"].collection("results").document("race-uid"),
                             {"academicProfile": {"revision": 1}}, "race-uid", "test")
        self.assertEqual(ctx.exception.code, profiles.PROFILE_CHANGED)
        self.assertEqual(stored("race-uid"), {"userId": "race-uid"})
        STATE["db"].collection("results").document("race-uid").delete()      # test cleanup only

    def test_04_invalid_input_writes_nothing(self):
        before = stored(STUDENT_UID)
        for body in (payload(expected_revision=2, results=[{"subject_id": "MATEMATIK", "grade": "A"},
                                                           {"subject_id": "MATEMATIK", "grade": "B"}]),
                     payload(expected_revision=2, results=[{"subject_id": "NOT_A_SUBJECT", "grade": "A"}]),
                     payload(expected_revision=2, results=[{"subject_id": "MATEMATIK", "grade": "A++"}]),
                     payload(expected_revision=2, intended_intake="2030-JAN"),
                     payload(expected_revision=2, qualification="STPM")):
            with self.subTest(body=body):
                self.assertEqual(self.client.put(URL, json=body, headers=STUDENT).status_code, 422)
        self.assertEqual(stored(STUDENT_UID), before)

    def test_05_the_real_account_access_guard_refuses_a_disabled_account(self):
        for method, kwargs in (("get", {}), ("put", {"json": payload()}), ("post", {})):
            path = f"{URL}/ocr-draft/simulate" if method == "post" else URL
            with self.subTest(method=method):
                self.assertEqual(getattr(self.client, method)(path, headers=DISABLED, **kwargs).status_code, 403)
        self.assertIsNone(stored(DISABLED_UID))

    def test_06_legacy_results_are_offered_for_review_and_never_back_filled(self):
        before = stored(LEGACY_UID)
        response = self.client.get(URL, headers=LEGACY)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertIsNone(body["profile"])
        self.assertEqual([e["subject_id"] for e in body["legacy_results"]["entries"]],
                         ["BAHASA_MELAYU", "SEJARAH", None])
        self.assertEqual(stored(LEGACY_UID), before)                            # reading changes nothing
        response = self.client.put(URL, json=payload(), headers=LEGACY)
        self.assertEqual(response.status_code, 200, response.text)
        doc = stored(LEGACY_UID)
        self.assertEqual((doc["academicProfile"]["revision"], doc["status"]), (1, "manual_entry"))
        self.assertEqual(len(doc["results"]), 5)

    def test_07_ocr_draft_review_confirm_and_discard(self):
        simulated = self.client.post(f"{URL}/ocr-draft/simulate", headers=STUDENT)
        self.assertEqual(simulated.status_code, 200, simulated.text)
        draft = stored(STUDENT_UID)["ocrDraft"]
        self.assertEqual((draft["status"], draft["origin"]), ("ocr_unconfirmed", "simulated"))
        self.assertIsInstance(draft["expiresAt"], datetime.datetime)
        self.assertEqual(stored(STUDENT_UID)["academicProfile"]["revision"], 2)  # the draft never touches the profile
        confirmed = self.client.post(f"{URL}/ocr-draft/confirm", json=payload(expected_revision=2), headers=STUDENT)
        self.assertEqual(confirmed.status_code, 200, confirmed.text)
        doc = stored(STUDENT_UID)
        self.assertNotIn("ocrDraft", doc)                                       # consumed in the same write
        self.assertEqual((doc["academicProfile"]["revision"], doc["academicProfile"]["source"]), (3, "ocr_confirmed"))
        again = self.client.post(f"{URL}/ocr-draft/confirm", json=payload(expected_revision=3), headers=STUDENT)
        self.assertEqual(again.status_code, 404)
        self.client.post(f"{URL}/ocr-draft/simulate", headers=OTHER)
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/discard", headers=OTHER).status_code, 200)
        self.assertNotIn("ocrDraft", stored(OTHER_STUDENT_UID))
        self.assertEqual(stored(OTHER_STUDENT_UID)["academicProfile"]["revision"], 1)
        self.assertEqual(stored(STUDENT_UID)["academicProfile"]["revision"], 3)

    def test_08_school_grades_are_classified_by_the_server_and_intake_feasibility_is_enforced(self):
        year = profiles._now().year
        refused = self.client.put(URL, json=payload(exam_year=year + 1, intended_intake=f"{year + 1}-JUL"),
                                  headers=SCHOOL)
        self.assertEqual(refused.status_code, 422, refused.text)                 # UAT case: intake in the SPM year
        self.assertIsNone(stored(SCHOOL_UID))
        response = self.client.put(URL, json=payload(exam_year=year + 1, intended_intake=profiles.INTAKE_NOT_LISTED),
                                   headers=SCHOOL)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual((body["readiness"]["intake"]["state"], body["readiness"]["assessment"]["allowed"]),
                         ("not_listed", True))
        self.assertEqual(stored(SCHOOL_UID)["academicProfile"]["evidenceType"], "current_school_grades")
        self.assertEqual(stored(STUDENT_UID)["academicProfile"]["evidenceType"], "actual_spm")
        # M6-4 DATA-03: school grades keep the predicted-grades label.
        self.assertEqual((stored(SCHOOL_UID)["recordType"], stored(SCHOOL_UID)["verificationMethod"]),
                         ("PREDICTED_GRADES", "MANUAL_ENTRY"))
        self.assertEqual(self.client.post(f"{URL}/ocr-draft/simulate", headers=SCHOOL).status_code, 422)

    def test_09_ocr_consent_and_reading_with_a_mocked_permitted_provider(self):
        """Student Batch 1B: a stand-in provider (no network) marked as permitted for this test only."""
        from PIL import Image, ImageDraw, PngImagePlugin        # requirements-ocr.txt: the endpoint decodes uploads
        picture = Image.new("RGB", (800, 600), "white")
        ImageDraw.Draw(picture).text((40, 40), "FICTIONAL TEST DATA  SEJARAH A  MATEMATIK A/B", fill="black")
        info = PngImagePlugin.PngInfo()
        info.add_text("Comment", "x" * 2048)
        buffer = io.BytesIO()
        picture.save(buffer, format="PNG", pnginfo=info)
        image = buffer.getvalue()

        class StandIn:
            async def extract(self, data, mime):
                return [{"subject": "SEJARAH", "grade": "A", "grade_status": "clear"},
                        {"subject": "MATEMATIK", "grade": "A/B", "grade_status": "unclear"},
                        {"subject": "NAMA: CALON FIKSYEN", "grade": ""}]
        policies = {**ocr_providers.POLICIES,
                    "gemini": replace(ocr_providers.POLICIES["gemini"], student_use_permitted=True)}
        before = stored(STUDENT_UID)
        with mock.patch.dict("os.environ", {"ROUTE2UNIKL_OCR_PROVIDER": "gemini"}), \
                mock.patch.object(ocr_providers, "POLICIES", policies), \
                mock.patch.object(ocr, "build_provider", return_value=StandIn()):
            ocr.RATE_LIMITER.reset()
            upload = {**STUDENT, "Content-Type": "image/png"}
            refused = self.client.post("/api/me/ocr/result-slip", content=image, headers=upload)
            self.assertEqual(refused.json()["detail"]["code"], "OCR_CONSENT_REQUIRED")
            notice = ocr.consent_notice()
            consent = self.client.post("/api/me/ocr/consent", headers=STUDENT, json={
                "version": notice["version"], "purpose": notice["purpose"], "provider": notice["provider"],
                "accepted": True})
            self.assertEqual(consent.status_code, 200, consent.text)
            record = STATE["db"].collection("ocr_consents").document(STUDENT_UID).get().to_dict()
            self.assertEqual(record["decision"], "accepted")
            self.assertIsInstance(record["recordedAt"], datetime.datetime)       # real server timestamp
            response = self.client.post("/api/me/ocr/result-slip", content=image, headers=upload)
            self.assertEqual(response.status_code, 200, response.text)
        after = stored(STUDENT_UID)
        self.assertEqual(after["ocrDraft"]["entries"], [{"text": "SEJARAH", "grade": "A"},
                                                        {"text": "MATEMATIK", "grade": "A/B", "gradeUnresolved": True}])
        view = self.client.get(URL, headers=STUDENT).json()["ocr_draft"]
        self.assertEqual((view["grades_needing_correction"], view["entries"][1]["normalised_grade"]), (1, None))
        self.assertEqual(after["ocrDraft"]["origin"], "provider")
        self.assertEqual((after["academicProfile"], after["results"]), (before["academicProfile"], before["results"]))
        self.assertIsNone(STATE["db"].collection("ocr_consents").document(OTHER_STUDENT_UID).get().to_dict())


    def test_10_assessment_session_with_real_preconditions_and_ownership(self):
        """Student Batch 2: server-owned session, server scoring, one submission, legacy mirror, ownership."""
        current = self.client.get(URL, headers=STUDENT).json()["profile"]
        saved = self.client.put(URL, json=payload(expected_revision=current["revision"]), headers=STUDENT)
        self.assertEqual(saved.status_code, 200, saved.text)
        db = STATE["db"]
        STATE["db"].collection("users").document(STUDENT_UID).update({"chosenInterests": [COMPUTING]})
        # Student Batch 3: retrieval reads the CURRENT Firestore programmes of the field (a synthetic one here)
        db.collection("programs").document(IT_ID).create(synthetic_programme(IT_ID))
        with mock.patch.dict("os.environ", {"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"}):
            started = self.client.post("/api/assessment/start", json={}, headers=STUDENT)
            self.assertEqual(started.status_code, 200, started.text)
            session = started.json()["session"]
            self.assertNotIn("correct_index", started.text)
            resumed = self.client.post("/api/assessment/start", json={}, headers=STUDENT).json()["session"]
            self.assertEqual(resumed["session_id"], session["session_id"])
        doc = db.collection("assessment_sessions").document(STUDENT_UID).get().to_dict()
        self.assertEqual((doc["uid"], doc["status"], doc["demonstration"]), (STUDENT_UID, "in_progress", True))
        retrieval = doc["context"]["retrieval"]
        self.assertEqual((doc["context"]["fields"], retrieval["source"], retrieval["method"]),
                         ([COMPUTING], "firestore", "lexical_bm25"))
        self.assertEqual([p["program_id"] for p in retrieval["fields"][COMPUTING]], [IT_ID])
        self.assertIsInstance(doc["expiresAt"], datetime.datetime)
        key = [q["correct_index"] for q in doc["questions"]]
        other = self.client.post("/api/assessment/submit", json={"session_id": session["session_id"], "answers": key},
                                 headers=OTHER)
        self.assertEqual(other.status_code, 404, "another student's session is never reachable")
        forged = self.client.post("/api/assessment/submit", headers=STUDENT,
                                  json={"session_id": session["session_id"], "answers": key, "score": 100})
        self.assertEqual(forged.status_code, 422)
        # UAT correction: autosaved progress with real update-time preconditions; a stale tab is refused.
        progress_url = "/api/assessment/progress"
        partial = key[:4] + [None] * 6
        saved = self.client.put(progress_url, headers=STUDENT,
                                json={"session_id": session["session_id"], "answers": partial, "revision": 0})
        self.assertEqual((saved.status_code, saved.json()["progress"]["revision"]), (200, 1), saved.text)
        stale = self.client.put(progress_url, headers=STUDENT,
                                json={"session_id": session["session_id"], "answers": [0] * 10, "revision": 0})
        self.assertEqual((stale.status_code, stale.json()["detail"]["code"]), (409, "ASSESSMENT_PROGRESS_STALE"))
        self.assertEqual(stale.json()["detail"]["progress"]["answers"], partial)
        other_save = self.client.put(progress_url, headers=OTHER,
                                     json={"session_id": session["session_id"], "answers": [0] * 10, "revision": 1})
        self.assertEqual(other_save.status_code, 404)
        stored_progress = db.collection("assessment_sessions").document(STUDENT_UID).get().to_dict()["progress"]
        self.assertEqual((stored_progress["answers"], stored_progress["revision"]), (partial, 1))
        self.assertIsInstance(stored_progress["savedAt"], datetime.datetime)
        reloaded = self.client.get("/api/assessment/current", headers=STUDENT).json()["session"]
        self.assertEqual((reloaded["session_id"], reloaded["progress"]["answers"]), (session["session_id"], partial))
        self.assertNotIn("correct_index", json.dumps(reloaded))
        submitted = self.client.post("/api/assessment/submit", headers=STUDENT,
                                     json={"session_id": session["session_id"], "answers": key, "revision": 1})
        self.assertEqual(submitted.status_code, 200, submitted.text)
        after = self.client.put(progress_url, headers=STUDENT,
                                json={"session_id": session["session_id"], "answers": key, "revision": 1})
        self.assertEqual((after.status_code, after.json()["detail"]["code"]), (409, "ASSESSMENT_ALREADY_SUBMITTED"))
        self.assertEqual(submitted.json()["session"]["result"]["overall"]["score"], 100.0)
        again = self.client.post("/api/assessment/submit", json={"session_id": session["session_id"], "answers": key},
                                 headers=STUDENT)
        self.assertEqual((again.status_code, again.json()["detail"]["code"]), (409, "ASSESSMENT_ALREADY_SUBMITTED"))
        legacy_record = db.collection("ai_assessments").document(STUDENT_UID).get().to_dict()
        self.assertEqual((legacy_record["isDemoMode"], len(legacy_record["answers"])), (True, 10))
        self.assertIsInstance(legacy_record["completedAt"], datetime.datetime)       # real server timestamp
        evidence = assessment_service.trusted_evidence(STUDENT_UID)
        self.assertEqual((evidence.score, evidence.field_scores), (100.0, {COMPUTING: 100.0}))
        self.assertIsNone(db.collection("assessment_sessions").document(OTHER_STUDENT_UID).get().to_dict())

    def test_11_structured_recommendations_follow_firestore_programme_changes(self):
        """Student Batch 2: flag-gated endpoint over SYNTHETIC programmes written to this disposable project."""
        db = STATE["db"]
        for pid in (NURSING_ID, MULTIMEDIA_ID):                       # IT_ID was created by test_10
            db.collection("programs").document(pid).create(synthetic_programme(pid))
        with mock.patch.dict("os.environ", {recommendation_routes.FLAG_ENV: ""}):
            self.assertEqual(self.client.get("/api/me/recommendations", headers=STUDENT).status_code, 404)
        with mock.patch.dict("os.environ", {recommendation_routes.FLAG_ENV: "enabled"}):
            # Student Batch 3: the demonstration score of test_10 is excluded outside the demonstration workflow
            outside = self.client.get("/api/me/recommendations", headers=STUDENT).json()
            self.assertEqual(outside["assessment"]["status"], "demonstration_excluded")
        with mock.patch.dict("os.environ", {recommendation_routes.FLAG_ENV: "enabled",
                                            "ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"}):
            first = self.client.get("/api/me/recommendations", headers=STUDENT)
            self.assertEqual(first.status_code, 200, first.text)
            body = first.json()
            listed = [i["program_id"] for i in body["recommendations"] + body["unranked_eligible"]]
            self.assertEqual(listed, [IT_ID], "only the student's interest (Computing) is ranked")
            self.assertEqual(body["ranking"]["components_used"], ["academic", "interest", "assessment"])
            self.assertEqual({i["program_id"] for i in body["explore_other_programmes"]}, {NURSING_ID, MULTIMEDIA_ID})
            self.assertEqual(body["assessment"]["status"], "server_validated")
            db.collection("programs").document(NURSING_ID).update({"status": "archived"})
            db.collection("programs").document(MULTIMEDIA_ID).update({
                "eligibility.revision": 2, "eligibility.pathways": [dict(
                    synthetic_programme(MULTIMEDIA_ID)["eligibility"]["pathways"][0], min_credits=9)]})
            second = self.client.get("/api/me/recommendations", headers=STUDENT).json()
            plan = self.client.get("/api/me/preparation-plan", params={"programId": IT_ID}, headers=STUDENT)
            self.assertEqual(plan.status_code, 200, plan.text)
            self.assertEqual(plan.json()["programme"]["program_id"], IT_ID)
            archived = self.client.get("/api/me/preparation-plan", params={"programId": NURSING_ID}, headers=STUDENT)
            self.assertEqual((archived.status_code, archived.json()["detail"]["code"]), (404, "PROGRAMME_NOT_AVAILABLE"))
        self.assertNotIn(NURSING_ID, json.dumps(second), "an archived programme disappears on the next request")
        changed = next(e for e in second["excluded"] if e["program_id"] == MULTIMEDIA_ID)
        self.assertEqual((changed["rules"]["revision"], changed["category"]), (2, "academic_requirements_not_met"))
        self.assertEqual([i["program_id"] for i in second["recommendations"]], [IT_ID])


if __name__ == "__main__":
    unittest.main()
