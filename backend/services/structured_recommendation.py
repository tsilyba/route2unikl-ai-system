# backend/services/structured_recommendation.py
"""
Structured recommendation path (M4-3D3D; contract v3 in Student Batch 2, M4-4C; v4 in Student Batch 3). PURE: no
Firestore, network or AI.

The only callers are routes/student_recommendations.py (GET /api/me/recommendations and GET /api/me/preparation-plan),
which are disabled by default (ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS, emulator mode only) and read the caller's own
confirmed academicProfile, canonical interests and server-scored assessment. This is the ONLY recommendation path: the
legacy endpoint (/api/assessment/recommend) is retired (410) since Student Batch 3. From the unrouted legacy module
services/recommendation_service.py only constants and exception types are reused (GRADE_SCALE, MAX_RECOMMENDATIONS,
RecommendationDataUnavailable, ProgramCatalogueEmpty); none of its scores, defaults or criteria.

One recommendation request:
  1. Student results -> eligibility_evaluator.prepare_student (ONCE per request; the only way to build a profile).
  2. Programmes -> the repository with include_eligibility=True (Firestore), or injected programme dicts in the
     repository's output format (tests). No JSON catalogue, no legacy-criteria fallback, no drafts.
  3. Each active programme -> eligibility_evaluator.evaluate_programme (rules re-validated every time; the shared
     BM + Sejarah policy always applied). Nothing here re-implements subject matching, grade order or eligibility.
  4. Intake: the intended intake is matched EXACTLY against the programme's `application_intakes` and the rule's
     `applicability.intakes`. "NOT_YET_LISTED" is preliminary: no availability is claimed or invented.
  5. Gate: only VERIFIED/PROVISIONAL academic matches offered for, and applicable to, the intake are candidates.
     Conditional matches, admissions-review cases, missing information, unestablished requirements and other
     qualification routes are separate lists; nothing unknown is reported as a failed requirement.
  6. Components (0-100 each; None = no evidence, never a default):
       academic   mean grade points (existing scale) of the subjects that met THIS programme's own requirements on
                  the selected pathway (the best results when the pathway names no subject);
       interest   services/interest_mapping (100 / 0 / None);
       assessment the server-scored score in THIS programme's field (field-specific); the overall score is never
                  used to tell programmes apart.
  7. Ranking scope (Batch 2 UAT): when the student selected canonical interests, ONLY the eligible candidates in a
     selected interest category are ranked; every other eligible candidate is listed separately, unranked, in
     `explore_other_programmes` (no related-interest mapping, no partial interest score). Without a selected interest
     every eligible candidate is ranked (interest is then no evidence for any of them).
  8. Ranking (owner decisions 1-10): S = 0.35 x academic + 0.35 x interest + 0.30 x assessment over the components
     available for EVERY candidate in the ranked group (fixed weights; a missing component lowers the stated maximum
     and is never redistributed; scores built from different components are never compared). Because the group is
     the interest-matched programmes, the field-specific assessment is used whenever it covers every selected field
     that has a candidate; it orders programmes of different fields, never programmes within one field (they share
     the field score). Demonstration (synthetic) scores are flagged in the ranking basis and on every score.
     Candidates with equal scores share a rank; a tie is never broken alphabetically. If no component distinguishes
     the candidates, they are recommended equally (ALL_TIED, rank 1) when they fit the limit, otherwise the group is
     returned explicitly UNRANKED. At most three recommendations, never splitting a tie, never padded: fewer when
     fewer candidates match.
  9. Form 4/5 (current school grades): predictive preparation guidance only; never recommendations or eligibility.
"""
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from services import eligibility_evaluator as ev
from services import interest_mapping as im
from services import program_repository as repo
from services import recommendation_service as legacy
from services import subject_catalogue as sc

CONTRACT_VERSION = 4
MAX_RECOMMENDATIONS = legacy.MAX_RECOMMENDATIONS
MAX_INTERESTS = 20
_INTAKE_RE = re.compile(repo.APPLICATION_INTAKE_PATTERN)
INTAKE_NOT_LISTED_TOKEN = "NOT_YET_LISTED"           # academic_profile_service.INTAKE_NOT_LISTED
GRADE_POINTS = legacy.GRADE_SCALE                    # the existing academic scale (A+ 100 ... G 0)
DEFAULT_BEST_RESULTS = 5

# Academic evidence (academic_profile_service; set by the server from the account's student type)
EVIDENCE_SPM = "actual_spm"
EVIDENCE_SCHOOL = "current_school_grades"

# Student readiness (E3)
READY = "ready"
CORRECTION_REQUIRED = "correction_required"
PROFILE_INCOMPLETE = "profile_incomplete"
QUALIFICATION_UNSUPPORTED = "qualification_unsupported"
QUALIFICATION_INFORMATION_MISSING = "qualification_information_missing"
INVALID_STUDENT_INPUT = "invalid_student_input"
INFORMATIONAL_ISSUES = (sc.DUPLICATE_SUBJECT, sc.ABSENT_RESULT)

