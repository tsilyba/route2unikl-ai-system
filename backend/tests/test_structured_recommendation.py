# backend/tests/test_structured_recommendation.py
"""
Structured recommendation path (services/structured_recommendation.py): M4-3D3D, contract v3 in Student Batch 2
(M4-4C). E3 student-data handling, intended-intake matching (including "NOT_YET_LISTED"), assessment trust (E4),
programme-specific academic suitability, the explicit interest mapping, field-specific assessment evidence, honest
ranking (ties, unranked, never padded) and Form 4/5 predictive guidance.

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: no Firebase, network, emulator or AI provider; the isolation guards are active and Firestore access is
patched to fail. Programmes are the legacy JSON records (a test fixture) passed through the repository's own
normalisation, with M4-3D3B schema FIXTURES attached as their eligibility (illustrative or provisional, never
approved runtime rules) and test-only intake tokens. Passing these tests does not establish any programme's real
eligibility or the 2027 intake mapping (M4-3D4A).
"""
import ast
import copy
import itertools
import json
import re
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
from services import program_repository as repo  # noqa: E402
from services import recommendation_service as legacy  # noqa: E402
from services import structured_recommendation as sr  # noqa: E402
from services import subject_catalogue as sc  # noqa: E402

FIXTURES = {f["fixture_id"]: f["eligibility"] for f in json.loads(
    (BACKEND_DIR / "tests" / "fixtures" / "eligibility_schema_fixtures.json").read_text(encoding="utf-8"))["fixtures"]}
LEGACY = {r["program_id"]: r for r in json.loads(
    (BACKEND_DIR.parent / "frontend" / "src" / "assets" / "unikl_foundation_testplan.json").read_text(encoding="utf-8"))}
MODULE_FILE = BACKEND_DIR / "services" / "structured_recommendation.py"
UID = "student-1"
JUL, JANFEB, OCT = "2027-JUL", "2027-JAN-FEB", "2027-OCT"      # test-only tokens in the repository's format
IT, MULTIMEDIA, ANIMATION, NETWORKING = ("unikl_miit_diploma_it", "unikl_miit_diploma_multimedia",
                                         "unikl_miit_diploma_animation", "unikl_miit_diploma_networking")
MAINT = "unikl_mimet_diploma_maritime_management"
ARTS, T07, U50 = "unikl_bmi_foundation_arts", "unikl_mestech_diploma_medical_health_sciences", "unikl_midi_foundation_science_tech"
NURSING = "unikl_rcmp_diploma_nursing"
COMPUTER_FOUNDATION = "unikl_miit_foundation_computer"
_MISSING = object()


def programme(pid, fixture=None, intakes=(JUL,), eligibility=_MISSING, status="active", verification=None,
              applicability=None, **extra):
    document = dict(copy.deepcopy(LEGACY[pid]), status=status, **extra)
    if fixture:
        document["eligibility"] = copy.deepcopy(FIXTURES[fixture])
    if eligibility is not _MISSING:
        document["eligibility"] = eligibility
    if verification:
        document["eligibility"]["verification"]["status"] = verification
    if applicability:
        document["eligibility"]["applicability"] = applicability
    if intakes is not None:
        document["application_intakes"] = list(intakes)
    return repo.normalize_program(pid, document, include_eligibility=True)


def student(results, complete=True, year=2023, qualification="SPM"):
    return {"qualification": qualification, "exam_year": year, "profile_complete": complete,
            "results": [{"subject": s, "grade": g} if g is not None else {"subject": s} for s, g in results]}


def stored_assessment(correct, total, uid=UID, completed=True, demo=False, **overrides):
    record = {"userId": uid, "userRole": "spm_leaver", "academicSnapshot": [],
              "answers": [{"category": "c", "question": "q", "selectedOption": "o", "isCorrect": i < correct}
                          for i in range(total)],
              "scoresByPathway": {}, "completedAt": "2026-12-01T00:00:00Z" if completed else None, "isDemoMode": demo}
    record.update(overrides)
    return record


def trusted(score, uid=UID, fields=None, demonstration=False, assessed=None):
    return sr.server_validated_assessment(uid, score, "session-1", fields, demonstration, assessed)   # the boundary


def run(programs, results=None, *, complete=True, intake=None, interests=(), record=None, uid=UID, raw=None,
        evidence=sr.EVIDENCE_SPM, demo=False):
    return sr.recommend(uid=uid, student_input=raw if raw is not None else student(results, complete),
                        interests=list(interests), intended_intake=intake, assessment_record=record, programs=programs,
                        evidence_type=evidence, allow_demonstration=demo)


COMPUTING, CREATIVE, MARINE = ("Computing & Digital Technology", "Creative, Arts, Design & Multimedia",
                               "Marine & Maritime")


def subject_rules(pid, *subjects, min_grade="C", **kwargs):
    """A01 rules plus one exclusive credit requirement per named subject (illustrative test rules)."""
    rules = copy.deepcopy(FIXTURES["A01-MIN-CREDITS"])
    rules["pathways"][0]["requirements"] = [
        {"id": f"REQ-{s}", "subjects": [s], "min_grade": min_grade, "count": 1, "exclusive": True, "label": f"{s} credit"}
        for s in subjects]
    return programme(pid, eligibility=rules, **kwargs)


THREE = [("BM", "C"), ("Sejarah", "E"), ("Ekonomi", "A"), ("Geografi", "C")]       # three credits
TWO = [("BM", "D"), ("Sejarah", "E"), ("Ekonomi", "A"), ("Geografi", "C")]         # two credits


def a01_like(pid, **kwargs):
    """A01 fixture rules: provisional, applicability unconfirmed with the documented baseline intake 2027-JUL."""
    return programme(pid, "A01-MIN-CREDITS", **kwargs)


def ids(items):
    return [i["program_id"] for i in items]


def excluded(response, pid, name="excluded"):
    return next(e for e in response[name] if e["program_id"] == pid)


def candidates(response):
    return response["recommendations"] + response["unranked_eligible"] + response["explore_other_programmes"]


class SafeCase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(repo, "_get_db", side_effect=AssertionError("Firestore must not be contacted"))
        patcher.start()
        self.addCleanup(patcher.stop)


