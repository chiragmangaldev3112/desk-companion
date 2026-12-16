"""The chat model: streamed replies with tool calls, from whichever provider is configured."""

from collections.abc import AsyncIterator

from companion import config
from companion.ai import providers
from companion.ai.providers import convert
from companion.security import privacy

_provider: providers.ChatProvider | None = None


def provider() -> providers.ChatProvider:
    """The configured provider. While privacy mode is on, a provider that leaves this machine is replaced by the local model."""
    global _provider
    if _provider is None:
        _provider = providers.build(config.CHAT_PROVIDER, config.CHAT_MODEL or providers.DEFAULT_MODELS.get(config.CHAT_PROVIDER, ""))
    if not _provider.local and privacy.enabled():
        return providers.OllamaProvider(config.LOCAL_CHAT_MODEL)
    return _provider


def leaves_machine() -> bool:
    """True when what you say goes to a cloud provider right now."""
    return not provider().local


def status() -> dict:
    p = provider()
    return {"provider": p.name, "model": p.model, "cloud": not p.local}


async def chat_stream(messages: list[dict], tools: list[dict] | None) -> AsyncIterator[tuple[str, object]]:
    """Yields ('text', str) and ('tool_calls', list) events."""
    chosen = provider()
    async for event in chosen.stream(convert.tidy(messages), tools if chosen.tools else None):
        yield event
