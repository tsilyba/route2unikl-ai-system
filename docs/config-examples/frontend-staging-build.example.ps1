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
# M6-3D: the PUBLIC reCAPTCHA Enterprise site key for Firebase App Check (registration and profile completion).
# Optional for the build; without it those two requests fail closed in the browser. Never a debug token or secret.
$env:VITE_STAGING_APP_CHECK_SITE_KEY = '<staging reCAPTCHA Enterprise site key>'
# Build into dist-hosting (Firebase Hosting's folder; git-ignored), never over the existing frontend/dist:
npm run build -- --mode staging --outDir dist-hosting --emptyOutDir