# ----------------------------------------------------------------------------------------- academic gating
class AcademicGateTests(SafeCase):
    def test_scores_never_rescue_an_academic_failure(self):
        response = run([a01_like(IT)], TWO, interests=["Information Technology", "Computing"], record=trusted(100))
        self.assertEqual(response["recommendations"], [])
        self.assertEqual(response["assessment"]["score"], 100.0)
        entry = excluded(response, IT)
        self.assertEqual((entry["category"], entry["evaluation"]["outcome"]),
                         (sr.EXCLUDED_NOT_MET, ev.ACADEMIC_REQUIREMENTS_NOT_MET))
        self.assertEqual(entry["evaluation"]["unmet_requirements"], [{"kind": "min_credits", "required": 3, "achieved": 2}])

    def test_failed_bm_or_sejarah_excludes_every_positive_recommendation(self):
        for failing in (("BM", "G"), ("Sejarah", "G"), ("Sejarah", "TH")):
            with self.subTest(failing=failing):
                results = [r for r in THREE if r[0] != failing[0]] + [failing]
                response = run([a01_like(IT), programme(ARTS, "B50-FIVE-CREDITS")], results + [("Fizik", "A"), ("Kimia", "A")])
                self.assertEqual(response["recommendations"] + response["conditional_alternatives"], [])
                entry = excluded(response, IT)
                self.assertEqual((entry["category"], entry["evaluation"]["general_policy_outcome"]),
                                 (sr.EXCLUDED_NOT_MET, ev.NOT_MET))
                self.assertIn("general_policy", [u["kind"] for u in entry["evaluation"]["unmet_requirements"]])
                self.assertIn("GENERAL_POLICY_NOT_MET", entry["evaluation"]["reasons"])

    def test_missing_bm_or_sejarah_requests_information(self):
        response = run([a01_like(IT)], [("BM", "C"), ("Ekonomi", "A"), ("Geografi", "C")], complete=False)
        self.assertEqual(response["student"]["readiness"], sr.PROFILE_INCOMPLETE)
        self.assertEqual(excluded(response, IT, "more_information_needed")["evaluation"]["outcome"],
                         ev.INSUFFICIENT_STUDENT_INFORMATION, "unknown is never reported as failed")
        self.assertEqual(response["excluded"], [])
        no_grade = run([a01_like(IT)], THREE[:1] + [("Sejarah", None)] + THREE[2:])
        self.assertEqual(excluded(no_grade, IT, "more_information_needed")["evaluation"]["outcome"],
                         ev.INSUFFICIENT_STUDENT_INFORMATION)
        self.assertEqual(no_grade["student"]["readiness"], sr.CORRECTION_REQUIRED)

    def test_unknown_and_historical_subjects_create_no_credits(self):
        response = run([a01_like(IT)], TWO + [("XYZ", "A"), ("Applied Science", "A")])
        self.assertEqual(response["student"]["credit_count"], 2)
        self.assertEqual(response["recommendations"], [])
        self.assertEqual(excluded(response, IT, "more_information_needed")["evaluation"]["outcome"],
                         ev.INVALID_STUDENT_INFORMATION)

    def test_incomplete_conflicting_invalid_and_missing_rules_never_recommend(self):
        conflict = copy.deepcopy(FIXTURES["A01-MIN-CREDITS"])
        conflict["verification"]["status"] = "source_conflict"
        conflict["unresolved"] = [{"id": "C", "kind": "source_conflict", "text": "Sources differ"}]
        invalid = dict(copy.deepcopy(FIXTURES["A01-MIN-CREDITS"]), schema_version=9)
        programs = [programme(U50, "U50-UNRESOLVED"), programme(IT, eligibility=conflict),
                    programme(MULTIMEDIA, eligibility=invalid), programme(ANIMATION)]
        strong = THREE + [(s, "A") for s in ("Fizik", "Kimia", "Biologi", "English")]
        response = run(programs, strong)
        self.assertEqual(response["recommendations"] + response["conditional_alternatives"], [])
        issues = {i["program_id"]: i for i in response["programme_data_issues"]}
        self.assertEqual({p: (i["issue"], i["rule_state"]) for p, i in issues.items()},
                         {U50: ("rules_not_usable", "RULES_INCOMPLETE"), IT: ("rules_not_usable", "RULES_CONFLICT"),
                          MULTIMEDIA: ("rules_not_usable", "RULES_UNVERIFIED"),
                          ANIMATION: ("rules_not_usable", "RULES_UNVERIFIED")})
        self.assertEqual((issues[U50]["unresolved"], issues[U50]["academic_outcome"]), (["U50-FIELD-CREDITS"], ev.MET))
        self.assertEqual((issues[MULTIMEDIA]["rule_state_reason"], issues[ANIMATION]["rule_state_reason"]),
                         ("invalid", "missing"))
        self.assertEqual(response["excluded"], [], "unestablished requirements are not failed requirements")
        self.assertEqual({e["program_id"] for e in response["requirements_not_established"]},
                         {U50, IT, MULTIMEDIA, ANIMATION})

    def test_a_missing_eligibility_object_never_falls_back_to_legacy_criteria(self):
        record = programme(ANIMATION)
        self.assertIsNone(record["eligibility"])
        self.assertEqual(legacy.evaluate_academic_match(student(THREE + [("English", "A")])["results"], record)["status"],
                         legacy.ELIGIBLE, "the legacy fields alone would accept this student")
        response = run([record], THREE + [("English", "A")])
        self.assertEqual(response["recommendations"], [])
        self.assertEqual(excluded(response, ANIMATION, "requirements_not_established")["evaluation"]["reasons"][0],
                         "RULES_MISSING")

    def test_archived_programmes_are_excluded(self):
        response = run([a01_like(IT, status="archived"), a01_like(MULTIMEDIA)], THREE)
        self.assertEqual(ids(response["recommendations"]), [MULTIMEDIA])
        self.assertEqual(excluded(response, IT)["reasons"][0]["code"], "PROGRAMME_ARCHIVED")

    def test_strict_top_three_never_padded(self):
        graded = THREE + [("Matematik", "A"), ("Fizik", "A-"), ("Biologi", "B+"), ("Kimia", "B")]
        rules = [(IT, "MATEMATIK"), (MULTIMEDIA, "FIZIK"), (ANIMATION, "BIOLOGI"), (NETWORKING, "KIMIA"),
                 (MAINT, "GEOGRAFI")]
        five = run([subject_rules(p, s) for p, s in rules], graded, intake=JUL)
        self.assertEqual([(i["program_id"], i["rank"]) for i in five["recommendations"]],
                         [(IT, 1), (MULTIMEDIA, 2), (ANIMATION, 3)])
        self.assertEqual(ids(five["unranked_eligible"]), [NETWORKING, MAINT])
        for count in (0, 1, 2):
            with self.subTest(count=count):
                programs = [subject_rules(p, s) for p, s in rules[:count]] + [programme(ARTS, "B50-FIVE-CREDITS")]
                response = run(programs, TWO + [("Matematik", "A"), ("Fizik", "A-")])      # four credits: B50 not met
                self.assertEqual(len(response["recommendations"]), count, "never padded with an ineligible programme")
                self.assertEqual(excluded(response, ARTS)["category"], sr.EXCLUDED_NOT_MET)

    def test_conditional_candidates_are_separate_and_never_pad(self):
        t07 = lambda pid: programme(pid, "T07-SCIENCE-ALTERNATIVES")
        results = [("BM", "C"), ("Sejarah", "E"), ("Mathematics", "C"), ("English", "E"), ("Biology", "C"),
                   ("Ekonomi", "C"), ("Geografi", "C")]
        response = run([a01_like(IT), t07(T07), t07(NURSING), t07(MULTIMEDIA)], results)
        self.assertEqual(ids(response["recommendations"]), [IT])
        self.assertEqual(len(response["conditional_alternatives"]), 3)
        self.assertTrue(all(i["rank"] is None for i in response["conditional_alternatives"]), "never ranked into the top")
        self.assertTrue(all(i["conditional"] and i["conditions"] for i in response["conditional_alternatives"]))
        self.assertFalse(response["recommendations"][0]["conditional"])


