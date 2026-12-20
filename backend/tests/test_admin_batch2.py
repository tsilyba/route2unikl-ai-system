# backend/tests/test_admin_batch2.py
"""
Admin Batch 2: programme drafts, the read-only overviews (dashboard, M5 criteria, M6 resources, combined audit) and
M7 system information / announcements.

Run from the backend directory:
    python -m unittest tests.test_admin_batch2 -v

Safety: the strict in-memory Firestore fake of tests/test_admin_programs.py (no set or delete method), extended with
the Batch 2 collections and field masks; synthetic data only; token verification patched with the shared fake tokens.
No Firebase app, emulator, network or credential is used.
"""
import copy
import datetime
import json
import logging
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from google.api_core import exceptions as google_exceptions  # noqa: E402

from routes import admin_overview, admin_programme_drafts, admin_programs, admin_system  # noqa: E402
from routes import programs as public_routes  # noqa: E402
from services import program_admin_service as admin  # noqa: E402
from services import program_draft_service as drafts  # noqa: E402
from tests.test_admin_programs import (ADMIN, ALPHA, BRAVO, CHARLIE, REASON, SECRET, FakeCollection,  # noqa: E402
                                       FakeFirestore, FakeSnapshot, reviewed_eligibility, seed)
from tests.test_auth import ADMIN_UID, bearer  # noqa: E402
from tests.test_auth import fake_verify_id_token  # noqa: E402

EXTRA = ("programme_drafts", "programme_code_claims", "announcements", "announcement_audit", "users", "results", "ai_assessments",
         "assessment_sessions", "legacy_archive")
SESSION_ID = "session-id-0123456789ab"
NEW_ID = "unikl_test_diploma_new"


class SelectableCollection(FakeCollection):
    def select(self, fields):
        self.db.selects.append((self.name, tuple(fields)))
        outer = self

        class Query:
            def stream(self_inner):
                for doc_id, data in list(outer.docs.items()):
                    yield FakeSnapshot(doc_id, {k: v for k, v in data.items() if k in fields}, outer.times[doc_id])
        return Query()


class Batch2Firestore(FakeFirestore):
    def __init__(self):
        super().__init__()
        self.selects = []
        self.failing = set()
        self.commit_lock = threading.Lock()

    def batch(self):
        batch = super().batch()
        commit = batch.commit

        def locked_commit(retry=None, timeout=None):        # commits are atomic, as in Firestore
            with self.commit_lock:
                return commit(retry=retry, timeout=timeout)
        batch.commit = locked_commit
        return batch

    def collection(self, name):
        if name in self.failing:
            raise google_exceptions.ServiceUnavailable(f"down {SECRET}")
        if name not in EXTRA and name not in ("programs", "programme_audit"):
            raise AssertionError(f"unexpected collection {name}")
        return self.collections.setdefault(name, SelectableCollection(self, name))

    def add(self, collection, doc_id, data):
        self.clock += 1
        col = self.collection(collection)
        col.docs[doc_id] = data
        col.times[doc_id] = admin_programs_timestamp(self.clock)


def admin_programs_timestamp(seconds):
    from tests.test_admin_programs import timestamp
    return timestamp(seconds)


def new_record(**overrides):
    record = {
        "title": "Diploma in New Testing", "level": "Diploma", "campuses": "UniKL TEST", "major_category": "Engineering",
        "pathway_category": "Engineering", "specialisation": "Testing", "min_spm_credits": 3, "min_math_grade": "C",
        "min_bm_grade": "E", "min_bi_grade": "E", "requires_science": True,
        "min_requirements_text": "Three credits including Mathematics.", "short_description": "A new programme.",
        "knowledge_context": "Synthetic knowledge.", "link": "https://example.test/new",
        "alternative_pathway_ids": [ALPHA], "preparatory_guideline": [],
        "programme_code": "Z99", "institute": "MIIT", "application_intakes": ["2027-JUL"],
        "source_document": "Synthetic source", "source_as_at": "2026-11-26",
    }
    record.update(overrides)
    return record


