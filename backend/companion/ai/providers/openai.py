"""OpenAI and everything that speaks its protocol: Google Gemini, Microsoft Azure OpenAI, OpenRouter, Mistral,
LM Studio, vLLM, llama.cpp..."""

import json
from collections.abc import AsyncIterator
from urllib.parse import urlparse

import httpx

from companion.ai.providers import convert, secrets
from companion.ai.providers.base import Event


class OpenAICompatible:
    tools = True

    def __init__(self, name: str, model: str, base_url: str, key_name: str, *, azure: bool = False, key_optional: bool = False):
        self.name, self.model, self.base_url = name, model, base_url.rstrip("/")
        self.key_name, self.azure, self.key_optional = key_name, azure, key_optional
        self.local = urlparse(self.base_url).hostname in ("127.0.0.1", "localhost", "::1")

    def headers(self) -> dict:
        key = secrets.get(self.key_name) if self.key_optional else secrets.require(self.key_name, self.name)
        if not key:
            return {}
        return {"api-key": key} if self.azure else {"Authorization": f"Bearer {key}"}

    async def stream(self, messages: list[dict], tools: list[dict] | None) -> AsyncIterator[Event]:
        body = {"model": self.model, "messages": convert.to_openai(messages), "stream": True}
        if tools:
            body["tools"] = tools
        calls: dict[int, dict] = {}
        url = f"{self.base_url}/chat/completions"
        async with httpx.AsyncClient(timeout=120) as client, client.stream("POST", url, json=body, headers=self.headers()) as r:
            if r.status_code != 200:
                raise RuntimeError(
                    f"{self.name} error {r.status_code}: {secrets.scrub((await r.aread())[:200].decode(errors='replace'))!r}"
                )
            async for line in r.aiter_lines():
                if not line.startswith("data:") or line.endswith("[DONE]"):
                    continue
                for choice in json.loads(line[5:]).get("choices", []):
                    delta = choice.get("delta", {})
                    if delta.get("content"):
                        yield "text", delta["content"]
                    for part in delta.get("tool_calls") or []:
                        slot = part.get("index")
                        if slot is None:  # some servers omit it: a new id starts a new call, otherwise continue the last one
                            slot = len(calls) if part.get("id") or not calls else len(calls) - 1
                        call = calls.setdefault(slot, {"name": "", "arguments": ""})
                        call["name"] += part.get("function", {}).get("name") or ""
                        call["arguments"] += part.get("function", {}).get("arguments") or ""
        if calls:
            yield "tool_calls", [{"function": {"name": c["name"], "arguments": convert.args_dict(c["arguments"])}} for c in calls.values()]
