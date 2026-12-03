# backend/tests/test_program_importer.py
"""
Milestone M4-2A: the emulator-only, create-only programme importer (scripts/import_programs_emulator.py) and
the fail-closed guards on the legacy programme scripts.

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: Firestore is a recording fake with only read methods and batch().create()/commit(); there is no set,
update, delete or add, so any such call fails the test. core.firebase is patched wherever the importer would
initialise Firebase, environment variables are replaced per test, and the isolation guards are active. No
Firebase, ChromaDB or network is contacted, the legacy scripts are never executed, and no real import is run.
The static catalogue is read here only as test data.

M4-3C Phase B2 adds the read-only 2027 catalogue migration planner (scripts/migrate_catalogue_2027_emulator.py):
its fake Firestore has only collection() and stream(), so it has no write capability at all. The approved
manifest and the T101 draft are read as test data; the accepted T101 record used here is synthetic.
M4-3D4B extends the planner to the reviewed preparation artefact (read as test data): artefact validation and
fingerprint binding, the field allowlist, legacy-field preservation, baseline drift, before/after snapshots,
the JSON plan and stale-plan detection.
"""
import ast
import copy
import importlib.util
import io
import json
import os
import sys
import types
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from core import firebase as core_firebase  # noqa: E402
from scripts import import_programs_emulator as importer  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from services import program_repository as repository  # noqa: E402

REPOSITORY_DIR = BACKEND_DIR.parent
IMPORTER_PATH = BACKEND_DIR / "scripts" / "import_programs_emulator.py"
PLANNER_PATH = BACKEND_DIR / "scripts" / "migrate_catalogue_2027_emulator.py"
SECRET = "SECRET-VALUE-must-not-appear"

EMULATOR_ENV = {
    "ROUTE2UNIKL_FIREBASE_MODE": "emulator",
    "ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-route2unikl",
    "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099",
    "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080",
}
EMULATOR_CONFIG = core_firebase.FirebaseConfig(
    "emulator", "demo-route2unikl", "127.0.0.1:9099", "127.0.0.1:8080", core_firebase.EMULATOR_CREDENTIAL)


def catalogue():
    return importer.load_catalogue()


# ------------------------------------------------------------------------------------------------ fake Firestore
class FakeSnapshot:
    __slots__ = ("id", "exists")

    def __init__(self, doc_id, exists):
        self.id = doc_id
        self.exists = exists


class FakeDocumentRef:
    __slots__ = ("db", "doc_id")

    def __init__(self, db, doc_id):
        self.db = db
        self.doc_id = doc_id

    def get(self):
        self.db.calls.append(("get", self.doc_id))
        return FakeSnapshot(self.doc_id, self.doc_id in self.db.existing)


class FakeCollection:
    __slots__ = ("db",)

    def __init__(self, db):
        self.db = db

    def document(self, doc_id):
        return FakeDocumentRef(self.db, doc_id)

    def stream(self):
        self.db.calls.append(("stream",))
        return iter([FakeSnapshot(doc_id, True) for doc_id in sorted(self.db.existing)])


class FakeBatch:
    __slots__ = ("db", "creates")

    def __init__(self, db):
        self.db = db
        self.creates = []

    def create(self, ref, data):
        self.creates.append((ref.doc_id, copy.deepcopy(data)))

    def commit(self):
        self.db.calls.append(("commit", len(self.creates)))
        if self.db.commit_error is not None:
            raise self.db.commit_error
        for doc_id, data in self.creates:
            if doc_id in self.db.existing:
                raise AssertionError("create() must never overwrite")
            self.db.existing[doc_id] = data


class FakeFirestore:
    __slots__ = ("existing", "calls", "batches", "commit_error")

    def __init__(self, existing=None):
        self.existing = dict(existing or {})
        self.calls = []
        self.batches = []
        self.commit_error = None

    def collection(self, name):
        if name != "programs":
            raise AssertionError(f"unexpected collection {name}")
        return FakeCollection(self)

    def batch(self):
        batch = FakeBatch(self)
        self.batches.append(batch)
        return batch


class EnvTestCase(unittest.TestCase):
    def set_env(self, env):
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)


# ------------------------------------------------------------------------------------------------- environment
class EnvironmentTests(EnvTestCase):
    def assert_refused(self, env):
        self.set_env(env)
        with self.assertRaises(importer.ImporterRefused) as context:
            importer.check_emulator_environment()
        self.assertNotIn(SECRET, str(context.exception))

    def test_the_exact_local_emulator_is_accepted(self):
        self.set_env(EMULATOR_ENV)
        self.assertEqual(importer.check_emulator_environment(), "demo-route2unikl")

    def test_missing_or_invalid_mode_is_refused(self):
        env = dict(EMULATOR_ENV)
        del env["ROUTE2UNIKL_FIREBASE_MODE"]
        self.assert_refused(env)
        for mode in ("", " emulator", "Emulator", "EMULATOR", "dev"):
            with self.subTest(mode=mode):
                self.assert_refused({**EMULATOR_ENV, "ROUTE2UNIKL_FIREBASE_MODE": mode})

    def test_production_and_staging_are_refused(self):
        self.assert_refused({"ROUTE2UNIKL_FIREBASE_MODE": "production"})
        self.assert_refused({**EMULATOR_ENV, "ROUTE2UNIKL_FIREBASE_MODE": "production"})
        self.assert_refused({"ROUTE2UNIKL_FIREBASE_MODE": "staging", "ROUTE2UNIKL_STAGING_PROJECT_ID": "r2u-staging",
                             "ROUTE2UNIKL_SERVICE_ACCOUNT_PATH": str(Path(os.sep) / "elsewhere" / "key.json")})

    def test_other_projects_and_hosts_are_refused(self):
        cases = [
            {"ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-other"},
            {"ROUTE2UNIKL_EMULATOR_PROJECT_ID": "route2unikl"},
            {"FIRESTORE_EMULATOR_HOST": "localhost:8080"},
            {"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8081"},
            {"FIRESTORE_EMULATOR_HOST": "0.0.0.0:8080"},
            {"FIREBASE_AUTH_EMULATOR_HOST": "10.0.0.5:9099"},
        ]
        for change in cases:
            with self.subTest(change=change):
                self.assert_refused({**EMULATOR_ENV, **change})

    def test_missing_or_conflicting_emulator_settings_are_refused(self):
        for name in ("ROUTE2UNIKL_EMULATOR_PROJECT_ID", "FIRESTORE_EMULATOR_HOST", "FIREBASE_AUTH_EMULATOR_HOST"):
            env = dict(EMULATOR_ENV)
            del env[name]
            with self.subTest(missing=name):
                self.assert_refused(env)
        for extra in ({"GOOGLE_APPLICATION_CREDENTIALS": SECRET},
                      {"GOOGLE_CLOUD_PROJECT": "route2unikl"},
                      {"GCLOUD_PROJECT": "demo-other"},
                      {"ROUTE2UNIKL_STAGING_PROJECT_ID": "r2u-staging"},
                      {"ROUTE2UNIKL_SERVICE_ACCOUNT_PATH": SECRET}):
            with self.subTest(extra=list(extra)):
                self.assert_refused({**EMULATOR_ENV, **extra})

    def test_connect_accepts_only_the_recorded_emulator_configuration(self):
        db = FakeFirestore()
        with mock.patch.object(core_firebase, "initialize_firebase", return_value=db), \
                mock.patch.object(core_firebase, "check_runtime_configuration") as check, \
                mock.patch.object(core_firebase, "initialized_config", return_value=EMULATOR_CONFIG):
            self.assertIs(importer.connect(), db)
            check.assert_called_once_with()
        wrong = [
            None,
            core_firebase.FirebaseConfig("production", "route2unikl", None, None, "service_account"),
            core_firebase.FirebaseConfig("emulator", "demo-other", "127.0.0.1:9099", "127.0.0.1:8080", "emulator"),
            core_firebase.FirebaseConfig("emulator", "demo-route2unikl", "127.0.0.1:9099", "127.0.0.1:8081", "emulator"),
            core_firebase.FirebaseConfig("emulator", "demo-route2unikl", "127.0.0.1:9099", "127.0.0.1:8080",
                                         "service_account"),
        ]
        for config in wrong:
            with self.subTest(config=config), \
                    mock.patch.object(core_firebase, "initialize_firebase", return_value=db), \
                    mock.patch.object(core_firebase, "check_runtime_configuration"), \
                    mock.patch.object(core_firebase, "initialized_config", return_value=config):
                with self.assertRaises(importer.ImporterRefused):
                    importer.connect()


# ------------------------------------------------------------------------------------------------- catalogue
class CatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records = catalogue()
        cls.result = importer.preflight(cls.records)

    def test_the_existing_catalogue_is_valid(self):
        self.assertEqual(self.result.errors, [])
        self.assertEqual(self.result.duplicate_ids, [])

    def test_all_35_ids_are_preserved_in_order(self):
        self.assertEqual(list(self.result.documents), [r["program_id"] for r in self.records])
        self.assertEqual(len(self.result.documents), 35)
        self.assertEqual((self.result.foundation, self.result.diploma), (10, 25))

    def test_every_document_is_the_record_unchanged_plus_an_explicit_active_status(self):
        for record in self.records:
            document = self.result.documents[record["program_id"]]
            self.assertEqual(document, {**record, "status": "active"})
            self.assertEqual(tuple(document), repository.PUBLIC_FIELDS)

    def test_all_118_resources_are_preserved_with_their_structure(self):
        self.assertEqual(self.result.resources, 118)
        for record in self.records:
            self.assertEqual(self.result.documents[record["program_id"]]["preparatory_guideline"],
                             record["preparatory_guideline"])

    def test_the_catalogue_is_not_modified(self):
        records = catalogue()
        before = copy.deepcopy(records)
        importer.preflight(records)
        self.assertEqual(records, before)


