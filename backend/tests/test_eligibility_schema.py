# backend/tests/test_eligibility_schema.py
"""
Milestone M4-3D3B: the structured eligibility schema (version 1) and its validation
(services/eligibility_schema.py, data/eligibility/general_spm_policy.json, tests/fixtures/eligibility_schema_fixtures.json).

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: pure, file-based tests. No Firebase, network, emulator or AI provider is used; the isolation guards are
active. Nothing here evaluates a student: the evaluator is M4-3D3C. The fixtures are schema validation fixtures, not
approved runtime programme records.
"""
import ast
import copy
import json
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from services import eligibility_schema as es  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import subject_catalogue as sc  # noqa: E402

FIXTURE_FILE = BACKEND_DIR / "tests" / "fixtures" / "eligibility_schema_fixtures.json"
POLICY_FILE = BACKEND_DIR / "data" / "eligibility" / "general_spm_policy.json"
MODULE_FILE = BACKEND_DIR / "services" / "eligibility_schema.py"
LEGACY_JSON = BACKEND_DIR.parent / "frontend" / "src" / "assets" / "unikl_foundation_testplan.json"
FIXTURES = json.loads(FIXTURE_FILE.read_text(encoding="utf-8"))


def fixture(fixture_id):
    return copy.deepcopy(next(f["eligibility"] for f in FIXTURES["fixtures"] if f["fixture_id"] == fixture_id))


def errors(data):
    return es.validate_eligibility(data)


def group(gid, subjects, grade="C", count=1, exclusive=True, **extra):
    return {"id": gid, "subjects": subjects, "min_grade": grade, "count": count, "exclusive": exclusive, **extra}


def with_requirements(requirements, fixture_id="A01-MIN-CREDITS", **pathway_fields):
    data = fixture(fixture_id)
    data["pathways"][0]["requirements"] = requirements
    data["pathways"][0].update(pathway_fields)
    return data


class RejectionCase(unittest.TestCase):
    def assert_rejected(self, data, expected):
        found = errors(data)
        self.assertTrue(any(expected in e for e in found), f"expected {expected!r} in {found}")
        self.assertEqual(es.rule_state(data), es.RuleState(es.RULES_UNVERIFIED, "invalid"))

    def assert_valid(self, data):
        self.assertEqual(errors(data), [])


class FixtureTests(RejectionCase):
    def test_every_fixture_is_valid_and_has_its_expected_rule_state(self):
        self.assertEqual(len(FIXTURES["fixtures"]), 13)
        for item in FIXTURES["fixtures"]:
            with self.subTest(fixture=item["fixture_id"]):
                self.assert_valid(item["eligibility"])
                self.assertEqual(es.rule_state(item["eligibility"]).state, item["expected_rule_state"])

    def test_fixtures_are_labelled_and_are_not_runtime_records(self):
        self.assertIn("not an approved runtime programme record", FIXTURES["description"])
        for item in FIXTURES["fixtures"]:
            self.assertIn("FIXTURE", item["label"])
            if "ILLUSTRATIVE" in json.dumps(item["eligibility"]) or not item["programme_codes"]:
                self.assertEqual(item["label"], "ILLUSTRATIVE SCHEMA FIXTURE", item["fixture_id"])
        covered = {code for item in FIXTURES["fixtures"] for code in item["programme_codes"]}
        self.assertEqual(covered, {"A01", "B50", "A511", "D50", "D51", "D01", "D06", "T05", "T07", "R03", "R04",
                                   "D05", "T101", "U50"})

    def test_no_fixture_status_is_verified_or_confirmed(self):
        for item in FIXTURES["fixtures"]:
            self.assertNotEqual(item["eligibility"]["verification"]["status"], "verified")
            self.assertEqual(item["eligibility"]["applicability"]["status"], "unconfirmed")