# ----------------------------------------------------------------------------------------- student data (E3)
class StudentDataTests(SafeCase):
    def test_malformed_and_missing_input_is_never_evaluated(self):
        raws = {"none": (None, sr.INVALID_STUDENT_INPUT), "text": ("SPM", sr.INVALID_STUDENT_INPUT),
                "results-not-list": (dict(student([]), results="BM A"), sr.INVALID_STUDENT_INPUT),
                "no-qualification": ({"exam_year": 2023, "results": [], "profile_complete": True},
                                     sr.QUALIFICATION_INFORMATION_MISSING),
                "no-year": ({"qualification": "SPM", "results": [], "profile_complete": True},
                            sr.QUALIFICATION_INFORMATION_MISSING)}
        for key, (raw, readiness) in raws.items():
            with self.subTest(case=key):
                response = sr.recommend(uid=UID, student_input=raw, programs=[a01_like(IT)])
                self.assertEqual((response["student"]["readiness"], response["recommendation_status"]),
                                 (readiness, sr.NOT_AVAILABLE))
                self.assertEqual(response["excluded"] + response["recommendations"], [])

    def test_unsupported_qualifications_are_not_failures(self):
        for raw in (dict(student(THREE), qualification="SVM"), student(THREE, year=2019)):
            with self.subTest(raw=raw["qualification"], year=raw["exam_year"]):
                response = sr.recommend(uid=UID, student_input=raw, programs=[a01_like(IT)])
                self.assertEqual(response["student"]["readiness"], sr.QUALIFICATION_UNSUPPORTED)
                self.assertNotIn(ev.ACADEMIC_REQUIREMENTS_NOT_MET, json.dumps(response))

    def test_profile_completeness_needs_explicit_confirmation(self):
        legacy_shape = {"qualification": "SPM", "exam_year": 2023, "results": student(THREE)["results"]}
        response = sr.recommend(uid=UID, student_input=legacy_shape, programs=[a01_like(IT)])
        self.assertEqual(response["student"]["readiness"], sr.INVALID_STUDENT_INPUT, "no invented completeness")
        complete, incomplete = run([a01_like(IT)], THREE, intake=JUL), run([a01_like(IT)], THREE, complete=False, intake=JUL)
        self.assertEqual((complete["student"]["readiness"], complete["recommendation_status"]), (sr.READY, sr.FINAL))
        self.assertEqual((incomplete["student"]["readiness"], incomplete["recommendation_status"]),
                         (sr.PROFILE_INCOMPLETE, sr.PRELIMINARY))
        self.assertEqual(ids(incomplete["recommendations"]), [IT], "confirmed evidence kept, status preliminary")

    def test_a_confirmed_absence_is_not_an_unfinished_field(self):
        response = run([a01_like(IT)], THREE + [("Biologi", "TH")], intake=JUL)
        self.assertEqual((response["student"]["readiness"], response["student"]["informational"]),
                         (sr.READY, [sc.ABSENT_RESULT]))
        self.assertEqual(response["recommendation_status"], sr.FINAL)

    def test_identical_duplicates_add_no_credits_and_need_no_correction(self):
        response = run([a01_like(IT)], TWO + [("Ekonomi", "A"), ("Economics", "A")], intake=JUL)
        self.assertEqual(response["student"]["credit_count"], 2)
        self.assertEqual((response["student"]["readiness"], response["student"]["informational"]),
                         (sr.READY, [sc.DUPLICATE_SUBJECT]))
        self.assertEqual(response["recommendations"], [])

    def test_issues_requiring_correction(self):
        for extra, code in (([("Ekonomi", "G")], sc.CONFLICTING_GRADES), ([("XYZ", "A")], sc.UNKNOWN_SUBJECT),
                            ([("General Science", "A")], sc.UNAPPROVED_ALIAS), ([("Applied Science", "A")], sc.HISTORICAL_SUBJECT),
                            ([("Biologi", "B2")], sc.CEFR_LEVEL_NOT_SPM_GRADE), ([("Biologi", "X")], sc.INVALID_GRADE),
                            ([("1449 Fizik", "A")], sc.CODE_NAME_CONFLICT)):
            with self.subTest(code=code):
                response = run([a01_like(IT)], THREE + [("Perniagaan", "A")] + extra, intake=JUL)
                self.assertEqual(response["student"]["readiness"], sr.CORRECTION_REQUIRED)
                self.assertIn(code, response["student"]["requires_correction"])
                self.assertIn(code, [i["code"] for i in response["student"]["issues"]])
                self.assertEqual(response["recommendation_status"], sr.PRELIMINARY)

    def test_conflicting_grades_keep_conservative_evidence_but_require_correction(self):
        response = run([a01_like(IT)], TWO + [("Perniagaan", "A"), ("Perniagaan", "G")], intake=JUL)
        self.assertEqual(response["student"]["credit_count"], 2, "the lower grade is used for the evidence")
        self.assertEqual(response["student"]["requires_correction"], [sc.CONFLICTING_GRADES])
        self.assertEqual(response["recommendation_status"], sr.PRELIMINARY)

    def test_issues_stay_visible_beside_a_confirmed_match(self):
        response = run([a01_like(IT)], THREE + [("XYZ", "A")], intake=JUL)
        self.assertEqual(ids(response["recommendations"]), [IT])
        self.assertEqual(response["recommendation_status"], sr.PRELIMINARY)
        self.assertEqual(response["student"]["issues"][0]["original_subject"], "XYZ")

    def test_no_fabricated_profile_bypass(self):
        prepared = ev.prepare_student(student(THREE))
        for raw in (prepared, {"qualification": "SPM", "exam_year": 2023, "profile_complete": True,
                               "grades": {"EKONOMI": "A", "GEOGRAFI": "A", "PERNIAGAAN": "A"}}):
            response = sr.recommend(uid=UID, student_input=raw, programs=[a01_like(IT)])
            self.assertEqual(response["student"]["readiness"], sr.INVALID_STUDENT_INPUT)

    def test_request_contract_errors(self):
        for kwargs, error in ((dict(uid=""), "uid_missing"), (dict(uid=None), "uid_missing"),
                              (dict(interests="IT"), "interests_invalid"), (dict(interests=["IT", 5]), "interests_invalid"),
                              (dict(intended_intake="July 2027"), "intended_intake_invalid"),
                              (dict(intended_intake=2027), "intended_intake_invalid")):
            response = sr.recommend(student_input=student(THREE), programs=[a01_like(IT)], **{"uid": UID, **kwargs})
            self.assertIn(error, response["request_errors"])
            self.assertEqual((response["recommendations"], response["recommendation_status"]), ([], sr.NOT_AVAILABLE))

    def test_the_profile_is_prepared_once_per_request(self):
        with mock.patch.object(ev, "prepare_student", wraps=ev.prepare_student) as prepare:
            run([a01_like(p) for p in (IT, MULTIMEDIA, ANIMATION)], THREE)
        self.assertEqual(prepare.call_count, 1)


