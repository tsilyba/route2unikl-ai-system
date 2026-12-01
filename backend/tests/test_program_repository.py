# backend/tests/test_program_repository.py
"""
Milestone M4-1: the shared, read-only programme repository (services/program_repository.py).

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: Firestore is an in-memory fake that has no write methods; `_get_db` is patched in every test, so
no Firebase app is created and nothing leaves the process (the isolation guards are active as well). The
static JSON is read here ONLY as a test fixture, to prove that the 35 existing records fit the schema.
"""
import ast
import copy
import importlib.util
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

from google.api_core import exceptions as google_exceptions  # noqa: E402

from core.firebase import FirebaseConfigError  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import recommendation_service  # noqa: E402

JSON_FIXTURE_PATH = BACKEND_DIR.parent / "frontend" / "src" / "assets" / "unikl_foundation_testplan.json"
MANIFEST_PATH = BACKEND_DIR / "data" / "catalogue" / "unikl_catalogue_2027_manifest.json"
SECRET = "SECRET-VALUE-must-not-appear"


def json_fixture_records():
    """The existing 35 programme records, loaded for this test only."""
    with open(JSON_FIXTURE_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)


def manifest_programmes():
    """The 35 entries of the approved 2027 catalogue manifest (M4-3C), loaded for this test only."""
    with open(MANIFEST_PATH, "r", encoding="utf-8") as handle:
        return json.load(handle)["programmes"]


def manifest_metadata(entry):
    """The catalogue metadata a future migration would add for one manifest entry (no intakes: none exist)."""
    return {name: entry[name] for name in ("programme_code", "institute", "source_document", "source_as_at")}


def catalogue_metadata(**overrides):
    """Complete, synthetic optional catalogue metadata (the intake identifiers are placeholders, not data)."""
    metadata = {
        "programme_code": "A52",
        "institute": "MIIT",
        "application_intakes": ["intake_a", "intake-b"],
        "source_document": "Synthetic source document",
        "source_as_at": "2026-11-26",
    }
    metadata.update(overrides)
    return metadata


def program_doc(program_id="unikl_test_foundation_alpha", **overrides):
    """A complete, valid synthetic programme document (with management metadata, which is never returned)."""
    doc = {
        "program_id": program_id,
        "title": "Foundation in Alpha",
        "level": "Foundation",
        "campuses": "UniKL TEST",
        "major_category": "Test Category",
        "pathway_category": "Test Pathway",
        "specialisation": "Testing",
        "min_spm_credits": 5,
        "min_math_grade": "C",
        "min_bm_grade": "E",
        "min_bi_grade": "E",
        "requires_science": True,
        "min_requirements_text": "Five credits including Mathematics.",
        "short_description": "A synthetic programme.",
        "knowledge_context": "Synthetic knowledge context.",
        "link": "https://example.test/alpha",
        "alternative_pathway_ids": ["unikl_test_diploma_beta"],
        "preparatory_guideline": [
            {"title": "Resource 1", "platform": "YouTube", "subject": "Mathematics", "link": "https://example.test/r1"},
        ],
        "status": "active",
        "created_at": "2026-11-30T00:00:00Z",
        "updated_at": "2026-11-30T00:00:00Z",
        "updated_by": "admin-uid-synthetic",
        "version": 3,
    }
    doc.update(overrides)
    return doc


# --------------------------------------------------------------------------------------------------
# A strict in-memory Firestore: only collection(), stream(), document() and get() exist. Any write
# method (set, add, update, delete, batch, transaction, ...) raises AttributeError and fails the test.
# --------------------------------------------------------------------------------------------------
class FakeSnapshot:
    __slots__ = ("id", "_data", "exists")

    def __init__(self, doc_id, data):
        self.id = doc_id
        self._data = data
        self.exists = data is not None

    def to_dict(self):
        return copy.deepcopy(self._data) if self._data is not None else None


