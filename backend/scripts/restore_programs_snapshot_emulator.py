# backend/scripts/restore_programs_snapshot_emulator.py
"""
EMULATOR-ONLY restore of a verified programmes-only snapshot (Admin Batch 3; procedure: docs/CATALOGUE_2027_MIGRATION.md
section 4.14). It never runs a migration plan and never touches any collection other than `programs`.

From backend/, with the emulator environment of CLAUDE.md (project demo-route2unikl, Firestore 127.0.0.1:8080, Auth
127.0.0.1:9099):

    python -m scripts.restore_programs_snapshot_emulator --snapshot <file> --expected-sha256 <hex>
        DRY RUN (default): verifies the snapshot offline, then the emulator environment, the client and that
        `programs` is empty. Writes nothing.
    python -m scripts.restore_programs_snapshot_emulator --snapshot <file> --expected-sha256 <hex> --apply \
            --confirm-project demo-route2unikl --evidence-dir <existing directory outside the repository>
        Restores: the same checks, then ONE create-only atomic batch of every document with its original ID and
        decoded value types (SDK retries disabled), a full read-back, and a never-overwriting evidence record.

Snapshot checks (before Firebase is touched): the file's SHA-256 equals --expected-sha256 (and its SHA256SUMS.txt
line, when that file is present); format route2unikl-programs-snapshot/1, collection programs, project
demo-route2unikl, no subcollections; unique valid IDs; lossless decoding (the executor's decode_value); the recomputed
content fingerprint equals both the recorded one and the expected one; 35 documents, 34 active, 1 archived, 34
eligibility objects, T101 absent; every document passes the programme contract and the Firestore storage checks.

After the restore the content fingerprint must equal the expected one exactly. Update times are new (server-generated):
the new update-time fingerprint is recorded as separate restoration evidence and is NOT compared with the original.

Exit codes: 0 = verified (dry run passed, or restored and verified); 1 = refused, nothing written;
            2 = written but not verified, or commit outcome unknown (inspect manually; nothing is retried or deleted).
"""
import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from scripts import execute_catalogue_2027_emulator as executor  # noqa: E402
from scripts import migrate_catalogue_2027_emulator as planner  # noqa: E402
from services import firestore_storage as storage  # noqa: E402
from services import program_repository as repository  # noqa: E402

SNAPSHOT_FORMAT = "route2unikl-programs-snapshot/1"
REQUIRED_PROJECT_ID = planner.REQUIRED_PROJECT_ID
COMMIT_TIMEOUT_SECONDS = 60.0
T101_ID = "unikl_mestech_diploma_nursing"
_HEX64 = re.compile(r"^[0-9a-f]{64}$")


class Expectation(NamedTuple):
    content_fingerprint: str
    documents: int
    active: int
    archived: int
    eligibility_objects: int
    absent_ids: Tuple[str, ...]


# The verified M4-3D5 snapshot (owner-accepted; docs/PROJECT_STATUS.md section 8 AK).
MIGRATED_CATALOGUE = Expectation("b2c34399923a680a18e767c2a281029a58d8157892133fc450c344ac577f9fd8",
                                 35, 34, 1, 34, (T101_ID,))


# SHA-256 of the owner-accepted snapshot file (migration-evidence/M4-3D5-SNAPSHOT).
MIGRATED_SNAPSHOT_SHA256 = "d11a7ff015db4ebc159ec109e12c2a72202ac8e5cabd04642d679008b6904726"


class RestoreRefused(Exception):
    """Nothing was written."""


