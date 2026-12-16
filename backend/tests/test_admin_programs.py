# backend/tests/test_admin_programs.py
"""
Admin Batch 1: Manage Programmes (routes/admin_programs.py, services/program_admin_service.py).

Run from the backend directory:
    python -m unittest tests.test_admin_programs -v

Safety: synthetic programme documents in a strict in-memory Firestore fake (collection, document, get, stream,
where, batch with update/create, write_option); there is no set or delete method, so any such call fails the test.
Token verification is patched with the shared fake tokens (tests/test_auth.py). The reviewed 2027 catalogue artefact
is read (read-only) for two real eligibility objects. No Firebase app, emulator, network or credential is used, and
the migrated emulator catalogue is never touched.
"""
import contextlib
import copy
import datetime
import importlib
import io
import json
import logging
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from google.api_core import exceptions as google_exceptions  # noqa: E402
from google.api_core.datetime_helpers import DatetimeWithNanoseconds  # noqa: E402
from google.cloud.firestore import SERVER_TIMESTAMP  # noqa: E402

from routes import admin_programs as admin_routes  # noqa: E402

REAL_WRITES_ENABLED = admin_routes.programme_writes_enabled
from routes import programs as public_routes  # noqa: E402
from services import program_admin_service as service  # noqa: E402
from services import program_repository as repo  # noqa: E402
from tests.test_auth import ADMIN_UID, bearer, fake_verify_id_token  # noqa: E402
from tests.test_firebase_config import VALID_EMULATOR_ENV, firebase_env  # noqa: E402
from tests.test_program_repository import SECRET, program_doc  # noqa: E402

BASE = "/api/admin/programs"
ADMIN = bearer("admin-token")
REVIEWED_PATH = (BACKEND_DIR / "data" / "catalogue" / "reviewed"
                 / "unikl_programmes_2027_reviewed.PREPARATION_NOT_FOR_IMPORT.json")
REASON = "Synthetic admin test change"

ALPHA = "unikl_test_foundation_alpha"      # active, provisional rules (A52's reviewed object)
BRAVO = "unikl_test_diploma_bravo"         # active, incomplete rules (U50's reviewed object)
CHARLIE = "unikl_test_diploma_charlie"     # archived, no eligibility, no catalogue metadata
DELTA = "unikl_test_diploma_delta"         # archived, complete: may be reactivated
BROKEN = "unikl_test_broken"               # invalid document (no status)


def reviewed_eligibility(code):
    with open(REVIEWED_PATH, "r", encoding="utf-8") as handle:
        programmes = json.load(handle)["programmes"]
    return copy.deepcopy(next(p["eligibility"] for p in programmes if p["programme_code"] == code))


def metadata(code, institute, intakes=("2027-JAN-FEB", "2027-JUL")):
    return {"programme_code": code, "institute": institute, "application_intakes": list(intakes),
            "source_document": "UniKL List of Programmes Offered for Year 2027", "source_as_at": "2026-11-26"}


# --------------------------------------------------------------------------------------------- Firestore fake
def timestamp(seconds):
    return DatetimeWithNanoseconds(2026, 12, 3, 0, 0, 0, tzinfo=datetime.timezone.utc) \
        + datetime.timedelta(seconds=seconds)


class FakeSnapshot:
    def __init__(self, doc_id, data, update_time):
        self.id = doc_id
        self._data = data
        self.exists = data is not None
        self.update_time = update_time if data is not None else None

    def to_dict(self):
        return copy.deepcopy(self._data) if self._data is not None else None


class FakeDocumentRef:
    def __init__(self, collection, doc_id):
        self.collection = collection
        self.id = doc_id

    def get(self):
        self.collection.db.calls.append(("get", self.collection.name, self.id))
        if self.collection.db.read_error is not None:
            raise self.collection.db.read_error
        return FakeSnapshot(self.id, self.collection.docs.get(self.id), self.collection.times.get(self.id))


class FakeQuery:
    def __init__(self, collection, field_filter):
        self.collection = collection
        self.filter = field_filter

    def stream(self):
        assert self.filter.op_string == "=="
        for doc_id, data in list(self.collection.docs.items()):
            if data.get(self.filter.field_path) == self.filter.value:
                yield FakeSnapshot(doc_id, data, self.collection.times[doc_id])


class FakeCollection:
    def __init__(self, db, name):
        self.db = db
        self.name = name
        self.docs = {}
        self.times = {}

    def document(self, doc_id):
        return FakeDocumentRef(self, doc_id)

    def stream(self):
        self.db.calls.append(("stream", self.name))
        if self.db.read_error is not None:
            raise self.db.read_error
        for doc_id, data in list(self.docs.items()):
            yield FakeSnapshot(doc_id, data, self.times[doc_id])

    def where(self, filter=None):
        return FakeQuery(self, filter)