# ----------------------------------------------------------------------------------------- intake
class IntakeTests(SafeCase):
    JAN_CONFIRMED = {"status": "confirmed", "intakes": [JANFEB]}

    def verified(self, pid=IT, intakes=(JANFEB, JUL), applicability=None, verification="verified", **extra):
        return a01_like(pid, intakes=intakes, verification=verification,
                        applicability=applicability or self.JAN_CONFIRMED, **extra)

    def test_january_confirmed_rules_never_silently_support_july(self):
        jan = run([self.verified()], THREE, intake=JANFEB)["recommendations"][0]
        self.assertEqual((jan["claim"], jan["intake"]["applicability"], jan["intake"]["availability"]),
                         ("verified", sr.APPLICABILITY_CONFIRMED, sr.OFFERED))
        july = run([self.verified()], THREE, intake=JUL)
        self.assertEqual(july["recommendations"], [])
        review = july["applicability_review"][0]
        self.assertEqual((review["intake"]["applicability"], review["reasons"][0]["code"]),
                         (sr.APPLICABILITY_OTHER_INTAKE, "APPLICABILITY_REVIEW_REQUIRED"))
        self.assertEqual(review["evaluation"]["outcome"], ev.VERIFIED_ACADEMIC_MATCH, "academic evidence kept")
        self.assertIn("applicability_review_required", [i["issue"] for i in july["programme_data_issues"]])

    def test_documented_provisional_baseline_is_distinguished(self):
        baseline = run([a01_like(IT)], THREE, intake=JUL)["recommendations"][0]     # baseline documents 2027-JUL
        self.assertEqual((baseline["claim"], baseline["intake"]["applicability"]),
                         ("provisional", sr.APPLICABILITY_PROVISIONAL_BASELINE))
        self.assertIn("INTAKE_PROVISIONAL_BASELINE", [e["code"] for e in baseline["explanations"]])
        other = run([a01_like(IT, intakes=(JANFEB, JUL))], THREE, intake=JANFEB)
        self.assertEqual((other["recommendations"], other["applicability_review"][0]["intake"]["applicability"]),
                         ([], sr.APPLICABILITY_BASELINE_OTHER_INTAKE))
        undocumented = run([programme(ARTS, "B50-FIVE-CREDITS")], THREE + [("Fizik", "A"), ("Kimia", "A")], intake=JUL)
        self.assertEqual(undocumented["applicability_review"][0]["intake"]["applicability"],
                         sr.APPLICABILITY_BASELINE_UNDOCUMENTED)
        confirmed_provisional = run([self.verified(verification="provisional", applicability={"status": "confirmed",
                                                                                                "intakes": [JUL]})],
                                    THREE, intake=JUL)["recommendations"][0]
        self.assertEqual((confirmed_provisional["claim"], confirmed_provisional["intake"]["applicability"]),
                         ("provisional", sr.APPLICABILITY_CONFIRMED))

    def test_programme_not_offered_and_explicit_conflicts(self):
        response = run([self.verified(intakes=(JANFEB,))], THREE, intake=OCT)
        self.assertEqual(response["recommendations"], [])
        entry = excluded(response, IT)
        self.assertEqual((entry["category"], entry["reasons"][0]["code"]),
                         (sr.EXCLUDED_AVAILABILITY, "PROGRAMME_NOT_OFFERED_FOR_INTAKE"))
        conflict = run([self.verified(intakes=(JANFEB,), applicability={"status": "confirmed", "intakes": [JUL]})],
                       THREE, intake=JUL)
        self.assertEqual(excluded(conflict, IT)["reasons"][0]["code"], "APPLICABILITY_CONFLICT")
        self.assertEqual(conflict["programme_data_issues"][0]["issue"], "applicability_conflict")
        october = run([self.verified(intakes=(OCT,), applicability={"status": "confirmed", "intakes": [OCT]})],
                      THREE, intake=OCT)["recommendations"][0]
        self.assertEqual(october["claim"], "verified")

    def test_missing_programme_intakes_never_reach_the_top_three(self):
        for intake in (JUL, None):
            with self.subTest(intake=intake):
                response = run([a01_like(IT, intakes=None), a01_like(MULTIMEDIA, intakes=())], THREE, intake=intake)
                self.assertEqual(response["recommendations"], [])
                self.assertEqual(ids(response["availability_unconfirmed"]), [IT, MULTIMEDIA])
                entry = response["availability_unconfirmed"][0]
                self.assertEqual((entry["intake"]["availability"], entry["evaluation"]["outcome"]),
                                 (sr.AVAILABILITY_UNCONFIRMED, ev.PROVISIONAL_ACADEMIC_MATCH))
                self.assertEqual({i["issue"] for i in response["programme_data_issues"]}, {"application_intakes_missing"})

    def test_missing_intake_selection_is_preliminary_browsing_only(self):
        response = run([self.verified()], THREE)
        item = response["recommendations"][0]
        self.assertEqual((item["claim"], item["intake"]["applicability"], item["intake"]["availability"]),
                         ("provisional", sr.APPLICABILITY_NOT_SELECTED, sr.AVAILABILITY_NOT_CHECKED))
        self.assertEqual((response["student"]["readiness"], response["recommendation_status"]), (sr.READY, sr.PRELIMINARY))
        self.assertIn("INTAKE_NOT_SELECTED", [e["code"] for e in item["explanations"]])

    def test_invalid_intake_selection_requires_correction(self):
        for bad in ("July 2027", "", 2027, ["2027-JUL"], "x" * 41):
            with self.subTest(bad=repr(bad)):
                response = run([self.verified()], THREE, intake=bad)
                self.assertEqual(response["intended_intake"]["status"], sr.INTAKE_INVALID)
                self.assertIn("intended_intake_invalid", response["request_errors"])
                self.assertEqual((response["recommendations"], response["recommendation_status"]), ([], sr.NOT_AVAILABLE))

    def test_tokens_are_matched_exactly_never_derived_from_registration_dates(self):
        for intended in ("2027-01", "2027-02", "2027-JAN", "2027-jan-feb", "JAN-FEB"):
            with self.subTest(intended=intended):
                response = run([self.verified()], THREE, intake=intended)
                self.assertEqual(response["recommendations"], [])
                self.assertEqual(excluded(response, IT)["category"], sr.EXCLUDED_AVAILABILITY)
        early, late = (self.verified(registration_date=d) for d in ("2027-01-02", "2027-02-27"))
        self.assertNotIn("registration_date", early)
        self.assertEqual(early, late, "registration dates are not part of the repository record")


    def test_not_listed_yet_is_preliminary_and_claims_no_availability(self):
        response = run([self.verified(), a01_like(MULTIMEDIA, intakes=(OCT,))], THREE + [("Matematik", "A")],
                       intake="NOT_YET_LISTED", interests=[COMPUTING])
        self.assertEqual((response["intended_intake"]["status"], response["recommendation_status"]),
                         (sr.INTAKE_NOT_LISTED, sr.PRELIMINARY))
        self.assertEqual(response["excluded"], [], "no programme is called unavailable for an unlisted intake")
        for item in candidates(response):
            self.assertEqual((item["claim"], item["intake"]["availability"], item["intake"]["applicability"]),
                             ("provisional", sr.AVAILABILITY_NOT_CHECKED, sr.APPLICABILITY_NOT_LISTED))
            self.assertIn("INTAKE_NOT_LISTED_YET", [e["code"] for e in item["explanations"]])


