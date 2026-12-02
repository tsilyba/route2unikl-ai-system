# backend/services/subject_catalogue.py
"""
SPM subject catalogue and result normalisation (Milestone M4-3D3A).

A standalone, read-only component over the version-controlled catalogue
`backend/data/subjects/spm_subject_catalogue.json`. It is NOT used by the live recommendation engine yet; it will be
used by the structured eligibility evaluator (M4-3D3C) and, later, by manual entry and OCR (M4-4).

What it does:
  * validates the catalogue (unique IDs, codes and names/aliases; known sources; a well-formed grade scale);
  * matches an entered subject EXACTLY (after deterministic text normalisation) to one canonical subject by its
    official Malay name, an owner-approved alias, its official code (valid for the exam year, if given), or a code
    combined with a name of the same subject. A code and a name of different subjects is a conflict: a name never
    overrides a conflicting code. Pending (proposed) aliases never recognise a subject by themselves: they produce a
    suggestion requiring confirmation, and are accepted only together with the same subject's code;
  * recognises historical subjects (e.g. Applied Science, 4581) only to report them as requiring review: they are
    never active subjects, never mapped to another subject and never produce a grade;
  * resolves a list of entered results to one grade per subject: duplicates resolve to the LOWEST grade; a subject
    with any missing or invalid grade is excluded; unknown or conflicting subjects never count;
  * reports every problem with the original input preserved, so the student can correct it.

Fuzzy matching (`suggest`) only proposes corrections; it never decides a match or eligibility.
Nothing here reads Firestore, the network or the environment; the catalogue file is the only input.
"""
import difflib
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Sequence, Tuple

CATALOGUE_PATH = Path(__file__).resolve().parent.parent / "data" / "subjects" / "spm_subject_catalogue.json"

ALIAS_OWNER_APPROVED = "owner_approved"
ALIAS_PROPOSED = "proposed"
ALIAS_STATUSES = (ALIAS_OWNER_APPROVED, ALIAS_PROPOSED)
SUBJECT_STATUSES = ("verified", "pending")
HISTORICAL_STATUSES = ("historical_unverified",)

_ID_RE = re.compile(r"^[A-Z0-9]+(?:_[A-Z0-9]+)*$")
_CODE_RE = re.compile(r"^[0-9]{4}$")
_DASHES = dict.fromkeys(map(ord, "‐‑‒–—―−-"), " ")
_QUOTES = {ord("‘"): "'", ord("’"): "'", ord("ʼ"): "'", ord("`"): "'"}
_CODE_ONLY = re.compile(r"^([0-9]{4})$")
_CODE_FIRST = re.compile(r"^([0-9]{4}) (.+)$")
_CODE_LAST = re.compile(r"^(.+?) \(?([0-9]{4})\)?$")

# Match outcomes for one entered subject
MATCHED = "matched"
UNKNOWN_SUBJECT = "unknown_subject"
UNAPPROVED_ALIAS = "unapproved_alias"            # a pending alias: suggestion requiring confirmation
HISTORICAL_SUBJECT = "historical_subject"        # not an active subject: review required, never a grade
CODE_NAME_CONFLICT = "code_name_conflict"
CODE_NOT_VALID_FOR_EXAM_YEAR = "code_not_valid_for_exam_year"
MISSING_SUBJECT = "missing_subject"

# Result issues (besides the non-matched outcomes above)
MALFORMED_ENTRY = "malformed_entry"
MISSING_GRADE = "missing_grade"
ABSENT_RESULT = "absent_result"                  # TH / TIDAK HADIR: the candidate did not sit; never a grade
CEFR_LEVEL_NOT_SPM_GRADE = "cefr_level_not_spm_grade"  # e.g. B2 entered as a grade; CEFR is not an SPM grade
INVALID_GRADE = "invalid_grade"
DUPLICATE_SUBJECT = "duplicate_subject"          # informational: counted once
CONFLICTING_GRADES = "conflicting_grades"        # informational: resolved to the lowest grade
SUBJECT_EXCLUDED = "subject_excluded"            # a duplicate with a missing/absent/invalid grade excludes the subject
EXCLUDING_ISSUES = (MISSING_GRADE, ABSENT_RESULT, CEFR_LEVEL_NOT_SPM_GRADE, INVALID_GRADE)
REVIEW_REQUIRED_ISSUES = (HISTORICAL_SUBJECT,)    # neither eligibility nor ineligibility: needs review

