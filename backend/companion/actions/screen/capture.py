"""Screenshots."""

import io

import mss
from PIL import Image

from companion.security import privacy


@privacy.guarded("looking at the screen", raising=True)
def screenshot() -> tuple[bytes, int, int]:
    """PNG for the vision model (<=1280px) plus the screen size in POINTS (what mouse events use)."""
    with mss.mss() as s:
        mon = s.monitors[1]
        shot = s.grab(mon)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    img.thumbnail((1280, 1280))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue(), mon["width"], mon["height"]


def screens_differ(png_a: bytes, png_b: bytes, thresh: float = 0.004) -> bool:
    """True if the two screenshots differ by more than `thresh` of pixels (an action that changes nothing probably missed)."""
    import numpy as np

    a = np.asarray(Image.open(io.BytesIO(png_a)).convert("L").resize((320, 200)), dtype=np.int16)
    b = np.asarray(Image.open(io.BytesIO(png_b)).convert("L").resize((320, 200)), dtype=np.int16)
    return float((abs(a - b) > 24).mean()) > thresh
