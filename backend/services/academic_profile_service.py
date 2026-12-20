# backend/services/academic_profile_service.py
"""
Student academic profile (Student Batch 1: M4-4A backend, used by the M4-4B frontend).

Storage (docs/STUDENT_MODULE_HANDOVER.md section 3): `results/{uid}` stays the container and is written ONLY by this
module (Admin SDK); firestore.rules let the owner read it and deny every browser write.

  results/{uid}
    academicProfile   schemaVersion 1, evidenceType ('actual_spm' | 'current_school_grades'), qualification, examYear,
                      intendedIntake (an intake token or 'NOT_YET_LISTED'), results [{subjectId, grade}],
                      declarationComplete, source ('manual_entry' | 'ocr_confirmed'), revision, updatedAt
    ocrDraft          status 'ocr_unconfirmed', origin ('provider' | 'developer_demo' | 'simulated'), entries [{text, grade} plus
                      gradeUnresolved: true when the reader could not read exactly one grade], createdAt, expiresAt —
                      never used for eligibility or recommendations. An expired draft cannot be confirmed and is
                      removed by the next manual save
    legacy mirror     userId, email, results [{subject, grade}], updatedAt, status, recordType, verificationMethod —
                      written with every profile save so the current consumers (recommendations, AI assessment,
                      admin summary) keep working during the transition. status 'manual_entry' and verificationMethod
                      'MANUAL_ENTRY' always (results stay self-reported and are never labelled as verified);
                      recordType follows academicProfile.evidenceType (M6-4 DATA-03): actual_spm ->
                      'SELF_REPORTED_SPM_RESULTS', current_school_grades -> 'PREDICTED_GRADES'. Any other evidence type
                      is refused before anything is written (never defaulted to predicted grades).

Rules:
  * Identity only from the verified token (the caller's uid); no route accepts a user ID.
  * Subjects are canonical catalogue IDs; grades are catalogue grades (A+ … G) or TH (did not sit); one entry per
    subject; at most MAX_RESULTS entries. Invalid input is refused as a whole (422), never partially saved.
  * Readiness is computed by the server (never sent by the browser) with the evaluator's own input validation
    (eligibility_evaluator.prepare_student). Ready means "complete enough to evaluate", NOT eligible and NOT an
    officially verified result slip.
  * Evidence type (UAT correction): set by the server from the account's student type (users/{uid}.role, chosen by
    the student at registration and not changeable by a browser update), never from the request. spm_leaver ->
    actual_spm (SPM results as reported by the student); form_4_5 -> current_school_grades (Form 4/5 school grades
    for predictive guidance, never an SPM qualification). The student type is self-declared account context, NOT
    proof of an official qualification. A stored profile without evidenceType, or whose evidenceType no longer
    matches the account, is reported (never re-classified) until the student saves again.
  * Intake feasibility is separate from completeness: an intake in or before the SPM examination year cannot use that
    year's results (incompatible, refused on save, reported on read). No official examination, result-release or
    admission date is assumed; a later intake is only "possible". 'NOT_YET_LISTED' lets a student whose intake is
    not in the catalogue yet save grades for preparation guidance without any admission claim.
  * Existing records are never back-filled: a legacy `results` list without an academicProfile is reported with
    catalogue suggestions for the student to review; nothing is saved until the student saves. Legacy labels
    (`status: verified`, `OFFICIAL_SPM_CERT`, `AI_OCR_GEMINI`) are never trusted and never imply OCR consent.
    M6-2: the first confirmed save replaces the legacy fields; their original values are archived verbatim into
    legacy_archive/{uid} in the same atomic batch (services/legacy_records.py), never silently destroyed.
  * Optimistic concurrency: a save must name the revision it was based on; the write carries an update-time
    precondition.
  * OCR: a draft is stored only by the server (a future provider route, or the emulator-only simulation). It becomes
    the academic profile only after the student reviews, corrects and explicitly confirms it, with the same
    validation as manual entry.
"""
import datetime
import re
import logging
from typing import Any, Dict, List, Optional, Tuple

from google.api_core import exceptions as google_exceptions
from google.cloud.firestore import DELETE_FIELD, SERVER_TIMESTAMP

from core.firebase import initialize_firebase
from services import eligibility_evaluator as evaluator
from services import eligibility_schema as schema
from services import legacy_records as legacy
from services import program_admin_service as catalogue_admin
from services import subject_catalogue as sc

logger = logging.getLogger(__name__)

