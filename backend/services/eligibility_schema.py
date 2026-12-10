# backend/services/eligibility_schema.py
"""
Structured programme eligibility schema, version 1, and its validation (Milestone M4-3D3B).

A standalone, read-only component. It defines and validates the optional `eligibility` object that will later be
stored on Firestore `programs/{program_id}` documents, and the shared general direct-SPM policy
(`backend/data/eligibility/general_spm_policy.json`). It does NOT evaluate student results (the evaluator is
M4-3D3C), is not used by the live recommendation engine or the programme repository, never reads the legacy
eligibility fields (min_spm_credits, min_*_grade, requires_science, min_requirements_text) and never converts them.

Subjects and grades come only from the SPM subject catalogue (services/subject_catalogue.py): requirement subjects
are canonical catalogue IDs; minimum grades are catalogue grades at or above the catalogue's pass grade. There is no
second grade scale or alias table here.

Precise semantics (for the future evaluator; summarised in docs/ELIGIBILITY_ENGINE_DESIGN.md section 3):
  * A programme is academically satisfied if ANY of its SPM `pathways` is satisfied (OR). A pathway is satisfied if
    its `min_credits`, EVERY `min_at_grade` entry and EVERY requirement item are satisfied (AND), together with the
    shared general policy (always ANDed; it cannot be overridden or weakened).
  * A group needs `count` distinct subjects from `subjects` (or any recognised subject for the wildcard ["*"]) at or
    above `min_grade`. An any-of item is satisfied if at least one alternative (an AND list of groups) is satisfied.
  * Independent requirements may overlap: min_credits, min_at_grade and non-exclusive groups are evaluated
    separately, so one subject can count for several of them (a Mathematics credit satisfies a Mathematics group and
    counts towards min_credits). Overlapping subject lists are never prohibited.
  * Exclusive groups (`exclusive: true`) of a pathway, for each choice of any-of alternatives, must be filled
    simultaneously with DISTINCT subjects (one subject fills at most one exclusive slot). The future evaluator must
    use an order-independent allocation (maximum bipartite matching); this module only checks that such an
    allocation is possible at all (Hall's condition), never evaluates one.
  * Substitutions are explicit and auditable: a substitute subject is a member of the group and the substitution is
    recorded with its source or owner interpretation.
  * Published references (`published_references`) preserve requirement text that is not an active subject: a
    historical subject (Applied Science, 4581) or an unmapped name (a pending alias such as "General Science"). They
    never satisfy a group and are never mapped to another subject; the evaluator reports "review required" when they
    could change the outcome.
  * Non-academic `conditions` and `bridging` never satisfy or fail anything academically; they make a match
    conditional. They are text only: no medical data is collected or inferred.
  * Rule state (`rule_state`): only VERIFIED or PROVISIONAL rules can ever support a positive claim. A missing,
    invalid, unverified, incomplete or conflicting object, or one without an SPM pathway, never can.
Nothing here reads Firestore, the network or the environment.
"""
import datetime
import itertools
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Sequence, Set, Tuple

from services.subject_catalogue import HISTORICAL_SUBJECT, MATCHED, SubjectCatalogue, load_catalogue, normalize_text

SCHEMA_VERSION = 1
SUPPORTED_SCHEMA_VERSIONS = (1,)
QUALIFICATION_SPM = "SPM"
SUPPORTED_FROM_EXAM_YEAR = 2021        # owner decision: direct-SPM evaluation from SPM 2021 onwards
POLICY_PATH = Path(__file__).resolve().parent.parent / "data" / "eligibility" / "general_spm_policy.json"

VERIFICATION_STATUSES = ("verified", "provisional", "unverified", "incomplete", "source_conflict")
APPLICABILITY_STATUSES = ("confirmed", "unconfirmed")
SOURCE_KINDS = ("official", "owner_supplied", "secondary")
UNRESOLVED_KINDS = ("missing_information", "ambiguous_wording", "source_conflict", "undefined_subject_group",
                    "unmapped_subject")
CONDITION_KINDS = ("medical", "colour_vision", "interview", "regulatory", "other")
OTHER_ROUTE_QUALIFICATIONS = ("SPMV", "SVM", "SKM", "STPM", "STAM", "O_LEVEL", "A_LEVEL", "MATRICULATION",
                              "CERTIFICATE", "DIPLOMA", "APEL", "INTERNATIONAL", "OTHER")
REFERENCE_HISTORICAL = "historical"
REFERENCE_UNMAPPED = "unmapped"
WILDCARD = "*"
POLICY_STATUS = "owner_policy"
OWNER = "project_owner"

