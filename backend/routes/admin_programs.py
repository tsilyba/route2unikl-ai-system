# backend/routes/admin_programs.py
"""
Admin "Manage Programmes" endpoints (Admin Batch 1). Every route requires a verified Firebase ID token with
`admin: true` (require_admin) before any Firestore access.

Read (mounted in every Firebase mode, read-only, like Manage Users):
  GET  /api/admin/programs[?search=&level=&status=&institute=&rule_state=]   all programmes, archived included
  GET  /api/admin/programs/reference-data                                     intake tokens, institutes, subjects
  GET  /api/admin/programs/{program_id}                                       one programme for administration
  GET  /api/admin/programs/{program_id}/audit                                 its change history

Write (mounted ONLY in Firebase emulator mode, like the account actions; outside it these routes do not exist, and
the router's first dependency answers 404 before any token is verified):
  PATCH /api/admin/programs/{program_id}/details             short_description, knowledge_context, campuses, link
  PUT   /api/admin/programs/{program_id}/resources           preparatory_guideline
  PUT   /api/admin/programs/{program_id}/intakes             application_intakes + source_document + source_as_at
  POST  /api/admin/programs/{program_id}/eligibility/check   dry run (writes nothing)
  PUT   /api/admin/programs/{program_id}/eligibility         structured eligibility object
  POST  /api/admin/programs/{program_id}/archive             status -> archived (never a deletion)
  POST  /api/admin/programs/{program_id}/reactivate          status -> active (guarded)

Every write body carries `expected_version` (the version token from the detail response) and a `reason`; the acting
administrator comes from the verified token. Workflow, validation and audit: services/program_admin_service.py.
Errors carry a fixed code and message, plus `reasons` (validation paths and blocking reasons) where useful.
"""
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, ConfigDict, Field

from core import environment_policy as policy
from core.auth import AuthenticatedUser, require_admin
from routes.programs import ProgramResponse
from services import program_admin_service as service
from services import program_repository as repository

STATUS_BY_CODE = {
    service.PROGRAM_NOT_FOUND: status.HTTP_404_NOT_FOUND,
    service.PROGRAM_INVALID: status.HTTP_409_CONFLICT,
    service.PROGRAM_CHANGED: status.HTTP_409_CONFLICT,
    service.NO_CHANGES: status.HTTP_409_CONFLICT,
    service.OPERATION_BLOCKED: status.HTTP_409_CONFLICT,
    service.VALIDATION_FAILED: 422,
    service.PROGRAM_SERVICE_UNAVAILABLE: status.HTTP_503_SERVICE_UNAVAILABLE,
    service.WRITE_OUTCOME_UNKNOWN: status.HTTP_503_SERVICE_UNAVAILABLE,
    # Admin Batch 2 (drafts and announcements share this error format)
    "DRAFT_EXISTS": status.HTTP_409_CONFLICT,
    "PROGRAMME_CODE_IN_USE": status.HTTP_409_CONFLICT,
    "DRAFT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
    "ANNOUNCEMENT_NOT_FOUND": status.HTTP_404_NOT_FOUND,
    "PUBLICATION_CONFIRMATION_MISMATCH": 422,          # M5-2
}

MESSAGES = {
    service.PROGRAM_NOT_FOUND: "No programme exists with this ID.",
    service.PROGRAM_INVALID: "This programme document does not match the programme schema, so it cannot be shown "
                             "or changed here.",
    service.PROGRAM_CHANGED: "The programme was changed since you opened it. Reload it and apply your change again. "
                             "Nothing was saved.",
    service.NO_CHANGES: "Nothing to save: the values are the same as the stored ones.",
    service.OPERATION_BLOCKED: "This change is not allowed. Nothing was saved.",
    service.VALIDATION_FAILED: "Some values are not valid. Nothing was saved.",
    service.PROGRAM_SERVICE_UNAVAILABLE: "Programme information is temporarily unavailable. Please try again.",
    service.WRITE_OUTCOME_UNKNOWN: "The change may or may not have been saved. Reload the programme and check its "
                                   "change history before trying again.",
    "DRAFT_EXISTS": "A draft with this programme ID already exists. Nothing was saved.",
    "PROGRAMME_CODE_IN_USE": "This programme code is already used by another draft. Nothing was saved.",
    "DRAFT_NOT_FOUND": "No draft exists with this ID.",
    "ANNOUNCEMENT_NOT_FOUND": "No announcement exists with this ID.",
    "PUBLICATION_CONFIRMATION_MISMATCH": "The confirmation does not match this draft's programme ID and code. Nothing "
                                         "was published.",
}

