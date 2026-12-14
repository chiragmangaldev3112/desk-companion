"""Every tool is declared once: what the model is told about it and the code that runs it."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from companion.constants import ToolName

Handler = Callable[[Any, dict], Awaitable[str]]  # (session, arguments) -> what happened


@dataclass(frozen=True)
class Tool:
    name: ToolName
    description: str
    run: Handler
    params: dict = field(default_factory=dict)
    required: tuple[str, ...] = ()
    private: str | None = None  # set = switched off by privacy mode; says what it does

    def schema(self) -> dict:
        parameters = {"type": "object", "properties": self.params, "required": list(self.required)}
        return {"type": "function", "function": {"name": str(self.name), "description": self.description, "parameters": parameters}}


REGISTRY: dict[str, Tool] = {}


def tool(name: ToolName, description: str, params: dict | None = None, required: tuple[str, ...] = (), private: str | None = None):
    """Decorator that registers a handler."""

    def register(handler: Handler) -> Handler:
        REGISTRY[name] = Tool(name, description, handler, params or {}, required, private)
        return handler

    return register


def schemas() -> list[dict]:
    return [t.schema() for t in REGISTRY.values()]


STRING = {"type": "string"}


def enum(*values: str) -> dict:
    return {"type": "string", "enum": list(values)}
