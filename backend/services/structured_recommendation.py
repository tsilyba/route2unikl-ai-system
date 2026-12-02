# backend/services/structured_recommendation.py
"""
Controlled structured recommendation path (Milestone M4-3D3D). INACTIVE BY CONSTRUCTION.

No route, request handler or live service calls this module: the live endpoint (/api/assessment/recommend) still uses
services/recommendation_service.py unchanged. It becomes reachable only through a separately approved cut-over, after
reviewed programme rules exist in Firestore (M4-3D4A/B/C). There is therefore no feature flag a request could set.

One recommendation request:
  1. Student results -> eligibility_evaluator.prepare_student (ONCE per request; the only way to build a profile).
  2. Programmes -> the repository with include_eligibility=True (Firestore, via the repository only), or injected
     programme dicts in the repository's output format (tests). No JSON catalogue, no legacy-criteria fallback.
  3. Each active programme -> eligibility_evaluator.evaluate_programme (rules re-validated every time; the shared
     BM + Sejarah policy always applied). Nothing here re-implements subject matching, grade order or eligibility.
  4. Intake: the intended intake is matched EXACTLY against the programme's `application_intakes` (availability) and
     the rule's `applicability.intakes` (confirmed coverage or a documented provisional baseline). Tokens are the
     repository's opaque intake identifiers, never derived from registration dates or months.
  5. Gate: only VERIFIED/PROVISIONAL academic matches offered for, and applicable to, the intake are ranked as
     recommendations; CONDITIONAL matches are a separate list; academic matches whose availability is unconfirmed or
     whose rule applicability needs review are listed separately; everything else is excluded with its reason.
  6. Assessment evidence (E4): only a server-validated assessment is trusted. Stored, browser-scored answers are
     self-reported (and the current ones are demo records): reported, never used for the suitability score.
  7. Suitability index S = 0.35 x academic + 0.35 x interest + 0.30 x assessment over the AVAILABLE components only
     (no defaults, no floor or ceiling, no bonus, no weight redistribution); partial bases are labelled with their
     maximum (70, 65 or 35) and never shown as a complete percentage. At most three recommendations.
No AI or RAG decides eligibility. Nothing here writes anywhere.
"""
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from services import eligibility_evaluator as ev
from services import program_repository as repo
from services import recommendation_service as legacy
from services import subject_catalogue as sc

CONTRACT_VERSION = 2
MAX_RECOMMENDATIONS = legacy.MAX_RECOMMENDATIONS
MAX_INTERESTS = 20
_INTAKE_RE = re.compile(repo.APPLICATION_INTAKE_PATTERN)

# Student readiness (E3)
READY = "ready"
CORRECTION_REQUIRED = "correction_required"
PROFILE_INCOMPLETE = "profile_incomplete"
QUALIFICATION_UNSUPPORTED = "qualification_unsupported"
QUALIFICATION_INFORMATION_MISSING = "qualification_information_missing"
INVALID_STUDENT_INPUT = "invalid_student_input"
# Issues that record a confirmed fact rather than something to correct (a confirmed absence is not an unfinished field;
# an identical duplicate counts once). Conflicting duplicate grades DO require correction.
INFORMATIONAL_ISSUES = (sc.DUPLICATE_SUBJECT, sc.ABSENT_RESULT)

# Recommendation status of the whole response
FINAL = "final"                  # ready profile AND a valid intended intake
PRELIMINARY = "preliminary"      # confirmed evidence, but the profile needs completion/correction or no intake chosen
NOT_AVAILABLE = "not_available"  # no academic evaluation (invalid input or intake, missing or unsupported qualification)

