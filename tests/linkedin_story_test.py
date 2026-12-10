"""LinkedIn is a person talking, not an ad: rotation (a pitch only one post in five, at most 30%), the gate (no DM/price/pay-after-approval, no banned facts, no number outside the facts file,
a curious hook), the writer's retry with concrete lessons, no post at all when nothing passes, and publishing skips an empty post."""
import json, pathlib, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from src import config, linkedin_story as ls, scriptlessons as SL
from src.agents import linkedin_writer as lw

fx = ls.facts()
SL.STATE = pathlib.Path(tempfile.mkdtemp()) / "lessons.json"
GOOD = ("I build a content system whose AI voice no longer reads “24x7” as “24 times 7.”\n\n"
        "It is a program that writes short videos, reads them out in an AI voice and posts them every day. The voiceover sounded strange, though the script was fine, because the voice said the symbol the way it was written.\n\n"
        "A closer look found more. A price ran into the next word. “4K” became “4 thousand”. A slash turned a short phrase into nonsense.\n\n"
        "The fix is a pronunciation list built from those mistakes. Each word the voice says wrongly is listed with how it should be said, and every script is checked against the list before anything is recorded, so the same mistake cannot reach a listener twice.\n\n"
        "It is a small fix with a clear lesson: a system that talks has to be checked by listening, not only by reading.\n\n"
        "If you build things too, I would like to connect and hear what you got wrong first.")
assert ls.MIN_WORDS <= len(GOOD.split()) <= ls.MAX_WORDS, len(GOOD.split())
assert ls.problems(GOOD, "story", fx) == [], ls.problems(GOOD, "story", fx)

# 1. rotation: intro first, a pitch exactly one post in five, every topic used before one repeats
h, seq = [], []
for _ in range(15):
    m, t = ls.choose(fx, h); seq.append(m); h.append({"mode": m, "topic": t})
assert seq[0] == "intro" and seq.count("pitch") == 3 and [i for i, m in enumerate(seq) if m == "pitch"] == [4, 9, 14], seq
assert "pitch" not in seq[:4] and all(seq[i] != "pitch" or seq[i - 1] != "pitch" for i in range(1, 15))
for _ in range(25):                                          # a longer run, so every story topic has had its turn
    m, t = ls.choose(fx, h); h.append({"mode": m, "topic": t})
pool = {t["id"] for t in fx["topics"] if t["mode"] == "story"}
seen_t = set()
for x in h:                                                  # a story topic (told on a story day or under a pitch) repeats only after ALL of them were used
    if x["topic"] in pool:
        if x["topic"] in seen_t:
            assert seen_t == pool, (x["topic"], seen_t)
            break
        seen_t.add(x["topic"])
assert seen_t == pool
# 2. the gate: each of your rules, with a concrete reason
def tags(text, mode="story", pitch=()): return sorted({p.split("]")[0].split("[")[1] for p in ls.problems(text, mode, fx, pitch)})
assert "pitchy" in tags(GOOD + "\n\nDM SITE and pay after approval.") and "pitchy" in tags(GOOD.replace("connect", "connect, prices start at ₹999"))
assert "pitchy" in tags(GOOD + "\n\nHire me for your website.") and "pitchy" not in tags(GOOD + "\n\nHire me for your website.", "pitch", ["Hire me for your website."]), "a sell phrase is only allowed on a pitch day"
assert "never" in tags(GOOD.replace("I build a content system", "Ratty, my chatbot")) and "never" in tags(GOOD.replace("a system", "a student project"))
assert "never" in tags(GOOD.replace("build things", "build things since 3 years"))
assert "numbers" in tags(GOOD.replace("every script", "every one of 500 scripts")) and "numbers" in tags(GOOD + "\n\nI have 5 clients.")
assert ls.problems(GOOD.replace("24x7", "24x7"), "story", fx) == [], "numbers that are in the facts file (24, 7, 4) are fine"
assert "hook" in tags(GOOD.replace(GOOD.splitlines()[0], "Small businesses waste hours on this every week.")) and "hook" in tags(GOOD.replace(GOOD.splitlines()[0], "THIS CHANGES EVERYTHING!"))
assert "hook" in tags(GOOD.replace(GOOD.splitlines()[0], "word " * 30)), "a hook over 22 words"
assert "links" in tags(GOOD + "\n\nSee anmolrattan.netlify.app") and "shape" in tags(GOOD + " #buildinpublic") and "length" in tags("Too short.\n\nReally.\n\nYes.")
assert "shape" in tags(GOOD, "question"), "a question post must end with its question"
assert tags(GOOD.rstrip(" .") + "?\n", "question") == [], "...and passes when it does"
assert "shape" in tags(GOOD.replace("Anmol", "x"), "intro")
reason = ls.problems(GOOD.replace("It is a program", "Ratty is a program"), "story", fx)[0]
assert "\"Ratty\"" in reason and reason.startswith("linkedin[never]:"), reason
for line in ("The client pays only after approving the work.", "Payment happens only after you approve the final clip.", "You pay after you approve it.", "Pay once approved."):
    assert "pitchy" in tags(GOOD.replace("connect", "connect. " + line)), line          # the phrases from the post that slipped through before
