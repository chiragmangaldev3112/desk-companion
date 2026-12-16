"""What screen control may never touch."""

import re

from companion.actions.screen.apps import frontmost

# Apps Atlas will never drive, and window titles that force manual approval of every step.
BLOCKED_APPS = {
    "terminal",
    "iterm2",
    "iterm",
    "warp",
    "1password",
    "1password 7",
    "keychain access",
    "passwords",
    "system settings",
    "system preferences",
    "activity monitor",
    "console",
    # these can run commands (built-in terminals, script runners)
    "code",
    "visual studio code",
    "cursor",
    "script editor",
    "automator",
    "shortcuts",
    # the same kinds of app on Windows and Linux
    "cmd",
    "powershell",
    "pwsh",
    "windowsterminal",
    "wt",
    "conhost",
    "bash",
    "zsh",
    "gnome-terminal",
    "gnome-terminal-server",
    "konsole",
    "xterm",
    "alacritty",
    "kitty",
    "keepass",
    "keepassxc",
    "bitwarden",
    "lastpass",
    "systemsettings",
    "regedit",
    "taskmgr",
    "gnome-control-center",
    "mmc",
}


# Names matched anywhere in the app name: a list of exact names can never be complete.
BLOCKED_PATTERN = re.compile(
    r"terminal|konsole|xterm|\bterm\b|tmux|powershell|\bshell\b|console|wezterm|ghostty|kgx|ptyxis|tilix|terminator|mintty|hyper|tabby|alacritty|kitty|warp|iterm"
    r"|password|passwd|keepass|bitwarden|lastpass|dashlane|enpass|proton ?pass|keychain|vault|authenticator"
    r"|system settings|system preferences|control panel|regedit|task ?mgr|task manager|activity monitor",
    re.I,
)

SENSITIVE_TITLE = re.compile(
    r"password|passcode|sign.?in|log.?in|bank|paypal|payment|checkout|credit card|wallet|billing|2fa|verification", re.I
)


def check_allowed() -> str | None:
    """None if OK to act on the frontmost window, else the reason it is refused."""
    app, _ = frontmost()
    if not app:  # without the name the block list cannot work, so do not act
        return "I cannot tell which app is in front on this system, so screen control is off"
    if app.lower() in BLOCKED_APPS or BLOCKED_PATTERN.search(app):
        return f"{app} is off limits for screen control"
    return None


def needs_manual(title: str) -> bool:
    return bool(SENSITIVE_TITLE.search(title or ""))
