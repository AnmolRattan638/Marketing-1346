"""Opus motions as full-frame scenes, filled from the SCRIPT's own words (template/src/opus, catalog in opus_data/opus_motions.json).

Only motions whose every visible text can come from the planner's graphic (heading, kicker, items, chips) are mapped; a figure is drawn only from an EXAMPLE scene (illustrative: the script says "maan lo ..."); anything that would need an invented price,
rating or figure (hotel-rating-card, checkout-steps, funnel-conversion ...) is not wired in. Recipes:
  myth      2 items + a myth/fact cue     myth-vs-fact       the claim, stamped GALAT, then the correction, stamped SACH
  calendar  2+ items about booking        appointment-booking-calendar   a month, a day and a time get picked, a confirm button is pressed
  funnel    3-5 "<number> <label>" items of an EXAMPLE scene (gp.illustrative, a spoken "maan lo" hypothetical)   funnel-conversion   shrinking stages, each landing on its spoken word
  steps     2-4 items in order            step-process-numbered          numbered steps joined by a curve
Timing: every motion runs on its own frame clock; the renderer warps that clock (spec.warp = [[scene frame, motion frame], ...]) so the moments that matter (a step appears, the stamp lands,
the day is picked, the confirm is pressed) fall on the spoken word of the matching item, whatever the length of the scene.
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
from .graphics import _find
from .kit import BOOKING, _number, _times

CATALOG = ROOT / "opus_data" / "opus_motions.json"
EXTRAS = ROOT / "opus_data" / "opus_extras.json"      # hand-written motions adapted from other projects (template/src/opus/extras); never regenerated
IDS = {"funnel": "funnel-conversion", "myth": "myth-vs-fact", "calendar": "appointment-booking-calendar", "steps": "step-process-numbered",
       "underline": "marker-underline-title", "impact": "impact-punch"}      # the last two are the video-shotcraft motions (template/src/opus/extras): they take a heading, not a list
MIN_SECONDS = {"funnel": 5.0, "myth": 4.5, "calendar": 5.0, "steps": 4.5}
ELIGIBLE = ("title", "strike", "tiles", "step")
EXTRA_LAYOUT = {"underline": "title", "impact": "punch"}      # the layout of the planner graphic each shotcraft recipe replaces
MYTH = re.compile(r"\b(myth|myths|galat\w*|jhooth\w*|jhuth\w*|sach\w*|asli|reality|fact)\b", re.I)
ICONS = ("user", "target", "gear", "chart", "check")
UNAVAILABLE = {1, 2, 8, 9}


def _colors(motion: str) -> list[str]:
    try:
        return next(m["colorProps"] for f in (CATALOG, EXTRAS) for m in json.loads(f.read_text()) if m["id"] == motion)
    except Exception:
        return []


def _items(gp: dict) -> list[str]:
    return [str(x).strip() for x in (gp.get("items") or (gp.get("mock") or {}).get("items") or []) if str(x).strip()]


NUM = re.compile(r"\d[\d,]*")


def stages_of(items: list[str]) -> list[dict] | None:
    """'100 guests search' / 'search 100' -> {label, value}: 3-5 stages, a real funnel (each value no bigger than the one before, the last smaller than the first)."""
    out = []
    for it in items[:5]:
        m = NUM.search(it)
        label = " ".join(NUM.sub(" ", it).replace("%", " ").split())[:12]
        if not m or not label:
            return None
        out.append({"label": label, "value": int(m.group(0).replace(",", ""))})
    if len(out) < 3 or any(b["value"] > a["value"] for a, b in zip(out, out[1:])) or out[-1]["value"] >= out[0]["value"] or out[0]["value"] <= 0:
        return None
    return out


def choose(gp: dict, narration: str, seconds: float, rng: random.Random) -> str | None:
    items = _items(gp)
    head = f"{gp.get('heading') or ''} {gp.get('heading2') or ''}"
    if gp.get("illustrative") and stages_of(items) and seconds >= MIN_SECONDS["funnel"]:
        return "funnel"                                       # a spoken hypothetical ("maan lo 100 ... 30 ... 3"): its figures are the picture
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


FPS = 30
# motion-internal frames (speed 1, startAt 0), read from the motions: myth-vs-fact card settled 24, stamp 64 (24 + hold 40), flip 100; calendar day 62, slot 120, confirm 164; steps node i at 22 + 36 i
MYTH_SETTLED, MYTH_STAMP, MYTH_FLIP = 24, 64, 100
CAL_DAY, CAL_SLOT, CAL_CONFIRM = 62, 120, 164
STEP_T0, STEP_PER = 22, 36
FUN_T0, FUN_PER = 10, 15      # funnel-conversion: stage i starts at startAt + 15 i
UNDERLINE_AT, IMPACT_AT = 30, 34      # marker-underline-title: frame the stroke starts; impact-punch: frame of the hit
WORD = re.compile(r"[^\W\d_]+", re.U)
TAIL = 1.3        # seconds the last moment needs to finish before the scene ends


def warp_for(anchors: list[tuple[float, float]], head_at: float, min_gap: float = 0.2) -> list[list[float]]:
    """[(spoken second, motion frame)] -> [[scene frame, motion frame]]: strictly increasing, with the motion's first frame (0) placed just before its first moment."""
    first_t, first_f = anchors[0]
    start = max(0.1, min(head_at, first_t - (first_f / FPS) * 0.5))
    pts = [(start, 0.0)] + list(anchors)
    out: list[tuple[float, float]] = []
    for t, f in pts:
        if out and t < out[-1][0] + min_gap:
            t = out[-1][0] + min_gap
        out.append((t, f))
    return [[round(t * FPS, 2), round(f, 2)] for t, f in out]