assert tags(GOOD.replace("connect", "connect. I paid for the domain after testing it")) == [], "ordinary words are not flagged"
# 2b. context: the post that got 136 impressions named "my content system" and never said what it is
REAL = ("My content system once read “24x7” as “24 x 7.”\n\nIt sounded wrong. I kept listening to the recordings.\n\nSome amounts ran into the next word. “4K” became “4 thousand.” “show/hide” turned into nonsense and I noted them all.\n\n"
        "I built a pronunciation list. Now every script is checked for words the voice would say wrong before it is recorded. I do not skip this step, every time.\n\nI used to record first and fix later. Now I check first. It takes longer and sounds right every time.\n\n"
        "The voice does not forgive small mistakes. I am still working it out. If you build things, I would be glad to connect.")
assert "context" in tags(REAL), tags(REAL)
assert [p for p in ls.problems(REAL, "story", fx) if "[context]" in p][0].count("content system") == 1 and "writes my scripts and posts" in ls.problems(REAL, "story", fx)[0] + " ".join(ls.problems(REAL, "story", fx))
assert "context" not in tags(GOOD), "explained in the second paragraph: fine"
assert "context" in tags(GOOD.replace("It is a program that writes short videos, reads them out in an AI voice and posts them every day. ", "")), "remove the explanation and it fails"
assert "context" in tags(GOOD.replace("I build a content system", "Our Lead Finder").replace("It is a program that writes short videos, reads them out in an AI voice and posts them every day. ", "")), "every named thing needs its explanation"
assert "context" not in tags(GOOD.replace("I build a content system", "My small program").replace("It is a program that writes short videos, reads them out in an AI voice and posts them every day. ", "")), "no named thing, nothing to explain"
for tid in ("24x7", "rejects-itself", "tool-to-platform"):
    assert any("automated content system" in f or "Lead Finder is a tool" in f for f in ls.topic_facts(fx, tid)["facts"][:1]), tid     # those stories start by saying what the thing is
assert "CONTEXT FIRST" in lw.prompt(fx, "story", "24x7") and "writes my scripts and posts" in lw.prompt(fx, "story", "24x7")
# 3. a pitch day: the offer is declared word for word and is at most 30% of the post
offer = "I build websites for small businesses and I am open to freelance projects."
pitch_post = GOOD + "\n\n" + offer
assert tags(pitch_post, "pitch", [offer]) == [] or tags(pitch_post, "pitch", [offer]) == ["length"], tags(pitch_post, "pitch", [offer])
assert "pitch-share" in tags(pitch_post, "pitch"), "an undeclared offer"
assert "pitch-share" in tags(pitch_post, "pitch", ["I never wrote this sentence."])
long_offer = " ".join([offer] * 14)
assert "pitch-share" in tags(GOOD + "\n\n" + long_offer, "pitch", [long_offer]) or "length" in tags(GOOD + "\n\n" + long_offer, "pitch", [long_offer])
assert "pitch-share" in tags(GOOD, "story", [offer]), "no offer on a normal day"
assert "pitch-share" in tags(GOOD + "\n\nI can help you with a website, message me.", "pitch", [offer]), "a hidden offer outside the declared sentences"

