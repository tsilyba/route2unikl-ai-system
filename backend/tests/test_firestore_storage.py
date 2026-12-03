# backend/tests/test_firestore_storage.py
"""
Milestone M4-3D4C-R1: Firestore storage-compatibility validation (services/firestore_storage.py) and its use by the
read-only planner and the importer; the T07 regression fixture (its original nested-array rule).

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: pure, offline tests (no Firebase, network or emulator; the isolation guards are active). These tests exercise
the NEW guards directly: the Python Firestore client accepted the original incompatible structure, so its encoding
behaviour is not evidence.
"""
import copy
import datetime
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

from scripts import import_programs_emulator as importer  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from services import eligibility_schema as schema  # noqa: E402
from services import firestore_storage as fs  # noqa: E402
from services import program_repository as repository  # noqa: E402

FIXTURE = json.loads((BACKEND_DIR / "tests" / "fixtures" / "t07_eligibility_revision1_nested_arrays.json")
                     .read_text(encoding="utf-8"))
ORIGINAL_T07 = FIXTURE["eligibility"]
REVIEWED = planner.load_reviewed()
MANIFEST = planner.load_manifest()
CORRECTED_T07 = next(p for p in REVIEWED["programmes"] if p["programme_code"] == "T07")["eligibility"]
ORIGINAL_REVIEWED_FINGERPRINT = "f594a3dd4ea09c0afecb9dc5c07d3f048ed10667dc9e10e9145eab819f42a2b6"
T07_PATHS = ["eligibility.pathways[0].requirements[1].any_of[0]", "eligibility.pathways[0].requirements[1].any_of[1]",
             "eligibility.pathways[0].requirements[1].any_of[2]"]


def paths(issues):
    return [issue.path for issue in issues]


class ValidatorTests(unittest.TestCase):
    def test_nested_arrays_are_rejected_at_any_depth_with_exact_paths(self):
        self.assertEqual(paths(fs.value_issues([[1]], "a")), ["a[0]"])
        self.assertEqual(paths(fs.value_issues({"m": {"n": [1, [2, 3]]}})), ["m.n[1]"])
        self.assertEqual(paths(fs.value_issues({"x": [{"y": [[1]]}]})), ["x[0].y[0]"])
        deep = {"a": [{"b": {"c": [{"d": [["e"]]}]}}]}
        self.assertEqual(paths(fs.value_issues(deep)), ["a[0].b.c[0].d[0]"])
        self.assertTrue(all(issue.problem == fs.NESTED_ARRAY for issue in fs.value_issues([[1], [[2]]])))
        self.assertEqual(paths(fs.value_issues([[1], [[2]]], "v")), ["v[0]", "v[1]", "v[1][0]"])

    def test_arrays_through_map_boundaries_are_allowed(self):
        for value in ([{"a": [1, 2]}], [{"groups": [{"subjects": ["X"]}]}], {"a": [{"b": [{"c": [1]}]}]}, [], [{}],
                      {"empty": []}, [None, True, 1, 1.5, "s", b"b", datetime.datetime(2026, 1, 1)]):
            with self.subTest(value=value):
                self.assertEqual(fs.value_issues(value), [])

    def test_unsupported_values_and_field_names(self):
        cases = {
            "tuple": ({"t": (1, 2)}, "unsupported value type tuple"),
            "set": ({"s": {1}}, "unsupported value type set"),
            "object": ({"o": object()}, "unsupported value type object"),
            "int64": ({"i": 2 ** 63}, "integer outside the 64-bit signed range"),
            "reserved name": ({"__name__": 1}, "reserved field name"),
            "empty name": ({"": 1}, "empty field name"),
            "non-string key": ({1: "x"}, "field name is not a string"),
            "long name": ({"k" * 1501: 1}, "field name longer than 1500 bytes"),
            "long string": ({"s": "x" * (fs.MAX_FIELD_VALUE_BYTES + 1)}, "string longer than"),
        }
        for name, (value, expected) in cases.items():
            with self.subTest(case=name):
                issues = fs.value_issues(value)
                self.assertTrue(any(expected in issue.problem for issue in issues), issues)
        self.assertEqual(fs.value_issues({"i": 2 ** 63 - 1, "j": -(2 ** 63)}), [])

    def test_depth_and_document_size(self):
        value = current = {}
        for _ in range(25):
            current["n"] = {}
            current = current["n"]
        self.assertTrue(any("nested deeper than 20" in issue.problem for issue in fs.value_issues(value)))
        big = {"k": "x" * 600_000, "l": "y" * 600_000}
        self.assertTrue(any("document size" in issue.problem for issue in fs.document_issues(big, "doc")))
        self.assertEqual(fs.document_issues({"a": "b"}, "doc"), [])
        self.assertEqual(fs.document_size({"a": "b"}, "doc", "programs"), (8 + 1 + 3 + 1 + 16) + (2 + 2) + 32)
        self.assertTrue(fs.document_issues(["not", "a", "map"], "doc"))

    def test_describe_names_the_programme_and_path(self):
        lines = fs.describe(fs.value_issues(ORIGINAL_T07, "eligibility"), "T07 (unikl_mestech_diploma_medical_health_sciences)")
        self.assertEqual(lines[0], f"T07 (unikl_mestech_diploma_medical_health_sciences): {T07_PATHS[0]}: {fs.NESTED_ARRAY}")


