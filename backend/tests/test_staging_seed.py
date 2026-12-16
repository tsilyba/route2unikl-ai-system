"""Unit tests for scripts/staging_seed.py (M6-3C). No Firebase app, emulator, network or credential file.

Fixtures are checked against the M6-1 sanitised production structure (counts, field sets, value distributions,
relationships) and for fictional content only; the target checks, classification, apply, resume and conflict paths
run on in-memory fakes of Firestore and Firebase Authentication.
"""
import io
import json
import shutil
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from scripts import catalogue_2027_release as release  # noqa: E402
from scripts import staging_seed as seed  # noqa: E402

FIXTURES = seed.build_fixtures()
PASSWORD_PREFIX = "Synthetic-Unit-Password-"
DISPOSABLE_ENV = {"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8181", "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9199",
                  "GCLOUD_PROJECT": "demo-route2unikl-disposable"}


def long_key(name):
    # The M6-1 inventory shows field names longer than 20 characters as "<key>".
    return "<key>" if len(name) > 20 else name


def field_sets(documents):
    return Counter(tuple(sorted({long_key(k) for k in d})) for d in documents.values())


# ================================================================================================ fixtures
class FixtureShapeTests(unittest.TestCase):
    """The seed reproduces the M6-1 production structure (docs/PROJECT_STATUS.md section 8 AW) exactly."""

    docs = FIXTURES.documents

    def test_counts_and_accounts(self):
        counts = {name: len(self.docs.get(name, {})) for name in seed.TARGET_COUNTS}
        self.assertEqual(counts, seed.TARGET_COUNTS)
        accounts = FIXTURES.accounts
        self.assertEqual(len(accounts), 11)
        self.assertEqual([a.label for a in accounts if a.admin], ["admin"])
        self.assertEqual(sum(a.profile for a in accounts), 7)
        self.assertEqual(sum(1 for a in accounts if not a.admin and not a.profile), 3)
        self.assertEqual(sum(a.email_verified for a in accounts), 4)
        self.assertNotIn(FIXTURES.account("admin").uid, self.docs["users"], "administrator without a profile")
        self.assertEqual(set(self.docs["users"]), {a.uid for a in accounts if a.profile})

    def test_users_match_the_m61_field_sets_and_distributions(self):
        users = self.docs["users"]
        base = ("createdAt", "email", "name", "role")
        full = tuple(sorted(base + ("<key>", "chosenInterests", "currentStep", "hasCompletedProfile",
                                    "hasUploadedResults", "updatedAt")))
        self.assertEqual(field_sets(users), Counter({
            full: 4, tuple(sorted(base)): 1, tuple(sorted(base + ("currentStep", "hasUploadedResults"))): 1,
            tuple(sorted(full + ("interests", "latestAssessmentId"))): 1}))
        self.assertEqual(Counter(u.get("currentStep") for u in users.values() if "currentStep" in u),
                         Counter({4: 4, 3: 1, 2: 1}))
        self.assertEqual(Counter(u["role"] for u in users.values()), Counter({"spm_leaver": 4, "form_4_5": 3}))
        self.assertEqual(sum(u.get("hasViewedRecommendations") is True for u in users.values()), 5)
        self.assertEqual(sum(u.get("hasCompletedPreparationPlan") is True for u in users.values()), 3)
        self.assertEqual(sum(len(u.get("chosenInterests", [])) for u in users.values()), 10)
        self.assertEqual(sum(u.get("hasUploadedResults") is True for u in users.values()), 6)

    def test_results_are_legacy_with_three_self_asserted_verified_records(self):
        results = self.docs["results"]
        self.assertEqual(field_sets(results), Counter({("email", "recordType", "results", "status", "updatedAt",
                                                        "userId", "verificationMethod"): 6}))
        self.assertEqual(Counter(r["status"] for r in results.values()), Counter({"verified": 3, "manual_entry": 3}))
        self.assertEqual(Counter(r["verificationMethod"] for r in results.values()),
                         Counter({"AI_OCR_GEMINI": 3, "MANUAL_ENTRY": 3}))
        self.assertEqual(sum(len(r["results"]) for r in results.values()), 33)
        self.assertTrue(all(uid == r["userId"] for uid, r in results.items()))
        no_profile = [uid for uid in results if uid not in self.docs["users"]]
        self.assertEqual(no_profile, [FIXTURES.account("n1").uid])

    def test_ai_assessments_include_three_orphans(self):
        records = self.docs["ai_assessments"]
        self.assertEqual(field_sets(records), Counter({("academicSnapshot", "answers", "completedAt", "isDemoMode",
                                                        "scoresByPathway", "userId", "userRole"): 11}))
        self.assertEqual(Counter(r["userRole"] for r in records.values()), Counter({"spm_leaver": 6, "form_4_5": 5}))
        self.assertEqual(sum(len(r["academicSnapshot"]) for r in records.values()), 61)
        self.assertEqual(sum(len(r["answers"]) for r in records.values()), 75)
        self.assertTrue(all(isinstance(a["isCorrect"], bool) for r in records.values() for a in r["answers"]))
        self.assertTrue(all(r["isDemoMode"] is True and r["userId"] == uid for uid, r in records.items()))
        accounts = {a.uid for a in FIXTURES.accounts}
        self.assertEqual(sorted(uid for uid in records if uid not in accounts), sorted(FIXTURES.orphan_uids))
        self.assertEqual(len([uid for uid in records if uid not in self.docs["users"]]), 5)
        self.assertEqual(len([a for a in FIXTURES.accounts if a.uid not in records]), 3)

    def test_legacy_sessions_are_pre_batch2_for_one_owner(self):
        sessions = self.docs["assessment_sessions"]
        small = ("attempts", "created_at", "generation_ms", "interests", "model", "questions", "status", "uid")
        self.assertEqual(field_sets(sessions), Counter({
            small: 4, tuple(sorted(small + ("answers", "completed_at", "correct", "scores"))): 1}))
        self.assertEqual(Counter(s["status"] for s in sessions.values()), Counter({"in_progress": 4, "completed": 1}))
        self.assertEqual(sorted(Counter(s["model"] for s in sessions.values()).values()), [2, 3])
        self.assertEqual(sum(len(s["questions"]) for s in sessions.values()), 50)
        self.assertEqual(sum(len(q["options"]) for s in sessions.values() for q in s["questions"]), 200)
        self.assertEqual({s["uid"] for s in sessions.values()}, {FIXTURES.account("s3").uid})
        self.assertTrue(all(doc_id != s["uid"] and "schemaVersion" not in s for doc_id, s in sessions.items()))
        completed = next(s for s in sessions.values() if s["status"] == "completed")
        self.assertEqual(sorted(completed["answers"]), sorted(f"q{i}" for i in range(1, 11)))
        self.assertEqual(completed["correct"], sum(v["correct"] for v in completed["scores"].values()))

    def test_spm_results_and_the_original_catalogue(self):
        spm = self.docs["spm_results"]
        self.assertEqual(field_sets(spm), Counter({("email", "results", "status", "updatedAt", "userId"): 2}))
        self.assertEqual(sum(len(r["results"]) for r in spm.values()), 18)
        self.assertTrue(all(uid == r["userId"] and uid in self.docs["users"] for uid, r in spm.items()))
        programs = self.docs["programs"]
        self.assertEqual(seed.catalogue_fingerprint(programs), release.LEGACY_SOURCE_CONTENT_FINGERPRINT)
        self.assertEqual(programs, release.build_transformation().source, "the original pre-2027 catalogue")
        self.assertFalse(any("status" in p for p in programs.values()), "the migrated catalogue is not seeded")
        self.assertTrue(all(doc_id == p["program_id"] for doc_id, p in programs.items()))

    def test_only_fictional_identities_and_no_account_access(self):
        self.assertNotIn("account_access", self.docs)
        for account in FIXTURES.accounts:
            self.assertTrue(account.uid.startswith("r2uStagingFict") and len(account.uid) == 28)
            self.assertTrue(account.email.startswith("r2u-staging-") and account.email.endswith("@example.test"))
        text = json.dumps(seed._canonical({k: v for k, v in self.docs.items() if k != "programs"}))
        emails = {token.strip('",') for token in text.split() if "@" in token}
        self.assertTrue(emails and all(e.endswith("@example.test") for e in emails), emails)
        self.assertNotIn("gemini-3", text, "no production model label")
        for uid in list(self.docs["users"]) + list(self.docs["ai_assessments"]):
            self.assertTrue(uid.startswith("r2uStagingFict"))

    def test_fixtures_are_deterministic_and_pinned(self):
        self.assertEqual(seed.fixture_fingerprint(seed.build_fixtures()), seed.fixture_fingerprint(FIXTURES))
        # Pinned: any change to the seed is a reviewed change of this value (docs/RELEASE_READINESS_RUNBOOK.md §16).
        self.assertEqual(seed.fixture_fingerprint(FIXTURES), PINNED_FIXTURE_FINGERPRINT)
        self.assertEqual(seed.plan_fingerprint("staging", seed.STAGING_PROJECT, "(default)", FIXTURES),
                         PINNED_STAGING_PLAN_FINGERPRINT)


