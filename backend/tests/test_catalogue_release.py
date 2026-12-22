# backend/tests/test_catalogue_release.py
"""
M6-2: the cloud-capable 2027 catalogue release migration (scripts/catalogue_2027_release.py).

Run from backend/:  python -m unittest tests.test_catalogue_release -v

Safety: an in-memory Firestore fake (atomic batches, update-time preconditions, DELETE_FIELD); credentials are fake
objects; temporary files live in the system temporary directory (outside the repository). No Firebase app,
emulator, network or credential is used.
"""
import copy
import datetime
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from google.api_core import exceptions as google_exceptions  # noqa: E402
from google.cloud.firestore import DELETE_FIELD  # noqa: E402

from scripts import catalogue_2027_release as release  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402

TRANSFORMATION = release.build_transformation()
EMULATOR_ENV = {"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8181"}
PROJECT = "demo-route2unikl-disposable"


class FakeSnapshot:
    def __init__(self, doc_id, data, update_time):
        self.id, self._data, self.update_time = doc_id, data, update_time

    def to_dict(self):
        return copy.deepcopy(self._data)


class FakeBatch:
    def __init__(self, client):
        self.client, self.ops = client, []

    def update(self, ref, fields, option=None):
        self.ops.append((ref.id, fields, option))

    def commit(self, retry=None, timeout=None):
        self.client.commits += 1
        hook = self.client.commit_hook
        if hook == "reject":
            raise google_exceptions.FailedPrecondition("injected rejection")
        if hook == "lost_before":
            raise google_exceptions.DeadlineExceeded("injected timeout, nothing applied")
        for doc_id, _, option in self.ops:                       # all preconditions first: atomic
            if doc_id not in self.client.docs or option is None \
                    or option.last_update_time != self.client.docs[doc_id][1]:
                raise google_exceptions.FailedPrecondition("update_time mismatch")
        for doc_id, fields, _ in self.ops:
            data = copy.deepcopy(self.client.docs[doc_id][0])
            for name, value in fields.items():
                if value is DELETE_FIELD:
                    data.pop(name, None)
                else:
                    data[name] = copy.deepcopy(value)
            if hook == "corrupt" and doc_id == release.M101_ID:
                data["title"] = "Unexpected"
            self.client.put(doc_id, data)
        if hook == "lost_after":
            raise google_exceptions.DeadlineExceeded("injected timeout after applying")
        return [SimpleNamespace(update_time=None)]


class FakeClient:
    def __init__(self, documents, project=PROJECT, database="(default)", emulator_host="127.0.0.1:8181"):
        self.project, self._database, self._emulator_host = project, database, emulator_host
        self._target = "firestore.googleapis.com" if emulator_host is None else emulator_host
        self.docs, self.clock, self.commits, self.commit_hook = {}, 0, 0, None
        for doc_id, data in documents.items():
            self.put(doc_id, data)

    def put(self, doc_id, data):
        self.clock += 1
        self.docs[doc_id] = (copy.deepcopy(data), datetime.datetime(2026, 12, 16, tzinfo=datetime.timezone.utc)
                             + datetime.timedelta(microseconds=self.clock))

    def contents(self):
        return {k: copy.deepcopy(v[0]) for k, v in self.docs.items()}

    def collection(self, name):
        assert name == "programs", name
        client = self

        class Collection:
            def document(self, doc_id):
                return SimpleNamespace(id=doc_id)

            def stream(self):
                return [FakeSnapshot(k, v[0], v[1]) for k, v in sorted(client.docs.items())]
        return Collection()

    def batch(self):
        return FakeBatch(self)

    def write_option(self, last_update_time=None):
        return SimpleNamespace(last_update_time=last_update_time)


def source_client(**kwargs):
    return FakeClient(copy.deepcopy(TRANSFORMATION.source), **kwargs)


def emulator_target():
    return release.check_target("emulator", PROJECT, "(default)", None, EMULATOR_ENV)


# M6-4 P0B: a synthetic production release authorisation (never committed; patched in for one test at a time).
WRITER = "catalogue-migrator@route2unikl.iam.gserviceaccount.com"
OTHER_WRITER = "route2unikl-runtime@route2unikl.iam.gserviceaccount.com"
RELEASE_ID = "M6-4-P1-TEST"
NOW = datetime.datetime(2026, 12, 23, 1, 0, tzinfo=datetime.timezone.utc)
REMOVE = object()


def authorisation(plan_fingerprint, **changes):
    value = {"id": RELEASE_ID, "plan_fingerprint": plan_fingerprint, "writer_service_account": WRITER,
             "expires_at": "2026-12-24T12:00:00Z"}                     # 35 hours after NOW
    value.update(changes)
    return {name: item for name, item in value.items() if item is not REMOVE}


class TemporaryDirectoryCase(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="m62-release-"))
        self.addCleanup(shutil.rmtree, self.dir, True)

    def planned(self, client, target=None):
        target = target or emulator_target()
        result = release.run_plan(target, self.dir / "plan.json", client, TRANSFORMATION)
        self.assertEqual(result["outcome"], release.PLANNED, result)
        return target, result

    def apply(self, client, target=None, plan=None, **kwargs):
        target = target or emulator_target()
        if plan is None:
            target, plan = self.planned(client, target)
        args = dict(approve=plan["plan_fingerprint"], confirm_project=target.project,
                    confirm_database=target.database, backup_dir=self.dir)
        args.update(kwargs)
        return release.run_apply(target, self.dir / "plan.json", args.pop("approve"), args.pop("confirm_project"),
                                 args.pop("confirm_database"), args.pop("backup_dir"), client, TRANSFORMATION, **args)