RESULTS_COLLECTION = "results"
PROFILE_FIELD = "academicProfile"
DRAFT_FIELD = "ocrDraft"
SCHEMA_VERSION = 1
SPM = schema.QUALIFICATION_SPM
QUALIFICATIONS = (SPM,) + tuple(schema.OTHER_ROUTE_QUALIFICATIONS)
SUPPORTED_FROM_EXAM_YEAR = schema.SUPPORTED_FROM_EXAM_YEAR
MIN_EXAM_YEAR = 1990
REQUIRED_SUBJECTS = ("BAHASA_MELAYU", "SEJARAH")
ABSENT_GRADE = "TH"
MAX_RESULTS = 20
MAX_DRAFT_ENTRIES = 30
DRAFT_TTL_DAYS = 14
SOURCE_MANUAL, SOURCE_OCR = "manual_entry", "ocr_confirmed"
WRITE_TIMEOUT_SECONDS = 30.0
USERS_COLLECTION = "users"

# Academic evidence classification (server-side, from the account's student type).
EVIDENCE_SPM, EVIDENCE_SCHOOL = "actual_spm", "current_school_grades"
EVIDENCE_BY_STUDENT_TYPE = {"spm_leaver": EVIDENCE_SPM, "form_4_5": EVIDENCE_SCHOOL}
# Legacy-mirror recordType per evidence type (M6-4 DATA-03). Self-reported labels only: neither implies independent
# verification ('OFFICIAL_SPM_CERT' belongs to old self-asserted records and is never written here).
RECORD_TYPE_SELF_REPORTED_SPM, RECORD_TYPE_PREDICTED = "SELF_REPORTED_SPM_RESULTS", "PREDICTED_GRADES"
RECORD_TYPE_BY_EVIDENCE = {EVIDENCE_SPM: RECORD_TYPE_SELF_REPORTED_SPM, EVIDENCE_SCHOOL: RECORD_TYPE_PREDICTED}

# Intake feasibility (separate from completeness).
INTAKE_NOT_LISTED = "NOT_YET_LISTED"
INTAKE_NOT_SELECTED, INTAKE_LISTED_LATER, INTAKE_POSSIBLE, INTAKE_INCOMPATIBLE = (
    "not_selected", "not_listed", "possible", "incompatible")
INTAKE_MESSAGES = {
    INTAKE_NOT_SELECTED: "Choose your intended intake, or 'Not listed yet' if it is not offered yet.",
    INTAKE_LISTED_LATER: "Your intake is not listed yet. Your grades can still be used for preparation guidance; "
                         "nothing is said about admission.",
    INTAKE_POSSIBLE: "This intake is after your SPM examination year. Whether your results are available in time "
                     "depends on the official result release and UniKL admission dates, which are not checked here.",
    INTAKE_INCOMPATIBLE: "This intake is in or before your SPM examination year, so it cannot use that year's SPM "
                         "results. Choose a later intake or 'Not listed yet'.",
}

# Readiness states (server-computed).
NOT_STARTED, INCOMPLETE, READY = "not_started", "incomplete", "ready"
UNSUPPORTED_QUALIFICATION, UNSUPPORTED_EXAM_YEAR, NEEDS_CORRECTION = (
    "unsupported_qualification", "unsupported_exam_year", "needs_correction")

# Error codes (routes/student_academic_profile.py maps them to HTTP statuses).
VALIDATION_FAILED = "VALIDATION_FAILED"
PROFILE_CHANGED = "PROFILE_CHANGED"
DRAFT_NOT_FOUND = "OCR_DRAFT_NOT_FOUND"
DRAFT_EXPIRED = "OCR_DRAFT_EXPIRED"
UNAVAILABLE = "ACADEMIC_PROFILE_UNAVAILABLE"
STUDENT_TYPE_UNKNOWN = "STUDENT_TYPE_UNKNOWN"

READINESS_NOTICE = ("Complete does not mean eligible, and the results are not checked against an official result "
                    "slip: they are recorded as you entered them.")
SCHOOL_GRADES_NOTICE = ("These are current school grades, not SPM results. They are used only for predictive "
                        "preparation guidance; complete does not mean eligible.")

# Fixed, synthetic sample for the emulator-only OCR simulation (no image, no provider, no student data).
SIMULATED_OCR_ENTRIES = (("BAHASA MELAYU", "A"), ("BAHASA INGGERIS", "B+"), ("MATEMATIK", "A-"), ("SEJARAH", "B"),
                         ("PEND. ISLAM", "A"), ("FIZIK", "B+"), ("KIMIA", "C+"), ("BIOLOGI", "B"),
                         ("MATEMATIK TAMBAHAN", "B"))


