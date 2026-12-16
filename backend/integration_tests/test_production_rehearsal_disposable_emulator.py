# backend/integration_tests/test_production_rehearsal_disposable_emulator.py
"""
M6-2 production migration REHEARSAL against a DISPOSABLE emulator pair (project demo-route2unikl-disposable), with the
hardened repository rules loaded. FICTIONAL records only, reproducing every shape the M6-1 read-only inspection found
in production (docs/PROJECT_STATUS.md section 8 AW), with the same counts:

  * 35 legacy programmes = the retired JSON, WITHOUT `status` (the current backend lists none of them);
  * 11 Firebase Authentication accounts: 1 administrator (no profile), 7 students with profiles (four field-set
    variants, one with legacy `interests` / `latestAssessmentId`), 3 students without a profile;
  * 6 legacy results (3 with self-asserted verified / OCR labels, 1 without a profile);
  * 11 browser-written ai_assessments records (3 orphaned: owners without an Auth account, 2 of accounts without a
    profile); 5 pre-Batch-2 assessment_sessions under auto IDs for one student; 2 obsolete spm_results;
  * no account_access, ocr_consents, announcements, drafts or audit records.

Rehearsed in order (each test leaves the state the next expects): legacy catalogue validation; dry run; an injected
concurrent write at commit time (rejected atomically); a stale plan; apply and exact verification; idempotent rerun;
rollback and re-migration; a refused rollback after a later edit; the account-access backfill (11 records, the
administrator and profile-less accounts included); the hardened rules; profile completion; legacy results
reconfirmation; legacy sessions and a new assessment; admin statistics; recommendations; account deletion of the legacy
history. Nothing here is a production command: the catalogue tool runs in its emulator mode against this project only.

Never run this against the main development emulator: the shared set-up (test_auth_emulator) WIPES both emulators.
Refused unless ROUTE2UNIKL_DISPOSABLE_EMULATOR=1, GCLOUD_PROJECT is demo-route2unikl-disposable and the Firestore
emulator port is not 8080. Run like the other disposable modules (firebase emulators:exec from outside the repository).
"""
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from integration_tests.test_admin_student_integration_emulator import (  # noqa: E402
    DISPOSABLE_PROJECT, PROFILE, _refuse_unless_disposable, browser, strings)
from integration_tests.test_auth_emulator import PROJECT_ID, bearer, sign_in  # noqa: E402
from integration_tests.test_auth_emulator import setUpModule as auth_set_up  # noqa: E402
from integration_tests.test_auth_emulator import tearDownModule as auth_tear_down  # noqa: E402
from integration_tests.test_local_account_flow import PRODUCTION_RULES, import_main, load_rules  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402
from firebase_admin import auth as firebase_auth  # noqa: E402
from google.cloud.firestore import SERVER_TIMESTAMP  # noqa: E402

from core import firebase as core_firebase  # noqa: E402
from scripts import account_access_backfill as backfill  # noqa: E402
from scripts import catalogue_2027_release as release  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from services import legacy_records as legacy  # noqa: E402
from services import program_repository as repo  # noqa: E402

STATE = {}
_patchers = []
OTHER_COLLECTIONS = ("users", "results", "ai_assessments", "assessment_sessions", "spm_results", "account_access")
ORPHANS = ("orphan-uid-0000000000000000001", "orphan-uid-0000000000000000002", "orphan-uid-0000000000000000003")
AUTO_IDS = tuple(f"AutoIdLegacySession{n:03d}" for n in range(1, 6))
NOW = "2026-05-01T00:00:00Z"


def account(label, admin=False):
    email, password = f"rehearsal-{label}@example.test", f"Pw-{label}-0123456789"
    user = firebase_auth.create_user(email=email, password=password)
    if admin:
        firebase_auth.set_custom_user_claims(user.uid, {"admin": True})
    return SimpleNamespace(uid=user.uid, email=email, password=password, token=None)


def legacy_results(uid, email, verified):
    return {"userId": uid, "email": email, "updatedAt": SERVER_TIMESTAMP,
            "results": [{"subject": "BAHASA MELAYU", "grade": "A"}, {"subject": "MATEMATIK", "grade": "B+"},
                        {"subject": "SEJARAH", "grade": "B"}],
            **({"status": "verified", "recordType": "OFFICIAL_SPM_CERT", "verificationMethod": "AI_OCR_GEMINI"}
               if verified else {"status": "manual_entry", "recordType": "PREDICTED_GRADES",
                                 "verificationMethod": "MANUAL_ENTRY"})}


