"""Reminders (Apple Reminders) and calendar (Apple Calendar) on macOS, via AppleScript.

Calendar sees whatever accounts are added in macOS Settings -> Internet Accounts (iCloud, Google, Exchange/Outlook).
A Teams-only calendar that is not added there is NOT visible. The first call triggers a macOS permission prompt.
"""

import asyncio
import json
import platform
import re
from datetime import datetime, timedelta

from companion.actions import mac
from companion.config import DATA_DIR
from companion.security import privacy

OS = platform.system()
_SETTINGS = DATA_DIR / "assistant.json"
_DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
CALL_HINT = re.compile(r"teams|zoom|meet\.google|google meet|webex|skype|call|huddle|facetime|standup|sync|1:1|1-1", re.I)


# ------------------------------------------------------------------ settings
def settings() -> dict:
    base = {"meeting_alerts": False, "lead_minutes": [10, 2]}
    if _SETTINGS.exists():
        try:
            base.update(json.loads(_SETTINGS.read_text()))
        except Exception:
            pass
    return base


def save_settings(**kw) -> dict:
    s = settings()
    s.update(kw)
    _SETTINGS.write_text(json.dumps(s, indent=2))
    return s


# ------------------------------------------------------------------ natural-language time
def parse_when(text: str, now: datetime | None = None) -> tuple[datetime | None, str]:
    """'call mom tomorrow at 5pm' -> (datetime(tomorrow 17:00), 'call mom'). None if no time phrase found."""
    now = now or datetime.now()
    t = text.strip()
    low = t.lower()
    when = None
    cut = []

    def eat(m):
        cut.append(m.span())

    m = re.search(r"\bin\s+(\d+|an?|half an)\s*(minute|min|hour|hr|day)s?\b", low)
    if m:
        n = {"a": 1, "an": 1, "half an": 0.5}.get(m.group(1)) or int(m.group(1))
        unit = {"minute": "minutes", "min": "minutes", "hour": "hours", "hr": "hours", "day": "days"}[m.group(2)]
        when = now + timedelta(**{unit: n})
        eat(m)
        return when.replace(second=0, microsecond=0), _clean(t, cut)

    day = None
    m = re.search(r"\btomorrow\b", low)
    if m:
        day = (now + timedelta(days=1)).date()
        eat(m)
    else:
        m = re.search(r"\b(?:next|on)\s+(" + "|".join(_DAYS) + r")\b", low) or re.search(r"\b(" + "|".join(_DAYS) + r")\b", low)
        if m:
            target = _DAYS.index(m.group(1))
            ahead = (target - now.weekday()) % 7 or 7
            day = (now + timedelta(days=ahead)).date()
            eat(m)
        else:
            m = re.search(r"\b(today|tonight)\b", low)
            if m:
                day = now.date()
                eat(m)
    hour = minute = None
    m = re.search(r"\b(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", low) or re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\b", low)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        ap = m.group(3) if m.lastindex and m.lastindex >= 3 else None
        if ap == "pm" and hour < 12:
            hour += 12
        if ap == "am" and hour == 12:
            hour = 0
        if not ap and hour < 8 and day is None:
            hour += 12  # "at 5" most plausibly means the next 5 o'clock
        eat(m)
    else:
        for word, h in (("morning", 9), ("afternoon", 15), ("evening", 18), ("tonight", 20), ("noon", 12)):
            m = re.search(rf"\b(?:this\s+|in the\s+)?{word}\b", low)
            if m and (day is not None or word in ("tonight", "noon")):
                hour, minute = h, 0
                eat(m)
                break
    if day is None and hour is None:
        return None, t
    if day is None:
        cand = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        day = (cand if cand > now else cand + timedelta(days=1)).date()
    if hour is None:
        hour, minute = 9, 0
    return datetime(day.year, day.month, day.day, hour, minute), _clean(t, cut)


def _clean(t: str, spans) -> str:
    for a, b in sorted(spans, reverse=True):
        t = t[:a] + t[b:]
    t = re.sub(r"\s+", " ", t).strip(" ,.-")
    return re.sub(r"\b(?:at|on|by|for)\s*$", "", t, flags=re.I).strip(" ,.-")


# ------------------------------------------------------------------ AppleScript plumbing
def _osa(script: str, *args: str, timeout: int = 40) -> str:
    if OS != "Darwin":
        raise RuntimeError("Reminders and Calendar are only available on macOS")
    r = mac.osascript(script, *args, timeout=timeout)
    if r.returncode != 0:
        err = r.stderr.strip()
        if "not allowed" in err.lower() or "-1743" in err:
            raise PermissionError(
                "macOS blocked access: allow this app under System Settings -> Privacy & Security -> Automation (Reminders / Calendar)"
            )
        raise RuntimeError(err[:200] or "AppleScript failed")
    return r.stdout.strip()


async def _osa_async(script, *args, timeout=40):
    return await asyncio.to_thread(_osa, script, *args, timeout=timeout)


# ------------------------------------------------------------------ Reminders
_ADD = """on run argv
  set theTitle to item 1 of argv
  set theNotes to item 2 of argv
  set rawSecs to item 3 of argv                -- seconds from now, or "none"
  tell application "Reminders"
    if rawSecs is not "none" then
      set d to (current date) + (rawSecs as integer)
      set r to make new reminder with properties {name:theTitle, body:theNotes, remind me date:d}
    else
      set r to make new reminder with properties {name:theTitle, body:theNotes}
    end if
  end tell
  return "ok"
end run"""


