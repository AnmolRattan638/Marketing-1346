"""Element-kit scenes: the animated parts of the imported Locomotion templates (template/src/elements) assembled full-frame from the SCRIPT's own words.

A scene that would otherwise be a heading on an empty screen (layout title / strike / tiles / a plain step) becomes `layout: "kit"` with one recipe:
  rivals   two named places, one of them a competitor    two buildings: yours lights up window by window, the competitor stays dark and gets crossed out
  guest    3-4 items = what a guest types, what they do not find, how it ends    a search bar typing the query, crossed-out rows, a stamp with the outcome
  counter  the script says a number ("850+")        a number rolling up, a bar filling, rising bars with a sparkline
  slots    a booking / room / date scene            options appear, one is picked, a confirm button pops
  toggle   a heading + heading2 pair (two states)   a switch flips from the first word to the second
  journey  3-4 items that happen in order           numbered nodes joined by a dotted line that lights up
  stack    2-5 items, a list                        a card whose rows tick in
  focus    a heading and nothing else               the heading, a line that draws itself, chips or rising bars
Nothing is invented: every text comes from the planner's graphic (heading, items, chips) and every element lands on its spoken word (graphic times).
"""
from __future__ import annotations

import hashlib
import json
import random
import re

from .common import ROOT, log

STATE = ROOT / "state" / "last_kit.json"
RECIPES = ("journey", "stack", "counter", "slots", "toggle", "focus", "rivals", "guest")
ELIGIBLE = ("title", "strike", "tiles", "step")
BOOKING = re.compile(r"\b(book|booking|reserv\w*|slot|room|rooms|date|check[- ]?in|appointment|table)\b", re.I)
NUMBER = re.compile(r"(?<![\w.])(\d[\d,]{0,8})(\+|%|k|K|x)?(?![\w])")
MAX_ITEMS = {"journey": 4, "stack": 5, "slots": 3, "rivals": 2, "guest": 4}
RIVAL = re.compile(r"\b(competitor|competitors|rival|rivals|bagal|baghal|doosre|dusre|paas wale)\b", re.I)
GUEST = re.compile(r"\b(search|google|dhoond\w*|guest|customer|jaanna|dekh\w*)\b", re.I)


def _number(texts: list[str]) -> tuple[int, str, str] | None:
    """The first number the script's own graphic text says: (value, suffix, the text without it)."""
    for t in texts:
        m = NUMBER.search(t or "")
        if m:
            v = int(m.group(1).replace(",", ""))
            if 0 < v <= 999999 and (v >= 10 or m.group(2)):       # "step 3" / "5 edits" are counting words, not a figure to roll up
                rest = (t[:m.start()] + t[m.end():]).strip(" :-")
                return v, m.group(2) or "", rest
    return None


def _times(gp: dict, n: int, seconds: float) -> list[float]:
    t = [float(x) for x in ((gp.get("times") or {}).get("items") or [])][:n]
    head = float((gp.get("times") or {}).get("heading", 0.3))
    while len(t) < n:
        t.append(round((t[-1] if t else head + 0.3) + 0.6, 3))
    cap = max(seconds - 0.9, head + 0.6)
    return [round(min(x, cap - (n - 1 - i) * 0.3), 3) for i, x in enumerate(t)]


def choose(gp: dict, narration: str, rng: random.Random, last: str | None) -> str:
    items = [str(x) for x in (gp.get("items") or (gp.get("mock") or {}).get("items") or []) if str(x).strip()]
    head = f"{gp.get('heading') or ''} {gp.get('heading2') or ''}"
    if _number([gp.get("heading") or ""] + items):
        return "counter"
    alltext = " ".join(items) + " " + head + " " + (narration or "")
    if len(items) == 2 and RIVAL.search(alltext):
        return "rivals"
    if len(items) >= 3 and GUEST.search(" ".join(items) + " " + head):
        return "guest"
    if len(items) >= 2 and BOOKING.search(" ".join(items) + " " + head):
        return "slots"
    if gp.get("heading2") and not items:
        return "toggle"
    if len(items) >= 2:
        pool = [r for r in ("journey", "stack") if r != last] or ["journey", "stack"]
        return rng.choice(pool)
    return "focus"