class FakeDocumentRef:
    __slots__ = ("_collection", "_doc_id")

    def __init__(self, collection, doc_id):
        self._collection = collection
        self._doc_id = doc_id

    def get(self):
        self._collection.calls.append(("get", self._doc_id))
        if self._collection.get_error is not None:
            raise self._collection.get_error
        return FakeSnapshot(self._doc_id, self._collection.docs.get(self._doc_id))


class FakeCollection:
    __slots__ = ("docs", "calls", "stream_error", "get_error", "fail_after")

    def __init__(self, docs):
        self.docs = docs
        self.calls = []
        self.stream_error = None
        self.get_error = None
        self.fail_after = None

    def stream(self):
        self.calls.append(("stream",))
        if self.stream_error is not None:
            raise self.stream_error
        for index, (doc_id, data) in enumerate(list(self.docs.items())):
            if self.fail_after is not None and index >= self.fail_after:
                raise google_exceptions.ServiceUnavailable(f"interrupted {SECRET}")
            yield FakeSnapshot(doc_id, data)

    def document(self, doc_id):
        self.calls.append(("document", doc_id))
        return FakeDocumentRef(self, doc_id)


class FakeFirestore:
    __slots__ = ("programs", "collections")

    def __init__(self, docs=None):
        self.programs = FakeCollection(dict(docs or {}))
        self.collections = []

    def collection(self, name):
        self.collections.append(name)
        if name != repo.PROGRAMS_COLLECTION:
            raise AssertionError(f"unexpected collection {name}")
        return self.programs


class RepositoryTestCase(unittest.TestCase):
    def setUp(self):
        self.db = FakeFirestore()
        patcher = mock.patch("services.program_repository._get_db", return_value=self.db)
        self.get_db = patcher.start()
        self.addCleanup(patcher.stop)

    def put(self, doc_id, data):
        self.db.programs.docs[doc_id] = data


# --------------------------------------------------------------------------------------------------
class NormalizationTests(unittest.TestCase):
    def test_valid_document_returns_exactly_the_public_fields_in_order(self):
        program = repo.normalize_program("unikl_test_foundation_alpha", program_doc())
        self.assertEqual(tuple(program), repo.PUBLIC_FIELDS)
        self.assertEqual(len(repo.PROGRAM_FIELDS), 18)
        self.assertEqual(repo.PUBLIC_FIELDS[-1], "status")
        for name in ("created_at", "updated_at", "updated_by", "version"):
            self.assertNotIn(name, program)
        self.assertEqual(program["preparatory_guideline"], program_doc()["preparatory_guideline"])

    def test_unknown_fields_are_ignored_and_never_returned(self):
        doc = program_doc(internal_note=SECRET)
        doc["preparatory_guideline"][0]["internal"] = SECRET
        program = repo.normalize_program("unikl_test_foundation_alpha", doc)
        self.assertNotIn("internal_note", program)
        self.assertNotIn(SECRET, json.dumps(program))

    def test_normalization_does_not_mutate_the_document(self):
        doc = program_doc()
        before = copy.deepcopy(doc)
        repo.normalize_program("unikl_test_foundation_alpha", doc)
        self.assertEqual(doc, before)

    def test_grades_match_the_recommendation_engine(self):
        self.assertEqual(set(repo.GRADES), set(recommendation_service.GRADE_SCALE) | {"NONE"})


class JsonCompatibilityTests(unittest.TestCase):
    """The existing 35 JSON records (test-only fixture) fit the schema unchanged, once a status is added."""

    @classmethod
    def setUpClass(cls):
        cls.records = json_fixture_records()

    def test_there_are_35_records_with_exactly_the_18_fields(self):
        self.assertEqual(len(self.records), 35)
        for record in self.records:
            self.assertEqual(tuple(record), repo.PROGRAM_FIELDS, record.get("program_id"))

    def test_every_record_normalizes_unchanged_in_names_types_and_values(self):
        for record in self.records:
            with self.subTest(program_id=record["program_id"]):
                program = repo.normalize_program(record["program_id"], {**record, "status": "active"})
                self.assertEqual(program, {**record, "status": "active"})
                for name in repo.PROGRAM_FIELDS:
                    self.assertIs(type(program[name]), type(record[name]), name)

    def test_ids_are_unique_and_every_alternative_resolves(self):
        ids = [record["program_id"] for record in self.records]
        self.assertEqual(len(set(ids)), 35)
        for record in self.records:
            for alternative in record["alternative_pathway_ids"]:
                self.assertIn(alternative, ids)

    def test_a_record_without_status_is_invalid(self):
        record = self.records[0]
        with self.assertRaises(repo.InvalidProgramDocument):
            repo.normalize_program(record["program_id"], record)