class AcademicProfileError(Exception):
    def __init__(self, code: str, reasons: Optional[List[str]] = None):
        super().__init__(code)
        self.code = code
        self.reasons = list(reasons or [])[:50]


def _catalogue() -> sc.SubjectCatalogue:
    return sc.load_catalogue()


def _get_db():
    return initialize_firebase()


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def max_exam_year() -> int:
    return _now().year + 2


def allowed_grades() -> Tuple[str, ...]:
    return tuple(_catalogue().grades) + (ABSENT_GRADE,)


def _iso(value: Any) -> Optional[str]:
    return value.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z") \
        if isinstance(value, datetime.datetime) else None


# ------------------------------------------------------------------------------------------------ reference data
def reference_data() -> Dict[str, Any]:
    """Controlled values for the profile form: the canonical subject catalogue (with approved aliases and codes for
    searching), grades, qualifications, exam-year limits and intake tokens."""
    catalogue = _catalogue()
    subjects = []
    for sid, subject in catalogue.subjects.items():
        aliases = [a["text"] for a in subject.get("aliases", []) if a.get("status") == sc.ALIAS_OWNER_APPROVED]
        codes = sorted({c["code"] for c in subject.get("codes", [])})
        subjects.append({"id": sid, "name": subject["name_ms"], "aliases": aliases, "codes": codes})
    subjects.sort(key=lambda s: s["name"].casefold())
    return {
        "subjects": subjects,
        "grades": list(catalogue.grades),
        "absent_grade": ABSENT_GRADE,
        "credit_minimum": catalogue.credit_minimum if hasattr(catalogue, "credit_minimum") else "C",
        "pass_minimum": catalogue.pass_minimum,
        "qualifications": [{"value": q, "supported": q == SPM} for q in QUALIFICATIONS],
        "exam_year": {"min": MIN_EXAM_YEAR, "supported_from": SUPPORTED_FROM_EXAM_YEAR, "max": max_exam_year()},
        "intake_tokens": list(catalogue_admin.intake_tokens()),
        "intake_not_listed": INTAKE_NOT_LISTED,
        "current_year": _now().year,
        "required_subject_ids": list(REQUIRED_SUBJECTS),
        "max_results": MAX_RESULTS,
    }


def intake_year(token: Any) -> Optional[int]:
    """The calendar year of an intake token ('2027-JUL' -> 2027); None for anything else."""
    if isinstance(token, str) and len(token) >= 5 and token[:4].isdigit() and token[4] == "-":
        return int(token[:4])
    return None


def intake_feasibility(exam_year: Any, intake: Any) -> Dict[str, Any]:
    """Whether the intended intake can use the stated SPM examination year's results. Only the calendar-year order is
    used (an intake in or before the examination year cannot); no official date is assumed."""
    if intake is None:
        state = INTAKE_NOT_SELECTED
    elif intake == INTAKE_NOT_LISTED:
        state = INTAKE_LISTED_LATER
    elif type(exam_year) is int and intake_year(intake) is not None and intake_year(intake) <= exam_year:
        state = INTAKE_INCOMPATIBLE
    else:
        state = INTAKE_POSSIBLE
    return {"state": state, "intake": intake, "message": INTAKE_MESSAGES[state]}


def evidence_for_student_type(student_type: Any) -> Optional[str]:
    return EVIDENCE_BY_STUDENT_TYPE.get(student_type) if isinstance(student_type, str) else None


def _account_evidence(uid: str) -> Optional[str]:
    """The evidence type implied by the caller's own users/{uid}.role (None if missing or unknown)."""
    try:
        snapshot = _get_db().collection(USERS_COLLECTION).document(uid).get()
    except Exception as exc:
        logger.error("Student type read failed (uid=%s): %s", uid, type(exc).__name__)
        raise AcademicProfileError(UNAVAILABLE) from None
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else {}
    return evidence_for_student_type(data.get("role"))


