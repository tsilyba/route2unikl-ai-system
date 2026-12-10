# backend/integration_tests/test_migrated_catalogue_emulator.py
"""
Milestone M4-3D5: READ-ONLY validation of the MIGRATED 2027 catalogue in the local Firestore emulator, through the real
programme repository, the structured eligibility evaluator and the INACTIVE structured recommendation path.

Run ONLY this module, from backend/, in an emulator terminal (CLAUDE.md, "Backend Firebase mode"):
    python -m unittest integration_tests.test_migrated_catalogue_emulator -v
(Do not run the whole integration_tests package for this check: other modules there create test accounts.)

Safety: emulator guards (integration_tests package, "emulator" mode); project demo-route2unikl only; the Firestore
client is verified to target 127.0.0.1:8080. READ-ONLY: programmes are only streamed or fetched; nothing is created,
updated or deleted (a source test enforces it), no student, user or assessment record is created, and the collection's
content and update-time fingerprints must be identical before and after. No public endpoint is activated. Synthetic
SPM profiles only. Expected outcomes are written by hand (and reuse the hand-written programme scenarios of
tests/test_reviewed_catalogue_2027.py); they are never computed from the stored rules.
"""
import ast
import copy
import json
import os
import sys
import unittest
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Importing the integration_tests package installs the emulator-mode guards (also when run directly).
import integration_tests  # noqa: E402,F401
from tests import isolation  # noqa: E402

isolation.require_guards(isolation.EMULATOR)

from scripts import execute_catalogue_2027_emulator as ex  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from scripts import restore_programs_snapshot_emulator as restore  # noqa: E402
from services import eligibility_evaluator as ev  # noqa: E402
from services import eligibility_schema as schema  # noqa: E402
from services import firestore_storage as storage  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import recommendation_service as legacy  # noqa: E402
from services import structured_recommendation as sr  # noqa: E402
from tests import test_reviewed_catalogue_2027 as scenarios  # noqa: E402  (hand-written expectations, reused)

EXPECTED_CONTENT = "b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8"
EXPECTED_UPDATE_TIMES = "d78bb5458b5b80d4d5059c8132605b5099837c2a65e27553583b8f7c580ea82b"
# Which catalogue is being verified (Admin Batch 3). Default: the original migration (strict update-time evidence).
# "restored_snapshot" additionally needs ROUTE2UNIKL_RESTORE_EVIDENCE: the evidence file written by
# scripts/restore_programs_snapshot_emulator.py.
CATALOGUE_STATE_ENV = "ROUTE2UNIKL_CATALOGUE_STATE"
RESTORE_EVIDENCE_ENV = "ROUTE2UNIKL_RESTORE_EVIDENCE"
ORIGINAL_MIGRATION, RESTORED_SNAPSHOT = "original_migration", "restored_snapshot"
JF, JUL, OCT = "2027-JAN-FEB", "2027-JUL", "2027-OCT"
INCOMPLETE = {"U50", "C50", "H50"}
CONDITIONAL = {"R03", "R04", "T07", "D05"}        # non-academic conditions (T101 is absent)
ARCHIVED_ID = "unikl_msi_foundation_science_arts"
STATE = {}


def setUpModule():
    planner.check_emulator_environment()
    db = planner.connect()
    ex.verify_client(db)
    STATE["db"] = db
    STATE["before"] = planner.snapshot(planner.read_programmes(db))
    STATE["documents"] = {doc_id: stored.data for doc_id, stored in planner.read_programmes(db).items()}
    STATE["structured"] = sr.load_structured_programs()       # the real repository, include_eligibility=True
    STATE["by_code"] = {p["programme_code"]: p for p in STATE["structured"]}


def student(results, complete=True, qualification="SPM", year=2023):
    return {"qualification": qualification, "exam_year": year, "profile_complete": complete,
            "results": [{"subject": s, "grade": g} for s, g in results]}


# --------------------------------------------------------------------- hand-specified student-profile matrix
STRONG = [("Bahasa Melayu", "A"), ("English", "A"), ("Sejarah", "A"), ("Matematik", "A"), ("Matematik Tambahan", "A"),
          ("Fizik", "A"), ("Kimia", "A"), ("Biologi", "A"), ("Ekonomi", "A"), ("Geografi", "A")]
