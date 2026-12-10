# backend/tests/test_recommendation_service.py
"""
Milestones M4-3 and M4-3B: the recommendation service reads the active programmes from Firestore through the shared
programme repository (M4-3), checks every programme's recorded minimum requirements strictly and returns at most the
three highest-ranked eligible programmes (M4-3B). Missing results are never treated as eligibility, and a Firestore
failure is never treated as missing results.

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: Firestore is the strict in-memory fake from test_program_repository (no write methods), installed by
patching `services.program_repository._get_db` and, for the route's own student-record reads,
`routes.assessment.initialize_firebase`; token verification is faked as in test_auth; the AI provider function is
patched and asserted unused. No Firebase, ChromaDB, AI provider or network is contacted. The static JSON is read
here only as test data, and fixtures/recommendation_baseline_m43.json holds the per-programme results of the
pre-M4-3 (JSON-based) implementation for four scenarios.
"""
import ast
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

from routes import assessment as assessment_routes  # noqa: E402
from services import program_repository  # noqa: E402
from services import recommendation_service as rs  # noqa: E402
from tests.test_auth import STUDENT_UID, bearer, fake_verify_id_token  # noqa: E402
from tests.test_program_repository import SECRET, FakeCollection, FakeFirestore, json_fixture_records  # noqa: E402

BASELINE = json.loads((BACKEND_DIR / "tests" / "fixtures" / "recommendation_baseline_m43.json")
                      .read_text(encoding="utf-8"))["scenarios"]
COMPLETE_SCENARIOS = ("strong_science_computing", "weak_health", "mid_engineering_marine")
RECOMMEND_URL = "/api/assessment/recommend"
STRONG = BASELINE["strong_science_computing"]["inputs"]

OLD_RESPONSE_KEYS = ["status", "userId", "declared_interests", "total_recommendations", "recommendations"]
RESPONSE_KEYS = OLD_RESPONSE_KEYS + ["recommendation_state", "max_recommendations", "missing_results", "message",
                                     "notice"]

# Strong results without one compulsory subject, or limited to the four fixed rows of the grade-entry page.
NO_BM = [g for g in STRONG["grades"] if g["subject"] != "Bahasa Melayu"]
COMPULSORY_ONLY = [{"subject": s, "grade": "A"} for s in ("BAHASA MELAYU", "BAHASA INGGERIS", "MATEMATIK", "SEJARAH")]
# Strong results with Bahasa Melayu A-, so that a programme changed to min_bm_grade "A+" is not met (A and A+ are
# both 100 points, so A would meet it).
TOP_INPUTS = dict(STRONG, grades=[dict(g, grade="A-") if g["subject"] == "Bahasa Melayu" else g
                                  for g in STRONG["grades"]])


def active_documents():
    """The 35 existing records as imported in M4-2: unchanged, plus an explicit active status."""
    return {r["program_id"]: {**r, "status": "active"} for r in json_fixture_records()}


def as_tuple(rec):
    return [rec["match_percentage"], rec["is_eligible"], rec["match_label"], rec["score_breakdown"]["academic"],
            rec["score_breakdown"]["interest"], rec["score_breakdown"]["assessment"]]


def calculate(scenario):
    return rs.calculate_program_recommendations(**BASELINE[scenario]["inputs"])


def evaluate(interests=(), grades=(), assessment_score=None):
    """Every active programme's evaluation (unfiltered), keyed by programme ID."""
    evaluations = rs.evaluate_programs(rs.load_active_programs(), list(interests), list(grades), assessment_score)
    return {e.recommendation["program_id"]: e for e in evaluations}


def evaluate_scenario(scenario):
    return evaluate(**BASELINE[scenario]["inputs"])


def expected_top(evaluations):
    eligible = [e.recommendation for e in evaluations.values() if e.status == rs.ELIGIBLE]
    return [r["program_id"] for r in sorted(eligible, key=rs.ranking_key)[:3]]


class FirestoreBackedTestCase(unittest.TestCase):
    def setUp(self):
        self.db = FakeFirestore(active_documents())
        patcher = mock.patch("services.program_repository._get_db", return_value=self.db)
        self.get_db = patcher.start()
        self.addCleanup(patcher.stop)
        logger = logging.getLogger("services.program_repository")
        logger.setLevel(logging.CRITICAL)  # fixtures with invalid documents are logged by the repository
        self.addCleanup(logger.setLevel, logging.NOTSET)

    def update_doc(self, program_id, **changes):
        self.db.programs.docs[program_id] = {**self.db.programs.docs[program_id], **changes}

    def keep_only(self, *program_ids, **changes):
        """Archive every other programme; apply `changes` to the kept ones."""
        for pid in list(self.db.programs.docs):
            if pid in program_ids:
                self.update_doc(pid, **changes)
            else:
                self.update_doc(pid, status="archived")


# --------------------------------------------------------------------------------------------------- data access
class DataAccessTests(FirestoreBackedTestCase):
    def test_all_35_programmes_come_from_the_repository_unchanged(self):
        programs = rs.load_active_programs()
        self.assertEqual(len(programs), 35)
        expected = active_documents()
        for program in programs:
            self.assertEqual(program, expected[program["program_id"]])
        self.assertEqual(self.db.collections, ["programs"])

    def test_every_call_reads_firestore_again_without_caching(self):
        calculate("strong_science_computing")
        calculate("strong_science_computing")
        self.assertEqual(self.db.programs.calls, [("stream",), ("stream",)])

    def test_archived_programmes_are_excluded(self):
        top_before = [r["program_id"] for r in calculate("strong_science_computing")]
        self.update_doc(top_before[0], status="archived")
        self.assertNotIn(top_before[0], evaluate_scenario("strong_science_computing"))
        top_after = [r["program_id"] for r in calculate("strong_science_computing")]
        self.assertNotIn(top_before[0], top_after)
        self.assertEqual(top_after[:2], top_before[1:])

    def test_only_explicitly_active_programmes_are_used_even_if_a_listing_contains_others(self):
        programs = list(active_documents().values())
        programs[0] = {**programs[0], "status": "archived"}
        listing = program_repository.ProgramListing(programs=programs, invalid_ids=())
        with mock.patch.object(program_repository, "list_programs", return_value=listing) as list_programs:
            loaded = rs.load_active_programs()
        list_programs.assert_called_once_with(include_archived=False)
        self.assertEqual(len(loaded), 34)

    def test_documents_without_status_or_otherwise_invalid_are_never_used(self):
        doc = dict(self.db.programs.docs["unikl_miit_foundation_computer"])
        del doc["status"]
        self.db.programs.docs["unikl_miit_foundation_computer"] = doc
        self.update_doc("unikl_bis_foundation_business", min_math_grade="F")
        ids = set(evaluate_scenario("strong_science_computing"))
        self.assertEqual(len(ids), 33)
        self.assertFalse({"unikl_miit_foundation_computer", "unikl_bis_foundation_business"} & ids)


