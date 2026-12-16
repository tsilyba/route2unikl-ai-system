"""Unit tests for scripts/run_disposable_integration.py (M6-2 completion).

The exit code is checked end to end: real child interpreters run real unittest modules from a TEMPORARY package
(no emulator, network or Firebase). Every way a module can fail must make the run fail; only a clean run passes.
"""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from scripts import run_disposable_integration as runner  # noqa: E402

PASSING = """
import unittest
class T(unittest.TestCase):
    def test_one(self): self.assertTrue(True)
    def test_two(self): self.assertEqual(1, 1)
"""
FAILING = """
import unittest
class T(unittest.TestCase):
    def test_ok(self): pass
    def test_broken(self): self.assertEqual(1, 2)
"""
SETUP_ERROR = """
import unittest
def setUpModule(): raise RuntimeError("refused: not the disposable project")
class T(unittest.TestCase):
    def test_never(self): pass
"""
NO_TESTS = """
import unittest
"""
SKIPPED = """
import unittest
def setUpModule(): raise unittest.SkipTest("disposable emulator not enabled")
class T(unittest.TestCase):
    def test_never(self): pass
"""
IMPORT_CRASH = """
raise ImportError("broken module")
"""
SLOW = """
import time, unittest
class T(unittest.TestCase):
    def test_slow(self): time.sleep(30)
"""
ENV_PROBE = """
import os, unittest
class T(unittest.TestCase):
    def test_child_environment(self):
        self.assertEqual(os.environ["ROUTE2UNIKL_FIREBASE_MODE"], "emulator")
        self.assertEqual(os.environ["ROUTE2UNIKL_EMULATOR_PROJECT_ID"], "demo-route2unikl-disposable")
        self.assertEqual(os.environ["ROUTE2UNIKL_DISPOSABLE_EMULATOR"], "1")
        self.assertNotIn("GOOGLE_APPLICATION_CREDENTIALS", os.environ)
        self.assertEqual(os.environ["ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR"],
                         os.environ.get("EXPECTED_PER_CLIENT", "100"))
"""

DISPOSABLE_ENV = {
    "FIRESTORE_EMULATOR_HOST": "127.0.0.1:8181",
    "FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9199",
    "GCLOUD_PROJECT": "demo-route2unikl-disposable",
}


class _Package:
    """A temporary directory holding a package `fakeint` with the given modules."""

    def __init__(self, modules):
        self.root = Path(tempfile.mkdtemp(prefix="r2u-runner-"))
        self.package_dir = self.root / "fakeint"
        self.package_dir.mkdir()
        (self.package_dir / "__init__.py").write_text("", encoding="utf-8")
        for name, source in modules.items():
            (self.package_dir / f"{name}.py").write_text(textwrap.dedent(source), encoding="utf-8")

    def run(self, required, argv=(), environ=None, excluded=None, check_environment=False):
        out = io.StringIO()
        base = {key: value for key, value in os.environ.items() if key not in ("EXPECTED_PER_CLIENT",)}
        code = runner.main(list(argv), {**base, **DISPOSABLE_ENV, **(environ or {})}, package_dir=self.package_dir,
                           cwd=self.root, package="fakeint", required=tuple(required), excluded=excluded or {},
                           check_environment=check_environment, out=out)
        return code, out.getvalue()

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


class ExitCodeTests(unittest.TestCase):
    def setUp(self):
        self.pkg = _Package({
            "test_pass_a": PASSING, "test_pass_b": PASSING, "test_fail": FAILING, "test_setup_error": SETUP_ERROR,
            "test_none": NO_TESTS, "test_skipped": SKIPPED, "test_crash": IMPORT_CRASH, "test_env": ENV_PROBE,
        })
        self.addCleanup(self.pkg.cleanup)
        self.all = ["test_pass_a", "test_pass_b", "test_fail", "test_setup_error", "test_none", "test_skipped",
                    "test_crash", "test_env"]

    def test_all_passing_modules_exit_zero(self):
        code, out = self.pkg.run(["test_pass_a", "test_pass_b", "test_env"],
                                 excluded={m: "not in this run" for m in self.all if m not in
                                           ("test_pass_a", "test_pass_b", "test_env")})
        self.assertEqual(code, runner.EXIT_PASSED, out)
        self.assertIn("3/3 modules passed, 5 tests", out)
        self.assertIn("RESULT: PASSED", out)

    def test_every_kind_of_failure_is_detected_and_reported_per_module(self):
        for bad, expected in [("test_fail", "exit code 1 (FAILED failures=1)"),
                              ("test_setup_error", "exit code"),           # 1, or 5 when nothing ran (3.12)
                              ("test_none", "exit code 5"),       # unittest: no tests ran
                              ("test_skipped", "test(s) skipped"),
                              ("test_crash", "exit code 1")]:
            with self.subTest(bad):
                required = ["test_pass_a", bad, "test_pass_b"]
                code, out = self.pkg.run(required, excluded={m: "x" for m in self.all if m not in required})
                self.assertEqual(code, runner.EXIT_FAILED, out)
                self.assertIn(f"--- {bad}: FAIL ({expected}", out)
                # The other modules still ran and kept their own results.
                self.assertIn("--- test_pass_a: PASS (passed)", out)
                self.assertIn("--- test_pass_b: PASS (passed)", out)
                self.assertIn(f"RESULT: FAILED ({bad})", out)
                self.assertIn("2/3 modules passed", out)

    def test_a_timeout_fails_the_run(self):
        pkg = _Package({"test_slow": SLOW, "test_ok": PASSING})
        self.addCleanup(pkg.cleanup)
        code, out = pkg.run(["test_slow", "test_ok"], argv=["--timeout", "3"])
        self.assertEqual(code, runner.EXIT_FAILED, out)
        self.assertIn("--- test_slow: FAIL (timed out)", out)
        self.assertIn("--- test_ok: PASS", out)

    def test_child_environment_and_overridable_limits(self):
        excluded = {m: "x" for m in self.all if m != "test_env"}
        code, out = self.pkg.run(["test_env"], excluded=excluded,
                                 environ={"GOOGLE_APPLICATION_CREDENTIALS": "C:/nowhere.json"})
        self.assertEqual(code, runner.EXIT_PASSED, out)
        # A caller-set limit is kept (used to inject a failure deliberately in the real run).
        code, out = self.pkg.run(["test_env"], excluded=excluded, environ={
            "ROUTE2UNIKL_REGISTRATION_MAX_PER_CLIENT_PER_HOUR": "1", "EXPECTED_PER_CLIENT": "1"})
        self.assertEqual(code, runner.EXIT_PASSED, out)

    def test_report_holds_per_module_results_without_output(self):
        report = self.pkg.root / "report.json"
        required = ["test_pass_a", "test_fail"]
        code, _ = self.pkg.run(required, argv=["--report", str(report)],
                               excluded={m: "x" for m in self.all if m not in required})
        self.assertEqual(code, runner.EXIT_FAILED)
        data = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(data["exit_code"], 1)
        self.assertEqual([(m["module"], m["passed"], m["tests_run"]) for m in data["modules"]],
                         [("test_pass_a", True, 2), ("test_fail", False, 2)])
        self.assertNotIn("output", data["modules"][0])

    def test_only_runs_a_named_subset_and_says_so(self):
        code, out = self.pkg.run(self.all, argv=["--only", "test_pass_a"])
        self.assertEqual(code, runner.EXIT_PASSED, out)
        self.assertIn("PARTIAL RUN", out)
        self.assertNotIn("=== test_fail", out)


