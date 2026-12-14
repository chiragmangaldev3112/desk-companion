"""Running one tool by name, with the privacy gate and the activity record."""

from companion.security import audit, privacy
from companion.server.base import SessionBase
from companion.server.tools.registry import REGISTRY


class ToolsMixin(SessionBase):
    async def run_tool(self, name: str, a: dict) -> str:
        result = await self._dispatch(name, a)
        outcome = "refused" if result.startswith("refused") else "error" if result.startswith("tool error") else "ok"
        audit.record(name if name in REGISTRY else "unknown_tool", outcome)
        return result

    async def _dispatch(self, name: str, a: dict) -> str:
        entry = REGISTRY.get(name)
        if not entry:
            return f"unknown tool {name}"
        if entry.private and (no := privacy.refusal(entry.private)):
            return no
        try:
            return await entry.run(self, a)
        except Exception as e:  # a failing tool is reported to the model, never fatal
            return f"tool error: {e}"