# Status of one entered grade value (grade_status)
GRADE_CREDIT = "credit"          # a valid grade at or above the credit minimum (C)
GRADE_PASS = "pass"              # a valid passing grade below credit (D, E)
GRADE_FAIL = "fail"              # a valid grade below the pass minimum (G)
GRADE_ABSENT = "absent"          # absent marker (TH / TIDAK HADIR)
GRADE_MISSING = "missing"        # no value
GRADE_CEFR = "cefr_level"        # a CEFR level (English proficiency), not an SPM grade
GRADE_INVALID = "invalid"        # anything else


class CatalogueError(ValueError):
    """The catalogue file is missing or invalid. The message lists every problem found."""


class SubjectMatch(NamedTuple):
    status: str                       # MATCHED or one of the non-matched outcomes
    subject_id: Optional[str]
    matched_by: Optional[str]         # "name", "alias", "code", "code_and_name", "code_and_pending_alias"
    original: Any
    suggestions: Tuple[str, ...] = ()  # subject IDs, suggestions only
    historical_id: Optional[str] = None  # set only for HISTORICAL_SUBJECT


class ResultIssue(NamedTuple):
    index: int
    issue: str
    original_subject: Any
    original_grade: Any
    subject_id: Optional[str]
    suggestions: Tuple[str, ...] = ()
    historical_id: Optional[str] = None


class ResolvedResults(NamedTuple):
    grades: Dict[str, str]            # subject ID -> resolved grade (only subjects that count)
    issues: Tuple[ResultIssue, ...]   # every problem, in input order, with the original input
    excluded_subjects: Tuple[str, ...]  # recognised subjects excluded because of a missing/absent/invalid grade
    absent_subjects: Tuple[str, ...] = ()  # the excluded subjects with an absent (TH) entry

    @property
    def has_blocking_issues(self) -> bool:
        return any(i.issue not in (DUPLICATE_SUBJECT, CONFLICTING_GRADES) for i in self.issues)

    @property
    def requires_review(self) -> bool:
        """True if an entry (e.g. a historical subject) needs review: no automatic eligibility or ineligibility."""
        return any(i.issue in REVIEW_REQUIRED_ISSUES for i in self.issues)


def normalize_text(value: str) -> str:
    """Deterministic text normalisation for exact matching (never fuzzy): Unicode NFKC, straight apostrophes,
    dashes and hyphens as spaces, collapsed whitespace, upper case."""
    text = unicodedata.normalize("NFKC", value).translate(_QUOTES).translate(_DASHES)
    return " ".join(text.split()).upper()