class Batch2TestCase(unittest.TestCase):
    writes = True

    def setUp(self):
        self.db = Batch2Firestore()
        seed(self.db)
        for patch in (mock.patch("services.program_repository._get_db", return_value=self.db),
                      mock.patch("core.auth.firebase_auth.verify_id_token", side_effect=fake_verify_id_token),
                      mock.patch("core.auth._ensure_firebase_app"),
                      mock.patch("core.auth.verify_current_admin", return_value=None),   # M5-2
                      mock.patch("routes.admin_programs.programme_writes_enabled", return_value=self.writes),
                      mock.patch("routes.admin_programme_drafts.programme_writes_enabled", return_value=self.writes),
                      mock.patch("routes.admin_system.programme_writes_enabled", return_value=self.writes),
                      mock.patch("routes.admin_programs._emulator_ready", return_value=True)):
            patch.start()
            self.addCleanup(patch.stop)
        app = FastAPI()
        app.include_router(admin_programs.router, prefix="/api/admin/programs")
        app.include_router(admin_programs.write_router, prefix="/api/admin/programs")
        app.include_router(admin_programme_drafts.router, prefix="/api/admin/programme-drafts")
        app.include_router(admin_programme_drafts.write_router, prefix="/api/admin/programme-drafts")
        app.include_router(admin_overview.router, prefix="/api/admin")
        app.include_router(admin_system.router, prefix="/api/admin/system")
        app.include_router(admin_system.write_router, prefix="/api/admin/system")
        app.include_router(admin_system.public_router, prefix="/api/announcements")
        app.include_router(public_routes.router, prefix="/api/programs")
        self.client = TestClient(app)
        for name in ("services", "auth", "services.admin_dashboard_service"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def create(self, draft_id=NEW_ID, record=None, eligibility=None, reason=REASON):
        body = {"program_id": draft_id, "record": record or new_record(), "reason": reason}
        if eligibility is not None:
            body["eligibility"] = eligibility
        return self.client.post("/api/admin/programme-drafts", json=body, headers=ADMIN)

    def draft(self, draft_id=NEW_ID):
        response = self.client.get(f"/api/admin/programme-drafts/{draft_id}", headers=ADMIN)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def code(self, response, status_code):
        self.assertEqual(response.status_code, status_code, response.text)
        return response.json().get("detail", {}).get("code") if status_code >= 400 else None


# --------------------------------------------------------------------------------------------- authorisation
class AuthorisationTests(Batch2TestCase):
    ROUTES = [("get", "/api/admin/programme-drafts"), ("get", "/api/admin/programme-drafts/template"),
              ("get", f"/api/admin/programme-drafts/{NEW_ID}"), ("post", "/api/admin/programme-drafts"),
              ("post", "/api/admin/programme-drafts/eligibility-check"),
              ("put", f"/api/admin/programme-drafts/{NEW_ID}"), ("post", f"/api/admin/programme-drafts/{NEW_ID}/withdraw"),
              ("post", f"/api/admin/programme-drafts/{NEW_ID}/publish"),
              ("get", "/api/admin/dashboard"), ("get", "/api/admin/criteria"), ("get", "/api/admin/resources"),
              ("get", "/api/admin/audit"), ("get", "/api/admin/system/info"), ("get", "/api/admin/system/announcements"),
              ("post", "/api/admin/system/announcements"),
              ("put", f"/api/admin/system/announcements/{'a' * 32}"),
              ("post", f"/api/admin/system/announcements/{'a' * 32}/publish")]

    def test_every_admin_route_requires_the_admin_claim_before_firestore(self):
        for method, path in self.ROUTES:
            for headers, expected in ((None, 401), (bearer("student-token"), 403), (bearer("string-admin-token"), 403)):
                with self.subTest(method=method, path=path, expected=expected):
                    self.db.calls.clear()
                    kwargs = {"headers": headers} if headers else {}
                    if method != "get":
                        kwargs["json"] = {}
                    self.assertEqual(getattr(self.client, method)(path, **kwargs).status_code, expected)
                    self.assertEqual(self.db.calls, [])
        self.assertEqual(self.db.commits, [])

    def test_public_announcements_need_no_token(self):
        self.assertEqual(self.client.get("/api/announcements").json(), {"items": [], "total": 0, "next_offset": None})


class WritesOutsideEmulatorTests(Batch2TestCase):
    writes = False

    def test_write_routes_are_404_and_reads_say_read_only(self):
        with mock.patch("routes.admin_programs.programme_writes_enabled", return_value=False):
            for method, path in [r for r in AuthorisationTests.ROUTES if r[0] != "get"]:
                with self.subTest(path=path):
                    self.assertEqual(getattr(self.client, method)(path, json={}).status_code, 404)
        self.assertFalse(self.client.get("/api/admin/programme-drafts", headers=ADMIN).json()["writes_enabled"])
        self.assertFalse(self.client.get("/api/admin/system/info", headers=ADMIN).json()["admin_writes_enabled"])


# --------------------------------------------------------------------------------------------- drafts
class DraftTests(Batch2TestCase):
    def test_create_stores_a_draft_outside_programs_and_audits_atomically(self):
        response = self.create(eligibility=reviewed_eligibility("A52"))
        self.assertEqual(response.status_code, 200, response.text)
        self.assertNotIn(NEW_ID, self.db.collection("programs").docs)
        stored = self.db.collection("programme_drafts").docs[NEW_ID]
        self.assertEqual((stored["draft_status"], stored["revision"], stored["record"]["program_id"]),
                         ("draft", 1, NEW_ID))
        self.assertNotIn("actorUid", json.dumps(stored, default=str))
        ops = self.db.commits[-1]["ops"]
        self.assertEqual(ops[:2], [("create", "programme_code_claims", "Z99"), ("create", "programme_drafts", NEW_ID)])
        self.assertEqual((ops[2][0], ops[2][1], len(ops)), ("create", "programme_audit", 3), "one atomic batch")
        audit = self.db.audit()[0]
        self.assertEqual((audit["operation"], audit["target"], audit["actorUid"]), ("create_draft", "draft", ADMIN_UID))
        body = response.json()["draft"]
        # M5-2: a complete draft with provisional rules is ready for controlled publication (tests/test_draft_publication.py)
        self.assertEqual(body["publish_readiness"], {"allowed": True, "blockers": []})
        self.assertEqual(body["validation_errors"], [])

    def test_drafts_never_reach_public_or_programme_listings(self):
        self.create()
        self.assertNotIn(NEW_ID, [p["program_id"] for p in self.client.get("/api/programs").json()["programs"]])
        self.assertEqual(self.client.get(f"/api/programs/{NEW_ID}").status_code, 404)
        listing = self.client.get("/api/admin/programs", headers=ADMIN).json()
        self.assertNotIn(NEW_ID, [i["program_id"] for i in listing["items"]] + listing["invalid_ids"])
        with mock.patch("services.program_repository._get_db", return_value=self.db):
            from services import recommendation_service
            self.assertNotIn(NEW_ID, [p["program_id"] for p in recommendation_service.load_active_programs()])

    def test_invalid_drafts_are_refused(self):
        cases = {
            "existing programme ID": (ALPHA, new_record()),
            "duplicate programme code": (NEW_ID, new_record(programme_code="A52")),
            "protected T101 ID": ("unikl_mestech_diploma_nursing", new_record(programme_code="Z98")),
            "protected T101 code": (NEW_ID, new_record(programme_code="T101")),
            "unknown field": (NEW_ID, {**new_record(), "status": "active"}),
            "missing field": (NEW_ID, {k: v for k, v in new_record().items() if k != "link"}),
            "http link": (NEW_ID, new_record(link="http://example.test")),
            "archived alternative": (NEW_ID, new_record(alternative_pathway_ids=[CHARLIE])),
            "unknown intake": (NEW_ID, new_record(application_intakes=["2027-MAR"])),
            "no intakes": (NEW_ID, new_record(application_intakes=[])),
            "future source date": (NEW_ID, new_record(source_as_at="2999-01-01")),
            "bad level": (NEW_ID, new_record(level="Degree")),
            "bad id": ("Bad-Id", new_record()),
        }
        for label, (draft_id, record) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.create(draft_id, record).status_code, 422)
        self.assertEqual(self.db.commits, [])
        self.assertEqual(self.code(self.create(reason="short"), 422), "VALIDATION_FAILED")

    def test_verified_rules_cannot_be_introduced_in_a_draft(self):
        verified = reviewed_eligibility("A52")
        verified["verification"]["status"] = "verified"
        self.assertEqual(self.code(self.create(eligibility=verified), 409), "OPERATION_BLOCKED")
        self.assertEqual(self.db.commits, [])

    def test_duplicate_draft_and_code_between_drafts(self):
        self.create()
        self.assertEqual(self.code(self.create(), 409), "DRAFT_EXISTS")
        other = self.create("unikl_test_diploma_other", new_record())
        self.assertEqual(self.code(other, 422), "VALIDATION_FAILED")
        self.assertIn("Z99", json.dumps(other.json()))

    def test_update_with_version_revision_and_concurrency(self):
        self.create(eligibility=reviewed_eligibility("A52"))
        version = self.draft()["version"]
        record = new_record(title="Diploma in Renamed Testing")
        eligibility = self.draft()["eligibility"]
        eligibility["notes"] = "Draft note."
        response = self.client.put(f"/api/admin/programme-drafts/{NEW_ID}", headers=ADMIN, json={
            "expected_version": version, "reason": REASON, "record": record, "eligibility": eligibility})
        self.assertEqual(response.status_code, 200, response.text)
        stored = self.db.collection("programme_drafts").docs[NEW_ID]
        self.assertEqual((stored["revision"], stored["record"]["title"], stored["eligibility"]["revision"]),
                         (2, "Diploma in Renamed Testing", 2))
        stale = self.client.put(f"/api/admin/programme-drafts/{NEW_ID}", headers=ADMIN, json={
            "expected_version": version, "reason": REASON, "record": record})
        self.assertEqual(self.code(stale, 409), "PROGRAM_CHANGED")
        same = self.client.put(f"/api/admin/programme-drafts/{NEW_ID}", headers=ADMIN, json={
            "expected_version": self.draft()["version"], "reason": REASON, "record": record})
        self.assertEqual(self.code(same, 409), "NO_CHANGES")

    def test_withdraw_instead_of_delete(self):
        self.create()
        response = self.client.post(f"/api/admin/programme-drafts/{NEW_ID}/withdraw", headers=ADMIN,
                                    json={"expected_version": self.draft()["version"], "reason": REASON})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.db.collection("programme_drafts").docs[NEW_ID]["draft_status"], "withdrawn")
        self.assertEqual(self.client.get("/api/admin/programme-drafts", headers=ADMIN).json()["items"], [])
        self.assertEqual(len(self.client.get("/api/admin/programme-drafts?include_withdrawn=true",
                                             headers=ADMIN).json()["items"]), 1)
        again = self.client.put(f"/api/admin/programme-drafts/{NEW_ID}", headers=ADMIN, json={
            "expected_version": self.draft()["version"], "reason": REASON, "record": new_record(title="X title")})
        self.assertEqual(self.code(again, 409), "OPERATION_BLOCKED")
        # the code of a withdrawn draft can be reused
        self.assertEqual(self.create("unikl_test_diploma_other", new_record()).status_code, 200)

    def test_there_is_no_delete_route_and_publication_needs_a_confirmed_body(self):
        self.create()
        self.assertIn(self.client.delete(f"/api/admin/programme-drafts/{NEW_ID}", headers=ADMIN).status_code, (404, 405))
        self.assertEqual(self.client.post(f"/api/admin/programme-drafts/{NEW_ID}/publish", headers=ADMIN).status_code, 422)
        self.assertNotIn(NEW_ID, self.db.collection("programs").docs)

    def test_draft_rules_dry_run_writes_nothing(self):
        verified = reviewed_eligibility("A52")
        verified["verification"]["status"] = "verified"
        body = self.client.post("/api/admin/programme-drafts/eligibility-check", headers=ADMIN,
                                json={"eligibility": verified}).json()
        self.assertEqual((body["valid"], body["code"]), (False, "OPERATION_BLOCKED"))
        good = self.client.post("/api/admin/programme-drafts/eligibility-check", headers=ADMIN,
                                json={"eligibility": reviewed_eligibility("A52")}).json()
        self.assertEqual((good["valid"], good["rule_state_after"], good["revision_after"]),
                         (True, "RULES_PROVISIONAL", 1))
        self.create(eligibility=reviewed_eligibility("A52"))
        same = self.client.post("/api/admin/programme-drafts/eligibility-check", headers=ADMIN,
                                json={"draft_id": NEW_ID, "eligibility": self.draft()["eligibility"]}).json()
        self.assertEqual(same["code"], "NO_CHANGES")
        commits = len(self.db.commits)
        self.client.post("/api/admin/programme-drafts/eligibility-check", headers=ADMIN,
                         json={"draft_id": NEW_ID, "eligibility": {"schema_version": 1}})
        self.assertEqual(len(self.db.commits), commits)

    def test_template_lists_every_record_field(self):
        body = self.client.get("/api/admin/programme-drafts/template", headers=ADMIN).json()
        self.assertEqual(set(body["record"]), set(drafts.RECORD_FIELDS))
        self.assertEqual(body["categories"]["pathway_category"], ["Test Pathway"])   # existing values only


