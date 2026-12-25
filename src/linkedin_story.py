"""LinkedIn is a person talking, not an advertisement.

This file decides WHAT today's LinkedIn post is (a true story, something I built, a real question, who I am, or, one post in five, a soft pitch of at most 30%) and whether a
finished post is acceptable. The facts it may use live in config/about_me.json and nowhere else. The checks are plain code, so the rules hold even when the model forgets them:
no DM or price or "pay after approval" language, no banned facts, no number that is not in the facts file, a curious hook, a sensible length.

SHOWCASE is the mode LinkedIn runs on when config/projects.json exists: every post opens with the same fixed line addressed to founders, CEOs and agencies, tells ONE project as a story and ends as an invitation. Each project has
several story angles, so a project returns with a different story and different facts; the least recently told project goes next, and a repeat gate refuses a post that reuses a recent post's sentences or wording."""
from __future__ import annotations

import json
import re

from . import captions, config

FACTS_PATH = config.ROOT / "config" / "about_me.json"
PROJECTS_PATH = config.ROOT / "config" / "projects.json"
SHOWCASE = "showcase"
MIN_WORDS, MAX_WORDS = 110, 250
ROTATION = ("story", "build", "question")           # intro opens the series and returns rarely; pitch comes one post in five (see choose)

OPENERS = re.compile(r"^(small|many|most|every|all)\s+(business|owner|compan|brand)|^in today|^did you know|^are you\b|^attention\b|^hey (everyone|linkedin|folks)|^as a\b|^i'?m (excited|thrilled|happy|proud)|^happy to|^thrilled", re.I)
INSTAGRAM = re.compile(r"\bDMs?\b|pays?\s+(only\s+)?after|payment\s+(happens\s+)?(only\s+)?(after|once)|only after (you |the owner |they )?approv|\bpay\s+(once|when)\b|comment\s+\w+\s+(below|and)|link in bio|₹|\brs\.?\s*\d|\bpricing\b|\bprices?\s+(start|from|begin|are|is)\b|\$\s?\d|\bdiscount|free (audit|demo|trial|consult)|guarantee|limited (time|spots)|"
                       r"book a call|\bclick\b|\bswipe\b|follow (me|for)|game[- ]?changer|\bunlock|supercharge|\b10x\b|revolution|skyrocket|\bboost", re.I)
SELL = re.compile(r"\b(hire me|work with me|my services|my packages|get a quote|need a (website|chatbot|developer)|looking for clients|get in touch)\b", re.I)
OFFER = re.compile(r"\b(i build|i can build|i can help|i offer|open to (freelance|collab|partner|project)|message me|reach out|work with me|hire me|get in touch)\b", re.I)
COUNT_CLAIM = re.compile(r"\b(\d+|two|three|four|five|six|seven|eight|nine|ten|dozens?|hundreds?|several|many)\s+(paying\s+|happy\s+|new\s+|real\s+)?(clients|customers)\b", re.I)
LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(com|in|org|net|io|app|dev)\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
SELF_INTRO = re.compile(r"\b(?:I am|I'm|my name is|this is)\s+Anmol\b|\bfounder (?:of|at)\b|\bfounder,? AR Designs\b|\b(?:I am|I'm)\s+(?:the |a |an )?(?:founder|freelance\w*|web developer|developer|builder from)\b", re.I)
WEAK = re.compile(
    r"\bI(?:'m| am)\s+(?:still\s+|really\s+|very\s+|so\s+)?(?:unsure|not sure|uncertain|confused|struggling|stuck|lost|nervous|scared|new to|a beginner|learning how|figuring|working (?:it |this )?out)"
    r"|\bI\s+(?:still\s+|keep\s+)?(?:struggle|struggling|fail|failed|get it wrong|got it wrong|mess(?:ed)? up|ma(?:ke|de) the same mistake|break it|break the rule)\b"
    r"|\bI\s+keep\s+(?:following|making|doing|breaking|forgetting|losing|messaging|failing)\b|\bI\s+(?:do not|don't|dont)\s+know\s+how\b|\bI\s+(?:have not|haven't)\s+(?:done|tried|figured)\b"
    r"|\bI\s+(?:do not|don't)\s+want\s+to\s+assume\b|\bI\s+want\s+to\s+get\s+this\s+right\b|\bnot\s+sure\s+how\b|\bI\s+(?:am|'m)\s+(?:not|never)\s+(?:good|ready|confident)\b"
    r"|\bstill\s+(?:figuring|learning|working)\b|\bwent\s+cold\b|\bheard\s+nothing\s+back\b|\b(?:mostly|completely)\s+ignored\b|\bI\s+(?:lost|losing)\s+(?:leads|clients|deals)\b"
    r"|\bmy\s+(?:biggest\s+)?(?:mistake|weakness|failure)\b|\bI\s+(?:need|could use)\s+(?:advice|help|guidance)\b", re.I)
