# backend/integration_tests/test_admin_student_integration_emulator.py
"""
M5-1 Full Admin-Student Integration Verification, through the REAL backend application (main.app, emulator mode) with
REAL Firebase Authentication emulator tokens, against a DISPOSABLE emulator pair (project demo-route2unikl-disposable).

Every administrator change goes through the admin HTTP API with a real token carrying the `admin: true` custom claim;
every student observation goes through the student HTTP API with a real student token (students are registered
through the real registration route, so they have real account-access records). Browser-side checks use the Firestore
REST API with the student's real ID token against the repository's `firestore.rules` (loaded into the emulator).

Never run this against the main development emulator (127.0.0.1:8080, demo-route2unikl): the shared module set-up of
test_auth_emulator WIPES both emulators. The module refuses to run unless ALL of these hold (checked before anything
is wiped or written): ROUTE2UNIKL_DISPOSABLE_EMULATOR=1; GCLOUD_PROJECT is demo-route2unikl-disposable; the Firestore
emulator is a loopback address on a port other than 8080.

How to run: like the other disposable modules, `firebase emulators:exec --only auth,firestore --project
demo-route2unikl-disposable --config <scratch firebase.json>` from a directory OUTSIDE the repository, running
`.venv\\Scripts\\python.exe -m unittest integration_tests.test_admin_student_integration_emulator`.

Data: synthetic programmes built from the reviewed 2027 rule objects (A01, A07, B02) with synthetic records, seeded into
the disposable project only; synthetic students; the emulator-only synthetic question bank (no AI provider, no
network beyond loopback). Nothing here touches the day-to-day catalogue or UAT accounts.
"""
import copy
import os
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

DISPOSABLE_PROJECT = "demo-route2unikl-disposable"


def _refuse_unless_disposable():
    if os.environ.get("ROUTE2UNIKL_DISPOSABLE_EMULATOR") != "1":
        raise unittest.SkipTest("disposable emulator not enabled (ROUTE2UNIKL_DISPOSABLE_EMULATOR=1)")
    host = os.environ.get("FIRESTORE_EMULATOR_HOST", "")
    if os.environ.get("GCLOUD_PROJECT") != DISPOSABLE_PROJECT or host.rsplit(":", 1)[-1] == "8080" \
            or not host.startswith(("127.0.0.1:", "localhost:")):
        raise RuntimeError("refusing to run: this module wipes its emulators; it needs the disposable project "
                           f"{DISPOSABLE_PROJECT} on a Firestore port other than 8080")


# test_auth_emulator refuses non-demo projects at import; the stricter disposable check runs first in setUpModule.
from integration_tests.test_auth_emulator import (  # noqa: E402
    HTTP_HOSTS, PROJECT_ID, bearer, new_student, sign_in)
from integration_tests.test_auth_emulator import setUpModule as auth_set_up  # noqa: E402
from integration_tests.test_auth_emulator import tearDownModule as auth_tear_down  # noqa: E402
from integration_tests.test_local_account_flow import (  # noqa: E402
    DOCUMENTS, PRODUCTION_RULES, REGISTER_URL, import_main, load_rules, registration_body)

import requests  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from firebase_admin import auth as firebase_auth  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from services import account_access_service  # noqa: E402
from services import assessment_service  # noqa: E402
from tests.test_admin_batch2 import new_record  # noqa: E402
from tests.test_admin_programs import metadata, reviewed_eligibility  # noqa: E402
from tests.test_program_repository import program_doc  # noqa: E402

COMPUTING, ENGINEERING = "Computing & Digital Technology", "Engineering & Technology"
ALPHA, BRAVO, ENGINE = "unikl_miit_diploma_m5_alpha", "unikl_miit_diploma_m5_bravo", "unikl_mfi_diploma_m5_engine"
DRAFT_ID = "unikl_miit_diploma_m5_draft"
REASON = "M5-1 disposable integration test"
STUDENT_DATA = ("users", "results", "ai_assessments", "ocr_consents", "assessment_sessions")
RECS, PLAN = "/api/me/recommendations", "/api/me/preparation-plan"
PROFILE = {"qualification": "SPM", "exam_year": 2025, "intended_intake": "2027-JUL", "declaration_complete": True,
           "expected_revision": None,
           "results": [{"subject_id": s, "grade": g} for s, g in (
               ("BAHASA_MELAYU", "B"), ("SEJARAH", "C"), ("BAHASA_INGGERIS", "A"), ("MATEMATIK", "A"),
               ("MATEMATIK_TAMBAHAN", "B"), ("FIZIK", "A"), ("KIMIA", "A"), ("BIOLOGI", "B"),
               ("PRINSIP_PERAKAUNAN", "A"), ("EKONOMI", "B"))]}
