"""Claude through the Claude Code command line, using your own Claude login (no API key here).
Text only: it cannot call this app's tools, so rule-based requests (timers, reminders, messages) still work
but open-ended tool use does not."""

import asyncio
import shutil
import tempfile
from collections.abc import AsyncIterator

from companion.ai.providers.base import Event

TIMEOUT_SECONDS = 120


class ClaudeCodeProvider:
    name = "claude-code"
    local = False
    tools = False

    def __init__(self, model: str = ""):
        self.model = model or "default"

    async def stream(self, messages: list[dict], tools: list[dict] | None) -> AsyncIterator[Event]:
        exe = shutil.which("claude")
        if not exe:
            raise RuntimeError("claude-code provider: the claude command was not found on PATH")
        lines = [
            f"{m['role'].upper()}: {m['content']}" for m in messages if m["role"] in ("system", "user", "assistant") and m.get("content")
        ]
        prompt = "\n\n".join(lines) + "\n\nASSISTANT:"
        args = [exe, "-p", "--permission-mode", "plan", "--output-format", "text"] + (
            ["--model", self.model] if self.model != "default" else []
        )
        with tempfile.TemporaryDirectory() as empty:  # an empty folder: nothing of yours to read
            proc = await asyncio.create_subprocess_exec(
                *args, cwd=empty, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
            )
            try:
                out, err = await asyncio.wait_for(proc.communicate(prompt.encode()), TIMEOUT_SECONDS)
            except TimeoutError:
                proc.kill()
                raise RuntimeError(f"claude-code timed out after {TIMEOUT_SECONDS}s") from None
        if proc.returncode:
            raise RuntimeError(f"claude-code failed ({proc.returncode}): {err.decode(errors='replace')[:200]}")
        yield "text", out.decode(errors="replace").strip()