class FakeBatch:
    def __init__(self, db):
        self.db = db
        self.ops = []

    def update(self, ref, fields, option=None):
        self.ops.append(("update", ref, copy.deepcopy(fields), option))

    def create(self, ref, data):
        self.ops.append(("create", ref, copy.deepcopy(data), None))

    def commit(self, retry=None, timeout=None):
        self.db.commits.append({"retry": retry, "timeout": timeout, "ops": [(o[0], o[1].collection.name, o[1].id)
                                                                             for o in self.ops]})
        if self.db.before_commit:
            self.db.before_commit()
        if self.db.commit_error is not None:
            raise self.db.commit_error
        for kind, ref, data, option in self.ops:       # validate everything first: the batch is atomic
            current = ref.collection.docs.get(ref.id)
            if kind == "update":
                if current is None:
                    raise google_exceptions.NotFound("missing")
                if option is None or option.last_update_time != ref.collection.times[ref.id]:
                    raise google_exceptions.FailedPrecondition("stale")
            elif current is not None:
                raise google_exceptions.Conflict("exists")
        for kind, ref, data, option in self.ops:
            self.db.clock += 1
            resolved = {k: (timestamp(self.db.clock) if v is SERVER_TIMESTAMP else v) for k, v in data.items()}
            if kind == "update":
                ref.collection.docs[ref.id].update(resolved)
            else:
                ref.collection.docs[ref.id] = resolved
            ref.collection.times[ref.id] = timestamp(self.db.clock)
        return []


class FakeFirestore:
    def __init__(self):
        self.collections = {}
        self.calls = []
        self.commits = []
        self.clock = 0
        self.read_error = None
        self.commit_error = None
        self.before_commit = None

    def collection(self, name):
        if name not in (repo.PROGRAMS_COLLECTION, service.AUDIT_COLLECTION):
            raise AssertionError(f"unexpected collection {name}")
        return self.collections.setdefault(name, FakeCollection(self, name))

    def batch(self):
        return FakeBatch(self)

    def write_option(self, last_update_time=None):
        return SimpleNamespace(last_update_time=last_update_time)

    # helpers
    def put(self, doc_id, data):
        self.clock += 1
        programs = self.collection(repo.PROGRAMS_COLLECTION)
        programs.docs[doc_id] = data
        programs.times[doc_id] = timestamp(self.clock)

    def doc(self, doc_id):
        return copy.deepcopy(self.collection(repo.PROGRAMS_COLLECTION).docs[doc_id])

    def audit(self):
        return list(self.collection(service.AUDIT_COLLECTION).docs.values())


def seed(db):
    alpha = program_doc(ALPHA, alternative_pathway_ids=[BRAVO], **metadata("A52", "MIIT"),
                        eligibility=reviewed_eligibility("A52"), legacy_untouched={"keep": [1, 2]})
    for name in ("created_at", "updated_at", "updated_by", "version"):
        alpha.pop(name)
    db.put(ALPHA, alpha)
    db.put(BRAVO, program_doc(BRAVO, title="Diploma in Bravo", level="Diploma", alternative_pathway_ids=[ALPHA],
                              **metadata("U50", "MIDI"), eligibility=reviewed_eligibility("U50")))
    db.put(CHARLIE, program_doc(CHARLIE, title="Diploma in Charlie", level="Diploma", status="archived",
                                alternative_pathway_ids=[ALPHA]))
    db.put(DELTA, program_doc(DELTA, title="Diploma in Delta", level="Diploma", status="archived",
                              alternative_pathway_ids=[], **metadata("A01", "MIIT", ("2027-JUL",)),
                              eligibility=reviewed_eligibility("A01")))
    db.put(BROKEN, program_doc(BROKEN, status=None, alternative_pathway_ids=[]))


class AdminProgrammesTestCase(unittest.TestCase):
    writes = True

    def setUp(self):
        self.db = FakeFirestore()
        seed(self.db)
        self.patch("services.program_repository._get_db", return_value=self.db)
        self.patch("core.auth.firebase_auth.verify_id_token", side_effect=fake_verify_id_token)
        self.patch("core.auth._ensure_firebase_app")
        self.patch("core.auth.verify_current_admin", return_value=None)  # M5-2: current admin status
        self.patch("routes.admin_programs.programme_writes_enabled", return_value=self.writes)
        self.patch("routes.admin_programs._emulator_ready", return_value=True)
        app = FastAPI()
        app.include_router(admin_routes.router, prefix=BASE)
        app.include_router(admin_routes.write_router, prefix=BASE)
        app.include_router(public_routes.router, prefix="/api/programs")
        self.client = TestClient(app)
        for name in ("services.program_repository", "services.program_admin_service", "auth"):
            logging.getLogger(name).setLevel(logging.CRITICAL)
            self.addCleanup(logging.getLogger(name).setLevel, logging.NOTSET)

    def patch(self, target, **kwargs):
        patcher = mock.patch(target, **kwargs)
        mocked = patcher.start()
        self.addCleanup(patcher.stop)
        return mocked

    def detail(self, program_id=ALPHA):
        response = self.client.get(f"{BASE}/{program_id}", headers=ADMIN)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def write(self, method, program_id, action, body=None, version=None, reason=REASON, headers=ADMIN):
        payload = {"expected_version": version or self.detail(program_id)["version"], "reason": reason,
                   **(body or {})}
        return getattr(self.client, method)(f"{BASE}/{program_id}/{action}", json=payload, headers=headers)

    def assert_error(self, response, status_code, code):
        self.assertEqual(response.status_code, status_code, response.text)
        self.assertEqual(response.json()["detail"]["code"], code)
        return response.json()["detail"]

    def assert_nothing_written(self, before_docs, before_audit=0):
        self.assertEqual(self.db.collection(repo.PROGRAMS_COLLECTION).docs, before_docs)
        self.assertEqual(len(self.db.audit()), before_audit)

    def snapshot_docs(self):
        return copy.deepcopy(self.db.collection(repo.PROGRAMS_COLLECTION).docs)