# Recommendation status of the whole response
FINAL = "final"                  # ready profile AND a listed intended intake
PRELIMINARY = "preliminary"      # confirmed evidence, but the profile needs completion/correction or no listed intake
PREDICTIVE = "predictive_guidance"  # Form 4/5 current school grades: preparation guidance only
NOT_AVAILABLE = "not_available"  # no academic evaluation

# Intended intake
INTAKE_SELECTED = "selected"
INTAKE_NOT_SELECTED = "not_selected"
INTAKE_NOT_LISTED = "not_listed_yet"
INTAKE_INVALID = "invalid"
# Programme availability (programme `application_intakes`)
OFFERED = "offered"
NOT_OFFERED = "not_offered"
AVAILABILITY_UNCONFIRMED = "unconfirmed"
AVAILABILITY_NOT_CHECKED = "not_checked"
# Rule applicability to the intended intake (eligibility `applicability`)
APPLICABILITY_CONFIRMED = "confirmed_for_intake"
APPLICABILITY_PROVISIONAL_BASELINE = "provisional_baseline"
APPLICABILITY_OTHER_INTAKE = "covers_other_intake"
APPLICABILITY_BASELINE_OTHER_INTAKE = "baseline_other_intake"
APPLICABILITY_BASELINE_UNDOCUMENTED = "baseline_not_documented"
APPLICABILITY_CONFLICT = "applicability_conflict"
APPLICABILITY_NOT_SELECTED = "intake_not_selected"
APPLICABILITY_NOT_LISTED = "intake_not_listed_yet"
APPLICABILITY_REVIEW = (APPLICABILITY_OTHER_INTAKE, APPLICABILITY_BASELINE_OTHER_INTAKE,
                        APPLICABILITY_BASELINE_UNDOCUMENTED)

# Assessment evidence (E4)
ASSESSMENT_SERVER_VALIDATED = "server_validated"
ASSESSMENT_SELF_REPORTED = "self_reported"
ASSESSMENT_DEMO = "demo"
ASSESSMENT_NOT_ATTEMPTED = "not_attempted"
ASSESSMENT_INCOMPLETE = "incomplete"
ASSESSMENT_UNAVAILABLE = "unavailable"
ASSESSMENT_INVALID = "invalid"
ASSESSMENT_DEMONSTRATION_EXCLUDED = "demonstration_excluded"   # synthetic scores outside the local demonstration
ASSESSMENT_STALE = "stale"                                     # taken for other interests than the current ones
ASSESSMENT_RECORD_UNAVAILABLE = object()
ASSESSMENT_FIELDS = ("userId", "userRole", "academicSnapshot", "answers", "scoresByPathway", "completedAt", "isDemoMode")
MAX_ASSESSMENT_ANSWERS = 20

# Suitability index (weighted index; not an admission probability or a validated aptitude measurement)
COMPONENTS = ("academic", "interest", "assessment")
WEIGHTS = (("academic", 0.35), ("interest", 0.35), ("assessment", 0.30))
BASES = {("academic", "interest", "assessment"): ("academic_interest_assessment", 100),
         ("academic", "interest"): ("academic_interest", 70),
         ("academic", "assessment"): ("academic_assessment", 65),
         ("academic",): ("academic_only", 35)}
FORMULA = ("S = 0.35 x academic + 0.35 x interest + 0.30 x assessment, summed over the components available for every "
           "compared programme; no floor, ceiling, bonus, default or weight redistribution; maximum 100 (all three), "
           "70 (academic + interest), 65 (academic + assessment) or 35 (academic only)")
RANKING_APPROACH = ("Only eligible programmes in your selected interest categories are ranked. Their index uses the "
                    "components available for every one of them, with fixed weights; other eligible programmes are "
                    "listed separately to explore and are not ranked.")
SCOPE_SELECTED_INTERESTS = "selected_interests"
SCOPE_ALL_ELIGIBLE = "all_eligible_no_interest_selected"
INTERPRETATION = ("A weighted suitability index for ordering eligible programmes. It is not a probability of admission "
                  "and not a validated measurement of aptitude. A short assessment is indicative only.")

# Ranking status
RANKED = "ranked"
UNRANKED = "unranked"                 # no component distinguishes the candidates, and they exceed the limit
ALL_TIED = "all_tied"                 # no component distinguishes them, all fit the limit: recommended equally (rank 1)
TIED_AT_TOP = "tied_at_top"           # the best-scoring group alone exceeds the limit
SINGLE_CANDIDATE = "single_candidate"
NO_CANDIDATES = "no_candidates"

# Predictive guidance (Form 4/5)
ON_TRACK = "on_track"
ON_TRACK_WITH_CONDITIONS = "on_track_with_conditions"
BELOW_PUBLISHED_MINIMUM = "below_published_minimum"
MORE_INFORMATION_NEEDED = "more_information_needed"
ADMISSIONS_REVIEW = "admissions_review"
REQUIREMENTS_NOT_ESTABLISHED = "requirements_not_established"
OTHER_ROUTES = "other_routes"