class InvalidDocumentTests(unittest.TestCase):
    def assert_invalid(self, data, doc_id="unikl_test_foundation_alpha"):
        with self.assertRaises(repo.InvalidProgramDocument) as context:
            repo.normalize_program(doc_id, data)
        self.assertNotIn(SECRET, str(context.exception), "messages name fields, never values")
        return context.exception

    def test_status_must_be_explicit(self):
        doc = program_doc()
        del doc["status"]
        self.assert_invalid(doc)
        for value in (None, "", "Active", "ACTIVE", "deleted", "draft", True, 1, SECRET):
            self.assert_invalid(program_doc(status=value))

    def test_each_of_the_18_fields_is_required(self):
        for name in repo.PROGRAM_FIELDS:
            doc = program_doc()
            del doc[name]
            with self.subTest(field=name):
                self.assert_invalid(doc)

    def test_wrong_types_and_values_are_refused(self):
        cases = {
            "min_spm_credits": [True, "5", 5.0, -1, 21, None],
            "requires_science": ["true", 1, 0, None],
            "level": ["foundation", "Degree", "", None],
            "min_math_grade": ["c", "F", "", None, 1],
            "min_bm_grade": ["e", "TH"],
            "min_bi_grade": ["none"],
            "link": ["http://example.test", "https://", "https://example.test/a b", "javascript:alert(1)", "", None],
            "title": ["", "   ", None, 5, SECRET * 400],
            "campuses": [["UniKL MIIT"], ""],
            "alternative_pathway_ids": ["unikl_x", None, ["Bad ID"], ["unikl_test_foundation_alpha"],
                                        ["unikl_dup", "unikl_dup"], [1]],
            "preparatory_guideline": [None, "x", [None], [{}],
                                      [{"title": "t", "platform": "p", "subject": "s", "url": "https://example.test"}],
                                      [{"title": "t", "platform": "p", "link": "https://example.test"}],
                                      [{"title": "t", "platform": "p", "subject": "s", "link": "http://example.test"}],
                                      [{"title": "", "platform": "p", "subject": "s", "link": "https://example.test"}]],
        }
        for name, values in cases.items():
            for value in values:
                with self.subTest(field=name, value=str(value)[:40]):
                    self.assert_invalid(program_doc(**{name: value}))

    def test_document_id_must_equal_program_id(self):
        self.assert_invalid(program_doc(program_id="unikl_other_programme"))
        doc = program_doc()
        del doc["program_id"]
        self.assert_invalid(doc)

    def test_document_id_must_be_a_valid_programme_id(self):
        for doc_id in ("Unikl_Upper", "unikl-dash", "unikl__double", "_unikl", "unikl_", "", None, 7, "a" * 101,
                       "unikl test", "unikl/../x"):
            with self.subTest(doc_id=doc_id):
                self.assert_invalid(program_doc(program_id=doc_id), doc_id=doc_id)

    def test_a_document_that_is_not_an_object_is_refused(self):
        for data in (None, [], "text", 5):
            self.assert_invalid(data)