# --------------------------------------------------------------------------------------------- authorisation
class AuthorisationTests(AdminProgrammesTestCase):
    READS = [("get", BASE), ("get", f"{BASE}/reference-data"), ("get", f"{BASE}/{ALPHA}"),
             ("get", f"{BASE}/{ALPHA}/audit")]
    WRITES = [("patch", f"{BASE}/{ALPHA}/details"), ("put", f"{BASE}/{ALPHA}/resources"),
              ("put", f"{BASE}/{ALPHA}/intakes"), ("put", f"{BASE}/{ALPHA}/eligibility"),
              ("post", f"{BASE}/{ALPHA}/eligibility/check"), ("post", f"{BASE}/{ALPHA}/archive"),
              ("post", f"{BASE}/{ALPHA}/reactivate")]

    def test_every_route_requires_an_admin_token_before_firestore(self):
        cases = ((None, 401), (bearer("student-token"), 403), (bearer("string-admin-token"), 403),
                 (bearer("false-admin-token"), 403), (bearer("expired-token"), 401))
        for method, path in self.READS + self.WRITES:
            for headers, expected in cases:
                with self.subTest(method=method, path=path, headers=headers):
                    self.db.calls.clear()
                    kwargs = {"headers": headers} if headers else {}
                    if method != "get":
                        kwargs["json"] = {"expected_version": "x", "reason": REASON}
                    response = getattr(self.client, method)(path, **kwargs)
                    self.assertEqual(response.status_code, expected, response.text)
                    self.assertEqual(self.db.calls, [], "Firestore was reached before authorisation")
        self.assertEqual(self.db.commits, [])

    def test_no_delete_or_create_programme_route_exists(self):
        for method in ("delete", "post", "put"):
            with self.subTest(method=method):
                self.assertEqual(getattr(self.client, method)(f"{BASE}/{ALPHA}", headers=ADMIN).status_code, 405)
        self.assertIn(self.client.post(BASE, headers=ADMIN, json={}).status_code, (404, 405))
        self.assertEqual(self.db.commits, [])


class WritesDisabledOutsideEmulatorTests(AdminProgrammesTestCase):
    writes = False

    def test_write_routes_answer_404_before_authentication_and_reads_report_it(self):
        for method, path in AuthorisationTests.WRITES:
            with self.subTest(path=path):
                response = getattr(self.client, method)(path, json={"expected_version": "x", "reason": REASON})
                self.assertEqual(response.status_code, 404)
        self.assertFalse(self.client.get(BASE, headers=ADMIN).json()["writes_enabled"])
        self.assertFalse(self.detail()["writes_enabled"])
        self.assertEqual(self.db.commits, [])

    def test_write_routes_answer_503_when_the_emulator_is_not_ready(self):
        with mock.patch("routes.admin_programs.programme_writes_enabled", return_value=True), \
                mock.patch("routes.admin_programs._emulator_ready", return_value=False):
            response = self.client.post(f"{BASE}/{ALPHA}/archive", json={"expected_version": "x", "reason": REASON},
                                        headers=ADMIN)
        self.assert_error(response, 503, service.PROGRAM_SERVICE_UNAVAILABLE)
        self.assertEqual(self.db.commits, [])

    def test_main_mounts_the_write_routes_only_in_emulator_mode(self):
        def paths(env):
            sys.modules.pop("main", None)
            try:
                with firebase_env(env), mock.patch("core.firebase.initialize_firebase", return_value=None), \
                        mock.patch("routes.admin_programs.programme_writes_enabled", new=REAL_WRITES_ENABLED), \
                        contextlib.redirect_stdout(io.StringIO()):
                    main = importlib.import_module("main")
                return {path: set(ops) for path, ops in main.app.openapi()["paths"].items() if path.startswith(BASE)}
            finally:
                sys.modules.pop("main", None)

        reads = {BASE: {"get"}, f"{BASE}/reference-data": {"get"}, f"{BASE}/{{program_id}}": {"get"},
                 f"{BASE}/{{program_id}}/audit": {"get"}}
        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"}, {"ROUTE2UNIKL_FIREBASE_MODE": "staging"}):
            with self.subTest(env=env):
                self.assertEqual(paths(env), reads)
        mounted = paths(VALID_EMULATOR_ENV)
        self.assertEqual(mounted[f"{BASE}/{{program_id}}/details"], {"patch"})
        self.assertEqual(mounted[f"{BASE}/{{program_id}}/archive"], {"post"})
        self.assertEqual(mounted[f"{BASE}/{{program_id}}"], {"get"})
        self.assertNotIn("delete", set().union(*mounted.values()))


