"""Activity record: WHAT was done and when, never the content. Each line is chained to the previous one,
so editing or removing a line in the middle is detectable with verify()."""

import hashlib
import json
import os
import threading
import time

from companion.config import DATA_DIR

_FILE = DATA_DIR / "audit.log"
_lock = threading.Lock()


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()


def record(event: str, outcome: str = "ok") -> None:
    """`event` and `outcome` must be fixed labels such as tool names - never user text."""
    try:
        with _lock:
            lines = _FILE.read_text().splitlines() if _FILE.exists() else []
            entry = {
                "t": round(time.time(), 3),
                "event": event[:40],
                "outcome": outcome[:20],
                "prev": json.loads(lines[-1])["hash"] if lines else "",
            }
            entry["hash"] = _digest(entry)
            fd = os.open(_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(fd, "a") as f:
                f.write(json.dumps(entry) + "\n")
    except Exception as e:
        print(f"[audit] could not write ({type(e).__name__})", flush=True)


def verify() -> bool:
    prev = ""
    for line in _FILE.read_text().splitlines() if _FILE.exists() else []:
        try:
            e = json.loads(line)
            h = e.pop("hash")
        except Exception:
            return False
        if e.get("prev") != prev or _digest(e) != h:
            return False
        prev = h
    return True
