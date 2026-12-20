"""Disposable-emulator integration runner (M6-2 completion).

Runs every required ``integration_tests`` module against a DISPOSABLE Firebase emulator pair and returns an exit code a
CI system can trust:

    0  every required module ran at least one test and passed, with no test skipped
    1  at least one module failed (test failure or error, nothing ran, a test was skipped, crash or timeout)
    2  refused before any test ran (not a disposable emulator, unknown or unclassified module, bad arguments)

Why it exists: the earlier scratch batch file ran a module that refuses the disposable project by design
(``test_migrated_catalogue_emulator`` reads the MAIN development emulator), so its exit code was 1 on every run and
could not tell a real failure from that refusal. Here every module in ``integration_tests`` is classified once:
required (run here) or excluded with a reason. A new, unclassified module refuses the run, so nothing is skipped
silently. Each module runs in its own interpreter (process-local state such as the registration rate limiter does not
leak between modules); its output is kept and printed in full, followed by a per-module summary.

Usage (from a directory OUTSIDE the repository, with a disposable firebase.json: Firestore and Auth on ports other than
8080/9099, project demo-route2unikl-disposable):

    firebase emulators:exec --only auth,firestore --project demo-route2unikl-disposable --config <disposable firebase.json>
        "<repo>\\backend\\.venv\\Scripts\\python.exe <repo>\\backend\\scripts\\run_disposable_integration.py --report <file>"

The emulator host variables and GCLOUD_PROJECT come from ``firebase emulators:exec``; the runner checks them and sets
the backend's emulator-mode variables for the child processes itself. The registration rate limits are raised for the
run (the modules register many fictional accounts from one test client) unless already set in the environment. Never
point it at the day-to-day emulator or a cloud project: it refuses both. Standard library only; no network of its own.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PACKAGE = "integration_tests"
DISPOSABLE_PROJECT = "demo-route2unikl-disposable"
MAIN_EMULATOR_PORTS = frozenset({"8080", "9099"})   # the day-to-day emulator (CLAUDE.md); never used here
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})

# Run here, in this order (the rehearsal first: it builds its own production-shaped data from an empty state).
REQUIRED_MODULES = (
    "test_production_rehearsal_disposable_emulator",
    "test_admin_authorisation_emulator",
    "test_account_access_backfill_emulator",
    "test_account_access_backfill_targeted_emulator",
    "test_admin_student_integration_emulator",
    "test_account_access_service",
    "test_account_actions_emulator",
    "test_account_deletion_emulator",
    "test_account_lifecycle_emulator",
    "test_admin_writes_disposable_emulator",
    "test_auth_emulator",
    "test_local_account_flow",
    "test_registration_emulator",
    "test_student_profile_disposable_emulator",
    "test_staging_seed_disposable_emulator",
)
# Never run here, each for a stated reason.
EXCLUDED_MODULES = {
    "test_migrated_catalogue_emulator": (
        "reads the MAIN development emulator's migrated catalogue (project demo-route2unikl) and refuses the disposable "
        "project by design; it is run read-only against the main emulator instead"
    ),
}

# Defaults for the child processes, kept when the caller already set them (a deliberately low limit is a valid way to
# prove that failures are detected).
DEFAULT_CHILD_SETTINGS = {
    "ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR": "100",
    "ROUTE2UNIKL_REGISTRATION_MAX_PER_HOUR": "10000",
}
# Always removed from the child environment (emulator mode requires them unset or the demo project).
REMOVED_CHILD_SETTINGS = ("GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_CLOUD_PROJECT", "ROUTE2UNIKL_STAGING_PROJECT_ID",
                          "ROUTE2UNIKL_SERVICE_ACCOUNT_PATH", "ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE",
                          "ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT", "ROUTE2UNIKL_LOCAL_STAGING")

DEFAULT_TIMEOUT_SECONDS = 1200
EXIT_PASSED, EXIT_FAILED, EXIT_REFUSED = 0, 1, 2

_RAN = re.compile(r"^Ran (\d+) tests? in ", re.MULTILINE)
_VERDICT = re.compile(r"^(OK|FAILED)(?: \(([^)]*)\))?\s*$", re.MULTILINE)


@dataclass
class ModuleResult:
    module: str
    passed: bool
    reason: str
    exit_code: int | None
    tests_run: int | None
    verdict: str | None
    seconds: float
    output: str = field(default="", repr=False)


def discover_modules(package_dir: Path) -> list[str]:
    return sorted(path.stem for path in package_dir.glob("test_*.py"))


def inventory_problems(found, required=REQUIRED_MODULES, excluded=EXCLUDED_MODULES) -> list[str]:
    problems = []
    overlap = sorted(set(required) & set(excluded))
    if overlap:
        problems.append(f"listed as both required and excluded: {', '.join(overlap)}")
    unclassified = sorted(set(found) - set(required) - set(excluded))
    if unclassified:
        problems.append(f"unclassified integration module(s) (add each to REQUIRED_MODULES or EXCLUDED_MODULES): "
                        f"{', '.join(unclassified)}")
    missing = sorted(set(required) - set(found))
    if missing:
        problems.append(f"required module(s) not found: {', '.join(missing)}")
    return problems


def _host_problem(name: str, value: str | None) -> str | None:
    if not value:
        return f"{name} is not set (run the runner through `firebase emulators:exec`)"
    host, _, port = value.rpartition(":")
    if host not in LOOPBACK_HOSTS or not port.isdigit():
        return f"{name} must be a loopback host with a port"
    if port in MAIN_EMULATOR_PORTS:
        return f"{name} uses a port of the day-to-day emulator ({port}); use the disposable emulator"
    return None


def environment_problems(environ) -> list[str]:
    problems = [problem for problem in (
        _host_problem("FIRESTORE_EMULATOR_HOST", environ.get("FIRESTORE_EMULATOR_HOST")),
        _host_problem("FIREBASE_AUTH_EMULATOR_HOST", environ.get("FIREBASE_AUTH_EMULATOR_HOST")),
    ) if problem]
    if environ.get("GCLOUD_PROJECT") != DISPOSABLE_PROJECT:
        problems.append(f"GCLOUD_PROJECT must be {DISPOSABLE_PROJECT} (the disposable emulator project)")
    mode = environ.get("ROUTE2UNIKL_FIREBASE_MODE")
    if mode not in (None, "", "emulator"):
        problems.append("ROUTE2UNIKL_FIREBASE_MODE must be unset or 'emulator'")
    return problems


def child_environment(environ) -> dict:
    env = {key: value for key, value in environ.items() if key not in REMOVED_CHILD_SETTINGS}
    env.update({
        "ROUTE2UNIKL_FIREBASE_MODE": "emulator",
        "ROUTE2UNIKL_EMULATOR_PROJECT_ID": DISPOSABLE_PROJECT,
        "ROUTE2UNIKL_DISPOSABLE_EMULATOR": "1",
        "PYTHONUNBUFFERED": "1",
    })
    for key, value in DEFAULT_CHILD_SETTINGS.items():
        env.setdefault(key, value)
    return env


def judge(module: str, exit_code: int | None, output: str, seconds: float, timed_out: bool = False) -> ModuleResult:
    ran = _RAN.findall(output)
    verdicts = _VERDICT.findall(output)
    tests_run = int(ran[-1]) if ran else None
    verdict = " ".join(part for part in verdicts[-1] if part) if verdicts else None
    if timed_out:
        reason = "timed out"
    elif exit_code != 0:
        reason = f"exit code {exit_code}" + (f" ({verdict})" if verdict else "")
    elif verdict and "skipped=" in verdict:
        reason = f"test(s) skipped ({verdict}): a required module must run in full"
    elif not tests_run:
        reason = "no test ran"
    elif not verdict or not verdict.startswith("OK"):
        reason = "no OK verdict in the output"
    else:
        reason = "passed"
    return ModuleResult(module, reason == "passed", reason, exit_code, tests_run, verdict, round(seconds, 1), output)


def run_module(module: str, *, cwd: Path, env: dict, package: str = PACKAGE, python: str = sys.executable,
               timeout: float = DEFAULT_TIMEOUT_SECONDS) -> ModuleResult:
    started = time.monotonic()
    try:
        completed = subprocess.run([python, "-m", "unittest", f"{package}.{module}"], cwd=cwd, env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                                   text=True, encoding="utf-8", errors="replace", check=False)
    except subprocess.TimeoutExpired as expired:
        partial = expired.stdout if isinstance(expired.stdout, str) else (expired.stdout or b"").decode("utf-8", "replace")
        return judge(module, None, partial, time.monotonic() - started, timed_out=True)
    return judge(module, completed.returncode, completed.stdout, time.monotonic() - started)


def summary_lines(results, partial: bool) -> list[str]:
    width = max([len(result.module) for result in results] + [6])
    lines = ["", "=" * (width + 40), f"{'module':<{width}}  result  tests  seconds  reason"]
    for result in results:
        tests = "-" if result.tests_run is None else str(result.tests_run)
        lines.append(f"{result.module:<{width}}  {'PASS' if result.passed else 'FAIL':<6}  {tests:>5}  "
                     f"{result.seconds:>7}  {result.reason}")
    failed = [result for result in results if not result.passed]
    total = sum(result.tests_run or 0 for result in results)
    lines.append("=" * (width + 40))
    lines.append(f"{len(results) - len(failed)}/{len(results)} modules passed, {total} tests"
                 + (" (PARTIAL RUN: --only)" if partial else ""))
    lines.append("RESULT: " + ("PASSED" if not failed else f"FAILED ({', '.join(result.module for result in failed)})"))
    return lines


def write_report(path: Path, results, partial: bool, exit_code: int) -> None:
    report = {
        "runner": "run_disposable_integration", "exit_code": exit_code, "partial": partial,
        "excluded": EXCLUDED_MODULES,
        "modules": [{key: value for key, value in asdict(result).items() if key != "output"} for result in results],
    }
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main(argv=None, environ=None, *, package_dir: Path | None = None, cwd: Path = BACKEND_DIR, package: str = PACKAGE,
         required=REQUIRED_MODULES, excluded=EXCLUDED_MODULES, check_environment: bool = True,
         out=None) -> int:
    out = out or sys.stdout
    environ = dict(os.environ if environ is None else environ)
    parser = argparse.ArgumentParser(description="Run the disposable-emulator integration modules.")
    parser.add_argument("--only", help="comma-separated subset of the required modules (a partial run)")
    parser.add_argument("--report", type=Path, help="write a JSON summary (no test output) to this file")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS, help="seconds per module")
    parser.add_argument("--list", action="store_true", help="print the classification and exit")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return EXIT_REFUSED

    def emit(line=""):
        print(line, file=out, flush=True)

    found = discover_modules(package_dir or cwd / package)
    problems = inventory_problems(found, required, excluded)
    if args.list:
        for module in required:
            emit(f"required  {module}")
        for module, reason in excluded.items():
            emit(f"excluded  {module}: {reason}")
        return EXIT_REFUSED if problems else EXIT_PASSED

    selected = list(required)
    if args.only:
        wanted = [name.strip() for name in args.only.split(",") if name.strip()]
        unknown = sorted(set(wanted) - set(required))
        if unknown or not wanted:
            problems.append(f"--only names no required module or an unknown one: {', '.join(unknown) or '(empty)'}")
        selected = [module for module in required if module in wanted]
    if check_environment:
        problems += environment_problems(environ)
    if problems:
        for problem in problems:
            emit(f"REFUSED: {problem}")
        emit("RESULT: REFUSED (no test ran)")
        return EXIT_REFUSED

    env = child_environment(environ)
    results = []
    for module in selected:
        emit(f"=== {module}")
        result = run_module(module, cwd=cwd, env=env, package=package, timeout=args.timeout)
        emit(result.output.rstrip())
        emit(f"--- {module}: {'PASS' if result.passed else 'FAIL'} ({result.reason})")
        results.append(result)
    for module, reason in excluded.items():
        emit(f"(excluded: {module}: {reason})")
    exit_code = EXIT_PASSED if all(result.passed for result in results) else EXIT_FAILED
    for line in summary_lines(results, partial=bool(args.only)):
        emit(line)
    if args.report:
        write_report(args.report, results, bool(args.only), exit_code)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
