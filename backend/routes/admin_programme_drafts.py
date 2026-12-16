# backend/routes/admin_programme_drafts.py
"""
Admin programme drafts (Admin Batch 2). Every route requires `admin: true` (require_admin).

Read (every Firebase mode):
  GET  /api/admin/programme-drafts[?include_withdrawn=true]   drafts (never in any public API or recommender)
  GET  /api/admin/programme-drafts/template                   an empty record with every field, for the form
  GET  /api/admin/programme-drafts/{draft_id}                 one draft with validation and publish readiness
Write (the admin_catalogue_writes capability: emulator mode, or staging when listed; never production):
  POST /api/admin/programme-drafts                             create {program_id, record, eligibility?, reason}
  PUT  /api/admin/programme-drafts/{draft_id}                  update {expected_version, reason, record, eligibility?}
  POST /api/admin/programme-drafts/{draft_id}/withdraw         withdraw (never deleted)
  POST /api/admin/programme-drafts/{draft_id}/publish          M5-2: controlled publication {expected_version, reason,
                                                               confirm_program_id, confirm_programme_code}
  POST /api/admin/programme-drafts/eligibility-check           dry run of draft rules {draft_id?, eligibility}
"""
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from core.auth import AuthenticatedUser, require_admin
from routes.admin_programs import (EligibilityCheckResponse, RuleState, RulesSummary, WriteRequest, _error,
                                   programme_writes_enabled, require_local_emulator)
from services import program_admin_service as admin
from services import program_draft_service as drafts
from services import program_repository as repository

router = APIRouter()
write_router = APIRouter(dependencies=[Depends(require_local_emulator)])

DraftIdPath = Path(..., min_length=1, max_length=repository.MAX_PROGRAM_ID_LENGTH,
                   pattern=repository.PROGRAM_ID_PATTERN)


class DraftListItem(BaseModel):
    draft_id: str
    draft_status: Literal["draft", "withdrawn", "published"]
    title: Optional[str]
    level: Optional[str]
    programme_code: Optional[str]
    institute: Optional[str]
    rule_state: RuleState
    rules_present: bool                 # display only: no rules yet vs existing unverified rules
    valid: bool
    updated_at: Optional[str]


class DraftListResponse(BaseModel):
    items: List[DraftListItem]
    writes_enabled: bool


class PublishReadiness(BaseModel):
    allowed: bool
    blockers: List[str]


class DraftResponse(BaseModel):
    draft_id: str
    draft_status: Literal["draft", "withdrawn", "published"]
    revision: Optional[int]
    record: Dict[str, Any]
    eligibility: Optional[Dict[str, Any]]
    rules: RulesSummary
    validation_errors: List[str]
    publish_readiness: PublishReadiness
    published_program_id: Optional[str] = None
    version: Optional[str]
    created_at: Optional[str]
    updated_at: Optional[str]
    writes_enabled: bool


class DraftCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    program_id: str = Field(..., min_length=1, max_length=repository.MAX_PROGRAM_ID_LENGTH)
    record: Dict[str, Any]
    eligibility: Optional[Dict[str, Any]] = None
    reason: str = Field(..., max_length=admin.MAX_REASON_LENGTH + 100)


class PublishRequest(WriteRequest):
    """Explicit confirmation: the exact programme ID and programme code of the draft."""
    confirm_program_id: str = Field(..., min_length=1, max_length=repository.MAX_PROGRAM_ID_LENGTH)
    confirm_programme_code: str = Field(..., min_length=1, max_length=20)


class DraftUpdateRequest(WriteRequest):
    record: Dict[str, Any]
    eligibility: Optional[Dict[str, Any]] = None


class DraftCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    draft_id: Optional[str] = Field(default=None, max_length=repository.MAX_PROGRAM_ID_LENGTH,
                                    pattern=repository.PROGRAM_ID_PATTERN)
    eligibility: Dict[str, Any]


