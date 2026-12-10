"""The master script written by the post pipeline (src/agents/scriptwriter.py, saved on today's draft in data/drafts/<date>.json).
When it exists the video agent is a DIRECTOR: the words are fixed, it only chooses pictures, graphics and camera for each beat."""
from __future__ import annotations
import json
import os
import re
from datetime import date
from pathlib import Path

from . import speech_text

ROOT = Path(__file__).resolve().parent.parent
DRAFTS = ROOT.parent / "data" / "drafts"
EARLY = ROOT.parent / "data" / "master"       # the script handed over the moment it is ready, so the reel renders while the rest of the draft is still being written
_W = re.compile(r"\W+")
EXAMPLE_CUE = re.compile(r"\b(maan\s?lo|maano|man\s?lo|example|for example|jaise|suppose|imagine|socho|farz\s?karo)\b", re.I)      # same cue the scriptwriter demands (src/agents/scriptwriter.py)


OWN_NUMBER = re.compile(r"\b(hamar[ie]|humar[ie]|hamare|humare|mer[ie]|mere|our|my|we|maine|humne|hamne)\b", re.I)      # same list as the scriptwriter: no claim about us
EXAMPLE_BEATS = ("pain", "fix", "payoff", "recap", "rehook")


def _flag(v) -> bool:
    return v is True or (isinstance(v, str) and v.strip().lower() in ("true", "yes", "1"))      # "example": "false" must not count


def is_example(b: dict) -> bool:
    """An EXAMPLE beat: the scriptwriter flagged it and the line itself is worded as a hypothetical. Its figures explain a situation (never our results) and are tagged EXAMPLE on screen."""
    line = str(b.get("line") or "")
    return _flag(b.get("example")) and b.get("beat") in EXAMPLE_BEATS and bool(EXAMPLE_CUE.search(line)) and not OWN_NUMBER.search(line)


def load(path: str | None = None, today: str | None = None) -> dict | None:
    """--script PATH (a draft or a bare master script), else MASTER_SCRIPT env, else today's draft. None when there is no usable script."""
    day = today or date.today().isoformat()
    slot = os.environ.get("REEL_SLOT", "").strip()
    if slot:                                    # second reel of the day: only its own script, never reel 1's
        early = EARLY / f"{day}-{slot}.json"
        path = path or os.environ.get("MASTER_SCRIPT") or str(early)
    else:
        early = EARLY / f"{day}.json"
        path = path or os.environ.get("MASTER_SCRIPT") or str(early if early.exists() else DRAFTS / f"{day}.json")
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None
    m = d.get("master_script") if isinstance(d, dict) and "master_script" in d else d
    if not isinstance(m, dict) or not m.get("beats"):
        return None
    if isinstance(d, dict) and d.get("service") and not m.get("service"):
        m = {**m, "service": d["service"]}
    return m


def _norm(t: str) -> str:
    return _W.sub(" ", (t or "").lower()).strip()


def beat_order(master: dict) -> list[str]:
    return [b["beat"] for b in master["beats"]]


class PronunciationError(RuntimeError):
    """The script has words the voice would say wrong. Raised BEFORE any paid voice, footage or render work, so nothing is wasted."""


def keywords(*extra: str) -> set[str]:
    """Every DM keyword (SITE, BOT, ADS...): capital-letter words that are meant as words."""
    found = {str(e) for e in extra if e}
    try:
        def walk(x):
            if isinstance(x, dict):
                for k, v in x.items():
                    if k == "dm_keyword" and v:
                        found.add(str(v))
                    else:
                        walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(json.loads((ROOT.parent / "config" / "services.json").read_text(encoding="utf-8")))
    except Exception:
        pass
    return found


def pronunciation_problems(master: dict) -> list[str]:
    """The script writer's own gate, run again on the words the voice is about to read (the same speech_text.audit, so they cannot disagree)."""
    allow = keywords((master.get("marketing") or {}).get("keyword"), master.get("keyword"))
    return [f"{b.get('beat')}: {f.message}" for b in master.get("beats") or [] for f in speech_text.audit(str(b.get("line") or ""), allow)]


