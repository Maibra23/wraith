# Run Next.js dev server. Run from repo root.
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$FrontendDir = Join-Path $ProjectRoot "frontend"
Set-Location $FrontendDir
npm run dev
