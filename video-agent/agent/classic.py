"""The old-style test. Reach fell from ~120-150 views / 55-61% skip (weeks of 16 and 23 Nov) to ~65 views / 82-85% skip (from 30 Nov). Between those weeks the editing and the script
changed in many places at once (#144, #145, #148, #149, #157). Rather than guess which one hurt, the next CLASSIC_REELS reels are made the old way, then everything reverts on its own:

  video   presenter cuts every ~2.4 s (even split, not on words), zoom steps 1.0/1.05/1.1, no cadence pulses, the planner's own transitions, no giant word behind his head,
          no exploding caption, the opening is phone/slam (never the proof-first opening)
  script  the old rotating structures (no counted list), a Hinglish hook is allowed (the CTA stays English)

Switch: config.json -> "classic_test": {"enabled": true, "reels": 5}. Force either way with REEL_STYLE=classic|current. Each reel's experiment entry carries "style", which is
how the count is kept: the 6th reel is automatically the current style again. Pure standard library: src/agents/scriptwriter.py loads this file by path.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
STATE = HERE / "state" / "experiments.json"
CONFIG = HERE / "config.json"


def _json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def done(state: Path = STATE) -> int:
    runs = _json(state, [])
    return sum(1 for r in runs if isinstance(r, dict) and r.get("style") == "classic")


def active(cfg: dict | None = None, state: Path = STATE, config: Path = CONFIG) -> bool:
    forced = os.getenv("REEL_STYLE", "").strip().lower()
    if forced in ("classic", "current"):
        return forced == "classic"
    c = (cfg if cfg is not None else _json(config, {})).get("classic_test") or {}
    return bool(c.get("enabled")) and done(state) < int(c.get("reels", 5))


def style(cfg: dict | None = None) -> str:
    return "classic" if active(cfg) else "current"