# Intended intake
INTAKE_SELECTED = "selected"
INTAKE_NOT_SELECTED = "not_selected"
INTAKE_INVALID = "invalid"
# Programme availability (programme `application_intakes`)
OFFERED = "offered"
NOT_OFFERED = "not_offered"
AVAILABILITY_UNCONFIRMED = "unconfirmed"     # the programme record lists no application intakes
AVAILABILITY_NOT_CHECKED = "not_checked"     # no intake selected (preliminary browsing)
# Rule applicability to the intended intake (eligibility `applicability`)
APPLICABILITY_CONFIRMED = "confirmed_for_intake"           # confirmed applicability listing the intake
APPLICABILITY_PROVISIONAL_BASELINE = "provisional_baseline"  # unconfirmed, but a documented baseline lists the intake
APPLICABILITY_OTHER_INTAKE = "covers_other_intake"         # confirmed only for other intakes
APPLICABILITY_BASELINE_OTHER_INTAKE = "baseline_other_intake"  # baseline documented only for other intakes
APPLICABILITY_BASELINE_UNDOCUMENTED = "baseline_not_documented"  # unconfirmed and no intake documented at all
APPLICABILITY_CONFLICT = "applicability_conflict"          # rules confirmed for the intake, programme not offered for it
APPLICABILITY_NOT_SELECTED = "intake_not_selected"
APPLICABILITY_REVIEW = (APPLICABILITY_OTHER_INTAKE, APPLICABILITY_BASELINE_OTHER_INTAKE,
                        APPLICABILITY_BASELINE_UNDOCUMENTED)

# Assessment evidence (E4)
ASSESSMENT_SERVER_VALIDATED = "server_validated"   # trusted; the only state that contributes to the score
ASSESSMENT_SELF_REPORTED = "self_reported"         # browser-scored stored answers
ASSESSMENT_DEMO = "demo"                           # stored answers marked as a demo (all current records)
ASSESSMENT_NOT_ATTEMPTED = "not_attempted"
ASSESSMENT_INCOMPLETE = "incomplete"
ASSESSMENT_UNAVAILABLE = "unavailable"
ASSESSMENT_INVALID = "invalid"
ASSESSMENT_RECORD_UNAVAILABLE = object()  # pass when the stored record could not be read (never "no assessment")
# The fields the Firestore rules allow on ai_assessments/{uid} (firestore.rules isValidAssessment)
ASSESSMENT_FIELDS = ("userId", "userRole", "academicSnapshot", "answers", "scoresByPathway", "completedAt", "isDemoMode")
MAX_ASSESSMENT_ANSWERS = 20

# Suitability index (weighted index; not an admission probability or a validated aptitude measurement)
WEIGHTS = (("academic", 0.35), ("interest", 0.35), ("assessment", 0.30))
BASES = {("academic", "interest", "assessment"): ("academic_interest_assessment", 100),
         ("academic", "interest"): ("academic_interest", 70),
         ("academic", "assessment"): ("academic_assessment", 65),
         ("academic",): ("academic_only", 35)}
FORMULA = ("S = 0.35 x academic + 0.35 x interest + 0.30 x assessment, summed over the available components only; "
           "no floor, ceiling, bonus, default or weight redistribution; maximum 100 (all three), 70 (academic + "
           "interest), 65 (academic + assessment) or 35 (academic only)")
INTERPRETATION = ("A weighted suitability index for ordering eligible programmes. It is not a probability of admission "
                  "and not a validated measurement of aptitude. The assessment score is student-wide, not "
                  "programme-specific.")

# Exclusion categories
EXCLUDED_STUDENT = "student_data"
EXCLUDED_PROGRAMME = "programme_data"
EXCLUDED_AVAILABILITY = "availability"
EXCLUDED_OTHER_ROUTES = "other_qualification_routes"
_PROGRAMME_OUTCOMES = (ev.REQUIREMENTS_UNVERIFIED, ev.REQUIREMENTS_INCOMPLETE, ev.REQUIREMENTS_CONFLICT)

NOTICE = ("Guidance only, based on the results you entered, which have not been verified. Provisional recommendations "
          "match published UniKL requirements that are not confirmed for your intake. No recommendation guarantees "
          "admission; confirm the official entry requirements with UniKL.")

MESSAGES = {
    "INTAKE_CONFIRMED": "The requirements are confirmed for your selected intake.",
    "INTAKE_PROVISIONAL_BASELINE": "The published requirements are the documented provisional baseline for your selected intake.",
    "INTAKE_NOT_SELECTED": "No intake was selected: preliminary browsing only, not an intake-specific recommendation.",
    "PROGRAMME_NOT_OFFERED_FOR_INTAKE": "The programme is not offered for your selected intake.",
    "APPLICABILITY_CONFLICT": "The requirements are confirmed for your selected intake, but the programme record does not offer it.",
    "AVAILABILITY_UNCONFIRMED": "The programme record does not list its application intakes; availability is unconfirmed.",
    "APPLICABILITY_REVIEW_REQUIRED": "The requirements are not established for your selected intake and need review.",
    "PROGRAMME_ARCHIVED": "The programme is no longer offered.",
    "INTEREST_ALIGNED": "Aligns with your declared interests.",
    "ASSESSMENT_USED": "A server-validated assessment score contributes 30% of the suitability index.",
    "ASSESSMENT_NOT_USED": "No server-validated assessment is available; it is not part of the suitability index.",
}


