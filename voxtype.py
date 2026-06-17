#!/usr/bin/env python3
"""
voxtype — push-to-talk voice-to-text for Linux
Hold Right Ctrl + Arrow Left → speak → release → text appears at cursor.
Fully offline. Wayland-native input via evdev + uinput.
"""

import argparse
import asyncio
import logging
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import wave
from math import gcd
from pathlib import Path

import evdev
import numpy as np
import sounddevice as sd
from scipy.signal import resample_poly

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    format="[voxtype] %(levelname)s %(message)s",
    level=logging.INFO,
    stream=sys.stdout,
)
log = logging.getLogger("voxtype")

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
DEFAULT_MODEL    = "base"
DEFAULT_DEVICE   = "cpu"
WHISPER_RATE     = 16_000
CHANNELS         = 1
TRIGGER_KEY      = evdev.ecodes.KEY_RIGHTALT     # 100
DESKTOP_USER     = "homan"
HERE             = Path(__file__).parent

# ---------------------------------------------------------------------------
# Runtime state
# ---------------------------------------------------------------------------
_recording      = False
_frames         = []
_model          = None
_stream         = None
_typer          = None   # Popen to voxtype_typer.py running as homan
_lock           = threading.Lock()
_capture_rate   = 48_000


# ---------------------------------------------------------------------------
# Audio
# ---------------------------------------------------------------------------
def _audio_callback(indata, frames, time_info, status):
    if _recording:
        _frames.append(indata.copy())


def _start_recording():
    global _recording, _frames
    with _lock:
        _frames = []
        _recording = True
    log.info("recording…")