# ----------------------------------------------------------------------------------------- assessment trust (E4)
class AssessmentEvidenceTests(SafeCase):
    def evidence(self, record, uid=UID):
        return sr.assessment_evidence(record, uid)

    def test_server_validated_scores_including_zero_and_maximum(self):
        for score in (85, 0, 100, 33.5):
            with self.subTest(score=score):
                evidence = self.evidence(trusted(score))
                self.assertEqual((evidence["status"], evidence["trusted"], evidence["score"]),
                                 (sr.ASSESSMENT_SERVER_VALIDATED, True, float(score)))
                self.assertEqual(evidence["scope"], "student_wide")

    def test_browser_scored_and_demo_records_are_never_trusted(self):
        for record, status, reported in ((stored_assessment(17, 20), sr.ASSESSMENT_SELF_REPORTED, 85.0),
                                         (stored_assessment(0, 10), sr.ASSESSMENT_SELF_REPORTED, 0.0),
                                         (stored_assessment(10, 10, demo=True), sr.ASSESSMENT_DEMO, 100.0)):
            with self.subTest(status=status, reported=reported):
                evidence = self.evidence(record)
                self.assertEqual((evidence["status"], evidence["trusted"], evidence["score"], evidence["reported_score"]),
                                 (status, False, None, reported))
                self.assertEqual(evidence["provenance"]["scored_by"], "browser")

    def test_unmeasured_states_have_no_score(self):
        cases = [(None, sr.ASSESSMENT_NOT_ATTEMPTED), (sr.ASSESSMENT_RECORD_UNAVAILABLE, sr.ASSESSMENT_UNAVAILABLE),
                 (stored_assessment(5, 10, completed=False), sr.ASSESSMENT_INCOMPLETE),
                 (stored_assessment(0, 0), sr.ASSESSMENT_INCOMPLETE),
                 (dict(stored_assessment(5, 10), answers=[{"isCorrect": None}] + stored_assessment(5, 9)["answers"]),
                  sr.ASSESSMENT_INCOMPLETE),
                 (stored_assessment(5, 10, uid="someone-else"), sr.ASSESSMENT_INVALID),
                 (dict(stored_assessment(5, 10), score=150), sr.ASSESSMENT_INVALID),
                 (dict(stored_assessment(5, 10), isDemoMode="no"), sr.ASSESSMENT_INVALID),
                 (dict(stored_assessment(5, 10), answers=[{"isCorrect": "yes"}]), sr.ASSESSMENT_INVALID),
                 (dict(stored_assessment(5, 10), answers=[1, 2]), sr.ASSESSMENT_INVALID),
                 (stored_assessment(5, 21), sr.ASSESSMENT_INVALID), ("85", sr.ASSESSMENT_INVALID), (85, sr.ASSESSMENT_INVALID)]
        for record, status in cases:
            with self.subTest(status=status, record=repr(record)[:40]):
                evidence = self.evidence(record)
                self.assertEqual((evidence["status"], evidence["score"], evidence["trusted"]), (status, None, False))

    def test_no_client_controlled_trust_bypass(self):
        for record in (dict(stored_assessment(10, 10), serverValidated=True), dict(stored_assessment(10, 10), trusted=True),
                       {"uid": UID, "score": 90, "session_id": "s"}):
            self.assertEqual(self.evidence(record)["status"], sr.ASSESSMENT_INVALID)
        with self.assertRaises(TypeError):
            sr.ServerValidatedAssessment(object(), UID, 90, "s")
        forged = object.__new__(sr.ServerValidatedAssessment)
        self.assertEqual(self.evidence(forged)["status"], sr.ASSESSMENT_INVALID)
        record = trusted(90)
        with self.assertRaises(AttributeError):
            record.score = 100
        for bad in (trusted(90, uid="someone-else"), trusted(101), trusted(-1), trusted(True), trusted("90")):
            self.assertEqual(self.evidence(bad)["status"], sr.ASSESSMENT_INVALID)
        self.assertNotIn("assessment_score", sr.recommend.__code__.co_varnames[:sr.recommend.__code__.co_kwonlyargcount])
        with self.assertRaises(TypeError):
            sr.recommend(uid=UID, student_input=student(THREE), programs=[], assessment_score=85)


