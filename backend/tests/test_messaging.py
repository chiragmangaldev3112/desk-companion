import asyncio
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import httpx

from companion.actions import messaging


def run(coro):
    return asyncio.run(coro)


def mock_transport(log, users=None):
    users = users or [
        {"id": "U1", "name": "alex", "real_name": "Alex Kim", "profile": {}},
        {"id": "U2", "name": "alexandra", "real_name": "Alexandra Rao", "profile": {}},
    ]

    def handler(req: httpx.Request):
        path = req.url.path.rsplit("/", 1)[-1]
        body = req.content.decode()
        log.append((str(req.url), body))
        if path == "users.lookupByEmail":
            return httpx.Response(200, json={"ok": True, "user": {"id": "U9"}})
        if path == "users.list":
            return httpx.Response(200, json={"ok": True, "members": users, "response_metadata": {"next_cursor": ""}})
        if path == "conversations.open":
            return httpx.Response(200, json={"ok": True, "channel": {"id": "D123"}})
        if path == "chat.postMessage":
            return httpx.Response(200, json={"ok": True})
        return httpx.Response(200, json={"ok": True})

    return httpx.MockTransport(handler)


def test_slack_dm_by_email_and_unique_name(monkeypatch):
    monkeypatch.setenv("SLACK_TOKEN", "xoxb-test")
    log = []

    async def go():
        async with httpx.AsyncClient(transport=mock_transport(log)) as c:
            a = await messaging.send("slack", "bob@example.com", "hi bob", c)
            b = await messaging.send("slack", "Alex Kim", "hello", c)
            return a, b

    a, b = run(go())
    assert a == "sent on Slack to bob@example.com" and b == "sent on Slack to Alex Kim"
    posts = [x for x in log if x[0].endswith("chat.postMessage")]
    assert len(posts) == 2 and "channel=D123" in posts[0][1] and "text=hi+bob" in posts[0][1]


def test_slack_ambiguous_name_does_not_send(monkeypatch):
    monkeypatch.setenv("SLACK_TOKEN", "xoxb-test")
    log = []

    async def go():
        async with httpx.AsyncClient(transport=mock_transport(log)) as c:
            return await messaging.send("slack", "Alex", "hello", c)

    r = run(go())
    assert "More than one match" in r and not any(x[0].endswith("chat.postMessage") for x in log)


def test_slack_without_token_or_ui(monkeypatch):
    monkeypatch.setattr(messaging, "slack_token", lambda: None)
    monkeypatch.setattr(messaging, "slack_ui_mode", lambda: None)
    assert "not set up" in run(messaging.send("slack", "x@y.com", "hi"))


def test_gchat_and_teams_webhooks(monkeypatch, tmp_path):
    monkeypatch.setattr(messaging.platform, "system", lambda: "Linux")  # never drive real apps from a test
    cfg = tmp_path / "m.json"
    cfg.write_text(
        json.dumps(
            {
                "gchat": {"spaces": {"Eng Team": "https://chat.example/hook1"}},
                "teams": {"channels": {"General": "https://teams.example/hook2"}, "ui_mode": "off"},
            }
        )
    )
    monkeypatch.setattr(messaging, "_CFG", cfg)
    log = []

    async def go():
        async with httpx.AsyncClient(transport=mock_transport(log)) as c:
            return (
                await messaging.send("google chat", "eng", "deploy done", c),
                await messaging.send("Teams", "general", "standup", c),
                await messaging.send("teams", "nobody", "x", c),
                await messaging.send("gchat", "zzz", "x", c),
            )

    g, t, tn, gn = run(go())
    assert "Eng Team" in g and "General" in t and "No Teams channel" in tn and "No Google Chat space" in gn
    gb = json.loads([x for x in log if "hook1" in x[0]][0][1])
    tb = json.loads([x for x in log if "hook2" in x[0]][0][1])
    assert gb == {"text": "deploy done"} and tb["attachments"][0]["content"]["body"][0]["text"] == "standup"
    assert len(log) == 2  # failed lookups sent nothing


def test_app_name_normalisation():
    assert [messaging.norm_app(x) for x in ("Slack", "MS Teams", "Google Chat", "gchat", "whatsapp")] == [
        "slack",
        "teams",
        "gchat",
        "gchat",
        None,
    ]


def test_teams_ui_modes(monkeypatch):
    import pyperclip

    calls, opened, clip = [], [], []
    monkeypatch.setattr(pyperclip, "copy", clip.append)
    monkeypatch.setattr(messaging.webbrowser, "open", opened.append)

    class R:
        returncode = 0
        stderr = ""

    monkeypatch.setattr(messaging.subprocess, "run", lambda *a, **k: (calls.append(a[0]), R())[1])

    async def nosleep(_):
        pass

    monkeypatch.setattr(messaging.asyncio, "sleep", nosleep)
    r1 = asyncio.run(messaging._teams_ui("bob@example.com", "hi", press_enter=False))  # email -> deep link, paste only
    assert opened[0].startswith("msteams://") and "NOT sent yet" in r1 and calls[0][2].count("key code 36") == 0
    r2 = asyncio.run(messaging._teams_ui("Alex Kim", "hi", press_enter=True))  # name -> search box, then send
    assert (
        calls[1][-1] == "Alex Kim" and "Microsoft Teams" in calls[1][2] and calls[1][2].count("key code 36") == 2 and "sent in Teams" in r2
    )
    assert clip == ["hi", "hi"]


def test_gchat_without_space_only_opens_and_copies(monkeypatch):
    import pyperclip

    monkeypatch.setattr(messaging.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(messaging, "load_cfg", lambda: {"gchat": {"spaces": {}}})
    opened, clip = [], []
    monkeypatch.setattr(messaging.webbrowser, "open", opened.append)
    monkeypatch.setattr(pyperclip, "copy", clip.append)

    class NoHttp:
        async def post(self, *a, **k):
            raise AssertionError("must not post")

    r = asyncio.run(messaging._webhook_gchat(NoHttp(), "Alex", "hello"))
    assert "NOT sent" in r and opened == ["https://chat.google.com/"] and clip == ["hello"]
