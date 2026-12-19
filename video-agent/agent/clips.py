"""The presenter's clip library. You shoot a few short clips of the masked character (see the shoot guide), named  type_angle_take.mp4  (explain_F_01.mp4, pointr_L_02.mp4 ...).
This module reads them, cuts each into ~3 s slots (no files are cut: the renderer plays a slot straight from the source), and lays slots under the reel so that

* the clip type matches what is being said (a question gets the head-tilt clip, a call to action the point-down clip, a pain point the serious clip ...),
* a slot is never used twice in one reel, and the same source clip is never used on two cuts in a row,
* the angle alternates (front / left / right) and every cut has its own zoom and a small speed change, so it reads as an editor's jump cut.

The clips are private: they are read from a private checkout (assets/avatar-private, fetched by the workflow with a token) or, for local tests, assets/avatar/clips."""
from __future__ import annotations

import random
import re
import shutil
import subprocess
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from . import classic
from .common import ROOT, WORK

SLOT = 3.2          # seconds of source per slot
EDGE = 0.3          # the first / last moments of a clip are the rest pose: never used as a cut point
ZOOMS = (1.0, 1.14, 1.28)
RATES = (0.95, 1.0, 1.05)
TYPES = ("explain", "question", "excited", "pointr", "pointl", "pointdown", "leanin", "pain", "agree", "count", "hook", "but", "idle")
ACTION = {"question", "excited", "pointr", "pointl", "pointdown", "leanin", "pain", "agree", "count", "hook", "but"}   # the gesture is in the middle of the clip
FALLBACK = {"pointl": ("pointr",), "pointr": ("pointl",), "hook": ("excited", "leanin"), "count": ("agree", "explain"), "but": ("question", "explain"), "pain": ("leanin", "explain"),
            "agree": ("explain",), "excited": ("explain",), "leanin": ("explain",), "question": ("explain",), "pointdown": ("pointr", "explain"), "idle": ("explain",), "explain": ("idle",)}
NAME = re.compile(r"^(?P<type>[a-z]+)_(?P<angle>[FLR])_(?P<take>\d+)\.(?:mp4|webm)$", re.I)
ALPHA_ZOOMS_CLASSIC = (1.0, 1.05, 1.1)      # before #144 (agent/classic.py)
ALPHA_ZOOMS = (1.0, 1.07, 1.14)    # a small presenter under a full-screen picture: a small punch-in only, a big one would cover the picture
HOOK_ZOOMS = (1.0, 1.06, 1.12)     # the opening: the headline sits right above his head, so the zoom stops short of it
CLOSE_ZOOMS = (1.0, 1.25, 1.5)     # a big presenter (not the opening): a real zoom toward his face (with the slow push-in on top the head fills the upper half); the captions move to his chest
FRONT_ONLY = True                 # front-facing clips only (side angles look stiff and make the head jump between cuts)


@dataclass(frozen=True)
class Clip:
    path: Path
    type: str
    angle: str
    take: int
    seconds: float

    @property
    def name(self) -> str:
        return self.path.name


def folder() -> Path | None:
    """Where the clips are: the private checkout first, then a local folder (tests, or a machine that has them)."""
    for p in (ROOT / "assets" / "avatar-private" / "alpha", ROOT / "assets" / "avatar-private" / "clips", ROOT / "assets" / "avatar-private", ROOT / "assets" / "avatar" / "clips"):
        if p.is_dir() and any(NAME.match(x.name) for x in (*p.glob("*.mp4"), *p.glob("*.webm"))):
            return p
    return None


def _seconds(p: Path) -> float:
    try:
        return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)], capture_output=True, text=True, timeout=30).stdout.strip())
    except Exception:
        return 0.0


def library() -> list[Clip]:
    f = folder()
    out = []
    for p in sorted((*f.glob("*.mp4"), *f.glob("*.webm"))) if f else []:
        m = NAME.match(p.name)
        if not m or m["type"].lower() not in TYPES:
            continue
        s = _seconds(p)
        if s >= SLOT / 2 + 2 * EDGE:
            out.append(Clip(p, m["type"].lower(), m["angle"].upper(), int(m["take"]), s))
    if FRONT_ONLY and any(c.angle == "F" for c in out):
        out = [c for c in out if c.angle == "F"]
    return out