# 4. the writer: a rejected draft is recorded as a concrete lesson, shown to the next attempt, and the post that finally passes is used
seen = []
def ask(prompt, system):
    seen.append(prompt)
    return {"post": GOOD.replace("I build a content system", "Ratty, my chatbot")} if len(seen) == 1 else {"post": GOOD}
res = lw.run("story", "24x7", fx, ask=ask)
assert res["post"] == GOOD and res["attempts"] == 2 and res["problems"] == []
assert "YOUR LAST DRAFT WAS REJECTED" in seen[1] and "\"Ratty\"" in seen[1], "the next attempt is told exactly what failed"
lessons = SL.load()
assert lessons["linkedin-never"]["count"] == 1 and "Ratty" in lessons["linkedin-never"]["recent"][-1]["mistake"], lessons
nxt = lw.prompt(fx, "story", "24x7")
assert "LAST TIME you wrote this and it was rejected" in nxt and "Ratty" in nxt and "A LinkedIn post is a person talking" in nxt, "the lesson reaches the next day's prompt"
assert "no ALL-CAPS word except the DM keyword" not in nxt, "reel lessons stay out of the LinkedIn prompt"
assert "linkedin-never" not in SL.prompt_block() and "Ratty" not in SL.prompt_block(), "and LinkedIn lessons stay out of the reel prompt"
# prompt content: facts only, hook guidance, no Instagram pitch
p = lw.prompt(fx, "intro", "who-i-am")
assert "ABOUT ANMOL" in p and "Himachal Pradesh" in p and "Old British House" not in p and "HOOK" in p and "BANNED: DM, prices" in p
assert "OFFER" not in p and "OFFER (the only thing you may offer" in lw.prompt(fx, "pitch", "tool-to-platform")
# 5. nothing passes -> no post (and a lesson for each attempt), never a bad post
SL.STATE = pathlib.Path(tempfile.mkdtemp()) / "lessons2.json"
none = lw.run("story", "24x7", fx, ask=lambda p, s: {"post": "Small businesses need DM SITE now!"}, tries=3)
assert none["post"] == "" and none["attempts"] == 3 and none["problems"], none
assert SL.load()["linkedin-pitchy"]["count"] >= 1 and SL.load()["linkedin-hook"]["count"] >= 1
# 5b. an empty or missing reply is an outage, not a writing mistake: retried, never recorded as a lesson
SL.STATE = pathlib.Path(tempfile.mkdtemp()) / "lessons3.json"
calls = []
out = lw.run("story", "24x7", fx, ask=lambda p, s: calls.append(1) or {}, tries=3)
assert out["post"] == "" and len(calls) == 3 and SL.load() == {}, (out, SL.load())
# 6. the facts file is complete and safe
assert all(t["mode"] in ("story", "build", "question", "intro") for t in fx["topics"]) and len({t["id"] for t in fx["topics"]}) == len(fx["topics"])
assert {t["mode"] for t in fx["topics"]} == {"story", "build", "question", "intro"}
for t in fx["topics"]:
    assert ls.topic_facts(fx, t["id"])
assert "Old British House" in fx["never_say"]["phrases"] and "oldbritishhouse" not in json.dumps({k: v for k, v in fx.items() if k != "never_say"}).lower()
assert fx["rules"]["pitch_max_share"] == 0.3 and fx["rules"]["pitch_one_post_in"] == 5

# 7. publishing skips an empty LinkedIn post and the humanizer never touches LinkedIn
from src import humanize
assert humanize.humanize_posts.__defaults__ == (("linkedin",),)
src = (config.ROOT / "src" / "publish.py").read_text(encoding="utf-8")
assert 'no post today, nothing was posted' in src
print("linkedin story test passed: one pitch in five, 30% cap, gate rules, concrete lessons, no post when nothing passes")

