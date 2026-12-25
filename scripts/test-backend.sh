#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../backend"
uv sync --group dev
uv run ruff check app tests
uv run mypy app
uv run pytest
