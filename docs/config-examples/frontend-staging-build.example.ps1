# Route2UniKL frontend: STAGING BUILD. From frontend/, in a NEW PowerShell window. Example only.
# The build validates this configuration first and refuses to build otherwise (finding L-B).
# All values are public Firebase web configuration and the public API address: never a secret or provider key.
Remove-Item Env:VITE_USE_FIREBASE_EMULATORS -ErrorAction SilentlyContinue
$env:VITE_ROUTE2UNIKL_ENV = 'staging'
$env:VITE_ROUTE2UNIKL_API_BASE_URL = 'https://<staging-api-host>'       # exact https origin, no path
$env:VITE_ROUTE2UNIKL_STAGING_PROJECT_ID = '<staging-project-id>'
$env:VITE_STAGING_FIREBASE_API_KEY = '<staging web API key>'
$env:VITE_STAGING_FIREBASE_AUTH_DOMAIN = '<staging-project-id>.firebaseapp.com'
$env:VITE_STAGING_FIREBASE_PROJECT_ID = '<staging-project-id>'
$env:VITE_STAGING_FIREBASE_STORAGE_BUCKET = '<staging-project-id>.firebasestorage.app'
$env:VITE_STAGING_FIREBASE_MESSAGING_SENDER_ID = '<staging project number>'
$env:VITE_STAGING_FIREBASE_APP_ID = '1:<staging project number>:web:<app hash>'
npm run build -- --mode staging
