# backend/tests/test_catalogue_executor.py
"""
Milestone M4-3D4C.1: the emulator-only migration EXECUTOR (scripts/execute_catalogue_2027_emulator.py).

Run from the backend directory:
    python -m unittest discover -s tests -t . -v

Safety: offline only. Every database is an in-memory fake (only collection('programs'), stream(), document(), batch()
with update()/commit() and write_option()); fakes have no set, create or delete. The SDK-compatibility tests build a
REAL google-cloud-firestore WriteBatch on an offline client with anonymous credentials and intercept the commit RPC,
so nothing is sent anywhere. core.firebase.initialize_firebase is patched to fail, environment variables are replaced
per test, backups go to temporary directories outside the repository, and the isolation guards are active.

Most tests use a SYNTHETIC approval (the approved plan rebuilt from the committed sources with synthetic baseline
update times). The real approval constants are checked separately against the committed sources and documentation,
and the real saved evidence file is validated when it is present on this machine. Fake-client tests do not prove the
emulator's atomicity; that is verified only by the separately approved M4-3D4C.2 run.
"""
import ast
import copy
import datetime
import hashlib
import importlib.util
import io
import itertools
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import MappingProxyType
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from google.api_core import exceptions as api_exceptions  # noqa: E402
from google.api_core.datetime_helpers import DatetimeWithNanoseconds  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from scripts import execute_catalogue_2027_emulator as ex  # noqa: E402
from scripts import import_programs_emulator as importer  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402

EXECUTOR_PATH = BACKEND_DIR / "scripts" / "execute_catalogue_2027_emulator.py"
EVIDENCE_PLAN = BACKEND_DIR.parent.parent / "migration-evidence" / "M4-3D4B" / "m4-3d4b_emulator_plan.json"
EMULATOR_ENV = {"ROUTE2UNIKL_FIREBASE_MODE": "emulator", "ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-route2unikl",
                "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099", "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"}
UTC = datetime.timezone.utc
BASE_TIME = DatetimeWithNanoseconds(2026, 12, 1, 0, 0, 0, 123456, tzinfo=UTC)
COMMIT_TIME = DatetimeWithNanoseconds(2026, 12, 3, 8, 0, 0, 654321, tzinfo=UTC)
SOURCES = ex.load_sources()
M101 = ex.M101_ID
SCIENCE_ARTS = "unikl_msi_foundation_science_arts"
TEMP_ROOT = tempfile.gettempdir()   # resolved at import, while the real environment is intact


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def plan_bytes(document) -> bytes:
    return (json.dumps(document, indent=2, ensure_ascii=True) + "\n").encode("ascii")


def test_only_approval(sources=None, update_times=None):
    """A TEST-ONLY binding to the current committed sources (no plan is approved in the executor itself)."""
    sources = sources or SOURCES
    return ex.ApprovedPlan(
        plan_fingerprint="0" * 64, plan_file_sha256="0" * 64,
        reviewed_fingerprint=planner.fingerprint(sources.reviewed), manifest_fingerprint=planner.fingerprint(sources.manifest),
        baseline_content_fingerprint=ex.REJECTED_PLAN.baseline_content_fingerprint,
        baseline_version_fingerprint="0" * 64, operation_set_fingerprint="0" * 64,
        planner_version=planner.PLANNER_VERSION, source_checkpoint="test-only",
        update_times=update_times or ex.BASELINE_UPDATE_TIMES)


def bound(partial, sources=None):
    """Complete a test-only approval from the plan rebuilt with it: (approval, raw plan file, plan document)."""
    _, document, _ = ex.rebuild_approved_plan(sources or SOURCES, partial)
    raw = plan_bytes(document)
    return partial._replace(plan_fingerprint=document["plan_fingerprint"], plan_file_sha256=sha256(raw),
                            baseline_version_fingerprint=document["snapshot"]["before"]["version_fingerprint"],
                            operation_set_fingerprint=document["execution_preconditions"]["operation_set_fingerprint"]), \
        raw, document


def synthetic_approval(update_text=BASE_TIME.isoformat()):
    """(approval, raw plan file, plan document) for synthetic baseline update times."""
    partial = test_only_approval(update_times=MappingProxyType({doc_id: update_text for doc_id in ex.BASELINE_UPDATE_TIMES}))
    _, document, _ = ex.rebuild_approved_plan(SOURCES, partial)
    raw = plan_bytes(document)
    approval = partial._replace(plan_fingerprint=document["plan_fingerprint"], plan_file_sha256=sha256(raw),
                                baseline_version_fingerprint=document["snapshot"]["before"]["version_fingerprint"],
                                operation_set_fingerprint=document["execution_preconditions"]["operation_set_fingerprint"])
    return approval, raw, document


APPROVAL, RAW, DOCUMENT = synthetic_approval()


def tampered(change):
    """A modified plan whose OWN fingerprints are recomputed, approved by a matching (forged) approval."""
    document = copy.deepcopy(DOCUMENT)
    change(document)
    document["plan_fingerprint"] = planner.fingerprint({k: v for k, v in document.items() if k != "plan_fingerprint"})
    raw = plan_bytes(document)
    return raw, APPROVAL._replace(plan_file_sha256=sha256(raw), plan_fingerprint=document["plan_fingerprint"])


def baseline_docs():
    return {record["program_id"]: {**copy.deepcopy(record), "status": "active"} for record in SOURCES.baseline}


# ------------------------------------------------------------------------------------------------ fake Firestore
class FakeSnapshot:
    def __init__(self, doc_id, data, update_time):
        self.id, self._data, self.update_time = doc_id, data, update_time

    def to_dict(self):
        return copy.deepcopy(self._data)


class FakeRef:
    def __init__(self, doc_id):
        self.id = doc_id


class FakeOption:
    def __init__(self, last_update_time):
        self.last_update_time = last_update_time


class FakeWriteResult:
    def __init__(self, update_time):
        self.update_time = update_time


class FakeBatch:
    """update() and commit() only: no set, create or delete. Commit is atomic: all preconditions or nothing."""

    def __init__(self, db):
        self.db, self.updates = db, []

    def update(self, reference, field_updates, option=None):
        self.updates.append((reference.id, copy.deepcopy(field_updates), option))

    def commit(self, retry="DEFAULT", timeout=None):
        db = self.db
        db.commit_calls.append({"retry": retry, "timeout": timeout, "writes": len(self.updates)})
        if db.before_commit:
            db.before_commit(db)
        if db.commit_mode == "unavailable_before":
            raise api_exceptions.ServiceUnavailable("unavailable")
        for doc_id, _, option in self.updates:
            if doc_id not in db.docs or option is None or option.last_update_time != db.times[doc_id] \
                    or option.last_update_time.nanosecond != db.times[doc_id].nanosecond:
                raise api_exceptions.FailedPrecondition("update_time precondition failed")
        targets = self.updates if db.commit_mode != "partial" else self.updates[:10]
        for doc_id, fields, _ in targets:
            db.docs[doc_id].update(copy.deepcopy(fields))
            db.times[doc_id] = COMMIT_TIME
        if db.commit_mode == "corrupt":
            db.docs[M101]["knowledge_context"] = "changed by something else"
        if db.commit_mode in ("lost_ack", "partial"):
            raise api_exceptions.DeadlineExceeded("acknowledgement lost")
        return [FakeWriteResult(COMMIT_TIME) for _ in self.updates]