class TransformationTests(unittest.TestCase):
    def test_the_production_transformation_is_exactly_the_approved_catalogue(self):
        ops = TRANSFORMATION.operations
        self.assertEqual(len(ops), 35)
        self.assertEqual(sorted(o.kind for o in ops).count("UPDATE"), 34)
        self.assertEqual([o.program_id for o in ops if o.kind == "ARCHIVE"], ["unikl_msi_foundation_science_arts"])
        self.assertEqual(planner.snapshot({k: planner.StoredDocument(v, None)
                                           for k, v in TRANSFORMATION.expected_post.items()}).content_fingerprint,
                         release.EXPECTED_POST_FINGERPRINT)
        self.assertNotIn(release.T101_ID, TRANSFORMATION.expected_post)
        self.assertEqual(release.validate_catalogue(TRANSFORMATION.expected_post), [])

    def test_ids_and_legacy_fields_are_preserved_except_the_approved_m101_title(self):
        self.assertEqual(set(TRANSFORMATION.expected_post), set(TRANSFORMATION.source))
        for doc_id, before in TRANSFORMATION.source.items():
            after = TRANSFORMATION.expected_post[doc_id]
            changed = sorted(n for n in before if after.get(n) != before[n])
            self.assertEqual(changed, ["title"] if doc_id == release.M101_ID else [], doc_id)
            added = sorted(set(after) - set(before))
            self.assertTrue(set(added) <= set(release.RELEASE_FIELDS), doc_id)
        statuses = [d["status"] for d in TRANSFORMATION.expected_post.values()]
        self.assertEqual((statuses.count("active"), statuses.count("archived")), (34, 1))

    def test_only_reviewed_rule_states_and_unique_codes(self):
        codes = [d.get("programme_code") for d in TRANSFORMATION.expected_post.values() if d["status"] == "active"]
        self.assertEqual(len(codes), len(set(codes)))
        states = {d["eligibility"]["verification"]["status"] for d in TRANSFORMATION.expected_post.values()
                  if d["status"] == "active"}
        self.assertTrue(states <= {"provisional", "incomplete"})

    def test_a_changed_source_or_unapproved_artefact_is_refused(self):
        sources = release.executor.load_sources()
        changed = sources._replace(baseline=[{**r, "title": r["title"] + " (edited)"} if i == 0 else r
                                             for i, r in enumerate(sources.baseline)])
        with self.assertRaises(release.Refused):
            release.build_transformation(changed)
        reviewed = copy.deepcopy(sources.reviewed)
        reviewed["programmes"][0]["eligibility"]["revision"] = 999
        with self.assertRaises(release.Refused):
            release.build_transformation(sources._replace(reviewed=reviewed))


class ClassificationTests(unittest.TestCase):
    def fresh(self, documents):
        return {k: release.Fresh(v, None) for k, v in documents.items()}

    def test_states(self):
        self.assertEqual(release.classify(self.fresh(TRANSFORMATION.source), TRANSFORMATION)[0], release.STATE_SOURCE)
        self.assertEqual(release.classify(self.fresh(TRANSFORMATION.expected_post), TRANSFORMATION)[0],
                         release.STATE_MIGRATED)
        partial = copy.deepcopy(TRANSFORMATION.source)
        first = sorted(partial)[0]
        partial[first] = copy.deepcopy(TRANSFORMATION.expected_post[first])
        state, reasons = release.classify(self.fresh(partial), TRANSFORMATION)
        self.assertEqual(state, release.STATE_DIVERGENT)
        self.assertIn("partially migrated", " ".join(reasons))
        extra = {**copy.deepcopy(TRANSFORMATION.source), "unikl_test_extra": {"title": "x"}}
        self.assertIn("unexpected documents", " ".join(release.classify(self.fresh(extra), TRANSFORMATION)[1]))
        missing = copy.deepcopy(TRANSFORMATION.source)
        missing.pop(first)
        self.assertIn("missing documents", " ".join(release.classify(self.fresh(missing), TRANSFORMATION)[1]))
        edited = copy.deepcopy(TRANSFORMATION.source)
        edited[first]["short_description"] = "edited"
        self.assertEqual(release.classify(self.fresh(edited), TRANSFORMATION)[0], release.STATE_DIVERGENT)


class TargetIsolationTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="m62-cred-"))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.key = self.dir / "key.json"
        self.key.write_text("{}", encoding="utf-8")

    def refused(self, *args, env=None):
        with self.assertRaises(release.Refused) as ctx:
            release.check_target(*args, environ=env if env is not None else {})
        return " ".join(ctx.exception.reasons)

    def test_emulator_mode(self):
        self.assertEqual(emulator_target().emulator_host, "127.0.0.1:8181")
        self.assertIn("loopback", self.refused("emulator", PROJECT, "(default)", None, env={"FIRESTORE_EMULATOR_HOST": "10.0.0.5:8080"}))
        self.assertIn("demo-", self.refused("emulator", "route2unikl", "(default)", None, env=EMULATOR_ENV))
        self.assertIn("no credentials", self.refused("emulator", PROJECT, "(default)", str(self.key), env=EMULATOR_ENV))

    def test_staging_and_production_identity(self):
        key = str(self.key)
        self.assertEqual(release.check_target("staging", "route2unikl-staging", "(default)", key, {}).mode, "staging")
        self.assertIn("never route2unikl", self.refused("staging", "route2unikl", "(default)", key))
        self.assertIn("never route2unikl", self.refused("staging", "demo-route2unikl", "(default)", key))
        self.assertIn("exactly route2unikl", self.refused("production", "route2unikl-staging", "(default)", key))
        self.assertIn("emulator variables", self.refused("production", "route2unikl", "(default)", key,
                                                         env={"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"}))
        self.assertIn("--credentials", self.refused("production", "route2unikl", "(default)", None))
        self.assertIn("GOOGLE_APPLICATION_CREDENTIALS", self.refused(
            "staging", "route2unikl-staging", "(default)", key, env={"GOOGLE_APPLICATION_CREDENTIALS": key}))
        self.assertIn("outside the repository", self.refused(
            "staging", "route2unikl-staging", "(default)", str(BACKEND_DIR / "main.py")))
        self.assertIn("--database", self.refused("staging", "route2unikl-staging", "Bad DB", key))
        self.assertIn("--mode", self.refused("cloud", "route2unikl-staging", "(default)", key))

    def test_credentials_must_belong_to_the_target_project(self):
        target = release.check_target("staging", "route2unikl-staging", "(default)", str(self.key), {})
        good = SimpleNamespace(service_account_email="migrator@route2unikl-staging.iam.gserviceaccount.com")
        self.assertIs(release.load_credentials(target, lambda p, scopes: (good, None)), good)
        for bad in (SimpleNamespace(service_account_email="x@route2unikl.iam.gserviceaccount.com"),
                    SimpleNamespace(),                                          # a user credential
                    SimpleNamespace(service_account_email="migrator@route2unikl-staging.iam.gserviceaccount.com",
                                    quota_project_id="route2unikl")):
            with self.assertRaises(release.Refused):
                release.load_credentials(target, lambda p, scopes, c=bad: (c, None))

    def test_the_client_must_target_the_checked_endpoint(self):
        target = release.check_target("staging", "route2unikl-staging", "(default)", str(self.key), {})
        good = FakeClient({}, project="route2unikl-staging", emulator_host=None)
        release.verify_client(good, target)
        for change in ({"project": "route2unikl"}, {"_database": "other"}, {"_emulator_host": "127.0.0.1:8080"},
                       {"_target": "evil.example.test"}):
            client = FakeClient({}, project="route2unikl-staging", emulator_host=None)
            for k, v in change.items():
                setattr(client, k, v)
            with self.assertRaises(release.Refused):
                release.verify_client(client, target)