class GeneralPolicyTests(RejectionCase):
    def test_the_shared_policy_requires_a_pass_in_bahasa_melayu_and_sejarah(self):
        policy = es.load_general_policy()
        self.assertEqual(es.validate_general_policy(json.loads(POLICY_FILE.read_text(encoding="utf-8"))), [])
        self.assertEqual((policy["policy_id"], policy["policy_version"], policy["basis"]["decision"]),
                         ("DIRECT_SPM_GENERAL", 1, "D2"))
        self.assertEqual({(g["subjects"][0], g["min_grade"], g["exclusive"]) for g in policy["requirements"]},
                         {("BAHASA_MELAYU", "E", False), ("SEJARAH", "E", False)})
        self.assertEqual(sc.load_catalogue().pass_minimum, "E", "the policy uses the catalogue's pass grade")

    def test_invalid_policies_are_rejected(self):
        base = json.loads(POLICY_FILE.read_text(encoding="utf-8"))
        cases = [
            (lambda p: p["requirements"][0].update(exclusive=True), "never exclusive"),
            (lambda p: p["requirements"][0].update(subjects=["*"]), "no wildcard"),
            (lambda p: p["requirements"][0].update(min_grade="TH"), "SPM grade"),
            (lambda p: p["requirements"][0].update(subjects=["HISTORY"]), "unknown subject"),
            (lambda p: p.update(status="verified"), "owner_policy"),
            (lambda p: p["basis"].update(approved_by="admin"), "project_owner"),
            (lambda p: p.update(requirements=[]), "requirements"),
            (lambda p: p.update(exemptions=["A01"]), "unknown field"),
        ]
        for change, expected in cases:
            with self.subTest(expected=expected):
                policy = copy.deepcopy(base)
                change(policy)
                self.assertTrue(any(expected in e for e in es.validate_general_policy(policy)))

    def test_a_programme_cannot_omit_override_or_weaken_the_shared_policy(self):
        data = fixture("A01-MIN-CREDITS")
        del data["general_policy"]
        self.assert_rejected(data, "shared policy cannot be omitted")
        for reference in ({"id": "DIRECT_SPM_GENERAL", "version": 2}, {"id": "OTHER", "version": 1},
                          {"id": "DIRECT_SPM_GENERAL", "version": True}):
            data = fixture("A01-MIN-CREDITS")
            data["general_policy"] = reference
            self.assert_rejected(data, "current shared policy")
        data = fixture("A01-MIN-CREDITS")
        data["general_policy"]["exempt"] = True
        self.assert_rejected(data, "unknown field 'exempt'")
        data = fixture("A01-MIN-CREDITS")
        data["pathways"][0]["skip_general_policy"] = True
        self.assert_rejected(data, "unknown field 'skip_general_policy'")
        weaker = with_requirements([group("BM-ANY", ["BAHASA_MELAYU"], "G", exclusive=False)])
        self.assert_rejected(weaker, "at least the pass grade")

    def test_stricter_programme_rules_are_allowed_on_top_of_the_policy(self):
        self.assert_valid(with_requirements([group("BM-CREDIT", ["BAHASA_MELAYU"], "C", exclusive=False),
                                             group("SEJARAH-CREDIT", ["SEJARAH"], "B", exclusive=False)]))


class SchemaStructureTests(RejectionCase):
    def test_minimal_valid_object(self):
        minimal = {"schema_version": 1, "revision": 1, "scope": {"qualification": "SPM", "from_exam_year": 2021},
                   "general_policy": {"id": "DIRECT_SPM_GENERAL", "version": 1},
                   "verification": {"status": "provisional"}, "applicability": {"status": "unconfirmed"},
                   "sources": [{"id": "SD", "kind": "official", "title": "Entry requirements"}],
                   "pathways": [{"id": "P1", "label": "Three credits", "min_credits": 3, "requirements": [],
                                 "conditions": [], "source_ids": ["SD"]}]}
        self.assert_valid(minimal)
        self.assertEqual(es.rule_state(minimal).state, es.RULES_PROVISIONAL)

    def test_unsupported_schema_versions_are_never_interpreted(self):
        for version in (0, 2, 99, "1", 1.0, True, None):
            with self.subTest(version=repr(version)):
                data = fixture("A01-MIN-CREDITS")
                data["schema_version"] = version
                self.assertEqual(len(errors(data)), 1)
                self.assert_rejected(data, "unsupported schema version")
        data = fixture("A01-MIN-CREDITS")
        del data["schema_version"]
        self.assert_rejected(data, "unsupported schema version")

    def test_missing_mandatory_fields_are_rejected(self):
        for name in ("revision", "scope", "verification", "applicability", "sources", "pathways"):
            with self.subTest(field=name):
                data = fixture("A01-MIN-CREDITS")
                del data[name]
                self.assert_rejected(data, f"eligibility.{name}: is required")
        for name in ("id", "label", "requirements", "conditions"):
            with self.subTest(pathway_field=name):
                data = fixture("A01-MIN-CREDITS")
                del data["pathways"][0][name]
                self.assert_rejected(data, f"{name}: is required")
        for name in ("id", "subjects", "min_grade", "count", "exclusive"):
            with self.subTest(group_field=name):
                data = fixture("D01-COMPULSORY")
                del data["pathways"][0]["requirements"][0][name]
                self.assert_rejected(data, f"{name}: is required")

    def test_unknown_fields_are_rejected_at_every_level(self):
        changes = [
            lambda d: d.update(priority=1),
            lambda d: d["scope"].update(qualifications=["SPM"]),
            lambda d: d["verification"].update(score=1),
            lambda d: d["sources"][0].update(secret="x"),
            lambda d: d["pathways"][0].update(min_credit=5),
            lambda d: d["pathways"][0]["requirements"][0].update(min_grades="C"),
            lambda d: d["pathways"][0]["conditions"][0].update(student_value="fit"),
        ]
        for index, change in enumerate(changes):
            with self.subTest(change=index):
                data = fixture("T07-SCIENCE-ALTERNATIVES")
                change(data)
                self.assert_rejected(data, "unknown field")

    def test_scope_is_direct_spm_from_2021(self):
        for scope, expected in (({"qualification": "STPM", "from_exam_year": 2021}, "only SPM"),
                                ({"qualification": "SPMV", "from_exam_year": 2021}, "only SPM"),
                                ({"qualification": "SPM", "from_exam_year": 2020}, "exam year from 2021"),
                                ({"qualification": "SPM", "from_exam_year": "2021"}, "exam year from 2021")):
            data = fixture("A01-MIN-CREDITS")
            data["scope"] = scope
            self.assert_rejected(data, expected)

    def test_malformed_values_never_raise(self):
        garbage = [None, 0, "x", [], {}, [None], ["*", 1], {"id": []}, [[]], True]
        paths = [("pathways",), ("sources",), ("scope",), ("verification",), ("pathways", 0),
                 ("pathways", 0, "requirements"), ("pathways", 0, "conditions"), ("pathways", 0, "min_at_grade"),
                 ("unresolved",), ("interpretations",), ("other_routes",), ("general_policy",), ("applicability",)]
        for path in paths:
            for value in garbage:
                data = fixture("T07-SCIENCE-ALTERNATIVES")
                target = data
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = value
                with self.subTest(path=path, value=repr(value)):
                    self.assertIsInstance(errors(data), list)
        for value in (None, [], "eligibility", 1):
            self.assertTrue(errors(value))


