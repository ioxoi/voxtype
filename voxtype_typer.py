#!/usr/bin/env python3
"""
voxtype typer helper — runs as the desktop user (homan).
Reads text lines from stdin, types each character via UInput.
No clipboard involved — types directly into the focused window.
"""
import evdev
import sys
import time

EV    = evdev.ecodes.EV_KEY
SHIFT = evdev.ecodes.KEY_LEFTSHIFT

# ---------------------------------------------------------------------------
# Character → (keycode, needs_shift) map for printable ASCII
# ---------------------------------------------------------------------------
def _build_keymap():
    e = evdev.ecodes
    m = {}
    # a-z
    for c in 'abcdefghijklmnopqrstuvwxyz':
        code = getattr(e, f'KEY_{c.upper()}')
        m[c] = (code, False)
        m[c.upper()] = (code, True)
    # 0-9
    num_keys = [e.KEY_0,e.KEY_1,e.KEY_2,e.KEY_3,e.KEY_4,
                e.KEY_5,e.KEY_6,e.KEY_7,e.KEY_8,e.KEY_9]
    for i, k in enumerate(num_keys):
        m[str(i)] = (k, False)
    # Shifted numbers
    for ch, k in zip('!@#$%^&*()', num_keys[1:] + [num_keys[0]]):
        m[ch] = (k, True)
    # Punctuation (US layout)
    punct = {
        ' ':  (e.KEY_SPACE,      False),
        '\n': (e.KEY_ENTER,      False),
        '\t': (e.KEY_TAB,        False),
        '.':  (e.KEY_DOT,        False),
        ',':  (e.KEY_COMMA,      False),
        '?':  (e.KEY_SLASH,      True),
        '!':  (e.KEY_1,          True),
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
        '@':  (e.KEY_2,          True),
        '#':  (e.KEY_3,          True),
        '&':  (e.KEY_7,          True),
        '%':  (e.KEY_5,          True),
        '`':  (e.KEY_GRAVE,      False),
        '~':  (e.KEY_GRAVE,      True),
        '^':  (e.KEY_6,          True),
        '*':  (e.KEY_8,          True),
        '$':  (e.KEY_4,          True),
    }
    m.update(punct)
    return m

KEYMAP = _build_keymap()

ALL_KEYS = list({code for code, _ in KEYMAP.values()} | {SHIFT})

# ---------------------------------------------------------------------------
# Typing
# ---------------------------------------------------------------------------
def _type_text(ui: evdev.UInput, text: str) -> None:
    for ch in text:
        if ch not in KEYMAP:
            continue  # skip unmapped characters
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
