# backend/tests/test_restore_programs_snapshot.py
"""
Admin Batch 3: safeguards of scripts/restore_programs_snapshot_emulator.py.

Run from the backend directory:
    python -m unittest tests.test_restore_programs_snapshot -v

Safety: synthetic snapshots written to a temporary folder (encoded with the executor's encode_value); the strict
in-memory Firestore fake of tests/test_admin_programs.py; the emulator checks are exercised with patched environments.
No Firebase app, emulator, network or credential is used, and the real snapshot outside the repository is not read.
"""
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from scripts import execute_catalogue_2027_emulator as executor  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from scripts import restore_programs_snapshot_emulator as restore  # noqa: E402
from tests.test_admin_programs import FakeFirestore, reviewed_eligibility  # noqa: E402
from tests.test_firebase_config import firebase_env  # noqa: E402
from tests.test_program_repository import program_doc  # noqa: E402

IDS = ("unikl_r_alpha", "unikl_r_bravo", "unikl_r_charlie")


def documents():
    docs = {}
    for doc_id in IDS:
        doc = program_doc(doc_id, alternative_pathway_ids=[], eligibility=reviewed_eligibility("A52"))
        for name in ("created_at", "updated_at", "updated_by", "version"):
            doc.pop(name)
        docs[doc_id] = doc
    docs["unikl_r_charlie"]["status"] = "archived"
    docs["unikl_r_charlie"]["eligibility"] = None
    return docs


def expectation(docs):
    return restore.Expectation(planner.fingerprint([[i, docs[i]] for i in sorted(docs)]), 3, 2, 1, 2,
                               (restore.T101_ID,))


class LimitingFirestore(FakeFirestore):
    def collection(self, name):
        collection = super().collection(name)
        collection.limit = lambda n: collection
        return collection


class RestoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.docs = documents()
        self.expected = expectation(self.docs)

    def write_snapshot(self, docs=None, **header):
        docs = docs or self.docs
        body = {"snapshot_format": restore.SNAPSHOT_FORMAT, "collection": "programs", "project_id": "demo-route2unikl",
                "subcollections": "none",
                "content_fingerprint": planner.fingerprint([[i, docs[i]] for i in sorted(docs)]),
                "documents": [{"id": i, "data": executor.encode_value(docs[i]), "update_time": "x"} for i in sorted(docs)]}
        body.update(header)
        path = self.dir / "snapshot.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        return path, hashlib.sha256(path.read_bytes()).hexdigest()