# --------------------------------------------------------------------------------------------- overviews
class OverviewTests(Batch2TestCase):
    def test_criteria_overview(self):
        body = self.client.get("/api/admin/criteria", headers=ADMIN).json()
        alpha = next(i for i in body["items"] if i["program_id"] == ALPHA)
        self.assertEqual((alpha["rule_state"], alpha["legacy"]["min_spm_credits"]), ("RULES_PROVISIONAL", 5))
        self.assertEqual(body["rule_states"]["RULES_INCOMPLETE"], 1)
        bravo = next(i for i in body["items"] if i["program_id"] == BRAVO)
        self.assertGreater(bravo["unresolved_count"], 0)

    def test_resources_overview(self):
        body = self.client.get("/api/admin/resources", headers=ADMIN).json()
        self.assertEqual(body["count"], 4)                   # one synthetic resource per valid programme
        self.assertEqual(body["shared_links"], 1)            # all share https://example.test/r1
        self.assertEqual(set(body["items"][0]["shared_with"]) | {body["items"][0]["program_id"]},
                         {i["program_id"] for i in body["items"]})
        self.assertEqual(body["programmes_without_resources"], [])

    def test_combined_audit_filters_and_hides_uids(self):
        self.assertEqual(self.create().status_code, 200)
        version = self.client.get(f"/api/admin/programs/{ALPHA}", headers=ADMIN).json()["version"]
        self.client.post(f"/api/admin/programs/{ALPHA}/archive", headers=ADMIN,
                         json={"expected_version": version, "reason": "Archive synthetic programme"})
        everything = self.client.get("/api/admin/audit", headers=ADMIN).json()
        self.assertEqual([e["operation"] for e in everything["entries"]], ["archive", "create_draft"])
        self.assertNotIn(ADMIN_UID, json.dumps(everything))
        self.assertTrue(all(e["by_you"] for e in everything["entries"]))
        def ops(query):
            return [e["operation"] for e in self.client.get(f"/api/admin/audit{query}", headers=ADMIN).json()["entries"]]
        self.assertEqual(ops("?target=draft"), ["create_draft"])
        self.assertEqual(ops("?operation=archive"), ["archive"])
        self.assertEqual(ops("?search=synthetic programme"), ["archive"])
        self.assertEqual(ops("?search=foundation in alpha"), ["archive"])
        self.assertEqual(ops("?since=2026-12-03&until=2026-12-03"), ["archive", "create_draft"])
        self.assertEqual(ops("?until=2026-12-02"), [])
        self.db.collection("programme_audit").docs[next(iter(self.db.collection("programme_audit").docs))]["actorUid"] = "x"
        self.assertEqual(len(ops("?mine=true")), 1)
        for bad in ("?since=03-12-2026", "?since=2026-12-04&until=2026-12-03", "?operation=delete"):
            self.assertEqual(self.client.get(f"/api/admin/audit{bad}", headers=ADMIN).status_code, 422)

    def test_dashboard_counts_without_personal_data(self):
        for uid, role, step, uploaded in (("u1", "spm_leaver", 3, True), ("u2", "form_4_5", 5, False),
                                          ("u3", "spm_leaver", None, True)):
            self.db.add("users", uid, {"name": SECRET, "email": f"{SECRET}@x.test", "role": role, "currentStep": step,
                                       "hasUploadedResults": uploaded, "chosenInterests": [SECRET]})
        self.db.add("results", "u1", {"status": "manual_entry", "results": [{"subject": SECRET, "grade": "A"}]})
        self.db.add("ai_assessments", "u1", {"answers": [SECRET]})            # unmarked record of a submitted session
        self.db.add("ai_assessments", "u2", {"answers": [SECRET], "source": "assessment_session",   # M6-2 mirror
                                             "sessionId": SESSION_ID, "schemaVersion": 1, "userId": "u2"})
        self.db.add("ai_assessments", "u3", {"answers": [SECRET]})            # legacy record only: unverified
        current = {"schemaVersion": 1, "sessionId": SESSION_ID, "provider": "synthetic_demo", "questions": [SECRET]}
        self.db.add("assessment_sessions", "u1", {**current, "uid": "u1", "status": "submitted", "demonstration": True})
        self.db.add("assessment_sessions", "u2", {**current, "uid": "u2", "status": "in_progress", "demonstration": False})
        # M6-1 production shapes: a pre-Batch-2 session under an auto ID, and one at the uid without a schema version
        self.db.add("assessment_sessions", "AutoIdLegacy0001", {"uid": "u3", "status": "in_progress", "model": SECRET})
        self.db.add("assessment_sessions", "u3", {"uid": "u3", "status": "completed", "questions": [SECRET]})
        self.db.add("legacy_archive", "u2", {"schemaVersion": 1, "uid": "u2", "records": [
            {"kind": "assessment_session", "data": {"secret": SECRET}}, {"kind": "ai_assessment", "data": {}},
            {"kind": "results", "data": {}}]})
        body = self.client.get("/api/admin/dashboard", headers=ADMIN).json()
        text = json.dumps(body)
        self.assertNotIn(SECRET, text)
        for uid in ("u1", "u2", "u3"):
            self.assertNotIn(f'"{uid}"', text)
        students = body["students"]
        self.assertEqual((students["profiles"], students["by_student_type"]["spm_leaver"],
                          students["by_journey_step"]["3"], students["by_journey_step"]["not_recorded"],
                          students["progress"]["hasUploadedResults"], students["results_records"]["manual_entry"],
                          students["assessments"]["completed"]), (3, 2, 1, 1, 2, 1, 1))
        self.assertEqual(students["assessments"], {"completed": 1, "completed_genuine": 0, "completed_demonstration": 1,
                                                   "in_progress": 1, "legacy_unverified": 2, "legacy_sessions": 3})
        self.assertEqual(students["results_confirmation"], {"confirmed_profile": 0, "legacy_unconfirmed": 1})
        self.assertEqual(body["programmes"]["active"], 2)
        self.assertEqual((body["programmes"]["resources"], body["programmes"]["draft_count"]), (4, 0))
        self.assertEqual(body["announcements"], {"draft": 0, "published": 0, "archived": 0})
        self.assertIn(("users", tuple(sorted(("role", "currentStep", "hasCompletedProfile", "hasUploadedResults",
                                              "hasViewedRecommendations", "hasCompletedPreparationPlan")))),
                      [(n, tuple(sorted(f))) for n, f in self.db.selects])
        self.assertIn(("ai_assessments", ("schemaVersion", "sessionId", "source", "userId")),
                      [(n, tuple(sorted(f))) for n, f in self.db.selects])
        self.assertIn(("assessment_sessions", ("demonstration", "provider", "schemaVersion", "sessionId", "status", "uid")),
                      [(n, tuple(sorted(f))) for n, f in self.db.selects])

    def test_preparation_plan_opened_is_journey_step_5_never_the_legacy_flag(self):
        """M6-4 LOGIC-02: the dashboard's "Opened preparation plan" tile shows by_journey_step["5"] (step 5 is the
        highest step, so this is currentStep >= 5). The legacy hasCompletedPreparationPlan flag never counts as
        opened; missing or malformed steps count as not_recorded; the read writes nothing."""
        for uid, step, flag in (("p1", 5, False), ("p2", 5, None), ("p3", 4, True), ("p4", 3, True),
                                ("p5", None, True), ("p6", True, True), ("p7", "5", True), ("p8", 5.0, True),
                                ("p9", 6, True), ("p10", 0, False)):
            record = {"role": "spm_leaver", "hasViewedRecommendations": True}
            if step is not None:
                record["currentStep"] = step
            if flag is not None:
                record["hasCompletedPreparationPlan"] = flag
            self.db.add("users", uid, record)
        before = copy.deepcopy(self.db.collection("users").docs)
        students = self.client.get("/api/admin/dashboard", headers=ADMIN).json()["students"]
        self.assertEqual(students["by_journey_step"],
                         {"1": 0, "2": 0, "3": 1, "4": 1, "5": 2, "not_recorded": 6})
        self.assertEqual(students["by_journey_step"]["5"], 2, "p1 and p2 opened the plan; their flag is false or absent")
        self.assertEqual(students["progress"]["hasCompletedPreparationPlan"], 7, "the legacy flag count differs")
        self.assertEqual(self.db.commits, [], "the dashboard read writes nothing")
        self.assertEqual(self.db.collection("users").docs, before, "every progress field preserved")
        self.assertEqual(self.client.get("/api/admin/dashboard", headers=bearer("student-token")).status_code, 403)

    def test_an_unreadable_legacy_archive_makes_the_section_unavailable_never_zero(self):
        self.db.add("legacy_archive", "u9", {"schemaVersion": 2, "uid": "u9", "records": []})
        body = self.client.get("/api/admin/dashboard", headers=ADMIN).json()
        self.assertIsNone(body["students"])

    def test_an_unreadable_section_is_null_not_invented(self):
        self.db.failing.add("users")
        body = self.client.get("/api/admin/dashboard", headers=ADMIN).json()
        self.assertIsNone(body["students"])
        self.assertIsNotNone(body["programmes"])
        self.assertNotIn(SECRET, json.dumps(body))


