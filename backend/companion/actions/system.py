"""PC automation tools. Deliberately a small allowlist: no arbitrary shell execution."""

import platform
import re
import shutil
import subprocess
import time
import webbrowser
from urllib.parse import urlparse

import psutil

from companion.actions import appnames, mac
from companion.security import privacy

OS = platform.system()  # Darwin | Windows | Linux


@privacy.guarded("opening web pages")
def open_url(url: str) -> str:
    url = url.strip()
    # Any explicit scheme other than host:port (e.g. javascript:, file:, data:) is refused before we add https://
    if "://" not in url and re.match(r"^[a-z][a-z0-9+.-]*:(?!\d)", url, re.I):
        return "refused: only http/https URLs are allowed"
    u = urlparse(url if "://" in url else "https://" + url)
    if u.scheme not in ("http", "https") or not u.netloc:
        return "refused: only http/https URLs are allowed"
    webbrowser.open(u.geturl())
    return f"opened {u.geturl()}"


def open_app(name: str) -> str:
    name = name.strip()
    if not name or any(c in name for c in ';&|`$<>\n%^"!'):
        return "refused: invalid app name"
    try:
        if OS == "Darwin":
            real = appnames.resolve_app(name)  # "teams" -> "Microsoft Teams"
            if real is None:
                sug = appnames.suggestions(name)
                return f"I can't find an app called '{name}'." + (
                    f" Closest installed apps: {', '.join(sug)}." if sug else " It does not seem to be installed."
                )
            r = subprocess.run(["open", "-a", real], capture_output=True, text=True, timeout=10)
            return f"opened {real}" if r.returncode == 0 else f"could not open {real}: {r.stderr.strip()}"
        if OS == "Windows":
            subprocess.Popen(["cmd", "/c", "start", "", name])  # args list: no shell injection
            return f"launch requested for {name}"
        exe = shutil.which(name.lower())
        if not exe:
            return f"could not find {name}"
        subprocess.Popen([exe])
        return f"opened {name}"
    except Exception as e:
        return f"error: {e}"


@privacy.guarded("reading the clipboard")
def read_clipboard(limit: int = 2000) -> str:
    import pyperclip

    try:
        t = pyperclip.paste() or ""
    except Exception as e:
        return f"error: {e}"
    return t[:limit] + ("…[truncated]" if len(t) > limit else "") if t else "(clipboard is empty)"


def system_stats() -> dict:
    b = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    vm = psutil.virtual_memory()
    return {
        "cpu": round(psutil.cpu_percent(interval=None)),
        "ram": round(vm.percent),
        "ram_used_gb": round(vm.used / 2**30, 1),
        "battery": round(b.percent) if b else None,
        "charging": bool(b.power_plugged) if b else None,
    }


def window_control(action: str) -> str:
    """Minimal, safe window actions."""
    action = action.lower()
    try:
        if OS == "Darwin":
            scripts = {
                "minimize": 'tell application "System Events" to keystroke "m" using command down',
                "show_desktop": 'tell application "System Events" to key code 103',
                "next_app": 'tell application "System Events" to keystroke tab using command down',
            }
            if action not in scripts:
                return f"unsupported action; choose from {list(scripts)}"
            mac.osascript(scripts[action], timeout=5).check_returncode()
            return f"did {action}"
        if OS == "Windows":
            import ctypes

            if action == "show_desktop":
                ctypes.windll.user32.keybd_event(0x5B, 0, 0, 0)
                ctypes.windll.user32.keybd_event(0x44, 0, 0, 0)
                ctypes.windll.user32.keybd_event(0x44, 0, 2, 0)
                ctypes.windll.user32.keybd_event(0x5B, 0, 2, 0)
                return "did show_desktop"
        return "unsupported on this OS"
    except Exception as e:
        return f"error: {e}"


class Pomodoro:
    def __init__(self):
        self.reset()

    def reset(self):
        self.running, self.phase, self.end, self.total = False, "idle", 0.0, 0

    def start(self, minutes: float = 25, phase: str = "focus") -> str:
        minutes = max(0.1, min(float(minutes), 180))
        self.running, self.phase, self.total = True, phase, minutes * 60
        self.end = time.time() + self.total
        return f"{phase} timer started for {minutes:g} minutes"

    def stop(self) -> str:
        self.reset()
        return "timer stopped"

    def snapshot(self) -> dict:
        if not self.running:
            return {"running": False, "phase": "idle", "progress": 0, "remaining": 0}
        rem = max(0.0, self.end - time.time())
        done = rem == 0
        snap = {"running": not done, "phase": self.phase, "progress": 1 - rem / self.total, "remaining": int(rem), "done": done}
        if done:
            self.reset()
        return snap