MAX_TEXT_LENGTH = 1000
MAX_COUNT = 20
LIMITS = {"sources": 20, "interpretations": 20, "unresolved": 20, "pathways": 4, "other_routes": 12,
          "requirements": 12, "conditions": 8, "alternatives": 4, "alternative_groups": 4, "references": 6,
          "substitutions": 4, "min_at_grade": 3, "intakes": 24, "ids": 10, "candidates": 5}
MAX_ANY_OF_PER_PATHWAY = 3
MAX_EXCLUSIVE_GROUPS = 8               # per combination of alternatives (Hall's condition enumerates subsets)

# Rule states (data only; see docs/ELIGIBILITY_ENGINE_DESIGN.md section 5.1)
RULES_VERIFIED = "RULES_VERIFIED"
RULES_PROVISIONAL = "RULES_PROVISIONAL"
RULES_UNVERIFIED = "RULES_UNVERIFIED"
RULES_INCOMPLETE = "RULES_INCOMPLETE"
RULES_CONFLICT = "RULES_CONFLICT"
RULES_NO_SPM_PATHWAY = "RULES_NO_SPM_PATHWAY"
POSITIVE_CLAIM_STATES = (RULES_VERIFIED, RULES_PROVISIONAL)

_ID_RE = re.compile(r"^[A-Z0-9]+(?:[-_][A-Z0-9]+)*$")
_INTAKE_RE = re.compile(r"^[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*$")   # = program_repository.APPLICATION_INTAKE_PATTERN
_ISO_DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")

_TOP_REQUIRED = ("schema_version", "revision", "scope", "verification", "applicability", "sources", "pathways")
_TOP_OPTIONAL = ("general_policy", "interpretations", "unresolved", "other_routes", "notes")
_BASIS = ("source_ids", "interpretation_ids")


class EligibilitySchemaError(ValueError):
    """An eligibility object or the general policy is invalid. The message lists every problem found."""


class RuleState(NamedTuple):
    state: str
    reason: str          # "missing", "invalid", "status" or "no_spm_pathway"


class _Slot(NamedTuple):
    item_id: str
    subjects: Optional[frozenset]      # None = wildcard (any recognised subject)
    count: int


def _is_int(value: Any) -> bool:
    return type(value) is int


def _is_iso_date(value: Any) -> bool:
    if not isinstance(value, str) or not _ISO_DATE_RE.fullmatch(value):
        return False
    try:
        datetime.date.fromisoformat(value)
    except ValueError:
        return False
    return True


