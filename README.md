# voxtype

Push-to-talk voice-to-text for Linux. Hold **Right Alt** → speak → release → text appears at cursor.

Fully offline. Wayland-native. No cloud dependency.

## How it works

- **Right Alt held down** → starts recording from microphone
- **Right Alt released** → transcribes with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) and types the result at cursor

Uses `evdev` to read raw keyboard input (works on Wayland) and `uinput` to inject keystrokes into the focused window.

## Requirements

- Linux with Wayland (tested on GNOME)
- Python 3.10+
- User must be in the `input` group (for `/dev/input` access)

## Installation

```bash
# Clone
git clone https://github.com/ioxoi/voxtype ~/.local/share/voxtype
cd ~/.local/share/voxtype

# Create virtualenv and install deps
python3 -m venv .venv
.venv/bin/pip install faster-whisper sounddevice scipy evdev numpy

# Allow the launch script to run as root
sudo install -m 0440 sudoers.d/voxtype /etc/sudoers.d/voxtype
sudo visudo -cf /etc/sudoers.d/voxtype

# Install and enable the systemd user service
mkdir -p ~/.config/systemd/user
cp voxtype.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now voxtype
```

## Files

| File | Description |
|------|-------------|
| `voxtype.py` | Main process — runs as root, reads keyboard events, records audio, transcribes |
| `voxtype_typer.py` | Typer subprocess — runs as desktop user, injects text via UInput virtual keyboard |
| `voxtype-launch.sh` | Launch wrapper used by systemd |

## Logs

```bash
tail -f /tmp/voxtype.log
```

Transcribed text is not written to logs unless `--debug` is passed.

## License

MIT
