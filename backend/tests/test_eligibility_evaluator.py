# backend/tests/test_eligibility_evaluator.py
"""
Milestone M4-3D3C: the deterministic eligibility evaluator (services/eligibility_evaluator.py).

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: pure tests. No Firebase, network, emulator or AI provider is used; the isolation guards are active. The
programme rules are the M4-3D3B schema FIXTURES (illustrative or provisional transcriptions, not approved runtime
programme records): passing them does not establish that any programme's real eligibility is correct.
"""
import ast
import copy
import itertools
import json
import random
import sys
import time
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
from services import subject_catalogue as sc  # noqa: E402

FIXTURES = {f["fixture_id"]: f for f in json.loads(
    (BACKEND_DIR / "tests" / "fixtures" / "eligibility_schema_fixtures.json").read_text(encoding="utf-8"))["fixtures"]}
MODULE_FILE = BACKEND_DIR / "services" / "eligibility_evaluator.py"
POLICY_PASS = [("Bahasa Melayu", "E"), ("Sejarah", "E")]
SEJARAH_PASS = [("Sejarah", "E")]          # for profiles that list Bahasa Melayu themselves


def rules(fixture_id):
    return copy.deepcopy(FIXTURES[fixture_id]["eligibility"])


def student(results, complete=True, year=2023, qualification="SPM"):
    return {"qualification": qualification, "exam_year": year, "profile_complete": complete,
            "results": [{"subject": s, "grade": g} if g is not None else {"subject": s} for s, g in results]}


def evaluate(fixture_or_rules, results, **kwargs):
    data = rules(fixture_or_rules) if isinstance(fixture_or_rules, str) else fixture_or_rules
    return ev.evaluate_programme(data, student(results, **kwargs))


def group(gid, subjects, grade="C", count=1, exclusive=True):
    return {"id": gid, "subjects": subjects, "min_grade": grade, "count": count, "exclusive": exclusive}


def custom(requirements, min_credits=None, conditions=(), status="provisional", **pathway_fields):
    data = rules("A01-MIN-CREDITS")
    pathway = data["pathways"][0]
    pathway["requirements"] = requirements
    pathway["conditions"] = list(conditions)
    pathway.pop("min_credits")
    if min_credits:
        pathway["min_credits"] = min_credits
    pathway.update(pathway_fields)
    data["verification"]["status"] = status
    assert es.validate_eligibility(data) == [], es.validate_eligibility(data)
    return data


def provisional(fixture_id):
    """A fixture with its unresolved entries removed, ONLY to exercise claims in tests (never a programme decision)."""
    data = rules(fixture_id)
    data.pop("unresolved", None)
    data["verification"]["status"] = "provisional"
    assert es.validate_eligibility(data) == []
    return data


class OutcomeCase(unittest.TestCase):
    def assert_outcome(self, result, outcome, claim=None, academic=None):
        self.assertEqual(result["outcome"], outcome, json.dumps(result["reasons"]))
        self.assertEqual(result["positive_claim"], claim)
        if academic:
            self.assertEqual(result["academic_outcome"], academic)
        if claim is None:
            self.assertNotIn(result["outcome"], ev.MATCH_OUTCOMES)

    def codes(self, result):
        return [r["code"] for r in result["reasons"]]