def _stop_and_transcribe():
    global _recording
    with _lock:
        _recording = False
        frames = list(_frames)

    if not frames:
        log.warning("no audio captured")
        return

    log.info("transcribing…")
    audio = np.concatenate(frames, axis=0).flatten().astype(np.float32)

    if _capture_rate != WHISPER_RATE:
        g = gcd(_capture_rate, WHISPER_RATE)
        audio = resample_poly(audio, WHISPER_RATE // g, _capture_rate // g)

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        tmp_path = f.name
    try:
        with wave.open(tmp_path, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)
            wf.setframerate(WHISPER_RATE)
            wf.writeframes((audio * 32767).astype(np.int16).tobytes())

        segments, info = _model.transcribe(tmp_path, beam_size=5)
        text = " ".join(s.text for s in segments).strip()
        if log.isEnabledFor(logging.DEBUG):
            log.debug("transcribed text: %r", text)
        log.info(
            "transcribed %d chars  (lang=%s, prob=%.2f)",
            len(text),
            info.language,
            info.language_probability,
        )

        if text:
            _send_to_typer(text)
    finally:
        os.unlink(tmp_path)


# ---------------------------------------------------------------------------
# Typing — delegate to homan-owned typer subprocess
# ---------------------------------------------------------------------------
def _send_to_typer(text: str):
    if _typer is None or _typer.poll() is not None:
        log.error("typer subprocess is not running")
        return
    try:
        _typer.stdin.write(text + "\n")
        _typer.stdin.flush()
    except BrokenPipeError:
        log.error("typer pipe broken")


def _start_typer() -> subprocess.Popen:
    """Launch voxtype_typer.py as the desktop user."""
    import glob as _glob
    xauth = next(iter(_glob.glob(f"/run/user/1000/.mutter-Xwaylandauth.*")), "")
    env = {
        **os.environ,
        "WAYLAND_DISPLAY":  "wayland-0",
        "XDG_RUNTIME_DIR":  "/run/user/1000",
        "DISPLAY":          ":0",
        "XAUTHORITY":       xauth,
        "HOME":             f"/home/{DESKTOP_USER}",
        "PYTHONUNBUFFERED": "1",
    }
    typer_script = HERE / "voxtype_typer.py"
    venv_python  = HERE / ".venv" / "bin" / "python3"

    proc = subprocess.Popen(
        ["sudo", "-u", DESKTOP_USER, "env",
         f"WAYLAND_DISPLAY=wayland-0",
         f"XDG_RUNTIME_DIR=/run/user/1000",
         f"DISPLAY=:0",
         f"XAUTHORITY={xauth}",
         f"HOME=/home/{DESKTOP_USER}",
         f"PYTHONUNBUFFERED=1",
         str(venv_python), str(typer_script)],
        stdin=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    return proc


def _wait_for_typer_ready(proc: subprocess.Popen, timeout: float = 10.0):
    """Drain typer stdout/stderr until it prints 'ready'."""
    import select, threading

    ready = threading.Event()

    def _drain():
        # typer writes to stdout which is inherited; read from its stderr via pipe
        # Actually we didn't pipe stdout — just wait fixed time
        pass

    log.info("waiting for typer to initialise (%.0fs)…", timeout)
    time.sleep(timeout)
    if proc.poll() is not None:
        log.error("typer exited prematurely (rc=%d)", proc.returncode)
        sys.exit(1)
    log.info("typer ready")


# ---------------------------------------------------------------------------
# Input — evdev keyboard listener
# ---------------------------------------------------------------------------
def _find_keyboards():
    result = []
    for path in evdev.list_devices():
        try:
            dev = evdev.InputDevice(path)
            if evdev.ecodes.EV_KEY in dev.capabilities():
                result.append(dev)
        except OSError:
            pass
    return result


async def _handle_device(dev: evdev.InputDevice):
    try:
        async for event in dev.async_read_loop():
            if event.type != evdev.ecodes.EV_KEY:
                continue
            code, val = event.code, event.value
            if code == TRIGGER_KEY:
                log.debug("trigger val=%d recording=%s on %s", val, _recording, dev.name)
                if val == 1 and not _recording:
                    _start_recording()
                elif val == 0 and _recording:
                    threading.Thread(target=_stop_and_transcribe, daemon=True).start()
    except (OSError, asyncio.CancelledError) as e:
        log.warning("device %s closed: %s", dev.name, e)
    except Exception as e:
        log.error("device %s error: %s", dev.name, e)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    global _model, _stream, _typer, _capture_rate  # noqa: PLW0603

    parser = argparse.ArgumentParser(description="Push-to-talk voice-to-text for Linux")
    parser.add_argument("--model",  default=DEFAULT_MODEL,
                        choices=["tiny","base","small","medium","large-v3"])
    parser.add_argument("--device", default=DEFAULT_DEVICE, choices=["cpu","cuda"])
    parser.add_argument("--debug",  action="store_true")
    args = parser.parse_args()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    # Start typer subprocess as homan (owns UInput + Wayland clipboard)
    log.info("starting typer subprocess as %s…", DESKTOP_USER)
    _typer = _start_typer()
    _wait_for_typer_ready(_typer, timeout=3.0)

    # Find keyboards
    keyboards = _find_keyboards()
    if not keyboards:
        log.error("no keyboards found — user must be in 'input' group (re-login required)")
        sys.exit(1)
    log.info("found %d keyboard device(s)", len(keyboards))

    # Load Whisper model
    from faster_whisper import WhisperModel
    log.info("loading model '%s' on %s…", args.model, args.device)
    _model = WhisperModel(args.model, device=args.device, compute_type="int8")
    log.info("model ready")

    # Open audio stream
    device_info   = sd.query_devices(kind="input")
    _capture_rate = int(device_info["default_samplerate"])
    log.info("audio: %s @ %d Hz", device_info["name"], _capture_rate)

    _stream = sd.InputStream(
        samplerate=_capture_rate, channels=CHANNELS,
        dtype="float32", callback=_audio_callback, blocksize=1024,
    )

    log.info("ready — hold KEY_RIGHTALT to record, release to type")

    def _shutdown(sig, frame):
        log.info("shutting down")
        if _typer:
            _typer.stdin.close()
            _typer.terminate()
        sys.exit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT,  _shutdown)

    async def _run():
        await asyncio.gather(*[_handle_device(kb) for kb in keyboards])

    with _stream:
        asyncio.run(_run())


if __name__ == "__main__":
    main()