def validate_catalogue(data: Any) -> List[str]:
    """Every problem in a catalogue document (empty list if valid)."""
    if not isinstance(data, dict):
        return ["the catalogue must be an object"]
    errors: List[str] = []
    if type(data.get("catalogue_version")) is not int or data["catalogue_version"] < 1:
        errors.append("catalogue_version must be a positive integer")
    if data.get("qualification") != "SPM":
        errors.append("qualification must be SPM")
    sources = data.get("sources")
    if not isinstance(sources, dict) or not sources:
        errors.append("sources must be a non-empty object")
        sources = {}

    scale = data.get("grade_scale")
    grades: List[str] = []
    if not isinstance(scale, dict) or not isinstance(scale.get("grades"), list) or not scale["grades"]:
        errors.append("grade_scale.grades must be a non-empty list")
    else:
        grades = scale["grades"]
        if any(not isinstance(g, str) or g != g.strip().upper() or not g for g in grades) or len(set(grades)) != len(grades):
            errors.append("grade_scale.grades must be distinct upper-case grade symbols")
        credit, passing = scale.get("credit_minimum"), scale.get("pass_minimum")
        if credit not in grades or passing not in grades:
            errors.append("grade_scale credit_minimum and pass_minimum must be grades of the scale")
        elif grades.index(credit) > grades.index(passing):
            errors.append("grade_scale credit_minimum must not be lower than pass_minimum")
        if scale.get("source") not in sources:
            errors.append("grade_scale.source must be a known source")
        for field, source_field in (("absent_markers", "absent_source"), ("cefr_levels", "cefr_source")):
            values = scale.get(field)
            if not isinstance(values, list) or not values or any(
                    not isinstance(v, str) or not v or normalize_text(v) != v for v in values):
                errors.append(f"grade_scale.{field} must be a non-empty list of normalised upper-case values")
            elif set(values) & set(grades) or len(set(values)) != len(values):
                errors.append(f"grade_scale.{field} must be distinct and must not overlap the grades")
            if scale.get(source_field) not in sources:
                errors.append(f"grade_scale.{source_field} must be a known source")
        if (isinstance(scale.get("absent_markers"), list) and isinstance(scale.get("cefr_levels"), list)
                and set(scale["absent_markers"]) & set(scale["cefr_levels"])):
            errors.append("grade_scale.absent_markers and cefr_levels must not overlap")

    subjects = data.get("subjects")
    if not isinstance(subjects, list) or not subjects:
        return errors + ["subjects must be a non-empty list"]
    seen_ids: Dict[str, int] = {}
    seen_codes: Dict[str, str] = {}
    seen_texts: Dict[str, str] = {}
    for index, subject in enumerate(subjects):
        label = f"subject {index}"
        if not isinstance(subject, dict):
            errors.append(f"{label}: must be an object")
            continue
        sid = subject.get("id")
        if not isinstance(sid, str) or not _ID_RE.fullmatch(sid):
            errors.append(f"{label}: id must be an upper-case identifier")
            continue
        label = sid
        if sid in seen_ids:
            errors.append(f"{sid}: duplicate subject id")
        seen_ids[sid] = index
        if subject.get("status") not in SUBJECT_STATUSES:
            errors.append(f"{sid}: status must be verified or pending")
        name = subject.get("name_ms")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{sid}: name_ms must be a non-empty string")
            name = None
        if subject.get("name_en") is not None and (not isinstance(subject["name_en"], str) or not subject["name_en"].strip()):
            errors.append(f"{sid}: name_en must be null or a non-empty string")
        if not isinstance(subject.get("categories"), list) or not all(isinstance(c, str) and c for c in subject["categories"]):
            errors.append(f"{sid}: categories must be a list of strings")

        codes = subject.get("codes")
        if not isinstance(codes, list):
            errors.append(f"{sid}: codes must be a list")
            codes = []
        for code in codes:
            if not isinstance(code, dict) or not isinstance(code.get("code"), str) or not _CODE_RE.fullmatch(code["code"]):
                errors.append(f"{sid}: each code must be a four-digit string")
                continue
            start, end = code.get("from_exam_year"), code.get("to_exam_year")
            if type(start) is not int or (end is not None and (type(end) is not int or end < start)):
                errors.append(f"{sid}: code {code['code']} has an invalid exam-year range")
            if not code.get("sources") or any(src not in sources for src in code.get("sources", [])):
                errors.append(f"{sid}: code {code['code']} must cite known sources")
            if code["code"] in seen_codes and seen_codes[code["code"]] != sid:
                errors.append(f"code {code['code']} is used by {seen_codes[code['code']]} and {sid}")
            seen_codes.setdefault(code["code"], sid)

        texts = [(name, "name")] if name else []
        aliases = subject.get("aliases")
        if not isinstance(aliases, list):
            errors.append(f"{sid}: aliases must be a list")
            aliases = []
        for alias in aliases:
            if (not isinstance(alias, dict) or not isinstance(alias.get("text"), str) or not alias["text"].strip()
                    or alias.get("status") not in ALIAS_STATUSES or alias.get("source") not in sources):
                errors.append(f"{sid}: each alias needs text, a status (owner_approved or proposed) and a known source")
                continue
            evidence = alias.get("evidence", [])
            if not isinstance(evidence, list) or ("evidence" in alias and not evidence) or any(
                    src not in sources for src in evidence):
                errors.append(f"{sid}: alias evidence must be a non-empty list of known sources")
            texts.append((alias["text"], alias["status"]))
        for text, _kind in texts:
            key = normalize_text(text)
            if _CODE_RE.fullmatch(key):
                errors.append(f"{sid}: a name or alias must not be a subject code")
            if key in seen_texts and seen_texts[key] != sid:
                errors.append(f"{sid}: name or alias '{key}' is also used by {seen_texts[key]}")
            elif key in seen_texts:
                errors.append(f"{sid}: name or alias '{key}' is listed twice")
            seen_texts[key] = sid

    historical = data.get("historical_subjects", [])
    if not isinstance(historical, list):
        return errors + ["historical_subjects must be a list"]
    for index, subject in enumerate(historical):
        hid = subject.get("id") if isinstance(subject, dict) else None
        if not isinstance(hid, str) or not _ID_RE.fullmatch(hid):
            errors.append(f"historical subject {index}: id must be an upper-case identifier")
            continue
        if hid in seen_ids:
            errors.append(f"{hid}: duplicate subject id")
        seen_ids[hid] = index
        if subject.get("status") not in HISTORICAL_STATUSES:
            errors.append(f"{hid}: historical status must be historical_unverified")
        name = subject.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{hid}: historical name must be a non-empty string")
        else:
            key = normalize_text(name)
            if key in seen_texts:
                errors.append(f"{hid}: name '{key}' is also used by {seen_texts[key]}")
            seen_texts[key] = hid
        codes = subject.get("codes")
        if not isinstance(codes, list) or not codes:
            errors.append(f"{hid}: historical codes must be a non-empty list")
            codes = []
        for code in codes:
            if not isinstance(code, dict) or not isinstance(code.get("code"), str) or not _CODE_RE.fullmatch(code["code"]):
                errors.append(f"{hid}: each code must be a four-digit string")
                continue
            if any(code.get(k) is not None and type(code.get(k)) is not int for k in ("from_exam_year", "to_exam_year")):
                errors.append(f"{hid}: code {code['code']} exam years must be null (unverified) or integers")
            if not code.get("sources") or any(src not in sources for src in code.get("sources", [])):
                errors.append(f"{hid}: code {code['code']} must cite known sources")
            if code["code"] in seen_codes:
                errors.append(f"code {code['code']} is used by {seen_codes[code['code']]} and {hid}")
            seen_codes.setdefault(code["code"], hid)
    return errors


