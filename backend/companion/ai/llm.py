"""The chat model: streamed replies with tool calls."""

from collections.abc import AsyncIterator

from companion import config
from companion.ai import ollama


async def chat_stream(messages: list[dict], tools: list[dict] | None) -> AsyncIterator[tuple[str, object]]:
    """Yields ('text', str) and ('tool_calls', list) events."""
    extra = {"options": {"temperature": 0.7, "num_predict": 300, "num_ctx": 3072}}
    if tools:
        extra["tools"] = tools
    body = ollama.request(config.CHAT_MODEL, messages, stream=True, keep_alive=config.KEEP_ALIVE, **extra)
    async for message in ollama.stream_chat(body):
        if message.get("content"):
            yield "text", message["content"]
        if message.get("tool_calls"):
            yield "tool_calls", message["tool_calls"]
