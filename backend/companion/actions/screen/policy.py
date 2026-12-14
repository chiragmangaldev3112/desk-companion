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
}


SENSITIVE_TITLE = re.compile(
    r"password|passcode|sign.?in|log.?in|bank|paypal|payment|checkout|credit card|wallet|billing|2fa|verification", re.I
)


def check_allowed() -> str | None:
    """None if OK to act on the frontmost window, else the reason it is refused."""
    app, _ = frontmost()
    if app.lower() in BLOCKED_APPS:
        return f"{app} is off limits for screen control"
    return None


def needs_manual(title: str) -> bool:
    return bool(SENSITIVE_TITLE.search(title or ""))
