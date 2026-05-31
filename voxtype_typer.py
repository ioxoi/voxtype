#!/usr/bin/env python3
"""
voxtype typer helper — runs as the desktop user (homan).
Reads text lines from stdin, types each character via UInput.
Detects system keyboard layout (XKB) to map characters correctly.
"""
import evdev
import subprocess
import sys
import time

EV    = evdev.ecodes.EV_KEY
SHIFT = evdev.ecodes.KEY_LEFTSHIFT

# ---------------------------------------------------------------------------
# Character → (keycode, needs_shift) maps per layout
# ---------------------------------------------------------------------------
def _build_keymap_us():
    e = evdev.ecodes
    m = {}
    for c in 'abcdefghijklmnopqrstuvwxyz':
        code = getattr(e, f'KEY_{c.upper()}')
        m[c] = (code, False)
        m[c.upper()] = (code, True)
    num_keys = [e.KEY_0,e.KEY_1,e.KEY_2,e.KEY_3,e.KEY_4,
                e.KEY_5,e.KEY_6,e.KEY_7,e.KEY_8,e.KEY_9]
    for i, k in enumerate(num_keys):
        m[str(i)] = (k, False)
    for ch, k in zip('!@#$%^&*()', num_keys[1:] + [num_keys[0]]):
        m[ch] = (k, True)
    punct = {
        ' ':  (e.KEY_SPACE,      False),
        '\n': (e.KEY_ENTER,      False),
        '\t': (e.KEY_TAB,        False),
        '.':  (e.KEY_DOT,        False),
        ',':  (e.KEY_COMMA,      False),
        '?':  (e.KEY_SLASH,      True),
        "'":  (e.KEY_APOSTROPHE, False),
        '"':  (e.KEY_APOSTROPHE, True),
        '-':  (e.KEY_MINUS,      False),
        '_':  (e.KEY_MINUS,      True),
        '/':  (e.KEY_SLASH,      False),
        '\\': (e.KEY_BACKSLASH,  False),
        ':':  (e.KEY_SEMICOLON,  True),
        ';':  (e.KEY_SEMICOLON,  False),
        '(':  (e.KEY_9,          True),
        ')':  (e.KEY_0,          True),
        '[':  (e.KEY_LEFTBRACE,  False),
        ']':  (e.KEY_RIGHTBRACE, False),
        '{':  (e.KEY_LEFTBRACE,  True),
        '}':  (e.KEY_RIGHTBRACE, True),
        '=':  (e.KEY_EQUAL,      False),
        '+':  (e.KEY_EQUAL,      True),
        '<':  (e.KEY_COMMA,      True),
        '>':  (e.KEY_DOT,        True),
        '`':  (e.KEY_GRAVE,      False),
        '~':  (e.KEY_GRAVE,      True),
    }
    m.update(punct)
    return m


