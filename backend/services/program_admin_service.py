# backend/services/program_admin_service.py
"""
Admin programme management (Admin Batch 1). The only module that writes programme documents at runtime.

Reads (any Firebase mode; the routes require `admin: true`):
  list_programs(...)          every valid programme, archived included, with its structured rule state, plus the IDs
                              of invalid documents (IDs only)
  get_program(program_id)     one programme with its eligibility object, rule state, version token, relationships and
                              the operations currently allowed
  list_audit(program_id)      the programme's change history (programme_audit)

Writes (mounted only in Firebase emulator mode by routes/admin_programs.py):
  update_details     short_description, knowledge_context, campuses, link
  update_resources   the preparatory_guideline list (title, platform, subject, https link)
  update_intakes     application_intakes (tokens of the approved intake convention) with the source they come from
  update_eligibility the structured eligibility object (schema version 1)
  archive / reactivate  `status` only; never a deletion

Safeguards, applied to every write:
  * Stable document IDs; field-level `update()` of the named fields only, so every other field is preserved. There
    is no create, set or delete call in this module.
  * Optimistic concurrency: the caller sends the version token it read (the document's update time); the write
    carries a last-update-time precondition, so a concurrent change answers PROGRAM_CHANGED and nothing is written.
  * The whole prospective document must still pass the repository contract (normalize_program) and the Firestore
    storage checks (services/firestore_storage.py) before anything is sent.
  * A mandatory reason; an audit record (programme_audit/{operationId}) is created in the SAME atomic batch as the
    change, with the actor's uid, the changed fields and their before/after values.
  * Not editable here (originally because they drove the live legacy recommender, retired since Student Batch 3, or
    the catalogue identity; lifting the restriction is an owner decision, M5-1): title, level, categories,
    specialisation, the legacy criteria
    (min_spm_credits, min_*_grade, requires_science, min_requirements_text), programme_code, institute and the
    alternative pathways. Programme creation is not offered (a new programme would enter the live legacy
    recommender immediately; the same blocker keeps T101 out).
  * Structured eligibility: full schema validation; `verified` verification and `confirmed` applicability cannot be
    introduced here (they need an official-source review); existing sources and owner interpretations cannot be
    removed or altered (provenance); a change that makes the rules support a positive claim must be acknowledged
    explicitly; the revision is incremented by the server.
  * Reactivation requires a valid structured eligibility object and the 2027 catalogue metadata, so a programme that
    the reviewed catalogue does not cover cannot silently return to the recommenders.
Logs carry programme IDs, operation IDs and exception types only, never field values.
"""
import copy
import datetime
import json
import logging
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from google.api_core import exceptions as google_exceptions
from google.cloud.firestore import SERVER_TIMESTAMP
from google.cloud.firestore_v1.base_query import FieldFilter

from services import eligibility_schema as schema
from services import firestore_storage as storage
from services import program_repository as repository
from services.subject_catalogue import load_catalogue

logger = logging.getLogger(__name__)

AUDIT_COLLECTION = "programme_audit"
MANIFEST_PATH = Path(__file__).resolve().parent.parent / "data" / "catalogue" / "unikl_catalogue_2027_manifest.json"
WRITE_TIMEOUT_SECONDS = 30.0
MIN_REASON_LENGTH = 10
MAX_REASON_LENGTH = 500
MAX_RESOURCES = 30
MAX_SEARCH_LENGTH = 100
MAX_REPORTED_ERRORS = 50
MAX_AUDIT_ENTRIES = 50

EDITABLE_DETAIL_FIELDS = ("short_description", "knowledge_context", "campuses", "link")
LEGACY_CRITERIA_FIELDS = ("min_spm_credits", "min_math_grade", "min_bm_grade", "min_bi_grade", "requires_science",
                          "min_requirements_text")
RULE_STATES = (schema.RULES_VERIFIED, schema.RULES_PROVISIONAL, schema.RULES_UNVERIFIED, schema.RULES_INCOMPLETE,
               schema.RULES_CONFLICT, schema.RULES_NO_SPM_PATHWAY)

OPERATIONS = ("update_details", "update_resources", "update_intakes", "update_eligibility", "archive", "reactivate",
              "create_draft", "update_draft", "withdraw_draft", "publish_draft",   # drafts: program_draft_service
              "publish")                                                             # M5-2: a published draft
MAX_COMBINED_AUDIT_ENTRIES = 200

# Error codes (routes/admin_programs.py maps them to HTTP statuses and fixed messages).
PROGRAM_NOT_FOUND = "PROGRAM_NOT_FOUND"
PROGRAM_INVALID = "PROGRAM_INVALID"
PROGRAM_CHANGED = "PROGRAM_CHANGED"
NO_CHANGES = "NO_CHANGES"
VALIDATION_FAILED = "VALIDATION_FAILED"
OPERATION_BLOCKED = "OPERATION_BLOCKED"
PROGRAM_SERVICE_UNAVAILABLE = "PROGRAM_SERVICE_UNAVAILABLE"
WRITE_OUTCOME_UNKNOWN = "WRITE_OUTCOME_UNKNOWN"