class RestoreUnverified(Exception):
    """Something was (or may have been) written but could not be verified."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def _counts(documents: Dict[str, Dict[str, Any]]) -> Dict[str, int]:
    statuses = [data.get("status") for data in documents.values()]
    return {"documents": len(documents), "active": statuses.count(repository.STATUS_ACTIVE),
            "archived": statuses.count(repository.STATUS_ARCHIVED),
            "eligibility_objects": sum(1 for data in documents.values() if data.get("eligibility") is not None)}


def check_expectation(documents: Dict[str, Dict[str, Any]], expected: Expectation, label: str) -> List[str]:
    problems = []
    content = planner.fingerprint([[doc_id, documents[doc_id]] for doc_id in sorted(documents)])
    if content != expected.content_fingerprint:
        problems.append(f"{label}: content fingerprint {content} differs from the expected one")
    counts = _counts(documents)
    for name in ("documents", "active", "archived", "eligibility_objects"):
        if counts[name] != getattr(expected, name):
            problems.append(f"{label}: {counts[name]} {name}, expected {getattr(expected, name)}")
    for doc_id in expected.absent_ids:
        if doc_id in documents:
            problems.append(f"{label}: {doc_id} must be absent")
    return problems


def verify_snapshot(path: Path, expected_sha256: str, expected: Expectation = MIGRATED_CATALOGUE
                    ) -> Dict[str, Dict[str, Any]]:
    """The decoded documents of a verified snapshot. Reads the file only; contacts nothing."""
    if not isinstance(expected_sha256, str) or not _HEX64.fullmatch(expected_sha256):
        raise RestoreRefused("--expected-sha256 must be 64 lowercase hexadecimal characters")
    if not path.is_file():
        raise RestoreRefused("the snapshot file does not exist")
    actual = sha256_file(path)
    if actual != expected_sha256:
        raise RestoreRefused(f"snapshot SHA-256 {actual} differs from the expected value")
    sums = path.with_name("SHA256SUMS.txt")
    if sums.is_file():
        listed = {line.split()[1].lstrip("*"): line.split()[0] for line in sums.read_text(encoding="utf-8").splitlines()
                  if len(line.split()) == 2}
        if listed.get(path.name) != actual:
            raise RestoreRefused("SHA256SUMS.txt does not list this snapshot with the same SHA-256")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise RestoreRefused("the snapshot is not valid JSON") from None
    header = {"snapshot_format": SNAPSHOT_FORMAT, "collection": repository.PROGRAMS_COLLECTION,
              "project_id": REQUIRED_PROJECT_ID, "subcollections": "none"}
    for name, value in header.items():
        if not isinstance(data, dict) or data.get(name) != value:
            raise RestoreRefused(f"snapshot {name} must be {value!r}")
    entries = data.get("documents")
    if not isinstance(entries, list):
        raise RestoreRefused("snapshot documents must be a list")
    documents: Dict[str, Dict[str, Any]] = {}
    problems: List[str] = []
    for index, entry in enumerate(entries):
        doc_id = entry.get("id") if isinstance(entry, dict) else None
        if not repository.is_valid_program_id(doc_id) or doc_id in documents:
            raise RestoreRefused(f"documents[{index}]: missing, invalid or repeated document ID")
        try:
            decoded = executor.decode_value(entry["data"])
        except (KeyError, TypeError, ValueError, executor.BackupError):
            raise RestoreRefused(f"{doc_id}: the data cannot be decoded") from None
        if not isinstance(decoded, dict) or "__geopoint__" in json.dumps(decoded, default=str) \
                or "__reference__" in json.dumps(decoded, default=str):
            raise RestoreRefused(f"{doc_id}: unsupported value types for a programme document")
        try:
            repository.normalize_program(doc_id, decoded)
        except repository.InvalidProgramDocument as exc:
            problems.append(f"{doc_id}: {exc}")
        problems += storage.describe(storage.document_issues(decoded, doc_id), doc_id)
        documents[doc_id] = decoded
    recorded = data.get("content_fingerprint")
    recomputed = planner.fingerprint([[doc_id, documents[doc_id]] for doc_id in sorted(documents)])
    if recorded != recomputed:
        problems.append("the recorded content fingerprint does not match the decoded documents")
    problems += check_expectation(documents, expected, "snapshot")
    if problems:
        raise RestoreRefused("; ".join(problems))
    return documents


def connect_to_empty_emulator():
    """The verified emulator client; refuses a non-empty `programs` collection. Reads at most one document."""
    try:
        planner.check_emulator_environment()
        db = planner.connect()
        executor.verify_client(db)
    except (planner.PlannerRefused, executor.ExecutorRefused) as exc:
        raise RestoreRefused(f"emulator environment refused: {exc}") from None
    if any(True for _ in db.collection(repository.PROGRAMS_COLLECTION).limit(1).stream()):
        raise RestoreRefused("the programs collection is not empty; restoring never overwrites or merges")
    return db


def restore(db, documents: Dict[str, Dict[str, Any]], expected: Expectation = MIGRATED_CATALOGUE) -> Dict[str, Any]:
    """ONE create-only atomic batch, then a full read-back. Returns the restoration evidence."""
    batch = db.batch()
    collection = db.collection(repository.PROGRAMS_COLLECTION)
    for doc_id in sorted(documents):
        batch.create(collection.document(doc_id), documents[doc_id])
    try:
        batch.commit(retry=None, timeout=COMMIT_TIMEOUT_SECONDS)
    except Exception as exc:
        raise RestoreUnverified(f"commit outcome unknown or rejected ({type(exc).__name__}); inspect the emulator "
                                "manually; nothing is retried") from None
    stored = planner.read_programmes(db)
    restored = {doc_id: item.data for doc_id, item in stored.items()}
    problems = check_expectation(restored, expected, "restored collection")
    if sorted(restored) != sorted(documents):
        problems.append("restored collection: the document IDs differ from the snapshot")
    if problems:
        raise RestoreUnverified("; ".join(problems))
    result = planner.snapshot(stored)
    return {"content_fingerprint": result.content_fingerprint,
            "update_time_fingerprint": result.version_fingerprint, "counts": _counts(restored),
            "absent_ids": list(expected.absent_ids)}


def verify_restore_evidence(path: Path, expected: Expectation = MIGRATED_CATALOGUE,
                            snapshot_sha256: str = MIGRATED_SNAPSHOT_SHA256) -> Dict[str, Any]:
    """Validates a restoration evidence record (read-only). Used by the M4-3D5 verification to accept a RESTORED
    catalogue: the content must still be the accepted one, restored from the accepted snapshot; update times are
    restoration evidence only and are never compared with the original migration's."""
    try:
        evidence = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise RestoreRefused("the restoration evidence file cannot be read") from None
    expected_counts = {"documents": expected.documents, "active": expected.active, "archived": expected.archived,
                       "eligibility_objects": expected.eligibility_objects}
    checks = {
        "content_fingerprint": expected.content_fingerprint, "snapshot_sha256": snapshot_sha256,
        "project_id": REQUIRED_PROJECT_ID, "collection": repository.PROGRAMS_COLLECTION, "counts": expected_counts,
    }
    if not isinstance(evidence, dict):
        raise RestoreRefused("the restoration evidence must be an object")
    problems = [name for name, value in checks.items() if evidence.get(name) != value]
    if not set(expected.absent_ids) <= set(evidence.get("absent_ids") or []):
        problems.append("absent_ids")
    if not isinstance(evidence.get("update_time_fingerprint"), str) \
            or not _HEX64.fullmatch(evidence["update_time_fingerprint"]):
        problems.append("update_time_fingerprint")
    if problems:
        raise RestoreRefused(f"restoration evidence does not match the accepted snapshot: {', '.join(problems)}")
    return evidence


