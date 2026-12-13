#!/usr/bin/env bash
# Analog_CAD liquid glass launcher - Linux / POSIX only.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "error: python3 not found (set PYTHON=/path/to/python3)" >&2
    exit 1
fi

if [ -x "$HERE/.venv/bin/python" ]; then
    PYTHON="$HERE/.venv/bin/python"
fi

if ! "$PYTHON" -c 'import PyQt5.QtWidgets' >/dev/null 2>&1; then
    echo "error: PyQt5 is missing. Install it with:" >&2
    echo "  $PYTHON -m pip install -r requirements.txt" >&2
    exit 1
fi

# Prefer the native platform plugin; Wayland when available, otherwise X11.
if [ -z "${QT_QPA_PLATFORM:-}" ]; then
    if [ -n "${WAYLAND_DISPLAY:-}" ]; then
        export QT_QPA_PLATFORM=wayland
    else
        export QT_QPA_PLATFORM=xcb
    fi
fi
export QT_ENABLE_HIGHDPI_SCALING="${QT_ENABLE_HIGHDPI_SCALING:-1}"

exec "$PYTHON" "$HERE/app.py" "$@"
