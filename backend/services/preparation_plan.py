# backend/services/preparation_plan.py
"""
Personalised preparation plan (Student Batch 3). PURE: no Firestore, network or AI; the route
(routes/student_recommendations.py, GET /api/me/preparation-plan) supplies the inputs it read for the verified uid.

Inputs: the student's structured recommendation response (services/structured_recommendation.recommend, computed for
this request from the CONFIRMED profile, current interests, server-scored assessment and current Firestore
programmes) and the selected ACTIVE programme record (repository format, with eligibility).

Output, built only from that evidence:
  standing            where the programme stands for the student (the recommendation list it is in); never upgraded:
                      a conditional, review, unmet or predictive programme is never called eligible.
  entry_requirements  FORMAL gaps: the selected pathway's unmet requirements on the confirmed results, conditions and
                      bridging. They can only be met by SPM results or an admissions decision: a course never does.
  priorities          ordered, each with a reason: (1) entry-requirement gaps, with any stored resource whose subject
                      the subject catalogue resolves EXACTLY to a gap subject; (2) SUGGESTED preparation: first-year
                      topics of the programme (the stored resources grouped by subject, alphabetical; no evidence
                      ranks one topic above another).
  assessment          the student's field assessment result, ONLY when it is trusted evidence for THIS programme's
                      field (`used`); one insight sentence for the whole plan. A field result covers the field as a
                      whole: it never establishes a weakness in a specific topic. Stale, excluded demonstration and
                      other-field results are never described as used (Batch 3 UAT correction).
  standing.requirements  whether the requirements used are confirmed for the selected intake, provisional, or not
                      established (from the evaluated rule state and the intake check; never upgraded).
  resources           only the programme's stored, repository-validated `preparatory_guideline` entries (https links);
                      no generated, inferred or "verified" link: `link_status` is always "not_checked".
  evidence            profile revision, interests, assessment session and rule revision the plan was computed from.
"""
from typing import Any, Dict, List, Optional

from services import eligibility_schema as es
from services import interest_mapping as im
from services import structured_recommendation as sr
from services import subject_catalogue as sc

CONTRACT_VERSION = 2
LINK_STATUS = "not_checked"

# list in the recommendation response -> (standing, academic requirements met: True / False / None (not established))
STANDINGS = (
    ("recommendations", "recommended", True),
    ("unranked_eligible", "eligible_not_ranked", True),
    ("explore_other_programmes", "eligible_outside_interests", True),
    ("conditional_alternatives", "conditions_apply", True),
    ("availability_unconfirmed", "availability_unconfirmed", True),
    ("applicability_review", "intake_requirements_under_review", True),
    ("admissions_review", "admissions_review", None),
    ("more_information_needed", "more_information_needed", None),
    ("requirements_not_established", "requirements_not_established", None),
    ("other_routes", "other_routes", None),
    ("predictive_guidance", "predictive_guidance", None),
    ("excluded", "not_met", False),
)
STANDING_MESSAGES = {
    "recommended": "One of your recommended programmes: your recorded results meet its published academic requirements.",
    "eligible_not_ranked": "Your recorded results meet its published academic requirements; it is not ranked against similar programmes.",
    "eligible_outside_interests": "Your recorded results meet its published academic requirements; it is outside your selected interests.",
    "conditions_apply": "Your recorded results meet its academic requirements, but additional admission conditions apply.",
    "availability_unconfirmed": "Your recorded results meet its academic requirements, but the programme record does not confirm its intakes.",
    "intake_requirements_under_review": "Your recorded results meet its published requirements, but they are not established for your selected intake.",
    "admissions_review": "UniKL admissions would need to review your case; this is not an eligibility decision.",
    "more_information_needed": "Some results needed to check the requirements are missing or need correction.",
    "requirements_not_established": "This programme's entry requirements are not fully established yet, so no eligibility statement is made.",
    "other_routes": "This programme is entered through other qualifications, not directly with SPM results.",
    "predictive_guidance": "Preparation guidance only: your current school grades are not SPM results.",
    "not_met": "Your recorded results do not meet its published academic requirements.",
    "not_offered": "The programme is not offered for your selected intake.",
}
ENTRY_NOTICE = ("Entry requirements are met only by your SPM results or by a UniKL admissions decision. Completing an "
                "online course does not satisfy a formal entry requirement.")
