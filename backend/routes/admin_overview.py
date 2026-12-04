# backend/routes/admin_overview.py
"""
Admin read-only overviews (Admin Batch 2). Every route requires `admin: true` (require_admin) and is mounted in every
Firebase mode; nothing here writes.

  GET /api/admin/dashboard                 database-derived statistics (aggregate counts only)
  GET /api/admin/criteria                  M5: structured rules and legacy criteria across programmes
  GET /api/admin/resources                 M6: every preparation resource across programmes
  GET /api/admin/audit[?operation=&target=&search=&mine=&since=&until=]
                                           combined programme and draft change history (no administrator uid)
Editing stays on the programme pages (the Batch 1 write routes); these endpoints duplicate no business logic.
"""
import datetime
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from core.auth import AuthenticatedUser, require_admin
from routes.admin_programs import _error, programme_writes_enabled
from services import admin_dashboard_service as dashboard
from services import program_admin_service as admin
from services import program_draft_service as drafts

router = APIRouter()

Operation = Literal["update_details", "update_resources", "update_intakes", "update_eligibility", "archive",
                    "reactivate", "create_draft", "update_draft", "withdraw_draft"]


class AuditItem(BaseModel):
    operation_id: str
    program_id: Optional[str]
    program_title: Optional[str]
    target: Literal["programme", "draft"]
    operation: str
    by_you: bool
    reason: Optional[str]
    changed_fields: List[str]
    recorded_at: Optional[str]
    status_before: Optional[str]
    status_after: Optional[str]
    rule_state_before: Optional[str]
    rule_state_after: Optional[str]


class CombinedAuditResponse(BaseModel):
    entries: List[AuditItem]
    count: int
    truncated: bool


def _iso_date(value: Optional[str], name: str) -> Optional[str]:
    if value is None:
        return None
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=422, detail={"code": "REQUEST_INVALID",
                                                     "message": f"{name} must be a date (YYYY-MM-DD)."}) from None
    return value


@router.get("/dashboard")
def get_dashboard(admin_user: AuthenticatedUser = Depends(require_admin)) -> Dict[str, Any]:
    return dashboard.dashboard_stats(admin_user.uid)


@router.get("/criteria")
def get_criteria(_admin: AuthenticatedUser = Depends(require_admin)) -> Dict[str, Any]:
    try:
        return {**admin.criteria_overview(), "writes_enabled": programme_writes_enabled()}
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@router.get("/resources")
def get_resources(_admin: AuthenticatedUser = Depends(require_admin)) -> Dict[str, Any]:
    try:
        return {**admin.resources_overview(), "writes_enabled": programme_writes_enabled()}
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@router.get("/audit", response_model=CombinedAuditResponse)
def get_audit(
    operation: Optional[Operation] = Query(default=None),
    target: Optional[Literal["programme", "draft"]] = Query(default=None),
    search: Optional[str] = Query(default=None, max_length=admin.MAX_SEARCH_LENGTH),
    mine: bool = Query(default=False),
    since: Optional[str] = Query(default=None, max_length=10),
    until: Optional[str] = Query(default=None, max_length=10),
    admin_user: AuthenticatedUser = Depends(require_admin),
):
    since, until = _iso_date(since, "since"), _iso_date(until, "until")
    if since and until and since > until:
        raise HTTPException(status_code=422,
                            detail={"code": "REQUEST_INVALID", "message": "since must not be after until."})
    try:
        return admin.list_all_audit(admin_user.uid, operation=operation, target=target, search=search, mine=mine,
                                    since=since, until=until, extra_titles=drafts.draft_titles())
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None