class FailureTests(FirestoreBackedTestCase):
    def test_empty_catalogue_is_an_explicit_error(self):
        self.db.programs.docs.clear()
        with self.assertRaises(rs.ProgramCatalogueEmpty):
            calculate("strong_science_computing")

    def test_a_catalogue_without_active_valid_programmes_is_an_explicit_error(self):
        for doc_id, doc in list(self.db.programs.docs.items()):
            self.db.programs.docs[doc_id] = {k: v for k, v in doc.items() if k != "status"}  # legacy-seeder shape
        with self.assertRaises(rs.ProgramCatalogueEmpty):
            calculate("strong_science_computing")
        for doc_id in list(self.db.programs.docs):
            self.db.programs.docs[doc_id] = {**active_documents()[doc_id], "status": "archived"}
        with self.assertRaises(rs.ProgramCatalogueEmpty):
            calculate("strong_science_computing")

    def test_firestore_failures_raise_and_never_fall_back(self):
        real_open = open

        def guarded_open(file, *args, **kwargs):
            if "unikl_foundation_testplan" in str(file):
                raise AssertionError("the recommendation service must never read the static JSON")
            return real_open(file, *args, **kwargs)

        failures = [
            lambda: setattr(self.get_db, "side_effect", RuntimeError(f"no Firebase mode {SECRET}")),
            lambda: setattr(self.db.programs, "stream_error", google_exceptions.ServiceUnavailable(SECRET)),
            lambda: setattr(self.db.programs, "fail_after", 10),
        ]
        for fail in failures:
            for scenario in ("strong_science_computing", "no_input_defaults"):
                with self.subTest(failure=fail, scenario=scenario):
                    self.get_db.side_effect = None
                    self.db.programs.stream_error = None
                    self.db.programs.fail_after = None
                    fail()
                    with mock.patch("builtins.open", side_effect=guarded_open):
                        with self.assertRaises(rs.RecommendationDataUnavailable):
                            calculate(scenario)


# ------------------------------------------------------------------------------------------- JSON compatibility
class BaselineCompatibilityTests(FirestoreBackedTestCase):
    """For complete results, every programme's evaluation equals the pre-M4-3 JSON results."""

    def test_every_programme_evaluation_matches_the_json_baseline(self):
        for scenario in COMPLETE_SCENARIOS:
            with self.subTest(scenario=scenario):
                evaluations = evaluate_scenario(scenario)
                self.assertEqual(len(evaluations), 35)
                self.assertEqual({pid: as_tuple(e.recommendation) for pid, e in evaluations.items()},
                                 BASELINE[scenario]["results"])
                statuses = {e.status for e in evaluations.values()}
                self.assertNotIn(rs.INSUFFICIENT_INFORMATION, statuses, "complete results are always checkable")
                for e in evaluations.values():
                    self.assertEqual(e.recommendation["is_eligible"], e.status == rs.ELIGIBLE)
                self.assertEqual(sum(e.status == rs.ELIGIBLE for e in evaluations.values()),
                                 BASELINE[scenario]["eligible_count"])

    def test_the_recommendation_shape_and_programme_fields_are_unchanged(self):
        records = active_documents()
        for scenario in COMPLETE_SCENARIOS:
            for e in evaluate_scenario(scenario).values():
                rec = e.recommendation
                self.assertEqual(list(rec), BASELINE[scenario]["keys"])
                source = records[rec["program_id"]]
                for name in ("title", "level", "campuses", "major_category", "pathway_category", "specialisation",
                             "short_description", "knowledge_context", "link", "min_requirements_text",
                             "preparatory_guideline", "alternative_pathway_ids"):
                    self.assertEqual(rec[name], source[name], name)
                self.assertNotIn("status", rec)

    def test_without_results_nothing_is_assumed_eligible(self):
        """The baseline's empty-input scenario marked all 35 eligible ("default baseline eligibility")."""
        self.assertEqual(BASELINE["no_input_defaults"]["eligible_count"], 35)
        with self.assertRaises(rs.ResultsRequired):
            calculate("no_input_defaults")
        evaluations = evaluate_scenario("no_input_defaults")
        self.assertEqual({e.status for e in evaluations.values()}, {rs.INSUFFICIENT_INFORMATION})
        self.assertFalse(any(e.recommendation["is_eligible"] for e in evaluations.values()))
        academic = rs.evaluate_academic_match([], next(iter(active_documents().values())))
        self.assertFalse(academic["is_eligible"])
        self.assertEqual(academic["status"], rs.INSUFFICIENT_INFORMATION)
        self.assertNotIn("Default baseline eligibility assumed.", academic["reasons"])


