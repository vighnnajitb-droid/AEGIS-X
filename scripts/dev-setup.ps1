# AEGIS-X PowerShell Development Bootstrap Script
$ErrorActionPreference = "Stop"

Write-Host "=== AEGIS-X Phase 0 Environment Check ===" -ForegroundColor Emerald

$RootDir = Split-Path -Parent $PSScriptRoot
if (-not (Test-Path "$RootDir\.env")) {
    Copy-Item "$RootDir\.env.example" "$RootDir\.env"
    Write-Host "Created .env from .env.example. Review and update secrets before production use." -ForegroundColor Yellow
}

Write-Host "Backend directory: $RootDir\backend"
Write-Host "Frontend directory: $RootDir\frontend"
Write-Host "Run backend tests: cd backend; pytest"
Write-Host "Run frontend tests: cd frontend; npm test"