def browser_assessment(uid):
    return {"userId": uid, "userRole": "spm_leaver", "isDemoMode": True, "completedAt": SERVER_TIMESTAMP,
            "academicSnapshot": [{"subject": "BM", "grade": "A"}],
            "answers": [{"category": "General Logic", "question": "Fictional?", "selectedOption": "A",
                         "isCorrect": True}], "scoresByPathway": {"General Logic": 100}}


def legacy_session(uid, status):
    return {"uid": uid, "status": status, "attempts": 1, "model": "fictional-legacy-model", "generation_ms": 900,
            "interests": ["Computing & Digital Technology"], "created_at": SERVER_TIMESTAMP,
            "questions": [{"id": f"q{i}", "field": "Computing", "skill": "Logic", "question": f"Fictional {i}?",
                           "options": ["a", "b", "c", "d"], "answer_index": 1} for i in range(10)]}


def setUpModule():
    _refuse_unless_disposable()
    patcher = mock.patch.dict(os.environ, {"ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS": "enabled",
                                           "ROUTE2UNIKL_ASSESSMENT_PROVIDER": "synthetic_demo"})
    patcher.start()
    _patchers.append(patcher)
    auth_set_up()                       # emulator mode for this process; both disposable emulators wiped
    load_rules(PRODUCTION_RULES)        # the hardened repository rules (never deployed)
    db = core_firebase.initialize_firebase()
    if db.project != DISPOSABLE_PROJECT:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    people = {"admin": account("admin", admin=True)}
    for label in ("s1", "s2", "s3", "s4", "s5", "s6", "s7", "n1", "n2", "n3"):
        people[label] = account(label)
    users = db.collection("users")
    full = {"chosenInterests": ["Computing & Digital Technology"], "currentStep": 4, "hasCompletedProfile": True,
            "hasUploadedResults": True, "hasViewedRecommendations": True, "updatedAt": SERVER_TIMESTAMP}
    for label, role, extra in (("s1", "spm_leaver", {**full, "hasCompletedPreparationPlan": True}),
                               ("s2", "form_4_5", full), ("s3", "spm_leaver", {**full, "hasCompletedPreparationPlan": True}),
                               ("s4", "spm_leaver", {**full, "interests": ["Computing"], "latestAssessmentId": "fictional"}),
                               ("s5", "form_4_5", {}), ("s6", "spm_leaver", {"currentStep": 2, "hasUploadedResults": True}),
                               ("s7", "form_4_5", {**full, "hasCompletedPreparationPlan": True})):
        person = people[label]
        users.document(person.uid).create({"name": f"Fictional {label}", "email": person.email, "role": role,
                                           "createdAt": SERVER_TIMESTAMP, **extra})
    for label, verified in (("s1", True), ("s2", False), ("s3", False), ("s4", True), ("s6", True), ("n1", False)):
        db.collection("results").document(people[label].uid).create(
            legacy_results(people[label].uid, people[label].email, verified))
    for uid in [people[k].uid for k in ("s1", "s2", "s3", "s4", "s5", "s7", "n1", "n2")] + list(ORPHANS):
        db.collection("ai_assessments").document(uid).create(browser_assessment(uid))
    for doc_id, status in zip(AUTO_IDS, ("in_progress",) * 4 + ("completed",)):
        db.collection("assessment_sessions").document(doc_id).create(legacy_session(people["s3"].uid, status))
    for label in ("s1", "s6"):
        db.collection("spm_results").document(people[label].uid).create(
            {"userId": people[label].uid, "email": people[label].email, "status": "verified",
             "results": [{"subject": "BM", "grade": "A"}], "updatedAt": SERVER_TIMESTAMP})
    for record in planner.load_baseline():                       # the retired JSON, exactly: no status (production)
        db.collection("programs").document(record["program_id"]).create(copy.deepcopy(record))
    STATE.update(db=db, people=people, backups=Path(tempfile.mkdtemp(prefix="m62-rehearsal-")),
                 client=TestClient(import_main().app), transformation=release.build_transformation())