PINNED_FIXTURE_FINGERPRINT = "7ab3244e9069bf72397935255b5c12007d88701dae02c7b6202d86df3c29526d"
PINNED_STAGING_PLAN_FINGERPRINT = "d7f119617f9567ef2991f76d0c5b55659ff7bc5db9bc3db83d006e6ef2014072"


# ================================================================================================ target checks
class TargetTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="r2u-seed-unit-"))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.credentials = self.folder / "adc.json"
        self.credentials.write_text("{}", encoding="utf-8")

    def refused(self, *args, environ=None, expected=""):
        with self.assertRaises(seed.Refused) as ctx:
            seed.check_target(*args, environ=environ if environ is not None else {})
        self.assertIn(expected, " | ".join(ctx.exception.reasons))

    def test_a_disposable_emulator_is_accepted_and_every_other_emulator_refused(self):
        target = seed.check_target("emulator", "demo-route2unikl-disposable", "(default)", None, DISPOSABLE_ENV)
        self.assertEqual((target.firestore_host, target.auth_host), ("127.0.0.1:8181", "127.0.0.1:9199"))
        disposable = "demo-route2unikl-disposable"
        self.refused("emulator", "demo-route2unikl", "(default)", None, environ={**DISPOSABLE_ENV, "GCLOUD_PROJECT":
                                                                                 "demo-route2unikl"},
                     expected="day-to-day emulator project")
        self.refused("emulator", disposable, "(default)", None,
                     environ={**DISPOSABLE_ENV, "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"}, expected="port 8080")
        self.refused("emulator", disposable, "(default)", None,
                     environ={**DISPOSABLE_ENV, "FIREBASE_AUTH_EMULATOR_HOST": "localhost:9099"}, expected="port 9099")
        self.refused("emulator", disposable, "(default)", None,
                     environ={**DISPOSABLE_ENV, "FIRESTORE_EMULATOR_HOST": "firestore.googleapis.com:443"},
                     expected="loopback")
        self.refused("emulator", "route2unikl", "(default)", None, environ=DISPOSABLE_ENV, expected="production")
        self.refused("emulator", "route2unikl-staging", "(default)", None,
                     environ={**DISPOSABLE_ENV, "GCLOUD_PROJECT": "route2unikl-staging"}, expected="demo-")
        self.refused("emulator", disposable, "(default)", str(self.credentials), environ=DISPOSABLE_ENV,
                     expected="no credentials")
        self.refused("emulator", disposable, "(default)", None,
                     environ={**DISPOSABLE_ENV, "GOOGLE_APPLICATION_CREDENTIALS": "x"}, expected="implicit")
        self.refused("emulator", disposable, "(default)", None,
                     environ={**DISPOSABLE_ENV, "GCLOUD_PROJECT": "demo-other"}, expected="another project")

    def test_staging_is_exactly_the_staging_project_with_explicit_credentials(self):
        creds = str(self.credentials)
        target = seed.check_target("staging", "route2unikl-staging", "(default)", creds, {})
        self.assertEqual((target.project, target.firestore_host), ("route2unikl-staging", None))
        self.refused("staging", "route2unikl", "(default)", creds, expected="production")
        self.refused("staging", "route2unikl-staging-2", "(default)", creds, expected="exactly route2unikl-staging")
        self.refused("staging", "route2unikl-staging", "other-db", creds, expected="(default) database")
        self.refused("staging", "route2unikl-staging", "(default)", None, expected="needs --credentials")
        self.refused("staging", "route2unikl-staging", "(default)", "adc.json", expected="absolute path")
        inside = str(BACKEND_DIR / "scripts" / "staging_seed.py")
        self.refused("staging", "route2unikl-staging", "(default)", inside, expected="outside the repository")
        self.refused("staging", "route2unikl-staging", "(default)", creds,
                     environ={"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8181"}, expected="emulator variables")
        self.refused("staging", "route2unikl-staging", "(default)", creds,
                     environ={"GOOGLE_APPLICATION_CREDENTIALS": creds}, expected="implicit")
        self.refused("staging", "route2unikl-staging", "(default)", creds,
                     environ={"GOOGLE_CLOUD_PROJECT": "route2unikl"}, expected="another project")
        self.refused("production", "route2unikl", "(default)", creds, expected="never seeded")

    def test_credentials_must_be_exactly_an_allowed_staging_identity(self):
        target = seed.check_target("staging", "route2unikl-staging", "(default)", str(self.credentials), {})

        def loader_for(email, quota=None):
            return lambda path, scopes: (SimpleNamespace(service_account_email=email, quota_project_id=quota), None)
        creds = seed.load_credentials(target, (seed.STAGING_MIGRATOR,), loader_for(seed.STAGING_MIGRATOR))
        self.assertEqual(creds.service_account_email, seed.STAGING_MIGRATOR)
        self.assertIsNotNone(seed.load_credentials(target, seed.READERS, loader_for(seed.STAGING_INSPECTOR)))
        for email, quota in ((seed.STAGING_INSPECTOR, None),                         # read-only identity for apply
                             ("staging-runtime@route2unikl-staging.iam.gserviceaccount.com", None),
                             ("staging-migrator@route2unikl.iam.gserviceaccount.com", None),
                             (None, None),                                            # a user credential
                             (seed.STAGING_MIGRATOR, "route2unikl")):
            with self.subTest(email=email, quota=quota), self.assertRaises(seed.Refused):
                seed.load_credentials(target, (seed.STAGING_MIGRATOR,), loader_for(email, quota))

        def broken(path, scopes):
            raise ValueError("secret-content-must-not-leak")
        with self.assertRaises(seed.Refused) as ctx:
            seed.load_credentials(target, seed.READERS, broken)
        self.assertNotIn("secret-content", " ".join(ctx.exception.reasons))