# --------------------------------------------------------------------------------------------- M7
class SystemTests(Batch2TestCase):
    BASE = "/api/admin/system/announcements"

    def items(self):
        return self.client.get(self.BASE, headers=ADMIN).json()["items"]

    def test_system_info_has_versions_and_no_secrets(self):
        with mock.patch("core.firebase.firebase_mode", return_value="emulator"):
            body = self.client.get("/api/admin/system/info", headers=ADMIN).json()
        self.assertEqual(body["backend_firebase_mode"], "emulator")
        self.assertEqual(body["reference_data"]["subject_catalogue"]["subjects"], 95)
        self.assertEqual(body["reference_data"]["catalogue_manifest"]["intake_tokens"],
                         ["2027-JAN-FEB", "2027-JUL", "2027-OCT"])
        text = json.dumps(body)
        for forbidden in ("demo-route2unikl", "route2unikl\"", "serviceAccount", "127.0.0.1", "API_KEY"):
            self.assertNotIn(forbidden, text)

    def test_announcement_lifecycle_is_audited_and_never_deletes(self):
        created = self.client.post(self.BASE, headers=ADMIN, json={"title": "  Intake   open ", "body": "Apply now."})
        self.assertEqual(created.status_code, 200, created.text)
        announcement_id = created.json()["announcement_id"]
        self.assertEqual(self.items()[0]["title"], "Intake open")
        self.assertEqual(self.client.get("/api/announcements").json()["items"], [])

        def act(action, expect=200):
            response = self.client.post(f"{self.BASE}/{announcement_id}/{action}", headers=ADMIN,
                                        json={"expected_version": self.items()[0]["version"]})
            self.assertEqual(response.status_code, expect, response.text)
            return response
        act("publish")
        public = self.client.get("/api/announcements").json()["items"]
        self.assertEqual([(a["title"], a["body"]) for a in public], [("Intake open", "Apply now.")])
        self.assertEqual(set(public[0]), {"announcement_id", "title", "body", "published_at"})
        self.assertEqual(act("publish", 409).json()["detail"]["code"], "OPERATION_BLOCKED")
        act("unpublish")
        act("archive")
        self.assertEqual(act("unpublish", 409).json()["detail"]["reasons"][0],
                         "Only a published announcement can be unpublished.")
        edit = self.client.put(f"{self.BASE}/{announcement_id}", headers=ADMIN,
                               json={"expected_version": self.items()[0]["version"], "title": "New", "body": "x"})
        self.assertEqual(edit.json()["detail"]["code"], "OPERATION_BLOCKED")
        act("restore")
        edit = self.client.put(f"{self.BASE}/{announcement_id}", headers=ADMIN,
                               json={"expected_version": self.items()[0]["version"], "title": "New title", "body": "y"})
        self.assertEqual(edit.status_code, 200, edit.text)
        self.assertEqual(self.items()[0]["revision"], 6)   # create, publish, unpublish, archive, restore, edit
        audits = list(self.db.collection("announcement_audit").docs.values())
        self.assertEqual(sorted(a["operation"] for a in audits),
                         ["archive", "create", "publish", "restore", "unpublish", "update"])
        self.assertTrue(all(a["actorUid"] == ADMIN_UID for a in audits))
        self.assertNotIn(ADMIN_UID, json.dumps(self.client.get(self.BASE, headers=ADMIN).json()))
        self.assertIn(announcement_id, self.db.collection("announcements").docs)

    def publish_new(self, title, body="Body text."):
        created = self.client.post(self.BASE, headers=ADMIN, json={"title": title, "body": body}).json()
        announcement_id = created["announcement_id"]
        version = next(i for i in self.items() if i["announcement_id"] == announcement_id)["version"]
        response = self.client.post(f"{self.BASE}/{announcement_id}/publish", headers=ADMIN,
                                    json={"expected_version": version})
        self.assertEqual(response.status_code, 200, response.text)
        return announcement_id

    def test_public_announcements_are_paginated_newest_first_and_published_only(self):
        """M5-2: offset / limit pages, total and next_offset; deterministic order; drafts and archived never shown."""
        published = [self.publish_new(f"Notice {n}") for n in range(5)]
        draft = self.client.post(self.BASE, headers=ADMIN, json={"title": "Draft only", "body": "Hidden."}).json()
        archived = self.publish_new("Archived notice")
        version = next(i for i in self.items() if i["announcement_id"] == archived)["version"]
        self.client.post(f"{self.BASE}/{archived}/archive", headers=ADMIN, json={"expected_version": version})
        first = self.client.get("/api/announcements?limit=2").json()
        self.assertEqual((len(first["items"]), first["total"], first["next_offset"]), (2, 5, 2))
        second = self.client.get("/api/announcements?offset=2&limit=2").json()
        last = self.client.get("/api/announcements?offset=4&limit=2").json()
        self.assertEqual((len(last["items"]), last["next_offset"]), (1, None))
        ids = [a["announcement_id"] for page in (first, second, last) for a in page["items"]]
        self.assertEqual(sorted(ids), sorted(published), "every published announcement exactly once")
        self.assertNotIn(draft["announcement_id"], ids)
        self.assertNotIn(archived, ids)
        everything = self.client.get("/api/announcements").json()
        self.assertEqual([a["announcement_id"] for a in everything["items"]], ids, "pages follow the full order")
        times = [a["published_at"] for a in everything["items"]]
        self.assertEqual(times, sorted(times, reverse=True), "newest first")
        self.assertEqual(everything["items"], self.client.get("/api/announcements").json()["items"], "deterministic")
        for bad in ("?limit=0", "?limit=21", "?offset=-1", "?limit=x"):
            self.assertEqual(self.client.get(f"/api/announcements{bad}").status_code, 422, bad)
        self.assertEqual(set(everything["items"][0]), {"announcement_id", "title", "body", "published_at"})

    def test_ties_in_publication_time_are_ordered_by_id(self):
        same = {"announcement_id": None, "title": "t", "body": "b", "status": "published",
                "published_at": "2026-12-01T00:00:00Z"}
        rows = [dict(same, announcement_id=x) for x in ("c" * 32, "a" * 32, "b" * 32)]
        with mock.patch("services.system_service.list_announcements", return_value=rows):
            from services import system_service
            page = system_service.published_announcements_page(0, 20)
        self.assertEqual([i["announcement_id"][0] for i in page["items"]], ["a", "b", "c"])

    def test_announcement_validation_and_concurrency(self):
        for body in ({"title": "ab", "body": "x"}, {"title": "Fine title", "body": "   "},
                     {"title": "x" * 121, "body": "x"}, {"title": "Fine title", "body": "x", "status": "published"}):
            with self.subTest(body=str(body)[:40]):
                self.assertEqual(self.client.post(self.BASE, headers=ADMIN, json=body).status_code, 422)
        announcement_id = self.client.post(self.BASE, headers=ADMIN, json={"title": "Title", "body": "Body"}).json()[
            "announcement_id"]
        stale = self.items()[0]["version"]
        self.client.put(f"{self.BASE}/{announcement_id}", headers=ADMIN,
                        json={"expected_version": stale, "title": "Title 2", "body": "Body"})
        response = self.client.put(f"{self.BASE}/{announcement_id}", headers=ADMIN,
                                   json={"expected_version": stale, "title": "Title 3", "body": "Body"})
        self.assertEqual(response.json()["detail"]["code"], "PROGRAM_CHANGED")
        self.assertEqual(self.client.post(f"{self.BASE}/{'b' * 32}/publish", headers=ADMIN,
                                          json={"expected_version": "x"}).status_code, 404)