class SubjectAndGradeTests(RejectionCase):
    def test_subjects_must_be_canonical_catalogue_identifiers(self):
        for subject in ("PHYSICS", "Fizik", "fizik", "4531", "FIZIKS", "SCIENCE", "GENERAL_SCIENCE", "Science", 4531, None):
            with self.subTest(subject=repr(subject)):
                self.assert_rejected(with_requirements([group("G", [subject])]), "subjects[0]")
        self.assert_valid(with_requirements([group("G", ["FIZIK"])]))

    def test_historical_applied_science_cannot_be_a_requirement_subject(self):
        self.assert_rejected(with_requirements([group("G", ["APPLIED_SCIENCE_HISTORICAL"])]), "historical subject")
        self.assert_rejected(with_requirements([group("G", ["FIZIK", "APPLIED_SCIENCE_HISTORICAL"])]),
                             "record it in published_references")

    def test_the_wildcard_must_stand_alone(self):
        self.assert_rejected(with_requirements([group("G", ["*", "FIZIK"])]), "wildcard")
        self.assert_valid(with_requirements([group("G", ["*"], count=2)]))

    def test_duplicate_subjects_within_one_group_are_rejected(self):
        self.assert_rejected(with_requirements([group("G", ["FIZIK", "KIMIA", "FIZIK"])]), "duplicate subject FIZIK")

    def test_minimum_grades_are_catalogue_grades_at_or_above_a_pass(self):
        for grade in ("A+", "A", "A-", "B+", "B", "C+", "C", "D", "E"):
            self.assert_valid(with_requirements([group("G", ["FIZIK"], grade)]))
        for grade in ("TH", "TIDAK HADIR", "B2", "PRE A1", "C1", "X", "", None, "c", "a+", "F", 5):
            with self.subTest(grade=repr(grade)):
                self.assert_rejected(with_requirements([group("G", ["FIZIK"], grade)]), "SPM grade")
        self.assert_rejected(with_requirements([group("G", ["FIZIK"], "G")]), "at least the pass grade E")
        for grade in ("TH", "G", "B2"):
            self.assert_rejected(with_requirements([], min_at_grade=[{"min_grade": grade, "count": 5}]), "min_grade")

    def test_pending_aliases_cannot_be_used_as_identifiers(self):
        for subject in ("General Science", "Arabic Language", "GENERAL_SCIENCE", "ARABIC_LANGUAGE"):
            self.assert_rejected(with_requirements([group("G", [subject])]), "unknown subject identifier")

    def test_science_groups_are_explicit_and_never_expanded(self):
        catalogue = sc.load_catalogue()
        for item in FIXTURES["fixtures"]:
            text = json.dumps(item["eligibility"])
            for subject_id in ("SAINS_SUKAN", "SAINS_KOMPUTER", "SAINS_RUMAH_TANGGA"):
                self.assertNotIn(subject_id, text, item["fixture_id"])
        data = with_requirements([group("SCIENCE", ["SAINS"])])
        self.assert_valid(data)
        self.assertEqual(data["pathways"][0]["requirements"][0]["subjects"], ["SAINS"], "validation never rewrites")
        self.assertIn("SAINS_SUKAN", catalogue.subjects)


