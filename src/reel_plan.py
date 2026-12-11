"""The fixed reel plan (config/reel_plan.json): for the dates listed there, the reels use these hand-written scripts instead of a script the pipeline writes.

Slot 1 = the Daily draft's reel, slot 2 = the Second reel. A date that is not in the file, a slot that is missing or a script that fails the checks below
returns None, and the pipeline writes its own script exactly as before, so the plan can never stop a day."""
from __future__ import annotations

import json
import re
from pathlib import Path

PATH = Path(__file__).resolve().parent.parent / "config" / "reel_plan.json"
BEATS = ("pain", "poke", "rehook", "fix", "payoff", "recap", "cta")


def _load() -> dict:
    try:
        return json.loads(PATH.read_text(encoding="utf-8")).get("days", {})
    except Exception:
        return {}


def problems(entry: dict) -> list[str]:
    """What is wrong with one plan entry (empty = usable). Same word rules as the video stage so a bad script is caught before any paid work."""
    m = entry.get("master_script") or {}
    beats = m.get("beats") or []
    out = []
    names = [b.get("beat") for b in beats]
    if not beats or names[0] != "pain" or names[-1] != "cta" or any(n not in BEATS for n in names):
        out.append(f"beats must start with pain, end with cta and use only {BEATS}: got {names}")
    if not re.fullmatch(r"[A-Z]{2,12}", str((m.get("marketing") or {}).get("keyword") or "")):
        out.append("marketing.keyword must be one ALL-CAPS word")
    for b in beats:
        if not str(b.get("line") or "").strip():
            out.append(f"{b.get('beat')}: empty line")
    try:                                              # the exact gate the video stage runs before any voice or render work
        import sys
        root = str(Path(__file__).resolve().parent.parent / "video-agent")
        if root not in sys.path:
            sys.path.append(root)
        from agent import master_script
        out += master_script.pronunciation_problems(m)
    except ImportError:                               # the video code is not on this runner: skip only this extra check
        pass
    return out


def get(day: str, slot: int) -> dict | None:
    """The plan entry {"id","hook_type","service","master_script"} for this date and slot (1 or 2), or None."""
    reels = _load().get(day) or []
    if slot < 1 or slot > len(reels):
        return None
    e = reels[slot - 1]
    bad = problems(e)
    if bad:
        print(f"reel plan {day} slot {slot} ignored: {'; '.join(bad)[:300]}")
        return None
    return e
