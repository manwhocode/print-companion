"""On-demand transport inside the managed Companion process tree."""
import os
from pathlib import Path
import subprocess
import threading
import time

import u1_alexa as mailbox
from pc_node import NODE

HOME = Path(__file__).resolve().parent.parent / "alexa"
_lock = threading.Lock()
_process = None
_started = 0
_enabled = lambda: True
_wake = threading.Event()


def ensure():
    global _process, _started
    with _lock:
        if not _enabled():
            raise ValueError("Alexa notifications disabled")
        if _process is not None and _process.poll() is None:
            return
        if _started and time.monotonic() - _started < 15:
            raise RuntimeError("Alexa notifications unavailable")
        _started = time.monotonic()
        folder = mailbox.ROOT
        folder.mkdir(exist_ok=True, mode=0o700)
        if folder.is_symlink() or folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077:
            raise RuntimeError("Invalid Alexa data directory")
        # Never replay a test after restarting.
        for item in (folder / "requests").glob("*.json"):
            item.unlink()
        (folder / "status.json").unlink(missing_ok=True)
        _process = subprocess.Popen(
            [str(NODE), str(HOME / "bridge.cjs")],
            cwd=str(HOME), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={"U1_ALEXA_PRIVATE": str(folder), "HOME": str(folder), "PATH": "/usr/bin:/bin",
                 "LANG": "C.UTF-8", "NODE_OPTIONS": "--max-old-space-size=64"})
        for _ in range(40):
            if (folder / "status.json").is_file() or _process.poll() is not None:
                break
            time.sleep(.075)


def supervise():
    while True:
        if _enabled() and (mailbox.ROOT / "auth.json").is_file():
            try:
                ensure()
            except Exception:
                pass
        _wake.wait(30)
        _wake.clear()


def refresh():
    global _process, _started
    with _lock:
        if not _enabled() and _process is not None:
            if _process.poll() is None:
                _process.terminate()
                try:
                    _process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    _process.kill()
                    _process.wait(timeout=2)
            if _process.stdin:
                _process.stdin.close()
            _process, _started = None, 0
    _wake.set()


def start(enabled=lambda: True):
    global _enabled
    _enabled = enabled
    threading.Thread(target=supervise, name="companion-announcements", daemon=True).start()


def handle(action, payload):
    if action not in ("voice_notify_state", "voice_notify_command"):
        raise ValueError("Invalid action")
    ensure()
    if action == "voice_notify_state":
        return mailbox.state()
    if not isinstance(payload, dict) or payload.get("action") not in (
            "save", "passkey", "complete_passkey", "logout", "test", "heard"):
        raise ValueError("Invalid notification command")
    if payload["action"] == "passkey":
        payload = {"action": "passkey", "payload": {"host": "127.0.0.1"}}
    return mailbox.enqueue(payload)