class _Validator:
    def __init__(self, catalogue: SubjectCatalogue, policy: Optional[Dict[str, Any]],
                 sources: Iterable[str] = (), interpretations: Iterable[str] = ()):
        self.catalogue = catalogue
        self.policy = policy
        self.errors: List[str] = []
        self.reported: Set[str] = set()
        self.sources: Set[str] = set(sources)
        self.interpretations: Set[str] = set(interpretations)
        self.pass_rank = catalogue.grade_rank(catalogue.pass_minimum)

    # ------------------------------------------------------------------------------------------- primitives
    def err(self, path: str, message: str) -> None:
        self.errors.append(f"{path}: {message}")

    def fields(self, obj: Any, path: str, required: Sequence[str], optional: Sequence[str] = ()) -> bool:
        if not isinstance(obj, dict):
            self.err(path, "must be an object")
            return False
        for name in required:
            if name not in obj:
                self.err(f"{path}.{name}", "is required")
        for name in obj:
            if name not in required and name not in optional:
                self.err(path, f"unknown field {name!r}")
        return True

    def text(self, value: Any, path: str) -> bool:
        if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT_LENGTH:
            self.err(path, f"must be a non-empty string of at most {MAX_TEXT_LENGTH} characters")
            return False
        return True

    def ident(self, value: Any, path: str) -> bool:
        if not isinstance(value, str) or len(value) > 60 or not _ID_RE.fullmatch(value):
            self.err(path, "must be an upper-case identifier (A-Z, 0-9, '-' or '_')")
            return False
        return True

    def items(self, value: Any, path: str, minimum: int, maximum: int) -> List[Any]:
        if not isinstance(value, list) or not minimum <= len(value) <= maximum:
            self.err(path, f"must be a list of {minimum} to {maximum} entries")
            return []
        return value

    def unique_id(self, value: Any, path: str, seen: Set[str]) -> None:
        if self.ident(value, path):
            if value in seen:
                self.err(path, f"duplicate identifier {value!r}")
            seen.add(value)

    def grade(self, value: Any, path: str) -> bool:
        """A minimum academic grade: a catalogue grade at or above the pass grade (never TH, CEFR or invalid)."""
        if not isinstance(value, str) or value not in self.catalogue.grades:
            self.err(path, "must be an SPM grade of the subject catalogue (TH, CEFR levels and other values are not grades)")
            return False
        if self.catalogue.grade_rank(value) > self.pass_rank:
            self.err(path, f"must be at least the pass grade {self.catalogue.pass_minimum}")
            return False
        return True

    def count(self, value: Any, path: str, maximum: int = MAX_COUNT) -> bool:
        if not _is_int(value) or not 1 <= value <= maximum:
            self.err(path, f"must be an integer from 1 to {maximum}")
            return False
        return True

    def basis(self, obj: Dict[str, Any], path: str, required: bool) -> None:
        """source_ids / interpretation_ids must refer to declared sources and owner interpretations."""
        total = 0
        for name, known in (("source_ids", self.sources), ("interpretation_ids", self.interpretations)):
            if name not in obj:
                continue
            ids = self.items(obj[name], f"{path}.{name}", 0, LIMITS["ids"])
            for index, ref in enumerate(ids):
                if not isinstance(ref, str) or ref not in known:
                    self.err(f"{path}.{name}[{index}]", f"refers to an undeclared {name[:-4].replace('_', ' ')}")
            if len(set(map(str, ids))) != len(ids):
                self.err(f"{path}.{name}", "must not repeat an identifier")
            total += len(ids)
        if required and total == 0:
            self.err(path, "must cite at least one source or owner interpretation (source_ids / interpretation_ids)")

    # ------------------------------------------------------------------------------------------- requirements
    def group(self, group: Any, path: str, ids: Set[str], allow_basis: bool = True,
              allow_references: bool = True) -> Optional[Tuple[str, _Slot, bool]]:
        optional = ("label", "substitutions", "published_references") if allow_references else ("label",)
        optional = optional + (_BASIS if allow_basis else ())
        if not self.fields(group, path, ("id", "subjects", "min_grade", "count", "exclusive"), optional):
            return None
        self.unique_id(group.get("id"), f"{path}.id", ids)
        if "label" in group:
            self.text(group["label"], f"{path}.label")
        if allow_basis:
            self.basis(group, path, required=False)

        subjects = self.items(group.get("subjects"), f"{path}.subjects", 1, len(self.catalogue.subjects))
        wildcard = subjects == [WILDCARD]
        valid: List[str] = []
        if not wildcard:
            for index, subject_id in enumerate(subjects):
                where = f"{path}.subjects[{index}]"
                if subject_id == WILDCARD:
                    self.err(where, "the wildcard '*' must be the only entry")
                elif not isinstance(subject_id, str):
                    self.err(where, "must be a subject identifier")
                elif subject_id in self.catalogue.historical:
                    self.err(where, f"{subject_id} is a historical subject, not an active subject; "
                                    "record it in published_references")
                elif subject_id not in self.catalogue.subjects:
                    self.err(where, f"unknown subject identifier {subject_id!r} (use canonical catalogue IDs, "
                                    "never names or aliases)")
                elif subject_id in valid:
                    self.err(where, f"duplicate subject {subject_id} in one group")
                else:
                    valid.append(subject_id)
        self.grade(group.get("min_grade"), f"{path}.min_grade")
        count = group.get("count")
        if self.count(count, f"{path}.count") and not wildcard and subjects and count > len(subjects):
            self.err(f"{path}.count", f"requires {count} distinct subjects but only {len(subjects)} are listed")
        if type(group.get("exclusive")) is not bool:
            self.err(f"{path}.exclusive", "must be true or false")

        if "substitutions" in group:
            self.substitutions(group["substitutions"], f"{path}.substitutions", valid, wildcard)
        if "published_references" in group:
            self.references(group["published_references"], f"{path}.published_references", valid, wildcard)
        slot = _Slot(str(group.get("id")), None if wildcard else frozenset(valid),
                     count if _is_int(count) and count > 0 else 0)
        return str(group.get("id")), slot, group.get("exclusive") is True

    def substitutions(self, value: Any, path: str, subjects: List[str], wildcard: bool) -> None:
        entries = self.items(value, path, 1, LIMITS["substitutions"])
        if wildcard and entries:
            self.err(path, "a wildcard group cannot declare substitutions")
            return
        seen = set()
        for index, entry in enumerate(entries):
            where = f"{path}[{index}]"
            if not self.fields(entry, where, ("subject_id", "replaces"), _BASIS):
                continue
            substitute, replaced = entry.get("subject_id"), entry.get("replaces")
            for name, subject_id in (("subject_id", substitute), ("replaces", replaced)):
                if subject_id not in subjects:
                    self.err(f"{where}.{name}", "must be a subject listed in this group")
            if substitute == replaced:
                self.err(where, "a subject cannot substitute for itself")
            pair = (str(substitute), str(replaced))
            if pair in seen:
                self.err(where, "duplicate substitution")
            seen.add(pair)
            self.basis(entry, where, required=True)

    def references(self, value: Any, path: str, subjects: List[str], wildcard: bool) -> None:
        entries = self.items(value, path, 1, LIMITS["references"])
        if wildcard and entries:
            self.err(path, "a wildcard group cannot declare published references")
            return
        seen = set()
        for index, entry in enumerate(entries):
            where = f"{path}[{index}]"
            if not self.fields(entry, where, ("text", "status"),
                               ("historical_subject_id", "candidate_subject_ids", "note")):
                continue
            if not self.text(entry.get("text"), f"{where}.text"):
                continue
            key = normalize_text(entry["text"])
            if key in seen:
                self.err(f"{where}.text", "duplicate published reference")
            seen.add(key)
            if "note" in entry:
                self.text(entry["note"], f"{where}.note")
            match = self.catalogue.match_subject(entry["text"])
            status = entry.get("status")
            if status == REFERENCE_HISTORICAL:
                historical_id = entry.get("historical_subject_id")
                if not isinstance(historical_id, str) or historical_id not in self.catalogue.historical:
                    self.err(f"{where}.historical_subject_id", "must be a historical subject of the catalogue")
                elif match.status != HISTORICAL_SUBJECT or match.historical_id != historical_id:
                    self.err(f"{where}.text", "must be a name of that historical subject")
                if entry.get("candidate_subject_ids"):
                    self.err(f"{where}.candidate_subject_ids",
                             "a historical subject is never mapped to another subject")
            elif status == REFERENCE_UNMAPPED:
                if "historical_subject_id" in entry:
                    self.err(f"{where}.historical_subject_id", "only historical references have one")
                if match.status == MATCHED:
                    self.err(f"{where}.text", f"is a recognised subject ({match.subject_id}); "
                                              "list its identifier in subjects instead")
                elif match.status == HISTORICAL_SUBJECT:
                    self.err(f"{where}.status", "is a historical subject; use status 'historical'")
                if "note" not in entry:
                    self.err(f"{where}.note", "an unmapped reference must explain why it is unmapped")
                candidates = self.items(entry.get("candidate_subject_ids", []), f"{where}.candidate_subject_ids",
                                        0, LIMITS["candidates"])
                for c_index, candidate in enumerate(candidates):
                    c_where = f"{where}.candidate_subject_ids[{c_index}]"
                    if not isinstance(candidate, str) or candidate not in self.catalogue.subjects:
                        self.err(c_where, "must be an active subject identifier")
                    elif candidate in subjects:
                        self.err(c_where, "is already listed in this group's subjects")
                if len(set(map(str, candidates))) != len(candidates):
                    self.err(f"{where}.candidate_subject_ids", "must not repeat a subject")
            else:
                self.err(f"{where}.status", "must be 'historical' or 'unmapped'")

    def any_of(self, item: Dict[str, Any], path: str, ids: Set[str]) -> List[List[Tuple[_Slot, bool]]]:
        """The alternatives (each a list of (slot, exclusive)), or [] if invalid."""
        if not self.fields(item, path, ("id", "any_of"), ("label",) + _BASIS):
            return []
        self.unique_id(item.get("id"), f"{path}.id", ids)
        if "label" in item:
            self.text(item["label"], f"{path}.label")
        self.basis(item, path, required=False)
        alternatives = self.items(item.get("any_of"), f"{path}.any_of", 2, LIMITS["alternatives"])
        result: List[List[Tuple[_Slot, bool]]] = []
        signatures = []
        for a_index, alternative in enumerate(alternatives):
            a_path = f"{path}.any_of[{a_index}]"
            groups = self.items(alternative, a_path, 1, LIMITS["alternative_groups"])
            slots: List[Tuple[_Slot, bool]] = []
            signature = []
            for g_index, group in enumerate(groups):
                g_path = f"{a_path}[{g_index}]"
                if isinstance(group, dict) and "any_of" in group:
                    self.err(g_path, "an any-of cannot be nested inside an any-of")
                    continue
                checked = self.group(group, g_path, ids)
                if checked:
                    slots.append((checked[1], checked[2]))
                    signature.append((checked[1].subjects, group.get("min_grade"), checked[1].count, checked[2]))
            key = sorted(signature, key=repr)
            if groups and key in signatures:
                self.err(a_path, "duplicates another alternative")
            signatures.append(key)
            result.append(slots)
        return result

    # ------------------------------------------------------------------------------------------- pathways
    def pathway(self, pathway: Any, path: str, pathway_ids: Set[str]) -> Set[str]:
        """Validates one SPM pathway; returns the item and condition IDs it declares."""
        ids: Set[str] = set()
        if not self.fields(pathway, path, ("id", "label", "requirements", "conditions"),
                           ("min_credits", "min_at_grade", "bridging", "notes", "review_only") + _BASIS):
            return ids
        # Student Batch 3 (MIMET-2): a published route that, when satisfied, means "admissions review" only.
        # Optional and backward compatible (schema version 1); when present it must be exactly true and the route
        # must be explained in `notes`. A review-only pathway can never produce an eligibility claim.
        if "review_only" in pathway:
            if pathway["review_only"] is not True:
                self.err(f"{path}.review_only", "must be true when present")
            if "notes" not in pathway:
                self.err(f"{path}.notes", "a review-only pathway must explain the review in notes")
        self.unique_id(pathway.get("id"), f"{path}.id", pathway_ids)
        self.text(pathway.get("label"), f"{path}.label")
        if "notes" in pathway:
            self.text(pathway["notes"], f"{path}.notes")
        self.basis(pathway, path, required=True)
        if "min_credits" in pathway:
            self.count(pathway["min_credits"], f"{path}.min_credits")
        if "min_at_grade" in pathway:
            entries = self.items(pathway["min_at_grade"], f"{path}.min_at_grade", 1, LIMITS["min_at_grade"])
            grades = []
            for index, entry in enumerate(entries):
                where = f"{path}.min_at_grade[{index}]"
                if self.fields(entry, where, ("min_grade", "count")):
                    self.grade(entry.get("min_grade"), f"{where}.min_grade")
                    self.count(entry.get("count"), f"{where}.count")
                    grades.append(entry.get("min_grade"))
            if len(set(map(str, grades))) != len(grades):
                self.err(f"{path}.min_at_grade", "must not repeat a grade")

        requirements = self.items(pathway.get("requirements"), f"{path}.requirements", 0, LIMITS["requirements"])
        fixed: List[Tuple[_Slot, bool]] = []
        choices: List[List[List[Tuple[_Slot, bool]]]] = []
        for index, item in enumerate(requirements):
            where = f"{path}.requirements[{index}]"
            if isinstance(item, dict) and "any_of" in item:
                alternatives = self.any_of(item, where, ids)
                if alternatives:
                    choices.append(alternatives)
            else:
                checked = self.group(item, where, ids)
                if checked:
                    fixed.append((checked[1], checked[2]))
        if len(choices) > MAX_ANY_OF_PER_PATHWAY:
            self.err(f"{path}.requirements", f"at most {MAX_ANY_OF_PER_PATHWAY} any-of items per pathway")
        if not requirements and "min_credits" not in pathway and "min_at_grade" not in pathway:
            self.err(path, "has no academic requirement (an empty pathway would match every student)")

        conditions = self.items(pathway.get("conditions"), f"{path}.conditions", 0, LIMITS["conditions"])
        for index, condition in enumerate(conditions):
            where = f"{path}.conditions[{index}]"
            if not self.fields(condition, where, ("id", "kind", "text"), _BASIS):
                continue
            self.unique_id(condition.get("id"), f"{where}.id", ids)
            if condition.get("kind") not in CONDITION_KINDS:
                self.err(f"{where}.kind", f"must be one of {', '.join(CONDITION_KINDS)}")
            self.text(condition.get("text"), f"{where}.text")
            self.basis(condition, where, required=True)
        if "bridging" in pathway:
            where = f"{path}.bridging"
            if self.fields(pathway["bridging"], where, ("text",), _BASIS):
                self.text(pathway["bridging"].get("text"), f"{where}.text")
                self.basis(pathway["bridging"], where, required=True)

        if len(choices) <= MAX_ANY_OF_PER_PATHWAY:
            for combination in itertools.product(*choices) if choices else [()]:
                slots = [slot for slot, exclusive in fixed if exclusive]
                for alternative in combination:
                    slots += [slot for slot, exclusive in alternative if exclusive]
                self.check_distinct_allocation(slots, path)
        return ids

    def check_distinct_allocation(self, slots: List[_Slot], path: str) -> None:
        """Hall's condition: every set of exclusive groups needs at least as many distinct listed subjects as slots.
        Exact for feasibility (a student holding every subject); evaluates no student."""
        if len(slots) > MAX_EXCLUSIVE_GROUPS:
            self.err(path, f"at most {MAX_EXCLUSIVE_GROUPS} exclusive groups per combination of alternatives")
            return
        everything = frozenset(self.catalogue.subjects)
        for size in range(2, len(slots) + 1):
            for subset in itertools.combinations(slots, size):
                union = frozenset().union(*(everything if s.subjects is None else s.subjects for s in subset))
                needed = sum(s.count for s in subset)
                if needed > len(union):
                    names = ", ".join(sorted(s.item_id for s in subset))
                    message = (f"exclusive groups {names} need {needed} distinct subjects "
                               f"but only {len(union)} are available")
                    if message not in self.reported:
                        self.reported.add(message)
                        self.err(path, message)
                    return

    # ------------------------------------------------------------------------------------------- document
    def document(self, data: Any) -> None:
        if not isinstance(data, dict):
            self.err("eligibility", "must be an object")
            return
        version = data.get("schema_version")
        if not _is_int(version) or version not in SUPPORTED_SCHEMA_VERSIONS:
            self.err("eligibility.schema_version", f"unsupported schema version (supported: {SUPPORTED_SCHEMA_VERSIONS})")
            return                                    # an unknown version is never interpreted
        self.fields(data, "eligibility", _TOP_REQUIRED, _TOP_OPTIONAL)
        if "revision" in data and not (_is_int(data["revision"]) and data["revision"] >= 1):
            self.err("eligibility.revision", "must be a positive integer")
        if "notes" in data:
            self.text(data["notes"], "eligibility.notes")

        scope = data.get("scope")
        if self.fields(scope, "eligibility.scope", ("qualification", "from_exam_year")):
            if scope.get("qualification") != QUALIFICATION_SPM:
                self.err("eligibility.scope.qualification", "only SPM is supported")
            year = scope.get("from_exam_year")
            if not _is_int(year) or not SUPPORTED_FROM_EXAM_YEAR <= year <= 2100:
                self.err("eligibility.scope.from_exam_year", f"must be an exam year from {SUPPORTED_FROM_EXAM_YEAR}")

        # declarations first, so references can be checked
        source_kinds: List[str] = []
        for index, source in enumerate(self.items(data.get("sources"), "eligibility.sources", 1, LIMITS["sources"])):
            where = f"eligibility.sources[{index}]"
            if not self.fields(source, where, ("id", "kind", "title"), ("reference", "url", "as_at", "accessed", "notes")):
                continue
            self.unique_id(source.get("id"), f"{where}.id", self.sources)
            if source.get("kind") not in SOURCE_KINDS:
                self.err(f"{where}.kind", f"must be one of {', '.join(SOURCE_KINDS)}")
            source_kinds.append(source.get("kind"))
            for name in ("title", "reference", "notes"):
                if name in source:
                    self.text(source[name], f"{where}.{name}")
            url = source.get("url")
            if "url" in source and not (isinstance(url, str) and url.startswith("https://") and len(url) > 8
                                        and len(url) <= MAX_TEXT_LENGTH and not any(c.isspace() for c in url)):
                self.err(f"{where}.url", "must be an https link")
            for name in ("as_at", "accessed"):
                if name in source and not _is_iso_date(source[name]):
                    self.err(f"{where}.{name}", "must be an ISO date (YYYY-MM-DD)")

        for index, entry in enumerate(self.items(data.get("interpretations", []), "eligibility.interpretations",
                                                 0, LIMITS["interpretations"])):
            where = f"eligibility.interpretations[{index}]"
            if not self.fields(entry, where, ("id", "text", "approved_by", "approved_on"), ("decision",)):
                continue
            self.unique_id(entry.get("id"), f"{where}.id", self.interpretations)
            self.text(entry.get("text"), f"{where}.text")
            if "decision" in entry:
                self.ident(entry["decision"], f"{where}.decision")
            if entry.get("approved_by") != OWNER:
                self.err(f"{where}.approved_by", "must be 'project_owner'")
            if not _is_iso_date(entry.get("approved_on")):
                self.err(f"{where}.approved_on", "must be an ISO date (YYYY-MM-DD)")

        verification = data.get("verification")
        status = None
        if self.fields(verification, "eligibility.verification", ("status",), ("notes",) + _BASIS):
            status = verification.get("status")
            if status not in VERIFICATION_STATUSES:
                self.err("eligibility.verification.status", f"must be one of {', '.join(VERIFICATION_STATUSES)}")
            if "notes" in verification:
                self.text(verification["notes"], "eligibility.verification.notes")
            self.basis(verification, "eligibility.verification", required=False)

        applicability = data.get("applicability")
        if self.fields(applicability, "eligibility.applicability", ("status",), ("intakes", "notes")):
            if applicability.get("status") not in APPLICABILITY_STATUSES:
                self.err("eligibility.applicability.status", "must be 'confirmed' or 'unconfirmed'")
            intakes = self.items(applicability.get("intakes", []), "eligibility.applicability.intakes",
                                 0, LIMITS["intakes"])
            for index, intake in enumerate(intakes):
                if not isinstance(intake, str) or len(intake) > 40 or not _INTAKE_RE.fullmatch(intake):
                    self.err(f"eligibility.applicability.intakes[{index}]", "must be an intake identifier")
            if len(set(map(str, intakes))) != len(intakes):
                self.err("eligibility.applicability.intakes", "must not repeat an intake")
            if applicability.get("status") == "confirmed" and not intakes:
                self.err("eligibility.applicability.intakes", "confirmed applicability must name its intakes")
            if "notes" in applicability:
                self.text(applicability["notes"], "eligibility.applicability.notes")

        pathway_ids: Set[str] = set()
        declared: Set[str] = set()
        pathways = self.items(data.get("pathways"), "eligibility.pathways", 0, LIMITS["pathways"])
        for index, pathway in enumerate(pathways):
            declared |= self.pathway(pathway, f"eligibility.pathways[{index}]", pathway_ids)
        overlap = pathway_ids & declared
        if overlap:
            self.err("eligibility.pathways", f"pathway and item identifiers overlap: {sorted(overlap)}")

        route_ids: Set[str] = set()
        routes = self.items(data.get("other_routes", []), "eligibility.other_routes", 0, LIMITS["other_routes"])
        for index, route in enumerate(routes):
            where = f"eligibility.other_routes[{index}]"
            if not self.fields(route, where, ("id", "qualification", "text", "source_ids")):
                continue
            self.unique_id(route.get("id"), f"{where}.id", route_ids)
            if route.get("qualification") not in OTHER_ROUTE_QUALIFICATIONS:
                self.err(f"{where}.qualification", "must be a known non-SPM qualification")
            self.text(route.get("text"), f"{where}.text")
            self.basis(route, where, required=True)

        unresolved_ids: Set[str] = set()
        unresolved = self.items(data.get("unresolved", []), "eligibility.unresolved", 0, LIMITS["unresolved"])
        kinds = []
        for index, entry in enumerate(unresolved):
            where = f"eligibility.unresolved[{index}]"
            if not self.fields(entry, where, ("id", "kind", "text"), ("decision", "refers_to")):
                continue
            self.unique_id(entry.get("id"), f"{where}.id", unresolved_ids)
            if entry.get("kind") not in UNRESOLVED_KINDS:
                self.err(f"{where}.kind", f"must be one of {', '.join(UNRESOLVED_KINDS)}")
            kinds.append(entry.get("kind"))
            self.text(entry.get("text"), f"{where}.text")
            if "decision" in entry:
                self.ident(entry["decision"], f"{where}.decision")
            for r_index, ref in enumerate(self.items(entry.get("refers_to", []), f"{where}.refers_to", 0, LIMITS["ids"])):
                if not isinstance(ref, str) or ref not in pathway_ids | declared | route_ids:
                    self.err(f"{where}.refers_to[{r_index}]", "must name a pathway, requirement, condition or route")

        policy = data.get("general_policy")
        if pathways and policy is None:
            self.err("eligibility.general_policy", "is required for SPM pathways (the shared policy cannot be omitted)")
        if policy is not None and self.fields(policy, "eligibility.general_policy", ("id", "version")):
            expected = (self.policy or {}).get("policy_id"), (self.policy or {}).get("policy_version")
            if (policy.get("id"), policy.get("version")) != expected or not _is_int(policy.get("version")):
                self.err("eligibility.general_policy", f"must reference the current shared policy {expected[0]} "
                                                        f"version {expected[1]}")

        # consistency between verification status and content
        if status in ("verified", "provisional") and unresolved:
            self.err("eligibility.verification.status", f"'{status}' rules cannot have unresolved entries "
                                                         "(use 'incomplete' or 'source_conflict')")
        if status == "incomplete" and not unresolved:
            self.err("eligibility.unresolved", "incomplete rules must state what is unresolved")
        if status == "source_conflict" and "source_conflict" not in kinds:
            self.err("eligibility.unresolved", "source_conflict rules must record the conflict")
        if status == "verified" and "official" not in source_kinds:
            self.err("eligibility.verification.status", "verified rules need at least one official source")
        if status in ("verified", "provisional") and not pathways and not routes:
            self.err("eligibility.pathways", "verified or provisional rules need an SPM pathway or a recorded "
                                             "non-SPM route")


