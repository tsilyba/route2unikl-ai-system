# backend/services/recommendation_service.py
#
# Programme data (M4-3): the active programmes come from Firestore `programs` through the shared, read-only
# programme repository (services/program_repository.py), which reaches Firestore only through core.firebase.
# There is no runtime JSON catalogue, no cache and no fallback: if the programmes cannot be read, or no active
# programme exists, an explicit exception is raised and no recommendation is produced.
#
# Eligibility and Top 3 (M4-3B): every active programme is checked against the student's entered SPM results with
# the existing requirement rules. A requirement is met, not met, or cannot be checked because a needed result is
# missing. Only programmes whose every requirement is met are recommended; programmes that cannot be checked are
# never presented as eligible. The eligible programmes are ranked with the unchanged match-score algorithm and at
# most MAX_RECOMMENDATIONS are returned. Recommendations are guidance only and never guarantee admission.
#
# Subject matching and de-duplication (M4-3D1, findings E1 and E2): subject names are matched EXACTLY against a
# controlled alias table (never by substring), so an unrelated subject such as Kesusasteraan Melayu can never be
# read as Bahasa Melayu. Each subject counts once: duplicate entries resolve to their LOWEST recognised grade, and
# a subject with any unrecognised grade is treated as not entered (fail closed), so duplicates and malformed
# entries can never add credits or create eligibility.
import logging
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Tuple

from services import program_repository

logger = logging.getLogger("recommendation_service")

MAX_RECOMMENDATIONS = 3

GRADE_SCALE = {
    "A+": 100, "A": 100, "A-": 90,
    "B+": 80, "B": 75,
    "C+": 65, "C": 60,
    "D": 45, "E": 40, "G": 0
}

# SPM Grading Rules:
# - Credit (Kepujian): C or better
# - Pass (Lulus): E or better
CREDIT_GRADES = {"A+", "A", "A-", "B+", "B", "C+", "C"}
PASS_GRADES = {"A+", "A", "A-", "B+", "B", "C+", "C", "D", "E"}
GRADE_B_OR_BETTER = {"A+", "A", "A-", "B+", "B"}
# Best to worst. A subject entered more than once is resolved to its worst (last) recognised grade.
GRADE_ORDER = ("A+", "A", "A-", "B+", "B", "C+", "C", "D", "E", "G")

# M4-3D1 (E1): the ONLY names recognised for the subjects the eligibility rules look up by name, matched exactly
# after upper-casing and collapsing whitespace. Every other name is kept as its own subject (for example
# KESUSASTERAAN MELAYU, PENGAJIAN MALAYSIA, LITERATURE IN ENGLISH), so it can never stand in for these.
SUBJECT_ALIASES = {
    "BAHASA MELAYU": ("BAHASA MELAYU", "BAHASA MALAYSIA", "BM"),
    "BAHASA INGGERIS": ("BAHASA INGGERIS", "ENGLISH", "ENGLISH LANGUAGE", "BI"),
    "MATEMATIK": ("MATEMATIK", "MATHEMATICS", "MATHS", "MATH"),
    "MATEMATIK TAMBAHAN": ("MATEMATIK TAMBAHAN", "ADDITIONAL MATHEMATICS", "ADDITIONAL MATHS", "ADD MATH",
                           "ADD MATHS", "ADD. MATH", "ADD. MATHS", "ADDMATH", "ADDMATHS"),
    "SEJARAH": ("SEJARAH", "HISTORY"),
}
_SUBJECT_LOOKUP = {alias: canonical for canonical, aliases in SUBJECT_ALIASES.items() for alias in aliases}

SCIENCE_TECH_SUBJECTS = {
    "FIZIK", "PHYSICS", "KIMIA", "CHEMISTRY", "BIOLOGI", "BIOLOGY",
    "SAINS", "SCIENCE", "SAINS TAMBAHAN", "SAINS KOMPUTER",
    "PENGAJIAN KEJURUTERAAN MEKANIKAL", "PENGAJIAN KEJURUTERAAN AWAM",
    "PENGAJIAN KEJURUTERAAN ELEKTRIK & ELEKTRONIK", "LUKISAN KEJURUTERAAN",
    "GRAFIK KOMUNIKASI TEKNIKAL", "REKA CIPTA"
}
SCIENCE_TECH_KEYWORDS = ("FIZIK", "KIMIA", "BIOLOGI", "SAINS", "KEJURUTERAAN")