# ------------------------------------------------------------------------------------------------ validation
def validate_submission(payload: Dict[str, Any], evidence: str) -> Dict[str, Any]:
    """The cleaned profile fields, or AcademicProfileError(VALIDATION_FAILED) listing every problem. Shared by manual
    entry and OCR confirmation. Incomplete profiles are accepted (readiness reports them); invalid values are not.
    `evidence` comes from the account (never the request): current school grades are always SPM-track grades with a
    present or future SPM year; actual SPM results have a past or present SPM year."""
    if evidence not in (EVIDENCE_SPM, EVIDENCE_SCHOOL):
        raise AcademicProfileError(STUDENT_TYPE_UNKNOWN)
    catalogue = _catalogue()
    errors: List[str] = []
    current_year = _now().year
    qualification = payload.get("qualification")
    if qualification not in QUALIFICATIONS:
        errors.append(f"qualification: must be one of {', '.join(QUALIFICATIONS)}")
    elif evidence == EVIDENCE_SCHOOL and qualification != SPM:
        errors.append("qualification: Form 4/5 school grades are recorded for the SPM track only")
    year = payload.get("exam_year")
    year_valid = type(year) is int and MIN_EXAM_YEAR <= year <= max_exam_year()
    if year is not None and not year_valid:
        errors.append(f"exam_year: must be a year from {MIN_EXAM_YEAR} to {max_exam_year()}")
    elif year_valid and evidence == EVIDENCE_SPM and year > current_year:
        errors.append(f"exam_year: SPM results cannot be from a future examination year (after {current_year})")
    elif year_valid and evidence == EVIDENCE_SCHOOL and year < current_year:
        errors.append(f"exam_year: the expected SPM year of a Form 4/5 student cannot be before {current_year}")
    intake = payload.get("intended_intake")
    tokens = catalogue_admin.intake_tokens()
    if intake is not None and intake not in tokens and intake != INTAKE_NOT_LISTED:
        errors.append(f"intended_intake: must be one of {', '.join(tokens)} or {INTAKE_NOT_LISTED}")
    elif year_valid and intake_feasibility(year, intake)["state"] == INTAKE_INCOMPATIBLE:
        errors.append(f"intended_intake: {intake} is in or before the SPM examination year {year}, so it cannot use "
                      "that year's SPM results; choose a later intake or 'not listed yet'")
    declaration = payload.get("declaration_complete")
    if type(declaration) is not bool:
        errors.append("declaration_complete: must be true or false")
    entries = payload.get("results")
    if not isinstance(entries, list):
        errors.append("results: must be a list")
        entries = []
    if len(entries) > MAX_RESULTS:
        errors.append(f"results: at most {MAX_RESULTS} subjects")
    if qualification != SPM and entries:
        errors.append("results: subject grades are recorded only for SPM")
    grades = allowed_grades()
    seen, cleaned = set(), []
    for index, entry in enumerate(entries):
        where = f"results[{index}]"
        if not isinstance(entry, dict) or set(entry) != {"subject_id", "grade"}:
            errors.append(f"{where}: must have exactly subject_id and grade")
            continue
        subject_id, grade = entry["subject_id"], entry["grade"]
        if subject_id in catalogue.historical:
            errors.append(f"{where}: {subject_id} is a historical subject, not an SPM subject from 2021")
        elif subject_id not in catalogue.subjects:
            errors.append(f"{where}: unknown subject")
        elif subject_id in seen:
            errors.append(f"{where}: {catalogue.subjects[subject_id]['name_ms']} is listed more than once")
        if grade not in grades:
            errors.append(f"{where}: grade must be one of {', '.join(grades)}")
        seen.add(subject_id)
        cleaned.append({"subjectId": subject_id, "grade": grade})
    if errors:
        raise AcademicProfileError(VALIDATION_FAILED, errors)
    return {"evidenceType": evidence, "qualification": qualification, "examYear": year, "intendedIntake": intake,
            "results": cleaned, "declarationComplete": declaration}


def _assessment_gate(state: str, intake: Dict[str, Any]) -> Dict[str, Any]:
    """Whether the student may continue to the AI assessment: a complete profile and a feasible intake decision."""
    if state != READY:
        reason = "profile_not_ready"
    elif intake["state"] == INTAKE_NOT_SELECTED:
        reason = "intake_not_selected"
    elif intake["state"] == INTAKE_INCOMPATIBLE:
        reason = "intake_incompatible"
    else:
        reason = None
    return {"allowed": reason is None, "reason": reason}