class FakeCollection:
    def __init__(self, db):
        self.db = db

    def stream(self):
        db = self.db
        db.streams += 1
        if db.stream_hook:
            db.stream_hook(db, db.streams)
        if db.stream_error_on == db.streams:
            raise api_exceptions.ServiceUnavailable("read failed")
        return iter([FakeSnapshot(doc_id, db.docs[doc_id], db.times[doc_id]) for doc_id in sorted(db.docs)])

    def document(self, doc_id):
        return FakeRef(doc_id)


class FakeDb:
    def __init__(self, docs=None, times=None):
        self.project, self._emulator_host = "demo-route2unikl", "127.0.0.1:8080"
        self.docs = copy.deepcopy(docs if docs is not None else baseline_docs())
        self.times = dict(times) if times is not None else {doc_id: BASE_TIME for doc_id in self.docs}
        self.batches, self.commit_calls, self.streams = [], [], 0
        self.commit_mode = None
        self.before_commit = self.stream_hook = self.stream_error_on = None

    def collection(self, name):
        if name != "programs":
            raise AssertionError(f"unrelated collection {name} accessed")
        return FakeCollection(self)

    def batch(self):
        batch = FakeBatch(self)
        self.batches.append(batch)
        return batch

    def write_option(self, **kwargs):
        if set(kwargs) != {"last_update_time"}:
            raise AssertionError(f"unexpected write option {kwargs}")
        return FakeOption(kwargs["last_update_time"])


