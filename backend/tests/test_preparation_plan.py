# backend/tests/test_preparation_plan.py
"""
Student Batch 3: the personalised preparation plan (services/preparation_plan.py, GET /api/me/preparation-plan),
synthetic-assessment isolation on the server, and the admissions-review-only pathway (MIMET-2 representation).

Run from the backend directory:
    python -m unittest tests.test_preparation_plan -v

Safety: the in-memory Firestore fake of tests/test_academic_profile.py; programmes are injected through a patched
repository listing (legacy JSON records with test eligibility FIXTURES; never approved runtime rules); token
verification patched. No Firebase app, emulator, network or AI provider. No catalogue record is changed.
"""
import copy
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from services import eligibility_evaluator as ev  # noqa: E402
from services import eligibility_schema as es  # noqa: E402
from services import preparation_plan as pp  # noqa: E402
from google.api_core import exceptions as google_exceptions  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import structured_recommendation as sr  # noqa: E402
from tests import test_reviewed_catalogue_2027 as catalogue  # noqa: E402
from tests.test_auth import OTHER_STUDENT_UID, STUDENT_UID, bearer  # noqa: E402
from tests.test_structured_recommendation import (ANIMATION, COMPUTING, CREATIVE, FIXTURES, IT, JUL, MAINT,  # noqa: E402
                                                  MULTIMEDIA, THREE, a01_like, programme, run, subject_rules)
from tests.test_student_recommendations import STRONG, RecommendationRouteTestCase, profile  # noqa: E402

PLAN_URL = "/api/me/preparation-plan"
HISTORY = {"title": "Malaysian History revision (Example Open Courses)", "platform": "Example Open Courses",
           "subject": "History", "link": "https://courses.example.org/history"}


def with_resources(record, resources):
    record = copy.deepcopy(record)
    record["preparatory_guideline"] = [dict(r) for r in resources]
    return record


def plan_for(response_programs, pid, **kwargs):
    response = run(response_programs, **kwargs)
    return pp.build_plan(response, next(p for p in response_programs if p["program_id"] == pid))


# ======================================================================================= service (pure)
# M6-2: only a session of the current schema (legacy_records.is_current_session) is evidence.
_QUESTION = {"field": "x", "skill": "logical_reasoning", "mqf_domain": "C2", "question": "Q?",
             "options": ["a", "b", "c", "d"], "correct_index": 0}
CURRENT_SESSION = {"schemaVersion": 1, "provider": "synthetic_demo", "questions": [_QUESTION] * 10}


class PlanServiceTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch("services.program_repository._get_db", side_effect=AssertionError("no Firestore"))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_recommended_programme_gets_its_stored_resources_as_optional_preparation(self):
        programs = [a01_like(IT)]
        plan = plan_for(programs, IT, results=THREE, intake=JUL, interests=[COMPUTING])
        self.assertEqual((plan["standing"]["status"], plan["standing"]["academic_requirements_met"]),
                         ("recommended", True))
        self.assertEqual(plan["entry_requirements"]["gaps"], [])
        stored = programs[0]["preparatory_guideline"]
        listed = [r for p in plan["priorities"] for r in p["resources"]]
        self.assertEqual(sorted(r["link"] for r in listed), sorted(r["link"] for r in stored), "stored resources only")
        self.assertTrue(all(r["link_status"] == "not_checked" and r["source"] == "programme_record" for r in listed))
        self.assertTrue(all(p["kind"] == "programme_preparation" and "not an entry requirement" in p["reason"]
                            for p in plan["priorities"]))
        self.assertEqual([p["order"] for p in plan["priorities"]], list(range(1, len(plan["priorities"]) + 1)))
        self.assertIn("does not satisfy a formal entry requirement", plan["entry_requirements"]["notice"])

    def test_sejarah_th_gives_a_formal_gap_and_never_eligibility(self):
        results = [("BM", "C"), ("Sejarah", "TH"), ("Ekonomi", "A"), ("Geografi", "C"), ("English", "C")]
        programs = [with_resources(a01_like(IT), [HISTORY] + a01_like(IT)["preparatory_guideline"][:1])]
        plan = plan_for(programs, IT, results=results, intake=JUL, interests=[COMPUTING])
        self.assertEqual((plan["standing"]["status"], plan["standing"]["academic_requirements_met"]), ("not_met", False))
        gap = next(g for g in plan["entry_requirements"]["gaps"] if g.get("id") == "GP-SEJARAH-PASS")
        self.assertEqual(gap["subjects"], ["SEJARAH"])
        self.assertEqual([r["link"] for r in gap["resources"]], [HISTORY["link"]],
                         "linked only because the catalogue resolves 'History' exactly to SEJARAH")
        first = plan["priorities"][0]
        self.assertEqual(first["kind"], "entry_requirement")
        self.assertIn("not a substitute", first["reason"])
        self.assertNotIn(HISTORY["link"], json.dumps([p for p in plan["priorities"][1:]]), "listed once")
        self.assertNotIn("eligible", plan["standing"]["message"].lower())

    def test_unmatched_subjects_are_never_linked_to_a_gap(self):
        results = [("BM", "C"), ("Sejarah", "E"), ("Ekonomi", "A"), ("Geografi", "C"), ("Matematik", "D")]
        maths_like = {"title": "Calculus", "platform": "Example", "subject": "Mathematics 1",
                      "link": "https://courses.example.org/calculus"}
        programs = [with_resources(subject_rules(IT, "MATEMATIK"), [maths_like])]
        plan = plan_for(programs, IT, results=results, intake=JUL, interests=[COMPUTING])
        gap = next(g for g in plan["entry_requirements"]["gaps"] if g.get("id") == "REQ-MATEMATIK")
        self.assertEqual((gap["subjects"], gap["resources"]), (["MATEMATIK"], []),
                         "'Mathematics 1' is only a catalogue suggestion, never an exact match")
        self.assertEqual(plan["priorities"][-1]["resources"][0]["link"], maths_like["link"])

    def test_missing_resources_are_stated(self):
        programs = [with_resources(a01_like(IT), [])]
        plan = plan_for(programs, IT, results=THREE, intake=JUL)
        self.assertEqual((plan["priorities"], plan["resource_count"]), ([], 0))
        self.assertIn("No preparation resources", plan["resources_notice"])

    def test_outside_interests_conditional_review_and_predictive_are_labelled_honestly(self):
        programs = [a01_like(IT), a01_like(MAINT)]
        plan = plan_for(programs, MAINT, results=THREE, intake=JUL, interests=[COMPUTING])
        self.assertEqual((plan["standing"]["status"], plan["standing"]["in_selected_interests"]),
                         ("eligible_outside_interests", False))
        for list_name, status, met in (("conditional_alternatives", "conditions_apply", True),
                                       ("admissions_review", "admissions_review", None),
                                       ("requirements_not_established", "requirements_not_established", None),
                                       ("predictive_guidance", "predictive_guidance", None)):
            response = {"assessment": {}, "interests": {"canonical": []},
                        list_name: [{"program_id": IT, "evaluation": {"unmet_requirements": []},
                                     "conditions": [{"id": "MED", "kind": "medical", "text": "Medical check"}]}]}
            plan = pp.build_plan(response, a01_like(IT))
            self.assertEqual((plan["standing"]["status"], plan["standing"]["academic_requirements_met"]), (status, met))
        with self.assertRaises(pp.ProgrammeNotInResponse):
            pp.build_plan({"assessment": {}, "interests": {}}, a01_like(IT))

    def test_assessment_insight_only_from_trusted_current_field_evidence_and_shown_once(self):
        programs = [a01_like(IT)]
        genuine = sr.server_validated_assessment("student-1", 50, "s", {COMPUTING: 33.33}, False, [COMPUTING])
        plan = plan_for(programs, IT, results=THREE, intake=JUL, interests=[COMPUTING], record=genuine)
        self.assertEqual((plan["assessment"]["field_score"], plan["assessment"]["used"],
                          plan["assessment"]["demonstration"]), (33.33, True, False))
        self.assertIn("33%", plan["assessment"]["insight"])
        self.assertIn("does not show which of them you need most", plan["assessment"]["insight"])
        self.assertTrue(all("assessment_context" not in p for p in plan["priorities"]), "one insight, not per item")
        self.assertNotIn("weak", json.dumps(plan).lower(), "a field score never establishes a topic weakness")
        stale = sr.server_validated_assessment("student-1", 50, "s", {CREATIVE: 100.0}, False, [CREATIVE])
        demo = sr.server_validated_assessment("student-1", 50, "s", {COMPUTING: 33.33}, True, [COMPUTING])
        for record, status in ((stale, sr.ASSESSMENT_STALE), (demo, sr.ASSESSMENT_DEMONSTRATION_EXCLUDED)):
            plan = plan_for(programs, IT, results=THREE, intake=JUL, interests=[COMPUTING], record=record)
            self.assertEqual((plan["assessment"]["status"], plan["assessment"]["field_score"],
                              plan["assessment"]["used"], plan["assessment"]["demonstration"],
                              plan["assessment"]["insight"]), (status, None, False, False, None))
        plan = plan_for(programs, IT, results=THREE, intake=JUL, interests=[COMPUTING], record=demo, demo=True)
        self.assertEqual((plan["assessment"]["field_score"], plan["assessment"]["demonstration"]), (33.33, True))
        self.assertIn("demonstration assessment", plan["assessment"]["insight"])

    def test_a_demonstration_score_in_another_field_is_not_described_as_used(self):
        """Batch 3 UAT: an outside-interest programme showed "Uses a demonstration assessment score" although the
        demonstration covered only the selected field. Evidence is described as used only when it applies."""
        programs = [a01_like(IT), a01_like(MAINT)]
        demo = sr.server_validated_assessment("student-1", 50, "s", {COMPUTING: 66.67}, True, [COMPUTING])
        plan = plan_for(programs, MAINT, results=THREE, intake=JUL, interests=[COMPUTING], record=demo, demo=True)
        self.assertEqual(plan["standing"]["status"], "eligible_outside_interests")
        self.assertEqual(plan["assessment"]["status"], sr.ASSESSMENT_SERVER_VALIDATED)
        self.assertEqual((plan["assessment"]["used"], plan["assessment"]["demonstration"],
                          plan["assessment"]["field_score"], plan["assessment"]["insight"]), (False, False, None, None))
        plan = plan_for(programs, IT, results=THREE, intake=JUL, interests=[COMPUTING], record=demo, demo=True)
        self.assertEqual((plan["assessment"]["used"], plan["assessment"]["demonstration"]), (True, True))

    def test_provisional_requirements_are_stated_and_never_upgraded(self):
        plan = plan_for([a01_like(IT)], IT, results=THREE, intake=JUL, interests=[COMPUTING])
        claim = plan["standing"]["claim"]
        expected = "confirmed" if claim == "verified" else "provisional"
        self.assertEqual(plan["standing"]["requirements"]["status"], expected)
        if expected == "provisional":
            self.assertIn("not yet confirmed for your selected intake", plan["standing"]["requirements"]["message"])
        for state, item_claim, applicability, status in (
                (es.RULES_PROVISIONAL, "provisional", sr.APPLICABILITY_PROVISIONAL_BASELINE, "provisional"),
                (es.RULES_VERIFIED, "provisional", sr.APPLICABILITY_NOT_SELECTED, "provisional"),
                (es.RULES_VERIFIED, "verified", sr.APPLICABILITY_CONFIRMED, "confirmed"),
                (es.RULES_PROVISIONAL, None, sr.APPLICABILITY_PROVISIONAL_BASELINE, "provisional"),
                (es.RULES_INCOMPLETE, None, sr.APPLICABILITY_PROVISIONAL_BASELINE, "not_established")):
            response = {"assessment": {}, "interests": {"canonical": []}, "excluded": [{
                "program_id": IT, "evaluation": {"unmet_requirements": []}, "claim": item_claim,
                "rules": {"rule_state": state}, "intake": {"applicability": applicability}}]}
            self.assertEqual(pp.build_plan(response, a01_like(IT))["standing"]["requirements"]["status"], status)

    def test_programme_resources_are_suggested_preparation_in_a_neutral_order(self):
        plan = plan_for([a01_like(IT)], IT, results=THREE, intake=JUL, interests=[COMPUTING])
        suggested = [p for p in plan["priorities"] if p["kind"] == "programme_preparation"]
        self.assertTrue(suggested)
        self.assertTrue(all(p["reason"] == pp.SUGGESTED_REASON for p in suggested))
        self.assertEqual([p["title"] for p in suggested], sorted((p["title"] for p in suggested), key=str.casefold))


