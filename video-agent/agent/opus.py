"""Opus motions as full-frame scenes, filled from the SCRIPT's own words (template/src/opus, catalog in opus_data/opus_motions.json).

Only motions whose every visible text can come from the planner's graphic (heading, kicker, items, chips) are mapped; anything that would need an invented price,
rating or figure (hotel-rating-card, checkout-steps, funnel-conversion ...) is not wired in. Recipes:
  myth      2 items + a myth/fact cue     myth-vs-fact       the claim, stamped GALAT, then the correction, stamped SACH
  calendar  2+ items about booking        appointment-booking-calendar   a month, a day and a time get picked, a confirm button is pressed
  steps     2-4 items in order            step-process-numbered          numbered steps joined by a curve
Colours are painted from the reel's palette by the renderer (OpusScene), fonts are the template's own. Runs before kit.py, which takes the scenes left over.
"""
from __future__ import annotations

import calendar as _cal
import hashlib
import json
import random
import re
from datetime import date

from .common import ROOT, log
from .kit import BOOKING, NUMBER, _number, _times

CATALOG = ROOT / "opus_data" / "opus_motions.json"
IDS = {"myth": "myth-vs-fact", "calendar": "appointment-booking-calendar", "steps": "step-process-numbered"}
FRAMES = {"myth": 180, "calendar": 240, "steps": 270}
MIN_SECONDS = {"myth": 4.5, "calendar": 5.0, "steps": 4.5}
ELIGIBLE = ("title", "strike", "tiles", "step")
MYTH = re.compile(r"\b(myth|myths|galat\w*|jhooth\w*|jhuth\w*|sach\w*|asli|reality|fact)\b", re.I)
ICONS = ("user", "target", "gear", "chart", "check")
UNAVAILABLE = {1, 2, 8, 9}


def _colors(motion: str) -> list[str]:
    try:
        return next(m["colorProps"] for m in json.loads(CATALOG.read_text()) if m["id"] == motion)
    except Exception:
        return []


def _items(gp: dict) -> list[str]:
    return [str(x).strip() for x in (gp.get("items") or (gp.get("mock") or {}).get("items") or []) if str(x).strip()]


def choose(gp: dict, narration: str, seconds: float, rng: random.Random) -> str | None:
    items = _items(gp)
    head = f"{gp.get('heading') or ''} {gp.get('heading2') or ''}"
    if _number([gp.get("heading") or ""] + items):
        return None                                           # a figure is the counter's job
    pool = []
    if len(items) == 2 and MYTH.search(head + " " + " ".join(items)):
        return "myth" if seconds >= MIN_SECONDS["myth"] else None
    if len(items) >= 2 and BOOKING.search(" ".join(items) + " " + head) and seconds >= MIN_SECONDS["calendar"]:
        pool.append("calendar")
    if 2 <= len(items) <= 4 and seconds >= MIN_SECONDS["steps"]:
        pool.append("steps")
    return rng.choice(pool) if pool else None


def _pick_day(year: int, month: int) -> int:
    for d in range(10, _cal.monthrange(year, month)[1] + 1):
        if d not in UNAVAILABLE and date(year, month, d).weekday() < 5:
            return d
    return 17


def _speed(frames: int, seconds: float, start: float) -> float:
    return round(max(1.0, frames / max(30.0, (seconds - start - 0.3) * 30)), 3)


def spec_for(recipe: str, gp: dict, seconds: float, today: date | None = None) -> dict | None:
    items = _items(gp)
    head = str(gp.get("heading") or "").strip()
    if not head or len(items) < 2:
        return None
    t = gp.get("times") or {}
    start = max(0.0, float(t.get("heading", 0.3)) - 0.1)
    start_f = round(start * 30)
    chips = [str(c).strip() for c in (gp.get("chips") or []) if str(c).strip()]
    if recipe == "myth":
        props = {"myth": items[0][:70], "fact": items[1][:110], "mythLabel": "MYTH", "factLabel": "FACT", "stampText": "GALAT", "factStamp": "SACH",
                 "startAt": start_f, "speed": _speed(FRAMES["myth"], seconds, start)}
    elif recipe == "calendar":
        d = today or date.today()
        props = {"title": head[:30], "subtitle": str(gp.get("kicker") or "")[:40], "year": d.year, "month": d.month, "selectedDay": _pick_day(d.year, d.month),
                 "serviceTitle": items[0][:30], "confirmLabel": (chips[0] if chips else "OK")[:16], "confirmedTitle": (items[-1] if len(items) >= 3 else head)[:26],
                 "confirmedNote": "", "startAt": start_f, "speed": _speed(FRAMES["calendar"], seconds, start)}
    elif recipe == "steps":
        items = items[:4]
        stag = max(14, min(36, int(((seconds - start - 1.6) * 30) / max(1, len(items)))))
        props = {"title": head[:28], "steps": [{"title": s[:26], "text": "", "icon": ICONS[i % len(ICONS)]} for i, s in enumerate(items)], "startAt": start_f, "stagger": stag}
    else:
        return None
    return {"id": IDS[recipe], "recipe": recipe, "props": props, "colorProps": _colors(IDS[recipe])}


def apply(graphics: dict, voiced: list, cfg: dict, seed: str) -> list[dict]:
    """Turn up to max_per_video eligible graphic scenes into Opus scenes, in place. Returns [{scene, recipe}]."""
    oc = cfg.get("opus") or {}
    if not oc.get("enabled", True) or not graphics:
        return []
    rng = random.Random(int(hashlib.sha256(("opus|" + seed).encode()).hexdigest(), 16))
    done: list[dict] = []
    for sid, sc, seconds, _mp3, _words in voiced:
        gp = graphics.get(sid)
        if not gp or gp.get("layout") not in ELIGIBLE or len(done) >= int(oc.get("max_per_video", 2)):
            continue
        mock = gp.get("mock") or {}
        if mock.get("type") in ("proof", "chat", "maps", "gauge", "follow", "browser", "terminal", "comment", "file") or (sc.get("graphic") or {}).get("hook_variant"):
            continue
        if done and rng.random() < 0.35:
            continue                                          # not every list scene: kit scenes keep the reel varied
        recipe = oc.get("force_recipe") if oc.get("force_recipe") in IDS else choose(gp, sc.get("narration", ""), seconds, rng)
        spec = spec_for(recipe, gp, seconds) if recipe else None
        if not spec:
            continue
        head_at = float((gp.get("times") or {}).get("heading", 0.3))
        cues = [{"type": "pop", "atSecond": round(head_at + 0.05, 3), "volume": 0.5}]
        gp.update({"layout": "opus", "opus": spec, "mock": None, "items": [], "chips": [], "sfx": [c for c in cues if 0 <= c["atSecond"] < seconds - 0.1]})
        done.append({"scene": sid, "recipe": recipe})
    if done:
        log("opus: " + ", ".join(f"{d['scene']}={d['recipe']}" for d in done))
    return done
