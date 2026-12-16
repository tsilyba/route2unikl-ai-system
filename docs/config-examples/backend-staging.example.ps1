# Route2UniKL backend: STAGING (a separate Firebase project with fictional accounts). Example only.
# NOT USABLE YET: no staging project exists (M3D-1). Never route2unikl, never a demo- project.
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'staging'
$env:ROUTE2UNIKL_STAGING_PROJECT_ID = '<staging-project-id>'
$env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH = '<absolute path OUTSIDE the repository to the staging service-account key>'
$env:ROUTE2UNIKL_CORS_ORIGINS = 'https://<staging-frontend-host>'          # exact https origins, comma-separated
# Staging enables NOTHING unless listed (exact names; an unknown name disables the whole list):
#   structured_recommendations, admin_catalogue_writes, account_actions, registration, self_deletion
$env:ROUTE2UNIKL_STAGING_CAPABILITIES = 'registration,account_actions,self_deletion,admin_catalogue_writes,structured_recommendations'
$env:ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS = 'enabled'                   # also required for recommendations / plans
# Assessment: no provider is approved for students; leave unset (the assessment answers 503 "not configured").
# Prerequisite: the account-access backfill is applied and verified in this project (RELEASE_READINESS_RUNBOOK.md).
.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000       # behind the hosting platform's HTTPS