# ------------------------------------------------------------------ lead with what is DIFFERENT (everyone can say "I built a lead finder")
DIFF = ("I build a lead finder that does not only guess from Google Maps: it also looks for businesses that have just opened.\n\n"
        "Lead Finder is a tool that finds local businesses and checks every lead before anyone contacts it. It searches public news for a new hotel, clinic or gym opening, because a business that has just opened needs a website and customers now. "
        "It also searches recent public posts for owners who are asking for a service, like a clinic looking for a website developer.\n\n"
        "Then it verifies each lead in three stages. The Google listing must be open, the phone number must be a valid Indian number that matches the website, and the email domain must really accept mail.\n\n"
        "It reads the business's own website and finds its public Instagram, Facebook and LinkedIn pages. It spots gaps such as no blog or no online booking, then writes a pitch angle and a one-line opening message from that business's own evidence.\n\n"
        "If you build tools for finding customers, I would like to connect and hear what you check before you reach out.")
GENERIC = ("I build a lead finder.\n\nIt is a tool that finds leads for small businesses. You pick a city and a type of business, and it gives you a list of names and phone numbers.\n\n"
           "It was made for my own work, as a list that can be called every week without searching by hand.\n\n"
           "It saves time and gets used regularly. The list comes in a spreadsheet that is read each morning with tea. It is cleaned, sorted, and the people at the top of the list come first.\n\n"
           "It took a few weeks to build and taught a lot about spreadsheets and phone numbers along the way. If you build things too, I would like to connect.")
tb = lambda text, topic="lead-finder", mode="build": sorted({p.split("]")[0].split("[")[1] for p in ls.problems(text, mode, fx, (), topic)})
assert ls.MIN_WORDS <= len(GENERIC.split()) <= ls.MAX_WORDS and ls.MIN_WORDS <= len(DIFF.split()) <= ls.MAX_WORDS, (len(GENERIC.split()), len(DIFF.split()))
assert tb(DIFF) == [], ls.problems(DIFF, "build", fx, (), "lead-finder")
assert tb(GENERIC) == ["depth"], tb(GENERIC)
depth = [p for p in ls.problems(GENERIC, "build", fx, (), "lead-finder") if "[depth]" in p][0]
assert "DIFFERENT" in depth and "just opened" in depth or "newly opened" in depth.lower() or "asking for a service" in depth, depth
assert tb(GENERIC, mode="story") == [] or "depth" not in tb(GENERIC, mode="story"), "the depth rule is for build posts only"
assert "depth" not in tb(GENERIC, topic=None), "no topic, no depth rule (old callers)"
# hype and the banned claims
assert "hype" in tb(DIFF + " It is a game changer.") and "hype" in tb(DIFF.replace("it also looks", "it is the only one that also looks")) and "hype" in tb(DIFF + " Truly world-class work.")
assert "never" in tb(DIFF + " It scrapes Instagram and LinkedIn profiles.") and "never" in tb(DIFF + " It logs in and scrapes Facebook pages.")
assert "never" in tb(DIFF + " It buys contact data.") and "never" in tb(DIFF + " My clients use it every day.") and "never" in tb(DIFF + " Businesses already use it.")
assert "never" not in tb(DIFF), "'finds their public Instagram, Facebook and LinkedIn pages' is true and allowed"
# the facts: every project says what is different, with checked numbers and what not to imply
for key, n in (("lead_finder", 6), ("localsignal", 4), ("content_system", 5), ("seo_agent", 3), ("sample_pages", 3)):
    b = fx["built"][key]
    assert len(b["different"]) >= n and all(x["say"] and x["keys"] for x in b["different"]) and b["never_imply"], key
