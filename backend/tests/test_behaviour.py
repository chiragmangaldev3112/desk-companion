"""End-to-end behaviour of a reply and of the WebSocket protocol, with the models and the outside world faked."""

import asyncio
import base64
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pytest

from companion import config
from companion import voice as speech
from companion.actions import system as tools
from companion.actions import workflows
from companion.ai import llm, memory
from companion.security import auth
from companion.server import app as server_app

HOST = f"127.0.0.1:{config.PORT}"


@pytest.fixture
def world(monkeypatch, tmp_path):
    """Fake model, voice, memory and tools. `world['script']` queues model turns: each a list of (kind, value)."""
    w = {"script": [], "calls": [], "saved": [], "searched": [], "opened": [], "heard": []}

    async def chat(messages, tool_list):
        w["calls"].append({"messages": messages, "tools": bool(tool_list)})
        for event in w["script"].pop(0) if w["script"] else [("text", "[happy] Sure thing.")]:
            yield event

    monkeypatch.setattr(llm, "chat_stream", chat)
    monkeypatch.setattr(auth, "_FILE", tmp_path / "ws_token")
    monkeypatch.setattr(memory.Memory, "search", lambda self, *a, **k: [])
    monkeypatch.setattr(memory.Memory, "add", lambda self, text, kind="fact": w["saved"].append(text))
    monkeypatch.setattr(speech.TTS, "synth_wav", lambda self, *a, **k: (b"RIFF", 0.1))
    monkeypatch.setattr(speech.STT, "transcribe", lambda self, *a, **k: w["heard"].pop(0))
    monkeypatch.setattr(workflows, "web_search", lambda q, n=5: w["searched"].append(q) or "1. Result")
    monkeypatch.setattr(tools, "open_app", lambda name: w["opened"].append(name) or f"opened {name}")
    return w


def talk(world, frames, until="done", client=None):
    """Send frames over a real WebSocket and collect replies (telemetry dropped) until `until` arrives."""
    from fastapi.testclient import TestClient

    c = TestClient(server_app.app, base_url=f"http://{HOST}")
    got = []
    with c.websocket_connect(f"/ws?token={auth.token()}", headers={"host": HOST}) as ws:
        got += [receive(ws), receive(ws)]  # hello, privacy
        for frame in frames:
            ws.send_json(frame)
            while True:
                m = receive(ws)
                got.append(m)
                if m["type"] == until:
                    break
    return got


def receive(ws):
    """Next message that is not the once-a-second telemetry."""
    while True:
        m = ws.receive_json()
        if m["type"] != "telemetry":
            return m


def of(got, kind):
    return [m for m in got if m["type"] == kind]


def chat(text):
    return {"type": "chat", "text": text}


def test_plain_chat_speaks_and_uses_no_tools(world):
    got = talk(world, [chat("tell me a joke")])
    assert [m["type"] for m in got[:2]] == ["hello", "privacy"]
    assert of(got, "sentence")[0]["text"] == "Sure thing." and of(got, "sentence")[0]["emotion"] == "happy"
    assert of(got, "reply_start") and world["calls"][0]["tools"] is False


def test_model_tool_call_runs_then_answers(world):
    world["script"] = [[("tool_calls", [{"function": {"name": "open_app", "arguments": {"name": "Notes"}}}])], [("text", "Done.")]]
    got = talk(world, [chat("please open Notes")])
    assert world["opened"] == ["Notes"] and of(got, "tool_result")[0]["result"] == "opened Notes"
    assert [c["tools"] for c in world["calls"]] == [True, False]
    assert world["calls"][1]["messages"][-1]["role"] == "tool"


def test_remember_and_search_are_routed_without_the_model_choosing(world):
    got = talk(world, [chat("remember that I like tea"), chat("search the web for green tea")])
    assert world["saved"] == ["I like tea"] and world["searched"] == ["green tea"]
    assert [m["name"] for m in of(got, "tool")] == ["remember", "web_search"]
    assert world["calls"][-1]["tools"] is False


def test_message_waits_for_approval(world):
    got = talk(world, [chat("send a slack message to Sam saying running late")])
    card = of(got, "approval")[0]
    assert (card["kind"], card["title"], card["body"]) == ("send", "Send on Slack to Sam?", "Running late")