# --------------------------------------------------------------------------------------------- reads
class ReadTests(AdminProgrammesTestCase):
    def test_list_includes_archived_programmes_counts_and_invalid_ids(self):
        body = self.client.get(BASE, headers=ADMIN).json()
        # ordered by title: "Diploma in Bravo/Charlie/Delta", then "Foundation in Alpha"
        self.assertEqual([i["program_id"] for i in body["items"]], [BRAVO, CHARLIE, DELTA, ALPHA])
        self.assertEqual(body["counts"]["total"], 5)
        self.assertEqual((body["counts"]["active"], body["counts"]["archived"], body["counts"]["invalid"]), (2, 2, 1))
        self.assertEqual(body["invalid_ids"], [BROKEN])
        self.assertEqual(body["counts"]["rule_states"]["RULES_PROVISIONAL"], 2)
        self.assertEqual(body["counts"]["rule_states"]["RULES_INCOMPLETE"], 1)
        self.assertEqual(body["counts"]["rule_states"]["RULES_UNVERIFIED"], 1)
        alpha = next(i for i in body["items"] if i["program_id"] == ALPHA)
        self.assertEqual((alpha["programme_code"], alpha["institute"], alpha["resource_count"], alpha["rule_state"]),
                         ("A52", "MIIT", 1, "RULES_PROVISIONAL"))
        self.assertTrue(body["writes_enabled"])
        self.assertNotIn("eligibility", alpha)

    def test_filters(self):
        def ids(query):
            return [i["program_id"] for i in self.client.get(f"{BASE}{query}", headers=ADMIN).json()["items"]]
        self.assertEqual(ids("?search=a52"), [ALPHA])
        self.assertEqual(ids("?search=  CHARLIE "), [CHARLIE])
        self.assertEqual(ids("?level=Diploma"), [BRAVO, CHARLIE, DELTA])
        self.assertEqual(ids("?status=archived"), [CHARLIE, DELTA])
        self.assertEqual(ids("?institute=MIDI"), [BRAVO])
        self.assertEqual(ids("?rule_state=RULES_INCOMPLETE"), [BRAVO])
        self.assertEqual(ids("?status=active&level=Foundation"), [ALPHA])
        for bad in ("?level=Degree", "?status=deleted", "?rule_state=VERIFIED", f"?search={'x' * 101}"):
            with self.subTest(bad=bad):
                self.assertEqual(self.client.get(f"{BASE}{bad}", headers=ADMIN).status_code, 422)

    def test_detail_has_eligibility_rules_relationships_and_actions(self):
        body = self.detail()
        self.assertEqual(body["program"]["program_id"], ALPHA)
        self.assertNotIn("eligibility", body["program"])
        self.assertNotIn("legacy_untouched", body["program"])
        self.assertEqual(body["eligibility"], reviewed_eligibility("A52"))
        self.assertEqual((body["rules"]["state"], body["rules"]["revision"], body["rules"]["errors"]),
                         ("RULES_PROVISIONAL", 1, []))
        self.assertEqual(body["alternatives"], [{"program_id": BRAVO, "title": "Diploma in Bravo", "status": "active"}])
        self.assertEqual([p["program_id"] for p in body["referenced_by"]], [BRAVO, CHARLIE])
        self.assertTrue(body["actions"]["archive"]["allowed"])
        self.assertFalse(body["actions"]["reactivate"]["allowed"])
        self.assertEqual(body["intake_tokens"], ["2027-JAN-FEB", "2027-JUL", "2027-OCT"])
        self.assertTrue(body["version"].endswith("Z"))

    def test_archived_programme_reactivation_blockers_are_explained(self):
        charlie = self.detail(CHARLIE)
        self.assertEqual(charlie["rules"]["state"], "RULES_UNVERIFIED")
        reasons = " ".join(charlie["actions"]["reactivate"]["reasons"])
        for text in ("structured eligibility object is required", "programme code", "institute", "intake"):
            self.assertIn(text, reasons)
        self.assertTrue(self.detail(DELTA)["actions"]["reactivate"]["allowed"])

    def test_missing_invalid_and_malformed_ids(self):
        self.assert_error(self.client.get(f"{BASE}/unikl_none", headers=ADMIN), 404, service.PROGRAM_NOT_FOUND)
        detail = self.assert_error(self.client.get(f"{BASE}/{BROKEN}", headers=ADMIN), 409, service.PROGRAM_INVALID)
        self.assertEqual(detail["reasons"], ["status must be 'active' or 'archived'"])
        self.assertEqual(self.client.get(f"{BASE}/Bad-ID", headers=ADMIN).status_code, 422)

    def test_firestore_failure_is_503_without_details(self):
        self.db.read_error = google_exceptions.ServiceUnavailable(f"down {SECRET}")
        for path in (BASE, f"{BASE}/{ALPHA}"):
            with self.subTest(path=path):
                response = self.client.get(path, headers=ADMIN)
                self.assert_error(response, 503, service.PROGRAM_SERVICE_UNAVAILABLE)
                self.assertNotIn(SECRET, response.text)

    def test_reference_data(self):
        body = self.client.get(f"{BASE}/reference-data", headers=ADMIN).json()
        self.assertEqual(body["intake_tokens"], ["2027-JAN-FEB", "2027-JUL", "2027-OCT"])
        self.assertNotIn("verified", body["editable_verification_statuses"])
        self.assertIn({"id": "BAHASA_MELAYU", "name": "Bahasa Melayu"}, body["subjects"])
        self.assertEqual(len(body["subjects"]), 95)


