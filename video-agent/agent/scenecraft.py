"""Scenecraft, the visual director: a picture drawn ON THE SPOT for every spoken line, instead of a ready-made layout.

Why: the reels that get 100k+ views show every line. "Instagram ek gali hai" is a lane of shops with invented brand names and Instagram on the footer;
"paisa kha jata hai" is money going in and out with a question mark. A menu of fixed layouts (title, checklist, kit recipes...) cannot do that: when no recipe
fits the words the scene fell back to ONE WORD on an empty screen.

How it works
  1. split_lines(): the scene's narration is cut into lines (sentences, long ones at a comma), each with its spoken start/end (the Whisper word times).
  2. direct(): ONE model call per scene (the planner's own model chain: Groq, then Gemini / NVIDIA / OpenRouter) writes an SVG picture per line.
  3. clean_svg(): a deterministic gate. Allow-listed tags / attributes, a size and bounds check, "draw something, do not write a slide", legible text, no external
     reference, no script. A picture that fails is sent back ONCE with the exact problems; one that still fails is dropped (the scene keeps its old graphic).
  4. element_times(): every top-level <g> of the picture lands on the spoken word it names (data-at), the first one on the first frame of the line.
  5. template/src/graphics/ArtScene.tsx draws and animates it (pop, slide, drop, draw, spin; loops float / pulse / shake / flow).
The model only ever draws; what the reel SAYS is never changed, and no number may appear in a picture unless the line says it.
"""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from .common import log

W, H = 1080, 1000                       # the drawing canvas (ArtScene.tsx), placed under the logo and above the captions
SYMBOLS = ("coin", "note", "shop", "phone", "person", "house", "pin", "cart", "bell", "bubble", "heart", "star", "lock", "search", "chart", "check", "cross", "question",
           "arrow", "bag", "wifi", "camera", "clock")
