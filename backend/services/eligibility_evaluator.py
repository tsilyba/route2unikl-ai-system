# backend/services/eligibility_evaluator.py
"""
Deterministic programme eligibility evaluator (Milestone M4-3D3C).

A standalone, pure component: student SPM results x one programme's structured `eligibility` object (schema
version 1, services/eligibility_schema.py) -> an explainable, JSON-serialisable result. It is NOT used by the live
recommendation engine, routes or repository (integration is M4-3D3D). No AI model, network, Firestore or
environment access; the only inputs are the arguments, the subject catalogue and the shared general policy file.

Contracts
  * prepare_student(raw) -> PreparedStudent. The raw input is {qualification, exam_year, results, profile_complete}.
    Results are normalised ONLY by the subject catalogue (exact matching, one grade per subject, the seven grade
    statuses). A PreparedStudent can only be created by prepare_student (sealed, immutable), so a caller cannot
    supply a fabricated "normalised" profile. The seal is an internal Python correctness guard, NOT a security
    boundary: API callers must build every profile from request data with prepare_student.
  * evaluate_programme(eligibility, student) -> dict. `student` is raw input or a PreparedStudent. The eligibility
    object is always re-validated; the general policy is always the shared policy file (never a caller argument).

Evaluation (see docs/ELIGIBILITY_ENGINE_DESIGN.md section 4)
  1. Student scope: only SPM from exam year 2021 is evaluated; other qualifications and years are UNSUPPORTED (never
     "not met"); missing qualification information is INSUFFICIENT; malformed input is INVALID.
  2. Rules: missing, invalid or unverified objects, an unavailable policy, incomplete or conflicting rules never allow
     a positive claim; a valid object without an SPM pathway is PATHWAY_UNSUPPORTED.
  3. Academic: each SPM pathway (ANDed with the shared BM + Sejarah pass policy) is checked on the CONFIRMED profile
     (valid recognised grades only). If it is not satisfied, it is re-checked with every unknown resolved in the
     student's favour: missing grades and, for an incomplete profile, subjects not entered (category "missing");
     invalid/CEFR grades and unrecognised entries (category "invalid"); historical subjects and the candidate
     subjects of unmapped published references (category "review"). Still unsatisfied -> NOT_MET (definitive);
     otherwise the category that could change the result decides INVALID / INSUFFICIENT / REVIEW. Unknown,
     absent (TH), invalid and historical results never count in the confirmed profile.
  4. Exclusive groups are filled by an exact maximum bipartite matching (augmenting paths) for every combination of
     any-of alternatives; non-exclusive requirements are independent and may reuse subjects.
  5. Best pathway: met > met with conditions/bridging > invalid > insufficient > review > not met; ties by pathway ID
     then no bridging, fewer conditions, pathway ID (independent of declaration order).
  6. Review-only pathways (`review_only: true`, MIMET-2): a satisfied review-only pathway yields REVIEW (admissions
     review), never MET, so it can never produce an eligibility claim; an ordinary met pathway still takes precedence.
"""
import itertools
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, List, NamedTuple, Optional, Sequence, Tuple

from services import eligibility_schema as es
from services import subject_catalogue as sc

EVALUATOR_VERSION = 1
SUPPORTED_QUALIFICATION = es.QUALIFICATION_SPM
SUPPORTED_FROM_EXAM_YEAR = es.SUPPORTED_FROM_EXAM_YEAR
KNOWN_OTHER_QUALIFICATIONS = es.OTHER_ROUTE_QUALIFICATIONS
MAX_RESULT_ENTRIES = 30
STUDENT_FIELDS = ("qualification", "exam_year", "results", "profile_complete")

# Student scope
STUDENT_SUPPORTED = "supported"
STUDENT_UNSUPPORTED_QUALIFICATION = "unsupported_qualification"
STUDENT_UNSUPPORTED_EXAM_YEAR = "unsupported_exam_year"
STUDENT_MISSING_QUALIFICATION = "missing_qualification_information"
STUDENT_INVALID_INPUT = "invalid_input"

# Overall outcomes
VERIFIED_ACADEMIC_MATCH = "VERIFIED_ACADEMIC_MATCH"
PROVISIONAL_ACADEMIC_MATCH = "PROVISIONAL_ACADEMIC_MATCH"
CONDITIONAL_ACADEMIC_MATCH = "CONDITIONAL_ACADEMIC_MATCH"
ACADEMIC_REQUIREMENTS_NOT_MET = "ACADEMIC_REQUIREMENTS_NOT_MET"
INSUFFICIENT_STUDENT_INFORMATION = "INSUFFICIENT_STUDENT_INFORMATION"
INVALID_STUDENT_INFORMATION = "INVALID_STUDENT_INFORMATION"
REVIEW_REQUIRED = "REVIEW_REQUIRED"
QUALIFICATION_UNSUPPORTED = "QUALIFICATION_UNSUPPORTED"
REQUIREMENTS_UNVERIFIED = "REQUIREMENTS_UNVERIFIED"
REQUIREMENTS_INCOMPLETE = "REQUIREMENTS_INCOMPLETE"
REQUIREMENTS_CONFLICT = "REQUIREMENTS_CONFLICT"
PATHWAY_UNSUPPORTED = "PATHWAY_UNSUPPORTED"
MATCH_OUTCOMES = (VERIFIED_ACADEMIC_MATCH, PROVISIONAL_ACADEMIC_MATCH, CONDITIONAL_ACADEMIC_MATCH)

