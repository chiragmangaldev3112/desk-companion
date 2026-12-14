"""Tests must never drive the developer's real apps (Slack, Teams, browsers) or read their Keychain."""

import subprocess

import pytest

_REAL = subprocess.run
_FORBIDDEN = {"osascript", "open", "security"}


@pytest.fixture(autouse=True)
def _no_real_app_control(monkeypatch):
    def guarded(cmd, *a, **k):
        if isinstance(cmd, (list, tuple)) and cmd and str(cmd[0]) in _FORBIDDEN:
            raise AssertionError(f"test tried to run a real {cmd[0]!r} command: {cmd[:3]}")
        return _REAL(cmd, *a, **k)

    monkeypatch.setattr(subprocess, "run", guarded)


@pytest.fixture(autouse=True)
def _no_real_keychain_or_privacy_setting(monkeypatch, tmp_path):
    """Tests use a throwaway encryption key and their own privacy switch, never the developer's."""
    from cryptography.fernet import Fernet

    from companion.ai import memory
    from companion.security import privacy

    key = Fernet.generate_key()
    monkeypatch.setattr(memory, "_keychain_key", lambda: key)
    monkeypatch.setattr(privacy, "_FILE", tmp_path / "privacy-test.json")
    monkeypatch.delenv("COMPANION_PRIVACY", raising=False)