def _reason(code: str, **refs: Any) -> Dict[str, Any]:
    item = {"code": code, "message": MESSAGES[code]}
    if refs:
        item["refs"] = {k: refs[k] for k in sorted(refs)}
    return item


# ------------------------------------------------------------------------------------------------- E4 assessment
_ASSESSMENT_SEAL = object()


class ServerValidatedAssessment:
    """A server-validated assessment result. INTERNAL: it cannot be built from a stored record or client data, and no
    stored or client field can designate trust. Today it is created only by tests (_server_validated_assessment); in
    future only by a server-side scoring service (authenticated sessions, server-held answer keys, validated answers).
    Like PreparedStudent, the seal is an internal Python correctness guard, not a security boundary."""
    __slots__ = ("uid", "score", "session_id", "_seal")

    def __init__(self, seal: Any, uid: str, score: float, session_id: str):
        if seal is not _ASSESSMENT_SEAL:
            raise TypeError("ServerValidatedAssessment can only be created by the server-side scoring boundary")
        for name, value in (("uid", uid), ("score", score), ("session_id", session_id), ("_seal", seal)):
            object.__setattr__(self, name, value)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("ServerValidatedAssessment is immutable")


def _server_validated_assessment(uid: str, score: float, session_id: str) -> ServerValidatedAssessment:
    """INTERNAL test boundary until the server-side scoring service exists (separately approved milestone)."""
    return ServerValidatedAssessment(_ASSESSMENT_SEAL, uid, score, session_id)


