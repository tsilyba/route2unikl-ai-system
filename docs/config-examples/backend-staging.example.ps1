# Route2UniKL backend: STAGING (a separate Firebase project with fictional accounts). Example only.
# LOCAL staging backend (the owner's machine; M6-3C). The HOSTED backend (Cloud Run) uses the attached runtime
# identity instead: backend-cloud-run-staging.env.example (M6-3D). Starting either is a separately approved step.
# Never route2unikl, never a demo- project. From backend/, in a NEW PowerShell window.
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:GOOGLE_CLOUD_PROJECT, Env:GCLOUD_PROJECT, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'staging'
$env:ROUTE2UNIKL_STAGING_PROJECT_ID = '<staging-project-id>'
# The RUNTIME identity's credential file, absolute and OUTSIDE the repository: either a service-account key of the
# staging project, or (M6-3C, no key) the impersonated-service-account ADC file created with
#   gcloud auth application-default login --impersonate-service-account=<runtime service account>
# in an isolated CLOUDSDK_CONFIG folder. An impersonated file works only where its source login exists (the owner's
# machine); a hosted backend needs its own credential (M6-3D decision).
$env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH = '<absolute path OUTSIDE the repository to the runtime credential file>'
$env:ROUTE2UNIKL_CORS_ORIGINS = 'https://<staging-frontend-host>'          # exact https origins, comma-separated
# Staging enables NOTHING unless listed (exact names; an unknown name disables the whole list):
#   structured_recommendations, admin_catalogue_writes, account_actions, registration, self_deletion
$env:ROUTE2UNIKL_STAGING_CAPABILITIES = 'account_actions,self_deletion,admin_catalogue_writes,structured_recommendations'
$env:ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS = 'enabled'                   # also required for recommendations / plans
# Registration (and profile completion) need App Check in staging (RELEASE_READINESS_RUNBOOK.md section 11); the
# frontend initialises App Check since M6-3D, but a local backend on 127.0.0.1 is not a registered App Check domain:
# rehearse registration against the hosted staging deployment only.
# $env:ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION = 'app_check'
# Assessment: no provider is approved for students; leave unset (the assessment answers 503 "not configured").
# Prerequisite: the account-access backfill is applied and verified in this project (RELEASE_READINESS_RUNBOOK.md).
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000     # hosted: behind the platform's HTTPS
