# tools/uiux-emulator/4-create-test-data.ps1 - creates the fictional emulator test data (safe to run again).
# Needs windows 1 (emulators) and 2 (backend) running. Run it in a 4th window, or any window that is free.
#   powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\4-create-test-data.ps1
. (Join-Path $PSScriptRoot 'kit_config.ps1')

if (-not (Test-PortListening $Ports.Auth) -or -not (Test-PortListening $Ports.Firestore)) { throw "Start window 1 (1-start-emulators.ps1) first." }
if (-not (Test-PortListening $Ports.Backend)) { throw "Start window 2 (2-start-backend.ps1) first." }
Initialize-KitHome
New-Item -ItemType Directory -Force -Path $PrivateDir, $CatalogueDir | Out-Null

Write-Step 'Creating the fictional test data in the LOCAL emulator (catalogue, accounts, announcements)'
Push-Location (Join-Path $RepoRoot 'backend')
try {
    Invoke-WithEnvironment -Set (Get-BackendEmulatorEnvironment) -Body {
        & $BackendPython (Join-Path $PSScriptRoot 'seed_emulator.py') --logins $LoginsFile --catalogue-dir $CatalogueDir `
            --backend "http://127.0.0.1:$($Ports.Backend)" --auth-port $Ports.Auth
        if ($LASTEXITCODE -ne 0) { throw "Creating the test data stopped (exit $LASTEXITCODE). Read the message above." }
    }
} finally {
    Pop-Location
}
Write-Step 'Done. Next: 5-check-setup.ps1, then show-logins.ps1 for the sign-in details.'
