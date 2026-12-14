"""Loops that run alongside the conversation: meeting alerts and the status readout."""

import asyncio
import time
from datetime import datetime, timedelta

from companion.actions import assistant
from companion.actions import system as tools
from companion.constants import ALERT_POLL_SECONDS, CALENDAR_REFRESH_SECONDS, ServerMsg
from companion.security import privacy
from companion.server import state


async def alert_loop():
    """Opt-in (say 'alert me about meetings'): speak a heads-up shortly before calendar meetings and calls."""
    cache, fetched, done = [], 0.0, set()
    while True:
        await asyncio.sleep(ALERT_POLL_SECONDS)
        try:
            st = assistant.settings()
            if privacy.enabled():
                cache, fetched = [], 0.0
                continue
            if not st["meeting_alerts"] or not state.SESSIONS:
                continue
            now = datetime.now()
            if time.time() - fetched > CALENDAR_REFRESH_SECONDS:
                fetched = time.time()
                cache = await assistant.events_between(now - timedelta(minutes=1), now + timedelta(hours=12))
            for ev in cache:
                if ev["allday"]:
                    continue
                mins = (ev["start"] - now).total_seconds() / 60
                for lead in st["lead_minutes"]:
                    key = (ev["title"], ev["start"], lead)
                    if key not in done and lead - 1.0 < mins <= lead:
                        done.add(key)
                        text = f"Heads up: {ev['title']} starts in {lead} minutes." + (" It looks like a call." if ev["is_call"] else "")
                        for s in list(state.SESSIONS):
                            await s.announce(text)
        except Exception as e:  # never let the watcher die
            print("[alerts] error:", str(e)[:120], flush=True)
            fetched = time.time() + CALENDAR_REFRESH_SECONDS


async def telemetry_loop(s):
    while True:
        await s.send(type=ServerMsg.TELEMETRY, **tools.system_stats(), pomodoro=state.pomo.snapshot())
        await asyncio.sleep(1.0)
