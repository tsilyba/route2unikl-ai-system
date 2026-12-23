# tools/uiux-emulator/3-start-website.ps1 - WINDOW 3: the React website in EMULATOR mode.
# Open http://localhost:5173 afterwards. Stop with Ctrl+C.
#   powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\3-start-website.ps1
. (Join-Path $PSScriptRoot 'kit_config.ps1')

$frontend = Join-Path $RepoRoot 'frontend'
if (-not (Test-Path (Join-Path $frontend 'node_modules\vite\bin\vite.js'))) {
    throw "frontend\node_modules is missing. From the frontend folder run:  npm ci"
}
Assert-PortsFree @('Frontend')

$set = @{ VITE_ROUTE2UNIKL_ENV = 'emulator'; VITE_USE_FIREBASE_EMULATORS = 'true' }
if ($Ports.Backend -ne 8000) { $set.VITE_ROUTE2UNIKL_API_BASE_URL = "http://127.0.0.1:$($Ports.Backend)" }

Write-Step "Starting the website on http://localhost:$($Ports.Frontend) (emulator mode: no real Firebase)"
Push-Location $frontend
try {
    # No "--mode staging": .env.staging.local is NOT loaded in emulator mode.
    Invoke-WithEnvironment -Set $set -Body {
        & node .\node_modules\vite\bin\vite.js --host=127.0.0.1 "--port=$($Ports.Frontend)" --strictPort
    }
} finally {
    Pop-Location
}