# The only requirement text in the programme data that lets Additional Mathematics stand in for Mathematics
# (MBBS and Pharmacy foundations). Everywhere else the Mathematics minimum is checked against Mathematics alone.
ADDITIONAL_MATHEMATICS_ALTERNATIVE = "mathematics or additional mathematics"

# Eligibility status of one programme for the entered results.
ELIGIBLE = "eligible"
NOT_ELIGIBLE = "not_eligible"
INSUFFICIENT_INFORMATION = "insufficient_information"

# Results that are needed to check a requirement but were not entered (stable codes, in display order).
MISSING_BAHASA_MELAYU = "BAHASA_MELAYU"
MISSING_BAHASA_INGGERIS = "BAHASA_INGGERIS"
MISSING_MATEMATIK = "MATEMATIK"
MISSING_SCIENCE_OR_TECHNICAL = "SCIENCE_OR_TECHNICAL_SUBJECT"
MISSING_ADDITIONAL_SUBJECTS = "ADDITIONAL_SUBJECTS"
MISSING_RESULT_ORDER = (MISSING_BAHASA_MELAYU, MISSING_BAHASA_INGGERIS, MISSING_MATEMATIK,
                        MISSING_SCIENCE_OR_TECHNICAL, MISSING_ADDITIONAL_SUBJECTS)
MISSING_RESULT_REASONS = {
    MISSING_BAHASA_MELAYU: "Bahasa Melayu result not entered.",
    MISSING_BAHASA_INGGERIS: "Bahasa Inggeris result not entered.",
    MISSING_MATEMATIK: "Matematik result not entered.",
    MISSING_SCIENCE_OR_TECHNICAL: "No Science or Technical subject result entered.",
    MISSING_ADDITIONAL_SUBJECTS: "Fewer subjects entered than the credits this programme requires.",
}


class RecommendationDataUnavailable(Exception):
    """The programme catalogue could not be read from Firestore. No recommendation is produced."""


class ProgramCatalogueEmpty(Exception):
    """Firestore holds no active, valid programme. No recommendation is produced."""


class ResultsRequired(Exception):
    """No usable SPM result (a subject whose every entry has a recognised grade) was given. Nothing can be checked."""


class ResultsIncomplete(Exception):
    """No programme is confirmed eligible, and some could not be checked because results are missing."""

    def __init__(self, missing: Iterable[str]):
        super().__init__()
        self.missing = tuple(code for code in MISSING_RESULT_ORDER if code in set(missing))


class ProgramEvaluation(NamedTuple):
    """One programme's scored entry, with its eligibility status and the missing results that prevented a check."""
    recommendation: Dict[str, Any]
    status: str
    missing: Tuple[str, ...]


def load_active_programs() -> List[Dict[str, Any]]:
    """The active programmes (the 18 existing fields plus `status`), from the shared programme repository.

    Ordered by title, then programme ID (the repository's order). Raises RecommendationDataUnavailable if
    Firestore cannot be read and ProgramCatalogueEmpty if no active programme exists; never falls back."""
    try:
        listing = program_repository.list_programs(include_archived=False)
    except program_repository.ProgramRepositoryUnavailable:
        raise RecommendationDataUnavailable() from None
    programs = [p for p in listing.programs if p.get("status") == program_repository.STATUS_ACTIVE]
    if not programs:
        raise ProgramCatalogueEmpty()
    return programs


def normalize_subject_name(name: str) -> str:
    """The canonical subject for an entered name: an exact SUBJECT_ALIASES match, otherwise the name itself
    (upper-cased, whitespace collapsed). Never a substring match; Additional Mathematics is never Mathematics."""
    n = " ".join(name.upper().split())
    return _SUBJECT_LOOKUP.get(n, n)