# ----------------------------------------------------------------------------------------------------- Top 3
class TopThreeTests(FirestoreBackedTestCase):
    STRONG_ELIGIBLE = ("unikl_bis_foundation_business", "unikl_miit_diploma_it", "unikl_rcmp_diploma_nursing",
                       "unikl_midi_foundation_science_tech", "unikl_miit_diploma_multimedia")

    def ids(self, **inputs):
        return [r["program_id"] for r in rs.calculate_program_recommendations(**{**TOP_INPUTS, **inputs})]

    def test_the_three_highest_ranked_eligible_programmes_are_returned_for_each_scenario(self):
        for scenario in ("strong_science_computing", "mid_engineering_marine"):
            with self.subTest(scenario=scenario):
                recs = calculate(scenario)
                self.assertEqual(len(recs), 3)
                self.assertTrue(all(r["is_eligible"] for r in recs))
                self.assertEqual([r["program_id"] for r in recs], expected_top(evaluate_scenario(scenario)))
                self.assertEqual(list(recs[0]), BASELINE[scenario]["keys"])
        self.assertEqual([r["program_id"] for r in calculate("strong_science_computing")],
                         ["unikl_miit_diploma_it", "unikl_miit_diploma_networking", "unikl_miit_foundation_computer"])

    def test_more_than_three_eligible_returns_the_highest_ranked_three(self):
        self.keep_only(*self.STRONG_ELIGIBLE)
        evaluations = evaluate(**TOP_INPUTS)
        self.assertEqual(sum(e.status == rs.ELIGIBLE for e in evaluations.values()), 5)
        self.assertEqual(self.ids(), expected_top(evaluations))
        ranked = sorted((e.recommendation for e in evaluations.values()), key=rs.ranking_key)
        returned = rs.calculate_program_recommendations(**TOP_INPUTS)
        self.assertGreaterEqual(min(r["match_percentage"] for r in returned), ranked[3]["match_percentage"])

    def test_exactly_two_one_or_three_eligible_programmes_are_returned_without_padding(self):
        for eligible_count in (3, 2, 1):
            with self.subTest(eligible=eligible_count):
                self.db = FakeFirestore(active_documents())
                self.get_db.return_value = self.db
                self.keep_only(*self.STRONG_ELIGIBLE)
                for pid in self.STRONG_ELIGIBLE[eligible_count:]:
                    self.update_doc(pid, min_bm_grade="A+")  # the student has A: not met
                ids = self.ids()
                self.assertEqual(sorted(ids), sorted(self.STRONG_ELIGIBLE[:eligible_count]))
                self.assertEqual(len(ids), eligible_count)

    def test_a_high_scoring_ineligible_programme_is_excluded(self):
        self.keep_only("unikl_miit_foundation_computer", "unikl_bis_foundation_business",
                       "unikl_rcmp_diploma_nursing", "unikl_miit_diploma_multimedia")
        self.update_doc("unikl_miit_foundation_computer", min_bm_grade="A+")
        evaluations = evaluate(**TOP_INPUTS)
        excluded = evaluations["unikl_miit_foundation_computer"]
        self.assertEqual(excluded.status, rs.NOT_ELIGIBLE)
        returned = rs.calculate_program_recommendations(**TOP_INPUTS)
        self.assertNotIn("unikl_miit_foundation_computer", [r["program_id"] for r in returned])
        self.assertGreater(excluded.recommendation["match_percentage"], max(r["match_percentage"] for r in returned),
                           "interest and assessment scores never override an unmet requirement")

    def test_no_eligible_programme_is_a_genuine_empty_result(self):
        evaluations = evaluate_scenario("weak_health")
        self.assertEqual({e.status for e in evaluations.values()}, {rs.NOT_ELIGIBLE})
        self.assertEqual(calculate("weak_health"), [])

    def test_equal_scores_are_ordered_by_title_then_programme_id(self):
        ids = ("unikl_miit_diploma_it", "unikl_miit_diploma_networking", "unikl_miit_foundation_computer",
               "unikl_miit_diploma_multimedia")
        self.keep_only(*ids, pathway_category="Computing & Digital Technology")
        self.update_doc("unikl_miit_foundation_computer", title="alpha programme")   # casefold sorts it first
        self.update_doc("unikl_miit_diploma_networking", title="Beta programme")
        self.update_doc("unikl_miit_diploma_it", title="Beta programme")             # same title: ID decides
        self.update_doc("unikl_miit_diploma_multimedia", title="Aardvark programme", min_bm_grade="A+")
        for order in (list(self.db.programs.docs.items()), list(reversed(self.db.programs.docs.items()))):
            with self.subTest(stream_order=[pid for pid, _ in order][:2]):
                self.db.programs.docs = dict(order)
                recs = rs.calculate_program_recommendations(**TOP_INPUTS)
                self.assertEqual(len({r["match_percentage"] for r in recs}), 1, "a genuine tie")
                self.assertEqual([r["program_id"] for r in recs],
                                 ["unikl_miit_foundation_computer", "unikl_miit_diploma_it",
                                  "unikl_miit_diploma_networking"])
        # The ranking itself breaks ties, whatever order the programmes arrive in.
        reversed_programs = list(reversed(rs.load_active_programs()))
        with mock.patch.object(rs, "load_active_programs", return_value=reversed_programs):
            recs = rs.calculate_program_recommendations(**TOP_INPUTS)
        self.assertEqual([r["program_id"] for r in recs],
                         ["unikl_miit_foundation_computer", "unikl_miit_diploma_it", "unikl_miit_diploma_networking"])

    def test_no_level_preference_is_applied(self):
        recs = calculate("strong_science_computing")
        self.assertEqual([r["level"] for r in recs], ["Diploma", "Diploma", "Foundation"])
        source = ast.unparse(ast.parse((BACKEND_DIR / "services" / "recommendation_service.py")
                                       .read_text(encoding="utf-8")))
        ranking = source[source.index("def ranking_key"):source.index("def calculate_program_recommendations")]
        self.assertNotIn("level", ranking)
        self.assertNotIn("Foundation", ranking)


