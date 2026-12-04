# backend/integration_tests/test_admin_writes_disposable_emulator.py
"""
Admin Batches 1 and 2: WRITE integration tests against a DISPOSABLE, separately isolated Firestore emulator.

Never run this against the main development emulator (127.0.0.1:8080, demo-route2unikl), which holds the migrated
catalogue. The module refuses to run unless ALL of these hold (checked before anything is written):
  * ROUTE2UNIKL_DISPOSABLE_EMULATOR=1 (explicit opt-in; without it every test is skipped);
  * the backend is in emulator mode for the project demo-route2unikl-disposable (never demo-route2unikl);
  * FIRESTORE_EMULATOR_HOST is a loopback address on a port other than 8080;
  * every collection this module touches is empty at the start (a fresh, throw-away emulator).

How to run (Firebase CLI from a directory OUTSIDE the repository, CLAUDE.md): start a one-off emulator with its own
firebase.json (firestore port 8181, hub 4410, logging 4510, websocket 9160, UI disabled) through
`firebase emulators:exec --only firestore --project demo-route2unikl-disposable --config <that file> <script>`,
where the script runs, from backend/:
    python -m unittest integration_tests.test_admin_writes_disposable_emulator -v
with ROUTE2UNIKL_FIREBASE_MODE=emulator, ROUTE2UNIKL_EMULATOR_PROJECT_ID=demo-route2unikl-disposable,
FIRESTORE_EMULATOR_HOST=127.0.0.1:8181, FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9199 (unused) and the opt-in flag.
The emulator's data disappears when emulators:exec ends. Synthetic data only; no account is created.
"""
import copy
import datetime
import os
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Importing the integration_tests package installs the emulator-mode guards (also when run directly).
import integration_tests  # noqa: E402,F401
from tests import isolation  # noqa: E402

isolation.require_guards(isolation.EMULATOR)

from core import firebase as core_firebase  # noqa: E402
from services import admin_dashboard_service as dashboard  # noqa: E402
from services import program_admin_service as admin  # noqa: E402
from services import program_draft_service as drafts  # noqa: E402
from services import program_repository as repo  # noqa: E402
from services import recommendation_service as legacy  # noqa: E402
from services import system_service as system  # noqa: E402
from tests.test_admin_programs import metadata, reviewed_eligibility  # noqa: E402
from tests.test_admin_batch2 import new_record  # noqa: E402
from tests.test_program_repository import program_doc  # noqa: E402

PROJECT = "demo-route2unikl-disposable"
MAIN_PROJECT = "demo-route2unikl"
COLLECTIONS = ("programs", "programme_audit", "programme_drafts", "programme_code_claims", "announcements", "announcement_audit", "users",
               "results", "ai_assessments")
ACTOR = "disposable-admin-uid"
REASON = "Disposable emulator integration test"
ALPHA, BRAVO, CHARLIE = "unikl_it_foundation_alpha", "unikl_it_diploma_bravo", "unikl_it_diploma_charlie"
NEW_ID = "unikl_it_diploma_new"
STATE = {}


