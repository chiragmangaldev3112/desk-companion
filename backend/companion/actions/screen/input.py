"""Perform an action with real mouse and keyboard events (macOS: Accessibility permission; elsewhere: portable_input)."""

import platform
import time

from companion.actions.screen import portable_input
from companion.actions.screen.planner import to_points
from companion.security import privacy

KEYCODES = {
    "return": 36,
    "enter": 36,
    "tab": 48,
    "space": 49,
    "delete": 51,
    "backspace": 51,
    "escape": 53,
    "esc": 53,
    "left": 123,
    "right": 124,
    "down": 125,
    "up": 126,
    "home": 115,
    "end": 119,
    "pageup": 116,
    "pagedown": 121,
}


SHORTCUT_CODES = {
    "a": 0,
    "c": 8,
    "v": 9,
    "x": 7,
    "z": 6,
    "f": 3,
    "l": 37,
    "n": 45,
    "t": 17,
    "w": 13,
    "s": 1,
    "r": 15,
    "q": 12,
    "k": 40,
    "e": 14,
}


# ------------------------------------------------------------------ doing it (Quartz events; needs Accessibility permission)
def _glide(Q, x: float, y: float, seconds: float = 0.85):
    """Move the real pointer to (x, y) along a smooth eased path, like a hand: people watching can follow it."""
    cur = Q.CGEventGetLocation(Q.CGEventCreate(None))
    x0, y0 = cur.x, cur.y
    dist = ((x - x0) ** 2 + (y - y0) ** 2) ** 0.5
    steps = max(8, int(min(seconds, 0.25 + dist / 900) * 60))
    for i in range(1, steps + 1):
        t = i / steps
        e = t * t * (3 - 2 * t)  # ease in-out
        Q.CGEventPost(
            Q.kCGHIDEventTap, Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, Q.CGPointMake(x0 + (x - x0) * e, y0 + (y - y0) * e), 0)
        )
        time.sleep(1 / 60)


@privacy.guarded("screen control", raising=True)
def execute(a: dict, w: int, h: int):
    if platform.system() != "Darwin":
        return portable_input.execute(a, w, h)
    import Quartz as Q

    act = a["action"]
    if act in ("click", "double_click", "right_click"):
        x, y = to_points(a, w, h)
        pt = Q.CGPointMake(x, y)
        down, up, btn = (
            (Q.kCGEventRightMouseDown, Q.kCGEventRightMouseUp, Q.kCGMouseButtonRight)
            if act == "right_click"
            else (Q.kCGEventLeftMouseDown, Q.kCGEventLeftMouseUp, Q.kCGMouseButtonLeft)
        )
        _glide(Q, x, y)
        time.sleep(0.12)
        for n in range(2 if act == "double_click" else 1):
            for kind in (down, up):
                ev = Q.CGEventCreateMouseEvent(None, kind, pt, btn)
                Q.CGEventSetIntegerValueField(ev, Q.kCGMouseEventClickState, n + 1)
                Q.CGEventPost(Q.kCGHIDEventTap, ev)
                time.sleep(0.04)
    elif act == "type":
        text = str(a.get("text", ""))[:400]
        for i in range(0, len(text), 12):
            chunk = text[i : i + 12]
            for down in (True, False):
                ev = Q.CGEventCreateKeyboardEvent(None, 0, down)
                Q.CGEventKeyboardSetUnicodeString(ev, len(chunk), chunk)
                Q.CGEventPost(Q.kCGHIDEventTap, ev)
            time.sleep(0.03)
    elif act == "key":
        parts = [p.strip().lower() for p in str(a.get("key", "")).replace("+", " ").split() if p.strip()]
        flags = 0
        for p in parts[:-1]:
            flags |= {
                "cmd": Q.kCGEventFlagMaskCommand,
                "command": Q.kCGEventFlagMaskCommand,
                "ctrl": Q.kCGEventFlagMaskControl,
                "control": Q.kCGEventFlagMaskControl,
                "alt": Q.kCGEventFlagMaskAlternate,
                "option": Q.kCGEventFlagMaskAlternate,
                "shift": Q.kCGEventFlagMaskShift,
            }.get(p, 0)
        key = parts[-1] if parts else ""
        code = KEYCODES.get(key, SHORTCUT_CODES.get(key))
        if code is None:
            raise ValueError(f"unsupported key {key!r}")
        for down in (True, False):
            ev = Q.CGEventCreateKeyboardEvent(None, code, down)
            Q.CGEventSetFlags(ev, flags)
            Q.CGEventPost(Q.kCGHIDEventTap, ev)
    elif act == "scroll":
        dy = int(max(-15, min(15, float(a.get("dy") or -5))))
        Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitLine, 1, dy))