# ----------------------------------------------------------------------------------------- suitability index
class ComponentTests(SafeCase):
    STRONG = [("BM", "A"), ("Sejarah", "A"), ("Mathematics", "A"), ("English", "A"), ("Ekonomi", "A")]

    def item(self, programs, results, **kwargs):
        response = run(programs, results, intake=JUL, **kwargs)
        return {i["program_id"]: i for i in candidates(response)}, response

    def test_academic_suitability_uses_the_programmes_own_requirements(self):
        results = THREE + [("Matematik", "A"), ("Biologi", "C")]
        items, response = self.item([subject_rules(IT, "MATEMATIK"), subject_rules(ANIMATION, "BIOLOGI"),
                                     a01_like(MAINT)], results)
        self.assertEqual((items[IT]["components"]["academic"], items[ANIMATION]["components"]["academic"]), (100.0, 60.0))
        self.assertEqual(items[IT]["academic_basis"]["subjects"], [{"subject_id": "MATEMATIK", "grade": "A", "points": 100}])
        best = items[MAINT]["academic_basis"]
        self.assertEqual((best["basis"], len(best["subjects"])), ("best_results", 3), "credits-only rule: best three")
        self.assertIn("ACADEMIC_COMPONENT_BEST_RESULTS", [e["code"] for e in items[MAINT]["explanations"]])
        self.assertEqual(response["ranking"]["distinguishing_components"], ["academic"])

    def test_interest_mapping_is_explicit_and_never_a_default(self):
        items, response = self.item([a01_like(IT), a01_like(MULTIMEDIA), a01_like(MAINT)], THREE,
                                    interests=[COMPUTING, "Information Technology", "Computing"])
        self.assertEqual({p: i["components"]["interest"] for p, i in items.items()},
                         {IT: 100.0, MULTIMEDIA: 0.0, MAINT: 0.0})
        self.assertEqual(response["interests"]["canonical"], [COMPUTING])
        self.assertEqual(response["interests"]["ignored"], ["Information Technology", "Computing"])
        none, response = self.item([a01_like(IT)], THREE, interests=["Information Technology"])
        self.assertIsNone(none[IT]["components"]["interest"], "a keyword never counts; no 70 default")
        self.assertEqual(response["ranking"]["interest_basis"], "not_declared")
        unmapped, _ = self.item([a01_like(IT, pathway_category="Space Science")], THREE, interests=[COMPUTING])
        self.assertIsNone(unmapped[IT]["components"]["interest"], "an unmapped programme is not scored 0")
        self.assertNotIn("evaluate_interest_match", MODULE_FILE.read_text(encoding="utf-8"))

    def test_field_scores_only_and_never_the_overall_score(self):
        record = trusted(90, fields={COMPUTING: 80.0})
        items, response = self.item([a01_like(IT), a01_like(NETWORKING)], THREE, interests=[COMPUTING], record=record)
        score = items[IT]["score"]
        self.assertEqual((score["basis"], score["maximum"], score["components"]["assessment"]),
                         ("academic_interest_assessment", 100, 80.0))
        academic = items[IT]["components"]["academic"]
        self.assertEqual(score["value"], round(0.35 * academic + 0.35 * 100 + 0.30 * 80, 2))
        overall_only, _ = self.item([a01_like(IT)], THREE, interests=[COMPUTING], record=trusted(90))
        self.assertIsNone(overall_only[IT]["components"]["assessment"], "the overall score never differentiates")
        self.assertEqual(response["assessment"]["field_scores"], {COMPUTING: 80.0})

    def test_assessment_evidence_not_covering_every_candidate_is_not_used_for_ordering(self):
        record = trusted(70, fields={COMPUTING: 100.0})
        items, response = self.item([a01_like(IT), a01_like(MULTIMEDIA)], THREE, interests=[COMPUTING, CREATIVE],
                                    record=record)
        self.assertEqual(response["ranking"]["components_used"], ["academic", "interest"])
        self.assertEqual(response["ranking"]["not_comparable"], ["assessment"])
        self.assertEqual(items[IT]["score"]["not_comparable"], ["assessment"])
        self.assertEqual(items[MULTIMEDIA]["score"]["missing_evidence"], ["assessment"])
        self.assertIn("ASSESSMENT_NOT_COMPARABLE", [e["code"] for e in items[IT]["explanations"]])
        self.assertEqual(response["ranking"]["status"], sr.ALL_TIED, "equal on every comparable component, within the limit")

    def test_partial_bases_and_no_weight_redistribution(self):
        cases = [([COMPUTING], None, "academic_interest", 70), ([], trusted(80, fields={COMPUTING: 80.0}),
                                                               "academic_assessment", 65), ([], None, "academic_only", 35)]
        for interests, record, basis, maximum in cases:
            with self.subTest(basis=basis):
                items, _ = self.item([a01_like(IT)], THREE, interests=interests, record=record)
                score = items[IT]["score"]
                self.assertEqual((score["basis"], score["maximum"], score["complete"], score["match_percentage"]),
                                 (basis, maximum, False, None))
                parts = {"academic": 0.35, "interest": 0.35, "assessment": 0.30}
                expected = sum(w * score["components"][n] for n, w in parts.items() if score["components"][n] is not None)
                self.assertEqual(score["value"], round(expected, 2))

    def test_genuine_zero_components_are_valid(self):
        items, _ = self.item([a01_like(IT)], THREE, interests=[CREATIVE], record=trusted(0, fields={COMPUTING: 0.0}))
        self.assertEqual((items[IT]["components"]["interest"], items[IT]["components"]["assessment"]), (0.0, 0.0))
        self.assertEqual(sr.suitability(40, 0, 0)["value"], 14.0)
        for bad in ((101, None, None), (50, -1, None), (50, None, "80"), (None, 50, 50), (50, True, None)):
            with self.assertRaises(ValueError):
                sr.suitability(*bad)

    def test_self_reported_and_demo_scores_never_enter_the_index(self):
        for record in (stored_assessment(20, 20), stored_assessment(20, 20, demo=True)):
            items, response = self.item([a01_like(IT)], THREE, interests=[COMPUTING], record=record)
            self.assertEqual((items[IT]["score"]["basis"], items[IT]["components"]["assessment"]), ("academic_interest", None))
            self.assertEqual(response["ranking"]["assessment_basis"], "not_used")
            self.assertIn("ASSESSMENT_NOT_USED", [e["code"] for e in items[IT]["explanations"]])

    def test_demonstration_assessments_are_labelled(self):
        items, response = self.item([a01_like(IT)], THREE, interests=[COMPUTING], demo=True,
                                    record=trusted(60, fields={COMPUTING: 66.67}, demonstration=True))
        self.assertTrue(response["assessment"]["demonstration"])
        self.assertIn("DEMONSTRATION_ASSESSMENT", [e["code"] for e in items[IT]["explanations"]])

    def test_demonstration_scores_never_count_outside_the_local_demonstration(self):
        record = trusted(100, fields={COMPUTING: 100.0}, demonstration=True)
        items, response = self.item([a01_like(IT)], THREE, interests=[COMPUTING], record=record)
        self.assertEqual((response["assessment"]["status"], response["assessment"]["trusted"]),
                         (sr.ASSESSMENT_DEMONSTRATION_EXCLUDED, False))
        self.assertEqual((items[IT]["components"]["assessment"], response["ranking"]["assessment_basis"]),
                         (None, "not_used"))
        self.assertIn("ASSESSMENT_DEMONSTRATION_EXCLUDED", [e["code"] for e in items[IT]["explanations"]])
        self.assertEqual(response["assessment"]["field_scores"], {}, "the synthetic scores are not even reported")

    def test_an_assessment_for_other_interests_is_stale_and_not_used(self):
        record = trusted(90, fields={CREATIVE: 100.0}, assessed=[CREATIVE])
        items, response = self.item([a01_like(IT)], THREE, interests=[COMPUTING], record=record)
        self.assertEqual((response["assessment"]["status"], response["assessment"]["trusted"]),
                         (sr.ASSESSMENT_STALE, False))
        self.assertIsNone(items[IT]["components"]["assessment"])
        self.assertIn("ASSESSMENT_STALE", [e["code"] for e in items[IT]["explanations"]])
        same = trusted(90, fields={COMPUTING: 100.0}, assessed=[COMPUTING])
        items, response = self.item([a01_like(IT)], THREE, interests=[COMPUTING], record=same)
        self.assertEqual((response["assessment"]["status"], items[IT]["components"]["assessment"]),
                         (sr.ASSESSMENT_SERVER_VALIDATED, 100.0))

    def test_no_aptitude_claims_and_no_default_scores(self):
        for record in (None, stored_assessment(17, 20), trusted(85), trusted(0, fields={COMPUTING: 0.0})):
            text = json.dumps(run([a01_like(p) for p in (IT, MULTIMEDIA)], THREE, record=record, intake=JUL)).lower()
            for phrase in ("aptitude for", "strong aptitude", "strong match", "excellent"):
                self.assertNotIn(phrase, text)
        source = MODULE_FILE.read_text(encoding="utf-8")
        for default in ("85.0", "score = 85", "or 85", "70.0", "max(50", "min(98", "+ 5.0"):
            self.assertNotIn(default, source)
        floats = {n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and type(n.value) is float}
        self.assertTrue(floats <= {0.35, 0.30, 100.0}, floats)

    def test_eligibility_is_independent_of_assessment_and_interest_evidence(self):
        programs = [a01_like(IT), programme(ARTS, "B50-FIVE-CREDITS"), programme(U50, "U50-UNRESOLVED")]
        outcomes = set()
        for record in (None, stored_assessment(0, 10), trusted(100, fields={COMPUTING: 100.0}), trusted(0),
                       sr.ASSESSMENT_RECORD_UNAVAILABLE):
            for interests in ([], [COMPUTING], [CREATIVE]):
                response = run(programs, THREE, record=record, intake=JUL, interests=interests)
                outcomes.add(json.dumps([sorted(ids(candidates(response))), ids(response["applicability_review"]),
                                         [(e["program_id"], e["evaluation"]["outcome"]) for e in response["excluded"]],
                                         ids(response["requirements_not_established"])]))
        self.assertEqual(len(outcomes), 1)


