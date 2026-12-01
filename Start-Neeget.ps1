Set-Location $PSScriptRoot
$ErrorActionPreference = 'Stop'
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Install Python first.' }
if (-not $env:NEEGET_PASSWORD) { $env:NEEGET_PASSWORD = Read-Host 'Set admin password (12+ characters)' }
python server.py
