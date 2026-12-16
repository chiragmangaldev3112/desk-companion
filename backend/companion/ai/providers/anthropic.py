"""Anthropic's Claude models through the Messages API."""

import json
from collections.abc import AsyncIterator

import httpx

from companion.ai.providers import convert, secrets
from companion.ai.providers.base import Event

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
MAX_TOKENS = 1024


class AnthropicProvider:
    name = "anthropic"
    local = False
    tools = True

    def __init__(self, model: str):
        self.model = model

    async def stream(self, messages: list[dict], tools: list[dict] | None) -> AsyncIterator[Event]:
        system, turns = convert.to_anthropic(messages)
        body = {"model": self.model, "max_tokens": MAX_TOKENS, "system": system, "messages": turns, "stream": True}
        if tools:
            body["tools"] = [
                {"name": t["function"]["name"], "description": t["function"]["description"], "input_schema": t["function"]["parameters"]}
                for t in tools
            ]
        headers = {"x-api-key": secrets.require("ANTHROPIC_API_KEY", "anthropic"), "anthropic-version": API_VERSION}
        calls: dict[int, dict] = {}
        async with httpx.AsyncClient(timeout=120) as client, client.stream("POST", API_URL, json=body, headers=headers) as r:
            if r.status_code != 200:
                raise RuntimeError(f"anthropic error {r.status_code}: {secrets.scrub((await r.aread())[:200].decode(errors='replace'))!r}")
            async for line in r.aiter_lines():
                if not line.startswith("data:"):
                    continue
                event = json.loads(line[5:])
                kind, index = event.get("type"), event.get("index", 0)
                if kind == "content_block_start" and event["content_block"]["type"] == "tool_use":
                    calls[index] = {"name": event["content_block"]["name"], "json": ""}
                elif kind == "content_block_delta":
                    delta = event["delta"]
                    if delta["type"] == "text_delta":
                        yield "text", delta["text"]
                    elif delta["type"] == "input_json_delta" and index in calls:
                        calls[index]["json"] += delta["partial_json"]
                elif kind == "error":
                    raise RuntimeError(f"anthropic error: {secrets.scrub(event.get('error', {}).get('message', '')[:200])}")
        if calls:
            yield "tool_calls", [{"function": {"name": c["name"], "arguments": convert.args_dict(c["json"])}} for c in calls.values()]
