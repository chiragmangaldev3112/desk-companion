"""A connected window: what it says starts, cancels or answers work here."""

import asyncio
import json
import os
import re

from companion.constants import AgentState, ApprovalKind, ServerMsg
from companion.security import audit, privacy
from companion.server import state
from companion.server.routing import intents
from companion.server.session.approvals import ApprovalsMixin
from companion.server.session.replying import ReplyMixin
from companion.server.session.screen_task import ScreenTaskMixin
from companion.server.session.speaking import SpeakingMixin
from companion.server.session.watching import WatchMixin
from companion.server.shutdown import kill_everything
from companion.server.tools import ToolsMixin


class Session(ReplyMixin, ToolsMixin, ScreenTaskMixin, ApprovalsMixin, SpeakingMixin, WatchMixin):
    """One connected window."""

    async def send(self, **msg):
        async with self.send_lock:
            await self.ws.send_text(json.dumps(msg))

    async def set_privacy(self, on: bool):
        """Flip privacy mode. Turning it on also drops anything already in flight or remembered for this chat."""
        now = privacy.set_enabled(on)
        audit.record("privacy_mode", "on" if now else "off")
        for s in list(state.SESSIONS) or [self]:
            if now:
                s.cancel()
                s.pending.clear()
                s.history.clear()
                s.screen_ok = False
                s.stop_watch()
                s.compose = None
                s.voice_session = False
                s.awake_until = 0.0
                await s.send(type=ServerMsg.SCREEN_CONTROL, on=False)
                await s.send(type=ServerMsg.WATCH, on=False)
                await s.send(type=ServerMsg.STATE, state=AgentState.IDLE)
            await s.send(type=ServerMsg.PRIVACY, on=now)

    async def shutdown(self):
        """'kill yourself': stop what is running, say goodbye, stop Ollama, close the window, exit the backend."""
        self.stop_flag = True
        self.cancel()
        self.pending.clear()
        await self.announce("[neutral] Shutting everything down. Goodbye.")
        await asyncio.sleep(3.0)  # let the goodbye finish playing
        actions = await asyncio.to_thread(kill_everything)
        print("[shutdown]", "; ".join(actions), flush=True)
        await self.send(type=ServerMsg.QUIT)  # the window closes itself (which also stops the backend it started)
        asyncio.get_running_loop().call_later(1.5, os._exit, 0)  # and if this server was started on its own, it exits too

    def start(self, text: str, _internal: bool = False):
        if not _internal and (pm := intents.PRIVACY.match(text)):
            word = (pm.group(1) or pm.group(2) or "on").lower()
            asyncio.create_task(self.set_privacy(word in ("on", "enable")))
            return
        if not _internal and (wm := intents.WATCH.match(text)):
            asyncio.create_task(self.set_watch(not wm.group("off")))
            return
        if not _internal and intents.KILL.match(text):
            asyncio.create_task(self.shutdown())
            return
        if not _internal and self.compose:  # the user's next words are the message (or a cancel)
            c, self.compose = self.compose, None
            if intents.NO.match(text) or re.match(r"^\W*(?:cancel|never ?mind|forget it|stop)\b", text, re.I):
                self.canned = "Okay, I won't send anything."
            else:
                text = f"send a {c['app']} message to {c['to']} saying {text}"
        if not _internal and any(j.get("kind") == ApprovalKind.ASK and not j["fut"].done() for j in self.pending.values()):
            if intents.ALLSTEPS.match(text) and self.resolve_ask(
                True, "always" if "always" in text.lower() or "off" in text.lower() else "all"
            ):
                return
            if intents.YES.match(text) and self.resolve_ask(True):
                return
            if intents.NO.match(text) and self.resolve_ask(False):
                return
        if not _internal and self.pending:  # "yes, send it" / "cancel" by voice or text
            yn = True if intents.YES.match(text) else False if intents.NO.match(text) else None
            if yn is not None:
                self.cancel()
                self.task = asyncio.create_task(self.resolve(yn))
                return
        self.cancel()
        self.task = asyncio.create_task(self.respond(text))

    def cancel(self):
        if self.task and not self.task.done():
            self.task.cancel()
