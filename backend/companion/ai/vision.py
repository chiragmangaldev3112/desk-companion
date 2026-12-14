"""Screen vision: capture -> downscale -> local VLM via Ollama, streamed."""

import base64
import io

import mss
from PIL import Image

from companion.ai import ollama
from companion.config import VISION_MODEL
from companion.security import privacy

MAX_SIDE = 1024  # smaller image = faster time-to-first-token


@privacy.guarded("looking at the screen", raising=True)
def capture_png(max_side: int = MAX_SIDE) -> bytes:
    with mss.mss() as sct:
        mon = sct.monitors[1]
        shot = sct.grab(mon)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=False)
    return buf.getvalue()


async def describe(question: str = "", png: bytes | None = None):
    """Async generator yielding text chunks of the VLM's answer."""
    png = png or capture_png()
    prompt = question or "Briefly describe what is on screen. Quote any visible code, errors or terminal output precisely."
    message = {"role": "user", "content": prompt, "images": [base64.b64encode(png).decode()]}
    # keep_alive 20s: free the vision model's ~2 GB right after looking
    body = ollama.request(VISION_MODEL, [message], stream=True, keep_alive="20s", options={"temperature": 0.2, "num_predict": 300})
    async for reply in ollama.stream_chat(body, timeout=120):
        if text := reply.get("content"):
            yield text