TOKENS = ("$accent", "$accent2", "$text", "$muted", "$card", "$edge", "$ink", "$hot", "$bg", "$bad", "$good", "$white", "$none")
TAGS = ("svg", "g", "rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "text", "use")
IN = ("pop", "slide-up", "slide-down", "slide-left", "slide-right", "drop", "spin", "draw", "fade")
LOOPS = ("float", "pulse", "shake", "spin-slow", "flow-right", "flow-left", "flow-up", "flow-down")
ATTRS = {"x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "x1", "y1", "x2", "y2", "points", "d", "fill", "stroke", "stroke-width", "stroke-linecap",
         "stroke-linejoin", "stroke-dasharray", "opacity", "fill-opacity", "stroke-opacity", "transform", "font-size", "font-weight", "text-anchor", "letter-spacing",
         "href", "data-in", "data-at", "data-loop", "data-delay", "data-z", "data-box", "viewBox", "xmlns"}
NUMERIC = {"data-z", "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "x1", "y1", "x2", "y2", "stroke-width", "opacity", "fill-opacity", "stroke-opacity", "font-size", "letter-spacing"}
HEX = re.compile(r"^#[0-9a-fA-F]{3,8}$")
BAD_VALUE = re.compile(r"url\(|javascript|expression|data:|<|&", re.I)
TRANSFORM = re.compile(r"^(?:\s*(?:translate|rotate|scale)\([-\d\s.,]+\)\s*)+$")
MAX_ELEMENTS = 130
MIN_GROUPS, MAX_GROUPS = 3, 10
MAX_TEXTS = 6
MIN_FONT = 30
MAX_TEXT_CHARS = 24
CHUNK = 3
MIN_LINE_SECONDS = 1.1
LONG_LINE = 3.6


def _norm(w: str) -> str:
    return re.sub(r"[^\w]+", "", str(w).lower(), flags=re.UNICODE)


# 1. lines ------------------------------------------------------------------------------------------------------------------------------------------------------

def split_lines(words: list[dict], seconds: float) -> list[dict]:
    """The scene's spoken words -> lines [{text, words, start, end}]: a sentence each; a sentence longer than LONG_LINE is cut at a comma (else its middle);
    a piece shorter than MIN_LINE_SECONDS joins the next one. The first line starts at 0 so the screen is never empty, the last one ends with the scene."""
    ws = [w for w in words if str(w.get("text", "")).strip()]
    if not ws:
        return []
    pieces: list[list[dict]] = [[]]
    for w in ws:
        pieces[-1].append(w)
        if re.search(r"[.!?…]$", str(w["text"]).strip()):
            pieces.append([])
    pieces = [p for p in pieces if p]
    out: list[list[dict]] = []
    for p in pieces:
        if len(p) >= 6 and p[-1]["end"] - p[0]["start"] > LONG_LINE:
            commas = [k for k in range(1, len(p) - 2) if str(p[k]["text"]).rstrip().endswith(",")]
            cut = (min(commas, key=lambda k: abs(k - len(p) / 2)) if commas else len(p) // 2 - 1) + 1
            out += [p[:cut], p[cut:]]
        else:
            out.append(p)
    merged: list[list[dict]] = []
    for p in out:
        if merged and (merged[-1][-1]["end"] - merged[-1][0]["start"] < MIN_LINE_SECONDS or p[-1]["end"] - p[0]["start"] < MIN_LINE_SECONDS * 0.7):
            merged[-1] = merged[-1] + p
        else:
            merged.append(p)
    lines = []
    for i, p in enumerate(merged):
        start = 0.0 if i == 0 else float(p[0]["start"])
        end = float(merged[i + 1][0]["start"]) if i + 1 < len(merged) else float(seconds)
        lines.append({"text": " ".join(str(w["text"]) for w in p), "words": p, "start": round(start, 3), "end": round(max(end, start + 0.6), 3)})
    return lines


# 2. the gate ---------------------------------------------------------------------------------------------------------------------------------------------------

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _num(v: str) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _bounds_ok(el: ET.Element, tag: str) -> str | None:
    a = el.attrib
    n = lambda k, d=0.0: _num(a.get(k, "")) if a.get(k) not in (None, "") else d      # noqa: E731
    box = None
    if tag == "rect" or tag == "use":
        x, y, w, h = n("x"), n("y"), n("width", 100.0), n("height", n("width", 100.0))
        box = (x, y, x + (w or 0), y + (h or 0))
    elif tag == "circle":
        cx, cy, r = n("cx"), n("cy"), n("r")
        box = (cx - r, cy - r, cx + r, cy + r)
    elif tag == "ellipse":
        cx, cy, rx, ry = n("cx"), n("cy"), n("rx"), n("ry")
        box = (cx - rx, cy - ry, cx + rx, cy + ry)
    elif tag == "line":
        box = (min(n("x1"), n("x2")), min(n("y1"), n("y2")), max(n("x1"), n("x2")), max(n("y1"), n("y2")))
    if box and None not in box and (box[0] < -80 or box[1] < -80 or box[2] > W + 80 or box[3] > H + 80):
        return f"<{tag}> is outside the {W}x{H} canvas ({[round(b) for b in box]})"
    if box and None in box:
        return f"<{tag}> has a number that is not a number"
    return None


def _box_of(el: ET.Element, tag: str) -> tuple[float, float, float, float] | None:
    """The bounding box of one untransformed element, as far as it can be known (paths: only absolute M/L/H/V/C/Z numbers). None = unknown."""
    a = el.attrib
    f = lambda k, d=0.0: (_num(a.get(k, "")) if a.get(k) not in (None, "") else d)      # noqa: E731
    try:
        if tag in ("rect", "use"):
            w = f("width", 100.0) or 0
            h = f("height", w) or 0
            return (f("x"), f("y"), f("x") + w, f("y") + h)
        if tag == "circle":
            return (f("cx") - f("r"), f("cy") - f("r"), f("cx") + f("r"), f("cy") + f("r"))
        if tag == "ellipse":
            return (f("cx") - f("rx"), f("cy") - f("ry"), f("cx") + f("rx"), f("cy") + f("ry"))
        if tag == "line":
            return (min(f("x1"), f("x2")), min(f("y1"), f("y2")), max(f("x1"), f("x2")), max(f("y1"), f("y2")))
        if tag == "text":
            fs = f("font-size", 40.0) or 40.0
            w = len((el.text or "").strip()) * fs * 0.62
            x = f("x")
            anchor = a.get("text-anchor", "start")
            x0 = x - (w / 2 if anchor == "middle" else w if anchor == "end" else 0)
            return (x0, f("y") - fs * 0.85, x0 + w, f("y") + fs * 0.2)
        if tag in ("polygon", "polyline", "path"):
            raw = a.get("points" if tag != "path" else "d", "")
            if tag == "path" and re.search(r"[a-ln-uw-z]", raw):                     # relative commands / arcs: not worth guessing
                return None
            nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", raw)]
            if len(nums) < 4:
                return None
            xs, ys = nums[0::2], nums[1::2]
            return (min(xs), min(ys), max(xs), max(ys))
    except (TypeError, ValueError):
        return None
    return None


def _text_ok(el: ET.Element) -> str | None:
    s = (el.text or "").strip()
    if not s or len(s) > MAX_TEXT_CHARS:
        return f"text '{s[:30]}' must be 1-{MAX_TEXT_CHARS} characters"
    fs = _num(el.attrib.get("font-size", "")) or 0
    if fs < MIN_FONT:
        return f"text '{s}' needs font-size >= {MIN_FONT} (phone screen)"
    x = _num(el.attrib.get("x", "0")) or 0
    width = len(s) * fs * 0.66
    anchor = el.attrib.get("text-anchor", "start")
    lo = x - (width / 2 if anchor == "middle" else width if anchor == "end" else 0)
    hi = lo + width
    if lo < 10 or hi > W - 10:
        return f"text '{s}' is wider than the canvas (about {int(width)} px at x={int(x)}, anchor {anchor}); use a smaller font-size or fewer characters"
    y = _num(el.attrib.get("y", "0")) or 0
    if y < fs * 0.8 or y > H - 10:
        return f"text '{s}' y={int(y)} is outside the canvas"
    return None


def clean_svg(svg: str, line_words: list[dict] | None = None) -> tuple[str | None, list[str]]:
    """The gate. Returns (clean svg, problems). Clean svg is None when anything is wrong: the problems say exactly what."""
    problems: list[str] = []
    s = str(svg or "").strip()
    s = re.sub(r"^<\?xml[^>]*\?>\s*", "", s)
    if not s.startswith("<svg") or re.search(r"<!DOCTYPE|<!ENTITY|<script|<foreignObject|<image|<style|<animate|<filter", s, re.I):
        return None, ["the answer must be one <svg>...</svg> using only the allowed tags"]
    try:
        root = ET.fromstring(s)
    except ET.ParseError as e:
        return None, [f"the SVG is not well-formed XML ({e})"]
    if _local(root.tag) != "svg":
        return None, ["the root must be <svg>"]
    count = [0]
    texts = [0]
    shapes = [0]
    boxes: list[tuple[float, float, float, float]] = []

    def walk(el: ET.Element, depth: int, transformed: bool) -> ET.Element | None:
        tag = _local(el.tag)
        if tag not in TAGS:
            problems.append(f"<{tag}> is not allowed (use {', '.join(t for t in TAGS if t != 'svg')})")
            return None
        count[0] += 1
        out = ET.Element(tag)
        for k, v in el.attrib.items():
            k = _local(k) if not k.startswith("{") else _local(k)
            if k not in ATTRS:
                continue                                       # unknown attributes are dropped, not an error
            if k in ("xmlns",):
                continue
            if BAD_VALUE.search(v):
                problems.append(f"attribute {k} has a forbidden value")
                continue
            if k in NUMERIC and _num(v) is None:
                problems.append(f"{k}='{v}' must be a plain number")
                continue
            if k in ("fill", "stroke") and not (v in TOKENS or HEX.match(v) or v == "none"):
                problems.append(f"{k}='{v}' must be a token ({' '.join(TOKENS[:8])}...), a #hex colour or none")
                continue
            if k == "transform" and not TRANSFORM.match(v):
                problems.append("transform may only use translate(), rotate(), scale() with plain numbers")
                continue
            if k == "href" and v.lstrip("#") not in SYMBOLS:
                problems.append(f"<use href='{v}'> is not a symbol; symbols: {', '.join(SYMBOLS)}")
                continue
            if k == "data-in" and v not in IN:
                problems.append(f"data-in='{v}' must be one of {', '.join(IN)}")
                continue
            if k == "data-loop" and v not in LOOPS:
                problems.append(f"data-loop='{v}' must be one of {', '.join(LOOPS)}")
                continue
            out.set(k, v)
        if tag == "use" and "href" not in out.attrib:
            problems.append("<use> needs href='#symbol'")
        now_transformed = transformed or "transform" in out.attrib
        if tag == "text":
            texts[0] += 1
            bad = _text_ok(el)
            if bad:
                problems.append(bad)
            out.text = (el.text or "").strip()
            if el.attrib.get("font-size") is None:
                out.set("font-size", "40")
        elif tag not in ("g", "svg"):
            shapes[0] += 1
        if not now_transformed and tag not in ("g", "svg", "text"):
            bad = _bounds_ok(el, tag)
            if bad:
                problems.append(bad)
        if not now_transformed and tag not in ("g", "svg"):
            b = _box_of(el, tag)
            if b and None not in b:
                boxes.append(b)
        if tag != "text":
            for c in el:
                if _local(c.tag) == "svg":
                    problems.append("nested <svg> is not allowed")
                    continue
                kid = walk(c, depth + 1, now_transformed)
                if kid is not None:
                    out.append(kid)
        return out

    clean = walk(root, 0, False)
    if clean is None:
        return None, problems or ["unusable svg"]
    clean.set("xmlns", "http://www.w3.org/2000/svg")
    clean.set("viewBox", f"0 0 {W} {H}")
    if boxes:                                                   # the renderer scales the drawing to fill the canvas, centred, however small the model drew it
        clean.set("data-box", " ".join(str(round(v)) for v in (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))))
    loose = [c for c in clean if c.tag != "g"]
    if loose:                                                  # shapes outside a group still draw: they become one group that fades in with the picture
        grp = ET.Element("g")
        grp.set("data-in", "fade")
        for c in loose:
            clean.remove(c)
            grp.append(c)
        clean.insert(0, grp)
    groups = [c for c in clean if c.tag == "g"]
    for g in groups:
        g.attrib.setdefault("data-in", "pop")
    if count[0] > MAX_ELEMENTS:
        problems.append(f"{count[0]} elements is too many (max {MAX_ELEMENTS}); simplify")
    if len(groups) < MIN_GROUPS:
        problems.append(f"only {len(groups)} top-level <g>; the picture needs {MIN_GROUPS}-{MAX_GROUPS}, one per thing that appears")
    if len(groups) > MAX_GROUPS:
        problems.append(f"{len(groups)} top-level <g> is too many (max {MAX_GROUPS}); put related things in one group")
    if shapes[0] < 2:
        problems.append("draw something (shapes or <use> symbols), not a slide of text")
    if texts[0] > MAX_TEXTS:
        problems.append(f"{texts[0]} text labels is too many (max {MAX_TEXTS}); show it, do not write it")
    if problems:
        return None, problems
    ET.indent(clean) if hasattr(ET, "indent") else None
    return ET.tostring(clean, encoding="unicode"), []


# 3. timing -----------------------------------------------------------------------------------------------------------------------------------------------------

def element_times(svg: str, line: dict) -> list[float]:
    """Seconds (from the scene start) when each top-level <g> lands: on the spoken word named in data-at, the first element on the first frame of the line, the rest
    spread evenly when the word is missing. Two elements never land together (0.12 s apart) and the last one lands at least 0.7 s before the line ends."""
    root = ET.fromstring(svg)
    groups = [c for c in root if _local(c.tag) == "g"]
    start, end = float(line["start"]), float(line["end"])
    ws = line.get("words") or []
    latest = max(start + 0.2, end - 0.7)
    t: list[float | None] = []
    for g in groups:
        tok = _norm(g.attrib.get("data-at", ""))
        hit = next((float(w["start"]) for w in ws if tok and _norm(w["text"]) == tok), None)
        t.append(None if hit is None else min(max(hit, start), latest))
    t[0] = start
    unknown = [i for i, v in enumerate(t) if v is None]
    if unknown:
        lo, hi = start + 0.25, latest
        for n, i in enumerate(unknown):
            t[i] = lo + (hi - lo) * (n + 1) / (len(unknown) + 1)
    out: list[float] = []
    for v in t:
        v = float(v)
        while any(abs(v - o) < 0.12 for o in out):
            v += 0.12
        out.append(min(v, latest + 0.3))
    return [round(v, 3) for v in out]


# 4. the model --------------------------------------------------------------------------------------------------------------------------------------------------

RULES = f"""You are the motion designer of a short vertical video. For EVERY spoken line you draw the picture that makes the line understood without sound: a small
animated SVG scene, like the best Instagram business reels. You never write a slide; you SHOW the idea with objects.

CANVAS: viewBox 0 0 {W} {H}. Keep everything inside it, 30 px from the edges. The phone shows it between the logo (above) and the captions (below).

WHAT TO DRAW (this is the whole job)
- Turn the line into a concrete scene or metaphor, the way a human editor would: "Instagram ek gali hai" = a lane of 4 shops with invented brand names, Instagram on the
  footer; "paisa kha jata hai" = coins going into a wallet and leaving it, a big question mark. A person, shops, a phone, coins, a clock, a chat, a map pin, arrows,
  a crossed-out thing, a rising bar: whatever carries the meaning of THIS line. Two lines of one reel must never look alike.
- 3 to 8 things appear one after another. Big, simple, bold shapes (at least 120 px). Flat colours, no gradients.
- Text: at most 6 short labels in all (shop signs, a price tag, a punch word; max {MAX_TEXT_CHARS} characters, font-size >= {MIN_FONT}), used like signs, brand names, a price tag or a punch word. Never copy the whole line.
  Invented business names are fine and good (the reel is about local businesses); never a real brand except the platform the line names (Instagram, WhatsApp, Google).
- NO figure, percentage or price unless the line itself says it. Do not invent statistics.
- Hinglish labels in Roman script. Keep the picture's mood with the line's emotion.

HOW IT IS BUILT
- Reply with ONE svg per line. Every direct child of <svg> is a <g> = one thing that appears (3 to {MAX_GROUPS} of them).
- Each <g> has data-in = how it enters: {', '.join(IN)}; and data-at = ONE word of the spoken line (written exactly as spoken) when it should appear. The first <g> is
  the setting (ground, wall, table), it appears at once.
- DEPTH: the picture is shown in real 3D. Every <g> is its own layer: the setting (ground, wall) sits at the back, the hero object at the front, and every object is given thickness
  and a soft shadow automatically while the camera sways. Think in depth: put the ground / backdrop first, the main thing last. Optional data-z (-150 back .. 200 front) overrides.
- Optional data-loop keeps it alive: {', '.join(LOOPS)} (flow-* repeats a coin/arrow travelling 260 px; give several copies a data-delay of 0.5).
- Allowed tags only: g, rect, circle, ellipse, line, polyline, polygon, path, text, use. No filters, gradients, images, styles, scripts.
- Colours: fill='$accent' (brand gold/green), $text, $muted, $card, $edge, $ink, $hot, $bad (red), $good (green), $white, none; or #hex for sign colours.
- Ready parts (draw each in a 100 x 100 box): <use href='#shop' x='' y='' width='' height='' fill='...'/> with symbols {', '.join(SYMBOLS)}. Use them for the object,
  place the rest (signs, ground, arrows, labels) with your own shapes.
- Use single quotes for every attribute so the SVG sits inside a JSON string with no escaping.

OUTPUT: only JSON: {{"panels":[{{"line":0,"svg":"<svg ...>...</svg>"}}, ...]}} with one panel per line index you are given.

EXAMPLE 1, line "Instagram ek gali hai":
{{EX1}}

EXAMPLE 2, line "Paisa kha jata hai.":
{{EX2}}
"""


def _messages(lines: list[dict], ctx: dict, only: list[int], notes: dict[int, list[str]] | None = None) -> list[dict]:
    from .scenecraft_examples import GALI, PAISA
    system = RULES.replace("{EX1}", GALI).replace("{EX2}", PAISA)
    user = {
        "reel": ctx.get("title", ""), "service": ctx.get("service", ""), "scene": ctx.get("beat", ""), "mood": ctx.get("emotion", ""),
        "whole_scene_narration": ctx.get("narration", ""),
        "lines": [{"line": i, "spoken": ln["text"], "seconds": round(ln["end"] - ln["start"], 1)} for i, ln in enumerate(lines) if i in only],
    }
    if notes:
        user["fix_these"] = {str(i): p for i, p in notes.items()}
        user["instruction"] = "Your previous drawings for these lines failed the gate. Redraw ONLY these lines and fix every listed problem."
    return [{"role": "system", "content": system}, {"role": "user", "content": json.dumps(user, ensure_ascii=False)}]


def _parse(reply: str) -> dict[int, str]:
    try:
        data = json.loads(reply)
    except (TypeError, ValueError):
        m = re.search(r"\{.*\}", str(reply), re.S)
        try:
            data = json.loads(m.group(0)) if m else {}
        except ValueError:
            data = {}
    out: dict[int, str] = {}
    for p in (data.get("panels") if isinstance(data, dict) else None) or []:
        try:
            out[int(p["line"])] = str(p["svg"])
        except (KeyError, TypeError, ValueError):
            continue
    return out


def direct(lines: list[dict], ctx: dict, cfg: dict, call=None) -> list[dict]:
    """The panels [{start, end, svg, at}] for one scene. One model call; the lines that fail the gate are redrawn once with the exact problems."""
    if call is None:
        from .plan import _call_planner as call                     # noqa: PLC0415
    good: dict[int, str] = {}
    notes: dict[int, list[str]] = {}
    for c0 in range(0, len(lines), CHUNK):                           # a few lines per call: three SVGs fit well inside the model's answer limit
        todo = list(range(c0, min(c0 + CHUNK, len(lines))))
        for attempt in (1, 2):
            try:
                reply = call(_messages(lines, ctx, todo, {i: notes[i] for i in todo if i in notes} if attempt == 2 else None), cfg)
            except Exception as e:                                   # noqa: BLE001
                log(f"scenecraft: no model answer ({str(e)[:120]})")
                break
            got = _parse(reply)
            for i in list(todo):
                svg, problems = clean_svg(got[i], lines[i]["words"]) if i in got else (None, ["no picture was returned for this line"])
                if svg:
                    good[i] = svg
                    notes.pop(i, None)
                else:
                    notes[i] = problems
            todo = [i for i in todo if i not in good]
            if not todo:
                break
        else:
            pass
        if any(i not in good and i not in notes for i in range(c0, min(c0 + CHUNK, len(lines)))):
            break
    panels = []
    for i, ln in enumerate(lines):
        if i in good:
            panels.append({"start": ln["start"], "end": ln["end"], "svg": good[i], "at": element_times(good[i], ln), "line": i})
        else:
            log(f"scenecraft: line {i} '{ln['text'][:40]}' has no valid picture ({'; '.join(notes.get(i, ['?']))[:160]})")
    for k, p in enumerate(panels):                                    # a line with no picture hands its time to the picture before it
        p["end"] = panels[k + 1]["start"] if k + 1 < len(panels) else lines[-1]["end"]
    if panels:
        panels[0]["start"] = 0.0
    return panels


# 5. the reel ---------------------------------------------------------------------------------------------------------------------------------------------------

KEEP_LAYOUTS = ("hook", "logo", "ba", "chat", "site", "tpl", "opus", "avatar", "art")


def eligible(idx: int, n: int, gp: dict | None) -> bool:
    """Every middle scene whose picture is not a real proof, a device / template scene or a motion the user already likes. The hook (slide 1) and the call to action
    (last scene: the typed comment box + the confetti) keep their own look."""
    if idx == 0 or idx == n - 1:
        return False
    if not gp:
        return True                                              # a scene with no graphic would be footage (or an empty screen with captions): it gets its pictures too
    if gp.get("layout") in KEEP_LAYOUTS:
        return False
    if ((gp.get("mock") or {}).get("type")) in ("proof", "chat", "maps", "gauge", "follow", "browser", "terminal", "comment", "file"):
        return False
    return True


def apply(graphics: dict, voiced: list, cfg: dict, plan: dict, service: str = "", call=None) -> list[dict]:
    """Replace the picture of every eligible scene by the director's per-line pictures, in place. Returns [{scene, panels}]. A scene whose lines all fail keeps its graphic."""
    sc_cfg = cfg.get("scenecraft") or {}
    if not sc_cfg.get("enabled", True):
        return []
    done: list[dict] = []
    n = len(voiced)
    for idx, (sid, sc, seconds, _mp3, words) in enumerate(voiced):
        gp = graphics.get(sid)
        if gp is None and not sc_cfg.get("replace_footage", True):
            continue
        if gp is None:
            gp = {}
        if len(done) >= int(sc_cfg.get("max_scenes", 6)) or not eligible(idx, n, gp):
            continue
        lines = split_lines(words, seconds)
        if not lines:
            continue
        ctx = {"title": plan.get("title", ""), "service": service, "beat": sc.get("beat", ""), "emotion": sc.get("emotion", ""), "narration": sc.get("narration", "")}
        panels = direct(lines, ctx, cfg, call)
        if not panels:
            continue
        cues = []
        for k, p in enumerate(panels):
            cues.append({"type": "pop" if k else "whoosh", "atSecond": round(p["start"] + 0.05, 3), "volume": 0.45})
            cues += [{"type": "click", "atSecond": round(t + 0.02, 3), "volume": 0.2} for t in p["at"][1:3]]
        graphics[sid] = gp
        gp.clear()
        gp.update({"layout": "art", "art": {"panels": [{k: p[k] for k in ("start", "end", "svg", "at")} for p in panels]}, "step": "", "kicker": "", "heading": "",
                   "heading2": "", "illustrative": False, "ghost": "", "chips": [], "items": [], "mock": None,
                   "times": {"heading": 0.0, "mock": 0.0, "items": [], "chips": 0.0},
                   "sfx": [c for c in cues if 0 <= c["atSecond"] < seconds - 0.1][:8]})
        done.append({"scene": sid, "panels": len(panels)})
    if done:
        log("scenecraft: " + ", ".join(f"{d['scene']}={d['panels']} pictures" for d in done))
    return done