class CountTests(RejectionCase):
    def test_invalid_counts_are_rejected(self):
        for count in (0, -1, 21, 1.5, True, "2", None):
            with self.subTest(count=repr(count)):
                self.assert_rejected(with_requirements([group("G", ["*"], count=count)]), "count")
                self.assert_rejected(with_requirements([], min_credits=count), "min_credits")
                self.assert_rejected(with_requirements([], min_at_grade=[{"min_grade": "B", "count": count}]), "count")

    def test_impossible_group_counts_are_rejected(self):
        self.assert_rejected(with_requirements([group("G", ["FIZIK", "KIMIA"], count=3)]),
                             "requires 3 distinct subjects but only 2 are listed")
        self.assert_valid(with_requirements([group("G", ["FIZIK", "KIMIA"], count=2)]))

    def test_an_empty_pathway_is_rejected(self):
        data = with_requirements([])
        del data["pathways"][0]["min_credits"]
        self.assert_rejected(data, "has no academic requirement")

    def test_min_at_grade_cannot_repeat_a_grade(self):
        self.assert_rejected(with_requirements([], min_at_grade=[{"min_grade": "B", "count": 5},
                                                                  {"min_grade": "B", "count": 3}]), "repeat a grade")


class AllocationTests(RejectionCase):
    def test_independent_requirements_may_overlap(self):
        data = with_requirements([group("MATH", ["MATEMATIK"], exclusive=False),
                                  group("SCIENCE-OR-MATH", ["MATEMATIK", "FIZIK"], exclusive=False),
                                  group("MATH-AGAIN", ["MATEMATIK"], "B", exclusive=False),
                                  group("ANY-TWO", ["*"], count=2)], min_credits=3)
        self.assert_valid(data)

    def test_overlapping_exclusive_groups_are_allowed_when_distinct_subjects_suffice(self):
        self.assert_valid(with_requirements([group("MATH", ["MATEMATIK", "MATEMATIK_TAMBAHAN"]),
                                             group("OTHER", ["*"], count=2),
                                             group("SCIENCE", ["FIZIK", "KIMIA", "MATEMATIK_TAMBAHAN"])]))

    def test_exclusive_groups_that_cannot_use_distinct_subjects_are_rejected(self):
        self.assert_rejected(with_requirements([group("A", ["FIZIK"]), group("B", ["FIZIK"])]),
                             "need 2 distinct subjects but only 1 are available")
        # the overall union (4 subjects for 3 slots) hides a smaller infeasible subset; Hall's condition finds it
        self.assert_rejected(with_requirements([group("A", ["FIZIK"]), group("B", ["FIZIK"]),
                                                group("C", ["KIMIA", "BIOLOGI", "SAINS"])]), "A, B need 2")
        self.assert_rejected(with_requirements([group("A", ["FIZIK", "KIMIA"], count=2), group("B", ["KIMIA"])]),
                             "need 3 distinct subjects")
        self.assert_valid(with_requirements([group("A", ["FIZIK"], exclusive=False),
                                             group("B", ["FIZIK"], exclusive=False)]))

    def test_each_combination_of_alternatives_must_allow_distinct_subjects(self):
        data = with_requirements([group("BIO", ["BIOLOGI"]),
                                  {"id": "SCI", "any_of": [[group("ALT-BIO", ["BIOLOGI"])],
                                                           [group("ALT-CHEM", ["KIMIA"])]]}])
        self.assert_rejected(data, "BIO")
        data = with_requirements([group("BIO", ["BIOLOGI"], exclusive=False),
                                  {"id": "SCI", "any_of": [[group("ALT-BIO", ["BIOLOGI"])],
                                                           [group("ALT-CHEM", ["KIMIA"])]]}])
        self.assert_valid(data)

    def test_d50_d51_slots_are_exclusive_and_language_credits_are_independent(self):
        data = fixture("D50-D51-MEDICAL")
        groups = {g["id"]: g for g in data["pathways"][0]["requirements"]}
        self.assertTrue(all(groups[i]["exclusive"] for i in ("MED-MATH", "MED-PHYSICS", "MED-CHEMISTRY",
                                                              "MED-BIOLOGY", "MED-OTHER")))
        self.assertFalse(groups["MED-BM"]["exclusive"] or groups["MED-ENGLISH"]["exclusive"])
        self.assertEqual(data["pathways"][0]["min_at_grade"], [{"min_grade": "B", "count": 5}])
        for subject_id in ("FIZIK", "KIMIA", "BIOLOGI"):
            self.assertIn([subject_id], [g["subjects"] for g in groups.values()], "multiple compulsory sciences")
        data["pathways"][0]["requirements"].append(group("MED-PHYSICS-2", ["FIZIK"], "B"))
        self.assert_rejected(data, "need 2 distinct subjects")