class PlanAndApplyTests(TemporaryDirectoryCase):
    def test_dry_run_writes_a_bound_plan_and_nothing_else(self):
        client = source_client()
        before = client.contents()
        _, result = self.planned(client)
        self.assertEqual(client.contents(), before)
        self.assertEqual(client.commits, 0)
        plan = json.loads((self.dir / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual(plan["counts"], {"documents": 35, "updates": 34, "archives": 1, "creates": 0,
                                          "expected_active": 34, "expected_archived": 1})
        self.assertEqual(len(plan["source"]["update_times"]), 35)
        self.assertEqual(plan["transformation"]["expected_post_fingerprint"], release.EXPECTED_POST_FINGERPRINT)
        inside = BACKEND_DIR / "plan-should-not-exist.json"
        with self.assertRaises(release.Refused):
            release.run_plan(emulator_target(), inside, client, TRANSFORMATION)
        self.assertFalse(inside.exists())

    def test_apply_migrates_verifies_backs_up_and_reruns_idempotently(self):
        client = source_client()
        result = self.apply(client)
        self.assertEqual(result["outcome"], release.COMMITTED_VERIFIED, result)
        self.assertEqual(client.contents(), TRANSFORMATION.expected_post)
        self.assertEqual(result["post_content_fingerprint"], release.EXPECTED_POST_FINGERPRINT)
        backup = json.loads(Path(result["backup_path"]).read_text(encoding="utf-8"))
        self.assertEqual(release.read_backup_documents(backup), TRANSFORMATION.source)
        commits = client.commits
        again = self.apply(client, plan={"plan_fingerprint": result["plan_fingerprint"]})
        self.assertEqual(again["outcome"], release.ALREADY_MIGRATED)
        self.assertEqual(client.commits, commits, "an idempotent rerun writes nothing")

    def test_invalid_execution_conditions_are_refused_before_any_write(self):
        client = source_client()
        target, plan = self.planned(client)
        for kwargs, text in (({"approve": "0" * 64}, "approve"), ({"confirm_project": "demo-other"}, "confirm"),
                             ({"backup_dir": BACKEND_DIR}, "outside the repository")):
            with self.assertRaises(release.Refused) as ctx:
                self.apply(client, target, plan, **kwargs)
            self.assertIn(text, " ".join(ctx.exception.reasons))
        edited = json.loads((self.dir / "plan.json").read_text(encoding="utf-8"))
        edited["operations"][0]["new"] = {}
        (self.dir / "plan.json").write_text(json.dumps(edited), encoding="utf-8")
        with self.assertRaises(release.Refused):
            self.apply(client, target, plan)
        self.assertEqual(client.commits, 0)
        self.assertEqual(client.contents(), TRANSFORMATION.source)

    def test_a_plan_for_another_target_is_refused(self):
        client = source_client()
        target, plan = self.planned(client)
        other = target._replace(project="demo-other-project")
        with self.assertRaises(release.Refused):
            self.apply(client, other, plan, confirm_project="demo-other-project")

    def test_stale_source_and_concurrent_changes_are_refused(self):
        client = source_client()
        target, plan = self.planned(client)
        first = sorted(client.docs)[0]
        client.put(first, client.docs[first][0])                  # same content, new update time
        with self.assertRaises(release.Refused) as ctx:
            self.apply(client, target, plan)
        self.assertEqual(ctx.exception.outcome, release.STALE_PLAN)
        client2 = source_client()
        shutil.rmtree(self.dir)
        self.dir.mkdir()
        target, plan = self.planned(client2)
        with self.assertRaises(release.Refused) as ctx:
            self.apply(client2, target, plan, before_commit=lambda: client2.put(first, client2.docs[first][0]))
        self.assertEqual(ctx.exception.outcome, release.STALE_PLAN)
        self.assertEqual(client2.commits, 0)
        self.assertEqual(client2.contents(), TRANSFORMATION.source)

    def test_a_divergent_or_partially_migrated_collection_is_never_touched(self):
        client = source_client()
        target, plan = self.planned(client)
        first = sorted(client.docs)[0]
        client.put(first, TRANSFORMATION.expected_post[first])
        with self.assertRaises(release.Refused) as ctx:
            self.apply(client, target, plan)
        self.assertEqual(ctx.exception.outcome, release.DIVERGENT)
        self.assertEqual(release.EXIT_BY_OUTCOME[release.DIVERGENT], release.EXIT_MANUAL)
        self.assertEqual(client.commits, 0)

    def test_injected_commit_failures_never_leave_an_accepted_state_silently(self):
        cases = {"reject": (release.COMMIT_REJECTED, TRANSFORMATION.source),
                 "lost_before": (release.NOT_APPLIED, TRANSFORMATION.source),
                 "lost_after": (release.COMMITTED_VERIFIED, TRANSFORMATION.expected_post),
                 "corrupt": (release.COMMITTED_VERIFICATION_FAILED, None)}
        for hook, (outcome, contents) in cases.items():
            with self.subTest(hook=hook):
                shutil.rmtree(self.dir)
                self.dir.mkdir()
                client = source_client()
                client.commit_hook = hook
                result = self.apply(client)
                self.assertEqual(result["outcome"], outcome, result)
                if contents is not None:
                    self.assertEqual(client.contents(), contents)
                if hook == "corrupt":
                    self.assertEqual(release.EXIT_BY_OUTCOME[result["outcome"]], release.EXIT_MANUAL)
                records = list(self.dir.glob("*-apply-record.json"))
                self.assertEqual(len(records), 1, "every applied or attempted run leaves a record")

    def test_a_rejection_after_a_concurrent_change_is_reported_as_rejected_not_success(self):
        client = source_client()
        target, plan = self.planned(client)
        first = sorted(client.docs)[0]
        original = release.executor.commit_once

        def concurrent(batch):                       # another writer changes a programme just before the commit
            client.put(first, {**client.docs[first][0], "short_description": "Concurrent"})
            return original(batch)                   # the fake then rejects the stale precondition, as Firestore does
        with mock.patch.object(release.executor, "commit_once", side_effect=concurrent):
            result = self.apply(client, target, plan)
        self.assertEqual(result["outcome"], release.COMMIT_REJECTED, result)
        self.assertIn("changed by another writer", " ".join(result["notes"]))
        self.assertEqual(release.EXIT_BY_OUTCOME[result["outcome"]], release.EXIT_REFUSED)
        self.assertEqual(client.docs[first][0]["short_description"], "Concurrent")
        self.assertEqual({k: v for k, v in client.contents().items() if k != first},
                         {k: v for k, v in TRANSFORMATION.source.items() if k != first})

    def test_backup_failure_stops_before_any_write(self):
        client = source_client()
        target, plan = self.planned(client)
        with mock.patch.object(release, "read_backup_documents", return_value={}):
            with self.assertRaises(release.Refused) as ctx:
                self.apply(client, target, plan)
        self.assertEqual(ctx.exception.outcome, release.BACKUP_FAILED)
        self.assertEqual(client.commits, 0)
        with self.assertRaises(release.Refused):
            self.apply(client, target, plan, backup_dir=self.dir / "missing")

    def test_production_apply_and_rollback_are_locked(self):
        key = self.dir / "key.json"
        key.write_text("{}", encoding="utf-8")
        target = release.check_target("production", "route2unikl", "(default)", str(key), {})
        client = source_client(project="route2unikl", emulator_host=None)
        target, plan = self.planned(client, target)                   # a read-only production dry run is possible
        with self.assertRaises(release.Refused) as ctx:
            self.apply(client, target, plan, release_id="anything")
        self.assertIn("LOCKED", " ".join(ctx.exception.reasons))
        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation("f" * 64)):
            with self.assertRaises(release.Refused) as ctx:
                self.apply(client, target, plan, release_id=RELEASE_ID, writer=WRITER, now=NOW)   # names another plan
            self.assertIn("not the one named", " ".join(ctx.exception.reasons))
        self.assertEqual(client.commits, 0)
        self.assertIsNone(release.PRODUCTION_RELEASE_AUTHORISATION)


class ProductionAuthorisationTests(TemporaryDirectoryCase):
    """M6-4 P0B: strict, writer-bound, expiring production authorisation and plan-bound production rollback.
    Every production client here is the in-memory fake; the committed constant stays None (patched per test)."""

    def production(self):
        key = self.dir / "key.json"
        key.write_text("{}", encoding="utf-8")
        target = release.check_target("production", "route2unikl", "(default)", str(key), {})
        client = source_client(project="route2unikl", emulator_host=None)
        target, plan = self.planned(client, target)
        return target, client, plan

    def authorised_apply(self, target, client, plan):
        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation(plan["plan_fingerprint"])):
            result = self.apply(client, target, plan, release_id=RELEASE_ID, writer=WRITER, now=NOW)
        self.assertEqual(result["outcome"], release.COMMITTED_VERIFIED, result)
        return Path(result["backup_path"]), result["backup_sha256"], plan["plan_fingerprint"]

    def rollback(self, target, client, path, sha, **kwargs):
        args = dict(release_id=RELEASE_ID, writer=WRITER, now=NOW)
        args.update(kwargs)
        return release.run_rollback(target, path, sha, target.project, target.database, client, TRANSFORMATION, **args)

    def refused(self, call, text):
        with self.assertRaises(release.Refused) as ctx:
            call()
        self.assertIn(text, " ".join(ctx.exception.reasons))

    def test_the_committed_constant_is_none_and_production_writes_are_refused_by_default(self):
        self.assertIsNone(release.PRODUCTION_RELEASE_AUTHORISATION)
        target, client, plan = self.production()
        self.refused(lambda: self.apply(client, target, plan, release_id=RELEASE_ID, writer=WRITER, now=NOW), "LOCKED")
        path, sha, _ = self.authorised_apply(target, client, plan)           # a patched authorisation only
        commits = client.commits
        self.refused(lambda: self.rollback(target, client, path, sha), "LOCKED")    # constant back to None
        self.assertEqual(client.commits, commits)
        self.assertEqual(client.contents(), TRANSFORMATION.expected_post)

    def test_the_authorisation_shape_is_strict(self):
        fp = "a" * 64
        self.assertEqual(release.validate_authorisation(authorisation(fp), NOW), [])
        self.assertEqual(release.validate_authorisation(authorisation(fp, expires_at="2026-12-25T01:00:00Z"), NOW), [],
                         "exactly 48 hours ahead is accepted")
        bad = {
            "must be a dictionary": [None, [], "M6-4-P1-TEST", ()],
            "missing fields": [authorisation(fp, expires_at=REMOVE), authorisation(fp, writer_service_account=REMOVE), {}],
            "unknown fields": [{**authorisation(fp), "backup_sha256": "0" * 64}, {**authorisation(fp), "scope": "*"}],
            "id must be a release ID": [authorisation(fp, id=""), authorisation(fp, id="a b"), authorisation(fp, id=7),
                   authorisation(fp, id="x" * 65), authorisation(fp, id="-leading")],
            "plan_fingerprint": [authorisation("A" * 64), authorisation("a" * 63), authorisation("a" * 65),
                                 authorisation("g" * 64), authorisation(None), authorisation("a" * 64 + "\n")],
            "writer_service_account": [
                authorisation(fp, writer_service_account="m@route2unikl-staging.iam.gserviceaccount.com"),
                authorisation(fp, writer_service_account="migrator@example.com"),
                authorisation(fp, writer_service_account="migrator@route2unikl.iam.gserviceaccount.com.evil.example"),
                authorisation(fp, writer_service_account="migrator@route2unikl.iam.gserviceaccount.com\n"),
                authorisation(fp, writer_service_account="Migrator@route2unikl.iam.gserviceaccount.com"),
                authorisation(fp, writer_service_account="*@route2unikl.iam.gserviceaccount.com"),
                authorisation(fp, writer_service_account="123456-compute@developer.gserviceaccount.com")],
            "expires_at must be": [authorisation(fp, expires_at="2026-12-24T12:00:00"),
                                   authorisation(fp, expires_at="2026-12-24T12:00:00+00:00"),
                                   authorisation(fp, expires_at="2026-13-24T12:00:00Z"),
                                   authorisation(fp, expires_at="2026-12-24 12:00:00Z"),
                                   authorisation(fp, expires_at=1798110000)],
            "expired": [authorisation(fp, expires_at="2026-12-23T01:00:00Z"),
                        authorisation(fp, expires_at="2026-12-22T00:00:00Z")],
            "more than 48 hours": [authorisation(fp, expires_at="2026-12-25T01:00:01Z"),
                                   authorisation(fp, expires_at="2099-01-01T00:00:00Z")],
        }
        for text, values in bad.items():
            for value in values:
                problems = release.validate_authorisation(value, NOW)
                self.assertTrue(problems and text in " ".join(problems), (text, value, problems))
        self.assertIn("timezone-aware", " ".join(release.validate_authorisation(authorisation(fp), NOW.replace(tzinfo=None))))

    def test_production_apply_needs_the_exact_release_writer_plan_and_an_unexpired_authorisation(self):
        target, client, plan = self.production()
        fp = plan["plan_fingerprint"]
        cases = (
            (authorisation(fp), dict(release_id="M6-4-P1-OTHER"), "does not name the committed release"),
            (authorisation(fp), dict(release_id=None), "does not name the committed release"),
            (authorisation(fp), dict(writer=None), "writer identity"),
            (authorisation(fp), dict(writer=OTHER_WRITER), "writer identity"),
            (authorisation(fp, writer_service_account=OTHER_WRITER), dict(), "writer identity"),
            (authorisation("b" * 64), dict(), "not the one named"),
            (authorisation(fp), dict(now=datetime.datetime(2026, 12, 24, 12, 0, tzinfo=datetime.timezone.utc)), "expired"),
            (authorisation(fp, expires_at="2027-01-30T00:00:00Z"), dict(), "more than 48 hours"),
            ({**authorisation(fp), "backup_sha256": "0" * 64}, dict(), "unknown fields"),
            (authorisation(fp, writer_service_account="m@route2unikl-staging.iam.gserviceaccount.com"), dict(), "invalid"),
        )
        for value, overrides, text in cases:
            kwargs = dict(release_id=RELEASE_ID, writer=WRITER, now=NOW)
            kwargs.update(overrides)
            with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", value):
                self.refused(lambda: self.apply(client, target, plan, **kwargs), text)
        self.assertEqual(client.commits, 0)
        self.assertEqual(client.contents(), TRANSFORMATION.source)
        self.assertEqual(list(self.dir.glob("catalogue-release-backup-*")), [], "refused before any backup")
        self.authorised_apply(target, client, plan)
        self.assertEqual(client.contents(), TRANSFORMATION.expected_post)

    def test_a_production_authorisation_never_applies_to_another_project(self):
        other = release.Target(release.MODE_PRODUCTION, "route2unikl-staging", "(default)", None, "x")
        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation("a" * 64)):
            self.refused(lambda: release._production_lock(other, RELEASE_ID, WRITER, "a" * 64, NOW),
                         "applies only to route2unikl")
        self.assertIn("exactly route2unikl", " ".join(
            self._refusal(lambda: release.check_target("production", "route2unikl-staging", "(default)",
                                                       str(self.dir / "key.json"), {}))))

    def _refusal(self, call):
        with self.assertRaises(release.Refused) as ctx:
            call()
        return ctx.exception.reasons

    def test_plan_bound_production_rollback_restores_the_source(self):
        target, client, plan = self.production()
        path, sha, fp = self.authorised_apply(target, client, plan)
        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation(fp)):
            result = self.rollback(target, client, path, sha)
        self.assertEqual(result["outcome"], release.ROLLED_BACK_VERIFIED, result)
        self.assertEqual(client.contents(), TRANSFORMATION.source)

    def test_production_rollback_refusals(self):
        target, client, plan = self.production()
        path, sha, fp = self.authorised_apply(target, client, plan)
        commits = client.commits
        record = path.with_name(path.stem + "-apply-record.json")
        original_record = record.read_text(encoding="utf-8")
        import hashlib

        def copy_backup(name, **changes):
            data = json.loads(path.read_text(encoding="utf-8"))
            data.update(changes)
            copied = self.dir / name
            copied.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
            return copied, hashlib.sha256(copied.read_bytes()).hexdigest()

        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation(fp)):
            self.refused(lambda: self.rollback(target, client, path, "0" * 64), "SHA-256")          # wrong hash
            self.refused(lambda: self.rollback(target, client, path, sha, writer=OTHER_WRITER), "writer identity")
            self.refused(lambda: self.rollback(target, client, path, sha, release_id="M6-4-P1-OTHER"), "committed release")
            self.refused(lambda: self.rollback(target, client, path, sha, now=datetime.datetime(
                2026, 12, 25, 0, 0, tzinfo=datetime.timezone.utc)), "expired")
            # A backup claiming another plan (hash recomputed): not the authorised plan.
            other, other_sha = copy_backup("other-plan.json", plan_fingerprint="c" * 64)
            self.refused(lambda: self.rollback(target, client, other, other_sha), "not the one named")
            # Provenance: the apply record must show a verified apply of this plan with this backup and hash.
            record.unlink()
            self.refused(lambda: self.rollback(target, client, path, sha), "apply record")
            for change in ({"plan_fingerprint": "d" * 64}, {"backup_sha256": "e" * 64}, {"outcome": "outcome_unknown"},
                           {"backup": "another-backup.json"}):
                record.write_text(json.dumps({**json.loads(original_record), **change}), encoding="utf-8")
                self.refused(lambda: self.rollback(target, client, path, sha), "apply record")
            record.write_text(original_record, encoding="utf-8")
            # An internally inconsistent backup (recorded fingerprint altered, hash recomputed, record matching it).
            bad, bad_sha = copy_backup("inconsistent.json", content_fingerprint="f" * 64)
            bad.with_name(bad.stem + "-apply-record.json").write_text(json.dumps(
                {**json.loads(original_record), "backup": bad.name, "backup_sha256": bad_sha}), encoding="utf-8")
            self.refused(lambda: self.rollback(target, client, bad, bad_sha), "content fingerprint")
        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation("c" * 64)):
            self.refused(lambda: self.rollback(target, client, path, sha), "not the one named")    # another plan named
        self.assertEqual(client.commits, commits, "no rollback was committed")
        self.assertEqual(client.contents(), TRANSFORMATION.expected_post)

    def test_production_rollback_of_an_edited_catalogue_is_refused_and_writes_nothing(self):
        target, client, plan = self.production()
        path, sha, fp = self.authorised_apply(target, client, plan)
        first = sorted(client.docs)[0]
        edited = {**client.docs[first][0], "short_description": "Edited after the migration"}
        client.put(first, edited)
        commits = client.commits
        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation(fp)):
            with self.assertRaises(release.Refused) as ctx:
                self.rollback(target, client, path, sha)
        self.assertEqual(ctx.exception.outcome, release.DIVERGENT)
        self.assertEqual(client.commits, commits)
        self.assertEqual(client.docs[first][0], edited)

    def test_staging_and_emulator_refuse_a_release_authorisation_and_are_otherwise_unchanged(self):
        client = source_client()
        target, plan = self.planned(client)
        self.refused(lambda: self.apply(client, target, plan, release_id=RELEASE_ID), "only in production mode")
        self.assertEqual(client.commits, 0)
        with mock.patch.object(release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation(plan["plan_fingerprint"])):
            result = self.apply(client, target, plan)                  # emulator: the authorisation plays no part
        self.assertEqual(result["outcome"], release.COMMITTED_VERIFIED, result)
        key = self.dir / "key.json"
        key.write_text("{}", encoding="utf-8")

        def never_connect(**kwargs):
            raise AssertionError("no client may be created")
        loader = lambda path, scopes: (SimpleNamespace(service_account_email=WRITER), None)  # noqa: E731
        base = ["--mode", "staging", "--project", "route2unikl-staging", "--database", "(default)", "--credentials",
                str(key), "--confirm-project", "route2unikl-staging", "--confirm-database", "(default)",
                "--expect-service-account", "staging-migrator@route2unikl-staging.iam.gserviceaccount.com",
                "--release-authorisation", RELEASE_ID]
        with mock.patch.dict("os.environ", {}, clear=True):
            for command in (["apply", "--plan", "p.json", "--approve-plan-fingerprint", "0" * 64, "--backup-dir",
                             str(self.dir)], ["rollback", "--backup", "b.json", "--approve-backup-sha256", "0" * 64]):
                code, result = release.run([command[0], *base, *command[1:]], client_factory=never_connect, loader=loader)
                self.assertEqual((code, result["outcome"]), (1, release.REFUSED), result)
                self.assertIn("only in production mode", " ".join(result["reasons"]))

    def test_cli_production_apply_binds_the_writer_identity(self):
        target, client, plan = self.production()
        key = self.dir / "key.json"
        identity = {"email": OTHER_WRITER}
        loader = lambda path, scopes: (SimpleNamespace(service_account_email=identity["email"]), None)  # noqa: E731
        expires = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
        args = ["apply", "--mode", "production", "--project", "route2unikl", "--database", "(default)", "--credentials",
                str(key), "--plan", str(self.dir / "plan.json"), "--approve-plan-fingerprint", plan["plan_fingerprint"],
                "--confirm-project", "route2unikl", "--confirm-database", "(default)", "--backup-dir", str(self.dir),
                "--release-authorisation", RELEASE_ID]
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch.object(
                release, "PRODUCTION_RELEASE_AUTHORISATION", authorisation(plan["plan_fingerprint"], expires_at=expires)):
            # Credentials that really are another account of the project, named as the expected identity: refused.
            code, result = release.run(args + ["--expect-service-account", OTHER_WRITER],
                                       client_factory=lambda **kw: client, loader=loader)
            self.assertEqual((code, result["outcome"]), (1, release.REFUSED), result)
            self.assertIn("writer identity", " ".join(result["reasons"]))
            self.assertEqual(client.commits, 0)
            identity["email"] = WRITER
            code, result = release.run(args + ["--expect-service-account", WRITER],
                                       client_factory=lambda **kw: client, loader=loader)
        self.assertEqual((code, result["outcome"]), (0, release.COMMITTED_VERIFIED), result)
        self.assertEqual(client.contents(), TRANSFORMATION.expected_post)