# --------------------------------------------------------------------------------------------------
class ListProgramsTests(RepositoryTestCase):
    def seed(self):
        self.put("unikl_c_diploma", program_doc("unikl_c_diploma", title="Diploma Charlie", level="Diploma",
                                                alternative_pathway_ids=[]))
        self.put("unikl_a_foundation", program_doc("unikl_a_foundation", title="foundation alpha",
                                                   alternative_pathway_ids=[]))
        self.put("unikl_b_foundation", program_doc("unikl_b_foundation", title="Foundation Alpha",
                                                   alternative_pathway_ids=[]))
        self.put("unikl_old_diploma", program_doc("unikl_old_diploma", title="Archived Diploma", level="Diploma",
                                                  status="archived", alternative_pathway_ids=[]))
        self.put("unikl_broken", program_doc("unikl_broken", status=None))
        self.put("unikl_mismatch", program_doc("unikl_other"))

    def test_only_active_valid_programmes_by_default_in_stable_order(self):
        self.seed()
        listing = repo.list_programs()
        # Ordered by title ignoring case ("Diploma Charlie" < "foundation alpha" == "Foundation Alpha"),
        # then by programme ID for equal titles.
        self.assertEqual([p["program_id"] for p in listing.programs],
                         ["unikl_c_diploma", "unikl_a_foundation", "unikl_b_foundation"])
        self.assertTrue(all(p["status"] == "active" for p in listing.programs))
        self.assertEqual(listing.invalid_ids, ("unikl_broken", "unikl_mismatch"))

    def test_ordering_is_deterministic_whatever_the_firestore_order(self):
        self.seed()
        first = [p["program_id"] for p in repo.list_programs().programs]
        self.db.programs.docs = dict(reversed(list(self.db.programs.docs.items())))
        self.assertEqual([p["program_id"] for p in repo.list_programs().programs], first)

    def test_archived_programmes_only_when_requested(self):
        self.seed()
        ids = [p["program_id"] for p in repo.list_programs(include_archived=True).programs]
        self.assertIn("unikl_old_diploma", ids)
        self.assertEqual(ids[0], "unikl_old_diploma", "ordered by title")

    def test_level_filter(self):
        self.seed()
        self.assertEqual([p["program_id"] for p in repo.list_programs(level="Diploma").programs], ["unikl_c_diploma"])
        self.assertEqual(len(repo.list_programs(level="Foundation").programs), 2)
        self.assertEqual([p["program_id"] for p in repo.list_programs(include_archived=True, level="Diploma").programs],
                         ["unikl_old_diploma", "unikl_c_diploma"])
        for level in ("diploma", "Degree", ""):
            with self.assertRaises(ValueError):
                repo.list_programs(level=level)

    def test_an_empty_collection_gives_an_empty_listing(self):
        listing = repo.list_programs()
        self.assertEqual(listing.programs, [])
        self.assertEqual(listing.invalid_ids, ())

    def test_reads_only_the_programs_collection_and_never_caches(self):
        self.seed()
        repo.list_programs()
        repo.list_programs()
        self.assertEqual(self.db.collections, ["programs", "programs"])
        self.assertEqual(self.db.programs.calls, [("stream",), ("stream",)])
        self.assertEqual(self.get_db.call_count, 2)

    def test_invalid_documents_are_logged_by_id_only(self):
        self.put("unikl_broken", program_doc("unikl_broken", title=SECRET * 2000))
        with self.assertLogs("services.program_repository", level="WARNING") as logs:
            listing = repo.list_programs()
        self.assertEqual(listing.invalid_ids, ("unikl_broken",))
        self.assertNotIn(SECRET, "\n".join(logs.output))


