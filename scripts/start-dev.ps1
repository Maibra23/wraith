# =============================================================================
# Wraith Dev - Backend + Frontend in one terminal (Windows)
# =============================================================================
# Run from repo root. Uses npx concurrently; backend from root so backend.* resolves.
# =============================================================================

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $ProjectRoot "frontend"

# Resolve Python: standard order (python3.11, python3, python)
$Python = $null
foreach ($name in @("python3.11", "python3", "python")) {
    try {
        $p = Get-Command $name -ErrorAction SilentlyContinue
        if ($p) { $Python = $p.Source; break }
    } catch {}
}
if (-not $Python) {
    Write-Host "ERROR: No Python found (tried python3.11, python3, python)." -ForegroundColor Red
    exit 1
}

# Prefer this Python in PATH so we can pass "python -m uvicorn ..." to concurrently (avoids path-with-spaces issues in cmd)
$PythonDir = Split-Path -Parent $Python
$env:PATH = "$PythonDir;$env:PATH"

Set-Location $ProjectRoot
# Use short path for frontend to avoid spaces breaking cmd when concurrently runs it
try {
    $FSO = New-Object -ComObject Scripting.FileSystemObject
    $FrontendShort = $FSO.GetFolder($FrontendDir).ShortPath
} catch {
    $FrontendShort = $FrontendDir
}
# Commands for concurrently (spawned in cmd on Windows); no spaces in paths
$BackendCmd = "python -m uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000"
$FrontendCmd = "cd /d $FrontendShort && npm run dev"

Write-Host "Starting backend + frontend (all logs in this terminal)..." -ForegroundColor Cyan
Write-Host "Backend: $Python -m uvicorn ... (port 8000)" -ForegroundColor Gray
Write-Host "Frontend: npm run dev in $FrontendDir (port 3000)" -ForegroundColor Gray
Write-Host ""

& npx --yes concurrently -k -n backend,frontend $BackendCmd $FrontendCmd