def validate_general_policy(data: Any, catalogue: Optional[SubjectCatalogue] = None) -> List[str]:
    """Every problem in the shared general direct-SPM policy (empty list if valid)."""
    v = _Validator(catalogue or load_catalogue(), None)
    if not v.fields(data, "policy", ("policy_id", "policy_version", "qualification", "from_exam_year", "status",
                                     "basis", "requirements")):
        return v.errors
    v.ident(data.get("policy_id"), "policy.policy_id")
    if not (_is_int(data.get("policy_version")) and data["policy_version"] >= 1):
        v.err("policy.policy_version", "must be a positive integer")
    if data.get("qualification") != QUALIFICATION_SPM:
        v.err("policy.qualification", "only SPM is supported")
    if not _is_int(data.get("from_exam_year")) or data["from_exam_year"] < SUPPORTED_FROM_EXAM_YEAR:
        v.err("policy.from_exam_year", f"must be an exam year from {SUPPORTED_FROM_EXAM_YEAR}")
    if data.get("status") != POLICY_STATUS:
        v.err("policy.status", "must be 'owner_policy'")
    basis = data.get("basis")
    if v.fields(basis, "policy.basis", ("decision", "approved_by", "approved_on", "text")):
        v.ident(basis.get("decision"), "policy.basis.decision")
        if basis.get("approved_by") != OWNER:
            v.err("policy.basis.approved_by", "must be 'project_owner'")
        if not _is_iso_date(basis.get("approved_on")):
            v.err("policy.basis.approved_on", "must be an ISO date (YYYY-MM-DD)")
        v.text(basis.get("text"), "policy.basis.text")
    ids: Set[str] = set()
    for index, group in enumerate(v.items(data.get("requirements"), "policy.requirements", 1, LIMITS["requirements"])):
        where = f"policy.requirements[{index}]"
        checked = v.group(group, where, ids, allow_basis=False, allow_references=False)
        if checked is None:
            continue
        if checked[2]:
            v.err(f"{where}.exclusive", "policy requirements are independent (never exclusive)")
        if checked[1].subjects is None:
            v.err(f"{where}.subjects", "policy requirements must name subjects (no wildcard)")
    return v.errors