class RollbackTests(TemporaryDirectoryCase):
    def migrated(self):
        client = source_client()
        result = self.apply(client)
        self.assertEqual(result["outcome"], release.COMMITTED_VERIFIED)
        return client, Path(result["backup_path"]), result["backup_sha256"]

    def rollback(self, client, path, sha, **kwargs):
        target = emulator_target()
        return release.run_rollback(target, path, sha, target.project, target.database, client, TRANSFORMATION, **kwargs)

    def test_rollback_restores_the_exact_source_and_is_idempotent(self):
        client, path, sha = self.migrated()
        result = self.rollback(client, path, sha)
        self.assertEqual(result["outcome"], release.ROLLED_BACK_VERIFIED, result)
        self.assertEqual(client.contents(), TRANSFORMATION.source)
        self.assertTrue(all("status" not in d for d in client.contents().values()))
        self.assertEqual(self.rollback(client, path, sha)["outcome"], release.ALREADY_RESTORED)

    def test_rollback_refuses_changed_records_wrong_or_tampered_backups(self):
        client, path, sha = self.migrated()
        with self.assertRaises(release.Refused):
            self.rollback(client, path, "0" * 64)
        tampered = self.dir / "tampered.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["documents"][0]["data"]["v"]["title"] = {"t": "string", "v": "Changed"}
        tampered.write_text(json.dumps(data), encoding="utf-8")
        import hashlib
        with self.assertRaises(release.Refused):
            self.rollback(client, tampered, hashlib.sha256(tampered.read_bytes()).hexdigest())
        first = sorted(client.docs)[0]
        changed = {**client.docs[first][0], "short_description": "Edited after the migration"}
        client.put(first, changed)
        with self.assertRaises(release.Refused) as ctx:
            self.rollback(client, path, sha)
        self.assertEqual(ctx.exception.outcome, release.DIVERGENT)
        self.assertEqual(client.docs[first][0], changed, "never overwritten by a rollback")

    def test_a_rejected_rollback_leaves_the_migrated_catalogue(self):
        client, path, sha = self.migrated()
        client.commit_hook = "reject"
        result = self.rollback(client, path, sha)
        self.assertEqual(result["outcome"], release.COMMIT_REJECTED)
        self.assertEqual(client.contents(), TRANSFORMATION.expected_post)


