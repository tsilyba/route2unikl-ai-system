# backend/scripts/ocr_dev/run_ocr_dev_harness.py
"""
Developer-only OCR accuracy harness (Student Batch 1B). Separate from the student application: it is not mounted by
main.py, uses no Firebase project and writes nothing to any database.

It sends ONLY the fictional slips made by make_fictional_fixtures.py (each image's SHA-256 must match the manifest),
prepared exactly as the backend prepares an upload (services/ocr_service.prepare_image: header checks, full decode,
re-encode without metadata), through the same Gemini adapter (services/ocr_providers.py: one model, overall deadline,
at most one retry for HTTP 503) and the same output filter (services/ocr_service.clean_provider_output), then reports:
  * the exact model requested, the model version the API reported, the prompt version and the retry policy;
  * per fixture: success or the failure code, attempts and HTTP statuses, total request duration;
  * successful-request accuracy (denominators: fixtures that returned a reading) AND overall fixture coverage
    (denominators: every fixture; a failed request counts as nothing read);
  * readable grades: correct, wrong, or left unresolved; deliberately missing or ambiguous grades: left unresolved
    for the student (correct) or wrongly resolved; dropped rows;
  * successful latency and total request duration (including failures and retries) separately;
  * whether fictional identifiers appeared in the raw output and whether filtering removed them.

Modes:
  --provider mock     offline; a local stand-in with deliberate errors (checks the harness itself; no network)
  --provider gemini   LIVE call to the Gemini API. Requires ALL of: --live, --confirm-adult-developer,
                      --confirm-fictional-only, and ROUTE2UNIKL_OCR_DEV_GEMINI_API_KEY set to a NEW, dedicated key
                      (the previously browser-exposed key must be revoked first). The key is never printed or saved.
                      --model overrides ROUTE2UNIKL_OCR_GEMINI_MODEL and the default (gemini-3.5-flash-lite).

Reports are never overwritten: --report must name a file that does not exist yet, outside the repository.
Run from backend\\ with the backend venv (Pillow from requirements-ocr.txt); see docs/PROJECT_STATUS.md.
"""
import argparse
import asyncio
import datetime
import hashlib
import json
import os
import statistics
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import fictional_slips as slips  # noqa: E402
from services import academic_profile_service as profiles  # noqa: E402  (no Firebase initialisation at import)
from services import ocr_providers as providers  # noqa: E402
from services import ocr_service as ocr  # noqa: E402
from services import subject_catalogue as sc  # noqa: E402

DEV_KEY_VARIABLE = "ROUTE2UNIKL_OCR_DEV_GEMINI_API_KEY"
REPORT_FORMAT = 2
EXAM_YEAR = 2025
IDENTIFIERS = (slips.FICTIONAL_NAME, slips.FICTIONAL_IC, slips.FICTIONAL_INDEX, slips.FICTIONAL_SCHOOL)
GUARD_SECONDS = 5.0          # the harness's own outer limit, beyond the provider's overall deadline


class MockProvider:
    """Offline stand-in: returns the printed rows with deliberate mistakes, so the scoring itself can be checked."""

    model = "offline-mock"
    prompt_version = providers.PROMPT_VERSION

    def __init__(self):
        self.fixture = None
        self.last_call = {}

    async def extract(self, image, mime_type):
        self.last_call = {"attempts": 1, "http_statuses": [], "model_version": None}
        rows = {f[0]: f[2] for f in slips.FIXTURES}[self.fixture]
        output = []
        for _code, subject, grade, _sid, expected in rows:
            status = providers.GRADE_CLEAR if expected else (providers.GRADE_UNCLEAR if grade else providers.GRADE_MISSING)
            output.append({"subject": subject, "grade": grade, "grade_status": status})
        output.append({"subject": f"NAMA: {slips.FICTIONAL_NAME}", "grade": ""})     # filtering must remove this
        if self.fixture == "blurry":
            output.pop(3)                                                              # a subject missed
            output[0]["grade"] = "B"                                                   # a grade misread
        return output


def outside_repository(path: Path) -> bool:
    path = path.resolve()
    return path != REPO_ROOT and REPO_ROOT not in path.parents


