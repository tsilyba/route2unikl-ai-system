# backend/routes/programs.py
"""
Public, READ-ONLY programme endpoints (Milestone M4-1).

  GET /api/programs[?level=Foundation|Diploma]   active programmes, ordered by title then programme ID
  GET /api/programs/{program_id}                  one active programme

Public, like the existing Firestore rule (`programs` is readable by anyone, and the All Programmes page
works signed out). Only active, valid programmes are returned; archived, missing and invalid programmes
answer 404. If Firestore cannot be read the answer is 503: there is no fallback to the static JSON.
Responses are validated against the models below, so only the public programme fields are ever returned.
There are no write routes.

M4-3C Phase A: the optional 2027 catalogue metadata (programme_code, institute, application_intakes,
source_document, source_as_at) is included only for a programme that has it. Responses are serialised with
`response_model_exclude_unset`, so a programme without it answers with exactly the previous fields.
"""
from typing import List, Literal, Optional

from fastapi import APIRouter, HTTPException, Path, Query, status
from pydantic import BaseModel

from services import program_repository as repository

router = APIRouter()

PROGRAM_SERVICE_UNAVAILABLE = "PROGRAM_SERVICE_UNAVAILABLE"
PROGRAM_NOT_FOUND = "PROGRAM_NOT_FOUND"

Level = Literal["Foundation", "Diploma"]
Grade = Literal["A+", "A", "A-", "B+", "B", "C+", "C", "D", "E", "G", "NONE"]


class PreparatoryResource(BaseModel):
    title: str
    platform: str
    subject: str
    link: str


class ProgramResponse(BaseModel):
    """The 18 existing programme fields, unchanged in name and type, plus `status`, then the optional
    catalogue metadata (omitted from the response when the programme does not have it)."""
    program_id: str
    title: str
    level: Level
    campuses: str
    major_category: str
    pathway_category: str
    specialisation: str
    min_spm_credits: int
    min_math_grade: Grade
    min_bm_grade: Grade
    min_bi_grade: Grade
    requires_science: bool
    min_requirements_text: str
    short_description: str
    knowledge_context: str
    link: str
    alternative_pathway_ids: List[str]
    preparatory_guideline: List[PreparatoryResource]
    status: Literal["active", "archived"]
    # Optional catalogue metadata, already validated by the repository.
    programme_code: Optional[str] = None
    institute: Optional[str] = None
    application_intakes: Optional[List[str]] = None
    source_document: Optional[str] = None
    source_as_at: Optional[str] = None


class ProgramListResponse(BaseModel):
    programs: List[ProgramResponse]
    count: int


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _service_unavailable() -> HTTPException:
    return _error(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        PROGRAM_SERVICE_UNAVAILABLE,
        "Programme information is temporarily unavailable. Please try again.",
    )


def _not_found() -> HTTPException:
    return _error(status.HTTP_404_NOT_FOUND, PROGRAM_NOT_FOUND, "No programme is available with this ID.")


@router.get("", response_model=ProgramListResponse, response_model_exclude_unset=True)
def list_programs(level: Optional[Level] = Query(default=None)):
    """Active programmes, optionally for one level. Read-only."""
    try:
        listing = repository.list_programs(include_archived=False, level=level)
    except repository.ProgramRepositoryUnavailable:
        raise _service_unavailable() from None
    return {"programs": listing.programs, "count": len(listing.programs)}


@router.get("/{program_id}", response_model=ProgramResponse, response_model_exclude_unset=True)
def get_program(
    program_id: str = Path(..., min_length=1, max_length=repository.MAX_PROGRAM_ID_LENGTH,
                           pattern=repository.PROGRAM_ID_PATTERN),
):
    """One active programme. Read-only."""
    try:
        return repository.get_program(program_id, include_archived=False)
    except repository.ProgramNotFound:
        raise _not_found() from None
    except repository.ProgramRepositoryUnavailable:
        raise _service_unavailable() from None