# ======================================================================================= endpoint
class PlanEndpointTests(RecommendationRouteTestCase):
    def plan(self, pid=IT, token="student-token"):
        return self.client.get(PLAN_URL, params={"programId": pid}, headers=bearer(token))

    def setUp(self):
        super().setUp()
        self.programs.append(programme(MAINT, "A01-MIN-CREDITS", status="archived"))

    def test_the_plan_is_built_from_the_callers_current_evidence(self):
        response = self.plan()
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual((body["programme"]["program_id"], body["standing"]["status"]), (IT, "recommended"))
        self.assertEqual((body["evidence"]["profile_revision"], body["profile"]["revision"]), (3, 3))
        self.assertEqual(body["evidence"]["interests"], [COMPUTING, CREATIVE])
        self.db.seed(STUDENT_UID, {"academicProfile": dict(profile(STRONG), revision=4)})
        self.assertEqual(self.plan().json()["evidence"]["profile_revision"], 4, "recomputed on every request")

    def test_viewing_and_refreshing_plans_and_recommendations_write_nothing(self):
        """M6-4 LOGIC-02: GET /preparation-plan and GET /recommendations are read-only. Repeated views (refreshes,
        StrictMode double mounts) never write and never touch progress flags, academic records or other students."""
        progress = {"currentStep": 4, "hasViewedRecommendations": True, "hasCompletedPreparationPlan": False}
        self.db.docs[("users", STUDENT_UID)].update(progress)
        self.db.seed_user(OTHER_STUDENT_UID, "form_4_5")
        self.db.docs[("users", OTHER_STUDENT_UID)].update({"currentStep": 5, "hasCompletedPreparationPlan": True})
        before = copy.deepcopy(self.db.docs)
        for _ in range(3):
            self.assertEqual(self.plan().status_code, 200)
            self.assertEqual(self.client.get("/api/me/recommendations", headers=bearer("student-token")).status_code, 200)
        self.assertEqual(self.db.writes, [], "no Firestore write of any kind")
        self.assertEqual(self.db.docs, before, "every stored document unchanged, progress flags included")
        self.assertEqual(self.client.get(PLAN_URL, params={"programId": IT}).status_code, 401, "authentication first")
        self.assertEqual(self.db.writes, [])

    def test_read_failures_are_503_never_an_empty_or_partial_plan(self):
        """M5-1: safe failure. Programme or student-record read failures answer 503; nothing is built from defaults."""
        self.listing_error = repo.ProgramRepositoryUnavailable()
        response = self.plan()
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (503, "RECOMMENDATIONS_UNAVAILABLE"))
        self.listing_error = None
        self.db.read_error = google_exceptions.ServiceUnavailable("down")
        response = self.plan()
        self.assertEqual((response.status_code, response.json()["detail"]["code"]), (503, "STUDENT_RECORDS_UNAVAILABLE"))
        self.assertNotIn("priorities", response.text)

    def test_invalid_unknown_and_archived_programmes_are_one_404(self):
        for pid in (MAINT, "unknown_programme", "../users", "UPPER", "a" * 101, ""):
            with self.subTest(pid=pid):
                response = self.plan(pid)
                self.assertIn(response.status_code, (404, 422))
                if response.status_code == 404:
                    self.assertEqual(response.json()["detail"]["code"], "PROGRAMME_NOT_AVAILABLE")
        self.assertNotIn("archived", self.plan(MAINT).text)

    def test_authentication_ownership_and_flag(self):
        self.assertEqual(self.client.get(PLAN_URL, params={"programId": IT}).status_code, 401)
        response = self.client.get(PLAN_URL, params={"programId": IT, "uid": OTHER_STUDENT_UID},
                                   headers=bearer("student-token"))
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(("results", OTHER_STUDENT_UID), {c[1:] for c in self.db.calls}, "only the caller's records")
        other = self.plan(token="other-student-token")
        self.assertEqual((other.status_code, other.json()["detail"]["code"]), (409, "ACADEMIC_PROFILE_NOT_READY"),
                         "the other student has no profile: never the caller's")
        with mock.patch.dict("os.environ", {"ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS": ""}):
            self.assertEqual(self.plan().json()["detail"]["code"], "STRUCTURED_RECOMMENDATIONS_DISABLED")

    def test_an_incomplete_profile_never_produces_a_plan(self):
        self.db.seed(STUDENT_UID, {"academicProfile": profile(STRONG, complete=False)})
        self.assertEqual(self.plan().json()["detail"]["code"], "ACADEMIC_PROFILE_NOT_READY")

    def test_synthetic_scores_are_isolated_on_the_server(self):
        self.db.docs[("assessment_sessions", STUDENT_UID)] = {
            **CURRENT_SESSION,
            "uid": STUDENT_UID, "sessionId": "session-abcdefghijklmnop", "status": "submitted", "demonstration": True,
            "context": {"fields": [COMPUTING, CREATIVE], "selected_fields": [COMPUTING, CREATIVE]},
            "result": {"overall": {"score": 70.0}, "fields": {COMPUTING: {"score": 33.33}}}}
        body = self.plan().json()
        self.assertEqual((body["assessment"]["status"], body["assessment"]["field_score"]),
                         (sr.ASSESSMENT_DEMONSTRATION_EXCLUDED, None))
        with mock.patch.dict("os.environ", {"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"}):
            body = self.plan().json()
        self.assertEqual((body["assessment"]["field_score"], body["assessment"]["demonstration"]), (33.33, True))
        with mock.patch("routes.student_recommendations.core_firebase.firebase_mode", return_value="production"), \
                mock.patch.dict("os.environ", {"ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"}):
            from services import assessment_service
            self.assertFalse(assessment_service.demonstration_workflow_active(), "never outside emulator mode")

    def test_an_assessment_for_previous_interests_is_stale(self):
        self.db.docs[("assessment_sessions", STUDENT_UID)] = {
            **CURRENT_SESSION,
            "uid": STUDENT_UID, "sessionId": "session-abcdefghijklmnop", "status": "submitted", "demonstration": False,
            "context": {"fields": [CREATIVE], "selected_fields": [CREATIVE]},
            "result": {"overall": {"score": 70.0}, "fields": {CREATIVE: {"score": 100.0}}}}
        body = self.plan(ANIMATION).json()
        self.assertEqual((body["assessment"]["status"], body["assessment"]["field_score"]), (sr.ASSESSMENT_STALE, None))
        recommendations = self.client.get("/api/me/recommendations", headers=bearer("student-token")).json()
        self.assertEqual(recommendations["assessment"]["status"], sr.ASSESSMENT_STALE)
        self.assertTrue(any(e["code"] == "ASSESSMENT_STALE" for i in recommendations["recommendations"]
                            for e in i["explanations"]))


