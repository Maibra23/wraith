# =============================================================================
# Wraith Backend Startup Script (Hybrid Architecture)
# =============================================================================
# Starts the FastAPI backend natively on Windows with GPU access
# Run this AFTER starting Docker services: docker compose -f docker-compose.prod.yml up -d
# =============================================================================

$ErrorActionPreference = "Stop"

# Get project root (parent of scripts folder)
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $ProjectRoot "backend"
$EnvFile = Join-Path $ProjectRoot ".env.production"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Wraith Backend - Hybrid Mode" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if .env.production exists
if (-not (Test-Path $EnvFile)) {
    Write-Host "ERROR: .env.production not found at $EnvFile" -ForegroundColor Red
    Write-Host "Copy .env.production.example to .env.production and configure it." -ForegroundColor Yellow
    exit 1
}

# Load environment variables from .env.production
Write-Host "Loading environment from .env.production..." -ForegroundColor Gray
Get-Content $EnvFile | ForEach-Object {
    if ($_ -match "^\s*([^#][^=]+)=(.*)$") {
        $name = $matches[1].Trim()
        $value = $matches[2].Trim()
        [Environment]::SetEnvironmentVariable($name, $value, "Process")
    }
}

# Check Redis is running
Write-Host "Checking Redis connection..." -ForegroundColor Gray
try {
    $redis = New-Object System.Net.Sockets.TcpClient
    $redis.Connect("localhost", 6379)
    $redis.Close()
    Write-Host "  Redis: OK (localhost:6379)" -ForegroundColor Green
} catch {
    Write-Host "  Redis: NOT REACHABLE" -ForegroundColor Red
    Write-Host ""
    Write-Host "Redis must be running. Start Docker services first:" -ForegroundColor Yellow
    Write-Host "  docker compose -f docker-compose.prod.yml up -d" -ForegroundColor White
    exit 1
}

# Check models directory
$ModelDir = $env:WRAITH_MODEL_DIR
if (-not $ModelDir) {
    $ModelDir = Join-Path $ProjectRoot "models"
}
$PrimaryModel = $env:WRAITH_PRIMARY_MODEL
if (-not $PrimaryModel) {
    $PrimaryModel = "Qwen3-4B-Instruct-2507-F16.gguf"
}

Write-Host "Checking models..." -ForegroundColor Gray
$ModelPath = Join-Path $ModelDir $PrimaryModel
if (-not (Test-Path $ModelPath)) {
    Write-Host "  Model: NOT FOUND" -ForegroundColor Red
    Write-Host ""
    Write-Host "Expected model at: $ModelPath" -ForegroundColor Yellow
    Write-Host "Place your GGUF model file in the models directory." -ForegroundColor Yellow
    exit 1
}
Write-Host "  Model: $PrimaryModel" -ForegroundColor Green

# Set PYTHONPATH
$env:PYTHONPATH = $ProjectRoot

Write-Host ""
Write-Host "Starting backend server..." -ForegroundColor Cyan
Write-Host "  Host: 0.0.0.0:8000" -ForegroundColor Gray
Write-Host "  GPU Layers: $($env:WRAITH_GPU_LAYERS)" -ForegroundColor Gray
Write-Host ""
Write-Host "Press Ctrl+C to stop" -ForegroundColor DarkGray
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Change to project root and start uvicorn
Set-Location $ProjectRoot
python -m uvicorn backend.src.api.main:app --host 0.0.0.0 --port 8000 --reload