class CodeClaimTests(Batch2TestCase):
    """Admin Batch 3: atomic programme-code uniqueness and behavioural T101 protection."""

    def claims(self):
        return self.db.collection("programme_code_claims").docs

    def race(self, first, second):
        """Runs two creates whose reads both finish before either commits (a barrier after the claim is queued)."""
        barrier = threading.Barrier(2, timeout=10)
        real_claim = drafts._claim

        def claim_then_wait(db, batch, code, draft_id):
            real_claim(db, batch, code, draft_id)
            barrier.wait()
        outcomes = {}

        def run(name, draft_id, record):
            try:
                outcomes[name] = drafts.create_draft(ADMIN_UID, draft_id, record, None, REASON)
            except admin.ProgramAdminError as exc:
                outcomes[name] = exc.code
        with mock.patch.object(drafts, "_claim", side_effect=claim_then_wait):
            threads = [threading.Thread(target=run, args=("a", *first)), threading.Thread(target=run, args=("b", *second))]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(15)
        return outcomes

    def test_two_simultaneous_creates_with_one_code_exactly_one_succeeds(self):
        outcomes = self.race(("unikl_test_diploma_one", new_record()), ("unikl_test_diploma_two", new_record()))
        codes = sorted(v if v in (drafts.CODE_IN_USE,) else "ok" for v in outcomes.values())
        self.assertEqual(codes, ["PROGRAMME_CODE_IN_USE", "ok"], outcomes)
        stored = self.db.collection("programme_drafts").docs
        self.assertEqual(len(stored), 1, "no orphaned draft")
        winner = next(iter(stored))
        self.assertEqual(self.claims(), {"Z99": {**self.claims()["Z99"], "code": "Z99", "draft_id": winner, "active": True}})
        audits = self.db.audit()
        self.assertEqual([(a["operation"], a["programId"]) for a in audits], [("create_draft", winner)],
                         "no orphaned audit record")

    def test_two_simultaneous_creates_with_one_id_exactly_one_succeeds(self):
        outcomes = self.race((NEW_ID, new_record()), (NEW_ID, new_record(programme_code="Z98")))
        self.assertEqual(sorted(v if v == drafts.DRAFT_EXISTS else "ok" for v in outcomes.values()),
                         ["DRAFT_EXISTS", "ok"], outcomes)
        self.assertEqual(len(self.db.collection("programme_drafts").docs), 1)
        self.assertEqual(len(self.db.audit()), 1)
        self.assertEqual([c["active"] for c in self.claims().values()], [True], "the losing claim was not stored")

    def test_a_route_request_for_a_live_claim_is_refused_with_409(self):
        self.create()
        with mock.patch.object(drafts, "_validate", return_value=[]):      # skip the read-based check
            response = self.create("unikl_test_diploma_other", new_record())
        self.assertEqual(self.code(response, 409), "PROGRAMME_CODE_IN_USE")
        self.assertNotIn("unikl_test_diploma_other", self.db.collection("programme_drafts").docs)
        self.assertEqual(len(self.db.audit()), 1)

    def test_claims_follow_code_changes_and_withdrawal(self):
        self.create()
        version = self.draft()["version"]
        self.client.put(f"/api/admin/programme-drafts/{NEW_ID}", headers=ADMIN, json={
            "expected_version": version, "reason": REASON, "record": new_record(programme_code="Z98")})
        self.assertEqual({c: (d["draft_id"], d["active"]) for c, d in self.claims().items()},
                         {"Z99": (NEW_ID, False), "Z98": (NEW_ID, True)})
        self.client.post(f"/api/admin/programme-drafts/{NEW_ID}/withdraw", headers=ADMIN,
                         json={"expected_version": self.draft()["version"], "reason": REASON})
        self.assertFalse(self.claims()["Z98"]["active"])
        self.assertEqual(self.create("unikl_test_diploma_other", new_record(programme_code="Z98")).status_code, 200)
        self.assertEqual(self.claims()["Z98"]["draft_id"], "unikl_test_diploma_other")

    def test_a_rejected_batch_leaves_no_record(self):
        self.db.commit_error = google_exceptions.FailedPrecondition("rejected")
        self.assertEqual(self.code(self.create(), 409), "PROGRAMME_CODE_IN_USE")
        for name in ("programme_drafts", "programme_code_claims", "programme_audit"):
            self.assertEqual(self.db.collection(name).docs, {}, name)

    def test_t101_stays_protected_behaviourally(self):
        t101 = "unikl_mestech_diploma_nursing"
        attempts = [self.create(t101, new_record(programme_code="Z97")), self.create(NEW_ID, new_record(programme_code="T101"))]
        for response in attempts:
            self.assertEqual(response.status_code, 422)
            self.assertIn("T101", json.dumps(response.json()))
        self.assertEqual(self.client.post("/api/admin/programme-drafts/eligibility-check", headers=ADMIN,
                                          json={"draft_id": t101, "eligibility": {}}).status_code, 404)
        for name in ("programs", "programme_drafts", "programme_code_claims", "programme_audit"):
            self.assertNotIn(t101, self.db.collection(name).docs, name)
            self.assertNotIn("T101", self.db.collection(name).docs, name)
        self.assertNotIn(t101, [p["program_id"] for p in self.client.get("/api/programs").json()["programs"]])

    def test_draft_and_dashboard_services_never_open_files(self):
        """The two Batch 2 source-guard failures were text matches only: neither module reads any file."""
        for name in ("program_draft_service.py", "admin_dashboard_service.py"):
            source = (BACKEND_DIR / "services" / name).read_text(encoding="utf-8")
            for forbidden in ("open(", "read_text", "read_bytes", "Path(", "json.load"):
                self.assertNotIn(forbidden, source, f"{name}: {forbidden}")


