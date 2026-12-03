# backend/scripts/import_programs_emulator.py
"""
EMULATOR-ONLY, CREATE-ONLY programme importer (Milestone M4-2A).

Copies the existing programme catalogue (frontend/src/assets/unikl_foundation_testplan.json: 35 programmes,
118 preparatory resources) into the local Firestore emulator's `programs` collection, one document per programme,
with the existing program_id as the document ID and an explicit status of "active".

Usage, from backend/, in a terminal set up for emulator mode (see CLAUDE.md, "Backend Firebase mode"):

    python -m scripts.import_programs_emulator
        Dry run (the default): validates the catalogue, reads the emulator to find existing-document
        conflicts, prints a report and writes nothing.

    python -m scripts.import_programs_emulator --apply --confirm-project demo-route2unikl
        Creates the programmes. Only with the owner's approval, only on the local emulator.

Safety:
  * Emulator only: ROUTE2UNIKL_FIREBASE_MODE must be exactly "emulator", the emulator project exactly
    demo-route2unikl and FIRESTORE_EMULATOR_HOST exactly 127.0.0.1:8080. Everything else that core/firebase.py
    checks for emulator mode applies too (loopback hosts, no GOOGLE_APPLICATION_CREDENTIALS, no conflicting
    project, no staging settings). Production and staging modes are refused before anything is contacted.
  * Firebase is reached only through core.firebase.initialize_firebase(), with the anonymous emulator
    credential: no service-account key is ever read. Nothing is contacted when this module is imported.
  * The whole catalogue is validated first (exactly the 18 existing fields, the M4-1 programme schema,
    unique IDs, resolvable alternative pathways, 35 programmes and 118 resources). Any problem refuses the import.
  * Create-only: one atomic batch of create() operations, which Firestore rejects as a whole if any document
    already exists. Nothing is ever updated, merged, overwritten or deleted, and no ID is generated.
  * Output contains programme IDs and counts only; no credentials, no student information.

Exit codes: 0 = dry run completed and the import would be permitted, or the import completed;
            1 = the import is not permitted (validation errors or conflicts) or did not complete;
            2 = the environment or the arguments were refused (nothing was contacted).
"""
import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Sequence

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from core import firebase as core_firebase  # noqa: E402
from services import firestore_storage  # noqa: E402
from services import program_repository as repository  # noqa: E402

REQUIRED_PROJECT_ID = "demo-route2unikl"
REQUIRED_FIRESTORE_HOST = "127.0.0.1:8080"
CATALOGUE_PATH = BACKEND_DIR.parent / "frontend" / "src" / "assets" / "unikl_foundation_testplan.json"
EXPECTED_PROGRAMME_COUNT = 35
EXPECTED_RESOURCE_COUNT = 118
IMPORT_STATUS = repository.STATUS_ACTIVE
MAX_BATCH_WRITES = 500  # Firestore's limit for one batch
MAX_LISTED_ERRORS = 25

EXIT_OK = 0
EXIT_NOT_PERMITTED = 1
EXIT_REFUSED = 2


class ImporterRefused(Exception):
    """The environment or the arguments are not acceptable. The message names settings, never values."""


class Preflight(NamedTuple):
    documents: Dict[str, Dict[str, Any]]  # program_id -> document to create, in catalogue order
    errors: List[str]
    duplicate_ids: List[str]
    foundation: int
    diploma: int
    resources: int


# ------------------------------------------------------------------------------------------------- environment
def check_emulator_environment() -> str:
    """Refuse anything but the local Firestore emulator for demo-route2unikl. Contacts nothing."""
    try:
        mode = core_firebase.firebase_mode()
    except core_firebase.FirebaseConfigError as exc:
        raise ImporterRefused(str(exc)) from None
    if mode != core_firebase.EMULATOR_MODE:
        raise ImporterRefused(
            f"{core_firebase.MODE_ENV} must be '{core_firebase.EMULATOR_MODE}': this importer never writes to "
            "production or staging.")
    try:
        project_id = core_firebase.emulator_project_id()
    except core_firebase.FirebaseConfigError as exc:
        raise ImporterRefused(str(exc)) from None
    if project_id != REQUIRED_PROJECT_ID:
        raise ImporterRefused(f"{core_firebase.EMULATOR_PROJECT_ENV} must be {REQUIRED_PROJECT_ID}.")
    if os.environ.get(core_firebase.FIRESTORE_EMULATOR_ENV) != REQUIRED_FIRESTORE_HOST:
        raise ImporterRefused(f"{core_firebase.FIRESTORE_EMULATOR_ENV} must be {REQUIRED_FIRESTORE_HOST}.")
    return project_id


