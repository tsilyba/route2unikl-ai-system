# backend/services/program_repository.py
"""
Shared, READ-ONLY programme repository (Milestone M4-1).

Firestore `programs/{program_id}` is the authoritative programme database. This module is the shared
data-access layer for the Admin Module (M4 programmes, M5 criteria, M6 preparatory resources) and the
Student Module (listings, recommendations, preparation plans).

  list_programs(include_archived=False, level=None, include_eligibility=False) -> ProgramListing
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
  * Optional 2027 catalogue metadata (M4-3C Phase A): programme_code, institute, application_intakes,
    source_document and source_as_at. A document without them is fully valid (the existing documents have
    none). When present they are validated (a malformed value makes the document invalid, as for any other
    field) and returned after `status`; when absent or null they are left out, so a legacy document's
    output is exactly PUBLIC_FIELDS, unchanged. Values are never invented or defaulted.
  * Structured eligibility (M4-3D3D): the optional `eligibility` object is NEVER part of the public output. Only
    the controlled structured recommendation path asks for it (include_eligibility=True); it then receives a deep
    copy under `eligibility` (None when the document has none). It is not validated here: the eligibility
    evaluator validates it on every use and treats a missing or invalid object as unverified rules (no legacy
    fallback). The default output, used by every live caller, is unchanged.
  * There are no write functions. The Admin SDK bypasses Firestore rules, so the absence of write code
    is the safeguard until a separately approved milestone adds audited writes.
"""
import copy
import datetime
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

# M4-3C Phase A: OPTIONAL official 2027 catalogue metadata (backend/data/catalogue/
# unikl_catalogue_2027_manifest.json). Returned after PUBLIC_FIELDS, in this order, only when present.
# Not required until a separately authorised and verified data migration has added them everywhere.
CATALOGUE_FIELDS = (
    "programme_code",
    "institute",
    "application_intakes",
    "source_document",
    "source_as_at",
)
# Official UniKL programme codes: one capital letter and two or three digits (U50, A511, M101, T101).
PROGRAMME_CODE_PATTERN = r"^[A-Z][0-9]{2,3}$"
_PROGRAMME_CODE_RE = re.compile(PROGRAMME_CODE_PATTERN)
# The UniKL institute abbreviations of the approved 2027 catalogue. A new institute needs a code change.
INSTITUTES = ("BIS", "BMI", "MESTECH", "MFI", "MIAT", "MICET", "MIDI", "MIIT", "MIMET", "MITEC", "MSI", "RCMP")
# Intake identifiers are opaque tokens (their meaning is defined by future, verified data, never here).
APPLICATION_INTAKE_PATTERN = r"^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*$"
_APPLICATION_INTAKE_RE = re.compile(APPLICATION_INTAKE_PATTERN)
MAX_APPLICATION_INTAKE_LENGTH = 40
MAX_APPLICATION_INTAKES = 24
MAX_SOURCE_DOCUMENT_LENGTH = 500
_ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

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


def is_valid_programme_code(value: Any) -> bool:
    return isinstance(value, str) and _PROGRAMME_CODE_RE.fullmatch(value) is not None


def _is_iso_date(value: Any) -> bool:
    if not isinstance(value, str) or _ISO_DATE_RE.fullmatch(value) is None:
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _normalize_catalogue_metadata(data: Dict[str, Any]) -> Dict[str, Any]:
    """The optional catalogue fields that are present (null counts as absent), validated, in a fixed order."""
    present = {name: data.get(name) for name in CATALOGUE_FIELDS if data.get(name) is not None}

    if "programme_code" in present and not is_valid_programme_code(present["programme_code"]):
        raise InvalidProgramDocument("programme_code must be an official UniKL programme code")

    if "institute" in present and present["institute"] not in INSTITUTES:
        raise InvalidProgramDocument("institute must be a known UniKL institute abbreviation")

    if "application_intakes" in present:
        intakes = present["application_intakes"]
        if not isinstance(intakes, list) or len(intakes) > MAX_APPLICATION_INTAKES:
            raise InvalidProgramDocument("application_intakes must be a list of intake identifiers")
        for intake in intakes:
            if not isinstance(intake, str) or len(intake) > MAX_APPLICATION_INTAKE_LENGTH \
                    or _APPLICATION_INTAKE_RE.fullmatch(intake) is None:
                raise InvalidProgramDocument("application_intakes must contain intake identifiers")
        if len(set(intakes)) != len(intakes):
            raise InvalidProgramDocument("application_intakes must not repeat an intake")
        present["application_intakes"] = list(intakes)

    if "source_document" in present:
        source = present["source_document"]
        if not isinstance(source, str) or not source.strip() or len(source) > MAX_SOURCE_DOCUMENT_LENGTH:
            raise InvalidProgramDocument("source_document must be a non-empty string")

    if "source_as_at" in present and not _is_iso_date(present["source_as_at"]):
        raise InvalidProgramDocument("source_as_at must be an ISO date (YYYY-MM-DD)")

    return present


def normalize_program(doc_id: Any, data: Any, include_eligibility: bool = False) -> Dict[str, Any]:
    """Validate one Firestore document and return its public programme fields, in a fixed order.

    Returns PUBLIC_FIELDS, followed by whichever optional CATALOGUE_FIELDS the document has.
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

    catalogue = _normalize_catalogue_metadata(data)
    result = {**{name: program[name] for name in PUBLIC_FIELDS}, **catalogue}
    if include_eligibility:                       # structured recommendation path only (M4-3D3D)
        result["eligibility"] = copy.deepcopy(data.get("eligibility"))
    return result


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


def list_programs(include_archived: bool = False, level: Optional[str] = None,
                  include_eligibility: bool = False) -> ProgramListing:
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
            program = normalize_program(doc_id, snapshot.to_dict(), include_eligibility=include_eligibility)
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
