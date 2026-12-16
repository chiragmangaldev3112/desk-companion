"""Which app is in front, and bringing the right one forward."""

import platform
import re
import subprocess
import time

from companion.actions import mac

OS = platform.system()


def frontmost() -> tuple[str, str]:
    """(app name, window title) of the frontmost window."""
    if OS == "Windows":
        return _frontmost_windows()
    if OS != "Darwin":
        return _frontmost_linux()
    s = (
        'tell application "System Events"\n set p to first application process whose frontmost is true\n set t to ""\n'
        ' try\n set t to name of front window of p\n end try\n return (name of p) & "||" & t\nend tell'
    )
    r = mac.osascript(s, timeout=8)
    name, _, title = r.stdout.strip().partition("||")
    return name.strip(), title.strip()


def _frontmost_windows() -> tuple[str, str]:
    import ctypes
    from ctypes import wintypes

    import psutil

    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return "", ""
    length = user32.GetWindowTextLengthW(hwnd)
    title = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, title, length + 1)
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        name = psutil.Process(pid.value).name()
    except psutil.Error:
        return "", title.value
    return re.sub(r"\.exe$", "", name, flags=re.I), title.value


def _frontmost_linux() -> tuple[str, str]:
    """X11 only (needs xdotool). Wayland and missing xdotool give ("", ""), which screen control treats as unknown."""
    import shutil

    import psutil

    xdotool = shutil.which("xdotool")
    if not xdotool:
        return "", ""
    try:
        title = subprocess.run([xdotool, "getactivewindow", "getwindowname"], capture_output=True, text=True, timeout=3).stdout.strip()
        pid = subprocess.run([xdotool, "getactivewindow", "getwindowpid"], capture_output=True, text=True, timeout=3).stdout.strip()
        return psutil.Process(int(pid)).name(), title
    except (subprocess.SubprocessError, ValueError, psutil.Error):
        return "", ""


def installed_apps() -> list[str]:
    from companion.actions import appnames

    return appnames.installed_apps()


def app_in_task(task: str, apps: list[str] | None = None) -> str | None:
    """The installed app the user's task names ('click 5 on the Calculator' -> 'Calculator'; 'in Teams' -> 'Microsoft Teams')."""
    from companion.actions import appnames

    low = task.lower()
    pool = apps if apps is not None else installed_apps()
    for name in pool:  # full names first, longest wins
        n = name.lower()
        if len(n) >= 4 and re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", low):
            return name
    for nick, target in appnames.ALIASES.items():  # then nicknames: 'teams', 'vs code', 'chrome'
        if len(nick) >= 4 and re.search(rf"(?<![a-z0-9]){re.escape(nick)}(?![a-z0-9])", low):
            real = appnames.resolve_app(target, pool)
            if real:
                return real
    return None


def _raise_windows(name: str) -> None:
    """Bring the first visible window whose title contains `name` to the front, or start the app."""
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd) if user32.IsWindowVisible(hwnd) else 0
        if length:
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, length + 1)
            if name.lower() in title.value.lower():
                found.append(hwnd)
        return True

    user32.EnumWindows(each, 0)
    if found:
        user32.ShowWindow(found[0], 9)  # restore if minimised
        user32.SetForegroundWindow(found[0])
    else:
        subprocess.Popen(["cmd", "/c", "start", "", name])


def _raise_linux(name: str) -> None:
    import shutil

    xdotool = shutil.which("xdotool")
    if xdotool:
        found = subprocess.run(
            [xdotool, "search", "--onlyvisible", "--name", name], capture_output=True, text=True, timeout=5
        ).stdout.split()
        if found:
            subprocess.run([xdotool, "windowactivate", found[0]], capture_output=True, timeout=5)
            return
    if exe := shutil.which(name.lower()):
        subprocess.Popen([exe])


def activate(name: str, wait: float = 5.0) -> bool:
    """Bring the app to the front and confirm it is frontmost (the agent must never click blind into the wrong window)."""
    if any(c in name for c in ';&|`$<>\n%^"!'):
        return False
    if OS == "Darwin":
        subprocess.run(["open", "-a", name], capture_output=True, timeout=10)
    elif OS == "Windows":
        _raise_windows(name)
    else:
        _raise_linux(name)
    end = time.time() + wait
    while time.time() < end:
        time.sleep(0.4)
        front, _ = frontmost()
        if name.lower() in front.lower() or front.lower() in name.lower():
            time.sleep(0.5)
            return True
    return False