def _evidence(status: str, reason: str, *, trusted: bool = False, score: Optional[float] = None,
              reported_score: Optional[float] = None, provenance: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {"status": status, "trusted": trusted, "score": score, "reported_score": reported_score,
            "reason": reason, "scope": "student_wide", "provenance": provenance}


def assessment_evidence(record: Any, uid: str) -> Dict[str, Any]:
    """Assessment evidence. Only a ServerValidatedAssessment for this student is trusted (`score`). A stored
    ai_assessments record is browser-scored: complete records are `self_reported` or `demo` with a `reported_score`
    that is never used for ranking. Zero is a valid score. Never a caller-supplied number, never a default."""
    if isinstance(record, ServerValidatedAssessment):
        try:
            sealed = object.__getattribute__(record, "_seal") is _ASSESSMENT_SEAL
        except AttributeError:
            sealed = False
        score = record.score if sealed else None
        if not sealed or not isinstance(uid, str) or not uid or record.uid != uid:
            return _evidence(ASSESSMENT_INVALID, "assessment_not_for_this_student")
        if type(score) not in (int, float) or not 0 <= score <= 100:
            return _evidence(ASSESSMENT_INVALID, "score_out_of_range")
        return _evidence(ASSESSMENT_SERVER_VALIDATED, "server_validated_assessment", trusted=True, score=float(score),
                         provenance={"source": "server_scoring", "session_id": record.session_id})
    if record is ASSESSMENT_RECORD_UNAVAILABLE:
        return _evidence(ASSESSMENT_UNAVAILABLE, "assessment_record_unavailable")
    if record is None:
        return _evidence(ASSESSMENT_NOT_ATTEMPTED, "no_assessment_record")
    if not isinstance(record, dict) or any(key not in ASSESSMENT_FIELDS for key in record):
        return _evidence(ASSESSMENT_INVALID, "malformed_assessment_record")
    if not isinstance(uid, str) or not uid or record.get("userId") != uid:
        return _evidence(ASSESSMENT_INVALID, "assessment_not_for_this_student")
    answers = record.get("answers")
    demo = record.get("isDemoMode")
    if not isinstance(answers, list) or len(answers) > MAX_ASSESSMENT_ANSWERS or type(demo) is not bool:
        return _evidence(ASSESSMENT_INVALID, "malformed_answers")
    if not answers:
        return _evidence(ASSESSMENT_INCOMPLETE, "no_answers")
    unanswered = 0
    for answer in answers:
        if not isinstance(answer, dict):
            return _evidence(ASSESSMENT_INVALID, "malformed_answers")
        correct = answer.get("isCorrect")
        if correct is None:
            unanswered += 1
        elif type(correct) is not bool:
            return _evidence(ASSESSMENT_INVALID, "malformed_answers")
    if unanswered or record.get("completedAt") is None:
        return _evidence(ASSESSMENT_INCOMPLETE, "assessment_not_completed")
    correct_count = sum(1 for answer in answers if answer["isCorrect"] is True)
    reported = round(correct_count * 100.0 / len(answers), 2)
    provenance = {"source": "ai_assessments", "answers": len(answers), "correct": correct_count,
                  "scored_by": "browser", "demo_mode": demo}
    return _evidence(ASSESSMENT_DEMO if demo else ASSESSMENT_SELF_REPORTED,
                     "demo_assessment" if demo else "browser_scored_answers",
                     reported_score=reported, provenance=provenance)


# ------------------------------------------------------------------------------------------------- suitability
_TOP_GRADES = ("A+", "A", "A-")


def academic_score(grades: Mapping[str, str]) -> Optional[int]:
    """The existing academic component (recommendation_service), on the catalogue-confirmed grades: mean grade points
    (legacy GRADE_SCALE) + 5 for Mathematics A-/A/A+ + 4 for English A-/A/A+, capped at 100, rounded. Ranking only."""
    if not grades:
        return None
    base = sum(legacy.GRADE_SCALE[g] for g in grades.values()) / len(grades)
    bonus = (5 if grades.get("MATEMATIK") in _TOP_GRADES else 0) + (4 if grades.get("BAHASA_INGGERIS") in _TOP_GRADES else 0)
    return round(min(100, base + bonus))


def interest_score(interests: Sequence[str], programme: Dict[str, Any]) -> Optional[float]:
    """The existing interest-alignment rule, ONLY when interests were declared (its 70-for-no-interests default is
    never used here: missing interests are unavailable, not a score)."""
    if not interests:
        return None
    return legacy.evaluate_interest_match(list(interests), programme)


def _component(value: Any) -> Optional[float]:
    if value is None:
        return None
    if type(value) not in (int, float) or not 0 <= value <= 100:
        raise ValueError("a suitability component must be a number from 0 to 100")
    return float(value)


def suitability(academic: Any, interest: Any, assessment: Any) -> Dict[str, Any]:
    """The suitability index over the available components (see FORMULA). Academic is always required."""
    components = {"academic": _component(academic), "interest": _component(interest),
                  "assessment": _component(assessment)}
    if components["academic"] is None:
        raise ValueError("the academic component is required")
    present = tuple(name for name, _ in WEIGHTS if components[name] is not None)
    basis, maximum = BASES[present]
    value = round(sum(weight * components[name] for name, weight in WEIGHTS if components[name] is not None), 2)
    complete = maximum == 100
    return {"basis": basis, "maximum": maximum, "complete": complete, "value": value,
            "match_percentage": value if complete else None, "partial_score": None if complete else value,
            "components": {name: (round(v, 2) if v is not None else None) for name, v in components.items()}}


def _rank_key(item: Dict[str, Any]) -> Tuple[int, float, str, str]:
    """Verified before provisional (design 5.3), then index descending, then title and programme ID."""
    return (0 if item["claim"] == "verified" else 1, -item["score"]["value"], str(item["title"]).casefold(),
            str(item["program_id"]))


# ------------------------------------------------------------------------------------------------- E3 readiness
def _readiness(student: ev.PreparedStudent) -> Tuple[str, List[str], List[str]]:
    """(readiness, issue codes requiring correction, informational issue codes)."""
    if student.status == ev.STUDENT_INVALID_INPUT:
        return INVALID_STUDENT_INPUT, [], []
    if student.status == ev.STUDENT_MISSING_QUALIFICATION:
        return QUALIFICATION_INFORMATION_MISSING, [], []
    if student.status in (ev.STUDENT_UNSUPPORTED_QUALIFICATION, ev.STUDENT_UNSUPPORTED_EXAM_YEAR):
        return QUALIFICATION_UNSUPPORTED, [], []
    codes = [issue["code"] for issue in student.issues]
    correction = sorted({c for c in codes if c not in INFORMATIONAL_ISSUES})
    informational = sorted({c for c in codes if c in INFORMATIONAL_ISSUES})
    if correction:
        return CORRECTION_REQUIRED, correction, informational
    if not student.profile_complete:
        return PROFILE_INCOMPLETE, correction, informational
    return READY, correction, informational


# ------------------------------------------------------------------------------------------------- intake
def _intended_intake(value: Any) -> Dict[str, Any]:
    if value is None:
        return {"value": None, "status": INTAKE_NOT_SELECTED}
    if isinstance(value, str) and len(value) <= repo.MAX_APPLICATION_INTAKE_LENGTH and _INTAKE_RE.fullmatch(value):
        return {"value": value, "status": INTAKE_SELECTED}
    return {"value": None, "status": INTAKE_INVALID}


def _intake_check(programme: Dict[str, Any], result: Dict[str, Any], intake: Dict[str, Any]) -> Dict[str, Any]:
    offered = programme.get("application_intakes")
    listed = list(offered) if isinstance(offered, list) else []
    rule_intakes = list(result["rules"]["intakes"])
    rule_status = result["rules"]["applicability_status"]
    selected = intake["value"] if intake["status"] == INTAKE_SELECTED else None
    if not listed:
        availability = AVAILABILITY_UNCONFIRMED
    elif selected is None:
        availability = AVAILABILITY_NOT_CHECKED
    else:
        availability = OFFERED if selected in listed else NOT_OFFERED
    if selected is None:
        applicability = APPLICABILITY_NOT_SELECTED
    elif rule_status == "confirmed":
        if selected not in rule_intakes:
            applicability = APPLICABILITY_OTHER_INTAKE
        else:
            applicability = APPLICABILITY_CONFLICT if availability == NOT_OFFERED else APPLICABILITY_CONFIRMED
    elif rule_intakes:
        applicability = APPLICABILITY_PROVISIONAL_BASELINE if selected in rule_intakes else APPLICABILITY_BASELINE_OTHER_INTAKE
    else:
        applicability = APPLICABILITY_BASELINE_UNDOCUMENTED
    return {"intended": selected, "availability": availability, "programme_intakes": listed,
            "rule_applicability_status": rule_status, "rule_intakes": rule_intakes, "applicability": applicability}


# ------------------------------------------------------------------------------------------------- programmes
def load_structured_programs() -> List[Dict[str, Any]]:
    """Active programmes WITH their eligibility objects, from the shared repository (Firestore only; never JSON).
    Raises the same exceptions as the live path when the catalogue cannot be read or is empty."""
    try:
        listing = repo.list_programs(include_archived=False, include_eligibility=True)
    except repo.ProgramRepositoryUnavailable:
        raise legacy.RecommendationDataUnavailable() from None
    programs = [p for p in listing.programs if p.get("status") == repo.STATUS_ACTIVE]
    if not programs:
        raise legacy.ProgramCatalogueEmpty()
    return programs


def _summary(programme: Dict[str, Any]) -> Dict[str, Any]:
    return {key: programme.get(key) for key in ("program_id", "title", "level", "programme_code", "institute")}


def _evaluation_summary(result: Dict[str, Any]) -> Dict[str, Any]:
    selected = next((p for p in result["pathways"] if p["id"] == result["selected_pathway"]), None)
    return {"outcome": result["outcome"], "academic_outcome": result["academic_outcome"],
            "positive_claim": result["positive_claim"], "conditional": result["conditional"],
            "selected_pathway": result["selected_pathway"],
            "unmet": list(selected["unmet"]) if selected else [], "uncertainty": list(result["uncertainty"]),
            "reasons": [r["code"] for r in result["reasons"]], "general_policy_outcome": result["general_policy"]["outcome"]}


def _rules_summary(result: Dict[str, Any]) -> Dict[str, Any]:
    rules = result["rules"]
    return {"rule_state": rules["rule_state"], "rule_state_reason": rules["rule_state_reason"],
            "schema_version": rules["schema_version"], "revision": rules["revision"],
            "verification_status": rules["verification_status"], "applicability_status": rules["applicability_status"],
            "intakes": list(rules["intakes"]), "general_policy_version": result["general_policy"]["version"]}


def _programme_issue(programme: Dict[str, Any], result: Dict[str, Any], issue: str) -> Dict[str, Any]:
    return {"program_id": programme.get("program_id"), "issue": issue, "rule_state": result["rules"]["rule_state"],
            "rule_state_reason": result["rules"]["rule_state_reason"],
            "unresolved": next((r["refs"]["unresolved"] for r in result["reasons"] if r["code"] == "RULES_INCOMPLETE"), []),
            "validation_error_count": len(result["rules"]["validation_errors"]),
            "academic_outcome": result["academic_outcome"]}


# ------------------------------------------------------------------------------------------------- request
def recommend(*, uid: Any, student_input: Any, interests: Any = (), intended_intake: Any = None,
              assessment_record: Any = None, programs: Optional[Sequence[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """One structured recommendation request. `uid` comes from the verified token (never the client);
    `student_input` is raw ({qualification, exam_year, results, profile_complete}); `assessment_record` is the
    student's stored ai_assessments document (None if none, ASSESSMENT_RECORD_UNAVAILABLE if unreadable) or, in future,
    a ServerValidatedAssessment; `programs` are repository-format programme dicts (default: the repository with
    eligibility). Deterministic."""
    request_errors = []
    if not isinstance(uid, str) or not uid.strip():
        request_errors.append("uid_missing")
    if interests is None:
        interests = []
    if (not isinstance(interests, (list, tuple)) or len(interests) > MAX_INTERESTS
            or not all(isinstance(i, str) and i.strip() and len(i) <= 100 for i in interests)):
        request_errors.append("interests_invalid")
        interests = []
    interests = list(interests)
    intake = _intended_intake(intended_intake)
    if intake["status"] == INTAKE_INVALID:
        request_errors.append("intended_intake_invalid")     # must be corrected; never treated as "no intake"

    student = ev.prepare_student(student_input)          # once per request; the only way to build a profile
    readiness, correction, informational = _readiness(student)
    assessment = assessment_evidence(assessment_record, uid)
    response: Dict[str, Any] = {
        "contract_version": CONTRACT_VERSION, "mode": "structured_inactive",
        "student": {"status": student.status, "errors": list(student.errors), "qualification": student.qualification,
                    "exam_year": student.exam_year, "profile_complete": student.profile_complete,
                    "readiness": readiness, "issues": [dict(i) for i in student.issues],
                    "requires_correction": correction, "informational": informational,
                    "credit_count": sum(1 for g in student.grades.values() if sc.load_catalogue().is_credit(g))},
        "request_errors": request_errors, "intended_intake": intake, "recommendation_status": NOT_AVAILABLE,
        "recommendations": [], "conditional_alternatives": [], "availability_unconfirmed": [],
        "applicability_review": [], "excluded": [], "programme_data_issues": [], "assessment": assessment,
        "ranking": {"basis": None, "maximum": None, "formula": FORMULA, "interpretation": INTERPRETATION,
                    "interest_basis": "declared" if interests else "not_declared",
                    "assessment_basis": "server_validated" if assessment["trusted"] else "not_used",
                    "max_recommendations": MAX_RECOMMENDATIONS},
        "notice": NOTICE}
    if request_errors or readiness in (INVALID_STUDENT_INPUT, QUALIFICATION_INFORMATION_MISSING, QUALIFICATION_UNSUPPORTED):
        return response                                  # no academic evaluation; never "not met"

    programmes = list(programs) if programs is not None else load_structured_programs()
    academic = academic_score(student.grades)
    trusted_score = assessment["score"] if assessment["trusted"] else None
    ordinary, conditional = [], []
    for programme in sorted(programmes, key=lambda p: (str(p.get("title")).casefold(), str(p.get("program_id")))):
        if programme.get("status") != repo.STATUS_ACTIVE:
            response["excluded"].append({**_summary(programme), "category": EXCLUDED_AVAILABILITY,
                                         "reasons": [_reason("PROGRAMME_ARCHIVED")], "evaluation": None})
            continue
        result = ev.evaluate_programme(programme.get("eligibility"), student)
        check = _intake_check(programme, result, intake)
        evaluation, rules = _evaluation_summary(result), _rules_summary(result)
        base = {**_summary(programme), "intake": check, "rules": rules, "evaluation": evaluation}
        if result["outcome"] in ev.MATCH_OUTCOMES:
            if check["availability"] == NOT_OFFERED:
                code = "APPLICABILITY_CONFLICT" if check["applicability"] == APPLICABILITY_CONFLICT else \
                    "PROGRAMME_NOT_OFFERED_FOR_INTAKE"
                response["excluded"].append({**base, "category": EXCLUDED_AVAILABILITY,
                                             "reasons": [_reason(code, intake=check["intended"])]})
                if code == "APPLICABILITY_CONFLICT":
                    response["programme_data_issues"].append(_programme_issue(programme, result, "applicability_conflict"))
                continue
            separate = {**base, "conditional": result["conditional"], "conditions": list(result["conditions"]),
                        "bridging": result["bridging"]}
            if check["availability"] == AVAILABILITY_UNCONFIRMED:
                response["availability_unconfirmed"].append({**separate, "reasons": [_reason("AVAILABILITY_UNCONFIRMED")]})
                response["programme_data_issues"].append(_programme_issue(programme, result, "application_intakes_missing"))
                continue
            if check["applicability"] in APPLICABILITY_REVIEW:
                response["applicability_review"].append({**separate, "reasons": [_reason(
                    "APPLICABILITY_REVIEW_REQUIRED", applicability=check["applicability"], covered_intakes=check["rule_intakes"])]})
                response["programme_data_issues"].append(_programme_issue(programme, result, "applicability_review_required"))
                continue
            verified = (result["positive_claim"] == "verified" and check["applicability"] == APPLICABILITY_CONFIRMED
                        and check["availability"] == OFFERED)
            intake_reason = {APPLICABILITY_CONFIRMED: "INTAKE_CONFIRMED",
                             APPLICABILITY_PROVISIONAL_BASELINE: "INTAKE_PROVISIONAL_BASELINE",
                             APPLICABILITY_NOT_SELECTED: "INTAKE_NOT_SELECTED"}[check["applicability"]]
            interest = interest_score(interests, programme)
            item = {**separate, "claim": "verified" if verified else "provisional",
                    "score": suitability(academic, interest, trusted_score),
                    "explanations": _explanations(result, _reason(intake_reason, intake=check["intended"],
                                                                  covered_intakes=check["rule_intakes"]),
                                                  interest, assessment)}
            (conditional if result["conditional"] else ordinary).append(item)
            continue
        if result["outcome"] in _PROGRAMME_OUTCOMES:
            category = EXCLUDED_PROGRAMME
            response["programme_data_issues"].append(_programme_issue(programme, result, "rules_not_usable"))
        elif result["outcome"] == ev.PATHWAY_UNSUPPORTED:
            category = EXCLUDED_OTHER_ROUTES
        else:
            category = EXCLUDED_STUDENT
        response["excluded"].append({**base, "category": category, "reasons": [dict(r) for r in result["reasons"]]})
    ordinary.sort(key=_rank_key)
    conditional.sort(key=_rank_key)
    response["recommendations"] = ordinary[:MAX_RECOMMENDATIONS]
    response["conditional_alternatives"] = conditional[:MAX_RECOMMENDATIONS]
    scored = response["recommendations"] + response["conditional_alternatives"]
    if scored:
        response["ranking"].update(basis=scored[0]["score"]["basis"], maximum=scored[0]["score"]["maximum"])
    response["recommendation_status"] = FINAL if readiness == READY and intake["status"] == INTAKE_SELECTED else PRELIMINARY
    return response


def _explanations(result: Dict[str, Any], intake_reason: Dict[str, Any], interest: Optional[float],
                  assessment: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Factual, code-carrying explanations. No aptitude claim; an untrusted or missing assessment is said to be unused."""
    items = [dict(r) for r in result["reasons"]] + [intake_reason]
    if interest is not None and interest >= 85:
        items.append(_reason("INTEREST_ALIGNED"))
    items.append(_reason("ASSESSMENT_USED") if assessment["trusted"]
                 else _reason("ASSESSMENT_NOT_USED", assessment_status=assessment["status"]))
    return items
