"""Memory, focus timer, reminders, calendar and meeting alerts."""

import asyncio
import json
from datetime import datetime

from companion.actions import assistant
from companion.constants import ToolName
from companion.server import state
from companion.server.tools.registry import STRING, enum, tool


@tool(ToolName.REMEMBER, "Store a durable fact or preference about the user.", {"text": STRING}, ("text",))
async def remember(session, a: dict) -> str:
    await asyncio.to_thread(state.memory.add, a.get("text", ""))
    return "saved"


@tool(ToolName.RECALL, "Search long-term memory.", {"query": STRING}, ("query",))
async def recall(session, a: dict) -> str:
    return json.dumps(await asyncio.to_thread(state.memory.search, a.get("query", "")))


@tool(ToolName.POMODORO, "Start or stop a focus timer.", {"action": enum("start", "stop"), "minutes": {"type": "number"}}, ("action",))
async def pomodoro(session, a: dict) -> str:
    return state.pomo.start(a.get("minutes", 25)) if a.get("action") == "start" else state.pomo.stop()


@tool(
    ToolName.ADD_REMINDER,
    "Save a reminder to the Reminders app. 'when' is local time 'YYYY-MM-DD HH:MM' (optional).",
    {"title": STRING, "when": STRING, "notes": STRING},
    ("title",),
    private="reminders",
)
async def add_reminder(session, a: dict) -> str:
    when, title = None, a.get("title", "")
    if a.get("when"):
        try:
            when = datetime.fromisoformat(a["when"].replace("T", " "))
        except ValueError:
            when, title = assistant.parse_when(a["when"] + " " + title)[0], title
    if when is None:
        when, stripped = assistant.parse_when(title)
        title = stripped or title
    return await assistant.add_reminder(title, when, a.get("notes", ""))


@tool(ToolName.LIST_REMINDERS, "List the user's open reminders.", private="reminders")
async def list_reminders(session, a: dict) -> str:
    return await assistant.list_reminders()


@tool(ToolName.CALENDAR, "Read the calendar: meetings and calls.", {"which": enum("today", "tomorrow", "next")}, private="the calendar")
async def calendar(session, a: dict) -> str:
    which = a.get("which", "today")
    return await assistant.calendar_text(which if which in ("today", "tomorrow", "next") else "today")


@tool(
    ToolName.MEETING_ALERTS,
    "Turn spoken heads-up alerts before meetings and calls on or off.",
    {"on": {"type": "boolean"}},
    ("on",),
    private="meeting alerts",
)
async def meeting_alerts(session, a: dict) -> str:
    on = bool(a.get("on", True))
    assistant.save_settings(meeting_alerts=on)
    return "meeting alerts are on: I will tell you shortly before meetings and calls" if on else "meeting alerts are off"
