"""The shapes the server code relies on."""

from typing import Any, NotRequired, Protocol, TypedDict


class Transport(Protocol):
    """What a Session needs from a connection (a FastAPI WebSocket, or a fake in tests)."""

    async def send_text(self, data: str) -> None: ...


class PendingApproval(TypedDict):
    """Something waiting for the user's yes or no. `kind` is "send", "edit" or "ask"."""

    kind: str
    t: NotRequired[float]
    app: NotRequired[str]
    to: NotRequired[str]
    text: NotRequired[str]
    project: NotRequired[str]
    task: NotRequired[str]
    fut: NotRequired[Any]  # asyncio.Future, for "ask" cards
    values: NotRequired[list[str]]


class ComposeRequest(TypedDict):
    """A message request still waiting for its text."""

    app: str
    to: str
