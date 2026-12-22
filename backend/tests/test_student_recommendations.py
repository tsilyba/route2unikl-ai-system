# backend/tests/test_student_recommendations.py
"""
Student Batch 2 (M4-4C): GET /api/me/recommendations (routes/student_recommendations.py), disabled by default.

Run from the backend directory:
    python -m unittest tests.test_student_recommendations -v

Safety: the in-memory Firestore fake from tests/test_academic_profile.py; programmes are injected through a patched
repository listing (repository-format records with test eligibility fixtures, never approved runtime rules); token
verification patched. No Firebase app, emulator, network or AI provider.
"""
import copy
import json
import logging
import sys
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

from routes import student_recommendations as routes  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import structured_recommendation as sr  # noqa: E402
from tests.test_academic_profile import FakeFirestore  # noqa: E402
from tests.test_auth import ACTIVE_ACCESS_LOOKUP, OTHER_STUDENT_UID, STUDENT_UID, bearer, fake_verify_id_token  # noqa: E402
from tests.test_structured_recommendation import (ANIMATION, ARTS, COMPUTING, CREATIVE, IT, JUL, MULTIMEDIA,  # noqa: E402
                                                  a01_like,
                                                  programme, subject_rules)

URL = "/api/me/recommendations"
STUDENT = bearer("student-token")


def profile(results, evidence="actual_spm", year=2025, intake=JUL, complete=True):
    return {"schemaVersion": 1, "evidenceType": evidence, "qualification": "SPM", "examYear": year,
            "intendedIntake": intake, "results": [{"subjectId": s, "grade": g} for s, g in results],
            "declarationComplete": complete, "source": "manual_entry", "revision": 3}


STRONG = [("BAHASA_MELAYU", "A"), ("SEJARAH", "B"), ("BAHASA_INGGERIS", "A"), ("MATEMATIK", "A"), ("BIOLOGI", "C"),
          ("EKONOMI", "B")]


def verify(token, **kwargs):
    if token == "other-student-token":
        return {"uid": OTHER_STUDENT_UID, "email": "other@example.test"}
    return fake_verify_id_token(token, **kwargs)


