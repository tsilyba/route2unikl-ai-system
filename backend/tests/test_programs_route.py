# backend/tests/test_programs_route.py
"""
Milestone M4-1: the public, read-only programme endpoints (routes/programs.py).

  GET /api/programs[?level=Foundation|Diploma]
  GET /api/programs/{program_id}

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: the repository's Firestore client (`services.program_repository._get_db`) is replaced by the
strict in-memory fake from test_program_repository (no write methods); main.py is imported with
core.firebase.initialize_firebase patched, as in the existing Manage Users tests. No Firebase app, no
network and no credentials are used.
"""
import contextlib
import importlib
import io
import json
import logging
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from google.api_core import exceptions as google_exceptions  # noqa: E402

from routes import programs as programs_routes  # noqa: E402
from services import program_repository as repo  # noqa: E402
from tests.test_program_repository import (  # noqa: E402
    SECRET,
    FakeFirestore,
    catalogue_metadata,
    json_fixture_records,
    manifest_metadata,
    manifest_programmes,
    program_doc,
)

LIST_URL = "/api/programs"


def make_app():
    app = FastAPI()
    app.include_router(programs_routes.router, prefix="/api/programs")
    return app


class RouteTestCase(unittest.TestCase):
    def setUp(self):
        self.db = FakeFirestore()
        patcher = mock.patch("services.program_repository._get_db", return_value=self.db)
        self.get_db = patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(make_app())
        # Invalid fixture documents are logged by the repository; keep the test output readable.
        logging.getLogger("services.program_repository").setLevel(logging.CRITICAL)
        self.addCleanup(logging.getLogger("services.program_repository").setLevel, logging.NOTSET)

    def put(self, doc_id, **overrides):
        self.db.programs.docs[doc_id] = program_doc(doc_id, alternative_pathway_ids=[], **overrides)

    def seed(self):
        self.put("unikl_b_foundation", title="Foundation Bravo")
        self.put("unikl_a_diploma", title="Diploma Alpha", level="Diploma")
        self.put("unikl_c_foundation", title="Foundation Charlie", status="archived")
        self.db.programs.docs["unikl_broken"] = program_doc("unikl_broken", status=None)


class ListEndpointTests(RouteTestCase):
    def test_lists_only_active_programmes_in_order_with_a_count(self):
        self.seed()
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(set(body), {"programs", "count"})
        self.assertEqual([p["program_id"] for p in body["programs"]], ["unikl_a_diploma", "unikl_b_foundation"])
        self.assertEqual(body["count"], 2)
        for program in body["programs"]:
            self.assertEqual(tuple(program), repo.PUBLIC_FIELDS)
            self.assertEqual(program["status"], "active")
            for name in ("created_at", "updated_at", "updated_by", "version"):
                self.assertNotIn(name, program)

    def test_level_filter(self):
        self.seed()
        body = self.client.get(LIST_URL, params={"level": "Diploma"}).json()
        self.assertEqual([p["program_id"] for p in body["programs"]], ["unikl_a_diploma"])
        body = self.client.get(LIST_URL, params={"level": "Foundation"}).json()
        self.assertEqual([p["program_id"] for p in body["programs"]], ["unikl_b_foundation"])

    def test_invalid_level_is_refused_before_firestore(self):
        for level in ("diploma", "Degree", "", "Foundation "):
            with self.subTest(level=level):
                self.assertEqual(self.client.get(LIST_URL, params={"level": level}).status_code, 422)
        self.get_db.assert_not_called()

    def test_zero_programmes_is_an_empty_list(self):
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"programs": [], "count": 0})

    def test_the_35_existing_records_round_trip_through_the_api(self):
        for record in json_fixture_records():
            self.db.programs.docs[record["program_id"]] = {**record, "status": "active"}
        body = self.client.get(LIST_URL).json()
        self.assertEqual(body["count"], 35)
        by_id = {p["program_id"]: p for p in body["programs"]}
        for record in json_fixture_records():
            self.assertEqual(by_id[record["program_id"]], {**record, "status": "active"})

    def test_firestore_failure_is_503_without_details(self):
        self.db.programs.stream_error = google_exceptions.ServiceUnavailable(f"down {SECRET}")
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": {
            "code": "PROGRAM_SERVICE_UNAVAILABLE",
            "message": "Programme information is temporarily unavailable. Please try again.",
        }})
        self.assertNotIn(SECRET, response.text)
        self.assertNotIn("Traceback", response.text)

    def test_configuration_failure_is_503(self):
        self.get_db.side_effect = RuntimeError(f"ROUTE2UNIKL_FIREBASE_MODE missing {SECRET}")
        response = self.client.get(LIST_URL)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn(SECRET, response.text)

    def test_the_response_model_drops_anything_beyond_the_public_fields(self):
        program = {**program_doc("unikl_x"), "alternative_pathway_ids": []}
        listing = repo.ProgramListing(programs=[program], invalid_ids=())  # includes management metadata
        with mock.patch("services.program_repository.list_programs", return_value=listing):
            body = self.client.get(LIST_URL).json()
        self.assertEqual(tuple(body["programs"][0]), repo.PUBLIC_FIELDS)
        self.assertNotIn("admin-uid-synthetic", json.dumps(body))


