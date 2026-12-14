"""Which app is in front, and bringing the right one forward."""

import platform
import re
import subprocess
import time

from companion.actions import mac

OS = platform.system()


def frontmost() -> tuple[str, str]:
    """(app name, window title) of the frontmost window."""
    if OS != "Darwin":
        return "", ""
    s = (
        'tell application "System Events"\n set p to first application process whose frontmost is true\n set t to ""\n'
        ' try\n set t to name of front window of p\n end try\n return (name of p) & "||" & t\nend tell'
    )
    r = mac.osascript(s, timeout=8)
    name, _, title = r.stdout.strip().partition("||")
    return name.strip(), title.strip()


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


def activate(name: str, wait: float = 5.0) -> bool:
    """Bring the app to the front and confirm it is frontmost (the agent must never click blind into the wrong window)."""
    subprocess.run(["open", "-a", name], capture_output=True, timeout=10)
    end = time.time() + wait
    while time.time() < end:
        time.sleep(0.4)
        front, _ = frontmost()
        if name.lower() in front.lower() or front.lower() in name.lower():
            time.sleep(0.5)
            return True
    return False