# --------------------------------------------------------------------------------------------- shared write rules
class WriteSafeguardTests(AdminProgrammesTestCase):
    def test_details_update_changes_only_the_named_fields_and_is_audited(self):
        before = self.db.doc(ALPHA)
        version = self.detail()["version"]
        response = self.write("patch", ALPHA, "details", {"short_description": "  New description.  "},
                              version=version)
        self.assertEqual(response.status_code, 200, response.text)
        after = self.db.doc(ALPHA)
        self.assertEqual(after["short_description"], "New description.")
        self.assertNotIn("updated_by", after, "no administrator uid on the publicly readable document")
        self.assertIsInstance(after["updated_at"], datetime.datetime)
        changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
        self.assertEqual(changed, {"short_description", "updated_at"})
        self.assertEqual(after["legacy_untouched"], {"keep": [1, 2]})
        [audit] = self.db.audit()
        self.assertEqual(audit["operationId"], response.json()["operation_id"])
        self.assertEqual((audit["programId"], audit["operation"], audit["actorUid"], audit["reason"]),
                         (ALPHA, "update_details", ADMIN_UID, REASON))
        self.assertEqual(audit["changedFields"], ["short_description"])
        self.assertEqual(audit["before"], {"short_description": before["short_description"]})
        self.assertEqual(audit["after"], {"short_description": "New description."})
        self.assertEqual(audit["previousVersion"], version)
        self.assertEqual((audit["statusBefore"], audit["statusAfter"]), ("active", "active"))
        commit = self.db.commits[-1]
        self.assertEqual((commit["retry"], commit["timeout"]), (None, service.WRITE_TIMEOUT_SECONDS))
        self.assertEqual(commit["ops"], [("update", "programs", ALPHA), ("create", "programme_audit",
                                                                         audit["operationId"])])
        self.assertEqual(response.json()["program"]["program"]["short_description"], "New description.")
        self.assertNotIn(ADMIN_UID, json.dumps(response.json()), "no administrator uid in responses")

    def test_identity_and_legacy_criteria_fields_cannot_be_edited(self):
        before = self.snapshot_docs()
        for field, value in (("title", "X"), ("min_spm_credits", 1), ("min_math_grade", "A"), ("level", "Diploma"),
                             ("requires_science", False), ("programme_code", "A01"), ("status", "archived"),
                             ("alternative_pathway_ids", []), ("major_category", "X"), ("program_id", "x")):
            with self.subTest(field=field):
                response = self.write("patch", ALPHA, "details", {field: value})
                self.assertEqual(response.status_code, 422, response.text)
        self.assert_nothing_written(before)

    def test_stale_version_is_refused_and_nothing_written(self):
        before = self.snapshot_docs()
        old_version = self.detail()["version"]
        self.db.put(ALPHA, self.db.doc(ALPHA))      # someone else saved meanwhile
        before = self.snapshot_docs()
        response = self.write("patch", ALPHA, "details", {"campuses": "UniKL X"}, version=old_version)
        self.assert_error(response, 409, service.PROGRAM_CHANGED)
        self.assert_nothing_written(before)

    def test_concurrent_change_between_read_and_commit_fails_the_precondition(self):
        version = self.detail()["version"]
        self.db.before_commit = lambda: self.db.put(ALPHA, self.db.doc(ALPHA))
        response = self.write("patch", ALPHA, "details", {"campuses": "UniKL X"}, version=version)
        self.assert_error(response, 409, service.PROGRAM_CHANGED)
        self.assertEqual(self.db.doc(ALPHA)["campuses"], "UniKL TEST")
        self.assertEqual(self.db.audit(), [])

    def test_unknown_commit_outcome(self):
        self.db.commit_error = google_exceptions.DeadlineExceeded(f"timeout {SECRET}")
        response = self.write("patch", ALPHA, "details", {"campuses": "UniKL X"})
        self.assert_error(response, 503, service.WRITE_OUTCOME_UNKNOWN)
        self.assertNotIn(SECRET, response.text)

    def test_reason_is_required(self):
        before = self.snapshot_docs()
        for reason in ("", "too short", " " * 20, "x" * 501):
            with self.subTest(reason=len(reason)):
                response = self.write("patch", ALPHA, "details", {"campuses": "UniKL X"}, reason=reason)
                self.assertEqual(response.status_code, 422, response.text)
        self.assert_nothing_written(before)

    def test_no_change_is_reported(self):
        response = self.write("patch", ALPHA, "details", {"campuses": "UniKL TEST"})
        self.assert_error(response, 409, service.NO_CHANGES)
        self.assertEqual(self.db.commits, [])

    def test_detail_field_validation(self):
        before = self.snapshot_docs()
        for body in ({"link": "http://example.test/x"}, {"link": "https://exa mple.test"}, {"campuses": "   "},
                     {"knowledge_context": "x" * 5001}, {}):
            with self.subTest(body=body):
                self.assertEqual(self.write("patch", ALPHA, "details", body).status_code, 422)
        self.assert_nothing_written(before)

    def test_invalid_stored_document_cannot_be_changed(self):
        response = self.client.patch(f"{BASE}/{BROKEN}/details", headers=ADMIN,
                                     json={"expected_version": "x", "reason": REASON, "campuses": "Y"})
        self.assertIn(response.json()["detail"]["code"], (service.PROGRAM_CHANGED, service.PROGRAM_INVALID))
        self.assertEqual(self.db.commits, [])

    def test_public_api_reflects_changes(self):
        self.write("patch", ALPHA, "details", {"short_description": "Public text."})
        self.assertEqual(self.client.get(f"/api/programs/{ALPHA}").json()["short_description"], "Public text.")
        self.assertNotIn("updated_by", self.client.get(f"/api/programs/{ALPHA}").json())