class InvalidCatalogueTests(unittest.TestCase):
    def setUp(self):
        self.records = catalogue()

    def assert_rejected(self, records, fragment):
        result = importer.preflight(records)
        self.assertTrue(any(fragment in error for error in result.errors), result.errors)
        for error in result.errors:
            self.assertNotIn(SECRET, error, "errors name records and fields, never values")
        return result

    def test_duplicate_ids_are_rejected(self):
        records = self.records + [copy.deepcopy(self.records[0])]
        result = self.assert_rejected(records, "duplicate program_id")
        self.assertEqual(result.duplicate_ids, [self.records[0]["program_id"]])

    def test_invalid_ids_are_rejected(self):
        for bad in ("Bad ID", "UPPER_case", "unikl-dash", "", None, 7):
            records = copy.deepcopy(self.records)
            records[0]["program_id"] = bad
            with self.subTest(program_id=bad):
                self.assert_rejected(records, "programme ID")

    def test_missing_extra_and_status_fields_are_rejected(self):
        for name in repository.PROGRAM_FIELDS:
            records = copy.deepcopy(self.records)
            del records[3][name]
            with self.subTest(missing=name):
                self.assert_rejected(records, f"missing {name}")
        for extra in ("status", "created_at", "id"):
            records = copy.deepcopy(self.records)
            records[3][extra] = SECRET
            with self.subTest(extra=extra):
                self.assert_rejected(records, f"unexpected {extra}")

    def test_invalid_values_are_rejected(self):
        changes = [("level", "Degree"), ("min_spm_credits", "5"), ("requires_science", "yes"),
                   ("min_math_grade", "F"), ("link", "http://example.test"), ("title", ""),
                   ("alternative_pathway_ids", "not a list"), ("preparatory_guideline", [{"title": SECRET}])]
        for name, value in changes:
            records = copy.deepcopy(self.records)
            records[5][name] = value
            with self.subTest(field=name):
                self.assert_rejected(records, name)

    def test_unexpected_nested_resource_fields_are_rejected_not_dropped(self):
        records = copy.deepcopy(self.records)
        records[2]["preparatory_guideline"][0]["internal"] = SECRET
        self.assert_rejected(records, "would not be stored unchanged")

    def test_unknown_alternative_pathways_are_rejected(self):
        records = copy.deepcopy(self.records)
        records[1]["alternative_pathway_ids"] = ["unikl_not_in_catalogue"]
        self.assert_rejected(records, "alternative_pathway_ids refers to a programme not in the catalogue")

    def test_count_changes_are_rejected(self):
        self.assert_rejected(self.records[:-1], "exactly 35")
        records = copy.deepcopy(self.records)
        records[0]["preparatory_guideline"] = records[0]["preparatory_guideline"][:-1]
        self.assert_rejected(records, "exactly 118")

    def test_malformed_catalogues_are_rejected(self):
        self.assert_rejected({"programs": []}, "must be a list")
        self.assert_rejected(self.records[:34] + ["text"], "must be an object")


# ---------------------------------------------------------------------------------------------------- the command
class RunTests(EnvTestCase):
    def setUp(self):
        self.set_env(EMULATOR_ENV)
        self.db = FakeFirestore()
        self.output = []

    def run_importer(self, *argv, db=None):
        connect = mock.Mock(return_value=db if db is not None else self.db)
        code = importer.run(list(argv), connect_fn=connect, out=self.output.append)
        return code, connect

    def text(self):
        return "\n".join(self.output)

    def assert_no_writes(self, db=None):
        db = db or self.db
        self.assertEqual(db.batches, [])
        self.assertFalse([call for call in db.calls if call[0] == "commit"])

    def test_dry_run_is_the_default_and_writes_nothing(self):
        code, connect = self.run_importer()
        self.assertEqual(code, importer.EXIT_OK)
        connect.assert_called_once_with()
        self.assert_no_writes()
        text = self.text()
        for expected in ("DRY RUN: nothing will be written", "Programmes in the catalogue: 35 (Foundation 10, Diploma 25)",
                         "preparatory resources: 118", "Duplicate IDs: none", "Validation errors: 0",
                         "Existing documents in 'programs': 0", "Existing-document conflicts: none",
                         "Import permitted: yes", "project demo-route2unikl", "127.0.0.1:8080"):
            self.assertIn(expected, text)
        self.assertEqual(len([c for c in self.db.calls if c[0] == "get"]), 35)

    def test_dry_run_reports_conflicts_and_refuses(self):
        db = FakeFirestore({"unikl_miit_foundation_computer": {"title": SECRET}, "unikl_bis_foundation_business": {}})
        code, _ = self.run_importer(db=db)
        self.assertEqual(code, importer.EXIT_NOT_PERMITTED)
        self.assert_no_writes(db)
        self.assertIn("Existing-document conflicts: unikl_bis_foundation_business, unikl_miit_foundation_computer",
                      self.text())
        self.assertIn("Import permitted: no", self.text())
        self.assertNotIn(SECRET, self.text())

    def test_other_existing_documents_are_reported_and_left_alone(self):
        db = FakeFirestore({"unikl_admin_created_programme": {"title": "kept"}})
        code, _ = self.run_importer(db=db)
        self.assertEqual(code, importer.EXIT_OK)
        self.assertIn("Existing documents in 'programs': 1", self.text())
        self.assertIn("Existing-document conflicts: none", self.text())

    def test_dry_run_with_an_invalid_catalogue_is_not_permitted(self):
        records = catalogue()
        records.append(copy.deepcopy(records[0]))
        code = importer.run([], connect_fn=lambda: self.db, load_fn=lambda: records, out=self.output.append)
        self.assertEqual(code, importer.EXIT_NOT_PERMITTED)
        self.assertIn("Import permitted: no", self.text())
        self.assert_no_writes()

    def test_apply_needs_the_exact_confirmation(self):
        for argv in (["--apply"], ["--apply", "--confirm-project", "demo-other"],
                     ["--apply", "--confirm-project", "route2unikl"], ["--confirm-project", "demo-route2unikl"]):
            with self.subTest(argv=argv):
                self.output.clear()
                code, connect = self.run_importer(*argv)
                self.assertEqual(code, importer.EXIT_REFUSED)
                connect.assert_not_called()
                self.assertTrue(self.text().startswith("Refused:"))
        self.assert_no_writes()

    def test_apply_creates_each_programme_once_with_its_id_and_never_overwrites(self):
        code, _ = self.run_importer("--apply", "--confirm-project", "demo-route2unikl")
        self.assertEqual(code, importer.EXIT_OK)
        self.assertEqual(len(self.db.batches), 1)
        creates = self.db.batches[0].creates
        records = catalogue()
        self.assertEqual([doc_id for doc_id, _ in creates], [r["program_id"] for r in records])
        for (doc_id, data), record in zip(creates, records):
            self.assertEqual(data, {**record, "status": "active"})
        self.assertEqual([c for c in self.db.calls if c[0] == "commit"], [("commit", 35)])
        self.assertIn("Created 35 programme documents (status 'active').", self.text())

    def test_apply_with_a_conflict_writes_nothing(self):
        db = FakeFirestore({"unikl_miit_foundation_computer": {"kept": True}})
        code, _ = self.run_importer("--apply", "--confirm-project", "demo-route2unikl", db=db)
        self.assertEqual(code, importer.EXIT_NOT_PERMITTED)
        self.assert_no_writes(db)
        self.assertEqual(db.existing, {"unikl_miit_foundation_computer": {"kept": True}})
        self.assertIn("Import refused: nothing was written.", self.text())

    def test_a_failed_atomic_commit_reports_the_type_only(self):
        self.db.commit_error = RuntimeError(f"already exists {SECRET}")
        code, _ = self.run_importer("--apply", "--confirm-project", "demo-route2unikl")
        self.assertEqual(code, importer.EXIT_NOT_PERMITTED)
        self.assertEqual(self.db.existing, {})
        self.assertIn("Import did not complete (RuntimeError)", self.text())
        self.assertNotIn(SECRET, self.text())

    def test_refused_environment_contacts_nothing(self):
        for env in ({"ROUTE2UNIKL_FIREBASE_MODE": "production"}, {}, {**EMULATOR_ENV, "GCLOUD_PROJECT": "route2unikl"}):
            with self.subTest(env=list(env)):
                self.set_env(env)
                load = mock.Mock(side_effect=AssertionError("catalogue read"))
                connect = mock.Mock(side_effect=AssertionError("Firebase contacted"))
                code = importer.run([], connect_fn=connect, load_fn=load, out=self.output.append)
                self.assertEqual(code, importer.EXIT_REFUSED)
                connect.assert_not_called()
                load.assert_not_called()

    def test_an_unreachable_emulator_is_refused_with_the_type_only(self):
        connect = mock.Mock(side_effect=ConnectionError(f"refused {SECRET}"))
        code = importer.run([], connect_fn=connect, out=self.output.append)
        self.assertEqual(code, importer.EXIT_REFUSED)
        self.assertIn("ConnectionError", self.text())
        self.assertNotIn(SECRET, self.text())


# ----------------------------------------------------------------------------------------------- source safety
def code_without_docstrings(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr) \
                and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
            node.body = body[1:] or [ast.Pass()]
    return ast.unparse(tree)


class ImporterSourceTests(unittest.TestCase):
    def test_create_only_and_no_credentials(self):
        code = code_without_docstrings(IMPORTER_PATH)
        self.assertIn(".create(", code)
        for forbidden in (".set(", ".update(", ".delete(", ".add(", "merge", "serviceAccountKey", "Certificate",
                          "initialize_app", "service_account_path", "read_service_account", "chroma"):
            self.assertFalse(forbidden in code, f"importer contains {forbidden!r}")

    def test_no_firebase_contact_at_import(self):
        initialize = mock.Mock(side_effect=AssertionError("Firebase contacted at import"))
        spec = importlib.util.spec_from_file_location("import_programs_emulator_probe", IMPORTER_PATH)
        module = importlib.util.module_from_spec(spec)
        with mock.patch.object(core_firebase, "initialize_firebase", initialize), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            spec.loader.exec_module(module)
        initialize.assert_not_called()
        self.assertEqual(stdout.getvalue(), "", "importing prints nothing and runs nothing")


class LegacyGuardTests(unittest.TestCase):
    """The legacy write paths fail closed. The JavaScript files are inspected, never executed."""

    def js_statements(self, relative):
        text = (REPOSITORY_DIR / relative).read_text(encoding="utf-8")
        return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("//")]

    def test_seed_programs_exits_before_loading_anything(self):
        statements = self.js_statements("scripts/seedPrograms.js")
        self.assertTrue(statements[0].startswith("console.error('scripts/seedPrograms.js is disabled (M4-2A, F1)."))
        self.assertEqual(statements[1], "process.exit(1);")
        first_require = next(i for i, s in enumerate(statements) if "require(" in s)
        first_key = next(i for i, s in enumerate(statements) if "serviceAccount" in s)
        self.assertGreater(first_require, 1)
        self.assertGreater(first_key, 1)

    def test_upload_programs_exits_before_loading_anything(self):
        statements = self.js_statements("scripts/uploadPrograms.js")
        self.assertTrue(statements[0].startswith("console.error('scripts/uploadPrograms.js is disabled (M4-2A, F2)."))
        self.assertEqual(statements[1], "process.exit(1);")
        self.assertGreater(next(i for i, s in enumerate(statements) if "require(" in s), 1)

    def load_seed_chroma(self, collection_factory):
        fake_chroma = types.ModuleType("core.chroma")
        fake_chroma.get_chroma_client = mock.Mock(side_effect=AssertionError("ChromaDB opened"))
        fake_chroma.get_program_collection = collection_factory
        fake_chroma.COLLECTION_NAME = "unikl_programs"
        fake_chroma.CHROMA_DATA_PATH = "unused"
        spec = importlib.util.spec_from_file_location("seed_chroma_probe", BACKEND_DIR / "seed_chroma.py")
        module = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules, {"core.chroma": fake_chroma}):
            spec.loader.exec_module(module)
        return module

    def test_seed_chroma_refuses_the_csv_path_before_opening_chromadb(self):
        collection = mock.Mock(side_effect=AssertionError("ChromaDB opened"))
        module = self.load_seed_chroma(collection)
        with mock.patch("builtins.print"):
            with self.assertRaises(RuntimeError) as context:
                module.seed_chroma(include_csv=True)
        self.assertIn("M4-2A", str(context.exception))
        collection.assert_not_called()
        with self.assertRaises(RuntimeError):
            module.load_programs_from_csv(module.CSV_DATA_PATH, set(), set())

    def test_seed_chroma_default_entry_point_never_enables_the_csv_path(self):
        tree = ast.parse((BACKEND_DIR / "seed_chroma.py").read_text(encoding="utf-8"))
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and getattr(node.func, "id", None) == "seed_chroma"]
        self.assertTrue(calls)
        for call in calls:
            for keyword in call.keywords:
                if keyword.arg == "include_csv":
                    self.assertIs(keyword.value.value, False)


