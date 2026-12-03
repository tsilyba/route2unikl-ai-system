# backend/tests/test_t07_storage_equivalence.py
"""
Milestone M4-3D4C-R1: T07's revision 2 (three complete SPM pathways) is logically equivalent to its approved revision 1
(one pathway with a nested-array "Science subjects" any-of), using the EXISTING evaluator.

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: pure, offline tests (isolation guards active).

Documented, accepted difference (not an eligibility difference): when a student's profile contains BOTH an invalid grade
and missing information, revision 1 may report "insufficient information" where revision 2 reports "invalid
information". Within one pathway the evaluator reports the data problem that alone could unlock it; across pathways it
ranks "invalid" above "insufficient". Both are "cannot decide yet" outcomes (no positive claim, same recommendation
bucket). Matches, definitive "not met", positive claims, conditions and bridging never differ. Pathway IDs and the
explanatory detail of the selected pathway are expected to differ.
"""
import json
import random
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from services import eligibility_evaluator as ev  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import structured_recommendation as sr  # noqa: E402

OLD = json.loads((BACKEND_DIR / "tests" / "fixtures" / "t07_eligibility_revision1_nested_arrays.json")
                 .read_text(encoding="utf-8"))["eligibility"]
REVIEWED = planner.load_reviewed()
T07 = next(p for p in REVIEWED["programmes"] if p["programme_code"] == "T07")
NEW = T07["eligibility"]
UNCERTAIN = (ev.INVALID_STUDENT_INFORMATION, ev.INSUFFICIENT_STUDENT_INFORMATION, ev.REVIEW_REQUIRED)
COND, NOT_MET, REVIEW = ev.CONDITIONAL_ACADEMIC_MATCH, ev.ACADEMIC_REQUIREMENTS_NOT_MET, ev.REVIEW_REQUIRED


def student(results, complete=True, qualification="SPM", year=2023):
    return {"qualification": qualification, "exam_year": year, "profile_complete": complete,
            "results": [{"subject": s, "grade": g} for s, g in results]}


def decisive(result):
    """What an eligibility decision consists of (uncertain outcomes grouped)."""
    return (result["outcome"] if result["outcome"] not in UNCERTAIN else "UNCERTAIN", result["positive_claim"],
            result["conditional"], [(c["id"], c["kind"]) for c in result["conditions"]], result["bridging"],
            result["general_policy"]["outcome"], result["rules"]["rule_state"], result["rules"]["verification_status"],
            result["rules"]["applicability_status"], result["rules"]["intakes"], result["other_routes"])


def full(result):
    return decisive(result) + (result["outcome"], sorted(result["uncertainty"]),
                               sorted(r["code"] for r in result["reasons"] if r["code"] != "ACADEMIC_MET"))


BASE = [("Bahasa Melayu", "C"), ("English", "E"), ("Sejarah", "E"), ("Matematik", "C"), ("Ekonomi", "C"), ("Geografi", "C")]


def with_(*changes, drop=()):
    names = {name for name, _ in changes}
    return [(s, g) for s, g in BASE if s not in names and s not in drop] + list(changes)


