"""Chat providers. Set CHAT_PROVIDER (and usually CHAT_MODEL) to choose one."""

from companion.ai.providers.anthropic import AnthropicProvider
from companion.ai.providers.base import ChatProvider
from companion.ai.providers.bedrock import BedrockProvider
from companion.ai.providers.claude_code import ClaudeCodeProvider
from companion.ai.providers.ollama import OllamaProvider
from companion.ai.providers.openai import OpenAICompatible
from companion.ai.providers.secrets import get

PROVIDER_NAMES = ("ollama", "openai", "anthropic", "gemini", "azure", "bedrock", "claude-code", "openai-compatible")
DEFAULT_MODELS = {"anthropic": "claude-haiku-5-5"}  # the others need CHAT_MODEL: model names change too often to guess


def build(provider: str, model: str) -> ChatProvider:
    """The provider called `provider`. Raises ValueError for an unknown name or a missing model."""
    if provider not in PROVIDER_NAMES:
        raise ValueError(f"unknown CHAT_PROVIDER {provider!r}; choose one of: {', '.join(PROVIDER_NAMES)}")
    if provider not in ("claude-code",) and not model:
        raise ValueError(f"CHAT_MODEL is required for CHAT_PROVIDER={provider}")
    match provider:
        case "ollama":
            return OllamaProvider(model)
        case "anthropic":
            return AnthropicProvider(model)
        case "claude-code":
            return ClaudeCodeProvider(model)
        case "bedrock":
            return BedrockProvider(model)
        case "openai":
            return OpenAICompatible("openai", model, get("OPENAI_BASE_URL") or "https://api.openai.com/v1", "OPENAI_API_KEY")
        case "gemini":
            return OpenAICompatible("gemini", model, "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY")
        case "azure":
            endpoint = get("AZURE_OPENAI_ENDPOINT")
            if not endpoint:
                raise ValueError("azure needs AZURE_OPENAI_ENDPOINT, for example https://<resource>.openai.azure.com")
            return OpenAICompatible("azure", model, endpoint.rstrip("/") + "/openai/v1", "AZURE_OPENAI_API_KEY", azure=True)
        case _:  # openai-compatible
            base = get("OPENAI_BASE_URL")
            if not base:
                raise ValueError("openai-compatible needs OPENAI_BASE_URL, for example http://127.0.0.1:1234/v1")
            return OpenAICompatible("openai-compatible", model, base, "OPENAI_API_KEY", key_optional=True)