class T07RegressionTests(unittest.TestCase):
    def test_the_original_rule_is_academically_valid_but_not_storable(self):
        self.assertEqual(schema.validate_eligibility(ORIGINAL_T07), [])
        self.assertEqual(paths(fs.value_issues(ORIGINAL_T07, "eligibility")), T07_PATHS)

    def test_the_corrected_rule_passes_both_and_is_revision_2(self):
        self.assertEqual(schema.validate_eligibility(CORRECTED_T07), [])
        self.assertEqual(fs.value_issues(CORRECTED_T07, "eligibility"), [])
        self.assertEqual((ORIGINAL_T07["revision"], CORRECTED_T07["revision"]), (1, 2))
        self.assertEqual([p["id"] for p in CORRECTED_T07["pathways"]],
                         ["T07-SPM-BIO-CHEM", "T07-SPM-PHYSICS-BIOLOGY", "T07-SPM-SCIENCE"])
        self.assertNotIn("any_of", json.dumps(CORRECTED_T07))
        for key in ("schema_version", "scope", "general_policy", "verification", "applicability", "sources",
                    "interpretations", "other_routes"):
            self.assertEqual(CORRECTED_T07[key], ORIGINAL_T07[key], key)

    def test_each_corrected_pathway_keeps_every_original_requirement(self):
        (original,) = ORIGINAL_T07["pathways"]
        science = next(item for item in original["requirements"] if "any_of" in item)
        fixed = [item for item in original["requirements"] if "any_of" not in item]
        for pathway, alternative in zip(CORRECTED_T07["pathways"], science["any_of"]):
            with self.subTest(pathway=pathway["id"]):
                self.assertEqual([g for g in pathway["requirements"] if g not in alternative], fixed)
                self.assertEqual([g for g in pathway["requirements"] if g in alternative], alternative)
                for key in ("conditions", "source_ids", "interpretation_ids", "min_credits"):
                    self.assertEqual(pathway[key], original[key], key)
                self.assertIn("Not a new academic requirement", pathway["notes"])

    def test_the_fixture_is_the_approved_rule_and_the_other_34_objects_are_unchanged(self):
        """Undoing exactly the three documented R1 changes reproduces the ORIGINAL approved artefact fingerprint."""
        original = copy.deepcopy(REVIEWED)
        t07 = next(p for p in original["programmes"] if p["programme_code"] == "T07")
        t07["eligibility"] = copy.deepcopy(ORIGINAL_T07)
        original["validation"]["programmes"]["T07"]["caveats"].pop()
        del original["storage_corrections"]
        self.assertEqual(planner.fingerprint(original), ORIGINAL_REVIEWED_FINGERPRINT)
        self.assertEqual(REVIEWED["storage_corrections"][0]["programme_code"], "T07")

    def test_all_35_corrected_rule_objects_pass_both_validations(self):
        self.assertEqual(len(REVIEWED["programmes"]), 35)
        for programme in REVIEWED["programmes"]:
            with self.subTest(code=programme["programme_code"]):
                self.assertEqual(schema.validate_eligibility(programme["eligibility"]), [])
                self.assertEqual(fs.value_issues(programme["eligibility"], "eligibility"), [])
        states = [p["eligibility"]["verification"]["status"] for p in REVIEWED["programmes"]]
        self.assertEqual((states.count("provisional"), states.count("incomplete"), states.count("verified")), (32, 3, 0))


