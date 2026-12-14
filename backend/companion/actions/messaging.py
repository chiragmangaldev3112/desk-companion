"""Sending messages on Slack, Google Chat and Microsoft Teams. Always called AFTER the user approved the exact text + recipient.

Credentials never live in code. Setup (see README):
  Slack        env SLACK_TOKEN  (xoxb- bot token with chat:write, im:write, users:read, users:read.email, or an xoxp- user token)
  Google Chat  data/messaging.json -> {"gchat": {"spaces": {"team": "<incoming webhook URL>"}}}
  Teams        data/messaging.json -> {"teams": {"channels": {"team": "<workflow/webhook URL>"}, "ui_send": false}}
"""

import asyncio
import json
import os
import platform
import re
import subprocess
import webbrowser
from urllib.parse import quote

import httpx

from companion.config import DATA_DIR
from companion.security import privacy

_CFG = DATA_DIR / "messaging.json"
APPS = {
    "slack": "slack",
    "teams": "teams",
    "microsoft teams": "teams",
    "ms teams": "teams",
    "msteams": "teams",
    "google chat": "gchat",
    "gchat": "gchat",
    "chat": "gchat",
    "hangouts": "gchat",
    "google": "gchat",
}


def norm_app(a: str) -> str | None:
    return APPS.get(re.sub(r"\s+", " ", a.lower().strip()))


def load_cfg() -> dict:
    if not _CFG.exists():
        _CFG.write_text(
            json.dumps({"gchat": {"spaces": {}}, "teams": {"channels": {}, "ui_mode": "paste"}, "slack": {"channels": {}}}, indent=2)
        )
    return json.loads(_CFG.read_text())


def _pick(name: str, options: dict) -> tuple[str, str] | None:
    n = re.sub(r"[^a-z0-9]", "", name.lower().lstrip("#"))
    if not n:
        return None
    for k, v in options.items():
        if re.sub(r"[^a-z0-9]", "", k.lower()) == n:
            return k, v
    hits = [(k, v) for k, v in options.items() if n in re.sub(r"[^a-z0-9]", "", k.lower())]
    return hits[0] if len(hits) == 1 else None


KEYCHAIN_SERVICE = "desk-companion-slack"


def slack_token() -> str | None:
    """Token from the SLACK_TOKEN env var, else the macOS Keychain entry the user stored with scripts/set-slack-token.sh."""
    t = os.environ.get("SLACK_TOKEN")
    if t:
        return t
    if platform.system() == "Darwin":
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"], capture_output=True, text=True, timeout=5)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return None


def slack_ui_mode() -> str | None:
    """'paste' (default on macOS): open the chat and paste, user presses Enter.  'send': also presses Enter.  'off': disabled."""
    m = load_cfg().get("slack", {}).get("ui_mode", "paste")
    return m if m in ("paste", "send") and platform.system() == "Darwin" else None


def configured(app: str) -> bool:
    c = load_cfg()
    if app == "slack":
        return bool(slack_token()) or bool(slack_ui_mode())
    if app == "gchat":
        return bool(c.get("gchat", {}).get("spaces")) or platform.system() == "Darwin"  # else: opens Google Chat + clipboard
    if app == "teams":
        return bool(c.get("teams", {}).get("channels")) or bool(_teams_mode())
    return False


async def send(app: str, to: str, text: str, client: httpx.AsyncClient | None = None) -> str:
    if no := privacy.refusal("messaging"):
        return no
    app = norm_app(app) or app
    text = text.strip()
    if not text:
        return "refused: empty message"
    own = client is None
    client = client or httpx.AsyncClient(timeout=20)
    try:
        if app == "slack":
            return await _slack(client, to, text)
        if app == "gchat":
            return await _webhook_gchat(client, to, text)
        if app == "teams":
            return await _teams(client, to, text)
        return f"unsupported app '{app}' (use slack, teams or google chat)"
    except httpx.HTTPError as e:
        return f"send failed: {type(e).__name__}: {e}"
    finally:
        if own:
            await client.aclose()


