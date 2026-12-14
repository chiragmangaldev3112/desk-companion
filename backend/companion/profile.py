"""Who the user is and how Atlas greets them. Edit data/profile.json to change the name or turn greetings off."""

import json
from datetime import datetime

from companion.config import DATA_DIR

_FILE = DATA_DIR / "profile.json"
# "pronunciations" maps a word Kokoro gets wrong to IPA, e.g. {"Siobhan": "ʃɪvˈɔːn"}.
DEFAULTS = {"name": "", "greet": True, "pronunciations": {}}


def load() -> dict:
    p = dict(DEFAULTS)
    if _FILE.exists():
        try:
            p.update(json.loads(_FILE.read_text()))
        except Exception:
            pass
    else:
        _FILE.write_text(json.dumps(DEFAULTS, indent=2))
    p["pronunciations"] = p.get("pronunciations") or {}
    return p


def greeting(name: str, now: datetime | None = None) -> str:
    hey = f"Hey {name}" if name else "Hey"
    h = (now or datetime.now()).hour
    if h < 5:
        return f"{hey}, you're up late. How can I assist you?"
    part = "morning" if h < 12 else "afternoon" if h < 17 else "evening"
    return f"{hey}, good {part}. How can I assist you today?"
