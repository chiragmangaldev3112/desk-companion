"""What every chat provider offers."""

from collections.abc import AsyncIterator
from typing import Protocol

Event = tuple[str, object]  # ("text", str) or ("tool_calls", [{"function": {"name": ..., "arguments": {...}}}])


class ChatProvider(Protocol):
    name: str
    model: str
    local: bool  # True when nothing leaves this machine
    tools: bool  # False when the provider cannot call tools

    def stream(self, messages: list[dict], tools: list[dict] | None) -> AsyncIterator[Event]: ...