# Exclusion categories (definitive only)
EXCLUDED_NOT_MET = "academic_requirements_not_met"
EXCLUDED_AVAILABILITY = "availability"
_PROGRAMME_OUTCOMES = (ev.REQUIREMENTS_UNVERIFIED, ev.REQUIREMENTS_INCOMPLETE, ev.REQUIREMENTS_CONFLICT)
_INFORMATION_OUTCOMES = (ev.INSUFFICIENT_STUDENT_INFORMATION, ev.INVALID_STUDENT_INFORMATION)

NOTICE = ("Guidance only, based on the results you entered, which have not been verified. Provisional recommendations "
          "match published UniKL requirements that are not confirmed for your intake. No recommendation guarantees "
          "admission; confirm the official entry requirements with UniKL.")
PREDICTIVE_NOTICE = ("Preparation guidance only. Your current school grades are not SPM results and say nothing about "
                     "admission; requirements and intakes may change before you apply.")

MESSAGES = {
    "INTAKE_CONFIRMED": "The requirements are confirmed for your selected intake.",
    "INTAKE_PROVISIONAL_BASELINE": "The published requirements are the documented provisional baseline for your selected intake.",
    "INTAKE_NOT_SELECTED": "No intake was selected: preliminary browsing only, not an intake-specific recommendation.",
    "INTAKE_NOT_LISTED_YET": "Your intake is not listed yet: nothing is said about whether this programme will be offered for it.",
    "PROGRAMME_NOT_OFFERED_FOR_INTAKE": "The programme is not offered for your selected intake.",
    "APPLICABILITY_CONFLICT": "The requirements are confirmed for your selected intake, but the programme record does not offer it.",
    "AVAILABILITY_UNCONFIRMED": "The programme record does not list its application intakes; availability is unconfirmed.",
    "APPLICABILITY_REVIEW_REQUIRED": "The requirements are not established for your selected intake and need review.",
    "PROGRAMME_ARCHIVED": "The programme is no longer offered.",
    "ACADEMIC_COMPONENT": "The academic part of your matching score uses your grades in the subjects that met this programme's requirements.",
    "ACADEMIC_COMPONENT_BEST_RESULTS": "This programme names no specific subject, so the academic part of your matching score uses your best results.",
    "INTEREST_MATCHED": "The programme is in one of your selected interest categories.",
    "INTEREST_NOT_MATCHED": "The programme is outside your selected interest categories.",
    "INTEREST_NOT_AVAILABLE": "No interest evidence: no canonical interest was selected, or the programme's category is not mapped.",
    "ASSESSMENT_FIELD_USED": "Your assessment result in this programme's field is part of your matching score.",
    "ASSESSMENT_NOT_COMPARABLE": "Your assessment did not cover every selected field with a ranked programme, so it is not used to order them.",
    "ASSESSMENT_NOT_USED": "No assessment result in this programme's field is available, so the assessment is not part of your matching score.",
    "ASSESSMENT_STALE": "Your assessment was taken for different interests than your current ones, so it is not used. Take a new assessment to include it.",
    "ASSESSMENT_DEMONSTRATION_EXCLUDED": "Your assessment used demonstration questions, which are not used outside the local demonstration.",
    "DEMONSTRATION_ASSESSMENT": "The assessment used synthetic demonstration questions (local development only).",
    "TIED": "This programme has the same score as another programme; they are not ordered against each other.",
    "TIED_AT_CUTOFF": "Tied with other programmes at the recommendation limit, so none of them is placed above the others.",
    "NOT_RANKED": "The available evidence does not distinguish these programmes, so they are listed without a ranking.",
    "EXPLORE_OTHER_PROGRAMME": "You meet the published requirements, but this programme is outside your selected interests, so it is listed to explore and not ranked.",
    "INTERESTS_NOT_SELECTED": "No interest category was selected, so every eligible programme is compared on the remaining evidence.",
}


def _reason(code: str, **refs: Any) -> Dict[str, Any]:
    item = {"code": code, "message": MESSAGES[code]}
    if refs:
        item["refs"] = {k: refs[k] for k in sorted(refs)}
    return item


# ------------------------------------------------------------------------------------------------- E4 assessment
_ASSESSMENT_SEAL = object()


class ServerValidatedAssessment:
    """A server-scored assessment result. INTERNAL: it cannot be built from a stored browser record or client data.
    Created only by server_validated_assessment(), which services/assessment_service.py calls for a session it
    generated, held the answer keys for and scored itself (tests call it directly). Like PreparedStudent, the seal
    is an internal Python correctness guard, not a security boundary."""
    __slots__ = ("uid", "score", "session_id", "field_scores", "demonstration", "fields_assessed", "_seal")

    def __init__(self, seal: Any, uid: str, score: float, session_id: str,
                 field_scores: Optional[Mapping[str, float]] = None, demonstration: bool = False,
                 fields_assessed: Optional[Sequence[str]] = None):
        if seal is not _ASSESSMENT_SEAL:
            raise TypeError("ServerValidatedAssessment can only be created by the server-side scoring boundary")
        values = (("uid", uid), ("score", score), ("session_id", session_id),
                  ("field_scores", dict(field_scores or {})), ("demonstration", demonstration),
                  ("fields_assessed", tuple(fields_assessed) if fields_assessed is not None else None),
                  ("_seal", seal))
        for name, value in values:
            object.__setattr__(self, name, value)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError("ServerValidatedAssessment is immutable")