def readiness(profile: Optional[Dict[str, Any]], account_evidence: Optional[str] = None) -> Dict[str, Any]:
    """Server-computed completeness of a stored profile (never eligibility), with intake feasibility and the
    assessment gate reported separately. Checks are listed in a fixed order. `account_evidence` is the evidence type
    implied by the account now (None if unknown)."""
    if not isinstance(profile, dict):
        intake = intake_feasibility(None, None)
        return {"state": NOT_STARTED, "ready": False, "checks": [], "missing_required_subjects": list(REQUIRED_SUBJECTS),
                "evidence_type": None, "intake": intake, "assessment": _assessment_gate(NOT_STARTED, intake),
                "notice": SCHOOL_GRADES_NOTICE if account_evidence == EVIDENCE_SCHOOL else READINESS_NOTICE}
    catalogue = _catalogue()
    qualification, year = profile.get("qualification"), profile.get("examYear")
    evidence = profile.get("evidenceType") if profile.get("evidenceType") in (EVIDENCE_SPM, EVIDENCE_SCHOOL) else None
    results = profile.get("results") or []
    entered = {r.get("subjectId") for r in results if isinstance(r, dict)}
    missing_required = [sid for sid in REQUIRED_SUBJECTS if sid not in entered]
    checks = [
        {"code": "evidence_type", "ok": evidence is not None},
        {"code": "qualification", "ok": qualification == SPM},
        {"code": "exam_year", "ok": type(year) is int and year >= SUPPORTED_FROM_EXAM_YEAR},
        {"code": "results_entered", "ok": bool(results)},
        {"code": "required_subjects", "ok": not missing_required},
        {"code": "declaration", "ok": profile.get("declarationComplete") is True},
    ]
    intake = intake_feasibility(year, profile.get("intendedIntake"))
    notice = SCHOOL_GRADES_NOTICE if (evidence or account_evidence) == EVIDENCE_SCHOOL else READINESS_NOTICE
    if evidence is not None and account_evidence is not None and evidence != account_evidence:
        # The account's student type no longer matches the stored classification: never re-classified silently.
        checks[0]["ok"] = False
        return {"state": NEEDS_CORRECTION, "ready": False, "checks": checks,
                "missing_required_subjects": missing_required, "evidence_type": evidence, "intake": intake,
                "assessment": _assessment_gate(NEEDS_CORRECTION, intake), "notice": notice}
    if qualification != SPM:
        state = UNSUPPORTED_QUALIFICATION
    elif type(year) is int and year < SUPPORTED_FROM_EXAM_YEAR:
        state = UNSUPPORTED_EXAM_YEAR
    else:
        state = READY if all(c["ok"] for c in checks) else INCOMPLETE
        if type(year) is int:
            # The evaluator's own input validation: any issue it reports means the profile needs correction.
            prepared = evaluator.prepare_student(evaluator_input(profile))
            unknown = [r for r in results if not isinstance(r, dict) or r.get("subjectId") not in catalogue.subjects]
            blocking = [i for i in prepared.issues if i["code"] not in (sc.ABSENT_RESULT,)]
            if prepared.status != evaluator.STUDENT_SUPPORTED or prepared.errors or blocking or unknown:
                state = NEEDS_CORRECTION
    return {"state": state, "ready": state == READY, "checks": checks, "missing_required_subjects": missing_required,
            "evidence_type": evidence, "intake": intake, "assessment": _assessment_gate(state, intake),
            "notice": notice}


# ------------------------------------------------------------------------------------------------ reads
def _snapshot(uid: str) -> Any:
    try:
        return _get_db().collection(RESULTS_COLLECTION).document(uid).get()
    except Exception as exc:
        logger.error("Academic profile read failed (uid=%s): %s", uid, type(exc).__name__)
        raise AcademicProfileError(UNAVAILABLE) from None


