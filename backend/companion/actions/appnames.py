"""Turn what a person says ("teams", "vs code", "chrome") into the exact name of an installed app ("Microsoft Teams")."""

import difflib
import os
import platform
import re

_APPS: list[str] | None = None

# spoken / short name -> the installed app it usually means (only used if that app is actually installed)
ALIASES = {
    "teams": "Microsoft Teams",
    "ms teams": "Microsoft Teams",
    "microsoft team": "Microsoft Teams",
    "msteams": "Microsoft Teams",
    "vs code": "Visual Studio Code",
    "vscode": "Visual Studio Code",
    "code": "Visual Studio Code",
    "visual studio": "Visual Studio Code",
    "chrome": "Google Chrome",
    "google": "Google Chrome",
    "edge": "Microsoft Edge",
    "word": "Microsoft Word",
    "excel": "Microsoft Excel",
    "powerpoint": "Microsoft PowerPoint",
    "ppt": "Microsoft PowerPoint",
    "outlook": "Microsoft Outlook",
    "onenote": "Microsoft OneNote",
    "calc": "Calculator",
    "settings": "System Settings",
    "preferences": "System Settings",
    "system preferences": "System Settings",
    "activity": "Activity Monitor",
    "photos app": "Photos",
    "mail app": "Mail",
    "reminder": "Reminders",
    "calendar app": "Calendar",
    "zoom": "zoom.us",
    "whatsapp": "WhatsApp",
    "word doc": "Microsoft Word",
    "notes app": "Notes",
    "term": "Terminal",
}


def installed_apps() -> list[str]:
    """Names of installed apps, longest first (so 'Microsoft Teams' is tried before 'Teams')."""
    global _APPS
    if _APPS is None:
        names = set()
        if platform.system() == "Darwin":
            for d in (
                "/Applications",
                "/System/Applications",
                "/System/Applications/Utilities",
                "/Applications/Utilities",
                os.path.expanduser("~/Applications"),
            ):
                try:
                    names |= {f[:-4] for f in os.listdir(d) if f.endswith(".app")}
                except OSError:
                    pass
        _APPS = sorted(names, key=len, reverse=True)
    return _APPS


def _norm(s: str) -> str:
    s = s.lower().strip()
    s = re.sub(r"\b(the|app|application|please)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def resolve_app(query: str, apps: list[str] | None = None) -> str | None:
    """Best installed app for `query`, or None."""
    apps = apps if apps is not None else installed_apps()
    q = _norm(query)
    if not q or not apps:
        return None
    by_lower = {a.lower(): a for a in apps}
    if q in by_lower:  # exact
        return by_lower[q]
    alias = ALIASES.get(q)
    if alias and alias.lower() in by_lower:  # known nickname
        return by_lower[alias.lower()]

    # whole-word containment only: "teams" matches "Microsoft Teams", but "word" must NOT match "Passwords"
    def words(t):
        return re.findall(r"[a-z0-9]+", t.lower())

    contains = [a for a in apps if (q in words(a) or set(words(q)) <= set(words(a)) and len(words(q)) >= 2)]
    if contains and len(q) >= 4:
        return min(contains, key=len)
    # near-miss spellings only ("calculater"); a merely similar app ("photoshop" vs "Photos") is not a match
    close = difflib.get_close_matches(q, list(by_lower), n=1, cutoff=0.88)
    if close and abs(len(close[0]) - len(q)) <= 2 and close[0][0] == q[0]:
        return by_lower[close[0]]
    return None


def suggestions(query: str, n: int = 3) -> list[str]:
    q = _norm(query)
    pool = {a.lower(): a for a in installed_apps()}
    return [pool[m] for m in difflib.get_close_matches(q, list(pool), n=n, cutoff=0.4)]