def resolve_results(grades: Any) -> Dict[str, str]:
    """One resolved grade per canonical subject, in first-entry order (M4-3D1, E2).

    Entries without a non-empty string subject cannot be attributed and are ignored. A subject entered more than
    once resolves to its LOWEST recognised grade. A subject with ANY entry whose grade is not a recognised SPM grade
    is left out entirely (treated as not entered): its correctness cannot be established, so it never counts."""
    if not isinstance(grades, list):
        return {}
    seen: Dict[str, List[Optional[str]]] = {}
    for item in grades:
        if not isinstance(item, dict):
            continue
        subject, grade = item.get("subject"), item.get("grade")
        if not isinstance(subject, str) or not subject.strip():
            continue
        grd = grade.upper().strip() if isinstance(grade, str) else None
        seen.setdefault(normalize_subject_name(subject), []).append(grd if grd in GRADE_SCALE else None)
    return {sub: max(entered, key=GRADE_ORDER.index)
            for sub, entered in seen.items() if None not in entered}


def usable_results(grades: Any) -> List[Tuple[str, str]]:
    """(canonical subject, resolved grade) for every subject that counts; see resolve_results."""
    return list(resolve_results(grades).items())


def is_science_or_technical_subject(subject: str) -> bool:
    return subject in SCIENCE_TECH_SUBJECTS or any(k in subject for k in SCIENCE_TECH_KEYWORDS)


def accepts_additional_mathematics(program: Dict[str, Any]) -> bool:
    text = program.get("min_requirements_text")
    return isinstance(text, str) and ADDITIONAL_MATHEMATICS_ALTERNATIVE in text.casefold()


def evaluate_academic_match(grades: List[Dict[str, str]], program: Dict[str, Any]) -> Dict[str, Any]:
    """
    Checks the programme's SPM minimum requirements against the entered results and calculates an academic
    score (0-100). `status` is ELIGIBLE only when every requirement is met; NOT_ELIGIBLE when one is not met;
    INSUFFICIENT_INFORMATION when none failed but a needed result is missing (`missing` lists it).
    Missing results never count as eligible.
    """
    grade_map = resolve_results(grades)  # one grade per subject: duplicates never add credits (E2)
    credits_count = sum(1 for grd in grade_map.values() if grd in CREDIT_GRADES)
    total_points = sum(GRADE_SCALE[grd] for grd in grade_map.values())
    graded_count = len(grade_map)

    unmet_requirements = []
    missing = []

    # 1. Minimum Credits check
    min_credits = program.get("min_spm_credits", 5)
    if credits_count < min_credits:
        if graded_count < min_credits:
            missing.append(MISSING_ADDITIONAL_SUBJECTS)  # too few subjects entered to show the credits
        else:
            unmet_requirements.append(f"Requires minimum {min_credits} credits (currently {credits_count} credits).")

    # 2. BM Grade check
    bm_min = program.get("min_bm_grade", "C")
    bm_actual = grade_map.get("BAHASA MELAYU")
    if bm_min and bm_min != "NONE":
        if bm_actual is None:
            missing.append(MISSING_BAHASA_MELAYU)
        elif GRADE_SCALE[bm_actual] < GRADE_SCALE.get(bm_min, 60):
            unmet_requirements.append(f"Bahasa Melayu must be grade {bm_min} or higher (current: {bm_actual}).")

    # 3. BI Grade check
    bi_min = program.get("min_bi_grade", "C")
    bi_actual = grade_map.get("BAHASA INGGERIS")
    if bi_min and bi_min != "NONE":
        if bi_actual is None:
            missing.append(MISSING_BAHASA_INGGERIS)
        elif GRADE_SCALE[bi_actual] < GRADE_SCALE.get(bi_min, 60):
            unmet_requirements.append(f"Bahasa Inggeris must be grade {bi_min} or higher (current: {bi_actual}).")

    # 4. Math Grade check: Mathematics only, unless the programme's requirement text names Additional Mathematics
    #    as an alternative (MBBS / Pharmacy).
    math_min = program.get("min_math_grade", "C")
    math_actual = grade_map.get("MATEMATIK")
    if math_min and math_min != "NONE":
        candidates = [math_actual]
        if accepts_additional_mathematics(program):
            candidates.append(grade_map.get("MATEMATIK TAMBAHAN"))
        entered = [g for g in candidates if g is not None]
        if not entered:
            missing.append(MISSING_MATEMATIK)
        elif max(GRADE_SCALE[g] for g in entered) < GRADE_SCALE.get(math_min, 60):
            unmet_requirements.append(f"Matematik must be grade {math_min} or higher (current: {math_actual or 'N/A'}).")

    # 5. Science / Technical Subject check when requires_science is True
    if program.get("requires_science"):
        req_grade_set = GRADE_B_OR_BETTER if math_min == "B" else CREDIT_GRADES
        science = [grd for sub, grd in grade_map.items() if is_science_or_technical_subject(sub)]
        if not science:
            missing.append(MISSING_SCIENCE_OR_TECHNICAL)
        elif not any(grd in req_grade_set for grd in science):
            req_lbl = "Grade B" if math_min == "B" else "Credit (Grade C)"
            unmet_requirements.append(f"Requires {req_lbl} or higher in a Science or Technical subject.")

    # Base academic score calculation
    base_avg = (total_points / graded_count) if graded_count > 0 else 70

    # Specific bonuses for domain subjects
    bonus = 0
    if grade_map.get("MATEMATIK") in {"A+", "A", "A-"}:
        bonus += 5
    if grade_map.get("BAHASA INGGERIS") in {"A+", "A", "A-"}:
        bonus += 4

    raw_score = min(100, base_avg + bonus)

    if unmet_requirements or missing:
        # Deduct if hard requirements are not met or cannot be checked
        adjusted_score = max(45, raw_score - ((len(unmet_requirements) + len(missing)) * 15))
        return {
            "score": round(adjusted_score),
            "is_eligible": False,
            "status": NOT_ELIGIBLE if unmet_requirements else INSUFFICIENT_INFORMATION,
            "missing": tuple(missing),
            "reasons": unmet_requirements + [MISSING_RESULT_REASONS[code] for code in missing],
        }

    return {
        "score": round(raw_score),
        "is_eligible": True,
        "status": ELIGIBLE,
        "missing": (),
        "reasons": [
            f"✓ All recorded minimum requirements met ({credits_count} credits entered).",
            f"✓ Core language & subject prerequisites satisfied by the entered results."
        ]
    }