# ----------------------------------------------------------------------------------- missing / incomplete results
class MissingResultsTests(FirestoreBackedTestCase):
    def test_no_usable_result_is_results_required(self):
        for grades in ([], [{"subject": "Matematik", "grade": "TH"}], [{"subject": 5, "grade": "A"}],
                       [{"subject": "Matematik", "grade": None}], ["A"], [{"subject": "", "grade": "A"}]):
            with self.subTest(grades=grades):
                with self.assertRaises(rs.ResultsRequired):
                    rs.calculate_program_recommendations(interests=["Computing"], grades=grades,
                                                         assessment_score=90.0)

    def test_a_missing_compulsory_subject_never_counts_as_eligible_or_as_failed(self):
        evaluations = evaluate(interests=STRONG["interests"], grades=NO_BM, assessment_score=90.0)
        for pid, e in evaluations.items():
            self.assertEqual(e.status, rs.INSUFFICIENT_INFORMATION, pid)
            self.assertIn(rs.MISSING_BAHASA_MELAYU, e.missing)
            self.assertIn("Bahasa Melayu result not entered.", e.recommendation["fit_reasons"])
        with self.assertRaises(rs.ResultsIncomplete) as raised:
            rs.calculate_program_recommendations(interests=STRONG["interests"], grades=NO_BM, assessment_score=90.0)
        self.assertEqual(raised.exception.missing, (rs.MISSING_BAHASA_MELAYU,))

    def test_partial_results_only_recommend_programmes_that_could_be_fully_checked(self):
        evaluations = evaluate(interests=["Computing & Digital Technology"], grades=COMPULSORY_ONLY,
                               assessment_score=90.0)
        records = active_documents()
        for pid, e in evaluations.items():
            program = records[pid]
            checkable = program["min_spm_credits"] <= 4 and not program["requires_science"]
            self.assertEqual(e.status, rs.ELIGIBLE if checkable else rs.INSUFFICIENT_INFORMATION, pid)
            if program["requires_science"]:
                self.assertIn(rs.MISSING_SCIENCE_OR_TECHNICAL, e.missing)
            if program["min_spm_credits"] == 5:
                self.assertIn(rs.MISSING_ADDITIONAL_SUBJECTS, e.missing)
        recs = rs.calculate_program_recommendations(interests=["Computing & Digital Technology"],
                                                    grades=COMPULSORY_ONLY, assessment_score=90.0)
        self.assertEqual([r["program_id"] for r in recs], expected_top(evaluations))
        for rec in recs:
            program = records[rec["program_id"]]
            self.assertTrue(program["min_spm_credits"] <= 4 and not program["requires_science"])

    def test_failed_requirements_are_distinguished_from_missing_results(self):
        grades = [dict(g, grade="G") if g["subject"] == "Bahasa Melayu" else g for g in STRONG["grades"]]
        evaluations = evaluate(interests=STRONG["interests"], grades=grades, assessment_score=90.0)
        self.assertEqual({e.status for e in evaluations.values()}, {rs.NOT_ELIGIBLE})
        self.assertEqual(rs.calculate_program_recommendations(interests=STRONG["interests"], grades=grades,
                                                              assessment_score=90.0), [])
        mixed = [dict(g, grade="G") if g["subject"] == "Bahasa Inggeris" else g for g in NO_BM]
        for e in evaluate(interests=[], grades=mixed, assessment_score=None).values():
            self.assertEqual(e.status, rs.NOT_ELIGIBLE, "an unmet requirement is a failure even if others are missing")
        with self.assertRaises(rs.ResultsIncomplete):  # science programmes: no science entered; others: BM missing
            rs.calculate_program_recommendations(interests=[], grades=COMPULSORY_ONLY[1:], assessment_score=None)

    def test_too_few_subjects_for_the_credit_minimum_is_insufficient_not_failed(self):
        self.keep_only("unikl_miit_foundation_computer")  # 5 credits, Mathematics NONE, no science requirement
        four = [{"subject": s, "grade": "A"} for s in ("BAHASA MELAYU", "BAHASA INGGERIS", "MATEMATIK", "SEJARAH")]
        e = evaluate(grades=four)["unikl_miit_foundation_computer"]
        self.assertEqual((e.status, e.missing), (rs.INSUFFICIENT_INFORMATION, (rs.MISSING_ADDITIONAL_SUBJECTS,)))
        weak = [dict(g, grade="D") for g in four] + [{"subject": "PENDIDIKAN MORAL", "grade": "D"}]
        e = evaluate(grades=weak)["unikl_miit_foundation_computer"]
        self.assertEqual(e.status, rs.NOT_ELIGIBLE)
        self.assertIn("Requires minimum 5 credits (currently 0 credits).", e.recommendation["fit_reasons"])

    def test_the_none_grade_sentinel_means_no_mathematics_minimum(self):
        grades = [{"subject": "Bahasa Melayu", "grade": "A"}, {"subject": "Bahasa Inggeris", "grade": "A"},
                  {"subject": "Matematik", "grade": "G"}, {"subject": "Sejarah", "grade": "A"},
                  {"subject": "Fizik", "grade": "A"}, {"subject": "Kimia", "grade": "A"}]
        records = active_documents()
        none_ids = {pid for pid, r in records.items() if r["min_math_grade"] == "NONE"}
        self.assertEqual(len(none_ids), 11)
        evaluations = evaluate(grades=grades, assessment_score=70.0)
        self.assertEqual({pid for pid, e in evaluations.items() if e.status == rs.ELIGIBLE}, none_ids)
        for pid, e in evaluations.items():
            math_reason = any(r.startswith("Matematik must be") for r in e.recommendation["fit_reasons"])
            self.assertEqual(math_reason, pid not in none_ids, pid)
        without_math = [g for g in grades if g["subject"] != "Matematik"]
        for pid, e in evaluate(grades=without_math).items():
            self.assertEqual(rs.MISSING_MATEMATIK in e.missing, pid not in none_ids, pid)

    def test_a_changed_firestore_requirement_changes_the_result(self):
        before = evaluate_scenario("mid_engineering_marine")
        none_id = next(pid for pid, r in active_documents().items() if r["min_math_grade"] == "NONE")
        self.assertEqual(before[none_id].status, rs.ELIGIBLE)
        self.update_doc(none_id, min_math_grade="B")
        after = evaluate_scenario("mid_engineering_marine")
        self.assertEqual(after[none_id].status, rs.NOT_ELIGIBLE)
        self.assertIn("Matematik must be grade B or higher (current: C).", after[none_id].recommendation["fit_reasons"])
        for pid in before:
            if pid != none_id:
                self.assertEqual(as_tuple(after[pid].recommendation), as_tuple(before[pid].recommendation), pid)


class MathematicsTests(FirestoreBackedTestCase):
    MBBS = "unikl_rcmp_foundation_medical_mbbs"
    SCIENCE_TECH = "unikl_midi_foundation_science_tech"

    def test_additional_mathematics_is_never_merged_into_mathematics(self):
        for name in ("ADD MATH", "Add Maths", "ADDMATH", "Additional Mathematics", "MATEMATIK TAMBAHAN",
                     "Add. Math"):
            self.assertEqual(rs.normalize_subject_name(name), "MATEMATIK TAMBAHAN", name)
        for name in ("MATEMATIK", "Mathematics", "Math"):
            self.assertEqual(rs.normalize_subject_name(name), "MATEMATIK", name)
        self.assertEqual(rs.normalize_subject_name("SAINS TAMBAHAN"), "SAINS TAMBAHAN")
        self.assertTrue(rs.is_science_or_technical_subject("SAINS TAMBAHAN"))

    def test_an_additional_mathematics_entry_never_replaces_the_mathematics_grade(self):
        grades = STRONG["grades"] + [{"subject": "ADD MATH", "grade": "G"}]
        self.assertEqual(evaluate(grades=grades)[self.SCIENCE_TECH].status, rs.ELIGIBLE)
        weak_math = [dict(g, grade="D") if g["subject"] == "Matematik" else g for g in STRONG["grades"]]
        e = evaluate(grades=weak_math)[self.SCIENCE_TECH]  # Mathematics D, Additional Mathematics A-
        self.assertEqual(e.status, rs.NOT_ELIGIBLE)
        self.assertIn("Matematik must be grade C or higher (current: D).", e.recommendation["fit_reasons"])

    def test_additional_mathematics_counts_only_where_the_requirement_text_names_it(self):
        records = active_documents()
        alternatives = {pid for pid, r in records.items() if rs.accepts_additional_mathematics(r)}
        self.assertEqual(alternatives, {self.MBBS, "unikl_rcmp_foundation_medical_pharmacy"})
        weak_math = [dict(g, grade="D") if g["subject"] == "Matematik" else g for g in STRONG["grades"]]
        self.assertEqual(evaluate(grades=weak_math)[self.MBBS].status, rs.ELIGIBLE)
        add_math_only = [g for g in STRONG["grades"] if g["subject"] != "Matematik"]
        evaluations = evaluate(grades=add_math_only)
        self.assertEqual(evaluations[self.MBBS].status, rs.ELIGIBLE)
        self.assertEqual((evaluations[self.SCIENCE_TECH].status, evaluations[self.SCIENCE_TECH].missing),
                         (rs.INSUFFICIENT_INFORMATION, (rs.MISSING_MATEMATIK,)))


