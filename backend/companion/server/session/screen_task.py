"""Screen control: look, decide one action, do it, look again."""

import asyncio

from companion.actions import screen
from companion.constants import ServerMsg
from companion.server.base import SessionBase


class ScreenTaskMixin(SessionBase):
    async def say(self, text: str):
        if self.cur_q is not None:
            await self.cur_q.put(text)

    async def screen_task(self, task: str) -> str:
        """Look -> decide one action -> do it -> look again. Standing permission skips per-step cards; blocked apps and
        sensitive pages (login/payment) are enforced regardless."""
        if self.screen_ok:
            auto = True
        else:
            g = await self.ask(
                "Let Atlas control your screen?",
                f"Task: {task}\nHe will look at the screen and click/type for you. Stop any time with ⏹ or Cmd/Ctrl+Shift+X.",
                [("Allow this task", "once"), ("Allow until I turn it off", "always")],
                kind="screen",
            )
            if g is None:
                return "the user did not allow screen control"
            auto = True
            if g == "always":
                self.screen_ok = True
                await self.send(type=ServerMsg.SCREEN_CONTROL, on=True)
        self.stop_flag = False
        history: list[str] = []
        last_act = None
        last_png = b""
        target = await asyncio.to_thread(screen.app_in_task, task)  # make sure we are looking at the right app
        if target:
            if target.lower() in screen.BLOCKED_APPS:
                return f"{target} is off limits for screen control"
            if not await asyncio.to_thread(screen.activate, target):
                return f"I could not bring {target} to the front, so I did not click anything."
        await self.say("On it.")
        for _step in range(screen.MAX_STEPS):
            if self.stop_flag:
                return "stopped by the user. Done so far: " + "; ".join(history)
            refuse = await asyncio.to_thread(screen.check_allowed)
            if refuse:
                return f"stopped: {refuse}. Done so far: " + ("; ".join(history) or "nothing")
            png, w, h = await asyncio.to_thread(screen.screenshot)
            front, _t = await asyncio.to_thread(screen.frontmost)
            els = await asyncio.to_thread(screen.ax_elements, front)  # real controls: exact names, values, positions
            if len(els) >= 4:
                act = await screen.plan_ax(task, history, front, els)  # the text model decides; it can read the display's value
            else:  # app exposes no controls: fall back to pixel grounding
                if history and not screen.screens_differ(last_png, png):
                    return "stopped: the last action changed nothing visible, so it probably missed. Steps: " + "; ".join(history)
                if history and await screen.verify(task, history, png) is True:
                    return "finished and verified on screen. Steps: " + "; ".join(history)
                act = await screen.plan(task, history, png)
            last_png = png
            if history and screen.same_step(act, last_act):
                return "stopped because the same step was proposed again, so it is probably done. Steps: " + "; ".join(history)
            if act["action"] == "done":
                return "finished. " + str(act.get("reason", "")) + (" Steps: " + "; ".join(history) if history else "")
            if act["action"] == "stuck":
                return (
                    f"could not continue or confirm: {act.get('reason', 'unclear screen')}. Steps performed: "
                    + ("; ".join(history) or "none")
                    + (". The steps ran, but I could not verify the final result on screen." if history else "")
                )
            desc = screen.describe(act, w, h)
            app, title = await asyncio.to_thread(screen.frontmost)
            sensitive = screen.needs_manual(title)
            if sensitive and act["action"] == "type":
                return f"stopped: I will not type on a page that looks like sign-in/payment ('{title[:40]}'). Done so far: " + (
                    "; ".join(history) or "nothing"
                )
            if act["action"] in ("click", "double_click", "right_click"):
                x, y = screen.to_points(act, w, h)
                await self.send(type=ServerMsg.MARKER, x=x, y=y, label=desc)
            await self.send(type=ServerMsg.TOOL, name=f"screen: {desc}", args={})
            if sensitive or not auto:
                v = await self.ask(
                    desc + ("  — sign-in/payment page" if sensitive else ""),
                    str(act.get("reason", "")),
                    [("Do it", "step"), ("Stop", "stop")],
                    kind="screen",
                )
                if v != "step":
                    return "stopped by the user. Done so far: " + ("; ".join(history) or "nothing")
            else:
                await asyncio.sleep(0.7)  # let the marker ring be seen before the click
            if refuse := await asyncio.to_thread(screen.check_allowed):
                return f"stopped: {refuse}. Done so far: " + ("; ".join(history) or "nothing")
            try:
                await asyncio.to_thread(screen.execute, act, w, h)
            except Exception as e:
                return f"action failed ({desc}): {e}. If this mentions permissions, allow this app under System Settings → Privacy & Security → Accessibility."
            history.append(desc)
            last_act = act
            await asyncio.sleep(0.9)
        return "reached the step limit. Done: " + "; ".join(history)
