"""Where the pixelfx overlays (template/src/pixelfx) go in a reel. Pure, so it is testable without a render.

Rules: at most pixelfx.max_per_video (default 3); never on the hook scene, never on two neighbouring scenes; confetti / firework on the last scene (the CTA),
coin-collect on a payoff scene that talks about money or bookings, poof on a fix scene. The overlay starts at the spoken word it celebrates.
"""
from __future__ import annotations

import re
import zlib

MONEY = re.compile(r"\b(money|revenue|sales?|paid|profit|bookings?|booked|customers?|leads?|clients?|orders?|enquir\w+|inquir\w+|rupees?|rs)\b|₹|\$", re.I)
SECONDS = {"confetti": 2.4, "firework-burst": 2.4, "coin-collect": 2.2, "poof": 1.2}
Y = {"confetti": 0.62, "firework-burst": 0.42, "coin-collect": 0.5, "poof": 0.5}


def _seed(title: str, i: int) -> int:
    return zlib.crc32(f"{title}:{i}".encode()) % 100000


def _when(words: list[dict], pat: re.Pattern | None, seconds: float, length: float) -> float | None:
    at = None
    for w in words or []:
        if w.get("start") is not None and (pat is None or pat.search(str(w.get("text", "")))):
            at = float(w["start"])
            if pat is not None:
                break
    if at is None:
        at = max(0.3, seconds - length - 0.4)
    return round(min(at, max(0.0, seconds - 0.8)), 3)


def plan(beats: list, seconds: list[float], words: list[list[dict]], graphic: list[bool], cfg: dict, title: str = "") -> dict[int, dict]:
    """beats[i] = beat name of scene i; returns {scene index: fx dict} for build_manifest to append to that scene's fx list."""
    pc = cfg.get("pixelfx") or {}
    n = len(beats)
    if not pc.get("enabled") or n < 3:
        return {}
    cap = int(pc.get("max_per_video", 3))
    out: dict[int, dict] = {}

    def put(i: int, kind: str, pat: re.Pattern | None = None) -> None:
        if len(out) >= cap or i in out or i == 0 or i - 1 in out or i + 1 in out:
            return
        s = seconds[i]
        if s < 2.0:
            return
        d = SECONDS[kind]
        at = max(0.0, min(_when(words[i], pat, s, d), s - d - 0.05))      # the overlay ends inside its scene
        d = round(min(d, s - at - 0.05), 3)
        if d < 0.8:
            return
        out[i] = {"type": "pixel", "effect": kind, "atSecond": round(at, 3), "seconds": d, "seed": _seed(title, i), "y": Y[kind]}

    put(n - 1, "confetti" if _seed(title, 0) % 2 else "firework-burst")
    for i in range(1, n - 1):
        if beats[i] == "payoff" and any(MONEY.search(str(w.get("text", ""))) for w in words[i] or []):
            put(i, "coin-collect", MONEY)
            break
    for i in range(1, n - 1):
        if beats[i] == "fix":
            put(i, "poof")
            break
    return out
