"""Was the user talking to us?"""

import re

_ALIASES = {
    "atlas": ["atlas", "atlus", "atlass", "atlis", "एटलस", "ऐटलस", "एटलास", "ऐटलास"],
    "max": ["max", "macs", "max's", "मैक्स", "मेक्स"],
    "kai": ["kai", "ky", "kaye", "काई", "काइ", "कई"],
    "leo": ["leo", "lio", "लियो", "लीओ"],
    "sage": ["sage", "sayge", "सेज", "सैज"],
    "rex": ["rex", "wrecks", "recks", "रेक्स", "रैक्स"],
}


def match_wake(text: str, names=None) -> tuple[bool, str, str | None]:
    """'hey max, how are you' -> (True, 'how are you', 'max'). Only matches at the START of an utterance.
    `names` limits which persona ids may be called (default: all known)."""
    ids = list(names) if names else list(_ALIASES)
    alts = "|".join(re.escape(a) for i in ids for a in _ALIASES.get(i, [i]))
    m = re.match(
        rf"^\W*(?:(?:hey|hay|hi|ok|okay|yo|हे|हेय|हेलो|अरे|ओके|ओए)\W+)?(?P<n>{alts})\b[\s,.!?:;-]*(?P<rest>.*)$", text.strip(), re.I | re.S
    )
    if not m:
        return False, "", None
    n = m.group("n").lower()
    pid = next((i for i in ids if n in _ALIASES.get(i, [i])), None)
    return True, m.group("rest").strip(), pid