class GetEndpointTests(RouteTestCase):
    def test_returns_one_active_programme(self):
        self.seed()
        response = self.client.get(f"{LIST_URL}/unikl_b_foundation")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["program_id"], "unikl_b_foundation")
        self.assertEqual(tuple(body), repo.PUBLIC_FIELDS)

    def test_archived_missing_and_invalid_programmes_are_404(self):
        self.seed()
        for program_id in ("unikl_c_foundation", "unikl_missing", "unikl_broken"):
            with self.subTest(program_id=program_id):
                response = self.client.get(f"{LIST_URL}/{program_id}")
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json(), {"detail": {
                    "code": "PROGRAM_NOT_FOUND", "message": "No programme is available with this ID."}})

    def test_invalid_ids_are_refused_before_firestore(self):
        for program_id in ("Bad_ID", "unikl-dash", "unikl__x", "_unikl", "a" * 101, "unikl%20x"):
            with self.subTest(program_id=program_id):
                self.assertEqual(self.client.get(f"{LIST_URL}/{program_id}").status_code, 422)
        self.get_db.assert_not_called()

    def test_firestore_failure_is_503(self):
        self.db.programs.get_error = google_exceptions.DeadlineExceeded(f"slow {SECRET}")
        response = self.client.get(f"{LIST_URL}/unikl_b_foundation")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "PROGRAM_SERVICE_UNAVAILABLE")
        self.assertNotIn(SECRET, response.text)