# --------------------------------------------------------------------- M4-3D1: subject matching and duplicates
SCIENCE_TECH = "unikl_midi_foundation_science_tech"  # 5 credits, Mathematics C, a science credit, BM and BI pass
# Five distinct subjects, exactly four credits (Sejarah D is a pass, not a credit).
FOUR_CREDITS = [{"subject": "Bahasa Melayu", "grade": "A"}, {"subject": "Bahasa Inggeris", "grade": "A"},
                {"subject": "Matematik", "grade": "A"}, {"subject": "Fizik", "grade": "A"},
                {"subject": "Sejarah", "grade": "D"}]
UNRELATED_SUBJECTS = ("KESUSASTERAAN MELAYU", "KESUSASTERAAN MELAYU KOMUNIKATIF", "PENGAJIAN MALAYSIA",
                      "BAHASA MELAYU KOMUNIKASI", "LITERATURE IN ENGLISH", "ENGLISH FOR SCIENCE AND TECHNOLOGY",
                      "KESUSASTERAAN INGGERIS", "SEJARAH ISLAM", "MATEMATIK MODEN", "SAINS TAMBAHAN",
                      "ADDITIONAL SCIENCE", "BAHASA MELAYU 1103")


def with_grade(grades, subject, grade):
    return [dict(g, grade=grade) if g["subject"] == subject else g for g in grades]


def statuses(evaluations):
    return {pid: e.status for pid, e in evaluations.items()}


def results_tuple(evaluations):
    return {pid: (e.status, e.missing, as_tuple(e.recommendation)) for pid, e in evaluations.items()}


