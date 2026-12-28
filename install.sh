#!/usr/bin/env bash
# No sudo or driver changes. Install OS dependencies from README if diagnostics fail.
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v uv >/dev/null; then
    echo 'Install uv first: https://docs.astral.sh/uv/getting-started/installation/' >&2
    exit 1
fi
uv python install 3.11
uv sync --locked --python 3.11
uv run --no-sync python -c 'import tkinter, sounddevice, kokoro_onnx; assert tkinter.Tcl().eval("info patchlevel"); print("Python, Tk and audio imports OK")'
uv run --no-sync python scripts/install_native.py "$@"
uv run --no-sync python scripts/download_models.py
echo 'Installation finished. Start with: bash start.sh'
