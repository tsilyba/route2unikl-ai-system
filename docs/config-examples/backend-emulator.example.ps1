# Route2UniKL backend: LOCAL EMULATORS (day-to-day development). From backend/, in a NEW PowerShell window.
# Example only; no real value. The emulators must be running (CLAUDE.md "Local startup").
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:GOOGLE_CLOUD_PROJECT, Env:GCLOUD_PROJECT -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'emulator'
$env:ROUTE2UNIKL_EMULATOR_PROJECT_ID = 'demo-route2unikl'
$env:FIREBASE_AUTH_EMULATOR_HOST = '127.0.0.1:9099'
$env:FIRESTORE_EMULATOR_HOST = '127.0.0.1:8080'
# Optional: the default CORS origins are http://localhost:5173 and http://127.0.0.1:5173.
# $env:ROUTE2UNIKL_CORS_ORIGINS = 'http://127.0.0.1:5173'
# Optional workflows (emulator only unless the staging policy lists them):
# $env:ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS = 'enabled'
# $env:ROUTE2UNIKL_ASSESSMENT_PROVIDER = 'synthetic_demo'     # labelled demonstration questions, emulator only
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