# ---------------- Slack ----------------
async def _slack(c: httpx.AsyncClient, to: str, text: str) -> str:
    token = await asyncio.to_thread(slack_token)
    if not token:
        mode = slack_ui_mode()
        if mode:
            return await _slack_ui(to, text, press_enter=(mode == "send"))
        return "Slack is not set up: store a token with scripts/set-slack-token.sh or enable ui_mode (see README)."
    base = os.environ.get("SLACK_API_BASE", "https://slack.com/api")
    h = {"Authorization": f"Bearer {token}"}

    async def call(method, **kw):
        r = await c.post(f"{base}/{method}", headers=h, data=kw)
        return r.json()

    to = to.strip()
    chan = None
    if to.startswith("#"):
        chan = to
    else:
        uid = None
        if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to):
            r = await call("users.lookupByEmail", email=to)
            if not r.get("ok"):
                return f"Slack could not find {to}: {r.get('error')}"
            uid = r["user"]["id"]
        else:
            cursor, matches = "", []
            for _ in range(10):
                r = await call("users.list", limit=200, cursor=cursor)
                if not r.get("ok"):
                    return f"Slack user lookup failed: {r.get('error')}"
                for u in r["members"]:
                    if u.get("deleted") or u.get("is_bot"):
                        continue
                    names = " ".join([u.get("real_name", ""), u.get("name", ""), u.get("profile", {}).get("display_name", "")]).lower()
                    if all(p in names for p in to.lower().split()):
                        matches.append(u)
                cursor = r.get("response_metadata", {}).get("next_cursor", "")
                if not cursor:
                    break
            if not matches:
                return f"Slack has nobody matching '{to}'."
            if len(matches) > 1:
                return (
                    "More than one match: "
                    + ", ".join(m.get("real_name") or m["name"] for m in matches[:5])
                    + ". Say the full name or email."
                )
            uid = matches[0]["id"]
        r = await call("conversations.open", users=uid)
        if not r.get("ok"):
            return f"Slack could not open a DM: {r.get('error')}"
        chan = r["channel"]["id"]
    r = await call("chat.postMessage", channel=chan, text=text)
    return f"sent on Slack to {to}" if r.get("ok") else f"Slack refused the message: {r.get('error')}"


# ---------------- Google Chat (incoming webhook per space) ----------------
async def _webhook_gchat(c: httpx.AsyncClient, to: str, text: str) -> str:
    spaces = load_cfg().get("gchat", {}).get("spaces", {})
    m = _pick(to, spaces) if spaces else None
    if m:
        r = await c.post(m[1], json={"text": text})
        return f"sent in Google Chat space '{m[0]}'" if r.status_code < 300 else f"Google Chat refused: HTTP {r.status_code}"
    if platform.system() == "Darwin":
        import pyperclip

        pyperclip.copy(text)
        webbrowser.open("https://chat.google.com/")
        return (
            f"opened Google Chat and copied the message. NOT sent: open the chat with '{to}', paste with Cmd+V and press Enter. "
            "(To send to a space automatically, add its webhook to data/messaging.json.)"
        )
    return f"No Google Chat space matching '{to}'" + (f" (known: {', '.join(spaces)})" if spaces else "") + "."


# ---------------- Teams ----------------
def _card(text: str) -> dict:
    return {
        "type": "message",
        "attachments": [
            {
                "contentType": "application/vnd.microsoft.card.adaptive",
                "contentUrl": None,
                "content": {
                    "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                    "type": "AdaptiveCard",
                    "version": "1.4",
                    "body": [{"type": "TextBlock", "text": text, "wrap": True}],
                },
            }
        ],
    }


def _teams_mode() -> str | None:
    cfg = load_cfg().get("teams", {})
    m = cfg.get("ui_mode") or ("send" if cfg.get("ui_send") else "paste")
    return m if m in ("paste", "send") and platform.system() == "Darwin" else None