class RankingTests(SafeCase):
    GRADED = THREE + [("Matematik", "A"), ("Fizik", "B"), ("Biologi", "B")]

    def test_ties_share_a_rank_and_are_never_broken_alphabetically(self):
        programs = [subject_rules(IT, "MATEMATIK"), subject_rules(NETWORKING, "FIZIK"), subject_rules(ANIMATION, "BIOLOGI")]
        response = run(programs, self.GRADED, intake=JUL)
        self.assertEqual([(i["program_id"], i["rank"], i["tied"]) for i in response["recommendations"]],
                         [(IT, 1, False), (ANIMATION, 2, True), (NETWORKING, 2, True)])
        self.assertIn("TIED", [e["code"] for e in response["recommendations"][1]["explanations"]])
        for permutation in itertools.permutations(programs):
            self.assertEqual(json.dumps(run(list(permutation), self.GRADED, intake=JUL)), json.dumps(response))

    def test_a_tie_is_never_split_at_the_limit(self):
        programs = [subject_rules(IT, "MATEMATIK"), subject_rules(NETWORKING, "FIZIK"), subject_rules(ANIMATION, "BIOLOGI"),
                    subject_rules(MULTIMEDIA, "BIOLOGI"), subject_rules(MAINT, "FIZIK")]
        response = run(programs, self.GRADED, intake=JUL)
        self.assertEqual(ids(response["recommendations"]), [IT], "fewer than three rather than an arbitrary pick")
        cutoff = response["unranked_eligible"]
        self.assertEqual(len(cutoff), 4)
        self.assertTrue(all(i["tied_at_cutoff"] and i["rank"] is None for i in cutoff))
        self.assertIn("TIED_AT_CUTOFF", [e["code"] for e in cutoff[0]["explanations"]])

    def test_no_distinguishing_evidence_is_explicitly_unranked(self):
        response = run([a01_like(p) for p in (NETWORKING, ANIMATION, IT, MULTIMEDIA)], THREE, intake=JUL)
        self.assertEqual((response["ranking"]["status"], response["recommendations"]), (sr.UNRANKED, []))
        self.assertEqual(len(response["unranked_eligible"]), 4)
        self.assertEqual(response["ranking"]["distinguishing_components"], [])
        self.assertIn("NOT_RANKED", [e["code"] for e in response["unranked_eligible"][0]["explanations"]])

    def test_top_group_larger_than_the_limit_is_tied_at_top(self):
        programs = [subject_rules(p, "MATEMATIK") for p in (IT, NETWORKING, MULTIMEDIA, ANIMATION)] + [
            subject_rules(COMPUTER_FOUNDATION, "BIOLOGI"), subject_rules(MAINT, "MATEMATIK")]
        response = run(programs, self.GRADED, intake=JUL, interests=[COMPUTING, CREATIVE])
        self.assertEqual((response["ranking"]["status"], response["recommendations"]), (sr.TIED_AT_TOP, []))
        self.assertEqual(sorted(ids(i for i in response["unranked_eligible"] if i["tied_at_cutoff"])),
                         sorted([IT, NETWORKING, MULTIMEDIA, ANIMATION]))
        self.assertEqual(ids(response["explore_other_programmes"]), [MAINT])

    def test_only_selected_interests_are_ranked_and_fewer_than_three_when_supported(self):
        response = run([a01_like(p) for p in (IT, NETWORKING, MULTIMEDIA, MAINT)], THREE, intake=JUL,
                       interests=[COMPUTING])
        self.assertEqual([(i["program_id"], i["rank"], i["tied"]) for i in response["recommendations"]],
                         [(IT, 1, True), (NETWORKING, 1, True)])
        self.assertEqual((response["ranking"]["status"], response["ranking"]["scope"]),
                         (sr.ALL_TIED, sr.SCOPE_SELECTED_INTERESTS))
        self.assertEqual(response["unranked_eligible"], [])
        explore = response["explore_other_programmes"]
        self.assertEqual(sorted(ids(explore)), sorted([MULTIMEDIA, MAINT]), "eligible, outside the selected interests")
        self.assertTrue(all(i["rank"] is None and i["components"]["interest"] == 0.0 for i in explore))
        self.assertIn("EXPLORE_OTHER_PROGRAMME", [e["code"] for e in explore[0]["explanations"]])

    def test_a_better_academic_match_outside_the_interests_is_never_ranked_above_them(self):
        programs = [subject_rules(IT, "BIOLOGI"), subject_rules(MAINT, "MATEMATIK"), subject_rules(MULTIMEDIA, "FIZIK")]
        response = run(programs, self.GRADED, intake=JUL, interests=[COMPUTING])
        self.assertEqual(ids(response["recommendations"]), [IT], "one interest match: one recommendation, never padded")
        self.assertEqual(response["ranking"]["status"], sr.SINGLE_CANDIDATE)
        self.assertEqual(sorted(ids(response["explore_other_programmes"])), sorted([MAINT, MULTIMEDIA]))
        self.assertGreater(excluded(response, MAINT, "explore_other_programmes")["components"]["academic"],
                           response["recommendations"][0]["components"]["academic"])

    def test_no_interest_selected_ranks_every_eligible_programme(self):
        programs = [subject_rules(IT, "MATEMATIK"), subject_rules(MAINT, "BIOLOGI")]
        response = run(programs, self.GRADED, intake=JUL)
        self.assertEqual([(i["program_id"], i["rank"]) for i in response["recommendations"]], [(IT, 1), (MAINT, 2)])
        self.assertEqual((response["ranking"]["scope"], response["explore_other_programmes"]), (sr.SCOPE_ALL_ELIGIBLE, []))
        self.assertIn("INTERESTS_NOT_SELECTED", [e["code"] for e in response["recommendations"][0]["explanations"]])

    def test_assessment_orders_fields_within_the_selected_interests(self):
        programs = [a01_like(p) for p in (IT, MULTIMEDIA, MAINT)]
        record = trusted(50, fields={COMPUTING: 33.33, CREATIVE: 100.0})
        response = run(programs, THREE, intake=JUL, interests=[COMPUTING, CREATIVE], record=record)
        self.assertEqual([(i["program_id"], i["rank"]) for i in response["recommendations"]], [(MULTIMEDIA, 1), (IT, 2)])
        self.assertEqual(response["ranking"]["components_used"], ["academic", "interest", "assessment"],
                         "an unrelated programme without an assessment score no longer removes the assessment")
        self.assertEqual((response["ranking"]["distinguishing_components"], response["ranking"]["assessment_basis"]),
                         (["assessment"], "field_scores"))
        top = response["recommendations"][0]["score"]
        self.assertEqual({b["component"]: (b["used"], b["points"]) for b in top["breakdown"]},
                         {"academic": (True, round(0.35 * top["components"]["academic"], 2)),
                          "interest": (True, 35.0), "assessment": (True, 30.0)})
        self.assertEqual(sum(b["points"] for b in top["breakdown"]), top["value"])
        explore = response["explore_other_programmes"][0]
        self.assertEqual((explore["program_id"], explore["score"]["basis"]), (MAINT, "academic_interest"))

    def test_demonstration_scores_are_kept_apart_from_genuine_evidence(self):
        programs = [a01_like(p) for p in (IT, MULTIMEDIA)]
        fields = {COMPUTING: 33.33, CREATIVE: 100.0}
        genuine = run(programs, THREE, intake=JUL, interests=[COMPUTING, CREATIVE], record=trusted(50, fields=fields))
        demo = run(programs, THREE, intake=JUL, interests=[COMPUTING, CREATIVE], demo=True,
                   record=trusted(50, fields=fields, demonstration=True))
        self.assertEqual((genuine["ranking"]["assessment_basis"], genuine["ranking"]["assessment_demonstration"]),
                         ("field_scores", False))
        self.assertEqual((demo["ranking"]["assessment_basis"], demo["ranking"]["assessment_demonstration"]),
                         ("demonstration_field_scores", True))
        self.assertTrue(all(i["score"]["assessment_demonstration"] for i in demo["recommendations"]))
        self.assertFalse(any(i["score"]["assessment_demonstration"] for i in genuine["recommendations"]))

    def test_single_and_no_candidates(self):
        single = run([a01_like(IT)], THREE, intake=JUL)
        self.assertEqual((single["ranking"]["status"], ids(single["recommendations"])), (sr.SINGLE_CANDIDATE, [IT]))
        none = run([a01_like(IT)], TWO, intake=JUL)
        self.assertEqual((none["ranking"]["status"], none["recommendations"], none["unranked_eligible"]),
                         (sr.NO_CANDIDATES, [], []))

    def test_verified_recommendations_rank_before_provisional(self):
        verified = a01_like(MULTIMEDIA, verification="verified", applicability={"status": "confirmed", "intakes": [JUL]})
        response = run([a01_like(IT), verified], THREE, intake=JUL, interests=[COMPUTING, CREATIVE])
        self.assertEqual([(i["program_id"], i["claim"], i["rank"]) for i in response["recommendations"]],
                         [(MULTIMEDIA, "verified", 1), (IT, "provisional", 2)])

    def test_scores_never_override_eligibility_or_reach_provisional_lists(self):
        programs = [a01_like(IT), programme(ARTS, "B50-FIVE-CREDITS"), programme(U50, "U50-UNRESOLVED")]
        response = run(programs, THREE, intake=JUL, interests=["Business Management & Logistics", COMPUTING],
                       record=trusted(100, fields={"Business Management & Logistics": 100.0}))
        self.assertEqual(ids(candidates(response)), [IT])
        self.assertNotIn(ARTS, ids(candidates(response)), "an unmet programme is never promoted by its score")


