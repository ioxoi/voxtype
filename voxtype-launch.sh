#!/usr/bin/env bash
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="$SCRIPT_DIR/.venv/bin/python"
SCRIPT="$SCRIPT_DIR/voxtype.py"
DESKTOP_USER="${VOXTYPE_DESKTOP_USER:-$(id -un)}"
DESKTOP_UID="${VOXTYPE_DESKTOP_UID:-$(id -u)}"

# Resolve display vars
_DISPLAY="${DISPLAY:-:0}"
_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$DESKTOP_UID}"
_XAUTH=$(ls "$_RUNTIME_DIR"/.mutter-Xwaylandauth.* 2>/dev/null | head -1)
if [ -z "$_XAUTH" ]; then
    _XAUTH=$(ls "$_RUNTIME_DIR"/xauth* 2>/dev/null | head -1)
fi

exec sudo \
    VOXTYPE_DESKTOP_USER="$DESKTOP_USER" \
    VOXTYPE_DESKTOP_UID="$DESKTOP_UID" \
    DISPLAY="$_DISPLAY" \
    XAUTHORITY="$_XAUTH" \
    PYTHONUNBUFFERED=1 \
    WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-}" \
    XDG_RUNTIME_DIR="$_RUNTIME_DIR" \
    "$PYTHON" "$SCRIPT" "$@" 2>&1 | tee /tmp/voxtype.log