def narration_problems(plan: dict) -> list[str]:
    """Same gate for a plan whose narration the PLANNER wrote (no master script, e.g. a topic typed by hand). Paths look like the schema's, so lessons.explain can read them."""
    allow = keywords()
    return [f"scenes/{i}/narration: pronunciation: {f.message}" for i, sc in enumerate(plan.get("scenes") or []) for f in speech_text.audit(str(sc.get("narration") or ""), allow)]


def problems(plan: dict, master: dict) -> list[str]:
    """Scenes must play the master's beats in order (fix may span several scenes)."""
    seq = []
    for s in plan.get("scenes", []):
        if not seq or seq[-1] != s.get("beat"):
            seq.append(s.get("beat"))
    want = beat_order(master)
    got = [b for b in seq if b in want]               # a beat the script does not have is dropped later by enforce_words; only a MISSING or misordered beat is an error
    dedup = list(dict.fromkeys(got))                # first scene of each beat is the one enforce_words keeps
    return [] if dedup == want else [f"scene beats must follow the master script exactly: {want}, got {seq}"]


def make(topic: str, cfg: dict) -> dict:
    """No script on today's draft (a manual run, or the post pipeline skipped the day): build one the same way the post pipeline does, from a verified fact sheet.
    Raises RuntimeError with a plain reason when it cannot (no sources, fewer than 3 verified facts, no valid script): the run then fails loudly instead of
    improvising a generic video."""
    import sys
    repo = str(ROOT.parent)
    if repo not in sys.path:
        sys.path.append(repo)
    from src import web_research as wr
    from src.agents import factsheet, scriptwriter
    from . import edits
    service, clean = edits.detect_service(topic, cfg)
    focus = _focus(service)
    items = wr.evidence_for({"topic": clean}, focus)
    for p in wr.problems():
        print(f"[agent] {p}")
    if not items:
        raise RuntimeError(f"no web sources for '{clean}' (TAVILY_API_KEY / EXA_API_KEY missing, or web research is switched off)")
    sheet = factsheet.build(clean, items, wr.evidence_text(items, 1500))
    if not sheet.get("ok"):
        raise RuntimeError(f"only {len(sheet.get('facts', []))} verified facts for '{clean}' (need {factsheet.MIN_FACTS}); not making a video from guesses")
    history = []
    for f in sorted(DRAFTS.glob("*.json"))[-14:]:
        try:
            history.append(json.loads(f.read_text(encoding="utf-8")))
        except Exception:
            pass
    style = scriptwriter.pick_style(history)
    script = scriptwriter.run(sheet, focus, style)
    script["service"] = service
    return script


def _focus(service: str) -> dict:
    try:
        d = json.loads((ROOT.parent / "config" / "services.json").read_text(encoding="utf-8"))
        rows = d if isinstance(d, list) else d.get("services", [])
        row = next((r for r in rows if r.get("id") == service), None) or (rows[0] if rows else {})
        return {**row, "dm_keyword": row.get("dm_keyword", "")}
    except Exception:
        return {"id": service, "name": service, "pitch": "", "dm_keyword": ""}


def _digits(t: str) -> set[str]:
    return {d for d in re.findall(r"\d[\d,\.]*", t or "")}