class FirestoreFailureTests(RepositoryTestCase):
    def assert_unavailable(self, call):
        with self.assertLogs("services.program_repository", level="ERROR") as logs:
            with self.assertRaises(repo.ProgramRepositoryUnavailable):
                call()
        self.assertNotIn(SECRET, "\n".join(logs.output))

    def test_configuration_failure(self):
        self.get_db.side_effect = FirebaseConfigError(f"mode not set {SECRET}")
        self.assert_unavailable(repo.list_programs)
        self.assert_unavailable(lambda: repo.get_program("unikl_a_foundation"))

    def test_stream_failure_and_interrupted_stream(self):
        self.put("unikl_a_foundation", program_doc("unikl_a_foundation", alternative_pathway_ids=[]))
        self.db.programs.stream_error = google_exceptions.ServiceUnavailable(f"down {SECRET}")
        self.assert_unavailable(repo.list_programs)
        self.db.programs.stream_error = None
        self.db.programs.fail_after = 0
        self.assert_unavailable(repo.list_programs)

    def test_document_read_failure(self):
        self.db.programs.get_error = google_exceptions.DeadlineExceeded(f"slow {SECRET}")
        self.assert_unavailable(lambda: repo.get_program("unikl_a_foundation"))

    def test_no_json_fallback_on_failure(self):
        self.get_db.side_effect = google_exceptions.ServiceUnavailable("down")
        real_open = open

        def guarded_open(file, *args, **kwargs):
            if "unikl_foundation_testplan" in str(file):
                raise AssertionError("the repository must never read the static JSON")
            return real_open(file, *args, **kwargs)

        with mock.patch("builtins.open", side_effect=guarded_open):
            with self.assertRaises(repo.ProgramRepositoryUnavailable), self.assertLogs("services.program_repository"):
                repo.list_programs()


class GetProgramTests(RepositoryTestCase):
    def test_active_programme(self):
        self.put("unikl_a_foundation", program_doc("unikl_a_foundation", alternative_pathway_ids=[]))
        program = repo.get_program("unikl_a_foundation")
        self.assertEqual(program["program_id"], "unikl_a_foundation")
        self.assertEqual(tuple(program), repo.PUBLIC_FIELDS)
        self.assertEqual(self.db.programs.calls, [("document", "unikl_a_foundation"), ("get", "unikl_a_foundation")])

    def test_archived_programme_only_when_requested(self):
        self.put("unikl_old", program_doc("unikl_old", status="archived", alternative_pathway_ids=[]))
        with self.assertRaises(repo.ProgramNotFound):
            repo.get_program("unikl_old")
        self.assertEqual(repo.get_program("unikl_old", include_archived=True)["status"], "archived")

    def test_missing_and_invalid_programmes_are_not_found(self):
        with self.assertRaises(repo.ProgramNotFound):
            repo.get_program("unikl_missing")
        self.put("unikl_broken", program_doc("unikl_broken", status=None))
        with self.assertLogs("services.program_repository", level="WARNING"):
            with self.assertRaises(repo.ProgramNotFound):
                repo.get_program("unikl_broken")

    def test_invalid_ids_never_reach_firestore(self):
        for program_id in ("Bad ID", "UPPER", "a" * 101, "", None, "unikl/../x", "unikl-dash"):
            with self.subTest(program_id=program_id):
                with self.assertRaises(repo.ProgramNotFound):
                    repo.get_program(program_id)
        self.assertEqual(self.db.programs.calls, [])
        self.get_db.assert_not_called()