def tearDownModule():
    try:
        shutil.rmtree(STATE.get("backups", ""), ignore_errors=True)
        auth_tear_down()
    finally:
        while _patchers:
            _patchers.pop().stop()


def state_of(collections):
    db = STATE["db"]
    return {name: {s.id: (s.to_dict(), s.update_time) for s in db.collection(name).stream()} for name in collections}


def programs():
    return {s.id: s.to_dict() for s in STATE["db"].collection("programs").stream()}


def target():
    return release.check_target("emulator", PROJECT_ID, "(default)", None)


def token(person):
    response = sign_in(person)
    assert response.status_code == 200, response.text
    person.token = response.json()["idToken"]
    return person.token


def run_backfill(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = backfill.main(["--expect-project", PROJECT_ID, *argv])
    return code, json.loads(out.getvalue())


class ProductionRehearsalTests(unittest.TestCase):
    """Ordered (alphabetical): each test leaves the state the next expects."""

    @property
    def people(self):
        return STATE["people"]

    def api(self, method, path, person, **kwargs):
        return getattr(STATE["client"], method)(path, headers=bearer(person.token or token(person)), **kwargs)

    def plan(self, name):
        tool_target = target()
        client = release.connect(tool_target)
        result = release.run_plan(tool_target, STATE["backups"] / name, client, STATE["transformation"])
        return tool_target, client, result

    def apply(self, name, plan_fingerprint, **kwargs):
        tool_target = target()
        client = release.connect(tool_target)
        return release.run_apply(tool_target, STATE["backups"] / name, plan_fingerprint, PROJECT_ID, "(default)",
                                 STATE["backups"], client, STATE["transformation"], **kwargs)

    # ================================================================================== catalogue
    def test_01_the_inspected_production_shape_and_legacy_catalogue(self):
        counts = {name: len(docs) for name, docs in state_of(OTHER_COLLECTIONS + ("programs",)).items()}
        self.assertEqual(counts, {"users": 7, "results": 6, "ai_assessments": 11, "assessment_sessions": 5,
                                  "spm_results": 2, "account_access": 0, "programs": 35})
        listing = repo.list_programs(include_archived=True)
        self.assertEqual((len(listing.programs), len(listing.invalid_ids)), (0, 35),
                         "the current backend lists none of the legacy programmes")
        fresh = {k: release.Fresh(v, None) for k, v in programs().items()}
        self.assertEqual(release.classify(fresh, STATE["transformation"])[0], release.STATE_SOURCE)
        code, report = run_backfill()
        self.assertEqual((code, report["counts"], report["administrator_accounts"]),
                         (backfill.EXIT_NOT_READY, {backfill.CREATE: 11}, 1))

    def test_02_a_dry_run_writes_nothing(self):
        before = state_of(("programs",) + OTHER_COLLECTIONS)
        _, _, result = self.plan("plan-1.json")
        self.assertEqual(result["outcome"], release.PLANNED, result)
        self.assertEqual(state_of(("programs",) + OTHER_COLLECTIONS), before)
        STATE["plan1"] = result["plan_fingerprint"]

    def test_03_a_concurrent_write_at_commit_time_is_rejected_atomically(self):
        db = STATE["db"]
        victim = sorted(programs())[0]
        ref = db.collection("programs").document(victim)
        original_content = ref.get().to_dict()
        original = release.executor.commit_once

        def concurrent_then_commit(batch):
            # Another writer changes one programme after every check and just before the commit. (A write that leaves
            # the content unchanged keeps the update time in Firestore, so a real change is needed here.)
            ref.update({"short_description": "Concurrent change (fictional)."})
            return original(batch)
        with mock.patch.object(release.executor, "commit_once", side_effect=concurrent_then_commit):
            result = self.apply("plan-1.json", STATE["plan1"])
        self.assertEqual(result["outcome"], release.COMMIT_REJECTED, result)
        after = programs()
        self.assertEqual({k: v for k, v in after.items() if k != victim},
                         {k: v for k, v in STATE["transformation"].source.items() if k != victim},
                         "nothing applied: one atomic batch with update-time preconditions")
        self.assertEqual(after[victim]["short_description"], "Concurrent change (fictional).")
        ref.set(original_content)                            # the other writer's change is reverted (new update time)
        fresh = {k: release.Fresh(v, None) for k, v in programs().items()}
        self.assertEqual(release.classify(fresh, STATE["transformation"])[0], release.STATE_SOURCE)

    def test_04_the_old_plan_is_now_stale(self):
        with self.assertRaises(release.Refused) as ctx:
            self.apply("plan-1.json", STATE["plan1"])
        self.assertEqual(ctx.exception.outcome, release.STALE_PLAN)

    def test_05_apply_migrates_exactly_and_touches_nothing_else(self):
        before_other = state_of(OTHER_COLLECTIONS)
        _, _, planned = self.plan("plan-2.json")
        result = self.apply("plan-2.json", planned["plan_fingerprint"])
        self.assertEqual(result["outcome"], release.COMMITTED_VERIFIED, result)
        self.assertEqual(result["post_content_fingerprint"], release.EXPECTED_POST_FINGERPRINT)
        self.assertEqual(programs(), STATE["transformation"].expected_post)
        listing = repo.list_programs()
        self.assertEqual((len(listing.programs), listing.invalid_ids), (34, ()))
        self.assertEqual(len(repo.list_programs(include_archived=True).programs), 35)
        self.assertNotIn(release.T101_ID, programs())
        self.assertEqual(state_of(OTHER_COLLECTIONS), before_other, "no changes outside the programme records")
        STATE.update(backup=Path(result["backup_path"]), backup_sha=result["backup_sha256"],
                     plan2=planned["plan_fingerprint"])

    def test_06_a_rerun_is_idempotent(self):
        before = state_of(("programs",))
        self.assertEqual(self.apply("plan-2.json", STATE["plan2"])["outcome"], release.ALREADY_MIGRATED)
        self.assertEqual(state_of(("programs",)), before)

    def test_07_rollback_restores_the_source_and_the_migration_is_reapplied(self):
        tool_target = target()
        client = release.connect(tool_target)
        result = release.run_rollback(tool_target, STATE["backup"], STATE["backup_sha"], PROJECT_ID, "(default)",
                                      client, STATE["transformation"])
        self.assertEqual(result["outcome"], release.ROLLED_BACK_VERIFIED, result)
        self.assertEqual(programs(), STATE["transformation"].source)
        self.assertEqual(release.run_rollback(tool_target, STATE["backup"], STATE["backup_sha"], PROJECT_ID, "(default)",
                                              client, STATE["transformation"])["outcome"], release.ALREADY_RESTORED)
        _, _, planned = self.plan("plan-3.json")
        result = self.apply("plan-3.json", planned["plan_fingerprint"])
        self.assertEqual(result["outcome"], release.COMMITTED_VERIFIED, result)
        STATE.update(backup=Path(result["backup_path"]), backup_sha=result["backup_sha256"])

    def test_08_rollback_is_refused_after_a_later_edit(self):
        db = STATE["db"]
        doc_id = sorted(programs())[1]
        ref = db.collection("programs").document(doc_id)
        migrated = ref.get().to_dict()
        ref.update({"short_description": "Edited by an administrator after the migration (fictional)."})
        tool_target = target()
        with self.assertRaises(release.Refused) as ctx:
            release.run_rollback(tool_target, STATE["backup"], STATE["backup_sha"], PROJECT_ID, "(default)",
                                 release.connect(tool_target), STATE["transformation"])
        self.assertEqual(ctx.exception.outcome, release.DIVERGENT)
        self.assertIn("Edited by an administrator", ref.get().to_dict()["short_description"])
        ref.set(migrated)                                    # back to the accepted catalogue for the next tests
        self.assertEqual(programs(), STATE["transformation"].expected_post)

    # ================================================================================== accounts
    def test_10_the_backfill_creates_eleven_active_records(self):
        code, report = run_backfill("--apply", "--confirm-project", PROJECT_ID)
        self.assertEqual(code, backfill.EXIT_READY, report)
        code, report = run_backfill()
        self.assertEqual((code, report["counts"], report["ready_for_hardened_rules"]),
                         (backfill.EXIT_READY, {backfill.OK: 11}, True))
        records = state_of(("account_access",))["account_access"]
        self.assertEqual(sorted(data["state"] for data, _ in records.values()), ["active"] * 11)
        self.assertIn(self.people["admin"].uid, records)
        for label in ("n1", "n2", "n3"):
            self.assertIn(self.people[label].uid, records, "profile-less accounts get records too")

    def test_11_the_hardened_rules_after_the_backfill(self):
        s1, s2, n1 = self.people["s1"], self.people["s2"], self.people["n1"]
        t = token(s1)
        self.assertEqual(browser(t, "GET", f"users/{s1.uid}"), 200)
        self.assertEqual(browser(t, "GET", f"users/{s2.uid}"), 403)
        self.assertEqual(browser(t, "GET", f"results/{s1.uid}"), 200)
        self.assertEqual(browser(t, "GET", f"ai_assessments/{s1.uid}"), 200)
        for path in (f"spm_results/{s1.uid}", f"assessment_sessions/{AUTO_IDS[0]}", f"legacy_archive/{s1.uid}",
                     f"account_access/{s1.uid}", f"ai_assessments/{ORPHANS[0]}"):
            self.assertEqual(browser(t, "GET", path), 403, path)
        self.assertEqual(browser(t, "PATCH", f"ai_assessments/{s1.uid}", {"isDemoMode": {"booleanValue": False}}), 403)
        self.assertEqual(browser(t, "PATCH", f"results/{s1.uid}", {"status": {"stringValue": "verified"}}), 403)
        self.assertEqual(browser(None, "GET", f"programs/{sorted(programs())[0]}"), 200)
        self.assertEqual(browser(t, "PATCH", f"programs/{sorted(programs())[0]}", {"title": {"stringValue": "x"}}), 403)
        self.assertEqual(browser(token(n1), "GET", f"users/{n1.uid}"), 404, "own (missing) profile: readable, absent")

    def test_12_profile_completion_for_accounts_without_a_profile(self):
        n2, admin = self.people["n2"], self.people["admin"]
        self.assertEqual(self.api("get", "/api/account/profile-status", n2).json(), {"profile": "missing"})
        response = self.api("post", "/api/account/complete-profile", n2, json={"name": "Fictional n2", "role": "form_4_5"})
        self.assertEqual(response.status_code, 201, response.text)
        stored = STATE["db"].collection("users").document(n2.uid).get().to_dict()
        self.assertEqual((stored["email"], stored["role"], stored["name"]), (n2.email, "form_4_5", "Fictional n2"))
        self.assertEqual(self.api("post", "/api/account/complete-profile", n2,
                                  json={"name": "Again", "role": "spm_leaver"}).status_code, 409)
        self.assertEqual(self.api("get", "/api/account/profile-status", admin).json(), {"profile": "not_required"})
        self.assertEqual(self.api("post", "/api/account/complete-profile", admin,
                                  json={"name": "Admin", "role": "spm_leaver"}).status_code, 403)
        self.assertFalse(STATE["db"].collection("users").document(admin.uid).get().exists)

    def test_13_legacy_results_are_reviewed_and_reconfirmed_never_trusted(self):
        s1, db = self.people["s1"], STATE["db"]
        body = self.api("get", "/api/me/academic-profile", s1).json()
        self.assertIsNone(body["profile"], "self-asserted 'verified' / OCR labels are not a confirmed profile")
        self.assertTrue(body.get("legacy_results"), "the legacy entries are offered for review")
        self.assertFalse(db.collection("ocr_consents").document(s1.uid).get().exists, "no consent inferred")
        saved = self.api("put", "/api/me/academic-profile", s1, json=dict(PROFILE))
        self.assertEqual(saved.status_code, 200, saved.text)
        archive = db.collection("legacy_archive").document(s1.uid).get().to_dict()
        [record] = archive["records"]
        self.assertEqual((record["kind"], record["data"]["status"], record["data"]["verificationMethod"]),
                         ("results", "verified", "AI_OCR_GEMINI"))
        stored = db.collection("results").document(s1.uid).get().to_dict()
        self.assertEqual((stored["status"], stored["academicProfile"]["revision"]), ("manual_entry", 1))
        self.assertTrue(db.collection("spm_results").document(s1.uid).get().exists, "obsolete records untouched")

    def test_14_legacy_sessions_never_block_a_new_assessment(self):
        s3, db = self.people["s3"], STATE["db"]
        self.assertEqual(self.api("get", "/api/assessment/current", s3).json()["state"], "not_started")
        self.assertEqual(self.api("put", "/api/me/academic-profile", s3, json=dict(PROFILE)).status_code, 200)
        self.assertEqual(browser(s3.token, "PATCH", f"users/{s3.uid}",
                                 {"chosenInterests": strings(["Computing & Digital Technology"])}), 200)
        started = self.api("post", "/api/assessment/start", s3, json={})
        self.assertEqual(started.status_code, 200, started.text)
        session = started.json()["session"]
        stored = db.collection("assessment_sessions").document(s3.uid).get().to_dict()
        answers = [q["correct_index"] for q in stored["questions"]]
        submitted = self.api("post", "/api/assessment/submit", s3, json={"session_id": session["session_id"],
                                                                         "answers": answers})
        self.assertEqual(submitted.status_code, 200, submitted.text)
        mirror = db.collection("ai_assessments").document(s3.uid).get().to_dict()
        self.assertTrue(legacy.is_session_mirror(s3.uid, mirror))
        kinds = sorted(r["kind"] for r in db.collection("legacy_archive").document(s3.uid).get().to_dict()["records"])
        self.assertEqual(kinds, ["ai_assessment", "results"], "both replaced legacy records preserved verbatim")
        for doc_id in AUTO_IDS:
            self.assertEqual(db.collection("assessment_sessions").document(doc_id).get().to_dict()["uid"], s3.uid)

    def test_15_admin_statistics_distinguish_legacy_genuine_and_demonstration(self):
        admin = self.people["admin"]
        students = self.api("get", "/api/admin/dashboard", admin).json()["students"]
        self.assertEqual(students["assessments"], {"completed": 1, "completed_genuine": 0, "completed_demonstration": 1,
                                                   "in_progress": 0, "legacy_unverified": 11, "legacy_sessions": 5})
        self.assertEqual(students["results_confirmation"], {"confirmed_profile": 2, "legacy_unconfirmed": 4})
        detail = self.api("get", f"/api/admin/users/{self.people['s3'].uid}", admin).json()["records"]["assessment"]
        self.assertEqual((detail["exists"], detail["demonstration"], detail["legacy_sessions"],
                          detail["archived_legacy_records"], detail["legacy_record_unverified"]), (True, True, 5, 2, False))
        detail = self.api("get", f"/api/admin/users/{self.people['s2'].uid}", admin).json()["records"]["assessment"]
        self.assertEqual((detail["exists"], detail["status"], detail["legacy_record_unverified"]), (False, None, True))

    def test_16_recommendations_use_only_the_current_session(self):
        s1, s3 = self.people["s1"], self.people["s3"]
        response = self.api("get", "/api/me/recommendations", s1)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["assessment"]["status"], "not_attempted", "a legacy browser record is never evidence")
        response = self.api("get", "/api/me/recommendations", s3)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertNotEqual(body["assessment"]["status"], "not_attempted")
        self.assertNotIn("AutoIdLegacySession", json.dumps(body))

    def test_17_account_deletion_removes_the_legacy_history_and_nothing_else(self):
        s3, admin, db = self.people["s3"], self.people["admin"], STATE["db"]
        others = state_of(("spm_results",))
        response = self.api("post", f"/api/admin/users/{s3.uid}/delete", admin, json={"confirm_uid": s3.uid})
        self.assertEqual(response.status_code, 200, response.text)
        for name in ("users", "results", "ai_assessments", "assessment_sessions", "legacy_archive"):
            self.assertFalse(db.collection(name).document(s3.uid).get().exists, name)
        for doc_id in AUTO_IDS:
            self.assertFalse(db.collection("assessment_sessions").document(doc_id).get().exists, doc_id)
        self.assertEqual(state_of(("spm_results",)), others, "other students' records untouched")
        self.assertTrue(db.collection("legacy_archive").document(self.people["s1"].uid).get().exists)
        self.assertEqual(len(programs()), 35)


if __name__ == "__main__":
    unittest.main()