class PredictiveGuidanceTests(SafeCase):
    def test_form_4_5_grades_give_preparation_guidance_only(self):
        programs = [a01_like(IT), programme(ARTS, "B50-FIVE-CREDITS"), programme(U50, "U50-UNRESOLVED"),
                    programme(T07, "T07-SCIENCE-ALTERNATIVES")]
        response = run(programs, THREE, intake="NOT_YET_LISTED", interests=[COMPUTING], evidence=sr.EVIDENCE_SCHOOL,
                       record=trusted(90, fields={COMPUTING: 90.0}))
        self.assertEqual(response["recommendation_status"], sr.PREDICTIVE)
        for name in ("recommendations", "unranked_eligible", "conditional_alternatives", "excluded"):
            self.assertEqual(response[name], [], name)
        guidance = {g["program_id"]: g for g in response["predictive_guidance"]}
        self.assertEqual({p: g["guidance_status"] for p, g in guidance.items()},
                         {IT: sr.ON_TRACK, ARTS: sr.BELOW_PUBLISHED_MINIMUM, U50: sr.REQUIREMENTS_NOT_ESTABLISHED,
                          T07: sr.BELOW_PUBLISHED_MINIMUM})
        self.assertEqual((guidance[IT]["interest_match"], guidance[ARTS]["interest_match"]), (True, False))
        self.assertEqual(guidance[ARTS]["evaluation"]["unmet_requirements"][0]["kind"], "min_credits")
        self.assertNotIn("score", guidance[IT], "no suitability score for school grades")
        text = json.dumps(response).lower()
        for phrase in ("eligible", "qualif"):
            self.assertNotIn(phrase, response["notice"].lower().replace("not spm results", ""))
        self.assertIn("not spm results", response["notice"].lower())
        self.assertNotIn("final", text.replace('"finally"', ""))

    def test_missing_school_grades_ask_for_information_not_failure(self):
        response = run([a01_like(IT)], [("BM", "C"), ("Ekonomi", "A")], complete=False, evidence=sr.EVIDENCE_SCHOOL)
        self.assertEqual(response["predictive_guidance"][0]["guidance_status"], sr.MORE_INFORMATION_NEEDED)

    def test_an_unknown_evidence_type_is_a_request_error(self):
        response = run([a01_like(IT)], THREE, evidence="verified_spm")
        self.assertIn("evidence_type_invalid", response["request_errors"])
        self.assertEqual(response["recommendation_status"], sr.NOT_AVAILABLE)


# ----------------------------------------------------------------------------------------- compatibility and safety
class CompatibilityTests(SafeCase):
    def test_repository_default_output_is_unchanged_and_eligibility_opt_in_is_a_copy(self):
        for pid, record in LEGACY.items():
            document = dict(record, status="active", eligibility=copy.deepcopy(FIXTURES["A01-MIN-CREDITS"]))
            default = repo.normalize_program(pid, document)
            self.assertNotIn("eligibility", default)
            self.assertEqual(default, repo.normalize_program(pid, dict(record, status="active")))
            opted = repo.normalize_program(pid, document, include_eligibility=True)
            self.assertEqual({k: v for k, v in opted.items() if k != "eligibility"}, default)
            self.assertEqual(opted["eligibility"], document["eligibility"])
            self.assertIsNot(opted["eligibility"], document["eligibility"])

    def test_structured_loader_uses_the_repository_with_eligibility(self):
        listing = repo.ProgramListing(programs=[a01_like(IT), dict(a01_like(MULTIMEDIA), status="archived")], invalid_ids=())
        with mock.patch.object(repo, "list_programs", return_value=listing) as list_programs:
            programs = sr.load_structured_programs()
        list_programs.assert_called_once_with(include_archived=False, include_eligibility=True)
        self.assertEqual(ids(programs), [IT])
        with mock.patch.object(repo, "list_programs", side_effect=repo.ProgramRepositoryUnavailable()):
            with self.assertRaises(legacy.RecommendationDataUnavailable):
                sr.load_structured_programs()
        with mock.patch.object(repo, "list_programs", return_value=repo.ProgramListing(programs=[], invalid_ids=())):
            with self.assertRaises(legacy.ProgramCatalogueEmpty):
                sr.load_structured_programs()

    def test_the_live_formula_and_path_are_unchanged(self):
        record = programme(IT)
        live = legacy.evaluate_programs([record], [], student(THREE)["results"], None)[0].recommendation
        self.assertEqual(live["score_breakdown"]["assessment"], 85, "live default unchanged (E4 open in the legacy path)")
        self.assertGreaterEqual(live["match_percentage"], 50)
        # Student Batch 2: only the flag-gated route uses the structured path; the legacy route does not.
        # M5-1: matched on the module import (admin_system.py reads only the route's on/off switch for System
        # Information, which never computes a recommendation).
        users = [p.name for p in sorted((BACKEND_DIR / "routes").glob("*.py"))
                 if re.search(r"services import structured_recommendation\b|services\.structured_recommendation\b",
                              p.read_text(encoding="utf-8"))]
        self.assertEqual(users, ["student_recommendations.py"])
        for path in (BACKEND_DIR / "routes" / "assessment.py", BACKEND_DIR / "main.py",
                     BACKEND_DIR / "services" / "recommendation_service.py"):
            text = path.read_text(encoding="utf-8")
            for name in ("structured_recommendation", "eligibility_evaluator", "include_eligibility",
                         "ServerValidatedAssessment"):
                self.assertNotIn(name, text, path.name)

    def test_the_component_is_pure(self):
        tree = ast.parse(MODULE_FILE.read_text(encoding="utf-8"))
        imported = {alias.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for alias in n.names}
        imported |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertEqual(imported, {"re", "typing", "services"})
        source = MODULE_FILE.read_text(encoding="utf-8")
        for forbidden in ("firebase", "firestore.client", "initialize_firebase", "requests", "urllib", "socket",
                          "openai", "gemini", "ollama", "chroma", "rag_orchestrator", "testplan", "open(", ".json"):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
