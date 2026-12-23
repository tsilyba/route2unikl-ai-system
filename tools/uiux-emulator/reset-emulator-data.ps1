# tools/uiux-emulator/reset-emulator-data.ps1 - deletes YOUR local emulator data and test logins, to start fresh.
# Stop windows 1, 2 and 3 first (Ctrl+C). Afterwards run 1, 2, 3 and 4 again: new fictional data and new passwords.
#   powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\reset-emulator-data.ps1
. (Join-Path $PSScriptRoot 'kit_config.ps1')

foreach ($n in 'Auth', 'Firestore', 'Backend') {
    if (Test-PortListening $Ports[$n]) { throw "Port $($Ports[$n]) ($n) is still in use: stop windows 1 and 2 with Ctrl+C first." }
}
if (-not (Test-Path -LiteralPath $KitHome)) { Write-Host "Nothing to reset: $KitHome does not exist."; return }
if (-not (Test-Path -LiteralPath $KitMarker)) {
    throw "Refusing: $KitHome is not a kit folder (the marker file .route2unikl-emulator-kit is missing). Nothing was deleted."
}
Write-Host "This deletes the LOCAL emulator data and test logins in:" -ForegroundColor Yellow
Write-Host "  $DataDir`n  $PrivateDir`n  $CatalogueDir"
Write-Host "It does not touch the project folder, the staging website or any real account."
$answer = Read-Host 'Type RESET to continue'
if ($answer -cne 'RESET') { Write-Host 'Nothing was deleted.'; return }
foreach ($dir in $DataDir, $PrivateDir, $CatalogueDir) {
    if (Test-Path $dir) { Remove-Item -Recurse -Force -LiteralPath $dir }
}
Write-Step 'Deleted. Start again with 1-start-emulators.ps1.'