INVITE = re.compile(r"\b(show you|walk you through|let me show|reach out|message me|get in touch|come and see|see it|talk it through|talk through|talk about|conversation|connect|happy to|glad to|would love|love to|invite|open to|my door|take a look|have a look|put it to work|put it to use)\b", re.I)
SELL_HARD = re.compile(r"\b(hire me|looking for clients|my services|my packages|get a quote)\b", re.I)
ANNOUNCE = re.compile(r"(?:^|[.?]\s+)(?:I(?:'ve| have)? (?:built|made|created|developed|designed|launched)|Today,? I(?:'m| am)?|I(?:'m| am) (?:excited|proud|showcasing|presenting))\b", re.I)
STOP = frozenset("the a an and or but of to in on for with from at by as is are was were be been it its this that these those i my me we our you your they them he she not no so if then than too very can will just into out up down over under about after before when while which who what how all any each more most some such only also".split())
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
HYPE = re.compile(r"\b(incredible|amazing|massive|insane|ultimate|unbelievable|revolutionary|world[- ]class|cutting[- ]edge|state[- ]of[- ]the[- ]art|unmatched|unparalleled|best[- ](?:in|ever)|the only|nobody else|no one else|number one|game[- ]chang\w+|next[- ]level|powerhouse)\b", re.I)


def facts(path=None) -> dict:
    return json.loads((path or FACTS_PATH).read_text(encoding="utf-8"))


def recent(n: int = 12) -> list[dict]:
    """The last drafts' LinkedIn mode and topic, oldest first."""
    out = []
    for f in sorted(config.DRAFTS.glob("*.json"))[-n:]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if d.get("linkedin_mode"):
            out.append({"mode": d["linkedin_mode"], "topic": d.get("linkedin_topic"), "post": (d.get("posts") or {}).get("linkedin", "")})
    return out


def choose(fx: dict, history: list[dict]) -> tuple[str, str]:
    """-> (mode, topic id). The first post introduces me; a pitch comes only after four posts without one; otherwise the least recently used of story / build / question."""
    every = int((fx.get("rules") or {}).get("pitch_one_post_in", 5))
    modes = [h["mode"] for h in history]
    if not modes:
        mode = "intro"
    else:
        since_pitch = modes[::-1].index("pitch") if "pitch" in modes else len(modes)      # posts since the last pitch
        if len(modes) >= every - 1 and since_pitch >= every - 1:
            mode = "pitch"
        elif "intro" not in modes[-30:] and len(modes) >= 6:                      # the introduction returns rarely: it is what readers tire of
            mode = "intro"
        else:
            last_used = {m: (len(modes) - 1 - modes[::-1].index(m)) if m in modes else -1 for m in ROTATION}
            mode = min(ROTATION, key=lambda m: last_used[m])
    pool_modes = ("story", "build") if mode == "pitch" else (mode,)
    topics = [t for t in fx["topics"] if t["mode"] in pool_modes]
    used = [h["topic"] for h in history if h.get("topic")]
    age = lambda t: used[::-1].index(t["id"]) if t["id"] in used else 10**6           # posts since this topic was last used; never used = oldest
    topic = max(topics, key=lambda t: (age(t), -topics.index(t)))                    # the least recently used; ties go to the first in the file
    return mode, topic["id"]