class DraftWriteResponse(BaseModel):
    operation_id: str
    draft: Optional[DraftResponse]


def _detail(draft_id: str) -> Dict[str, Any]:
    return {**drafts.get_draft(draft_id), "writes_enabled": programme_writes_enabled()}


def _perform(draft_id: str, write) -> Dict[str, Any]:
    try:
        operation_id = write()
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None
    try:
        draft = _detail(draft_id)
    except admin.ProgramAdminError:
        draft = None
    return {"operation_id": operation_id, "draft": draft}


@router.get("", response_model=DraftListResponse)
def list_drafts(include_withdrawn: bool = Query(default=False), _admin: AuthenticatedUser = Depends(require_admin)):
    try:
        return {"items": drafts.list_drafts(include_withdrawn), "writes_enabled": programme_writes_enabled()}
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@router.get("/template")
def draft_template(_admin: AuthenticatedUser = Depends(require_admin)):
    try:
        programmes = repository.list_programs(include_archived=True).programs
        # Existing values only, offered as suggestions; the stored category contract is unchanged (free text).
        categories = {name: sorted({p[name] for p in programmes}, key=str.casefold)
                      for name in ("pathway_category", "major_category", "specialisation")}
        return {"record": drafts.draft_template(), "intake_tokens": list(admin.intake_tokens()),
                "institutes": list(repository.INSTITUTES), "levels": list(repository.LEVELS),
                "grades": list(repository.GRADES), "categories": categories}
    except repository.ProgramRepositoryUnavailable:
        raise _error(admin.ProgramAdminError(admin.PROGRAM_SERVICE_UNAVAILABLE)) from None
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@router.get("/{draft_id}", response_model=DraftResponse)
def get_draft(draft_id: str = DraftIdPath, _admin: AuthenticatedUser = Depends(require_admin)):
    try:
        return _detail(draft_id)
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@write_router.post("", response_model=DraftWriteResponse)
def create_draft(body: DraftCreateRequest, admin_user: AuthenticatedUser = Depends(require_admin)):
    return _perform(body.program_id, lambda: drafts.create_draft(admin_user.uid, body.program_id, body.record,
                                                                 body.eligibility, body.reason))


@write_router.post("/eligibility-check", response_model=EligibilityCheckResponse)
def check_draft_eligibility(body: DraftCheckRequest, _admin: AuthenticatedUser = Depends(require_admin)):
    """Validates proposed draft rules (against the stored draft rules when draft_id is given). Writes nothing."""
    try:
        return drafts.check_draft_eligibility(body.draft_id, body.eligibility)
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@write_router.put("/{draft_id}", response_model=DraftWriteResponse)
def update_draft(body: DraftUpdateRequest, draft_id: str = DraftIdPath,
                 admin_user: AuthenticatedUser = Depends(require_admin)):
    return _perform(draft_id, lambda: drafts.update_draft(draft_id, body.expected_version, admin_user.uid,
                                                          body.reason, body.record, body.eligibility))


@write_router.post("/{draft_id}/publish", response_model=DraftWriteResponse)
def publish_draft(body: PublishRequest, draft_id: str = DraftIdPath,
                  admin_user: AuthenticatedUser = Depends(require_admin)):
    """Controlled publication (M5-2): creates the active programme and marks the draft published, atomically."""
    return _perform(draft_id, lambda: drafts.publish_draft(draft_id, body.expected_version, admin_user.uid, body.reason,
                                                           body.confirm_program_id, body.confirm_programme_code))


@write_router.post("/{draft_id}/withdraw", response_model=DraftWriteResponse)
def withdraw_draft(body: WriteRequest, draft_id: str = DraftIdPath,
                   admin_user: AuthenticatedUser = Depends(require_admin)):
    return _perform(draft_id, lambda: drafts.withdraw_draft(draft_id, body.expected_version, admin_user.uid,
                                                            body.reason))
