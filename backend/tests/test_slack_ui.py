import asyncio
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from companion.actions import messaging


def run(c):
    return asyncio.run(c)


class Done:
    returncode = 0
    stderr = ""
    stdout = ""


def patch(monkeypatch, calls, rc=0):
    import pyperclip

    clip = []
    monkeypatch.setattr(pyperclip, "copy", clip.append)

    def fake(*a, **k):
        calls.append(a[0] if a else k)
        d = Done()
        d.returncode = rc
        d.stderr = "boom" if rc else ""
        return d

    monkeypatch.setattr(messaging.subprocess, "run", fake)
    return clip


def test_paste_mode_never_presses_enter_for_you(monkeypatch):
    calls = []
    clip = patch(monkeypatch, calls)
    r = run(messaging._slack_ui("Alex Kim", "running late", press_enter=False))
    script = calls[0][2]
    assert clip == ["running late"] and calls[0][-1] == "Alex Kim"  # recipient passed as an argument, not spliced into the script
    assert "key code 36" in script and script.count("key code 36") == 1  # only the switcher's Enter, no send
    assert "NOT sent yet" in r


def test_send_mode_adds_final_enter(monkeypatch):
    calls = []
    patch(monkeypatch, calls)
    r = run(messaging._slack_ui("#general", "hi", press_enter=True))
    assert calls[0][2].count("key code 36") == 2 and calls[0][-1] == "general" and "sent in Slack" in r


def test_ui_failure_reports_accessibility_and_keeps_clipboard(monkeypatch):
    calls = []
    patch(monkeypatch, calls, rc=1)
    r = run(messaging._slack_ui("bob", "x", press_enter=False))
    assert "Accessibility" in r and "clipboard" in r


def test_bad_recipient_rejected(monkeypatch):
    calls = []
    patch(monkeypatch, calls)
    assert run(messaging._slack_ui("a" * 200, "x", False)).startswith("refused") and calls == []


def test_token_path_wins_over_ui(monkeypatch):
    monkeypatch.setattr(messaging, "slack_token", lambda: "xoxb-test")
    assert messaging.configured("slack") is True
