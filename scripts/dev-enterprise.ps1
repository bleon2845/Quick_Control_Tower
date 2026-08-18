# Start FastAPI + Next.js for local enterprise development.
# Usage (from repo root): .\scripts\dev-enterprise.ps1 [-Watch]

param(
    [int]$ApiPort = 8000,
    [int]$WebPort = 3000,
    [switch]$Watch,
    [switch]$InProcessApi
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$startApiScript = Join-Path $PSScriptRoot "start-api.ps1"

function Test-ApiHealth {
    param([string]$Url)
    try {
        $res = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
        return ($res.StatusCode -eq 200)
    } catch {
        return $false
    }
}

Write-Host "Quick Control Tower - enterprise dev stack" -ForegroundColor Yellow
Write-Host "Repo: $Root"
Write-Host ""

$envFile = Join-Path $Root ".env"
if (Test-Path $envFile) {
    Write-Host "Using .env from repo root."
} else {
    Write-Host "Warning: no .env file. Copy .env.example to .env and set DATABASE_URL for local Postgres." -ForegroundColor DarkYellow
}

$healthUrl = "http://127.0.0.1:$ApiPort/health"

if (Test-ApiHealth $healthUrl) {
    Write-Host "API already running at $healthUrl" -ForegroundColor Green
} elseif ($InProcessApi) {
    Write-Host "Starting API in this terminal (background job)..." -ForegroundColor Green
    $apiJob = Start-Job -ScriptBlock {
        param($Script, $Port, $UseWatch)
        if ($UseWatch) {
            & $Script -ApiPort $Port -Watch
        } else {
            & $Script -ApiPort $Port
        }
    } -ArgumentList $startApiScript, $ApiPort, [bool]$Watch
    $script:ApiJobId = $apiJob.Id
} else {
    Write-Host "Opening API terminal (port $ApiPort)..." -ForegroundColor Green
    $apiArgs = @(
        "-NoExit",
        "-ExecutionPolicy", "Bypass",
        "-File", $startApiScript,
        "-ApiPort", $ApiPort
    )
    if ($Watch) { $apiArgs += "-Watch" }
    if (-not (Test-ApiHealth $healthUrl)) { $apiArgs += "-FreePort" }

    Start-Process powershell -WorkingDirectory $Root -ArgumentList $apiArgs
}

$workerScript = Join-Path $PSScriptRoot "start-worker.ps1"
Write-Host "Opening Finance worker terminal..." -ForegroundColor Green
Start-Process powershell -WorkingDirectory $Root -ArgumentList @(
    "-NoExit",
    "-ExecutionPolicy", "Bypass",
    "-File", $workerScript
)

if (-not (Test-ApiHealth $healthUrl)) {
    Write-Host "Waiting for API health check (up to 90s)..." -ForegroundColor DarkGray
    $ready = $false
    for ($i = 1; $i -le 90; $i++) {
        if (Test-ApiHealth $healthUrl) {
            $ready = $true
            break
        }
        if ($i % 10 -eq 0) {
            Write-Host "  still waiting (${i}s) - check the API terminal for errors..." -ForegroundColor DarkYellow
        }
        Start-Sleep -Seconds 1
    }

    if (-not $ready) {
        Write-Host ""
        Write-Host "ERROR: API did not respond at $healthUrl within 90 seconds." -ForegroundColor Red
        Write-Host ""
        Write-Host "Try these steps:" -ForegroundColor Yellow
        Write-Host "  1. In a new terminal:  .\scripts\start-api.ps1"
        Write-Host "  2. If that fails:      pip install -r api/requirements.txt"
        Write-Host "  3. Same terminal API:  .\scripts\dev-enterprise.ps1 -InProcessApi"
        Write-Host "  4. Open web at:        http://localhost:$WebPort (not the Network IP)"
        if ($script:ApiJobId) {
            Write-Host ""
            Write-Host "Background job output:" -ForegroundColor DarkYellow
            Receive-Job -Id $script:ApiJobId -ErrorAction SilentlyContinue | Select-Object -Last 20
        }
        exit 1
    }
}

Write-Host "API is ready at $healthUrl" -ForegroundColor Green
Write-Host ""
Write-Host "Starting Next.js on http://localhost:$WebPort (use this URL, not the Network IP)" -ForegroundColor Green
Set-Location (Join-Path $Root "web")
npm run dev -- -p $WebPort
