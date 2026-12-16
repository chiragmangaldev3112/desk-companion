"""Local models through Ollama: any model you have pulled."""

from collections.abc import AsyncIterator

from companion import config
from companion.ai import ollama
from companion.ai.providers.base import Event


class OllamaProvider:
    name = "ollama"
    local = True
    tools = True

    def __init__(self, model: str):
        self.model = model

    async def stream(self, messages: list[dict], tools: list[dict] | None) -> AsyncIterator[Event]:
        extra = {"options": {"temperature": 0.7, "num_predict": 300, "num_ctx": 3072}}
        if tools:
            extra["tools"] = tools
        body = ollama.request(self.model, messages, stream=True, keep_alive=config.KEEP_ALIVE, **extra)
        async for message in ollama.stream_chat(body):
            if message.get("content"):
                yield "text", message["content"]
            if message.get("tool_calls"):
                yield "tool_calls", message["tool_calls"]
