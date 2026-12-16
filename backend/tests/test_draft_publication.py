# backend/tests/test_draft_publication.py
"""
M5-2: controlled programme draft publication (services/program_draft_service.publish_draft,
POST /api/admin/programme-drafts/{draft_id}/publish). Uses the Admin Batch 2 in-memory Firestore (atomic batches with
real create / update-time preconditions) and fictional drafts only.

Run from the backend directory:
    python -m unittest tests.test_draft_publication -v

Safety: no Firebase app, emulator, network or AI; no real programme record.
"""
import copy
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from services import program_draft_service as drafts  # noqa: E402
from tests.test_admin_batch2 import ADMIN, NEW_ID, REASON, Batch2TestCase, new_record  # noqa: E402
from tests.test_admin_programs import reviewed_eligibility  # noqa: E402

PUBLISH = f"/api/admin/programme-drafts/{NEW_ID}/publish"


class PublicationTests(Batch2TestCase):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.create(eligibility=reviewed_eligibility("A52")).status_code, 200)

    def publish(self, draft_id=NEW_ID, confirm_id=NEW_ID, confirm_code="Z99", version=None, reason=REASON):
        body = {"expected_version": version or self.draft(draft_id)["version"], "reason": reason,
                "confirm_program_id": confirm_id, "confirm_programme_code": confirm_code}
        return self.client.post(f"/api/admin/programme-drafts/{draft_id}/publish", json=body, headers=ADMIN)

    def test_a_complete_draft_with_provisional_rules_is_ready_and_publishes_atomically(self):
        readiness = self.draft()["publish_readiness"]
        self.assertEqual(readiness, {"allowed": True, "blockers": []})
        response = self.publish()
        self.assertEqual(response.status_code, 200, response.text)
        programme = self.db.collection("programs").docs[NEW_ID]
        self.assertEqual((programme["status"], programme["programme_code"], programme["eligibility"]["revision"]),
                         ("active", "Z99", reviewed_eligibility("A52")["revision"]))
        draft = self.db.collection("programme_drafts").docs[NEW_ID]
        self.assertEqual((draft["draft_status"], draft["published_program_id"], draft["revision"]),
                         ("published", NEW_ID, 2))
        ops = self.db.commits[-1]["ops"]
        self.assertEqual([(kind, collection) for kind, collection, _ in ops],
                         [("create", "programs"), ("update", "programme_drafts"), ("create", "programme_audit"),
                          ("create", "programme_audit")], "one atomic batch")
        audits = {a["operation"]: a for a in self.db.audit()}
        self.assertEqual((audits["publish"]["target"], audits["publish"]["statusAfter"]), ("programme", "active"))
        self.assertEqual((audits["publish_draft"]["target"], audits["publish_draft"]["statusAfter"]),
                         ("draft", "published"))
        self.assertEqual(response.json()["draft"]["published_program_id"], NEW_ID)
        # Immediately visible to the student catalogue and the admin programme list; no longer a live draft.
        self.assertIn(NEW_ID, [p["program_id"] for p in self.client.get("/api/programs").json()["programs"]])
        self.assertEqual(self.client.get(f"/api/programs/{NEW_ID}").status_code, 200)
        listed = [i["draft_id"] for i in self.client.get("/api/admin/programme-drafts", headers=ADMIN).json()["items"]]
        self.assertNotIn(NEW_ID, listed)
        history = self.client.get("/api/admin/programme-drafts?include_withdrawn=true", headers=ADMIN).json()["items"]
        self.assertEqual(next(i for i in history if i["draft_id"] == NEW_ID)["draft_status"], "published")

    def test_publication_needs_the_exact_programme_id_and_code(self):
        before = len(self.db.commits)
        for confirm_id, confirm_code in ((NEW_ID, "z99"), (NEW_ID, "Z98"), ("unikl_test_diploma_other", "Z99"),
                                         (NEW_ID.upper(), "Z99")):
            with self.subTest(confirm_id=confirm_id, confirm_code=confirm_code):
                self.assertEqual(self.code(self.publish(confirm_id=confirm_id, confirm_code=confirm_code), 422),
                                 "PUBLICATION_CONFIRMATION_MISMATCH")
        self.assertEqual(len(self.db.commits), before, "nothing committed")
        self.assertNotIn(NEW_ID, self.db.collection("programs").docs)

    def test_a_stale_version_or_a_finished_draft_is_never_published(self):
        stale = self.draft()["version"]
        record = new_record(title="Diploma in New Testing (edited)")
        self.assertEqual(self.client.put(f"/api/admin/programme-drafts/{NEW_ID}", headers=ADMIN, json={
            "expected_version": stale, "reason": REASON, "record": record}).status_code, 200)
        self.assertEqual(self.code(self.publish(version=stale), 409), "PROGRAM_CHANGED")
        self.assertEqual(self.publish().status_code, 200)
        self.assertEqual(self.code(self.publish(), 409), "OPERATION_BLOCKED", "already published")
        self.assertEqual(self.draft()["publish_readiness"]["allowed"], False)

    def test_drafts_without_established_rules_stay_blocked(self):
        cases = {"no rules": None}
        unverified = reviewed_eligibility("A52")
        unverified["verification"]["status"] = "unverified"
        cases["unverified"] = unverified
        cases["incomplete (U50)"] = reviewed_eligibility("U50")
        for index, (label, eligibility) in enumerate(cases.items()):
            draft_id, code = f"unikl_test_diploma_block{index}", f"Z9{index}"
            with self.subTest(label):
                self.assertEqual(self.create(draft_id, new_record(programme_code=code), eligibility=eligibility)
                                 .status_code, 200)
                readiness = self.draft(draft_id)["publish_readiness"]
                self.assertFalse(readiness["allowed"])
                response = self.publish(draft_id=draft_id, confirm_id=draft_id, confirm_code=code)
                self.assertEqual(self.code(response, 409), "OPERATION_BLOCKED")
                self.assertNotIn(draft_id, self.db.collection("programs").docs)
        self.assertIn("not established", self.draft("unikl_test_diploma_block1")["publish_readiness"]["blockers"][0])

    def test_a_programme_created_with_the_same_id_or_code_blocks_publication(self):
        clash = copy.deepcopy(self.db.collection("programs").docs[next(iter(self.db.collection("programs").docs))])
        self.db.add("programs", NEW_ID, {**clash, "program_id": NEW_ID})
        self.assertFalse(self.draft()["publish_readiness"]["allowed"])
        self.assertEqual(self.code(self.publish(), 409), "OPERATION_BLOCKED")

    def test_a_programme_created_between_the_checks_and_the_commit_writes_nothing(self):
        record = copy.deepcopy(self.db.collection("programme_drafts").docs[NEW_ID]["record"])

        def race():
            self.db.collection("programs").docs[NEW_ID] = {**record, "program_id": NEW_ID, "status": "active"}
            self.db.collection("programs").times[NEW_ID] = self.db.collection("programme_drafts").times[NEW_ID]
            self.db.before_commit = None
        self.db.before_commit = race
        audits = len(self.db.audit())
        response = self.publish()
        self.assertEqual(self.code(response, 422), "VALIDATION_FAILED")
        self.assertIn("created meanwhile", " ".join(response.json()["detail"].get("reasons", [])))
        self.assertEqual(self.db.collection("programme_drafts").docs[NEW_ID]["draft_status"], "draft")
        self.assertEqual(len(self.db.audit()), audits, "no audit for a refused batch")

    def test_t101_can_never_be_drafted_or_published(self):
        self.assertIn(self.create("unikl_mestech_diploma_nursing", new_record(programme_code="Z97"),
                                  eligibility=reviewed_eligibility("A52")).status_code, (409, 422))
        self.assertNotIn("unikl_mestech_diploma_nursing", self.db.collection("programs").docs)
        self.assertIn("unikl_mestech_diploma_nursing", drafts.PROTECTED_IDS)

    def test_students_cannot_publish(self):
        body = {"expected_version": self.draft()["version"], "reason": REASON, "confirm_program_id": NEW_ID,
                "confirm_programme_code": "Z99"}
        for token in (None, "student-token", "string-admin-token"):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            self.assertIn(self.client.post(PUBLISH, json=body, headers=headers).status_code, (401, 403))
        self.assertNotIn(NEW_ID, self.db.collection("programs").docs)


class ReadOnlyPublicationTests(Batch2TestCase):
    writes = False

    def test_the_publish_route_does_not_exist_where_catalogue_writes_are_off(self):
        response = self.client.post(PUBLISH, headers=ADMIN, json={"expected_version": "x", "reason": REASON,
                                                                   "confirm_program_id": NEW_ID,
                                                                   "confirm_programme_code": "Z99"})
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
