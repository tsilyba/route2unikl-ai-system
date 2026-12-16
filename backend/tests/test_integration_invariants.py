# backend/tests/test_integration_invariants.py
"""
M5-1 (Full Admin-Student Integration Verification): route-level invariants that hold across BOTH modules, checked on
the real routers (every conditional router included, as in emulator mode), plus the admin-facing status texts that the
Student Batch 3 cut-over made inaccurate.

Run from the backend directory:
    python -m unittest tests.test_integration_invariants -v

Safety: no Firebase app, emulator, network or AI provider; routers are inspected, and the system-information route is
called with token verification patched.
"""
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from tests import isolation  # noqa: E402

isolation.require_guards(isolation.UNIT)

from fastapi import FastAPI  # noqa: E402
from fastapi.routing import APIRoute  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from routes import (account_self_service, admin_account_actions, admin_overview, admin_programme_drafts,  # noqa: E402
                    admin_programs, admin_system, admin_users, assessment, auth_check, programs, registration,
                    student_academic_profile, student_ocr, student_recommendations)
from services import program_draft_service as drafts  # noqa: E402
from services import system_service as system  # noqa: E402
from tests.test_auth import bearer, fake_verify_id_token  # noqa: E402

STUDENT_ROUTERS = (("/api/assessment", assessment.router), ("/api/me", student_academic_profile.router),
                   ("/api/me", student_academic_profile.simulation_router), ("/api/me/ocr", student_ocr.router),
                   ("/api/me", student_recommendations.router))
ADMIN_ROUTERS = (("/api/admin/users", admin_users.router), ("/api/admin/programs", admin_programs.router),
                 ("/api/admin/programs", admin_programs.write_router),
                 ("/api/admin/programme-drafts", admin_programme_drafts.router),
                 ("/api/admin/programme-drafts", admin_programme_drafts.write_router),
                 ("/api/admin", admin_overview.router), ("/api/admin/system", admin_system.router),
                 ("/api/admin/system", admin_system.write_router),
                 ("/api/admin/users", admin_account_actions.router),
                 ("/api/admin/account-operations", admin_account_actions.operations_router))


def dependencies(route):
    names = set()

    def walk(dependant):
        for sub in dependant.dependencies:
            if sub.call is not None:
                names.add(getattr(sub.call, "__name__", repr(sub.call)))
            walk(sub)
    walk(route.dependant)
    return names


def routes_of(routers):
    for prefix, router in routers:
        for route in router.routes:
            if isinstance(route, APIRoute):
                yield prefix + route.path, sorted(route.methods), dependencies(route)


class RoleSeparationTests(unittest.TestCase):
    def test_every_student_data_route_applies_the_account_access_guard_and_no_admin_route_does(self):
        seen = 0
        for path, methods, deps in routes_of(STUDENT_ROUTERS):
            seen += 1
            self.assertIn("require_student_data_access", deps, f"{methods} {path}")
            self.assertNotIn("require_admin", deps, f"{methods} {path}")
        self.assertGreaterEqual(seen, 16, "assessment, profile, OCR, recommendations and preparation plan")

    def test_every_admin_route_requires_the_admin_claim(self):
        seen = 0
        for path, methods, deps in routes_of(ADMIN_ROUTERS):
            seen += 1
            self.assertIn("require_admin", deps, f"{methods} {path}")
            self.assertNotIn("require_student_data_access", deps, f"{methods} {path}")
        admin_verify = [deps for path, _, deps in routes_of((("/api", auth_check.router),)) if path == "/api/admin/verify"]
        self.assertEqual(len(admin_verify), 1)
        self.assertIn("require_admin", admin_verify[0])
        self.assertGreaterEqual(seen, 30)

    def test_admin_writes_account_actions_and_self_deletion_exist_only_in_emulator_mode(self):
        for prefix, router in (("/api/admin/programs", admin_programs.write_router),
                               ("/api/admin/programme-drafts", admin_programme_drafts.write_router),
                               ("/api/admin/system", admin_system.write_router),
                               ("/api/admin/users", admin_account_actions.router),
                               ("/api/admin/account-operations", admin_account_actions.operations_router),
                               ("/api/account", account_self_service.router),
                               ("/api/me", student_academic_profile.simulation_router)):
            for path, methods, deps in routes_of(((prefix, router),)):
                self.assertIn("require_local_emulator", deps, f"{methods} {path}")

    def test_public_routes_are_read_only_and_never_return_student_data(self):
        public = list(routes_of((("/api/programs", programs.router), ("/api/announcements", admin_system.public_router))))
        self.assertTrue(public)
        for path, methods, deps in public:
            self.assertEqual(methods, ["GET"], path)
            self.assertFalse({"require_admin", "require_student_data_access"} & deps, path)
        self.assertTrue(registration.router.routes, "registration exists (emulator only; tested elsewhere)")

    def test_recommendation_routes_read_server_sessions_not_the_browser_mirror(self):
        source = (BACKEND_DIR / "routes" / "student_recommendations.py").read_text(encoding="utf-8")
        self.assertNotIn("ai_assessments", source)
        self.assertNotIn("calculate_program_recommendations", source)
        self.assertNotIn("unikl_foundation_testplan", source)
        self.assertIn("trusted_evidence", source)


class AdminStatusTextTests(unittest.TestCase):
    """M5-1 defect: after the Student Batch 3 cut-over the admin System Information still said that students receive
    recommendations from the original minimum-grade criteria and that the eligibility rules were not used."""

    def feature(self, info, name):
        return next(f for f in info["features"] if f["name"] == name)

    def test_system_information_reflects_the_structured_recommendation_switch(self):
        for enabled, state in ((True, "available"), (False, "not_active")):
            info = system.system_info(True, enabled)
            feature = self.feature(info, "Student recommendations and preparation plans")
            self.assertEqual(feature["state"], state)
            self.assertIn("original minimum-grade recommendations are retired", feature["note"])
            text = json.dumps(info["features"])
            self.assertNotIn("Students receive recommendations from the original", text)
            self.assertNotIn("not yet used for student recommendations", text)
        self.assertEqual(self.feature(system.system_info(True), "Publishing programme drafts")["state"], "available")
        self.assertEqual(self.feature(system.system_info(False), "Publishing programme drafts")["state"], "read_only")

    def test_the_route_reports_the_server_switch(self):
        app = FastAPI()
        app.include_router(admin_system.router, prefix="/api/admin/system")
        client = TestClient(app)
        with mock.patch("core.auth.firebase_auth.verify_id_token", side_effect=fake_verify_id_token), \
                mock.patch("core.auth._ensure_firebase_app"), \
                mock.patch("core.auth.verify_current_admin", return_value=None):
            for enabled, state in ((True, "available"), (False, "not_active")):
                with mock.patch.object(admin_system, "structured_recommendations_enabled", return_value=enabled):
                    body = client.get("/api/admin/system/info", headers=bearer("admin-token")).json()
                self.assertEqual(self.feature(body, "Student recommendations and preparation plans")["state"], state)
            self.assertEqual(client.get("/api/admin/system/info", headers=bearer("student-token")).status_code, 403)

    def test_publication_is_controlled_not_gated(self):
        """M5-2: the blanket gate is replaced by a controlled publication with explicit blockers."""
        self.assertFalse(hasattr(drafts, "PUBLICATION_GATE"))
        self.assertIn("appears in the student catalogue", drafts.PUBLICATION_NOTICE)
        self.assertEqual(drafts.PUBLISHABLE_RULE_STATES, ("RULES_VERIFIED", "RULES_PROVISIONAL"))


if __name__ == "__main__":
    unittest.main()
