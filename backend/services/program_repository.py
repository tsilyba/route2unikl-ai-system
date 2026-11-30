# backend/services/program_repository.py
"""
Shared, READ-ONLY programme repository (Milestone M4-1).

Firestore `programs/{program_id}` is the authoritative programme database. This module is the shared
data-access layer for the Admin Module (M4 programmes, M5 criteria, M6 preparatory resources) and the
Student Module (listings, recommendations, preparation plans).

  list_programs(include_archived=False, level=None) -> ProgramListing
  get_program(program_id, include_archived=False)    -> dict (the public programme fields)

Rules:
  * Firestore is reached only through core.firebase.initialize_firebase(), i.e. the explicitly selected
    backend Firebase mode with all its environment protections; nothing is contacted at import time.
  * No caching, and no fallback: if Firestore cannot be read, ProgramRepositoryUnavailable is raised.
    The static JSON in frontend/src/assets is never read here.
  * Every document is validated: the document ID must equal `program_id`, all 18 existing fields must
    be present with their exact names and types, and `status` must be explicitly 'active' or 'archived'
    (a missing status is never treated as active). Invalid documents are never returned; their IDs are
    logged (IDs only, never field values).
  * Only the public fields are returned. Management metadata (created_at, updated_at, updated_by,
    version, ...) stays in Firestore and is not part of the public programme.
  * There are no write functions. The Admin SDK bypasses Firestore rules, so the absence of write code
    is the safeguard until a separately approved milestone adds audited writes.
"""
import logging
import re
from typing import Any, Dict, List, NamedTuple, Optional, Tuple

from core.firebase import initialize_firebase

logger = logging.getLogger(__name__)

PROGRAMS_COLLECTION = "programs"

# Existing IDs are lowercase slugs such as "unikl_miit_foundation_computer".
PROGRAM_ID_PATTERN = r"^[a-z0-9]+(?:_[a-z0-9]+)*$"
MAX_PROGRAM_ID_LENGTH = 100
_PROGRAM_ID_RE = re.compile(PROGRAM_ID_PATTERN)

LEVELS = ("Foundation", "Diploma")
STATUS_ACTIVE = "active"
STATUS_ARCHIVED = "archived"
STATUSES = (STATUS_ACTIVE, STATUS_ARCHIVED)

# SPM grades understood by services/recommendation_service.py (GRADE_SCALE), plus the existing
# "NONE" sentinel meaning "no minimum grade".
GRADES = ("A+", "A", "A-", "B+", "B", "C+", "C", "D", "E", "G", "NONE")

MAX_SPM_CREDITS = 20
MAX_TEXT_LENGTH = 5000

# The 18 existing programme fields, in their existing order, followed by `status`.
PROGRAM_FIELDS = (
    "program_id",
    "title",
    "level",
    "campuses",
    "major_category",
    "pathway_category",
    "specialisation",
    "min_spm_credits",
    "min_math_grade",
    "min_bm_grade",
    "min_bi_grade",
    "requires_science",
    "min_requirements_text",
    "short_description",
    "knowledge_context",
    "link",
    "alternative_pathway_ids",
    "preparatory_guideline",
)
PUBLIC_FIELDS = PROGRAM_FIELDS + ("status",)

TEXT_FIELDS = (
    "title",
    "campuses",
    "major_category",
    "pathway_category",
    "specialisation",
    "min_requirements_text",
    "short_description",
    "knowledge_context",
)
GRADE_FIELDS = ("min_math_grade", "min_bm_grade", "min_bi_grade")
RESOURCE_FIELDS = ("title", "platform", "subject", "link")


class ProgramRepositoryUnavailable(Exception):
    """Firestore could not be read (configuration, connection or SDK failure). Never a fallback."""


class ProgramNotFound(Exception):
    """No public programme with this ID: missing, archived (unless requested) or invalid."""


class InvalidProgramDocument(ValueError):
    """A Firestore document does not match the programme schema. The message names fields only."""


class ProgramListing(NamedTuple):
    programs: List[Dict[str, Any]]
    invalid_ids: Tuple[str, ...]


def is_valid_program_id(value: Any) -> bool:
    return (
        isinstance(value, str)
        and 0 < len(value) <= MAX_PROGRAM_ID_LENGTH
        and _PROGRAM_ID_RE.fullmatch(value) is not None
    )


def _is_https_link(value: Any) -> bool:
    return isinstance(value, str) and value.startswith("https://") and len(value) > len("https://") \
        and len(value) <= MAX_TEXT_LENGTH and not any(ch.isspace() for ch in value)


def _require_text(data: Dict[str, Any], name: str) -> str:
    value = data.get(name)
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT_LENGTH:
        raise InvalidProgramDocument(f"{name} must be a non-empty string")
    return value


def _normalize_resource(value: Any, index: int) -> Dict[str, str]:
    if not isinstance(value, dict):
        raise InvalidProgramDocument(f"preparatory_guideline[{index}] must be an object")
    resource = {}
    for name in RESOURCE_FIELDS:
        field = value.get(name)
        if not isinstance(field, str) or not field.strip() or len(field) > MAX_TEXT_LENGTH:
            raise InvalidProgramDocument(f"preparatory_guideline[{index}].{name} must be a non-empty string")
        resource[name] = field
    if not _is_https_link(resource["link"]):
        raise InvalidProgramDocument(f"preparatory_guideline[{index}].link must be an https link")
    return resource


