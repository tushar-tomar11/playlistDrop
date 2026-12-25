$ErrorActionPreference = "Stop"
Set-Location (Join-Path (Split-Path -Parent $PSScriptRoot) "backend")
uv sync --python 3.12 --group dev
uv run ruff check app tests
uv run mypy app
uv run pytest