# ===================================================================================================
# M4-3C Phase B2 / M4-3D4B: the read-only 2027 catalogue migration planner.
# ===================================================================================================
SCIENCE_ARTS = "unikl_msi_foundation_science_arts"
M101_ID = "unikl_miat_diploma_aeroplane_maintenance"
T101_ID = "unikl_mestech_diploma_nursing"
READ_TIME = "2026-12-01T00:00:00+00:00"
# M4-3D4A.3: every T101 field is resolved and approved FOR PREPARATION ONLY; these statuses stay outside the
# planner's confirmed set, so the draft keeps blocking creation (with its DRAFT marker and open owner items).
PREPARATION_T101_FIELDS = ["major_category", "pathway_category", "specialisation", "min_spm_credits", "min_math_grade",
                           "min_bm_grade", "min_bi_grade", "requires_science", "min_requirements_text",
                           "short_description", "knowledge_context", "link", "alternative_pathway_ids",
                           "preparatory_guideline"]
REAL_T101_BLOCKERS = [
    "the draft is marked DRAFT - NOT FOR IMPORT",
    "fields awaiting owner confirmation: " + ", ".join(PREPARATION_T101_FIELDS),
    "catalogue metadata awaiting owner confirmation: application_intakes",
    "4 open question(s) for the owner",
]
JF, JUL, OCT = "2027-JAN-FEB", "2027-JUL", "2027-OCT"
METADATA_AND_RULES = ["programme_code", "institute", "application_intakes", "source_document", "source_as_at",
                      "eligibility"]


class PlanFakeSnapshot:
    __slots__ = ("id", "_data", "update_time")

    def __init__(self, doc_id, data, update_time):
        self.id = doc_id
        self._data = data
        self.update_time = update_time

    def to_dict(self):
        return copy.deepcopy(self._data)


class PlanFakeCollection:
    """Read-only: stream() only. There is no document(), set, update, delete, add, batch or transaction."""
    __slots__ = ("db",)

    def __init__(self, db):
        self.db = db

    def stream(self):
        self.db.calls.append(("stream",))
        if self.db.stream_error is not None:
            raise self.db.stream_error
        if self.db.mutate_after_first_read and sum(1 for c in self.db.calls if c == ("stream",)) == 2:
            self.db.mutate_after_first_read(self.db)
        ids = sorted(self.db.docs, reverse=self.db.reverse)
        return iter([PlanFakeSnapshot(doc_id, self.db.docs[doc_id], self.db.times.get(doc_id, READ_TIME))
                     for doc_id in ids])


class PlanFakeFirestore:
    """A Firestore with no write capability: only collection('programs').stream()."""
    __slots__ = ("docs", "times", "calls", "reverse", "stream_error", "mutate_after_first_read")

    def __init__(self, docs, reverse=False):
        self.docs = copy.deepcopy(docs)
        self.times = {}
        self.calls = []
        self.reverse = reverse
        self.stream_error = None
        self.mutate_after_first_read = None   # simulates a concurrent change by someone else (test only)

    def collection(self, name):
        self.calls.append(("collection", name))
        if name != "programs":
            raise AssertionError(f"unexpected collection {name}")
        return PlanFakeCollection(self)


def approved_manifest():
    return planner.load_manifest()


def approved_reviewed():
    return planner.load_reviewed()


def baseline():
    return planner.load_baseline()


def manifest_entries():
    return {entry["programme_code"]: entry for entry in approved_manifest()["programmes"]}


def reviewed_entries():
    return {entry["programme_code"]: entry for entry in approved_reviewed()["programmes"]}


def legacy_documents():
    """The 35 existing programmes as the emulator holds them today (the catalogue plus status active)."""
    return {record["program_id"]: {**record, "status": "active"} for record in catalogue()}


def migrated_documents():
    """What the 34 updates and the archive would produce (T101 not created)."""
    docs = legacy_documents()
    reviewed = reviewed_entries()
    for entry in approved_manifest()["programmes"]:
        if entry["program_id"] in docs:
            rule = reviewed[entry["programme_code"]]
            docs[entry["program_id"]] = {**docs[entry["program_id"]],
                                         **{name: entry[name] for name in planner.MANIFEST_FIELDS},
                                         "application_intakes": rule["catalogue_metadata"]["application_intakes"],
                                         "eligibility": copy.deepcopy(rule["eligibility"])}
    docs[SCIENCE_ARTS]["status"] = "archived"
    return docs


def stored(docs, update_time=READ_TIME):
    return {doc_id: planner.StoredDocument(copy.deepcopy(data), update_time) for doc_id, data in docs.items()}


def real_t101_draft():
    return planner.load_t101_draft()


def complete_t101_draft():
    """A SYNTHETIC owner acceptance of the T101 draft for tests only: the approved values are kept, the DRAFT marker
    and open items are removed and the statuses confirmed (the real draft is never changed)."""
    draft = copy.deepcopy(real_t101_draft())
    del draft["DRAFT_STATUS"]
    draft["open_questions_for_owner"] = []
    for field in draft["programme_fields"].values():
        field["status"] = "verified"
    for field in draft["catalogue_metadata"].values():
        field["status"] = "verified"
    return draft


def plan_for(docs, draft=None, manifest=None, update_time=READ_TIME, reviewed=None, base=None, check_proposal=True):
    manifest = manifest or approved_manifest()
    reviewed = reviewed or approved_reviewed()
    blockers, document = planner.assess_t101(real_t101_draft() if draft is None else draft,
                                             planner.t101_entry(manifest), reviewed if check_proposal else None)
    return planner.build_plan(manifest, reviewed, stored(docs, update_time), blockers, document,
                              baseline() if base is None else base)


def operation(plan, program_id):
    return next(op for op in plan.operations if op.program_id == program_id)


class PlannerEnvironmentTests(EnvTestCase):
    def assert_refused(self, env):
        self.set_env(env)
        with self.assertRaises(planner.PlannerRefused) as context:
            planner.check_emulator_environment()
        self.assertNotIn(SECRET, str(context.exception))

    def test_the_exact_local_emulator_is_accepted(self):
        self.set_env(EMULATOR_ENV)
        self.assertEqual(planner.check_emulator_environment(), "demo-route2unikl")

    def test_missing_invalid_production_and_staging_modes_are_refused(self):
        env = dict(EMULATOR_ENV)
        del env["ROUTE2UNIKL_FIREBASE_MODE"]
        self.assert_refused(env)
        for mode in ("", " emulator", "Emulator", "production", "staging"):
            with self.subTest(mode=mode):
                self.assert_refused({**EMULATOR_ENV, "ROUTE2UNIKL_FIREBASE_MODE": mode})
        self.assert_refused({"ROUTE2UNIKL_FIREBASE_MODE": "production"})
        self.assert_refused({"ROUTE2UNIKL_FIREBASE_MODE": "staging", "ROUTE2UNIKL_STAGING_PROJECT_ID": "r2u-staging",
                             "ROUTE2UNIKL_SERVICE_ACCOUNT_PATH": str(Path(os.sep) / "elsewhere" / "key.json")})

    def test_wrong_projects_and_emulator_hosts_are_refused(self):
        for change in ({"ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-other"},
                       {"ROUTE2UNIKL_EMULATOR_PROJECT_ID": "route2unikl"},
                       {"FIRESTORE_EMULATOR_HOST": "localhost:8080"},
                       {"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8081"},
                       {"FIREBASE_AUTH_EMULATOR_HOST": "localhost:9099"},
                       {"FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9199"},
                       {"GOOGLE_APPLICATION_CREDENTIALS": SECRET},
                       {"GOOGLE_CLOUD_PROJECT": "route2unikl"},
                       {"ROUTE2UNIKL_STAGING_PROJECT_ID": "r2u-staging"},
                       {"ROUTE2UNIKL_SERVICE_ACCOUNT_PATH": SECRET}):
            with self.subTest(change=list(change)):
                self.assert_refused({**EMULATOR_ENV, **change})
        for name in ("ROUTE2UNIKL_EMULATOR_PROJECT_ID", "FIRESTORE_EMULATOR_HOST", "FIREBASE_AUTH_EMULATOR_HOST"):
            env = dict(EMULATOR_ENV)
            del env[name]
            with self.subTest(missing=name):
                self.assert_refused(env)

    def test_connect_accepts_only_the_recorded_emulator_configuration(self):
        db = PlanFakeFirestore({})
        with mock.patch.object(core_firebase, "initialize_firebase", return_value=db), \
                mock.patch.object(core_firebase, "check_runtime_configuration") as check, \
                mock.patch.object(core_firebase, "initialized_config", return_value=EMULATOR_CONFIG):
            self.assertIs(planner.connect(), db)
            check.assert_called_once_with()
        for config in (None,
                       core_firebase.FirebaseConfig("production", "route2unikl", None, None, "service_account"),
                       core_firebase.FirebaseConfig("emulator", "demo-other", "127.0.0.1:9099", "127.0.0.1:8080",
                                                    "emulator"),
                       core_firebase.FirebaseConfig("emulator", "demo-route2unikl", "127.0.0.1:9199", "127.0.0.1:8080",
                                                    "emulator"),
                       core_firebase.FirebaseConfig("emulator", "demo-route2unikl", "127.0.0.1:9099", "127.0.0.1:8081",
                                                    "emulator"),
                       core_firebase.FirebaseConfig("emulator", "demo-route2unikl", "127.0.0.1:9099", "127.0.0.1:8080",
                                                    "service_account")):
            with self.subTest(config=config), \
                    mock.patch.object(core_firebase, "initialize_firebase", return_value=db), \
                    mock.patch.object(core_firebase, "check_runtime_configuration"), \
                    mock.patch.object(core_firebase, "initialized_config", return_value=config):
                with self.assertRaises(planner.PlannerRefused):
                    planner.connect()


