# Stop processes on ports 8000 and 3000. Run from repo root.
$ProjectRoot = Split-Path -Parent $PSScriptRoot
# Standard resolution: python3.11, python3, python
$Python = $null
foreach ($name in @("python3.11", "python3", "python")) {
    $p = Get-Command $name -ErrorAction SilentlyContinue
    if ($p) { $Python = $p.Source; break }
}
if (-not $Python) {
    Write-Host "No Python found; skipping stop script." -ForegroundColor Yellow
    exit 0
}
Write-Host "Stopping processes on ports 8000 and 3000..."
Set-Location $ProjectRoot
& $Python scripts/kill_dev_ports.py 2>$null
Write-Host "Done."