class RefusalTests(unittest.TestCase):
    def setUp(self):
        self.pkg = _Package({"test_a": PASSING, "test_b": PASSING})
        self.addCleanup(self.pkg.cleanup)

    def test_unclassified_or_missing_modules_refuse_the_run(self):
        code, out = self.pkg.run(["test_a"])
        self.assertEqual(code, runner.EXIT_REFUSED, out)
        self.assertIn("unclassified integration module(s)", out)
        self.assertIn("test_b", out)
        self.assertNotIn("=== test_a", out, "no module runs after a refusal")
        code, out = self.pkg.run(["test_a", "test_b", "test_gone"])
        self.assertEqual(code, runner.EXIT_REFUSED)
        self.assertIn("required module(s) not found: test_gone", out)
        code, out = self.pkg.run(["test_a"], excluded={"test_a": "x", "test_b": "y"})
        self.assertEqual(code, runner.EXIT_REFUSED)
        self.assertIn("both required and excluded", out)

    def test_bad_only_and_bad_arguments_refuse(self):
        self.assertEqual(self.pkg.run(["test_a", "test_b"], argv=["--only", "test_zzz"])[0], runner.EXIT_REFUSED)
        with mock.patch("sys.stderr", io.StringIO()):
            self.assertEqual(self.pkg.run(["test_a", "test_b"], argv=["--bogus"])[0], runner.EXIT_REFUSED)

    def test_only_a_disposable_emulator_is_accepted(self):
        cases = [
            ({"FIRESTORE_EMULATOR_HOST": "127.0.0.1:8080"}, "day-to-day emulator"),
            ({"FIREBASE_AUTH_EMULATOR_HOST": "127.0.0.1:9099"}, "day-to-day emulator"),
            ({"FIRESTORE_EMULATOR_HOST": ""}, "FIRESTORE_EMULATOR_HOST is not set"),
            ({"FIRESTORE_EMULATOR_HOST": "firestore.googleapis.com:443"}, "loopback"),
            ({"GCLOUD_PROJECT": "demo-route2unikl"}, "GCLOUD_PROJECT must be"),
            ({"GCLOUD_PROJECT": "route2unikl"}, "GCLOUD_PROJECT must be"),
            ({"ROUTE2UNIKL_FIREBASE_MODE": "production"}, "ROUTE2UNIKL_FIREBASE_MODE"),
        ]
        for environ, expected in cases:
            with self.subTest(environ):
                code, out = self.pkg.run(["test_a", "test_b"], environ=environ, check_environment=True)
                self.assertEqual(code, runner.EXIT_REFUSED, out)
                self.assertIn(expected, out)
                self.assertNotIn("=== test_a", out)
        code, out = self.pkg.run(["test_a", "test_b"], check_environment=True)
        self.assertEqual(code, runner.EXIT_PASSED, out)


class RepositoryClassificationTests(unittest.TestCase):
    def test_every_repository_integration_module_is_classified(self):
        found = runner.discover_modules(runner.BACKEND_DIR / "integration_tests")
        self.assertEqual(runner.inventory_problems(found), [])
        self.assertIn("test_migrated_catalogue_emulator", runner.EXCLUDED_MODULES)
        self.assertEqual(runner.REQUIRED_MODULES[0], "test_production_rehearsal_disposable_emulator")

    def test_the_script_runs_standalone_and_refuses_outside_emulators_exec(self):
        env = {key: value for key, value in os.environ.items()
               if key not in ("FIRESTORE_EMULATOR_HOST", "FIREBASE_AUTH_EMULATOR_HOST", "GCLOUD_PROJECT")}
        completed = subprocess.run([sys.executable, str(runner.BACKEND_DIR / "scripts" / "run_disposable_integration.py")],
                                   env=env, capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(completed.returncode, runner.EXIT_REFUSED, completed.stdout + completed.stderr)
        self.assertIn("RESULT: REFUSED (no test ran)", completed.stdout)


if __name__ == "__main__":
    unittest.main()