def _build_keymap_de():
    e = evdev.ecodes
    m = {}
    # a-z — Y and Z are swapped on German QWERTZ
    for c in 'abcdefghijklmnopqrstuvwxyz':
        if c == 'y':
            code = e.KEY_Z    # physical Z key produces 'y' on German
        elif c == 'z':
            code = e.KEY_Y    # physical Y key produces 'z' on German
        else:
            code = getattr(e, f'KEY_{c.upper()}')
        m[c] = (code, False)
        m[c.upper()] = (code, True)
    # 0-9
    num_keys = [e.KEY_0,e.KEY_1,e.KEY_2,e.KEY_3,e.KEY_4,
                e.KEY_5,e.KEY_6,e.KEY_7,e.KEY_8,e.KEY_9]
    for i, k in enumerate(num_keys):
        m[str(i)] = (k, False)
    # German shifted numbers: !"§$%&/()=
    m['!'] = (e.KEY_1, True)
    m['"'] = (e.KEY_2, True)
    m['$'] = (e.KEY_4, True)
    m['%'] = (e.KEY_5, True)
    m['&'] = (e.KEY_6, True)
    m['/'] = (e.KEY_7, True)
    m['('] = (e.KEY_8, True)
    m[')'] = (e.KEY_9, True)
    m['='] = (e.KEY_0, True)
    # Punctuation (German layout)
    punct = {
        ' ':  (e.KEY_SPACE,      False),
        '\n': (e.KEY_ENTER,      False),
        '\t': (e.KEY_TAB,        False),
        '.':  (e.KEY_DOT,        False),
        ',':  (e.KEY_COMMA,      False),
        ':':  (e.KEY_DOT,        True),     # Shift+. = :
        ';':  (e.KEY_COMMA,      True),     # Shift+, = ;
        '?':  (e.KEY_MINUS,      True),     # Shift+ß = ?
        '-':  (e.KEY_SLASH,      False),    # keycode 53 = - on German
        '_':  (e.KEY_SLASH,      True),     # Shift+- = _
        "'":  (e.KEY_BACKSLASH,  True),     # Shift+# = '
        '#':  (e.KEY_BACKSLASH,  False),    # # key
        '+':  (e.KEY_RIGHTBRACE, False),    # + key (right of ü)
        '*':  (e.KEY_RIGHTBRACE, True),     # Shift++ = *
        'ü':  (e.KEY_LEFTBRACE,  False),
        'Ü':  (e.KEY_LEFTBRACE,  True),
        'ö':  (e.KEY_SEMICOLON,  False),
        'Ö':  (e.KEY_SEMICOLON,  True),
        'ä':  (e.KEY_APOSTROPHE, False),
        'Ä':  (e.KEY_APOSTROPHE, True),
        'ß':  (e.KEY_MINUS,      False),
    }
    m.update(punct)
    return m


def _detect_layout():
    try:
        r = subprocess.run(["localectl", "status"],
                           capture_output=True, text=True, timeout=3)
        for line in r.stdout.splitlines():
            if "X11 Layout" in line:
                layout = line.split(":")[-1].strip()
                return layout
    except Exception:
        pass
    return "us"


# ---------------------------------------------------------------------------
# Build keymap based on detected layout
# ---------------------------------------------------------------------------
LAYOUT = _detect_layout()
if LAYOUT.startswith("de"):
    KEYMAP = _build_keymap_de()
    print(f"[typer] using German (de) keymap", flush=True)
else:
    KEYMAP = _build_keymap_us()
    print(f"[typer] using US keymap (layout={LAYOUT})", flush=True)


# Declare ALL keys 0–767 so udev sets ID_INPUT_KEYBOARD=1
ALL_KEYS = list(range(768))


# ---------------------------------------------------------------------------
# Typing
# ---------------------------------------------------------------------------
def _type_text(ui: evdev.UInput, text: str) -> None:
    for ch in text:
        if ch not in KEYMAP:
            continue
        code, need_shift = KEYMAP[ch]
        if need_shift:
            ui.write(EV, SHIFT, 1); ui.syn()
        ui.write(EV, code, 1); ui.syn()
        time.sleep(0.004)
        ui.write(EV, code, 0); ui.syn()
        if need_shift:
            ui.write(EV, SHIFT, 0); ui.syn()
        time.sleep(0.004)
    print(f"[typer] typed {len(text)} chars", flush=True)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    print("[typer] creating virtual keyboard…", flush=True)
    try:
        ui = evdev.UInput(
            events={EV: ALL_KEYS},
            name="voxtype-kbd",
            bustype=evdev.ecodes.BUS_USB,
            vendor=0x046d,
            product=0xc318,
        )
    except PermissionError:
        print("[typer] ERROR: cannot open /dev/uinput", file=sys.stderr, flush=True)
        sys.exit(1)

    print("[typer] waiting for compositor to register device…", flush=True)
    time.sleep(2.0)
    print("[typer] ready", flush=True)

    try:
        for line in sys.stdin:
            text = line.rstrip("\n")
            if text:
                _type_text(ui, text)
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        ui.close()
        print("[typer] exiting", flush=True)


if __name__ == "__main__":
    main()
