"""Decide the single next action, from the controls or from a screenshot."""

import base64
import json
import re

from companion.actions.screen.accessibility import format_ax
from companion.ai import ollama
from companion.config import VISION_MODEL

MAX_STEPS = 10


_PROMPT = """You are controlling a computer for the user. TASK: {task}
Steps already done: {history}
Look at the screenshot and decide the SINGLE next action. Reply with ONLY one JSON object:
{{"action": "click"|"double_click"|"right_click"|"type"|"key"|"scroll"|"done"|"stuck",
 "target": "short description of the element", "x": 0-1000, "y": 0-1000, "text": "text to type", "key": "e.g. return, tab, cmd+l", "dy": -10..10, "reason": "why"}}
x and y are the centre of the target, relative to the screenshot: 0 = left/top edge, 1000 = right/bottom edge.
Use "done" when the task is complete, "stuck" if you cannot proceed. Never invent elements that are not visible.
Do not explain or think out loud. Output the JSON object immediately."""


def parse_action(text: str) -> dict:
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return {"action": "stuck", "reason": "the vision model gave no usable answer"}
    try:
        a = json.loads(m.group(0))
    except json.JSONDecodeError:
        return {"action": "stuck", "reason": "the vision model's answer was not valid JSON"}
    a["action"] = str(a.get("action", "stuck")).lower().replace(" ", "_")
    if a["action"] not in ("click", "double_click", "right_click", "type", "key", "scroll", "done", "stuck"):
        a = {"action": "stuck", "reason": f"unknown action {a['action']!r}"}
    for k in ("x", "y"):
        try:
            a[k] = max(0, min(1000, float(a.get(k, 500))))
        except (TypeError, ValueError):
            a[k] = 500.0
    return a


async def _ask_vl(prompt: str, png: bytes, tokens: int) -> dict:
    body = {
        "model": VISION_MODEL,
        "stream": False,
        "think": False,
        "keep_alive": "60s",
        "options": {"temperature": 0.1, "num_predict": tokens},
        "messages": [{"role": "user", "content": prompt, "images": [base64.b64encode(png).decode()]}],
    }
    msg = await ollama.chat(body)
    a = parse_action(msg.get("content") or "")
    if a["action"] == "stuck" and msg.get("thinking"):  # small thinking model: the answer sometimes only appears in its reasoning
        cands = re.findall(r"\{[^{}]*\"action\"[^{}]*\}", msg["thinking"])
        if cands:
            a = parse_action(cands[-1])
    return a


async def plan(task: str, history: list[str], png: bytes) -> dict:
    prompt = _PROMPT.format(task=task, history="; ".join(history[-6:]) or "none")
    if history:
        prompt += '\nIf the screen already shows the task is complete (your last step worked), answer {"action": "done", "reason": "..."}.'
    a = await _ask_vl(prompt, png, 700)
    if a["action"] == "stuck" and "no usable" in str(a.get("reason", "")) or "not valid JSON" in str(a.get("reason", "")):
        a = await _ask_vl(prompt + "\nAnswer:", png, 1800)  # one retry with more room
    return a


async def verify(task: str, history: list[str], png: bytes) -> bool | None:
    """After acting: ask a narrow yes/no question about the new screen. True/False, or None if the answer was unclear."""
    q = (
        f"TASK: {task}\nSteps just performed: {'; '.join(history[-4:])}\nLook at the screenshot. Is the task now fully completed? "
        "Do not think out loud. Answer with exactly one word: YES or NO."
    )
    body = {
        "model": VISION_MODEL,
        "stream": False,
        "think": False,
        "keep_alive": "60s",
        "options": {"temperature": 0.0, "num_predict": 600},
        "messages": [{"role": "user", "content": q, "images": [base64.b64encode(png).decode()]}],
    }
    msg = await ollama.chat(body)
    text = (msg.get("content") or "").strip()
    m = re.search(r"\b(yes|no)\b", text, re.I) or (
        re.findall(r"\b(yes|no)\b", msg.get("thinking") or "", re.I)[-1:]
        and re.search(r"(yes|no)", re.findall(r"\b(yes|no)\b", msg.get("thinking"), re.I)[-1], re.I)
    )
    return None if not m else m.group(1).lower() == "yes"


def same_step(a: dict, b: dict | None, tol: float = 60) -> bool:
    """True if `a` repeats `b` (same action at nearly the same spot, or the same typed text/key)."""
    if not b or a["action"] != b["action"]:
        return False
    if a["action"] in ("click", "double_click", "right_click"):
        return abs(a["x"] - b["x"]) < tol and abs(a["y"] - b["y"]) < tol
    return (a.get("text"), a.get("key")) == (b.get("text"), b.get("key"))


def to_points(a: dict, w: int, h: int) -> tuple[float, float]:
    if "px" in a:  # exact point from the accessibility tree
        return a["px"], a["py"]
    return a["x"] / 1000 * w, a["y"] / 1000 * h


def describe(a: dict, w: int, h: int) -> str:
    t = a.get("target") or "that spot"
    return {
        "click": f"Click “{t}”",
        "double_click": f"Double-click “{t}”",
        "right_click": f"Right-click “{t}”",
        "type": f"Type “{a.get('text', '')[:60]}”",
        "key": f"Press {a.get('key', '')}",
        "scroll": f"Scroll {'down' if (a.get('dy') or 0) < 0 else 'up'}",
    }.get(a["action"], a["action"])


_AX_PROMPT = """You are controlling a Mac app for the user. TASK: {task}
Steps already done: {history}
These are the controls currently visible in the front window of "{app}" (index, type, label, current value):
{elements}

Decide the SINGLE next action. Reply with ONLY one JSON object:
{{"action": "click"|"double_click"|"right_click"|"type"|"key"|"scroll"|"done"|"stuck", "index": <control index for clicks>, "text": "<text to type>", "key": "<e.g. return, cmd+l>", "dy": -5, "reason": "<short>"}}
Use "done" only if the current values/state already show the task is complete (for example a display or field now shows the requested result).
Use "stuck" if no control can do it. Only use indices from the list."""


async def plan_ax(task: str, history: list[str], app: str, els: list[dict]) -> dict:
    from companion.config import LOCAL_CHAT_MODEL as CHAT_MODEL

    body = {
        "model": CHAT_MODEL,
        "stream": False,
        "think": False,
        "format": "json",
        "keep_alive": "5m",
        "options": {"temperature": 0.1, "num_predict": 200},
        "messages": [
            {
                "role": "user",
                "content": _AX_PROMPT.format(task=task, history="; ".join(history[-6:]) or "none", app=app, elements=format_ax(els)),
            }
        ],
    }
    msg = await ollama.chat(body)
    a = parse_action(msg.get("content") or "")
    if a["action"] in ("click", "double_click", "right_click"):
        try:
            e = els[int(a.get("index"))]
        except (TypeError, ValueError, IndexError):
            return {"action": "stuck", "reason": "the chosen control does not exist"}
        a["px"], a["py"] = e["cx"], e["cy"]
        a["target"] = e["label"] or e["value"] or e["role"]
    return a
