"""Who may talk to the local server: only this app's own window.

Without this, any web page open in a browser could connect to ws://127.0.0.1 and drive the tools.
Three checks: a secret token (file readable only by this user), no web-page Origin, and a loopback Host (blocks DNS rebinding).
It does not protect against other software already running as the same user.
"""

import os
import secrets

from companion.config import DATA_DIR, PORT

_FILE = DATA_DIR / "ws_token"


def token() -> str:
    try:
        t = _FILE.read_text().strip()
        if len(t) >= 32:
            return t
    except FileNotFoundError:
        pass
    t = secrets.token_urlsafe(32)
    fd = os.open(_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(t)
    _FILE.chmod(0o600)
    return t


def allowed(headers, given: str | None) -> bool:
    expected = token()  # creates the secret if missing, so the window can read it for its next try
    if headers.get("host", "") not in (f"127.0.0.1:{PORT}", f"localhost:{PORT}"):
        return False
    origin = headers.get("origin")
    if origin and not origin.startswith("file://"):  # web pages send http(s) origins, sandboxed frames send "null"
        return False
    return bool(given) and secrets.compare_digest(given.encode(), expected.encode())