facts_txt = json.dumps(fx)
assert "More than 6,000 sample pages" in facts_txt and "153" not in facts_txt, "the sample-page count is the real one (the repo holds more than 6,000)"
assert "public pages and posts only" in facts_txt and "logs in to Instagram" in facts_txt
assert {t["built"] for t in fx["topics"] if t["mode"] == "build"} == {"lead_finder", "sample_pages", "localsignal", "content_system", "seo_agent"}
# the prompt leads with the differences, and the writer retries a generic draft with the exact reason
p = lw.prompt(fx, "build", "lead-finder")
assert "leading with what is DIFFERENT" in p and "newly opened businesses" in p and "never_imply" in p and "honest limit" not in p and "Do not mention what it cannot do" in p
SL.STATE = pathlib.Path(tempfile.mkdtemp()) / "lessons4.json"; seen2 = []
def ask_d(prompt, system): seen2.append(prompt); return {"post": GENERIC if len(seen2) == 1 else DIFF}
r = lw.run("build", "lead-finder", fx, ask=ask_d)
assert r["post"] == DIFF and r["attempts"] == 2 and "linkedin[depth]" in seen2[1] and "DIFFERENT" in seen2[1]
assert SL.load()["linkedin-depth"]["count"] == 1 and "describes the tool in general terms" in SL.load()["linkedin-depth"]["recent"][-1]["mistake"]
assert "A build post must lead with what is DIFFERENT" in lw.prompt(fx, "build", "lead-finder"), "the lesson reaches the next prompt"
print("different-first test passed: generic builds rejected, differences lead, hype and false claims blocked, facts verified")

# ------------------------------------------------------------------ cost is never a selling point (to a prospect "built for free" reads as "he will do mine for free")
assert "cost" not in fx["who"] and fx["internal_do_not_post"]["built_without_spending"].startswith("Everything I have built")
writer_facts = json.dumps({k: v for k, v in fx.items() if k not in ("internal_do_not_post", "never_say", "_help")}).lower()
for bad in ("rupee", "without spending", "free tier", "for free", "no cost", "cheap"):
    assert bad not in writer_facts, f"'{bad}' must not reach the writer"
assert any(t["id"] == "built-to-run-lean" for t in fx["topics"]) and not any(t["id"] == "zero-rupee-stack" for t in fx["topics"])
assert "internal_do_not_post" not in lw.prompt(fx, "story", "built-to-run-lean") and "single rupee" not in lw.prompt(fx, "build", "lead-finder")
for phrase in ("I built all of it without spending a single rupee.", "It cost me nothing to build.", "I built it for free.", "Built on free tiers.", "It runs on a free plan.", "A zero-cost stack.",
               "Built on a shoestring budget.", "Cheap to run.", "It cost me zero rupees.", "The service is free for clients.", "It is free for everyone."):
    assert "never" in tags(GOOD + " " + phrase), phrase
assert tags(GOOD + " I built it lean, with a budget for every part, so it keeps running without me watching it.") == [], "the same facts told as engineering are fine"
for key in ("lead_finder", "localsignal", "content_system", "seo_agent", "sample_pages"):
    assert any(x["keys"] for x in fx["built"][key]["different"]) and any("never mention what it cost" in n for n in fx["built"][key]["never_imply"]), key
print("cost-is-not-a-selling-point test passed")

# ------------------------------------------------------------------ no self-introduction (and no stock closing) outside the introduction post
INTRO2 = GOOD.replace("I build a content system whose", "I am Anmol, and I build a content system whose", 1)
assert tags(INTRO2, "intro") == [] and "intro" in tags(INTRO2, "story") and "intro" in tags(INTRO2, "build") and "intro" in tags(INTRO2, "question") and "intro" in tags(INTRO2, "pitch", []), "only the introduction post may introduce"
for phrase in ("I am Anmol, founder of AR Designs, based in Himachal Pradesh.", "I'm Anmol and I build things.", "My name is Anmol.", "This is Anmol.", "I am a freelance web developer.", "I am the founder of a small studio.", "As a founder of AR Designs I see this daily."):
    assert "intro" in tags(GOOD + " " + phrase), phrase
