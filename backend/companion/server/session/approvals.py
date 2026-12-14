"""Cards that wait for the user's yes or no."""

import asyncio
import time

from companion.actions import messaging, workflows
from companion.constants import APPROVAL_TTL_SECONDS, ApprovalKind, ServerMsg, ToolName
from companion.interfaces import PendingApproval
from companion.security import audit
from companion.server.base import SessionBase


class ApprovalsMixin(SessionBase):
    async def request_approval(self, job: PendingApproval, **card) -> str:
        """Remember `job` until the user answers, and show its card. Returns the card's id."""
        aid = str(int(time.time() * 1000))
        self.pending[aid] = {**job, "t": time.time()}
        await self.send(type=ServerMsg.APPROVAL, id=aid, kind=card.pop("kind", job["kind"]), **card)
        return aid

    async def ask(self, title: str, body: str, buttons: list[tuple[str, str]], kind: str = ApprovalKind.ASK) -> str | None:
        """Show a card with custom buttons and wait. Returns the chosen value, or None if denied/cancelled/expired."""
        fut = asyncio.get_running_loop().create_future()
        job: PendingApproval = {"kind": ApprovalKind.ASK, "fut": fut, "values": [value for _, value in buttons]}
        cards = [{"label": label, "value": value} for label, value in buttons]
        aid = await self.request_approval(job, kind=kind, title=title, body=body, buttons=cards)
        try:
            return await asyncio.wait_for(fut, APPROVAL_TTL_SECONDS)
        except TimeoutError:
            return None
        finally:
            self.pending.pop(aid, None)

    def resolve_ask(self, ok: bool, value: str | None = None, aid: str | None = None) -> bool:
        """Answer the newest ask() card (button click or spoken yes/all/stop). The running task keeps running."""
        asks = {k: j for k, j in self.pending.items() if j.get("kind") == ApprovalKind.ASK and not j["fut"].done()}
        if not asks:
            return False
        aid = aid if aid in asks else max(asks)
        job = asks[aid]
        audit.record("approval:card", "approved" if ok else "denied")
        val = (value if value in job["values"] else job["values"][0]) if ok else None
        job["fut"].set_result(val)
        return True

    async def resolve(self, ok: bool, aid: str | None = None):
        now = time.time()
        for k in [k for k, j in self.pending.items() if now - j.get("t", now) > APPROVAL_TTL_SECONDS]:
            self.pending.pop(k)  # stale approvals expire
        aid = aid if aid in self.pending else (max(self.pending) if self.pending else None)
        job = self.pending.pop(aid, None) if aid else None
        if not job:
            return
        audit.record(f"approval:{job['kind']}", "approved" if ok else "denied")
        if not ok:
            await self.send(type=ServerMsg.TOOL_RESULT, name=job["kind"], result="cancelled")
            return self.start("[System: the user cancelled the pending action.] Acknowledge in a few words.", _internal=True)
        if job["kind"] == ApprovalKind.SEND:
            await self.send(type=ServerMsg.TOOL, name=f"send {job['app']}", args={"to": job["to"]})
            if messaging.configured(job["app"]):
                res = await messaging.send(job["app"], job["to"], job["text"])
            else:  # no credentials: fall back to a clipboard draft rather than failing silently
                res = "NOT sent (this app is not set up for sending yet). " + await asyncio.get_running_loop().run_in_executor(
                    None,
                    workflows.draft_message,
                    {"gchat": "slack", "teams": "teams", "slack": "slack"}[job["app"]],
                    job["to"],
                    job["text"],
                )
            await self.send(type=ServerMsg.TOOL_RESULT, name=ToolName.SEND_MESSAGE, result=res[:300])
            return self.start(
                f"[System: result of sending the message: {res}] Tell the user briefly and honestly what happened.", _internal=True
            )
        if job["kind"] == ApprovalKind.EDIT:
            await self.send(type=ServerMsg.TOOL, name="ask_claude (edits)", args={"project": job["project"]})
            res = await workflows.run_claude(job["project"], job["task"], allow_edits=True)
            await self.send(type=ServerMsg.TOOL_RESULT, name=ToolName.ASK_CLAUDE, result=res[:500])
            return self.start(
                f"[System: Claude Code finished the approved edit task in {job['project']}. Its report: {res[:1500]}] Briefly tell the user the outcome.",
                _internal=True,
            )
