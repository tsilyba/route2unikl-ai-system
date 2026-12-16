# Route2UniKL frontend: PRODUCTION BUILD. Example only. OWNER-AUTHORISED (CLAUDE.md).
# The six VITE_FIREBASE_* values of route2unikl come from frontend/.env (public web configuration); never set
# VITE_ROUTE2UNIKL_ENV in frontend/.env. The build refuses any missing, emulator or staging setting.
Remove-Item Env:VITE_USE_FIREBASE_EMULATORS, Env:VITE_ROUTE2UNIKL_STAGING_PROJECT_ID -ErrorAction SilentlyContinue
$env:VITE_ROUTE2UNIKL_ENV = 'production'
$env:VITE_ROUTE2UNIKL_API_BASE_URL = 'https://<production-api-host>'
npm run build