def connect():
    """The emulator Firestore client through core/firebase.py, verified to be exactly the required emulator."""
    db = core_firebase.initialize_firebase()
    core_firebase.check_runtime_configuration()
    config = core_firebase.initialized_config()
    if (config is None
            or config.mode != core_firebase.EMULATOR_MODE
            or config.project_id != REQUIRED_PROJECT_ID
            or config.firestore_emulator_host != REQUIRED_FIRESTORE_HOST
            or config.credential != core_firebase.EMULATOR_CREDENTIAL):
        raise ImporterRefused("Firebase is not initialised for the local emulator project demo-route2unikl.")
    return db


# --------------------------------------------------------------------------------------------------- catalogue
def load_catalogue(path: Path = CATALOGUE_PATH) -> Any:
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def preflight(records: Any) -> Preflight:
    """Validate the whole catalogue before any write. Errors name records and fields, never values."""
    errors: List[str] = []
    documents: Dict[str, Dict[str, Any]] = {}
    seen: List[str] = []
    if not isinstance(records, list):
        return Preflight({}, ["the catalogue must be a list of programmes"], [], 0, 0, 0)

    for index, record in enumerate(records):
        if not isinstance(record, dict):
            errors.append(f"record {index}: must be an object")
            continue
        program_id = record.get("program_id")
        label = program_id if repository.is_valid_program_id(program_id) else f"record {index}"
        missing = [name for name in repository.PROGRAM_FIELDS if name not in record]
        extra = sorted(name for name in record if name not in repository.PROGRAM_FIELDS)
        if missing or extra:
            details = []
            if missing:
                details.append("missing " + ", ".join(missing))
            if extra:
                details.append("unexpected " + ", ".join(extra))
            errors.append(f"{label}: must have exactly the 18 programme fields ({'; '.join(details)})")
            continue
        expected = {**{name: record[name] for name in repository.PROGRAM_FIELDS}, "status": IMPORT_STATUS}
        try:
            document = repository.normalize_program(program_id, expected)
        except repository.InvalidProgramDocument as exc:
            errors.append(f"{label}: {exc}")
            continue
        if document != expected:
            # For example a resource with fields beyond title, platform, subject and link: never drop data.
            errors.append(f"{label}: would not be stored unchanged (unexpected nested fields)")
            continue
        storage_problems = firestore_storage.document_issues(document, program_id)
        if storage_problems:  # M4-3D4C-R1: never attempt a write Firestore would reject
            errors.extend(firestore_storage.describe(storage_problems, f"{label}: not storable in Firestore"))
            continue
        seen.append(program_id)
        if program_id not in documents:
            documents[program_id] = document

    duplicate_ids = sorted(pid for pid, count in Counter(seen).items() if count > 1)
    for program_id in duplicate_ids:
        errors.append(f"{program_id}: duplicate program_id")
    for program_id, document in documents.items():
        for alternative in document["alternative_pathway_ids"]:
            if alternative not in documents:
                errors.append(f"{program_id}: alternative_pathway_ids refers to a programme not in the catalogue")

    resources = sum(len(d["preparatory_guideline"]) for d in documents.values())
    if len(documents) != EXPECTED_PROGRAMME_COUNT or len(seen) != EXPECTED_PROGRAMME_COUNT:
        errors.append(f"the catalogue must contain exactly {EXPECTED_PROGRAMME_COUNT} valid, distinct programmes")
    if resources != EXPECTED_RESOURCE_COUNT:
        errors.append(f"the catalogue must contain exactly {EXPECTED_RESOURCE_COUNT} preparatory resources")
    foundation = sum(1 for d in documents.values() if d["level"] == "Foundation")
    diploma = sum(1 for d in documents.values() if d["level"] == "Diploma")
    return Preflight(documents, errors, duplicate_ids, foundation, diploma, resources)


# ----------------------------------------------------------------------------------------------------- Firestore
def find_conflicts(db, program_ids: Sequence[str]) -> List[str]:
    """IDs that already exist in `programs` (read-only). The importer never touches existing documents."""
    collection = db.collection(repository.PROGRAMS_COLLECTION)
    return sorted(pid for pid in program_ids if collection.document(pid).get().exists)