class SubjectMatchingAndDuplicateTests(FirestoreBackedTestCase):
    """Findings E1 (substring subject matching) and E2 (duplicate subjects counted as extra credits)."""

    # ----------------------------------------------------------------------------------------- E1: exact names
    def test_kesusasteraan_melayu_never_satisfies_bahasa_melayu(self):
        bm_g = with_grade(STRONG["grades"], "Bahasa Melayu", "G")
        self.assertEqual(set(statuses(evaluate(grades=bm_g)).values()), {rs.NOT_ELIGIBLE})
        for extra in ("Kesusasteraan Melayu", "KESUSASTERAAN MELAYU KOMUNIKATIF", "Pengajian Malaysia",
                      "Bahasa Melayu Komunikasi"):
            for grades in (bm_g + [{"subject": extra, "grade": "A+"}], [{"subject": extra, "grade": "A+"}] + bm_g):
                with self.subTest(extra=extra, first=grades[0]["subject"]):
                    for pid, e in evaluate(grades=grades).items():
                        self.assertEqual(e.status, rs.NOT_ELIGIBLE, pid)
                        self.assertIn("Bahasa Melayu must be grade E or higher (current: G).",
                                      e.recommendation["fit_reasons"])
        self.assertEqual(rs.calculate_program_recommendations(
            STRONG["interests"], bm_g + [{"subject": "Kesusasteraan Melayu", "grade": "A"}], 90.0), [])

    def test_literature_or_english_for_science_never_satisfies_bahasa_inggeris(self):
        bi_g = with_grade(STRONG["grades"], "Bahasa Inggeris", "G")
        for extra in ("Literature in English", "English for Science and Technology", "Kesusasteraan Inggeris"):
            with self.subTest(extra=extra):
                for pid, e in evaluate(grades=bi_g + [{"subject": extra, "grade": "A"}]).items():
                    self.assertEqual(e.status, rs.NOT_ELIGIBLE, pid)
                    self.assertIn("Bahasa Inggeris must be grade E or higher (current: G).",
                                  e.recommendation["fit_reasons"])

    def test_an_unrelated_subject_never_fills_a_missing_compulsory_subject(self):
        no_bm = [g for g in STRONG["grades"] if g["subject"] != "Bahasa Melayu"]
        for pid, e in evaluate(grades=no_bm + [{"subject": "Kesusasteraan Melayu", "grade": "A"}]).items():
            self.assertNotEqual(e.status, rs.ELIGIBLE, pid)
            self.assertIn(rs.MISSING_BAHASA_MELAYU, e.missing)
        no_math = [g for g in STRONG["grades"] if g["subject"] != "Matematik"]
        e = evaluate(grades=no_math + [{"subject": "Matematik Moden", "grade": "A"}])[SCIENCE_TECH]
        self.assertEqual((e.status, e.missing), (rs.INSUFFICIENT_INFORMATION, (rs.MISSING_MATEMATIK,)))

    def test_legitimate_aliases_keep_working(self):
        for canonical, aliases in rs.SUBJECT_ALIASES.items():
            for alias in aliases:
                for variant in (alias, alias.lower(), f"  {alias.title()}  ", alias.replace(" ", "   ")):
                    with self.subTest(variant=variant):
                        self.assertEqual(rs.normalize_subject_name(variant), canonical)
        for name in ("BM", "Bahasa Melayu", "Bahasa Malaysia", "BI", "Bahasa Inggeris", "English", "Mathematics",
                     "Matematik", "Additional Mathematics", "Matematik Tambahan", "Sejarah", "History"):
            self.assertIn(rs.normalize_subject_name(name), rs.SUBJECT_ALIASES)
        renamed = {"Bahasa Melayu": "BM", "Bahasa Inggeris": "English", "Matematik": "Mathematics",
                   "Matematik Tambahan": "Additional Mathematics", "Sejarah": "History"}
        aliased = [dict(g, subject=renamed.get(g["subject"], g["subject"])) for g in STRONG["grades"]]
        upper = [dict(g, subject=g["subject"].upper()) for g in STRONG["grades"]]  # the frontend's fixed rows
        expected = results_tuple(evaluate(**STRONG))
        self.assertEqual(results_tuple(evaluate(STRONG["interests"], aliased, STRONG["assessment_score"])), expected)
        self.assertEqual(results_tuple(evaluate(STRONG["interests"], upper, STRONG["assessment_score"])), expected)

    def test_unrelated_subjects_are_kept_as_their_own_subjects(self):
        for name in UNRELATED_SUBJECTS:
            with self.subTest(name=name):
                self.assertEqual(rs.normalize_subject_name(name), name)
                self.assertNotIn(name, rs.SUBJECT_ALIASES)
        self.assertTrue(rs.is_science_or_technical_subject(rs.normalize_subject_name("Sains Tambahan")))

    # ------------------------------------------------------------------------------------ E2: one grade per subject
    def test_four_credits_plus_a_duplicate_never_become_five(self):
        before = evaluate(grades=FOUR_CREDITS)[SCIENCE_TECH]
        self.assertEqual(before.status, rs.NOT_ELIGIBLE)
        self.assertIn("Requires minimum 5 credits (currently 4 credits).", before.recommendation["fit_reasons"])
        five_credit = {pid for pid, r in active_documents().items() if r["min_spm_credits"] == 5}
        for duplicate in ({"subject": "Mathematics", "grade": "A"}, {"subject": "Fizik", "grade": "A"},
                          {"subject": "  bahasa   melayu ", "grade": "a"}, {"subject": "BM", "grade": "A+"},
                          {"subject": "BI", "grade": "A"}):
            with self.subTest(duplicate=duplicate["subject"]):
                evaluations = evaluate(grades=FOUR_CREDITS + [duplicate])
                e = evaluations[SCIENCE_TECH]
                self.assertEqual(e.status, rs.NOT_ELIGIBLE)
                self.assertIn("Requires minimum 5 credits (currently 4 credits).", e.recommendation["fit_reasons"])
                self.assertFalse(any(evaluations[pid].status == rs.ELIGIBLE for pid in five_credit))

    def test_two_valid_records_of_the_same_subject_count_once(self):
        duplicated = STRONG["grades"] + [{"subject": "Mathematics", "grade": "A"}, {"subject": "FIZIK", "grade": "A"},
                                         {"subject": "History", "grade": "B"}]
        self.assertEqual(len(rs.resolve_results(duplicated)), len(STRONG["grades"]))
        self.assertEqual(results_tuple(evaluate(STRONG["interests"], duplicated, STRONG["assessment_score"])),
                         results_tuple(evaluate(**STRONG)))

    def test_conflicting_grades_resolve_to_the_lowest_and_never_create_eligibility(self):
        others = [g for g in STRONG["grades"] if g["subject"] != "Matematik"]
        for first, second in (("A", "G"), ("G", "A"), ("A+", "D"), ("C", "E"), ("B", "B+")):
            lowest = max(first, second, key=rs.GRADE_ORDER.index)
            conflicting = others + [{"subject": "Matematik", "grade": first}, {"subject": "MATHEMATICS", "grade": second}]
            single = others + [{"subject": "Matematik", "grade": lowest}]
            with self.subTest(grades=(first, second)):
                self.assertEqual(rs.resolve_results(conflicting)["MATEMATIK"], lowest)
                self.assertEqual(results_tuple(evaluate(STRONG["interests"], conflicting, 90.0)),
                                 results_tuple(evaluate(STRONG["interests"], single, 90.0)))
        e = evaluate(grades=others + [{"subject": "Matematik", "grade": "A"}, {"subject": "Matematik", "grade": "G"}])
        self.assertEqual(e[SCIENCE_TECH].status, rs.NOT_ELIGIBLE)
        self.assertIn("Matematik must be grade C or higher (current: G).", e[SCIENCE_TECH].recommendation["fit_reasons"])
        bm_conflict = STRONG["grades"] + [{"subject": "BM", "grade": "G"}]
        self.assertEqual(set(statuses(evaluate(grades=bm_conflict)).values()), {rs.NOT_ELIGIBLE})

    def test_unknown_or_malformed_grades_never_produce_eligibility(self):
        records = active_documents()
        needs_mathematics = {pid for pid, r in records.items()
                             if r["min_math_grade"] != "NONE" and not rs.accepts_additional_mathematics(r)}
        for bad in ("TH", "", " ", "F", "A++", "X", None, 5, ["A"], {"grade": "A"}):
            for order in ("after", "before"):
                entry = {"subject": "Matematik", "grade": bad}
                grades = STRONG["grades"] + [entry] if order == "after" else [entry] + STRONG["grades"]
                with self.subTest(bad=repr(bad), order=order):
                    self.assertNotIn("MATEMATIK", rs.resolve_results(grades))
                    evaluations = evaluate(grades=grades)
                    for pid in needs_mathematics:
                        self.assertEqual((evaluations[pid].status, rs.MISSING_MATEMATIK in evaluations[pid].missing),
                                         (rs.INSUFFICIENT_INFORMATION, True), pid)
        missing_key = STRONG["grades"] + [{"subject": "Matematik"}]
        self.assertEqual(evaluate(grades=missing_key)[SCIENCE_TECH].status, rs.INSUFFICIENT_INFORMATION)
        bm_bad = with_grade(STRONG["grades"], "Bahasa Melayu", "TH")
        for pid, e in evaluate(grades=bm_bad).items():
            self.assertNotEqual(e.status, rs.ELIGIBLE, pid)
            self.assertIn(rs.MISSING_BAHASA_MELAYU, e.missing)

    def test_malformed_entries_never_add_credits(self):
        for extra in ({"subject": "Pendidikan Moral", "grade": "TH"}, {"subject": "", "grade": "A"},
                      {"subject": "   ", "grade": "A"}, {"subject": None, "grade": "A"}, {"subject": 5, "grade": "A"},
                      {"grade": "A"}, "A", None, ["Matematik", "A"]):
            with self.subTest(extra=repr(extra)):
                e = evaluate(grades=FOUR_CREDITS + [extra])[SCIENCE_TECH]
                self.assertEqual(e.status, rs.NOT_ELIGIBLE)
                self.assertIn("Requires minimum 5 credits (currently 4 credits).", e.recommendation["fit_reasons"])

    def test_only_malformed_or_conflict_excluded_results_are_results_required(self):
        for grades in ([{"subject": "Matematik", "grade": "A"}, {"subject": "Matematik", "grade": "TH"}],
                       [{"subject": "", "grade": "A"}, {"subject": "BM", "grade": None}]):
            with self.assertRaises(rs.ResultsRequired):
                rs.calculate_program_recommendations(STRONG["interests"], grades, 90.0)

    # -------------------------------------------------------------------------- strict eligibility and Top 3 intact
    def test_top_three_and_strict_filtering_are_unchanged_by_duplicates_and_adversarial_input(self):
        expected = rs.calculate_program_recommendations(**TOP_INPUTS)
        duplicated = dict(TOP_INPUTS, grades=TOP_INPUTS["grades"] + [dict(g) for g in TOP_INPUTS["grades"]])
        self.assertEqual(rs.calculate_program_recommendations(**duplicated), expected)
        adversarial = [
            with_grade(STRONG["grades"], "Bahasa Melayu", "G") + [{"subject": "Kesusasteraan Melayu", "grade": "A"}],
            FOUR_CREDITS + [{"subject": "Mathematics", "grade": "A"}],
            STRONG["grades"] + [{"subject": "Matematik", "grade": "TH"}],
            STRONG["grades"] + [{"subject": "BM", "grade": "G"}],
        ]
        for grades in adversarial:
            evaluations = evaluate(STRONG["interests"], grades, 90.0)
            recommended = rs.calculate_program_recommendations(STRONG["interests"], grades, 90.0)
            self.assertLessEqual(len(recommended), rs.MAX_RECOMMENDATIONS)
            for rec in recommended:
                self.assertTrue(rec["is_eligible"])
                self.assertEqual(evaluations[rec["program_id"]].status, rs.ELIGIBLE)
            self.assertEqual([rec["program_id"] for rec in recommended], expected_top(evaluations))