class SubjectCatalogue:
    """An immutable, validated catalogue. Build with SubjectCatalogue(data) or load_catalogue()."""

    def __init__(self, data: Dict[str, Any]):
        errors = validate_catalogue(data)
        if errors:
            raise CatalogueError("; ".join(errors))
        self.version: int = data["catalogue_version"]
        self.grades: Tuple[str, ...] = tuple(data["grade_scale"]["grades"])
        self.credit_minimum: str = data["grade_scale"]["credit_minimum"]
        self.pass_minimum: str = data["grade_scale"]["pass_minimum"]
        self.absent_markers: Tuple[str, ...] = tuple(data["grade_scale"]["absent_markers"])
        self.cefr_levels: Tuple[str, ...] = tuple(data["grade_scale"]["cefr_levels"])
        self.subjects: Dict[str, Dict[str, Any]] = {s["id"]: s for s in data["subjects"]}
        self._active: Dict[str, Tuple[str, str]] = {}    # normalised text -> (subject id, "name" | "alias")
        self._proposed: Dict[str, str] = {}             # normalised text -> subject id (suggestion only)
        self._codes: Dict[str, Tuple[str, int, Optional[int]]] = {}
        for sid, subject in self.subjects.items():
            self._active[normalize_text(subject["name_ms"])] = (sid, "name")
            for alias in subject["aliases"]:
                key = normalize_text(alias["text"])
                if alias["status"] == ALIAS_OWNER_APPROVED:
                    self._active[key] = (sid, "alias")
                else:
                    self._proposed[key] = sid
            for code in subject["codes"]:
                self._codes[code["code"]] = (sid, code["from_exam_year"], code["to_exam_year"])
        # Historical subjects: recognised only to require review; never active, never mapped, never graded
        self.historical: Dict[str, Dict[str, Any]] = {h["id"]: h for h in data.get("historical_subjects", [])}
        self._historical_names: Dict[str, str] = {normalize_text(h["name"]): hid for hid, h in self.historical.items()}
        self._historical_codes: Dict[str, str] = {c["code"]: hid for hid, h in self.historical.items() for c in h["codes"]}

    # ------------------------------------------------------------------------------------------------- grades
    def normalize_grade(self, value: Any) -> Optional[str]:
        """The grade symbol if `value` is a valid grade of the scale (case and surrounding spaces ignored), else None."""
        if not isinstance(value, str):
            return None
        grade = value.strip().upper()
        return grade if grade in self.grades else None

    def grade_status(self, value: Any) -> str:
        """Classify one entered grade value: credit, pass (below credit), fail, absent, missing, CEFR level or invalid.
        Only credit, pass and fail are SPM grades; the others never count as a result."""
        if value is None or (isinstance(value, str) and not value.strip()):
            return GRADE_MISSING
        grade = self.normalize_grade(value)
        if grade is not None:
            return GRADE_CREDIT if self.is_credit(grade) else GRADE_PASS if self.is_pass(grade) else GRADE_FAIL
        if isinstance(value, str):
            text = normalize_text(value)
            if text in self.absent_markers:
                return GRADE_ABSENT
            if text in self.cefr_levels:
                return GRADE_CEFR
        return GRADE_INVALID

    def grade_rank(self, grade: str) -> int:
        """0 for the best grade; larger is worse. Raises ValueError for an unknown grade."""
        return self.grades.index(grade)

    def meets(self, grade: str, minimum: str) -> bool:
        return self.grade_rank(grade) <= self.grade_rank(minimum)

    def is_credit(self, grade: str) -> bool:
        return self.meets(grade, self.credit_minimum)

    def is_pass(self, grade: str) -> bool:
        return self.meets(grade, self.pass_minimum)

    def lowest(self, grades: Iterable[str]) -> str:
        return max(grades, key=self.grade_rank)

    # ----------------------------------------------------------------------------------------------- subjects
    def _code_subject(self, code: str, exam_year: Optional[int]) -> Tuple[Optional[str], bool]:
        """(subject id or None, valid for the exam year)."""
        if code not in self._codes:
            return None, False
        sid, start, end = self._codes[code]
        valid = exam_year is None or (start <= exam_year and (end is None or exam_year <= end))
        return sid, valid

    def match_subject(self, value: Any, exam_year: Optional[int] = None) -> SubjectMatch:
        """Exact match of one entered subject (name, approved alias, code, or code with a name)."""
        if not isinstance(value, str) or not value.strip():
            return SubjectMatch(MISSING_SUBJECT, None, None, value)
        text = normalize_text(value)
        if text in self._active:
            sid, kind = self._active[text]
            return SubjectMatch(MATCHED, sid, kind, value)
        if text in self._proposed:
            return SubjectMatch(UNAPPROVED_ALIAS, None, None, value, (self._proposed[text],))
        if text in self._historical_names:
            return SubjectMatch(HISTORICAL_SUBJECT, None, None, value, (), self._historical_names[text])
        match = _CODE_ONLY.fullmatch(text)
        if match:
            return self._match_code(match.group(1), None, exam_year, value)
        for pattern, code_group, name_group in ((_CODE_FIRST, 1, 2), (_CODE_LAST, 2, 1)):
            match = pattern.fullmatch(text)
            if match:
                return self._match_code(match.group(code_group), match.group(name_group).strip(" ()"), exam_year, value)
        return SubjectMatch(UNKNOWN_SUBJECT, None, None, value, self.suggest(value))

    def _match_code(self, code: str, name: Optional[str], exam_year: Optional[int], original: Any) -> SubjectMatch:
        key = normalize_text(name) if name is not None else None
        if code in self._historical_codes:
            hid = self._historical_codes[code]
            if key is not None and self._historical_names.get(key) != hid:
                return SubjectMatch(CODE_NAME_CONFLICT, None, None, original)
            return SubjectMatch(HISTORICAL_SUBJECT, None, None, original, (), hid)
        sid, valid = self._code_subject(code, exam_year)
        if sid is None:
            return SubjectMatch(UNKNOWN_SUBJECT, None, None, original, self.suggest(name) if name else ())
        matched_by = "code"
        if key is not None:
            named = self._active.get(key)
            if named is not None and named[0] == sid:
                matched_by = "code_and_name"
            elif named is None and self._proposed.get(key) == sid:
                matched_by = "code_and_pending_alias"   # the code decides; the pending alias only agrees with it
            else:
                return SubjectMatch(CODE_NAME_CONFLICT, None, None, original, (sid,))
        if not valid:
            return SubjectMatch(CODE_NOT_VALID_FOR_EXAM_YEAR, None, None, original, (sid,))
        return SubjectMatch(MATCHED, sid, matched_by, original)

    def suggest(self, value: Any, limit: int = 3) -> Tuple[str, ...]:
        """Subject IDs whose names or aliases resemble `value`. Suggestions ONLY: never used to match."""
        if not isinstance(value, str) or not value.strip():
            return ()
        candidates = {**{k: v[0] for k, v in self._active.items()}, **self._proposed}
        close = difflib.get_close_matches(normalize_text(value), sorted(candidates), n=limit * 3, cutoff=0.75)
        ordered: List[str] = []
        for key in close:
            if candidates[key] not in ordered:
                ordered.append(candidates[key])
        return tuple(ordered[:limit])

    # ------------------------------------------------------------------------------------------------ results
    def resolve_results(self, entries: Any, exam_year: Optional[int] = None) -> ResolvedResults:
        """One grade per recognised subject, with every problem reported. Order-independent."""
        issues: List[ResultIssue] = []
        collected: Dict[str, List[Optional[str]]] = {}
        first_seen: Dict[str, int] = {}
        absent: set = set()
        if not isinstance(entries, list):
            return ResolvedResults({}, (ResultIssue(-1, MALFORMED_ENTRY, entries, None, None),), ())
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                issues.append(ResultIssue(index, MALFORMED_ENTRY, entry, None, None))
                continue
            subject, grade = entry.get("subject"), entry.get("grade")
            match = self.match_subject(subject, exam_year)
            if match.status != MATCHED:
                issues.append(ResultIssue(index, match.status, subject, grade, None, match.suggestions,
                                          match.historical_id))
                continue
            sid = match.subject_id
            normalised = self.normalize_grade(grade)
            if normalised is None:
                status = self.grade_status(grade)
                issue = {GRADE_MISSING: MISSING_GRADE, GRADE_ABSENT: ABSENT_RESULT,
                         GRADE_CEFR: CEFR_LEVEL_NOT_SPM_GRADE}.get(status, INVALID_GRADE)
                issues.append(ResultIssue(index, issue, subject, grade, sid))
                if issue == ABSENT_RESULT:
                    absent.add(sid)
            if sid in collected:
                issues.append(ResultIssue(index, DUPLICATE_SUBJECT, subject, grade, sid))
            collected.setdefault(sid, []).append(normalised)
            first_seen.setdefault(sid, index)

        resolved: Dict[str, str] = {}
        excluded: List[str] = []
        for sid in sorted(collected, key=first_seen.get):
            values = collected[sid]
            if None in values:
                excluded.append(sid)
                if len(values) > 1:
                    issues.append(ResultIssue(first_seen[sid], SUBJECT_EXCLUDED, None, None, sid))
                continue
            if len(set(values)) > 1:
                issues.append(ResultIssue(first_seen[sid], CONFLICTING_GRADES, None, None, sid))
            resolved[sid] = self.lowest(values)
        issues.sort(key=lambda i: (i.index, i.issue))
        return ResolvedResults(resolved, tuple(issues), tuple(excluded),
                               tuple(sid for sid in excluded if sid in absent))

    def count_credits(self, grades: Dict[str, str]) -> int:
        return sum(1 for grade in grades.values() if self.is_credit(grade))

    def count_passes(self, grades: Dict[str, str]) -> int:
        return sum(1 for grade in grades.values() if self.is_pass(grade))


def load_catalogue_document(path: Path = CATALOGUE_PATH) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError) as exc:
        raise CatalogueError(f"the subject catalogue could not be read ({type(exc).__name__})") from None


@lru_cache(maxsize=1)
def load_catalogue() -> SubjectCatalogue:
    """The validated default catalogue (a version-controlled reference file, loaded once per process)."""
    return SubjectCatalogue(load_catalogue_document())