class SubstitutionTests(RejectionCase):
    def test_explicit_mathematics_substitutions(self):
        for fixture_id, group_id, basis in (("T101-NURSING", "T101-MATH", "interpretation_ids"),
                                            ("D05-NURSING", "D05-MATH", "source_ids"),
                                            ("D50-D51-MEDICAL", "MED-MATH", "source_ids"),
                                            ("T07-SCIENCE-ALTERNATIVES", "T07-MATH", "source_ids")):
            data = fixture(fixture_id)
            math = next(g for g in data["pathways"][0]["requirements"] if g["id"] == group_id)
            self.assertEqual(math["subjects"], ["MATEMATIK", "MATEMATIK_TAMBAHAN"])
            [substitution] = math["substitutions"]
            self.assertEqual((substitution["subject_id"], substitution["replaces"]), ("MATEMATIK_TAMBAHAN", "MATEMATIK"))
            self.assertTrue(substitution[basis])
        self.assertNotIn("MATEMATIK_TAMBAHAN", json.dumps(fixture("D06-T05-HEALTH")), "no implicit substitution")

    def test_invalid_substitutions_are_rejected(self):
        def math(**substitution):
            return with_requirements([group("MATH", ["MATEMATIK", "MATEMATIK_TAMBAHAN"],
                                            substitutions=[{"subject_id": "MATEMATIK_TAMBAHAN", "replaces": "MATEMATIK",
                                                            "source_ids": ["SD"], **substitution}])])
        self.assert_valid(math())
        self.assert_rejected(math(subject_id="FIZIK"), "must be a subject listed in this group")
        self.assert_rejected(math(replaces="MATEMATIK_TAMBAHAN"), "cannot substitute for itself")
        self.assert_rejected(math(source_ids=[]), "must cite at least one source")
        self.assert_rejected(math(source_ids=["NOT-DECLARED"]), "undeclared source")
        self.assert_rejected(math(interpretation_ids=["OWNER-UNKNOWN"]), "undeclared interpretation")
        self.assert_rejected(with_requirements([group("ANY", ["*"], substitutions=[
            {"subject_id": "MATEMATIK_TAMBAHAN", "replaces": "MATEMATIK", "source_ids": ["SD"]}])]), "wildcard")


class AnyOfAndPathwayTests(RejectionCase):
    def test_t07_science_alternatives(self):
        data = fixture("T07-SCIENCE-ALTERNATIVES")
        science = next(i for i in data["pathways"][0]["requirements"] if i["id"] == "T07-SCIENCE")
        shapes = [[(g["subjects"], g["min_grade"], g["exclusive"]) for g in alternative] for alternative in science["any_of"]]
        self.assertEqual(shapes, [[(["BIOLOGI", "KIMIA"], "C", True)],
                                  [(["FIZIK"], "C", True), (["BIOLOGI"], "E", False)],
                                  [(["SAINS"], "C", True)]])
        references = science["any_of"][2][0]["published_references"]
        self.assertEqual([(r["text"], r["status"]) for r in references],
                         [("General Science", "unmapped"), ("Applied Science", "historical")])

    def test_any_of_structure_limits(self):
        alt = lambda gid, subject: [group(gid, [subject])]
        self.assert_rejected(with_requirements([{"id": "X", "any_of": [alt("A", "FIZIK")]}]), "any_of")
        self.assert_rejected(with_requirements([{"id": "X", "any_of": [alt(c, s) for c, s in
                             (("A", "FIZIK"), ("B", "KIMIA"), ("C", "BIOLOGI"), ("D", "SAINS"), ("E", "EKONOMI"))]}]), "any_of")
        nested = {"id": "X", "any_of": [alt("A", "FIZIK"), [{"id": "Y", "any_of": [alt("B", "KIMIA"), alt("C", "BIOLOGI")]}]]}
        self.assert_rejected(with_requirements([nested]), "cannot be nested")
        self.assert_rejected(with_requirements([{"id": "X", "any_of": [alt("A", "FIZIK"), alt("B", "FIZIK")]}]),
                             "duplicates another alternative")
        four = [{"id": f"X{i}", "any_of": [alt(f"A{i}", "FIZIK"), alt(f"B{i}", "KIMIA")]} for i in range(4)]
        for item in four:
            for alternative in item["any_of"]:
                alternative[0]["exclusive"] = False
        self.assert_rejected(with_requirements(four), "at most 3 any-of")

    def test_identifiers_are_unique(self):
        self.assert_rejected(with_requirements([group("G", ["FIZIK"]), group("G", ["KIMIA"])]), "duplicate identifier")
        data = fixture("R03-BRIDGING")
        data["pathways"][1]["id"] = "R03-SPM"
        self.assert_rejected(data, "duplicate identifier 'R03-SPM'")
        self.assert_rejected(with_requirements([group("g lower", ["FIZIK"])]), "upper-case identifier")

    def test_alternative_pathways_and_pathway_limits(self):
        data = fixture("R03-BRIDGING")
        self.assertEqual([p["id"] for p in data["pathways"]], ["R03-SPM", "R03-BRIDGING"])
        too_many = fixture("A01-MIN-CREDITS")
        too_many["pathways"] = [dict(copy.deepcopy(too_many["pathways"][0]), id=f"P{i}") for i in range(5)]
        self.assert_rejected(too_many, "0 to 4 entries")

    def test_a_pathway_must_cite_its_basis(self):
        data = fixture("A01-MIN-CREDITS")
        del data["pathways"][0]["source_ids"]
        self.assert_rejected(data, "must cite at least one source or owner interpretation")