assert "intro" in tags(GOOD + " At AR Designs I do this daily.") and "intro" not in tags(GOOD + " At AR Designs I do this daily.", "pitch", []), "the company name may appear on a pitch day only"
for ok in ("I am still working it out.", "This is a small fix.", "I am open to freelance projects.", "I am a big fan of spreadsheets."):
    assert "intro" not in tags(GOOD + " " + ok), ok
r = [p for p in ls.problems(GOOD + " I am Anmol, founder of AR Designs.", "story", fx) if "[intro]" in p][0]
assert "I am Anmol" in r and "profile already shows who you are" in r, r
# the prompt: only the introduction post is given the profile (that is what the writer kept repeating)
ps, pi = lw.prompt(fx, "story", "24x7"), lw.prompt(fx, "intro", "who-i-am")
for w in ("Founder, AR Designs", "Himachal Pradesh", "homestay in Dehradun", "who is talking"):
    assert w not in ps, w
assert "NEVER INTRODUCE YOURSELF:" in ps and 'no "I am Anmol"' in ps and "reader must know what the thing is" in ps
assert "Founder, AR Designs" in pi and "Himachal Pradesh" in pi and "write the introduction" in pi and "(except in this introduction post)" in pi
assert "never the same closing sentence twice" in ps and "invites people who build things to connect" not in ps
# the introduction returns rarely
h2, seq2 = [], []
for _ in range(31):
    m, t = ls.choose(fx, h2); seq2.append(m); h2.append({"mode": m, "topic": t})
assert seq2.count("intro") == 1 and seq2[0] == "intro", seq2
# the same closing line every post is rejected (the real closings of the last posts)
c1, c2, c3 = "If you build things too, I would love to connect.", "If you build things, I would be glad to connect.", "What other checks do you trust when you verify a lead before messaging it?"
assert ls._alike(c1, c2) and not ls._alike(c1, c3)
last = GOOD.split("\n\n")[-1]
assert "repeat" in sorted({p.split("]")[0].split("[")[1] for p in ls.problems(GOOD, "story", fx, (), None, [GOOD])}), "identical closing"
assert "repeat" in sorted({p.split("]")[0].split("[")[1] for p in ls.problems(GOOD.replace(last, c1), "story", fx, (), None, [GOOD.replace(last, c2)])}), "the stock closing, reworded"
assert "repeat" not in sorted({p.split("]")[0].split("[")[1] for p in ls.problems(GOOD.replace(last, c3), "story", fx, (), None, [GOOD.replace(last, c2)])}), "a different closing is fine"
assert "repeat" not in sorted({p.split("]")[0].split("[")[1] for p in ls.problems(GOOD, "story", fx)}), "no recent posts, nothing to repeat"
# the writer retries a self-introduction and a repeated closing, with the exact reason, and records lessons
SL.STATE = pathlib.Path(tempfile.mkdtemp()) / "lessons5.json"; seen3 = []
def ask_i(prompt, system): seen3.append(prompt); return {"post": GOOD.replace("I build a content system whose", "I am Anmol, founder of AR Designs, and I build a content system whose", 1)} if len(seen3) == 1 else {"post": GOOD}
r1 = lw.run("story", "24x7", fx, ask=ask_i)
assert r1["post"] == GOOD and r1["attempts"] == 2 and "linkedin[intro]" in seen3[1] and "I am Anmol" in seen3[1]
assert SL.load()["linkedin-intro"]["count"] == 1 and "I am Anmol" in SL.load()["linkedin-intro"]["recent"][-1]["mistake"]
assert "Never introduce yourself" in lw.prompt(fx, "story", "24x7"), "the lesson reaches the next prompt"
seen4 = []
def ask_r(prompt, system): seen4.append(prompt); return {"post": GOOD} if len(seen4) == 1 else {"post": GOOD.replace(last, c3)}
r2 = lw.run("story", "24x7", fx, ask=ask_r, recent_posts=[GOOD])
assert r2["attempts"] == 2 and "linkedin[repeat]" in seen4[1] and r2["post"].rstrip().endswith("?")
assert "RECENT CLOSING LINES" in seen4[0] and last in seen4[0], "the writer is shown the recent closings to avoid"
print("no-introduction test passed: profile only in the intro post, self-introductions and stock closings rejected, intro is rare")