# ======================================================================================= MIMET-2 representation
def review_only_rules():
    """A01-like rules: an ordinary pathway (Mathematics credit) and a review-only route (Mathematics pass)."""
    rules = copy.deepcopy(FIXTURES["A01-MIN-CREDITS"])
    ordinary = rules["pathways"][0]
    ordinary["requirements"] = [{"id": "ORD-MATH", "subjects": ["MATEMATIK"], "min_grade": "C", "count": 1,
                                 "exclusive": True, "label": "Mathematics credit"}]
    rules["pathways"].append({
        "id": "A01-REVIEW", "label": "Mathematics pass with a bridging course (admissions review only)",
        "min_credits": 3, "requirements": [{"id": "REV-MATH", "subjects": ["MATEMATIK"], "min_grade": "E", "count": 1,
                                            "exclusive": True, "label": "Mathematics pass"}],
        "conditions": [], "source_ids": ["SD"], "review_only": True,
        "notes": "Published bridging route whose application is disputed; admissions decide."})
    return rules


class ReviewOnlyPathwayTests(unittest.TestCase):
    def test_the_schema_accepts_only_an_explained_true_flag(self):
        self.assertEqual(es.validate_eligibility(review_only_rules()), [])
        for change, message in (({"review_only": False}, "review_only"), ({"review_only": "yes"}, "review_only")):
            rules = review_only_rules()
            rules["pathways"][1].update(change)
            self.assertTrue(any(message in e for e in es.validate_eligibility(rules)))
        rules = review_only_rules()
        del rules["pathways"][1]["notes"]
        self.assertTrue(any("notes" in e for e in es.validate_eligibility(rules)))

    def test_meeting_only_the_review_route_is_admissions_review_never_eligibility(self):
        base = [("BM", "C"), ("Sejarah", "E"), ("Ekonomi", "A"), ("Geografi", "C")]
        review = ev.evaluate_programme(review_only_rules(), {"qualification": "SPM", "exam_year": 2023,
                                                             "profile_complete": True, "results": [
            {"subject": s, "grade": g} for s, g in base + [("Matematik", "D")]]})
        self.assertEqual((review["outcome"], review["positive_claim"], review["selected_pathway"]),
                         (ev.REVIEW_REQUIRED, None, "A01-REVIEW"))
        self.assertIn("REVIEW_ONLY_PATHWAY", [r["code"] for r in review["reasons"]])
        ordinary = ev.evaluate_programme(review_only_rules(), {"qualification": "SPM", "exam_year": 2023,
                                                               "profile_complete": True, "results": [
            {"subject": s, "grade": g} for s, g in base + [("Matematik", "C")]]})
        self.assertEqual((ordinary["outcome"], ordinary["selected_pathway"]), (ev.PROVISIONAL_ACADEMIC_MATCH, "A01-SPM"))
        neither = ev.evaluate_programme(review_only_rules(), {"qualification": "SPM", "exam_year": 2023,
                                                              "profile_complete": True, "results": [
            {"subject": s, "grade": g} for s, g in base + [("Matematik", "G")]]})
        self.assertEqual(neither["outcome"], ev.ACADEMIC_REQUIREMENTS_NOT_MET)

    def test_the_recommendation_lists_it_for_admissions_review_only(self):
        with mock.patch("services.program_repository._get_db", side_effect=AssertionError("no Firestore")):
            programs = [programme(IT, eligibility=review_only_rules())]
            response = run(programs, [("BM", "C"), ("Sejarah", "E"), ("Ekonomi", "A"), ("Geografi", "C"),
                                      ("Matematik", "D")], intake=JUL, interests=[COMPUTING])
        self.assertEqual([i["program_id"] for i in response["admissions_review"]], [IT])
        for name in ("recommendations", "unranked_eligible", "explore_other_programmes", "conditional_alternatives",
                     "excluded"):
            self.assertEqual(response[name], [], name)

    def test_the_stored_catalogue_rules_are_unchanged(self):
        r03 = catalogue.record("R03")["eligibility"]
        self.assertFalse(any(p.get("review_only") for p in r03["pathways"]), "no catalogue record was changed")
        result = ev.evaluate_programme(r03, catalogue.student(catalogue.MIMET_BRIDGING))
        self.assertEqual(result["outcome"], ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        self.assertIn("DISPUTED-BRIDGING", [r["id"] for r in result["other_routes"]])


if __name__ == "__main__":
    unittest.main()
