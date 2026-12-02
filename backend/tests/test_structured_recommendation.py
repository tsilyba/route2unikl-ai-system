# backend/tests/test_structured_recommendation.py
"""
Milestone M4-3D3D: the controlled (inactive) structured recommendation path (services/structured_recommendation.py),
with E3 student-data handling, intended-intake matching, assessment trust (E4) and the suitability index.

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


def trusted(score, uid=UID):
    return sr._server_validated_assessment(uid, score, "session-1")      # the explicit internal test boundary


def run(programs, results=None, *, complete=True, intake=None, interests=(), record=None, uid=UID, raw=None):
    return sr.recommend(uid=uid, student_input=raw if raw is not None else student(results, complete),
                        interests=list(interests), intended_intake=intake, assessment_record=record, programs=programs)


THREE = [("BM", "C"), ("Sejarah", "E"), ("Ekonomi", "A"), ("Geografi", "C")]       # three credits
TWO = [("BM", "D"), ("Sejarah", "E"), ("Ekonomi", "A"), ("Geografi", "C")]         # two credits


def a01_like(pid, **kwargs):
    """A01 fixture rules: provisional, applicability unconfirmed with the documented baseline intake 2027-JUL."""
    return programme(pid, "A01-MIN-CREDITS", **kwargs)


def ids(items):
    return [i["program_id"] for i in items]


def excluded(response, pid):
    return next(e for e in response["excluded"] if e["program_id"] == pid)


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
                         (sr.EXCLUDED_STUDENT, ev.ACADEMIC_REQUIREMENTS_NOT_MET))

    def test_failed_bm_or_sejarah_excludes_every_positive_recommendation(self):
        for failing in (("BM", "G"), ("Sejarah", "G"), ("Sejarah", "TH")):
            with self.subTest(failing=failing):
                results = [r for r in THREE if r[0] != failing[0]] + [failing]
                response = run([a01_like(IT), programme(ARTS, "B50-FIVE-CREDITS")], results + [("Fizik", "A"), ("Kimia", "A")])
                self.assertEqual(response["recommendations"] + response["conditional_alternatives"], [])
                self.assertEqual(excluded(response, IT)["evaluation"]["general_policy_outcome"], ev.NOT_MET)

    def test_missing_bm_or_sejarah_requests_information(self):
        response = run([a01_like(IT)], [("BM", "C"), ("Ekonomi", "A"), ("Geografi", "C")], complete=False)
        self.assertEqual(response["student"]["readiness"], sr.PROFILE_INCOMPLETE)
        self.assertEqual(excluded(response, IT)["evaluation"]["outcome"], ev.INSUFFICIENT_STUDENT_INFORMATION)
        no_grade = run([a01_like(IT)], THREE[:1] + [("Sejarah", None)] + THREE[2:])
        self.assertEqual(excluded(no_grade, IT)["evaluation"]["outcome"], ev.INSUFFICIENT_STUDENT_INFORMATION)
        self.assertEqual(no_grade["student"]["readiness"], sr.CORRECTION_REQUIRED)

    def test_unknown_and_historical_subjects_create_no_credits(self):
        response = run([a01_like(IT)], TWO + [("XYZ", "A"), ("Applied Science", "A")])
        self.assertEqual(response["student"]["credit_count"], 2)
        self.assertEqual(response["recommendations"], [])
        self.assertEqual(excluded(response, IT)["evaluation"]["outcome"], ev.INVALID_STUDENT_INFORMATION)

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
        self.assertTrue(all(e["category"] == sr.EXCLUDED_PROGRAMME for e in response["excluded"]))

    def test_a_missing_eligibility_object_never_falls_back_to_legacy_criteria(self):
        record = programme(ANIMATION)
        self.assertIsNone(record["eligibility"])
        self.assertEqual(legacy.evaluate_academic_match(student(THREE + [("English", "A")])["results"], record)["status"],
                         legacy.ELIGIBLE, "the legacy fields alone would accept this student")
        response = run([record], THREE + [("English", "A")])
        self.assertEqual(response["recommendations"], [])
        self.assertEqual(excluded(response, ANIMATION)["evaluation"]["reasons"][0], "RULES_MISSING")

    def test_archived_programmes_are_excluded(self):
        response = run([a01_like(IT, status="archived"), a01_like(MULTIMEDIA)], THREE)
        self.assertEqual(ids(response["recommendations"]), [MULTIMEDIA])
        self.assertEqual(excluded(response, IT)["reasons"][0]["code"], "PROGRAMME_ARCHIVED")

    def test_strict_top_three_never_padded(self):
        pids = [IT, MULTIMEDIA, ANIMATION, NETWORKING, MAINT]
        five = run([a01_like(p) for p in pids], THREE, intake=JUL)
        self.assertEqual(len(five["recommendations"]), 3)
        for count in (0, 1, 2):
            with self.subTest(count=count):
                programs = [a01_like(p) for p in pids[:count]] + [programme(ARTS, "B50-FIVE-CREDITS")]
                self.assertEqual(len(run(programs, THREE)["recommendations"]), count)

    def test_conditional_candidates_are_separate_and_never_pad(self):
        t07 = lambda pid: programme(pid, "T07-SCIENCE-ALTERNATIVES")
        results = [("BM", "C"), ("Sejarah", "E"), ("Mathematics", "C"), ("English", "E"), ("Biology", "C"),
                   ("Ekonomi", "C"), ("Geografi", "C")]
        response = run([a01_like(IT), t07(T07), t07(NURSING), t07(MULTIMEDIA)], results)
        self.assertEqual(ids(response["recommendations"]), [IT])
        self.assertEqual(len(response["conditional_alternatives"]), 3)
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
class SuitabilityTests(SafeCase):
    STRONG = [("BM", "A"), ("Sejarah", "A"), ("Mathematics", "A"), ("English", "A"), ("Ekonomi", "A")]

    def item(self, results, interests=(), record=None, pid=IT, intake=JUL):
        return run([a01_like(pid)], results, interests=interests, record=record, intake=intake)["recommendations"][0]

    def test_complete_index_uses_the_original_weights_without_floor_ceiling_or_bonus(self):
        item = self.item(THREE, ["Computing & Digital Technology"], trusted(85))
        academic = sr.academic_score(ev.prepare_student(student(THREE)).grades)
        interest = legacy.evaluate_interest_match(["Computing & Digital Technology"], a01_like(IT))
        self.assertGreaterEqual(interest, 90, "the legacy +5 bonus would apply here")
        expected = round(0.35 * academic + 0.35 * interest + 0.30 * 85, 2)
        self.assertEqual((item["score"]["basis"], item["score"]["maximum"], item["score"]["value"],
                          item["score"]["match_percentage"]), ("academic_interest_assessment", 100, expected, expected))
        self.assertEqual(item["score"]["components"]["assessment"], 85.0, "no +5 bonus")
        high = self.item(self.STRONG, ["Computing & Digital Technology"], trusted(100))
        self.assertGreater(high["score"]["value"], 98, "no 98 ceiling")
        low = sr.suitability(52, 58, 0)
        self.assertLess(low["value"], 50, "no 50 floor")
        self.assertEqual(low["value"], round(0.35 * 52 + 0.35 * 58, 2))

    def test_partial_bases_and_no_weight_redistribution(self):
        academic = sr.academic_score(ev.prepare_student(student(THREE)).grades)
        interest = legacy.evaluate_interest_match(["Multimedia"], a01_like(IT))
        cases = [(["Multimedia"], None, "academic_interest", 70, 0.35 * academic + 0.35 * interest),
                 ([], trusted(80), "academic_assessment", 65, 0.35 * academic + 0.30 * 80),
                 ([], None, "academic_only", 35, 0.35 * academic)]
        for interests, record, basis, maximum, value in cases:
            with self.subTest(basis=basis):
                score = self.item(THREE, interests, record)["score"]
                self.assertEqual((score["basis"], score["maximum"], score["complete"]), (basis, maximum, False))
                self.assertEqual((score["value"], score["partial_score"], score["match_percentage"]),
                                 (round(value, 2), round(value, 2), None))

    def test_missing_interests_are_unavailable_never_seventy(self):
        score = self.item(THREE, [], trusted(60))["score"]
        self.assertIsNone(score["components"]["interest"])
        self.assertNotIn(70.0, score["components"].values())
        response = run([a01_like(IT)], THREE, intake=JUL)
        self.assertEqual(response["ranking"]["interest_basis"], "not_declared")

    def test_genuine_zero_components_are_valid(self):
        zero = self.item(THREE, ["Information Technology"], trusted(0))["score"]
        self.assertEqual((zero["basis"], zero["components"]["assessment"]), ("academic_interest_assessment", 0.0))
        self.assertEqual(sr.suitability(40, 0, 0)["value"], 14.0)
        for bad in ((101, None, None), (50, -1, None), (50, None, "80"), (None, 50, 50), (50, True, None)):
            with self.assertRaises(ValueError):
                sr.suitability(*bad)

    def test_self_reported_and_demo_scores_never_enter_the_index(self):
        for record in (stored_assessment(20, 20), stored_assessment(20, 20, demo=True)):
            response = run([a01_like(IT)], THREE, interests=["Multimedia"], record=record, intake=JUL)
            score = response["recommendations"][0]["score"]
            self.assertEqual((score["basis"], score["components"]["assessment"]), ("academic_interest", None))
            self.assertEqual(response["ranking"]["assessment_basis"], "not_used")
            self.assertIn("ASSESSMENT_NOT_USED", [e["code"] for e in response["recommendations"][0]["explanations"]])

    def test_no_aptitude_claims_and_no_default_scores(self):
        for record in (None, stored_assessment(17, 20), trusted(85), trusted(0)):
            text = json.dumps(run([a01_like(p) for p in (IT, MULTIMEDIA)], THREE, record=record, intake=JUL)).lower()
            for phrase in ("aptitude for", "strong aptitude", "strong match", "excellent"):
                self.assertNotIn(phrase, text)
        source = MODULE_FILE.read_text(encoding="utf-8")
        for default in ("85.0", "score = 85", "or 85", "70.0", "max(50", "min(98", "+ 5.0"):
            self.assertNotIn(default, source)
        floats = {n.value for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Constant) and type(n.value) is float}
        self.assertTrue(floats <= {0.35, 0.30, 100.0}, floats)

    def test_eligibility_is_independent_of_assessment_evidence(self):
        programs = [a01_like(IT), programme(ARTS, "B50-FIVE-CREDITS"), programme(U50, "U50-UNRESOLVED")]
        outcomes = set()
        for record in (None, stored_assessment(0, 10), trusted(100), trusted(0), sr.ASSESSMENT_RECORD_UNAVAILABLE):
            response = run(programs, THREE, record=record, intake=JUL)
            outcomes.add(json.dumps([ids(response["recommendations"]), ids(response["applicability_review"]),
                                     [(e["program_id"], e["evaluation"]["outcome"]) for e in response["excluded"]]]))
        self.assertEqual(len(outcomes), 1)

    def test_a_common_assessment_score_does_not_reorder_candidates(self):
        orders = []
        for record in (None, trusted(0), trusted(55), trusted(100)):
            response = run([a01_like(p) for p in (IT, MULTIMEDIA, ANIMATION, NETWORKING)], THREE,
                           interests=["Multimedia", "Animation"], record=record, intake=JUL)
            orders.append(ids(response["recommendations"]))
        self.assertEqual(len({tuple(o) for o in orders}), 1, orders)

    def test_a_consistent_basis_across_compared_candidates(self):
        response = run([a01_like(p) for p in (IT, MULTIMEDIA, ANIMATION)], THREE, interests=["Multimedia"], intake=JUL)
        self.assertEqual({i["score"]["basis"] for i in response["recommendations"]}, {response["ranking"]["basis"]})

    def test_deterministic_tie_breaking_and_output(self):
        programs = [a01_like(p) for p in (NETWORKING, ANIMATION, IT, MULTIMEDIA)]
        first = run(programs, THREE, intake=JUL)
        self.assertEqual(len({i["score"]["value"] for i in first["recommendations"]}), 1, "a genuine tie")
        titles = [i["title"].casefold() for i in first["recommendations"]]
        self.assertEqual(titles, sorted(titles))
        for permutation in itertools.permutations(programs):
            self.assertEqual(json.dumps(run(list(permutation), THREE, intake=JUL)), json.dumps(first))

    def test_verified_recommendations_rank_before_provisional(self):
        verified = a01_like(MULTIMEDIA, verification="verified", applicability={"status": "confirmed", "intakes": [JUL]})
        response = run([a01_like(IT), verified], THREE, intake=JUL, interests=["Information Technology"])
        self.assertEqual([(i["program_id"], i["claim"]) for i in response["recommendations"]],
                         [(MULTIMEDIA, "verified"), (IT, "provisional")])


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
        self.assertEqual(live["score_breakdown"]["assessment"], 85, "live default unchanged (E4 open in production)")
        self.assertGreaterEqual(live["match_percentage"], 50)
        for path in (*sorted((BACKEND_DIR / "routes").glob("*.py")), BACKEND_DIR / "main.py",
                     BACKEND_DIR / "services" / "recommendation_service.py", BACKEND_DIR / "services" / "rag_orchestrator.py"):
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
