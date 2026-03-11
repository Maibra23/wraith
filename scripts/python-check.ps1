# Verify Python: version, path, backend import. Run from repo root.
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = $null
foreach ($name in @("python3.11", "python3", "python")) {
    $p = Get-Command $name -ErrorAction SilentlyContinue
    if ($p) { $Python = $p.Source; break }
}
if (-not $Python) {
    Write-Host "No python3.11, python3, or python found."
    exit 1
}
Write-Host "Python version:"
& $Python --version
Write-Host "Executable:"
& $Python -c "import sys; print(sys.executable)"
Write-Host "Backend import test:"
$env:PYTHONPATH = $ProjectRoot
& $Python -c "import backend.src.api.main; print('OK')"
Write-Host "python-check passed."
