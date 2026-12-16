"""Mouse and keyboard on Windows and Linux (X11), through PyAutoGUI. macOS uses real Quartz events instead (input.py).

PyAutoGUI's fail-safe stays on: throwing the pointer into a screen corner aborts the action.
"""

import time

from companion.actions.screen.planner import to_points

KEY_NAMES = {
    "cmd": "ctrl",  # the model writes Mac shortcuts; the matching key elsewhere is Ctrl
    "command": "ctrl",
    "control": "ctrl",
    "option": "alt",
    "return": "enter",
    "escape": "esc",
    "delete": "backspace",
}


def keys(spec: str) -> list[str]:
    parts = [p.strip().lower() for p in spec.replace("+", " ").split() if p.strip()]
    return [KEY_NAMES.get(p, p) for p in parts]


def execute(a: dict, w: int, h: int) -> None:
    import pyautogui

    pyautogui.PAUSE = 0.03
    act = a["action"]
    if act in ("click", "double_click", "right_click"):
        x, y = to_points(a, w, h)
        pyautogui.moveTo(x, y, duration=0.7, tween=pyautogui.easeInOutQuad)
        time.sleep(0.12)
        if act == "double_click":
            pyautogui.doubleClick()
        else:
            pyautogui.click(button="right" if act == "right_click" else "left")
    elif act == "type":
        text = str(a.get("text", ""))[:400]
        if text.isascii():
            pyautogui.write(text, interval=0.01)
        else:  # PyAutoGUI cannot type other scripts: paste instead
            import pyperclip

            pyperclip.copy(text)
            pyautogui.hotkey("ctrl", "v")
    elif act == "key":
        pressed = keys(str(a.get("key", "")))
        if not pressed:
            raise ValueError("no key given")
        pyautogui.hotkey(*pressed)
    elif act == "scroll":
        pyautogui.scroll(int(max(-15, min(15, float(a.get("dy") or -5)))) * 40)  # negative = down, as in the planner
