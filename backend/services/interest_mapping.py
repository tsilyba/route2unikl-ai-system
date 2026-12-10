# backend/services/interest_mapping.py
"""
Explicit, reviewable interest mapping (Student Batch 2, M4-4C; owner ranking decisions 2, 4 and 5).

Canonical interests are the eight interest-card categories the student chooses on the profile page
(frontend/src/pages/user/ProfileIngestion.jsx, stored in users/{uid}.chosenInterests). Each programme belongs to
exactly one category: its catalogue field `pathway_category` (Firestore `programs`, read through the programme
repository). That field is the whole mapping. It is reviewable in the programme record, and nothing is inferred from
titles, descriptions or keywords. The legacy keyword "STEM crossover" (recommendation_service.evaluate_interest_match)
is not used.

Interest compatibility of one programme, on a 0-100 scale:
  * 100       the programme's category is one of the student's canonical interests;
  * 0         the programme's category is canonical but not one of the student's interests;
  * None      no evidence: the student declared no canonical interest, or the programme's category is not one of
              the eight (an unmapped programme is reported, never scored 0 or given a default).
There is no partial "related field" score. A related-field table would be a new owner decision.
"""
from typing import Any, Dict, List, Optional, Sequence

MAPPING_VERSION = 1
CATEGORIES = (
    "Computing & Digital Technology",
    "Engineering & Technology",
    "Aviation, Automotive & Transportation",
    "Marine & Maritime",
    "Chemical & Food Technology",
    "Health & Medical Sciences",
    "Business Management & Logistics",
    "Creative, Arts, Design & Multimedia",
)
MAX_INTERESTS = 2            # firestore.rules isValidInterests: one or two selections
MATCH, NO_MATCH = 100.0, 0.0
BASIS = ("The programme's catalogue category (pathway_category) is compared with the student's selected interest "
         "categories: 100 when it is one of them, 0 when it is not. No keyword matching and no default.")


def canonical_interests(raw: Any) -> Dict[str, List[Any]]:
    """{"valid": canonical categories in the student's order (deduplicated), "ignored": everything else}. Never
    raises. Only exact category names count (the interest cards store them verbatim)."""
    valid: List[str] = []
    ignored: List[Any] = []
    for item in raw if isinstance(raw, (list, tuple)) else ([] if raw is None else [raw]):
        if isinstance(item, str) and item in CATEGORIES and item not in valid and len(valid) < MAX_INTERESTS:
            valid.append(item)
        else:
            ignored.append(item if isinstance(item, (str, int, float, bool)) or item is None else repr(item)[:100])
    return {"valid": valid, "ignored": ignored}


def programme_category(programme: Dict[str, Any]) -> Optional[str]:
    category = programme.get("pathway_category") if isinstance(programme, dict) else None
    return category if category in CATEGORIES else None


def interest_component(interests: Sequence[str], programme: Dict[str, Any]) -> Optional[float]:
    """Interest compatibility (see the module docstring). `interests` must already be canonical."""
    category = programme_category(programme)
    if not interests or category is None:
        return None
    return MATCH if category in interests else NO_MATCH
