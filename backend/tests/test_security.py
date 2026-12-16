import asyncio
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pytest

from companion import config
from companion.actions import assistant, screen, workflows
from companion.actions import system as tools
from companion.security import audit, auth, privacy


@pytest.fixture(autouse=True)
def tmp_files(monkeypatch, tmp_path):
    monkeypatch.setattr(auth, "_FILE", tmp_path / "ws_token")
    monkeypatch.setattr(audit, "_FILE", tmp_path / "audit.log")


HOST = f"127.0.0.1:{config.PORT}"


def test_only_our_window_gets_in():
    t = auth.token()
    assert len(t) >= 32 and auth.token() == t
    if os.name == "posix":  # Windows does not have these permission bits
        assert oct(auth._FILE.stat().st_mode & 0o777) == "0o600"
    assert auth.allowed({"host": HOST, "origin": "file://"}, t)
    assert auth.allowed({"host": HOST}, t)
    assert not auth.allowed({"host": HOST, "origin": "https://evil.example"}, t)  # a web page
    assert not auth.allowed({"host": HOST, "origin": "null"}, t)  # sandboxed frame
    assert not auth.allowed({"host": "evil.example", "origin": "file://"}, t)  # DNS rebinding
    assert not auth.allowed({"host": HOST}, None) and not auth.allowed({"host": HOST}, "wrong")


def test_server_refuses_connections_without_token():
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    from companion.server import app as server_app

    c = TestClient(server_app.app, base_url=f"http://{HOST}")
    for url, headers in (("/ws", {}), ("/ws?token=wrong", {}), (f"/ws?token={auth.token()}", {"origin": "https://evil.example"})):
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect(url, headers={"host": HOST, **headers}) as ws:
                ws.receive_text()
    assert c.get("/docs").status_code == 404 and c.get("/openapi.json").status_code == 404
    assert c.get("/health").json() == {"ok": True}


def test_audit_log_detects_tampering_and_holds_no_content():
    audit.record("web_search")
    audit.record("send", "denied")
    audit.record("screen_task", "refused")
    assert audit.verify() and len(audit._FILE.read_text().splitlines()) == 3
    lines = audit._FILE.read_text().splitlines()
    audit._FILE.write_text("\n".join([lines[0], lines[2]]) + "\n")
    assert not audit.verify()


def test_claude_task_cannot_become_a_command_flag(monkeypatch):
    seen = {}

    class P:
        returncode = 0

        async def communicate(self, data=None):
            seen["stdin"] = data
            return b"ok", b""

    async def fake(*argv, **kw):
        seen["argv"] = argv
        return P()

    monkeypatch.setattr(workflows, "resolve_project", lambda n: ("p", "/tmp"))
    monkeypatch.setattr(workflows.shutil, "which", lambda n: "/usr/bin/claude")
    monkeypatch.setattr(workflows.asyncio, "create_subprocess_exec", fake)
    evil = "--dangerously-skip-permissions"
    assert asyncio.run(workflows.run_claude("p", evil)) == "ok"
    assert evil not in seen["argv"] and seen["stdin"] == evil.encode()


def test_apps_that_can_run_commands_are_off_limits():
    assert {"visual studio code", "code", "cursor", "script editor", "automator", "shortcuts", "terminal"} <= screen.BLOCKED_APPS


def test_app_names_with_shell_characters_are_refused():
    for name in ("calc%ComSpec%", 'x" & del', "a^b"):
        assert tools.open_app(name).startswith("refused")


def test_privacy_mode_also_covers_calendar_and_reminders():
    privacy.set_enabled(True)
    for result in (
        asyncio.run(assistant.list_reminders()),
        asyncio.run(assistant.add_reminder("x")),
        asyncio.run(assistant.calendar_text("today")),
    ):
        assert result.startswith("refused: privacy mode")
    with pytest.raises(PermissionError):
        asyncio.run(assistant.events_between(*assistant.day_bounds()))


def test_secret_exists_even_after_a_connection_without_one():
    """The window reads the file the server writes, so a first attempt with no token must still create it."""
    assert not auth._FILE.exists()
    assert not auth.allowed({"host": HOST}, "")
    assert auth._FILE.exists()