def test_message_without_text_asks_first_then_shows_card(world):
    got = talk(world, [chat("send a slack message to Sam"), chat("running late")])
    assert of(got, "sentence")[0]["text"] == "What should I tell Sam?"
    assert of(got, "approval")[0]["body"] == "Running late"
    assert len(world["calls"]) == 1  # the question itself needs no model


def test_wake_audio_ignores_other_speech_and_answers_its_name(world):
    pcm = {"type": "wake_audio", "data": base64.b64encode(b"\0\0" * 24000).decode()}
    world["heard"] = ["we should get lunch", "hey atlas tell me a joke", "hey atlas tell me a joke"]
    from fastapi.testclient import TestClient

    c = TestClient(server_app.app, base_url=f"http://{HOST}")
    with c.websocket_connect(f"/ws?token={auth.token()}", headers={"host": HOST}) as ws:
        receive(ws), receive(ws)
        ws.send_json(pcm)  # not addressed to us: silence
        ws.send_json(pcm)
        seen = []
        while not seen or seen[-1]["type"] != "done":
            seen.append(receive(ws))
    assert seen[0]["type"] == "wake" and of(seen, "transcript")[0]["text"] == "tell me a joke"
    assert len(world["calls"]) == 1


def test_controls_persona_privacy_timer(world):
    got = talk(world, [{"type": "persona", "id": "kai"}], until="persona")
    assert got[-1]["id"] == "kai"
    got = talk(world, [{"type": "pomodoro", "action": "start", "minutes": 1}], until="tool_result")
    assert "1 minutes" in got[-1]["result"]
    got = talk(world, [{"type": "privacy", "on": True}], until="privacy")
    assert got[-1]["on"] is True


def test_alert_watcher_announces_an_upcoming_meeting(monkeypatch):
    """One pass of the background loop with alerts switched on."""
    from datetime import datetime, timedelta

    from companion.actions import assistant
    from companion.server import background, state

    said = []

    class Window:
        async def announce(self, text):
            said.append(text)

    async def events(start, end):
        return [{"title": "Standup", "start": datetime.now() + timedelta(minutes=9.5), "allday": False, "is_call": True}]

    ticks = []

    async def sleep(seconds):
        ticks.append(seconds)
        if len(ticks) > 1:
            raise asyncio.CancelledError

    monkeypatch.setattr(assistant, "settings", lambda: {"meeting_alerts": True, "lead_minutes": [10]})
    monkeypatch.setattr(assistant, "events_between", events)
    monkeypatch.setattr(background.asyncio, "sleep", sleep)
    monkeypatch.setattr(state, "SESSIONS", {Window()})
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(background.alert_loop())
    assert said == ["Heads up: Standup starts in 10 minutes. It looks like a call."]


def test_screen_task_clicks_once_then_stops_when_done(world, monkeypatch):
    """The whole look -> decide -> act loop, with the screen and the models faked."""
    from companion.actions import screen
    from companion.server import session

    clicks, sent = [], []
    plans = [{"action": "click", "target": "Five", "x": 500, "y": 500}, {"action": "done", "reason": "display shows 5"}]

    async def plan_ax(task, history, app, els):
        return plans.pop(0)

    for name, fake in {
        "app_in_task": lambda task: None,
        "check_allowed": lambda: None,
        "screenshot": lambda: (b"png", 1000, 800),
        "frontmost": lambda: ("Calculator", "Calculator"),
        "ax_elements": lambda app: [{}] * 4,
        "plan_ax": plan_ax,
        "execute": lambda a, w, h: clicks.append(a["target"]),
    }.items():
        monkeypatch.setattr(screen, name, fake)

    class Socket:
        async def send_text(self, text):
            sent.append(json.loads(text))

    async def go():
        s = session.Session(Socket())
        s.screen_ok = True
        return await s.run_tool("screen_task", {"task": "click five"})

    result = asyncio.run(go())
    assert clicks == ["Five"], result
    assert result.startswith("finished. display shows 5")
    assert any(m["type"] == "marker" and (m["x"], m["y"]) == (500.0, 400.0) for m in sent)