# ----------------------------------------------------------------------------------------- programme patterns
class CreditCountTests(OutcomeCase):
    def test_a01_credit_boundaries(self):
        three = POLICY_PASS + [("Ekonomi", "C"), ("Geografi", "C+"), ("Perniagaan", "A")]
        result = evaluate("A01-MIN-CREDITS", three)
        self.assert_outcome(result, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional", ev.MET)
        self.assertEqual(result["pathways"][0]["min_credits"], {"required": 3, "achieved": 3, "met": True})
        self.assertIn("RULES_PROVISIONAL", self.codes(result))
        self.assertIn("INTAKE_UNCONFIRMED", self.codes(result))
        two = POLICY_PASS + [("Ekonomi", "C"), ("Geografi", "D"), ("Perniagaan", "A")]
        result = evaluate("A01-MIN-CREDITS", two)
        self.assert_outcome(result, ev.ACADEMIC_REQUIREMENTS_NOT_MET, None, ev.NOT_MET)
        self.assertEqual(result["pathways"][0]["unmet"], ["min_credits"])

    def test_policy_subjects_count_as_credits_too(self):
        result = evaluate("A01-MIN-CREDITS", [("BM", "C"), ("Sejarah", "B"), ("Ekonomi", "A")])
        self.assert_outcome(result, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")

    def test_b50_five_credit_boundary(self):
        five = POLICY_PASS + [(s, "C") for s in ("Ekonomi", "Geografi", "Perniagaan", "Fizik", "Kimia")]
        self.assert_outcome(evaluate("B50-FIVE-CREDITS", five), ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        self.assert_outcome(evaluate("B50-FIVE-CREDITS", five[:-1]), ev.ACADEMIC_REQUIREMENTS_NOT_MET)

    def test_duplicate_aliases_never_add_credits(self):
        result = evaluate("A01-MIN-CREDITS", POLICY_PASS + [("Physics", "A"), ("Fizik", "A"), ("4531", "A"),
                                                            ("Chemistry", "A")])
        self.assertEqual(result["student"]["credit_count"], 2)
        self.assert_outcome(result, ev.ACADEMIC_REQUIREMENTS_NOT_MET)

    def test_failed_bm_or_sejarah_blocks_eligibility_despite_credits(self):
        credits = [(s, "A") for s in ("Ekonomi", "Geografi", "Perniagaan", "Fizik", "Kimia")]
        for failing in (("Bahasa Melayu", "G"), ("Sejarah", "G"), ("Bahasa Melayu", "TH")):
            with self.subTest(failing=failing):
                other = [p for p in POLICY_PASS if p[0] != failing[0]]
                result = evaluate("B50-FIVE-CREDITS", credits + other + [failing])
                self.assert_outcome(result, ev.ACADEMIC_REQUIREMENTS_NOT_MET)
                self.assertEqual(result["general_policy"]["outcome"], ev.NOT_MET)
                self.assertIn("GENERAL_POLICY_NOT_MET", self.codes(result))

    def test_missing_bm_or_sejarah_is_distinguished_from_failure(self):
        credits = [(s, "A") for s in ("Ekonomi", "Geografi", "Perniagaan", "Fizik", "Kimia")]
        not_taken = evaluate("B50-FIVE-CREDITS", credits + [("Sejarah", "C")])
        self.assert_outcome(not_taken, ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        not_entered = evaluate("B50-FIVE-CREDITS", credits + [("Sejarah", "C")], complete=False)
        self.assert_outcome(not_entered, ev.INSUFFICIENT_STUDENT_INFORMATION)
        self.assertIn("PROFILE_INCOMPLETE", self.codes(not_entered))
        no_grade = evaluate("B50-FIVE-CREDITS", credits + [("Sejarah", "C"), ("BM", None)])
        self.assert_outcome(no_grade, ev.INSUFFICIENT_STUDENT_INFORMATION)
        self.assertEqual(no_grade["general_policy"]["outcome"], ev.INSUFFICIENT)
        invalid = evaluate("B50-FIVE-CREDITS", credits + [("Sejarah", "C"), ("BM", "X")])
        self.assert_outcome(invalid, ev.INVALID_STUDENT_INFORMATION)


class ScienceGroupTests(OutcomeCase):
    def test_a511_two_distinct_science_credits_but_rules_incomplete(self):
        base = POLICY_PASS + [("English", "E"), ("Mathematics", "B"), ("Ekonomi", "C"), ("Geografi", "C")]
        two = evaluate("A511-TWO-SCIENCES", base + [("Physics", "B"), ("Chemistry", "C")])
        self.assert_outcome(two, ev.REQUIREMENTS_INCOMPLETE, None, ev.MET)
        self.assertIn("A511-SCIENCE-LIST", two["reasons"][0]["refs"]["unresolved"])
        one = evaluate("A511-TWO-SCIENCES", base + [("Physics", "B"), ("Chemistry", "D")])
        self.assert_outcome(one, ev.REQUIREMENTS_INCOMPLETE, None, ev.NOT_MET)
        science = next(r for r in one["pathways"][0]["requirements"] if r["id"] == "A511-SCIENCE")
        self.assertEqual((science["met"], [s["subject_id"] for s in science["subjects"]]), (False, ["FIZIK"]))

    def test_d50_d51_identical_rules_and_outcomes(self):
        profile = POLICY_PASS[1:] + [("BM", "B"), ("English", "C"), ("Mathematics", "B"), ("Physics", "B"),
                                     ("Chemistry", "A"), ("Biology", "B+")]
        mbbs, pharmacy = evaluate("D50-D51-MEDICAL", profile), evaluate("D50-D51-MEDICAL", profile)
        self.assertEqual(mbbs, pharmacy)
        self.assertEqual(FIXTURES["D50-D51-MEDICAL"]["programme_codes"], ["D50", "D51"])
        self.assert_outcome(mbbs, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        allocation = {a["group_id"]: a["subject_id"] for a in mbbs["pathways"][0]["allocation"]}
        self.assertEqual(allocation["MED-OTHER"], "BAHASA_MELAYU", "BM credit overlaps independently with 'other'")
        self.assertEqual(mbbs["pathways"][0]["min_at_grade"], [{"min_grade": "B", "required": 5, "achieved": 5, "met": True}])

    def test_d50_grade_boundaries_and_substitution(self):
        base = POLICY_PASS[1:] + [("BM", "B"), ("English", "C"), ("Physics", "B"), ("Chemistry", "B"), ("Biology", "B")]
        cases = [([("Mathematics", "B")], ev.PROVISIONAL_ACADEMIC_MATCH),
                 ([("Mathematics", "D"), ("Additional Mathematics", "B")], ev.PROVISIONAL_ACADEMIC_MATCH),
                 ([("Mathematics", "B"), ("Additional Mathematics", "B")], ev.PROVISIONAL_ACADEMIC_MATCH),
                 ([("Mathematics", "C+")], ev.ACADEMIC_REQUIREMENTS_NOT_MET)]
        for extra, outcome in cases:
            with self.subTest(extra=extra):
                self.assertEqual(evaluate("D50-D51-MEDICAL", base + extra)["outcome"], outcome)
        c_plus = [(s, "C+" if s == "Physics" else g) for s, g in base] + [("Mathematics", "A")]
        self.assertEqual(evaluate("D50-D51-MEDICAL", c_plus)["outcome"], ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        bm_pass = [(s, "D" if s == "BM" else g) for s, g in base] + [("Mathematics", "A"), ("Ekonomi", "A")]
        result = evaluate("D50-D51-MEDICAL", bm_pass)
        self.assertEqual((result["outcome"], result["pathways"][0]["unmet"]),
                         (ev.ACADEMIC_REQUIREMENTS_NOT_MET, ["MED-BM"]))

    def test_d01_compulsory_subjects_and_five_credits(self):
        base = SEJARAH_PASS + [("BM", "C"), ("English", "C"), ("Mathematics", "C"), ("Kimia", "C")]
        met = evaluate("D01-COMPULSORY", base + [("Ekonomi", "C")])
        self.assert_outcome(met, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        self.assertEqual(met["pathways"][0]["min_credits"]["achieved"], 5, "compulsory subjects also count")
        self.assert_outcome(evaluate("D01-COMPULSORY", base), ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        no_maths = [(s, "D" if s == "Mathematics" else g) for s, g in base] + [("Ekonomi", "A"), ("Geografi", "A")]
        self.assertEqual(evaluate("D01-COMPULSORY", no_maths)["pathways"][0]["unmet"], ["D01-MATH"])

    def test_d01_general_science_candidate_requires_review(self):
        profile = SEJARAH_PASS + [("BM", "C"), ("English", "C"), ("Mathematics", "C"), ("Sains", "A"), ("Ekonomi", "C")]
        result = evaluate("D01-COMPULSORY", profile)
        self.assert_outcome(result, ev.REVIEW_REQUIRED, None, ev.REVIEW)
        self.assertIn("REVIEW_UNMAPPED_REFERENCE", self.codes(result))

    def test_d06_t05_language_and_restricted_science(self):
        base = POLICY_PASS[1:] + [("Mathematics", "C"), ("Biology", "C"), ("Ekonomi", "C"), ("Geografi", "C")]
        bm_credit = evaluate("D06-T05-HEALTH", base + [("BM", "C"), ("English", "E")])
        self.assert_outcome(bm_credit, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        english_credit = evaluate("D06-T05-HEALTH", base + [("BM", "E"), ("English", "B")])
        self.assert_outcome(english_credit, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        neither = evaluate("D06-T05-HEALTH", base + [("BM", "D"), ("English", "D"), ("Perniagaan", "A")])
        self.assertEqual((neither["outcome"], neither["pathways"][0]["unmet"]),
                         (ev.ACADEMIC_REQUIREMENTS_NOT_MET, ["HEALTH-LANGUAGE"]))
        english_fail = evaluate("D06-T05-HEALTH", base + [("BM", "A"), ("English", "G"), ("Perniagaan", "A")])
        self.assertIn("HEALTH-ENGLISH-PASS", english_fail["pathways"][0]["unmet"])
        wrong_science = [(s, g) for s, g in base if s != "Biology"] + [("BM", "C"), ("English", "C"),
                                                                       ("Sains Sukan", "A"), ("Sains Komputer", "A")]
        result = evaluate("D06-T05-HEALTH", wrong_science)
        self.assertEqual((result["outcome"], result["pathways"][0]["unmet"]),
                         (ev.ACADEMIC_REQUIREMENTS_NOT_MET, ["HEALTH-SCIENCE"]))


class T07AlternativeTests(OutcomeCase):
    BASE = SEJARAH_PASS + [("BM", "C"), ("Mathematics", "C"), ("English", "E"), ("Ekonomi", "C"), ("Geografi", "C")]

    def t07(self, science, **kwargs):
        return evaluate("T07-SCIENCE-ALTERNATIVES", self.BASE + science, **kwargs)

    def test_each_science_alternative(self):
        for science, alternative in (([("Biology", "C")], 0), ([("Chemistry", "B")], 0),
                                     ([("Physics", "C"), ("Biology", "E")], 1), ([("Sains", "C")], 2),
                                     ([("Science", "A")], 2)):
            with self.subTest(science=science):
                result = self.t07(science)
                self.assert_outcome(result, ev.CONDITIONAL_ACADEMIC_MATCH, "provisional", ev.MET_CONDITIONAL)
                item = next(r for r in result["pathways"][0]["requirements"] if r["id"] == "T07-SCIENCE")
                self.assertEqual(item["alternative"], alternative)

    def test_physics_with_failed_or_missing_biology(self):
        self.assert_outcome(self.t07([("Physics", "C"), ("Biology", "G")]), ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        missing = self.t07([("Physics", "C"), ("Biology", None)])
        self.assert_outcome(missing, ev.INSUFFICIENT_STUDENT_INFORMATION, None, ev.INSUFFICIENT)
        self.assertIn("MISSING_GRADE", self.codes(missing))
        absent = self.t07([("Physics", "C"), ("Biology", "TH")])
        self.assert_outcome(absent, ev.ACADEMIC_REQUIREMENTS_NOT_MET, None, ev.NOT_MET)

    def test_applied_science_and_general_science_are_never_counted_automatically(self):
        applied = self.t07([("Applied Science", "A")])
        self.assert_outcome(applied, ev.REVIEW_REQUIRED, None, ev.REVIEW)
        self.assertIn("REVIEW_HISTORICAL_SUBJECT", self.codes(applied))
        general = self.t07([("General Science", "A")])
        self.assert_outcome(general, ev.INVALID_STUDENT_INFORMATION, None, ev.INVALID)
        self.assertEqual(general["student"]["issues"][-1]["code"], sc.UNAPPROVED_ALIAS)
        confirmed = self.t07([("1511 General Science", "A")])
        self.assert_outcome(confirmed, ev.CONDITIONAL_ACADEMIC_MATCH, "provisional")

    def test_unused_historical_reference_does_not_block_an_established_pathway(self):
        result = self.t07([("Biology", "A"), ("Applied Science", "A")])
        self.assert_outcome(result, ev.CONDITIONAL_ACADEMIC_MATCH, "provisional")

    def test_medical_clearance_is_a_separate_condition(self):
        result = self.t07([("Biology", "A")])
        self.assertEqual((result["conditional"], [c["kind"] for c in result["conditions"]]), (True, ["medical"]))
        self.assertIn("CONDITIONS_APPLY", self.codes(result))
        self.assertEqual(ev.prepare_student(dict(student([]), medically_fit=True)).status, ev.STUDENT_INVALID_INPUT,
                         "no medical information is accepted")


class MimetTests(OutcomeCase):
    PROFILE = SEJARAH_PASS + [("BM", "C"), ("English", "E"), ("Physics", "C"), ("Ekonomi", "C"), ("Geografi", "C")]

    def test_r04_academic_met_but_rules_incomplete_and_conditional(self):
        result = evaluate("R04-MIMET-COLOUR", self.PROFILE + [("Mathematics", "C")])
        self.assert_outcome(result, ev.REQUIREMENTS_INCOMPLETE, None, ev.MET_CONDITIONAL)
        self.assertEqual([c["kind"] for c in result["conditions"]], ["colour_vision"])

    def test_r03_bridging_alternative_never_becomes_an_established_claim(self):
        result = evaluate("R03-BRIDGING", self.PROFILE + [("Mathematics", "E")])
        self.assert_outcome(result, ev.REQUIREMENTS_INCOMPLETE, None, ev.MET_CONDITIONAL)
        self.assertEqual(result["selected_pathway"], "R03-BRIDGING")
        self.assertIsNotNone(result["bridging"])
        self.assertIn("R03-BRIDGING-WORDING", result["reasons"][0]["refs"]["unresolved"])

    def test_bridging_and_conditions_with_test_only_provisional_rules(self):
        data = provisional("R03-BRIDGING")
        bridging = ev.evaluate_programme(data, student(self.PROFILE + [("Mathematics", "E")]))
        self.assert_outcome(bridging, ev.CONDITIONAL_ACADEMIC_MATCH, "provisional")
        self.assertEqual((bridging["selected_pathway"], bridging["conditional"]), ("R03-BRIDGING", True))
        self.assertIn("BRIDGING_REQUIRED", self.codes(bridging))
        standard = ev.evaluate_programme(data, student(self.PROFILE + [("Mathematics", "C")]))
        self.assertEqual((standard["selected_pathway"], standard["bridging"]), ("R03-SPM", None),
                         "the pathway without bridging is preferred")


class NursingTests(OutcomeCase):
    BASE = POLICY_PASS[1:] + [("BM", "C"), ("English", "E"), ("Ekonomi", "C"), ("Geografi", "C")]

    def test_nursing_requirements_and_substitution(self):
        for fixture_id in ("T101-NURSING", "D05-NURSING"):
            with self.subTest(fixture=fixture_id):
                met = evaluate(fixture_id, self.BASE + [("Mathematics", "C"), ("Biology", "C")])
                self.assert_outcome(met, ev.CONDITIONAL_ACADEMIC_MATCH, "provisional", ev.MET_CONDITIONAL)
                self.assertIn("medical", [c["kind"] for c in met["conditions"]])
                substituted = evaluate(fixture_id, self.BASE + [("Mathematics", "D"), ("Add Maths", "C"), ("Biology", "C")])
                self.assertEqual(substituted["outcome"], ev.CONDITIONAL_ACADEMIC_MATCH)
                no_sejarah = [(s, g) for s, g in self.BASE if s != "Sejarah"] + [("Mathematics", "C"), ("Biology", "C")]
                self.assertEqual(evaluate(fixture_id, no_sejarah)["general_policy"]["outcome"], ev.NOT_MET)
                english_fail = [(s, "G" if s == "English" else g) for s, g in self.BASE] + [("Mathematics", "C"),
                                                                                             ("Biology", "C")]
                self.assertEqual(evaluate(fixture_id, english_fail)["outcome"], ev.ACADEMIC_REQUIREMENTS_NOT_MET)
                four = [(s, g) for s, g in self.BASE if s != "Geografi"] + [("Mathematics", "C"), ("Biology", "C")]
                self.assertEqual(evaluate(fixture_id, four)["outcome"], ev.ACADEMIC_REQUIREMENTS_NOT_MET)

    def test_programme_specific_science_lists_differ(self):
        sains = self.BASE + [("Mathematics", "C"), ("Sains", "B")]
        self.assertEqual(evaluate("D05-NURSING", sains)["outcome"], ev.CONDITIONAL_ACADEMIC_MATCH)
        self.assertEqual(evaluate("T101-NURSING", sains)["outcome"], ev.REVIEW_REQUIRED, "General Science unmapped")
        tambahan = self.BASE + [("Mathematics", "C"), ("Additional Science", "B")]
        self.assertEqual(evaluate("T101-NURSING", tambahan)["outcome"], ev.CONDITIONAL_ACADEMIC_MATCH)
        self.assertEqual(evaluate("D05-NURSING", tambahan)["outcome"], ev.ACADEMIC_REQUIREMENTS_NOT_MET)


class RuleStateTests(OutcomeCase):
    STRONG = SEJARAH_PASS + [(s, "A") for s in ("BM", "English", "Mathematics", "Ekonomi", "Geografi", "Fizik")]

    def test_u50_published_minimum_evaluated_but_no_claim(self):
        result = evaluate("U50-UNRESOLVED", self.STRONG)
        self.assert_outcome(result, ev.REQUIREMENTS_INCOMPLETE, None, ev.MET)
        self.assertEqual(result["pathways"][0]["min_credits"]["met"], True)

    def test_verification_and_applicability_combinations(self):
        cases = [("verified", {"status": "confirmed", "intakes": ["2027-JUL"]}, ev.VERIFIED_ACADEMIC_MATCH, "verified"),
                 ("verified", {"status": "unconfirmed"}, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional"),
                 ("provisional", {"status": "confirmed", "intakes": ["2027-JUL"]}, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional"),
                 ("provisional", {"status": "unconfirmed"}, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")]
        for status, applicability, outcome, claim in cases:
            with self.subTest(status=status, applicability=applicability["status"]):
                data = rules("A01-MIN-CREDITS")
                data["verification"]["status"] = status
                data["applicability"] = applicability
                self.assert_outcome(ev.evaluate_programme(data, student(self.STRONG)), outcome, claim)

    def test_incomplete_conflicting_unverified_missing_and_invalid_rules_never_claim(self):
        conflict = rules("A01-MIN-CREDITS")
        conflict["verification"]["status"] = "source_conflict"
        conflict["unresolved"] = [{"id": "C", "kind": "source_conflict", "text": "Sources differ"}]
        unverified = rules("A01-MIN-CREDITS")
        unverified["verification"]["status"] = "unverified"
        bad_version = dict(rules("A01-MIN-CREDITS"), schema_version=2)
        no_policy = rules("A01-MIN-CREDITS")
        del no_policy["general_policy"]
        other_policy = rules("A01-MIN-CREDITS")
        other_policy["general_policy"]["version"] = 2
        cases = {"conflict": (conflict, ev.REQUIREMENTS_CONFLICT, "RULES_CONFLICT"),
                 "unverified": (unverified, ev.REQUIREMENTS_UNVERIFIED, "RULES_UNVERIFIED"),
                 "missing": (None, ev.REQUIREMENTS_UNVERIFIED, "RULES_MISSING"),
                 "empty": ({}, ev.REQUIREMENTS_UNVERIFIED, "RULES_INVALID"),
                 "unsupported version": (bad_version, ev.REQUIREMENTS_UNVERIFIED, "RULES_INVALID"),
                 "policy omitted": (no_policy, ev.REQUIREMENTS_UNVERIFIED, "RULES_INVALID"),
                 "policy version bypass": (other_policy, ev.REQUIREMENTS_UNVERIFIED, "RULES_INVALID"),
                 "incomplete": (rules("U50-UNRESOLVED"), ev.REQUIREMENTS_INCOMPLETE, "RULES_INCOMPLETE")}
        for name, (data, outcome, code) in cases.items():
            with self.subTest(case=name):
                result = ev.evaluate_programme(data, student(self.STRONG))
                self.assert_outcome(result, outcome)
                self.assertEqual(result["reasons"][0]["code"], code)
        invalid = ev.evaluate_programme(bad_version, student(self.STRONG))
        self.assertEqual((invalid["academic_outcome"], invalid["pathways"]), (ev.NOT_EVALUATED, []))
        self.assertTrue(invalid["rules"]["validation_errors"])

    def test_unavailable_general_policy_fails_closed(self):
        with mock.patch.object(es, "load_general_policy", side_effect=es.EligibilitySchemaError("missing")):
            result = ev.evaluate_programme(rules("A01-MIN-CREDITS"), student(self.STRONG))
        self.assert_outcome(result, ev.REQUIREMENTS_UNVERIFIED)
        self.assertEqual(result["reasons"][0]["code"], "GENERAL_POLICY_UNAVAILABLE")

    def test_the_policy_cannot_be_supplied_by_the_caller(self):
        self.assertEqual(list(ev.evaluate_programme.__code__.co_varnames[:2]), ["eligibility", "student"])
        self.assertEqual(ev.evaluate_programme.__code__.co_argcount, 2)

    def test_a_programme_without_an_spm_pathway(self):
        result = evaluate("NON-SPM-ONLY", self.STRONG)
        self.assert_outcome(result, ev.PATHWAY_UNSUPPORTED, None, ev.NOT_EVALUATED)
        self.assertEqual([r["qualification"] for r in result["other_routes"]], ["DIPLOMA"])


class QualificationScopeTests(OutcomeCase):
    def test_unsupported_qualifications_and_years_are_not_failures(self):
        for raw, code in ((student([], qualification="SVM"), "QUALIFICATION_UNSUPPORTED"),
                          (student([], qualification="STPM"), "QUALIFICATION_UNSUPPORTED"),
                          ({"qualification": "SKM"}, "QUALIFICATION_UNSUPPORTED"),
                          (student(RuleStateTests.STRONG, year=2020), "EXAM_YEAR_UNSUPPORTED"),
                          (student(RuleStateTests.STRONG, year=2015), "EXAM_YEAR_UNSUPPORTED")):
            with self.subTest(raw=raw.get("qualification"), year=raw.get("exam_year")):
                result = ev.evaluate_programme(rules("A01-MIN-CREDITS"), raw)
                self.assert_outcome(result, ev.QUALIFICATION_UNSUPPORTED, None, ev.NOT_EVALUATED)
                self.assertEqual(result["reasons"][0]["code"], code)

    def test_missing_and_malformed_student_input(self):
        missing = [{"exam_year": 2023, "results": [], "profile_complete": True},
                   {"qualification": "SPM", "results": [], "profile_complete": True},
                   {"qualification": "  ", "exam_year": 2023}]
        for raw in missing:
            with self.subTest(raw=raw):
                self.assert_outcome(ev.evaluate_programme(rules("A01-MIN-CREDITS"), raw), ev.INSUFFICIENT_STUDENT_INFORMATION)
        malformed = [None, [], "SPM", 5, {"qualification": "PHD", "exam_year": 2023},
                     dict(student([]), exam_year="2023"), dict(student([]), exam_year=True),
                     dict(student([]), profile_complete="yes"), dict(student([]), results="BM A"),
                     dict(student([]), results=[{"subject": "BM", "grade": "A"}] * 31), dict(student([]), extra=1),
                     {"qualification": "SPM", "exam_year": 2023}]
        for raw in malformed:
            with self.subTest(raw=repr(raw)[:60]):
                result = ev.evaluate_programme(rules("A01-MIN-CREDITS"), raw)
                self.assert_outcome(result, ev.INVALID_STUDENT_INFORMATION, None, ev.NOT_EVALUATED)


# ----------------------------------------------------------------------------------------- input handling
class StudentInputTests(OutcomeCase):
    def test_empty_profiles(self):
        self.assert_outcome(evaluate("A01-MIN-CREDITS", []), ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        self.assert_outcome(evaluate("A01-MIN-CREDITS", [], complete=False), ev.INSUFFICIENT_STUDENT_INFORMATION)

    def test_complete_versus_incomplete_profiles(self):
        two = POLICY_PASS + [("Ekonomi", "C"), ("Geografi", "C")]
        self.assert_outcome(evaluate("A01-MIN-CREDITS", two), ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        self.assert_outcome(evaluate("A01-MIN-CREDITS", two, complete=False), ev.INSUFFICIENT_STUDENT_INFORMATION)
        three = two + [("Perniagaan", "C")]
        self.assert_outcome(evaluate("A01-MIN-CREDITS", three, complete=False), ev.PROVISIONAL_ACADEMIC_MATCH,
                            "provisional")

    def test_unknown_and_conflicting_subjects_never_count(self):
        two = POLICY_PASS + [("Ekonomi", "C"), ("Geografi", "C")]
        for entry in (("XYZ", "A"), ("1449 Fizik", "A"), ("Fizzik", "A"), ("Arabic Language", "A")):
            with self.subTest(entry=entry):
                result = evaluate("A01-MIN-CREDITS", two + [entry])
                self.assertEqual(result["student"]["credit_count"], 2)
                self.assert_outcome(result, ev.INVALID_STUDENT_INFORMATION, None, ev.INVALID)
                self.assertIn("INVALID_INFORMATION", self.codes(result))
        self.assert_outcome(evaluate("A01-MIN-CREDITS", two + [("XYZ", "D")]), ev.ACADEMIC_REQUIREMENTS_NOT_MET,
                            None, ev.NOT_MET)

    def test_historical_subjects_never_count(self):
        two = POLICY_PASS + [("Ekonomi", "C"), ("Geografi", "C")]
        result = evaluate("A01-MIN-CREDITS", two + [("Applied Science", "A")])
        self.assertEqual(result["student"]["credit_count"], 2)
        self.assert_outcome(result, ev.REVIEW_REQUIRED, None, ev.REVIEW)

    def test_conflicting_duplicate_grades_use_the_lowest(self):
        result = evaluate("D01-COMPULSORY", SEJARAH_PASS + [("BM", "C"), ("English", "C"), ("Mathematics", "A"),
                                                            ("Maths", "G"), ("Kimia", "C"), ("Ekonomi", "C")])
        self.assertEqual(result["pathways"][0]["unmet"], ["D01-MATH", "min_credits"])

    def test_th_and_cefr(self):
        base = POLICY_PASS[1:] + [("BM", "C"), ("Mathematics", "C"), ("Biology", "C"), ("Ekonomi", "C"), ("Geografi", "C")]
        cefr = evaluate("D06-T05-HEALTH", base + [("English", "B2")])
        self.assert_outcome(cefr, ev.INVALID_STUDENT_INFORMATION)
        self.assertEqual(cefr["student"]["issues"][-1]["code"], sc.CEFR_LEVEL_NOT_SPM_GRADE)
        absent = evaluate("D06-T05-HEALTH", base + [("English", "TH")])
        self.assert_outcome(absent, ev.ACADEMIC_REQUIREMENTS_NOT_MET)

    def test_a_prepared_student_cannot_be_forged_or_changed(self):
        with self.assertRaises(ev.EligibilityEvaluationError):
            ev.PreparedStudent(object(), status=ev.STUDENT_SUPPORTED)
        forged = object.__new__(ev.PreparedStudent)
        with self.assertRaises(ev.EligibilityEvaluationError):
            ev.evaluate_programme(rules("A01-MIN-CREDITS"), forged)
        prepared = ev.prepare_student(student(POLICY_PASS))
        with self.assertRaises(AttributeError):
            prepared.grades = {"EKONOMI": "A+"}
        with self.assertRaises(TypeError):
            prepared.grades["EKONOMI"] = "A+"
        fabricated = {"qualification": "SPM", "exam_year": 2023, "profile_complete": True,
                      "grades": {"EKONOMI": "A", "GEOGRAFI": "A", "PERNIAGAAN": "A"}}
        self.assertEqual(ev.prepare_student(fabricated).status, ev.STUDENT_INVALID_INPUT)
        self.assertEqual(ev.evaluate_programme(rules("A01-MIN-CREDITS"), prepared),
                         ev.evaluate_programme(rules("A01-MIN-CREDITS"), student(POLICY_PASS)))


# ----------------------------------------------------------------------------------------- allocation
def brute_force(groups, holdings):
    """Exhaustive oracle: try every injective assignment of exclusive slots to qualifying holdings."""
    slots = [g for g in groups for _ in range(g["count"])]
    def ok(slot, h):
        return (slot["subjects"] == ["*"] or h[0] in slot["subjects"]) and RANK[h[1]] <= RANK[slot["min_grade"]]
    for chosen in itertools.permutations(range(len(holdings)), len(slots)):
        if all(ok(slots[i], holdings[j]) for i, j in enumerate(chosen)):
            return True
    return False


RANK = {g: i for i, g in enumerate(sc.load_catalogue().grades)}


class AllocationTests(OutcomeCase):
    def test_greedy_counterexample(self):
        groups = [group("EITHER", ["FIZIK", "KIMIA"]), group("PHYSICS", ["FIZIK"])]
        profile = POLICY_PASS + [("Fizik", "A"), ("Kimia", "A")]
        # a greedy first-match allocator gives FIZIK to EITHER and then cannot fill PHYSICS
        taken, greedy_filled = set(), 0
        for g in groups:
            pick = next((s for s in sorted(g["subjects"]) if s not in taken), None)
            if pick is not None:
                taken.add(pick)
                greedy_filled += 1
        self.assertEqual(greedy_filled, 1, "greedy allocation fails although a valid allocation exists")
        result = ev.evaluate_programme(custom(groups), student(profile))
        self.assert_outcome(result, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        self.assertEqual({a["group_id"]: a["subject_id"] for a in result["pathways"][0]["allocation"]},
                         {"EITHER": "KIMIA", "PHYSICS": "FIZIK"})
        for ordering in itertools.permutations(groups):
            self.assertEqual(ev.evaluate_programme(custom(list(ordering)), student(profile))["outcome"],
                             ev.PROVISIONAL_ACADEMIC_MATCH)

    def test_counterexample_that_needs_an_augmenting_path(self):
        # every slot has two options, so ordering heuristics cannot help: a greedy allocator gives A FIZIK and B KIMIA,
        # leaving C nothing; the exact matching re-routes B to SAINS
        groups = [group("A", ["FIZIK", "KIMIA"]), group("B", ["KIMIA", "SAINS"]), group("C", ["FIZIK", "KIMIA"])]
        profile = POLICY_PASS + [("Fizik", "A"), ("Kimia", "A"), ("Sains", "A")]
        taken = []
        for g in groups:
            pick = next((s for s in sorted(g["subjects"]) if s not in taken), None)
            taken.append(pick)
        self.assertIsNone(taken[-1], "greedy allocation fails")
        for ordering in itertools.permutations(groups):
            result = ev.evaluate_programme(custom(list(ordering)), student(profile))
            self.assert_outcome(result, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
            allocation = {a["group_id"]: a["subject_id"] for a in result["pathways"][0]["allocation"]}
            self.assertEqual(allocation["B"], "SAINS")
            self.assertEqual(sorted(allocation.values()), ["FIZIK", "KIMIA", "SAINS"])

    def test_impossible_distinct_allocation(self):
        groups = [group("EITHER", ["FIZIK", "KIMIA"]), group("PHYSICS", ["FIZIK"])]
        result = ev.evaluate_programme(custom(groups), student(POLICY_PASS + [("Fizik", "A"), ("Biologi", "A")]))
        self.assert_outcome(result, ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        unmet = result["pathways"][0]["unmet"]
        self.assertEqual(len(unmet), 1, "one subject can fill only one of the two slots")
        self.assertIn(unmet[0], ("EITHER", "PHYSICS"))
        self.assertEqual(ev.evaluate_programme(custom(groups), student(POLICY_PASS + [("Fizik", "A"), ("Biologi", "A")])), result)

    def test_supplementary_non_exclusive_requirements_do_not_consume_slots(self):
        groups = [group("PHYSICS", ["FIZIK"]), group("OTHER", ["*"]), group("BIOLOGY-PASS", ["BIOLOGI"], "E", exclusive=False)]
        result = ev.evaluate_programme(custom(groups), student(POLICY_PASS + [("Fizik", "C"), ("Biologi", "C")]))
        self.assert_outcome(result, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        exclusive = [dict(g, exclusive=True) for g in groups]
        self.assert_outcome(ev.evaluate_programme(custom(exclusive), student(POLICY_PASS + [("Fizik", "C"), ("Biologi", "C")])),
                            ev.ACADEMIC_REQUIREMENTS_NOT_MET)

    def test_lower_grades_never_fill_higher_slots(self):
        groups = [group("B-SCIENCE", ["FIZIK", "KIMIA"], "B"), group("C-SCIENCE", ["FIZIK", "KIMIA"], "C")]
        self.assert_outcome(ev.evaluate_programme(custom(groups), student(POLICY_PASS + [("Fizik", "C+"), ("Kimia", "C")])),
                            ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        self.assert_outcome(ev.evaluate_programme(custom(groups), student(POLICY_PASS + [("Fizik", "C"), ("Kimia", "B")])),
                            ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")

    def test_overlapping_independent_requirements(self):
        groups = [group("MATH", ["MATEMATIK"], exclusive=False), group("MATH-OR-SCIENCE", ["MATEMATIK", "FIZIK"], exclusive=False)]
        result = ev.evaluate_programme(custom(groups, min_credits=1), student(POLICY_PASS + [("Mathematics", "C")]))
        self.assert_outcome(result, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")

    def test_matching_agrees_with_an_exhaustive_oracle(self):
        rng = random.Random(20261202)
        subjects = ["FIZIK", "KIMIA", "BIOLOGI", "SAINS", "EKONOMI"]
        grades = ["A", "B", "C", "D"]
        catalogue = sc.load_catalogue()
        checked = 0
        for _ in range(1500):
            groups = []
            for i in range(rng.randint(1, 4)):
                listed = ["*"] if rng.random() < 0.15 else rng.sample(subjects, rng.randint(1, 3))
                count = rng.randint(1, 2 if listed == ["*"] else min(2, len(listed)))
                groups.append(group(f"G{i}", listed, rng.choice(["B", "C"]), count))
            held = rng.sample(subjects, rng.randint(0, 5))
            holdings = [(s, rng.choice(grades)) for s in held]
            compiled = [ev._compile_group(g, catalogue) for g in groups]
            holding_tuples = sorted((ev._Holding(s, g, catalogue.grade_rank(g), "subject", s, "") for s, g in holdings),
                                    key=lambda h: h.key)
            complete, assignment, slots = ev._allocate(compiled, holding_tuples, ev._Ctx(False, frozenset()))
            self.assertEqual(complete, brute_force(groups, holdings), (groups, holdings))
            self.assertEqual(len(set(assignment.values())), len(assignment), "distinct subjects")
            checked += 1
        self.assertEqual(checked, 1500)


# ----------------------------------------------------------------------------------------- determinism and limits
class DeterminismTests(OutcomeCase):
    PROFILE = SEJARAH_PASS + [("BM", "C"), ("Mathematics", "C"), ("English", "E"), ("Physics", "C"), ("Biology", "E"),
                             ("Ekonomi", "C"), ("Geografi", "A")]

    def strip(self, result):
        result = copy.deepcopy(result)
        for issue in result["student"]["issues"]:
            issue.pop("index")
        return result

    def test_input_order_independence(self):
        expected = self.strip(evaluate("T07-SCIENCE-ALTERNATIVES", self.PROFILE))
        rng = random.Random(7)
        for _ in range(60):
            shuffled = self.PROFILE[:]
            rng.shuffle(shuffled)
            self.assertEqual(self.strip(evaluate("T07-SCIENCE-ALTERNATIVES", shuffled)), expected)

    def test_pathway_and_rule_order_independence(self):
        data = provisional("R03-BRIDGING")
        profile = MimetTests.PROFILE + [("Mathematics", "E")]
        forward = ev.evaluate_programme(data, student(profile))
        data["pathways"].reverse()
        for pathway in data["pathways"]:
            pathway["requirements"].reverse()
        backward = ev.evaluate_programme(data, student(profile))
        for key in ("outcome", "positive_claim", "conditional", "academic_outcome", "selected_pathway"):
            self.assertEqual(forward[key], backward[key])

    def test_output_is_deterministic_and_serialisable(self):
        first = evaluate("T07-SCIENCE-ALTERNATIVES", self.PROFILE)
        second = evaluate("T07-SCIENCE-ALTERNATIVES", self.PROFILE)
        self.assertEqual(json.dumps(first, sort_keys=False), json.dumps(second, sort_keys=False))
        for key in ("evaluator_version", "outcome", "positive_claim", "conditional", "academic_outcome", "selected_pathway",
                    "reasons", "student", "rules", "general_policy", "pathways", "conditions", "bridging", "other_routes"):
            self.assertIn(key, first)
        self.assertEqual((first["rules"]["schema_version"], first["rules"]["revision"], first["general_policy"]["version"]),
                         (1, 1, 1))
        self.assertTrue(all(set(r) <= {"code", "message", "refs"} for r in first["reasons"]))

    def test_unconditional_pathway_preferred_over_conditional(self):
        data = custom([group("MATH", ["MATEMATIK"])], conditions=[{"id": "INT", "kind": "interview", "text": "Interview",
                                                                   "source_ids": ["SD"]}])
        unconditional = copy.deepcopy(data["pathways"][0])
        unconditional.update(id="A-PLAIN", conditions=[])
        data["pathways"].append(unconditional)
        result = ev.evaluate_programme(data, student(POLICY_PASS + [("Mathematics", "C")]))
        self.assert_outcome(result, ev.PROVISIONAL_ACADEMIC_MATCH, "provisional")
        self.assertEqual((result["selected_pathway"], result["conditional"]), ("A-PLAIN", False))

    def test_maximum_supported_complexity_is_bounded(self):
        lists = {"X1": ["FIZIK", "KIMIA", "BIOLOGI", "SAINS"], "X2": ["EKONOMI", "GEOGRAFI", "PERNIAGAAN", "PERTANIAN"],
                 "X3": ["MATEMATIK", "MATEMATIK_TAMBAHAN", "SAINS_TAMBAHAN", "SAINS_KOMPUTER"]}
        alternatives = lambda prefix: {"id": prefix, "any_of": [
            [group(f"{prefix}-{a}", [s], "C", exclusive=a < 2)] for a, s in enumerate(lists[prefix])]}
        pathway_groups = [group("ANY-A", ["*"], "C", 2), alternatives("X1"), alternatives("X2"), alternatives("X3")]
        data = custom(pathway_groups, min_credits=5)
        data["pathways"] = [dict(copy.deepcopy(data["pathways"][0]), id=f"P{i}") for i in range(4)]
        for i, pathway in enumerate(data["pathways"]):
            for item in pathway["requirements"]:
                item["id"] = f"P{i}-{item['id']}"
                for alternative in item.get("any_of", []):
                    for g in alternative:
                        g["id"] = f"P{i}-{g['id']}"
        self.assertEqual(es.validate_eligibility(data), [])
        started = time.perf_counter()
        result = ev.evaluate_programme(data, student(POLICY_PASS + [("Ekonomi", "A")], complete=False))
        self.assertLess(time.perf_counter() - started, 10)
        self.assertEqual(result["outcome"], ev.INSUFFICIENT_STUDENT_INFORMATION)

    def test_evaluate_programmes_prepares_once_and_matches_single_evaluation(self):
        raw = student(self.PROFILE)
        many = ev.evaluate_programmes({"T07": rules("T07-SCIENCE-ALTERNATIVES"), "A01": rules("A01-MIN-CREDITS")}, raw)
        self.assertEqual(list(many), ["A01", "T07"])
        self.assertEqual(many["T07"], evaluate("T07-SCIENCE-ALTERNATIVES", self.PROFILE))


class TargetedVerificationTests(OutcomeCase):
    """Owner's pre-commit checks (M4-3D3C final verification)."""
    FIVE = [("BM", "A"), ("Ekonomi", "A"), ("Geografi", "A"), ("Perniagaan", "A"), ("Fizik", "A"), ("Kimia", "A")]

    def test_a_verified_claim_is_scoped_to_the_confirmed_intakes(self):
        profile = POLICY_PASS + [("Ekonomi", "A"), ("Geografi", "A"), ("Perniagaan", "A")]
        cases = [("verified", {"status": "confirmed", "intakes": ["2027-JAN"]}, "verified", ["2027-JAN"]),
                 ("provisional", {"status": "confirmed", "intakes": ["2027-JAN"]}, "provisional", ["2027-JAN"]),
                 ("verified", {"status": "unconfirmed"}, "provisional", [])]
        for status, applicability, claim, intakes in cases:
            data = rules("A01-MIN-CREDITS")
            data["verification"]["status"] = status
            data["applicability"] = applicability
            result = ev.evaluate_programme(data, student(profile))
            self.assertEqual((result["positive_claim"], result["rules"]["intakes"]), (claim, intakes))
            if claim == "verified":
                self.assertEqual(result["rules"]["applicability_status"], "confirmed")
        # the evaluator has no student intake: a July (or unselected) intake cannot be asserted; integration must match
        self.assertEqual(ev.prepare_student(dict(student(profile), intake="2027-JUL")).status, ev.STUDENT_INVALID_INPUT)

    def test_sejarah_states_are_distinguished(self):
        cases = [([("Sejarah", "E")], True, ev.MET, ev.PROVISIONAL_ACADEMIC_MATCH),
                 ([("Sejarah", "G")], True, ev.NOT_MET, ev.ACADEMIC_REQUIREMENTS_NOT_MET),
                 ([("Sejarah", "TH")], True, ev.NOT_MET, ev.ACADEMIC_REQUIREMENTS_NOT_MET),
                 ([("Sejarah", None)], True, ev.INSUFFICIENT, ev.INSUFFICIENT_STUDENT_INFORMATION),
                 ([("Sejarah", "X")], True, ev.INVALID, ev.INVALID_STUDENT_INFORMATION),
                 ([], False, ev.INSUFFICIENT, ev.INSUFFICIENT_STUDENT_INFORMATION),
                 ([], True, ev.NOT_MET, ev.ACADEMIC_REQUIREMENTS_NOT_MET)]
        for extra, complete, policy, outcome in cases:
            with self.subTest(extra=extra, complete=complete):
                result = evaluate("B50-FIVE-CREDITS", self.FIVE + extra, complete=complete)
                self.assertEqual((result["general_policy"]["outcome"], result["outcome"]), (policy, outcome))

    def test_hypothetical_grades_never_become_confirmed_evidence(self):
        result = evaluate("A01-MIN-CREDITS", [("BM", "E"), ("Sejarah", "E"), ("Ekonomi", "A"), ("XYZ", "A"),
                                              ("Geografi", None), ("Applied Science", "A")], complete=False)
        self.assertEqual((result["student"]["credit_count"], result["student"]["credit_subjects"]), (1, ["EKONOMI"]))
        self.assertEqual(result["pathways"][0]["min_credits"], {"required": 3, "achieved": 1, "met": False})
        self.assertIsNone(result["positive_claim"])
        used = [s for item in result["pathways"][0]["requirements"] for s in item.get("subjects", [])]
        self.assertTrue(all(s["subject_id"] for s in used))

    def test_issues_are_kept_when_confirmed_grades_already_match(self):
        result = evaluate("A01-MIN-CREDITS", POLICY_PASS[1:] + [("BM", "C"), ("Ekonomi", "A"), ("Geografi", "A"),
                                                               ("XYZ", "A"), ("Applied Science", "A")])
        self.assertEqual(result["positive_claim"], "provisional")
        self.assertEqual([i["code"] for i in result["student"]["issues"]], [sc.UNKNOWN_SUBJECT, sc.HISTORICAL_SUBJECT])
        self.assertEqual(result["student"]["credit_count"], 3)

    def test_assessment_scores_have_no_input_path(self):
        for field in ("assessment_score", "score", "aptitude"):
            self.assertEqual(ev.prepare_student(dict(student(POLICY_PASS), **{field: 99})).status, ev.STUDENT_INVALID_INPUT)

    def test_result_state_invariants_over_generated_profiles(self):
        rng = random.Random(3172027)
        catalogue = sc.load_catalogue()
        subjects = ["BM", "Sejarah", "English", "Mathematics", "Add Maths", "Physics", "Chemistry", "Biology", "Sains",
                    "Additional Science", "Ekonomi", "Geografi", "Sains Sukan"]
        grades = ["A+", "A", "B", "C+", "C", "D", "E", "G", "TH", None, "X", "B2"]
        noise = [("XYZ", "A"), ("Applied Science", "A"), ("General Science", "A"), ("1449 Fizik", "A")]
        checked = 0
        for _ in range(250):
            profile = [(s, rng.choice(grades)) for s in rng.sample(subjects, rng.randint(0, len(subjects)))]
            extras = rng.sample(noise, rng.randint(0, 2))
            complete = rng.random() < 0.7
            for fixture_id in FIXTURES:
                result = evaluate(fixture_id, profile + extras, complete=complete)
                confirmed = catalogue.resolve_results(student(profile + extras)["results"], exam_year=2023).grades
                self.assertEqual(result["student"]["credit_count"], sum(1 for g in confirmed.values() if catalogue.is_credit(g)))
                if result["positive_claim"] is not None:
                    self.assertIn(result["outcome"], ev.MATCH_OUTCOMES)
                    self.assertIn(result["rules"]["rule_state"], (es.RULES_VERIFIED, es.RULES_PROVISIONAL))
                    self.assertEqual(result["general_policy"]["outcome"], ev.MET)
                    self.assertIn(result["academic_outcome"], (ev.MET, ev.MET_CONDITIONAL))
                    self.assertEqual(result["conditional"], bool(result["conditions"] or result["bridging"]))
                    selected = next(p for p in result["pathways"] if p["id"] == result["selected_pathway"])
                    self.assertTrue(all(item["met"] for item in selected["requirements"]))
                    # removing every uncertain entry never removes a claim: uncertainty never created it
                    clean = [(s, g) for s, g in profile if g not in (None, "X", "B2")]
                    self.assertEqual(evaluate(fixture_id, clean, complete=complete)["positive_claim"],
                                     result["positive_claim"])
                if result["outcome"] in (ev.QUALIFICATION_UNSUPPORTED, ev.PATHWAY_UNSUPPORTED):
                    self.assertNotEqual(result["academic_outcome"], ev.NOT_MET)
                checked += 1
        self.assertEqual(checked, 250 * len(FIXTURES))


class IsolationOfLiveBehaviourTests(unittest.TestCase):
    def test_live_code_does_not_use_the_evaluator(self):
        for path in (BACKEND_DIR / "services" / "recommendation_service.py",
                     BACKEND_DIR / "services" / "program_repository.py",
                     *sorted((BACKEND_DIR / "routes").glob("*.py")), BACKEND_DIR / "main.py"):
            self.assertNotIn("eligibility_evaluator", path.read_text(encoding="utf-8"), path.name)

    def test_the_evaluator_is_pure(self):
        tree = ast.parse(MODULE_FILE.read_text(encoding="utf-8"))
        imported = {alias.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for alias in n.names}
        imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertEqual(imported, {"itertools", "types", "typing", "services"})
        source = MODULE_FILE.read_text(encoding="utf-8")
        for forbidden in ("firebase", "requests", "urllib", "socket", "os.environ", "getenv", "chroma", "openai",
                          "gemini", "ollama", "random", "time.", "datetime", "open("):
            self.assertNotIn(forbidden, source)
        for legacy in ("min_spm_credits", "min_math_grade", "requires_science", "min_requirements_text"):
            self.assertNotIn(legacy, source)


if __name__ == "__main__":
    unittest.main()