def reviewed_with_original_t07():
    reviewed = copy.deepcopy(REVIEWED)
    next(p for p in reviewed["programmes"] if p["programme_code"] == "T07")["eligibility"] = copy.deepcopy(ORIGINAL_T07)
    manifest = copy.deepcopy(MANIFEST)
    manifest["reviewed_catalogue"]["fingerprint_sha256"] = planner.fingerprint(reviewed)
    return reviewed, manifest


class PlannerStorageTests(unittest.TestCase):
    def test_the_planner_refuses_a_reviewed_artefact_that_is_not_storable(self):
        reviewed, manifest = reviewed_with_original_t07()
        errors = planner.validate_reviewed(reviewed, manifest)
        self.assertIn(f"reviewed: T07 (unikl_mestech_diploma_medical_health_sciences) not storable in Firestore: "
                      f"{T07_PATHS[0]}: {fs.NESTED_ARRAY}", errors)
        self.assertEqual(planner.validate_reviewed(REVIEWED, MANIFEST), [])

    def test_an_incompatible_operation_is_a_blocking_conflict_never_safe(self):
        reviewed, manifest = reviewed_with_original_t07()
        docs = {r["program_id"]: planner.StoredDocument({**r, "status": "active"}, "T0") for r in planner.load_baseline()}
        blockers, _ = planner.assess_t101(planner.load_t101_draft(), planner.t101_entry(manifest), reviewed)
        plan = planner.build_plan(manifest, reviewed, docs, blockers, None, planner.load_baseline())
        self.assertFalse(plan.permitted_without_t101)
        self.assertIn("unikl_mestech_diploma_medical_health_sciences (T07) not storable in Firestore, update payload: "
                      f"{T07_PATHS[0]}: {fs.NESTED_ARRAY}", plan.conflicts)
        self.assertTrue(any("projected document" in c for c in plan.conflicts))
        clean = planner.build_plan(MANIFEST, REVIEWED, docs, blockers, None, planner.load_baseline())
        self.assertEqual((clean.conflicts, clean.drift), ((), ()))

    def test_the_t101_proposal_is_checked_and_stays_blocked(self):
        reviewed = copy.deepcopy(REVIEWED)
        reviewed["t101_programme_record_proposal"]["fields"]["preparatory_guideline"] = [["nested"]]
        manifest = copy.deepcopy(MANIFEST)
        manifest["reviewed_catalogue"]["fingerprint_sha256"] = planner.fingerprint(reviewed)
        self.assertTrue(any("T101 proposed document not storable in Firestore: preparatory_guideline[0]" in e
                            for e in planner.validate_reviewed(reviewed, manifest)))
        blockers, document = planner.assess_t101(planner.load_t101_draft(), planner.t101_entry(MANIFEST), REVIEWED)
        self.assertEqual(len(blockers), 4)
        self.assertIsNone(document)


class ImporterStorageTests(unittest.TestCase):
    def test_the_runtime_catalogue_is_storable_and_still_imports(self):
        result = importer.preflight(importer.load_catalogue())
        self.assertEqual(result.errors, [])
        for record in importer.load_catalogue():
            self.assertEqual(fs.document_issues({**record, "status": "active"}, record["program_id"]), [])

    def test_the_importer_refuses_a_non_storable_document(self):
        records = importer.load_catalogue()
        real = repository.normalize_program

        def passthrough(doc_id, data, include_eligibility=False):
            """Stands in for a repository check that let a non-storable value through (defence in depth)."""
            if doc_id != records[0]["program_id"]:
                return real(doc_id, data)
            return {**real(doc_id, {**data, "knowledge_context": "placeholder"}), "knowledge_context": data["knowledge_context"]}
        with mock.patch.object(repository, "normalize_program", passthrough):
            records[0] = {**records[0], "knowledge_context": [["nested"]]}
            result = importer.preflight(records)
        self.assertTrue(any("not storable in Firestore: knowledge_context[0]" in e for e in result.errors), result.errors)

    def test_the_importer_still_rejects_both_protected_artefacts(self):
        for document in (REVIEWED, planner.load_t101_draft()):
            self.assertTrue(importer.preflight(document).errors)


if __name__ == "__main__":
    unittest.main()
