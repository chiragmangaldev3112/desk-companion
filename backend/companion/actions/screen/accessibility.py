"""Read an app's real controls through the macOS Accessibility API."""

import time

from companion.actions.screen.apps import OS
from companion.security import privacy

# ------------------------------------------------------------------ accessibility-tree grounding (preferred over pixel guessing)
_AX = """on run argv
  set appName to item 1 of argv
  set maxN to (item 2 of argv) as integer
  set out to ""
  set n to 0
  tell application "System Events"
    tell process appName
      if (count of windows) is 0 then return ""
      set els to entire contents of window 1
      repeat with e in els
        if n >= maxN then exit repeat
        try
          set r to role of e
          if r is in {"AXButton", "AXTextField", "AXTextArea", "AXCheckBox", "AXRadioButton", "AXPopUpButton", "AXComboBox", "AXLink", "AXMenuButton", "AXStaticText", "AXTab", "AXSlider", "AXRow", "AXCell"} then
            set lbl to ""
            set val to ""
            repeat with attrName in {"AXTitle", "AXDescription", "AXHelp", "AXLabel", "AXIdentifier"}
              if lbl is "" or lbl is "missing value" then
                try
                  set lbl to (value of attribute (attrName as text) of e) as text
                end try
              end if
            end repeat
            if lbl is "missing value" then set lbl to ""
            try
              set val to (value of e) as text
            end try
            set p to position of e
            set s to size of e
            if (item 1 of s) > 2 and (item 2 of s) > 2 then
              set out to out & r & tab & lbl & tab & val & tab & (item 1 of p) & tab & (item 2 of p) & tab & (item 1 of s) & tab & (item 2 of s) & linefeed
              set n to n + 1
            end if
          end if
        end try
      end repeat
    end tell
  end tell
  return out
end run"""


def parse_ax(raw: str) -> list[dict]:
    els = []
    for line in raw.splitlines():
        p = line.split("\t")
        if len(p) < 7:
            continue
        try:
            x, y, w, h = (float(v) for v in p[3:7])
        except ValueError:
            continue
        label = "" if p[1] == "missing value" else p[1].strip()
        value = "" if p[2] == "missing value" else p[2].strip()
        if not (label or value):
            continue
        els.append(
            {
                "i": len(els),
                "role": p[0].replace("AX", "").lower(),
                "label": label[:60],
                "value": value[:80],
                "cx": x + w / 2,
                "cy": y + h / 2,
                "w": w,
                "h": h,
            }
        )
    return els


_WANT = {
    "AXButton",
    "AXTextField",
    "AXTextArea",
    "AXCheckBox",
    "AXRadioButton",
    "AXPopUpButton",
    "AXComboBox",
    "AXLink",
    "AXMenuButton",
    "AXStaticText",
    "AXTab",
    "AXSlider",
    "AXMenuItem",
    "AXRow",
    "AXCell",
    "AXHeading",
    "AXImage",
    "AXTabButton",
    "AXDisclosureTriangle",
}


_CHROMIUM = {
    "slack",
    "microsoft teams",
    "teams",
    "code",
    "visual studio code",
    "discord",
    "notion",
    "spotify",
    "whatsapp",
    "signal",
    "figma",
    "obsidian",
}


def _pid_for(app: str) -> int | None:
    from AppKit import NSWorkspace

    ws = NSWorkspace.sharedWorkspace()
    front = ws.frontmostApplication()
    if front and (not app or app.lower() in (front.localizedName() or "").lower()):
        return int(front.processIdentifier())
    for r in ws.runningApplications():
        if (r.localizedName() or "").lower() == app.lower():
            return int(r.processIdentifier())
    return None


@privacy.guarded("reading on-screen controls", raising=True)
def ax_elements(app: str, limit: int = 160, timeout: float = 8.0, max_nodes: int = 6000) -> list[dict]:
    """Controls of the app's front window via the native Accessibility API (fast, works on Chromium apps once enabled).
    Returns [] if the app exposes nothing. Positions are in screen points."""
    if OS != "Darwin" or not app:
        return []
    try:
        from ApplicationServices import (
            AXUIElementCopyAttributeValue,
            AXUIElementCreateApplication,
            AXUIElementSetAttributeValue,
            AXValueGetValue,
            kAXValueCGPointType,
            kAXValueCGSizeType,
        )
    except ImportError:
        return []
    pid = _pid_for(app)
    if pid is None:
        return []
    root = AXUIElementCreateApplication(pid)

    def attr(el, name):
        err, val = AXUIElementCopyAttributeValue(el, name, None)
        return val if err == 0 else None

    # Chromium/Electron apps build their accessibility tree only when asked (this stays on until the app restarts)
    if app.lower() in _CHROMIUM or "chrome" in app.lower() or "electron" in app.lower():
        AXUIElementSetAttributeValue(root, "AXManualAccessibility", True)
        AXUIElementSetAttributeValue(root, "AXEnhancedUserInterface", True)
        time.sleep(0.4)
    win = attr(root, "AXFocusedWindow")
    if win is None:
        wins = attr(root, "AXWindows")
        win = wins[0] if wins else None
    if win is None:
        return []
    out, queue, seen, end = [], [(win, 0)], 0, time.time() + timeout
    while queue and len(out) < limit and seen < max_nodes and time.time() < end:
        el, depth = queue.pop(0)
        seen += 1
        role = attr(el, "AXRole")
        if role in _WANT:
            label = ""
            for a in ("AXTitle", "AXDescription", "AXHelp", "AXPlaceholderValue", "AXLabel"):
                v = attr(el, a)
                if v and str(v).strip():
                    label = str(v).strip()
                    break
            val = attr(el, "AXValue")
            val = str(val).strip() if isinstance(val, (str, int, float)) and str(val).strip() else ""
            if role == "AXStaticText" and not val:
                val = label
                label = ""
            pos, size = attr(el, "AXPosition"), attr(el, "AXSize")
            if (label or val) and pos is not None and size is not None:
                _ok1, pt = AXValueGetValue(pos, kAXValueCGPointType, None)
                _ok2, sz = AXValueGetValue(size, kAXValueCGSizeType, None)
                if sz.width > 2 and sz.height > 2:
                    out.append(
                        {
                            "i": len(out),
                            "role": role.replace("AX", "").lower(),
                            "label": label[:60],
                            "value": val[:80],
                            "cx": pt.x + sz.width / 2,
                            "cy": pt.y + sz.height / 2,
                            "w": sz.width,
                            "h": sz.height,
                        }
                    )
        if depth < 30:
            kids = attr(el, "AXChildren")
            if kids:
                queue.extend((k, depth + 1) for k in kids)
    return out


def format_ax(els: list[dict]) -> str:
    out = []
    for e in els:
        desc = e["label"] or "(no label)"
        val = f' value="{e["value"]}"' if e["value"] and e["value"] != e["label"] else ""
        out.append(f'[{e["i"]}] {e["role"]} "{desc}"{val}')
    return "\n".join(out)
