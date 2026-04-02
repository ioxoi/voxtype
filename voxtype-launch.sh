#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/.venv/bin/python"
SCRIPT="$SCRIPT_DIR/voxtype.py"

# Resolve display vars
_DISPLAY="${DISPLAY:-:0}"
_XAUTH=$(ls /run/user/1000/.mutter-Xwaylandauth.* 2>/dev/null | head -1)
if [ -z "$_XAUTH" ]; then
    _XAUTH=$(ls /run/user/1000/xauth* 2>/dev/null | head -1)
fi

exec sudo \
    PYTHONUNBUFFERED=1 \
    DISPLAY="$_DISPLAY" \
    XAUTHORITY="$_XAUTH" \
    PYTHONUNBUFFERED=1 \
    WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}" \
    XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/1000}" \
    "$PYTHON" "$SCRIPT" "$@" 2>&1 | tee /tmp/voxtype.log
