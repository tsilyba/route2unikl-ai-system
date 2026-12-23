# tools/uiux-emulator/show-logins.ps1 - shows YOUR local emulator test logins (fictional; emulator only).
#   powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\show-logins.ps1
. (Join-Path $PSScriptRoot 'kit_config.ps1')

if (-not (Test-Path $LoginsFile)) { throw "No test logins yet: run 4-create-test-data.ps1 first." }
$data = Get-Content -Raw -Encoding UTF8 $LoginsFile | ConvertFrom-Json
Write-Host ''
Write-Host '  EMULATOR ONLY - these accounts exist only in your local emulator (http://localhost:5173).' -ForegroundColor Yellow
Write-Host '  They do NOT work on the staging website (5174). Do not paste them into chats, GitHub or files in the project.' -ForegroundColor Yellow
Write-Host ''
$data.accounts | Select-Object @{n = 'Use'; e = { if ($_.label -eq 'admin') { 'Administrator' } elseif ($_.label -eq 'delete-me') { 'Student (for delete tests)' } else { "Student ($($_.role))" } } },
    email, password | Format-Table -AutoSize
Write-Host "  Stored in: $LoginsFile (outside the project folder)"