# ------------------------------------------------------------------------------------------------------ base
class ExecutorTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="r2u-executor-test-", dir=TEMP_ROOT))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.assertFalse(ex._inside_repository(self.tmp), "test backups must live outside the repository")
        patcher = mock.patch.dict(os.environ, EMULATOR_ENV, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(core_firebase, "initialize_firebase", side_effect=AssertionError("Firebase initialised"))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.backups = self.tmp / "backups"
        self.backups.mkdir()
        self.plan_path = self.tmp / "plan.json"
        self.plan_path.write_bytes(RAW)
        counter = itertools.count()
        self.clock = lambda: datetime.datetime(2026, 12, 3, 9, 0, 0, tzinfo=UTC) + datetime.timedelta(
            seconds=next(counter))

    def deps(self, db, sources=SOURCES):
        connect = mock.Mock(return_value=db)
        return ex.Dependencies(connect, lambda: sources, self.clock)

    def run_execute(self, db, approval=APPROVAL, **overrides):
        kwargs = dict(mode="execute", approve=approval.plan_fingerprint, confirm_project="demo-route2unikl",
                      backup_dir=self.backups, deps=self.deps(db), approved=approval)
        kwargs.update(overrides)
        return ex.execute(self.plan_path, **kwargs)

    def assert_no_write(self, db):
        self.assertEqual(db.commit_calls, [], "nothing committed")


# ===================================================================================== approval and evidence
R1_EVIDENCE_PLAN = BACKEND_DIR.parent.parent / "migration-evidence" / "M4-3D4C-R1" / "m4-3d4c-r1_emulator_plan.json"


def documented_replacement():
    """The replacement binding exactly as documented for the owner's review (M4-3D4C-R1), or None if absent."""
    text = (BACKEND_DIR.parent / "docs" / "CATALOGUE_2027_MIGRATION.md").read_text(encoding="utf-8")
    import re
    block = re.search(r"<!-- M4-3D4C-R1 PROPOSED REPLACEMENT BINDING -->(.*?)<!-- END PROPOSED BINDING -->", text, re.S)
    if not block:
        return None
    return dict(re.findall(r"`(\w+)`: `([0-9a-f]{64})`", block.group(1)))


class ApprovalBindingTests(unittest.TestCase):
    def test_the_executor_is_bound_to_exactly_the_documented_approved_replacement(self):
        documented = documented_replacement()
        approved = ex.APPROVED
        for name, value in documented.items():
            self.assertEqual(getattr(approved, name), value, name)
        self.assertEqual(approved.planner_version, planner.PLANNER_VERSION)
        self.assertEqual(dict(approved.update_times), dict(ex.BASELINE_UPDATE_TIMES))
        self.assertEqual(len(approved.update_times), 35)
        self.assertRegex(approved.source_checkpoint, r"^[0-9a-f]{40}$")
        self.assertIn(approved.source_checkpoint, (BACKEND_DIR.parent / "docs" / "CATALOGUE_2027_MIGRATION.md")
                      .read_text(encoding="utf-8"))
        self.assertIs(ex._approval(approved), approved, "the binding never names the rejected plan")
        self.assertNotEqual(approved.plan_fingerprint, ex.REJECTED_PLAN.plan_fingerprint)

    def test_without_any_approval_every_mode_refuses(self):
        for mode in ("offline", "check", "execute"):
            with self.subTest(mode=mode), mock.patch.dict(os.environ, EMULATOR_ENV, clear=True):
                record = ex.execute(Path("unused.json"), mode=mode, approve="x", confirm_project="demo-route2unikl",
                                    backup_dir=Path("unused"), deps=ex.Dependencies(
                                        mock.Mock(side_effect=AssertionError("connect")),
                                        mock.Mock(side_effect=AssertionError("sources")), lambda: None), approved=None)
                self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
                self.assertEqual(record["reasons"], [ex.NO_APPROVAL])
                self.assertIsNone(record["approved_plan_fingerprint"])

    def test_a_wrong_expected_post_state_is_refused(self):
        with self.assertRaises(ex.ExecutorRefused) as context:
            ex.validate_plan(RAW, SOURCES, APPROVAL._replace(expected_post_fingerprint="e" * 64))
        self.assertIn("expected post-state fingerprint", " ".join(context.exception.reasons))

    def test_the_rejected_plan_can_never_be_approved_or_executed(self):
        rejected = ex.REJECTED_PLAN
        for approval in (rejected, test_only_approval()._replace(plan_fingerprint=rejected.plan_fingerprint),
                         test_only_approval()._replace(plan_file_sha256=rejected.plan_file_sha256),
                         test_only_approval()._replace(operation_set_fingerprint=rejected.operation_set_fingerprint)):
            with self.subTest(approval=approval.plan_fingerprint[:8]):
                with self.assertRaises(ex.ExecutorRefused) as context:
                    ex.validate_plan(b"{}", SOURCES, approval)
                self.assertIn("rejected by Firestore", context.exception.reasons[0])
        document = copy.deepcopy(DOCUMENT)
        document["plan_fingerprint"] = rejected.plan_fingerprint
        with self.assertRaises(ex.ExecutorRefused) as context:
            ex.validate_plan(plan_bytes(document), SOURCES, APPROVAL._replace(plan_file_sha256=sha256(plan_bytes(document))))
        self.assertIn("M4-3D4B plan, which was rejected", context.exception.reasons[0])

    @unittest.skipUnless(EVIDENCE_PLAN.is_file(), "the saved M4-3D4B evidence is not on this machine")
    def test_the_saved_rejected_plan_file_is_refused_even_with_a_matching_approval(self):
        raw = EVIDENCE_PLAN.read_bytes()
        self.assertEqual(sha256(raw), ex.REJECTED_PLAN.plan_file_sha256)
        with self.assertRaises(ex.ExecutorRefused) as context:
            ex.validate_plan(raw, SOURCES, APPROVAL)
        self.assertIn("M4-3D4B plan file", context.exception.reasons[0])

    def test_the_rejected_values_match_the_committed_documentation(self):
        for name in ("PROJECT_STATUS.md", "CATALOGUE_2027_MIGRATION.md"):
            text = (BACKEND_DIR.parent / "docs" / name).read_text(encoding="utf-8")
            for value in (ex.REJECTED_PLAN.plan_fingerprint, ex.REJECTED_PLAN.reviewed_fingerprint,
                          ex.REJECTED_PLAN.manifest_fingerprint, ex.REJECTED_PLAN.baseline_content_fingerprint,
                          ex.REJECTED_PLAN.baseline_version_fingerprint, ex.REJECTED_PLAN.operation_set_fingerprint,
                          ex.REJECTED_PLAN.plan_file_sha256):
                self.assertIn(value, text, name)

    def test_the_committed_sources_reproduce_the_documented_replacement_plan(self):
        documented = documented_replacement()
        self.assertIsNotNone(documented, "the proposed replacement binding is documented for review")
        approval, raw, document = bound(test_only_approval())
        self.assertEqual(document["plan_fingerprint"], documented["plan_fingerprint"])
        self.assertEqual(approval.operation_set_fingerprint, documented["operation_set_fingerprint"])
        self.assertEqual(approval.reviewed_fingerprint, documented["reviewed_fingerprint"])
        self.assertEqual(approval.manifest_fingerprint, documented["manifest_fingerprint"])
        self.assertEqual(approval.baseline_content_fingerprint, documented["baseline_content_fingerprint"])
        self.assertEqual(approval.baseline_version_fingerprint, documented["baseline_version_fingerprint"])
        validated = ex.validate_plan(raw, SOURCES, approval)
        self.assertEqual(validated.expected_post_fingerprint, documented["expected_post_fingerprint"])
        self.assertNotEqual(document["plan_fingerprint"], ex.REJECTED_PLAN.plan_fingerprint)

    @unittest.skipUnless(R1_EVIDENCE_PLAN.is_file(), "the saved M4-3D4C-R1 evidence is not on this machine")
    def test_the_saved_replacement_plan_validates_with_a_test_only_binding(self):
        documented = documented_replacement()
        raw = R1_EVIDENCE_PLAN.read_bytes()
        self.assertEqual(sha256(raw), documented["plan_file_sha256"])
        approval = bound(test_only_approval())[0]._replace(plan_file_sha256=documented["plan_file_sha256"])
        validated = ex.validate_plan(raw, SOURCES, approval)
        self.assertEqual(len(validated.writes), 35)

    @unittest.skipUnless(R1_EVIDENCE_PLAN.is_file(), "the saved M4-3D4C-R1 evidence is not on this machine")
    def test_the_saved_corrected_plan_passes_offline_with_the_real_binding(self):
        validated = ex.validate_plan(R1_EVIDENCE_PLAN.read_bytes(), SOURCES)
        self.assertEqual(validated.expected_post_fingerprint, ex.APPROVED.expected_post_fingerprint)
        kinds = [op.kind for op in validated.writes]
        self.assertEqual((kinds.count("UPDATE"), kinds.count("ARCHIVE"), len(kinds)), (34, 1, 35))
        self.assertNotIn(ex.T101_ID, [op.program_id for op in validated.writes])
        output = []
        with mock.patch.dict(os.environ, {}, clear=True):
            code = ex.run(["--plan", str(R1_EVIDENCE_PLAN), "--offline"],
                          deps=ex.Dependencies(mock.Mock(side_effect=AssertionError("connect")), ex.load_sources,
                                               lambda: None), out=output.append)
        record = json.loads(output[0])
        self.assertEqual((code, record["outcome"], record["plan"]["expected_post_fingerprint"]),
                         (ex.EXIT_OK, ex.CHECK_PASSED, ex.APPROVED.expected_post_fingerprint))

    @unittest.skipUnless(R1_EVIDENCE_PLAN.is_file(), "the saved M4-3D4C-R1 evidence is not on this machine")
    def test_a_modified_replacement_plan_or_wrong_approval_is_refused(self):
        raw = R1_EVIDENCE_PLAN.read_bytes()
        for changed in (raw.replace(b'"updates": 34', b'"updates": 35'), raw + b" ", raw.replace(b"\r\n", b"\n")):
            with self.subTest(size=len(changed)):
                with self.assertRaises(ex.ExecutorRefused):
                    ex.validate_plan(changed, SOURCES)
        with mock.patch.dict(os.environ, EMULATOR_ENV, clear=True):
            for approve in ("0" * 64, ex.REJECTED_PLAN.plan_fingerprint, ex.APPROVED.plan_fingerprint.upper()):
                record = ex.execute(R1_EVIDENCE_PLAN, mode="execute", approve=approve, confirm_project="demo-route2unikl",
                                    backup_dir=Path(TEMP_ROOT), deps=ex.Dependencies(
                                        mock.Mock(side_effect=AssertionError("connect")), ex.load_sources, lambda: None))
                self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED, approve)
                self.assertTrue(any("approve-plan-fingerprint" in r for r in record["reasons"]))

    def test_the_synthetic_plan_validates(self):
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        kinds = [op.kind for op in validated.writes]
        self.assertEqual((kinds.count("UPDATE"), kinds.count("ARCHIVE"), len(validated.writes)), (34, 1, 35))
        self.assertNotIn(ex.T101_ID, [op.program_id for op in validated.writes])
        self.assertEqual(validated.expected_post[SCIENCE_ARTS]["status"], "archived")
        self.assertEqual(validated.expected_post[M101]["title"], "Diploma of Engineering Technology in Aircraft Maintenance")