class UiRefinementTests(Batch2TestCase):
    """Admin UI refinement: readable change history, conflict messages and feature states (no new behaviour)."""

    def test_draft_changes_show_the_draft_title_in_the_combined_history(self):
        self.create()
        self.client.post(f"/api/admin/programme-drafts/{NEW_ID}/withdraw", headers=ADMIN,
                         json={"expected_version": self.draft()["version"], "reason": REASON})
        entries = self.client.get("/api/admin/audit?target=draft", headers=ADMIN).json()["entries"]
        self.assertEqual([(e["operation"], e["program_title"]) for e in entries],
                         [("withdraw_draft", "Diploma in New Testing"), ("create_draft", "Diploma in New Testing")])
        searched = self.client.get("/api/admin/audit?search=new testing", headers=ADMIN).json()["entries"]
        self.assertEqual(len(searched), 2)
        recent = self.client.get("/api/admin/dashboard", headers=ADMIN).json()["recent_changes"]["entries"]
        self.assertEqual(recent[0]["program_title"], "Diploma in New Testing")
        self.assertNotIn(ADMIN_UID, json.dumps(entries))

    def test_duplicate_code_messages_name_the_conflicting_programme(self):
        response = self.create(record=new_record(programme_code="A52"))
        self.assertIn("Foundation in Alpha", json.dumps(response.json()))
        self.create()
        other = self.create("unikl_test_diploma_other", new_record())
        self.assertIn("Diploma in New Testing", json.dumps(other.json(), ensure_ascii=False))

    def test_listings_distinguish_missing_rules_from_unverified_rules(self):
        self.create()                                                  # no eligibility object
        item = self.client.get("/api/admin/programme-drafts", headers=ADMIN).json()["items"][0]
        self.assertEqual((item["rule_state"], item["rules_present"]), ("RULES_UNVERIFIED", False))
        unverified = reviewed_eligibility("A52")
        unverified["verification"]["status"] = "unverified"
        self.create("unikl_test_diploma_other", new_record(programme_code="Z98"), eligibility=unverified)
        other = next(i for i in self.client.get("/api/admin/programme-drafts", headers=ADMIN).json()["items"]
                     if i["draft_id"] == "unikl_test_diploma_other")
        self.assertEqual((other["rule_state"], other["rules_present"]), ("RULES_UNVERIFIED", True))
        programmes = {i["program_id"]: i for i in self.client.get("/api/admin/programs", headers=ADMIN).json()["items"]}
        self.assertEqual((programmes[CHARLIE]["rules_present"], programmes[ALPHA]["rules_present"]), (False, True))

    def test_feature_states_use_plain_labels_without_milestone_codes(self):
        body = self.client.get("/api/admin/system/info", headers=ADMIN).json()
        states = {f["state"] for f in body["features"]}
        self.assertTrue(states <= {"available", "not_active", "restricted", "unavailable", "read_only"}, states)
        text = json.dumps(body["features"]) + json.dumps(self.draft_gate())
        for jargon in ("M4-4", "M1.5C", "cut-over", "gated"):
            self.assertNotIn(jargon, text)

    def draft_gate(self):
        return drafts.PUBLICATION_NOTICE