def normalize_program(doc_id: Any, data: Any) -> Dict[str, Any]:
    """Validate one Firestore document and return its public programme fields, in a fixed order.

    Raises InvalidProgramDocument (field names only, never values) if anything does not match.
    Unknown extra fields and management metadata are ignored and never returned."""
    if not isinstance(data, dict):
        raise InvalidProgramDocument("document must be an object")
    if not is_valid_program_id(doc_id):
        raise InvalidProgramDocument("document ID is not a valid programme ID")
    if data.get("program_id") != doc_id:
        raise InvalidProgramDocument("program_id must equal the document ID")

    program: Dict[str, Any] = {"program_id": doc_id}
    for name in ("title", "campuses", "major_category", "pathway_category", "specialisation"):
        program[name] = _require_text(data, name)

    level = data.get("level")
    if level not in LEVELS:
        raise InvalidProgramDocument("level must be 'Foundation' or 'Diploma'")
    program["level"] = level

    credits = data.get("min_spm_credits")
    if type(credits) is not int or not 0 <= credits <= MAX_SPM_CREDITS:
        raise InvalidProgramDocument("min_spm_credits must be an integer from 0 to 20")
    program["min_spm_credits"] = credits

    for name in GRADE_FIELDS:
        grade = data.get(name)
        if grade not in GRADES:
            raise InvalidProgramDocument(f"{name} must be an SPM grade or 'NONE'")
        program[name] = grade

    requires_science = data.get("requires_science")
    if type(requires_science) is not bool:
        raise InvalidProgramDocument("requires_science must be a boolean")
    program["requires_science"] = requires_science

    for name in ("min_requirements_text", "short_description", "knowledge_context"):
        program[name] = _require_text(data, name)

    link = data.get("link")
    if not _is_https_link(link):
        raise InvalidProgramDocument("link must be an https link")
    program["link"] = link

    alternatives = data.get("alternative_pathway_ids")
    if not isinstance(alternatives, list):
        raise InvalidProgramDocument("alternative_pathway_ids must be a list")
    for alternative in alternatives:
        if not is_valid_program_id(alternative):
            raise InvalidProgramDocument("alternative_pathway_ids must contain programme IDs")
        if alternative == doc_id:
            raise InvalidProgramDocument("alternative_pathway_ids must not contain the programme itself")
    if len(set(alternatives)) != len(alternatives):
        raise InvalidProgramDocument("alternative_pathway_ids must not repeat an ID")
    program["alternative_pathway_ids"] = list(alternatives)

    resources = data.get("preparatory_guideline")
    if not isinstance(resources, list):
        raise InvalidProgramDocument("preparatory_guideline must be a list")
    program["preparatory_guideline"] = [_normalize_resource(item, i) for i, item in enumerate(resources)]

    status = data.get("status")
    if status not in STATUSES:
        raise InvalidProgramDocument("status must be 'active' or 'archived'")
    program["status"] = status

    return {name: program[name] for name in PUBLIC_FIELDS}


def _sort_key(program: Dict[str, Any]) -> Tuple[str, str]:
    return (program["title"].casefold(), program["program_id"])


def _get_db():
    """Firestore client for the explicitly selected backend Firebase mode (core/firebase.py)."""
    return initialize_firebase()


def _collection():
    try:
        return _get_db().collection(PROGRAMS_COLLECTION)
    except Exception as exc:
        # Log only the exception type: configuration and SDK messages can contain identifiers.
        logger.error("Programme repository unavailable: %s", type(exc).__name__)
        raise ProgramRepositoryUnavailable() from None


def list_programs(include_archived: bool = False, level: Optional[str] = None) -> ProgramListing:
    """Valid programmes, ordered by title then programme ID. Archived ones only if requested.

    Invalid documents are skipped and their IDs returned in `invalid_ids` (and logged)."""
    if level is not None and level not in LEVELS:
        raise ValueError("Unsupported level filter")
    collection = _collection()
    try:
        snapshots = list(collection.stream())
    except Exception as exc:
        logger.error("Programme list unavailable: %s", type(exc).__name__)
        raise ProgramRepositoryUnavailable() from None

    programs: List[Dict[str, Any]] = []
    invalid: List[str] = []
    for snapshot in snapshots:
        doc_id = getattr(snapshot, "id", None)
        try:
            program = normalize_program(doc_id, snapshot.to_dict())
        except InvalidProgramDocument as exc:
            invalid.append(doc_id if isinstance(doc_id, str) else "<invalid id>")
            logger.warning("Skipping invalid programme document %r: %s", doc_id, exc)
            continue
        if program["status"] == STATUS_ARCHIVED and not include_archived:
            continue
        if level is not None and program["level"] != level:
            continue
        programs.append(program)

    programs.sort(key=_sort_key)
    return ProgramListing(programs=programs, invalid_ids=tuple(sorted(invalid)))


def get_program(program_id: str, include_archived: bool = False) -> Dict[str, Any]:
    """One valid programme by its ID. Missing, invalid or (unless requested) archived -> ProgramNotFound."""
    if not is_valid_program_id(program_id):
        raise ProgramNotFound()
    collection = _collection()
    try:
        snapshot = collection.document(program_id).get()
    except Exception as exc:
        logger.error("Programme read unavailable: %s", type(exc).__name__)
        raise ProgramRepositoryUnavailable() from None

    if not getattr(snapshot, "exists", False):
        raise ProgramNotFound()
    try:
        program = normalize_program(getattr(snapshot, "id", None), snapshot.to_dict())
    except InvalidProgramDocument as exc:
        logger.warning("Invalid programme document %r: %s", program_id, exc)
        raise ProgramNotFound() from None
    if program["status"] == STATUS_ARCHIVED and not include_archived:
        raise ProgramNotFound()
    return program
