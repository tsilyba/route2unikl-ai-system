# tools/uiux-emulator/2-start-backend.ps1 - WINDOW 2: FastAPI backend in EMULATOR mode (all admin features on).
# Stop with Ctrl+C.
#   powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\2-start-backend.ps1
. (Join-Path $PSScriptRoot 'kit_config.ps1')

if (-not (Test-Path $BackendPython)) {
    throw "backend\.venv is missing. From the backend folder run:  python -m venv .venv  then  .venv\Scripts\python.exe -m pip install -r requirements.txt"
}
if (-not (Test-PortListening $Ports.Auth) -or -not (Test-PortListening $Ports.Firestore)) {
    throw "The emulators are not running. Start window 1 first (1-start-emulators.ps1) and wait for 'All emulators ready'."
}
Assert-PortsFree @('Backend')

Write-Step "Starting the backend on http://127.0.0.1:$($Ports.Backend) (emulator mode, project $ProjectId)"
Push-Location (Join-Path $RepoRoot 'backend')
try {
    Invoke-WithEnvironment -Set (Get-BackendEmulatorEnvironment) -Body {
        & $BackendPython -m uvicorn main:app --host 127.0.0.1 --port $Ports.Backend
    }
} finally {
    Pop-Location
}
