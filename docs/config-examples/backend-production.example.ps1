# Route2UniKL backend: PRODUCTION (project route2unikl). Example only. OWNER-AUTHORISED EACH TIME (CLAUDE.md).
# The capability policy enables NO gated workflow in production (recommendations, admin writes, account actions,
# registration, self-deletion stay off) until a separately authorised release changes the policy.
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID, Env:ROUTE2UNIKL_STAGING_PROJECT_ID, Env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH, Env:ROUTE2UNIKL_STAGING_CAPABILITIES -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'production'                          # backend/serviceAccountKey.json, project route2unikl
$env:ROUTE2UNIKL_CORS_ORIGINS = 'https://<production-frontend-host>'
# Prerequisite: the account-access backfill is applied and verified in route2unikl BEFORE this backend serves
# students: the backend refuses student data to any account without an active record (RELEASE_READINESS_RUNBOOK.md).
.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
