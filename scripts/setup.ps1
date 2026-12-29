# Run from the project root:  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
py -3.12 -m venv .venv
if ($LASTEXITCODE -ne 0) { throw "Python 3.12 not found. Install it from python.org." }
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host "Now create the databases (scripts\create_db.sql), edit .env, then run: .\.venv\Scripts\python.exe -m airstream init"
