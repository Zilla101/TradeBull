# Start TradeBull dashboard on all interfaces (LAN-visible)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PORT = if ($env:PORT) { $env:PORT } else { "3000" }
$env:HOST = "0.0.0.0"

Write-Host "Starting TradeBull dashboard on port $env:PORT ..."
node server.js
