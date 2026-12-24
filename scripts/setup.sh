#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv python install 3.11
uv sync --python 3.11
uv run python -c 'import tkinter; print("Tk OK")'
uv run python scripts/download_models.py
[[ -f .env ]] || cp .env.example .env