class RecommendationRouteTestCase(unittest.TestCase):
    enabled, mode = "enabled", "emulator"

    def setUp(self):
        self.db = FakeFirestore()
        self.db.seed_user(STUDENT_UID, "spm_leaver")
        self.db.docs[("users", STUDENT_UID)]["chosenInterests"] = [COMPUTING, CREATIVE]
        self.db.seed(STUDENT_UID, {"academicProfile": profile(STRONG)})
        self.programs = [subject_rules(IT, "MATEMATIK"), subject_rules(ANIMATION, "BIOLOGI"), a01_like(MULTIMEDIA)]
        self.listing_error = None
        env = {routes.FLAG_ENV: self.enabled} if self.enabled is not None else {}
        for target, kwargs in (("services.academic_profile_service._get_db", {"return_value": self.db}),
                               ("services.assessment_service._get_db", {"return_value": self.db}),
                               ("services.structured_recommendation.repo.list_programs", {"side_effect": self.listing}),
                               ("routes.student_recommendations.core_firebase.firebase_mode",
                                {"return_value": self.mode}),
                               ("core.auth.firebase_auth.verify_id_token", {"side_effect": verify}),
                               ("core.auth._ensure_firebase_app", {}),
                               ("core.student_access.read_record_or_refuse", {"return_value": ACTIVE_ACCESS_LOOKUP})):
            patcher = mock.patch(target, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch.dict("os.environ", env, clear=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        if self.enabled is None:
            patcher = mock.patch.dict("os.environ", {routes.FLAG_ENV: ""})
            patcher.start()
            self.addCleanup(patcher.stop)
        app = FastAPI()
        app.include_router(routes.router, prefix="/api/me")
        self.client = TestClient(app)
        for name in ("routes.student_recommendations", "services.academic_profile_service"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def listing(self, include_archived=False, include_eligibility=False):
        if self.listing_error:
            raise self.listing_error
        self.assertEqual((include_archived, include_eligibility), (False, True))
        return repo.ProgramListing(programs=copy.deepcopy(self.programs), invalid_ids=())

    def get(self, token="student-token", **params):
        return self.client.get(URL, headers=bearer(token), params=params)

    def body(self, **params):
        response = self.get(**params)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()


class ActivationTests(RecommendationRouteTestCase):
    enabled = None

    def test_disabled_by_default(self):
        response = self.get()
        self.assertEqual((response.status_code, response.json()["detail"]["code"]),
                         (404, "STRUCTURED_RECOMMENDATIONS_DISABLED"))
        self.assertEqual(self.db.calls, [], "nothing is read while disabled")

    def test_authentication_comes_first(self):
        self.assertEqual(self.client.get(URL).status_code, 401)


class ProductionModeTests(RecommendationRouteTestCase):
    mode = "production"

    def test_the_flag_cannot_enable_it_outside_emulator_mode(self):
        self.assertEqual(self.get().status_code, 404)
        for value in ("Enabled", "true", "1", " enabled"):
            with mock.patch.dict("os.environ", {routes.FLAG_ENV: value}):
                self.assertFalse(routes.structured_recommendations_enabled())


class ProductionDemonstrationTests(RecommendationRouteTestCase):
    """M6-4 P0A: in production the endpoint exists only with the explicit allowlist AND the flag; the account-access
    guard still applies; programmes without eligibility objects (the legacy production catalogue) never recommend."""
    mode = "production"

    def allow(self):
        patcher = mock.patch.dict("os.environ", {"ROUTE2UNIKL_PRODUCTION_CAPABILITIES": "structured_recommendations"})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_flag_alone_is_not_enough_and_the_allowlist_enables_it(self):
        self.assertEqual(self.get().status_code, 404)
        self.allow()
        self.assertTrue(routes.structured_recommendations_enabled())
        self.assertEqual(self.get().status_code, 200)

    def test_authentication_and_account_access_still_apply(self):
        self.allow()
        self.assertEqual(self.client.get(URL).status_code, 401)
        from services import account_access_service as access
        with mock.patch("core.student_access.read_record_or_refuse", return_value=access.RecordLookup("missing")):
            response = self.get()
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(("results", STUDENT_UID), {c[1:] for c in self.db.calls}, "nothing read when refused")

    def test_programmes_without_eligibility_never_recommend(self):
        self.allow()
        from tests.test_structured_recommendation import programme
        self.programs = [programme(IT), programme(MULTIMEDIA), programme(ANIMATION)]      # legacy shape: no eligibility
        body = self.body()
        self.assertEqual(body["recommendations"], [])
        self.assertEqual({e["program_id"] for e in body["requirements_not_established"]}, {IT, MULTIMEDIA, ANIMATION})


class EndpointTests(RecommendationRouteTestCase):
    def test_reads_the_confirmed_profile_interests_and_programmes_of_the_caller(self):
        body = self.body(uid=OTHER_STUDENT_UID)                  # a client-supplied uid is ignored
        self.assertEqual(body["contract_version"], sr.CONTRACT_VERSION)
        self.assertEqual((body["recommendation_status"], body["evidence_type"]), (sr.FINAL, "actual_spm"))
        self.assertEqual(body["profile"]["revision"], 3)
        self.assertEqual([(i["program_id"], i["rank"]) for i in body["recommendations"]],
                         [(IT, 1), (MULTIMEDIA, 1), (ANIMATION, 3)], "equal scores share a rank")
        top = body["recommendations"][0]
        self.assertEqual((top["components"]["academic"], top["components"]["interest"], top["components"]["assessment"]),
                         (100.0, 100.0, None))
        self.assertIn("assessment", top["score"]["missing_evidence"])
        self.assertTrue(all(key in body for key in ("unranked_eligible", "conditional_alternatives", "admissions_review",
                                                    "more_information_needed", "requirements_not_established",
                                                    "other_routes", "predictive_guidance", "excluded")))
        self.assertNotIn(("results", OTHER_STUDENT_UID), {c[1:] for c in self.db.calls})

    def test_completeness_is_not_eligibility(self):
        self.db.seed(STUDENT_UID, {"academicProfile": profile(STRONG, complete=False)})
        response = self.get()
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (409, "ACADEMIC_PROFILE_NOT_READY"))
        self.db.seed(STUDENT_UID, {"ocrDraft": {"status": "ocr_unconfirmed", "entries": [{"text": "BM", "grade": "A"}]}})
        response = self.get()
        self.assertEqual(response.status_code, 409, "an unconfirmed OCR draft is never used")
        weak = [("BAHASA_MELAYU", "D"), ("SEJARAH", "E"), ("EKONOMI", "E")]
        self.db.seed(STUDENT_UID, {"academicProfile": profile(weak)})
        body = self.body()
        self.assertEqual((body["recommendations"], body["unranked_eligible"]), ([], []))
        self.assertEqual(len(body["excluded"]), 3, "complete but ineligible")

    def test_bm_and_sejarah_failed_or_absent(self):
        for grade in ("G", "TH"):
            with self.subTest(grade=grade):
                results = [r for r in STRONG if r[0] != "SEJARAH"] + [("SEJARAH", grade)]
                self.db.seed(STUDENT_UID, {"academicProfile": profile(results)})
                body = self.body()
                self.assertEqual(body["recommendations"] + body["unranked_eligible"], [])
                for item in body["excluded"]:
                    self.assertEqual(item["evaluation"]["general_policy_outcome"], "not_met")
                    self.assertIn("GENERAL_POLICY_NOT_MET", item["evaluation"]["reasons"])

    def test_form_4_5_receives_predictive_guidance_with_not_listed_intake(self):
        self.db.seed_user(STUDENT_UID, "form_4_5")
        self.db.seed(STUDENT_UID, {"academicProfile": profile(STRONG, evidence="current_school_grades", year=2027,
                                                              intake="NOT_YET_LISTED")})
        body = self.body()
        self.assertEqual((body["recommendation_status"], body["recommendations"]), (sr.PREDICTIVE, []))
        self.assertEqual(len(body["predictive_guidance"]), 3)
        self.assertEqual(body["notice"], sr.PREDICTIVE_NOTICE)

    def test_programme_changes_in_firestore_apply_on_the_next_request(self):
        first = self.body()
        self.assertIn(ANIMATION, [i["program_id"] for i in first["recommendations"]])
        self.programs = [p for p in self.programs if p["program_id"] != ANIMATION]          # archived: not listed
        self.programs[0]["eligibility"]["revision"] = 2                                      # a rule revision
        self.programs[0]["eligibility"]["pathways"][0]["requirements"][0]["min_grade"] = "A+"  # now stricter
        second = self.body()
        self.assertNotIn(ANIMATION, json.dumps(second))
        self.assertEqual(second["excluded"][0]["program_id"], IT)
        self.assertEqual(second["excluded"][0]["rules"]["revision"], 2)
        self.programs.append(programme(ARTS, "B50-FIVE-CREDITS"))                            # a newly published one
        third = self.body()      # its fixture documents no intake baseline: reviewed, never silently recommended
        self.assertEqual([i["program_id"] for i in third["applicability_review"]], [ARTS])

    def test_server_scored_assessment_is_used_and_browser_records_are_not(self):
        self.db.docs[("ai_assessments", STUDENT_UID)] = {"userId": STUDENT_UID, "answers": [{"isCorrect": True}] * 10,
                                                        "completedAt": "x", "isDemoMode": False}
        self.assertEqual(self.body()["assessment"]["status"], sr.ASSESSMENT_NOT_ATTEMPTED, "ai_assessments is never read")
        # M6-2: a pre-Batch-2 session at the same address (no schema version, legacy shape) is never evidence
        legacy_session = {"uid": STUDENT_UID, "status": "completed", "scores": {COMPUTING: {"percent": 100}},
                          "result": {"overall": {"score": 100.0}, "fields": {COMPUTING: {"score": 100.0}}},
                          "questions": [{"answer_index": 0}] * 10}
        self.db.docs[("assessment_sessions", STUDENT_UID)] = {**legacy_session, "status": "submitted",
                                                              "sessionId": "session-abcdefghijklmnop"}
        self.assertEqual(self.body()["assessment"]["status"], sr.ASSESSMENT_NOT_ATTEMPTED, "legacy: never evidence")
        question = {"field": COMPUTING, "skill": "logical_reasoning", "mqf_domain": "C2", "question": "Q?",
                    "options": ["a", "b", "c", "d"], "correct_index": 0}
        self.db.docs[("assessment_sessions", STUDENT_UID)] = {
            "schemaVersion": 1, "uid": STUDENT_UID, "sessionId": "session-abcdefghijklmnop", "status": "submitted",
            "provider": "synthetic_demo", "demonstration": True, "questions": [question] * 10,
            "result": {"overall": {"score": 70.0}, "fields": {COMPUTING: {"score": 66.67}}}}
        # Student Batch 3: a synthetic demonstration score is excluded unless the local demonstration workflow runs
        # (emulator mode AND the synthetic provider configured), decided on the server.
        body = self.body()
        self.assertEqual((body["assessment"]["status"], body["assessment"]["field_scores"]),
                         (sr.ASSESSMENT_DEMONSTRATION_EXCLUDED, {}))
        self.assertFalse(body["evidence"]["demonstration_workflow"])
        self.assertTrue(all(i["components"]["assessment"] is None for i in body["recommendations"]))
        demo = mock.patch.dict("os.environ", {"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"})
        demo.start()
        self.addCleanup(demo.stop)
        body = self.body()
        self.assertTrue(body["evidence"]["demonstration_workflow"])
        self.assertEqual((body["assessment"]["status"], body["assessment"]["field_scores"]),
                         (sr.ASSESSMENT_SERVER_VALIDATED, {COMPUTING: 66.67}))
        it = next(i for i in body["recommendations"] if i["program_id"] == IT)
        self.assertEqual(it["components"]["assessment"], 66.67)
        self.assertEqual(body["ranking"]["not_comparable"], ["assessment"], "a selected field was not assessed")
        # Only the assessed interest selected: the ranked group is fully covered, so the field score is used and
        # labelled as demonstration evidence; the other eligible programmes are listed to explore, unranked.
        self.db.docs[("users", STUDENT_UID)]["chosenInterests"] = [COMPUTING]
        body = self.body()
        self.assertEqual(body["ranking"]["components_used"], ["academic", "interest", "assessment"])
        self.assertEqual((body["ranking"]["assessment_basis"], body["ranking"]["assessment_demonstration"]),
                         ("demonstration_field_scores", True))
        self.assertEqual([i["program_id"] for i in body["recommendations"]], [IT])
        self.assertEqual(sorted(i["program_id"] for i in body["explore_other_programmes"]), sorted([ANIMATION, MULTIMEDIA]))

    def test_read_failures_are_503_never_empty_results(self):
        self.listing_error = repo.ProgramRepositoryUnavailable()
        response = self.get()
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (503, "RECOMMENDATIONS_UNAVAILABLE"))
        self.listing_error = None
        self.db.read_error = google_exceptions.ServiceUnavailable("down")
        response = self.get()
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (503, "STUDENT_RECORDS_UNAVAILABLE"))


if __name__ == "__main__":
    unittest.main()
