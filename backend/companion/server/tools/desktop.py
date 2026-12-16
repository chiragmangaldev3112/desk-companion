"""Apps, web pages, windows, clipboard, system status and looking at the screen."""

import asyncio
import json

from companion.actions import screen, system, workflows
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


@tool(
    ToolName.ANNOTATE_SCREEN,
    "Point at a control in the front window and show a short note beside it. Use when the user asks where something is or how to do something "
    "on screen. `target` is the control's visible name.",
    {"target": STRING, "note": STRING, "style": enum("highlight", "point")},
    ("target",),
    private="screen annotations",
)
async def annotate_screen(session, a: dict) -> str:
    if refuse := await asyncio.to_thread(screen.check_allowed):
        return f"refused: {refuse}"
    front, title = await asyncio.to_thread(screen.frontmost)
    if screen.needs_manual(title):
        return "refused: this looks like a sign-in or payment page"
    controls = await asyncio.to_thread(screen.ax_elements, front)
    found = screen.find_control(controls, a.get("target", ""))
    if not controls and screen.OS != "Darwin":
        return "pointing at a named control works on macOS only for now: this system does not give me the window's controls"
    if not found:
        return f"could not find a control named '{a.get('target', '')}' in {front}"
    item = {**screen.box(found), "note": str(a.get("note", ""))[:80], "style": a.get("style", "highlight")}
    await session.send(type=ServerMsg.ANNOTATE, items=[item])
    return f"pointed at the {found['role']} '{found['label']}' in {front}" if found["label"] else f"pointed at a {found['role']} in {front}"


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