class PublishedReferenceTests(RejectionCase):
    def refs(self, references, subjects=("BIOLOGI", "FIZIK", "KIMIA")):
        return with_requirements([group("SCIENCE", list(subjects), published_references=references)])

    def test_historical_applied_science_is_preserved_without_mapping(self):
        applied = {"text": "Applied Science", "status": "historical", "historical_subject_id": "APPLIED_SCIENCE_HISTORICAL"}
        self.assert_valid(self.refs([applied]))
        self.assert_rejected(self.refs([dict(applied, candidate_subject_ids=["SAINS"])]), "never mapped")
        self.assert_rejected(self.refs([dict(applied, candidate_subject_ids=["SAINS_TAMBAHAN"])]), "never mapped")
        self.assert_rejected(self.refs([dict(applied, historical_subject_id="SAINS")]), "historical subject of the catalogue")
        self.assert_rejected(self.refs([dict(applied, text="Applied Sciences")]), "name of that historical subject")
        self.assert_rejected(self.refs([dict(applied, status="unmapped", note="x")]), "use status 'historical'")
        for item in ("T07-SCIENCE-ALTERNATIVES", "D01-COMPULSORY", "D05-NURSING", "T101-NURSING", "D06-T05-HEALTH"):
            self.assertIn('"historical_subject_id": "APPLIED_SCIENCE_HISTORICAL"', json.dumps(fixture(item)), item)

    def test_unmapped_references_preserve_pending_names_without_using_them(self):
        general = {"text": "General Science", "status": "unmapped", "candidate_subject_ids": ["SAINS"],
                   "note": "Pending alias of Sains."}
        self.assert_valid(self.refs([general]))
        self.assert_rejected(self.refs([dict(general, text="Physics")]), "recognised subject (FIZIK)")
        self.assert_rejected(self.refs([dict(general, text="Biologi")]), "recognised subject (BIOLOGI)")
        without_note = dict(general)
        del without_note["note"]
        self.assert_rejected(self.refs([without_note]), "must explain")
        self.assert_rejected(self.refs([dict(general, candidate_subject_ids=["FIZIK"])]), "already listed")
        self.assert_rejected(self.refs([dict(general, candidate_subject_ids=["APPLIED_SCIENCE_HISTORICAL"])]),
                             "active subject identifier")
        self.assert_rejected(self.refs([general, dict(general)]), "duplicate published reference")
        self.assert_rejected(self.refs([dict(general, status="pending")]), "'historical' or 'unmapped'")
        self.assert_rejected(with_requirements([group("ANY", ["*"], published_references=[general])]), "wildcard")


class ConditionAndBridgingTests(RejectionCase):
    def test_non_academic_conditions(self):
        kinds = {c["kind"] for f in FIXTURES["fixtures"] for p in f["eligibility"]["pathways"] for c in p["conditions"]}
        self.assertEqual(kinds, {"medical", "colour_vision", "regulatory"})
        data = fixture("R04-MIMET-COLOUR")
        self.assertEqual(data["pathways"][0]["conditions"][0]["kind"], "colour_vision")
        for kind in ("interview", "other"):
            data = fixture("A01-MIN-CREDITS")
            data["pathways"][0]["conditions"] = [{"id": "C1", "kind": kind, "text": "Interview", "source_ids": ["SD"]}]
            self.assert_valid(data)

    def test_conditions_are_text_only_and_need_a_basis(self):
        base = {"id": "C1", "kind": "medical", "text": "Medically fit", "source_ids": ["SD"]}
        for change, expected in ((dict(kind="blood_test"), "must be one of"), (dict(source_ids=[]), "must cite"),
                                 (dict(minimum_value=1), "unknown field"), (dict(student_answer=True), "unknown field"),
                                 (dict(text=""), "non-empty string")):
            data = fixture("A01-MIN-CREDITS")
            data["pathways"][0]["conditions"] = [dict(base, **change)]
            self.assert_rejected(data, expected)

    def test_bridging_alternatives(self):
        data = fixture("R03-BRIDGING")
        bridging = data["pathways"][1]
        self.assertIn("bridging", bridging)
        math = next(g for g in bridging["requirements"] if g["id"] == "R03B-MATH")
        self.assertEqual((math["min_grade"], math["exclusive"]), ("E", False))
        self.assertNotIn("bridging", data["pathways"][0])
        bridging["bridging"] = {"text": "Bridging course"}
        self.assert_rejected(data, "must cite")
        data = fixture("R03-BRIDGING")
        data["pathways"][1]["bridging"]["duration_weeks"] = 12
        self.assert_rejected(data, "unknown field")