class SnapshotVerificationTests(RestoreTestCase):
    def test_a_valid_snapshot_decodes_with_original_ids_and_types(self):
        path, sha = self.write_snapshot()
        decoded = restore.verify_snapshot(path, sha, self.expected)
        self.assertEqual(decoded, self.docs)
        self.assertIs(type(decoded["unikl_r_alpha"]["min_spm_credits"]), int)
        self.assertIs(type(decoded["unikl_r_alpha"]["requires_science"]), bool)

    def test_integrity_and_content_problems_are_refused(self):
        path, sha = self.write_snapshot()
        cases = {"wrong sha": (path, "0" * 64), "malformed sha": (path, "XYZ"), "missing file": (self.dir / "none", sha)}
        for label, (target, digest) in cases.items():
            with self.subTest(label), self.assertRaises(restore.RestoreRefused):
                restore.verify_snapshot(target, digest, self.expected)
        tampered = copy.deepcopy(self.docs)
        tampered["unikl_r_alpha"]["title"] = "Tampered"
        for label, header in {"recorded fingerprint": {"content_fingerprint": "0" * 64},
                              "other project": {"project_id": "route2unikl"}, "format": {"snapshot_format": "x/2"},
                              "collection": {"collection": "users"}}.items():
            with self.subTest(label):
                path2, sha2 = self.write_snapshot(**header)
                with self.assertRaises(restore.RestoreRefused):
                    restore.verify_snapshot(path2, sha2, self.expected)
        path3, sha3 = self.write_snapshot(tampered)          # self-consistent, but not the expected content
        with self.assertRaises(restore.RestoreRefused):
            restore.verify_snapshot(path3, sha3, self.expected)

    def test_sha256sums_must_agree_when_present(self):
        path, sha = self.write_snapshot()
        (self.dir / "SHA256SUMS.txt").write_text(f"{'1' * 64} *snapshot.json\n", encoding="utf-8")
        with self.assertRaises(restore.RestoreRefused):
            restore.verify_snapshot(path, sha, self.expected)
        (self.dir / "SHA256SUMS.txt").write_text(f"{sha} *snapshot.json\n", encoding="utf-8")
        restore.verify_snapshot(path, sha, self.expected)

    def test_t101_counts_and_invalid_documents_are_refused(self):
        with_t101 = copy.deepcopy(self.docs)
        with_t101[restore.T101_ID] = {**with_t101["unikl_r_alpha"], "program_id": restore.T101_ID}
        path, sha = self.write_snapshot(with_t101)
        expected = expectation(with_t101)._replace(documents=4, active=3, eligibility_objects=3)
        with self.assertRaisesRegex(restore.RestoreRefused, "must be absent"):
            restore.verify_snapshot(path, sha, expected)
        invalid = copy.deepcopy(self.docs)
        invalid["unikl_r_alpha"]["status"] = "deleted"
        path, sha = self.write_snapshot(invalid)
        with self.assertRaises(restore.RestoreRefused):
            restore.verify_snapshot(path, sha, expectation(invalid))
        path, sha = self.write_snapshot()
        with self.assertRaisesRegex(restore.RestoreRefused, "documents"):
            restore.verify_snapshot(path, sha, self.expected._replace(documents=35))


class EmulatorSafeguardTests(RestoreTestCase):
    def test_non_emulator_environments_are_refused_before_connecting(self):
        connect = mock.Mock(side_effect=AssertionError("must not connect"))
        for env in ({}, {"ROUTE2UNIKL_FIREBASE_MODE": "production"},
                    {"ROUTE2UNIKL_FIREBASE_MODE": "emulator", "ROUTE2UNIKL_EMULATOR_PROJECT_ID": "demo-other",
                     "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080", "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"}):
            with self.subTest(env=env), firebase_env(env), mock.patch.object(planner, "connect", connect):
                with self.assertRaises(restore.RestoreRefused):
                    restore.connect_to_empty_emulator()
        connect.assert_not_called()

    def test_a_non_empty_collection_is_refused_and_nothing_is_written(self):
        db = LimitingFirestore()
        db.put("existing_programme", {"program_id": "existing_programme"})
        with mock.patch.object(planner, "check_emulator_environment"), \
                mock.patch.object(planner, "connect", return_value=db), mock.patch.object(executor, "verify_client"):
            with self.assertRaisesRegex(restore.RestoreRefused, "not empty"):
                restore.connect_to_empty_emulator()
        self.assertEqual(db.commits, [])

    def test_restore_is_one_create_only_batch_with_full_verification(self):
        db = LimitingFirestore()
        evidence = restore.restore(db, copy.deepcopy(self.docs), self.expected)
        self.assertEqual(len(db.commits), 1)
        self.assertEqual(db.commits[0]["retry"], None)
        self.assertEqual({op[0] for op in db.commits[0]["ops"]}, {"create"})
        self.assertEqual(sorted(op[2] for op in db.commits[0]["ops"]), sorted(IDS))
        self.assertEqual(db.collection("programs").docs, self.docs)
        self.assertEqual(evidence["content_fingerprint"], self.expected.content_fingerprint)
        self.assertRegex(evidence["update_time_fingerprint"], "^[0-9a-f]{64}$")
        self.assertEqual(evidence["counts"], {"documents": 3, "active": 2, "archived": 1, "eligibility_objects": 2})

    def test_a_failed_or_unverifiable_commit_is_reported_not_retried(self):
        db = LimitingFirestore()
        db.commit_error = RuntimeError("boom")
        with self.assertRaises(restore.RestoreUnverified):
            restore.restore(db, copy.deepcopy(self.docs), self.expected)
        self.assertEqual(len(db.commits), 1, "never retried")
        db2 = LimitingFirestore()
        with self.assertRaisesRegex(restore.RestoreUnverified, "content fingerprint"):
            restore.restore(db2, copy.deepcopy(self.docs), self.expected._replace(content_fingerprint="0" * 64))


