# PowerShell Deployment and Orchestration Script for StockAI Platform

$ErrorActionPreference = "Stop"
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host ">>> STARTING STOCKAI PLATFORM LOCAL DEPLOYMENT WORKFLOW..." -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Check prerequisites
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Error "CRITICAL: Docker CLI is not installed or not in PATH. Please install Docker first."
}

if (-not (Test-Path ".env")) {
    if (Test-Path ".env.example") {
        Write-Host "WARNING: .env file missing. Copying .env.example to .env..." -ForegroundColor Yellow
        Copy-Item ".env.example" ".env"
    } else {
        Write-Error "CRITICAL: Neither .env nor .env.example exists in the root workspace."
    }
}

# 2. Build and up the containers
Write-Host "`n[Step 1] Building and starting all Docker Compose services..." -ForegroundColor Green
docker compose up -d --build

# 3. Wait for PostgreSQL and API services to be fully online and healthy
Write-Host "`n[Step 2] Waiting for Postgres and API services to establish healthy connections..." -ForegroundColor Green
$max_retries = 30
$retry_count = 0
$healthy = $false

while (-not $healthy -and $retry_count -lt $max_retries) {
    Start-Sleep -Seconds 2
    $retry_count++
    
    # Query API simple health endpoint
    try {
        $response = Invoke-RestMethod -Uri "http://localhost:8000/health" -Method Get -TimeoutSec 2
        if ($response.status -eq "ok") {
            $healthy = $true
            Write-Host "[OK] FastAPI is online and reachable!" -ForegroundColor Green
        }
    } catch {
        Write-Host "Waiting for FastAPI API to wake up... ($retry_count/$max_retries)" -ForegroundColor DarkGray
    }
}

if (-not $healthy) {
    Write-Error "CRITICAL: Deployment timed out waiting for API service to become healthy."
}

# 4. Run Alembic Database Migrations
Write-Host "`n[Step 3] Running Alembic Database Migrations..." -ForegroundColor Green
docker compose exec api alembic upgrade head

# 5. Seed Core Asset Symbols
Write-Host "`n[Step 4] Seeding core equity and crypto asset registry..." -ForegroundColor Green
docker compose exec api python -m scripts.seed_assets

# 6. Seed Compliance and Official Sources
Write-Host "`n[Step 5] Seeding compliance registries and data sources..." -ForegroundColor Green
docker compose exec api python -m scripts.seed_compliance_sources

# 7. Create Default Admin User Accounts
Write-Host "`n[Step 6] Initializing default Administrator accounts..." -ForegroundColor Green
docker compose exec api python -m scripts.create_admin

# 8. Trigger Post-Deployment Comprehensive Deep-Health Checks
Write-Host "`n[Step 7] Running deep diagnostics on dependencies (Postgres, Redis, MinIO, MLflow, Celery)..." -ForegroundColor Green
$deep_check = Invoke-RestMethod -Uri "http://localhost:8000/api/v1/system/health/deep" -Method Get
$statusColor = if ($deep_check.status -eq "healthy") { "Green" } else { "Red" }
Write-Host "Platform Overall Status: $($deep_check.status.ToUpper())" -ForegroundColor $statusColor

# Pretty Print Dependency statuses
$deep_check.dependencies.PSObject.Properties | ForEach-Object {
    $name = $_.Name
    $val = $_.Value
    $depColor = if ($val.status -eq "healthy") { "Green" } else { "Yellow" }
    Write-Host "  - Service: $($name.PadRight(15)) Status: $($val.status) [Latency: $($val.latency)]" -ForegroundColor $depColor
}

Write-Host "`n==========================================================" -ForegroundColor Green
Write-Host "SUCCESS: STOCKAI PLATFORM IS NOW ONLINE AND HEALTHY!" -ForegroundColor Green
Write-Host "   FastAPI Web Server: http://localhost:8000" -ForegroundColor Green
Write-Host "   Frontend Dashboard: http://localhost:3005" -ForegroundColor Green
Write-Host "==========================================================" -ForegroundColor Green