# ================================================================================================ fakes
class FakeAuth:
    def __init__(self, fail_on_create=None):
        self.users, self.passwords, self.fail_on_create, self.calls = {}, {}, fail_on_create, 0

    def list_all(self):
        return list(self.users.values())

    def create(self, account, password):
        self.calls += 1
        if self.fail_on_create is not None and self.calls == self.fail_on_create:
            raise ConnectionError("injected")
        if account.uid in self.users:
            raise ValueError("uid exists")
        self.users[account.uid] = SimpleNamespace(uid=account.uid, email=account.email, disabled=False,
                                                  email_verified=account.email_verified, custom_claims=None)
        self.passwords[account.uid] = password

    def set_admin(self, uid):
        self.users[uid].custom_claims = {"admin": True}


class FakeRef:
    def __init__(self, db, collection, doc_id):
        self.db, self.collection_id, self.id = db, collection, doc_id

    def collections(self):
        return [SimpleNamespace(id=name) for name in self.db.subcollections.get((self.collection_id, self.id), [])]


class FakeCollection:
    def __init__(self, db, name):
        self.db, self.id = db, name

    def stream(self):
        return [SimpleNamespace(id=k, to_dict=lambda v=v: v,
                                reference=FakeRef(self.db, self.id, k))
                for k, v in sorted(self.db.data.get(self.id, {}).items())]

    def document(self, doc_id):
        return FakeRef(self.db, self.id, doc_id)


