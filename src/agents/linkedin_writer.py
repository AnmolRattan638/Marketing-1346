"""Agent: the LinkedIn post. A person talking, written only from config/about_me.json, checked by the gate in src/linkedin_story.py, and never an Instagram caption made longer.

Each rejected draft is recorded as a lesson (the exact mistake) and shown to the next attempt; after three failed attempts there is NO LinkedIn post that day rather than a bad one."""
from __future__ import annotations

import json
import re

from .. import linkedin_story as story, llm, scriptlessons

SYS = ("You write LinkedIn posts in the first person for Anmol Rattan, a young builder in India. Plain, warm, specific and curious. You use only the facts you are given and never invent anything: "
       "no clients, no results, no numbers, no names that are not in the facts. You do not sound like an advertisement.")

BRIEF = {
    "story": "Tell ONE true thing from the facts: the decision you made and the rule you now keep. Say only what the facts say happened: never add a scene, an owner, a client or a quote. Start with the hook, not with a lesson. End with what you do now or the principle you hold. Calm and confident: it is a story about a decision, never a confession.",
    "build": "Show ONE thing you built by leading with what is DIFFERENT about it. The reader assumes anyone can build this kind of tool, so do not explain the category or the basics. Use the DIFFERENT points in the facts: the hook is the single most surprising one, then give 3 of them (most surprising first), each in one plain sentence with its concrete detail, then one line on what it means for a business owner. Do not mention what it cannot do; just never claim anything that is not in the facts (see never_imply). Teach; do not sell.",
    "question": "Say what you do or think about one situation in your work (your own working answer, one or two sentences), then ask the readers one genuine question about how they handle it. The post must END with that question. Do not say you are unsure, stuck or still learning.",
    "intro": "Introduce yourself the way you would at a meetup: who you are, what you have built so far, and that you want to meet people who build things. Warm and plain, no CV list.",
    "pitch": "Write a story or build post as above, PLUS one short paragraph (at most 30% of the post, usually 1 to 2 sentences) saying what you can do for others, using the OFFER below. Calm and plain: no price, no DM, no 'pay after approval', no urgency. List those offer sentences exactly in pitch_sentences.",
}

HOOKS = ("HOOK (the first line only; 18 words or fewer; sentence case): it MUST start with 'I build a' or 'I build an' and say what the thing is and the one surprising thing it does, so a reader is curious and knows what it is at once. "
         "Good: 'I build a lead finder that checks every business is real before anyone contacts it.' 'I build a content system whose voice never reads 24x7 as 24 times 7.' "
         "Never open with 'Small businesses...', 'Many owners...', 'Are you...', 'Did you know' or a greeting. Never promise something the post does not deliver.\n"
         "BODY VOICE: the hook is the only place 'I' leads. After it, the thing is the subject ('It checks...', 'Each lead...', 'The voice...', 'Every script...'); at most ONE sentence after the hook may start with I or My. "
         "NO SCENES, NO PEOPLE: tell nothing that is not in the facts: no owner who replied, no client who said something, no 'recently', 'last week' or 'some clients'. "
         "NEVER WRITE about follow-ups, replies, silence, waiting, pressure, lost trust, being slow or being late: a prospect reads any of it as a flaw in how you work. Write only what the system does and what you decided.")