class CommandLineTests(TemporaryDirectoryCase):
    def test_cli_plan_and_locked_production_apply(self):
        key = self.dir / "key.json"
        key.write_text("{}", encoding="utf-8")
        client = source_client(project="route2unikl", emulator_host=None)
        loader = lambda path, scopes: (SimpleNamespace(service_account_email="m@route2unikl.iam.gserviceaccount.com"), None)
        with mock.patch.dict("os.environ", {}, clear=True):
            code, result = release.run(["plan", "--mode", "production", "--project", "route2unikl", "--database",
                                        "(default)", "--credentials", str(key), "--plan-out", str(self.dir / "p.json")],
                                       client_factory=lambda **kw: client, loader=loader)
            self.assertEqual((code, result["outcome"]), (0, release.PLANNED), result)
            code, result = release.run(["apply", "--mode", "production", "--project", "route2unikl", "--database",
                                        "(default)", "--credentials", str(key), "--plan", str(self.dir / "p.json"),
                                        "--approve-plan-fingerprint", result["plan_fingerprint"],
                                        "--confirm-project", "route2unikl", "--confirm-database", "(default)",
                                        "--backup-dir", str(self.dir)], client_factory=lambda **kw: client, loader=loader)
        self.assertEqual((code, result["outcome"]), (1, release.REFUSED))
        self.assertEqual(client.commits, 0)
        self.assertEqual(client.contents(), TRANSFORMATION.source)


    def test_staging_apply_and_rollback_need_the_exact_writer_identity(self):
        """M6-3E: outside emulator mode only --expect-service-account may write (never e.g. the runtime account)."""
        key = self.dir / "key.json"
        key.write_text("{}", encoding="utf-8")
        migrator = "staging-migrator@route2unikl-staging.iam.gserviceaccount.com"
        identity = {"email": "staging-runtime@route2unikl-staging.iam.gserviceaccount.com"}
        loader = lambda path, scopes: (SimpleNamespace(service_account_email=identity["email"]), None)  # noqa: E731
        client = source_client(project="route2unikl-staging", emulator_host=None)
        base = ["--mode", "staging", "--project", "route2unikl-staging", "--database", "(default)", "--credentials", str(key)]
        with mock.patch.dict("os.environ", {}, clear=True):
            code, plan = release.run(["plan", *base, "--plan-out", str(self.dir / "p.json")],
                                     client_factory=lambda **kw: client, loader=loader)
            self.assertEqual(plan["outcome"], release.PLANNED, plan)
            apply = ["apply", *base, "--plan", str(self.dir / "p.json"), "--approve-plan-fingerprint",
                     plan["plan_fingerprint"], "--confirm-project", "route2unikl-staging", "--confirm-database",
                     "(default)", "--backup-dir", str(self.dir)]
            for extra, reason in (([], "needs --expect-service-account"),
                                  (["--expect-service-account", migrator], "not the --expect-service-account")):
                code, result = release.run(apply + extra, client_factory=lambda **kw: client, loader=loader)
                self.assertEqual((code, result["outcome"]), (1, release.REFUSED), result)
                self.assertTrue(any(reason in r for r in result["reasons"]), result)
            self.assertEqual(client.commits, 0)
            identity["email"] = migrator
            code, result = release.run(apply + ["--expect-service-account", migrator],
                                       client_factory=lambda **kw: client, loader=loader)
            self.assertEqual(result["outcome"], release.COMMITTED_VERIFIED, result)
            self.assertEqual(client.contents(), TRANSFORMATION.expected_post)
            code, result = release.run(["rollback", *base, "--backup", "x", "--approve-backup-sha256", "0" * 64,
                                        "--confirm-project", "route2unikl-staging", "--confirm-database", "(default)"],
                                       client_factory=lambda **kw: client, loader=loader)
            self.assertTrue(any("needs --expect-service-account" in r for r in result["reasons"]), result)


if __name__ == "__main__":
    unittest.main()
