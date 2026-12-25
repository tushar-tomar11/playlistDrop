$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path .env)) {
  Copy-Item .env.example .env
}
Write-Host "API: http://127.0.0.1:8000/health/live  (single process — do not pass --workers)"
Write-Host "UI:  start scripts/dev-frontend.ps1 in another terminal"
Set-Location backend
uv sync --python 3.12 --group dev
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
