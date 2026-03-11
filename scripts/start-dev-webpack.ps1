# Same as start-dev.ps1 but runs frontend with npm run dev:webpack (webpack instead of Turbopack) to reduce RAM.
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $ProjectRoot "frontend"

$Python = $null
foreach ($name in @("python3.11", "python3", "python")) {
    try {
        $p = Get-Command $name -ErrorAction SilentlyContinue
        if ($p) { $Python = $p.Source; break }
    } catch {}
}
if (-not $Python) {
    Write-Host "ERROR: No Python found." -ForegroundColor Red
    exit 1
}

$PythonDir = Split-Path -Parent $Python
$env:PATH = "$PythonDir;$env:PATH"

Set-Location $ProjectRoot
try {
    $FSO = New-Object -ComObject Scripting.FileSystemObject
    $FrontendShort = $FSO.GetFolder($FrontendDir).ShortPath
} catch {
    $FrontendShort = $FrontendDir
}

$BackendCmd = "python -m uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000"
$FrontendCmd = "cd /d $FrontendShort && npm run dev:webpack"

Write-Host "Starting backend + frontend (frontend using WEBPACK for lower RAM)..." -ForegroundColor Cyan
Write-Host "Backend: port 8000" -ForegroundColor Gray
Write-Host "Frontend: npm run dev:webpack (port 3000)" -ForegroundColor Gray
Write-Host ""

& npx --yes concurrently -k -n backend,frontend $BackendCmd $FrontendCmd
