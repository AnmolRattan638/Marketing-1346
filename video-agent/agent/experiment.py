"""One variable at a time. Every reel's OPENING is an experiment arm, everything else (length, voice, look rules) stays the same, so Instagram's numbers can be read:

    proof   the real WhatsApp screenshot full-size with the orbit on frame 1, he appears on the twist
    phone   the breaking phone
    slam    no phone, words only
    zig     one word per line, an arrow at him

The arm rotates per reel (the arm after the last one in state/experiments.json; if that file is gone the day number picks). Force one with the REEL_HOOK_ARM env var or config.json -> experiment.arm.
Each run writes experiment.json next to the video (arm, words, seconds, hook line, proof id) and appends it to state/experiments.json; docs/reel-experiments.md is the sheet where the
Instagram numbers are filled in per reel (3 s hold = 100 - skip rate, average watch, saves).
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

ARMS = ("proof", "phone", "slam", "zig")
STATE = Path(__file__).resolve().parents[1] / "state" / "experiments.json"


def _load(path: Path) -> list[dict]:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def pick_arm(cfg: dict | None = None, state: Path = STATE, today: date | None = None) -> str:
    forced = os.getenv("REEL_HOOK_ARM") or ((cfg or {}).get("experiment") or {}).get("arm") or ""
    if forced in ARMS:
        return forced
    from . import classic
    if classic.active(cfg, state=state):            # the old-style test: the old openings only (phone, slam), never the proof-first one
        return ("phone", "slam")[classic.done(state) % 2]
    runs = _load(state)
    last = runs[-1].get("arm") if runs else None
    n = ARMS.index(last) + 1 if last in ARMS else (today or date.today()).toordinal()      # the arm after the last one tried
    return ARMS[n % len(ARMS)]


def record(out_dir: Path, entry: dict, state: Path = STATE) -> None:
    from . import classic
    entry = {"date": date.today().isoformat(), "style": classic.style(), **entry}
    offline = entry.get("topic") == "offline sample"       # test and offline runs must never count in the shared log
    try:
        (out_dir / "experiment.json").write_text(json.dumps(entry, indent=2, ensure_ascii=False), encoding="utf-8")
        if offline and state == STATE:
            return
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(json.dumps((_load(state) + [entry])[-200:], indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass            # the log is a convenience: never fail a reel over it