class FakeBatch:
    def __init__(self, db):
        self.db, self.ops = db, []

    def create(self, ref, data):
        self.ops.append((ref.collection_id, ref.id, data))

    def commit(self):
        self.db.commits += 1
        if self.db.fail_commit:
            raise ConnectionError("injected")
        if any(doc_id in self.db.data.get(c, {}) for c, doc_id, _ in self.ops):
            raise ValueError("already exists")
        for c, doc_id, data in self.ops:
            self.db.data.setdefault(c, {})[doc_id] = data
        self.db.batch_sizes.append(len(self.ops))


class FakeDb:
    def __init__(self):
        self.data, self.subcollections, self.fail_commit, self.commits, self.batch_sizes = {}, {}, False, 0, []

    def collections(self):
        return [FakeCollection(self, name) for name in sorted(self.data) if self.data[name]]

    def collection(self, name):
        return FakeCollection(self, name)

    def batch(self):
        return FakeBatch(self)


def staging_target():
    return seed.Target("staging", seed.STAGING_PROJECT, "(default)", None, None, "C:/outside/adc.json")


def fake_clients(db=None, auth=None, identity=seed.STAGING_MIGRATOR):
    return seed.Clients(db or FakeDb(), auth or FakeAuth(), identity, lambda: None)


def complete_inventory_clients():
    clients = fake_clients()
    for account in FIXTURES.accounts:
        clients.auth.create(account, "x" * 16)
        if account.admin:
            clients.auth.set_admin(account.uid)
    for name, docs in FIXTURES.documents.items():
        clients.db.data[name] = {k: v for k, v in docs.items()}
    return clients