def enforce_words(plan: dict, master: dict) -> dict:
    """The spoken words belong to the scriptwriter: each non-fix beat's scene says its line verbatim; a fix beat's scenes together say the fix line
    (the first fix scene says it, extra fix scenes are dropped, so nothing the planner invented is spoken)."""
    lines = {b["beat"]: b["line"] for b in master["beats"]}
    seen, scenes = set(), []
    for s in plan["scenes"]:
        b = s.get("beat")
        if b not in lines or b in seen:
            continue
        seen.add(b)
        scenes.append({**s, "narration": lines[b]})
    # nothing the planner adds may carry a claim: a stat/quote overlay or chip only survives when its number is in a verified fact
    examples = {b["beat"] for b in master["beats"] if is_example(b)}
    ok_facts = _digits(" ".join(f"{f.get('claim', '')} {f.get('figure') or ''}" for f in master.get("facts", [])))
    ex_digits = {b["beat"]: _digits(b["line"]) for b in master["beats"] if b["beat"] in examples}      # an example's figures are good for ITS OWN scene only, never as a stat or chip elsewhere
    emo = {b["beat"]: b.get("emotion") for b in master["beats"]}
    for s in scenes:
        ok = ok_facts | ex_digits.get(s.get("beat"), set())
        s["emotion"] = emo.get(s.get("beat")) or "calm"
        s["fx"] = [f for f in (s.get("fx") or []) if f.get("type") != "quote" and (f.get("type") != "stat" or (f.get("value") is not None and _digits(str(f.get("value"))) <= ok and ok))]
        g = s.get("graphic")
        if isinstance(g, dict) and s.get("beat") in examples:
            g["illustrative"] = True                              # drawn with an EXAMPLE tag (GraphicScene); its figures are the spoken ones
        if isinstance(g, dict) and g.get("chips"):
            g["chips"] = [c for c in g["chips"] if not _digits(c) or _digits(c) <= ok]
    # content skills: the hook's 3-5 word headline is on the first frame (works on mute); never invented, it is the script's own `screen`
    hook = " ".join(str((master["beats"][0].get("screen") or "")).split()[:5]) if master.get("beats") else ""
    if scenes and hook:
        g = scenes[0].get("graphic")
        if not isinstance(g, dict):
            scenes[0]["graphic"] = {"layout": "title", "heading": hook[:30]}
        elif not g.get("heading"):
            g["heading"] = hook[:30]
    plan["scenes"] = scenes
    return plan


def _marketing_line(master: dict) -> str:
    """MARKETING (hardcoded, outranks the content rules above): the plan carries the script's one ask and claims, nothing of its own."""
    m = master.get("marketing") or {}
    if not m.get("keyword"):
        return ""
    return (f"MARKETING (hardcoded; if it conflicts with the content rules above, it wins): the ONLY ask in the whole video is 'Comment {m['keyword']}' in the cta scene (a public comment; the freebie arrives in their DM), "
            f"promising {m.get('gets', 'honest advice')}. No scene adds a price, offer, discount, demo, sample, guarantee, result claim or another service's keyword; no scene addresses a different audience than the script. "
            f"Pillar today: {m.get('pillar', 'educate')} (educate and how_it_works teach, only an offer day may pitch).\n")


def prompt_block(master: dict) -> str:
    beats = "\n".join(f"- {b['beat']}: \"{b['line']}\"  on screen: {b.get('screen', '')}  picture idea: {b.get('visual', '')}" + (f"  REAL PROOF: this scene MUST use layout \"step\" with graphic mock type proof, items {b['proof']} (it overrides the layout suggested for this beat below; a proof on any other layout is not drawn)" if b.get("proof") else "")
                      + ("  EXAMPLE BEAT: its figures are a hypothetical, spoken in the line: draw ONLY those figures, copied exactly, as items of ONE or TWO short words each (they are truncated at 12 letters) such as '100 search' / '30 click' / '3 book' on a strike or tiles graphic (it is tagged EXAMPLE automatically)" if is_example(b) else "")
                      + (f"  STEPS to show as a step/checklist graphic, one per item: {' | '.join(b['steps'])}" if b.get("steps") else "") for b in master["beats"])
    return ("\nMASTER SCRIPT (fixed, fact-checked; you are the DIRECTOR). One scene per beat, in exactly this order, each with its `beat` field. Do NOT write or change any words: "
            "the scene's narration is the beat's line, copied. Your job is the picture: choose graphic layout, fx, camera, footage_query for each beat "
            "(pain = bold title/punch, poke = strike, rehook = a quick question/teaser card or a hard zoom, held for under 3 seconds, fix = step/checklist/terminal, payoff = stat/punch, recap = title, cta = outro). Add no fact, number or claim.\n"
            "CONTENT SKILLS (hardcoded, mandatory): scene 1 is the hook: show its `on screen` words (3-5 bold words) as a big title/punch graphic on the FIRST frame, top-centre and clear of the logo, "
            "so the hook works on mute; every later beat change gets a visible pattern reset (new graphic layout, zoom or cut); keep text out of the bottom 600px and right 150px; "
            "the cta scene shows ONE ask only, no 'like/follow/tag'. Opening visual must show the stake, not a logo.\n"
            + _marketing_line(master) +
            f"Style: {master.get('style')}\n{beats}\n")