class PlanIntegrityTests(unittest.TestCase):
    def assert_rejected(self, raw, approval, sources=SOURCES, expected=""):
        with self.assertRaises(ex.ExecutorRefused) as context:
            ex.validate_plan(raw, sources, approval)
        self.assertEqual(context.exception.outcome, ex.VALIDATION_REJECTED)
        self.assertTrue(any(expected in reason for reason in context.exception.reasons), context.exception.reasons)

    def test_a_modified_raw_file_is_rejected(self):
        self.assert_rejected(RAW.replace(b"\n", b"\r\n"), APPROVAL, expected="raw SHA-256 differs")
        self.assert_rejected(b"not json", APPROVAL, expected="not valid JSON")

    def test_modified_operations_are_rejected_even_with_recomputed_checksums(self):
        def op(doc, code):
            return next(o for o in doc["operations"] if o["programme_code"] == code)
        cases = {
            "same counts, changed value": lambda d: op(d, "A01")["changes"].update(institute="MIDI"),
            "document identity": lambda d: op(d, "A02").update(program_id="unikl_miit_diploma_other"),
            "eligibility": lambda d: op(d, "D50")["changes"]["eligibility"]["pathways"][0].update(min_credits=3),
            "unauthorised field": lambda d: op(d, "A04")["changes"].update(min_spm_credits=1),
            "missing operation": lambda d: d["operations"].pop(3),
            "duplicate operation": lambda d: d["operations"].append(copy.deepcopy(d["operations"][0])),
            "t101 create": lambda d: op(d, "T101").update(executable=True, blocked_by=[], changes={"title": "x"}),
            "delete": lambda d: d["operations"][0].update(kind="DELETE"),
            "operation-set fingerprint": lambda d: d["execution_preconditions"].update(operation_set_fingerprint="0" * 64),
            "baseline fingerprint": lambda d: d["snapshot"]["before"].update(content_fingerprint="0" * 64),
            "summary counts": lambda d: d["summary"].update(updates=35),
            "project": lambda d: d["environment"].update(project_id="route2unikl"),
        }
        for name, change in cases.items():
            raw, approval = tampered(change)
            with self.subTest(case=name):
                self.assert_rejected(raw, approval, expected="differs from the approved plan rebuilt")

    def test_an_invalid_plan_fingerprint_is_rejected(self):
        document = copy.deepcopy(DOCUMENT)
        document["plan_fingerprint"] = "f" * 64
        raw = plan_bytes(document)
        self.assert_rejected(raw, APPROVAL._replace(plan_file_sha256=sha256(raw)), expected="own fingerprint")
        self.assert_rejected(RAW, APPROVAL._replace(plan_fingerprint="e" * 64), expected="not the approved plan")

    def test_an_unapproved_operation_set_is_rejected(self):
        self.assert_rejected(RAW, APPROVAL._replace(operation_set_fingerprint="1" * 64),
                             expected="operation set is not the approved operation set")

    def test_modified_sources_are_rejected(self):
        manifest = copy.deepcopy(SOURCES.manifest)
        manifest["approval"] += " (edited)"
        self.assert_rejected(RAW, APPROVAL, SOURCES._replace(manifest=manifest), "manifest differs")
        reviewed = copy.deepcopy(SOURCES.reviewed)
        reviewed["notice"] += " "
        self.assert_rejected(RAW, APPROVAL, SOURCES._replace(reviewed=reviewed), "reviewed artefact")
        baseline = copy.deepcopy(SOURCES.baseline)
        baseline[0]["knowledge_context"] = "edited"
        self.assert_rejected(RAW, APPROVAL, SOURCES._replace(baseline=baseline), "differs from the approved plan")

    def test_an_unblocked_t101_is_refused(self):
        draft = copy.deepcopy(SOURCES.draft)
        del draft["DRAFT_STATUS"]
        draft["open_questions_for_owner"] = []
        for field in list(draft["programme_fields"].values()) + list(draft["catalogue_metadata"].values()):
            field["status"] = "verified"
        self.assert_rejected(RAW, APPROVAL, SOURCES._replace(draft=draft), "T101 is no longer blocked")

    def test_operation_checks_independently_of_the_full_comparison(self):
        plan, _, _ = ex.rebuild_approved_plan(SOURCES, APPROVAL)
        writes = list(planner.transaction_operations(plan))
        a01 = next(i for i, op in enumerate(writes) if op.programme_code == "A01")
        writes[a01] = writes[a01]._replace(changes=writes[a01].changes + (("min_spm_credits", 1),))
        reasons = ex._check_operations(plan, tuple(writes), DOCUMENT, SOURCES, APPROVAL)
        self.assertTrue(any("allowlist" in r for r in reasons), reasons)
        archive = next(i for i, op in enumerate(writes) if op.kind == "ARCHIVE")
        writes[archive] = writes[archive]._replace(changes=(("status", "archived"), ("link", "https://x.test")))
        reasons = ex._check_operations(plan, tuple(writes), DOCUMENT, SOURCES, APPROVAL)
        self.assertTrue(any("status only" in r for r in reasons), reasons)


# ====================================================================================== environment and CLI
class EnvironmentAndAuthorisationTests(ExecutorTestCase):
    def assert_refused_before_access(self, env, expected=""):
        db = FakeDb()
        deps = ex.Dependencies(mock.Mock(side_effect=AssertionError("connect")),
                               mock.Mock(side_effect=AssertionError("sources read")), self.clock)
        with mock.patch.dict(os.environ, env, clear=True):
            record = self.run_execute(db, deps=deps)
        self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
        self.assertEqual(record["database_state"], ex.STATE_NOT_READ)
        self.assertTrue(any(expected in r for r in record["reasons"]), record["reasons"])
        self.assert_no_write(db)
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_unsafe_environments_are_refused_before_any_access(self):
        missing = dict(EMULATOR_ENV)
        del missing["FIRESTORE_EMULATOR_HOST"]
        for env in (missing, {}, {**EMULATOR_ENV, "ROUTE2UNIKL_FIREBASE_MODE": "production"},
                    {**EMULATOR_ENV, "ROUTE2UNIKL_FIREBASE_MODE": "staging"},
                    {**EMULATOR_ENV, "ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-other"},
                    {**EMULATOR_ENV, "ROUTE2UNIKL_EMULATOR_PROJECT_ID": "route2unikl"},
                    {**EMULATOR_ENV, "FIRESTORE_EMULATOR_HOST": "0.0.0.0:8080"},
                    {**EMULATOR_ENV, "FIRESTORE_EMULATOR_HOST": "10.0.0.5:8080"},
                    {**EMULATOR_ENV, "FIREBASE_AUTH_EMULATOR_HOST": "localhost:9099"},
                    {**EMULATOR_ENV, "GOOGLE_CLOUD_PROJECT": "route2unikl"},
                    {**EMULATOR_ENV, "GOOGLE_APPLICATION_CREDENTIALS": "key.json"}):
            with self.subTest(env=sorted(env.items())):
                self.assert_refused_before_access(env)

    def test_the_client_target_itself_is_verified(self):
        for attribute, value in (("project", "route2unikl"), ("_emulator_host", None), ("_emulator_host", "127.0.0.1:8081")):
            db = FakeDb()
            setattr(db, attribute, value)
            with self.subTest(attribute=attribute, value=value):
                record = self.run_execute(db)
                self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
                self.assertEqual(db.streams, 0, "nothing read from a wrong target")
                self.assert_no_write(db)

    def test_explicit_matching_approval_is_required(self):
        for overrides, expected in (({"approve": None}, "approve-plan-fingerprint"),
                                    ({"approve": ex.REJECTED_PLAN.plan_fingerprint}, "approve-plan-fingerprint"),
                                    ({"approve": "0" * 64}, "approve-plan-fingerprint"),
                                    ({"confirm_project": None}, "confirm-project"),
                                    ({"confirm_project": "route2unikl"}, "confirm-project"),
                                    ({"backup_dir": None}, "backup-dir")):
            db = FakeDb()
            with self.subTest(overrides=overrides):
                record = self.run_execute(db, **overrides)
                self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
                self.assertTrue(any(expected in r for r in record["reasons"]), record["reasons"])
                self.assertEqual(db.streams, 0)
                self.assert_no_write(db)

    def test_the_default_command_cannot_write(self):
        db = FakeDb()
        output = []
        with mock.patch.object(ex, "APPROVED", APPROVAL):
            code = ex.run(["--plan", str(self.plan_path)], deps=self.deps(db), out=output.append)
        record = json.loads(output[0])
        self.assertEqual((code, record["outcome"], record["database_state"]), (0, ex.CHECK_PASSED, ex.STATE_ORIGINAL_BASELINE))
        self.assertEqual(db.batches, [])
        self.assert_no_write(db)
        self.assertEqual(list(self.backups.iterdir()), [])

    def test_offline_mode_touches_no_database_and_needs_no_environment(self):
        db = FakeDb()
        with mock.patch.dict(os.environ, {}, clear=True):
            record = ex.execute(self.plan_path, mode="offline", deps=ex.Dependencies(
                mock.Mock(side_effect=AssertionError("connect")), lambda: SOURCES, self.clock), approved=APPROVAL)
        self.assertEqual(record["outcome"], ex.CHECK_PASSED)
        self.assertEqual(db.streams, 0)

    def test_no_bypass_options_exist(self):
        for argv in (["--plan", "p", "--force"], ["--plan", "p", "--ignore-conflicts"], ["--plan", "p", "--yes"],
                     ["--plan", "p", "--skip-preconditions"], ["--plan", "p", "--accept-stale"], ["--plan", "p", "--retry"],
                     ["--plan", "p", "--approve-plan-fingerprint", "x"], ["--plan", "p", "--offline", "--execute"], []):
            with self.subTest(argv=argv), mock.patch("sys.stderr", new_callable=io.StringIO), \
                    self.assertRaises(SystemExit):
                ex.parse_args(argv)

    def test_no_firebase_contact_or_output_at_import(self):
        spec = importlib.util.spec_from_file_location("execute_catalogue_probe", EXECUTOR_PATH)
        module = importlib.util.module_from_spec(spec)
        with mock.patch("sys.stdout", new_callable=io.StringIO) as stdout:
            spec.loader.exec_module(module)
        core_firebase.initialize_firebase.assert_not_called()
        self.assertEqual(stdout.getvalue(), "")


