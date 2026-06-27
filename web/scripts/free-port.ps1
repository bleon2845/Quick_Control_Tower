param([int]$Port = 3000)

$listeners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if (-not $listeners) {
  Write-Host "Port $Port is free."
  exit 0
}

$procIds = $listeners.OwningProcess | Sort-Object -Unique
foreach ($procId in $procIds) {
  Write-Host "Stopping process $procId on port $Port..."
  Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
}

Start-Sleep -Seconds 1
$still = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($still) {
  Write-Host "Warning: port $Port may still be in use."
  exit 1
}

Write-Host "Port $Port is now free."
