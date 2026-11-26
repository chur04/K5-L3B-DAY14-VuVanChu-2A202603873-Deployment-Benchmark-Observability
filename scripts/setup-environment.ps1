$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed with exit code $LASTEXITCODE" }
}

$python = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $python)) {
    Invoke-Checked 'py' @('-3.12', '-m', 'venv', (Join-Path $projectRoot '.venv'))
}
Invoke-Checked $python @('-m', 'pip', 'install', '-r', (Join-Path $PSScriptRoot 'requirements-local.txt'))
Invoke-Checked $python @('-m', 'pip', 'check')

$gatewayRoot = Join-Path $projectRoot '04-api-gateway/production'
$gatewayPython = Join-Path $gatewayRoot '.venv/Scripts/python.exe'
if (!(Test-Path -LiteralPath $gatewayPython)) {
    Invoke-Checked 'py' @('-3.12', '-m', 'venv', (Join-Path $gatewayRoot '.venv'))
}
Invoke-Checked $gatewayPython @('-m', 'pip', 'install', '-r', (Join-Path $gatewayRoot 'requirements.txt'))
Invoke-Checked $gatewayPython @('-m', 'pip', 'check')

foreach ($folder in @('01-localhost-vs-production/production', '06-lab-complete', '06-lab-complete/benchmark-observability/production')) {
    $target = Join-Path $projectRoot "$folder/.env"
    if (!(Test-Path -LiteralPath $target)) {
        Copy-Item -LiteralPath (Join-Path $projectRoot "$folder/.env.example") -Destination $target
    }
}
foreach ($folder in @('02-docker/production', '05-scaling-reliability/production')) {
    $target = Join-Path $projectRoot "$folder/.env.local"
    if (!(Test-Path -LiteralPath $target)) { [IO.File]::WriteAllText($target, '') }
}
Write-Host 'Installed. Use .venv/Scripts/python.exe; use WSL for the Part 6 SIGTERM check.'