# ================================================================================================ stale data
class StaleDataTests(ExecutorTestCase):
    def assert_stale(self, db, state=None, expected=""):
        record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.STALE_PLAN, record)
        if state:
            self.assertEqual(record["database_state"], state)
        self.assertTrue(any(expected in r for r in record["reasons"]), record["reasons"])
        self.assert_no_write(db)
        self.assertEqual(list(self.backups.iterdir()), [], "no backup before a stale plan is refused")
        self.assertEqual(db.batches, [], "no batch is even built")
        return record

    def test_changed_content_is_stale(self):
        db = FakeDb()
        db.docs[M101]["short_description"] = "edited"
        self.assert_stale(db, ex.STATE_DIVERGENT, "matching neither")

    def test_changed_update_time_only_is_stale(self):
        db = FakeDb()
        db.times[M101] = DatetimeWithNanoseconds(2026, 12, 2, tzinfo=UTC)
        self.assert_stale(db, ex.STATE_DIVERGENT, "update times differ")
        db = FakeDb()
        db.times[M101] = DatetimeWithNanoseconds(2026, 12, 1, 0, 0, 0, nanosecond=123456789, tzinfo=UTC)
        self.assert_stale(db, ex.STATE_DIVERGENT, "update times differ")

    def test_missing_extra_and_t101_documents_are_stale(self):
        db = FakeDb()
        del db.docs[M101]
        del db.times[M101]
        self.assert_stale(db, ex.STATE_DIVERGENT, "missing documents")
        db = FakeDb()
        db.docs["unikl_test_extra"] = dict(db.docs[M101])
        db.times["unikl_test_extra"] = BASE_TIME
        self.assert_stale(db, ex.STATE_DIVERGENT, "unexpected documents")
        db = FakeDb()
        db.docs[ex.T101_ID] = dict(db.docs["unikl_rcmp_diploma_nursing"])
        db.times[ex.T101_ID] = BASE_TIME
        self.assert_stale(db, ex.STATE_DIVERGENT, ex.T101_ID)

    def test_a_change_after_the_backup_and_before_the_commit_is_caught(self):
        db = FakeDb()

        def edit_on_final_read(fake, count):
            if count == 2:
                fake.docs[M101]["link"] = "https://edited.test"
                fake.times[M101] = DatetimeWithNanoseconds(2026, 12, 3, tzinfo=UTC)
        db.stream_hook = edit_on_final_read
        record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.STALE_PLAN)
        self.assert_no_write(db)
        self.assertIn("execution_record", record, "evidence kept")

    def test_a_concurrent_change_after_the_final_read_fails_the_preconditions_atomically(self):
        db = FakeDb()

        def other_client_writes(fake):
            fake.docs[M101]["link"] = "https://other-client.test"
            fake.times[M101] = DatetimeWithNanoseconds(2026, 12, 3, 1, tzinfo=UTC)
        db.before_commit = other_client_writes
        record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.COMMIT_REJECTED)
        self.assertEqual(len(db.commit_calls), 1)
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        for doc_id, data in db.docs.items():
            if doc_id != M101:
                self.assertEqual(data, validated.baseline[doc_id], "nothing applied")
        self.assertNotIn("programme_code", db.docs[M101])
        self.assertEqual(record["database_state"], ex.STATE_DIVERGENT)


