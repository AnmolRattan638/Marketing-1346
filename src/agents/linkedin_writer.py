"""Agent: the LinkedIn post. A person talking, written only from config/about_me.json, checked by the gate in src/linkedin_story.py, and never an Instagram caption made longer.

Each rejected draft is recorded as a lesson (the exact mistake) and shown to the next attempt; after three failed attempts there is NO LinkedIn post that day rather than a bad one."""
from __future__ import annotations

import json
import re

from .. import linkedin_story as story, llm, scriptlessons

SYS = ("You write LinkedIn posts in the first person for Anmol Rattan, a young builder in India. Plain, warm, specific and curious. You use only the facts you are given and never invent anything: "
       "no clients, no results, no numbers, no names that are not in the facts. You do not sound like an advertisement.")

BRIEF = {
    "story": "Tell ONE true moment, the decision you made, and what it taught you. Start inside the moment (what happened), not with a lesson. End with what you do now or the principle you hold. Calm and confident: it is a story about a decision, never a confession.",
    "build": "Show ONE thing you built by leading with what is DIFFERENT about it. The reader assumes anyone can build this kind of tool, so do not explain the category or the basics. Use the DIFFERENT points in the facts: the hook is the single most surprising one, then give 3 of them (most surprising first), each in one plain sentence with its concrete detail, then one line on what it means for a business owner. Do not mention what it cannot do; just never claim anything that is not in the facts (see never_imply). Teach; do not sell.",
    "question": "Say what you do or think about one situation in your work (your own working answer, one or two sentences), then ask the readers one genuine question about how they handle it. The post must END with that question. Do not say you are unsure, stuck or still learning.",
    "intro": "Introduce yourself the way you would at a meetup: who you are, what you have built so far, and that you want to meet people who build things. Warm and plain, no CV list.",
    "showcase": ("A SHOWCASE post for founders, CEOs and creative marketing agencies. The FIRST LINE is the READER's problem: a concrete moment a founder or agency owner recognises (lost time, lost customers, a lead gone cold), in 18 words or fewer, never about you or your tool. The LAST LINE is fixed: copy it exactly. Tell the project as a STORY, never as an announcement: do not start a sentence with 'I built', 'I made' or 'I created' in the first two paragraphs. "
                 "Stay with the problem for the first short paragraph, then let the project enter as the answer, then walk through how it works in the order that keeps the reader leaning in, the most striking concrete detail first. "
                 "Make the reader SEE it: dramatise with vivid, concrete detail and strong plain verbs, but use every number exactly as written in the facts and add no fact, client, quote, result, date or event that is not there ('exaggerate' here means vivid, never inflated). "
                 "You may follow an unnamed record through the system in general terms (a lead starts as a line in a funding feed) but invent no company, person or figure. Use at least 3 of the facts with their detail. "
                 "Before the fixed last line, END with an invitation of one or two sentences, worded freshly, to founders, CEOs or agencies: to see it working, to talk it through, or to put it to use in their own business (see invite_for). No DM, no price, no link, no 'hire me', no urgency, no pitch_sentences."),
    "pitch": "Write a story or build post as above, PLUS one short paragraph (at most 30% of the post, usually 1 to 2 sentences) saying what you can do for others, using the OFFER below. Calm and plain: no price, no DM, no 'pay after approval', no urgency. List those offer sentences exactly in pitch_sentences.",
}

HOOKS = ("HOOK (the first line only; 18 words or fewer; sentence case): make a reader curious about something TRUE that the post then explains. Good shapes: a specific odd detail "
         "('My content system once read “24x7” as “24 times 7.”'), a specific decision ('I open every first message with the owner\'s problem, not my service.'), a real question ('How do you know a lead is real before you message it?'). "
         "Never open with 'Small businesses...', 'Many owners...', 'Are you...', 'Did you know' or a greeting. Never promise something the post does not deliver.")


def showcase_prompt(fx: dict, topic_id: str, notes: str = "", recent_posts=(), text_only: bool = True) -> str:
    """The prompt of a showcase post: only this project's facts for today's story angle, the fixed opener, and what the recent posts said, so it is told differently."""
    doc = fx["showcase"]
    view = {k: v for k, v in story.showcase_view(doc, topic_id, fx.get("_stats")).items() if k != "_keys"}
    bodies = [b for b in (p.replace(doc["opener"], "").strip() for p in recent_posts if p) if b]      # older posts began with the fixed line, newer ones end with it
    firsts = [b.splitlines()[0] for b in bodies][-5:]
    lasts = [b.splitlines()[-1] for b in bodies][-5:]
    avoid = (("\nHOW RECENT POSTS BEGAN (do not reuse their wording or shape):\n- " + "\n- ".join(f for f in firsts if f) + "\n") if any(firsts) else "") + (("RECENT CLOSINGS (end differently):\n- " + "\n- ".join(lasts) + "\n") if lasts else "")
    pic = "TODAY THE POST HAS NO PICTURE (text only): it must stand on its words alone; never refer to an image, card, screenshot or 'above'.\n" if text_only else ""
    return f"""LAST LINE (copy exactly, on its own after a blank line): {doc['opener']}

PROJECT TO SHOW TODAY (the only facts you may use; add nothing):
{json.dumps(view, ensure_ascii=False)}

TODAY'S POST: mode = showcase. {BRIEF['showcase']}
STORY ANGLE for today: {view['story_angle']}
{pic}CONTEXT FIRST: assume the reader has never heard of this project. Within the first two paragraphs say in one plain sentence what it is (see "what"), before the details.
PLAIN DESCRIPTIONS you may use: {json.dumps({k: v["say"] for k, v in (fx.get("terms") or {}).items()}, ensure_ascii=False)}
TONE: warm, calm and confident, like a capable professional showing his work to peers. Never admit weakness, doubt, failure or inexperience. No hype words (incredible, amazing, game-changing).
SHAPE: {story.MIN_WORDS} to {story.MAX_WORDS} words in total including the fixed last line. Then 3 to 5 short paragraphs (1 to 3 sentences each) with a blank line between them. First person where natural. Plain English, short sentences. No hashtags, no links, no exclamation marks, no percentages, at most one emoji.
Never introduce yourself: no name, job title or company; the profile already shows who you are.
{scriptlessons.prompt_block(scope="linkedin")}{avoid}{notes}
Return JSON: {{"post": "the full post text", "pitch_sentences": []}}"""


def prompt(fx: dict, mode: str, topic_id: str, notes: str = "", recent_posts=(), text_only: bool = True) -> str:
    if mode == story.SHOWCASE:
        return showcase_prompt(fx, topic_id, notes, recent_posts, text_only)
    about = ({"who": fx["who"], "client_work": fx["client_work"], "goals": fx["goals"]} if mode == "intro" else {"goals": fx["goals"]})   # only the introduction post gets your profile: it is what the writer repeats
    firsts = [p.strip().splitlines()[0] for p in recent_posts if p and p.strip()][-4:]
    lasts = [p.strip().splitlines()[-1] for p in recent_posts if p and p.strip()][-4:]
    avoid = (("\nRECENT FIRST LINES (do not reuse their wording or shape):\n- " + "\n- ".join(firsts) + "\n") if firsts else "") + (("RECENT CLOSING LINES (end differently: do not reuse their wording):\n- " + "\n- ".join(lasts) + "\n") if lasts else "")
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

SHAPE: {story.MIN_WORDS} to {story.MAX_WORDS} words. First line = the hook. Then 3 to 5 short paragraphs (1 to 3 sentences each), a blank line between them. First person ("I", "my"). Plain English, short sentences, concrete detail.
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