class MainMountTests(unittest.TestCase):
    def test_batch2_write_routes_are_mounted_only_in_emulator_mode(self):
        import contextlib
        import importlib
        import io
        from tests.test_firebase_config import VALID_EMULATOR_ENV, firebase_env

        def paths(env):
            sys.modules.pop("main", None)
            try:
                with firebase_env(env), mock.patch("core.firebase.initialize_firebase", return_value=None),                         contextlib.redirect_stdout(io.StringIO()):
                    main = importlib.import_module("main")
                return {path: set(ops) for path, ops in main.app.openapi()["paths"].items()}
            finally:
                sys.modules.pop("main", None)

        writes = {("/api/admin/programme-drafts", "post"), ("/api/admin/programme-drafts/{draft_id}", "put"),
                  ("/api/admin/programme-drafts/{draft_id}/withdraw", "post"),
                  ("/api/admin/programme-drafts/eligibility-check", "post"),
                  ("/api/admin/system/announcements", "post"),
                  ("/api/admin/system/announcements/{announcement_id}", "put"),
                  ("/api/admin/system/announcements/{announcement_id}/{action}", "post")}
        reads = {("/api/admin/programme-drafts", "get"), ("/api/admin/dashboard", "get"), ("/api/admin/criteria", "get"),
                 ("/api/admin/resources", "get"), ("/api/admin/audit", "get"), ("/api/admin/system/info", "get"),
                 ("/api/admin/system/announcements", "get"), ("/api/announcements", "get")}
        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"}):
            with self.subTest(env=env):
                mounted = {(path, op) for path, ops in paths(env).items() for op in ops}
                self.assertTrue(reads <= mounted)
                self.assertFalse(writes & mounted)
        mounted = {(path, op) for path, ops in paths(VALID_EMULATOR_ENV).items() for op in ops}
        self.assertTrue(writes <= mounted)
        self.assertFalse(any(op == "delete" for _, op in mounted if "programme-drafts" in _ or "announcements" in _))


class SourceTests(unittest.TestCase):
    def test_batch2_services_have_no_set_or_delete_call(self):
        for name in ("program_draft_service.py", "system_service.py", "admin_dashboard_service.py"):
            source = (BACKEND_DIR / "services" / name).read_text(encoding="utf-8")
            for forbidden in (".set(", ".delete(", ".add(", "recursive_delete"):
                with self.subTest(module=name, call=forbidden):
                    self.assertNotIn(forbidden, source)

    def test_no_public_or_recommendation_code_reads_drafts_or_announcement_internals(self):
        for path in [*(BACKEND_DIR / "services").glob("*.py"), *(BACKEND_DIR / "routes").glob("*.py"),
                     BACKEND_DIR / "seed_chroma.py"]:
            if path.name in ("program_draft_service.py", "admin_programme_drafts.py"):
                continue
            with self.subTest(module=path.name):
                self.assertNotIn("programme_drafts", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