ProgramIdPath = Path(..., min_length=1, max_length=repository.MAX_PROGRAM_ID_LENGTH,
                     pattern=repository.PROGRAM_ID_PATTERN)
Level = Literal["Foundation", "Diploma"]
RuleState = Literal["RULES_VERIFIED", "RULES_PROVISIONAL", "RULES_UNVERIFIED", "RULES_INCOMPLETE", "RULES_CONFLICT",
                    "RULES_NO_SPM_PATHWAY"]


def _error(exc: service.ProgramAdminError) -> HTTPException:
    detail: Dict[str, Any] = {"code": exc.code, "message": MESSAGES.get(exc.code, MESSAGES[
        service.PROGRAM_SERVICE_UNAVAILABLE])}
    if exc.reasons:
        detail["reasons"] = exc.reasons
    return HTTPException(status_code=STATUS_BY_CODE.get(exc.code, status.HTTP_503_SERVICE_UNAVAILABLE), detail=detail)


def programme_writes_enabled() -> bool:
    """The admin_catalogue_writes capability (core/environment_policy.py, M5-2): emulator mode, or staging when
    explicitly listed; never production. Decided from the environment without touching Firebase. Also used by
    main.py to decide whether to mount the write router at all."""
    return policy.capability_enabled(policy.ADMIN_CATALOGUE_WRITES)


def _emulator_ready() -> bool:
    """Firebase initialised in the configured mode and the capability still enabled (name kept for callers)."""
    return policy.firebase_ready_for(policy.ADMIN_CATALOGUE_WRITES)


def require_local_emulator() -> None:
    """Runs before require_admin: where the capability is off (production; staging unless listed) the write
    routes do not exist. The name is kept from the emulator-only era (imported by the other admin routers)."""
    if not programme_writes_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
    if not _emulator_ready():
        raise _error(service.ProgramAdminError(service.PROGRAM_SERVICE_UNAVAILABLE))


router = APIRouter()
write_router = APIRouter(dependencies=[Depends(require_local_emulator)])


# ----------------------------------------------------------------------------------------------- models
class RuleStateCounts(BaseModel):
    RULES_VERIFIED: int
    RULES_PROVISIONAL: int
    RULES_UNVERIFIED: int
    RULES_INCOMPLETE: int
    RULES_CONFLICT: int
    RULES_NO_SPM_PATHWAY: int


class CatalogueCounts(BaseModel):
    total: int
    active: int
    archived: int
    invalid: int
    rule_states: RuleStateCounts


class ProgramListItem(BaseModel):
    program_id: str
    title: str
    level: Level
    status: Literal["active", "archived"]
    programme_code: Optional[str]
    institute: Optional[str]
    application_intakes: Optional[List[str]]
    resource_count: int
    rule_state: RuleState
    rules_present: bool
    verification_status: Optional[str]


class ProgramListResponse(BaseModel):
    items: List[ProgramListItem]
    count: int
    counts: CatalogueCounts
    invalid_ids: List[str]
    writes_enabled: bool


class RulesSummary(BaseModel):
    state: RuleState
    reason: str
    revision: Optional[int]
    verification_status: Optional[str]
    applicability_status: Optional[str]
    errors: List[str]


class RelatedProgram(BaseModel):
    program_id: str
    title: Optional[str]
    status: Literal["active", "archived", "missing"]


class ActionState(BaseModel):
    allowed: bool
    reasons: List[str]


class ActionStates(BaseModel):
    archive: ActionState
    reactivate: ActionState


class ProgramDetailResponse(BaseModel):
    program: ProgramResponse
    eligibility: Optional[Dict[str, Any]]
    rules: RulesSummary
    version: Optional[str]
    updated_at: Optional[str]
    alternatives: List[RelatedProgram]
    referenced_by: List[RelatedProgram]
    actions: ActionStates
    warnings: List[str]
    intake_tokens: List[str]
    writes_enabled: bool


