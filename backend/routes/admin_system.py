# backend/routes/admin_system.py
"""
M7 — System Information and announcements (Admin Batch 2).

Admin read (every Firebase mode, require_admin):
  GET  /api/admin/system/info                         system state and reference-data versions (no secrets)
  GET  /api/admin/system/announcements[?status=]      every announcement
Admin write (Firebase emulator mode only; 404 otherwise, before authentication):
  POST /api/admin/system/announcements                create a draft {title, body}
  PUT  /api/admin/system/announcements/{id}           edit {expected_version, title, body}
  POST /api/admin/system/announcements/{id}/{action}  publish | unpublish | archive | restore {expected_version}
Public (no token; like /api/programs):
  GET  /api/announcements                             published announcements only (display: Student Module)
Nothing is ever deleted. Logic and audit: services/system_service.py.
"""
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from core.auth import AuthenticatedUser, require_admin
from routes.admin_programs import _error, programme_writes_enabled, require_local_emulator
from routes.student_recommendations import structured_recommendations_enabled
from services import program_admin_service as admin
from services import system_service as system

router = APIRouter()
write_router = APIRouter(dependencies=[Depends(require_local_emulator)])
public_router = APIRouter()

AnnouncementIdPath = Path(..., pattern=system.ANNOUNCEMENT_ID_PATTERN)
Status = Literal["draft", "published", "archived"]


class Announcement(BaseModel):
    announcement_id: str
    title: str
    body: str
    status: Status
    revision: Optional[int]
    created_at: Optional[str]
    updated_at: Optional[str]
    published_at: Optional[str]
    version: Optional[str]


class AnnouncementList(BaseModel):
    items: List[Announcement]
    writes_enabled: bool


class PublicAnnouncement(BaseModel):
    announcement_id: str
    title: str
    body: str
    published_at: Optional[str]


class PublicAnnouncementList(BaseModel):
    items: List[PublicAnnouncement]
    total: int                              # M5-2: number of published announcements
    next_offset: Optional[int] = None       # M5-2: offset of the next page, or null on the last page


class AnnouncementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(..., max_length=system.MAX_TITLE + 50)
    body: str = Field(..., max_length=system.MAX_BODY + 50)


class AnnouncementUpdate(AnnouncementCreate):
    expected_version: str = Field(..., min_length=1, max_length=64)


class StatusRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: str = Field(..., min_length=1, max_length=64)


class AnnouncementWriteResponse(BaseModel):
    operation_id: str
    announcement_id: str


@router.get("/info")
def system_info(_admin: AuthenticatedUser = Depends(require_admin)):
    try:
        return system.system_info(programme_writes_enabled(), structured_recommendations_enabled())
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@router.get("/announcements", response_model=AnnouncementList)
def list_announcements(status: Optional[Status] = Query(default=None),
                       _admin: AuthenticatedUser = Depends(require_admin)):
    try:
        return {"items": system.list_announcements(status), "writes_enabled": programme_writes_enabled()}
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@write_router.post("/announcements", response_model=AnnouncementWriteResponse)
def create_announcement(body: AnnouncementCreate, admin_user: AuthenticatedUser = Depends(require_admin)):
    try:
        return system.create_announcement(admin_user.uid, body.title, body.body)
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None


@write_router.put("/announcements/{announcement_id}", response_model=AnnouncementWriteResponse)
def update_announcement(body: AnnouncementUpdate, announcement_id: str = AnnouncementIdPath,
                        admin_user: AuthenticatedUser = Depends(require_admin)):
    try:
        operation_id = system.update_announcement(announcement_id, body.expected_version, admin_user.uid,
                                                  body.title, body.body)
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None
    return {"operation_id": operation_id, "announcement_id": announcement_id}


@write_router.post("/announcements/{announcement_id}/{action}", response_model=AnnouncementWriteResponse)
def change_status(body: StatusRequest, action: Literal["publish", "unpublish", "archive", "restore"],
                  announcement_id: str = AnnouncementIdPath, admin_user: AuthenticatedUser = Depends(require_admin)):
    try:
        operation_id = system.change_status(announcement_id, body.expected_version, admin_user.uid, action)
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None
    return {"operation_id": operation_id, "announcement_id": announcement_id}


@public_router.get("", response_model=PublicAnnouncementList)
def public_announcements(offset: int = Query(default=0, ge=0, le=10_000),
                         limit: int = Query(default=system.MAX_PUBLIC, ge=1, le=system.MAX_PUBLIC)):
    """Published announcements only, newest first (deterministic), one page at a time (M5-2)."""
    try:
        return system.published_announcements_page(offset, limit)
    except admin.ProgramAdminError as exc:
        raise _error(exc) from None