BUSINESS = [("Bahasa Melayu", "C"), ("English", "C"), ("Sejarah", "E"), ("Matematik", "D"), ("Ekonomi", "A"),
            ("Perniagaan", "A"), ("Prinsip Perakaunan", "A"), ("Geografi", "B"), ("Pendidikan Islam", "B")]
COMPUTING = [("Bahasa Melayu", "C"), ("English", "C"), ("Sejarah", "E"), ("Matematik", "C"), ("Sains Komputer", "A"),
             ("Ekonomi", "C"), ("Geografi", "C")]
ENGINEERING = [("Bahasa Melayu", "E"), ("English", "E"), ("Sejarah", "E"), ("Matematik", "C"),
               ("Lukisan Kejuruteraan", "B"), ("Reka Cipta", "C")]
MATHS_SCIENCE_ONLY = [("Bahasa Melayu", "E"), ("Sejarah", "E"), ("Matematik", "C"), ("Fizik", "C")]
NO_CREDITS = [("Bahasa Melayu", "E"), ("English", "E"), ("Sejarah", "E"), ("Matematik", "D"), ("Ekonomi", "D")]
ALL_ACTIVE = set(scenarios.L27) - {"T101"}
ETAC = set(scenarios.ETAC)
MBOT_AND_LOGISTICS = {"A01", "A02", "A04", "A07", "R05", "Q02"}
CREDIT_FOUNDATIONS = {"U52", "A52", "B50"}


def replaced(profile, subject, grade):
    return [(s, grade if s == subject else g) for s, g in profile]


# name: (profile, kwargs, intake, interests, expected eligible programme codes (match outcomes, offered at the intake),
#        expected recommendation_status)
MATRIX = {
    "strong science, July": (STRONG, {}, JUL, [], ALL_ACTIVE - INCOMPLETE, sr.FINAL),
    "strong science, Jan/Feb": (STRONG, {}, JF, [], {c for c in ALL_ACTIVE - INCOMPLETE if JF in scenarios.L27[c][1]}, sr.FINAL),
    "strong science, October": (STRONG, {}, OCT, [], {"U03"}, sr.FINAL),
    "business / arts, July": (BUSINESS, {}, JUL, ["Business"], CREDIT_FOUNDATIONS | MBOT_AND_LOGISTICS, sr.FINAL),
    "computing interest, July": (COMPUTING, {}, JUL, ["Computing", "Information Technology"],
                                 CREDIT_FOUNDATIONS | MBOT_AND_LOGISTICS, sr.FINAL),
    "engineering / technical, July": (ENGINEERING, {}, JUL, ["Engineering"], ETAC | MBOT_AND_LOGISTICS, sr.FINAL),
    "maths + physics only, July": (MATHS_SCIENCE_ONLY, {}, JUL, [], ETAC - {"S06"}, sr.FINAL),
    "maths + physics only, October (fewer than three)": (MATHS_SCIENCE_ONLY, {}, OCT, [], {"U03"}, sr.FINAL),
    "no credits": (NO_CREDITS, {}, JUL, [], set(), sr.FINAL),
    "incomplete profile": ([("Bahasa Melayu", "C"), ("Sejarah", "E")], {"complete": False}, JUL, [], set(), sr.PRELIMINARY),
    "invalid BM grade": (replaced(STRONG, "Bahasa Melayu", "Z"), {}, JUL, [], set(), sr.PRELIMINARY),
    # conflicting grades for one subject must be corrected by the student (M4-3D3D readiness): never "final"
    "conflicting duplicate Mathematics (lowest grade E applies)":
        (ENGINEERING + [("Mathematics", "E")], {}, JUL, [], set(), sr.PRELIMINARY),
    "failed Bahasa Melayu": (replaced(STRONG, "Bahasa Melayu", "G"), {}, JUL, [], set(), sr.FINAL),
    "failed Sejarah": (replaced(STRONG, "Sejarah", "G"), {}, JUL, [], set(), sr.FINAL),
    "unsupported qualification (SVM)": (STRONG, {"qualification": "SVM"}, JUL, [], set(), sr.NOT_AVAILABLE),
    "unsupported exam year (SPM 2019)": (STRONG, {"year": 2019}, JUL, [], set(), sr.NOT_AVAILABLE),
    "no intake selected": (STRONG, {}, None, [], ALL_ACTIVE - INCOMPLETE, sr.PRELIMINARY),
    "invalid intake": (STRONG, {}, "July 2027", [], set(), sr.NOT_AVAILABLE),
}
UNTRUSTED_ASSESSMENTS = {
    "none": None,
    "demo record": {"userId": "synthetic-uid", "answers": [{"isCorrect": True}], "completedAt": "2026-12-01",
                    "isDemoMode": True},
    "self-reported record": {"userId": "synthetic-uid", "answers": [{"isCorrect": True}, {"isCorrect": False}],
                             "completedAt": "2026-12-01", "isDemoMode": False},
    "malformed record": {"unexpected": 1},
    "unavailable": sr.ASSESSMENT_RECORD_UNAVAILABLE,
}