class AuditEntry(BaseModel):
    operation_id: str
    operation: str
    by_you: bool
    reason: Optional[str]
    changed_fields: List[str]
    recorded_at: Optional[str]
    status_before: Optional[str]
    status_after: Optional[str]
    rule_state_before: Optional[str]
    rule_state_after: Optional[str]


class AuditResponse(BaseModel):
    entries: List[AuditEntry]


class SubjectOption(BaseModel):
    id: str
    name: str


class ReferenceDataResponse(BaseModel):
    intake_tokens: List[str]
    institutes: List[str]
    levels: List[str]
    verification_statuses: List[str]
    editable_verification_statuses: List[str]
    subjects: List[SubjectOption]
    max_resources: int
    min_reason_length: int
    max_reason_length: int


class WriteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: str = Field(..., min_length=1, max_length=64)
    reason: str = Field(..., max_length=service.MAX_REASON_LENGTH + 100)


class DetailsRequest(WriteRequest):
    short_description: Optional[str] = Field(default=None, max_length=repository.MAX_TEXT_LENGTH + 100)
    knowledge_context: Optional[str] = Field(default=None, max_length=repository.MAX_TEXT_LENGTH + 100)
    campuses: Optional[str] = Field(default=None, max_length=repository.MAX_TEXT_LENGTH + 100)
    link: Optional[str] = Field(default=None, max_length=repository.MAX_TEXT_LENGTH + 100)


class ResourceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(..., max_length=repository.MAX_TEXT_LENGTH + 100)
    platform: str = Field(..., max_length=repository.MAX_TEXT_LENGTH + 100)
    subject: str = Field(..., max_length=repository.MAX_TEXT_LENGTH + 100)
    link: str = Field(..., max_length=repository.MAX_TEXT_LENGTH + 100)


class ResourcesRequest(WriteRequest):
    resources: List[ResourceIn] = Field(..., max_length=service.MAX_RESOURCES)


class IntakesRequest(WriteRequest):
    application_intakes: List[str] = Field(..., max_length=repository.MAX_APPLICATION_INTAKES)
    source_document: str = Field(..., max_length=repository.MAX_SOURCE_DOCUMENT_LENGTH + 100)
    source_as_at: str = Field(..., max_length=10)


class EligibilityRequest(WriteRequest):
    eligibility: Dict[str, Any]
    acknowledge_positive_claim: bool = False


class EligibilityCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    eligibility: Dict[str, Any]
    acknowledge_positive_claim: bool = False


class EligibilityCheckResponse(BaseModel):
    valid: bool
    code: Optional[str]
    errors: List[str]
    blocked_reasons: List[str]
    rule_state_before: str
    rule_state_after: Optional[str]
    revision_after: Optional[int]


class WriteResponse(BaseModel):
    operation_id: str
    program: Optional[ProgramDetailResponse]


# ----------------------------------------------------------------------------------------------- reads
def _detail(program_id: str, viewer_uid: str) -> Dict[str, Any]:
    return {**service.get_program(program_id), "writes_enabled": programme_writes_enabled()}


@router.get("", response_model=ProgramListResponse)
def list_programs(
    search: Optional[str] = Query(default=None, max_length=service.MAX_SEARCH_LENGTH),
    level: Optional[Level] = Query(default=None),
    program_status: Optional[Literal["active", "archived"]] = Query(default=None, alias="status"),
    institute: Optional[str] = Query(default=None, max_length=20),
    rule_state: Optional[RuleState] = Query(default=None),
    _admin: AuthenticatedUser = Depends(require_admin),
):
    """Every valid programme, archived included, with catalogue counts and invalid document IDs. Read-only."""
    try:
        result = service.list_programs(search=search, level=level, status=program_status, institute=institute,
                                       rule_state=rule_state)
    except service.ProgramAdminError as exc:
        raise _error(exc) from None
    return {**result, "writes_enabled": programme_writes_enabled()}


@router.get("/reference-data", response_model=ReferenceDataResponse)
def reference_data(_admin: AuthenticatedUser = Depends(require_admin)):
    """Controlled values for the admin forms. Read-only; no Firestore access."""
    try:
        return service.reference_data()
    except service.ProgramAdminError as exc:
        raise _error(exc) from None