class QualificationScopeTests(RejectionCase):
    def test_unsupported_qualifications_are_routes_not_failures(self):
        data = fixture("NON-SPM-ONLY")
        self.assertEqual(data["pathways"], [])
        self.assertNotIn("general_policy", data)
        state = es.rule_state(data)
        self.assertEqual(state, es.RuleState(es.RULES_NO_SPM_PATHWAY, "no_spm_pathway"))
        self.assertFalse(es.allows_positive_claim(state))
        self.assertNotEqual(state.state, es.RULES_UNVERIFIED, "distinguishable from failed or invalid rules")

    def test_other_routes_are_validated_and_never_spm(self):
        for qualification in ("SPM", "spm", "PhD", None):
            data = fixture("A01-MIN-CREDITS")
            data["other_routes"][0]["qualification"] = qualification
            self.assert_rejected(data, "known non-SPM qualification")
        data = fixture("A01-MIN-CREDITS")
        data["other_routes"][0]["source_ids"] = []
        self.assert_rejected(data, "must cite")
        data = fixture("A01-MIN-CREDITS")
        data["other_routes"][0]["min_credits"] = 3
        self.assert_rejected(data, "unknown field")

    def test_verified_or_provisional_rules_need_a_pathway_or_route(self):
        data = fixture("NON-SPM-ONLY")
        data["other_routes"] = []
        self.assert_rejected(data, "need an SPM pathway or a recorded non-SPM route")


class StatusTests(RejectionCase):
    def test_provisional_source_status(self):
        data = fixture("B50-FIVE-CREDITS")
        self.assertEqual((data["verification"]["status"], es.rule_state(data).state), ("provisional", es.RULES_PROVISIONAL))

    def test_verification_and_applicability_are_separate(self):
        data = fixture("A01-MIN-CREDITS")
        data["verification"]["status"] = "verified"
        self.assertEqual(es.rule_state(data).state, es.RULES_PROVISIONAL, "verified sources, unconfirmed intake")
        data["applicability"] = {"status": "confirmed", "intakes": ["2027-JUL"]}
        self.assertEqual(es.rule_state(data).state, es.RULES_VERIFIED)
        data["verification"]["status"] = "provisional"
        self.assertEqual(es.rule_state(data).state, es.RULES_PROVISIONAL, "confirmed intake, provisional sources")

    def test_unverified_intake_applicability(self):
        data = fixture("T101-NURSING")
        self.assertEqual(data["applicability"]["status"], "unconfirmed")
        data["applicability"] = {"status": "confirmed"}
        self.assert_rejected(data, "must name its intakes")
        for intake in ("2027 JAN", "", "x" * 41, 2027):
            data = fixture("T101-NURSING")
            data["applicability"]["intakes"] = [intake]
            self.assert_rejected(data, "intake identifier")
        data = fixture("T101-NURSING")
        data["applicability"]["status"] = "pending"
        self.assert_rejected(data, "'confirmed' or 'unconfirmed'")
        self.assertEqual(es._INTAKE_RE.pattern, repo.APPLICATION_INTAKE_PATTERN)

    def test_verified_rules_need_an_official_source(self):
        data = fixture("T101-NURSING")
        data["sources"] = [s for s in data["sources"] if s["kind"] != "official"]
        data["verification"]["status"] = "verified"
        self.assert_rejected(data, "at least one official source")

    def test_incomplete_rules(self):
        data = fixture("U50-UNRESOLVED")
        self.assertEqual(es.rule_state(data).state, es.RULES_INCOMPLETE)
        data["unresolved"] = []
        self.assert_rejected(data, "must state what is unresolved")
        data = fixture("U50-UNRESOLVED")
        data["pathways"] = []
        del data["general_policy"]
        self.assert_valid(data)
        self.assertEqual(es.rule_state(data).state, es.RULES_INCOMPLETE, "no fabricated criteria needed")
        for status in ("verified", "provisional"):
            data = fixture("U50-UNRESOLVED")
            data["verification"]["status"] = status
            self.assert_rejected(data, "cannot have unresolved entries")

    def test_conflicting_rules(self):
        data = fixture("A01-MIN-CREDITS")
        data["verification"]["status"] = "source_conflict"
        self.assert_rejected(data, "must record the conflict")
        data["unresolved"] = [{"id": "CONFLICT", "kind": "source_conflict", "text": "P12 and SD differ",
                               "refers_to": ["A01-SPM"]}]
        self.assert_valid(data)
        self.assertEqual(es.rule_state(data).state, es.RULES_CONFLICT)
        data["unresolved"][0]["refers_to"] = ["NOWHERE"]
        self.assert_rejected(data, "must name a pathway")

    def test_unverified_rules(self):
        data = fixture("A01-MIN-CREDITS")
        data["verification"]["status"] = "unverified"
        self.assert_valid(data)
        self.assertEqual(es.rule_state(data), es.RuleState(es.RULES_UNVERIFIED, "status"))

    def test_owner_interpretations_are_explicit(self):
        data = fixture("D06-T05-HEALTH")
        [interpretation] = data["interpretations"]
        self.assertEqual((interpretation["decision"], interpretation["approved_by"]), ("D10", "project_owner"))
        data["interpretations"][0]["approved_by"] = "admin"
        self.assert_rejected(data, "must be 'project_owner'")
        data = fixture("D06-T05-HEALTH")
        data["interpretations"][0]["approved_on"] = "2026-13-01"
        self.assert_rejected(data, "ISO date")
        data = fixture("D06-T05-HEALTH")
        data["interpretations"] = []
        self.assert_rejected(data, "undeclared interpretation")

    def test_sources_are_validated(self):
        for change, expected in ((dict(kind="blog"), "must be one of"), (dict(url="http://unikl.edu.my"), "https"),
                                 (dict(accessed="1 Dec 2026"), "ISO date"), (dict(id="sd"), "upper-case")):
            data = fixture("A01-MIN-CREDITS")
            data["sources"][0].update(change)
            self.assert_rejected(data, expected)
        data = fixture("A01-MIN-CREDITS")
        data["sources"] = []
        self.assert_rejected(data, "sources")