# ===================================================================================================== backup
class BackupTests(ExecutorTestCase):
    def fresh(self, db=None):
        return ex.read_collection(db or FakeDb())

    def test_values_round_trip_losslessly(self):
        from google.cloud.firestore_v1._helpers import GeoPoint
        stamp = DatetimeWithNanoseconds(2026, 12, 1, 1, 27, 42, nanosecond=837264123, tzinfo=UTC)
        value = {"i": 7, "f": 1.0, "nan": float("nan"), "b": True, "n": None, "s": "x", "raw": b"\x00\xff",
                 "list": [1, {"k": [2.5]}], "ts": stamp, "geo": GeoPoint(3.1, 101.6), "empty": {}}
        encoded = ex.encode_value(value)
        decoded = ex.decode_value(json.loads(json.dumps(encoded)))
        self.assertEqual(type(decoded["i"]), int)
        self.assertEqual(type(decoded["f"]), float)
        self.assertNotEqual(decoded["nan"], decoded["nan"])
        self.assertEqual(decoded["raw"], b"\x00\xff")
        self.assertEqual(decoded["ts"].rfc3339(), stamp.rfc3339())
        self.assertEqual(decoded["ts"].nanosecond, 837264123)
        self.assertEqual(decoded["geo"], {"__geopoint__": [3.1, 101.6]})
        self.assertEqual(ex.encode_value(decoded["list"]), encoded["v"]["list"])
        with self.assertRaises(ex.BackupError):
            ex.encode_value(object())

    def test_a_complete_backup_is_written_and_verified_by_read_back(self):
        fresh = self.fresh()
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        path = ex.write_backup(self.backups, fresh, validated, self.clock, APPROVAL)
        stored = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual([d["id"] for d in stored["documents"]], sorted(fresh))
        for key in ("project_id", "collection", "content_fingerprint", "version_fingerprint", "approved_plan_fingerprint",
                    "manifest_fingerprint", "reviewed_fingerprint", "source_checkpoint", "created_at"):
            self.assertTrue(stored[key], key)
        self.assertEqual(stored["content_fingerprint"], APPROVAL.baseline_content_fingerprint)
        self.assertEqual(stored["version_fingerprint"], APPROVAL.baseline_version_fingerprint)
        self.assertEqual(stored["documents"][0]["update_time"]["rfc3339"], BASE_TIME.rfc3339())
        self.assertFalse(list(self.backups.glob("*.partial")))
        path.write_text(path.read_text(encoding="utf-8").replace("Foundation", "Fundation", 1), encoding="utf-8")
        with self.assertRaises(ex.BackupError):
            ex.verify_backup(path, fresh, APPROVAL)

    def test_an_existing_backup_is_never_overwritten(self):
        target = self.backups / "taken.json"
        target.write_text("original", encoding="utf-8")
        with self.assertRaises(ex.BackupError):
            ex._write_new_file(target, "new")
        self.assertEqual(target.read_text(encoding="utf-8"), "original")
        fixed = lambda: datetime.datetime(2026, 12, 3, tzinfo=UTC)  # noqa: E731
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        ex.write_backup(self.backups, self.fresh(), validated, fixed, APPROVAL)
        with self.assertRaises(ex.BackupError):
            ex.write_backup(self.backups, self.fresh(), validated, fixed, APPROVAL)

    def test_backup_failure_prevents_every_write(self):
        # an existing directory INSIDE the repository, always removed afterwards (so that even a weakened guard,
        # e.g. under mutation testing, cannot leave files in the working tree)
        inside = Path(tempfile.mkdtemp(prefix=".executor-test-", dir=ex.REPOSITORY_ROOT / "backend"))
        self.addCleanup(shutil.rmtree, inside, True)
        for backup_dir in (inside, self.tmp / "does-not-exist", Path("relative-dir")):
            db = FakeDb()
            with self.subTest(backup_dir=str(backup_dir)):
                record = self.run_execute(db, backup_dir=backup_dir)
                self.assertEqual(record["outcome"], ex.BACKUP_FAILED)
                self.assert_no_write(db)
        db = FakeDb()
        with mock.patch.object(ex, "verify_backup", side_effect=ex.BackupError("read-back failed")):
            record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.BACKUP_FAILED)
        self.assert_no_write(db)


# ========================================================================================== atomic execution
class AtomicExecutionTests(ExecutorTestCase):
    def test_a_successful_execution_uses_one_batch_with_exact_field_updates_and_preconditions(self):
        db = FakeDb()
        record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.COMMITTED_VERIFIED, record)
        self.assertEqual(record["database_state"], ex.STATE_EXPECTED_POST)
        self.assertEqual(len(db.batches), 1)
        self.assertEqual(db.commit_calls, [{"retry": None, "timeout": ex.COMMIT_TIMEOUT_SECONDS, "writes": 35}])
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        approved = {op.program_id: dict(op.changes) for op in validated.writes}
        updates = db.batches[0].updates
        self.assertEqual(len(updates), 35)
        for doc_id, fields, option in updates:
            self.assertEqual(fields, approved[doc_id])
            self.assertEqual(option.last_update_time, BASE_TIME)
            self.assertNotIn("registration_dates", fields)
            for legacy in planner.LEGACY_ELIGIBILITY_FIELDS:
                self.assertNotIn(legacy, fields)
        self.assertEqual(dict((d, f) for d, f, _ in updates)[SCIENCE_ARTS], {"status": "archived"})
        self.assertNotIn(ex.T101_ID, [d for d, _, _ in updates])
        self.assertEqual({d: data for d, data in db.docs.items()}, validated.expected_post)
        self.assertEqual(len(list(self.backups.glob("programs-backup-*.json"))), 1)
        self.assertEqual(len(list(self.backups.glob("execution-record-*.json"))), 1)
        self.assertEqual(record["commit"]["write_results"], [COMMIT_TIME.isoformat()] * 35)

    def test_batch_validation_or_size_failure_prevents_the_commit(self):
        db = FakeDb()
        with mock.patch.object(ex, "MAX_REQUEST_BYTES", 10):
            record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
        self.assertEqual(db.commit_calls, [])
        db = FakeDb()
        real_build = ex.build_batch

        def tamper(db_, validated, fresh):
            batch, queued = real_build(db_, validated, fresh)
            queued[0] = queued[0]._replace(fields={**queued[0].fields, "min_spm_credits": 1})
            return batch, queued
        with mock.patch.object(ex, "build_batch", tamper):
            record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
        self.assertEqual(db.commit_calls, [])

    def test_the_executor_has_no_create_set_delete_bulk_or_transaction_path(self):
        code = ast.unparse(ast.parse(EXECUTOR_PATH.read_text(encoding="utf-8")))
        for forbidden in (".set(", ".create(", ".delete(", ".add(", "BulkWriter", "bulk_writer", ".transaction(",
                          "transactional", "merge=", "DELETE_FIELD", "serviceAccountKey", "Certificate", "initialize_app"):
            self.assertNotIn(forbidden, code)
        self.assertEqual(code.count(".commit("), 1)
        self.assertIn("retry=None", code)

    def test_an_ambiguous_commit_is_never_retried_and_is_reconciled_read_only(self):
        for mode, state in (("lost_ack", ex.STATE_EXPECTED_POST), ("unavailable_before", ex.STATE_ORIGINAL_BASELINE),
                            ("partial", ex.STATE_DIVERGENT)):
            db = FakeDb()
            db.commit_mode = mode
            with self.subTest(mode=mode):
                record = self.run_execute(db)
                self.assertEqual(record["outcome"], ex.COMMIT_OUTCOME_UNKNOWN)
                self.assertEqual(record["database_state"], state)
                self.assertEqual(len(db.commit_calls), 1, "never retried")
                self.assertEqual(len(db.batches), 1, "no second batch, no rollback")
                self.assertIn("execution_record", record)

    def test_a_definitive_rejection_leaves_the_baseline(self):
        db = FakeDb()
        db.before_commit = lambda fake: (_ for _ in ()).throw(api_exceptions.FailedPrecondition("rejected"))
        record = self.run_execute(db)
        self.assertEqual((record["outcome"], record["database_state"]), (ex.COMMIT_REJECTED, ex.STATE_ORIGINAL_BASELINE))


