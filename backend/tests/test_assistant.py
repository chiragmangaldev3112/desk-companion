import asyncio
import pathlib
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from companion.actions import assistant

NOW = datetime(2026, 12, 5, 20, 30)  # a Saturday evening


def w(t):
    return assistant.parse_when(t, NOW)


def test_relative_times():
    assert w("call mom in 20 minutes") == (datetime(2026, 12, 5, 20, 50), "call mom")
    assert w("stretch in an hour")[0] == datetime(2026, 12, 5, 21, 30)
    assert w("renew passport in 3 days")[0] == datetime(2026, 12, 8, 20, 30)


def test_days_and_clock_times():
    assert w("send the report tomorrow at 9am") == (datetime(2026, 12, 6, 9, 0), "send the report")
    assert w("pay rent tomorrow") == (datetime(2026, 12, 6, 9, 0), "pay rent")
    assert w("gym next monday at 6:30pm") == (datetime(2026, 12, 7, 18, 30), "gym")
    assert w("take medicine at 9pm")[0] == datetime(2026, 12, 5, 21, 0)
    assert w("wake up at 7am")[0] == datetime(2026, 12, 6, 7, 0)  # 7am already passed today -> tomorrow
    assert w("dinner tonight")[0] == datetime(2026, 12, 5, 20, 0) or w("dinner tonight")[0] == datetime(2026, 12, 6, 20, 0)


def test_no_time_returns_none():
    assert w("buy milk") == (None, "buy milk")


def test_parse_events_dedupes_and_flags_calls():
    raw = (
        "Standup\t600\t2400\t\thttps://teams.microsoft.com/l/meetup-join/x\t0\tWork\n"
        "Standup\t600\t2400\t\thttps://teams.microsoft.com/l/meetup-join/x\t0\tOther\n"
        "Dentist\t7200\t9000\tMain St\t\t0\tHome\n"
        "Holiday\t-3600\t80000\t\t\t1\tHome\n"
    )
    evs = assistant.parse_events(raw, NOW)
    assert [e["title"] for e in evs] == ["Holiday", "Standup", "Dentist"]
    assert evs[1]["is_call"] and not evs[2]["is_call"] and evs[0]["allday"]
    text = assistant.describe(evs, NOW)
    assert "all day Holiday" in text and "Standup (call/video)" in text and "Dentist" in text


def test_add_reminder_passes_args_not_spliced_script(monkeypatch):
    seen = {}

    async def fake(script, *args, timeout=40):
        seen["script"], seen["args"] = script, args
        return "ok"

    monkeypatch.setattr(assistant, "_osa_async", fake)
    r = asyncio.run(assistant.add_reminder('Call "Bob"; do shell script "x"', None))
    assert seen["args"][0] == 'Call "Bob"; do shell script "x"' and seen["args"][2] == "none"
    assert "do shell script" not in seen["script"] and "saved to Reminders" in r


def test_empty_reminder_refused():
    assert asyncio.run(assistant.add_reminder("  ")).startswith("refused")