class RuleStateTests(unittest.TestCase):
    def test_missing_invalid_and_unresolved_rules_never_support_a_positive_claim(self):
        incomplete, unverified, conflict = fixture("U50-UNRESOLVED"), fixture("A01-MIN-CREDITS"), fixture("A01-MIN-CREDITS")
        unverified["verification"]["status"] = "unverified"
        conflict["verification"]["status"] = "source_conflict"
        conflict["unresolved"] = [{"id": "C", "kind": "source_conflict", "text": "Sources differ"}]
        empty_pathways = fixture("U50-UNRESOLVED")
        empty_pathways["pathways"] = []
        del empty_pathways["general_policy"]
        cases = {"missing": None, "empty object": {}, "invalid": {"schema_version": 1}, "incomplete": incomplete,
                 "empty incomplete": empty_pathways, "unverified": unverified, "conflict": conflict,
                 "unsupported": fixture("NON-SPM-ONLY")}
        for name, data in cases.items():
            with self.subTest(case=name):
                self.assertFalse(es.allows_positive_claim(es.rule_state(data)))
        self.assertEqual(es.rule_state(None), es.RuleState(es.RULES_UNVERIFIED, "missing"))
        self.assertEqual(es.rule_state({}), es.RuleState(es.RULES_UNVERIFIED, "invalid"))
        self.assertTrue(es.allows_positive_claim(es.rule_state(fixture("A01-MIN-CREDITS"))))


class LegacyCompatibilityTests(unittest.TestCase):
    def test_legacy_programme_documents_are_unchanged(self):
        records = json.loads(LEGACY_JSON.read_text(encoding="utf-8"))
        self.assertEqual(len(records), 35)
        for record in records:
            with self.subTest(program=record["program_id"]):
                legacy = dict(record, status="active")
                before = repo.normalize_program(record["program_id"], legacy)
                with_eligibility = dict(legacy, eligibility=fixture("A01-MIN-CREDITS"))
                self.assertEqual(repo.normalize_program(record["program_id"], with_eligibility), before)
                self.assertNotIn("eligibility", before)
                self.assertEqual(es.rule_state(legacy.get("eligibility")),
                                 es.RuleState(es.RULES_UNVERIFIED, "missing"), "no implicit conversion")

    def test_the_schema_never_reads_or_converts_legacy_fields(self):
        tree = ast.parse(MODULE_FILE.read_text(encoding="utf-8"))
        constants = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        for legacy_field in ("min_spm_credits", "min_math_grade", "min_bm_grade", "min_bi_grade", "requires_science",
                             "min_requirements_text"):
            self.assertNotIn(legacy_field, constants)

    def test_live_code_does_not_use_the_schema_yet(self):
        for path in (BACKEND_DIR / "services" / "recommendation_service.py",
                     BACKEND_DIR / "services" / "program_repository.py",
                     *sorted((BACKEND_DIR / "routes").glob("*.py")), BACKEND_DIR / "main.py"):
            self.assertNotIn("eligibility_schema", path.read_text(encoding="utf-8"), path.name)

    def test_the_component_reads_only_its_reference_files(self):
        tree = ast.parse(MODULE_FILE.read_text(encoding="utf-8"))
        imported = {alias.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for alias in n.names}
        imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        self.assertEqual(imported, {"datetime", "itertools", "json", "re", "functools", "pathlib", "typing", "services"})
        source = MODULE_FILE.read_text(encoding="utf-8")
        for forbidden in ("firebase", "firestore.client", "requests", "urllib", "socket", "os.environ", "getenv",
                          "chroma", "write_text", "open(POLICY_PATH, \"w"):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