# ---------------------------------------------------------------------------------------------------- the route
class StudentStore:
    """users / results / ai_assessments for the route's own reads (strict fake: no write methods)."""

    def __init__(self, documents=None):
        self.collections = {name: FakeCollection({}) for name in ("users", "results", "ai_assessments")}
        for name, data in (documents or {}).items():
            self.collections[name].docs[STUDENT_UID] = data
        self.requested = []

    def collection(self, name):
        self.requested.append(name)
        return self.collections[name]


class RecommendEndpointTests(FirestoreBackedTestCase):
    def setUp(self):
        super().setUp()
        app = FastAPI()
        app.include_router(assessment_routes.router, prefix="/api/assessment")
        self.client = TestClient(app)
        for target, kwargs in (("core.auth.firebase_auth.verify_id_token", {"side_effect": fake_verify_id_token}),
                               ("core.auth._ensure_firebase_app", {})):
            patcher = mock.patch(target, **kwargs)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = mock.patch("routes.assessment.start_assessment_session", new_callable=mock.AsyncMock)
        self.ai = patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch("routes.assessment.academic_profiles.assessment_gate", return_value={"allowed": True, "reason": None})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.store = StudentStore()
        patcher = mock.patch("routes.assessment.initialize_firebase", return_value=self.store)
        self.route_firestore = patcher.start()
        self.addCleanup(patcher.stop)
        self.payload = {"interests": STRONG["interests"], "grades": STRONG["grades"],
                        "assessmentScore": STRONG["assessment_score"]}

    def post(self, payload=None):
        return self.client.post(RECOMMEND_URL, json=self.payload if payload is None else payload,
                                headers=bearer("student-token"))

    def assert_state(self, response, state, count=0, missing=()):
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(list(body), RESPONSE_KEYS)
        self.assertEqual((body["status"], body["userId"]), ("success", STUDENT_UID))
        self.assertEqual(body["recommendation_state"], state)
        self.assertEqual(body["total_recommendations"], count)
        self.assertEqual(len(body["recommendations"]), count)
        self.assertEqual(body["max_recommendations"], 3)
        self.assertEqual(body["missing_results"], list(missing))
        self.assertEqual(body["message"], assessment_routes.STATE_MESSAGES[state])
        self.assertIn("do not guarantee admission", body["notice"])
        self.ai.assert_not_awaited()
        return body

    def test_matches_keep_the_existing_response_fields_and_add_the_state(self):
        body = self.assert_state(self.post(), "MATCHES_FOUND", count=3)
        self.assertEqual(list(body)[:5], OLD_RESPONSE_KEYS)
        self.assertEqual(body["declared_interests"], STRONG["interests"])
        self.assertEqual([r["program_id"] for r in body["recommendations"]],
                         ["unikl_miit_diploma_it", "unikl_miit_diploma_networking", "unikl_miit_foundation_computer"])
        for rec in body["recommendations"]:
            self.assertEqual(list(rec), BASELINE["strong_science_computing"]["keys"])
            self.assertEqual(as_tuple(rec), BASELINE["strong_science_computing"]["results"][rec["program_id"]])
            self.assertTrue(rec["is_eligible"])
            self.assertFalse(any("guarantee" in reason.lower() for reason in rec["fit_reasons"]))
        self.route_firestore.assert_not_called()

    def test_no_eligible_programme_is_a_successful_empty_state(self):
        inputs = BASELINE["weak_health"]["inputs"]
        self.assert_state(self.post({"interests": inputs["interests"], "grades": inputs["grades"],
                                     "assessmentScore": inputs["assessment_score"]}), "NO_ELIGIBLE_PROGRAMMES")

    def test_missing_results_are_reported_and_never_recommended(self):
        self.assert_state(self.post(dict(self.payload, grades=NO_BM)), "RESULTS_INCOMPLETE",
                          missing=["BAHASA_MELAYU"])
        self.assert_state(self.post(dict(self.payload, grades=[{"subject": "Matematik", "grade": "TH"}])),
                          "RESULTS_REQUIRED")

    def test_false_eligibility_inputs_are_not_recommended_through_the_endpoint(self):
        """M4-3D1: E1 (unrelated subject) and E2 (conflicting duplicate) through the real route."""
        bm_g = with_grade(STRONG["grades"], "Bahasa Melayu", "G")
        self.assert_state(self.post(dict(self.payload, grades=bm_g + [{"subject": "Kesusasteraan Melayu",
                                                                         "grade": "A"}])), "NO_ELIGIBLE_PROGRAMMES")
        self.assert_state(self.post(dict(self.payload, grades=STRONG["grades"] + [{"subject": "BM", "grade": "G"}])),
                          "NO_ELIGIBLE_PROGRAMMES")

    def test_stored_results_are_used_and_a_missing_results_document_is_results_required(self):
        self.store.collections["users"].docs[STUDENT_UID] = {"chosenInterests": STRONG["interests"]}
        self.store.collections["ai_assessments"].docs[STUDENT_UID] = {"answers": [{"isCorrect": True}] * 9
                                                                      + [{"isCorrect": False}]}
        body = self.assert_state(self.post({}), "RESULTS_REQUIRED")
        self.assertEqual(body["declared_interests"], STRONG["interests"])
        self.assertEqual(self.store.requested, ["users", "results", "ai_assessments"])
        for name in ("users", "results", "ai_assessments"):
            self.assertEqual(self.store.collections[name].calls, [("document", STUDENT_UID), ("get", STUDENT_UID)])

        self.store.collections["results"].docs[STUDENT_UID] = {"results": STRONG["grades"]}
        body = self.assert_state(self.post({}), "MATCHES_FOUND", count=3)
        self.assertEqual([as_tuple(r) for r in body["recommendations"]],
                         [BASELINE["strong_science_computing"]["results"][r["program_id"]]
                          for r in body["recommendations"]])

    def test_malformed_stored_records_are_missing_data_not_failures(self):
        for results in ("A", None, [1, "x"], {"subject": "Matematik"}):
            with self.subTest(results=results):
                self.store.collections["results"].docs[STUDENT_UID] = {"results": results}
                self.store.collections["users"].docs[STUDENT_UID] = {"chosenInterests": "Computing"}
                self.store.collections["ai_assessments"].docs[STUDENT_UID] = {"answers": ["x", 3]}
                self.assert_state(self.post({}), "RESULTS_REQUIRED")

    def test_student_record_read_failures_are_503_and_never_missing_results(self):
        patcher = mock.patch("routes.assessment.calculate_program_recommendations")
        calculate_spy = patcher.start()
        self.addCleanup(patcher.stop)
        failures = {
            "initialisation": lambda: setattr(self.route_firestore, "side_effect", RuntimeError(SECRET)),
            "users": lambda: setattr(self.store.collections["users"], "get_error",
                                     google_exceptions.ServiceUnavailable(SECRET)),
            "results": lambda: setattr(self.store.collections["results"], "get_error",
                                       google_exceptions.DeadlineExceeded(SECRET)),
            "ai_assessments": lambda: setattr(self.store.collections["ai_assessments"], "get_error",
                                              google_exceptions.PermissionDenied(SECRET)),
        }
        payloads = {"initialisation": {}, "users": dict(self.payload, interests=[]),
                    "results": dict(self.payload, grades=[]), "ai_assessments": dict(self.payload, assessmentScore=None)}
        for name, fail in failures.items():
            with self.subTest(failure=name):
                self.route_firestore.side_effect = None
                for collection in self.store.collections.values():
                    collection.get_error = None
                fail()
                with self.assertLogs("assessment_route", level="ERROR") as logs:
                    response = self.post(payloads[name])
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["detail"]["code"], "STUDENT_RECORDS_UNAVAILABLE")
                self.assertNotIn(SECRET, response.text)
                self.assertNotIn(SECRET, "\n".join(logs.output))
                self.assertNotIn("recommendations\":", response.text)
        calculate_spy.assert_not_called()
        self.ai.assert_not_awaited()

    def assert_unavailable(self, response):
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": {
            "code": "RECOMMENDATIONS_UNAVAILABLE",
            "message": "Programme information is temporarily unavailable, so recommendations cannot be calculated. "
                       "Please try again later."}})
        self.assertNotIn(SECRET, response.text)
        self.assertNotIn("recommendations\":", response.text)
        self.ai.assert_not_awaited()

    def test_programme_firestore_failure_is_still_503_without_any_recommendation(self):
        self.db.programs.stream_error = google_exceptions.ServiceUnavailable(f"down {SECRET}")
        for payload in (self.payload, dict(self.payload, grades=[])):
            with self.assertLogs("assessment_route", level="ERROR") as logs:
                self.assert_unavailable(self.post(payload))
            self.assertNotIn(SECRET, "\n".join(logs.output))

    def test_empty_catalogue_is_503(self):
        self.db.programs.docs.clear()
        with self.assertLogs("assessment_route", level="ERROR"):
            self.assert_unavailable(self.post())

    def test_other_failures_keep_the_existing_500(self):
        with mock.patch("services.recommendation_service.evaluate_interest_match", side_effect=RuntimeError(SECRET)):
            with self.assertLogs("assessment_route", level="ERROR") as logs:
                response = self.post()
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json(), {"detail": "Failed to generate recommendations. Please try again later."})
        self.assertNotIn(SECRET, "\n".join(logs.output))