class PlannerRefusalTests(EnvTestCase):
    """Refusals happen before anything is read, initialised or contacted."""

    def run_planner(self, argv, env):
        self.set_env(env)
        output = []
        connect = mock.Mock(side_effect=AssertionError("connect must not be called"))
        loaders = {name: mock.Mock(side_effect=AssertionError(f"{name} must not be read"))
                   for name in ("manifest_fn", "reviewed_fn", "baseline_fn", "draft_fn")}
        initialize = mock.Mock(side_effect=AssertionError("Firebase initialised"))
        with mock.patch.object(core_firebase, "initialize_firebase", initialize):
            code = planner.run(argv, connect_fn=connect, out=output.append, **loaders)
        for unexpected in (connect, initialize, *loaders.values()):
            unexpected.assert_not_called()
        return code, "\n".join(output)

    def test_apply_is_refused_before_anything_even_on_the_exact_emulator(self):
        for argv in (["--apply"], ["--apply", "--apply"], ["--json", "--apply"]):
            code, text = self.run_planner(argv, EMULATOR_ENV)
            self.assertEqual(code, planner.EXIT_REFUSED)
            self.assertIn("write execution is disabled", text)

    def test_apply_is_refused_on_production_and_staging_too(self):
        for env in ({"ROUTE2UNIKL_FIREBASE_MODE": "production"},
                    {**EMULATOR_ENV, "ROUTE2UNIKL_FIREBASE_MODE": "staging"}):
            self.assertEqual(self.run_planner(["--apply"], env)[0], planner.EXIT_REFUSED)

    def test_a_refused_environment_reads_and_contacts_nothing(self):
        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"},
                    {**EMULATOR_ENV, "ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-other"},
                    {**EMULATOR_ENV, "GOOGLE_APPLICATION_CREDENTIALS": SECRET}):
            with self.subTest(env=sorted(env)):
                code, text = self.run_planner([], env)
                self.assertEqual(code, planner.EXIT_REFUSED)
                self.assertTrue(text.startswith("Refused:"))
                self.assertNotIn(SECRET, text)

    def test_unknown_or_mutating_arguments_are_rejected(self):
        self.set_env(EMULATOR_ENV)
        for argv in (["--confirm-project", "demo-route2unikl"], ["--execute"], ["--write"], ["--force"]):
            with self.subTest(argv=argv), mock.patch("sys.stderr", new_callable=io.StringIO), \
                    self.assertRaises(SystemExit):
                planner.run(argv, connect_fn=mock.Mock(side_effect=AssertionError("contacted")), out=lambda _: None)

    def test_apply_plan_always_raises(self):
        db = PlanFakeFirestore(legacy_documents())
        with self.assertRaises(planner.WritesDisabled):
            planner.apply_plan(db, plan_for(legacy_documents(), complete_t101_draft()))
        self.assertEqual(db.calls, [], "apply_plan touches nothing")


class PlannerManifestTests(EnvTestCase):
    def test_the_approved_manifest_is_valid(self):
        manifest = approved_manifest()
        self.assertEqual(planner.validate_manifest(manifest), [])
        entries = manifest["programmes"]
        self.assertEqual(len(entries), 35)
        self.assertEqual(len({entry["programme_code"] for entry in entries}), 35)
        self.assertEqual(len({entry["program_id"] for entry in entries}), 35)
        self.assertEqual(level_counts(entries), {"Foundation": 9, "Diploma": 26})
        actions = {}
        for entry in entries:
            actions.setdefault(entry["migration_action"], []).append(entry["programme_code"])
        self.assertEqual(len(actions["keep"]), 33)
        self.assertEqual(actions["rename_title"], ["M101"])
        self.assertEqual(actions["create_pending_verification"], ["T101"])
        self.assertEqual([archive["program_id"] for archive in manifest["proposed_archive"]], [SCIENCE_ARTS])

    def test_the_m4_3d4b_reconciliation(self):
        manifest = approved_manifest()
        self.assertEqual(manifest["intake_convention"]["tokens"], [JF, JUL, OCT])
        self.assertEqual(manifest["expected_counts"]["application_intakes"], {JF: 14, JUL: 35, OCT: 1})
        self.assertEqual(manifest["expected_counts"]["rule_states"], {"provisional": 32, "incomplete": 3, "verified": 0})
        binding = manifest["reviewed_catalogue"]
        self.assertEqual(binding["path"], planner.REVIEWED_RELATIVE_PATH)
        self.assertEqual(binding["fingerprint_sha256"], planner.fingerprint(approved_reviewed()))
        self.assertIn("registration dates", manifest["intake_convention"]["rule"].lower())
        u52 = manifest_entries()["U52"]
        self.assertEqual((u52["title"], u52["institute"]), ("Foundation in Creative Art and Design", "MIDI"))
        self.assertNotIn("application_intakes", json.dumps(manifest["programmes"]), "intakes live in the reviewed artefact")

    def mutated(self, change):
        manifest = copy.deepcopy(approved_manifest())
        change(manifest)
        return manifest

    def test_invalid_manifests_are_refused(self):
        entries = lambda m: m["programmes"]  # noqa: E731
        cases = {
            "duplicate code": lambda m: entries(m)[1].update(programme_code=entries(m)[0]["programme_code"]),
            "duplicate id": lambda m: entries(m)[1].update(program_id=entries(m)[0]["program_id"]),
            "invalid code": lambda m: entries(m)[0].update(programme_code="u50"),
            "unknown institute": lambda m: entries(m)[0].update(institute="UniKL MIDI"),
            "invalid level": lambda m: entries(m)[0].update(level="Degree"),
            "level counts": lambda m: entries(m)[0].update(level="Diploma"),
            "keep with a new title": lambda m: entries(m)[0].update(title="Changed title"),
            "rename without change": lambda m: next(e for e in entries(m) if e["programme_code"] == "M101").update(
                title="Diploma of Engineering Technology in Aeroplane Maintenance"),
            "unknown action": lambda m: entries(m)[0].update(migration_action="delete"),
            "other source": lambda m: entries(m)[0].update(source_as_at="2026-11-27"),
            "missing field": lambda m: entries(m)[0].pop("current_title"),
            "missing entry": lambda m: entries(m).pop(),
            "second new programme": lambda m: entries(m)[0].update(migration_action="create_pending_verification",
                                                                   current_title=None),
            "manifest version": lambda m: m.update(manifest_version=2),
            "manifest source": lambda m: m.update(source_as_at="2026-01-01"),
            "archive also offered": lambda m: m["proposed_archive"][0].update(program_id=entries(m)[0]["program_id"]),
            "two archives": lambda m: m["proposed_archive"].append(copy.deepcopy(m["proposed_archive"][0])),
            "archive action": lambda m: m["proposed_archive"][0].update(migration_action="delete"),
            "programmes not a list": lambda m: m.update(programmes={}),
            "intake tokens": lambda m: m["intake_convention"].update(tokens=["2027-02", "2027-07"]),
            "intake counts": lambda m: m["expected_counts"]["application_intakes"].update({OCT: 5}),
            "verified rules expected": lambda m: m["expected_counts"].update(
                rule_states={"provisional": 31, "incomplete": 3, "verified": 1}),
            "no binding": lambda m: m.pop("reviewed_catalogue"),
            "binding path": lambda m: m["reviewed_catalogue"].update(path="backend/data/elsewhere.json"),
            "binding status": lambda m: m["reviewed_catalogue"].update(artefact_status="IMPORT"),
            "binding fingerprint": lambda m: m["reviewed_catalogue"].update(fingerprint_sha256="abc"),
            "binding schema version": lambda m: m["reviewed_catalogue"].update(schema_version=2),
        }
        for name, change in cases.items():
            with self.subTest(case=name):
                self.assertTrue(planner.validate_manifest(self.mutated(change)), name)
        for value in (None, [], "manifest"):
            self.assertTrue(planner.validate_manifest(value))

    def test_duplicates_are_named_explicitly(self):
        first = approved_manifest()["programmes"][0]
        errors = planner.validate_manifest(self.mutated(
            lambda m: m["programmes"][1].update(programme_code=first["programme_code"])))
        self.assertIn(f"programme code {first['programme_code']} appears more than once", errors)
        errors = planner.validate_manifest(self.mutated(
            lambda m: m["programmes"][1].update(program_id=first["program_id"])))
        self.assertIn(f"{first['program_id']} is assigned more than one code", errors)

    def test_run_refuses_an_invalid_or_unreadable_manifest_before_connecting(self):
        self.set_env(EMULATOR_ENV)
        invalid = self.mutated(lambda m: m["programmes"][1].update(programme_code="U50"))
        for manifest_fn in (mock.Mock(return_value=invalid), mock.Mock(side_effect=OSError(SECRET)),
                            mock.Mock(side_effect=ValueError(SECRET))):
            output = []
            connect = mock.Mock()
            code = planner.run([], connect_fn=connect, manifest_fn=manifest_fn, out=output.append)
            self.assertEqual(code, planner.EXIT_REFUSED)
            connect.assert_not_called()
            self.assertNotIn(SECRET, "\n".join(output))


def level_counts(entries):
    levels = {}
    for entry in entries:
        levels[entry["level"]] = levels.get(entry["level"], 0) + 1
    return levels


