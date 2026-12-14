"""Apps, web pages, windows, clipboard, system status and looking at the screen."""

import asyncio
import json

from companion.actions import system, workflows
from companion.ai import vision
from companion.constants import AgentState, ServerMsg, ToolName
from companion.server.tools.registry import STRING, enum, tool


@tool(ToolName.OPEN_APP, "Launch a desktop application by name.", {"name": STRING}, ("name",))
async def open_app(session, a: dict) -> str:
    return await asyncio.to_thread(system.open_app, a.get("name", ""))


@tool(ToolName.OPEN_URL, "Open an http(s) URL in the default browser.", {"url": STRING}, ("url",), private="opening web pages")
async def open_url(session, a: dict) -> str:
    return system.open_url(a.get("url", ""))


@tool(ToolName.READ_CLIPBOARD, "Read the text currently on the clipboard.", private="reading the clipboard")
async def read_clipboard(session, a: dict) -> str:
    return await asyncio.to_thread(system.read_clipboard)


@tool(ToolName.SYSTEM_STATS, "Get live CPU, RAM and battery status.")
async def system_stats(session, a: dict) -> str:
    return json.dumps(system.system_stats())


@tool(
    ToolName.LOOK_AT_SCREEN,
    "Capture the screen and describe it (code, terminal, UI). Pass the user's specific question if any.",
    {"question": STRING},
    private="looking at the screen",
)
async def look_at_screen(session, a: dict) -> str:
    await session.send(type=ServerMsg.STATE, state=AgentState.LOOKING)
    answer = "".join([chunk async for chunk in vision.describe(a.get("question", ""))])
    return answer.strip() or "(nothing visible)"


@tool(ToolName.WINDOW_CONTROL, "Basic window action.", {"action": enum("minimize", "show_desktop", "next_app")}, ("action",))
async def window_control(session, a: dict) -> str:
    return await asyncio.to_thread(system.window_control, a.get("action", ""))


@tool(ToolName.OPEN_PROJECT, "Open a known project folder in VS Code.", {"name": STRING}, ("name",))
async def open_project(session, a: dict) -> str:
    return await asyncio.to_thread(workflows.open_project, a.get("name", ""))


@tool(
    ToolName.SCREEN_TASK,
    "Do something on the user's screen: look at it, then click/type/scroll step by step. Use for GUI tasks no other tool covers.",
    {"task": STRING},
    ("task",),
    private="screen control",
)
async def screen_task(session, a: dict) -> str:
    return await session.screen_task(a.get("task", ""))
