# tools/uiux-emulator/kit_config.ps1 - shared settings for the UI/UX emulator kit (dot-sourced by the numbered scripts).
#
# EMULATOR ONLY. Nothing here contacts real Firebase: the project is the demo project demo-route2unikl, every host is
# 127.0.0.1, and no Google credential is used. Kit data (emulator data, fictional test logins, catalogue plan records)
# lives OUTSIDE the repository, in %USERPROFILE%\route2unikl-emulator-uiux, so nothing generated can be committed.
$ErrorActionPreference = 'Stop'

function Get-FullPathWithSlash([string]$Path) {
    return [System.IO.Path]::GetFullPath($Path).TrimEnd('\') + '\'
}

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$KitHome = if ($env:R2U_KIT_HOME) { $env:R2U_KIT_HOME } else { Join-Path $HOME 'route2unikl-emulator-uiux' }
if (-not [System.IO.Path]::IsPathRooted($KitHome)) { throw "The kit folder must be a full path (for example C:\Users\you\route2unikl-emulator-uiux): $KitHome" }
$KitHome = [System.IO.Path]::GetFullPath($KitHome).TrimEnd('\')
$kitFull = Get-FullPathWithSlash $KitHome
if ($kitFull.StartsWith((Get-FullPathWithSlash $RepoRoot), [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "The kit folder must be outside the repository (it holds test logins and emulator data): $KitHome"
}
if ($kitFull -ieq (Get-FullPathWithSlash ([System.IO.Path]::GetPathRoot($KitHome))) -or $kitFull -ieq (Get-FullPathWithSlash $HOME)) {
    throw "The kit folder must be its own folder, not a drive root or your user folder: $KitHome"
}
# Marker that identifies a kit folder; reset-emulator-data.ps1 deletes only inside a folder that carries it.
$KitMarker = Join-Path $KitHome '.route2unikl-emulator-kit'
$ProjectId = 'demo-route2unikl'   # fixed in frontend/src/utils/firebaseEmulator.js; demo- projects never reach real Firebase

# Standard local ports. The React app's emulator settings are FIXED to Auth 9099 and Firestore 8080
# (frontend/src/utils/firebaseEmulator.js), so these two must stay standard for the website to work.
$Ports = @{ Auth = 9099; Firestore = 8080; Backend = 8000; Frontend = 5173; Hub = 4400; Logging = 4500; FirestoreWs = 9150 }
# MAINTAINERS ONLY (another emulator already uses the standard ports; the website then cannot reach these emulators
# without extra tooling): R2U_KIT_PORTS = "auth,firestore,backend,frontend,hub,logging,ws". Never needed for UI work.
if ($env:R2U_KIT_PORTS) {
    $p = @($env:R2U_KIT_PORTS -split ',' | ForEach-Object { $_.Trim() })
    $valid = $p.Count -eq 7 -and -not ($p | Where-Object { $_ -notmatch '^\d{4,5}$' -or [int]$_ -lt 1024 -or [int]$_ -gt 65535 }) -and
        (@($p | Select-Object -Unique).Count -eq 7)
    if (-not $valid) { throw "R2U_KIT_PORTS must list 7 different ports from 1024 to 65535 (auth,firestore,backend,frontend,hub,logging,ws)." }
    $Ports = @{ Auth = [int]$p[0]; Firestore = [int]$p[1]; Backend = [int]$p[2]; Frontend = [int]$p[3]; Hub = [int]$p[4]; Logging = [int]$p[5]; FirestoreWs = [int]$p[6] }
    Write-Host "NOTE: maintainer port override active (R2U_KIT_PORTS). The website itself always uses Auth 9099 and Firestore 8080." -ForegroundColor Yellow
}

$EmulatorDir = Join-Path $KitHome 'emulator'
$DataDir = Join-Path $KitHome 'emulator-data'
$PrivateDir = Join-Path $KitHome 'private'
$CatalogueDir = Join-Path $KitHome 'catalogue'
$LoginsFile = Join-Path $PrivateDir 'emulator-logins.json'
$BackendPython = Join-Path $RepoRoot 'backend\.venv\Scripts\python.exe'

# Variables that belong to the REAL staging setup (UIUX_START_HERE.md, section 7) or to cloud tools. They are removed
# for the emulator processes (and restored afterwards), so a window used for staging cannot leak into the emulator.
$NonEmulatorVariables = @(
    'GOOGLE_APPLICATION_CREDENTIALS', 'GOOGLE_CLOUD_PROJECT', 'GCLOUD_PROJECT', 'CLOUDSDK_CONFIG', 'CLOUDSDK_CORE_PROJECT',
    'FIREBASE_CONFIG', 'ROUTE2UNIKL_FIREBASE_MODE', 'ROUTE2UNIKL_EMULATOR_PROJECT_ID', 'FIREBASE_AUTH_EMULATOR_HOST',
    'FIRESTORE_EMULATOR_HOST', 'ROUTE2UNIKL_STAGING_PROJECT_ID', 'ROUTE2UNIKL_SERVICE_ACCOUNT_PATH',
    'ROUTE2UNIKL_STAGING_RUNTIME_SERVICE_ACCOUNT', 'ROUTE2UNIKL_STAGING_CREDENTIAL_SOURCE', 'ROUTE2UNIKL_LOCAL_STAGING',
    'ROUTE2UNIKL_STAGING_CAPABILITIES', 'ROUTE2UNIKL_PRODUCTION_CAPABILITIES', 'ROUTE2UNIKL_LOCAL_PRODUCTION',
    'ROUTE2UNIKL_CORS_ORIGINS', 'ROUTE2UNIKL_REGISTRATION_BOT_PROTECTION', 'ROUTE2UNIKL_ASSESSMENT_PROVIDER',
    'ROUTE2UNIKL_ASSESSMENT_MODEL', 'ROUTE2UNIKL_ASSESSMENT_RETRIEVER', 'ROUTE2UNIKL_RETRIEVAL_INDEX_PATH',
    'ROUTE2UNIKL_OCR_PROVIDER', 'ROUTE2UNIKL_OCR_DEMO_MODE', 'ROUTE2UNIKL_OCR_DEMO_FIXTURES',
    'ROUTE2UNIKL_OCR_DEMO_DEVELOPER_UIDS', 'ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS', 'VITE_ROUTE2UNIKL_ENV',
    'VITE_USE_FIREBASE_EMULATORS', 'VITE_ROUTE2UNIKL_API_BASE_URL', 'VITE_ROUTE2UNIKL_LOCAL_STAGING',
    'VITE_ROUTE2UNIKL_LOCAL_PRODUCTION', 'VITE_ROUTE2UNIKL_STAGING_PROJECT_ID', 'VITE_STAGING_APP_CHECK_SITE_KEY',
    'VITE_LOCAL_STAGING_APP_CHECK_DEBUG_TOKEN')

# The backend's emulator-mode settings (CLAUDE.md, "Backend Firebase mode").
function Get-BackendEmulatorEnvironment {
    $set = @{
        ROUTE2UNIKL_FIREBASE_MODE = 'emulator'
        ROUTE2UNIKL_EMULATOR_PROJECT_ID = $ProjectId
        FIREBASE_AUTH_EMULATOR_HOST = "127.0.0.1:$($Ports.Auth)"
        FIRESTORE_EMULATOR_HOST = "127.0.0.1:$($Ports.Firestore)"
        ROUTE2UNIKL_STRUCTURED_RECOMMENDATIONS = 'enabled'
        PYTHON_DOTENV_DISABLED = '1'
    }
    if ($Ports.Frontend -ne 5173) { $set.ROUTE2UNIKL_CORS_ORIGINS = "http://localhost:$($Ports.Frontend),http://127.0.0.1:$($Ports.Frontend)" }
    return $set
}

# Runs $Body with the given variables set and the non-emulator ones removed; restores the window's values afterwards
# (also after Ctrl+C), so the emulator settings never stay behind in this PowerShell window.
function Invoke-WithEnvironment([hashtable]$Set, [scriptblock]$Body) {
    $names = @($NonEmulatorVariables) + @($Set.Keys) + @('NO_PROXY', 'no_proxy') | Select-Object -Unique
    $saved = @{}
    foreach ($n in $names) { $saved[$n] = [Environment]::GetEnvironmentVariable($n, 'Process') }
    try {
        foreach ($n in $NonEmulatorVariables) { [Environment]::SetEnvironmentVariable($n, $null, 'Process') }
        foreach ($k in $Set.Keys) { [Environment]::SetEnvironmentVariable($k, [string]$Set[$k], 'Process') }
        # Local traffic (passwords and tokens of the fictional accounts) never goes through a configured proxy.
        foreach ($n in 'NO_PROXY', 'no_proxy') { [Environment]::SetEnvironmentVariable($n, 'localhost,127.0.0.1', 'Process') }
        # Servers write normal log lines to stderr; Windows PowerShell 5.1 must not turn those into errors.
        $ErrorActionPreference = 'Continue'
        & $Body
    } finally {
        foreach ($n in $names) { [Environment]::SetEnvironmentVariable($n, $saved[$n], 'Process') }
    }
}

function Test-PortListening([int]$Port) {
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
}

function Assert-PortsFree([string[]]$Names) {
    foreach ($n in $Names) {
        if (Test-PortListening $Ports[$n]) {
            throw "Port $($Ports[$n]) ($n) is already in use. Close the window that uses it (or run 'Get-NetTCPConnection -LocalPort $($Ports[$n])' to find it) and try again."
        }
    }
}

# Creates the kit folder and its marker (an existing folder without the marker must be empty, so that the kit never
# adopts - and reset never deletes from - a folder that holds other files).
function Initialize-KitHome {
    if (-not (Test-Path -LiteralPath $KitMarker)) {
        if ((Test-Path -LiteralPath $KitHome) -and (Get-ChildItem -LiteralPath $KitHome -Force | Select-Object -First 1)) {
            throw "The kit folder already exists and holds other files: $KitHome. Choose another folder (R2U_KIT_HOME) or empty it."
        }
        New-Item -ItemType Directory -Force -Path $KitHome | Out-Null
        Write-Utf8NoBom $KitMarker "Route2UniKL UI/UX emulator kit folder (local, fictional emulator data only). Safe to delete with tools\uiux-emulator\reset-emulator-data.ps1.`n"
    }
}

function Write-Utf8NoBom([string]$Path, [string]$Text) {
    [System.IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

function Write-Step([string]$Text) { Write-Host "==> $Text" -ForegroundColor Cyan }
