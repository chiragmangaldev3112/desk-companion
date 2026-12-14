"""Splitting and cleaning reply text before it is spoken."""

import re

_SENT = re.compile(r"(?<=[.!?…।])\s+|\n+")


_TAG = re.compile(r"\[(neutral|happy|sad|angry|surprised)\]", re.I)


def split_ready(buf: str) -> tuple[list[str], str]:
    """Split buffer into complete sentences + remainder (still-growing sentence)."""
    parts = _SENT.split(buf)
    if len(parts) == 1:
        return [], buf
    return [p for p in parts[:-1] if p.strip()], parts[-1]


_MDLINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


_URL = re.compile(r"https?://\S+|www\.\S+")


def clean_for_speech(t: str) -> str:
    """Strip markdown/URLs/symbols so the voice never reads them out."""
    t = _MDLINK.sub(r"\1", t)
    t = _URL.sub("", t)
    t = re.sub(r"[*_`#>|~]+", "", t)
    t = re.sub(r"\(\s*\)|\[\s*\]", "", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def eager_split(buf: str, min_len: int = 26) -> tuple[str, str] | None:
    """First chunk only: cut at a comma/dash once there is enough text so speech starts earlier. -> (head, tail) or None"""
    if len(buf) < min_len + 6:
        return None
    cut = max((m.end() for m in re.finditer(r"[,;:—–]\s|\s-\s|[،]\s", buf) if m.end() >= min_len), default=0)
    return (buf[:cut].strip(), buf[cut:]) if cut and buf[:cut].strip() else None


def extract_emotion(sentence: str, current: str) -> tuple[str, str]:
    m = _TAG.search(sentence)
    emo = m.group(1).lower() if m else current
    return _TAG.sub("", sentence).strip(), emo


_DEVA = re.compile(r"[\u0900-\u097F]")


def has_hindi(t: str) -> bool:
    return bool(_DEVA.search(t))