def server_validated_assessment(uid: str, score: float, session_id: str,
                                field_scores: Optional[Mapping[str, float]] = None,
                                demonstration: bool = False,
                                fields_assessed: Optional[Sequence[str]] = None) -> ServerValidatedAssessment:
    """The server-side scoring boundary (services/assessment_service.py; tests). `fields_assessed` are the interest
    fields the session was generated for (None: not recorded, no staleness check)."""
    return ServerValidatedAssessment(_ASSESSMENT_SEAL, uid, score, session_id, field_scores, demonstration,
                                     fields_assessed)


_server_validated_assessment = server_validated_assessment      # earlier internal name (M4-3D3D tests)


def _evidence(status: str, reason: str, *, trusted: bool = False, score: Optional[float] = None,
              reported_score: Optional[float] = None, provenance: Optional[Dict[str, Any]] = None,
              field_scores: Optional[Dict[str, float]] = None, demonstration: bool = False) -> Dict[str, Any]:
    return {"status": status, "trusted": trusted, "score": score, "reported_score": reported_score,
            "field_scores": field_scores or {}, "demonstration": demonstration, "reason": reason,
            "scope": "overall_and_field" if field_scores else "student_wide", "provenance": provenance}


def _valid_score(value: Any) -> bool:
    return type(value) in (int, float) and 0 <= value <= 100


def assessment_evidence(record: Any, uid: str, interests: Optional[Sequence[str]] = None,
                        allow_demonstration: bool = False) -> Dict[str, Any]:
    """Assessment evidence. Only a ServerValidatedAssessment for this student is trusted, and only when (a) it is
    genuine, or it is a synthetic demonstration AND the caller runs the local demonstration workflow
    (`allow_demonstration`, decided by the server), and (b) it was taken for the student's current interests
    (`interests`; otherwise `stale`). A stored ai_assessments record can be written by the browser: complete records
    are `self_reported` or `demo` with a `reported_score` that is never used for ranking. Zero is a valid score.
    Never a caller-supplied number, never a default."""
    if isinstance(record, ServerValidatedAssessment):
        try:
            sealed = object.__getattribute__(record, "_seal") is _ASSESSMENT_SEAL
        except AttributeError:
            sealed = False
        if not sealed or not isinstance(uid, str) or not uid or record.uid != uid:
            return _evidence(ASSESSMENT_INVALID, "assessment_not_for_this_student")
        fields = record.field_scores
        if (not _valid_score(record.score) or not isinstance(fields, dict)
                or not all(k in im.CATEGORIES and _valid_score(v) for k, v in fields.items())
                or type(record.demonstration) is not bool):
            return _evidence(ASSESSMENT_INVALID, "score_out_of_range")
        provenance = {"source": "server_scoring", "session_id": record.session_id,
                      "fields_assessed": list(record.fields_assessed) if record.fields_assessed is not None else None}
        if record.demonstration and allow_demonstration is not True:
            return _evidence(ASSESSMENT_DEMONSTRATION_EXCLUDED, "demonstration_outside_local_workflow",
                             demonstration=True, provenance=provenance)
        if (record.fields_assessed is not None and interests is not None
                and sorted(record.fields_assessed) != sorted(interests)):
            return _evidence(ASSESSMENT_STALE, "interests_changed_since_assessment",
                             demonstration=record.demonstration, provenance=provenance)
        return _evidence(ASSESSMENT_SERVER_VALIDATED, "server_scored_assessment", trusted=True,
                         score=float(record.score), field_scores={k: float(v) for k, v in sorted(fields.items())},
                         demonstration=record.demonstration, provenance=provenance)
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