RESOURCES = [{"title": "Programming basics (synthetic)", "platform": "Example Courses", "subject": "Programming",
              "link": "https://courses.example.test/programming"},
             {"title": "Discrete maths (synthetic)", "platform": "Example Courses", "subject": "Mathematics",
              "link": "https://courses.example.test/discrete"}]
STATE = {}
_patchers = []


def setUpModule():
    _refuse_unless_disposable()
    # Structured recommendations on, and the local demonstration workflow (synthetic question bank, emulator only).
    patcher = mock.patch.dict(os.environ, {"ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS": "enabled",
                                           "ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"})
    patcher.start()
    _patchers.append(patcher)
    auth_set_up()                       # emulator mode for this process, both disposable emulators wiped
    load_rules(PRODUCTION_RULES)        # the repository's firestore.rules (emulator API only; never deployed)
    db = core_firebase.initialize_firebase()
    if db.project != DISPOSABLE_PROJECT:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    for program_id, code, institute, category, title in (
            (ALPHA, "A01", "MIIT", COMPUTING, "Diploma in M5 Alpha Computing"),
            (BRAVO, "A07", "MIIT", COMPUTING, "Diploma in M5 Bravo Computing"),
            (ENGINE, "B02", "MFI", ENGINEERING, "Diploma in M5 Engine Technology")):
        doc = program_doc(program_id, title=title, level="Diploma", pathway_category=category,
                          alternative_pathway_ids=[], preparatory_guideline=copy.deepcopy(RESOURCES),
                          knowledge_context=f"{title}: synthetic first-year topics for integration testing.",
                          **metadata(code, institute), eligibility=reviewed_eligibility(code))
        for name in ("created_at", "updated_at", "updated_by", "version"):
            doc.pop(name, None)
        db.collection("programs").document(program_id).create(doc)          # test seeding only (disposable)
    STATE["db"] = db


def tearDownModule():
    try:
        auth_tear_down()
    finally:
        while _patchers:
            _patchers.pop().stop()


# ------------------------------------------------------------------------------------------------ helpers
def browser(token, method, path, fields=None):
    """A browser SDK request through the Firestore REST API, evaluated against firestore.rules."""
    url = f"{DOCUMENTS}/{path}"
    body = None
    if fields is not None:
        url += "?" + "&".join(f"updateMask.fieldPaths={name}" for name in fields)
        body = {"fields": fields}
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return requests.request(method, url, json=body, headers=headers, timeout=10).status_code


def strings(values):
    return {"arrayValue": {"values": [{"stringValue": v} for v in values]}}


def item_ids(response, name):
    return [item["program_id"] for item in response.get(name) or []]


def everywhere(response):
    names = ("recommendations", "unranked_eligible", "explore_other_programmes", "conditional_alternatives",
             "availability_unconfirmed", "applicability_review", "admissions_review", "more_information_needed",
             "requirements_not_established", "other_routes", "excluded")
    return {pid for name in names for pid in item_ids(response, name)}


def eligible(response):
    return set(item_ids(response, "recommendations") + item_ids(response, "unranked_eligible")
               + item_ids(response, "explore_other_programmes"))