# ------------------------------------------------------------------------------------ M4-3D4B reviewed artefact
class PlannerReviewedCatalogueTests(EnvTestCase):
    def rebound(self, change, manifest_change=None):
        """A mutated artefact with the manifest re-bound to it, so the specific check (not only the fingerprint)
        must catch the problem."""
        reviewed = copy.deepcopy(approved_reviewed())
        change(reviewed)
        manifest = copy.deepcopy(approved_manifest())
        if manifest_change:
            manifest_change(manifest)
        manifest["reviewed_catalogue"]["fingerprint_sha256"] = planner.fingerprint(reviewed)
        return planner.validate_reviewed(reviewed, manifest)

    def test_the_reviewed_artefact_is_valid_bound_and_complete(self):
        reviewed = approved_reviewed()
        self.assertEqual(planner.validate_reviewed(reviewed, approved_manifest()), [])
        self.assertEqual(reviewed["artefact_status"], "PREPARATION - NOT FOR IMPORT")
        self.assertEqual(len(reviewed["programmes"]), 35)
        states = [p["eligibility"]["verification"]["status"] for p in reviewed["programmes"]]
        self.assertEqual((states.count("provisional"), states.count("incomplete"), states.count("verified")), (32, 3, 0))
        self.assertEqual(sorted(p["programme_code"] for p in reviewed["programmes"]
                                if p["eligibility"]["verification"]["status"] == "incomplete"), ["C50", "H50", "U50"])

    def test_any_change_to_the_artefact_breaks_the_manifest_binding(self):
        reviewed = copy.deepcopy(approved_reviewed())
        reviewed["notice"] += " "
        self.assertEqual(planner.validate_reviewed(reviewed, approved_manifest()),
                         ["the reviewed artefact differs from the version approved in the manifest (fingerprint)"])

    def test_fingerprints_are_deterministic_and_independent_of_key_order(self):
        reviewed = approved_reviewed()
        reordered = json.loads(json.dumps(reviewed, sort_keys=True))
        self.assertEqual(planner.fingerprint(reviewed), planner.fingerprint(reordered))
        self.assertEqual(planner.fingerprint(reviewed), planner.fingerprint(approved_reviewed()))
        self.assertNotEqual(planner.fingerprint({"a": 1}), planner.fingerprint({"a": "1"}))

    def test_invalid_or_unsafe_artefacts_are_refused(self):
        p = lambda r, code: next(x for x in r["programmes"] if x["programme_code"] == code)  # noqa: E731
        cases = {
            "status removed": (lambda r: r.update(artefact_status="READY FOR IMPORT"), "must keep the status"),
            "schema version": (lambda r: r.update(schema_version=2), "unsupported schema version"),
            "duplicate programme": (lambda r: r["programmes"].append(copy.deepcopy(r["programmes"][0])),
                                    "appears more than once"),
            "missing programme": (lambda r: r["programmes"].pop(), "is missing"),
            "unexpected programme": (lambda r: p(r, "A01").update(program_id="unikl_test_unknown"),
                                     "is not in the approved manifest"),
            "code mismatch": (lambda r: p(r, "A01").update(programme_code="A99"), "programme_code disagrees"),
            "title mismatch": (lambda r: p(r, "M101").update(title="Diploma of Something Else"), "title disagrees"),
            "institute mismatch": (lambda r: p(r, "U52").update(institute="MIIT"), "institute disagrees"),
            "metadata mismatch": (lambda r: p(r, "D50")["catalogue_metadata"].update(institute="MIIT"),
                                  "catalogue_metadata.institute disagrees"),
            "unknown intake": (lambda r: p(r, "A01")["catalogue_metadata"].update(application_intakes=["2027-02"]),
                               "approved tokens in canonical order"),
            "intake order": (lambda r: p(r, "U03")["catalogue_metadata"].update(application_intakes=[OCT, JUL]),
                             "approved tokens in canonical order"),
            "intake counts": (lambda r: p(r, "D50")["catalogue_metadata"].update(application_intakes=[JUL, OCT]),
                              "intake counts must be"),
            "registration dates": (lambda r: p(r, "U03").update(registration_dates={JUL: "2027-07-17"}),
                                   "registration_dates must map each intake"),
            "registration date format": (lambda r: p(r, "U03").update(registration_dates={JUL: "17 Jul", OCT: "2027-09-25"}),
                                         "registration_dates must map each intake"),
            "invalid eligibility": (lambda r: p(r, "A01")["eligibility"].pop("general_policy"), "A01 eligibility:"),
            "verified rule": (lambda r: p(r, "A01")["eligibility"]["verification"].update(status="verified"),
                              "must stay provisional or incomplete"),
            "confirmed applicability": (lambda r: p(r, "A01")["eligibility"]["applicability"].update(status="confirmed"),
                                        "applicability must stay unconfirmed"),
            "applicability intakes": (lambda r: p(r, "B02")["eligibility"]["applicability"].update(intakes=[JUL]),
                                      "applicability must stay unconfirmed for exactly its intakes"),
            "incomplete made provisional": (lambda r: p(r, "U50")["eligibility"]["verification"].update(status="provisional"),
                                            "U50"),
            "validation record": (lambda r: r["validation"]["programmes"]["U52"].update(status="reconciled_incomplete"),
                                  "validation record disagrees"),
            "archive": (lambda r: r.update(archive=[]), "the archive must equal"),
            "deletions": (lambda r: r["expected_operations"].update(delete=1), "expected_operations"),
            "legacy policy": (lambda r: r["migration_policy"].update(legacy_eligibility_fields=["min_spm_credits"]),
                              "migration_policy"),
            "T101 proposal for import": (lambda r: r["t101_programme_record_proposal"].update(status_note="Import"),
                                         "T101 record proposal"),
            "T101 proposal intakes": (lambda r: r["t101_programme_record_proposal"]["fields"].update(
                application_intakes=["2027-02", "2027-07"]), "T101 record proposal"),
        }
        for name, (change, expected) in cases.items():
            with self.subTest(case=name):
                errors = self.rebound(change)
                self.assertTrue(any(expected in error for error in errors), errors)
        self.assertTrue(planner.validate_reviewed([], approved_manifest()))
        self.assertTrue(planner.validate_reviewed({"programmes": {}}, approved_manifest()))

    def test_the_manifest_and_the_artefact_cannot_silently_disagree(self):
        def retitle(m):
            entry = next(e for e in m["programmes"] if e["programme_code"] == "U52")
            entry.update(title="Foundation in Creative Arts", current_title="Foundation in Creative Arts")
        errors = self.rebound(lambda r: None, retitle)
        self.assertIn("reviewed: U52 title disagrees with the manifest", errors)

    def test_run_refuses_an_invalid_artefact_or_baseline_before_connecting(self):
        self.set_env(EMULATOR_ENV)
        broken = copy.deepcopy(approved_reviewed())
        broken["programmes"].pop()
        for kwargs in ({"reviewed_fn": mock.Mock(return_value=broken)},
                       {"reviewed_fn": mock.Mock(side_effect=OSError(SECRET))},
                       {"baseline_fn": mock.Mock(return_value={"not": "a list"})},
                       {"baseline_fn": mock.Mock(return_value=baseline() + baseline()[:1])},
                       {"baseline_fn": mock.Mock(side_effect=ValueError(SECRET))}):
            output = []
            connect = mock.Mock()
            with self.subTest(kwargs=sorted(kwargs)):
                code = planner.run([], connect_fn=connect, out=output.append, **kwargs)
                self.assertEqual(code, planner.EXIT_REFUSED)
                connect.assert_not_called()
                self.assertNotIn(SECRET, "\n".join(output))

    def test_preparation_and_draft_files_cannot_be_imported(self):
        for document in (approved_reviewed(), real_t101_draft()):
            result = importer.preflight(document)
            self.assertTrue(result.errors)
            self.assertEqual(result.documents, {})
        self.assertEqual(importer.CATALOGUE_PATH.name, "unikl_foundation_testplan.json")
        importer_code = code_without_docstrings(IMPORTER_PATH)
        for marker in ("NOT_FOR_IMPORT", "reviewed", "drafts", "catalogue_2027"):
            self.assertNotIn(marker, importer_code)
        args = importer.parse_args([])
        self.assertEqual(set(vars(args)), {"apply", "confirm_project"}, "the importer takes no input path")


class PlannerT101Tests(unittest.TestCase):
    def assess(self, draft, reviewed=None):
        return planner.assess_t101(draft, planner.t101_entry(approved_manifest()), reviewed)

    def test_the_current_draft_blocks_t101(self):
        for reviewed in (None, approved_reviewed()):
            blockers, document = self.assess(real_t101_draft(), reviewed)
            self.assertIsNone(document)
            self.assertEqual(blockers, REAL_T101_BLOCKERS, "four independent blockers; no field is unresolved any more")

    def test_the_draft_file_itself_is_still_not_for_import(self):
        draft = real_t101_draft()
        self.assertEqual(draft["DRAFT_STATUS"], "DRAFT — NOT FOR IMPORT")
        for name in PREPARATION_T101_FIELDS:
            field = draft["programme_fields"][name]
            self.assertIsNotNone(field["value"], name)
            self.assertEqual(field["status"], "approved_for_preparation", name)
            self.assertNotIn(field["status"], planner.CONFIRMED_STATUSES, name)
        intakes = draft["catalogue_metadata"]["application_intakes"]
        self.assertEqual((intakes["value"], intakes["status"]), ([JF, JUL], "approved_for_preparation"))
        self.assertTrue(draft["creation_blockers"])
        self.assertTrue(draft["open_questions_for_owner"])

    def test_missing_malformed_or_partial_drafts_block_t101(self):
        self.assertEqual(self.assess(None), (["the T101 draft record was not found"], None))
        for draft in ("unreadable", [], {}, {"programme_fields": {}}):
            with self.subTest(draft=str(draft)[:20]):
                blockers, document = self.assess(draft)
                self.assertTrue(blockers)
                self.assertIsNone(document)
        each_condition = {
            "marker": lambda d: d.update(DRAFT_STATUS="DRAFT — NOT FOR IMPORT"),
            "unresolved": lambda d: d["programme_fields"]["link"].update(value=None),
            "unconfirmed": lambda d: d["programme_fields"]["min_spm_credits"].update(status="owner_reported"),
            "preparation only": lambda d: d["programme_fields"]["link"].update(status="approved_for_preparation"),
            "editorial": lambda d: d["programme_fields"]["major_category"].update(status="editorial_proposal"),
            "metadata unconfirmed": lambda d: d["catalogue_metadata"]["application_intakes"].update(
                status="owner_reported"),
            "open question": lambda d: d.update(open_questions_for_owner=["Is Additional Mathematics accepted?"]),
            "other id": lambda d: d["programme_fields"]["program_id"].update(value="unikl_mestech_diploma_other"),
            "other code": lambda d: d["catalogue_metadata"]["programme_code"].update(value="T102"),
            "other institute": lambda d: d["catalogue_metadata"]["institute"].update(value="RCMP"),
            "other campus": lambda d: d["programme_fields"]["campuses"].update(value="UniKL RCMP"),
            "invalid value": lambda d: d["programme_fields"]["link"].update(value="http://example.test/t101"),
            "invalid intake": lambda d: d["catalogue_metadata"]["application_intakes"].update(value=["2027 Feb"]),
        }
        for name, change in each_condition.items():
            draft = complete_t101_draft()
            change(draft)
            with self.subTest(condition=name):
                blockers, document = self.assess(draft)
                self.assertTrue(blockers, name)
                self.assertIsNone(document)

    def test_a_draft_that_disagrees_with_the_reviewed_proposal_is_blocked(self):
        draft = complete_t101_draft()
        draft["programme_fields"]["link"]["value"] = "https://example.test/other"
        draft["catalogue_metadata"]["application_intakes"]["value"] = [JUL]
        blockers, document = self.assess(draft, approved_reviewed())
        self.assertIsNone(document)
        self.assertEqual(blockers, ["the draft disagrees with the reviewed record proposal: link, application_intakes"])

    def test_a_complete_record_is_accepted_and_valid_under_phase_a(self):
        blockers, document = self.assess(complete_t101_draft())
        self.assertEqual(blockers, [])
        program = repository.normalize_program(T101_ID, document)
        self.assertEqual((program["programme_code"], program["institute"], program["status"]),
                         ("T101", "MESTECH", "active"))
        self.assertEqual(program["application_intakes"], [JF, JUL])
        self.assertNotIn("eligibility", document)
        blockers, document = self.assess(complete_t101_draft(), approved_reviewed())
        self.assertEqual(blockers, [])
        self.assertEqual(document["eligibility"], reviewed_entries()["T101"]["eligibility"])