# ------------------------------------------------------------------------------------------------- components
def _selected_pathway(result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    return next((p for p in result["pathways"] if p["id"] == result["selected_pathway"]), None)


def academic_component(result: Dict[str, Any], grades: Mapping[str, str]) -> Tuple[Optional[float], Dict[str, Any]]:
    """Programme-specific academic suitability: mean grade points of the subjects that met the selected pathway's
    own requirements (the shared BM + Sejarah policy is not counted). A pathway that names no subject (credits only)
    uses the student's best results, as many as its credit minimum (otherwise five), and says so."""
    pathway = _selected_pathway(result)
    used: Dict[str, str] = {}
    for requirement in (pathway or {}).get("requirements", []):
        groups = requirement["groups"] if requirement.get("type") == "any_of" else [requirement]
        for group in groups:
            for held in group.get("subjects", []):
                if held.get("subject_id") and held.get("grade") in GRADE_POINTS:
                    used[held["subject_id"]] = held["grade"]
    basis = "programme_requirements"
    if not used:
        basis = "best_results"
        count = ((pathway or {}).get("min_credits") or {}).get("required") or DEFAULT_BEST_RESULTS
        best = sorted(((s, g) for s, g in grades.items() if g in GRADE_POINTS), key=lambda sg: (-GRADE_POINTS[sg[1]], sg[0]))
        used = dict(best[:count])
    if not used:
        return None, {"basis": basis, "subjects": []}
    value = round(sum(GRADE_POINTS[g] for g in used.values()) / len(used), 2)
    return value, {"basis": basis, "subjects": [{"subject_id": s, "grade": used[s], "points": GRADE_POINTS[used[s]]}
                                                for s in sorted(used)]}


def interest_score(interests: Sequence[str], programme: Dict[str, Any]) -> Optional[float]:
    """Explicit category mapping (services/interest_mapping); None when there is no interest evidence."""
    return im.interest_component(interests, programme)


def assessment_component(assessment: Dict[str, Any], programme: Dict[str, Any]) -> Optional[float]:
    """The server-scored score in the programme's field, or None. The overall score is never used here."""
    if not assessment["trusted"]:
        return None
    category = im.programme_category(programme)
    return assessment["field_scores"].get(category) if category else None


def _component(value: Any) -> Optional[float]:
    if value is None:
        return None
    if type(value) not in (int, float) or not 0 <= value <= 100:
        raise ValueError("a suitability component must be a number from 0 to 100")
    return float(value)


def suitability(academic: Any, interest: Any, assessment: Any) -> Dict[str, Any]:
    """The suitability index over the given components (see FORMULA). Academic is always required."""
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


def _display_key(item: Dict[str, Any]) -> Tuple[str, str]:
    """Display order only (never a ranking): title, then programme ID."""
    return str(item["title"]).casefold(), str(item["program_id"])


def _score_group(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Scores every item on the components available for ALL of them. Returns the shared basis information."""
    present = [n for n in COMPONENTS if items and all(i["components"][n] is not None for i in items)]
    distinguishing = [n for n in present if len({i["components"][n] for i in items}) > 1]
    for item in items:
        values = {n: item["components"][n] if n in present else None for n in COMPONENTS}
        score = suitability(**values)
        score["components_available"] = {n: item["components"][n] for n in COMPONENTS}
        score["used_for_ranking"] = list(present)
        score["not_comparable"] = [n for n in COMPONENTS if n not in present and item["components"][n] is not None]
        score["missing_evidence"] = [n for n in COMPONENTS if item["components"][n] is None]
        score["breakdown"] = [{"component": n, "weight": w, "value": item["components"][n],
                               "used": n in present,
                               "points": round(w * item["components"][n], 2) if n in present else None}
                              for n, w in WEIGHTS]
        item["score"] = score
    return {"components_used": present, "distinguishing_components": distinguishing,
            "not_comparable": sorted({n for i in items for n in i["score"]["not_comparable"]},
                                     key=COMPONENTS.index)}


def _rank(items: List[Dict[str, Any]]) -> Tuple[str, List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """(ranking status, recommendations, unranked eligible, basis). Equal scores share a rank (no alphabetical
    tie-break); a tie is never split at the limit; no component that differs -> explicitly unranked."""
    if not items:
        return NO_CANDIDATES, [], [], {"components_used": [], "distinguishing_components": [], "not_comparable": []}
    basis = _score_group(items)
    claims = {i["claim"] for i in items}
    for item in items:
        item.update(rank=None, tied=False, tied_at_cutoff=False)
    if len(items) == 1:
        items[0]["rank"] = 1
        return SINGLE_CANDIDATE, items, [], basis
    if not basis["distinguishing_components"] and len(claims) == 1 and len(items) <= MAX_RECOMMENDATIONS:
        for item in sorted(items, key=_display_key):
            item.update(rank=1, tied=True)
            item["explanations"].append(_reason("TIED"))
        return ALL_TIED, sorted(items, key=_display_key), [], basis
    if not basis["distinguishing_components"] and len(claims) == 1:
        for item in items:
            item["explanations"].append(_reason("NOT_RANKED"))
        return UNRANKED, [], sorted(items, key=_display_key), basis
    tiers: Dict[Tuple[int, float], List[Dict[str, Any]]] = {}
    for item in items:
        tiers.setdefault((0 if item["claim"] == "verified" else 1, -item["score"]["value"]), []).append(item)
    recommended: List[Dict[str, Any]] = []
    rest: List[Dict[str, Any]] = []
    position = 1
    for key in sorted(tiers):
        tier = sorted(tiers[key], key=_display_key)
        if len(tier) > 1:
            for item in tier:
                item["tied"] = True
                item["explanations"].append(_reason("TIED"))
        if not rest and len(recommended) + len(tier) <= MAX_RECOMMENDATIONS:
            for item in tier:
                item["rank"] = position
            recommended += tier
        else:
            if not rest and len(tier) > 1:
                for item in tier:
                    item["tied_at_cutoff"] = True
                    item["explanations"].append(_reason("TIED_AT_CUTOFF"))
            rest += tier
        position += len(tier)
    status = RANKED if recommended else TIED_AT_TOP
    return status, recommended, rest, basis


# ------------------------------------------------------------------------------------------------- E3 readiness
def _readiness(student: ev.PreparedStudent) -> Tuple[str, List[str], List[str]]:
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
    if value == INTAKE_NOT_LISTED_TOKEN:
        return {"value": INTAKE_NOT_LISTED_TOKEN, "status": INTAKE_NOT_LISTED}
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
    if intake["status"] == INTAKE_NOT_LISTED:
        applicability = APPLICABILITY_NOT_LISTED
    elif selected is None:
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
    return {"intended": intake["value"], "availability": availability, "programme_intakes": listed,
            "rule_applicability_status": rule_status, "rule_intakes": rule_intakes, "applicability": applicability}


# ------------------------------------------------------------------------------------------------- programmes
def load_structured_programs() -> List[Dict[str, Any]]:
    """Active programmes WITH their eligibility objects, from the shared repository (Firestore `programs` only;
    never JSON, never unpublished drafts). Raises the live path's exceptions when unreadable or empty."""
    try:
        listing = repo.list_programs(include_archived=False, include_eligibility=True)
    except repo.ProgramRepositoryUnavailable:
        raise legacy.RecommendationDataUnavailable() from None
    programs = [p for p in listing.programs if p.get("status") == repo.STATUS_ACTIVE]
    if not programs:
        raise legacy.ProgramCatalogueEmpty()
    return programs


def _summary(programme: Dict[str, Any]) -> Dict[str, Any]:
    summary = {key: programme.get(key) for key in ("program_id", "title", "level", "programme_code", "institute",
                                                    "pathway_category", "campuses", "link", "short_description")}
    summary["interest_category"] = im.programme_category(programme)
    return summary


def _resources(programme: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Preparation-resource references recorded on the programme (repository-validated; titles and links only)."""
    items = programme.get("preparatory_guideline")
    return [dict(r) for r in items if isinstance(r, dict)] if isinstance(items, list) else []


def _unmet(result: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The requirements of the selected pathway that the CONFIRMED results do not meet (reasons, never guesses)."""
    pathway = _selected_pathway(result)
    if not pathway or result["academic_outcome"] in (ev.MET, ev.MET_CONDITIONAL):
        return []
    out = []
    for group in pathway.get("general_policy", []):
        if not group["met"]:
            out.append({"kind": "general_policy", "id": group["id"], "label": group["label"],
                        "min_grade": group["min_grade"], "count": group["count"]})
    if "min_credits" in pathway and not pathway["min_credits"]["met"]:
        out.append({"kind": "min_credits", "required": pathway["min_credits"]["required"],
                    "achieved": pathway["min_credits"]["achieved"]})
    for entry in pathway.get("min_at_grade", []):
        if not entry["met"]:
            out.append({"kind": "min_at_grade", "min_grade": entry["min_grade"], "required": entry["required"],
                        "achieved": entry["achieved"]})
    for requirement in pathway.get("requirements", []):
        if not requirement["met"]:
            item = {"kind": "any_of" if requirement.get("type") == "any_of" else "subject_group",
                    "id": requirement["id"], "label": requirement.get("label")}
            if item["kind"] == "subject_group":
                item.update(min_grade=requirement.get("min_grade"), count=requirement.get("count"))
            out.append(item)
    return out


def _evaluation_summary(result: Dict[str, Any]) -> Dict[str, Any]:
    selected = _selected_pathway(result)
    return {"outcome": result["outcome"], "academic_outcome": result["academic_outcome"],
            "positive_claim": result["positive_claim"], "conditional": result["conditional"],
            "selected_pathway": result["selected_pathway"],
            "unmet": list(selected["unmet"]) if selected else [], "unmet_requirements": _unmet(result),
            "uncertainty": list(result["uncertainty"]), "reasons": [r["code"] for r in result["reasons"]],
            "general_policy_outcome": result["general_policy"]["outcome"]}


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


def _guidance_status(result: Dict[str, Any]) -> str:
    outcome = result["outcome"]
    if outcome in ev.MATCH_OUTCOMES:
        return ON_TRACK_WITH_CONDITIONS if result["conditional"] else ON_TRACK
    return {ev.ACADEMIC_REQUIREMENTS_NOT_MET: BELOW_PUBLISHED_MINIMUM, ev.REVIEW_REQUIRED: ADMISSIONS_REVIEW,
            ev.PATHWAY_UNSUPPORTED: OTHER_ROUTES}.get(
        outcome, REQUIREMENTS_NOT_ESTABLISHED if outcome in _PROGRAMME_OUTCOMES else MORE_INFORMATION_NEEDED)


# ------------------------------------------------------------------------------------------------- request
def _empty_response(student: ev.PreparedStudent, readiness: Tuple[str, List[str], List[str]], request_errors,
                    intake, assessment, interests, evidence_type) -> Dict[str, Any]:
    state, correction, informational = readiness
    return {
        "contract_version": CONTRACT_VERSION, "mode": "structured",
        "evidence_type": evidence_type,
        "student": {"status": student.status, "errors": list(student.errors), "qualification": student.qualification,
                    "exam_year": student.exam_year, "profile_complete": student.profile_complete,
                    "readiness": state, "issues": [dict(i) for i in student.issues],
                    "requires_correction": correction, "informational": informational,
                    "credit_count": sum(1 for g in student.grades.values() if sc.load_catalogue().is_credit(g))},
        "request_errors": request_errors, "intended_intake": intake, "recommendation_status": NOT_AVAILABLE,
        "interests": {"canonical": list(interests["valid"]), "ignored": list(interests["ignored"]),
                      "mapping_version": im.MAPPING_VERSION, "basis": im.BASIS},
        "recommendations": [], "unranked_eligible": [], "conditional_alternatives": [],
        "availability_unconfirmed": [], "applicability_review": [], "admissions_review": [],
        "more_information_needed": [], "requirements_not_established": [], "other_routes": [],
        "explore_other_programmes": [],
        "predictive_guidance": [], "excluded": [], "programme_data_issues": [], "assessment": assessment,
        "ranking": {"status": NO_CANDIDATES, "basis": None, "maximum": None, "components_used": [],
                    "distinguishing_components": [], "not_comparable": [], "formula": FORMULA,
                    "interpretation": INTERPRETATION,
                    "interest_basis": "declared" if interests["valid"] else "not_declared",
                    "assessment_basis": "not_used", "assessment_demonstration": False,
                    "scope": SCOPE_SELECTED_INTERESTS if interests["valid"] else SCOPE_ALL_ELIGIBLE,
                    "approach": RANKING_APPROACH, "max_recommendations": MAX_RECOMMENDATIONS},
        "notice": PREDICTIVE_NOTICE if evidence_type == EVIDENCE_SCHOOL else NOTICE}


def recommend(*, uid: Any, student_input: Any, interests: Any = (), intended_intake: Any = None,
              assessment_record: Any = None, programs: Optional[Sequence[Dict[str, Any]]] = None,
              evidence_type: str = EVIDENCE_SPM, allow_demonstration: bool = False) -> Dict[str, Any]:
    """One structured recommendation request. `uid` comes from the verified token; `student_input` is raw
    ({qualification, exam_year, results, profile_complete}); `interests` are the stored interest selections
    (only canonical categories are used); `assessment_record` is a ServerValidatedAssessment, the stored
    ai_assessments document (never trusted), None, or ASSESSMENT_RECORD_UNAVAILABLE; `programs` are repository-format
    programme dicts (default: the repository with eligibility); `evidence_type` comes from the server's
    classification of the account; `allow_demonstration` (server-decided: local demonstration workflow only) lets a
    synthetic demonstration score count, labelled. Deterministic."""
    request_errors = []
    if not isinstance(uid, str) or not uid.strip():
        request_errors.append("uid_missing")
    if interests is None:
        interests = []
    if (not isinstance(interests, (list, tuple)) or len(interests) > MAX_INTERESTS
            or not all(isinstance(i, str) and i.strip() and len(i) <= 100 for i in interests)):
        request_errors.append("interests_invalid")
        interests = []
    canonical = im.canonical_interests(list(interests))
    chosen = canonical["valid"]
    if evidence_type not in (EVIDENCE_SPM, EVIDENCE_SCHOOL):
        request_errors.append("evidence_type_invalid")
    intake = _intended_intake(intended_intake)
    if intake["status"] == INTAKE_INVALID:
        request_errors.append("intended_intake_invalid")

    student = ev.prepare_student(student_input)          # once per request; the only way to build a profile
    readiness = _readiness(student)
    assessment = assessment_evidence(assessment_record, uid, chosen, allow_demonstration)
    response = _empty_response(student, readiness, request_errors, intake, assessment, canonical, evidence_type)
    if request_errors or readiness[0] in (INVALID_STUDENT_INPUT, QUALIFICATION_INFORMATION_MISSING,
                                          QUALIFICATION_UNSUPPORTED):
        return response                                  # no academic evaluation; never "not met"

    predictive = evidence_type == EVIDENCE_SCHOOL
    programmes = list(programs) if programs is not None else load_structured_programs()
    candidates, conditional = [], []
    for programme in sorted(programmes, key=lambda p: (str(p.get("title")).casefold(), str(p.get("program_id")))):
        if programme.get("status") != repo.STATUS_ACTIVE:
            response["excluded"].append({**_summary(programme), "category": EXCLUDED_AVAILABILITY,
                                         "reasons": [_reason("PROGRAMME_ARCHIVED")], "evaluation": None})
            continue
        result = ev.evaluate_programme(programme.get("eligibility"), student)
        check = _intake_check(programme, result, intake)
        base = {**_summary(programme), "intake": check, "rules": _rules_summary(result),
                "evaluation": _evaluation_summary(result)}
        if predictive:
            response["predictive_guidance"].append({
                **base, "guidance_status": _guidance_status(result),
                "interest_match": interest_score(chosen, programme) == im.MATCH if chosen and
                im.programme_category(programme) else None,
                "conditions": list(result["conditions"]), "bridging": result["bridging"],
                "other_routes": list(result["other_routes"]), "resources": _resources(programme),
                "reasons": [dict(r) for r in result["reasons"]]})
            continue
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
                        "bridging": result["bridging"], "resources": _resources(programme)}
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
            intake_code = {APPLICABILITY_CONFIRMED: "INTAKE_CONFIRMED",
                           APPLICABILITY_PROVISIONAL_BASELINE: "INTAKE_PROVISIONAL_BASELINE",
                           APPLICABILITY_NOT_SELECTED: "INTAKE_NOT_SELECTED",
                           APPLICABILITY_NOT_LISTED: "INTAKE_NOT_LISTED_YET"}[check["applicability"]]
            academic, academic_detail = academic_component(result, student.grades)
            item = {**separate, "claim": "verified" if verified else "provisional",
                    "components": {"academic": academic, "interest": interest_score(chosen, programme),
                                   "assessment": assessment_component(assessment, programme)},
                    "academic_basis": academic_detail,
                    "explanations": [dict(r) for r in result["reasons"]] + [
                        _reason(intake_code, intake=check["intended"], covered_intakes=check["rule_intakes"])]}
            (conditional if result["conditional"] else candidates).append(item)
            continue
        if result["outcome"] in _PROGRAMME_OUTCOMES:
            response["requirements_not_established"].append({**base, "reasons": [dict(r) for r in result["reasons"]]})
            response["programme_data_issues"].append(_programme_issue(programme, result, "rules_not_usable"))
        elif result["outcome"] == ev.PATHWAY_UNSUPPORTED:
            response["other_routes"].append({**base, "routes": list(result["other_routes"]),
                                             "reasons": [dict(r) for r in result["reasons"]]})
        elif result["outcome"] == ev.REVIEW_REQUIRED:
            response["admissions_review"].append({**base, "reasons": [dict(r) for r in result["reasons"]]})
        elif result["outcome"] in _INFORMATION_OUTCOMES:
            response["more_information_needed"].append({**base, "reasons": [dict(r) for r in result["reasons"]]})
        else:
            response["excluded"].append({**base, "category": EXCLUDED_NOT_MET,
                                         "reasons": [dict(r) for r in result["reasons"]]})

    if predictive:
        response["recommendation_status"] = PREDICTIVE
        response["ranking"]["status"] = None
        return response

    if chosen:
        ranked_group = [c for c in candidates if c["components"]["interest"] == im.MATCH]
        explore = [c for c in candidates if c["components"]["interest"] != im.MATCH]
    else:
        ranked_group, explore = candidates, []
    status, recommended, unranked, basis = _rank(ranked_group)
    for item in ranked_group:
        item["explanations"] += _component_explanations(item, assessment, basis)
        if not chosen:
            item["explanations"].append(_reason("INTERESTS_NOT_SELECTED"))
    response["recommendations"] = recommended
    response["unranked_eligible"] = unranked
    if explore:
        explore_basis = _score_group(explore)
        for item in explore:
            item.update(rank=None, tied=False, tied_at_cutoff=False)
            item["explanations"] += _component_explanations(item, assessment, explore_basis) + [
                _reason("EXPLORE_OTHER_PROGRAMME")]
    response["explore_other_programmes"] = sorted(explore, key=_display_key)
    if conditional:
        _score_group(conditional)
        for item in conditional:
            item.update(rank=None, tied=False, tied_at_cutoff=False)
    response["conditional_alternatives"] = sorted(conditional, key=_display_key)
    scored = ranked_group or explore or conditional
    if scored:
        response["ranking"].update(basis=scored[0]["score"]["basis"], maximum=scored[0]["score"]["maximum"])
    demonstration = bool(assessment["trusted"] and assessment["demonstration"])
    used = "assessment" in basis["components_used"]
    response["ranking"].update(
        status=status, **basis, assessment_demonstration=demonstration and used,
        assessment_basis=("demonstration_field_scores" if demonstration else "field_scores") if used else "not_used")
    for item in ranked_group + explore + conditional:
        item["score"]["assessment_demonstration"] = demonstration and item["components"]["assessment"] is not None
    ready = readiness[0] == READY and intake["status"] == INTAKE_SELECTED
    response["recommendation_status"] = FINAL if ready else PRELIMINARY
    return response


def _component_explanations(item: Dict[str, Any], assessment: Dict[str, Any], basis: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Factual, code-carrying explanations of each component. No aptitude claim."""
    out = [_reason("ACADEMIC_COMPONENT" if item["academic_basis"]["basis"] == "programme_requirements"
                   else "ACADEMIC_COMPONENT_BEST_RESULTS")]
    interest = item["components"]["interest"]
    out.append(_reason("INTEREST_NOT_AVAILABLE" if interest is None else
                       "INTEREST_MATCHED" if interest == im.MATCH else "INTEREST_NOT_MATCHED"))
    if assessment["status"] in (ASSESSMENT_STALE, ASSESSMENT_DEMONSTRATION_EXCLUDED):
        out.append(_reason("ASSESSMENT_STALE" if assessment["status"] == ASSESSMENT_STALE
                           else "ASSESSMENT_DEMONSTRATION_EXCLUDED"))
    elif item["components"]["assessment"] is None:
        out.append(_reason("ASSESSMENT_NOT_USED", assessment_status=assessment["status"]))
    elif "assessment" in basis["components_used"]:
        out.append(_reason("ASSESSMENT_FIELD_USED", field=im.programme_category(item)))
    else:
        out.append(_reason("ASSESSMENT_NOT_COMPARABLE", assessed_fields=sorted(assessment["field_scores"])))
    if assessment["trusted"] and assessment["demonstration"]:
        out.append(_reason("DEMONSTRATION_ASSESSMENT"))
    return out
