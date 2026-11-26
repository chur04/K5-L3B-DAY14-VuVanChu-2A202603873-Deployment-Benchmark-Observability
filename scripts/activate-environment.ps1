# Dot-source from PowerShell: . ./scripts/activate-environment.ps1
$projectRoot = Split-Path $PSScriptRoot -Parent
. (Join-Path $projectRoot '.venv/Scripts/Activate.ps1')
$env:PYTHONPATH = $projectRoot
$env:PYTHONUTF8 = '1'
$env:REDIS_URL = 'redis://127.0.0.1:6379/0'
