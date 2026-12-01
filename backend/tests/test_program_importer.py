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
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from core import firebase as core_firebase  # noqa: E402
from scripts import import_programs_emulator as importer  # noqa: E402
from services import program_repository as repository  # noqa: E402

REPOSITORY_DIR = BACKEND_DIR.parent
IMPORTER_PATH = BACKEND_DIR / "scripts" / "import_programs_emulator.py"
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


if __name__ == "__main__":
    unittest.main()