class CatalogueMetadataEndpointTests(RouteTestCase):
    """M4-3C Phase A: optional catalogue metadata, with unchanged responses for legacy programmes."""

    def test_legacy_and_extended_programmes_in_one_listing(self):
        self.put("unikl_legacy", title="Legacy")
        self.put("unikl_extended", title="Extended", **catalogue_metadata())
        body = self.client.get(LIST_URL).json()
        legacy, extended = sorted(body["programs"], key=lambda p: p["program_id"] != "unikl_legacy")
        self.assertEqual(tuple(legacy), repo.PUBLIC_FIELDS, "no null metadata keys for a legacy programme")
        self.assertEqual(tuple(extended), repo.PUBLIC_FIELDS + repo.CATALOGUE_FIELDS)
        self.assertEqual({name: extended[name] for name in repo.CATALOGUE_FIELDS}, catalogue_metadata())
        for name in repo.PUBLIC_FIELDS:
            if name not in ("program_id", "title"):
                self.assertEqual(extended[name], legacy[name], name)

    def test_partial_metadata_returns_only_what_exists(self):
        self.put("unikl_partial", programme_code="M101")
        body = self.client.get(f"{LIST_URL}/unikl_partial").json()
        self.assertEqual(tuple(body), repo.PUBLIC_FIELDS + ("programme_code",))
        self.assertEqual(body["programme_code"], "M101")

    def test_get_extended_programme(self):
        self.put("unikl_extended", **catalogue_metadata())
        response = self.client.get(f"{LIST_URL}/unikl_extended")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(tuple(response.json()), repo.PUBLIC_FIELDS + repo.CATALOGUE_FIELDS)

    def test_invalid_metadata_hides_the_programme_without_leaking_values(self):
        self.put("unikl_bad", programme_code=SECRET)
        self.put("unikl_good", **catalogue_metadata())
        body = self.client.get(LIST_URL).json()
        self.assertEqual([p["program_id"] for p in body["programs"]], ["unikl_good"])
        response = self.client.get(f"{LIST_URL}/unikl_bad")
        self.assertEqual(response.status_code, 404)
        self.assertNotIn(SECRET, response.text)

    def test_archived_extended_programmes_stay_hidden(self):
        self.put("unikl_old", status="archived", **catalogue_metadata())
        self.assertEqual(self.client.get(LIST_URL).json(), {"programs": [], "count": 0})
        self.assertEqual(self.client.get(f"{LIST_URL}/unikl_old").status_code, 404)

    def test_the_35_records_round_trip_with_and_without_approved_metadata(self):
        records = {record["program_id"]: record for record in json_fixture_records()}
        metadata = {entry["program_id"]: manifest_metadata(entry)
                    for entry in manifest_programmes() if entry["program_id"] in records}
        for program_id, record in records.items():
            self.db.programs.docs[program_id] = {**record, "status": "active", **metadata.get(program_id, {})}
        body = self.client.get(LIST_URL).json()
        self.assertEqual(body["count"], 35)
        for program in body["programs"]:
            program_id = program["program_id"]
            with self.subTest(program_id=program_id):
                self.assertEqual(program, {**records[program_id], "status": "active", **metadata.get(program_id, {})})
        # The one existing record outside the 2027 catalogue keeps exactly the legacy shape.
        unmatched = [p for p in body["programs"] if p["program_id"] not in metadata]
        self.assertEqual([p["program_id"] for p in unmatched], ["unikl_msi_foundation_science_arts"])
        self.assertEqual(tuple(unmatched[0]), repo.PUBLIC_FIELDS)

    def test_draft_requirement_fields_are_never_exposed(self):
        self.put("unikl_x", entry_requirements_draft={"note": SECRET}, eligibility_rules=[SECRET],
                 **catalogue_metadata())
        for response in (self.client.get(LIST_URL), self.client.get(f"{LIST_URL}/unikl_x")):
            self.assertNotIn(SECRET, response.text)
            self.assertNotIn("entry_requirements_draft", response.text)

    def test_openapi_marks_the_metadata_optional_and_keeps_the_existing_fields_required(self):
        schema = make_app().openapi()["components"]["schemas"]["ProgramResponse"]
        self.assertEqual(set(schema["required"]), set(repo.PUBLIC_FIELDS))
        self.assertTrue(set(repo.CATALOGUE_FIELDS) <= set(schema["properties"]))


class MainAppWiringTests(unittest.TestCase):
    """The real main.app mounts exactly the two read-only programme routes, with no write methods."""

    @classmethod
    def setUpClass(cls):
        sys.modules.pop("main", None)
        with mock.patch("core.firebase.initialize_firebase", return_value=None), \
                contextlib.redirect_stdout(io.StringIO()):
            main = importlib.import_module("main")
        cls.app = main.app

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("main", None)

    def setUp(self):
        self.db = FakeFirestore({"unikl_a_foundation": program_doc("unikl_a_foundation", alternative_pathway_ids=[])})
        patcher = mock.patch("services.program_repository._get_db", return_value=self.db)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = TestClient(self.app)

    def programme_paths(self):
        paths = self.app.openapi()["paths"]
        return {path: set(operations) for path, operations in paths.items() if path.startswith("/api/programs")}

    def test_exactly_two_read_only_routes(self):
        self.assertEqual(self.programme_paths(), {"/api/programs": {"get"}, "/api/programs/{program_id}": {"get"}})

    def test_write_methods_are_not_allowed(self):
        for path in (LIST_URL, f"{LIST_URL}/unikl_a_foundation"):
            for method in ("post", "put", "patch", "delete"):
                with self.subTest(path=path, method=method):
                    self.assertEqual(getattr(self.client, method)(path).status_code, 405)
        self.assertEqual(self.db.programs.calls, [], "no write attempt reached the repository")

    def test_public_reads_need_no_token(self):
        self.assertEqual(self.client.get(LIST_URL).json()["count"], 1)
        self.assertEqual(self.client.get(f"{LIST_URL}/unikl_a_foundation").status_code, 200)


if __name__ == "__main__":
    unittest.main()
