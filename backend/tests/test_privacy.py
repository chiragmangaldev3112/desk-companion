import asyncio
import json
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pytest
from cryptography.fernet import Fernet

from companion.actions import messaging, screen, workflows
from companion.actions import system as tools
from companion.ai import memory, vision
from companion.security import privacy


@pytest.fixture
def private(monkeypatch, tmp_path):
    monkeypatch.delenv("COMPANION_PRIVACY", raising=False)
    monkeypatch.setattr(privacy, "_FILE", tmp_path / "privacy.json")
    privacy.set_enabled(True)


def test_setting_defaults_off_and_fails_closed(monkeypatch, tmp_path):
    monkeypatch.delenv("COMPANION_PRIVACY", raising=False)
    monkeypatch.setattr(privacy, "_FILE", tmp_path / "p.json")
    assert privacy.enabled() is False
    (tmp_path / "p.json").write_text("garbage")
    assert privacy.enabled() is True
    privacy.set_enabled(False)
    monkeypatch.setenv("COMPANION_PRIVACY", "1")
    assert privacy.enabled() is True


def test_every_sensitive_function_refuses(private, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("must not be reached")

    monkeypatch.setattr(tools.webbrowser, "open", boom)
    import pyperclip

    monkeypatch.setattr(pyperclip, "paste", boom)
    monkeypatch.setattr(pyperclip, "copy", boom)
    for result in (
        tools.read_clipboard(),
        tools.open_url("example.com"),
        workflows.web_search("x"),
        workflows.draft_message("slack", "bob", "hi"),
        asyncio.run(workflows.run_claude("desk", "do it")),
        asyncio.run(messaging.send("slack", "bob", "hi")),
    ):
        assert result.startswith("refused: privacy mode"), result
    for call in (
        vision.capture_png,
        screen.screenshot,
        lambda: screen.ax_elements("Calculator"),
        lambda: screen.execute({"action": "click", "x": 1, "y": 1}, 1, 1),
    ):
        with pytest.raises(PermissionError):
            call()


KEY = Fernet.generate_key()


def mem(path, key=KEY):
    return memory.Memory(path, embed=lambda t: [1.0, 0.0], key=lambda: key)


def test_memory_is_encrypted_on_disk(tmp_path):
    p = tmp_path / "m.json"
    mem(p).add("patient code word is bluebird")
    assert b"bluebird" not in p.read_bytes()
    assert mem(p).items[0]["text"] == "patient code word is bluebird"
    if os.name == "posix":  # Windows does not have these permission bits
        assert oct(p.stat().st_mode & 0o777) == "0o600"


def test_old_plaintext_memory_is_migrated(tmp_path):
    p = tmp_path / "m.json"
    p.write_text(json.dumps([{"id": 1, "text": "likes bluebird", "kind": "fact", "vec": None}]))
    assert mem(p).items[0]["text"] == "likes bluebird"
    assert b"bluebird" not in p.read_bytes()


def test_wrong_key_never_overwrites(tmp_path):
    p = tmp_path / "m.json"
    mem(p).add("keep me")
    before = p.read_bytes()
    other = mem(p, Fernet.generate_key())
    assert other.items == []
    with pytest.raises(RuntimeError):
        other.add("new")
    assert p.read_bytes() == before


def test_no_key_means_nothing_is_written(tmp_path):
    def no_key():
        raise OSError("keychain unavailable")

    m = memory.Memory(tmp_path / "m.json", embed=lambda t: None, key=no_key)
    with pytest.raises(Exception):
        m.add("secret")
    assert not (tmp_path / "m.json").exists() and m.items == []


def test_voice_and_typed_commands():
    from companion.server.routing import intents

    for t, word in (
        ("privacy mode", None),
        ("privacy mode on", "on"),
        ("turn on privacy mode", "on"),
        ("turn off privacy mode", "off"),
        ("privacy mode off", "off"),
    ):
        m = intents.PRIVACY.match(t)
        assert m and (m.group(1) or m.group(2)) == word, t
    assert not intents.PRIVACY.match("what is privacy mode in a browser")


def test_turning_on_drops_pending_work_and_tools_refuse(monkeypatch):
    from companion.server import session
    from companion.server import tools as tool_registry

    sent = []

    class WS:
        async def send_text(self, t):
            sent.append(json.loads(t))

    async def go():
        s = session.Session(WS())
        s.history.append({"role": "tool", "content": "clipboard text"})
        s.screen_ok = True
        s.voice_session = True
        s.pending["1"] = {"kind": "send", "app": "slack", "to": "x", "text": "y"}
        await s.set_privacy(True)
        results = [await s.run_tool(n, {}) for n in [t.name for t in tool_registry.REGISTRY.values() if t.private]]
        return s, results

    s, results = asyncio.run(go())
    assert not s.history and not s.pending and not s.screen_ok and not s.voice_session
    assert all(r.startswith("refused: privacy mode") for r in results)
    assert {"type": "privacy", "on": True} in sent