def count_existing(db) -> int:
    """How many documents `programs` already holds, of any ID (read-only; only IDs are read)."""
    return sum(1 for _ in db.collection(repository.PROGRAMS_COLLECTION).stream())


def create_all(db, documents: Dict[str, Dict[str, Any]]) -> int:
    """One atomic batch of create() operations: Firestore rejects all of it if any document already exists."""
    if not documents or len(documents) > MAX_BATCH_WRITES:
        raise ImporterRefused("the number of programmes does not fit one atomic batch")
    collection = db.collection(repository.PROGRAMS_COLLECTION)
    batch = db.batch()
    for program_id, document in documents.items():
        batch.create(collection.document(program_id), document)
    batch.commit()
    return len(documents)


# ------------------------------------------------------------------------------------------------------ command
def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scripts.import_programs_emulator",
        description="Emulator-only, create-only programme import. Dry run unless --apply is given.")
    parser.add_argument("--apply", action="store_true",
                        help="create the programmes (requires --confirm-project demo-route2unikl)")
    parser.add_argument("--confirm-project", default=None,
                        help="must be demo-route2unikl when --apply is given")
    args = parser.parse_args(argv)
    if args.apply and args.confirm_project != REQUIRED_PROJECT_ID:
        raise ImporterRefused(f"--apply requires --confirm-project {REQUIRED_PROJECT_ID}.")
    if not args.apply and args.confirm_project is not None:
        raise ImporterRefused("--confirm-project is only used together with --apply.")
    return args


def run(argv: Optional[Sequence[str]] = None, *,
        connect_fn: Callable[[], Any] = connect,
        load_fn: Callable[[], Any] = load_catalogue,
        out: Callable[[str], None] = print) -> int:
    try:
        args = parse_args(argv)
        project_id = check_emulator_environment()
    except ImporterRefused as exc:
        out(f"Refused: {exc}")
        return EXIT_REFUSED

    result = preflight(load_fn())
    try:
        db = connect_fn()
    except ImporterRefused as exc:
        out(f"Refused: {exc}")
        return EXIT_REFUSED
    except Exception as exc:  # emulator unreachable or SDK failure: report the type only
        out(f"Refused: the Firestore emulator could not be used ({type(exc).__name__}).")
        return EXIT_REFUSED

    try:
        conflicts = find_conflicts(db, list(result.documents))
        existing = count_existing(db)
    except Exception as exc:
        out(f"Not permitted: existing programmes could not be read ({type(exc).__name__}).")
        return EXIT_NOT_PERMITTED

    permitted = not result.errors and not conflicts
    out(f"Programme import ({'APPLY' if args.apply else 'DRY RUN: nothing will be written'})")
    out(f"  Target: Firestore emulator {REQUIRED_FIRESTORE_HOST}, project {project_id}, collection "
        f"'{repository.PROGRAMS_COLLECTION}'")
    out(f"  Programmes in the catalogue: {len(result.documents)} "
        f"(Foundation {result.foundation}, Diploma {result.diploma}); preparatory resources: {result.resources}")
    out(f"  Duplicate IDs: {', '.join(result.duplicate_ids) if result.duplicate_ids else 'none'}")
    out(f"  Validation errors: {len(result.errors)}")
    for error in result.errors[:MAX_LISTED_ERRORS]:
        out(f"    - {error}")
    if len(result.errors) > MAX_LISTED_ERRORS:
        out(f"    - ... and {len(result.errors) - MAX_LISTED_ERRORS} more")
    out(f"  Existing documents in '{repository.PROGRAMS_COLLECTION}': {existing}")
    out(f"  Existing-document conflicts: {', '.join(conflicts) if conflicts else 'none'}")
    out(f"  Import permitted: {'yes' if permitted else 'no'}")

    if not args.apply:
        return EXIT_OK if permitted else EXIT_NOT_PERMITTED
    if not permitted:
        out("Import refused: nothing was written.")
        return EXIT_NOT_PERMITTED
    try:
        created = create_all(db, result.documents)
    except Exception as exc:
        out(f"Import did not complete ({type(exc).__name__}): the batch is atomic, so nothing was written.")
        return EXIT_NOT_PERMITTED
    out(f"Created {created} programme documents (status '{IMPORT_STATUS}').")
    return EXIT_OK


def main() -> int:
    return run(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
