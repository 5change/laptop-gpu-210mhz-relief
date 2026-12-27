# SPDX-License-Identifier: GPL-3.0-only
"""Window ownership only. No input hooks, window titles, or process injection."""
import ctypes
from .core import Monitor
from ctypes import wintypes as w


def focus():
    try:
        import psutil

        user = ctypes.windll.user32
        user.GetForegroundWindow.restype = w.HWND
        user.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
        pid = w.DWORD()
        if not user.GetWindowThreadProcessId(user.GetForegroundWindow(), ctypes.byref(pid)):
            return "unknown"
        ids = {
            p.pid
            for p in psutil.process_iter(["name"])
            if (p.info["name"] or "").lower() == "valorant-win64-shipping.exe"
        }
        if not ids:
            return "absent"
        return "game" if pid.value in ids else "away"
    except ImportError:
        return "unknown"
    except (OSError, psutil.Error, AttributeError):
        return "unknown"


class Session:
    def __init__(self):
        self.monitor = Monitor()
        self.focus = "unknown"
        self.start = None
        self.count = 0
        self.last = None

    def update(self, t, s, fg):
        if self.last is not None and not 0 < t - self.last <= 3.5:
            self.focus = "unknown"
        self.last = t
        event = {("game", "away"): "out", ("away", "game"): "back"}.get((self.focus, fg), "")
        self.focus = fg
        key = self.monitor.feed(t, s)
        if self.monitor.alarm and self.start is None:
            self.start = t
            self.count += 1
        elapsed = max(0, t - self.start) if self.start is not None else None
        if key == "recovered":
            self.start = None
        if key == "alarm" and fg == "away":
            key = "waiting"
        return key, event, elapsed