class RestoreEvidenceTests(RestoreTestCase):
    def evidence(self, **changes):
        record = {"content_fingerprint": restore.MIGRATED_CATALOGUE.content_fingerprint,
                  "snapshot_sha256": restore.MIGRATED_SNAPSHOT_SHA256, "project_id": "demo-route2unikl",
                  "collection": "programs", "counts": {"documents": 35, "active": 34, "archived": 1,
                                                      "eligibility_objects": 34},
                  "absent_ids": [restore.T101_ID], "update_time_fingerprint": "e" * 64}
        record.update(changes)
        path = self.dir / "evidence.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        return path

    def test_valid_evidence_is_accepted(self):
        self.assertEqual(restore.verify_restore_evidence(self.evidence())["update_time_fingerprint"], "e" * 64)

    def test_evidence_of_other_content_or_snapshots_is_refused(self):
        for changes in ({"content_fingerprint": "0" * 64}, {"snapshot_sha256": "1" * 64}, {"project_id": "route2unikl"},
                        {"counts": {"documents": 35, "active": 35, "archived": 0, "eligibility_objects": 34}},
                        {"absent_ids": []}, {"update_time_fingerprint": "not-a-fingerprint"}):
            with self.subTest(changes=changes), self.assertRaises(restore.RestoreRefused):
                restore.verify_restore_evidence(self.evidence(**changes))
        with self.assertRaises(restore.RestoreRefused):
            restore.verify_restore_evidence(self.dir / "missing.json")

    def test_the_accepted_snapshot_hash_is_bound(self):
        self.assertEqual(restore.MIGRATED_SNAPSHOT_SHA256,
                         "d11a7ff015db4ebc159ec109e12c2a72202ac8e5cabd04642d679008b6904726")


class CommandLineTests(RestoreTestCase):
    def run_main(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = restore.main(list(args))
        return code, out.getvalue()

    def test_apply_needs_confirmation_and_an_evidence_dir_outside_the_repository(self):
        path, sha = self.write_snapshot()
        base = ["--snapshot", str(path), "--expected-sha256", sha, "--apply"]
        for extra in ([], ["--confirm-project", "demo-route2unikl"], ["--confirm-project", "route2unikl",
                                                                       "--evidence-dir", str(self.dir)],
                      ["--confirm-project", "demo-route2unikl", "--evidence-dir", str(BACKEND_DIR)],
                      ["--confirm-project", "demo-route2unikl", "--evidence-dir", "relative"]):
            with self.subTest(extra=extra):
                code, output = self.run_main(*base, *extra)
                self.assertEqual(code, 1, output)
                self.assertIn("REFUSED", output)

    def test_the_real_snapshot_expectation_is_bound_to_the_accepted_values(self):
        self.assertEqual(restore.MIGRATED_CATALOGUE, restore.Expectation(
            "b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8", 35, 34, 1, 34,
            ("unikl_mestech_diploma_nursing",)))

    def test_the_script_writes_programs_only_and_never_deletes(self):
        source = (BACKEND_DIR / "scripts" / "restore_programs_snapshot_emulator.py").read_text(encoding="utf-8")
        for forbidden in (".set(", ".delete(", "batch.update(", "document(doc_id).update(", "recursive_delete",
                          "apply_plan", "execute("):
            self.assertNotIn(forbidden, source)
        self.assertEqual(source.count("batch.create("), 1)


if __name__ == "__main__":
    unittest.main()