# Academic (pathway) outcomes, best first
MET = "met"
MET_CONDITIONAL = "met_conditional"
INVALID = "invalid_information"
INSUFFICIENT = "insufficient_information"
REVIEW = "review_required"
NOT_MET = "not_met"
NOT_EVALUATED = "not_evaluated"
ACADEMIC_PRECEDENCE = (MET, MET_CONDITIONAL, INVALID, INSUFFICIENT, REVIEW, NOT_MET)

# Uncertainty categories
CAT_MISSING = "missing"
CAT_INVALID = "invalid"
CAT_REVIEW = "review"
_CATEGORY_OUTCOME = {CAT_INVALID: INVALID, CAT_MISSING: INSUFFICIENT, CAT_REVIEW: REVIEW}
_CATEGORY_ORDER = (CAT_INVALID, CAT_MISSING, CAT_REVIEW)

_UNRECOGNISED = (sc.UNKNOWN_SUBJECT, sc.UNAPPROVED_ALIAS, sc.CODE_NAME_CONFLICT, sc.CODE_NOT_VALID_FOR_EXAM_YEAR,
                 sc.MALFORMED_ENTRY, sc.MISSING_SUBJECT)

MESSAGES = {
    "STUDENT_INPUT_INVALID": "The submitted results could not be read; please correct them.",
    "QUALIFICATION_INFORMATION_MISSING": "The qualification or SPM examination year is missing.",
    "QUALIFICATION_UNSUPPORTED": "Only direct SPM results are evaluated; this qualification is an alternative route, not a failed requirement.",
    "EXAM_YEAR_UNSUPPORTED": "Only SPM results from 2021 onwards are evaluated; this is not a failed requirement.",
    "GENERAL_POLICY_UNAVAILABLE": "The shared SPM eligibility policy could not be loaded; no eligibility claim is made.",
    "RULES_MISSING": "This programme has no structured requirements yet.",
    "RULES_INVALID": "This programme's structured requirements are invalid and are not evaluated.",
    "RULES_UNVERIFIED": "This programme's requirements are unverified.",
    "RULES_INCOMPLETE": "This programme's requirements are incomplete; no eligibility claim is made.",
    "RULES_CONFLICT": "Official sources for this programme's requirements conflict; no eligibility claim is made.",
    "NO_SPM_PATHWAY": "This programme is entered through other qualifications, not directly with SPM results.",
    "RULES_PROVISIONAL": "Matches the published requirements; they are not confirmed for the intake.",
    "INTAKE_UNCONFIRMED": "The requirements are not confirmed for the 2027 intake.",
    "GENERAL_POLICY_NOT_MET": "A pass in Bahasa Melayu and Sejarah is required.",
    "GENERAL_POLICY_UNCERTAIN": "The Bahasa Melayu or Sejarah result is missing, invalid or needs review.",
    "ACADEMIC_MET": "The academic requirements of a pathway are met.",
    "CONDITIONS_APPLY": "Additional admission conditions apply and are confirmed by the institution.",
    "BRIDGING_REQUIRED": "This pathway requires a bridging course.",
    "REVIEW_ONLY_PATHWAY": "Your results meet a published route that UniKL admissions must review; it is not an automatic eligibility decision.",
    "ACADEMIC_NOT_MET": "No pathway's academic requirements are met.",
    "PROFILE_INCOMPLETE": "The results profile is incomplete; missing results could change the outcome.",
    "MISSING_GRADE": "A needed subject has no grade.",
    "INVALID_INFORMATION": "An invalid grade or unrecognised subject could change the outcome; please correct it.",
    "REVIEW_HISTORICAL_SUBJECT": "A historical subject (e.g. Applied Science) is not evaluated automatically and needs review.",
    "REVIEW_UNMAPPED_REFERENCE": "A subject named in the published requirements (e.g. General Science) is not yet mapped and needs review.",
}


class EligibilityEvaluationError(TypeError):
    """A caller passed a forged or foreign PreparedStudent."""


_SEAL = object()