def evaluate_interest_match(interests: List[str], program: Dict[str, Any]) -> float:
    """Calculates interest alignment score (0-100) across all 8 pathway categories."""
    if not interests:
        return 70.0

    user_text = " ".join(interests).lower()
    pathway = program.get("pathway_category", "").lower()
    major = program.get("major_category", "").lower()
    specialisation = program.get("specialisation", "").lower()

    # 1. Exact pathway category match (Student selected this exact Interest Card in Step 1)
    if any(i.strip().lower() == pathway for i in interests) or pathway in user_text:
        return 98.0

    # 2. High overlap with major category or specialisation
    if major in user_text or specialisation in user_text:
        return 92.0

    # 3. Related technical / STEM crossover affinity
    stem_keywords = ["engineering", "computing", "aviation", "marine", "chemical", "science", "technology"]
    if any(k in pathway for k in stem_keywords) and any(k in user_text for k in stem_keywords):
        return 75.0

    return 58.0


def evaluate_programs(
    programs: List[Dict[str, Any]],
    interests: List[str],
    grades: List[Dict[str, str]],
    assessment_score: Optional[float] = None
) -> List[ProgramEvaluation]:
    """
    Scores every given programme with the unchanged weighted match algorithm and records its eligibility
    status. Not filtered and not ranked; calculate_program_recommendations applies the eligibility filter.
    """
    # If assessment_score is not passed, default to a neutral positive 85%
    if assessment_score is None:
        assessment_score = 85.0

    evaluations = []

    for prog in programs:
        prog_id = prog.get("program_id")
        title = prog.get("title")

        # 1. Academic evaluation (Weight: 35%)
        acad_eval = evaluate_academic_match(grades, prog)
        acad_score = acad_eval["score"]
        is_eligible = acad_eval["is_eligible"]

        # 2. Interest alignment (Weight: 35%)
        interest_score = evaluate_interest_match(interests, prog)

        # 3. Cognitive & Strengths score (Weight: 30%)
        if interest_score >= 90:
            adjusted_assessment = min(100.0, assessment_score + 5.0)
        else:
            adjusted_assessment = assessment_score

        # Weighted calculation
        final_pct = round((0.35 * acad_score) + (0.35 * interest_score) + (0.30 * adjusted_assessment))

        # Clamp between 50 and 98
        final_pct = max(50, min(98, final_pct))

        # Determine Match Quality Label
        if is_eligible and final_pct >= 85:
            match_label = "Strong Match"
            badge_color = "emerald"
        elif is_eligible and final_pct >= 70:
            match_label = "Good Match"
            badge_color = "blue"
        else:
            match_label = "Alternative Pathway" if not is_eligible else "Moderate Match"
            badge_color = "amber"

        # Construct specific AI fit explanations
        fit_reasons = []
        if interest_score >= 85:
            fit_reasons.append(f"Highly aligns with your chosen interest in {prog.get('pathway_category')}.")
        if is_eligible:
            fit_reasons.append("Your entered SPM results meet the minimum requirements recorded for this programme.")
        else:
            fit_reasons.extend(acad_eval["reasons"])

        fit_reasons.append(f"Assessment metrics show strong aptitude for {prog.get('specialisation', 'this field')}.")

        evaluations.append(ProgramEvaluation(recommendation={
            "program_id": prog_id,
            "title": title,
            "level": prog.get("level", "Foundation"),
            "campuses": prog.get("campuses", "UniKL"),
            "major_category": prog.get("major_category"),
            "pathway_category": prog.get("pathway_category"),
            "specialisation": prog.get("specialisation"),
            "short_description": prog.get("short_description"),
            "knowledge_context": prog.get("knowledge_context"),
            "link": prog.get("link"),
            "min_requirements_text": prog.get("min_requirements_text"),
            "match_percentage": final_pct,
            "match_label": match_label,
            "badge_color": badge_color,
            "is_eligible": is_eligible,
            "fit_reasons": fit_reasons,
            "score_breakdown": {
                "academic": round(acad_score),
                "interest": round(interest_score),
                "assessment": round(adjusted_assessment)
            },
            "preparatory_guideline": prog.get("preparatory_guideline", []),
            "alternative_pathway_ids": prog.get("alternative_pathway_ids", [])
        }, status=acad_eval["status"], missing=acad_eval["missing"]))

    return evaluations


