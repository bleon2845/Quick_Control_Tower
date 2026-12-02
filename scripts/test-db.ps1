# Base PostgreSQL de pruebas (compose.test.yml) y pytest -m integration.
# No carga .env. No toca el puerto 5432 ni la base de desarrollo.
param(
    [Parameter(Position = 0)]
    [ValidateSet("up", "down", "test")]
    [string]$Action = "test"
)

# "Continue": docker escribe su progreso en stderr. En Windows PowerShell 5.1,
# con "Stop", ese texto detiene el script aunque docker termine bien.
# Cada comando externo se valida con $LASTEXITCODE.
$ErrorActionPreference = "Continue"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$ComposeFile = "compose.test.yml"
$Service = "db-test"
$TestUrl = "postgresql+psycopg2://qct:qct@127.0.0.1:5433/qct_test"

function Invoke-Compose([string[]]$ComposeArgs) {
    & docker compose -f $ComposeFile @ComposeArgs
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose failed with exit code $LASTEXITCODE"
    }
}

function Wait-DbTestHealthy {
    $deadline = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $deadline) {
        & docker compose -f $ComposeFile exec -T $Service pg_isready -U qct -d qct_test 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            return
        }
        Start-Sleep -Seconds 2
    }
    throw "db-test did not become healthy within 90s"
}

switch ($Action) {
    "up" {
        Invoke-Compose @("up", "-d", $Service)
        Wait-DbTestHealthy
        Write-Host "db-test ready on 127.0.0.1:5433 (QCT_TEST_DATABASE_URL=$TestUrl)"
    }
    "down" {
        Invoke-Compose @("down", "--remove-orphans")
        Write-Host "db-test stopped"
    }
    "test" {
        $exitCode = 1
        $previousTestUrl = $env:QCT_TEST_DATABASE_URL
        $previousDatabaseUrl = $env:DATABASE_URL
        try {
            Invoke-Compose @("up", "-d", $Service)
            Wait-DbTestHealthy
            # Solo para este proceso. No se lee .env.
            Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
            $env:QCT_TEST_DATABASE_URL = $TestUrl
            & python -m pytest -q -m integration
            $exitCode = $LASTEXITCODE
        }
        finally {
            try {
                Invoke-Compose @("down", "--remove-orphans")
            }
            catch {
                Write-Warning $_
            }
            if ($null -eq $previousTestUrl) {
                Remove-Item Env:QCT_TEST_DATABASE_URL -ErrorAction SilentlyContinue
            }
            else {
                $env:QCT_TEST_DATABASE_URL = $previousTestUrl
            }
            if ($null -eq $previousDatabaseUrl) {
                Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
            }
            else {
                $env:DATABASE_URL = $previousDatabaseUrl
            }
        }
        exit $exitCode
    }
}
