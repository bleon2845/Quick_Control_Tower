# Start FastAPI only (used by dev-enterprise.ps1 or standalone).
# Usage: .\scripts\start-api.ps1 [-ApiPort 8000] [-Watch] [-FreePort]
#
# Note: --reload is OFF by default because OneDrive folders make reload very slow
# (30+ seconds). Use -Watch to enable reload limited to api/ only.

param(
    [int]$ApiPort = 8000,
    [switch]$Watch,
    [switch]$FreePort
)

$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
$freePortScript = Join-Path $PSScriptRoot "free-api-port.ps1"
Set-Location -LiteralPath $Root

function Test-ApiHealth {
    param([string]$Url)
    try {
        $res = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
        return ($res.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Get-PortOwner {
    param([int]$Port)
    $listeners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
    if (-not $listeners) { return @() }
    return $listeners.OwningProcess | Sort-Object -Unique
}

Write-Host "Quick Control Tower API" -ForegroundColor Cyan
Write-Host "Root: $Root"
Write-Host "Port: $ApiPort"
Write-Host ""

$healthUrl = "http://127.0.0.1:$ApiPort/health"
$owners = Get-PortOwner -Port $ApiPort

if ($owners.Count -gt 0) {
    if (Test-ApiHealth $healthUrl) {
        Write-Host "API already running at $healthUrl" -ForegroundColor Green
        Write-Host "Docs: http://127.0.0.1:$ApiPort/api/docs"
        Write-Host ""
        Write-Host "No need to start again. Use the web app at http://localhost:3000"
        exit 0
    }

    foreach ($procId in $owners) {
        $proc = Get-Process -Id $procId -ErrorAction SilentlyContinue
        $name = if ($proc) { $proc.ProcessName } else { "unknown" }
        Write-Host "Port $ApiPort is in use by $name (PID $procId) but health check failed." -ForegroundColor Yellow
    }

    if ($FreePort) {
        Write-Host "Freeing port $ApiPort..." -ForegroundColor Yellow
        & $freePortScript -Port $ApiPort
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } else {
        Write-Host ""
        Write-Host "ERROR: Port $ApiPort is already in use." -ForegroundColor Red
        Write-Host "Options:"
        Write-Host "  .\scripts\start-api.ps1 -FreePort     # stop the process and start API"
        Write-Host "  .\scripts\free-api-port.ps1           # free the port only"
        Write-Host "  .\scripts\start-api.ps1 -ApiPort 8001 # use another port (update web/.env.local)"
        exit 1
    }
}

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
    Write-Host "Install Python 3.11+ and run: pip install -r api/requirements.txt"
    exit 1
}

Write-Host "Checking Excel upload dependencies..." -ForegroundColor DarkGray
$depCheck = if ($pythonExe -eq "py") {
    & py -3 -c "import openpyxl; print('ok')"
} else {
    & python -c "import openpyxl; print('ok')"
}
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing openpyxl (required for Blue Jay / Excel uploads)..." -ForegroundColor Yellow
    if ($pythonExe -eq "py") {
        & py -3 -m pip install "openpyxl==3.1.5"
    } else {
        & python -m pip install "openpyxl==3.1.5"
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: pip install failed. Run manually: pip install -r api/requirements.txt" -ForegroundColor Red
        exit 1
    }
}

$uvicornArgs = @("-m", "uvicorn", "api.app.main:app", "--host", "127.0.0.1", "--port", "$ApiPort")
if ($Watch) {
    Write-Host "Auto-reload enabled (api/ only) - may be slow on OneDrive." -ForegroundColor DarkYellow
    $uvicornArgs += @("--reload", "--reload-dir", "api", "--reload-dir", "services")
} else {
    Write-Host "Auto-reload OFF (fast start). Use -Watch to enable." -ForegroundColor DarkGray
}

Write-Host "Command: $pythonExe $($uvicornArgs -join ' ')"
Write-Host "Health:  $healthUrl"
Write-Host "Docs:    http://127.0.0.1:$ApiPort/api/docs"
Write-Host ""

if ($pythonExe -eq "py") {
    & py -3 @uvicornArgs
} else {
    & python @uvicornArgs
}

if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "ERROR: uvicorn exited with code $LASTEXITCODE" -ForegroundColor Red
    if ($LASTEXITCODE -eq 1) {
        Write-Host "If you see 'only one usage of each socket address', port $ApiPort is busy:"
        Write-Host "  .\scripts\start-api.ps1 -FreePort"
    } else {
        Write-Host "Try: pip install -r api/requirements.txt"
    }
    exit $LASTEXITCODE
}
