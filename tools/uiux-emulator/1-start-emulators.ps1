# tools/uiux-emulator/1-start-emulators.ps1 - WINDOW 1: Firebase Authentication + Firestore emulators (local only).
# Stop with Ctrl+C (once) and WAIT until it says the emulators stopped: that is when your test data is saved.
#   powershell -ExecutionPolicy Bypass -File .\tools\uiux-emulator\1-start-emulators.ps1
. (Join-Path $PSScriptRoot 'kit_config.ps1')

Write-Step 'Checking Java (the Firestore emulator needs Java 21 or newer)'
if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
    throw "Java was not found. Install a Java 21+ JDK (for example Microsoft Build of OpenJDK 21), then open a NEW terminal."
}
# "java -version" prints to stderr; read it through cmd so Windows PowerShell 5.1 does not treat it as an error.
$javaLine = (cmd /c 'java -version 2>&1' | Select-Object -First 1) -as [string]
if ($javaLine -notmatch '"(\d+)') { throw "Could not read the Java version from: $javaLine" }
if ([int]$Matches[1] -lt 21) { throw "Java $($Matches[1]) found; the Firestore emulator needs Java 21 or newer." }
Write-Host "    $javaLine"

Write-Step 'Checking the Firebase CLI'
$firebaseCmd = Get-Command firebase.cmd -ErrorAction SilentlyContinue
if (-not $firebaseCmd) { throw "The Firebase CLI was not found. Run: npm install -g firebase-tools   (then open a NEW terminal)" }
$firebaseJs = Join-Path (Split-Path $firebaseCmd.Source) 'node_modules\firebase-tools\lib\bin\firebase.js'
# Started through node directly (no "Terminate batch job?" prompt on Ctrl+C); firebase.cmd if npm uses another layout.
$firebaseRun = if (Test-Path $firebaseJs) { @('node', $firebaseJs) } else { @($firebaseCmd.Source) }

Assert-PortsFree @('Auth', 'Firestore', 'Hub', 'Logging', 'FirestoreWs')

Initialize-KitHome
New-Item -ItemType Directory -Force -Path $EmulatorDir, $DataDir | Out-Null
# The current security rules of THIS checkout, and an emulator-only configuration (no hosting, no deploy target).
Copy-Item (Join-Path $RepoRoot 'firestore.rules') (Join-Path $EmulatorDir 'firestore.rules') -Force
$config = [ordered]@{
    firestore = [ordered]@{ rules = 'firestore.rules' }
    emulators = [ordered]@{
        singleProjectMode = $true
        hub = [ordered]@{ host = '127.0.0.1'; port = $Ports.Hub }
        logging = [ordered]@{ host = '127.0.0.1'; port = $Ports.Logging }
        auth = [ordered]@{ host = '127.0.0.1'; port = $Ports.Auth }
        firestore = [ordered]@{ host = '127.0.0.1'; port = $Ports.Firestore; websocketPort = $Ports.FirestoreWs }
        ui = [ordered]@{ enabled = $false }
    }
}
$configPath = Join-Path $EmulatorDir 'firebase.json'
Write-Utf8NoBom $configPath ($config | ConvertTo-Json -Depth 6)

$cliArgs = @('emulators:start', '--only', 'auth,firestore', '--project', $ProjectId, '--config', $configPath, '--export-on-exit', $DataDir)
if (Test-Path (Join-Path $DataDir 'firebase-export-metadata.json')) {
    $cliArgs += @('--import', $DataDir)
    Write-Step "Loading your saved emulator data from $DataDir"
} else {
    Write-Step 'No saved emulator data yet: starting empty (run 4-create-test-data.ps1 once the backend is running)'
}

Write-Step "Starting the emulators for $ProjectId (Auth 127.0.0.1:$($Ports.Auth), Firestore 127.0.0.1:$($Ports.Firestore))"
Push-Location $EmulatorDir      # the Firebase CLI writes its debug logs here, never inside the repository
try {
    Invoke-WithEnvironment -Set @{} -Body {
        $exe = $firebaseRun[0]; $pre = @($firebaseRun | Select-Object -Skip 1)
        & $exe @pre @cliArgs
    }
} finally {
    Pop-Location
}