# ================================================================================== verification and recovery
class VerificationTests(ExecutorTestCase):
    def setUp(self):
        super().setUp()
        self.validated = ex.validate_plan(RAW, SOURCES, APPROVAL)

    def post_db(self):
        db = FakeDb(self.validated.expected_post, {doc_id: COMMIT_TIME for doc_id in self.validated.expected_post})
        return db

    def problems(self, db):
        return ex.verify_post_state(ex.read_collection(db), self.validated)

    def test_the_exact_expected_state_verifies(self):
        self.assertEqual(self.problems(self.post_db()), [])

    def test_every_divergence_is_reported(self):
        cases = {
            "preserved field": lambda db: db.docs[M101].update(knowledge_context="changed"),
            "eligibility": lambda db: db.docs[M101]["eligibility"].update(revision=2),
            "archive status": lambda db: db.docs[SCIENCE_ARTS].update(status="active"),
            "missing": lambda db: (db.docs.pop(M101), db.times.pop(M101)),
            "extra": lambda db: (db.docs.__setitem__("unikl_x", {}), db.times.__setitem__("unikl_x", COMMIT_TIME)),
            "t101": lambda db: (db.docs.__setitem__(ex.T101_ID, {}), db.times.__setitem__(ex.T101_ID, COMMIT_TIME)),
            "legacy flag derived": lambda db: db.docs[M101].update(min_spm_credits=19),
        }
        for name, change in cases.items():
            db = self.post_db()
            change(db)
            with self.subTest(case=name):
                self.assertTrue(self.problems(db))

    def test_acknowledged_commit_with_failed_verification_is_reported_not_repaired(self):
        db = FakeDb()
        db.commit_mode = "corrupt"
        record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.COMMITTED_VERIFICATION_FAILED)
        self.assertTrue(any("knowledge_context" in r for r in record["reasons"]))
        self.assertEqual(len(db.batches), 1, "no automatic repair or rollback")
        self.assertEqual(db.docs[M101]["knowledge_context"], "changed by something else")

    def test_verification_unavailable(self):
        for mode, expected in ((None, ex.COMMITTED_VERIFICATION_FAILED), ("lost_ack", ex.COMMIT_OUTCOME_UNKNOWN)):
            db = FakeDb()
            db.commit_mode = mode
            db.stream_error_on = 3          # baseline read, final read, then the verification read fails
            with self.subTest(mode=mode):
                record = self.run_execute(db)
                self.assertEqual((record["outcome"], record["database_state"]), (expected, ex.STATE_UNAVAILABLE))

    def test_re_execution_after_migration_is_refused(self):
        db = self.post_db()
        record = self.run_execute(db)
        self.assertEqual((record["outcome"], record["database_state"]), (ex.STALE_PLAN, ex.STATE_EXPECTED_POST))
        self.assertTrue(any("must not be applied again" in r for r in record["reasons"]))
        self.assert_no_write(db)
        db = FakeDb()
        self.assertEqual(self.run_execute(db)["outcome"], ex.COMMITTED_VERIFIED)
        self.assertEqual(self.run_execute(db)["outcome"], ex.STALE_PLAN, "the same plan never applies twice")
        self.assertEqual(len(db.commit_calls), 1)

    def test_counts_alone_never_prove_the_post_state(self):
        db = self.post_db()
        db.docs[M101]["eligibility"]["revision"] = 9
        state, _ = ex.classify_state(ex.read_collection(db), self.validated, APPROVAL)
        self.assertEqual(state, ex.STATE_DIVERGENT)

    def test_exit_codes(self):
        outcomes = {}
        for mode in (None, "lost_ack"):
            db = FakeDb()
            db.commit_mode = mode
            output = []
            with mock.patch.object(ex, "APPROVED", APPROVAL):
                code = ex.run(["--plan", str(self.plan_path), "--execute", "--approve-plan-fingerprint",
                               APPROVAL.plan_fingerprint, "--confirm-project", "demo-route2unikl",
                               "--backup-dir", str(self.backups)], deps=self.deps(db), out=output.append)
            outcomes[mode] = (code, json.loads(output[0])["outcome"])
        self.assertEqual(outcomes, {None: (0, ex.COMMITTED_VERIFIED), "lost_ack": (2, ex.COMMIT_OUTCOME_UNKNOWN)})


# ============================================================================= real SDK batch (offline, no RPC)
class SdkBatchTests(ExecutorTestCase):
    def client(self):
        from google.auth.credentials import AnonymousCredentials
        from google.cloud import firestore
        return firestore.Client(project="demo-route2unikl", credentials=AnonymousCredentials())

    def test_the_real_write_batch_encodes_field_updates_with_update_time_preconditions(self):
        db = self.client()
        self.assertEqual((db.project, db._emulator_host), ("demo-route2unikl", "127.0.0.1:8080"))
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        precise = DatetimeWithNanoseconds(2026, 12, 1, 0, 0, 0, nanosecond=123456000, tzinfo=UTC)
        fresh = {doc_id: ex.FreshDocument(data, precise, precise.isoformat()) for doc_id, data in validated.baseline.items()}
        batch, queued = ex.build_batch(db, validated, fresh)
        self.assertEqual(ex.validate_batch(batch, queued, validated, fresh, APPROVAL), [])
        self.assertEqual(len(batch._write_pbs), 35)
        for pb, item in zip(batch._write_pbs, queued):
            self.assertEqual(sorted(pb.update_mask.field_paths), sorted(item.fields))
            self.assertEqual(pb._pb.current_document.update_time.nanos, 123456000)
            self.assertFalse(pb._pb.HasField("delete"))
            self.assertTrue(pb.update.name.endswith(f"/programs/{item.doc_id}"))
        archive = next(pb for pb, item in zip(batch._write_pbs, queued) if item.doc_id == SCIENCE_ARTS)
        self.assertEqual(list(archive.update_mask.field_paths), ["status"])
        api = mock.Mock()
        api.commit.return_value = mock.Mock(write_results=[mock.Mock(update_time=COMMIT_TIME)] * 35, commit_time=COMMIT_TIME)
        with mock.patch.object(type(db), "_firestore_api", new_callable=mock.PropertyMock, return_value=api):
            status, results, error = ex.commit_once(batch)
        self.assertEqual((status, len(results), error), ("committed", 35, None))
        api.commit.assert_called_once()
        kwargs = api.commit.call_args.kwargs
        self.assertIsNone(kwargs["retry"], "SDK retries disabled")
        self.assertEqual(kwargs["timeout"], ex.COMMIT_TIMEOUT_SECONDS)
        self.assertEqual(len(kwargs["request"]["writes"]), 35)

    def test_an_encoded_write_without_a_precondition_is_refused(self):
        db = self.client()
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        fresh = {doc_id: ex.FreshDocument(data, BASE_TIME, BASE_TIME.isoformat()) for doc_id, data in validated.baseline.items()}
        batch, queued = ex.build_batch(db, validated, fresh)
        batch._write_pbs[0]._pb.ClearField("current_document")
        self.assertTrue(ex.validate_batch(batch, queued, validated, fresh, APPROVAL))

    def test_sdk_errors_are_classified_without_retry(self):
        for error, status in ((api_exceptions.FailedPrecondition("x"), "rejected"),
                              (api_exceptions.DeadlineExceeded("x"), "unknown"),
                              (api_exceptions.ServiceUnavailable("x"), "unknown"),
                              (api_exceptions.Aborted("x"), "unknown"), (TimeoutError(), "unknown")):
            batch = mock.Mock()
            batch.commit.side_effect = error
            with self.subTest(error=type(error).__name__):
                self.assertEqual(ex.commit_once(batch)[0], status)
                batch.commit.assert_called_once_with(retry=None, timeout=ex.COMMIT_TIMEOUT_SECONDS)


# ===================================================================== Firestore storage refusal (M4-3D4C-R1)
ORIGINAL_T07 = json.loads((BACKEND_DIR / "tests" / "fixtures" / "t07_eligibility_revision1_nested_arrays.json")
                          .read_text(encoding="utf-8"))["eligibility"]