# (label, profile, kwargs, expected outcome for BOTH revisions) - written by hand from the reviewed T07 requirement
CASES = [
    ("Biology credit", with_(("Biologi", "C")), {}, COND),
    ("Chemistry credit", with_(("Kimia", "C")), {}, COND),
    ("Physics credit + Biology D", with_(("Fizik", "C"), ("Biologi", "D")), {}, COND),
    ("Physics credit + Biology E", with_(("Fizik", "C"), ("Biologi", "E")), {}, COND),
    ("Physics credit + Biology G", with_(("Fizik", "C"), ("Biologi", "G")), {}, NOT_MET),
    ("Physics credit, Biology missing", with_(("Fizik", "C")), {}, NOT_MET),
    ("Physics D + Biology C (Biology as the science credit)", with_(("Fizik", "D"), ("Biologi", "C")), {}, COND),
    ("Sains credit", with_(("Sains", "C")), {}, COND),
    ("Additional Mathematics for Mathematics", with_(("Matematik Tambahan", "C"), ("Biologi", "C"), drop=("Matematik",)), {}, COND),
    ("Mathematics D, no substitute", with_(("Matematik", "D"), ("Biologi", "C")), {}, NOT_MET),
    ("four distinct credits", with_(("Biologi", "C"), drop=("Geografi",)), {}, NOT_MET),
    ("Physics + Biology pass, only four credits", with_(("Fizik", "C"), ("Biologi", "E"), drop=("Geografi",)), {}, NOT_MET),
    ("Biology pass cannot be a credit slot", with_(("Fizik", "C"), ("Biologi", "E"), ("Perniagaan", "D"),
                                                   drop=("Geografi",)), {}, NOT_MET),
    ("BM pass only", with_(("Bahasa Melayu", "E"), ("Biologi", "C"), ("Perniagaan", "C")), {}, NOT_MET),
    ("BM credit boundary C", with_(("Bahasa Melayu", "C"), ("Biologi", "C")), {}, COND),
    ("English fail", with_(("English", "G"), ("Biologi", "C")), {}, NOT_MET),
    ("English pass boundary E", with_(("English", "E"), ("Biologi", "C")), {}, COND),
    ("Sejarah fail", with_(("Sejarah", "G"), ("Biologi", "C")), {}, NOT_MET),
    ("Sains Tambahan is not a listed science", with_(("Sains Tambahan", "A")), {}, NOT_MET),
    ("historical Applied Science", with_(("Applied Science", "A")), {}, REVIEW),
    ("pending General Science alias", with_(("General Science", "A")), {}, ev.INVALID_STUDENT_INFORMATION),
    ("invalid Biology grade", with_(("Biologi", "Z")), {}, ev.INVALID_STUDENT_INFORMATION),
    ("incomplete profile", [("Sejarah", "E"), ("Bahasa Melayu", "C")], {"complete": False}, ev.INSUFFICIENT_STUDENT_INFORMATION),
    ("SVM", with_(("Biologi", "C")), {"qualification": "SVM"}, ev.QUALIFICATION_UNSUPPORTED),
    ("SPM before 2021", with_(("Biologi", "C")), {"year": 2019}, ev.QUALIFICATION_UNSUPPORTED),
]


class ManualBoundaryTests(unittest.TestCase):
    def test_hand_written_cases_give_the_same_decision_in_both_revisions(self):
        for label, profile, kwargs, expected in CASES:
            with self.subTest(case=label):
                old, new = ev.evaluate_programme(OLD, student(profile, **kwargs)), ev.evaluate_programme(NEW, student(profile, **kwargs))
                self.assertEqual((old["outcome"], new["outcome"]), (expected, expected))
                self.assertEqual(full(old), full(new), "identical decision and explanation codes")

    def test_matches_carry_the_medical_condition_in_both(self):
        old = ev.evaluate_programme(OLD, student(with_(("Biologi", "C"))))
        new = ev.evaluate_programme(NEW, student(with_(("Biologi", "C"))))
        self.assertEqual(old["conditions"], new["conditions"])
        self.assertEqual([c["kind"] for c in new["conditions"]], ["medical"])
        self.assertEqual((old["selected_pathway"], new["selected_pathway"]), ("T07-SPM", "T07-SPM-BIO-CHEM"),
                         "pathway IDs differ by design")

    def test_conflicting_duplicates_are_handled_identically(self):
        for profile in (with_(("Biologi", "C"), ("Biology", "G")), with_(("Biologi", "A"), ("Biologi", "C")),
                        with_(("Fizik", "C"), ("Physics", "D"), ("Biologi", "E"))):
            with self.subTest(profile=profile[-2:]):
                self.assertEqual(full(ev.evaluate_programme(OLD, student(profile))),
                                 full(ev.evaluate_programme(NEW, student(profile))))

    def test_intake_applicability_and_recommendation_buckets_are_identical(self):
        def record(eligibility):
            data = dict(T07["catalogue_metadata"])
            legacy = {r["program_id"]: r for r in planner.load_baseline()}[T07["program_id"]]
            return repo.normalize_program(T07["program_id"], {**legacy, "status": "active", **data,
                                                              "eligibility": eligibility}, include_eligibility=True)
        for profile, intake in ((with_(("Biologi", "C")), "2027-JUL"), (with_(("Biologi", "C")), "2027-JAN-FEB"),
                                (with_(("Fizik", "C"), ("Biologi", "G")), "2027-JUL")):
            responses = [sr.recommend(uid="u", student_input=student(profile), intended_intake=intake,
                                      programs=[record(rule)]) for rule in (OLD, NEW)]
            buckets = [{name: [i["program_id"] for i in r[name]] for name in
                        ("recommendations", "conditional_alternatives", "availability_unconfirmed", "applicability_review")}
                       for r in responses]
            excluded = [[(i["program_id"], i["category"]) for i in r["excluded"]] for r in responses]
            with self.subTest(intake=intake, profile=profile[-1]):
                self.assertEqual(buckets[0], buckets[1])
                self.assertEqual(excluded[0], excluded[1])