class AdminStudentIntegrationTests(unittest.TestCase):
    """Ordered (unittest runs methods alphabetically): each test leaves the state the next expects."""

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(import_main().app)    # emulator mode: every admin write and account route mounted
        admin = new_student()
        firebase_auth.set_custom_user_claims(admin.uid, {"admin": True})
        account_access_service.provision_access_record(admin.uid)  # M5-2: administrators need an active account-access record
        cls.admin = SimpleAccount(admin, sign_in(admin).json()["idToken"])
        cls.alice = cls.register("Alice Synthetic", [COMPUTING])
        cls.ben = cls.register("Ben Synthetic", [ENGINEERING])

    @classmethod
    def register(cls, name, interests):
        body = registration_body(name=name)
        response = cls.client.post(REGISTER_URL, json=body)
        assert response.status_code == 201, response.text
        account = SimpleAccount(type("A", (), {"email": body["email"], "password": body["password"],
                                               "uid": firebase_auth.get_user_by_email(body["email"]).uid})(), None)
        account.sign_in()
        saved = cls.client.put("/api/me/academic-profile", json=dict(PROFILE), headers=bearer(account.token))
        assert saved.status_code == 200, saved.text
        # Interests are written by the browser (ProfileIngestion.jsx) under firestore.rules, exactly as here.
        status = browser(account.token, "PATCH", f"users/{account.uid}", {"chosenInterests": strings(interests)})
        assert status == 200, status
        return account

    # -------------------------------------------------------------------------------------------- requests
    def admin_get(self, path):
        return self.client.get(path, headers=bearer(self.admin.token))

    def admin_write(self, method, path, body, expect=200):
        response = getattr(self.client, method)(path, json=body, headers=bearer(self.admin.token))
        self.assertEqual(response.status_code, expect, response.text)
        return response

    def version(self, program_id):
        return self.admin_get(f"/api/admin/programs/{program_id}").json()["version"]

    def recs(self, account, expect=200):
        response = self.client.get(RECS, headers=bearer(account.token))
        self.assertEqual(response.status_code, expect, response.text)
        return response.json()

    def plan(self, account, program_id, expect=200):
        response = self.client.get(PLAN, params={"programId": program_id}, headers=bearer(account.token))
        self.assertEqual(response.status_code, expect, response.text)
        return response.json()

    def code(self, response):
        detail = response.json().get("detail")
        return response.status_code, detail.get("code") if isinstance(detail, dict) else None

    def set_interests(self, account, interests):
        self.assertEqual(browser(account.token, "PATCH", f"users/{account.uid}",
                                 {"chosenInterests": strings(interests)}), 200)

    # ============================================================================ authorisation and identity
    def test_01_role_separation_and_token_identity(self):
        self.assertEqual(self.client.get(RECS).status_code, 401, "no token")
        for path in ("/api/admin/programs", "/api/admin/verify", "/api/admin/users", "/api/admin/system/info"):
            self.assertEqual(self.client.get(path, headers=bearer(self.alice.token)).status_code, 403, path)
        self.assertEqual(self.client.patch(f"/api/admin/programs/{ALPHA}/details", headers=bearer(self.alice.token),
                                           json={"expected_version": "x", "reason": REASON, "campuses": "X"}
                                           ).status_code, 403, "a student cannot write programmes")
        self.assertEqual(self.admin_get("/api/admin/programs").status_code, 200)
        # The admin claim gives no student-data access: since M5-2 the administrator has an active account-access
        # record, so the student routes reach only the administrator's OWN (empty) student data, never a student's.
        self.assertEqual(self.code(self.client.get(RECS, headers=bearer(self.admin.token))),
                         (409, "ACADEMIC_PROFILE_NOT_READY"))
        # Identity comes from the token: a client-supplied user ID of another student is refused.
        forged = self.client.post("/api/assessment/start", json={"userId": self.ben.uid}, headers=bearer(self.alice.token))
        self.assertEqual(forged.status_code, 403)
        alice, ben = self.recs(self.alice), self.recs(self.ben)
        self.assertEqual((alice["evidence"]["interests"], ben["evidence"]["interests"]), ([COMPUTING], [ENGINEERING]))

    def test_02_firestore_rules_agree_with_the_backend_managed_records(self):
        alice, ben = self.alice, self.ben
        self.assertEqual(browser(alice.token, "GET", f"results/{alice.uid}"), 200, "own results readable")
        self.assertEqual(browser(ben.token, "GET", f"results/{alice.uid}"), 403, "never another student's")
        self.assertEqual(browser(alice.token, "PATCH", f"results/{alice.uid}", {"status": {"stringValue": "verified"}}),
                         403, "results are backend-written only")
        for collection in ("assessment_sessions", "ocr_consents", "account_access", "programme_drafts",
                           "announcements", "programme_audit"):
            self.assertEqual(browser(alice.token, "GET", f"{collection}/{alice.uid}"), 403, collection)
        self.assertEqual(browser(alice.token, "PATCH", f"assessment_sessions/{alice.uid}",
                                 {"status": {"stringValue": "submitted"}}), 403)
        self.assertEqual(browser(None, "GET", f"programs/{ALPHA}"), 200, "the catalogue is public-read")
        self.assertEqual(browser(self.admin.token, "PATCH", f"programs/{ALPHA}", {"title": {"stringValue": "X"}}),
                         403, "no browser programme writes, Admin included")
        # The progress flags the Batch 3 pages write directly (Recommendation.jsx, PreparationPlan.jsx).
        self.assertEqual(browser(alice.token, "PATCH", f"users/{alice.uid}", {
            "currentStep": {"integerValue": "5"}, "hasViewedRecommendations": {"booleanValue": True},
            "hasCompletedPreparationPlan": {"booleanValue": True}}), 200)
        self.assertEqual(browser(alice.token, "PATCH", f"users/{alice.uid}", {"role": {"stringValue": "admin"}}), 403)

    # ============================================================================ catalogue -> student
    def test_03_baseline_recommendations_and_plans_come_from_firestore(self):
        alice = self.recs(self.alice)
        self.assertEqual(alice["contract_version"], 4)
        self.assertEqual(set(item_ids(alice, "recommendations")), {ALPHA, BRAVO})
        self.assertEqual(item_ids(alice, "explore_other_programmes"), [ENGINE])
        plan = self.plan(self.alice, ALPHA)
        self.assertEqual((plan["standing"]["status"], plan["standing"]["requirements"]["status"]),
                         ("recommended", "provisional"))
        self.assertEqual(sorted(r["link"] for p in plan["priorities"] for r in p["resources"]),
                         sorted(r["link"] for r in RESOURCES))

    def test_04_programme_information_updates_reach_students_on_the_next_request(self):
        self.admin_write("patch", f"/api/admin/programs/{ALPHA}/details", {
            "expected_version": self.version(ALPHA), "reason": REASON,
            "short_description": "Updated by the M5-1 integration test.",
            "knowledge_context": "Updated M5-1 knowledge: data structures, networks and software projects."})
        item = next(i for i in self.recs(self.alice)["recommendations"] if i["program_id"] == ALPHA)
        self.assertEqual(item["short_description"], "Updated by the M5-1 integration test.")
        plan = self.plan(self.alice, ALPHA)
        self.assertEqual(plan["programme"]["knowledge_context"],
                         "Updated M5-1 knowledge: data structures, networks and software projects.")

    def test_05_eligibility_changes_are_reflected_and_reverted(self):
        original = self.admin_get(f"/api/admin/programs/{ALPHA}").json()["eligibility"]
        stricter = copy.deepcopy(original)
        stricter["pathways"][0]["min_credits"] = 12
        self.admin_write("put", f"/api/admin/programs/{ALPHA}/eligibility",
                         {"expected_version": self.version(ALPHA), "reason": REASON, "eligibility": stricter})
        after = self.recs(self.alice)
        excluded = next(i for i in after["excluded"] if i["program_id"] == ALPHA)
        self.assertEqual((excluded["category"], excluded["rules"]["revision"]),
                         ("academic_requirements_not_met", original["revision"] + 1))
        self.assertNotIn(ALPHA, eligible(after))
        plan = self.plan(self.alice, ALPHA)
        self.assertEqual((plan["standing"]["status"], plan["standing"]["academic_requirements_met"]), ("not_met", False))
        self.assertIn("min_credits", [g["kind"] for g in plan["entry_requirements"]["gaps"]])
        # The server increments the rule revision; an edit based on the earlier revision is refused as stale
        # (PROGRAM_CHANGED), so the restore starts from the CURRENT stored rules, as the admin editor does.
        stale = self.client.put(f"/api/admin/programs/{ALPHA}/eligibility", headers=bearer(self.admin.token),
                                json={"expected_version": self.version(ALPHA), "reason": REASON, "eligibility": original})
        self.assertEqual(self.code(stale), (409, "PROGRAM_CHANGED"))
        restored = self.admin_get(f"/api/admin/programs/{ALPHA}").json()["eligibility"]
        self.assertEqual(restored["revision"], original["revision"] + 1)
        restored["pathways"][0]["min_credits"] = original["pathways"][0]["min_credits"]
        self.admin_write("put", f"/api/admin/programs/{ALPHA}/eligibility",
                         {"expected_version": self.version(ALPHA), "reason": REASON, "eligibility": restored})
        self.assertIn(ALPHA, item_ids(self.recs(self.alice), "recommendations"))

    def test_06_intake_availability_changes_are_reflected_and_reverted(self):
        detail = self.admin_get(f"/api/admin/programs/{ALPHA}").json()
        before = detail["program"]
        body = {"expected_version": detail["version"], "reason": REASON, "application_intakes": ["2027-JAN-FEB"],
                "source_document": before["source_document"], "source_as_at": before["source_as_at"]}
        self.admin_write("put", f"/api/admin/programs/{ALPHA}/intakes", body)
        after = self.recs(self.alice)
        excluded = next(i for i in after["excluded"] if i["program_id"] == ALPHA)
        self.assertEqual(excluded["category"], "availability")
        self.assertNotIn(ALPHA, eligible(after))
        self.assertEqual(self.plan(self.alice, ALPHA)["standing"]["status"], "not_offered")
        body.update(expected_version=self.version(ALPHA), application_intakes=before["application_intakes"])
        self.admin_write("put", f"/api/admin/programs/{ALPHA}/intakes", body)
        self.assertIn(ALPHA, item_ids(self.recs(self.alice), "recommendations"))

    def test_07_learning_resources_created_updated_and_removed(self):
        changed = [dict(RESOURCES[0], title="Programming basics, second edition (synthetic)"),
                   {"title": "Networks primer (synthetic)", "platform": "Example Courses", "subject": "Networking",
                    "link": "https://courses.example.test/networks"}]          # RESOURCES[1] removed
        self.admin_write("put", f"/api/admin/programs/{ALPHA}/resources",
                         {"expected_version": self.version(ALPHA), "reason": REASON, "resources": changed})
        plan = self.plan(self.alice, ALPHA)
        listed = {r["link"]: r for p in plan["priorities"] for r in p["resources"]}
        self.assertEqual(set(listed), {changed[0]["link"], changed[1]["link"]})
        self.assertEqual(listed[changed[0]["link"]]["title"], changed[0]["title"])
        self.assertNotIn(RESOURCES[1]["link"], listed, "a removed resource never reappears")
        self.assertTrue(all(r["link_status"] == "not_checked" and r["source"] == "programme_record"
                            for r in listed.values()))
        item = next(i for i in self.recs(self.alice)["recommendations"] if i["program_id"] == ALPHA)
        self.assertEqual(sorted(r["link"] for r in item["resources"]), sorted(listed))

    # ============================================================================ assessment context
    def test_08_assessment_retrieval_uses_current_firestore_context_and_sessions_keep_provenance(self):
        started = self.client.post("/api/assessment/start", json={}, headers=bearer(self.alice.token))
        self.assertEqual(started.status_code, 200, started.text)
        session_id = started.json()["session"]["session_id"]
        stored = STATE["db"].collection("assessment_sessions").document(self.alice.uid).get().to_dict()
        retrieved = {p["program_id"]: p["content_hash"] for p in stored["context"]["retrieval"]["fields"][COMPUTING]}
        self.assertEqual(set(retrieved), {ALPHA, BRAVO}, "active Computing programmes only")
        key = [q["correct_index"] for q in stored["questions"]]
        submitted = self.client.post("/api/assessment/submit", headers=bearer(self.alice.token),
                                     json={"session_id": session_id, "answers": key})
        self.assertEqual(submitted.status_code, 200, submitted.text)
        # An administrator edits the programme content after the session was generated.
        self.admin_write("patch", f"/api/admin/programs/{ALPHA}/details", {
            "expected_version": self.version(ALPHA), "reason": REASON,
            "knowledge_context": "Changed again after the assessment: cloud systems and security."})
        fresh = assessment_service.generation_context(self.alice.uid)["retrieval"]["fields"][COMPUTING]
        fresh_hashes = {p["program_id"]: p["content_hash"] for p in fresh}
        self.assertNotEqual(fresh_hashes[ALPHA], retrieved[ALPHA], "new retrieval reads the current record")
        self.assertEqual(fresh_hashes[BRAVO], retrieved[BRAVO])
        kept = STATE["db"].collection("assessment_sessions").document(self.alice.uid).get().to_dict()
        self.assertEqual(kept["context"], stored["context"], "the completed session keeps its original provenance")
        self.assertEqual(kept["status"], "submitted")
        assessment = self.recs(self.alice)["assessment"]
        self.assertEqual((assessment["status"], assessment["trusted"]), ("server_validated", True))
        STATE["session_context"] = stored["context"]

    def test_09_archive_and_reactivate_reach_recommendations_plans_retrieval_and_the_public_api(self):
        self.admin_write("post", f"/api/admin/programs/{ALPHA}/archive",
                         {"expected_version": self.version(ALPHA), "reason": REASON})
        after = self.recs(self.alice)
        self.assertNotIn(ALPHA, everywhere(after), "an archived programme is not listed at all")
        self.assertEqual(self.code(self.client.get(PLAN, params={"programId": ALPHA},
                                                   headers=bearer(self.alice.token))), (404, "PROGRAMME_NOT_AVAILABLE"))
        self.assertNotIn(ALPHA, [p["program_id"] for p in self.client.get("/api/programs").json()["programs"]])
        context = assessment_service.generation_context(self.alice.uid)["retrieval"]
        self.assertEqual([p["program_id"] for p in context["fields"][COMPUTING]], [BRAVO])
        self.assertEqual(after["assessment"]["status"], "server_validated", "field evidence is unaffected")
        self.assertEqual(STATE["db"].collection("assessment_sessions").document(self.alice.uid).get()
                         .to_dict()["context"], STATE["session_context"], "provenance still names what was used")
        self.admin_write("post", f"/api/admin/programs/{ALPHA}/reactivate",
                         {"expected_version": self.version(ALPHA), "reason": REASON})
        self.assertIn(ALPHA, item_ids(self.recs(self.alice), "recommendations"))
        self.assertEqual(self.plan(self.alice, ALPHA)["standing"]["status"], "recommended")

    def test_10_stale_and_synthetic_evidence_stay_isolated_after_catalogue_changes(self):
        self.set_interests(self.alice, [ENGINEERING])
        stale = self.recs(self.alice)
        self.assertEqual((stale["assessment"]["status"], stale["assessment"]["trusted"]), ("stale", False))
        self.assertTrue(all(item["components"]["assessment"] is None
                            for name in ("recommendations", "unranked_eligible", "explore_other_programmes")
                            for item in stale.get(name) or []))
        plan = self.plan(self.alice, ALPHA)
        self.assertEqual((plan["assessment"]["used"], plan["assessment"]["demonstration"]), (False, False))
        self.set_interests(self.alice, [COMPUTING])
        current = self.recs(self.alice)
        self.assertEqual(current["assessment"]["status"], "server_validated")
        self.assertTrue(current["ranking"]["assessment_demonstration"], "labelled demonstration evidence")
        with mock.patch.dict(os.environ, {"ROUTE2UNIKL_ASSESSMENT_PROVIDER": ""}):
            outside = self.recs(self.alice)
        self.assertEqual((outside["assessment"]["status"], outside["assessment"]["trusted"]),
                         ("demonstration_excluded", False), "synthetic evidence outside the demonstration workflow")

    # ============================================================================ admin safeguards
    def test_11_drafts_reach_students_only_through_controlled_publication(self):
        record = new_record(title="Diploma in M5 Draft Computing", pathway_category=COMPUTING, programme_code="Z97",
                            alternative_pathway_ids=[])
        self.admin_write("post", "/api/admin/programme-drafts", {"program_id": DRAFT_ID, "record": record,
                                                                 "eligibility": reviewed_eligibility("A01"),
                                                                 "reason": REASON})
        self.assertFalse(STATE["db"].collection("programs").document(DRAFT_ID).get().exists)
        self.assertNotIn(DRAFT_ID, everywhere(self.recs(self.alice)))
        self.assertEqual(self.code(self.client.get(PLAN, params={"programId": DRAFT_ID},
                                                   headers=bearer(self.alice.token))), (404, "PROGRAMME_NOT_AVAILABLE"))
        self.assertNotIn(DRAFT_ID, [p["program_id"] for p in self.client.get("/api/programs").json()["programs"]])
        retrieval = assessment_service.generation_context(self.alice.uid)["retrieval"]
        self.assertNotIn(DRAFT_ID, {p["program_id"] for items in retrieval["fields"].values() for p in items})
        self.assertEqual(browser(self.alice.token, "GET", f"programme_drafts/{DRAFT_ID}"), 403)
        # M5-2: controlled publication (explicit confirmation, atomic, audited) makes it visible immediately.
        draft = self.admin_get(f"/api/admin/programme-drafts/{DRAFT_ID}").json()
        self.assertEqual(draft["publish_readiness"], {"allowed": True, "blockers": []})
        body = {"expected_version": draft["version"], "reason": REASON, "confirm_program_id": DRAFT_ID,
                "confirm_programme_code": "Z98"}
        wrong = self.client.post(f"/api/admin/programme-drafts/{DRAFT_ID}/publish", json=body,
                                 headers=bearer(self.admin.token))
        self.assertEqual(self.code(wrong), (422, "PUBLICATION_CONFIRMATION_MISMATCH"))
        self.assertEqual(self.code(self.client.post(f"/api/admin/programme-drafts/{DRAFT_ID}/publish",
                                                    json={**body, "confirm_programme_code": "Z97"},
                                                    headers=bearer(self.alice.token))), (403, None))
        self.assertFalse(STATE["db"].collection("programs").document(DRAFT_ID).get().exists)
        self.admin_write("post", f"/api/admin/programme-drafts/{DRAFT_ID}/publish",
                         {**body, "confirm_programme_code": "Z97"})
        self.assertTrue(STATE["db"].collection("programs").document(DRAFT_ID).get().exists)
        self.assertIn(DRAFT_ID, [p["program_id"] for p in self.client.get("/api/programs").json()["programs"]])
        self.assertIn(DRAFT_ID, item_ids(self.recs(self.alice), "recommendations"))
        self.assertEqual(self.plan(self.alice, DRAFT_ID)["standing"]["status"], "recommended")
        retrieval = assessment_service.generation_context(self.alice.uid)["retrieval"]
        self.assertIn(DRAFT_ID, {p["program_id"] for p in retrieval["fields"][COMPUTING]})
        audits = [s.to_dict() for s in STATE["db"].collection("programme_audit").stream()
                  if (s.to_dict() or {}).get("programId") == DRAFT_ID]
        self.assertEqual(sorted(a["operation"] for a in audits), ["create_draft", "publish", "publish_draft"])

    def test_12_announcements_reach_the_public_api_only_while_published(self):
        created = self.admin_write("post", "/api/admin/system/announcements",
                                   {"title": "M5-1 integration notice", "body": "Synthetic announcement."}).json()
        announcement_id = created["announcement_id"]

        def version():
            items = self.admin_get("/api/admin/system/announcements").json()["items"]
            return next(a for a in items if a["announcement_id"] == announcement_id)["version"]

        def public():
            return [a["title"] for a in self.client.get("/api/announcements").json()["items"]]
        self.assertEqual(public(), [], "a draft announcement is not public")
        self.admin_write("post", f"/api/admin/system/announcements/{announcement_id}/publish",
                         {"expected_version": version()})
        self.assertEqual(public(), ["M5-1 integration notice"])
        self.assertEqual(self.client.get("/api/announcements", headers=bearer(self.alice.token)).status_code, 200)
        self.admin_write("post", f"/api/admin/system/announcements/{announcement_id}/archive",
                         {"expected_version": version()})
        self.assertEqual(public(), [])

    def test_12b_announcement_pages_and_dashboard_assessment_statistics(self):
        """M5-2 UAT corrections: real Firestore pagination (newest first, published only) and the admin dashboard's
        server-scored / demonstration / legacy assessment counts."""
        ids = []
        for n in range(4):
            created = self.admin_write("post", "/api/admin/system/announcements",
                                       {"title": f"Paged notice {n}", "body": "Synthetic."}).json()
            items = self.admin_get("/api/admin/system/announcements").json()["items"]
            current = next(a for a in items if a["announcement_id"] == created["announcement_id"])
            self.admin_write("post", f"/api/admin/system/announcements/{created['announcement_id']}/publish",
                             {"expected_version": current["version"]})
            ids.append(created["announcement_id"])
        dashboard = self.client.get("/api/announcements?limit=3").json()
        self.assertEqual((len(dashboard["items"]), dashboard["total"], dashboard["next_offset"]), (3, 4, 3))
        rest = self.client.get("/api/announcements?offset=3&limit=3").json()
        self.assertEqual((len(rest["items"]), rest["next_offset"]), (1, None))
        listed = [a["announcement_id"] for a in dashboard["items"] + rest["items"]]
        self.assertEqual(sorted(listed), sorted(ids), "each published announcement once; the archived one never")
        times = [a["published_at"] for a in dashboard["items"] + rest["items"]]
        self.assertEqual(times, sorted(times, reverse=True))
        stats = self.admin_get("/api/admin/dashboard").json()["students"]["assessments"]
        # test_08: one submitted session from the emulator-only synthetic bank (a demonstration), no legacy-only record
        self.assertEqual((stats["completed"], stats["completed_demonstration"], stats["completed_genuine"],
                          stats["legacy_unverified"]), (1, 1, 0, 0))

    # ============================================================================ account lifecycle
    def student_routes(self, token):
        """Every student-data route introduced by the student batches, with harmless bodies."""
        headers = bearer(token)
        return {
            "recommendations": self.client.get(RECS, headers=headers),
            "preparation-plan": self.client.get(PLAN, params={"programId": BRAVO}, headers=headers),
            "academic-profile": self.client.get("/api/me/academic-profile", headers=headers),
            "academic-reference": self.client.get("/api/me/academic-reference", headers=headers),
            "ocr-status": self.client.get("/api/me/ocr/status", headers=headers),
            "assessment-current": self.client.get("/api/assessment/current", headers=headers),
            "assessment-start": self.client.post("/api/assessment/start", json={}, headers=headers),
            "assessment-progress": self.client.put("/api/assessment/progress", headers=headers,
                                                   json={"session_id": "s" * 24, "answers": [None], "revision": 0}),
            "assessment-submit": self.client.post("/api/assessment/submit", headers=headers,
                                                  json={"session_id": "s" * 24, "answers": [0]}),
            "legacy-recommend": self.client.post("/api/assessment/recommend", json={}, headers=headers),
        }

    def test_13_disable_and_enable_apply_to_every_new_student_endpoint(self):
        self.admin_write("post", f"/api/admin/users/{self.alice.uid}/disable", None)
        for name, response in self.student_routes(self.alice.token).items():
            self.assertIn(response.status_code, (401, 403), f"{name}: {response.status_code}")
        # Browser reads under firestore.rules: M5-2 (F-1) adopted the account-access guard, so a disabled student's
        # still-unexpired ID token can no longer read their own documents directly (M5-1 documented gap closed).
        for collection in ("users", "results", "ai_assessments"):
            self.assertEqual(browser(self.alice.token, "GET", f"{collection}/{self.alice.uid}"), 403, collection)
        self.assertEqual(browser(self.ben.token, "GET", f"users/{self.ben.uid}"), 200, "another student unaffected")
        self.assertEqual(self.recs(self.ben)["evidence"]["interests"], [ENGINEERING], "another student unaffected")
        old_token = self.alice.token
        self.admin_write("post", f"/api/admin/users/{self.alice.uid}/enable", None)
        for name, response in self.student_routes(old_token).items():
            self.assertEqual(response.status_code, 401, f"{name}: an earlier session stays refused")
        time.sleep(2.2)                     # the guard refuses sign-ins less than two seconds after the threshold
        self.alice.sign_in()
        self.assertEqual(self.recs(self.alice)["assessment"]["status"], "server_validated")
        self.assertEqual(self.plan(self.alice, ALPHA)["standing"]["status"], "recommended")
        self.assertEqual(self.client.post("/api/assessment/recommend", json={}, headers=bearer(self.alice.token))
                         .status_code, 410, "the legacy endpoint stays retired")

    def test_14_deletion_removes_every_student_record_including_the_assessment_session(self):
        db = STATE["db"]
        self.assertTrue(db.collection("assessment_sessions").document(self.alice.uid).get().exists)
        self.assertTrue(db.collection("ai_assessments").document(self.alice.uid).get().exists)
        self.admin_write("post", f"/api/admin/users/{self.alice.uid}/delete", {"confirm_uid": self.alice.uid})
        for collection in STUDENT_DATA:
            self.assertFalse(db.collection(collection).document(self.alice.uid).get().exists, collection)
        self.assertEqual(db.collection("account_access").document(self.alice.uid).get().to_dict()["state"], "deleted")
        for name, response in self.student_routes(self.alice.token).items():
            self.assertIn(response.status_code, (401, 403), f"{name}: {response.status_code}")
        self.assertTrue(db.collection("results").document(self.ben.uid).get().exists, "other students untouched")
        self.assertEqual(self.recs(self.ben)["evidence"]["interests"], [ENGINEERING])
        self.assertEqual(len(list(db.collection("programs").stream())), 4, "the catalogue is unaffected (3 + 1 published)")
        self.assertEqual(sorted({h for h in HTTP_HOSTS if not core_firebase.is_loopback_host_port(h)}), [])
        self.assertEqual(PROJECT_ID, DISPOSABLE_PROJECT)


class SimpleAccount:
    def __init__(self, account, token):
        self.account, self.token = account, token
        self.uid, self.email, self.password = account.uid, account.email, account.password

    def sign_in(self):
        response = sign_in(self.account)
        assert response.status_code == 200, response.text
        self.token = response.json()["idToken"]


if __name__ == "__main__":
    unittest.main()