# --------------------------------------------------------------------------------------------------
# M4-3C Phase A: optional 2027 catalogue metadata.
# --------------------------------------------------------------------------------------------------
class CatalogueMetadataTests(unittest.TestCase):
    def normalize(self, data, doc_id="unikl_test_foundation_alpha"):
        return repo.normalize_program(doc_id, data)

    def assert_invalid(self, data):
        with self.assertRaises(repo.InvalidProgramDocument) as context:
            self.normalize(data)
        self.assertNotIn(SECRET, str(context.exception), "messages name fields, never values")

    def test_catalogue_fields(self):
        self.assertEqual(repo.CATALOGUE_FIELDS,
                         ("programme_code", "institute", "application_intakes", "source_document", "source_as_at"))
        self.assertFalse(set(repo.CATALOGUE_FIELDS) & set(repo.PUBLIC_FIELDS))
        self.assertEqual(len(repo.PUBLIC_FIELDS), 19, "the 18 existing fields and status are unchanged")

    def test_legacy_document_without_metadata_is_valid_and_unchanged(self):
        program = self.normalize(program_doc())
        self.assertEqual(tuple(program), repo.PUBLIC_FIELDS)
        for name in repo.CATALOGUE_FIELDS:
            self.assertNotIn(name, program)

    def test_null_metadata_counts_as_absent(self):
        doc = program_doc(**{name: None for name in repo.CATALOGUE_FIELDS})
        self.assertEqual(self.normalize(doc), self.normalize(program_doc()))

    def test_extended_document_keeps_metadata_and_existing_fields_unchanged(self):
        legacy = self.normalize(program_doc())
        program = self.normalize(program_doc(**catalogue_metadata()))
        self.assertEqual(tuple(program), repo.PUBLIC_FIELDS + repo.CATALOGUE_FIELDS)
        self.assertEqual({name: program[name] for name in repo.PUBLIC_FIELDS}, legacy)
        self.assertEqual({name: program[name] for name in repo.CATALOGUE_FIELDS}, catalogue_metadata())

    def test_each_field_is_independently_optional(self):
        for name, value in catalogue_metadata().items():
            with self.subTest(field=name):
                program = self.normalize(program_doc(**{name: value}))
                self.assertEqual(tuple(program), repo.PUBLIC_FIELDS + (name,))
                self.assertEqual(program[name], value)

    def test_returned_intakes_are_a_copy(self):
        doc = program_doc(**catalogue_metadata())
        program = self.normalize(doc)
        program["application_intakes"].append("changed")
        self.assertEqual(doc["application_intakes"], ["intake_a", "intake-b"])

    def test_every_approved_2027_code_and_institute_is_valid(self):
        entries = manifest_programmes()
        self.assertEqual(len(entries), 35)
        self.assertEqual(len({entry["programme_code"] for entry in entries}), 35)
        for entry in entries:
            with self.subTest(code=entry["programme_code"]):
                self.assertTrue(repo.is_valid_programme_code(entry["programme_code"]))
                self.assertIn(entry["institute"], repo.INSTITUTES)
                program = self.normalize(program_doc(**manifest_metadata(entry)))
                self.assertEqual(program["programme_code"], entry["programme_code"])
                self.assertEqual(program["source_as_at"], "2026-11-26")
        self.assertEqual(set(repo.INSTITUTES), {entry["institute"] for entry in entries})

    def test_invalid_programme_codes_are_refused(self):
        for value in ("u50", "U5", "U5000", "50", "UU50", " U50", "U50 ", "U-50", "A 511", "U50\n", "", "   ",
                      "Ｕ50", "U٥٠", 50, 50.0, True, ["U50"], {"code": "U50"}, SECRET):
            with self.subTest(value=repr(value)):
                self.assertFalse(repo.is_valid_programme_code(value))
                self.assert_invalid(program_doc(programme_code=value))

    def test_institute_must_be_a_known_abbreviation(self):
        for value in repo.INSTITUTES:
            self.assertEqual(self.normalize(program_doc(institute=value))["institute"], value)
        for value in ("miit", "UniKL MIIT", "MIIT ", "", "XYZ", 5, ["MIIT"], SECRET):
            with self.subTest(value=repr(value)):
                self.assert_invalid(program_doc(institute=value))

    def test_application_intakes_structure(self):
        for value in ([], ["intake_a"], ["A1", "b-2", "c_3"], ["x" * 40], ["i%d" % n for n in range(24)]):
            with self.subTest(value=str(value)[:40]):
                self.assertEqual(self.normalize(program_doc(application_intakes=value))["application_intakes"], value)
        for value in ("intake_a", {"intake_a": True}, 5, [""], [" a"], ["a b"], ["-a"], ["a-"], ["a--b"], ["a/b"],
                      [5], [None], [["a"]], ["a", "a"], ["x" * 41], ["i%d" % n for n in range(25)], [SECRET + " x"]):
            with self.subTest(value=str(value)[:40]):
                self.assert_invalid(program_doc(application_intakes=value))

    def test_source_metadata(self):
        program = self.normalize(program_doc(source_document="UniKL List of Programmes Offered for Year 2027",
                                             source_as_at="2026-11-26"))
        self.assertEqual(program["source_document"], "UniKL List of Programmes Offered for Year 2027")
        self.assertEqual(program["source_as_at"], "2026-11-26")
        for value in ("", "   ", 5, ["doc"], "x" * 501):
            with self.subTest(source_document=str(value)[:20]):
                self.assert_invalid(program_doc(source_document=value))
        for value in ("26 Nov 2026", "2026-11-31", "2026-02-30", "20261126", "2026-1-26", "2026-11-26T00:00:00",
                      "2026-11-26 ", "", 20261126, ["2026-11-26"], SECRET):
            with self.subTest(source_as_at=value):
                self.assert_invalid(program_doc(source_as_at=value))

    def test_unpublished_draft_entry_requirements_are_never_returned(self):
        doc = program_doc(**catalogue_metadata(),
                          entry_requirements_draft={"min_spm_credits": 99, "note": SECRET},
                          eligibility_rules={"status": "draft", "rules": [SECRET]},
                          draft_programme_code="Z99")
        program = self.normalize(doc)
        self.assertEqual(tuple(program), repo.PUBLIC_FIELDS + repo.CATALOGUE_FIELDS)
        self.assertNotIn(SECRET, json.dumps(program))
        self.assertEqual(program["min_spm_credits"], 5)

    def test_metadata_never_changes_ids_titles_campuses_or_eligibility(self):
        legacy = self.normalize(program_doc())
        program = self.normalize(program_doc(**catalogue_metadata(institute="RCMP", programme_code="D50")))
        for name in ("program_id", "title", "campuses", "level", "min_spm_credits", "min_math_grade",
                     "min_bm_grade", "min_bi_grade", "requires_science", "min_requirements_text", "status"):
            self.assertEqual(program[name], legacy[name], name)

    def test_the_existing_records_with_manifest_metadata_stay_unchanged(self):
        """What a future migration would produce: each existing record plus its approved metadata."""
        records = {record["program_id"]: record for record in json_fixture_records()}
        existing = [entry for entry in manifest_programmes() if entry["program_id"] in records]
        self.assertEqual(len(existing), 34)
        for entry in existing:
            record = records[entry["program_id"]]
            with self.subTest(program_id=entry["program_id"]):
                program = self.normalize({**record, "status": "active", **manifest_metadata(entry)},
                                         doc_id=entry["program_id"])
                self.assertEqual({name: program[name] for name in repo.PUBLIC_FIELDS}, {**record, "status": "active"})
                self.assertEqual({name: program[name] for name in repo.CATALOGUE_FIELDS if name in program},
                                 manifest_metadata(entry))