# --------------------------------------------------------------------------------------------- resources, intakes
class ResourceAndIntakeTests(AdminProgrammesTestCase):
    RESOURCE = {"title": "Algebra basics", "platform": "Khan Academy", "subject": "Mathematics",
                "link": "https://example.test/algebra"}

    def test_resources_are_replaced_in_order(self):
        resources = [self.RESOURCE, {**self.RESOURCE, "title": "Second", "link": "https://example.test/two"}]
        response = self.write("put", ALPHA, "resources", {"resources": resources})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.db.doc(ALPHA)["preparatory_guideline"], resources)
        self.assertEqual(self.db.audit()[0]["changedFields"], ["preparatory_guideline"])
        self.assertEqual(self.write("put", ALPHA, "resources", {"resources": []}).status_code, 200)
        self.assertEqual(self.db.doc(ALPHA)["preparatory_guideline"], [])

    def test_invalid_resources_are_refused(self):
        before = self.snapshot_docs()
        cases = ([{**self.RESOURCE, "link": "http://example.test"}], [{**self.RESOURCE, "title": " "}],
                 [self.RESOURCE, self.RESOURCE], [{**self.RESOURCE, "url": "https://x.test"}],
                 [{k: v for k, v in self.RESOURCE.items() if k != "subject"}],
                 [{**self.RESOURCE, "link": f"https://example.test/{i}"} for i in range(31)])
        for resources in cases:
            with self.subTest(resources=str(resources)[:60]):
                self.assertEqual(self.write("put", ALPHA, "resources", {"resources": resources}).status_code, 422)
        self.assert_nothing_written(before)

    def test_intakes_are_ordered_and_carry_their_source(self):
        body = {"application_intakes": ["2027-OCT", "2027-JAN-FEB"], "source_document": "UniKL intake notice",
                "source_as_at": "2026-12-01"}
        self.assertEqual(self.write("put", ALPHA, "intakes", body).status_code, 200)
        doc = self.db.doc(ALPHA)
        self.assertEqual(doc["application_intakes"], ["2027-JAN-FEB", "2027-OCT"])
        self.assertEqual((doc["source_document"], doc["source_as_at"]), ("UniKL intake notice", "2026-12-01"))
        audit = self.db.audit()[0]
        self.assertEqual(audit["before"]["application_intakes"], ["2027-JAN-FEB", "2027-JUL"])
        self.assertEqual(audit["before"]["source_document"], "UniKL List of Programmes Offered for Year 2027")
        warnings = self.detail()["warnings"]
        self.assertTrue(any("October 2027" in w for w in warnings), warnings)
        self.assertEqual(service.intake_label("2027-JAN-FEB"), "January/February 2027")
        self.assertEqual(service.intake_label("intake_a"), "intake_a")

    def test_invalid_intakes_are_refused(self):
        before = self.snapshot_docs()
        good = {"application_intakes": ["2027-JUL"], "source_document": "Source", "source_as_at": "2026-11-26"}
        for change in ({"application_intakes": ["2027-MAR"]}, {"application_intakes": ["2027-JUL", "2027-JUL"]},
                       {"application_intakes": []}, {"source_document": " "}, {"source_as_at": "26/11/2026"},
                       {"source_as_at": "2999-01-01"}, {"source_as_at": "2026-02-30"}):
            with self.subTest(change=change):
                self.assertEqual(self.write("put", ALPHA, "intakes", {**good, **change}).status_code, 422)
        self.assert_nothing_written(before)