def spec_for(recipe: str, gp: dict, seconds: float, today: date | None = None) -> dict | None:
    items = _items(gp)
    head = str(gp.get("heading") or "").strip()
    if not head or len(items) < 2:
        return None
    t = gp.get("times") or {}
    head_at = float(t.get("heading", 0.3))
    chips = [str(c).strip() for c in (gp.get("chips") or []) if str(c).strip()]
    if recipe == "funnel":
        stages = stages_of(items)
        if not stages or not gp.get("illustrative"):
            return None
        it = _times(gp, len(stages), seconds - 0.4)
        anchors = [(it[i], FUN_T0 + FUN_PER * i) for i in range(len(stages))]
        props = {"title": head[:28], "subtitle": str(gp.get("kicker") or "")[:40], "stages": stages, "summaryLabel": "Overall", "startAt": FUN_T0, "speed": 1}
    elif recipe == "myth":
        it = _times(gp, 2, seconds - 0.4)
        stamp_t = max(it[0] + 0.3, it[1] - (MYTH_FLIP - MYTH_STAMP) / FPS)
        anchors = [(it[0], MYTH_SETTLED), (stamp_t, MYTH_STAMP), (it[1], MYTH_FLIP)]
        props = {"myth": items[0][:70], "fact": items[1][:110], "mythLabel": "MYTH", "factLabel": "FACT", "stampText": "GALAT", "factStamp": "SACH", "startAt": 0, "speed": 1}
    elif recipe == "calendar":
        d = today or date.today()
        n = min(len(items), 3)
        it = _times(gp, n, seconds - 0.4)
        anchors = [(it[0], CAL_DAY), (it[1], CAL_SLOT if n >= 3 else CAL_CONFIRM)] + ([(it[2], CAL_CONFIRM)] if n >= 3 else [])
        props = {"title": head[:30], "subtitle": str(gp.get("kicker") or "")[:40], "year": d.year, "month": d.month, "selectedDay": _pick_day(d.year, d.month),
                 "serviceTitle": items[0][:30], "confirmLabel": (chips[0] if chips else "OK")[:16], "confirmedTitle": (items[-1] if len(items) >= 3 else head)[:26],
                 "confirmedNote": "", "startAt": 0, "speed": 1}
    elif recipe == "steps":
        items = items[:4]
        it = _times(gp, len(items), seconds - 0.4)
        anchors = [(it[i], STEP_T0 + STEP_PER * i) for i in range(len(items))]
        props = {"title": head[:28], "steps": [{"title": x[:26], "text": "", "icon": ICONS[i % len(ICONS)]} for i, x in enumerate(items)], "startAt": 0, "stagger": STEP_PER}
    else:
        return None
    warp = warp_for(anchors, head_at)
    if warp[-1][0] / FPS > seconds - 0.5:
        return None                                              # the last moment would be cut off: leave the scene to the kit
    return {"id": IDS[recipe], "recipe": recipe, "props": props, "warp": warp, "colorProps": _colors(IDS[recipe])}


