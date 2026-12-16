"""Finding a named control, so Atlas can point at it."""


def find_control(els: list[dict], target: str) -> dict | None:
    """The control whose label or value best matches `target` (exact beats prefix beats substring; shorter text wins ties)."""
    want = " ".join(target.lower().split())
    if not want:
        return None
    best, best_score = None, (0, 0)
    for el in els:
        for text in (el.get("label", ""), el.get("value", "")):
            have = " ".join(text.lower().split())
            if not have:
                continue
            rank = 3 if have == want else 2 if have.startswith(want) else 1 if want in have else 0
            if rank and (rank, -len(have)) > best_score:
                best, best_score = el, (rank, -len(have))
    return best


def box(el: dict) -> dict:
    """Top-left corner and size, in screen points."""
    return {"x": el["cx"] - el["w"] / 2, "y": el["cy"] - el["h"] / 2, "w": el["w"], "h": el["h"]}