# ================================================================================================ classification
class ClassificationTests(unittest.TestCase):
    def classify(self, clients):
        return seed.classify(seed.read_inventory(clients), FIXTURES)

    def test_empty_complete_and_partial(self):
        self.assertEqual(self.classify(fake_clients()).state, seed.STATE_EMPTY)
        clients = complete_inventory_clients()
        self.assertEqual(self.classify(clients).state, seed.STATE_COMPLETE)
        self.assertEqual(seed.verify_seed(seed.read_inventory(clients), FIXTURES), [])
        admin = FIXTURES.account("admin")
        clients.auth.users[admin.uid].custom_claims = None
        del clients.db.data["programs"]
        result = self.classify(clients)
        self.assertEqual(result.state, seed.STATE_PARTIAL)
        self.assertEqual([a.label for a in result.missing_claims], ["admin"])
        self.assertEqual({k: len(v) for k, v in result.missing_documents.items()}, {"programs": 35})

    def test_anything_unexpected_or_different_is_a_conflict(self):
        def mutate(change):
            clients = complete_inventory_clients()
            change(clients)
            result = self.classify(clients)
            self.assertEqual(result.state, seed.STATE_CONFLICT)
            return " | ".join(result.reasons)
        s1, admin = FIXTURES.account("s1"), FIXTURES.account("admin")
        self.assertIn("unexpected Authentication account", mutate(lambda c: c.auth.users.__setitem__(
            "someone-else", SimpleNamespace(uid="someone-else", email="x@example.test", disabled=False,
                                            email_verified=False, custom_claims=None))))
        self.assertIn("differs from its fixture", mutate(lambda c: setattr(c.auth.users[s1.uid], "disabled", True)))
        self.assertIn("unexpected custom claims",
                      mutate(lambda c: setattr(c.auth.users[s1.uid], "custom_claims", {"admin": True})))
        self.assertIn("unexpected custom claims",
                      mutate(lambda c: setattr(c.auth.users[admin.uid], "custom_claims", {"admin": "true"})))
        self.assertIn("unexpected collection account_access",
                      mutate(lambda c: c.db.data.__setitem__("account_access", {s1.uid: {"status": "active"}})))
        self.assertIn("unexpected document in programs",
                      mutate(lambda c: c.db.data["programs"].__setitem__("unikl_z98_fictional", {"title": "Z98"})))
        self.assertIn("differs from its fixture", mutate(lambda c: c.db.data["users"].__setitem__(
            s1.uid, {**FIXTURES.documents["users"][s1.uid], "currentStep": 1})))
        self.assertIn("unexpected subcollection",
                      mutate(lambda c: c.db.subcollections.__setitem__(("users", s1.uid), ["notes"])))
        # A migrated programme (status added) is not the original catalogue.
        some_id = sorted(FIXTURES.documents["programs"])[0]
        self.assertIn("differs from its fixture", mutate(lambda c: c.db.data["programs"].__setitem__(
            some_id, {**FIXTURES.documents["programs"][some_id], "status": "active"})))


