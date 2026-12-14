"""Higher-level actions: VS Code projects, message drafts (never sent), and delegating to Claude Code."""

import asyncio
import json
import os
import platform
import re
import shutil
import subprocess
import webbrowser
from urllib.parse import quote

from companion.config import DATA_DIR, ROOT
from companion.security import privacy

OS = platform.system()
_PROJECTS = DATA_DIR / "projects.json"
CLAUDE_TIMEOUT = int(os.environ.get("CLAUDE_TIMEOUT", "240"))


def load_projects() -> dict[str, str]:
    """Allowlist of named projects. Seeded with sibling folders of this repo; edit data/projects.json to change."""
    if _PROJECTS.exists():
        return json.loads(_PROJECTS.read_text())
    root = ROOT.parent
    seed = {p.name.lower(): str(p) for p in sorted(root.iterdir()) if p.is_dir() and not p.name.startswith(".")}
    _PROJECTS.write_text(json.dumps(seed, indent=2))
    return seed


def resolve_project(name: str) -> tuple[str, str] | None:
    """Fuzzy-match a spoken project name against the allowlist only."""

    def norm(s):
        return re.sub(r"[^a-z0-9]", "", s.lower())

    n = norm(name)
    projects = load_projects()
    if not n:
        return None
    for k, v in projects.items():
        if norm(k) == n:
            return k, v
    hits = [(k, v) for k, v in projects.items() if n in norm(k) or norm(k) in n]
    return hits[0] if len(hits) == 1 else None


def no_match(name: str) -> str:
    return f"no project matching '{name}'. Known projects: {', '.join(load_projects())}"


def open_project(name: str) -> str:
    m = resolve_project(name)
    if not m:
        return no_match(name)
    key, path = m
    try:
        if OS == "Darwin":
            r = subprocess.run(["open", "-a", "Visual Studio Code", path], capture_output=True, text=True, timeout=15)
            return f"opened {key} in VS Code" if r.returncode == 0 else f"could not open VS Code: {r.stderr.strip()}"
        code = shutil.which("code")
        if not code:
            return "VS Code command 'code' not found on PATH"
        subprocess.Popen([code, path])
        return f"opened {key} in VS Code"
    except Exception as e:
        return f"error: {e}"


@privacy.guarded("messaging")
def draft_message(app: str, to: str, text: str) -> str:
    """Copy the draft to the clipboard and open the chat app. NEVER sends: the user pastes and presses Enter."""
    import pyperclip

    app = app.lower().strip()
    if app not in ("teams", "slack") or not text.strip():
        return "refused: app must be teams or slack and the message cannot be empty"
    pyperclip.copy(text.strip())
    to = to.strip()
    try:
        if app == "teams":
            if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to):
                webbrowser.open(f"msteams://teams.microsoft.com/l/chat/0/0?users={quote(to)}")
                where = f"a chat with {to}"
            else:
                _open_native("Microsoft Teams")
                where = "Teams (open the chat with " + (to or "the person") + " yourself; I only know people by email)"
        else:
            _open_native("Slack")
            where = "Slack (open the conversation with " + (to or "the person") + " yourself)"
    except Exception as e:
        return f"draft copied to clipboard but opening {app} failed: {e}"
    return f"draft copied to the clipboard and {where} is open. NOT sent: paste with Cmd/Ctrl+V and press Enter to send."


def _open_native(app_name: str):
    if OS == "Darwin":
        subprocess.run(["open", "-a", app_name], check=True, timeout=15, capture_output=True)
    elif OS == "Windows":
        subprocess.Popen(["cmd", "/c", "start", "", app_name.split()[-1].lower() + ":"])
    else:
        raise RuntimeError("unsupported OS")


@privacy.guarded("asking Claude")
async def run_claude(project: str, task: str, allow_edits: bool = False) -> str:
    """Run Claude Code headless in an allowlisted project. Read-only (plan mode) unless edits were approved."""
    m = resolve_project(project)
    if not m:
        return no_match(project)
    key, path = m
    exe = shutil.which("claude")
    if not exe:
        return "claude CLI not found on PATH"
    mode = "acceptEdits" if allow_edits else "plan"
    proc = await asyncio.create_subprocess_exec(
        exe,
        "-p",
        "--permission-mode",
        mode,
        "--output-format",
        "text",
        cwd=path,
        stdin=asyncio.subprocess.PIPE,  # the task goes on stdin so it can never be read as a flag
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(proc.communicate(task.encode()), CLAUDE_TIMEOUT)
    except TimeoutError:
        proc.kill()
        return f"claude timed out after {CLAUDE_TIMEOUT}s"
    text = out.decode(errors="replace").strip()
    if proc.returncode != 0:
        return f"claude failed ({proc.returncode}): {(err.decode(errors='replace') or text)[:400]}"
    return text[:3000] or "(claude returned nothing)"


def _host(u: str) -> str:
    from urllib.parse import urlparse

    return urlparse(u).netloc.replace("www.", "")


_NEWSY = re.compile(r"\b(news|latest|today|recent|breaking|headline|score|update)s?\b", re.I)


@privacy.guarded("web search")
def web_search(query: str, n: int = 5) -> str:
    """Web search with backend fallbacks (single backends fail often). Only the query text leaves the machine."""
    query = query.strip()
    if not query:
        return "refused: empty query"
    try:
        from ddgs import DDGS
    except Exception as e:
        return f"search unavailable: {e}"
    plan = [("text", b) for b in ("yahoo", "bing", "google", "brave")]
    if _NEWSY.search(query):
        plan = [("news", b) for b in ("bing", "brave", "google", "yahoo")] + plan
    last = "no results"
    for kind, backend in plan:
        try:
            rows = getattr(DDGS(timeout=5), kind)(query, max_results=n, backend=backend)
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            continue
        if rows:
            return "\n".join(
                f"{i + 1}. {r.get('title', '')} - {(r.get('body') or '')[:200]} (source: {r.get('source') or _host(r.get('href') or r.get('url') or '')}{', ' + r['date'][:10] if r.get('date') else ''})"
                for i, r in enumerate(rows)
            )
    return f"search failed on all backends ({last})"