# --------------------------------------------------------------------------------------------- eligibility
class EligibilityTests(AdminProgrammesTestCase):
    def proposal(self, program_id=ALPHA):
        return copy.deepcopy(self.detail(program_id)["eligibility"])

    def save(self, eligibility, program_id=ALPHA, **extra):
        return self.write("put", program_id, "eligibility", {"eligibility": eligibility, **extra})

    def test_valid_edit_increments_the_revision_and_is_audited(self):
        proposal = self.proposal()
        proposal["notes"] = "Admin note."
        response = self.save(proposal)
        self.assertEqual(response.status_code, 200, response.text)
        stored = self.db.doc(ALPHA)["eligibility"]
        self.assertEqual((stored["revision"], stored["notes"]), (2, "Admin note."))
        audit = self.db.audit()[0]
        self.assertEqual((audit["ruleStateBefore"], audit["ruleStateAfter"]), ("RULES_PROVISIONAL", "RULES_PROVISIONAL"))
        self.assertEqual(audit["before"]["eligibility"]["revision"], 1)
        self.assertEqual(response.json()["program"]["rules"]["revision"], 2)

    def test_stale_revision_is_refused(self):
        proposal = self.proposal()
        proposal["notes"] = "x"
        proposal["revision"] = 0
        self.assert_error(self.save(proposal), 409, service.PROGRAM_CHANGED)
        self.assertEqual(self.db.commits, [])

    def test_schema_and_storage_errors_are_reported_with_paths(self):
        before = self.snapshot_docs()
        proposal = self.proposal()
        proposal["pathways"][0]["requirements"].append({"id": "BAD", "subjects": ["NOT_A_SUBJECT"], "min_grade": "C",
                                                        "count": 1, "exclusive": False})
        detail = self.assert_error(self.save(proposal), 422, service.VALIDATION_FAILED)
        self.assertTrue(any("NOT_A_SUBJECT" in r for r in detail["reasons"]), detail["reasons"])

        nested = self.proposal()
        group = {"id": "G1", "subjects": ["SAINS"], "min_grade": "C", "count": 1, "exclusive": False}
        nested["pathways"][0]["requirements"].append(
            {"id": "ANY", "any_of": [[group], [{**group, "id": "G2", "subjects": ["FIZIK"]}]]})
        detail = self.assert_error(self.save(nested), 422, service.VALIDATION_FAILED)
        self.assertTrue(any("nested arrays" in r for r in detail["reasons"]), detail["reasons"])
        self.assert_nothing_written(before)

    def test_verified_and_confirmed_cannot_be_introduced(self):
        before = self.snapshot_docs()
        verified = self.proposal()
        verified["verification"]["status"] = "verified"
        detail = self.assert_error(self.save(verified), 409, service.OPERATION_BLOCKED)
        self.assertIn("verified", detail["reasons"][0])
        confirmed = self.proposal()
        confirmed["applicability"]["status"] = "confirmed"
        detail = self.assert_error(self.save(confirmed), 409, service.OPERATION_BLOCKED)
        self.assertIn("confirmed", detail["reasons"][0])
        self.assert_nothing_written(before)

    def test_existing_sources_and_interpretations_are_preserved(self):
        before = self.snapshot_docs()
        changed_source = self.proposal()
        changed_source["sources"][0]["title"] = "Rewritten title"
        self.assert_error(self.save(changed_source), 409, service.OPERATION_BLOCKED)
        changed_interpretation = self.proposal()
        changed_interpretation["interpretations"][0]["text"] = "Rewritten"
        self.assert_error(self.save(changed_interpretation), 409, service.OPERATION_BLOCKED)
        self.assert_nothing_written(before)
        added = self.proposal()
        added["sources"].append({"id": "NEW-SRC", "kind": "secondary", "title": "Additional reference"})
        self.assertEqual(self.save(added).status_code, 200)

    def test_moving_to_a_positive_claim_state_must_be_acknowledged(self):
        proposal = self.proposal(BRAVO)
        proposal.pop("unresolved")
        proposal["verification"]["status"] = "provisional"
        before = self.snapshot_docs()
        detail = self.assert_error(self.save(proposal, BRAVO), 409, service.OPERATION_BLOCKED)
        self.assertIn("acknowledged", detail["reasons"][0])
        self.assert_nothing_written(before)
        response = self.save(proposal, BRAVO, acknowledge_positive_claim=True)
        self.assertEqual(response.status_code, 200, response.text)
        audit = self.db.audit()[0]
        self.assertEqual((audit["ruleStateBefore"], audit["ruleStateAfter"]), ("RULES_INCOMPLETE", "RULES_PROVISIONAL"))

    def test_check_endpoint_reports_without_writing(self):
        proposal = self.proposal(BRAVO)
        proposal.pop("unresolved")
        proposal["verification"]["status"] = "provisional"
        response = self.client.post(f"{BASE}/{BRAVO}/eligibility/check", headers=ADMIN,
                                    json={"eligibility": proposal})
        body = response.json()
        self.assertEqual((body["valid"], body["code"], body["rule_state_before"], body["rule_state_after"],
                          body["revision_after"]), (False, "OPERATION_BLOCKED", "RULES_INCOMPLETE",
                                                    "RULES_PROVISIONAL", 2))
        invalid = self.client.post(f"{BASE}/{BRAVO}/eligibility/check", headers=ADMIN,
                                   json={"eligibility": {"schema_version": 9}}).json()
        self.assertEqual((invalid["valid"], invalid["code"]), (False, "VALIDATION_FAILED"))
        same = self.client.post(f"{BASE}/{BRAVO}/eligibility/check", headers=ADMIN,
                                json={"eligibility": self.proposal(BRAVO)}).json()
        self.assertEqual(same["code"], "NO_CHANGES")
        self.assertEqual(self.db.commits, [])

    def test_live_public_output_never_contains_eligibility(self):
        proposal = self.proposal()
        proposal["notes"] = "Admin note."
        self.save(proposal)
        self.assertNotIn("eligibility", self.client.get(f"/api/programs/{ALPHA}").json())