class PlannerPlanTests(unittest.TestCase):
    def test_the_current_emulator_state_plans_cleanly_but_t101_blocks_the_full_migration(self):
        plan = plan_for(legacy_documents())
        self.assertEqual((plan.conflicts, plan.drift), ((), ()))
        self.assertTrue(plan.permitted_without_t101)
        self.assertFalse(plan.full_migration_ready)
        self.assertEqual(list(plan.t101_blockers), REAL_T101_BLOCKERS)
        kinds = [op.kind for op in plan.operations]
        self.assertEqual((kinds.count("UPDATE"), kinds.count("NO CHANGE"), kinds.count("CREATE"),
                          kinds.count("ARCHIVE")), (34, 0, 1, 1))
        self.assertNotIn("DELETE", kinds)
        self.assertEqual((plan.planned_active, plan.planned_archived, plan.documents_read), (34, 1, 35))

    def test_existing_document_ids_are_preserved(self):
        plan = plan_for(legacy_documents())
        existing = set(legacy_documents())
        planned_ids = [op.program_id for op in plan.operations]
        self.assertEqual(len(planned_ids), len(set(planned_ids)))
        self.assertEqual(set(planned_ids) - existing, {T101_ID})
        self.assertEqual(existing - set(planned_ids), set())
        for op in plan.operations:
            self.assertNotIn("program_id", dict(op.changes) if op.kind != "CREATE" else {})
            self.assertIn(op.kind, ("UPDATE", "ARCHIVE", "CREATE", "NO CHANGE"), "never a delete")

    def test_m101_title_update_and_metadata(self):
        op = operation(plan_for(legacy_documents()), M101_ID)
        self.assertEqual(op.kind, "UPDATE")
        self.assertEqual(op.programme_code, "M101")
        self.assertEqual(op.previous_title, "Diploma of Engineering Technology in Aeroplane Maintenance")
        changes = dict(op.changes)
        self.assertEqual([name for name, _ in op.changes], ["title"] + METADATA_AND_RULES)
        self.assertEqual(changes["title"], "Diploma of Engineering Technology in Aircraft Maintenance")
        self.assertEqual((changes["programme_code"], changes["institute"], changes["application_intakes"]),
                         ("M101", "MIAT", [JF, JUL]))
        self.assertEqual(changes["eligibility"], reviewed_entries()["M101"]["eligibility"])
        self.assertEqual(dict(op.previous)["title"], "Diploma of Engineering Technology in Aeroplane Maintenance")
        self.assertIs(dict(op.previous)["eligibility"], planner.ABSENT)
        self.assertEqual(op.precondition, READ_TIME)

    def test_the_33_kept_programmes_get_only_allowlisted_fields(self):
        plan = plan_for(legacy_documents())
        reviewed = reviewed_entries()
        kept = [entry for entry in approved_manifest()["programmes"] if entry["migration_action"] == "keep"]
        self.assertEqual(len(kept), 33)
        for entry in kept:
            op = operation(plan, entry["program_id"])
            with self.subTest(code=entry["programme_code"]):
                changes = dict(op.changes)
                self.assertEqual([name for name, _ in op.changes], METADATA_AND_RULES)
                self.assertEqual(changes["programme_code"], entry["programme_code"])
                self.assertEqual(changes["application_intakes"],
                                 reviewed[entry["programme_code"]]["catalogue_metadata"]["application_intakes"])
                self.assertEqual(changes["eligibility"], reviewed[entry["programme_code"]]["eligibility"])
                self.assertNotIn("registration_dates", changes)
                self.assertTrue(set(changes) <= set(planner.UPDATE_FIELDS))

    def test_t101_missing_record_is_a_blocked_create(self):
        op = operation(plan_for(legacy_documents()), T101_ID)
        self.assertEqual((op.kind, op.programme_code, op.precondition), ("CREATE", "T101", "document must not exist"))
        self.assertEqual(list(op.blocked_by), REAL_T101_BLOCKERS)
        self.assertEqual(op.changes, ())
        self.assertEqual(op.rule["verification_status"], "provisional")
        writes = planner.transaction_operations(plan_for(legacy_documents()))
        self.assertNotIn(T101_ID, [write.program_id for write in writes], "a blocked create is never a write")
        self.assertEqual(len(writes), 35, "34 updates and the archive")

    def test_science_and_arts_archive_plan(self):
        op = operation(plan_for(legacy_documents()), SCIENCE_ARTS)
        self.assertEqual(op.kind, "ARCHIVE")
        self.assertEqual(op.changes, (("status", "archived"),), "soft archive only: no other field, no delete")
        self.assertEqual(op.previous, (("status", "active"),))
        self.assertIsNone(op.programme_code)
        self.assertEqual(op.precondition, READ_TIME)
        legacy = legacy_documents()[SCIENCE_ARTS]
        self.assertEqual(set(op.preserved), set(legacy) - {"status"}, "history, resources and relationships kept")

    def test_a_complete_t101_makes_the_full_migration_ready(self):
        plan = plan_for(legacy_documents(), complete_t101_draft())
        self.assertEqual(plan.conflicts, ())
        self.assertTrue(plan.full_migration_ready)
        self.assertEqual((plan.planned_active, plan.planned_archived), (35, 1))
        op = operation(plan, T101_ID)
        self.assertEqual(op.blocked_by, ())
        self.assertEqual(dict(op.changes)["programme_code"], "T101")
        self.assertEqual(dict(op.changes)["eligibility"], reviewed_entries()["T101"]["eligibility"])
        writes = planner.transaction_operations(plan)
        self.assertEqual(len(writes), 36)
        self.assertTrue(all(w.precondition for w in writes))

    def test_an_already_migrated_state_is_a_no_op(self):
        plan = plan_for(migrated_documents())
        self.assertEqual((plan.conflicts, plan.drift), ((), ()))
        kinds = {op.kind for op in plan.operations if op.program_id != T101_ID}
        self.assertEqual(kinds, {"NO CHANGE"})
        self.assertEqual(planner.transaction_operations(plan), [])
        ready = plan_for(migrated_documents(), complete_t101_draft())
        self.assertEqual([op.program_id for op in planner.transaction_operations(ready)], [T101_ID])

    def test_a_partly_migrated_document_changes_only_what_differs(self):
        docs = legacy_documents()
        u50 = manifest_entries()["U50"]["program_id"]
        docs[u50]["programme_code"] = "U50"
        docs[u50]["institute"] = "MIDI"
        op = operation(plan_for(docs), u50)
        self.assertEqual([name for name, _ in op.changes],
                         ["application_intakes", "source_document", "source_as_at", "eligibility"])
        self.assertIn("programme_code", op.preserved)

    def assert_conflict(self, docs, expected, draft=None, manifest=None, update_time=READ_TIME, **kwargs):
        plan = plan_for(docs, draft, manifest, update_time, **kwargs)
        self.assertFalse(plan.permitted_without_t101)
        self.assertFalse(plan.full_migration_ready)
        self.assertTrue(any(expected in conflict for conflict in plan.conflicts), plan.conflicts)
        return plan

    def test_programme_code_conflicts(self):
        entries = manifest_entries()
        docs = legacy_documents()
        docs[entries["U50"]["program_id"]]["programme_code"] = "A01"
        self.assert_conflict(docs, "holds programme code A01, which the approved catalogue assigns to "
                                   + entries["A01"]["program_id"])
        docs = legacy_documents()
        docs[entries["A01"]["program_id"]]["programme_code"] = "A01"
        docs[entries["A02"]["program_id"]]["programme_code"] = "A01"
        self.assert_conflict(docs, "programme code A01 is held by more than one document")
        docs = legacy_documents()
        docs[SCIENCE_ARTS]["programme_code"] = "U50"
        self.assert_conflict(docs, f"{SCIENCE_ARTS}: holds programme code U50")
        docs = legacy_documents()
        docs[entries["U50"]["program_id"]]["programme_code"] = "Z99"
        self.assert_conflict(docs, "which the approved catalogue assigns to no programme")

    def test_existing_metadata_intake_and_eligibility_conflicts(self):
        entries = manifest_entries()
        u50 = entries["U50"]["program_id"]
        for name, value in (("programme_code", "U52"), ("institute", "MIIT"), ("source_document", "Another source"),
                            ("source_as_at", "2026-01-01"), ("application_intakes", ["2027-02", "2027-07"]),
                            ("application_intakes", [JUL])):
            docs = legacy_documents()
            docs[u50][name] = value
            with self.subTest(field=name, value=value):
                self.assert_conflict(docs, f"existing {name} conflicts with the approved catalogue")
        docs = legacy_documents()
        other = copy.deepcopy(reviewed_entries()["U50"]["eligibility"])
        other["revision"] = 2
        docs[u50]["eligibility"] = other
        plan = self.assert_conflict(docs, f"{u50}: existing eligibility differs from the reviewed object (stored "
                                          "revision 2, reviewed revision 1); never overwritten")
        self.assertEqual(dict(operation(plan, u50).previous)["eligibility"]["revision"], 2)
        docs = legacy_documents()
        docs[u50]["eligibility"] = copy.deepcopy(reviewed_entries()["U50"]["eligibility"])
        plan = plan_for(docs)
        self.assertEqual(plan.conflicts, ())
        self.assertNotIn("eligibility", dict(operation(plan, u50).changes), "an identical object is not rewritten")
        docs = legacy_documents()
        docs[SCIENCE_ARTS]["eligibility"] = copy.deepcopy(reviewed_entries()["B50"]["eligibility"])
        self.assert_conflict(docs, f"{SCIENCE_ARTS}: unexpected structured eligibility")

    def test_title_campus_level_and_status_mismatches(self):
        entries = manifest_entries()
        u50 = entries["U50"]["program_id"]
        for field, value, expected in (
                ("title", "Foundation in Something Else", "title differs from the expected current title"),
                ("campuses", "UniKL MIIT", "campuses differ from 'UniKL MIDI'"),
                ("level", "Diploma", "level differs from the approved catalogue"),
                ("status", "archived", "is not active")):
            docs = legacy_documents()
            docs[u50][field] = value
            with self.subTest(field=field):
                self.assert_conflict(docs, f"{u50}: {expected}")
        docs = legacy_documents()
        docs[M101_ID]["title"] = "Diploma of Engineering Technology in Helicopter Maintenance"
        self.assert_conflict(docs, f"{M101_ID}: title differs")
        docs = legacy_documents()
        docs[SCIENCE_ARTS]["title"] = "Foundation in Something Else"
        self.assert_conflict(docs, f"{SCIENCE_ARTS}: title differs")
        docs = legacy_documents()
        docs[SCIENCE_ARTS]["campuses"] = "UniKL MIIT"
        self.assert_conflict(docs, f"{SCIENCE_ARTS}: level or campuses differ")

    def test_missing_unexpected_and_existing_t101_documents(self):
        docs = legacy_documents()
        del docs[M101_ID]
        self.assert_conflict(docs, f"{M101_ID}: missing (M101 expected as an existing programme)")
        docs = legacy_documents()
        del docs[SCIENCE_ARTS]
        self.assert_conflict(docs, f"{SCIENCE_ARTS}: missing (proposed for archive)")
        docs = legacy_documents()
        docs["unikl_test_extra_programme"] = {**docs[M101_ID], "program_id": "unikl_test_extra_programme"}
        self.assert_conflict(docs, "unikl_test_extra_programme: unexpected document")
        docs = legacy_documents()
        docs[T101_ID] = {**docs["unikl_rcmp_diploma_nursing"], "program_id": T101_ID}
        self.assert_conflict(docs, f"{T101_ID}: already exists; T101 must be created, never overwritten",
                             draft=complete_t101_draft())
        self.assert_conflict(docs, f"{T101_ID}: already exists; T101 must be created, never overwritten")

    def test_missing_legacy_fields_are_reported(self):
        u50 = manifest_entries()["U50"]["program_id"]
        docs = legacy_documents()
        del docs[u50]["min_spm_credits"]
        del docs[u50]["requires_science"]
        self.assert_conflict(docs, f"{u50}: missing expected legacy fields: min_spm_credits, requires_science")

    def test_phase_a_schema_validation(self):
        u50 = manifest_entries()["U50"]["program_id"]
        for field, value in (("source_as_at", "2026-13-01"), ("programme_code", "u50"), ("status", None),
                             ("application_intakes", "2027-02"), ("min_math_grade", "TH")):
            docs = legacy_documents()
            docs[u50][field] = value
            with self.subTest(field=field):
                self.assert_conflict(docs, f"{u50}: invalid programme document")
        manifest = copy.deepcopy(approved_manifest())
        manifest["programmes"][0]["institute"] = "XYZ"  # bypasses validate_manifest on purpose
        docs = legacy_documents()
        docs[manifest["programmes"][0]["program_id"]]["campuses"] = "UniKL XYZ"
        self.assert_conflict(docs, "the migrated document would be invalid", manifest=manifest)

    def test_alternative_pathway_validation(self):
        docs = legacy_documents()
        docs[M101_ID]["alternative_pathway_ids"] = [SCIENCE_ARTS]
        self.assert_conflict(docs, f"{M101_ID}: alternative pathway {SCIENCE_ARTS} would be archived")
        docs = legacy_documents()
        docs[M101_ID]["alternative_pathway_ids"] = ["unikl_test_not_in_catalogue"]
        self.assert_conflict(docs, f"{M101_ID}: alternative pathway unikl_test_not_in_catalogue would not exist")
        draft = complete_t101_draft()
        draft["programme_fields"]["alternative_pathway_ids"]["value"] = [SCIENCE_ARTS]
        self.assert_conflict(legacy_documents(), f"{T101_ID}: alternative pathway {SCIENCE_ARTS} would be archived",
                             draft=draft, check_proposal=False)
        self.assertEqual(plan_for(legacy_documents()).conflicts, (), "today's 65 references all stay active")

    def test_missing_update_time_prevents_a_precondition(self):
        self.assert_conflict(legacy_documents(), "no update time was read", update_time=None)
        manifest = approved_manifest()
        reviewed = approved_reviewed()
        blockers, document = planner.assess_t101(real_t101_draft(), planner.t101_entry(manifest), reviewed)
        for missing in (M101_ID, SCIENCE_ARTS):
            documents = stored(legacy_documents())
            documents[missing] = planner.StoredDocument(documents[missing].data, None)
            with self.subTest(document=missing):
                plan = planner.build_plan(manifest, reviewed, documents, blockers, document, baseline())
                self.assertEqual(plan.conflicts,
                                 (f"{missing}: no update time was read, so no write precondition can be formed",))


