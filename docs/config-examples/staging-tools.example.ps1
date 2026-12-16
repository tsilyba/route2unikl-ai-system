# Route2UniKL STAGING data tools (M6-3C). Example only; placeholders. From backend/, in a NEW PowerShell window.
# Every command that WRITES (apply) is a separately approved owner step; plan / verify / dry runs only read.
# Credentials: the isolated impersonated ADC files (no key), absolute paths OUTSIDE the repository. Never set
# GOOGLE_APPLICATION_CREDENTIALS; the tools refuse it, every emulator variable and a foreign GOOGLE_CLOUD_PROJECT.
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:GOOGLE_CLOUD_PROJECT, Env:GCLOUD_PROJECT, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:FIREBASE_STORAGE_EMULATOR_HOST, Env:FIREBASE_DATABASE_EMULATOR_HOST, Env:ROUTE2UNIKL_FIREBASE_MODE, Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID -ErrorAction SilentlyContinue
$Inspector = '<absolute path to the INSPECTOR ADC file>'
$Migrator  = '<absolute path to the MIGRATOR ADC file>'
$Evidence  = '<new evidence folder OUTSIDE the repository>'

# 1. Seeder (fictional production-shaped data; scripts/staging_seed.py accepts ONLY the pinned staging project).
.venv\Scripts\python.exe -m scripts.staging_seed plan --mode staging --project <staging-project-id> --database "(default)" --credentials $Inspector --report "$Evidence\seed-plan.json"
#    Review the plan (state 'empty', 11 accounts, 66 documents) and note its plan_fingerprint. APPLY (approved step):
# .venv\Scripts\python.exe -m scripts.staging_seed apply --mode staging --project <staging-project-id> --database "(default)" --credentials $Migrator --approve-plan-fingerprint <plan_fingerprint> --confirm-project <staging-project-id> --confirm-database "(default)" --passwords-file "<file OUTSIDE the repository and outside the evidence folder>" --report "$Evidence\seed-apply.json"
.venv\Scripts\python.exe -m scripts.staging_seed verify --mode staging --project <staging-project-id> --database "(default)" --credentials $Inspector --report "$Evidence\seed-verify.json"

# 2. Catalogue release tool, read-only plan (expect 'planned' with source fingerprint 9ba7d591... after the seed).
.venv\Scripts\python.exe -m scripts.catalogue_2027_release plan --mode staging --project <staging-project-id> --database "(default)" --credentials $Inspector --plan-out "$Evidence\release-plan.json"

# 3. Account-access backfill dry run (backend staging mode with the inspector; expect 11 x create_missing_record).
$env:ROUTE2UNIKL_FIREBASE_MODE = 'staging'
$env:ROUTE2UNIKL_STAGING_PROJECT_ID = '<staging-project-id>'
$env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH = $Inspector
.venv\Scripts\python.exe -m scripts.account_access_backfill --expect-project <staging-project-id> --expect-service-account <inspector service account> --report "$Evidence\backfill-dry-run.json"
#    APPLY (approved step; a NEW window with the migrator file; --expect-service-account is required outside emulator mode):
# $env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH = $Migrator
# .venv\Scripts\python.exe -m scripts.account_access_backfill --expect-project <staging-project-id> --apply --confirm-project <staging-project-id> --expect-service-account <migrator service account> --report "$Evidence\backfill-apply.json"