# --------------------------------------------------------------------------------------------- archive / reactivate
class StatusTests(AdminProgrammesTestCase):
    def test_archive_changes_only_the_status_and_hides_the_programme_publicly(self):
        before = self.db.doc(ALPHA)
        response = self.write("post", ALPHA, "archive")
        self.assertEqual(response.status_code, 200, response.text)
        after = self.db.doc(ALPHA)
        self.assertEqual(after["status"], "archived")
        self.assertEqual({k for k in after if before.get(k) != after.get(k)}, {"status", "updated_at"})
        self.assertIn(ALPHA, self.db.collection("programs").docs, "archived, never deleted")
        self.assertEqual(self.client.get(f"/api/programs/{ALPHA}").status_code, 404)
        audit = self.db.audit()[0]
        self.assertEqual((audit["statusBefore"], audit["statusAfter"]), ("active", "archived"))
        self.assert_error(self.write("post", ALPHA, "archive"), 409, service.OPERATION_BLOCKED)

    def test_reactivation_is_guarded(self):
        before = self.snapshot_docs()
        detail = self.assert_error(self.write("post", CHARLIE, "reactivate"), 409, service.OPERATION_BLOCKED)
        self.assertTrue(any("structured eligibility" in r for r in detail["reasons"]))
        self.assert_error(self.write("post", ALPHA, "reactivate"), 409, service.OPERATION_BLOCKED)
        self.assert_nothing_written(before)
        self.assertEqual(self.write("post", DELTA, "reactivate").status_code, 200)
        self.assertEqual(self.db.doc(DELTA)["status"], "active")
        self.assertEqual(self.client.get(f"/api/programs/{DELTA}").status_code, 200)

    def test_audit_history_is_newest_first(self):
        self.write("post", ALPHA, "archive", reason="First synthetic change")
        self.write("post", ALPHA, "reactivate", reason="Second synthetic change")
        entries = self.client.get(f"{BASE}/{ALPHA}/audit", headers=ADMIN).json()["entries"]
        self.assertEqual([e["operation"] for e in entries], ["reactivate", "archive"])
        self.assertEqual(entries[0]["reason"], "Second synthetic change")
        self.assertIs(entries[0]["by_you"], True)
        self.assertNotIn("actor_uid", entries[0])
        self.assertEqual(self.db.audit()[0]["actorUid"], ADMIN_UID, "the stored record keeps the actor")
        self.assertEqual(self.client.get(f"{BASE}/{BRAVO}/audit", headers=ADMIN).json()["entries"], [])


class ServiceSourceTests(unittest.TestCase):
    def test_the_service_has_no_set_or_delete_call(self):
        source = (BACKEND_DIR / "services" / "program_admin_service.py").read_text(encoding="utf-8")
        for forbidden in (".set(", ".delete(", ".add(", "recursive_delete"):
            self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