def ranking_key(recommendation: Dict[str, Any]) -> Tuple[int, str, str]:
    """Match percentage descending, then title (case-insensitive, as the repository orders), then programme ID."""
    return (-recommendation["match_percentage"], str(recommendation["title"]).casefold(),
            str(recommendation["program_id"]))


def calculate_program_recommendations(
    interests: List[str],
    grades: List[Dict[str, str]],
    assessment_score: Optional[float] = None
) -> List[Dict[str, Any]]:
    """
    The at most MAX_RECOMMENDATIONS highest-ranked programmes, among the active programmes in Firestore, whose
    every recorded minimum requirement is met by the entered results. Never padded with other programmes.

    Returns an empty list when every programme was checked and none is eligible. Raises:
    RecommendationDataUnavailable / ProgramCatalogueEmpty (programme data), ResultsRequired (no usable result),
    ResultsIncomplete (none eligible, and some programmes could not be checked because results are missing).
    """
    programs = load_active_programs()
    if not usable_results(grades):
        raise ResultsRequired()

    evaluations = evaluate_programs(programs, interests, grades, assessment_score)
    eligible = [e.recommendation for e in evaluations if e.status == ELIGIBLE]
    if not eligible:
        missing = {code for e in evaluations if e.status == INSUFFICIENT_INFORMATION for code in e.missing}
        if missing:
            raise ResultsIncomplete(missing)
        return []

    eligible.sort(key=ranking_key)
    return eligible[:MAX_RECOMMENDATIONS]