@router.get("/{program_id}", response_model=ProgramDetailResponse, response_model_exclude_unset=True)
def get_program(program_id: str = ProgramIdPath, admin: AuthenticatedUser = Depends(require_admin)):
    """One programme (archived included) with its structured eligibility, rule state and allowed operations."""
    try:
        return _detail(program_id, admin.uid)
    except service.ProgramAdminError as exc:
        raise _error(exc) from None


@router.get("/{program_id}/audit", response_model=AuditResponse)
def get_audit(program_id: str = ProgramIdPath, admin: AuthenticatedUser = Depends(require_admin)):
    """The programme's change history, newest first. Read-only."""
    try:
        return {"entries": service.list_audit(program_id, admin.uid)}
    except service.ProgramAdminError as exc:
        raise _error(exc) from None


# ----------------------------------------------------------------------------------------------- writes
def _perform(program_id: str, admin: AuthenticatedUser, write) -> Dict[str, Any]:
    try:
        operation_id = write()
    except service.ProgramAdminError as exc:
        raise _error(exc) from None
    try:
        program = _detail(program_id, admin.uid)
    except service.ProgramAdminError:
        program = None                     # committed; the client reloads
    return {"operation_id": operation_id, "program": program}


@write_router.patch("/{program_id}/details", response_model=WriteResponse, response_model_exclude_unset=True)
def update_details(body: DetailsRequest, program_id: str = ProgramIdPath,
                   admin: AuthenticatedUser = Depends(require_admin)):
    fields = {name: value for name, value in body.model_dump(exclude={"expected_version", "reason"}).items()
              if value is not None}
    return _perform(program_id, admin, lambda: service.update_details(program_id, body.expected_version, admin.uid,
                                                               body.reason, fields))


@write_router.put("/{program_id}/resources", response_model=WriteResponse, response_model_exclude_unset=True)
def update_resources(body: ResourcesRequest, program_id: str = ProgramIdPath,
                     admin: AuthenticatedUser = Depends(require_admin)):
    resources = [resource.model_dump() for resource in body.resources]
    return _perform(program_id, admin, lambda: service.update_resources(program_id, body.expected_version, admin.uid,
                                                                 body.reason, resources))


@write_router.put("/{program_id}/intakes", response_model=WriteResponse, response_model_exclude_unset=True)
def update_intakes(body: IntakesRequest, program_id: str = ProgramIdPath,
                   admin: AuthenticatedUser = Depends(require_admin)):
    return _perform(program_id, admin, lambda: service.update_intakes(
        program_id, body.expected_version, admin.uid, body.reason, list(body.application_intakes),
        body.source_document, body.source_as_at))


@write_router.post("/{program_id}/eligibility/check", response_model=EligibilityCheckResponse)
def check_eligibility(body: EligibilityCheckRequest, program_id: str = ProgramIdPath,
                      _admin: AuthenticatedUser = Depends(require_admin)):
    """Validates a proposed eligibility object against the stored programme. Writes nothing."""
    try:
        return service.check_eligibility(program_id, body.eligibility, body.acknowledge_positive_claim)
    except service.ProgramAdminError as exc:
        raise _error(exc) from None


@write_router.put("/{program_id}/eligibility", response_model=WriteResponse, response_model_exclude_unset=True)
def update_eligibility(body: EligibilityRequest, program_id: str = ProgramIdPath,
                       admin: AuthenticatedUser = Depends(require_admin)):
    return _perform(program_id, admin, lambda: service.update_eligibility(
        program_id, body.expected_version, admin.uid, body.reason, body.eligibility, body.acknowledge_positive_claim))


@write_router.post("/{program_id}/archive", response_model=WriteResponse, response_model_exclude_unset=True)
def archive_program(body: WriteRequest, program_id: str = ProgramIdPath,
                    admin: AuthenticatedUser = Depends(require_admin)):
    return _perform(program_id, admin, lambda: service.archive(program_id, body.expected_version, admin.uid, body.reason))


@write_router.post("/{program_id}/reactivate", response_model=WriteResponse, response_model_exclude_unset=True)
def reactivate_program(body: WriteRequest, program_id: str = ProgramIdPath,
                       admin: AuthenticatedUser = Depends(require_admin)):
    return _perform(program_id, admin, lambda: service.reactivate(program_id, body.expected_version, admin.uid,
                                                           body.reason))