# ================================================================================================ apply / resume
class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="r2u-seed-unit-"))
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.passwords = self.folder / "passwords.json"
        self.counter = 0
        self.fp = seed.plan_fingerprint("staging", seed.STAGING_PROJECT, "(default)", FIXTURES)

    def generator(self):
        self.counter += 1
        return f"{PASSWORD_PREFIX}{self.counter:04d}"

    def apply(self, clients, **overrides):
        kwargs = dict(approve=self.fp, confirm_project=seed.STAGING_PROJECT, confirm_database="(default)",
                      passwords_file=str(self.passwords), generator=self.generator)
        kwargs.update(overrides)
        return seed.run_apply(staging_target(), clients, FIXTURES, **kwargs)

    def assert_clean_report(self, report):
        text = json.dumps(report, default=str)
        self.assertNotIn(PASSWORD_PREFIX, text, "passwords are never reported")
        self.assertNotIn("@example.test", text, "emails are never reported")

    def test_a_fresh_apply_seeds_everything_once_and_a_rerun_writes_nothing(self):
        clients = fake_clients()
        code, report = self.apply(clients)
        self.assertEqual((code, report["outcome"]), (seed.EXIT_OK, seed.SEEDED_VERIFIED), report)
        self.assertEqual(report["counts"], seed.TARGET_COUNTS)
        self.assertEqual(clients.db.batch_sizes, [66], "one atomic batch of creates")
        self.assertEqual(clients.auth.users[FIXTURES.account("admin").uid].custom_claims, {"admin": True})
        stored = json.loads(self.passwords.read_text(encoding="utf-8"))
        self.assertEqual({a["uid"]: a["password"] for a in stored["accounts"]}, clients.auth.passwords)
        self.assert_clean_report(report)
        code, report = self.apply(clients)
        self.assertEqual((code, report["outcome"], report["written"]), (seed.EXIT_OK, seed.ALREADY_SEEDED, False))
        self.assertEqual(clients.db.commits, 1)

    def test_confirmation_approval_and_identity_are_required_before_any_read_or_write(self):
        for overrides in ({"approve": None}, {"approve": "0" * 64}, {"confirm_project": "route2unikl"},
                          {"confirm_database": "other"}):
            with self.subTest(overrides), self.assertRaises(seed.Refused):
                self.apply(fake_clients(), **overrides)
        with self.assertRaises(seed.Refused):
            self.apply(fake_clients(identity=seed.STAGING_INSPECTOR))
        self.assertFalse(self.passwords.exists())

    def test_an_auth_failure_part_way_is_resumed_with_the_same_passwords_file(self):
        clients = fake_clients(auth=FakeAuth(fail_on_create=5))
        code, report = self.apply(clients)
        self.assertEqual((code, report["outcome"]), (seed.EXIT_PARTIAL, seed.STOPPED_AUTH))
        self.assertEqual(len(report["created_accounts"]), 4)
        self.assertEqual(clients.db.commits, 0, "no document before every account exists")
        first = dict(clients.auth.passwords)
        # Without the passwords file of that run, resuming is refused (new passwords would not match).
        moved = self.folder / "moved.json"
        self.passwords.rename(moved)
        with self.assertRaises(seed.Refused):
            self.apply(clients)
        moved.rename(self.passwords)
        code, report = self.apply(clients)
        self.assertEqual((code, report["outcome"]), (seed.EXIT_OK, seed.SEEDED_VERIFIED), report)
        stored = {a["uid"]: a["password"] for a in json.loads(self.passwords.read_text(encoding="utf-8"))["accounts"]}
        self.assertEqual(stored, clients.auth.passwords)
        self.assertTrue(all(clients.auth.passwords[uid] == pw for uid, pw in first.items()))
        self.assert_clean_report(report)

    def test_a_failed_document_batch_writes_nothing_and_is_resumed(self):
        clients = fake_clients()
        clients.db.fail_commit = True
        code, report = self.apply(clients)
        self.assertEqual((code, report["outcome"]), (seed.EXIT_PARTIAL, seed.STOPPED_FIRESTORE))
        self.assertEqual(clients.db.data, {})
        self.assertEqual(len(clients.auth.users), 11)
        clients.db.fail_commit = False
        code, report = self.apply(clients)
        self.assertEqual((code, report["outcome"]), (seed.EXIT_OK, seed.SEEDED_VERIFIED))
        self.assertEqual(report["created_accounts"], [])
        self.assertEqual(clients.db.batch_sizes, [66])

    def test_unexpected_existing_data_stops_the_apply_before_any_write(self):
        clients = fake_clients()
        clients.db.data["users"] = {"someone": {"name": "not ours"}}
        code, report = self.apply(clients)
        self.assertEqual((code, report["outcome"], report["written"]), (seed.EXIT_CONFLICT, seed.CONFLICT, False))
        self.assertEqual((clients.db.commits, clients.auth.users), (0, {}))
        self.assertFalse(self.passwords.exists())

    def test_the_passwords_file_is_created_once_outside_the_repository(self):
        target = staging_target()
        with self.assertRaises(seed.Refused):
            seed.prepare_passwords(str(BACKEND_DIR / "passwords.json"), target, FIXTURES, False, self.generator)
        with self.assertRaises(seed.Refused):
            seed.prepare_passwords("passwords.json", target, FIXTURES, False, self.generator)
        first = seed.prepare_passwords(str(self.passwords), target, FIXTURES, False, self.generator)
        self.assertEqual(seed.prepare_passwords(str(self.passwords), target, FIXTURES, True, self.generator), first)
        other = seed.Target("emulator", "demo-route2unikl-disposable", "(default)", "h", "h", None)
        with self.assertRaises(seed.Refused):
            seed.prepare_passwords(str(self.passwords), other, FIXTURES, True, self.generator)
        self.assertEqual(len(set(seed.generate_password() for _ in range(20))), 20)


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="r2u-seed-unit-"))
        self.addCleanup(shutil.rmtree, self.folder, True)

    def run_cli(self, *argv, clients=None):
        out = io.StringIO()
        connector = lambda target, allowed, loader: clients or fake_clients()  # noqa: E731
        with mock.patch.dict("os.environ", DISPOSABLE_ENV, clear=True), mock.patch("sys.stderr", io.StringIO()):
            code = seed.run(list(argv), connector=connector, out=out)
        return code, out.getvalue()

    def test_plan_is_the_default_and_writes_nothing(self):
        clients = fake_clients(identity=None)
        report = self.folder / "plan.json"
        code, out = self.run_cli("--mode", "emulator", "--project", "demo-route2unikl-disposable", "--database",
                                 "(default)", "--report", str(report), clients=clients)
        self.assertEqual(code, seed.EXIT_OK, out)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual((data["action"], data["outcome"], data["state"]), ("plan", seed.PLANNED, seed.STATE_EMPTY))
        self.assertEqual(data["catalogue_source_fingerprint"], release.LEGACY_SOURCE_CONTENT_FINGERPRINT)
        self.assertEqual((clients.db.commits, clients.auth.users), (0, {}))

    def test_reports_and_bad_arguments_are_refused(self):
        base = ("--mode", "emulator", "--project", "demo-route2unikl-disposable", "--database", "(default)")
        existing = self.folder / "existing.json"
        existing.write_text("{}", encoding="utf-8")
        for argv in (base + ("--report", str(BACKEND_DIR / "plan.json")), base + ("--report", str(existing)),
                     ("apply",) + base, ("--bogus",), ("plan", "--mode", "production", "--project", "route2unikl",
                                                      "--database", "(default)")):
            with self.subTest(argv):
                code, _ = self.run_cli(*argv)
                self.assertEqual(code, seed.EXIT_REFUSED)
        self.assertEqual(existing.read_text(encoding="utf-8"), "{}")


if __name__ == "__main__":
    unittest.main()