# ------------------------------------------------------------------ reputation: friendly never means self-critical (the two posts that went out on 3 and 4 Dec)
weak_lines = ("I built a website for a client and I am unsure how to talk about it.", "I am still figuring out the right way to do that.", "I am not sure how builders ask a client for permission to name them.",
              "I do not want to assume it is okay.", "I have not done either yet.", "I want to get this right before I post anything.", "I keep following up with warm leads within hours and watching them go cold.",
              "I still break it when I get excited about a lead.", "I am still working out how to hold back when I really want to talk to someone.", "I messaged hotel owners about websites and heard nothing back.",
              "I made the same mistake again.", "I keep making the same mistake.", "I don't know how to price this.", "I am new to this.", "I am a beginner at sales.", "That was my biggest mistake.", "I need advice on this.",
              "I am struggling with follow-ups.", "My outreach was mostly ignored.")
for line in weak_lines:
    assert "weakness" in tags(GOOD + " " + line), line
r = [p for p in ls.problems(GOOD + " I built a website for a client and I am unsure how to talk about it.", "question", fx) if "[weakness]" in p][0]
assert "I am unsure" in r and "hurts your reputation" in r and "from a position of experience" in r, r
for ok in ("I name a client in public only after they say yes.", "My content system once read “24x7” wrongly and I fixed it.", "I open a first message with the owner's problem, not with what I build.",
           "A form only collects a request, and someone has to confirm the booking by hand.", "I check every lead before I message it.", "I decided to build the checks first.", "It taught me to test the voice before it records."):
    assert "weakness" not in tags(GOOD + " " + ok), ok
# the facts the writer can see contain no weakness, no 'only user', and the confessional topics are gone
vis = json.dumps({k: v for k, v in fx.items() if k not in ("never_say", "internal_do_not_post", "_help")})
assert not ls.WEAK.search(vis) and "only user" not in vis
ids = {t["id"]: t["mode"] for t in fx["topics"]}
assert not {"ignored-outreach", "too-many-follow-ups", "name-a-client", "cold-opener"} & set(ids), ids
assert not {"open-with-the-problem", "follow-up-rule", "feature-a-client", "first-message"} & set(ids), "outreach / client-handling topics are parked, not written"
assert {t["id"] for t in fx["parked_topics"]["topics"]} == {"open-with-the-problem", "follow-up-rule", "feature-a-client", "first-message"}
assert fx["goals"]["tone"] == "Warm, calm and confident: friendly and curious, never self-critical."
# the prompt: confident tone, no confession in the briefs or the hook examples
for mode, tid in (("story", "rejects-itself"), ("question", "verify-leads"), ("build", "lead-finder"), ("intro", "who-i-am")):
    pr = lw.prompt(fx, mode, tid)
    assert "TONE: warm, calm and confident" in pr and "never admit weakness, doubt, confusion, failure, inexperience" in pr, mode
    assert "honest admission" not in pr and "still working out" not in pr and "what you are still working out" not in pr and "real situation you are in" not in pr, mode
assert "never a confession" in lw.BRIEF["story"] and "your own working answer" in lw.BRIEF["question"] and "Do not say you are unsure" in lw.BRIEF["question"]
# the writer retries a confession with the exact reason, records a lesson, and the lesson reaches the next prompt
SL.STATE = pathlib.Path(tempfile.mkdtemp()) / "lessons6.json"; seen5 = []
def ask_w(prompt, system): seen5.append(prompt); return {"post": GOOD + " I am unsure how to do this."} if len(seen5) == 1 else {"post": GOOD}
rw = lw.run("story", "rejects-itself", fx, ask=ask_w)
assert rw["post"] == GOOD and rw["attempts"] == 2 and "linkedin[weakness]" in seen5[1] and "I am unsure" in seen5[1]
assert SL.load()["linkedin-weakness"]["count"] == 1 and "I am unsure" in SL.load()["linkedin-weakness"]["recent"][-1]["mistake"]
assert "Never admit weakness" in lw.prompt(fx, "story", "rejects-itself") and "LAST TIME you wrote this and it was rejected" in lw.prompt(fx, "story", "rejects-itself")
print("reputation test passed: no confessions, no doubt, no failure stories; confident from experience")


