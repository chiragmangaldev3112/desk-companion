"""The state every part of a Session shares, and the methods the parts call on each other."""

import asyncio

from companion import config
from companion.interfaces import ComposeRequest, PendingApproval, Transport


class SessionBase:
    def __init__(self, ws: Transport):
        self.ws = ws
        self.persona = config.DEFAULT_PERSONA
        self.history: list[dict] = []
        self.task: asyncio.Task | None = None
        self.send_lock = asyncio.Lock()
        self.hint = ""  # one-turn extra instruction for the model
        self.lang: str | None = None  # None = follow the user's language
        self.awake_until = 0.0  # follow-ups need no wake word until this time
        self.pending: dict[str, PendingApproval] = {}  # approval id -> job
        self.compose: ComposeRequest | None = None  # a 'send message' request waiting for its text
        self.canned = ""  # a fixed reply (no model) for the next respond()
        self.screen_ok = False  # standing permission to drive the screen
        self.stop_flag = False
        self.cur_q: asyncio.Queue | None = None  # this reply's speech queue, so long tools can talk
        self.wake_busy = False  # one always-on clip at a time; others are dropped
        self.voice_session = False  # True after a spoken wake word
        self.closed = False  # the window has disconnected
        self.watch_task: asyncio.Task | None = None  # screen watch (opt-in)
        self.watch_note = ""  # the latest glance at the screen, kept in memory only
        self.watch_seen = 0.0

    async def send(self, **msg) -> None:
        raise NotImplementedError

    async def run_tool(self, name: str, a: dict) -> str:
        raise NotImplementedError

    async def speak_loop(self, q: asyncio.Queue) -> None:
        raise NotImplementedError

    async def respond(self, user_text: str) -> None:
        raise NotImplementedError

    def start(self, text: str, _internal: bool = False) -> None:
        raise NotImplementedError

    def cancel(self) -> None:
        raise NotImplementedError

    def stop_watch(self) -> None:
        raise NotImplementedError