RESOURCE_NOTICE = ("Resources are the programme's stored preparation references. Links are not checked by Route2UniKL; "
                   "open them at your own discretion.")
NOTICE = ("Preparation guidance based on your saved results, interests and assessment. It does not guarantee "
          "admission; confirm the official entry requirements with UniKL.")
SUGGESTED_REASON = ("Suggested preparation: a first-year topic listed for this programme. Optional, and not an entry "
                    "requirement.")
REQUIREMENTS_MESSAGES = {
    "confirmed": "The published requirements used here are confirmed for your selected intake.",
    "provisional": ("The published requirements used here are provisional: they are not yet confirmed for your "
                    "selected intake and may change. Confirm them with UniKL before applying."),
    "not_established": ("This programme's entry requirements are not fully established, so they could not be checked "
                        "against your results."),
}
_USABLE_RULES = (es.RULES_VERIFIED, es.RULES_PROVISIONAL)


def _requirements(item: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Confirmed / provisional / not established, from the evaluated rules and intake check (never upgraded)."""
    rules = item.get("rules")
    if not isinstance(rules, dict):
        return None
    if rules.get("rule_state") not in _USABLE_RULES:
        status = "not_established"
    elif (item.get("claim") == "verified" or (rules.get("rule_state") == es.RULES_VERIFIED and (item.get("intake") or {})
                                              .get("applicability") == sr.APPLICABILITY_CONFIRMED)):
        status = "confirmed"
    else:
        status = "provisional"
    return {"status": status, "message": REQUIREMENTS_MESSAGES[status]}


def _assessment_insight(category: str, field_score: float, demonstration: bool) -> str:
    """One sentence for the whole plan. A short field check never identifies a weakness in a specific topic."""
    kind = "demonstration assessment" if demonstration else "assessment"
    return (f"Your {kind} result in {category} was {round(field_score)}% on a short set of questions. It describes "
            f"the field as a whole, not the specific topics below, so it does not show which of them you need most.")


class ProgrammeNotInResponse(LookupError):
    """The programme is not part of the recommendation response (inactive or unknown)."""


def _locate(response: Dict[str, Any], program_id: str) -> Dict[str, Any]:
    for list_name, standing, met in STANDINGS:
        for item in response.get(list_name) or []:
            if item.get("program_id") == program_id:
                if list_name == "excluded" and item.get("category") == sr.EXCLUDED_AVAILABILITY:
                    standing, met = "not_offered", None
                return {"list": list_name, "item": item, "status": standing, "academic_requirements_met": met}
    raise ProgrammeNotInResponse(program_id)


def _gap_subjects(gap: Dict[str, Any], programme: Dict[str, Any], pathway_id: Optional[str]) -> List[str]:
    """The canonical subjects that can fill one unmet requirement (from the stored rule, never guessed)."""
    if gap["kind"] == "general_policy":
        policy = es.load_general_policy()
        return sorted({s for g in policy["requirements"] if g["id"] == gap.get("id") for s in g.get("subjects", [])})
    if gap["kind"] not in ("subject_group", "any_of"):
        return []
    eligibility = programme.get("eligibility") or {}
    pathway = next((p for p in eligibility.get("pathways", []) if p.get("id") == pathway_id), None)
    for requirement in (pathway or {}).get("requirements", []):
        if requirement.get("id") != gap.get("id"):
            continue
        groups = [g for alternative in requirement.get("any_of", []) for g in alternative] \
            if "any_of" in requirement else [requirement]
        return sorted({s for g in groups for s in g.get("subjects", []) if isinstance(s, str) and s != "*"})
    return []


def _gap_title(gap: Dict[str, Any]) -> str:
    if gap["kind"] == "min_credits":
        return f"At least {gap['required']} SPM credits (you have {gap['achieved']})"
    if gap["kind"] == "min_at_grade":
        return f"At least {gap['required']} subjects at grade {gap['min_grade']} or better (you have {gap['achieved']})"
    return gap.get("label") or gap.get("id") or "Entry requirement"


def _resource(resource: Dict[str, Any]) -> Dict[str, Any]:
    return {"title": resource["title"], "platform": resource["platform"], "subject": resource["subject"],
            "link": resource["link"], "link_status": LINK_STATUS, "source": "programme_record"}


def build_plan(response: Dict[str, Any], programme: Dict[str, Any]) -> Dict[str, Any]:
    """The preparation plan for one ACTIVE programme from the student's recommendation response (see docstring)."""
    pid = programme["program_id"]
    located = _locate(response, pid)
    item = located["item"]
    evaluation = item.get("evaluation") or {}
    catalogue = sc.load_catalogue()
    resources = [r for r in programme.get("preparatory_guideline") or [] if isinstance(r, dict)]
    resolved = {}
    for resource in resources:
        match = catalogue.match_subject(resource.get("subject"))
        resolved[id(resource)] = match.subject_id if match.status == sc.MATCHED else None

    gaps = []
    for gap in evaluation.get("unmet_requirements") or []:
        subjects = _gap_subjects(gap, programme, evaluation.get("selected_pathway"))
        linked = [r for r in resources if resolved[id(r)] is not None and resolved[id(r)] in subjects]
        gaps.append({**gap, "title": _gap_title(gap), "subjects": subjects, "resources": [_resource(r) for r in linked]})

    assessment = response.get("assessment") or {}
    category = im.programme_category(programme)
    field_score = assessment.get("field_scores", {}).get(category) if assessment.get("trusted") and category else None
    used = field_score is not None
    demonstration = used and assessment.get("demonstration") is True
    interests = (response.get("interests") or {}).get("canonical") or []
    priorities: List[Dict[str, Any]] = []
    for gap in gaps:
        priorities.append({
            "kind": "entry_requirement", "title": gap["title"],
            "reason": ("Your recorded results do not meet this published entry requirement. Only SPM results or an "
                       "admissions decision can meet it; any resource below is study support, not a substitute."),
            "subjects": gap["subjects"], "resources": gap["resources"]})
    linked_ids = {id(r) for r in resources for g in gaps if resolved[id(r)] in g["subjects"]}
    by_subject: Dict[str, List[Dict[str, Any]]] = {}
    for resource in resources:
        if id(resource) not in linked_ids:
            by_subject.setdefault(resource["subject"], []).append(resource)
    for subject in sorted(by_subject, key=str.casefold):
        priorities.append({"kind": "programme_preparation", "title": subject, "reason": SUGGESTED_REASON,
                           "resources": [_resource(r) for r in by_subject[subject]]})
    for index, priority in enumerate(priorities, start=1):
        priority["order"] = index

    status = located["status"]
    return {
        "contract_version": CONTRACT_VERSION, "mode": "structured",
        "programme": {k: programme.get(k) for k in ("program_id", "title", "level", "programme_code", "institute",
                                                    "campuses", "link", "short_description", "knowledge_context")}
        | {"interest_category": category},
        "standing": {"status": status, "list": located["list"],
                     "academic_requirements_met": located["academic_requirements_met"],
                     "message": STANDING_MESSAGES[status], "claim": item.get("claim"),
                     "guidance_status": item.get("guidance_status"), "requirements": _requirements(item),
                     "in_selected_interests":
                         (category in interests) if interests and category else None},
        "entry_requirements": {"gaps": gaps, "conditions": list(item.get("conditions") or []),
                               "bridging": item.get("bridging"), "notice": ENTRY_NOTICE},
        "priorities": priorities,
        "resource_count": len(resources),
        "resources_notice": RESOURCE_NOTICE if resources else
        "No preparation resources are recorded for this programme yet.",
        "assessment": {"status": assessment.get("status"), "trusted": assessment.get("trusted") is True,
                       "field": category, "field_score": field_score, "used": used, "demonstration": demonstration,
                       "insight": _assessment_insight(category, field_score, demonstration) if used else None},
        "notice": NOTICE,
    }