def eligible_codes(profile, kwargs, intake):
    """Programmes whose ACTUAL stored rules give a match outcome and that are offered at the intake."""
    codes = set()
    prepared = ev.prepare_student(student(profile, **kwargs))
    for code, programme in STATE["by_code"].items():
        result = ev.evaluate_programme(programme["eligibility"], prepared)
        if result["outcome"] in ev.MATCH_OUTCOMES and (intake is None or intake in programme["application_intakes"]):
            codes |= {code}
    return codes


def run_matrix_case(name, assessment=None):
    profile, kwargs, intake, interests, expected, status = MATRIX[name]
    response = sr.recommend(uid="synthetic-uid", student_input=student(profile, **kwargs), interests=interests,
                            intended_intake=intake, assessment_record=assessment, programs=STATE["structured"])
    return response


def summarise(name, response):
    profile, kwargs, intake, interests, expected, status = MATRIX[name]
    eligible = eligible_codes(profile, kwargs, intake) if status != sr.NOT_AVAILABLE else set()
    return {"case": name, "intake": intake, "expected_eligible": sorted(expected), "actual_eligible": sorted(eligible),
            "recommendation_status": response["recommendation_status"],
            "recommendations": [(i["programme_code"], i["institute"], i["title"]) for i in response["recommendations"]],
            "conditional_alternatives": [i["programme_code"] for i in response["conditional_alternatives"]],
            "applicability_review": [i["programme_code"] for i in response["applicability_review"]],
            "availability_unconfirmed": [i["programme_code"] for i in response["availability_unconfirmed"]]}


# =============================================================================================== database
class DatabaseStateTests(unittest.TestCase):
    def test_the_collection_is_exactly_the_verified_migrated_state(self):
        before = STATE["before"]
        state = os.environ.get(CATALOGUE_STATE_ENV, ORIGINAL_MIGRATION)
        if state == ORIGINAL_MIGRATION:
            # The strict original evidence: content AND the update times of the authorised migration commit.
            self.assertEqual((before.content_fingerprint, before.version_fingerprint),
                             (EXPECTED_CONTENT, EXPECTED_UPDATE_TIMES))
        elif state == RESTORED_SNAPSHOT:
            # A catalogue restored from the accepted snapshot (Admin Batch 3): its restoration evidence must name the
            # accepted snapshot and content; the live content must equal it exactly. Update times are new by design
            # and are restoration evidence only, never compared with the original migration's.
            evidence = restore.verify_restore_evidence(Path(os.environ.get(RESTORE_EVIDENCE_ENV, "")))
            self.assertEqual(evidence["content_fingerprint"], EXPECTED_CONTENT)
            self.assertEqual(before.content_fingerprint, EXPECTED_CONTENT)
        else:
            self.fail(f"{CATALOGUE_STATE_ENV} must be {ORIGINAL_MIGRATION} or {RESTORED_SNAPSHOT}")
        docs = STATE["documents"]
        statuses = Counter(d.get("status") for d in docs.values())
        self.assertEqual((len(docs), statuses["active"], statuses["archived"]), (35, 34, 1))
        self.assertEqual(docs[ARCHIVED_ID]["status"], "archived")
        self.assertNotIn(ex.T101_ID, docs)
        active = [d for d in docs.values() if d["status"] == "active"]
        rules = [d["eligibility"] for d in active]
        self.assertEqual(len(rules), 34)
        self.assertEqual([schema.validate_eligibility(r) for r in rules], [[]] * 34)
        self.assertEqual([storage.document_issues(d, k) for k, d in docs.items()], [[]] * 35)
        self.assertEqual(Counter(r["verification"]["status"] for r in rules), Counter({"provisional": 31, "incomplete": 3}))
        intakes = Counter(t for d in active for t in d["application_intakes"])
        self.assertEqual((intakes[JF], intakes[JUL], intakes[OCT]), (13, 34, 1))

    def test_stored_rules_equal_the_approved_reviewed_artefact(self):
        reviewed = {p["programme_code"]: p for p in planner.load_reviewed()["programmes"]}
        for code, programme in STATE["by_code"].items():
            self.assertEqual(programme["eligibility"], reviewed[code]["eligibility"], code)
            self.assertEqual(programme["application_intakes"], reviewed[code]["catalogue_metadata"]["application_intakes"])
        self.assertEqual(STATE["by_code"]["T07"]["eligibility"]["revision"], 2)


