"""Tools that send something off this computer: web search, messages and Claude Code."""

import asyncio

from companion.actions import messaging, workflows
from companion.constants import AgentState, ApprovalKind, ServerMsg, ToolName
from companion.server.tools.registry import STRING, enum, tool

_APP_NAMES = {"slack": "Slack", "teams": "Teams", "gchat": "Google Chat"}


@tool(
    ToolName.WEB_SEARCH,
    "Search the internet for current or factual information you do not know. Use for news, prices, docs, 'search globally'.",
    {"query": STRING},
    ("query",),
    private="web search",
)
async def web_search(session, a: dict) -> str:
    return await asyncio.to_thread(workflows.web_search, a.get("query", ""))


@tool(
    ToolName.DRAFT_MESSAGE,
    "Draft a Teams or Slack message: opens the app and puts the text on the clipboard. Never sends.",
    {
        "app": enum("teams", "slack"),
        "to": {"type": "string", "description": "person name or email"},
        "text": {"type": "string", "description": "the full message to draft"},
    },
    ("app", "to", "text"),
    private="messaging",
)
async def draft_message(session, a: dict) -> str:
    return await asyncio.to_thread(workflows.draft_message, a.get("app", ""), a.get("to", ""), a.get("text", ""))


@tool(
    ToolName.SEND_MESSAGE,
    "Send a message on slack, teams or google chat. The user is asked to confirm before it is sent.",
    {
        "app": enum("slack", "teams", "google chat"),
        "to": {"type": "string", "description": "person (name or email) or channel/space"},
        "text": {"type": "string", "description": "the exact message to send"},
    },
    ("app", "to", "text"),
    private="messaging",
)
async def send_message(session, a: dict) -> str:
    app, to, text = messaging.norm_app(a.get("app", "")), a.get("to", "").strip(), a.get("text", "").strip()
    if not app or not to or not text:
        return "refused: need an app (slack, teams or google chat), a recipient and the message text"
    await session.request_approval(
        {"kind": ApprovalKind.SEND, "app": app, "to": to, "text": text},
        title=f"Send on {_APP_NAMES[app]} to {to}?",
        body=text,
        yes="Send",
    )
    return "NOT sent yet: waiting for the user to confirm. Read the message back in one short sentence and ask them to say yes or cancel."


@tool(
    ToolName.ASK_CLAUDE,
    "Delegate a coding task to Claude Code inside a known project. Read-only unless edits=true (which needs user approval).",
    {"project": STRING, "task": STRING, "edits": {"type": "boolean"}},
    ("project", "task"),
    private="asking Claude",
)
async def ask_claude(session, a: dict) -> str:
    project, task = a.get("project", ""), a.get("task", "")
    if not workflows.resolve_project(project):
        return workflows.no_match(project)
    if a.get("edits"):  # edits never run without an explicit click
        await session.request_approval(
            {"kind": ApprovalKind.EDIT, "project": project, "task": task},
            title=f'Claude Code wants to EDIT files in "{project}"',
            body=task,
            yes="Approve edits",
        )
        return "waiting for the user to approve or deny this edit task; do not retry, just tell them it needs their approval"
    await session.send(type=ServerMsg.STATE, state=AgentState.LOOKING)
    return await workflows.run_claude(project, task, allow_edits=False)