class PreparedStudent:
    """Validated, catalogue-normalised student results. Create only with prepare_student()."""
    __slots__ = ("status", "errors", "qualification", "exam_year", "profile_complete", "grades", "excluded",
                 "unresolved", "historical", "entered", "issues", "catalogue_version", "_seal")

    def __init__(self, seal: Any, **fields: Any):
        if seal is not _SEAL:
            raise EligibilityEvaluationError("PreparedStudent can only be created by prepare_student()")
        for name in self.__slots__[:-1]:
            object.__setattr__(self, name, fields.get(name))
        object.__setattr__(self, "_seal", seal)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("PreparedStudent is immutable")


class _Holding(NamedTuple):
    key: str            # subject ID, "?NNN" (unrecognised entry) or "~ID#NNN" (historical entry)
    grade: str
    rank: int
    kind: str           # "subject" | "unresolved" | "historical"
    ref: Optional[str]  # subject ID or historical subject ID
    category: str       # "" (confirmed) or an uncertainty category


class _Group(NamedTuple):
    id: str
    label: Optional[str]
    subjects: Optional[FrozenSet[str]]   # None = wildcard
    min_grade: str
    min_rank: int
    count: int
    exclusive: bool
    candidates: FrozenSet[str]           # unmapped-reference candidates (review only)
    historical: FrozenSet[str]           # historical references (review only)
    policy: bool


class _Ctx(NamedTuple):
    review: bool
    unheld: FrozenSet[str]


