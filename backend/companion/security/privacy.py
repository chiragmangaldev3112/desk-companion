"""Privacy mode: one switch that turns off the mic, screen, clipboard, web and everything that sends data off this Mac.

The check lives inside each sensitive function, not only in the tool router, so no code path can skip it.
It lowers risk. It does NOT make the app HIPAA/PHI compliant.
"""

import functools
import inspect
import json
import os

from companion.config import DATA_DIR

_FILE = DATA_DIR / "privacy.json"


def forced() -> bool:
    return os.environ.get("COMPANION_PRIVACY") == "1"


def enabled() -> bool:
    if forced():
        return True
    if not _FILE.exists():
        return False
    try:
        return bool(json.loads(_FILE.read_text())["on"])
    except Exception:
        return True  # unreadable setting: stay private


def set_enabled(on: bool) -> bool:
    _FILE.write_text(json.dumps({"on": bool(on)}))
    return enabled()


def refusal(what: str) -> str | None:
    """A refusal message if privacy mode is on, else None."""
    return f"refused: privacy mode is on, so {what} is turned off" if enabled() else None


def require(what: str) -> None:
    if msg := refusal(what):
        raise PermissionError(msg)


def guarded(what: str, *, raising: bool = False):
    """Decorator: while privacy mode is on the function is not run. It returns a refusal message, or raises
    PermissionError when `raising` (for functions whose callers expect data, not text)."""

    def decorate(fn):
        def blocked() -> str | None:
            if raising:
                require(what)
            return refusal(what)

        if inspect.iscoroutinefunction(fn):

            @functools.wraps(fn)
            async def run_async(*args, **kwargs):
                return blocked() or await fn(*args, **kwargs)

            return run_async

        @functools.wraps(fn)
        def run(*args, **kwargs):
            return blocked() or fn(*args, **kwargs)

        return run

    return decorate