class CatalogueMetadataListingTests(RepositoryTestCase):
    def test_status_filtering_and_invalid_metadata(self):
        self.put("unikl_legacy", program_doc("unikl_legacy", title="Legacy", alternative_pathway_ids=[]))
        self.put("unikl_extended", program_doc("unikl_extended", title="Extended", alternative_pathway_ids=[],
                                               **catalogue_metadata()))
        self.put("unikl_old", program_doc("unikl_old", title="Old", status="archived", alternative_pathway_ids=[],
                                          **catalogue_metadata(programme_code="B51")))
        self.put("unikl_bad_code", program_doc("unikl_bad_code", alternative_pathway_ids=[],
                                               programme_code=SECRET))
        with self.assertLogs("services.program_repository", level="WARNING") as logs:
            listing = repo.list_programs()
        self.assertEqual([p["program_id"] for p in listing.programs], ["unikl_extended", "unikl_legacy"])
        self.assertEqual(listing.invalid_ids, ("unikl_bad_code",))
        self.assertNotIn(SECRET, "\n".join(logs.output))
        by_id = {p["program_id"]: p for p in listing.programs}
        self.assertEqual(tuple(by_id["unikl_legacy"]), repo.PUBLIC_FIELDS)
        self.assertEqual(tuple(by_id["unikl_extended"]), repo.PUBLIC_FIELDS + repo.CATALOGUE_FIELDS)
        with self.assertLogs("services.program_repository", level="WARNING"):
            archived = repo.list_programs(include_archived=True)
        self.assertEqual([p["program_id"] for p in archived.programs], ["unikl_extended", "unikl_legacy", "unikl_old"])
        self.assertEqual(archived.programs[2]["programme_code"], "B51")
        self.assertEqual(self.db.programs.calls, [("stream",), ("stream",)], "reads only; no extra reads")

    def test_the_35_legacy_records_are_all_still_listed(self):
        for record in json_fixture_records():
            self.put(record["program_id"], {**record, "status": "active"})
        listing = repo.list_programs()
        self.assertEqual(len(listing.programs), 35)
        self.assertEqual(listing.invalid_ids, ())
        for program in listing.programs:
            self.assertEqual(tuple(program), repo.PUBLIC_FIELDS)

    def test_get_program_with_and_without_metadata(self):
        self.put("unikl_legacy", program_doc("unikl_legacy", alternative_pathway_ids=[]))
        self.put("unikl_extended", program_doc("unikl_extended", alternative_pathway_ids=[], **catalogue_metadata()))
        self.put("unikl_bad_date", program_doc("unikl_bad_date", alternative_pathway_ids=[], source_as_at="2026-13-01"))
        self.assertEqual(tuple(repo.get_program("unikl_legacy")), repo.PUBLIC_FIELDS)
        self.assertEqual(repo.get_program("unikl_extended")["institute"], "MIIT")
        with self.assertLogs("services.program_repository", level="WARNING"):
            with self.assertRaises(repo.ProgramNotFound):
                repo.get_program("unikl_bad_date")