# ------------------------------------------------------------------ the two posts that should never have been written
FOLLOW = ("I stop after my last follow-up message, even when the owner seems interested.\n\n"
          "I use a lead finder to reach local business owners. It finds businesses, verifies each lead in several steps and writes a pitch angle for it.\n\n"
          "Recently an owner replied after my follow-up. They said they needed time to decide. I waited, sent one last note after three days, and then stopped.\n\n"
          "That silence taught me something. Following up faster adds pressure when the owner needs space. Every message after the last one costs more trust than it can win.\n\n"
          "Now I hold to the rule: one follow-up after a day or two, one last one after three days, then stop. What do you do when a lead goes quiet?")
CLIENT = ("I wait for a client to say yes before I name them in public.\n\n"
          "I do not put a client's name on my profile or in a post until they agree. It is a small thing, but it changes how people trust me. I learned that permission matters more than visibility.\n\n"
          "Asking is part of the job. I try to ask in a way that feels natural to the client, not like a form they have to sign.\n\n"
          "Some clients want to review the words I will use. Others are happy with a short message. I let them choose how the conversation goes.\n\n"
          "A public name should come from the client, not from my excitement to share the work.\n\nHow do you ask for permission before sharing a client's name?")
for name, post, mode in (("follow-up", FOLLOW, "story"), ("client", CLIENT, "question")):
    t_ = tags(post, mode)
    assert {"hook", "voice"} <= set(t_), (name, t_)                     # no "I build a..." hook, and the body is a string of "I" sentences
assert {"weakness", "invented"} <= set(tags(FOLLOW, "story")), tags(FOLLOW, "story")   # follow-ups, silence, pressure, lost trust; "recently an owner replied"
assert "invented" in tags(CLIENT, "question")                                          # "Some clients want to review the words"
for bad in ("They went quiet after the message.", "No reply came for a week.", "Being slow to answer costs trust.", "I was too lazy to chase it.", "I forgot to send it on time.", "An owner told me they liked it.", "Recently a client asked for a change.", "Some clients want to review it."):
    assert {"weakness", "invented"} & set(tags(GOOD + " " + bad)), bad
for fine in ("It checks every number against the facts.", "Each lead is verified in three stages.", "The voice reads every script out loud."):
    assert not {"weakness", "invented"} & set(tags(GOOD + " " + fine)), fine
# the hook: "I build a ..." on every post except the introduction; the body is about the thing
assert "hook" in tags(GOOD.replace(GOOD.splitlines()[0], "My content system once read “24x7” as “24 times 7.”")) and "hook" not in tags(GOOD)
assert "hook" not in tags(GOOD.replace("I build a content system", "I build an automated content system"))
assert "voice" in tags(GOOD + " I check it daily. I also listen to it.") and "voice" not in tags(GOOD + " I check it daily.") and "voice" not in tags(GOOD, "intro")
# a pitch day keeps working: the "I build a ..." hook is not an offer, and the declared offer sentence is not counted as a body "I"
assert "pitch-share" not in tags(GOOD + "\n\n" + offer, "pitch", [offer]) and "voice" not in tags(GOOD + "\n\n" + offer, "pitch", [offer])
# the writer's prompt carries the rules
pw = lw.prompt(fx, "build", "lead-finder")
assert "MUST start with 'I build a'" in pw and "NO SCENES, NO PEOPLE" in pw and "follow-ups, replies, silence" in pw and "at most ONE sentence after the hook" in pw
print("outreach-disclosure test passed: parked topics, I-build hook, thing-as-subject body, no invented scenes, no follow-up / silence / pressure talk")