def setUpModule():
    if os.environ.get("ROUTE2UNIKL_DISPOSABLE_EMULATOR") != "1":
        raise unittest.SkipTest("disposable emulator not enabled (ROUTE2UNIKL_DISPOSABLE_EMULATOR=1)")
    host = os.environ.get("FIRESTORE_EMULATOR_HOST", "")
    problems = []
    if os.environ.get("ROUTE2UNIKL_FIREBASE_MODE") != "emulator":
        problems.append("ROUTE2UNIKL_FIREBASE_MODE must be emulator")
    if os.environ.get("ROUTE2UNIKL_EMULATOR_PROJECT_ID") != PROJECT:
        problems.append(f"the project must be {PROJECT}")
    if not core_firebase.is_loopback_host_port(host) or host.rsplit(":", 1)[-1] == "8080":
        problems.append("FIRESTORE_EMULATOR_HOST must be a loopback address on a port other than 8080")
    if problems:
        raise RuntimeError("refusing to run: " + "; ".join(problems))
    db = core_firebase.initialize_firebase()
    config = core_firebase.initialized_config()
    if config is None or config.mode != "emulator" or config.project_id != PROJECT or db.project != PROJECT             or getattr(db, "_emulator_host", None) != host:
        raise RuntimeError("refusing to run: the Firestore client does not target the disposable project")
    if db.project == MAIN_PROJECT:
        raise RuntimeError("refusing to run against the main development project")
    for name in COLLECTIONS:
        if any(True for _ in db.collection(name).limit(1).stream()):
            raise RuntimeError(f"refusing to run: collection {name} is not empty (not a fresh disposable emulator)")
    alpha = program_doc(ALPHA, alternative_pathway_ids=[BRAVO], **metadata("A52", "MIIT"),
                        eligibility=reviewed_eligibility("A52"))
    bravo = program_doc(BRAVO, title="Diploma in Bravo", level="Diploma", alternative_pathway_ids=[ALPHA],
                        **metadata("U50", "MIDI"), eligibility=reviewed_eligibility("U50"))
    charlie = program_doc(CHARLIE, title="Diploma in Charlie", level="Diploma", status="archived",
                          alternative_pathway_ids=[], **metadata("A01", "MIIT", ("2027-JUL",)),
                          eligibility=reviewed_eligibility("A01"))
    for doc in (alpha, bravo, charlie):
        for name in ("created_at", "updated_at", "updated_by", "version"):
            doc.pop(name)
        db.collection("programs").document(doc["program_id"]).create(doc)       # test seeding only
    STATE["db"] = db
    STATE["seeded"] = {d["program_id"]: d for d in (alpha, bravo, charlie)}


def read(collection, doc_id):
    return STATE["db"].collection(collection).document(doc_id).get()


def count(collection):
    return sum(1 for _ in STATE["db"].collection(collection).stream())


def version(program_id):
    return admin.get_program(program_id)["version"]


