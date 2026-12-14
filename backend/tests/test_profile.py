import pathlib
import sys
from datetime import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from companion import profile


def g(h):
    return profile.greeting("Sam", datetime(2026, 12, 6, h, 30))


def test_greeting_matches_time_of_day():
    assert g(7) == "Hey Sam, good morning. How can I assist you today?"
    assert g(11).startswith("Hey Sam, good morning")
    assert "good afternoon" in g(12) and "good afternoon" in g(16)
    assert "good evening" in g(17) and "good evening" in g(23)
    assert "up late" in g(2)


def test_profile_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(profile, "_FILE", tmp_path / "p.json")
    p = profile.load()
    assert (p["name"], p["greet"], p["pronunciations"]) == ("", True, {}) and (tmp_path / "p.json").exists()
    (tmp_path / "p.json").write_text('{"greet": false, "name": "Sam"}')
    q = profile.load()
    assert (q["name"], q["greet"]) == ("Sam", False)
    assert profile.greeting("", datetime(2026, 1, 1, 9)).startswith("Hey, good morning")