@privacy.guarded("reminders")
async def add_reminder(title: str, when: datetime | None = None, notes: str = "") -> str:
    title = title.strip()
    if not title:
        return "refused: empty reminder"
    secs = "none" if when is None else str(max(0, int((when - datetime.now()).total_seconds())))
    await _osa_async(_ADD, title, notes, secs)
    return f"saved to Reminders: '{title}'" + (f" for {when:%A %d %b, %H:%M}" if when else " (no due time)")


_LIST = """tell application "Reminders"
  set out to ""
  repeat with r in (reminders whose completed is false)
    set due to ""
    try
      set due to (((remind me date of r) - (current date)) as integer) as text
    end try
    set out to out & (name of r) & tab & due & linefeed
  end repeat
  return out
end tell"""


@privacy.guarded("reminders")
async def list_reminders(limit: int = 8) -> str:
    raw = await _osa_async(_LIST, timeout=60)
    rows = []
    for line in raw.splitlines():
        name, _, due = line.partition("\t")
        d = None
        if due.strip().lstrip("-").isdigit():
            d = datetime.now() + timedelta(seconds=int(due))
        rows.append((d, name))
    rows.sort(key=lambda x: (x[0] is None, x[0] or datetime.max))
    if not rows:
        return "no open reminders"
    return "; ".join((f"{n} (due {d:%a %H:%M})" if d else n) for d, n in rows[:limit]) + (
        f"; and {len(rows) - limit} more" if len(rows) > limit else ""
    )


async def delete_reminder(title: str) -> str:
    await _osa_async(
        'on run argv\n tell application "Reminders" to delete (first reminder whose name is (item 1 of argv))\n return "ok"\nend run', title
    )
    return "deleted"


# ------------------------------------------------------------------ Calendar
_EVENTS = """on run argv
  set t1 to (current date) + (((item 1 of argv) as integer) - 100000000)
  set t2 to (current date) + (((item 2 of argv) as integer) - 100000000)
  set out to ""
  tell application "Calendar"
    repeat with c in calendars
      try
        set evs to (every event of c whose start date < t2 and end date > t1)
        repeat with e in evs
          set loc to ""
          set u to ""
          set ad to "0"
          try
            set loc to (location of e) as text
          end try
          try
            set u to (url of e) as text
          end try
          try
            if allday event of e then set ad to "1"
          end try
          set out to out & (summary of e) & tab & (((start date of e) - (current date)) as integer) & tab & (((end date of e) - (current date)) as integer) & tab & loc & tab & u & tab & ad & tab & (name of c) & linefeed
        end repeat
      end try
    end repeat
  end tell
  return out
end run"""


def parse_events(raw: str, now: datetime) -> list[dict]:
    out = []
    for line in raw.splitlines():
        p = line.split("\t")
        if len(p) < 7:
            continue
        try:
            s, e = now + timedelta(seconds=int(p[1])), now + timedelta(seconds=int(p[2]))
        except ValueError:
            continue
        out.append(
            {
                "title": p[0].strip() or "(untitled)",
                "start": s,
                "end": e,
                "location": p[3],
                "url": p[4],
                "allday": p[5] == "1",
                "calendar": p[6],
                "is_call": bool(CALL_HINT.search(" ".join(p[:5]))),
            }
        )
    seen, uniq = set(), []
    for ev in sorted(out, key=lambda x: x["start"]):  # same event can appear on several calendars
        k = (ev["title"], ev["start"])
        if k not in seen:
            seen.add(k)
            uniq.append(ev)
    return uniq


@privacy.guarded("the calendar", raising=True)
async def events_between(start: datetime, end: datetime) -> list[dict]:
    now = datetime.now()
    raw = await _osa_async(
        _EVENTS, str(int((start - now).total_seconds()) + 100000000), str(int((end - now).total_seconds()) + 100000000), timeout=90
    )
    return parse_events(raw, now)


def day_bounds(offset: int = 0) -> tuple[datetime, datetime]:
    d = (datetime.now() + timedelta(days=offset)).replace(hour=0, minute=0, second=0, microsecond=0)
    return d, d + timedelta(days=1)


def describe(events: list[dict], now: datetime | None = None, only_upcoming: bool = False) -> str:
    now = now or datetime.now()
    rows = [e for e in events if not only_upcoming or e["end"] > now]
    if not rows:
        return "nothing on the calendar" if not only_upcoming else "no more events"

    def one(e):
        when = "all day" if e["allday"] else f"{e['start']:%H:%M}"
        tag = " (call/video)" if e["is_call"] and not e["allday"] else ""
        return f"{when} {e['title']}{tag}"

    return "; ".join(one(e) for e in rows[:8]) + (f"; and {len(rows) - 8} more" if len(rows) > 8 else "")


@privacy.guarded("the calendar")
async def calendar_text(which: str = "today") -> str:
    now = datetime.now()
    if which == "next":
        evs = [e for e in await events_between(now, now + timedelta(days=7)) if not e["allday"] and e["end"] > now]
        if not evs:
            return "no upcoming meetings in the next 7 days"
        e = evs[0]
        mins = int((e["start"] - now).total_seconds() // 60)
        return (
            f"next is '{e['title']}' at {e['start']:%A %H:%M}"
            + (f", in {mins} minutes" if 0 <= mins < 180 else "")
            + (" (a call)" if e["is_call"] else "")
        )
    a, b = day_bounds(1 if which == "tomorrow" else 0)
    return describe(await events_between(a, b), now, only_upcoming=(which == "today"))