SUBJECTS = ["Bahasa Melayu", "English", "Sejarah", "Matematik", "Matematik Tambahan", "Biologi", "Kimia", "Fizik", "Sains",
            "Sains Tambahan", "Ekonomi", "Geografi", "Perniagaan", "Applied Science", "General Science"]
GRADES = ["A+", "A", "B+", "B", "C+", "C", "D", "E", "G", "TH", "Z"]
CLEAN = ["A+", "A", "B+", "B", "C+", "C", "D", "E", "G"]


def generated(seed, count, clean):
    rng = random.Random(seed)
    subjects = SUBJECTS[:13] if clean else SUBJECTS
    for _ in range(count):
        results = []
        for subject in subjects:
            if rng.random() < 0.75:
                results.append((subject, rng.choice(CLEAN if clean else GRADES)))
                if not clean and rng.random() < 0.04:
                    results.append((subject, rng.choice(GRADES)))
        if clean:
            yield student(results)
        else:
            yield student(results, complete=rng.random() < 0.8, qualification=rng.choice(["SPM"] * 9 + ["SVM"]),
                          year=rng.choice([2023] * 9 + [2019]))


class GeneratedProfileTests(unittest.TestCase):
    def test_clean_complete_profiles_are_fully_identical(self):
        outcomes = set()
        for profile in generated(7, 4000, clean=True):
            old, new = ev.evaluate_programme(OLD, profile), ev.evaluate_programme(NEW, profile)
            outcomes.add(old["outcome"])
            self.assertEqual(full(old), full(new), profile)
        self.assertTrue({COND, NOT_MET} <= outcomes, "both decisions are exercised")

    def test_noisy_profiles_never_differ_in_an_eligibility_decision(self):
        differing = 0
        for profile in generated(20261203, 6000, clean=False):
            old, new = ev.evaluate_programme(OLD, profile), ev.evaluate_programme(NEW, profile)
            self.assertEqual(decisive(old), decisive(new), profile)
            if old["outcome"] != new["outcome"]:
                differing += 1
                # the only documented difference: insufficient -> invalid when both kinds of data problem exist
                self.assertEqual((old["outcome"], new["outcome"]),
                                 (ev.INSUFFICIENT_STUDENT_INFORMATION, ev.INVALID_STUDENT_INFORMATION))
                self.assertIn("missing", old["uncertainty"])
                self.assertIn("invalid", new["uncertainty"])
        self.assertLess(differing, 6000 * 0.02, "rare, and only with several data problems at once")


if __name__ == "__main__":
    unittest.main()
