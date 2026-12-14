import asyncio
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from companion.actions import workflows


def test_project_resolution_is_allowlist_only(monkeypatch):
    monkeypatch.setattr(workflows, "load_projects", lambda: {"mobile-app": "/p/mobile", "desk-companion": "/p/desk"})
    assert workflows.resolve_project("Mobile App")[0] == "mobile-app"
    assert workflows.resolve_project("desk")[0] == "desk-companion"
    assert workflows.resolve_project("/etc") is None
    assert workflows.resolve_project("../../etc/passwd") is None
    assert workflows.resolve_project("") is None


def test_draft_never_sends_and_validates(monkeypatch):
    import pyperclip

    clip = []
    monkeypatch.setattr(pyperclip, "copy", clip.append)
    monkeypatch.setattr(workflows, "_open_native", lambda n: None)
    opened = []
    monkeypatch.setattr(workflows.webbrowser, "open", opened.append)
    assert workflows.draft_message("whatsapp", "x", "hi").startswith("refused")
    assert workflows.draft_message("slack", "x", "  ").startswith("refused")
    r = workflows.draft_message("teams", "bob@example.com", "Running late")
    assert "NOT sent" in r and clip == ["Running late"] and opened[0].startswith("msteams://") and "bob%40example.com" in opened[0]
    assert "NOT sent" in workflows.draft_message("slack", "Bob", "hello")


def test_run_claude_rejects_unknown_project(monkeypatch):
    monkeypatch.setattr(workflows, "load_projects", lambda: {"a": "/tmp"})
    assert "no project matching" in asyncio.run(workflows.run_claude("zzz", "do it"))
