# backend/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from core.firebase import initialize_firebase
from routes.assessment import router as assessment_router
from routes.auth_check import router as auth_check_router
from routes.admin_users import router as admin_users_router
from routes.registration import registration_enabled, router as registration_router
from routes.admin_account_actions import (account_actions_enabled, operations_router as account_operations_router,
                                          router as account_actions_router)
from routes.account_self_service import router as self_service_router, self_service_enabled
from routes.programs import router as programs_router
from routes.admin_programs import (programme_writes_enabled, router as admin_programs_router,
                                   write_router as admin_programs_write_router)
from routes.admin_programme_drafts import (router as admin_drafts_router,
                                           write_router as admin_drafts_write_router)
from routes.admin_overview import router as admin_overview_router
from routes.student_academic_profile import (ocr_simulation_enabled, router as student_profile_router,
                                              simulation_router as student_ocr_simulation_router)
from routes.student_ocr import router as student_ocr_router
from routes.student_recommendations import router as student_recommendations_router
from routes.admin_system import (public_router as announcements_public_router, router as admin_system_router,
                                 write_router as admin_system_write_router)

app = FastAPI(
    title="Route2UniKL API",
    description="Backend for the Major Selection Support System"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], # React port
    allow_credentials=True,
    allow_methods=["*"], # Allows all methods like GET, POST, PUT, DELETE
    allow_headers=["*"], # Allows all headers
)

# AI assessment (server-owned sessions) and the legacy recommendation endpoint
app.include_router(assessment_router, prefix="/api/assessment", tags=["AI Assessment"])

# Mount read-only authentication / admin-authorization check endpoints
app.include_router(auth_check_router, prefix="/api", tags=["Auth"])

# Mount read-only Admin "Manage Users" endpoints (require_admin; M3A)
app.include_router(admin_users_router, prefix="/api/admin/users", tags=["Admin Users"])

# Mount the public, read-only programme endpoints (M4-1): Firestore `programs` through the shared
# repository (services/program_repository.py). No write routes; no fallback to the static JSON.
app.include_router(programs_router, prefix="/api/programs", tags=["Programmes"])

# Admin "Manage Programmes" (Admin Batch 1): read routes (require_admin) in every mode; the audited write routes
# are mounted ONLY in Firebase emulator mode, like the account actions (their router also answers 404 outside it).
app.include_router(admin_programs_router, prefix="/api/admin/programs", tags=["Admin Programmes"])
# Admin Batch 2: programme drafts, read-only overviews (dashboard, M5 criteria, M6 resources, combined audit) and
# M7 system information / announcements. Reads in every mode; writes ONLY in Firebase emulator mode.
app.include_router(admin_drafts_router, prefix="/api/admin/programme-drafts", tags=["Admin Programme Drafts"])
app.include_router(admin_overview_router, prefix="/api/admin", tags=["Admin Overview"])
app.include_router(admin_system_router, prefix="/api/admin/system", tags=["Admin System"])
app.include_router(announcements_public_router, prefix="/api/announcements", tags=["Announcements"])
# Student academic profile (Student Batch 1): the only writer of results/{uid}; identity from the verified token.
app.include_router(student_profile_router, prefix="/api/me", tags=["Student academic profile"])
# Result-slip reading (Student Batch 1B): uploads are refused unless a provider is configured AND permitted for
# students by policy (none is today) and current consent is recorded. The local developer demonstration (emulator
# only, listed developer uids, approved fictional slips only) is gated separately in services/ocr_service.py.
app.include_router(student_ocr_router, prefix="/api/me/ocr", tags=["Student result-slip reading"])
# Structured recommendations (Student Batch 2, M4-4C): answers 404 unless ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS is
# exactly "enabled" AND the backend runs in Firebase emulator mode (checked per request).
app.include_router(student_recommendations_router, prefix="/api/me", tags=["Student structured recommendations"])
if ocr_simulation_enabled():
    app.include_router(student_ocr_simulation_router, prefix="/api/me",
                       tags=["Student academic profile (local emulator only)"])
if programme_writes_enabled():
    app.include_router(admin_programs_write_router, prefix="/api/admin/programs",
                       tags=["Admin Programmes (local emulator only)"])
    app.include_router(admin_drafts_write_router, prefix="/api/admin/programme-drafts",
                       tags=["Admin Programme Drafts (local emulator only)"])
    app.include_router(admin_system_write_router, prefix="/api/admin/system",
                       tags=["Admin System (local emulator only)"])

# Trusted student registration (M3B-1B-P1-B2A): mounted ONLY when the backend starts in Firebase
# emulator mode, for local development and tests. In production mode the route does not exist
# (and the router itself would answer 404 outside emulator mode).
if registration_enabled():
    app.include_router(registration_router, prefix="/api/account", tags=["Account (local emulator only)"])

# Admin Disable / Enable / Delete account actions (M3B-2, M3B-3): mounted ONLY in Firebase emulator mode, like
# registration. In production mode these routes do not exist (and the routers themselves would answer 404
# outside emulator mode).
if account_actions_enabled():
    app.include_router(account_actions_router, prefix="/api/admin/users",
                       tags=["Admin account actions (local emulator only)"])
    app.include_router(account_operations_router, prefix="/api/admin/account-operations",
                       tags=["Admin account actions (local emulator only)"])

# Student self-service account deletion (M3C): mounted ONLY in Firebase emulator mode, like the account
# actions it reuses. In production mode the route does not exist (and the router would answer 404).
if self_service_enabled():
    app.include_router(self_service_router, prefix="/api/account", tags=["Account (local emulator only)"])

try:
    db = initialize_firebase()
    print("Firebase successfully connected!")
except Exception as e:
    print(f"Error connecting to Firebase: {e}")

@app.get("/")
def read_root():
    return {
        "status": "success", 
        "message": "Welcome to the Route2UniKL Backend! Server and Database are active."
    }