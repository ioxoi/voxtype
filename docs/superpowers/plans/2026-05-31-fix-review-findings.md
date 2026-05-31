# VoxType Review Findings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix all review findings: transcript privacy, machine-specific user/UID assumptions, broken install docs, German character loss, and ignored debug flag.

**Architecture:** Keep the existing two-process design. Add small testable helper functions for desktop session discovery and transcription logging, update the launcher to pass explicit desktop identity through sudo, and add install artifacts referenced by the README.

**Tech Stack:** Python standard library tests, evdev, faster-whisper, sounddevice, scipy, numpy, systemd user service, sudoers drop-in.

---

### Task 1: Tests

**Files:**
- Create: `tests/test_voxtype_review_fixes.py`

- [x] Write tests for desktop config env derivation, safe logging text, debug logging text, and German umlaut mappings.
- [x] Run `python3 -m unittest discover -s tests -v` and verify the tests fail before implementation.

### Task 2: Runtime Fixes

**Files:**
- Modify: `voxtype.py`
- Modify: `voxtype-launch.sh`
- Modify: `voxtype_typer.py`

- [x] Add `DesktopSession` helpers and use them in typer startup.
- [x] Make transcript text debug-only and honor `--debug`.
- [x] Add German umlaut and eszett key mappings.
- [x] Run tests and syntax checks.

### Task 3: Install Artifacts

**Files:**
- Create: `sudoers.d/voxtype`
- Create: `voxtype.service`
- Modify: `README.md`

- [x] Add files referenced by installation instructions.
- [x] Align README installation path and sudoers validation instructions.
- [x] Run final verification.
