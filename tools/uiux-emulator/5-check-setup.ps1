# tools/uiux-emulator/5-check-setup.ps1 - checks that everything is running and the admin features work (read-only).
#   powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\5-check-setup.ps1
. (Join-Path $PSScriptRoot 'kit_config.ps1')

if (-not (Test-Path $LoginsFile)) { throw "No test data yet: run 4-create-test-data.ps1 first." }
New-Item -ItemType Directory -Force -Path $CatalogueDir | Out-Null
Push-Location (Join-Path $RepoRoot 'backend')
try {
    Invoke-WithEnvironment -Set (Get-BackendEmulatorEnvironment) -Body {
        & $BackendPython (Join-Path $PSScriptRoot 'check_emulator.py') --logins $LoginsFile --catalogue-dir $CatalogueDir `
            --backend "http://127.0.0.1:$($Ports.Backend)" --frontend "http://127.0.0.1:$($Ports.Frontend)" --auth-port $Ports.Auth
        $script:checkExit = $LASTEXITCODE
    }
} finally {
    Pop-Location
}
exit $script:checkExit