def slots(c: Clip) -> list[float]:
    """Start seconds of the slots inside a clip, never in the rest pose at either end. Gesture clips: the middle slot comes first (the gesture is there)."""
    n = max(1, int((c.seconds - 2 * EDGE) // SLOT))
    s = [round(EDGE + k * ((c.seconds - 2 * EDGE - SLOT) / max(1, n - 1) if n > 1 else 0), 2) for k in range(n)]
    s = [min(x, max(0.0, c.seconds - SLOT - 0.05)) for x in s]
    if c.type in ACTION and n > 1:
        mid = n // 2
        s = [s[mid]] + [x for i, x in enumerate(s) if i != mid]
    return s


# what is said -> which clip. Order matters: the first rule that matches and has clips wins.
RULES = [
    ("question", re.compile(r"\?\s*$|^\s*(kya|kyun|kyu|kaise|kab|kaun|kitn\w+|क्या|क्यों|कैसे)\b|did you know|pata hai", re.I)),
    ("count", re.compile(r"\b(step\s*\d|steps?|three|teen|3|2|two|do|1|ek|pehla|doosra|teesra|first|second|third)\b.*\b(things?|steps?|tarike|cheezein|reasons?|points?|baatein)\b|\b\d\s*(things|steps|tarike|reasons)\b", re.I)),
    ("but", re.compile(r"\b(but|lekin|magar|par|however|asli|sach ye|sach yeh|truth|asal mein|asal me)\b", re.I)),
    ("pain", re.compile(r"\b(nahi|nuksan|loss|miss|problem|dikkat|waste|barbad|kho|gaya|lose|losing|ignore|bhool|mushkil|thak)\w*", re.I)),
    ("leanin", re.compile(r"\b(secret|raaz|rahasya|yaad rakh|sabse zaroori|important|dhyan|ek baat|most people|zyada log)\b", re.I)),
    ("agree", re.compile(r"\b(proof|result|study|research|data|case study|exactly|bilkul|sach|tested|verified)\b", re.I)),
    ("excited", re.compile(r"\b(free|double|10x|\d+\s*(x|percent|%)|zyada|badh|boost|grow|jackpot|mazaa|kamaal)\b", re.I)),
]
FULL = ("chat", "site", "ba", "tpl", "kit", "opus", "avatar", "hook")      # a picture fills the screen: the presenter shrinks / hides


def intent(text: str, i: int, n: int, layout: str | None, have: set[str]) -> str:
    """The clip type for one scene (the first cut of it). Later cuts of a long scene alternate explain / idle."""
    want = "explain"
    t = text or ""
    if i == n - 1 or re.search(r"\bcomment\b|कमेंट|comment mein|dm mein", t, re.I):
        want = "pointdown"
    elif i == 0:
        want = "hook"
    else:
        for typ, rx in RULES:
            if typ in have and rx.search(t):
                want = typ
                break
        else:
            if layout in ("step", "strike") and "pointr" in have:
                want = "pointr"
            elif layout in FULL and "idle" in have:
                want = "idle"
    for cand in (want, *FALLBACK.get(want, ()), "explain", "idle"):
        if cand in have:
            return cand
    return next(iter(have)) if have else "explain"


CUT_SECONDS = 1.5


def cut_points(words: list[dict] | None, frames: int, fps: int, n: int) -> list[int]:
    """n+1 frame offsets inside a scene (first 0, last = frames). With spoken words the cuts land in the pause right after the word nearest to each even
    split, so a cut never falls inside a word; without words the split is even."""
    even = [int(k * frames / n) for k in range(n + 1)]
    if n < 2 or not words:
        return even
    ends = sorted(int(float(w.get("end", 0)) * fps) for w in words if w.get("end") is not None)
    out = [0]
    for k in range(1, n):
        near = [e for e in ends if out[-1] + int(0.8 * fps) <= e <= frames - int(0.8 * fps)]
        pick = min(near, key=lambda e: abs(e - even[k])) if near else even[k]
        out.append(pick if abs(pick - even[k]) <= int(0.6 * fps) else even[k])
    out.append(frames)
    return out if all(b > a for a, b in zip(out, out[1:])) else even


PRESENTER_BEATS = ("rehook", "cta")


def plan(texts: list[str], layouts: list[str | None], frames: list[int], fps: int, lib: list[Clip], seed: str = "", beats: list[str | None] | None = None, words: list[list[dict]] | None = None) -> list[dict]:
    """Cuts for the whole reel: [{f, n, src, from, rate, zoom, angle, type, frame}] in global frames. Pure and deterministic for a given seed (the date by default)."""
    if not lib:
        return []
    rng = random.Random(seed or date.today().isoformat())
    by: dict[str, list[Clip]] = {}
    for c in lib:
        by.setdefault(c.type, []).append(c)
    have = set(by)
    used: set[tuple[str, float]] = set()
    uses: dict[tuple[str, float], int] = {}
    last_clip, last_angle, zi = "", "", rng.randrange(3)
    cuts: list[dict] = []
    start = 0
    old_style = classic.active()                  # the old-style test: even cuts every ~2.4 s, the old zoom steps
    zooms = ALPHA_ZOOMS_CLASSIC if old_style else ALPHA_ZOOMS
    for i, (text, lay, fr) in enumerate(zip(texts, layouts, frames)):
        secs = fr / fps
        alpha_lib = lib[0].path.suffix.lower() == ".webm"
        n_cuts = max(1, round(secs / CUT_SECONDS)) if alpha_lib and not old_style else max(1, -(-int(secs * 10) // 24))      # presenter in front of graphics: a cut about every 1.5 s; footage clips: ceil(secs / 2.4)
        if i == len(texts) - 1 and secs <= 4.6:
            n_cuts = 1                                          # the call to action is one clean point-down cut
        want = intent(text, i, len(texts), lay, have)
        for k in range(n_cuts):
            typ = want if (k == 0 and want != "pointdown") or (k == n_cuts - 1 and want == "pointdown") else rng.choice([t for t in ("explain", "explain", "idle") if t in have] or [want])
            pool = [c for c in by.get(typ, []) if c.name != last_clip] or by.get(typ, []) or lib
            pool_slots = [(c, s) for c in pool for s in slots(c)]
            fresh = [(c, s) for c, s in pool_slots if (c.name, s) not in used]
            if not fresh:                                       # every slot of the type is spent in this reel: reuse the least used one (a new zoom and speed hide it)
                fresh = sorted(pool_slots, key=lambda cs: uses.get((cs[0].name, cs[1]), 0))[:3]
            diff = [(c, s) for c, s in fresh if c.angle != last_angle] or fresh   # alternate the angle
            if typ in ACTION:
                diff.sort(key=lambda cs: slots(cs[0]).index(cs[1]))                # the gesture slot first
                c, s = diff[0]
            else:
                c, s = rng.choice(diff)
            length = min(secs / n_cuts, SLOT / 0.95)
            rate = min(rng.choice(RATES), SLOT / max(length, 0.1))
            zi = (zi + rng.choice((1, 2))) % 3
            bounds = cut_points(None if old_style else (words[i] if words and i < len(words) else None), fr, fps, n_cuts)
            f0 = start + bounds[k]
            f1 = start + bounds[k + 1]
            used.add((c.name, s)); uses[(c.name, s)] = uses.get((c.name, s), 0) + 1
            alpha = c.path.suffix.lower() == ".webm"
            if alpha:         # person + table only: always on screen in front of the scene's own background (only the logo end hides him); the hook and the last scene get him bigger
                star = lay in ("hook", "avatar") or i in (0, len(texts) - 1) or (beats is not None and i < len(beats) and beats[i] in PRESENTER_BEATS)
                if lay in ("logo", "hookproof") or (beats is not None and not star):
                    frame = "none"                     # hybrid: explanation scenes are full-frame motion graphics, the presenter only opens, twists and closes
                else:
                    frame = "full" if star else "compact"
            else:
                frame = "none" if lay in ("hook", "logo", "hookproof") else ("compact" if lay in FULL or lay is None else "full")
            cuts.append({"f": f0, "n": f1 - f0, "src": c.name, "from": round(s, 3), "rate": round(rate, 3), "zoom": ((HOOK_ZOOMS if (lay == "hook" or i == 0) else CLOSE_ZOOMS) if (alpha and frame == "full") else zooms if alpha else ZOOMS)[zi], "angle": c.angle, "type": typ,
                         "frame": frame, **({"alpha": True, "push": 1.0 if (lay == "hook" or i == 0) else 1.12} if alpha else {})})      # the opening gets no slow push (the headline sits above his head)
            last_clip, last_angle = c.name, c.angle
        start += fr
    return cuts


def stage(cuts: list[dict], lib: list[Clip]) -> dict[str, str]:
    """Copy only the source clips the reel uses into the render folder; returns {name: path relative to the template's public folder}."""
    dst = WORK / "avatar" / "clips"
    dst.mkdir(parents=True, exist_ok=True)
    out = {}
    for name in sorted({c["src"] for c in cuts}):
        src = next(c.path for c in lib if c.name == name)
        shutil.copy(src, dst / name)
        out[name] = f"assets/run/avatar/clips/{name}"
    return out


def summary(cuts: list[dict]) -> str:
    kinds: dict[str, int] = {}
    for c in cuts:
        kinds[c["type"]] = kinds.get(c["type"], 0) + 1
    return ", ".join(f"{k} x{v}" for k, v in sorted(kinds.items()))
