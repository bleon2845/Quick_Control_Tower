# Start the Finance job worker (long-running uploads / Analysis).
# Usage: .\scripts\start-worker.ps1
#
# Requires Redis (REDIS_URL) and the same .env as the API.

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $Root

$pythonExe = $null
foreach ($candidate in @("python", "py")) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if ($cmd) {
        $pythonExe = $candidate
        break
    }
}

if (-not $pythonExe) {
    Write-Host "ERROR: Python not found in PATH." -ForegroundColor Red
    exit 1
}

Write-Host "Quick Control Tower Finance worker" -ForegroundColor Cyan
Write-Host "Root: $Root"
Write-Host "Command: $pythonExe -m api.app.jobs.worker"
Write-Host ""

if ($pythonExe -eq "py") {
    & py -3 -m api.app.jobs.worker
} else {
    & python -m api.app.jobs.worker
}