class ProgramAdminError(Exception):
    def __init__(self, code: str, reasons: Optional[List[str]] = None):
        super().__init__(code)
        self.code = code
        self.reasons = list(reasons or [])[:MAX_REPORTED_ERRORS]


@lru_cache(maxsize=1)
def intake_tokens() -> Tuple[str, ...]:
    """The approved intake tokens (manifest intake_convention, owner decision INT-1), in convention order."""
    try:
        with open(MANIFEST_PATH, "r", encoding="utf-8") as handle:
            tokens = json.load(handle)["intake_convention"]["tokens"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.error("Intake convention unavailable: %s", type(exc).__name__)
        raise ProgramAdminError(PROGRAM_SERVICE_UNAVAILABLE) from None
    if not isinstance(tokens, list) or not tokens or not all(isinstance(t, str) for t in tokens):
        raise ProgramAdminError(PROGRAM_SERVICE_UNAVAILABLE)
    return tuple(tokens)


# ------------------------------------------------------------------------------------------------ helpers
def _unavailable(label: str, exc: Exception) -> ProgramAdminError:
    logger.error("Programme admin %s unavailable: %s", label, type(exc).__name__)
    return ProgramAdminError(PROGRAM_SERVICE_UNAVAILABLE)


def version_token(snapshot: Any) -> Optional[str]:
    """The document's update time at full precision; the client returns it unchanged with a write."""
    value = getattr(snapshot, "update_time", None)
    if value is None:
        return None
    if hasattr(value, "rfc3339"):
        return value.rfc3339()
    return value.isoformat() if isinstance(value, datetime.datetime) else None


def _iso(value: Any) -> Optional[str]:
    if isinstance(value, datetime.datetime):
        return value.astimezone(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
    return None


def rule_summary(eligibility: Any) -> Dict[str, Any]:
    """Rule state of a stored eligibility object, with its validation errors (paths and messages only)."""
    if eligibility is None:
        return {"state": schema.RULES_UNVERIFIED, "reason": "missing", "revision": None,
                "verification_status": None, "applicability_status": None, "errors": []}
    try:
        errors = schema.validate_eligibility(eligibility)
        state = schema.rule_state(eligibility)
    except schema.EligibilitySchemaError as exc:          # the shared policy or catalogue could not be loaded
        raise _unavailable("rule validation", exc) from None
    valid = not errors
    revision = eligibility.get("revision") if isinstance(eligibility, dict) else None
    return {
        "state": state.state,
        "reason": state.reason,
        "revision": revision if type(revision) is int else None,
        "verification_status": eligibility["verification"]["status"] if valid else None,
        "applicability_status": eligibility["applicability"]["status"] if valid else None,
        "errors": errors[:MAX_REPORTED_ERRORS],
    }


def _snapshot(program_id: str) -> Any:
    if not repository.is_valid_program_id(program_id):
        raise ProgramAdminError(PROGRAM_NOT_FOUND)
    try:
        snapshot = repository._collection().document(program_id).get()
    except repository.ProgramRepositoryUnavailable:
        raise ProgramAdminError(PROGRAM_SERVICE_UNAVAILABLE) from None
    except Exception as exc:
        raise _unavailable("read", exc) from None
    if not getattr(snapshot, "exists", False):
        raise ProgramAdminError(PROGRAM_NOT_FOUND)
    return snapshot


def _normalized(program_id: str, data: Any) -> Dict[str, Any]:
    try:
        return repository.normalize_program(program_id, data, include_eligibility=True)
    except repository.InvalidProgramDocument as exc:
        raise ProgramAdminError(PROGRAM_INVALID, [str(exc)]) from None


def _all_programs() -> repository.ProgramListing:
    try:
        return repository.list_programs(include_archived=True, include_eligibility=True)
    except repository.ProgramRepositoryUnavailable:
        raise ProgramAdminError(PROGRAM_SERVICE_UNAVAILABLE) from None


_MONTHS = {"JAN": "January", "FEB": "February", "MAR": "March", "APR": "April", "MAY": "May", "JUN": "June",
           "JUL": "July", "AUG": "August", "SEP": "September", "OCT": "October", "NOV": "November", "DEC": "December"}


def intake_label(token: str) -> str:
    """'2027-JAN-FEB' -> 'January/February 2027' (display only; unknown tokens unchanged)."""
    parts = token.split("-") if isinstance(token, str) else []
    if len(parts) in (2, 3) and parts[0].isdigit() and all(p in _MONTHS for p in parts[1:]):
        return f"{'/'.join(_MONTHS[p] for p in parts[1:])} {parts[0]}"
    return str(token)


def _intake_warnings(program: Dict[str, Any], eligibility: Any, summary: Dict[str, Any]) -> List[str]:
    warnings = []
    intakes = program.get("application_intakes")
    if program["status"] == repository.STATUS_ACTIVE and not intakes:
        warnings.append("No application intakes are recorded, so the new recommendations would list this programme "
                        "as availability unconfirmed.")
    if intakes and not summary["errors"] and isinstance(eligibility, dict):
        covered = set(eligibility["applicability"].get("intakes", []))
        missing = [token for token in intakes if token not in covered]
        if missing:
            warnings.append("The eligibility rules are not marked as applying to these intakes, so they need review "
                            f"before the new recommendations can use them: {', '.join(map(intake_label, missing))}.")
    return warnings


def _reactivation_blockers(program: Dict[str, Any], summary: Dict[str, Any]) -> List[str]:
    reasons = []
    if program["status"] != repository.STATUS_ARCHIVED:
        reasons.append("Only an archived programme can be reactivated.")
    if summary["reason"] == "missing":
        reasons.append("A structured eligibility object is required (this programme is not in the reviewed "
                       "catalogue).")
    elif summary["errors"]:
        reasons.append("The structured eligibility object is not valid.")
    for name, label in (("programme_code", "programme code"), ("institute", "institute")):
        if not program.get(name):
            reasons.append(f"The official {label} is missing (2027 catalogue metadata).")
    if not program.get("application_intakes"):
        reasons.append("At least one application intake is required.")
    return reasons


def _allowed_actions(program: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    archive = [] if program["status"] == repository.STATUS_ACTIVE else ["Only an active programme can be archived."]
    reactivate = _reactivation_blockers(program, summary)
    return {"archive": {"allowed": not archive, "reasons": archive},
            "reactivate": {"allowed": not reactivate, "reasons": reactivate}}


# ------------------------------------------------------------------------------------------------ reads
def reference_data() -> Dict[str, Any]:
    """Controlled values for the admin forms (no Firestore access)."""
    try:
        catalogue = load_catalogue()
    except Exception as exc:
        raise _unavailable("subject catalogue", exc) from None
    subjects = sorted(({"id": sid, "name": subject["name_ms"]} for sid, subject in catalogue.subjects.items()),
                      key=lambda s: s["name"].casefold())
    return {
        "intake_tokens": list(intake_tokens()),
        "institutes": list(repository.INSTITUTES),
        "levels": list(repository.LEVELS),
        "verification_statuses": list(schema.VERIFICATION_STATUSES),
        "editable_verification_statuses": [s for s in schema.VERIFICATION_STATUSES if s != "verified"],
        "subjects": subjects,
        "max_resources": MAX_RESOURCES,
        "min_reason_length": MIN_REASON_LENGTH,
        "max_reason_length": MAX_REASON_LENGTH,
    }


def _summary_item(program: Dict[str, Any]) -> Dict[str, Any]:
    summary = rule_summary(program.get("eligibility"))
    return {
        "program_id": program["program_id"],
        "title": program["title"],
        "level": program["level"],
        "status": program["status"],
        "programme_code": program.get("programme_code"),
        "institute": program.get("institute"),
        "application_intakes": program.get("application_intakes"),
        "resource_count": len(program["preparatory_guideline"]),
        "rule_state": summary["state"],
        "rules_present": program.get("eligibility") is not None,     # display only
        "verification_status": summary["verification_status"],
    }


def list_programs(search: Optional[str] = None, level: Optional[str] = None, status: Optional[str] = None,
                  institute: Optional[str] = None, rule_state: Optional[str] = None) -> Dict[str, Any]:
    """Every valid programme (archived included), filtered, ordered by title then ID; plus catalogue counts."""
    listing = _all_programs()
    items = [_summary_item(program) for program in listing.programs]
    counts = {
        "total": len(items) + len(listing.invalid_ids),
        "active": sum(1 for item in items if item["status"] == repository.STATUS_ACTIVE),
        "archived": sum(1 for item in items if item["status"] == repository.STATUS_ARCHIVED),
        "invalid": len(listing.invalid_ids),
        "rule_states": {state: sum(1 for item in items if item["rule_state"] == state) for state in RULE_STATES},
    }
    needle = " ".join((search or "").split()).casefold()[:MAX_SEARCH_LENGTH]

    def keep(item: Dict[str, Any]) -> bool:
        if needle and not any(needle in str(item[name] or "").casefold()
                              for name in ("title", "program_id", "programme_code", "institute")):
            return False
        return ((level is None or item["level"] == level) and (status is None or item["status"] == status)
                and (institute is None or item["institute"] == institute)
                and (rule_state is None or item["rule_state"] == rule_state))

    filtered = [item for item in items if keep(item)]
    return {"items": filtered, "count": len(filtered), "counts": counts, "invalid_ids": list(listing.invalid_ids)}


def get_program(program_id: str) -> Dict[str, Any]:
    """One programme (archived included) for administration. No administrator uid is stored on the (publicly
    readable) programme document or returned; who changed what is in programme_audit."""
    snapshot = _snapshot(program_id)
    data = snapshot.to_dict()
    full = _normalized(program_id, data)
    eligibility = full.pop("eligibility", None)
    summary = rule_summary(eligibility)
    others = {p["program_id"]: p for p in _all_programs().programs if p["program_id"] != program_id}
    alternatives = [{"program_id": alt, "title": others[alt]["title"] if alt in others else None,
                     "status": others[alt]["status"] if alt in others else "missing"}
                    for alt in full["alternative_pathway_ids"]]
    referenced_by = [{"program_id": p["program_id"], "title": p["title"], "status": p["status"]}
                     for p in others.values() if program_id in p["alternative_pathway_ids"]]
    referenced_by.sort(key=lambda p: (p["title"].casefold(), p["program_id"]))
    return {
        "program": full,
        "eligibility": eligibility,
        "rules": summary,
        "version": version_token(snapshot),
        "updated_at": _iso((data or {}).get("updated_at")),
        "alternatives": alternatives,
        "referenced_by": referenced_by,
        "actions": _allowed_actions(full, summary),
        "warnings": _intake_warnings(full, eligibility, summary),
        "intake_tokens": list(intake_tokens()),
    }


def _audit_entry(record: Dict[str, Any], viewer_uid: Optional[str]) -> Dict[str, Any]:
    """An allow-listed view of one audit record: no uid (only `by_you`), no before/after values."""
    return {
        "operation_id": str(record.get("operationId", "")),
        "program_id": record.get("programId") if isinstance(record.get("programId"), str) else None,
        "target": "draft" if record.get("target") == "draft" else "programme",
        "operation": record.get("operation") if record.get("operation") in OPERATIONS else "unknown",
        "by_you": bool(viewer_uid) and record.get("actorUid") == viewer_uid,
        "reason": record.get("reason") if isinstance(record.get("reason"), str) else None,
        "changed_fields": [f for f in record.get("changedFields") or [] if isinstance(f, str)],
        "recorded_at": _iso(record.get("recordedAt")),
        "status_before": record.get("statusBefore") if isinstance(record.get("statusBefore"), str) else None,
        "status_after": record.get("statusAfter") if isinstance(record.get("statusAfter"), str) else None,
        "rule_state_before": record.get("ruleStateBefore") if isinstance(record.get("ruleStateBefore"), str) else None,
        "rule_state_after": record.get("ruleStateAfter") if isinstance(record.get("ruleStateAfter"), str) else None,
    }


def _newest_first(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    epoch = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
    return sorted(records, key=lambda r: r.get("recordedAt") if isinstance(r.get("recordedAt"), datetime.datetime)
                  else epoch, reverse=True)


def list_audit(program_id: str, viewer_uid: Optional[str] = None) -> List[Dict[str, Any]]:
    """The programme's change history, newest first (at most MAX_AUDIT_ENTRIES). The stored records keep the actor's
    uid; responses say only whether the viewer made each change."""
    if not repository.is_valid_program_id(program_id):
        raise ProgramAdminError(PROGRAM_NOT_FOUND)
    try:
        query = repository._get_db().collection(AUDIT_COLLECTION).where(
            filter=FieldFilter("programId", "==", program_id))
        records = [snapshot.to_dict() or {} for snapshot in query.stream()]
    except Exception as exc:
        raise _unavailable("audit read", exc) from None
    return [_audit_entry(r, viewer_uid) for r in _newest_first(records)[:MAX_AUDIT_ENTRIES]]


def list_all_audit(viewer_uid: Optional[str], operation: Optional[str] = None, target: Optional[str] = None,
                   search: Optional[str] = None, mine: bool = False, since: Optional[str] = None,
                   until: Optional[str] = None, extra_titles: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """Combined programme and draft change history, newest first, filtered; at most MAX_COMBINED_AUDIT_ENTRIES.
    `since` / `until` are ISO dates (inclusive, UTC). Search covers programme ID, title and reason. `extra_titles`
    (draft titles, supplied by the caller) names entries whose ID is not a programme."""
    try:
        records = [s.to_dict() or {} for s in repository._get_db().collection(AUDIT_COLLECTION).stream()]
    except Exception as exc:
        raise _unavailable("audit read", exc) from None
    titles = {**(extra_titles or {}), **{p["program_id"]: p["title"] for p in _all_programs().programs}}
    needle = " ".join((search or "").split()).casefold()[:MAX_SEARCH_LENGTH]
    start = datetime.datetime.fromisoformat(f"{since}T00:00:00+00:00") if since else None
    end = datetime.datetime.fromisoformat(f"{until}T00:00:00+00:00") + datetime.timedelta(days=1) if until else None
    entries = []
    for record in _newest_first(records):
        entry = _audit_entry(record, viewer_uid)
        entry["program_title"] = titles.get(entry["program_id"])
        at = record.get("recordedAt")
        if operation and entry["operation"] != operation:
            continue
        if target and entry["target"] != target:
            continue
        if mine and not entry["by_you"]:
            continue
        if (start or end) and not isinstance(at, datetime.datetime):
            continue
        if (start and at < start) or (end and at >= end):
            continue
        if needle and not any(needle in str(value or "").casefold()
                              for value in (entry["program_id"], entry["program_title"], entry["reason"])):
            continue
        entries.append(entry)
    return {"entries": entries[:MAX_COMBINED_AUDIT_ENTRIES], "count": len(entries),
            "truncated": len(entries) > MAX_COMBINED_AUDIT_ENTRIES}


# ------------------------------------------------------------------------------------------------ overviews (M5, M6)
def criteria_overview() -> Dict[str, Any]:
    """Cross-programme view of the structured rules and the (read-only) legacy criteria. Read-only."""
    items = []
    for program in _all_programs().programs:
        eligibility = program.get("eligibility")
        summary = rule_summary(eligibility)
        valid = isinstance(eligibility, dict) and not summary["errors"]
        pathways = eligibility["pathways"] if valid else []
        items.append({
            "program_id": program["program_id"], "title": program["title"], "level": program["level"],
            "status": program["status"], "programme_code": program.get("programme_code"),
            "institute": program.get("institute"), "rule_state": summary["state"], "revision": summary["revision"],
            "verification_status": summary["verification_status"],
            "applicability_status": summary["applicability_status"],
            "applicability_intakes": list(eligibility["applicability"].get("intakes", [])) if valid else [],
            "application_intakes": program.get("application_intakes") or [],
            "pathway_count": len(pathways),
            "min_credits": sorted({p["min_credits"] for p in pathways if "min_credits" in p}),
            "condition_kinds": sorted({c["kind"] for p in pathways for c in p.get("conditions", [])}),
            "has_bridging": any("bridging" in p for p in pathways),
            "unresolved_count": len(eligibility.get("unresolved", [])) if valid else 0,
            "other_route_count": len(eligibility.get("other_routes", [])) if valid else 0,
            "source_count": len(eligibility.get("sources", [])) if valid else 0,
            "error_count": len(summary["errors"]),
            "legacy": {name: program[name] for name in LEGACY_CRITERIA_FIELDS},
        })
    counts = {state: sum(1 for i in items if i["rule_state"] == state) for state in RULE_STATES}
    return {"items": items, "count": len(items), "rule_states": counts,
            "with_errors": sum(1 for i in items if i["error_count"]),
            "with_unresolved": sum(1 for i in items if i["unresolved_count"])}


def resources_overview() -> Dict[str, Any]:
    """Every preparation resource across programmes, with cross-programme checks. Read-only (no link is fetched)."""
    programs = _all_programs().programs
    by_link: Dict[str, List[str]] = {}
    for program in programs:
        for resource in program["preparatory_guideline"]:
            by_link.setdefault(resource["link"], []).append(program["program_id"])
    items = []
    for program in programs:
        for index, resource in enumerate(program["preparatory_guideline"]):
            shared = sorted(set(by_link[resource["link"]]) - {program["program_id"]})
            items.append({"program_id": program["program_id"], "program_title": program["title"],
                          "program_status": program["status"], "index": index, **resource,
                          "shared_with": shared})
    platforms: Dict[str, int] = {}
    subjects: Dict[str, int] = {}
    for item in items:
        platforms[item["platform"]] = platforms.get(item["platform"], 0) + 1
        subjects[item["subject"]] = subjects.get(item["subject"], 0) + 1
    return {
        "items": items, "count": len(items),
        "programmes_without_resources": [p["program_id"] for p in programs
                                         if p["status"] == repository.STATUS_ACTIVE and not p["preparatory_guideline"]],
        "shared_links": sum(1 for programmes in by_link.values() if len(set(programmes)) > 1),
        "platforms": dict(sorted(platforms.items())), "subjects": dict(sorted(subjects.items())),
    }


# ------------------------------------------------------------------------------------------------ writes
def _check_reason(reason: Any) -> str:
    text = " ".join(reason.split()) if isinstance(reason, str) else ""
    if not MIN_REASON_LENGTH <= len(text) <= MAX_REASON_LENGTH:
        raise ProgramAdminError(VALIDATION_FAILED, [f"reason: must be {MIN_REASON_LENGTH} to {MAX_REASON_LENGTH} "
                                                    "characters"])
    return text


def _clean_text(value: Any, name: str, errors: List[str], maximum: int = repository.MAX_TEXT_LENGTH) -> Any:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > maximum:
        errors.append(f"{name}: must be a non-empty text of at most {maximum} characters")
        return value
    return value.strip()


def _is_today_or_earlier(iso_date: str) -> bool:
    # One day of tolerance for time zones (Malaysia is UTC+8).
    return datetime.date.fromisoformat(iso_date) <= datetime.datetime.now(datetime.timezone.utc).date() \
        + datetime.timedelta(days=1)


Builder = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]


def _prepare(program_id: str, expected_version: Any, build: Builder) -> Dict[str, Any]:
    """Reads the programme, checks the version and builds the changed fields. Writes nothing."""
    snapshot = _snapshot(program_id)
    if not isinstance(expected_version, str) or expected_version != version_token(snapshot):
        raise ProgramAdminError(PROGRAM_CHANGED)
    data = snapshot.to_dict() or {}
    current = _normalized(program_id, data)
    updates = build(current, data)
    changed = {name: value for name, value in updates.items() if data.get(name) != value}
    if not changed:
        raise ProgramAdminError(NO_CHANGES)
    prospective = {**data, **changed}
    try:
        repository.normalize_program(program_id, prospective)
    except repository.InvalidProgramDocument as exc:
        raise ProgramAdminError(VALIDATION_FAILED, [str(exc)]) from None
    issues = storage.document_issues(prospective, program_id, repository.PROGRAMS_COLLECTION)
    if issues:
        raise ProgramAdminError(VALIDATION_FAILED, storage.describe(issues, program_id))
    return {"snapshot": snapshot, "data": data, "current": current, "changed": changed}


def _commit(program_id: str, operation: str, actor_uid: str, reason: str, prepared: Dict[str, Any]) -> str:
    data, changed = prepared["data"], prepared["changed"]
    operation_id = uuid.uuid4().hex
    rules_before = rule_summary(data.get("eligibility"))["state"]
    rules_after = rule_summary(changed["eligibility"])["state"] if "eligibility" in changed else rules_before
    audit = {
        "operationId": operation_id,
        "programId": program_id,
        "operation": operation,
        "actorUid": actor_uid,
        "reason": reason,
        "changedFields": sorted(changed),
        "before": {name: copy.deepcopy(data.get(name)) for name in sorted(changed)},
        "after": copy.deepcopy(changed),
        "statusBefore": data.get("status"),
        "statusAfter": changed.get("status", data.get("status")),
        "ruleStateBefore": rules_before,
        "ruleStateAfter": rules_after,
        "previousVersion": version_token(prepared["snapshot"]),
    }
    issues = storage.document_issues(audit, operation_id, AUDIT_COLLECTION)
    if issues:
        raise ProgramAdminError(VALIDATION_FAILED, storage.describe(issues, "audit record"))
    try:
        db = repository._get_db()
        batch = db.batch()
        batch.update(db.collection(repository.PROGRAMS_COLLECTION).document(program_id),
                     {**changed, "updated_at": SERVER_TIMESTAMP},   # no uid: `programs` is publicly readable
                     option=db.write_option(last_update_time=prepared["snapshot"].update_time))
        batch.create(db.collection(AUDIT_COLLECTION).document(operation_id),
                     {**audit, "recordedAt": SERVER_TIMESTAMP})
    except Exception as exc:
        raise _unavailable("write preparation", exc) from None
    try:
        batch.commit(retry=None, timeout=WRITE_TIMEOUT_SECONDS)
    except (google_exceptions.FailedPrecondition, google_exceptions.Aborted):
        logger.info("Programme %s changed concurrently; %s not applied (operation_id=%s)",
                    program_id, operation, operation_id)
        raise ProgramAdminError(PROGRAM_CHANGED) from None
    except Exception as exc:
        logger.error("Programme %s %s outcome unknown (operation_id=%s): %s", program_id, operation, operation_id,
                     type(exc).__name__)
        raise ProgramAdminError(WRITE_OUTCOME_UNKNOWN) from None
    logger.info("Programme %s %s committed (operation_id=%s, actor=%s, fields=%s)", program_id, operation,
                operation_id, actor_uid, ",".join(sorted(changed)))
    return operation_id


def _write(program_id: str, expected_version: Any, actor_uid: str, reason: Any, operation: str,
           build: Builder) -> str:
    text = _check_reason(reason)
    prepared = _prepare(program_id, expected_version, build)
    return _commit(program_id, operation, actor_uid, text, prepared)


def update_details(program_id: str, expected_version: Any, actor_uid: str, reason: Any,
                   fields: Dict[str, Any]) -> str:
    def build(current: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        errors: List[str] = []
        unknown = sorted(set(fields) - set(EDITABLE_DETAIL_FIELDS))
        if unknown or not fields:
            raise ProgramAdminError(VALIDATION_FAILED, [f"only these fields can be edited: "
                                                        f"{', '.join(EDITABLE_DETAIL_FIELDS)}"])
        updates = {name: _clean_text(value, name, errors) for name, value in fields.items()}
        if "link" in updates and not errors and (not repository._is_https_link(updates["link"])):
            errors.append("link: must be an https link without spaces")
        if errors:
            raise ProgramAdminError(VALIDATION_FAILED, errors)
        return updates
    return _write(program_id, expected_version, actor_uid, reason, "update_details", build)


def update_resources(program_id: str, expected_version: Any, actor_uid: str, reason: Any,
                     resources: Any) -> str:
    def build(current: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(resources, list) or len(resources) > MAX_RESOURCES:
            raise ProgramAdminError(VALIDATION_FAILED, [f"resources: must be a list of at most {MAX_RESOURCES}"])
        errors: List[str] = []
        cleaned = []
        for index, item in enumerate(resources):
            if not isinstance(item, dict) or set(item) != set(repository.RESOURCE_FIELDS):
                errors.append(f"resources[{index}]: must have exactly title, platform, subject and link")
                continue
            resource = {name: _clean_text(item[name], f"resources[{index}].{name}", errors)
                        for name in repository.RESOURCE_FIELDS}
            if isinstance(resource["link"], str) and not repository._is_https_link(resource["link"]):
                errors.append(f"resources[{index}].link: must be an https link without spaces")
            cleaned.append(resource)
        links = [r["link"] for r in cleaned if isinstance(r.get("link"), str)]
        if len(set(links)) != len(links):
            errors.append("resources: the same link is listed more than once")
        if errors:
            raise ProgramAdminError(VALIDATION_FAILED, errors)
        return {"preparatory_guideline": cleaned}
    return _write(program_id, expected_version, actor_uid, reason, "update_resources", build)


def update_intakes(program_id: str, expected_version: Any, actor_uid: str, reason: Any, intakes: Any,
                   source_document: Any, source_as_at: Any) -> str:
    tokens = intake_tokens()

    def build(current: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        errors: List[str] = []
        if not isinstance(intakes, list) or not all(isinstance(t, str) for t in intakes):
            raise ProgramAdminError(VALIDATION_FAILED, ["application_intakes: must be a list of intake tokens"])
        unknown = [t for t in intakes if t not in tokens]
        if unknown:
            errors.append(f"application_intakes: unknown intake token(s) {', '.join(unknown)}; "
                          f"allowed: {', '.join(tokens)}")
        if len(set(intakes)) != len(intakes):
            errors.append("application_intakes: must not repeat an intake")
        if current["status"] == repository.STATUS_ACTIVE and not intakes:
            errors.append("application_intakes: an active programme needs at least one intake")
        document = _clean_text(source_document, "source_document", errors, repository.MAX_SOURCE_DOCUMENT_LENGTH)
        if not repository._is_iso_date(source_as_at):
            errors.append("source_as_at: must be an ISO date (YYYY-MM-DD)")
        elif not _is_today_or_earlier(source_as_at):
            errors.append("source_as_at: cannot be in the future")
        if errors:
            raise ProgramAdminError(VALIDATION_FAILED, errors)
        ordered = [t for t in tokens if t in intakes]
        return {"application_intakes": ordered, "source_document": document, "source_as_at": source_as_at}
    return _write(program_id, expected_version, actor_uid, reason, "update_intakes", build)


def _eligibility_candidate(data: Dict[str, Any], proposed: Any,
                           acknowledge_positive_claim: bool) -> Tuple[Dict[str, Any], List[str]]:
    """The object to store (server-set revision) and every reason it is blocked. Raises on invalid input."""
    if not isinstance(proposed, dict):
        raise ProgramAdminError(VALIDATION_FAILED, ["eligibility: must be an object"])
    # The revision is set by the server: the stored revision + 1. The proposal must carry the revision it was based
    # on (a stale editor answers PROGRAM_CHANGED); a programme without an object starts at revision 1.
    existing = data.get("eligibility")
    existing_revision = existing.get("revision") if isinstance(existing, dict) else None
    if existing is None:
        if proposed.get("revision") not in (None, 0, 1):
            raise ProgramAdminError(VALIDATION_FAILED, ["eligibility.revision: a new eligibility object starts at 1"])
        next_revision = 1
    elif type(existing_revision) is int:
        if type(proposed.get("revision")) is not int:
            raise ProgramAdminError(VALIDATION_FAILED, ["eligibility.revision: must be the revision you edited"])
        if proposed.get("revision") != existing_revision:
            raise ProgramAdminError(PROGRAM_CHANGED)
        next_revision = existing_revision + 1
    else:                                            # a malformed stored object is replaced from revision 1
        next_revision = 1
    candidate = copy.deepcopy(proposed)
    candidate["revision"] = next_revision

    try:
        errors = schema.validate_eligibility(candidate)
    except schema.EligibilitySchemaError as exc:
        raise _unavailable("rule validation", exc) from None
    if errors:
        raise ProgramAdminError(VALIDATION_FAILED, errors)
    issues = storage.value_issues(candidate, "eligibility")
    if issues:
        raise ProgramAdminError(VALIDATION_FAILED, storage.describe(issues, "storage"))

    if isinstance(existing, dict):
        unchanged_existing = {k: v for k, v in existing.items() if k != "revision"}
        if unchanged_existing == {k: v for k, v in candidate.items() if k != "revision"}:
            raise ProgramAdminError(NO_CHANGES)

    blocked: List[str] = []
    old = existing if isinstance(existing, dict) and not schema.validate_eligibility(existing) else None
    if candidate["verification"]["status"] == "verified" and not (
            old and old["verification"] == candidate["verification"]):
        blocked.append("Rules cannot be marked 'verified' here: verification needs an official-source review.")
    if candidate["applicability"]["status"] == "confirmed" and not (
            old and old["applicability"] == candidate["applicability"]):
        blocked.append("Intake applicability cannot be marked 'confirmed' here: it needs an official confirmation "
                       "for the intakes.")
    if old:
        for key, label in (("sources", "source"), ("interpretations", "owner interpretation")):
            new_entries = {e.get("id"): e for e in candidate.get(key, []) if isinstance(e, dict)}
            for entry in old.get(key, []):
                if new_entries.get(entry["id"]) != entry:
                    blocked.append(f"The existing {label} {entry['id']} must be kept unchanged (provenance).")
    before_state = schema.rule_state(existing).state
    after_state = schema.rule_state(candidate).state
    if after_state in schema.POSITIVE_CLAIM_STATES and before_state not in schema.POSITIVE_CLAIM_STATES \
            and not acknowledge_positive_claim:
        blocked.append(f"This change moves the rules from {before_state} to {after_state}, which allows a positive "
                       "(labelled) recommendation claim; it must be acknowledged explicitly.")
    return candidate, blocked


def check_eligibility(program_id: str, proposed: Any, acknowledge_positive_claim: bool = False) -> Dict[str, Any]:
    """Dry run of update_eligibility: validation, blockers and the resulting rule state. Writes nothing."""
    snapshot = _snapshot(program_id)
    data = snapshot.to_dict() or {}
    _normalized(program_id, data)
    return check_result(data, proposed, acknowledge_positive_claim)


def check_result(data: Dict[str, Any], proposed: Any, acknowledge_positive_claim: bool) -> Dict[str, Any]:
    """The dry-run result for a proposed eligibility object against the stored one in `data` (programmes and
    drafts share it). Writes nothing."""
    before = rule_summary(data.get("eligibility"))
    try:
        candidate, blocked = _eligibility_candidate(data, proposed, acknowledge_positive_claim)
    except ProgramAdminError as exc:
        if exc.code not in (VALIDATION_FAILED, NO_CHANGES, PROGRAM_CHANGED):
            raise
        return {"valid": False, "code": exc.code, "errors": exc.reasons, "blocked_reasons": [],
                "rule_state_before": before["state"], "rule_state_after": None, "revision_after": None}
    return {"valid": not blocked, "code": OPERATION_BLOCKED if blocked else None, "errors": [],
            "blocked_reasons": blocked, "rule_state_before": before["state"],
            "rule_state_after": schema.rule_state(candidate).state, "revision_after": candidate["revision"]}


def update_eligibility(program_id: str, expected_version: Any, actor_uid: str, reason: Any, proposed: Any,
                       acknowledge_positive_claim: bool = False) -> str:
    def build(current: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        candidate, blocked = _eligibility_candidate(data, proposed, acknowledge_positive_claim)
        if blocked:
            raise ProgramAdminError(OPERATION_BLOCKED, blocked)
        return {"eligibility": candidate}
    return _write(program_id, expected_version, actor_uid, reason, "update_eligibility", build)


def archive(program_id: str, expected_version: Any, actor_uid: str, reason: Any) -> str:
    def build(current: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        if current["status"] != repository.STATUS_ACTIVE:
            raise ProgramAdminError(OPERATION_BLOCKED, ["Only an active programme can be archived."])
        return {"status": repository.STATUS_ARCHIVED}
    return _write(program_id, expected_version, actor_uid, reason, "archive", build)


def reactivate(program_id: str, expected_version: Any, actor_uid: str, reason: Any) -> str:
    def build(current: Dict[str, Any], data: Dict[str, Any]) -> Dict[str, Any]:
        blockers = _reactivation_blockers(current, rule_summary(current.get("eligibility")))
        if blockers:
            raise ProgramAdminError(OPERATION_BLOCKED, blockers)
        return {"status": repository.STATUS_ACTIVE}
    return _write(program_id, expected_version, actor_uid, reason, "reactivate", build)