# --------------------------------------------------------------------------- M4-3D4B field policy and drift
class PlannerFieldPolicyTests(unittest.TestCase):
    def test_every_update_preserves_legacy_and_unrelated_fields(self):
        docs = legacy_documents()
        plan = plan_for(docs)
        updates = [op for op in plan.operations if op.kind == "UPDATE"]
        self.assertEqual(len(updates), 34)
        for op in updates:
            with self.subTest(program=op.program_id):
                stored_doc = docs[op.program_id]
                changed = {name for name, _ in op.changes}
                self.assertTrue(changed <= set(planner.UPDATE_FIELDS))
                self.assertFalse(changed & set(planner.LEGACY_ELIGIBILITY_FIELDS), "legacy flags never derived")
                self.assertEqual(set(op.preserved), set(stored_doc) - changed)
                for name in planner.LEGACY_ELIGIBILITY_FIELDS + ("preparatory_guideline", "alternative_pathway_ids",
                                                                 "knowledge_context", "short_description", "link"):
                    self.assertIn(name, op.preserved)
                projected = {**stored_doc, **dict(op.changes)}
                for name in op.preserved:
                    self.assertEqual(projected[name], stored_doc[name])
                self.assertEqual("title" in changed, op.program_id == M101_ID, "title changes only for M101")

    def test_unknown_unrelated_fields_are_preserved_not_reported_as_drift(self):
        docs = legacy_documents()
        u50 = manifest_entries()["U50"]["program_id"]
        docs[u50]["legacy_admin_note"] = {"kept": True}
        docs[SCIENCE_ARTS]["import_batch"] = "m4-2"
        plan = plan_for(docs)
        self.assertEqual((plan.conflicts, plan.drift), ((), ()))
        self.assertEqual(operation(plan, u50).unrelated, ("legacy_admin_note",))
        self.assertIn("legacy_admin_note", operation(plan, u50).preserved)
        self.assertEqual(operation(plan, SCIENCE_ARTS).unrelated, ("import_batch",))
        self.assertNotIn("legacy_admin_note", dict(operation(plan, u50).changes))

    def test_drift_from_the_approved_baseline_blocks_and_is_never_overwritten(self):
        u50 = manifest_entries()["U50"]["program_id"]
        docs = legacy_documents()
        docs[u50]["knowledge_context"] = "Edited in the emulator after the import."
        docs[u50]["min_spm_credits"] = 4
        plan = plan_for(docs)
        self.assertEqual(plan.conflicts, ())
        self.assertEqual(plan.drift, (f"{u50}: differs from the approved planning baseline in: min_spm_credits, "
                                      "knowledge_context",))
        self.assertFalse(plan.permitted_without_t101)
        self.assertNotIn("knowledge_context", dict(operation(plan, u50).changes))
        docs = legacy_documents()
        docs[SCIENCE_ARTS]["preparatory_guideline"] = []
        self.assertTrue(plan_for(docs).drift)
        missing_base = [record for record in baseline() if record["program_id"] != M101_ID]
        self.assertIn(f"{M101_ID}: not in the approved planning baseline",
                      plan_for(legacy_documents(), base=missing_base).drift)

    def test_rule_states_intakes_and_identities_are_preserved(self):
        plan = plan_for(legacy_documents())
        by_code = {op.programme_code: op for op in plan.operations if op.programme_code}
        states = Counter(op.rule["verification_status"] for op in by_code.values())
        self.assertEqual(states, Counter({"provisional": 32, "incomplete": 3}))
        for code in ("U50", "C50", "H50"):
            self.assertEqual(by_code[code].rule["verification_status"], "incomplete")
            self.assertTrue(by_code[code].rule["unresolved"])
        for op in by_code.values():
            self.assertEqual(op.rule["applicability_status"], "unconfirmed")
        intakes = Counter()
        for code, op in by_code.items():
            tokens = dict(op.changes).get("application_intakes") if code != "T101" else \
                reviewed_entries()["T101"]["catalogue_metadata"]["application_intakes"]
            intakes.update(tokens)
            self.assertEqual(op.rule["applicability_intakes"], tokens, code)
        self.assertEqual(intakes, Counter({JF: 14, JUL: 35, OCT: 1}))
        self.assertEqual([c for c, op in by_code.items() if OCT in (dict(op.changes).get("application_intakes") or [])],
                         ["U03"])
        self.assertEqual(reviewed_entries()["T101"]["catalogue_metadata"]["application_intakes"], [JF, JUL])
        u52 = by_code["U52"]
        self.assertNotIn("title", dict(u52.changes))
        self.assertEqual((u52.previous_title, dict(u52.changes)["institute"]),
                         ("Foundation in Creative Art and Design", "MIDI"))
        self.assertNotEqual(by_code["D50"].program_id, by_code["D51"].program_id)
        self.assertEqual(dict(by_code["D50"].changes)["eligibility"], dict(by_code["D51"].changes)["eligibility"])
        self.assertNotEqual(by_code["D05"].program_id, by_code["T101"].program_id)
        self.assertEqual(by_code["D05"].kind, "UPDATE")