def write_evidence(directory: Path, evidence: Dict[str, Any]) -> Path:
    if not directory.is_absolute() or not directory.is_dir() or executor._inside_repository(directory):
        raise RestoreRefused("--evidence-dir must be an existing absolute directory outside the repository")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"programs-restore-evidence-{stamp}.json"
    executor._write_new_file(path, json.dumps(evidence, indent=2, sort_keys=True) + "\n")
    return path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--expected-sha256", required=True)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm-project")
    parser.add_argument("--evidence-dir")
    args = parser.parse_args(argv)
    try:
        if args.apply and (args.confirm_project != REQUIRED_PROJECT_ID or not args.evidence_dir):
            raise RestoreRefused(f"--apply needs --confirm-project {REQUIRED_PROJECT_ID} and --evidence-dir")
        evidence_dir = Path(args.evidence_dir) if args.evidence_dir else None
        if evidence_dir is not None and (not evidence_dir.is_absolute() or not evidence_dir.is_dir()
                                         or executor._inside_repository(evidence_dir)):
            raise RestoreRefused("--evidence-dir must be an existing absolute directory outside the repository")
        snapshot_path = Path(args.snapshot)
        documents = verify_snapshot(snapshot_path, args.expected_sha256)
        print(f"Snapshot verified: {len(documents)} documents; content fingerprint "
              f"{MIGRATED_CATALOGUE.content_fingerprint}")
        db = connect_to_empty_emulator()
        print("Emulator verified: project demo-route2unikl, programs collection empty")
        if not args.apply:
            print("DRY RUN: nothing was written. Add --apply --confirm-project demo-route2unikl --evidence-dir <dir>.")
            return 0
        evidence = restore(db, documents)
    except RestoreRefused as exc:
        print(f"REFUSED (nothing written): {exc}")
        return 1
    except RestoreUnverified as exc:
        print(f"NOT VERIFIED: {exc}")
        return 2
    evidence = {**evidence, "restored_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "snapshot_file": snapshot_path.name, "snapshot_sha256": args.expected_sha256,
                "project_id": REQUIRED_PROJECT_ID, "collection": repository.PROGRAMS_COLLECTION,
                "note": "update_time_fingerprint is new restoration evidence; the original migration's "
                        "update-time fingerprint cannot be reproduced by a restore"}
    print(json.dumps(evidence, indent=2, sort_keys=True))
    try:
        path = write_evidence(evidence_dir, evidence)
    except (RestoreRefused, executor.BackupError, OSError) as exc:
        print(f"RESTORED AND VERIFIED, but the evidence record was not written ({exc}); keep the output above.")
        return 2
    print(f"RESTORED AND VERIFIED. Evidence: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
