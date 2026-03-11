# Run FastAPI backend (dev; 127.0.0.1:8000). Run from repo root.
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
# Standard resolution order: python3.11, python3, python
$Python = $null
foreach ($name in @("python3.11", "python3", "python")) {
    $p = Get-Command $name -ErrorAction SilentlyContinue
    if ($p) { $Python = $p.Source; break }
}
if (-not $Python) {
    Write-Host "ERROR: No Python found." -ForegroundColor Red
    exit 1
}
Set-Location $ProjectRoot
& $Python -m uvicorn backend.src.api.main:app --reload --host 127.0.0.1 --port 8000