def sources_with_original_t07():
    """The committed sources with T07's ORIGINAL (nested-array) rule and a manifest re-bound to that artefact."""
    reviewed = copy.deepcopy(SOURCES.reviewed)
    next(p for p in reviewed["programmes"] if p["programme_code"] == "T07")["eligibility"] = copy.deepcopy(ORIGINAL_T07)
    manifest = copy.deepcopy(SOURCES.manifest)
    manifest["reviewed_catalogue"]["fingerprint_sha256"] = planner.fingerprint(reviewed)
    return SOURCES._replace(reviewed=reviewed, manifest=manifest)


class StorageRefusalTests(ExecutorTestCase):
    def test_a_plan_with_a_nested_array_is_refused_before_any_database_access(self):
        sources = sources_with_original_t07()
        with self.assertRaises(ex.ExecutorRefused) as context:
            ex.rebuild_approved_plan(sources, test_only_approval(sources))
        self.assertTrue(any("eligibility.pathways[0].requirements[1].any_of[0]" in r for r in context.exception.reasons),
                        context.exception.reasons)

    def test_the_executor_refuses_even_if_the_planner_guard_were_bypassed(self):
        sources = sources_with_original_t07()
        synthetic = MappingProxyType({doc_id: BASE_TIME.isoformat() for doc_id in ex.BASELINE_UPDATE_TIMES})
        # (with the REAL baseline update times this would be the rejected operation set itself, refused even earlier)
        with mock.patch.object(planner, "validate_reviewed", return_value=[]):
            approval, raw, _ = bound(test_only_approval(sources, synthetic), sources)
            self.plan_path.write_bytes(raw)
            db = FakeDb()
            record = self.run_execute(db, approval=approval, deps=self.deps(db, sources))
        self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
        self.assertTrue(any("unikl_mestech_diploma_medical_health_sciences (T07) not storable in Firestore, update payload: "
                            "eligibility.pathways[0].requirements[1].any_of[0]" in r for r in record["reasons"]),
                        record["reasons"])
        self.assertEqual((db.streams, db.batches, db.commit_calls), (0, [], []))

    def test_an_incompatible_queued_payload_is_refused_before_the_commit(self):
        db = FakeDb()
        real_build = ex.build_batch

        def inject(db_, validated, fresh):
            batch, queued = real_build(db_, validated, fresh)
            queued[0] = queued[0]._replace(fields={**queued[0].fields, "eligibility": {"any_of": [[1], [2]]}})
            return batch, queued
        with mock.patch.object(ex, "build_batch", inject):
            record = self.run_execute(db)
        self.assertEqual(record["outcome"], ex.VALIDATION_REJECTED)
        self.assertTrue(any("queued update: eligibility.any_of[0]" in r for r in record["reasons"]), record["reasons"])
        self.assertEqual(db.commit_calls, [])

    def test_the_corrected_plan_has_no_storage_problem(self):
        validated = ex.validate_plan(RAW, SOURCES, APPROVAL)
        self.assertEqual(ex.storage_problems(validated), [])


class ServerErrorReportingTests(ExecutorTestCase):
    def test_a_rejected_commit_records_the_server_code_and_message(self):
        db = FakeDb()
        db.before_commit = lambda fake: (_ for _ in ()).throw(api_exceptions.InvalidArgument(
            "Property eligibility contains an invalid nested entity. Nested arrays are not allowed"))
        record = self.run_execute(db)
        self.assertEqual((record["outcome"], record["database_state"]), (ex.COMMIT_REJECTED, ex.STATE_ORIGINAL_BASELINE))
        commit = record["commit"]
        self.assertEqual((commit["status"], commit["error_type"], commit["error_code"]),
                         ("rejected", "InvalidArgument", "INVALID_ARGUMENT"))
        self.assertIn("Nested arrays are not allowed", commit["error_message"])
        self.assertEqual(len(db.commit_calls), 1, "never retried")
        stored = json.loads(next(self.backups.glob("execution-record-*.json")).read_text(encoding="utf-8"))
        self.assertEqual(stored["commit"]["error_code"], "INVALID_ARGUMENT")

    def test_error_text_is_sanitised_and_bounded(self):
        error = ex.safe_error(api_exceptions.Unauthenticated(
            "Bearer abc.def.ghi rejected\nwith token=SECRETVALUE and api_key: AIzaSyXYZ\x07 " + "x" * 900))
        self.assertEqual((error["type"], error["code"]), ("Unauthenticated", "UNAUTHENTICATED"))
        for secret in ("abc.def.ghi", "SECRETVALUE", "AIzaSyXYZ", "\n", "\x07"):
            self.assertNotIn(secret, error["message"])
        self.assertIn("[redacted]", error["message"])
        self.assertTrue(error["message"].endswith("[truncated]"))
        self.assertLessEqual(len(error["message"]), ex.MAX_ERROR_MESSAGE + len(" [truncated]"))
        plain = ex.safe_error(TimeoutError("deadline"))
        self.assertEqual((plain["type"], plain["code"], plain["message"]), ("TimeoutError", None, "deadline"))

    def test_details_never_change_the_classification(self):
        for error, status in ((api_exceptions.InvalidArgument("x"), "rejected"), (api_exceptions.DeadlineExceeded("x"), "unknown")):
            batch = mock.Mock()
            batch.commit.side_effect = error
            result = ex.commit_once(batch)
            self.assertEqual((result[0], result[2]["type"]), (status, type(error).__name__))
            batch.commit.assert_called_once_with(retry=None, timeout=ex.COMMIT_TIMEOUT_SECONDS)


# ============================================================================================= compatibility
class CompatibilityTests(unittest.TestCase):
    def test_the_planner_stays_read_only_and_refuses_execution_arguments(self):
        for argv in (["--apply"], ["--execute"], ["--approve-plan-fingerprint", "x"], ["--backup-dir", "x"]):
            with self.subTest(argv=argv), mock.patch("sys.stderr", new_callable=io.StringIO):
                with self.assertRaises((SystemExit, planner.PlannerRefused)):
                    planner.parse_args(argv)
        planner_code = (BACKEND_DIR / "scripts" / "migrate_catalogue_2027_emulator.py").read_text(encoding="utf-8")
        self.assertNotIn("execute_catalogue_2027", planner_code)

    def test_the_importer_still_rejects_both_protected_artefacts(self):
        for document in (SOURCES.reviewed, SOURCES.draft):
            self.assertTrue(importer.preflight(document).errors)

    def test_no_runtime_code_imports_the_executor(self):
        for path in [BACKEND_DIR / "main.py", *sorted((BACKEND_DIR / "services").glob("*.py")),
                     *sorted((BACKEND_DIR / "routes").glob("*.py")), *sorted((BACKEND_DIR / "core").glob("*.py")),
                     BACKEND_DIR / "scripts" / "import_programs_emulator.py"]:
            self.assertNotIn("execute_catalogue_2027", path.read_text(encoding="utf-8"), path.name)

    def test_t101_protections_are_intact(self):
        blockers, document = planner.assess_t101(SOURCES.draft, planner.t101_entry(SOURCES.manifest), SOURCES.reviewed)
        self.assertEqual(len(blockers), 4)
        self.assertIsNone(document)
        self.assertEqual(SOURCES.draft["DRAFT_STATUS"], "DRAFT — NOT FOR IMPORT")


if __name__ == "__main__":
    unittest.main()