# ============================================================================================= repository
class RepositoryRetrievalTests(unittest.TestCase):
    def test_default_listing_is_legacy_compatible_and_never_exposes_eligibility(self):
        listing = repo.list_programs()
        self.assertEqual(listing.invalid_ids, ())
        self.assertEqual(len(listing.programs), 34)
        allowed = set(repo.PUBLIC_FIELDS) | set(repo.CATALOGUE_FIELDS)
        for program in listing.programs:
            self.assertNotIn("eligibility", program)
            self.assertTrue(set(program) <= allowed, program["program_id"])
            for name in planner.LEGACY_ELIGIBILITY_FIELDS:
                self.assertEqual(program[name], STATE["documents"][program["program_id"]][name])
        self.assertNotIn(ARCHIVED_ID, [p["program_id"] for p in listing.programs])

    def test_opt_in_listing_returns_the_stored_eligibility_objects(self):
        programmes = repo.list_programs(include_eligibility=True).programs
        self.assertEqual(len(programmes), 34)
        for program in programmes:
            self.assertEqual(program["eligibility"], STATE["documents"][program["program_id"]]["eligibility"])
        archived = repo.list_programs(include_archived=True).programs
        self.assertEqual(len(archived), 35)
        self.assertEqual(next(p for p in archived if p["program_id"] == ARCHIVED_ID)["status"], "archived")

    def test_identities_and_single_document_reads(self):
        ids = {p["program_id"] for p in repo.list_programs(include_archived=True).programs}
        self.assertEqual(ids, set(ex.BASELINE_UPDATE_TIMES), "document IDs preserved")
        m101 = repo.get_program(ex.M101_ID)
        self.assertEqual((m101["title"], m101["programme_code"], m101["institute"]),
                         ("Diploma of Engineering Technology in Aircraft Maintenance", "M101", "MIAT"))
        u52 = repo.get_program("unikl_midi_foundation_creative_art_design")
        self.assertEqual((u52["title"], u52["programme_code"], u52["institute"]),
                         ("Foundation in Creative Art and Design", "U52", "MIDI"))
        self.assertNotIn("eligibility", m101)
        for missing in (ex.T101_ID, ARCHIVED_ID):
            with self.assertRaises(repo.ProgramNotFound):
                repo.get_program(missing)
        self.assertEqual(repo.get_program(ARCHIVED_ID, include_archived=True)["status"], "archived")
        self.assertNotEqual(STATE["by_code"]["D50"]["program_id"], STATE["by_code"]["D51"]["program_id"])

    def test_no_unrelated_fields_exist_and_none_were_lost(self):
        known = set(repo.PROGRAM_FIELDS) | {"status", "eligibility"} | set(repo.CATALOGUE_FIELDS)
        unrelated = {k: sorted(set(d) - known) for k, d in STATE["documents"].items() if set(d) - known}
        self.assertEqual(unrelated, {}, "the baseline had none; the migration added none")