def _plain(value: Any) -> Any:
    """Original input values for the output (JSON-safe)."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value if not isinstance(value, str) else value[:200]
    return repr(value)[:200]


def _reason(code: str, **refs: Any) -> Dict[str, Any]:
    reason = {"code": code, "message": MESSAGES[code]}
    if refs:
        reason["refs"] = {k: v for k, v in sorted(refs.items())}
    return reason


# ------------------------------------------------------------------------------------------------- student input
def _student(status: str, errors: Sequence[str] = (), **fields: Any) -> PreparedStudent:
    defaults = dict(qualification=None, exam_year=None, profile_complete=None, grades=MappingProxyType({}),
                    excluded=MappingProxyType({}), unresolved=(), historical=(), entered=frozenset(), issues=(),
                    catalogue_version=sc.load_catalogue().version)
    defaults.update(fields)
    return PreparedStudent(_SEAL, status=status, errors=tuple(errors), **defaults)


def prepare_student(raw: Any) -> PreparedStudent:
    """Validate and normalise raw student input with the subject catalogue. Never raises for bad input."""
    catalogue = sc.load_catalogue()
    if not isinstance(raw, dict):
        return _student(STUDENT_INVALID_INPUT, ["student input must be an object"])
    errors = [f"unknown field {name!r}" for name in sorted(map(str, raw)) if name not in STUDENT_FIELDS]
    qualification = raw.get("qualification")
    if qualification is not None and (not isinstance(qualification, str) or (
            qualification != SUPPORTED_QUALIFICATION and qualification not in KNOWN_OTHER_QUALIFICATIONS
            and qualification.strip())):
        errors.append("qualification must be SPM or a known qualification")
    year = raw.get("exam_year")
    if year is not None and (type(year) is not int or not 1950 <= year <= 2100):
        errors.append("exam_year must be a four-digit year")
    if "profile_complete" in raw and type(raw["profile_complete"]) is not bool:
        errors.append("profile_complete must be true or false")
    results = raw.get("results")
    if "results" in raw and (not isinstance(results, list) or len(results) > MAX_RESULT_ENTRIES):
        errors.append(f"results must be a list of at most {MAX_RESULT_ENTRIES} entries")
    if errors:
        return _student(STUDENT_INVALID_INPUT, errors)

    if qualification is None or not qualification.strip():
        return _student(STUDENT_MISSING_QUALIFICATION, ["qualification is missing"])
    if qualification != SUPPORTED_QUALIFICATION:
        return _student(STUDENT_UNSUPPORTED_QUALIFICATION, qualification=qualification)
    if year is None:
        return _student(STUDENT_MISSING_QUALIFICATION, ["exam_year is missing"], qualification=qualification)
    if year < SUPPORTED_FROM_EXAM_YEAR:
        return _student(STUDENT_UNSUPPORTED_EXAM_YEAR, qualification=qualification, exam_year=year)
    if "results" not in raw or "profile_complete" not in raw:
        return _student(STUDENT_INVALID_INPUT, ["results and profile_complete are required for SPM"],
                        qualification=qualification, exam_year=year)

    resolved = catalogue.resolve_results(results, exam_year=year)
    statuses: Dict[str, List[str]] = {}
    for entry in results:
        if isinstance(entry, dict):
            match = catalogue.match_subject(entry.get("subject"), year)
            if match.status == sc.MATCHED:
                statuses.setdefault(match.subject_id, []).append(catalogue.grade_status(entry.get("grade")))
    excluded = {}
    for subject_id in resolved.excluded_subjects:
        kinds = set(statuses.get(subject_id, ()))
        if kinds == {sc.GRADE_ABSENT}:
            excluded[subject_id] = "absent"           # did not sit: a confirmed non-result, never unknown
        elif kinds & {sc.GRADE_INVALID, sc.GRADE_CEFR} or sc.GRADE_ABSENT in kinds:
            excluded[subject_id] = CAT_INVALID
        else:
            excluded[subject_id] = CAT_MISSING
    unresolved, historical = [], []
    for issue in resolved.issues:
        status = catalogue.grade_status(issue.original_grade)
        if status == sc.GRADE_ABSENT:
            continue                                  # an absent result can never help
        grade = catalogue.normalize_grade(issue.original_grade) or catalogue.grades[0]
        if issue.issue in _UNRECOGNISED:
            category = CAT_MISSING if issue.issue == sc.MISSING_SUBJECT else CAT_INVALID
            unresolved.append((issue.index, grade, category, issue.issue))
        elif issue.issue == sc.HISTORICAL_SUBJECT:
            historical.append((issue.index, issue.historical_id, grade))
    issues = tuple({"index": i.index, "code": i.issue, "subject_id": i.subject_id, "historical_id": i.historical_id,
                    "original_subject": _plain(i.original_subject), "original_grade": _plain(i.original_grade),
                    "suggestions": list(i.suggestions)} for i in resolved.issues)
    return _student(STUDENT_SUPPORTED, qualification=qualification, exam_year=year,
                    profile_complete=raw["profile_complete"], grades=MappingProxyType(dict(resolved.grades)),
                    excluded=MappingProxyType(excluded), unresolved=tuple(unresolved), historical=tuple(historical),
                    entered=frozenset(resolved.grades) | frozenset(excluded), issues=issues)


# ------------------------------------------------------------------------------------------------- rule compilation
def _compile_group(raw: Dict[str, Any], catalogue: sc.SubjectCatalogue, policy: bool = False) -> _Group:
    subjects = None if raw["subjects"] == [es.WILDCARD] else frozenset(raw["subjects"])
    candidates, historical = set(), set()
    for reference in raw.get("published_references", []):
        if reference["status"] == es.REFERENCE_HISTORICAL:
            historical.add(reference["historical_subject_id"])
        else:
            candidates.update(reference.get("candidate_subject_ids", []))
    return _Group(raw["id"], raw.get("label"), subjects, raw["min_grade"], catalogue.grade_rank(raw["min_grade"]),
                  raw["count"], raw["exclusive"], frozenset(candidates), frozenset(historical), policy)


def _member(holding: _Holding, group: _Group, ctx: _Ctx) -> bool:
    if group.subjects is None:
        return True
    if holding.kind == "subject":
        return holding.ref in group.subjects or (ctx.review and holding.ref in group.candidates)
    if holding.kind == "unresolved":                  # could be any subject the student has not otherwise entered
        return bool(group.subjects & ctx.unheld) or (ctx.review and bool(group.candidates & ctx.unheld))
    return holding.ref in group.historical            # historical entries only where the requirement names them


def _qualifies(holding: _Holding, group: _Group, ctx: _Ctx) -> bool:
    return holding.rank <= group.min_rank and _member(holding, group, ctx)


def _allocate(groups: Sequence[_Group], holdings: Sequence[_Holding], ctx: _Ctx) -> Tuple[bool, Dict[int, int], List[Tuple[str, int]]]:
    """Exact maximum bipartite matching (Kuhn's augmenting paths) of exclusive slots to distinct holdings.
    Holdings are pre-sorted by key, slots follow group order, so the result is deterministic and the existence of a
    full allocation is independent of every ordering. O(slots x edges); slots <= 8 groups x 20."""
    slots = [(group_index, slot) for group_index, group in enumerate(groups) for slot in range(group.count)]
    options = [[h for h, holding in enumerate(holdings) if _qualifies(holding, groups[g], ctx)] for g, _ in slots]
    owner: Dict[int, int] = {}

    def augment(slot_index: int, seen: set) -> bool:
        for h in options[slot_index]:                 # a free subject first (keeps explanations intuitive) ...
            if h not in owner and h not in seen:
                seen.add(h)
                owner[h] = slot_index
                return True
        for h in options[slot_index]:                 # ... then an augmenting path through occupied subjects
            if h in seen:
                continue
            seen.add(h)
            if augment(owner[h], seen):
                owner[h] = slot_index
                return True
        return False

    # most constrained slots first (explanations only; the matching is exact in any order)
    order = sorted(range(len(slots)), key=lambda s: (len(options[s]), slots[s]))

    filled = sum(1 for s in order if augment(s, set()))
    assignment = {slot: holding for holding, slot in owner.items()}
    return filled == len(slots), assignment, slots


class _Pathway:
    def __init__(self, raw: Dict[str, Any], policy_groups: List[_Group], catalogue: sc.SubjectCatalogue):
        self.raw = raw
        self.id = raw["id"]
        self.catalogue = catalogue
        self.credit_rank = catalogue.grade_rank(catalogue.credit_minimum)
        self.policy_groups = policy_groups
        self.items: List[Tuple[str, Any]] = []
        for item in raw["requirements"]:
            if "any_of" in item:
                self.items.append(("any_of", (item["id"], item.get("label"),
                                              [[_compile_group(g, catalogue) for g in alt] for alt in item["any_of"]])))
            else:
                self.items.append(("group", _compile_group(item, catalogue)))
        self.combinations = list(itertools.product(*[range(len(v[2])) for k, v in self.items if k == "any_of"]))
        self.has_candidates = any(g.candidates or g.historical for g in self._all_groups())

    def _all_groups(self) -> List[_Group]:
        groups = list(self.policy_groups)
        for kind, value in self.items:
            groups += [value] if kind == "group" else [g for alt in value[2] for g in alt]
        return groups

    def _groups_for(self, combination: Tuple[int, ...]) -> List[Tuple[Optional[str], _Group]]:
        """(any-of id or None, group) for the chosen alternatives, policy groups first."""
        chosen = iter(combination)
        groups: List[Tuple[Optional[str], _Group]] = [(None, g) for g in self.policy_groups]
        for kind, value in self.items:
            if kind == "group":
                groups.append((None, value))
            else:
                groups += [(value[0], g) for g in value[2][next(chosen)]]
        return groups

    def check(self, holdings: Sequence[_Holding], ctx: _Ctx, detail: bool = False):
        """(satisfied, detail of the chosen combination). Satisfied if ANY combination of alternatives is."""
        best = None
        for combination in self.combinations:
            result = self._check_combination(combination, holdings, ctx, detail)
            if result[0]:
                return True, result[1]
            if detail:
                score = sum(1 for item in result[1]["requirements"] if item["met"])
                if best is None or score > best[0]:
                    best = (score, result[1])
        return False, best[1] if best else None

    def _check_combination(self, combination, holdings, ctx, detail):
        ok = True
        credits = [h for h in holdings if h.rank <= self.credit_rank]
        info: Dict[str, Any] = {}
        if "min_credits" in self.raw:
            met = len(credits) >= self.raw["min_credits"]
            ok &= met
            info["min_credits"] = {"required": self.raw["min_credits"], "achieved": len(credits), "met": met}
        grade_counts = []
        for entry in self.raw.get("min_at_grade", []):
            rank = self.catalogue.grade_rank(entry["min_grade"])
            achieved = sum(1 for h in holdings if h.rank <= rank)
            grade_counts.append({"min_grade": entry["min_grade"], "required": entry["count"], "achieved": achieved,
                                 "met": achieved >= entry["count"]})
            ok &= achieved >= entry["count"]
        if grade_counts:
            info["min_at_grade"] = grade_counts
        groups = self._groups_for(combination)
        group_results: Dict[str, Dict[str, Any]] = {}
        for _, group in groups:
            if not group.exclusive:
                qualifying = sorted((h for h in holdings if _qualifies(h, group, ctx)), key=lambda h: (h.rank, h.key))
                met = len(qualifying) >= group.count
                ok &= met
                group_results[group.id] = {"met": met, "used": qualifying[:group.count] if met else qualifying}
        exclusive = [g for _, g in groups if g.exclusive]
        complete, assignment, slots = _allocate(exclusive, holdings, ctx)
        ok &= complete
        for index, group in enumerate(exclusive):
            used = [holdings[assignment[s]] for s, (g, _) in enumerate(slots) if g == index and s in assignment]
            group_results[group.id] = {"met": len(used) == group.count, "used": used}
        if not detail:
            return ok, None
        return ok, self._detail(combination, groups, group_results, info)

    def _detail(self, combination, groups, group_results, info):
        def describe(group: _Group) -> Dict[str, Any]:
            result = group_results[group.id]
            return {"id": group.id, "label": group.label, "exclusive": group.exclusive, "min_grade": group.min_grade,
                    "count": group.count, "met": result["met"],
                    "subjects": [{"subject_id": h.ref if h.kind == "subject" else None, "grade": h.grade}
                                 for h in result["used"]]}
        chosen = iter(combination)
        requirements = []
        for kind, value in self.items:
            if kind == "group":
                requirements.append(dict(describe(value), type="group"))
            else:
                alternative = next(chosen)
                parts = [describe(g) for g in value[2][alternative]]
                requirements.append({"id": value[0], "label": value[1], "type": "any_of", "alternative": alternative,
                                     "met": all(p["met"] for p in parts), "groups": parts})
        allocation = [{"group_id": g.id, "subject_id": h["subject_id"], "grade": h["grade"]}
                      for _, g in groups if g.exclusive for h in describe(g)["subjects"]]
        return {**info, "requirements": requirements, "allocation": allocation,
                "general_policy": [describe(g) for g in self.policy_groups]}


# ------------------------------------------------------------------------------------------------- scenarios
class _Profiles(NamedTuple):
    confirmed: Tuple[_Holding, ...]
    extras: Dict[str, Tuple[_Holding, ...]]
    unheld: FrozenSet[str]
    review_present: bool


def _profiles(student: PreparedStudent, catalogue: sc.SubjectCatalogue) -> _Profiles:
    top = catalogue.grades[0]
    rank = catalogue.grade_rank
    confirmed = tuple(_Holding(sid, g, rank(g), "subject", sid, "") for sid, g in student.grades.items())
    unheld = frozenset(catalogue.subjects) - student.entered
    extras: Dict[str, List[_Holding]] = {CAT_MISSING: [], CAT_INVALID: [], CAT_REVIEW: []}
    for sid, category in student.excluded.items():
        if category in (CAT_MISSING, CAT_INVALID):
            extras[category].append(_Holding(sid, top, rank(top), "subject", sid, category))
    if not student.profile_complete:
        extras[CAT_MISSING] += [_Holding(sid, top, rank(top), "subject", sid, CAT_MISSING) for sid in unheld]
    for index, grade, category, _code in student.unresolved:
        extras[category].append(_Holding(f"?{index:03d}", grade, rank(grade), "unresolved", None, category))
    for index, historical_id, grade in student.historical:
        extras[CAT_REVIEW].append(_Holding(f"~{historical_id}#{index:03d}", grade, rank(grade), "historical",
                                           historical_id, CAT_REVIEW))
    return _Profiles(tuple(sorted(confirmed, key=lambda h: h.key)),
                     {k: tuple(v) for k, v in extras.items()}, unheld, bool(student.historical))


def _assess(pathway: "_Pathway", profiles: _Profiles) -> Tuple[str, List[str], Dict[str, Any]]:
    """(academic outcome, uncertainty categories that could change it, detail on the confirmed profile)."""
    base_ctx = _Ctx(False, profiles.unheld)
    satisfied, detail = pathway.check(profiles.confirmed, base_ctx, detail=True)
    if satisfied:
        return MET, [], detail
    present = [c for c in _CATEGORY_ORDER if profiles.extras[c] or (c == CAT_REVIEW and pathway.has_candidates)]

    def possible(categories) -> bool:
        holdings = list(profiles.confirmed)
        for category in categories:
            holdings += profiles.extras[category]
        holdings.sort(key=lambda h: h.key)
        return pathway.check(holdings, _Ctx(CAT_REVIEW in categories, profiles.unheld))[0]

    if not present or not possible(present):
        return NOT_MET, [], detail
    could = [c for c in present if possible([c])]
    outcome = _CATEGORY_OUTCOME[(could or present)[0]]
    return outcome, could or present, detail


# ------------------------------------------------------------------------------------------------- evaluation
def evaluate_programme(eligibility: Any, student: Any) -> Dict[str, Any]:
    """Evaluate one programme for one student. Deterministic; never raises for bad data (forged students excepted)."""
    catalogue = sc.load_catalogue()
    if isinstance(student, PreparedStudent):
        try:
            sealed = object.__getattribute__(student, "_seal") is _SEAL
        except AttributeError:
            sealed = False
        if not sealed or student.catalogue_version != catalogue.version:
            raise EligibilityEvaluationError("a PreparedStudent must come from prepare_student()")
    else:
        student = prepare_student(student)

    try:
        policy = es.load_general_policy()
    except es.EligibilitySchemaError:
        policy = None

    rules: Dict[str, Any] = {"rule_state": es.RULES_UNVERIFIED, "rule_state_reason": None, "schema_version": None,
                             "revision": None, "verification_status": None, "applicability_status": None,
                             "intakes": [], "validation_errors": []}
    valid_rules = False
    if policy is None:
        rules["rule_state_reason"] = "policy_unavailable"
    elif eligibility is None:
        rules["rule_state_reason"] = "missing"
    else:
        errors = es.validate_eligibility(eligibility)
        if errors:
            rules.update(rule_state_reason="invalid", validation_errors=errors[:20])
        else:
            valid_rules = True
            state = es.rule_state(eligibility)
            rules.update(rule_state=state.state, rule_state_reason=state.reason,
                         schema_version=eligibility["schema_version"], revision=eligibility["revision"],
                         verification_status=eligibility["verification"]["status"],
                         applicability_status=eligibility["applicability"]["status"],
                         intakes=sorted(eligibility["applicability"].get("intakes", [])))

    student_part = {"status": student.status, "errors": list(student.errors), "qualification": student.qualification,
                    "exam_year": student.exam_year, "profile_complete": student.profile_complete,
                    "credit_count": sum(1 for g in student.grades.values() if catalogue.is_credit(g)),
                    "credit_subjects": sorted(s for s, g in student.grades.items() if catalogue.is_credit(g)),
                    "issues": [dict(i) for i in student.issues]}
    result: Dict[str, Any] = {
        "evaluator_version": EVALUATOR_VERSION, "outcome": None, "positive_claim": None, "conditional": False,
        "academic_outcome": NOT_EVALUATED, "selected_pathway": None, "reasons": [], "student": student_part,
        "rules": rules,
        "general_policy": {"id": policy["policy_id"] if policy else None,
                           "version": policy["policy_version"] if policy else None, "outcome": NOT_EVALUATED},
        "pathways": [], "conditions": [], "bridging": None, "other_routes": [], "uncertainty": []}
    if valid_rules:
        result["other_routes"] = [{"id": r["id"], "qualification": r["qualification"], "text": r["text"]}
                                  for r in eligibility.get("other_routes", [])]

    evaluable = valid_rules and student.status == STUDENT_SUPPORTED and eligibility["pathways"]
    if evaluable:
        _evaluate_academic(eligibility, student, policy, catalogue, result)
    _decide(result, student, valid_rules, eligibility if valid_rules else None)
    return result


def _evaluate_academic(eligibility, student, policy, catalogue, result) -> None:
    policy_groups = [_compile_group(g, catalogue, policy=True) for g in policy["requirements"]]
    profiles = _profiles(student, catalogue)
    policy_only = _Pathway({"id": "GENERAL_POLICY", "requirements": []}, policy_groups, catalogue)
    policy_outcome, _cats, policy_detail = _assess(policy_only, profiles)
    result["general_policy"].update(outcome=policy_outcome, requirements=policy_detail["general_policy"])

    assessed = []
    for raw in eligibility["pathways"]:
        pathway = _Pathway(raw, policy_groups, catalogue)
        outcome, categories, detail = _assess(pathway, profiles)
        conditions = [{"id": c["id"], "kind": c["kind"], "text": c["text"]} for c in raw["conditions"]]
        bridging = {"text": raw["bridging"]["text"]} if "bridging" in raw else None
        review_only = raw.get("review_only") is True
        if outcome == MET and (conditions or bridging):
            outcome = MET_CONDITIONAL
        if review_only and outcome in (MET, MET_CONDITIONAL):
            outcome, categories = REVIEW, ["review_only"]           # never an eligibility claim
        unmet = [i["id"] for i in detail["requirements"] if not i["met"]]
        unmet = [g["id"] for g in detail["general_policy"] if not g["met"]] + unmet
        if "min_credits" in detail and not detail["min_credits"]["met"]:
            unmet.append("min_credits")
        unmet += [f"min_at_grade:{g['min_grade']}" for g in detail.get("min_at_grade", []) if not g["met"]]
        assessed.append({"id": raw["id"], "label": raw["label"], "outcome": outcome, "uncertainty": categories,
                         "review_only": review_only,
                         "unmet": unmet if outcome not in (MET, MET_CONDITIONAL) else [],
                         "conditions": conditions, "bridging": bridging, **detail})
    result["pathways"] = sorted(assessed, key=lambda p: p["id"])
    # best: outcome precedence, then no bridging, then fewer conditions, then pathway ID (never declaration order)
    best = min(assessed, key=lambda p: (ACADEMIC_PRECEDENCE.index(p["outcome"]), p["bridging"] is not None,
                                        len(p["conditions"]), p["id"]))
    result["academic_outcome"] = best["outcome"]
    result["selected_pathway"] = best["id"]
    result["uncertainty"] = best["uncertainty"]
    if best["outcome"] in (MET, MET_CONDITIONAL):
        result["conditions"] = best["conditions"]
        result["bridging"] = best["bridging"]


def _decide(result: Dict[str, Any], student: PreparedStudent, valid_rules: bool, eligibility) -> None:
    rules, reasons = result["rules"], result["reasons"]
    state = rules["rule_state"]
    # 1. student scope (applies to every programme alike)
    if student.status == STUDENT_INVALID_INPUT:
        result["outcome"] = INVALID_STUDENT_INFORMATION
        reasons.append(_reason("STUDENT_INPUT_INVALID"))
    elif student.status == STUDENT_MISSING_QUALIFICATION:
        result["outcome"] = INSUFFICIENT_STUDENT_INFORMATION
        reasons.append(_reason("QUALIFICATION_INFORMATION_MISSING"))
    elif student.status == STUDENT_UNSUPPORTED_QUALIFICATION:
        result["outcome"] = QUALIFICATION_UNSUPPORTED
        reasons.append(_reason("QUALIFICATION_UNSUPPORTED", qualification=student.qualification))
    elif student.status == STUDENT_UNSUPPORTED_EXAM_YEAR:
        result["outcome"] = QUALIFICATION_UNSUPPORTED
        reasons.append(_reason("EXAM_YEAR_UNSUPPORTED", exam_year=student.exam_year))
    # 2. rule states (never a positive claim)
    elif not valid_rules:
        result["outcome"] = REQUIREMENTS_UNVERIFIED
        code = {"policy_unavailable": "GENERAL_POLICY_UNAVAILABLE", "missing": "RULES_MISSING"}.get(
            rules["rule_state_reason"], "RULES_INVALID")
        reasons.append(_reason(code))
    elif state == es.RULES_CONFLICT:
        result["outcome"] = REQUIREMENTS_CONFLICT
        reasons.append(_reason("RULES_CONFLICT"))
    elif state == es.RULES_UNVERIFIED:
        result["outcome"] = REQUIREMENTS_UNVERIFIED
        reasons.append(_reason("RULES_UNVERIFIED"))
    elif state == es.RULES_INCOMPLETE:
        result["outcome"] = REQUIREMENTS_INCOMPLETE
        reasons.append(_reason("RULES_INCOMPLETE", unresolved=sorted(u["id"] for u in eligibility.get("unresolved", []))))
    elif state == es.RULES_NO_SPM_PATHWAY:
        result["outcome"] = PATHWAY_UNSUPPORTED
        reasons.append(_reason("NO_SPM_PATHWAY"))
    # 3. academic outcome under VERIFIED or PROVISIONAL rules
    else:
        academic = result["academic_outcome"]
        if academic in (MET, MET_CONDITIONAL):
            result["positive_claim"] = "verified" if state == es.RULES_VERIFIED else "provisional"
            result["conditional"] = academic == MET_CONDITIONAL
            result["outcome"] = (CONDITIONAL_ACADEMIC_MATCH if result["conditional"] else
                                 VERIFIED_ACADEMIC_MATCH if state == es.RULES_VERIFIED else PROVISIONAL_ACADEMIC_MATCH)
        else:
            result["outcome"] = {INVALID: INVALID_STUDENT_INFORMATION, INSUFFICIENT: INSUFFICIENT_STUDENT_INFORMATION,
                                 REVIEW: REVIEW_REQUIRED, NOT_MET: ACADEMIC_REQUIREMENTS_NOT_MET}[academic]

    # explanatory reasons from the academic evaluation (whenever it ran)
    academic = result["academic_outcome"]
    policy_outcome = result["general_policy"]["outcome"]
    if policy_outcome == NOT_MET:
        reasons.append(_reason("GENERAL_POLICY_NOT_MET"))
    elif policy_outcome in (INVALID, INSUFFICIENT, REVIEW):
        reasons.append(_reason("GENERAL_POLICY_UNCERTAIN"))
    if academic in (MET, MET_CONDITIONAL):
        reasons.append(_reason("ACADEMIC_MET", pathway=result["selected_pathway"]))
        if result["conditions"]:
            reasons.append(_reason("CONDITIONS_APPLY", conditions=[c["id"] for c in result["conditions"]]))
        if result["bridging"]:
            reasons.append(_reason("BRIDGING_REQUIRED"))
    elif academic == NOT_MET:
        reasons.append(_reason("ACADEMIC_NOT_MET"))
    elif academic != NOT_EVALUATED:
        for category in result["uncertainty"]:
            if category == "review_only":
                reasons.append(_reason("REVIEW_ONLY_PATHWAY", pathway=result["selected_pathway"]))
            elif category == CAT_MISSING:
                reasons.append(_reason("MISSING_GRADE" if student.profile_complete else "PROFILE_INCOMPLETE"))
            elif category == CAT_INVALID:
                reasons.append(_reason("INVALID_INFORMATION"))
            else:
                reasons.append(_reason("REVIEW_HISTORICAL_SUBJECT" if student.historical else "REVIEW_UNMAPPED_REFERENCE"))
    if result["positive_claim"] == "provisional":
        reasons.append(_reason("RULES_PROVISIONAL"))
    if academic != NOT_EVALUATED and rules["applicability_status"] != "confirmed":
        reasons.append(_reason("INTAKE_UNCONFIRMED"))


def evaluate_programmes(eligibilities: Dict[str, Any], student: Any) -> Dict[str, Dict[str, Any]]:
    """Evaluate several programmes for one student (results prepared once). Keys sorted; no ranking."""
    prepared = student if isinstance(student, PreparedStudent) else prepare_student(student)
    return {key: evaluate_programme(eligibilities[key], prepared) for key in sorted(eligibilities)}