# ---------------------------------------------------------------------------------------------- planner run
class PlannerRunTests(EnvTestCase):
    def setUp(self):
        self.set_env(EMULATOR_ENV)

    def run_planner(self, db, draft=None, argv=()):
        output = []
        connect = mock.Mock(return_value=db)
        draft_fn = (lambda: draft) if draft is not None else planner.load_t101_draft
        with mock.patch.object(core_firebase, "initialize_firebase",
                               side_effect=AssertionError("Firebase initialised")):
            code = planner.run(list(argv), connect_fn=connect, draft_fn=draft_fn, out=output.append)
        connect.assert_called_once_with()
        return code, output

    def json_plan(self, db, draft=None):
        code, output = self.run_planner(db, draft, ["--json"])
        self.assertEqual(len(output), 1)
        return code, json.loads(output[0])

    def test_the_dry_plan_reads_twice_writes_nothing_and_reports_t101_blocked(self):
        db = PlanFakeFirestore(legacy_documents())
        before = copy.deepcopy(db.docs)
        code, output = self.run_planner(db)
        self.assertEqual(code, planner.EXIT_BLOCKED)
        self.assertEqual(db.calls, [("collection", "programs"), ("stream",), ("collection", "programs"), ("stream",)])
        self.assertEqual(db.docs, before, "nothing changed")
        text = "\n".join(output)
        for expected in ("read-only: nothing will be written; write execution is disabled",
                         f"Planner: {planner.PLANNER_VERSION}; plan fingerprint ",
                         "Target: Firestore emulator 127.0.0.1:8080, project demo-route2unikl",
                         "35 programmes (Foundation 9, Diploma 26), 1 proposed archive",
                         "rules 32 provisional, 3 incomplete, 0 verified; intakes 2027-JAN-FEB 14, 2027-JUL 35, 2027-OCT 1",
                         "Documents read: 35 (active 35, archived 0)",
                         "-> UNCHANGED",
                         "title 'Diploma of Engineering Technology in Aeroplane Maintenance' -> "
                         "'Diploma of Engineering Technology in Aircraft Maintenance'",
                         "eligibility = reviewed revision 1 (incomplete; applicability unconfirmed: 2027-JAN-FEB, 2027-JUL)",
                         "preserved 19 fields incl. 6 legacy eligibility",
                         f"CREATE    T101  {T101_ID}: BLOCKED",
                         f"ARCHIVE   -     {SCIENCE_ARTS}: status 'active' -> 'archived'",
                         "UPDATE 34 (title changes 1), NO CHANGE 0, CREATE 1 (blocked), ARCHIVE 1; "
                         "document IDs changed: 0; deletions: 0",
                         "Planned state: 34 active, 1 archived, 35 documents (full 2027 target: 35 active, "
                         "1 archived, 36 documents)",
                         "Conflicts: 0", "Unexpected differences from the approved planning baseline: 0",
                         "T101 blocking conditions: 4",
                         "Migration without T101 (updates and archive only): no conflicts",
                         "FULL MIGRATION: BLOCKED",
                         "Planning readiness is not execution readiness"):
            self.assertIn(expected, text)

    def test_the_json_plan_is_complete(self):
        db = PlanFakeFirestore(legacy_documents())
        code, plan = self.json_plan(db)
        self.assertEqual(code, planner.EXIT_BLOCKED)
        self.assertEqual(plan["planner_version"], planner.PLANNER_VERSION)
        self.assertEqual(plan["summary"], {"documents_read": 35, "updates": 34, "archives": 1, "creates": 1,
                                           "blocked_creates": 1, "no_change": 0, "deletions": 0,
                                           "document_ids_changed": 0, "conflicts": 0, "drift": 0,
                                           "executable_operations": 35})
        self.assertEqual(plan["projected_state"], {
            "intermediate_t101_blocked": {"active": 34, "archived": 1, "documents": 35},
            "final_target_after_approved_t101": {"active": 35, "archived": 1, "documents": 36}})
        self.assertTrue(plan["snapshot"]["unchanged"])
        self.assertEqual(plan["snapshot"]["before"]["counts"], {"documents": 35, "active": 35, "archived": 0,
                                                                 "other_status": 0})
        self.assertEqual(plan["inputs"]["reviewed_catalogue"]["fingerprint_sha256"],
                         approved_manifest()["reviewed_catalogue"]["fingerprint_sha256"])
        self.assertEqual(plan["inputs"]["manifest"]["fingerprint_sha256"], planner.fingerprint(approved_manifest()))
        preconditions = plan["execution_preconditions"]
        self.assertEqual(preconditions["expected_document_ids"], sorted(legacy_documents()))
        self.assertEqual(preconditions["baseline_content_fingerprint"], plan["snapshot"]["before"]["content_fingerprint"])
        for key in ("project_id", "reviewed_catalogue_fingerprint", "manifest_fingerprint", "operation_set_fingerprint",
                    "baseline_version_fingerprint"):
            self.assertTrue(preconditions[key])
        self.assertIn("NOT IMPLEMENTED", plan["readiness"]["execution"])
        self.assertEqual(plan["readiness"]["t101_create"], "BLOCKED")
        self.assertEqual(plan["t101_blockers"], REAL_T101_BLOCKERS)
        m101 = next(op for op in plan["operations"] if op["programme_code"] == "M101")
        self.assertEqual(m101["previous"]["title"], {"present": True,
                                                     "value": "Diploma of Engineering Technology in Aeroplane Maintenance"})
        self.assertEqual(m101["previous"]["eligibility"], {"present": False})
        self.assertEqual(m101["legacy_eligibility_fields_preserved"], list(planner.LEGACY_ELIGIBILITY_FIELDS))
        self.assertEqual(m101["changes"]["eligibility"], reviewed_entries()["M101"]["eligibility"])
        t101 = next(op for op in plan["operations"] if op["programme_code"] == "T101")
        self.assertEqual((t101["kind"], t101["executable"], t101["changes"]), ("CREATE", False, {}))
        self.assertNotIn("DELETE", {op["kind"] for op in plan["operations"]})

    def test_output_and_fingerprints_are_deterministic_whatever_the_read_order(self):
        first = self.run_planner(PlanFakeFirestore(legacy_documents()))
        second = self.run_planner(PlanFakeFirestore(legacy_documents()))
        reversed_order = self.run_planner(PlanFakeFirestore(legacy_documents(), reverse=True))
        self.assertEqual(first, second)
        self.assertEqual(first, reversed_order)
        a = self.json_plan(PlanFakeFirestore(legacy_documents()))[1]
        b = self.json_plan(PlanFakeFirestore(legacy_documents(), reverse=True))[1]
        self.assertEqual(a, b)
        self.assertEqual(a["plan_fingerprint"], b["plan_fingerprint"])
        self.assertNotIn("generated", json.dumps(a).lower(), "no generation timestamp in the plan")
        changed = PlanFakeFirestore(legacy_documents())
        changed.times[M101_ID] = "2026-12-02T00:00:00+00:00"
        c = self.json_plan(changed)[1]
        self.assertNotEqual(a["plan_fingerprint"], c["plan_fingerprint"], "a different precondition is a different plan")
        self.assertNotEqual(a["execution_preconditions"]["operation_set_fingerprint"],
                            c["execution_preconditions"]["operation_set_fingerprint"])

    def test_a_change_during_planning_makes_the_plan_stale(self):
        db = PlanFakeFirestore(legacy_documents())

        def someone_else_edits(fake):
            fake.docs[M101_ID]["short_description"] = "Changed concurrently."
        db.mutate_after_first_read = someone_else_edits
        code, plan = self.json_plan(db)
        self.assertEqual(code, planner.EXIT_BLOCKED)
        self.assertFalse(plan["snapshot"]["unchanged"])
        self.assertIn("the programmes collection changed while the plan was produced; the plan is stale",
                      plan["conflicts"])
        self.assertEqual(plan["readiness"]["updates_and_archive"], "BLOCKED")

    def test_conflicting_or_drifting_plans_are_never_classified_as_safe(self):
        u50 = manifest_entries()["U50"]["program_id"]
        scenarios = {
            "level": lambda d: d[M101_ID].update(level="Foundation"),
            "drift": lambda d: d[u50].update(knowledge_context="changed"),
            "duplicate code": lambda d: (d[u50].update(programme_code="A01"),
                                         d[manifest_entries()["A01"]["program_id"]].update(programme_code="A01")),
            "existing T101": lambda d: d.update({T101_ID: {**d["unikl_rcmp_diploma_nursing"], "program_id": T101_ID}}),
            "missing": lambda d: d.pop(M101_ID),
        }
        for name, change in scenarios.items():
            docs = legacy_documents()
            change(docs)
            with self.subTest(scenario=name):
                code, plan = self.json_plan(PlanFakeFirestore(docs), complete_t101_draft())
                self.assertEqual(code, planner.EXIT_BLOCKED)
                self.assertEqual(plan["readiness"]["updates_and_archive"], "BLOCKED")
                self.assertTrue(plan["conflicts"] or plan["drift"])

    def test_conflicts_block_and_are_listed(self):
        docs = legacy_documents()
        docs[M101_ID]["level"] = "Foundation"
        code, output = self.run_planner(PlanFakeFirestore(docs))
        self.assertEqual(code, planner.EXIT_BLOCKED)
        text = "\n".join(output)
        self.assertIn("Conflicts: 1", text)
        self.assertIn("Unexpected differences from the approved planning baseline: 1", text)
        self.assertIn("Migration without T101 (updates and archive only): BLOCKED by conflicts or drift", text)

    def test_a_complete_synthetic_t101_reports_ready_but_still_writes_nothing(self):
        db = PlanFakeFirestore(legacy_documents())
        code, output = self.run_planner(db, complete_t101_draft())
        self.assertEqual(code, planner.EXIT_READY)
        self.assertIn("FULL MIGRATION: READY (execution stays disabled until separately approved)", "\n".join(output))
        self.assertEqual(db.calls, [("collection", "programs"), ("stream",), ("collection", "programs"), ("stream",)])

    def test_an_unreachable_emulator_or_failed_read_reports_the_type_only(self):
        output = []
        code = planner.run([], connect_fn=mock.Mock(side_effect=ConnectionError(SECRET)), out=output.append)
        self.assertEqual(code, planner.EXIT_REFUSED)
        self.assertIn("ConnectionError", output[-1])
        db = PlanFakeFirestore(legacy_documents())
        db.stream_error = RuntimeError(SECRET)
        code, output = self.run_planner(db)
        self.assertEqual(code, planner.EXIT_BLOCKED)
        self.assertIn("RuntimeError", output[-1])
        self.assertNotIn(SECRET, "\n".join(output))


class PlannerLiveCompatibilityTests(unittest.TestCase):
    """The planned fields are inert for the live path: the public repository output gains only the optional
    catalogue metadata, never `eligibility`, and the legacy recommender scores the migrated documents exactly as
    it scores today's documents (with the approved M101 title)."""

    def test_public_output_and_legacy_scoring_are_unchanged(self):
        from services import recommendation_service as legacy
        before = {doc_id: repository.normalize_program(doc_id, data) for doc_id, data in legacy_documents().items()}
        after = {doc_id: repository.normalize_program(doc_id, data) for doc_id, data in migrated_documents().items()}
        for doc_id, program in after.items():
            self.assertNotIn("eligibility", program)
            expected = {**before[doc_id], **{name: program[name] for name in repository.CATALOGUE_FIELDS if name in program}}
            if doc_id == M101_ID:
                expected["title"] = program["title"]
            if doc_id == SCIENCE_ARTS:
                expected["status"] = "archived"
            self.assertEqual(program, expected, doc_id)
        active_before = [p for p in before.values() if p["status"] == "active" and p["program_id"] != SCIENCE_ARTS]
        active_after = [p for p in after.values() if p["status"] == "active"]
        for program in active_before:
            if program["program_id"] == M101_ID:
                program["title"] = after[M101_ID]["title"]
        grades = [{"subject": s, "grade": g} for s, g in (("Bahasa Melayu", "A"), ("Bahasa Inggeris", "B"),
                                                          ("Matematik", "A"), ("Sejarah", "C"), ("Fizik", "B"),
                                                          ("Kimia", "B"), ("Biologi", "C"))]
        key = lambda e: e.recommendation["program_id"]  # noqa: E731
        old = sorted(legacy.evaluate_programs(active_before, ["Engineering"], grades), key=key)
        new = sorted(legacy.evaluate_programs(active_after, ["Engineering"], grades), key=key)
        self.assertEqual(len(new), 34)
        self.assertEqual(old, new, "identical scores, eligibility, texts and resources")


class PlannerSourceTests(unittest.TestCase):
    def test_no_write_capability_and_no_credentials(self):
        code = code_without_docstrings(PLANNER_PATH)
        for forbidden in (".set(", ".update(", ".delete(", ".add(", ".create(", ".batch(", ".commit(",
                          ".transaction(", "transactional", "merge", "serviceAccountKey", "Certificate",
                          "initialize_app", "service_account", "chroma", "import_programs_emulator",
                          "'w'", '"w"', "'a'", '"a"', "write_text", "write_bytes", "open(path, 'w", "dump("):
            self.assertFalse(forbidden in code, f"planner contains {forbidden!r}")
        self.assertIn("raise WritesDisabled", code)

    def test_the_planner_is_the_only_reader_of_the_reviewed_artefact(self):
        planner_code = PLANNER_PATH.read_text(encoding="utf-8")
        self.assertIn("PREPARATION_NOT_FOR_IMPORT.json", planner_code)
        self.assertEqual(planner.REVIEWED_PATH, BACKEND_DIR / "data" / "catalogue" / "reviewed" /
                         "unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json")
        for path in [IMPORTER_PATH, BACKEND_DIR / "main.py", *sorted((BACKEND_DIR / "services").glob("*.py")),
                     *sorted((BACKEND_DIR / "routes").glob("*.py")), *sorted((BACKEND_DIR / "core").glob("*.py"))]:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("PREPARATION_NOT_FOR_IMPORT", text, path.name)
            self.assertNotIn("DRAFT_NOT_FOR_IMPORT", text, path.name)
            self.assertNotIn("migrate_catalogue_2027", text, path.name)

    def test_no_firebase_contact_or_output_at_import(self):
        initialize = mock.Mock(side_effect=AssertionError("Firebase contacted at import"))
        spec = importlib.util.spec_from_file_location("migrate_catalogue_2027_probe", PLANNER_PATH)
        module = importlib.util.module_from_spec(spec)
        with mock.patch.object(core_firebase, "initialize_firebase", initialize), \
                mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            spec.loader.exec_module(module)
        initialize.assert_not_called()
        self.assertEqual(stdout.getvalue(), "")

    def test_the_importer_is_still_create_only(self):
        self.assertIn(".create(", code_without_docstrings(IMPORTER_PATH))
        self.assertEqual(importer.EXPECTED_PROGRAMME_COUNT, 35)
        self.assertEqual(importer.IMPORT_STATUS, "active")


if __name__ == "__main__":
    unittest.main()
