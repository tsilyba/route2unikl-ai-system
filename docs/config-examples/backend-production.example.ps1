# Route2UniKL backend: PRODUCTION (project route2unikl). Example only. OWNER-AUTHORISED EACH TIME (CLAUDE.md).
# Placeholders only: no key, password, token or credential path belongs in this file. backend/serviceAccountKey.json is
# the fixed location the backend reads in production; it is never committed, printed or copied.
#
# Capability policy (backend/core/environment_policy.py):
#   * DEFAULT: production enables NO gated workflow (recommendations, admin catalogue writes, account actions,
#     registration, self-deletion and the development tools stay off).
#   * M6-4 P0A (FYP demonstration): ONLY structured recommendations may be enabled, and only with BOTH settings of
#     section B. Registration, account actions, self-deletion, catalogue writes, OCR and the synthetic assessment can
#     never be enabled in production. Nothing in this file enables an AI assessment provider.
#
# Before this backend serves students (each a separately approved gate; RELEASE_READINESS_RUNBOOK.md section 19): the
# production account-access backfill applied and verified (the backend refuses student data to any account without an
# active record), and the 2027 catalogue release (without it no programme has established requirements).
#
# Assessment provider: the backend also reads backend/.env, which never overrides this window. In production
# ROUTE2UNIKL_ASSESSMENT_PROVIDER must be unset in BOTH this window and backend/.env (no provider is approved for
# students; live AI calls need the owner's approval). Check the variable NAME only; never print backend/.env.
#
# From backend/, in a NEW PowerShell window. Clears emulator, staging, AI-provider, OCR and earlier production settings,
# so the default below enables nothing. Only these two lines run as written; every option is a commented example.
Remove-Item Env:GOOGLE_APPLICATION_CREDENTIALS, Env:GOOGLE_CLOUD_PROJECT, Env:GCLOUD_PROJECT, Env:FIREBASE_AUTH_EMULATOR_HOST, Env:FIRESTORE_EMULATOR_HOST, Env:ROUTE2UNIKL_EMULATOR_PROJECT_ID, Env:ROUTE2UNIKL_STAGING_PROJECT_ID, Env:ROUTE2UNIKL_SERVICE_ACCOUNT_PATH, Env:ROUTE2UNIKL_STAGING_CAPABILITIES, Env:ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE, Env:ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT, Env:ROUTE2UNIKL_LOCAL_STAGING, Env:ROUTE2UNIKL_PRODUCTION_CAPABILITIES, Env:ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS, Env:ROUTE2UNIKL_LOCAL_PRODUCTION, Env:ROUTE2UNIKL_ASSESSMENT_PROVIDER, Env:ROUTE2UNIKL_ASSESSMENT_MODEL, Env:ROUTE2UNIKL_OCR_PROVIDER, Env:ROUTE2UNIKL_OCR_DEMO_MODE -ErrorAction SilentlyContinue
$env:ROUTE2UNIKL_FIREBASE_MODE = 'production'                          # backend/serviceAccountKey.json, project route2unikl

# --- A. HOSTED production (future, post-FYP release; NOT part of the FYP demonstration; nothing is deployed) ---------
# The hosting platform starts the server behind its HTTPS front end. Never set ROUTE2UNIKL_LOCAL_PRODUCTION there: the
# backend refuses it when a hosted-runtime variable such as K_SERVICE is present. Default: no capability enabled.
# $env:ROUTE2UNIKL_CORS_ORIGINS = 'https://<production-frontend-host>'

# --- B. OPTIONAL: structured recommendations (the ONLY production capability; BOTH lines are required) ---------------
# Any other, extra, empty or repeated name disables the whole list (fail closed).
# $env:ROUTE2UNIKL_PRODUCTION_CAPABILITIES = 'structured_recommendations'
# $env:ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS = 'enabled'

# --- C. LOCAL production (M6-4 P0A; the owner's machine; REAL production Firebase; not run yet; each run approved) ----
# Bind EXACTLY 127.0.0.1: never 0.0.0.0, a LAN or a public interface. Never use backend/Dockerfile for this (it binds
# 0.0.0.0, and a local container does not guarantee the hosted-runtime guard). CORS lists only the exact loopback
# origins of the local frontend (port 5175); the backend refuses any non-loopback or portless origin in this mode.
# $env:ROUTE2UNIKL_LOCAL_PRODUCTION = 'enabled'
# $env:ROUTE2UNIKL_CORS_ORIGINS = 'http://localhost:5175,http://127.0.0.1:5175'
# .venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8002
#
# Matching frontend: from frontend/, in ANOTHER new PowerShell window. Vite dev server only (every build refuses the
# flag). The six VITE_FIREBASE_* values come from frontend/.env (public web configuration); never set
# VITE_ROUTE2UNIKL_ENV there. The dev server refuses any remaining emulator or staging variable.
# Remove-Item Env:VITE_USE_FIREBASE_EMULATORS, Env:VITE_ROUTE2UNIKL_STAGING_PROJECT_ID, Env:VITE_ROUTE2UNIKL_LOCAL_STAGING, Env:VITE_STAGING_APP_CHECK_SITE_KEY, Env:VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN -ErrorAction SilentlyContinue
# $env:VITE_ROUTE2UNIKL_ENV = 'production'
# $env:VITE_ROUTE2UNIKL_LOCAL_PRODUCTION = 'true'
# $env:VITE_ROUTE2UNIKL_API_BASE_URL = 'http://127.0.0.1:8002'
# node .\node_modules\vite\bin\vite.js --host=127.0.0.1 --port=5175 --strictPort
# Then open http://localhost:5175. Production registration is closed; existing accounts sign in under the access checks.
