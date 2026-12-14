"""Requests handled directly, before the model sees them: small local models sometimes claim they did something they did not."""

import asyncio
import re

from companion import config
from companion.actions import assistant, workflows
from companion.constants import ServerMsg, ToolName
from companion.security import audit
from companion.server import state
from companion.server.base import SessionBase
from companion.server.routing import intents


class RoutesMixin(SessionBase):
    def note_tool(self, name: str, args: dict, result: str) -> None:
        """Put a tool call and its result into the history, as if the model had made it."""
        self.history.append({"role": "assistant", "content": "", "tool_calls": [{"function": {"name": name, "arguments": args}}]})
        self.history.append({"role": "tool", "tool_name": name, "content": result})

    async def route(self, text: str) -> str:
        """Run every matching route and return the (possibly rewritten) user text."""
        await self._route_language(text)
        await self._route_remember(text)
        await self._route_search(text)
        text = await self._route_message(text)
        await self._route_schedule(text)
        await self._route_screen_view(text)
        return text

    async def _route_language(self, text: str) -> None:
        """ "speak in Hindi", "hindi mein bolo", "back to English", "automatic"."""
        word = intents.LANG_WORD.search(text)
        verb = intents.LANG_VERB.search(text)
        if not verb or not ((word and len(text) < 90) or (intents.LANG_AUTO.search(text) and len(text) < 60)):
            return
        self.lang = config.LANG_WORDS[word.group(0).lower()] if word else None
        name = config.LANGUAGES[self.lang]["name"] if self.lang else "Automatic"
        await self.send(type=ServerMsg.LANGUAGE, lang=self.lang or "auto", name=name)

    async def _route_remember(self, text: str) -> None:
        if not (m := intents.REMEMBER.match(text)):
            return
        fact = m.group(1).strip().rstrip(".")
        try:
            await asyncio.get_running_loop().run_in_executor(None, state.memory.add, fact)
            saved = "saved"
        except Exception as e:
            saved = f"NOT saved: {e}"
        await self.send(type=ServerMsg.TOOL, name="remember", args={})
        await self.send(type=ServerMsg.TOOL_RESULT, name="remember", result=saved)
        self.note_tool("remember", {"text": fact}, saved)

    async def _route_search(self, text: str) -> None:
        if not (m := intents.SEARCH.match(text)):
            return
        query = m.group("q").strip()
        await self.send(type=ServerMsg.TOOL, name="web_search", args={"query": query})
        result = await asyncio.get_running_loop().run_in_executor(None, workflows.web_search, query)
        audit.record("web_search", "refused" if result.startswith("refused") else "ok")
        await self.send(type=ServerMsg.TOOL_RESULT, name="web_search", result=result[:500])
        self.note_tool("web_search", {"query": query}, result)
        self.hint = (
            "Answer ONLY in one or two short spoken sentences that summarise the key point of the search results. "
            "Do not list items, do not read out sources, dates, numbers of results or links."
        )

    async def _route_message(self, text: str) -> str:
        """Sending always goes to a confirmation card, never straight to the model's judgement."""
        # no message text yet: ask for it instead of letting the model improvise
        if not intents.SENDMSG.match(text) and (m := intents.SENDNOTEXT.match(text)):
            app = m.group("a1") or m.group("a2") or m.group("a3")
            who = (m.group("to1") or m.group("to2") or "").strip(" ,")
            if app and who and len(who.split()) <= 4:
                self.compose = {"app": app, "to": who}
                self.canned = f"What should I tell {who}?"
        loosely_worded = (
            not self.compose
            and not intents.SENDMSG.match(text)
            and not self.canned
            and intents.MSGINTENT.search(text)
            and not intents.MSGQUESTION.match(text)
            and not intents.SEARCH.match(text)
        )
        if loosely_worded and (found := await intents.extract_message(text)):
            if found["text"]:
                text = f"send a {found['app']} message to {found['to']} saying {found['text']}"  # canonical form
            else:
                self.compose = {"app": found["app"], "to": found["to"]}
                self.canned = f"What should I tell {found['to']}?"
        if (m := intents.SENDMSG.match(text)) and (m.group("a1") or m.group("a2")):
            body = m.group("text")
            args = {"app": m.group("a1") or m.group("a2"), "to": m.group("to").strip(" ,"), "text": body[:1].upper() + body[1:]}
            await self.send(type=ServerMsg.TOOL, name=ToolName.SEND_MESSAGE, args={"app": args["app"], "to": args["to"]})
            self.note_tool("send_message", args, await self.run_tool("send_message", args))
            self.hint = "Read the message back in one short sentence, and ask whether to send it."
        return text

    async def _routed_tool(self, name: str, args: dict, hint: str, shown_args: dict | None = None, limit: int = 300) -> None:
        if shown_args is not None:
            await self.send(type=ServerMsg.TOOL, name=name, args=shown_args)
        result = await self.run_tool(name, args)
        await self.send(type=ServerMsg.TOOL_RESULT, name=name, result=result[:limit])
        self.note_tool(name, args, result)
        self.hint = hint

    async def _route_schedule(self, text: str) -> None:
        """Reminders, meeting alerts, calendar and on-screen actions (the first that matches)."""
        if m := intents.REMIND.match(text):
            when, title = assistant.parse_when(m.group("body"))
            args = {"title": title or m.group("body"), "when": when.strftime("%Y-%m-%d %H:%M") if when else ""}
            await self._routed_tool(
                "add_reminder", args, "Confirm in one short sentence what was saved and when.", {"title": args["title"]}
            )
        elif intents.ALERTS.search(text):
            on = not re.search(r"\b(stop|don'?t|no more|turn off|disable|off)\b", text, re.I)
            self.note_tool("meeting_alerts", {"on": on}, await self.run_tool("meeting_alerts", {"on": on}))
            self.hint = "Confirm in one short sentence."
        elif intents.CAL.search(text):
            which = (
                "tomorrow"
                if re.search(r"tomorrow", text, re.I)
                else "next"
                if re.search(r"\bnext\b|upcoming|after this", text, re.I)
                else "today"
            )
            await self._routed_tool(
                "calendar",
                {"which": which},
                "Tell the user their schedule in at most two short spoken sentences; mention which items are calls or video meetings.",
                {"which": which},
            )
        elif intents.SCREENACT.search(text) and not intents.SEARCH.match(text) and not intents.SENDMSG.match(text):
            await self._routed_tool(
                "screen_task",
                {"task": text},
                "Say in one or two short sentences what happened, honestly. If steps ran "
                "but the result could not be verified, say that rather than claiming failure or success.",
            )

    async def _route_screen_view(self, text: str) -> None:
        if not intents.SCREEN.search(text) or intents.SEARCH.match(text):
            return
        await self.send(type=ServerMsg.TOOL, name="look_at_screen", args={})
        result = await self.run_tool("look_at_screen", {"question": text})
        await self.send(type=ServerMsg.TOOL_RESULT, name="look_at_screen", result=result[:500])
        self.note_tool("look_at_screen", {}, result)
        self.hint = "Answer in at most two short spoken sentences about the most useful things on the screen."