class DisposableEmulatorWriteTests(unittest.TestCase):
    """Ordered (unittest runs methods alphabetically): each test leaves the state the next expects."""

    def test_01_programme_update_is_field_level_and_audited_atomically(self):
        operation_id = admin.update_details(ALPHA, version(ALPHA), ACTOR, REASON, {"campuses": "UniKL IT"})
        stored = read("programs", ALPHA).to_dict()
        self.assertEqual(stored["campuses"], "UniKL IT")
        self.assertIsInstance(stored["updated_at"], datetime.datetime)
        self.assertNotIn("updated_by", stored)
        for name, value in STATE["seeded"][ALPHA].items():
            if name != "campuses":
                self.assertEqual(stored[name], value, name)
        audit = read("programme_audit", operation_id).to_dict()
        self.assertEqual((audit["actorUid"], audit["changedFields"], audit["after"]), (ACTOR, ["campuses"],
                                                                                       {"campuses": "UniKL IT"}))
        self.assertIsInstance(audit["recordedAt"], datetime.datetime)

    def test_02_real_precondition_failure_writes_nothing(self):
        stale = version(ALPHA)
        STATE["db"].collection("programs").document(ALPHA).update({"knowledge_context": "Changed by someone else."})
        with self.assertRaises(admin.ProgramAdminError) as caught:
            admin.update_details(ALPHA, stale, ACTOR, REASON, {"campuses": "UniKL Stale"})
        self.assertEqual(caught.exception.code, admin.PROGRAM_CHANGED)

        # A concurrent write between the read and the commit: the emulator rejects the batch (FailedPrecondition)
        # and neither the programme change nor its audit record is stored.
        audits = count("programme_audit")
        real_issues = admin.storage.document_issues

        def interfere(data, doc_id, collection="programs"):
            if collection == admin.AUDIT_COLLECTION:
                STATE["db"].collection("programs").document(ALPHA).update({"short_description": "Concurrent."})
            return real_issues(data, doc_id, collection)
        with mock.patch.object(admin.storage, "document_issues", side_effect=interfere):
            with self.assertRaises(admin.ProgramAdminError) as caught:
                admin.update_details(ALPHA, version(ALPHA), ACTOR, REASON, {"campuses": "UniKL Race"})
        self.assertEqual(caught.exception.code, admin.PROGRAM_CHANGED)
        self.assertEqual(read("programs", ALPHA).to_dict()["campuses"], "UniKL IT")
        self.assertEqual(count("programme_audit"), audits)

    def test_03_eligibility_edit_and_nested_array_refusal(self):
        current = admin.get_program(ALPHA)["eligibility"]
        nested = copy.deepcopy(current)
        group = {"id": "G1", "subjects": ["SAINS"], "min_grade": "C", "count": 1, "exclusive": False}
        nested["pathways"][0]["requirements"].append(
            {"id": "ANY", "any_of": [[group], [{**group, "id": "G2", "subjects": ["FIZIK"]}]]})
        with self.assertRaises(admin.ProgramAdminError) as caught:
            admin.update_eligibility(ALPHA, version(ALPHA), ACTOR, REASON, nested)
        self.assertEqual(caught.exception.code, admin.VALIDATION_FAILED)
        edited = copy.deepcopy(current)
        edited["notes"] = "Integration note."
        admin.update_eligibility(ALPHA, version(ALPHA), ACTOR, REASON, edited)
        stored = read("programs", ALPHA).to_dict()["eligibility"]
        self.assertEqual((stored["revision"], stored["notes"]), (2, "Integration note."))
        self.assertEqual({k: v for k, v in stored.items() if k not in ("revision", "notes")},
                         {k: v for k, v in current.items() if k != "revision"})

    def test_04_archive_and_reactivate_through_the_real_repository(self):
        admin.archive(BRAVO, version(BRAVO), ACTOR, REASON)
        self.assertNotIn(BRAVO, [p["program_id"] for p in repo.list_programs().programs])
        self.assertNotIn(BRAVO, [p["program_id"] for p in legacy.load_active_programs()])
        admin.reactivate(CHARLIE, version(CHARLIE), ACTOR, REASON)
        self.assertIn(CHARLIE, [p["program_id"] for p in repo.list_programs().programs])
        self.assertEqual(count("programs"), 3, "archived, never deleted")

    def test_05_drafts_stay_out_of_programs_and_respect_concurrency(self):
        drafts.create_draft(ACTOR, NEW_ID, new_record(alternative_pathway_ids=[ALPHA]),
                            reviewed_eligibility("A52"), REASON)
        self.assertFalse(read("programs", NEW_ID).exists)
        self.assertNotIn(NEW_ID, [p["program_id"] for p in repo.list_programs(include_archived=True).programs])
        with self.assertRaises(admin.ProgramAdminError) as caught:          # real AlreadyExists from the batch
            with mock.patch.object(drafts, "_snapshots_by_id", return_value={}):
                drafts.create_draft(ACTOR, NEW_ID, new_record(alternative_pathway_ids=[]), None, REASON)
        self.assertEqual(caught.exception.code, drafts.DRAFT_EXISTS)
        stale = drafts.get_draft(NEW_ID)["version"]
        drafts.update_draft(NEW_ID, stale, ACTOR, REASON, new_record(title="Diploma in IT Renamed",
                                                                     alternative_pathway_ids=[ALPHA]), None)
        with self.assertRaises(admin.ProgramAdminError) as caught:
            drafts.update_draft(NEW_ID, stale, ACTOR, REASON, new_record(title="Stale title",
                                                                         alternative_pathway_ids=[ALPHA]), None)
        self.assertEqual(caught.exception.code, admin.PROGRAM_CHANGED)
        drafts.withdraw_draft(NEW_ID, drafts.get_draft(NEW_ID)["version"], ACTOR, REASON)
        stored = read("programme_drafts", NEW_ID).to_dict()
        self.assertEqual((stored["draft_status"], stored["revision"], stored["record"]["title"]),
                         ("withdrawn", 3, "Diploma in IT Renamed"))

    def test_06_announcements_lifecycle(self):
        created = system.create_announcement(ACTOR, "Integration notice", "Body text.")
        announcement_id = created["announcement_id"]

        def current():
            return next(a for a in system.list_announcements() if a["announcement_id"] == announcement_id)
        system.change_status(announcement_id, current()["version"], ACTOR, "publish")
        self.assertEqual([a["title"] for a in system.published_announcements()], ["Integration notice"])
        self.assertIsNotNone(current()["published_at"])
        system.change_status(announcement_id, current()["version"], ACTOR, "archive")
        self.assertEqual(system.published_announcements(), [])
        self.assertEqual(count("announcement_audit"), 3)
        self.assertEqual(count("announcements"), 1)

    def test_07_dashboard_and_combined_audit_on_real_firestore(self):
        db = STATE["db"]
        db.collection("users").document("it-student").create({"name": "Synthetic", "email": "s@example.test",
                                                              "role": "spm_leaver", "currentStep": 2})
        db.collection("results").document("it-student").create({"status": "manual_entry", "results": []})
        stats = dashboard.dashboard_stats(ACTOR)
        self.assertEqual((stats["students"]["profiles"], stats["students"]["by_student_type"]["spm_leaver"],
                          stats["students"]["results_records"]["manual_entry"]), (1, 1, 1))
        self.assertEqual((stats["programmes"]["active"], stats["programmes"]["archived"], stats["programmes"]["draft_count"]),
                         (2, 1, 0))
        self.assertEqual(stats["announcements"]["archived"], 1)
        history = admin.list_all_audit(ACTOR)
        self.assertEqual(history["count"], count("programme_audit"))
        self.assertTrue(all(entry["by_you"] for entry in history["entries"]))
        self.assertNotIn("Synthetic", str(stats))

    def test_08_simultaneous_creates_with_one_code_exactly_one_commits(self):
        """Admin Batch 3: both requests pass every read-based check before either commits (barrier)."""
        barrier = threading.Barrier(2, timeout=20)
        real_claim = drafts._claim

        def claim_then_wait(db, batch, code, draft_id):
            real_claim(db, batch, code, draft_id)
            barrier.wait()
        outcomes = {}
        audits_before, drafts_before = count("programme_audit"), count("programme_drafts")

        def run(draft_id):
            try:
                outcomes[draft_id] = drafts.create_draft(ACTOR, draft_id, new_record(
                    programme_code="Z95", alternative_pathway_ids=[ALPHA]), None, REASON)
            except admin.ProgramAdminError as exc:
                outcomes[draft_id] = exc.code
        with mock.patch.object(drafts, "_claim", side_effect=claim_then_wait):
            threads = [threading.Thread(target=run, args=(i,)) for i in ("unikl_it_race_one", "unikl_it_race_two")]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(30)
        failures = [v for v in outcomes.values() if v == drafts.CODE_IN_USE]
        self.assertEqual((len(outcomes), len(failures)), (2, 1), outcomes)
        winner = next(k for k, v in outcomes.items() if v != drafts.CODE_IN_USE)
        loser = next(k for k in outcomes if k != winner)
        self.assertFalse(read("programme_drafts", loser).exists, "no orphaned draft")
        self.assertEqual(count("programme_drafts"), drafts_before + 1)
        self.assertEqual(count("programme_audit"), audits_before + 1, "no orphaned audit record")
        claim = read("programme_code_claims", "Z95").to_dict()
        self.assertEqual((claim["draft_id"], claim["active"]), (winner, True))


if __name__ == "__main__":
    unittest.main()