def _profile_view(stored: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(stored, dict):
        return None
    evidence = stored.get("evidenceType")
    return {
        "evidence_type": evidence if evidence in (EVIDENCE_SPM, EVIDENCE_SCHOOL) else None,
        "qualification": stored.get("qualification"), "exam_year": stored.get("examYear"),
        "intended_intake": stored.get("intendedIntake"),
        "results": [{"subject_id": r.get("subjectId"), "grade": r.get("grade")}
                    for r in stored.get("results") or [] if isinstance(r, dict)],
        "declaration_complete": stored.get("declarationComplete") is True,
        "source": stored.get("source"), "revision": stored.get("revision"), "updated_at": _iso(stored.get("updatedAt")),
    }


def _words(value: Any) -> List[str]:
    return [w for w in re.split(r"[\s.,/()]+", sc.normalize_text(value)) if w] if isinstance(value, str) else []


def abbreviation_suggestions(text: Any, limit: int = 3) -> List[str]:
    """Subjects whose name or approved alias has the same number of words, each starting with the corresponding
    abbreviated word ('PEND. ISLAM' -> Pendidikan Islam). Suggestions ONLY, shown for the student to choose; never
    applied automatically and never added to the catalogue's matching."""
    words = _words(text)
    # At least one word of 3+ letters ('B. MELAYU' yes; 'P. I.' or 'MA' no).
    if not words or max(len(w) for w in words) < 3:
        return []
    catalogue = _catalogue()
    found: List[str] = []
    for sid, subject in catalogue.subjects.items():
        names = [subject.get("name_ms"), subject.get("name_en")] + [
            a.get("text") for a in subject.get("aliases", []) if a.get("status") == sc.ALIAS_OWNER_APPROVED]
        for name in names:
            candidate = _words(name)
            if len(candidate) == len(words) and all(c.startswith(w) for w, c in zip(words, candidate)):
                found.append(sid)
                break
        if len(found) >= limit:
            break
    return found


def _review_entries(entries: Any, exam_year: Optional[int]) -> List[Dict[str, Any]]:
    """Text entries (legacy results or OCR output) matched to the catalogue for the student to review. Suggestions
    only: nothing is applied until the student saves, and an unmatched entry is never assigned a subject."""
    catalogue = _catalogue()
    reviewed = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        text, grade = entry.get("subject", entry.get("text")), entry.get("grade")
        match = catalogue.match_subject(text, exam_year)
        normal = catalogue.normalize_grade(grade) if isinstance(grade, str) else None
        if normal is None and isinstance(grade, str) and grade.strip().upper() in ("TH", "TIDAK HADIR"):
            normal = ABSENT_GRADE
        if entry.get("gradeUnresolved") is True:
            normal = None                     # the reader was not certain: never pre-filled, the student chooses
        suggestions = list(match.suggestions)
        if match.status != sc.MATCHED and not suggestions:
            suggestions = abbreviation_suggestions(text)
        reviewed.append({"text": text if isinstance(text, str) else "", "grade": grade if isinstance(grade, str) else "",
                         "subject_id": match.subject_id if match.status == sc.MATCHED else None,
                         "suggested_subject_ids": suggestions, "match": match.status,
                         "normalised_grade": normal, "grade_needs_correction": normal is None})
    return reviewed


def _draft_view(draft: Any, exam_year: Optional[int]) -> Optional[Dict[str, Any]]:
    if not isinstance(draft, dict):
        return None
    expires = draft.get("expiresAt")
    entries = _review_entries(draft.get("entries"), exam_year)
    return {"status": draft.get("status"), "origin": draft.get("origin"), "created_at": _iso(draft.get("createdAt")),
            "expires_at": _iso(expires), "expired": _draft_expired(draft),
            "entries": entries, "grades_needing_correction": sum(e["grade_needs_correction"] for e in entries)}


def _draft_expired(draft: Any) -> bool:
    expires = draft.get("expiresAt") if isinstance(draft, dict) else None
    return isinstance(expires, datetime.datetime) and expires <= _now()


def get_profile(uid: str) -> Dict[str, Any]:
    account_evidence = _account_evidence(uid)
    snapshot = _snapshot(uid)
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else {}
    stored = data.get(PROFILE_FIELD)
    profile = _profile_view(stored)
    legacy = None
    if profile is None and isinstance(data.get("results"), list) and data["results"]:
        legacy = {"entries": _review_entries(data["results"], None),
                  "note": "Results saved before the academic profile existed. Review them and save the profile; "
                          "nothing has been changed automatically."}
    return {"profile": profile, "account_evidence_type": account_evidence,
            "readiness": readiness(stored, account_evidence), "legacy_results": legacy,
            "ocr_draft": _draft_view(data.get(DRAFT_FIELD), (stored or {}).get("examYear") if stored else None)}


def assessment_gate(uid: str) -> Dict[str, Any]:
    """The caller's assessment gate (used by routes/assessment.py before any question generation)."""
    return get_profile(uid)["readiness"]["assessment"]


def evaluator_input(profile: Dict[str, Any]) -> Dict[str, Any]:
    """The eligibility evaluator's raw input for a stored academicProfile: canonical subject IDs become their
    catalogue names (the evaluator matches names exactly); grades are passed unchanged (TH included)."""
    catalogue = _catalogue()
    results = profile.get("results") or []
    return {"qualification": SPM, "exam_year": profile.get("examYear"),
            "profile_complete": profile.get("declarationComplete") is True,
            "results": [{"subject": catalogue.subjects[r["subjectId"]]["name_ms"], "grade": r["grade"]}
                        for r in results if isinstance(r, dict) and r.get("subjectId") in catalogue.subjects]}


def load_confirmed_profile(uid: str) -> Dict[str, Any]:
    """The caller's stored (confirmed) academicProfile with its server-computed readiness, for the recommendation
    endpoint. An unconfirmed OCR draft is never returned. Read failures raise AcademicProfileError(UNAVAILABLE)."""
    account_evidence = _account_evidence(uid)
    snapshot = _snapshot(uid)
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else {}
    stored = data.get(PROFILE_FIELD) if isinstance(data.get(PROFILE_FIELD), dict) else None
    return {"profile": stored, "readiness": readiness(stored, account_evidence),
            "account_evidence_type": account_evidence}


# ------------------------------------------------------------------------------------------------ writes
def _legacy_mirror(uid: str, email: Optional[str], cleaned: Dict[str, Any]) -> Dict[str, Any]:
    record_type = RECORD_TYPE_BY_EVIDENCE.get(cleaned.get("evidenceType"))
    if record_type is None:                   # never silently defaulted; nothing has been written yet
        raise AcademicProfileError(STUDENT_TYPE_UNKNOWN)
    catalogue = _catalogue()
    return {
        "userId": uid, "email": email,
        "results": [{"subject": catalogue.subjects[r["subjectId"]]["name_ms"].upper(), "grade": r["grade"]}
                    for r in cleaned["results"]],
        "updatedAt": SERVER_TIMESTAMP, "status": "manual_entry", "recordType": record_type,
        "verificationMethod": "MANUAL_ENTRY",
    }


def _commit(snapshot: Any, ref: Any, fields: Dict[str, Any], uid: str, label: str) -> None:
    try:
        if getattr(snapshot, "exists", False):
            ref.update(fields, option=_get_db().write_option(last_update_time=snapshot.update_time),
                       retry=None, timeout=WRITE_TIMEOUT_SECONDS)
        else:
            ref.create({k: v for k, v in fields.items() if v is not DELETE_FIELD}, retry=None,
                       timeout=WRITE_TIMEOUT_SECONDS)
    except (google_exceptions.FailedPrecondition, google_exceptions.Aborted, google_exceptions.AlreadyExists,
            google_exceptions.Conflict, google_exceptions.NotFound):
        raise AcademicProfileError(PROFILE_CHANGED) from None
    except Exception as exc:
        logger.error("Academic profile %s failed (uid=%s): %s", label, uid, type(exc).__name__)
        raise AcademicProfileError(UNAVAILABLE) from None


def save_profile(uid: str, email: Optional[str], payload: Dict[str, Any], source: str = SOURCE_MANUAL,
                 require_draft: bool = False) -> Dict[str, Any]:
    evidence = _account_evidence(uid)
    if evidence is None:
        raise AcademicProfileError(STUDENT_TYPE_UNKNOWN)
    if require_draft and evidence != EVIDENCE_SPM:
        raise AcademicProfileError(VALIDATION_FAILED, ["a result-slip reading applies only to SPM results"])
    cleaned = validate_submission(payload, evidence)
    snapshot = _snapshot(uid)
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else {}
    stored = data.get(PROFILE_FIELD) if isinstance(data.get(PROFILE_FIELD), dict) else None
    stored_revision = stored.get("revision") if stored and type(stored.get("revision")) is int else 0
    expected = payload.get("expected_revision")
    if (stored and expected != stored_revision) or (not stored and expected not in (None, 0)):
        raise AcademicProfileError(PROFILE_CHANGED)
    if require_draft:
        draft = data.get(DRAFT_FIELD)
        if not isinstance(draft, dict) or draft.get("status") != "ocr_unconfirmed":
            raise AcademicProfileError(DRAFT_NOT_FOUND)
        if _draft_expired(draft):
            raise AcademicProfileError(DRAFT_EXPIRED)
    profile = {"schemaVersion": SCHEMA_VERSION, **cleaned, "source": source, "revision": stored_revision + 1,
               "updatedAt": SERVER_TIMESTAMP}
    fields = {**_legacy_mirror(uid, email, cleaned), PROFILE_FIELD: profile}
    if require_draft:
        fields[DRAFT_FIELD] = DELETE_FIELD                     # the confirmed draft is consumed in the same write
    elif _draft_expired(data.get(DRAFT_FIELD)):
        fields[DRAFT_FIELD] = DELETE_FIELD                     # retention: an expired reading goes with the next save
    ref = _get_db().collection(RESULTS_COLLECTION).document(uid)
    if not stored and legacy.has_legacy_results(data):
        _commit_preserving_legacy(snapshot, ref, fields, uid, data)
    else:
        _commit(snapshot, ref, fields, uid, "save")
    logger.info("Academic profile saved (uid=%s, source=%s, revision=%s)", uid, source, stored_revision + 1)
    return get_profile(uid)


def _commit_preserving_legacy(snapshot: Any, ref: Any, fields: Dict[str, Any], uid: str, data: Dict[str, Any]) -> None:
    """First confirmation over a legacy results record: archive the legacy fields verbatim, then replace them, in ONE
    batch guarded by the update times of both documents."""
    db = _get_db()
    original = {name: data[name] for name in legacy.LEGACY_RESULTS_FIELDS if name in data}
    try:
        archive = db.collection(legacy.ARCHIVE_COLLECTION).document(uid).get()
        batch = db.batch()
        legacy.queue_archive(db, batch, uid, archive, [legacy.archive_entry(
            legacy.KIND_RESULTS, RESULTS_COLLECTION, uid, snapshot.update_time, original,
            "replaced_by_confirmed_academic_profile", _now())], _now())
        batch.update(ref, fields, option=db.write_option(last_update_time=snapshot.update_time))
        batch.commit(retry=None, timeout=WRITE_TIMEOUT_SECONDS)
    except legacy.LegacyArchiveError as error:
        logger.error("Legacy results not archived (uid=%s): %s; nothing saved", uid, error.code)
        raise AcademicProfileError(UNAVAILABLE) from None
    except (google_exceptions.FailedPrecondition, google_exceptions.Aborted, google_exceptions.AlreadyExists,
            google_exceptions.Conflict, google_exceptions.NotFound):
        raise AcademicProfileError(PROFILE_CHANGED) from None
    except Exception as exc:
        logger.error("Academic profile save failed (uid=%s): %s", uid, type(exc).__name__)
        raise AcademicProfileError(UNAVAILABLE) from None
    logger.info("Legacy results archived before the confirmed profile replaced them (uid=%s)", uid)


def store_ocr_draft(uid: str, entries: List[Tuple[Any, ...]], origin: str) -> Dict[str, Any]:
    """Server-side only (services/ocr_service.py, or the emulator simulation). Replaces any earlier draft. Each entry
    is (text, grade) or (text, grade, unresolved); an unresolved grade is stored with gradeUnresolved: true."""
    if origin not in ("provider", "developer_demo", "simulated") or not entries or len(entries) > MAX_DRAFT_ENTRIES:
        raise AcademicProfileError(VALIDATION_FAILED, ["OCR draft: invalid entries"])
    if _account_evidence(uid) != EVIDENCE_SPM:
        raise AcademicProfileError(VALIDATION_FAILED, ["a result-slip reading applies only to SPM results"])
    snapshot = _snapshot(uid)
    now = _now()
    draft = {"status": "ocr_unconfirmed", "origin": origin,
             "entries": [_draft_entry(entry) for entry in entries],
             "createdAt": SERVER_TIMESTAMP, "expiresAt": now + datetime.timedelta(days=DRAFT_TTL_DAYS)}
    _commit(snapshot, _get_db().collection(RESULTS_COLLECTION).document(uid), {DRAFT_FIELD: draft}, uid, "draft")
    logger.info("OCR draft stored (uid=%s, origin=%s, entries=%d)", uid, origin, len(entries))
    return get_profile(uid)


def _draft_entry(entry: Tuple[Any, ...]) -> Dict[str, Any]:
    text, grade = entry[0], entry[1]
    stored = {"text": str(text)[:120], "grade": str(grade)[:20]}
    if len(entry) > 2 and entry[2] is True:
        stored["gradeUnresolved"] = True
    return stored


def confirm_ocr_draft(uid: str, email: Optional[str], payload: Dict[str, Any]) -> Dict[str, Any]:
    """The student's checked and corrected values become the profile; the draft is removed in the same write."""
    return save_profile(uid, email, payload, source=SOURCE_OCR, require_draft=True)


def discard_ocr_draft(uid: str) -> Dict[str, Any]:
    snapshot = _snapshot(uid)
    data = (snapshot.to_dict() or {}) if getattr(snapshot, "exists", False) else {}
    if not isinstance(data.get(DRAFT_FIELD), dict):
        raise AcademicProfileError(DRAFT_NOT_FOUND)
    _commit(snapshot, _get_db().collection(RESULTS_COLLECTION).document(uid), {DRAFT_FIELD: DELETE_FIELD}, uid,
            "discard")
    return get_profile(uid)
