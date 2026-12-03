# backend/services/firestore_storage.py
"""
Firestore STORAGE compatibility checks for programme data (Milestone M4-3D4C-R1). Pure and offline.

Why: the M4-3D4C.2 emulator commit was rejected with InvalidArgument ("Nested arrays are not allowed"): T07's
eligibility stored `any_of` alternatives as an array of arrays. The Python Firestore client encodes such a value
without complaint; only the server rejects it. These checks catch storage problems BEFORE a plan is classified as safe
or a batch is built. They are separate from the academic schema (services/eligibility_schema.py).

Covered (Firestore Standard edition document values, per firebase.google.com/docs/firestore/manage-data/data-types,
/firestore/reference/rest/v1/Value and the documented quotas and storage-size rules):
  * an array may not directly contain another array (an array of maps that contain arrays IS allowed);
  * supported value types for programme data: null, boolean, 64-bit signed integer, double, string, bytes, timestamp,
    array, map (plain Python dict/list from JSON, plus datetime and bytes). Anything else (tuples, sets, objects) is
    refused, conservatively;
  * map keys and field names: strings, not empty (conservative), at most 1,500 UTF-8 bytes, never matching __.*__;
  * strings and bytes at most 1,048,487 bytes; maps and arrays nested at most 20 levels deep;
  * whole-document size at most 1,048,576 bytes, computed with the documented storage-size formula.

NOT covered: index-entry limits, write-rate and transaction limits, document-ID rules, vector values, security rules
and any constraint that only applies to queries. A clean result therefore means "no known storage problem for this
programme data", not "every Firestore constraint holds".
"""
import datetime
import re
from typing import Any, Iterable, List, Mapping, NamedTuple, Optional

MAX_FIELD_VALUE_BYTES = 1_048_487            # 1 MiB - 89 bytes
MAX_DOCUMENT_BYTES = 1_048_576               # 1 MiB
MAX_FIELD_NAME_BYTES = 1_500
MAX_DEPTH = 20                               # maps and arrays nested inside a document
INT64_MIN, INT64_MAX = -(2 ** 63), 2 ** 63 - 1
_RESERVED_NAME = re.compile(r"^__.*__$", re.DOTALL)

NESTED_ARRAY = "an array directly inside an array (Firestore: nested arrays are not allowed)"


class StorageIssue(NamedTuple):
    path: str        # e.g. "eligibility.pathways[0].requirements[1].any_of[0]"
    problem: str


def _join(path: str, key: str) -> str:
    return key if not path else f"{path}.{key}"


def value_issues(value: Any, path: str = "", depth: int = 0) -> List[StorageIssue]:
    """Every storage problem of one field value, with the exact field path of each."""
    issues: List[StorageIssue] = []
    if value is None or isinstance(value, bool) or isinstance(value, float):
        return issues
    if isinstance(value, int):
        if not INT64_MIN <= value <= INT64_MAX:
            issues.append(StorageIssue(path, "integer outside the 64-bit signed range"))
        return issues
    if isinstance(value, str):
        if len(value.encode("utf-8")) > MAX_FIELD_VALUE_BYTES:
            issues.append(StorageIssue(path, f"string longer than {MAX_FIELD_VALUE_BYTES} bytes"))
        return issues
    if isinstance(value, bytes):
        if len(value) > MAX_FIELD_VALUE_BYTES:
            issues.append(StorageIssue(path, f"bytes longer than {MAX_FIELD_VALUE_BYTES} bytes"))
        return issues
    if isinstance(value, datetime.datetime):
        return issues
    if isinstance(value, list):
        if depth >= MAX_DEPTH:
            return [StorageIssue(path, f"nested deeper than {MAX_DEPTH} levels")]
        for index, item in enumerate(value):
            item_path = f"{path}[{index}]"
            if isinstance(item, list):
                issues.append(StorageIssue(item_path, NESTED_ARRAY))
            issues.extend(value_issues(item, item_path, depth + 1))
        return issues
    if isinstance(value, dict):
        if depth >= MAX_DEPTH:
            return [StorageIssue(path, f"nested deeper than {MAX_DEPTH} levels")]
        for key, item in value.items():
            key_issue = field_name_issue(key)
            item_path = _join(path, key if isinstance(key, str) else repr(key))
            if key_issue:
                issues.append(StorageIssue(item_path, key_issue))
            issues.extend(value_issues(item, item_path, depth + 1))
        return issues
    return [StorageIssue(path, f"unsupported value type {type(value).__name__}")]


def field_name_issue(name: Any) -> Optional[str]:
    if not isinstance(name, str):
        return "field name is not a string"
    if name == "":
        return "empty field name"
    if len(name.encode("utf-8")) > MAX_FIELD_NAME_BYTES:
        return f"field name longer than {MAX_FIELD_NAME_BYTES} bytes"
    if _RESERVED_NAME.match(name):
        return "reserved field name (__name__ pattern)"
    return None


def _value_size(value: Any) -> int:
    """Documented Firestore storage size of a value."""
    if value is None or isinstance(value, bool):
        return 1
    if isinstance(value, (int, float)):
        return 8
    if isinstance(value, str):
        return len(value.encode("utf-8")) + 1
    if isinstance(value, bytes):
        return len(value)
    if isinstance(value, datetime.datetime):
        return 8
    if isinstance(value, list):
        return sum(_value_size(item) for item in value)
    if isinstance(value, dict):
        return sum(len(str(key).encode("utf-8")) + 1 + _value_size(item) for key, item in value.items())
    return 0


def document_size(data: Mapping[str, Any], doc_id: str, collection: str) -> int:
    """Documented storage size: document name size + field names and values + 32 bytes."""
    name = len(collection.encode("utf-8")) + 1 + len(doc_id.encode("utf-8")) + 1 + 16
    return name + _value_size(dict(data)) + 32


def document_issues(data: Any, doc_id: str, collection: str = "programs") -> List[StorageIssue]:
    """Every storage problem of a whole document (its fields, values and total size)."""
    if not isinstance(data, dict):
        return [StorageIssue("", "a document must be a map of fields")]
    issues = value_issues(data)
    size = document_size(data, doc_id, collection)
    if size > MAX_DOCUMENT_BYTES:
        issues.append(StorageIssue("", f"document size {size} exceeds {MAX_DOCUMENT_BYTES} bytes"))
    return issues


def fields_issues(fields: Mapping[str, Any]) -> List[StorageIssue]:
    """Storage problems of field-level update values (each key is a top-level field name)."""
    return value_issues(dict(fields))


def describe(issues: Iterable[StorageIssue], label: str) -> List[str]:
    """Human-readable lines naming the programme (code and document ID) and the exact field path."""
    return [f"{label}: {issue.path or '<document>'}: {issue.problem}" for issue in issues]
