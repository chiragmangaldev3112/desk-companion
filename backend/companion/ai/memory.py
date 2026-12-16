"""Local semantic memory: encrypted JSON store + Ollama embeddings + cosine search. Fully offline."""

import json
import os
import threading
import time

import numpy as np
from cryptography.fernet import Fernet

from companion.ai import ollama
from companion.config import DATA_DIR, EMBED_MODEL

_PATH = DATA_DIR / "memory.json"
_lock = threading.Lock()


def _embed(text: str) -> list[float] | None:
    try:
        return ollama.embed(EMBED_MODEL, text)
    except Exception:  # Ollama down or model missing: search falls back to keywords
        return None


SERVICE = "desk-companion-memory"


def _keychain_key() -> bytes:
    return resolve_key()


def resolve_key() -> bytes:
    """The encryption key lives in the macOS Keychain (the OS credential store elsewhere), never next to the data."""
    try:
        import keyring
        import keyring.errors
    except ImportError:
        return _file_key()
    try:
        k = keyring.get_password(SERVICE, "key")
        if not k:
            k = Fernet.generate_key().decode()
            keyring.set_password(SERVICE, "key", k)
        return k.encode()
    except keyring.errors.NoKeyringError:  # no credential store (for example a Linux desktop without a keyring service)
        return _file_key()  # any other error is not this: it must not create a second key beside the stored one


def _file_key() -> bytes:
    """Fallback: an owner-only key file. Weaker than the OS store, because anything running as you can read it."""
    path = DATA_DIR / "memory.key"
    if not path.exists():
        print("[memory] no OS credential store found; keeping the key in data/memory.key", flush=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(Fernet.generate_key())
    return path.read_bytes().strip()


class Memory:
    """Facts are encrypted on disk. Loaded on first use. No key -> nothing is written in plain text."""

    def __init__(self, path=_PATH, embed=_embed, key=None):
        self.path, self.embed, self._key = path, embed, key
        self._items: list[dict] | None = None
        self.locked = False  # an unreadable file is left untouched

    def _fernet(self) -> Fernet:
        return Fernet((self._key or _keychain_key)())

    @property
    def items(self) -> list[dict]:
        if self._items is None:
            self._items = self._load()
        return self._items

    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        raw = self.path.read_bytes()
        try:
            if raw.lstrip().startswith(b"["):  # written by an older version in plain text: encrypt it now
                items = json.loads(raw)
                self._write(items)
                return items
            return json.loads(self._fernet().decrypt(raw))
        except Exception as e:
            self.locked = True
            print(f"[memory] could not unlock the memory file ({type(e).__name__}); leaving it untouched", flush=True)
            return []

    def _write(self, items: list[dict]):
        data = self._fernet().encrypt(json.dumps(items).encode())
        tmp = self.path.with_suffix(".tmp")
        tmp.touch(mode=0o600)
        tmp.chmod(0o600)
        tmp.write_bytes(data)
        tmp.replace(self.path)

    def _save(self):
        if self.locked:
            raise RuntimeError("the memory file cannot be unlocked, so nothing was saved")
        self._write(self.items)

    def add(self, text: str, kind: str = "fact") -> dict:
        text = text.strip()
        with _lock:
            for it in self.items:  # exact-duplicate guard
                if it["text"].lower() == text.lower():
                    return it
            item = {"id": int(time.time() * 1000), "text": text, "kind": kind, "vec": self.embed(text)}
            self.items.append(item)
            try:
                self._save()
            except Exception:
                self.items.pop()
                raise
            return item

    def search(self, query: str, k: int = 4, min_score: float = 0.35) -> list[dict]:
        if not self.items:
            return []
        q = self.embed(query)
        if q is None:  # embeddings unavailable -> keyword fallback
            words = set(query.lower().split())
            scored = [(len(words & set(i["text"].lower().split())), i) for i in self.items]
            return [dict(text=i["text"], score=float(s)) for s, i in sorted(scored, key=lambda x: -x[0])[:k] if s]
        qv = np.array(q)
        out = []
        for it in self.items:
            if not it.get("vec"):
                continue
            v = np.array(it["vec"])
            s = float(qv @ v / (np.linalg.norm(qv) * np.linalg.norm(v) + 1e-9))
            if s >= min_score:
                out.append({"text": it["text"], "score": round(s, 3)})
        return sorted(out, key=lambda x: -x["score"])[:k]

    def forget_all(self):
        with _lock:
            self.items.clear()
            self._save()