# --------------------------------------------------------------------------------------------------
class SourceSafetyTests(unittest.TestCase):
    SOURCES = (BACKEND_DIR / "services" / "program_repository.py", BACKEND_DIR / "routes" / "programs.py")

    def code(self, path):
        """The module's code without comments and docstrings (they may describe what the code never does)."""
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                    and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
                node.body = body[1:] or [ast.Pass()]
        return ast.unparse(tree)

    def test_no_json_or_file_access_and_no_writes(self):
        for path in self.SOURCES:
            code = self.code(path)
            for forbidden in ("unikl_foundation_testplan", "assets", "json.load", "open(", ".set(", ".add(",
                              ".update(", ".delete(", ".batch(", "transaction", "chroma", "initialize_app"):
                self.assertFalse(forbidden in code, f"{path.name} contains {forbidden!r}")

    def test_no_firestore_access_at_import(self):
        """Loading the module calls nothing in Firebase: initialize_firebase is only called inside _get_db."""
        initialize = mock.Mock(side_effect=AssertionError("Firebase contacted at import"))
        spec = importlib.util.spec_from_file_location("program_repository_import_probe",
                                                      BACKEND_DIR / "services" / "program_repository.py")
        module = importlib.util.module_from_spec(spec)
        with mock.patch("core.firebase.initialize_firebase", initialize):
            spec.loader.exec_module(module)
        initialize.assert_not_called()
        self.assertIs(module.initialize_firebase, initialize, "the module uses core.firebase's initialize_firebase")

    def test_firestore_is_reached_only_through_core_firebase(self):
        code = self.code(BACKEND_DIR / "services" / "program_repository.py")
        self.assertIn("from core.firebase import initialize_firebase", code)
        self.assertNotIn("firebase_admin", code)
        self.assertNotIn("google.cloud", code)

    def test_no_credentials_project_or_mode_selection(self):
        """Production cannot be reached directly: no key file, credential, project or mode handling here."""
        for path in self.SOURCES:
            code = self.code(path)
            for forbidden in ("serviceAccountKey", "credentials", "Certificate", "project", "ROUTE2UNIKL_",
                              "os.environ", "getenv", "route2unikl"):
                self.assertFalse(forbidden in code, f"{path.name} contains {forbidden!r}")


if __name__ == "__main__":
    unittest.main()