def _spoken(words: list[dict], word: str, fallback: float) -> float:
    t = _find(words, word)
    return float(t) if t is not None else fallback


def extra_spec(recipe: str, gp: dict, words: list[dict], seconds: float) -> dict | None:
    """marker-underline-title / impact-punch from a title / punch graphic: the heading's own words, timed to the moment the key word is spoken. None = leave the scene to the kit."""
    head = str(gp.get("heading") or "").strip()
    if not head or _number([head]) or gp.get("mock"):
        return None
    toks = WORD.findall(head)
    head_at = float((gp.get("times") or {}).get("heading", 0.3))
    kicker = str(gp.get("kicker") or "").strip()
    if recipe == "underline":
        cand = [w for w in toks if len(w) >= 4]
        if len(toks) < 2 or not cand or seconds < 3.0:
            return None
        mark = max(cand, key=len)
        at = _spoken(words, mark, head_at + 0.3)
        if seconds - at < 0.9:
            return None
        i = head.lower().find(mark.lower())
        props = {"lead": head[:i].strip(), "mark": head[i:i + len(mark)], "tail": head[i + len(mark):].strip(), "subtitle": kicker[:40], "font": "sans", "size": 112, "underlineAt": UNDERLINE_AT}
        anchors = [(at, UNDERLINE_AT)]
    elif recipe == "impact":
        if len(toks) != 1 or len(toks[0]) > 12 or seconds < 3.0:
            return None
        at = _spoken(words, toks[0], head_at + 0.2)
        if seconds - at < 1.0:
            return None
        props = {"word": toks[0], "caption": kicker[:40], "font": "display", "size": 190, "impactAt": IMPACT_AT}
        anchors = [(at, IMPACT_AT)]
    else:
        return None
    return {"id": IDS[recipe], "recipe": recipe, "props": props, "warp": warp_for(anchors, head_at), "colorProps": _colors(IDS[recipe])}


def apply_extras(graphics: dict, voiced: list, cfg: dict, rng: random.Random) -> list[dict]:
    """The shotcraft motions on scenes the list recipes left alone: at most extras.underline marker titles and extras.impact punches per video (default 1 each), never on the hook, a proof or a device mock-up."""
    left = {k: int((cfg.get("opus") or {}).get("extras", {}).get(k, 1)) for k in EXTRA_LAYOUT}
    done: list[dict] = []
    for n, (sid, sc, seconds, _mp3, words) in enumerate(voiced):
        gp = graphics.get(sid)
        if not gp or n == 0 or (sc.get("graphic") or {}).get("hook_variant"):
            continue
        for recipe, layout in EXTRA_LAYOUT.items():
            if left[recipe] <= 0 or gp.get("layout") != layout or rng.random() < 0.25:
                continue
            spec = extra_spec(recipe, gp, words or [], seconds)
            if not spec:
                continue
            at = spec["warp"][1][0] / FPS
            cue = {"type": "impact", "atSecond": round(at + 0.02, 3), "volume": 0.6} if recipe == "impact" else {"type": "pop", "atSecond": round(at + 0.05, 3), "volume": 0.45}
            gp.update({"layout": "opus", "opus": spec, "mock": None, "items": [], "chips": [], "sfx": [cue]})
            left[recipe] -= 1
            done.append({"scene": sid, "recipe": recipe})
            break
    return done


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
        marks = [w[0] / FPS for w in spec["warp"][1:]]                # the spoken moments: a pop on the first, a click on the rest
        cues = [{"type": "pop", "atSecond": round(marks[0] + 0.05, 3), "volume": 0.5}] + [{"type": "click", "atSecond": round(m + 0.02, 3), "volume": 0.28} for m in marks[1:4]]
        gp.update({"layout": "opus", "opus": spec, "mock": None, "items": [], "chips": [], "sfx": [c for c in cues if 0 <= c["atSecond"] < seconds - 0.1]})
        done.append({"scene": sid, "recipe": recipe})
    done += apply_extras(graphics, voiced, cfg, rng)
    if done:
        log("opus: " + ", ".join(f"{d['scene']}={d['recipe']}" for d in done))
    return done
