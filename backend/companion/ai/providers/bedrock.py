"""Amazon Bedrock models (Nova, Claude, Llama...) through the Converse API with a Bedrock API key.
Replies arrive whole, not word by word."""

from collections.abc import AsyncIterator
from urllib.parse import quote

import httpx

from companion.ai.providers import convert, secrets
from companion.ai.providers.base import Event

MAX_TOKENS = 1024


class BedrockProvider:
    name = "bedrock"
    local = False
    tools = True

    def __init__(self, model: str):
        self.model = model

    async def stream(self, messages: list[dict], tools: list[dict] | None) -> AsyncIterator[Event]:
        region = secrets.get("AWS_REGION") or "us-east-1"
        system, turns = convert.to_bedrock(messages)
        body: dict = {"messages": turns, "inferenceConfig": {"maxTokens": MAX_TOKENS}}
        if system:
            body["system"] = system
        if tools:
            specs = [
                {
                    "toolSpec": {
                        "name": t["function"]["name"],
                        "description": t["function"]["description"],
                        "inputSchema": {"json": t["function"]["parameters"]},
                    }
                }
                for t in tools
            ]
            body["toolConfig"] = {"tools": specs}
        url = f"https://bedrock-runtime.{region}.amazonaws.com/model/{quote(self.model, safe='')}/converse"
        headers = {"Authorization": f"Bearer {secrets.require('AWS_BEARER_TOKEN_BEDROCK', 'bedrock')}"}
        async with httpx.AsyncClient(timeout=120) as client:
            r = await client.post(url, json=body, headers=headers)
        if r.status_code != 200:
            raise RuntimeError(f"bedrock error {r.status_code}: {secrets.scrub(r.text[:200])!r}")
        calls = []
        for block in r.json()["output"]["message"]["content"]:
            if block.get("text"):
                yield "text", block["text"]
            if "toolUse" in block:
                calls.append({"function": {"name": block["toolUse"]["name"], "arguments": block["toolUse"].get("input") or {}}})
        if calls:
            yield "tool_calls", calls
