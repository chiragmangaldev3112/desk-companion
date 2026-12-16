"""Screen watch: opt-in, glances at the screen every few seconds and keeps a one-line note of what it sees.

The note lives in memory only, is skipped for blocked apps and sign-in/payment pages, and the watch stops by itself.
"""

import asyncio
import time

from companion.actions import screen
from companion.ai import vision
from companion.constants import WATCH_IMAGE_SIDE, WATCH_INTERVAL_SECONDS, WATCH_MAX_SECONDS, ServerMsg
from companion.security import audit, privacy
from companion.server.base import SessionBase

GLANCE_PROMPT = (
    "In two short sentences say which app is in front and what the user seems to be doing. "
    "Do not repeat passwords, keys, tokens or personal details that are visible."
)


class WatchMixin(SessionBase):
    async def set_watch(self, on: bool) -> None:
        """Turn the watch on or off and tell the window."""
        if self.closed:
            return
        if on and (no := privacy.refusal("screen watch")):
            await self.send(type=ServerMsg.ERROR, message=no.removeprefix("refused: ").capitalize())
            on = False
        was_on = self.watch_task is not None
        self.stop_watch()
        if on:
            self.watch_task = asyncio.create_task(self._watch_loop())
        if on != was_on:
            audit.record("screen_watch", "on" if on else "off")
        await self.send(type=ServerMsg.WATCH, on=on)

    def stop_watch(self) -> None:
        if self.watch_task and not self.watch_task.done():
            self.watch_task.cancel()
        self.watch_task, self.watch_note = None, ""

    async def _watch_loop(self) -> None:
        deadline = time.time() + WATCH_MAX_SECONDS
        last = b""
        try:
            while time.time() < deadline and not privacy.enabled():
                await asyncio.sleep(WATCH_INTERVAL_SECONDS)
                if self.task and not self.task.done():
                    continue  # busy with a request: do not compete for the model
                try:
                    last = await self._glance(last)
                except PermissionError:
                    break
                except Exception as e:  # one bad glance must not end the watch
                    print(f"[watch] glance failed ({type(e).__name__})", flush=True)
        except asyncio.CancelledError:
            return
        self.watch_task, self.watch_note = None, ""
        await self.send(type=ServerMsg.WATCH, on=False)

    async def _glance(self, last: bytes) -> bytes:
        """Look once. Returns the picture to compare the next one with."""
        _app, title = await asyncio.to_thread(screen.frontmost)
        if await asyncio.to_thread(screen.check_allowed) or screen.needs_manual(title):
            self.watch_note = ""  # never read these windows
            return b""
        png = await asyncio.to_thread(vision.capture_png, WATCH_IMAGE_SIDE)
        if last and not screen.screens_differ(last, png):
            return last  # nothing changed: no model call
        self.watch_note = "".join([chunk async for chunk in vision.describe(GLANCE_PROMPT, png)]).strip()
        self.watch_seen = time.time()
        return png