def prompt(fx: dict, mode: str, topic_id: str, notes: str = "", recent_posts=(), text_only: bool = True) -> str:
    about = ({"who": fx["who"], "client_work": fx["client_work"], "goals": fx["goals"]} if mode == "intro" else {"goals": fx["goals"]})   # only the introduction post gets your profile: it is what the writer repeats
    firsts = [p.strip().splitlines()[0] for p in recent_posts if p and p.strip()][-4:]
    lasts = [p.strip().splitlines()[-1] for p in recent_posts if p and p.strip()][-4:]
    avoid = (("\nRECENT FIRST LINES (every hook starts with I build a; finish the sentence differently, about a different thing or point):\n- " + "\n- ".join(firsts) + "\n") if firsts else "") + (("RECENT CLOSING LINES (end differently: do not reuse their wording):\n- " + "\n- ".join(lasts) + "\n") if lasts else "")
    pic = ("TODAY THE POST HAS NO PICTURE (text only): it must stand on its words alone; never refer to an image, card, screenshot or 'above'. LinkedIn shows only the first 2-3 lines before 'see more', "
           "so the first line carries the hook and the second gives the reason to keep reading.\n") if text_only else ""
    offer = f"\nOFFER (the only thing you may offer, and only today): {fx['offer']}\n" if mode == "pitch" else ""
    return f"""ABOUT ANMOL (the only facts you may use about him; add nothing){' and write the introduction' if mode == 'intro' else ''}:
{json.dumps(about, ensure_ascii=False)}

TODAY'S POST: mode = {mode}. {BRIEF[mode]}
TOPIC FACTS (the heart of the post; use them and add nothing that is not here):
{json.dumps(story.topic_facts(fx, topic_id), ensure_ascii=False)}
{offer}
{HOOKS}
{pic}
TONE: warm, calm and confident, like a capable professional talking to peers. Friendly does not mean self-critical: never admit weakness, doubt, confusion, failure, inexperience or a mistake you keep making. Say what you built, what you decided and what you learned, as insight. A mistake may be told only as something a system got wrong and you fixed.
CONTEXT FIRST: assume the reader has never heard of anything you built. The first time you name one of these, explain it in one plain sentence within the first two paragraphs, BEFORE the point of the story. The first line may be curious, but by the second or third line the reader must know what the thing is.
PLAIN DESCRIPTIONS you may use: {json.dumps({k: v["say"] for k, v in (fx.get("terms") or {}).items()}, ensure_ascii=False)}

SHAPE: {story.MIN_WORDS} to {story.MAX_WORDS} words. First line = the hook. Then 3 to 5 short paragraphs (1 to 3 sentences each), a blank line between them. The hook says "I build a...", the body is about the thing. Plain English, short sentences, concrete detail.
End with something different each time: the question, a specific closing thought, or a short invitation worded freshly (never the same closing sentence twice). No hashtags, no links, no exclamation marks, no percentages, at most one emoji.
NEVER INTRODUCE YOURSELF{' (except in this introduction post)' if mode == 'intro' else ''}: {'' if mode == 'intro' else 'no name, no job title, no company, no "I am Anmol", no "founder of": your profile already shows who you are, so start with the story or the point.'}
BANNED: DM, prices, 'pay after approval', discounts, urgency, 'game changer', hire-me language, client names, any number or count that is not in the facts above, claims about results.
{scriptlessons.prompt_block(scope="linkedin")}{avoid}{notes}
Return JSON: {{"post": "the full post text", "pitch_sentences": [{'"each offer sentence, copied exactly from the post"' if mode == 'pitch' else ''}]}}"""


def clean(text) -> str:
    return re.sub(r"\n{3,}", "\n\n", str(text or "").replace("\r", "")).strip()


def run(mode: str, topic_id: str, fx: dict | None = None, ask=None, recent_posts=(), tries: int = 3, text_only: bool = True) -> dict:
    """-> {"post": text or "", "mode", "topic", "attempts", "problems"}. `ask(prompt, system)` returns the model's JSON as a dict (tests pass a fake)."""
    fx = fx or story.facts()
    ask = ask or (lambda p, s: llm.ask_json(llm.gemini, p, s))
    notes, bad = "", []
    for attempt in range(1, tries + 1):
        data = ask(prompt(fx, mode, topic_id, notes, recent_posts, text_only), SYS) or {}
        text = clean(data.get("post"))
        bad = story.problems(text, mode, fx, data.get("pitch_sentences") or [], topic_id, recent_posts)
        if not bad:
            return {"post": text, "mode": mode, "topic": topic_id, "attempts": attempt, "problems": []}
        if text:                                          # an empty or missing reply is an outage, not a writing mistake: it is retried but never becomes a lesson
            scriptlessons.record(bad)
        notes = "\nYOUR LAST DRAFT WAS REJECTED. Fix exactly these and change nothing else:\n- " + "\n- ".join(bad) + "\n"
    return {"post": "", "mode": mode, "topic": topic_id, "attempts": tries, "problems": bad}