async def _teams(c: httpx.AsyncClient, to: str, text: str) -> str:
    cfg = load_cfg().get("teams", {})
    chans = cfg.get("channels", {})
    m = _pick(to, chans) if chans else None
    if m:
        r = await c.post(m[1], json=_card(text))
        return f"sent in Teams channel '{m[0]}'" if r.status_code < 300 else f"Teams refused: HTTP {r.status_code}"
    mode = _teams_mode()
    if mode:
        return await _teams_ui(to.strip(), text, press_enter=(mode == "send"))
    return f"No Teams channel matching '{to}'" + (f" (known: {', '.join(chans)})" if chans else "") + "."


async def _teams_ui(to: str, text: str, press_enter: bool) -> str:
    """No-token path. An email opens that person's chat directly; a name goes through Teams' search box (best effort).
    In 'paste' mode the final Enter is left to the user. Needs macOS Accessibility permission."""
    import pyperclip

    to = to.strip()
    if not to or len(to) > 80 or any(ord(c) < 32 for c in to):
        return "refused: invalid recipient"
    pyperclip.copy(text)
    is_email = bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to))
    enter = "    delay 0.5\n    key code 36\n" if press_enter else ""
    if is_email:
        webbrowser.open(f"msteams://teams.microsoft.com/l/chat/0/0?users={quote(to)}")
        await asyncio.sleep(3.5)
        script = 'on run argv\n  tell application "System Events"\n    keystroke "v" using command down\n' + enter + "  end tell\nend run\n"
    else:
        script = (
            'on run argv\n  tell application "Microsoft Teams" to activate\n  delay 1.2\n  tell application "System Events"\n'
            '    keystroke "e" using command down\n    delay 0.7\n    keystroke (item 1 of argv)\n    delay 1.6\n    key code 36\n    delay 1.6\n'
            '    keystroke "v" using command down\n' + enter + "  end tell\nend run\n"
        )
    r = await asyncio.to_thread(subprocess.run, ["osascript", "-e", script, to], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return (
            "could not drive Teams (allow Accessibility for this app in System Settings → Privacy & Security): "
            + r.stderr.strip()[:140]
            + ". The message is on your clipboard."
        )
    return (
        f"sent in Teams to {to} (UI automation)"
        if press_enter
        else f"opened Teams for '{to}' and pasted the message. NOT sent yet: check the recipient, then press Enter yourself."
    )


async def _slack_ui(to: str, text: str, press_enter: bool) -> str:
    """No-token path: Slack's own quick switcher (Cmd+K) finds the person/channel, then the message is pasted.
    In 'paste' mode the final Enter is left to the user, so a wrong match can never send by itself.
    Needs macOS Accessibility permission for the app running Atlas."""
    import pyperclip

    to = to.strip().lstrip("#@")
    if not to or len(to) > 80 or any(ord(c) < 32 for c in to):
        return "refused: invalid recipient"
    pyperclip.copy(text)
    script = (
        "on run argv\n"
        '  tell application "Slack" to activate\n'
        "  delay 0.9\n"
        '  tell application "System Events"\n'
        '    keystroke "k" using command down\n'
        "    delay 0.6\n"
        "    keystroke (item 1 of argv)\n"
        "    delay 1.3\n"
        "    key code 36\n"
        "    delay 1.0\n"
        '    keystroke "v" using command down\n' + ("    delay 0.5\n    key code 36\n" if press_enter else "") + "  end tell\n"
        "end run\n"
    )
    r = await asyncio.to_thread(subprocess.run, ["osascript", "-e", script, to], capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return (
            "could not drive Slack (allow Accessibility for this app in System Settings → Privacy & Security): "
            + r.stderr.strip()[:160]
            + ". The message is on your clipboard; paste it yourself."
        )
    return (
        f"sent in Slack to {to} (UI automation)"
        if press_enter
        else f"opened Slack's conversation for '{to}' and pasted the message. NOT sent yet: check the recipient, then press Enter yourself."
    )
