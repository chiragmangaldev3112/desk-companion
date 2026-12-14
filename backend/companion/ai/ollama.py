"""The one place that talks to Ollama."""

import json
from collections.abc import AsyncIterator

import httpx

from companion.config import OLLAMA_URL


def request(model: str, messages: list[dict], *, stream: bool = False, keep_alive: str = "5m", **extra) -> dict:
    """A /api/chat body. `extra` holds options, tools, format..."""
    return {"model": model, "messages": messages, "stream": stream, "think": False, "keep_alive": keep_alive, **extra}


async def chat(body: dict, timeout: float = 240) -> dict:
    """One complete reply: the response's `message` object."""
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.post(f"{OLLAMA_URL}/api/chat", json=body)
        r.raise_for_status()
        return r.json()["message"]


async def stream_chat(body: dict, timeout: float = 180) -> AsyncIterator[dict]:
    """The `message` object of each streamed line."""
    async with httpx.AsyncClient(timeout=timeout) as client, client.stream("POST", f"{OLLAMA_URL}/api/chat", json=body) as r:
        if r.status_code != 200:
            raise RuntimeError(f"model error {r.status_code}: {(await r.aread())[:300]!r}")
        async for line in r.aiter_lines():
            if line:
                yield json.loads(line).get("message", {})


def embed(model: str, text: str) -> list[float]:
    r = httpx.post(f"{OLLAMA_URL}/api/embed", json={"model": model, "input": text, "keep_alive": "30s"}, timeout=30)
    r.raise_for_status()
    return r.json()["embeddings"][0]


def loaded_models() -> list[str]:
    try:
        return [m["name"] for m in httpx.get(f"{OLLAMA_URL}/api/ps", timeout=3).json().get("models", [])]
    except (httpx.HTTPError, ValueError):
        return []


def unload(model: str) -> None:
    httpx.post(f"{OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0}, timeout=10)