# -------------------------------------------------------------------------------------------------- source checks
class SourceTests(unittest.TestCase):
    def code(self, path):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                    and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
        return ast.unparse(tree)

    def test_no_runtime_json_cache_or_direct_firebase_access(self):
        code = self.code(BACKEND_DIR / "services" / "recommendation_service.py")
        self.assertIn("from services import program_repository", code)
        for forbidden in ("unikl_foundation_testplan", "json", "open(", "assets", "chroma", "firebase_admin",
                          "initialize_firebase", "lru_cache", "cache", "collection(", "Path("):
            self.assertFalse(forbidden in code, f"recommendation_service.py contains {forbidden!r}")

    def test_the_scoring_rules_and_weights_are_unchanged(self):
        code = self.code(BACKEND_DIR / "services" / "recommendation_service.py")
        for fragment in ("final_pct = round(0.35 * acad_score + 0.35 * interest_score + 0.3 * adjusted_assessment)",
                         "final_pct = max(50, min(98, final_pct))",
                         "if bm_min and bm_min != 'NONE':", "if math_min and math_min != 'NONE':",
                         "if bi_min and bi_min != 'NONE':", "MAX_RECOMMENDATIONS = 3",
                         "return eligible[:MAX_RECOMMENDATIONS]"):
            self.assertIn(fragment, code)
        self.assertNotIn("Default baseline eligibility assumed", code)

    def test_the_route_never_swallows_student_record_read_failures(self):
        code = self.code(BACKEND_DIR / "routes" / "assessment.py")
        self.assertNotIn("auto-fetch fallback", code)
        self.assertNotIn("logger.warning(f", code)
        self.assertIn("raise StudentRecordsUnavailable(type(exc).__name__) from None", code)


if __name__ == "__main__":
    unittest.main()