def load_fixtures(directory: Path):
    """[(fixture, prepared image)]: verified against the manifest, then prepared as the backend prepares uploads."""
    manifest = json.loads((directory / slips.MANIFEST_NAME).read_text(encoding="utf-8"))
    by_name = {f[1]: f for f in slips.FIXTURES}
    loaded = []
    for name, info in manifest["images"].items():
        if name not in by_name:
            sys.exit(f"Refusing: {name} is not a known fictional fixture.")
        data = (directory / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != info["sha256"]:
            sys.exit(f"Refusing: {name} does not match the fictional-fixture manifest.")
        mime = "image/jpeg" if name.endswith(".jpg") else "image/png"
        loaded.append((by_name[name], ocr.prepare_image(data, mime)))      # the same checks and decode as uploads
    return loaded


def _grade(catalogue, entry):
    """The grade the student would see pre-filled, or None when it is left for the student (unresolved)."""
    if entry.unresolved:
        return None
    normal = catalogue.normalize_grade(entry.grade)
    if normal is None and entry.grade.strip().upper() in ("TH", "TIDAK HADIR"):
        return "TH"
    return normal


def score(fixture, raw, entries, catalogue):
    _fid, _name, rows, _variant = fixture
    mapped = []
    for entry in entries:
        match = catalogue.match_subject(entry.subject, EXAM_YEAR)
        suggestions = list(match.suggestions) or profiles.abbreviation_suggestions(entry.subject)
        mapped.append({"text": entry.subject, "read_grade": entry.grade, "grade": _grade(catalogue, entry),
                       "exact": match.subject_id if match.status == sc.MATCHED else None, "suggestions": suggestions})
    used, result_rows = set(), []
    for _code, printed, printed_grade, sid, expected in rows:
        hit = next((i for i, m in enumerate(mapped) if i not in used and m["exact"] == sid), None)
        how = "exact" if hit is not None else None
        if hit is None:
            hit = next((i for i, m in enumerate(mapped) if i not in used and m["exact"] is None
                        and sid in m["suggestions"]), None)
            how = "suggestion" if hit is not None else "missing"
        if hit is not None:
            used.add(hit)
        got = mapped[hit]["grade"] if hit is not None else None
        if hit is None:
            outcome = "row_missing"
        elif expected:
            outcome = "correct" if got == expected else ("left_unresolved" if got is None else "wrong")
        else:
            outcome = "left_unresolved" if got is None else "wrongly_resolved"
        result_rows.append({"printed": printed, "printed_grade": printed_grade, "subject_id": sid, "found": how,
                            "expected_grade": expected, "read_grade": mapped[hit]["read_grade"] if hit is not None else None,
                            "prefilled_grade": got, "grade_outcome": outcome})
    raw_text = json.dumps(raw, ensure_ascii=False) if raw is not None else ""
    return {"rows": result_rows, "extra": [m["text"] for i, m in enumerate(mapped) if i not in used],
            "identifiers_in_raw_output": any(x in raw_text for x in IDENTIFIERS),
            "identifiers_after_filter": any(x in json.dumps(entries, ensure_ascii=False) for x in IDENTIFIERS)}


async def run(provider, fixtures, timeout):
    catalogue = sc.load_catalogue()
    report = []
    for fixture, image in fixtures:
        if isinstance(provider, MockProvider):
            provider.fixture = fixture[0]
        started = time.perf_counter()
        raw, error = None, None
        try:
            raw = await asyncio.wait_for(provider.extract(image.data, image.mime), timeout=timeout + GUARD_SECONDS)
            entries, removed = ocr.clean_provider_output(raw)
        except asyncio.TimeoutError:
            error, entries, removed = providers.PROVIDER_TIMEOUT, [], 0
        except providers.OcrProviderError as exc:
            error, entries, removed = exc.code + (f" (HTTP {exc.status})" if exc.status else ""), [], 0
        duration = round((time.perf_counter() - started) * 1000)
        call = getattr(provider, "last_call", None) or {}
        item = {"fixture": fixture[0], "variant": fixture[3], "status": "ok" if error is None else "failed",
                "error": error, "attempts": call.get("attempts"), "http_statuses": call.get("http_statuses"),
                "model_version": call.get("model_version"), "duration_ms": duration,
                "image_sent": {"mime": image.mime, "width": image.width, "height": image.height, "bytes": len(image.data)},
                "entries": len(entries), "unresolved_entries": sum(e.unresolved for e in entries),
                "removed_by_filter": removed}
        if error is None:
            item.update(score(fixture, raw, entries, catalogue))
        report.append(item)
    return report


def _expected_rows(fixture_id):
    return {f[0]: f[2] for f in slips.FIXTURES}[fixture_id]


def _ratio(numerator, denominator):
    return f"{numerator}/{denominator}"


def _latency(values):
    if not values:
        return {"count": 0, "mean": None, "median": None, "max": None}
    return {"count": len(values), "mean": round(statistics.mean(values)), "median": round(statistics.median(values)),
            "max": max(values)}


def summarise(report):
    ok = [i for i in report if i["status"] == "ok"]
    rows = [(i["fixture"], r) for i in ok for r in i["rows"]]
    readable = [(f, r) for f, r in rows if r["expected_grade"]]
    unclear = [(f, r) for f, r in rows if r["expected_grade"] is None]

    def label(fixture, row, detail=""):
        return f'{fixture}: {row["printed"]} printed {row["printed_grade"]!r}{detail}'

    # Overall coverage denominators include every fixture, read or not.
    all_rows = [r for i in report for r in _expected_rows(i["fixture"])]
    all_readable = sum(1 for r in all_rows if r[4])
    all_unclear = sum(1 for r in all_rows if r[4] is None)
    found = sum(r["found"] != "missing" for _f, r in rows)
    correct = sum(r["grade_outcome"] == "correct" for _f, r in readable)
    left = sum(r["grade_outcome"] == "left_unresolved" for _f, r in unclear)
    durations = [i["duration_ms"] for i in report]
    return {
        "requests": {
            "fixtures": len(report), "succeeded": len(ok), "failed": len(report) - len(ok),
            "failed_requests": [f'{i["fixture"]}: {i["error"]} after {i["attempts"]} attempt(s), '
                                f'HTTP {i["http_statuses"]}, {i["duration_ms"]} ms' for i in report if i["status"] != "ok"],
        },
        "successful_requests": {
            "note": "denominators: only the fixtures whose request succeeded",
            "subjects_found": _ratio(found, len(rows)),
            "subjects_exact": sum(r["found"] == "exact" for _f, r in rows),
            "subjects_via_suggestion": sum(r["found"] == "suggestion" for _f, r in rows),
            "subjects_missing": [label(f, r) for f, r in rows if r["found"] == "missing"],
            "readable_grades_correct": _ratio(correct, len(readable)),
            "readable_grades_wrong": [label(f, r, f' -> read as {r["prefilled_grade"]}') for f, r in readable
                                      if r["grade_outcome"] == "wrong"],
            "readable_grades_left_unresolved": [label(f, r) for f, r in readable if r["grade_outcome"] == "left_unresolved"],
            "unresolved_grades_left_for_student": _ratio(left, len(unclear)),
            "unresolved_grades_wrongly_resolved": [label(f, r, f' -> resolved to {r["prefilled_grade"]}')
                                                   for f, r in unclear if r["grade_outcome"] == "wrongly_resolved"],
            "unresolved_rows_dropped": [label(f, r) for f, r in unclear if r["grade_outcome"] == "row_missing"],
            "extra_entries": [f'{i["fixture"]}: {t}' for i in ok for t in i["extra"]],
        },
        "overall_coverage": {
            "note": "denominators: every fixture; a failed request counts as nothing read",
            "fixtures_read": _ratio(len(ok), len(report)),
            "subjects_found": _ratio(found, len(all_rows)),
            "readable_grades_correct": _ratio(correct, all_readable),
            "unresolved_grades_left_for_student": _ratio(left, all_unclear),
        },
        "latency_ms": {
            "successful_requests": _latency([i["duration_ms"] for i in ok]),
            "total_request_duration": {**_latency(durations), "sum": sum(durations),
                                       "note": "every fixture, including failures, timeouts and retries"},
        },
        "privacy": {
            "identifiers_in_raw_output": [i["fixture"] for i in ok if i["identifiers_in_raw_output"]],
            "identifiers_after_filter": [i["fixture"] for i in ok if i["identifiers_after_filter"]],
        },
    }


def build_report(provider_name, provider, timeout, report):
    return {
        "report_format": REPORT_FORMAT,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "provider": provider_name,
        "model_requested": getattr(provider, "model", None),
        "model_versions_reported": sorted({i["model_version"] for i in report if i.get("model_version")}),
        "prompt_version": getattr(provider, "prompt_version", None),
        "overall_deadline_seconds": timeout,
        "retry_policy": {"max_attempts": providers.MAX_ATTEMPTS, "retry_on_http": sorted(providers.RETRYABLE_STATUSES),
                         "retry_delay_seconds": providers.RETRY_DELAY_SECONDS,
                         "min_seconds_left_for_retry": providers.MIN_ATTEMPT_SECONDS},
        "image_preparation": "services/ocr_service.prepare_image (header checks, full decode, re-encode without metadata)",
        "summary": summarise(report),
        "fixtures": report,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fixtures", required=True, type=Path, help="directory made by make_fictional_fixtures.py")
    parser.add_argument("--provider", choices=("mock", "gemini"), default="mock")
    parser.add_argument("--model", help="Gemini model ID (default: ROUTE2UNIKL_OCR_GEMINI_MODEL, else "
                                        f"{providers.GEMINI_DEFAULT_MODEL}); never replaced by another model")
    parser.add_argument("--live", action="store_true", help="allow a live external call (gemini only)")
    parser.add_argument("--confirm-adult-developer", action="store_true")
    parser.add_argument("--confirm-fictional-only", action="store_true")
    parser.add_argument("--report", type=Path, help="NEW JSON report path OUTSIDE the repository (never overwritten)")
    parser.add_argument("--timeout", type=float, default=ocr.PROVIDER_TIMEOUT_SECONDS,
                        help="overall deadline per fixture in seconds, retries included (default: the backend's)")
    args = parser.parse_args()

    if not outside_repository(args.fixtures) or (args.report and not outside_repository(args.report)):
        sys.exit("Refusing: fixtures and reports must be outside the repository.")
    if args.report and args.report.exists():
        sys.exit(f"Refusing: {args.report} already exists. Existing reports are preserved; choose a new file name.")
    if not ocr.image_decoder_available():
        sys.exit("Refusing: Pillow is not installed in this environment (pip install -r requirements-ocr.txt).")
    fixtures = load_fixtures(args.fixtures)
    if args.provider == "gemini":
        if not (args.live and args.confirm_adult_developer and args.confirm_fictional_only):
            sys.exit("Refusing a live call: pass --live --confirm-adult-developer --confirm-fictional-only.")
        if not os.environ.get(DEV_KEY_VARIABLE):
            sys.exit(f"Refusing a live call: {DEV_KEY_VARIABLE} is not set (use a new, dedicated key).")
        try:
            provider = providers.gemini_from_environment(DEV_KEY_VARIABLE, timeout_seconds=args.timeout, model=args.model)
        except providers.OcrProviderError:
            sys.exit("Refusing: the model ID is not valid.")
        print(f"LIVE Gemini call: model {provider.model}, prompt {provider.prompt_version}, deadline {args.timeout:g} s, "
              f"{len(fixtures)} fictional slips (key not shown).")
    else:
        provider = MockProvider()
        print(f"Offline mock provider, {len(fixtures)} fictional slips (no network).")

    report = asyncio.run(run(provider, fixtures, args.timeout))
    document = build_report(args.provider, provider, args.timeout, report)
    for item in report:
        outcome = "ok" if item["status"] == "ok" else item["error"]
        print(f'{item["fixture"]:<12} {outcome:<32} attempts={item["attempts"]} statuses={item["http_statuses"]} '
              f'entries={item["entries"]:<3} unresolved={item["unresolved_entries"]} duration={item["duration_ms"]} ms')
    print(json.dumps(document["summary"], indent=2, ensure_ascii=False))
    if args.report:
        with open(args.report, "x", encoding="utf-8") as handle:        # "x": never overwrites an existing report
            json.dump(document, handle, indent=2, ensure_ascii=False)
        print(f"report: {args.report}")


if __name__ == "__main__":
    main()