def topic_facts(fx: dict, topic_id: str) -> dict:
    t = next(x for x in fx["topics"] if x["id"] == topic_id)
    if t.get("built"):
        b = fx["built"][t["built"]]
        return {"id": t["id"], "about": b["what"], "different": [x["say"] for x in b["different"]], "scale": b.get("scale", []), "never_imply": b.get("never_imply", [])}
    return {"id": t["id"], "facts": t["facts"]}


# ---- showcase: one project told as a story, rotated so nothing repeats --------------------------------------------------------------------------------
def showcase(path=None) -> dict | None:
    """config/projects.json, or None when it does not exist (LinkedIn then falls back to the older story / build / question rotation)."""
    try:
        doc = json.loads((path or PROJECTS_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if doc.get("projects") and doc.get("opener") else None


def choose_showcase(doc: dict, history: list[dict]) -> tuple[str, str]:
    """-> ("showcase", "project:angle"). The project told longest ago goes next (never told = first) and tells its next angle it has not told in this cycle. Every project is told once before any is told again, and a project
    returns with its next angle, so the same story is not heard twice until every angle of every project has been used."""
    used = [h["topic"] for h in history if h.get("mode") == SHOWCASE and h.get("topic") and ":" in h["topic"]]
    projects = doc["projects"]
    since = lambda key, items: items[::-1].index(key) if key in items else 10**6          # posts since it was last used; never used = oldest
    every = sum(len(p["angles"]) for p in projects)
    told: set[str] = set()                                  # the angles told in the current cycle: once every angle of every project has been told, a new cycle starts
    for u in used:
        told.add(u)
        if len(told) >= every:
            told = set()
    pids = [u.split(":", 1)[0] for u in used]
    fresh = lambda p: [a for a in p["angles"] if f"{p['id']}:{a['id']}" not in told]
    pr = max((p for p in projects if fresh(p)), key=lambda p: (since(p["id"], pids), -projects.index(p)))     # the project told longest ago that still has a story it has not told this cycle
    return SHOWCASE, f"{pr['id']}:{fresh(pr)[0]['id']}"


def plan(fx: dict, history: list[dict]) -> tuple[str, str]:
    """Today's (mode, topic): a showcase of the next project when config/projects.json exists (and fx gets it, so the gate can see it), otherwise the older rotation."""
    doc = showcase()
    if doc:
        fx["showcase"] = doc
        return choose_showcase(doc, history)
    return choose(fx, history[-12:])


def showcase_view(doc: dict, topic: str, stats: dict | None = None) -> dict:
    """What the writer may use for this post: the project's plain description, the facts of today's angle, the history sentence read from GitHub and the things it must not imply."""
    from . import github_facts
    pid, aid = topic.split(":", 1)
    pr = next(p for p in doc["projects"] if p["id"] == pid)
    an = next(a for a in pr["angles"] if a["id"] == aid)
    by_id = {f["id"]: f for f in pr["facts"]}
    stats = github_facts.load() if stats is None else stats
    hist = github_facts.history_line(stats.get(github_facts._norm(pr.get("repo", ""))))
    return {"project": pr["name"], "what": pr["what"], "story_angle": an["frame"], "facts": [by_id[i]["say"] for i in an["use"]], "history": hist, "invite_for": pr.get("invite_for", ""), "never_imply": pr.get("never_imply", []),
            "_keys": [by_id[i]["keys"] for i in an["use"]]}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z']{4,}", text.lower()) if w not in STOP}


def repeat_problems(text: str, opener: str, recent) -> list[str]:
    """The repeat gate: a post is refused when it reuses a sentence of one of the last 14 posts, or when its wording is mostly the same as one of them (the fixed opener and the closing paragraph are not counted)."""
    out = []
    body = lambda s: "\n\n".join([p for p in re.split(r"\n\s*\n", (s or "").strip()) if p.strip() and p.strip() != opener][:-1])
    sent = lambda s: {" ".join(re.findall(r"[a-z0-9']+", x.lower())) for x in re.split(r"(?<=[.?!])\s+|\n+", s) if len(x.split()) >= 6}
    mine, mine_w = sent(body(text)), _words(body(text))
    for old in list(recent)[-14:]:
        if not old:
            continue
        same = mine & sent(body(old))
        if same:
            out.append(f"linkedin[repeat]: the sentence \"{sorted(same)[0][:70]}\" already appeared in a recent post; say it differently or use another fact")
            break
        ow = _words(body(old))
        if mine_w and ow and len(mine_w & ow) / len(mine_w | ow) >= 0.5:
            out.append("linkedin[repeat]: the wording is mostly the same as a recent post; tell a different part of the story with different words and different facts")
            break
    return out


def showcase_problems(text: str, topic: str, fx: dict, paras: list[str]) -> list[str]:
    """The showcase rules on top of the general ones: the reader's problem first, the fixed showcase line LAST, a story and not an announcement, enough of the project's own facts, and an invitation before the sign-off."""
    doc = fx["showcase"]
    out = []
    first = text.splitlines()[0].strip() if text else ""
    end = text.strip().splitlines()[-1].strip() if text.strip() else ""
    if end != doc["opener"] or text.count(doc["opener"]) != 1:
        out.append(f"linkedin[signoff]: the LAST line, on its own after a blank line and used only once, must be exactly: {doc['opener']}")
    name = next((p["name"] for p in doc["projects"] if p["id"] == topic.split(":", 1)[0]), "")
    if first == doc["opener"] or (name and name.lower() in first.lower()) or re.match(r"(I\b|My\b|This (tool|system|project)\b)", first):
        out.append("linkedin[problem]: the first line must be the READER's problem (a situation a founder or agency owner recognises), not you, your tool or the showcase line")
    paras = [p for p in paras if p.strip() != doc["opener"]]
    for para in paras[0:2]:
        m = ANNOUNCE.search(para)
        if m:
            out.append(f"linkedin[story]: \"{m[0].strip(' .?')}\" announces the project. Tell it as a story: start inside the situation or the problem it began from, and let the project enter as the answer")
            break
    for m in SELL_HARD.finditer(text):
        out.append(f"linkedin[pitchy]: \"{m[0]}\" is hire-me language; invite people to see it, talk it through or put it to use, and do not ask to be hired")
        break
    if not INVITE.search(paras[-1] if paras else ""):
        out.append("linkedin[invite]: the last paragraph must be an invitation to founders, CEOs or agencies: invite them to see it, talk it through or put it to use (for example \"I would be glad to show you how it works\")")
    view = showcase_view(doc, topic, fx.get("_stats"))
    low = text.lower()
    hit = [k for k in view["_keys"] if any(x.lower() in low for x in k)]
    need = min(3, len(view["_keys"]))
    if len(hit) < need:
        out.append(f"linkedin[depth]: the post uses {len(hit)} of this project's facts; use at least {need} of them with their concrete detail, in your own words: " + " | ".join(f[:90] + "..." for f, k in zip(view["facts"], view["_keys"]) if k not in hit)[:700])
    allowed = {x.replace(",", "") for x in NUMBER.findall(json.dumps({k: v for k, v in view.items() if k != "_keys"}, ensure_ascii=False))}
    bad = sorted({x.replace(",", "") for x in NUMBER.findall(text)} - allowed)
    if bad:
        out.append(f"linkedin[numbers]: the number(s) {bad} are not in this project's facts; use only the numbers written there, exactly as written, or no number")
    return out


def _never(text: str, phrases) -> list[str]:
    out = []
    for ph in phrases:
        rx = (r"(?<![A-Za-z])" if ph[:1].isalnum() else "") + re.escape(ph) + (r"(?![A-Za-z])" if ph[-1:].isalnum() else "")
        if re.search(rx, text, re.I):
            out.append(ph)
    return out


def _last_para(t: str) -> str:
    paras = [p for p in re.split(r"\n\s*\n", (t or "").strip()) if p.strip()]
    return paras[-1] if paras else ""


def _alike(a: str, b: str) -> bool:
    wa, wb = set(re.findall(r"[a-z']+", a.lower())), set(re.findall(r"[a-z']+", b.lower()))
    return bool(wa and wb) and len(wa & wb) / len(wa | wb) >= 0.6


def problems(text: str, mode: str, fx: dict, pitch=(), topic: str | None = None, recent=()) -> list[str]:
    """Why this post is not acceptable, as concrete reasons tagged linkedin[...] (empty list = fine). The tags become the keys of the lessons the writer reads next time."""
    text = (text or "").strip()
    out: list[str] = []
    n = captions.words(text)
    if not text:
        return ["linkedin[length]: the post is empty"]
    if not MIN_WORDS <= n <= MAX_WORDS or len(text) > captions.LINKEDIN_CHARS:
        out.append(f"linkedin[length]: the post has {n} words and {len(text)} characters; it must have {MIN_WORDS} to {MAX_WORDS} words and stay under {captions.LINKEDIN_CHARS} characters")
    paras = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    if len(paras) < 3 or any(captions.words(p) > 70 for p in paras):
        out.append("linkedin[shape]: write at least 3 short paragraphs separated by a blank line, none longer than 70 words")
    first = text.splitlines()[0].strip()
    if len(first) > 140 or captions.words(first) > 22:
        out.append(f"linkedin[hook]: the first line is {captions.words(first)} words; make it one curious sentence of 18 words or fewer (LinkedIn shows only the first lines): \"{first[:70]}...\"")
    if OPENERS.search(first) or "!" in first or first.isupper() or EMOJI.search(first):
        out.append(f"linkedin[hook]: the first line \"{first[:70]}\" is a generic or loud opener; start with a specific true detail, an admission or a real question")
    if not re.search(r"\b(I|I'm|I've|I'd|my|me)\b", text):
        out.append("linkedin[shape]: write in the first person (I, my): this is a person talking")
    for m in LINK.finditer(text):
        out.append(f"linkedin[links]: remove \"{m[0]}\"; LinkedIn posts carry no links or web addresses")
        break
    if "#" in text or "!" in text or len(EMOJI.findall(text)) > 1 or "%" in text:
        out.append("linkedin[shape]: no hashtags, no exclamation marks, no percentage figures and at most one emoji")
    for m in INSTAGRAM.finditer(text):
        out.append(f"linkedin[pitchy]: the post says \"{m[0]}\", a sales or Instagram phrase; LinkedIn posts here are personal. Remove it and say it in plain words")
        break
    if mode not in ("pitch", SHOWCASE):
        for m in SELL.finditer(text):
            out.append(f"linkedin[pitchy]: \"{m[0]}\" sells; today is not a pitch day. Remove every offer and invitation to hire")
            break
    for ph in _never(text, (fx.get("never_say") or {}).get("phrases", [])):
        out.append(f"linkedin[never]: the post says \"{ph}\", which the facts file bans")
    if mode != "intro":
        m = SELF_INTRO.search(text) or (re.search(r"AR Designs", text) if mode != "pitch" else None)
        if m:
            out.append(f"linkedin[intro]: the post introduces the writer (\"{m[0]}\"); your profile already shows who you are. Leave out your name, job title and company and start with the story or the point")
    fixed = (fx.get("showcase") or {}).get("opener") if mode == SHOWCASE else None      # the showcase sign-off is the same every time: compare the paragraph before it
    bare = lambda t: (t or "").replace(fixed, "") if fixed else t
    closing = _last_para(bare(text))
    for old in list(recent)[-3:]:
        if old and _alike(closing, _last_para(bare(old))):
            out.append(f"linkedin[repeat]: the closing \"{closing[:70]}\" is almost the same as the closing of a recent post; end differently: the question, a specific closing thought, or a freshly worded invitation")
            break
    if mode == SHOWCASE:
        out += showcase_problems(text, topic or "", fx, paras)
        out += repeat_problems(text, fx["showcase"]["opener"], recent)
    m = WEAK.search(text)
    if m:
        out.append(f"linkedin[weakness]: \"{m[0]}\" admits a weakness, doubt or failure in public, which hurts your reputation with prospects. Friendly does not mean self-critical: say what you decided and what you learned, from a position of experience. A mistake may be told only as something a system got wrong and you fixed")
    for m in HYPE.finditer(text):
        out.append(f"linkedin[hype]: \"{m[0]}\" is a claim that cannot be proven; say the specific thing it does instead")
        break
    for item in (fx.get("never_say") or {}).get("patterns", []):
        m = re.search(item["rx"], text, re.I)
        if m:
            out.append(f"linkedin[never]: the post says \"{m[0][:60]}\"; {item['why']}")
    built = fx["built"].get(next((x.get("built") for x in fx["topics"] if x["id"] == topic), None) or "", {}) if topic and mode == "build" else {}
    items = built.get("different") or []
    low = text.lower()
    hit = [x for x in items if any(k.lower() in low for k in x["keys"])]
    if items and len(hit) < min(2, len(items)):         # everyone can say "I built a lead finder": a build post must say what is DIFFERENT about this one
        left = "; ".join(x["say"][:95] + "..." for x in items if x not in hit)
        out.append(f"linkedin[depth]: the post describes the tool in general terms. Lead with what is DIFFERENT about it: make at least 2 of these points in your own words, each with its concrete detail: {left}"[:900])
    allowed = {x.replace(",", "") for x in NUMBER.findall(json.dumps({k: v for k, v in fx.items() if k not in ("showcase", "_stats")}, ensure_ascii=False))}
    bad_nums = sorted({x.replace(",", "") for x in NUMBER.findall(text)} - allowed)
    if bad_nums and mode != SHOWCASE:       # a showcase post is held to its own project's numbers instead (showcase_problems)
        out.append(f"linkedin[numbers]: the number(s) {bad_nums} are not in the facts file; use only numbers that are written there, or write no number")
    m = COUNT_CLAIM.search(text)
    if m:
        out.append(f"linkedin[numbers]: \"{m[0]}\" claims a count of clients or customers that is not in the facts file; remove it")
    for term, spec in (fx.get("terms") or {}).items():       # a name the reader has never heard of must be explained near the start, in plain words
        for i, para in enumerate(paras):
            if re.search(r"(?<![A-Za-z])" + re.escape(term) + r"(?![A-Za-z])", para, re.I):
                window = " ".join(paras[: i + 2]).lower()
                if not all(any(k in window for k in group) for group in spec["needs"]):
                    out.append(f"linkedin[context]: the post says \"{term}\" but never says what it is; a reader who has never heard of it is lost. Within the first two paragraphs add one plain sentence about it, for example: \"{spec['say']}\"")
                break
    if mode == "question" and not text.rstrip().endswith("?"):
        out.append("linkedin[shape]: a question post must end with its question (the last line ends with a question mark)")
    if mode == "intro" and "Anmol" not in text:
        out.append("linkedin[shape]: an introduction post must say the name Anmol")
    sentences = [s.strip() for s in re.split(r"(?<=[.?!])\s+|\n+", text) if s.strip()]
    declared = [p.strip() for p in pitch if isinstance(p, str) and p.strip()]
    if mode == "pitch":
        if not declared or len(declared) > 3 or any(d not in text for d in declared):
            out.append("linkedin[pitch-share]: list the 1 to 3 offer sentences exactly as written in pitch_sentences (each must appear word for word in the post)")
        else:
            share = captions.words(" ".join(declared)) / max(1, n)
            if share > float((fx.get("rules") or {}).get("pitch_max_share", 0.3)):
                out.append(f"linkedin[pitch-share]: the offer is {share:.0%} of the post; it must be 30% or less. Shorten the offer or lengthen the story")
            hidden = [s for s in sentences if OFFER.search(s) and not any(s in d or d in s for d in declared)]
            if hidden:
                out.append(f"linkedin[pitch-share]: \"{hidden[0][:80]}\" is an offer that is not listed in pitch_sentences")
    elif declared:
        out.append("linkedin[pitch-share]: today is not a pitch day, so pitch_sentences must be empty and the post must contain no offer")
    return out
