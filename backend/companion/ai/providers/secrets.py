"""API keys come from environment variables, or from data/provider.env (an owner-only file of KEY=value lines).
Keys are never stored by this program, logged, or sent anywhere except to the provider they belong to."""

import os

from companion.config import DATA_DIR

_FILE = DATA_DIR / "provider.env"
_warned = False


def _from_file() -> dict[str, str]:
    global _warned
    if not _FILE.exists():
        return {}
    if os.name == "posix" and _FILE.stat().st_mode & 0o077:  # readable by others: refuse, like ssh does
        if not _warned:
            print(f"[keys] {_FILE.name} is readable by other users, so it is ignored. Run: chmod 600 {_FILE}", flush=True)
            _warned = True
        return {}
    values = {}
    for line in _FILE.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            name, _, value = line.partition("=")
            values[name.strip()] = value.strip().strip("'\"")
    return values


def get(name: str) -> str:
    return os.environ.get(name) or _from_file().get(name, "")


KEY_NAMES = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "AZURE_OPENAI_API_KEY", "AWS_BEARER_TOKEN_BEDROCK")


def scrub(text: str) -> str:
    """`text` with any configured key removed: a server's error body may echo the request headers."""
    for name in KEY_NAMES:
        value = get(name)
        if len(value) >= 6:
            text = text.replace(value, "[hidden]")
    return text


def require(name: str, provider: str) -> str:
    if value := get(name):
        return value
    raise RuntimeError(f"{provider} needs {name}: set it in the environment or in data/provider.env (chmod 600)")