@lru_cache(maxsize=1)
def load_general_policy() -> Dict[str, Any]:
    """The validated shared policy (a version-controlled reference file, loaded once per process)."""
    try:
        with open(POLICY_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise EligibilitySchemaError(f"the general policy could not be read ({type(exc).__name__})") from None
    errors = validate_general_policy(data)
    if errors:
        raise EligibilitySchemaError("; ".join(errors))
    return data


def validate_eligibility(data: Any, catalogue: Optional[SubjectCatalogue] = None,
                         policy: Optional[Dict[str, Any]] = None) -> List[str]:
    """Every problem in one eligibility object (empty list if valid). A valid object is well-formed; it is NOT a
    claim that its requirements are officially verified (see verification and applicability)."""
    v = _Validator(catalogue or load_catalogue(), policy if policy is not None else load_general_policy())
    v.document(data)
    return v.errors


def rule_state(data: Any, catalogue: Optional[SubjectCatalogue] = None,
               policy: Optional[Dict[str, Any]] = None) -> RuleState:
    """The rule state of a programme's eligibility object (data only; no student is evaluated). Missing or invalid
    objects are UNVERIFIED and are never partially interpreted."""
    if data is None:
        return RuleState(RULES_UNVERIFIED, "missing")
    if validate_eligibility(data, catalogue, policy):
        return RuleState(RULES_UNVERIFIED, "invalid")
    status = data["verification"]["status"]
    if status == "source_conflict":
        return RuleState(RULES_CONFLICT, "status")
    if status == "incomplete":
        return RuleState(RULES_INCOMPLETE, "status")
    if status == "unverified":
        return RuleState(RULES_UNVERIFIED, "status")
    if not data["pathways"]:
        return RuleState(RULES_NO_SPM_PATHWAY, "no_spm_pathway")
    if status == "verified" and data["applicability"]["status"] == "confirmed":
        return RuleState(RULES_VERIFIED, "status")
    return RuleState(RULES_PROVISIONAL, "status")


def allows_positive_claim(state: RuleState) -> bool:
    """Only verified or provisional rules may ever support a (labelled) academic match."""
    return state.state in POSITIVE_CLAIM_STATES