# ======================================================================================= programme rules
class ProgrammeRuleTests(unittest.TestCase):
    def test_every_hand_written_programme_scenario_holds_on_the_stored_rules(self):
        checked = 0
        for code, cases in scenarios.EXPECTED.items():
            if code == "T101":
                continue
            rules = STATE["by_code"][code]["eligibility"]
            for label, profile, expected in cases:
                with self.subTest(code=code, case=label):
                    self.assertEqual(ev.evaluate_programme(rules, scenarios.student(profile))["outcome"], expected)
                    checked += 1
        self.assertEqual(checked, sum(len(v) for k, v in scenarios.EXPECTED.items() if k != "T101"))

    def test_targeted_programmes(self):
        rules = {code: p["eligibility"] for code, p in STATE["by_code"].items()}
        def outcome(code, profile):
            return ev.evaluate_programme(rules[code], scenarios.student(profile))["outcome"]
        med = scenarios.MED_OK
        for code in ("D50", "D51"):
            self.assertEqual(outcome(code, med), ev.PROVISIONAL_ACADEMIC_MATCH)
            self.assertEqual(outcome(code, scenarios.replace(med, Biologi="C+")), ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        health = scenarios.HEALTH_OK
        t07 = {"Biology": scenarios.replace(health, Biologi="C"),
               "Chemistry": scenarios.replace(health, Biologi=None, Kimia="C"),
               "Physics + Biology pass": scenarios.replace(health, Biologi="E", Fizik="C"),
               "Sains": scenarios.replace(health, Biologi=None, Sains="C")}
        for label, profile in t07.items():
            result = ev.evaluate_programme(rules["T07"], scenarios.student(profile))
            self.assertEqual(result["outcome"], ev.CONDITIONAL_ACADEMIC_MATCH, label)
            self.assertEqual([c["kind"] for c in result["conditions"]], ["medical"])
        self.assertEqual(outcome("T07", scenarios.replace(health, Biologi="G", Fizik="C")), ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        self.assertEqual(outcome("A511", scenarios.A511_OK), ev.PROVISIONAL_ACADEMIC_MATCH)
        self.assertEqual(outcome("A511", scenarios.replace(scenarios.A511_OK, Kimia=None, Sains_Komputer="C")),
                         ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        for code in INCOMPLETE:
            self.assertEqual(outcome(code, scenarios.ANY5), ev.REQUIREMENTS_INCOMPLETE)
        self.assertEqual([c for c, p in STATE["by_code"].items() if OCT in p["application_intakes"]], ["U03"])


# ==================================================================================== recommendation matrix
class RecommendationMatrixTests(unittest.TestCase):
    def test_every_profile_meets_its_hand_written_expectation(self):
        catalogue = {p["programme_code"]: p for p in STATE["structured"]}
        for name, (profile, kwargs, intake, interests, expected, status) in MATRIX.items():
            with self.subTest(case=name):
                response = run_matrix_case(name)
                self.assertEqual(response["recommendation_status"], status)
                if status != sr.NOT_AVAILABLE:
                    self.assertEqual(eligible_codes(profile, kwargs, intake), expected)
                ordinary = expected - CONDITIONAL
                conditional = expected & CONDITIONAL
                recommended = [i["programme_code"] for i in response["recommendations"]]
                alternatives = [i["programme_code"] for i in response["conditional_alternatives"]]
                if status == sr.NOT_AVAILABLE:
                    self.assertEqual((recommended, alternatives), ([], []))
                    continue
                # Contract v3+ (Student Batch 2): ranking is limited to the selected interests, ties are never broken
                # arbitrarily (an undistinguished group larger than three is returned unranked) and nothing is padded.
                listed = [i["programme_code"] for name in ("recommendations", "unranked_eligible",
                                                           "explore_other_programmes")
                          for i in response[name]]
                self.assertLessEqual(len(recommended), 3)
                self.assertEqual(set(listed), ordinary, "every ordinary eligible programme is listed exactly once")
                self.assertEqual(len(listed), len(set(listed)))
                if response["ranking"]["status"] in (sr.UNRANKED, sr.TIED_AT_TOP, sr.NO_CANDIDATES):
                    self.assertEqual(recommended, [])
                self.assertEqual(set(alternatives), conditional)
                self.assertTrue(set(recommended) <= ordinary, "no ineligible fallback, no conditional in the Top 3")
                self.assertFalse(set(listed + alternatives) & INCOMPLETE)
                for item in response["recommendations"] + response["conditional_alternatives"]:
                    self.assertEqual(item["claim"], "provisional")
                    self.assertNotEqual(item["program_id"], ARCHIVED_ID)
                    reference = catalogue[item["programme_code"]]
                    self.assertEqual((item["program_id"], item["title"], item["institute"]),
                                     (reference["program_id"], reference["title"], reference["institute"]))
                    if intake is not None:
                        self.assertIn(intake, reference["application_intakes"])

    def test_ranking_is_deterministic(self):
        for name in ("strong science, July", "engineering / technical, July", "computing interest, July"):
            first, second = run_matrix_case(name), run_matrix_case(name)
            self.assertEqual(first, second, name)

    def test_untrusted_or_missing_assessments_never_create_a_score(self):
        for label, record in UNTRUSTED_ASSESSMENTS.items():
            with self.subTest(assessment=label):
                response = run_matrix_case("strong science, July", record)
                self.assertFalse(response["assessment"]["trusted"])
                self.assertIsNone(response["assessment"]["score"])
                self.assertEqual(response["ranking"]["assessment_basis"], "not_used")
                for item in response["recommendations"] + response["conditional_alternatives"]:
                    self.assertIsNone(item["score"]["components"]["assessment"])

    def test_known_limitation_mimet_bridging_is_not_a_definitive_ineligibility_claim(self):
        bridging = scenarios.MIMET_BRIDGING
        self.assertTrue(scenarios.meets_published_bridging_route(bridging))
        result = ev.evaluate_programme(STATE["by_code"]["R03"]["eligibility"], scenarios.student(bridging))
        # KNOWN LIMITATION (not a migration defect): the stored rule keeps the disputed route as other_routes only.
        self.assertEqual(result["outcome"], ev.ACADEMIC_REQUIREMENTS_NOT_MET)
        self.assertIn("DISPUTED-BRIDGING", [r["id"] for r in result["other_routes"]])

    def test_the_legacy_live_recommender_still_works_on_the_migrated_documents(self):
        grades = [{"subject": s, "grade": g} for s, g in (("Bahasa Melayu", "A"), ("Bahasa Inggeris", "A"),
                                                          ("Matematik", "A"), ("Sejarah", "B"), ("Fizik", "A"),
                                                          ("Kimia", "A"), ("Biologi", "A"))]
        recommendations = legacy.calculate_program_recommendations(["Engineering"], grades)
        self.assertLessEqual(len(recommendations), 3)
        self.assertTrue(recommendations)
        for item in recommendations:
            self.assertNotEqual(item["program_id"], ARCHIVED_ID)
            self.assertNotIn("eligibility", item)


# ============================================================================== integrity (runs last: "Z")
class ZIntegrityTests(unittest.TestCase):
    def test_the_collection_is_unchanged_after_validation(self):
        after = planner.snapshot(planner.read_programmes(STATE["db"]))
        self.assertEqual((after.content_fingerprint, after.version_fingerprint),
                         (STATE["before"].content_fingerprint, STATE["before"].version_fingerprint))
        self.assertEqual(after.document_ids, STATE["before"].document_ids)

    def test_this_module_contains_no_write_call(self):
        code = ast.unparse(ast.parse(Path(__file__).read_text(encoding="utf-8")))
        names = ("set", "update", "delete", "add", "create", "batch", "commit", "transaction")
        for forbidden in ["." + name + "(" for name in names] + ["-" + "-execute", "apply" + "_plan"]:
            self.assertNotIn(forbidden, code)


if __name__ == "__main__":
    unittest.main()