def spec_for(recipe: str, gp: dict, seconds: float) -> dict | None:
    items = [str(x)[:34] for x in (gp.get("items") or (gp.get("mock") or {}).get("items") or []) if str(x).strip()][: MAX_ITEMS.get(recipe, 5)]
    head = str(gp.get("heading") or "").strip()
    if not head:
        return None
    t = gp.get("times") or {}
    heading_at = float(t.get("heading", 0.3))
    spec: dict = {"recipe": recipe, "heading": head[:30], "heading2": str(gp.get("heading2") or "")[:30], "kicker": str(gp.get("kicker") or "")[:40],
                  "chips": [str(c)[:24] for c in (gp.get("chips") or [])][:3], "items": [], "times": {"heading": heading_at, "items": [], "chips": float(t.get("chips", heading_at + 1.5))}}
    if recipe in ("journey", "stack", "slots", "rivals", "guest"):
        if len(items) < (3 if recipe == "guest" else 2):
            return None
        spec["items"] = items
        spec["times"]["items"] = _times(gp, len(items), seconds)
        if recipe == "rivals":
            spec["stamp"] = (spec["chips"][0] if spec["chips"] else "\u2717")[:14]
            spec["chips"] = []
        if recipe == "slots":
            spec["confirm"] = (spec["chips"][0] if spec["chips"] else "OK")[:14]
            spec["confirmAt"] = round(min(spec["times"]["items"][-1] + 0.7, max(seconds - 0.5, 1.0)), 3)
            spec["chips"] = []
    elif recipe == "counter":
        found = _number([head] + [str(x) for x in (gp.get("items") or (gp.get("mock") or {}).get("items") or [])])
        if not found:
            return None
        spec["value"], suffix, rest = found
        spec["suffix"] = suffix if suffix in ("+", "%", "x") else ("K" if suffix.lower() == "k" else "")
        spec["label"] = (rest or spec["kicker"] or "")[:24]
        spec["heading"] = head[:30] if not NUMBER.fullmatch(head.strip()) else (spec["kicker"] or head)[:30]
    elif recipe == "toggle":
        if not spec["heading2"]:
            return None
        spec["off"], spec["on"] = head[:22], spec["heading2"][:22]
        spec["heading"], spec["heading2"] = "", ""
    return spec


def apply(graphics: dict, voiced: list, cfg: dict, seed: str) -> list[dict]:
    """Turn up to max_per_video eligible graphic scenes of `graphics` (sid -> props) into kit scenes, in place. Returns [{scene, recipe}]."""
    kc = cfg.get("kit") or {}
    if not kc.get("enabled", True) or not graphics:
        return []
    rng = random.Random(int(hashlib.sha256(("kit|" + seed).encode()).hexdigest(), 16))
    force = kc.get("force_recipe")
    done: list[dict] = []
    last = None
    for idx, (sid, sc, seconds, _mp3, _words) in enumerate(voiced):
        gp = graphics.get(sid)
        if not gp or gp.get("layout") not in ELIGIBLE or len(done) >= int(kc.get("max_per_video", 4)) or seconds < 2.6:
            continue
        mock = gp.get("mock") or {}
        if mock.get("type") in ("proof", "chat", "maps", "gauge", "follow", "browser", "terminal", "comment", "file") or (sc.get("graphic") or {}).get("hook_variant"):
            continue                                     # real proofs and device mock-ups keep their own picture
        recipe = force if force in RECIPES else choose(gp, sc.get("narration", ""), rng, last)
        spec = spec_for(recipe, gp, seconds)
        if not spec:
            spec = spec_for("focus", gp, seconds)
            recipe = "focus"
        if not spec:
            continue
        times = spec["times"]
        cues = [{"type": "pop", "atSecond": round(times["heading"] + 0.05, 3), "volume": 0.5}]
        cues += [{"type": "click", "atSecond": round(x + 0.02, 3), "volume": 0.28} for x in times["items"][:3]]
        gp.update({"layout": "kit", "kit": spec, "mock": None, "items": [], "chips": []})
        gp["sfx"] = [c for c in cues if 0 <= c["atSecond"] < seconds - 0.1]
        done.append({"scene": sid, "recipe": recipe})
        last = recipe
    if done:
        log("kit: " + ", ".join(f"{d['scene']}={d['recipe']}" for d in done))
    return done
