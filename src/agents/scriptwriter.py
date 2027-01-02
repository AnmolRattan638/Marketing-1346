"""Master scriptwriter: ONE script per day, written only from the verified fact sheet. The carousel and the video both read it.

Output: {"style", "hook", "hooks": [5 candidates with scores], "beats": [{"beat","line","screen","visual","facts"}], "cta", "language"}.
Code enforces what a model drifts on: every number must come from a cited fact, 5-14 words per spoken line, no greeting/intro, hook scored and picked by code."""
import json
import os
import re
import datetime
from pathlib import Path
from .. import aboutme, config, contentskills, llm, marketingskills, pronounce, scriptlessons, taste
from .. import hooks as hooks_mod, proof_facts, verticals

STYLES = [
    {"id": "counted-list", "name": "Counted list (viral structure)", "beats": ["pain", "poke", "fix", "payoff", "recap", "cta"],
     "how": "COUNTED LIST: pain = the HOOK; poke = YOUR OWN first-hand proof; rehook = names the count and promises the list; fix = item 1; payoff = item 2; recap = item 3, the one most owners miss; cta = keyword for a named deliverable."},
    {"id": "pain-poke-fix", "name": "6-beat framework", "beats": ["pain", "poke", "fix", "payoff", "recap", "cta"],
     "how": "pain = one pain the viewer already felt; poke = the obvious fix that does not work; fix = 2-3 short steps; payoff = a verified figure; recap = loops back to the pain; cta."},
    {"id": "myth-bust", "name": "Myth bust", "beats": ["pain", "poke", "fix", "payoff", "cta"],
     "how": "pain = a myth owners believe; poke = why it fails; fix = what works; payoff = a verified figure that proves it."},
    {"id": "number-first", "name": "Number first", "beats": ["pain", "poke", "fix", "recap", "cta"],
     "how": "Open with the verified figure itself as the pain; explain what it means; fix; recap."},
    {"id": "before-after", "name": "Before / after", "beats": ["pain", "poke", "fix", "payoff", "cta"],
     "how": "Show the day without the fix, then with it; payoff is a before/after contrast, a figure only if a fact gives one."},
    {"id": "one-mistake", "name": "One common mistake", "beats": ["pain", "poke", "fix", "cta"],
     "how": "Name the one mistake, why owners make it, the fix."},
    {"id": "imaginary-scene", "name": "Short imaginary scene", "beats": ["pain", "poke", "fix", "payoff", "cta"],
     "how": "Open inside a 2-line scene (a customer messages at 11pm); never claim it happened to a real client."},
    {"id": "viewer-question", "name": "Question the viewer asks", "beats": ["pain", "poke", "fix", "recap", "cta"],
     "how": "Pain is the question in the owner's own words; answer it plainly."},
    {"id": "loop-ending", "name": "Loop ending", "beats": ["pain", "fix", "payoff", "recap", "cta"],
     "how": "The recap repeats the first line word for word so the reel replays."},
]
REHOOK_HOW = (" rehook = ONE short open-loop line between the problem and the fix (a question or a held-back promise: 'aur ye teesra step zyada log chhod dete hain', "
              "'par asli wajah ye nahi hai'), so the viewer has to stay for the answer; it never gives the answer itself.")
for _s in STYLES:                                  # every style holds the answer back once: hook -> problem -> rehook -> answer
    _s["beats"].insert(_s["beats"].index("fix"), "rehook")
    _s["how"] += REHOOK_HOW
STYLES.append({"id": "product-walkthrough", "name": "Product walkthrough", "beats": ["pain", "poke", "fix", "payoff", "recap", "cta"],
               "how": "PRODUCT WALKTHROUGH (used for a service that is a product: the viewer must leave knowing what it is, who it is for, how to start and what they get): pain = the HOOK, one plain English statement of the situation; "
                      "poke = YOUR OWN first-hand proof that adds the CONSEQUENCE (never the hook's sentence again); rehook = the wish as a question, then 'Kaise? Step by step batata hoon' (it never names the product yet); "
                      "fix = WHAT the product is and WHO it is for, in your own words ('X mera personal software hai, jo maine ... ke liye banaya hai'); payoff = HOW TO START, the 2-3 concrete steps the viewer does, in order (list them in `steps`); "
                      "recap = WHAT THEY GET: exactly what the product delivers, nothing beyond the walkthrough facts; cta."})
_s = STYLES[-1]
_s["beats"].insert(_s["beats"].index("fix"), "rehook")
BY_ID = {s["id"]: s for s in STYLES}
ONLY_STYLE = "counted-list"      # one structure while it is being tested (14 reels that went viral: promise, counted items, ask); None = rotate through every style again
SYS = ("You write short vertical-video scripts for a solo web and AI developer in India talking to small-business owners. Plain, specific, spoken. "
       "CLARITY RULES (a viewer hears each line once, with no context): (1) the HOOK is ONE plain sentence that states a situation a stranger understands at once: who, what happened. "
       "Good: 'Maine ek cafe ko WhatsApp kiya, aaj tak reply nahi aaya.' / 'Cafe owner ne raat 11 baje message padha hi nahi.' Bad: metaphors, riddles or verbs that do not fit the noun ('WhatsApp baja', 'phone bajta hai lekin koi nahi'). "
       "(2) Say the months in full (October, November), never Oct/Nov. (3) Never say a website or source name aloud (no 'itisme.in kehta hai'): say what is true, or 'ek survey ke mutabiq'. "
       "(4) One idea per beat; every line must make sense alone, without the previous one. (5) Read the line as a customer would: if a word could be heard as another thing, rewrite it. (6) No semicolons.")
BAD_OPEN = re.compile(r"^\s*(hi|hello|hey|namaste|welcome|in this (video|reel)|today (i|we)|aaj hum)\b", re.I)
_NUM = re.compile(r"\d[\d,\.]*")
# LENGTH BUDGET: a reel's viewers are gone by second 5 and almost nobody reaches 60 s (a 65 s reel kept ~0% after the first 10 s). Spoken Hinglish runs ~2.9 words/s, so
# TOTAL_WORDS = 85 is a ~30 s reel. Short is not weak: every beat keeps ONE concrete idea plus its reason, nothing is cut by machine; an over-long script is sent back to the
# model with per-beat "tighten to N words" feedback (see budget_problems), and the content/meaning checks still run on the tightened script.
WORDS = (8, 26)      # a body beat: 1-2 spoken sentences, one concrete idea and its reason (26: a beat that names its source, gives the figure AND the consequence needs the room, or the verbs get cut)
HOOK_WORDS = (5, 22)      # the 14 viral hooks were ONE complete sentence of 9-21 words (median ~14): the audience, a number, a stake; a 10-word cap only produced fragments
CTA_WORDS = (7, 26)      # 28 + room for the carousel pointer (see tease_carousel)
REHOOK_WORDS = (7, 26)    # a short scene (who, when, what goes wrong) ending in the open question
TOTAL_WORDS = (80, 118)   # whole spoken script: ~30-45 seconds (the 14 viral reels: median ~47 s, one under 30 s). The 17-25 s test got 100-230 views with 1-6 s average watch: length was not the problem, the hook was
# helping words that join a thought to its reason or example; a script made only of short bare statements fails
CONNECT = re.compile(r"\b(kyunki|kyuki|isliye|isiliye|matlab|yaani|jaise|jaise ki|maan lo|socho|yani|toh phir|phir|isse|taaki|warna|lekin|par asli|asli baat|dhyan rakho|iska matlab)\b", re.I)
# a statistic describes how things are; a line must not turn it into a promise (e.g. "70-90% of calls are repeat questions" is not "70-90% of calls will stop")
PROMISE = re.compile(r"\b(nahi aayenge|nahi aayegi|nahi aaenge|band ho (jayenge|jayegi|jaenge)|khatam ho|zero ho|guarantee|pakka|100 ?%)\b", re.I)
COUNT = re.compile(r"\b\d\s?-?\s?(steps?|tarike|tareeke|points?|baar)\b|\b\d{1,2}(:\d\d)?\s?(baje|bje|pm|am)\b", re.I)      # '3 steps' counts our own list, not a statistic
EMOTIONS = ("curious", "empathetic", "urgent", "calm", "excited", "warm")
DEFAULT_EMOTION = {"pain": "empathetic", "poke": "urgent", "fix": "calm", "payoff": "excited", "recap": "curious", "cta": "warm", "rehook": "curious"}
# lines that could be said by any brand about anything; the script is rejected until they are replaced by something concrete
GENERIC = re.compile(r"\b(the myth|myth:|basic but powerful|game.?changer(?!.{0,30}\b(sakta|sakti|sakte|can|might)\b)|unlock (your|the)|revolution|in today'?s (digital )?world|take your .{0,20} to the next level(?!.{0,30}\b(sakta|sakti|sakte|can|might)\b)|"
                     r"comment learn|learn more|like and subscribe|stay tuned|let me know in the comments|dm me for more|follow for more)\b", re.I)
HINDI = re.compile(r"\b(hai|hain|ka|ki|ke|ko|se|mein|me|pe|nahi|nahin|aap|aapka|aapki|aapke|kya|kyun|kaise|jab|to|toh|bhi|raha|rahi|rahe|wala|wali|phir|fir|pehle|lekin|aur|koi|sab|karo|karna|kar|ho|hota|hoga|tha|thi|lena|milta|milte|jaata|jaate|sirf|ek)\b", re.I)
SCENE = re.compile(r"\b(raat|baje|subah|shaam|din|hafte|mahine|pm|am|customer|enquiry|enquiries|inquiry|whatsapp|message|messages|order|booking|call|lead|leads|ad|ads|site|website|page|reply|jawab|dukaan|shop|menu|google|instagram|insta|form|number|phone|mobile)\b", re.I)
DELIVERABLE = re.compile(r"\b(setup|set-up|checklist|template|steps|guide|demo|sample|list|script|plan|example|audit|review|file|pdf|link|video|reply|jawab)\b", re.I)


# ---- complete sentences: the voice reads what is written, so a missing 'hain' or a line that stops mid-thought is heard as broken ----
VSTEM = ("kar|chhod|de|le|jaa|aa|mil|ban|dikh|dekh|ruk|bhej|pad|lag|bol|puch|soch|samajh|mang|bech|chal|reh|rah|sun|dhund|uth|bhool|kha|rakh|laga|badh|ghat|bach|khol|"
         "browse|click|scroll|check|search|reply|load|visit|order|book|call|message|leave|drop|switch|compare|judge|trust|open|close|stay|use")
PARTICIPLE = re.compile(rf"^(?:{VSTEM})(?:ta|te|ti)$", re.I)                                    # karta / karte / chhodte ... needs hai/hain unless negated
BARE_STEM = {"chhod", "de", "le", "ban", "mil", "dikh", "jaa", "bhej", "laga", "rakh", "ruk"}      # a sentence must not stop on a bare verb stem
DANGLING = {"ki", "ke", "ka", "ko", "se", "mein", "pe", "par", "aur", "ya", "kyunki", "kyuki", "jab", "agar", "lekin", "jo", "taaki", "isliye", "jaise"}
AUX = re.compile(r"\b(hai|hain|ho|hota|hoti|hote|hoga|hogi|honge|tha|thi|the|raha|rahi|rahe|sakta|sakti|sakte|chahiye|padta|padti|padte)\b", re.I)
NEG = re.compile(r"\b(nahi|nahin|na|kabhi|mat)\b", re.I)
VERBISH = re.compile(rf"\b(?:{VSTEM.split('|browse')[0]})(?:e|en|ein|o|ao|iye|na|ana|ega|egi|enge|aye|ayen)?\b|\b(hai|hain|ho|hota|hoti|hote|hoga|hogi|honge|tha|thi|the|raha|rahi|rahe|sakta|sakti|sakte|chahiye|padta|padti|padte|kijiye|karo|do)\b|\b\w{3,}(?:ta|te|ti|o|iye|ao|ein|aya|ayi|aye|iya|liya|diya|kiya)\b", re.I)
CONNECT_HEAD = re.compile(r"\b(kyunki|kyuki|isliye|taaki|jisse)\b", re.I)
UNIT = re.compile(r"\b\d+\s*(?:second|seconds|sec|minute|minutes|min|ghante|din|hafte|mahine)\s+(?!mein\b|me\b|se\b|tak\b|ke\b|ka\b|ki\b|baad\b|pehle\b|ya\b|aur\b|hai\b|hain\b|ho\b|bhi\b|zyada\b|jyada\b|kam\b|lagta\b|lagte\b|lagti\b|lagega\b|ko\b|tak\b|bahut\b|ek\b)[a-z]", re.I)


BUSINESS_RULES = [  # the voice and the captions say 'business', never 'dukaan' (sounds like a corner shop, not a professional); the possessive keeps its gender
    (r"\b(?:dukaan|dukan|dukaandaar|dukandar|dukaandar)\s+(?:wale|walon|walo|waale)\b", "business owners"),
    (r"\b(?:dukaandaar|dukandar|dukaandar)(?:on)?\b", "business owner"),
    (r"\b(dusri|doosri|dusre)\s+(?:dukaan|dukan)\b", "dusra business"),
    (r"\b(?:dukaan|dukan)(?:on|en)?\b", "business"),
]
OBL_POSS = {"aapki": "aapke", "tumhari": "tumhare", "hamari": "hamare", "meri": "mere", "apni": "apne", "uski": "uske", "unki": "unke", "iski": "iske"}
POSS = {"aapki": "aapka", "tumhari": "tumhara", "hamari": "hamara", "meri": "mera", "apni": "apna", "uski": "uska", "unki": "unka", "iski": "iska"}


FEM_VERBS = {"karti": "karta", "hoti": "hota", "jaati": "jaata", "jati": "jata", "chalti": "chalta", "rukti": "rukta", "lagti": "lagta", "milti": "milta", "dikhti": "dikhta",
             "aati": "aata", "banti": "banta", "rehti": "rehta", "padti": "padta", "sakti": "sakta", "paati": "paata", "deti": "deta", "leti": "leta", "rahi": "raha", "thi": "tha",
             "gayi": "gaya", "gai": "gaya", "hui": "hua", "chali": "chala", "ruki": "ruka", "mili": "mila", "bani": "bana", "kho": "kho", "dikhi": "dikha", "lagi": "laga", "padi": "pada"}
FEM_NOUNS = re.compile(r"\b(website|site|page|call|calls|enquiry|enquiries|booking|bookings|speed|sales|reply|replies|baat|cheez|problem|salary|team|ad|ads|post|posts|search|ranking|image|photo|list|app|visibility|query|queries|report|service|kami|galti|wajah|jagah|chat|dukaan)\b", re.I)
CLAUSE = re.compile(r"([,;.!?:\u2026]|\s(?:aur|lekin|par|kyunki|toh|isliye|jab|agar|ki)\s)", re.I)
SUBJECT = re.compile(r"\b(?:dukaan|dukan)(?!\s+(?:ki|ke|ka|ko|se|mein|me|par|pe|tak|wale|walon)\b)(?!on|en)", re.I)


def _agree(clause):
    """A clause whose SUBJECT was 'dukaan' (feminine) but is now 'business' (masculine): karti -> karta, hoti -> hota, gayi -> gaya. Left alone when another feminine noun
    (website, call, enquiry...) is in the clause, because then the verb belongs to that noun."""
    if not SUBJECT.search(clause) or re.search(r"\b(?:dusri|doosri)\s+(?:dukaan|dukan)", clause, re.I) or FEM_NOUNS.search(SUBJECT.sub("", clause)):
        return clause
    return re.sub(r"\b(" + "|".join(k for k in FEM_VERBS if k != "kho") + r")\b", lambda m: FEM_VERBS[m.group(1).lower()], clause, flags=re.I)


def agree_business(text):
    parts = CLAUSE.split(str(text or ""))
    return "".join(_agree(p) if i % 2 == 0 else p for i, p in enumerate(parts))


def _poss(m):
    w = m.group(1).lower()
    out = (OBL_POSS if m.group(2) else POSS)[w]
    return (out.capitalize() if m.group(1)[0].isupper() else out) + " business" + (m.group(2) or "")


def businessify(text):
    """'aapki dukaan' -> 'aapka business', 'dukaan wale' -> 'business owners', 'dusri dukaan' -> 'dusra business', any other 'dukaan' -> 'business'."""
    t = agree_business(text)
    t = re.sub(r"\b(aapki|tumhari|hamari|meri|apni|uski|unki|iski)\s+(?:dukaan|dukan)(?:on|en)?\b(\s+(?:ki|ke|ka|ko|par|pe|mein|me|se|tak)\b)?", _poss, t, flags=re.I)
    for pat, rep in BUSINESS_RULES:
        t = re.sub(pat, lambda m, rep=rep: rep[:1].upper() + rep[1:] if m.group(0)[:1].isupper() else rep, t, flags=re.I)
    return t


def _sentences(line):
    return [x.strip() for x in re.split(r"(?<=[.!?;…])\s+|\.\.\.", str(line or "")) if x and len(x.split()) >= 3]


def grammar_problems(line) -> list[str]:
    """High-confidence signs of a broken spoken sentence: stops on a participle without hai/hain, on a bare verb stem or on a joining word, has no verb before 'kyunki', or a number of seconds with no 'mein'."""
    out = []
    for sent in _sentences(line):
        words = [w.strip(",.;:!?…\"'()") for w in sent.split()]
        words = [w for w in words if w]
        if len(words) < 3:
            continue
        last = words[-1].lower()
        tail = " ".join(words[-3:])
        if last in DANGLING:
            out.append(f"sentence stops mid-thought on '{last}': \"{sent[-50:]}\"")
        elif last in BARE_STEM:
            out.append(f"sentence ends on a bare verb '{last}' with no helper (chhod deta hai / chhod dete hain): \"{sent[-50:]}\"")
        elif PARTICIPLE.match(last) and not AUX.search(tail) and not NEG.search(tail):
            out.append(f"sentence ends on '{last}' without hai/hain: \"{sent[-50:]}\"")
        m = CONNECT_HEAD.search(sent)
        if m:
            head = sent[:m.start()]
            if len(head.split()) >= 2 and not VERBISH.search(head):
                out.append(f"no verb before '{m.group(0)}', write the full clause (not a list of nouns): \"{sent[:60]}\"")
    if UNIT.search(str(line or "")):
        out.append(f"a number of seconds/minutes needs 'mein' or 'tak' right after it: \"{UNIT.search(str(line)).group(0)}\"")
    return out


def autofix_endings(line: str) -> str:
    """The one mechanical repair that is safe: a sentence that ends on karte/karta/karti (a habitual verb) with no helper gets hain/hai ('... browse karte;' -> '... browse karte hain.')."""
    parts = re.split(r"(?<=[.!?;])(\s+)", str(line or ""))
    out = []
    for p in parts:
        w = p.rstrip(" .!?;,…").split()
        if len(w) >= 3 and PARTICIPLE.match(w[-1].strip(",").lower()) and not AUX.search(" ".join(w[-3:])) and not NEG.search(" ".join(w[-3:])):
            end = p[len(p.rstrip(" .!?;,…")):]
            p = p.rstrip(" .!?;,…") + (" hain" if w[-1].lower().endswith("te") else " hai") + ("." if end.strip(" ;,") == "" or ";" in end else end)
        out.append(p)
    return "".join(out)



# EXAMPLE BEATS: figures that only EXPLAIN an idea ("maan lo 100 guests search, 30 click, 3 book") may be invented, because they are about a situation, never about our service or a result.
# The beat is flagged "example": true; code requires an explicit hypothetical cue, forbids first-person/our-service numbers, and the reel tags the scene EXAMPLE on screen.
EXAMPLE_CUE = re.compile(r"\b(maan\s?lo|maano|man\s?lo|example|for example|jaise|suppose|imagine|socho|farz\s?karo)\b", re.I)
OWN_NUMBER = re.compile(r"\b(hamar[ie]|humar[ie]|hamare|humare|mer[ie]|mere|our|my|we|maine|humne|hamne)\b", re.I)
EXAMPLE_BEATS = ("pain", "fix", "payoff", "recap", "rehook")      # never poke (our first-hand proof stays cited) and never cta


def example_ok(b) -> bool:
    """True when this beat is a legitimate EXAMPLE beat: flagged, hypothetical wording, no 'our/my' claim, and not a proof or cta beat."""
    line = str(b.get("line") or "")
    return bool(b.get("example")) and b.get("beat") in EXAMPLE_BEATS and bool(EXAMPLE_CUE.search(line)) and not OWN_NUMBER.search(line)


EXAMPLE_RULE = '''
EXAMPLE BEATS (optional, at most two per script): to explain a situation or idea you MAY use invented, round, plausible figures ("maan lo 100 guests Google pe search karte hain, 30 website kholte hain, sirf 3 book karte hain"). Set "example": true on that beat.
The line MUST contain a hypothetical cue (maan lo / socho / jaise / example / suppose) and MUST NOT say "hamari", "humari", "mera", "our", "we" or claim any result of our service; the figures describe a situation, never what we achieved or will achieve. Never on the poke (our first-hand proof) or the cta.
Never invent a named person, hotel, brand, quote or review. Keep the figures small and round so the scene can draw them (3 to 4 figures at most).
'''

COUNTED = '''
COUNTED LIST (this overrides every beat meaning above and the "hook ends on a question" rule; it is the structure 14 reels that went viral share; the reel runs 30-45 seconds):
- pain = the HOOK: ONE complete English sentence of 12-18 words, never a question. It names who it is for (cafe owner, hotel owner, gym owner) AND holds a number or a stake. Good: "A hotel website with only an enquiry form can lose guests to MakeMyTrip while you sleep." Bad: "Kya aapke hotel website par booking button hai?"
- HOOK TEST (both must be yes): (a) would an owner who HAS a website and an owner who does NOT both learn something they did not know? A hook that states the obvious ("does your website work at night") is dead. Hook on a gap: what looks like it is working but is not. (b) does every later beat answer THIS hook's own claim? If the hook is about enquiry forms, the proof, the three items and the ask are about enquiry forms, not mobile speed, AI crawlers or anything else.
- The five `hooks` you list are ALSO plain English statements that name the business type, never questions, never Hindi.
- poke = YOUR OWN first-hand proof, the real number: what you did, when, and what happened (cite the proof id). First-hand numbers only, never a blog statistic.
- rehook = names the count and promises the list, ending on an unfinished thought: "Three things decide this. The third one is the one most owners miss." Say the count (three / teen).
- fix = item 1, payoff = item 2, recap = item 3, the most surprising. EACH item is one idea with ONE concrete thing (a number from a fact, a rupee amount, an object, a time) and its reason. No item restates another, nothing repeats the hook.
- cta = the keyword, then exactly what they get (a named checklist or list), after the value was delivered.
Everything else (Hinglish body, complete sentences, only cited numbers) still applies.
'''


def classic_test() -> bool:
    """The old-style test (video-agent/agent/classic.py): the next few reels are scripted the old way: rotating structures, a Hinglish hook allowed. Never raises."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location("_classic_style", Path(__file__).resolve().parents[2] / "video-agent" / "agent" / "classic.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return bool(mod.active())
    except Exception:
        return False


def pick_style(history):
    """The structure under test; with ONLY_STYLE unset, the least recently used style, never the same as yesterday."""
    if ONLY_STYLE in BY_ID and not classic_test():
        return BY_ID[os.getenv("SCRIPT_STYLE") if os.getenv("SCRIPT_STYLE") in BY_ID else ONLY_STYLE]
    last = [h.get("script_style") for h in history if h.get("script_style")]
    order = {s["id"]: (len(last) - 1 - max((i for i, x in enumerate(last) if x == s["id"]), default=-10 ** 6)) for s in STYLES}
    cand = sorted([s for s in STYLES if s["id"] != "counted-list"] if classic_test() else STYLES, key=lambda s: -order[s["id"]])      # the old-style test: never the counted list
    if last:
        cand = [s for s in cand if s["id"] != last[-1]] or cand
    return cand[0]


def _nums(t):
    return {n.strip(".,").replace(",", "") for n in _NUM.findall(t or "") if n.strip(".,")}


def score_hook(text):
    try:
        from viralsim.dimensions import HeuristicScorer
        c = HeuristicScorer().score(text)
        d = c.dims or {}
        return round(c.shareability + c.saveability + d.get("curiosity", 0) + d.get("relatability", 0), 2)
    except Exception:
        return 0.0


HI_EXTRA = re.compile(r"\b(apni|apna|apne|rakhte|rakhta|rakhti|jata|jaata|jate|jaate|raha|rahe|rahi|kare|karen|hoga|hogi|honge|koi|maan|na|aaye|aaya|baje|raat|gyarah|wala|wali|wale|sirf|bhi|abhi|phir|kuch|sab|jab|yahan|wahan|mera|meri|mere|hum|humein|dekho|suno|dhundh\w*|mushkil|wajah|shayad|aapka|aapki|aapke|aapko|aap|tum|tumhara|tumhari|yeh|woh|iss|uss|isse|usse|kyun|kaise|kaun|kitna|kitne|kitni|kahan|kab|magar|lekin|toh|hi|bas|zaroor|zaroorat|chahiye|chahte|karna|karni|karne|karte|karti|karta|karo|kiya|kiye|hota|hoti|hote|hua|hui|hue|raha|gaya|gayi|gaye|milta|milti|milte|milega|milegi|dete|deta|lena|lete|leta|jaana|jao|aao|aana|aata|aati|aate|batao|bataiye|dekhna|dekhte|sochna|sochte|samajh\w*|pata|logon|ghar|dukaan|dukan|paisa|paise|rupaye|rupay|zyada|jyada|bahut|thoda|thodi|sabse|sabhi|saari|saare|poora|poori|pehle|pehla|phir|baad|saath|liye|wala|waala|waali|ek|chaar|paanch|nahi|nahin|haan|accha|achha|theek|sahi|galat|asli|naya|nayi|purana|purani|bada|badi|chhota|chhoti)\b", re.I)      # Hindi words the main list misses; no list is ever complete, so hook_fits also needs real English function words
EN_WORDS = frozenset("who after because as many if before more than has have a an the with without can your you is are of to in on at and or for no not only every each most still while when that this it its by from will would lose loses cost costs but than into out".split())


def hook_fits(text) -> bool:
    """A counted-list hook: one English statement (no Hindi words, no question), 8-22 words."""
    t = str(text or "").strip()
    n = len(t.split())
    if HI_EXTRA.search(t):
        return False
    english = sum(1 for w in re.findall(r"[a-z']+", t.lower()) if w in EN_WORDS)       # the Hindi word list is never complete ("maan lo ... kare ... aaye"): real English carries function words
    return bool(t) and english >= 3 and "?" not in t and not HINGLISH.findall(t) and 8 <= n <= HOOK_SENT_MAX and not re.match(r"(?i)\s*(kya|kaise|kyun|what|why|how|do you|are you|is your|does your|can you)\b", t)


def choose_hook(scored, own):
    """Counted-list hook choice. The beats were written around the model's own opening: keep it when it already fits; swap only when it does not (the best fitting candidate);
    never swap in a failing one (then the own line stays and the repair rounds fix it)."""
    if hook_fits(own):
        return [x for x in scored if x["text"] == own] or [{"text": own, "score": 0, "formula": ""}]
    return [x for x in scored if hook_fits(x["text"])] or [x for x in scored if x["text"] == own]


def budget_problems(beats) -> list[str]:
    """Whole-script length: too long -> per-beat 'tighten to N words' on the longest body beats (the model rewrites them, nothing is cut by machine);
    too short -> the script is thin (a weak reel), so name the beat to enrich."""
    counts = [(b.get("beat"), len(str(b.get("line") or "").split())) for b in beats]
    total = sum(n for _, n in counts)
    lo, hi = TOTAL_WORDS
    out = []
    if total > hi:
        over = total - hi
        body = sorted(((n, name) for i, (name, n) in enumerate(counts) if i > 0 and name not in ("cta", "rehook") and n > WORDS[0] + 2), reverse=True) or sorted(((n, name) for i, (name, n) in enumerate(counts) if i > 0), reverse=True)
        cut = {}
        while over > 0 and body:
            body.sort(reverse=True)
            n, name = body[0]
            cut[name] = cut.get(name, 0) + 1
            body[0] = (n - 1, name)
            over -= 1
            if body[0][0] <= WORDS[0]:
                body.pop(0)
        by = {name: n for name, n in counts}
        for name, c in cut.items():
            out.append(f"{name}: script is {total} words, the reel must stay under {hi} (about 30-45 seconds); tighten this beat from {by[name]} to {by[name] - c} words max by dropping a detail, an example or a repeat; every sentence must stay grammatically complete with its verb and helper (hain/hai/ho/sakte hain, mein, tak), never delete small words to save space")
    elif beats and total < lo:
        out.append(f"{beats[min(1, len(beats) - 1)].get('beat')}: script is only {total} words (min {lo}); the reel is too thin, add one concrete detail and its reason")
    return out


def problems(script, sheet, style, focus=None):
    """Every reason this script must not ship (empty list = fine)."""
    out, facts = [], {f["id"]: f for f in sheet.get("facts", [])}
    beats = script.get("beats") or []
    names = [b.get("beat") for b in beats]
    if style.get("id") == "counted-list":
        hook = str(beats[0].get("line") or "") if beats else ""
        if hook.rstrip().endswith("?"):
            out.append("sentences: the hook must be a statement with a stake (who it is for + a number or a loss), not a question")
        rh = next((str(b.get("line") or "") for b in beats if b.get("beat") == "rehook"), "")
        if rh and not re.search(r"\b(3|three|teen)\b", rh, re.I):
            out.append("loops: the rehook must name the count ('three things') and promise the last one, so the list is an open loop")
    if names != style["beats"]:
        out.append(f"beats must be exactly {style['beats']}, got {names}")
    for b in beats:
        line = str(b.get("line") or "")
        n = len(line.split())
        lo, hi = HOOK_WORDS if b is (beats[0] if beats else None) else (CTA_WORDS if b.get("beat") == "cta" else (REHOOK_WORDS if b.get("beat") == "rehook" else WORDS))
        if not lo <= n <= hi + 3:
            out.append(f"{b.get('beat')}: line has {n} words (want {lo}-{hi}; explain it in full spoken sentences, not a slogan)")
        cited = [facts[i] for i in b.get("facts") or [] if i in facts]
        if any(i not in facts for i in b.get("facts") or []):
            out.append(f"{b.get('beat')}: cites a fact id that is not on the sheet")
        allowed = set().union(*[_nums(f["claim"]) | _nums(f.get("figure") or "") for f in cited]) if cited else set()
        allowed |= _nums(capabilities(focus))                  # '24x7' / '24 hours' is a listed capability of the service, so it is backed
        stray = _nums(COUNT.sub(" ", line + " " + str(b.get("screen") or ""))) - allowed
        # the hook may use an invented number: its only job is to stop the scroll (it is noted in `notes`); every other beat needs a cited fact
        if b.get("example") and not example_ok(b):
            out.append(f"{b.get('beat')}: an \"example\" beat needs a hypothetical cue (maan lo / socho / jaise), no 'hamari/our/my' claim, and cannot be the poke or cta")
        if stray and b is not (beats[0] if beats else None) and not example_ok(b):
            out.append(f"{b.get('beat')}: number(s) {sorted(stray)} not backed by a cited fact (an invented figure is allowed only in an EXAMPLE beat: \"example\": true, a 'maan lo' line, nothing about our service)")
    if sum(1 for b in beats if b.get("example")) > 2:
        out.append("at most two example beats")
    out += budget_problems(beats)
    out += repeat_problems(beats) + dangling_problems(beats) + never_say_problems(beats, sheet, focus) + walkthrough_problems(beats, focus)
    out += pronounce.problems(script, sheet.get("keyword"), (focus or {}).get("dm_keyword"))      # words the voice would say wrong: rejected here, so the writer fixes them before the voice ever sees them
    if beats and BAD_OPEN.search(str(beats[0].get("line") or "")):
        out.append("opens with a greeting/intro")
    for b in beats:
        line = str(b.get("line") or "")
        if GENERIC.search(line) or GENERIC.search(str(b.get("screen") or "")):
            out.append(f"{b.get('beat')}: generic filler phrase ({GENERIC.search(line + ' ' + str(b.get('screen') or '')).group(0)!r}); say something only this business could say")
        for gp in grammar_problems(line):
            out.append(f"{b.get('beat')}: grammar: {gp}")
        if b.get("beat") != "cta" and not HINDI.search(line):
            out.append(f"{b.get('beat')}: not Hinglish (needs everyday spoken Hindi in Roman letters, like talking to a shop owner)")
        if b.get("beat") in ("pain", "poke", "fix") and not SCENE.search(line) and not (b.get("facts") or []):
            out.append(f"{b.get('beat')}: too abstract; name a concrete moment or thing (a 11 pm message, an unanswered enquiry, the WhatsApp reply)")
    hook = beats[0] if beats else {}
    if hook and len(str(hook.get("line") or "").split()) > HOOK_WORDS[1] + 2:
        out.append(f"hook is too long; {HOOK_WORDS[1]} words max")
    body = [b for b in beats[1:] if b.get("beat") in ("poke", "fix", "payoff", "recap")]
    if sum(1 for b in body if CONNECT.search(str(b.get("line") or ""))) < max(1, len(body) // 2):
        out.append("lines are bare statements; use helping words that give the reason or an example (kyunki, isliye, matlab, jaise ki, phir, taaki) so the viewer understands WHY")
    for b in beats:
        if b.get("facts") and PROMISE.search(str(b.get("line") or "")):
            out.append(f"{b.get('beat')}: turns a statistic into a promise ({PROMISE.search(str(b.get('line'))).group(0)!r}); say only what the fact says")
    fix = next((b for b in beats if b.get("beat") == ("payoff" if style.get("id") == "product-walkthrough" else "fix")), None)
    if fix is not None:
        steps = [str(x).strip() for x in (fix.get("steps") or []) if str(x).strip()]
        if not 2 <= len(steps) <= 3 or any(len(x.split()) > 7 for x in steps):
            out.append(f"{fix.get('beat')}: needs 2-3 concrete steps (each 7 words max) in `steps`, and the spoken line must walk through them")
    out += structure_problems(beats)
    out += proof_facts.problems([str(b.get('line') or '') for b in beats])
    out += proof_facts.required(beats)
    cta = beats[-1] if beats else {}
    if cta.get("beat") == "cta":
        text = str(cta.get("line") or "")
        kw = str(sheet.get("keyword") or "").upper()
        if kw and kw not in text.upper().split() and kw not in re.sub(r"[^A-Za-z ]", " ", text.upper()).split():
            out.append(f"cta: must contain the keyword {kw}")
        if text != standard_cta(focus) and not DELIVERABLE.search(text):
            out.append("cta: must say what the viewer gets (how the setup works step by step, or honest advice on whether it fits; never a demo or sample)")
    for b in beats:
        if b.get("emotion") not in EMOTIONS:
            b["emotion"] = DEFAULT_EMOTION.get(b.get("beat"), "calm")
    if "payoff" in names and not any(b.get("facts") for b in beats if b.get("beat") == "payoff") and style["id"] not in ("before-after", "product-walkthrough"):
        out.append("payoff needs a cited verified fact")
    return out


# ---- what a viewer hears once, with no screen: no beat repeats another, no line points at a list nobody named, no fact argues against the offer ----
STOP = frozenset("maine maine humne hamne main mein me mera meri mere ko ne se ka ki ke hai hain hota hoti hote tha thi the ho kya aap aapke aapka aapki aapko ye yeh wo woh is us isme ismein usme "
                 "par pe aur ya bhi to toh nahi nahin na ek koi kuch sab saath tak ab phir jab agar lekin kyunki isliye the and the a an of to in is for it that this on at you your i we".split())
SAME = {"whatsapp": "message", "messages": "message", "msg": "message", "dm": "message", "businesses": "business", "dukaan": "business", "leads": "lead", "customers": "customer", "clients": "client"}
REPEAT_MIN, REPEAT_RATIO = 3, 0.4


def _content(line: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-zA-Z\u0900-\u097F']+", str(line or "").lower()):
        w = SAME.get(w, w)
        if w in STOP or len(w) < 3:
            continue
        out.add(SAME.get(w.rstrip("s"), w.rstrip("s")) if len(w) > 4 else w)
    return out


def repeat_problems(beats) -> list[str]:
    """A beat that says what the previous one already said (hook: 'maine 5 businesses ko WhatsApp kiya, 4 ne reply nahi diya'; next beat: 'maine gym ko message kiya, reply nahi aaya')."""
    out, prev = [], None
    for b in beats:
        name = b.get("beat")
        if name in ("recap", "cta") or (name == "rehook" and prev is None):
            prev = None
            continue
        cur = _content(b.get("line"))
        if prev is not None and cur:
            shared = cur & prev[1]
            if len(shared) >= REPEAT_MIN and len(shared) / min(len(cur), len(prev[1])) >= REPEAT_RATIO:
                out.append(f"{name}: repeats the {prev[0]} beat (same words: {', '.join(sorted(shared))[:60]}); the hook already said that, so this beat must add something NEW: a different fact, the consequence, a number from the proof")
        prev = (name, cur)
    return out


ORDINAL = re.compile(r"\b(pehla|pehli|doosra|doosri|dusra|dusri|teesra|teesri|tisra|tisri|chautha|chauthi|aakhri|first one|second one|third one|last one)\b", re.I)
LIST_NOUN = re.compile(r"\b(cheez|cheezein|cheezen|step|steps|tarika|tarike|tareeke|wajah|wajahein|kaaran|galti|galtiyan|mistake|mistakes|reason|reasons|things|ways|points?|rule|rules|baatein|tip|tips)\b", re.I)


def dangling_problems(beats) -> list[str]:
    """'Pehla simple hai. Teesra sabse zyada miss hota hai?': first WHAT? A SENTENCE that starts on a numbered item must name the thing in that same sentence
    ('teesri galti sabse zyada log karte hain'). An ordinal inside a sentence ('kyunki pehla jawab trust banata hai') is ordinary speech and is left alone."""
    out = []
    for b in beats:
        for sent in re.split(r"(?<=[.!?\u2026])\s+", str(b.get("line") or "").strip()):
            m = ORDINAL.match(sent.strip())
            if m and not LIST_NOUN.search(sent):
                out.append(f"{b.get('beat')}: dangling reference ({m.group(0)!r}): the viewer has not heard what list this is. Name the thing in the same sentence (\"teen cheezein decide karti hain... teesri galti sabse zyada log karte hain\"), or drop the ordinal")
                break
    return out


def never_say_problems(beats, sheet, focus) -> list[str]:
    """A line or a cited fact that argues against the service being sold (the 82% 'professionals delete cold messages' payoff in a lead-generation reel): rejected."""
    pats = [re.compile(x, re.I) for x in (focus or {}).get("never_say") or []]
    if not pats:
        return []
    facts = {f["id"]: f for f in sheet.get("facts", [])}
    out = []
    for b in beats:
        text = str(b.get("line") or "") + " " + str(b.get("screen") or "") + " " + " ".join(str(facts[i]["claim"]) for i in b.get("facts") or [] if i in facts)
        for rx in pats:
            m = rx.search(text)
            if m:
                out.append(f"{b.get('beat')}: argues against the service being sold ({m.group(0)[:40]!r}); the fact or line must support the offer or show the pain it solves, so pick a different fact or no figure")
                break
    return out


def walkthrough_problems(beats, focus) -> list[str]:
    """A product reel must say what the product is, who it is for, how to start and what it delivers: every item of the service's `walkthrough.must_cover`, and enough of the sheet's contents."""
    w = (focus or {}).get("walkthrough")
    if not w:
        return []
    text = " ".join(str(b.get("line") or "") for b in beats if b.get("beat") in ("rehook", "fix", "payoff", "recap"))
    out = [f"fix: the walkthrough is missing {c['what']}; say it in plain words in the rehook, fix, payoff or recap line" for c in w.get("must_cover") or [] if not re.search(c["rx"], text, re.I)]
    have = sum(1 for rx in w.get("sheet_rx") or [] if re.search(rx, text, re.I))
    if w.get("sheet_rx") and have < int(w.get("sheet_min", 3)):
        out.append(f"recap: say what the product delivers (at least {w.get('sheet_min', 3)} of: {', '.join(w.get('sheet_has') or [])}); nothing beyond those")
    return out


def standard_cta(focus) -> str:
    kw = str((focus or {}).get("dm_keyword") or "").strip()
    return f"Comment {kw} and I'll set you up personally." if kw else ""


def set_cta(script, focus) -> None:
    """The ask is one fixed line for every service, written by code so the model can never drift from it."""
    beats = script.get("beats") or []
    line = standard_cta(focus)
    if line and beats and beats[-1].get("beat") == "cta":
        beats[-1]["line"] = line
        script["cta"] = line


OPEN_LOOP_WORDS = re.compile(r"\b(teesra|teesri|tisra|aakhri|sabse|asli|wahi|ek cheez|ek step|ek tarika|raaz|pata hai|jaante|kaun|kaise|kyun|kya |par |lekin|ruko|sunna|dekho|zyada log|bohot kam|kam log)\b|\?|\u2026|\.\.\.", re.I)
LOOP_END = re.compile(r"(\?|\u2026|\.\.\.|:)\s*$")


TEASE = "The full breakdown is in today's carousel."
TEASE_ON = False      # the ask is ONE line ("Comment LEADS and I'll set you up personally."); no second sentence pointing at the carousel


def tease_carousel(script) -> bool:
    """Reel 1 of the day shares its script with the carousel posted the same day, so its CTA points there: the comment is still the ONE ask, the carousel is only where the full answer lives
    (saves and profile visits). Added by code, not by the model, and only when it fits the CTA budget. Not for reel 2 (no carousel) or with CAROUSEL=0."""
    beats = script.get("beats") or []
    if not TEASE_ON or not beats or beats[-1].get("beat") != "cta" or not config.CAROUSEL or (os.getenv("REEL_SLOT") or "1") != "1":
        return False
    line = str(beats[-1].get("line") or "")
    if "carousel" in line.lower():
        script["carousel_tease"] = True
        return True
    if len(line.split()) + len(TEASE.split()) > CTA_WORDS[1]:
        return False
    beats[-1]["line"] = line.rstrip() + ("" if line.rstrip()[-1:] in ".?!…" else ".") + " " + TEASE
    script["cta"] = beats[-1]["line"]
    script["carousel_tease"] = True
    return True


def open_loops(beats) -> int:
    """How many beats before the fix end on a question or an unfinished thought (the viewer must keep watching to hear the answer)."""
    n = 0
    for b in beats:
        if b.get("beat") in ("pain", "poke", "rehook") and LOOP_END.search(str(b.get("line") or "").strip()):
            n += 1
    return n


HINGLISH = re.compile(r"\b(hai|hain|hota|hoti|hote|ka|ki|ke|ko|mein|nahi|nahin|aap|aapka|aapki|aapke|aapko|tum|tumhe|tumhara|ye|yeh|kya|kyun|kyunki|isliye|lekin|toh|karo|karte|karna|karta|kiya|diya|chahiye|agar|aur|bhi|wala|wali|sakte|sakta|raha|rahe|abhi|jab)\b", re.I)
SENT_MAX = 12       # a spoken sentence: short and COMPLETE (two short ones beat one long one); the hook is one sentence of at most HOOK_SENT_MAX words
HOOK_SENT_MAX = 22


def sentences_of(line: str) -> list[str]:
    return [x.strip() for x in re.split(r"(?<=[.?!\u0964])\s+|\n+", str(line or "").strip()) if x.strip()]


def language_problems(beats) -> list[str]:
    """The hook and the CTA are plain English (professional); every other beat is Hinglish. Every sentence is short but complete. Both soft: repaired in the rounds, then shipped with a note."""
    out = []
    for i, b in enumerate(beats):
        name, line = str(b.get("beat") or ""), str(b.get("line") or "")
        if (i == 0 and not classic_test()) or name == "cta":
            hit = HINGLISH.findall(line)
            if len(hit) >= 1:
                out.append(f"{name}: language: the {'hook' if i == 0 else 'CTA'} must be plain, simple English (professional), no Hindi words ({', '.join(sorted({h.lower() for h in hit})[:4])}); the body stays Hinglish")
        for sent in sentences_of(line):
            cap = HOOK_SENT_MAX if i == 0 else SENT_MAX
            n = len(sent.split())
            if n > cap:
                out.append(f"{name}: sentences: '{' '.join(sent.split()[:6])}...' has {n} words; split it into short COMPLETE sentences of at most {cap} words each (every one with its own verb), never cut a sentence in the middle")
    return out


def structure_problems(beats) -> list[str]:
    """Retention structure (merged from the 'what comes right after the hook' and 'triple hook' research): the hook names the viewer's business (context in 2 seconds), a rehook
    holds the answer back, and the beats before the fix end on open loops. All soft: they are repaired in the rounds first, then shipped with a note."""
    out = []
    if not beats:
        return out
    if not verticals.of(beats[0].get("line")):
        out.append("pain: context: the hook must name the viewer's business type (clinic, salon, cafe, coaching centre, homestay, gym, shop...) so it is clear in 2 seconds who this is for; never just 'business owners'")
    for b in beats:                                                      # what the voice would garble or the viewer could not follow
        ln = str(b.get("line") or "")
        if re.search(r"\b(?:jan|feb|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b\.?", ln, re.I):
            out.append(f"{b.get('beat')}: clarity: write the month in full (October, November)")
    if ";" in str(beats[0].get("line") or ""):
        out.append("pain: clarity: the hook is ONE plain sentence, no semicolon")
    out += language_problems(beats)
    rh = next((b for b in beats if b.get("beat") == "rehook"), None)
    if rh is not None:
        line = str(rh.get("line") or "")
        if not OPEN_LOOP_WORDS.search(line):
            out.append("rehook: loops: it must hold the answer back with a question or a promise ('aur ye teesra step zyada log chhod dete hain', 'par asli wajah ye nahi hai'), not state the fix")
        if re.search(r"\d", COUNT.sub(" ", line)):
            out.append("rehook: loops: no figures in the rehook, it only keeps the viewer waiting")
    if rh is not None and open_loops(beats) < 2:
        out.append("poke: loops: end the hook and the poke (or the rehook) on a question or an unfinished thought (... or ?) so the next beat has to answer; at least two of them")
    return out


def capabilities(focus) -> str:
    """What the service in focus really does (config/services.json), as one string for the writer and the meaning check."""
    f = focus or {}
    return "; ".join([str(f.get("pitch") or f.get("name") or "")] + [str(c) for c in f.get("capabilities") or []]).strip("; ")


def fidelity(script, sheet, ask, focus=None):
    """One more model pass that only checks MEANING against the WHOLE fact sheet. Flags only: a number or cause that contradicts or changes a fact, an outcome promised that no fact claims,
    a source or brand named that no fact names, or a line that is unintelligible. Plain-language explanation of WHY (common sense, no new figure) is allowed. -> list of issues."""
    facts = {f["id"]: f"{f['claim']} (source: {f.get('source')})" for f in sheet.get("facts", [])}
    rows = [{"beat": b.get("beat"), "line": b.get("line"), "cites": b.get("facts") or [], **({"example": True} if example_ok(b) else {})} for b in script.get("beats", [])]
    prompt = ("You are an editor checking spoken lines against ALL verified facts. Flag a line ONLY if: (1) it changes or contradicts a number or cause stated in a fact; (2) it promises an outcome "
              "no fact claims AND is not a capability of the service in focus (e.g. 'calls will stop'; but 'the customer does not have to wait' is a true capability of an instant-reply chatbot and is FINE); (3) it names a company, person or study that no fact names; (4) it is unintelligible when heard once. "
              "The HOOK (first line) may use an invented, relatable number or hedged exaggeration: never flag it. Hedged hype ('game changer ban sakta hai', 'can help') and short example scenarios ('maan lo ek cafe owner...') are FINE; flag only a promise stated as certain. "
              "A beat marked example:true is a hypothetical ('maan lo...'): its invented figures explain a situation and are FINE, flag it only if it states a result of the service or names a person, brand or review. "
              "Do NOT flag plain-language explanations, examples or reasons that add no figure or name, and do NOT flag plain statements of what the service does (see SERVICE CAPABILITIES): "
              "those are true even when no fact repeats them. Flag only invented figures, guaranteed sales/revenue results, named clients or testimonials, and contradictions of a fact. Each issue must say exactly how to fix it.\n"
              "SERVICE CAPABILITIES (true, may be stated): " + capabilities(focus) + "\n"
              "Return JSON {\"issues\": [\"beat: problem and the exact fix\"]}, empty if fine.\nFACTS: " + json.dumps(facts, ensure_ascii=False) + "\nLINES: " + json.dumps(rows, ensure_ascii=False))
    try:
        res = llm.ask_json(ask, prompt, "You check whether lines are faithful and clear. JSON only.")
        return [str(x) for x in (res or {}).get("issues", [])][:4] if isinstance(res, dict) else []
    except Exception:
        return []


def voice_block():
    """Delivery problems the voice reviewer found in earlier reels (empty until some repeat), so the writer avoids them."""
    try:
        p = Path(__file__).resolve().parents[2] / "data" / "voice_lessons.json"
        rows = sorted(json.loads(p.read_text(encoding="utf-8")).items(), key=lambda kv: -kv[1].get("count", 0))[:3]
        rules = [f"{r['rule']} (heard {r['count']}x)" for _, r in rows if r.get("rule") and r.get("count", 0) >= 2]
        return ("\nVOICE FAILURES SEEN BEFORE (a reviewer listened to the voice and rejected these; write so they cannot happen):\n- " + "\n- ".join(rules) + "\n") if rules else ""
    except Exception:
        return ""


def sense_check(script, ask):
    """A second model reads the whole script as a viewer who has heard nothing else: does every sentence stand alone and mean something, does each follow from the one before?
    Catches short fragments that are grammatical but empty ('Seedha jawab. Seedha.'). -> list of issues, each with the beat and the fix."""
    rows = [{"beat": b.get("beat"), "line": b.get("line")} for b in script.get("beats", [])]
    prompt = ("You are a strict listener. Read these spoken lines in order, as a viewer who has heard nothing else. Flag a beat ONLY if: (1) a sentence is a fragment or fillers that "
              "carries no meaning by itself (e.g. 'Seedha jawab.', 'Yahi toh baat hai.'); (2) a sentence does not follow from the one before it, so the viewer loses the thread; "
              "(3) a pronoun or 'this/that/it' points at nothing said earlier; (4) two short sentences should be one to make sense; (5) THE HOOK THREAD: the first line makes a claim or names a subject (a time, a thing, a loss). Flag the beat that drifts if the later beats never address it, and flag the first line if it states something every business owner already knows or only matters to a person who does not own a business. For this one name the beat and write the fix as: rewrite the body around the hook's own claim. Short sentences are GOOD when each is a complete thought. "
              "Each issue names the beat, quotes the weak sentence and gives the exact rewrite idea.\n"
              "Return JSON {\"issues\": [\"beat: 'sentence' -> fix\"]}, empty if everything makes sense.\nLINES: " + json.dumps(rows, ensure_ascii=False))
    try:
        res = llm.ask_json(ask, prompt, "You check whether short spoken sentences make sense. JSON only.")
        return [str(x) for x in (res or {}).get("issues", [])][:4] if isinstance(res, dict) else []
    except Exception:
        return []


def repair_missing(script, style, ask, focus, sheet):
    """The model sometimes stops one beat early (no `cta`). Instead of throwing the whole script away, ask for ONLY the missing beat(s), in the voice of the beats already written."""
    have = {b.get("beat"): b for b in script.get("beats") or [] if isinstance(b, dict)}
    miss = [n for n in style["beats"] if n not in have]
    if not miss or len(miss) > 2 or any(n not in style["beats"] for n in have):
        return script
    rows = [{"beat": n, "line": have[n].get("line")} for n in style["beats"] if n in have]
    kw = sheet.get("keyword") or ""
    prompt = (f"A short-video script for {focus.get('name')} is missing its beat(s) {miss}. Existing beats, in order: {json.dumps(rows, ensure_ascii=False)}\n"
              f"Write ONLY the missing beat(s), continuing in the same voice (the hook and cta in plain English; every other beat Hinglish in Roman letters, everyday spoken Hindi), every sentence short (max 12 words) and complete. A normal beat is {WORDS[0]}-{WORDS[1]} words in 1-2 spoken sentences; "
              f"the cta is {CTA_WORDS[0]}-{CTA_WORDS[1]} words, ONE ask only: tell the viewer to send the word {kw or 'the keyword'} and say exactly what they get (how the setup would work, or honest advice on whether it fits; never a demo or sample). "
              f"No numbers except 3 steps style counts. Return JSON {{\"beats\": [{{\"beat\": \"{miss[0]}\", \"line\": \"spoken\", \"screen\": \"<=8 words\", \"visual\": \"what is shown\", \"emotion\": \"warm\", \"facts\": []}}], \"cta\": \"the one ask if cta is missing\"}}")
    try:
        data = llm.ask_json(ask, prompt, SYS)
        new = {b.get("beat"): b for b in (data or {}).get("beats", []) if isinstance(b, dict) and b.get("beat") in miss and b.get("line")}
    except Exception:
        return script
    if set(new) != set(miss):
        return script
    for b in new.values():
        b.setdefault("facts", [])
    script["beats"] = [have.get(n) or new[n] for n in style["beats"]]
    if "cta" in new:
        script["cta"] = str(new["cta"]["line"])
    return script


BEAT_RX = re.compile(r"\b(pain|poke|rehook|fix|payoff|recap|cta)\b")


def by_beat(bad, beats):
    """Split rejection reasons into {beat name: [reason, ...]}. Returns (per_beat, global_reasons): a reason that names no beat (or is about the whole script) is global."""
    names = [b.get("beat") for b in beats]
    per, glob = {}, []
    for p in bad:
        msg = re.sub(r"^(meaning|skills|marketing):\s*", "", p)
        head = msg.split(":", 1)[0] if ":" in msg else ""
        found = [n for n in BEAT_RX.findall(head) if n in names]
        if not found and re.match(r"(hook|opens with)", msg) and names:
            found = [names[0]]
        if not found or msg.startswith("beats must be"):
            glob.append(p)
            continue
        for n in found:
            per.setdefault(n, []).append(msg.split(":", 1)[1].strip() if ":" in msg else msg)
    return per, glob


def repair_beats(script, per, style, ask, focus, sheet, voice="", strict=False):
    """Ask for a rewrite of ONLY the beats that failed, with the exact reasons for each; every other beat stays word for word. -> (script, True if anything changed)."""
    beats = script.get("beats") or []
    have = {b.get("beat"): b for b in beats}
    targets = [n for n in style["beats"] if n in per and n in have]
    if not targets:
        return script, False
    facts = {f["id"]: f for f in sheet.get("facts", [])}
    ctx = [{"beat": n, "line": have[n].get("line"), "fixed": n not in targets} for n in style["beats"] if n in have]
    prompt = (f"Service: {focus.get('name')}. A short-video script was rejected. Rewrite ONLY the beat(s) {targets}; all other beats stay exactly as they are and are shown for context.\n"
              f"SCRIPT: {json.dumps(ctx, ensure_ascii=False)}\n"
              "WHAT IS WRONG (fix exactly these and nothing else):\n" + "\n".join(f"- {n}: " + " | ".join(per[n]) for n in targets) + "\n"
              f"RULES: Hinglish in Roman letters; every sentence COMPLETE with its verb and helper (karte hain, chhod dete hain), never ending on ki/ke/se/mein/aur/kyunki or a bare verb; drop a detail rather than grammar; a body beat is {WORDS[0]}-{WORDS[1]} words, the hook {HOOK_WORDS[0]}-{HOOK_WORDS[1]}, the cta {CTA_WORDS[0]}-{CTA_WORDS[1]} words; the cta asks for the ONE keyword "
              f"{sheet.get('keyword') or ''} and says what they get; every digit must come from a cited fact id (or be 24x7); capabilities you may state: {capabilities(focus)}. Never promise a result.\n"
              + ("STRICT MODE (earlier rewrites were still rejected): the line may ONLY restate what the cited fact says, in plain Hinglish, as a description of how things are. No prediction (no rahega/hoga/badhega), no outcome, no claim beyond the fact's own words.\n" if strict else "") +
              f"VERIFIED FACTS: {json.dumps(list(facts.values()), ensure_ascii=False)}\nVOICE: {voice[:500]}\n{scriptlessons.prompt_block(4)}"
              'Return JSON {"beats": [{"beat": "<name>", "line": "spoken", "screen": "<=8 words", "visual": "what is shown", "emotion": "warm", "steps": ["fix only: 2-3 strings of at most 7 words each, in the order the line says them"], "facts": ["ids"]}]} with ONLY the rewritten beats.')
    try:
        data = llm.ask_json(ask, prompt, SYS)
        new = {b.get("beat"): b for b in (data or {}).get("beats", []) if isinstance(b, dict) and b.get("beat") in targets and b.get("line")}
    except Exception:
        return script, False
    if not new:
        return script, False
    for n, b in new.items():
        b.setdefault("facts", have[n].get("facts") or [])
        b.setdefault("emotion", have[n].get("emotion") or DEFAULT_EMOTION.get(n, "warm"))
        have[n] = {**have[n], **b}
    script["beats"] = [have[n] for n in style["beats"] if n in have]
    script["hook"] = str(script["beats"][0].get("line") or script.get("hook") or "")
    if "cta" in new:
        script["cta"] = str(new["cta"]["line"])
    return script, True


def derive_steps(line: str) -> list[str]:
    """2-3 on-screen steps (7 words max each) taken from the fix line's OWN clauses, in order. [] when the line has fewer than two clauses."""
    parts = [p.strip(" ,.;:!?") for p in re.split(r"(?<=[.!?])\s+|,\s+|\s+(?:phir|fir|aur phir|uske baad|aur)\s+", str(line or ""), flags=re.I)]
    parts = [" ".join(p.split()[:7]) for p in parts if len(p.split()) >= 2]
    if len(parts) > 3:
        parts = [parts[0], parts[len(parts) // 2], parts[-1]]
    return parts if len(parts) >= 2 else []


def normalize_steps(script, style=None):
    """The fix beat's `steps` is display text only. When the model left it missing or too long, build it from the beat's own spoken clauses (nothing new is invented)
    instead of spending a rewrite round on it."""
    fix = next((b for b in script.get("beats") or [] if b.get("beat") == ("payoff" if (style or {}).get("id") == "product-walkthrough" else "fix")), None)
    if fix is None:
        return script
    steps = [str(x).strip() for x in (fix.get("steps") or []) if str(x).strip()]
    if not 2 <= len(steps) <= 3 or any(len(x.split()) > 7 for x in steps):
        fix["steps"] = derive_steps(fix.get("line")) or steps
    return script


def check_all(script, sheet, style, focus, ask):
    """Every check in order; the cheap deterministic ones first, model passes only when those are clean."""
    normalize_steps(script, style)
    set_cta(script, focus)
    tease_carousel(script)
    for b in script.get("beats") or []:
        if b.get("line"):
            b["line"] = businessify(autofix_endings(b["line"]))
        for k in ("screen", "visual"):
            if b.get(k):
                b[k] = businessify(b[k])
    bad = problems(script, sheet, style, focus) + marketingskills.script_problems(script, focus) + contentskills.problems(script)
    if not bad:
        bad = [f"meaning: {x}" for x in fidelity(script, sheet, ask, focus)]
    if not bad:
        bad = [f"sense: {x}" for x in sense_check(script, ask)]
    if not bad:
        bad = [f"skills: {x}" for x in contentskills.audit(script, ask)] + [f"marketing: {x}" for x in marketingskills.audit(script, focus, ask)]
    return bad


# style-only remarks: a script that is faithful, safe and on offer is never thrown away for these (they still get the repair rounds first)
SOFT = ("sense:", "language:", "sentences:", "meaning:", "skills:", "lines are bare statements", "too abstract", "grammar:", "context:", "loops:")   # grammar is repaired in the rounds first (and the safe mechanical fix runs before); only a leftover ships, with a note


OVER_TOTAL_MAX = 140      # a reel this long still runs ~35 s: shipped with a note instead of throwing the whole day away
OVER_BEAT_SLACK = 10


def is_soft(problem: str) -> bool:
    """Style remarks are advisory. So are a script a little over the length target and a missing proof citation: the repair rounds try first, but they never cost the whole reel
    (the video step always adds a real proof screenshot itself)."""
    if any(k in problem for k in SOFT) or "proof: no real proof is cited" in problem:
        return True
    m = re.search(r"script is (\d+) words, the reel must stay under", problem)
    if m:
        return int(m.group(1)) <= OVER_TOTAL_MAX
    m = re.search(r"line has (\d+) words \(want \d+-(\d+)", problem)
    return bool(m and int(m.group(1)) <= int(m.group(2)) + OVER_BEAT_SLACK)


def finish(script, sheet, focus, extra=None):
    """Attach notes for the owner: an invented number in the hook, or advisory meaning-check remarks that did not block the script."""
    notes = list(extra or [])
    beats = script.get("beats") or []
    for b in beats:                                          # a proof citation becomes a `proof` marker, so the video can show the matching screenshot
        pid = [x for x in (b.get("facts") or []) if re.fullmatch(r"p\d+", str(x))]
        if pid:
            b["facts"] = [x for x in b["facts"] if x not in pid]
            b["proof"] = [f["proof"] for f in proof_facts.facts() if f["id"] in pid and f["proof"]]
    if beats:
        facts = {f["id"]: f for f in sheet.get("facts", [])}
        allowed = set().union(*[_nums(f["claim"]) | _nums(f.get("figure") or "") for f in facts.values()]) | _nums(capabilities(focus))
        stray = _nums(COUNT.sub(" ", str(beats[0].get("line") or "") + " " + str(beats[0].get("screen") or ""))) - allowed
        if stray:
            notes.append(f"hook uses an invented number {sorted(stray)} (allowed for hooks, not a verified fact)")
    script["notes"] = notes
    return script


def series_block(series) -> str:
    """Part 2 of today's series: the second reel answers what the first left open (reel 1 is posted first, so a viewer of both gets one story in two parts)."""
    if not series:
        return ""
    return ("THIS IS PART 2 of a two-reel series posted today (reel 1 came first). Reel 1 hook: " + json.dumps(series.get("hook", ""), ensure_ascii=False) + "; its held-back line: " + json.dumps(series.get("rehook", ""), ensure_ascii=False)
            + "; its fix steps: " + json.dumps(series.get("steps", []), ensure_ascii=False) + ". Do NOT repeat reel 1. The hook calls back to it in one clause (like 'Pehle reel ke baad ek sawal bacha...') and still names the same business type. Then answer ONE thing reel 1 left open: the deeper reason, "
            "the mistake people make right after the fix, or what to check next. Prefer verified facts reel 1 did not cite (it cited " + json.dumps(series.get("facts_used", [])) + "). Part 2 stands alone too: a viewer who missed reel 1 must still understand it.\n")


WRITING_RULES = '''
HARD WRITING RULES (a viewer hears every line once and cannot rewind; scripts that broke these were rejected):
1. NO REPEATS: each beat adds something the viewer has not heard. The hook states the situation ONCE. The next beat must NOT say it again in other words ("Maine 5 businesses ko WhatsApp kiya, 4 ne reply nahi diya" and then "Maine gym ko message kiya, reply nahi aaya" is one idea twice). It goes deeper: the consequence, the exact proof, the reason.
2. NO DANGLING WORDS: never write "Pehla simple hai. Teesra sabse zyada miss hota hai." (first WHAT? third WHAT?). Any "pehla / doosra / teesra / aakhri" must sit in a line that names the thing ("teen galtiyan hain... teesri galti sabse zyada log karte hain").
3. BUILD UP THE SOLUTION in order: the wish ("Kya ho agar ..."), the question ("Kaise?"), what the product is and who it is for, the steps to start, what they get. Never name a product the viewer has not been told about, and never jump from the problem straight to "X se roz ... milta hai".
4. EVERY FACT SUPPORTS THE OFFER: a cited fact must show the pain our service solves or the value of it. Never cite a fact that says the whole approach does not work (for lead generation: no "cold messages get deleted / outreach does not work").
5. THE ASK is fixed by code: "Comment {KEYWORD} and I'll set you up personally." Write the cta beat as exactly that and add nothing about carousels, checklists or DMs.
'''.replace("{KEYWORD}", "<KEYWORD>")


def walkthrough_block(focus, style) -> str:
    w = (focus or {}).get("walkthrough")
    if not w:
        return ""
    return ("\nPRODUCT WALKTHROUGH FACTS (true, from the owner; this is the ONLY thing you may say about how the product works, never add a feature, price or result): "
            f"{w['what']}. Who it is for: freelancers and agencies that sell to local businesses. How to start: {', then '.join(w['steps'])}. "
            f"What each sheet row contains: {', '.join(w['sheet_has'])}.\n"
            "Shape (use YOUR words, in everyday Hinglish, 1-2 short sentences per beat): rehook = 'Kya ho agar aapko har din ... ki sheet mile? Kaise? Step by step batata hoon.' "
            f"fix = '{w['name']} mera personal software hai, jo maine specifically freelancers aur agencies ke liye design kiya hai.' "
            "payoff = 'Aapko bas website par jana hai, signup karna hai, aur apni profession aur client type likhna hai.' (put the 3 steps in `steps`) "
            "recap = what the sheet contains (name, address, phone, website if any, pitch angle, social page links) and that it saves the hours of searching. Do not promise how many leads or sales.\n")


def run(sheet, focus, style, ask=None, voice=None, max_tries=4, repair_rounds=3, series=None):
    sheet = {**sheet, "keyword": sheet.get("keyword") or focus.get("dm_keyword") or ""}
    if focus.get("walkthrough"):
        style = BY_ID["product-walkthrough"]                  # a product reel explains the product: what it is, who for, how to start, what you get
    """-> master script dict. Raises ValueError if no valid script after max_tries (caller's stage() reports it)."""
    ask = ask or llm.primary
    voice = voice if voice is not None else config.voice()
    real_facts = sheet["facts"]
    sheet = {**sheet, "facts": real_facts + proof_facts.facts()}      # the proofs are citeable in this run only; they never reach the fact sheet downstream
    fixes = ""
    today = sheet.get("date") or datetime.date.today().isoformat()
    for _ in range(max_tries):
        prompt = f"""Service in focus: {focus.get('name')} - {focus.get('pitch', '')}
STYLE: {style['name']} - {style['how']}
Beats, in this exact order: {style['beats']}
VERIFIED FACTS (the ONLY facts you may use; cite by id):
{json.dumps(sheet['facts'], ensure_ascii=False)}
VOICE: {voice[:900]}
LANGUAGE (strict): {'the CTA is plain, simple, professional ENGLISH (no Hindi words in it); the HOOK may be Hinglish, a direct question or a sharp line in everyday words' if classic_test() else 'the HOOK and the CTA are plain, simple, professional ENGLISH (no Hindi words in them)'}. Every OTHER spoken line is HINGLISH in Roman letters, everyday spoken Hindi with English tech words, like talking to a business owner. SHORT SENTENCES: every sentence is short, at most {SENT_MAX} words (the hook at most {HOOK_SENT_MAX}), and COMPLETE: subject, verb, a clear end. Two short sentences are better than one long one; never shorten a sentence by deleting its verb or helper word. Good hook: "Listen if you own a cafe. Your WhatsApp is losing customers." Good body: "Customer ne raat 11 baje message kiya. Aapne subah reply diya. Tab tak woh chala gaya." Say "business", never "dukaan" (it sounds like a corner shop). Example: "Raat 11 baje customer ne WhatsApp kiya, aur aapne subah reply diya. Tab tak woh dusre business ke paas chala gaya." Not translated-sounding Hindi, not plain English.

Write ONE script with EXACTLY {len(style['beats'])} beats, in this order: {style['beats']}. The LAST beat is `{style['beats'][-1]}`; never stop early and never drop it. In the BODY, any digit you speak or put on screen (other than a clock time or an '3 steps' style count) must come from a cited fact or from the capabilities list below; otherwise say it in words with no digit. The HOOK is the exception: it may use a relatable invented number. Rules: no greeting or intro; one idea; 
SPOKEN LINES: the hook is {HOOK_WORDS[0]}-{HOOK_WORDS[1]} words. Every other beat is {WORDS[0]}-{WORDS[1]} words in 1-2 full spoken sentences, the rehook {REHOOK_WORDS[0]}-{REHOOK_WORDS[1]} words (one line), and the CTA {CTA_WORDS[0]}-{CTA_WORDS[1]}. TOTAL budget for the whole script: {TOTAL_WORDS[0]}-{TOTAL_WORDS[1]} words (about 30-45 seconds). Be DETAILED, not padded: each beat gives its concrete idea, the reason, and one picture the viewer can see (who, when, what happens); the first 5 seconds still decide everything, so the hook and rehook stay sharp. No filler, no repeating what the last beat said. Never promise a guaranteed result or an outcome we cannot prove: say what the system does (replies to every message, instantly, day and night), not what it will earn.
COMPLETE SENTENCES (the voice reads exactly what you write): every sentence needs its verb and helper word ("karte hain", "chhod dete hain", "hota hai", "sakte hain") and must end where the thought ends, never on ki/ke/se/mein/aur/kyunki or on a bare verb. Write "3 second mein" never "3 sec se" or "5 second batana". After "kyunki" and before it there must be a full clause, not a list of nouns. If a beat is too long, DROP a detail (a second source, an example) instead of dropping grammar; telegram-style fragments are rejected. BAD: "75% Indians mobile se browse karte; 3 sec se zyada load ho to site visitors chhod." GOOD: "75% Indians mobile se browse karte hain, aur site 3 second mein load na ho to zyadatar visitors chhod dete hain."
{proof_facts.block()}{aboutme.block(str(focus.get('id') or ''))}{verticals.block(str(focus.get('id') or focus.get('name') or ''), datetime.date.fromisoformat(str(today)[:10]), int(os.getenv('REEL_SLOT') or 1) - 1, force=str((series or {}).get('vertical') or ''))}{series_block(series)}HOLD THE ANSWER BACK: after the poke comes the REHOOK, one short line that keeps the viewer waiting (a question or a held-back promise), and only then the fix. The hook, the poke and the rehook should end on a question or an unfinished thought, so each beat answers the last one and opens the next.
FIRST 8 SECONDS: the hook ends on an unfinished consequence or a question; the POKE (beat 2) must then give the first surprising, specific answer (a thing, a time, a cost) so there is a reason to keep watching; never spend beat 2 only restating the problem.
EXPLAIN, don't announce (for the COUNTED LIST style the block below replaces these beat meanings): pain = the moment AND why it hurts (what it costs: time, a lost customer); poke = why the obvious fix fails, the reason in plain words; fix = each step with a one-clause reason ("pehle ..., kyunki ..."); payoff = what the fact MEANS for this owner in plain words (do the arithmetic only if every number comes from a fact); recap = loop back to the pain.
Use helping words (kyunki, isliye, matlab, jaise ki, phir, taaki, lekin) so each line connects to the one before it. A line must make sense when heard once, with no screen.
CAPABILITIES: you may state what the service in focus does even when no fact says it, because it is true: {capabilities(focus)}. Never promise a business result (more sales, a number of leads).\nSTORY AND HYPE ARE ALLOWED: a short example scenario ("maan lo ek cafe owner raat 11 baje..."), and hedged hype ("game changer ban sakta hai", "kaafi help kar sakta hai") are fine; a promise stated as certain ("ban jayega", "guaranteed") is not. The HOOK may use a relatable invented number to stop the scroll; the body may use only numbers from the cited facts.\nSTATISTICS: say a figure exactly as its fact states it. "X% of calls are repeat questions" never becomes "X% of calls will stop"; do not invent an outcome the fact does not claim.
Vary sentence length and mood inside a beat: a short punchy sentence, then a longer explaining one; a question where you are talking to the owner; "!" only for a real payoff.

HOOK: a specific scene or number from the facts (a time, a thing, a loss), never a general statement or "the myth". PAIN/POKE: one concrete moment the owner has lived. FIX: walk through 2-3 concrete steps in the spoken line AND list them in `steps` (each 7 words max). PAYOFF: only a fact from the sheet, source named in words. CTA (English): the keyword {sheet.get('keyword', '')} plus exactly what they get and why it helps them (e.g. "Want this for your business? Comment BOT. I will send you a short checklist so you can see if it fits.")
CURIOSITY: the viewer must learn something they did not know and would tell a friend (a surprising fact, a feature most owners miss, what customers silently judge). The hook opens a gap, each beat answers one piece and opens the next, the payoff delivers. No bare feature lists, no lecture..
Give each beat an `emotion` for the voice-over, one of: curious, empathetic, urgent, calm, excited, warm. plain Hinglish; every number must come from a cited fact and the
source is named in words when a figure is spoken; no invented clients, results or testimonials; replace any vague line with a concrete detail from the facts or delete it; read each line aloud
and cut filler. Also give 5 alternative first lines using 5 different hook formulas (question, number, myth, scene, bold claim).
Return JSON: {{"hooks": ["...x5"], "beats": [{{"beat": "pain", "line": "spoken", "screen": "<=8 words on screen", "visual": "what is shown", "emotion": "empathetic", "steps": ["only for the fix beat"], "facts": ["f1"], "example": "true only for an EXAMPLE beat"}}], "cta": "the one ask", "linkedin_english": "2-3 plain English sentences of the same idea"}}
{hooks_mod.block(str(focus.get('id') or focus.get('name') or ''), datetime.date.fromisoformat(str(today)[:10]), int(os.getenv('REEL_SLOT') or 1) - 1)}
{marketingskills.block('script', focus, today)}{contentskills.block('script')}{scriptlessons.prompt_block()}{voice_block()}{taste.block()}{COUNTED if style['id'] == 'counted-list' else ''}{EXAMPLE_RULE}{WRITING_RULES}{walkthrough_block(focus, style)}{fixes}"""
        data = llm.ask_json(ask, prompt, SYS)
        if not isinstance(data, dict):
            continue
        hooks = [str(h) for h in (data.get("hooks") or []) if str(h).strip()]
        beats = data.get("beats") or []
        if beats and beats[0].get("beat") == "pain" and beats[0].get("line"):
            hooks.append(str(beats[0]["line"]))       # the pain line is itself a candidate
        scored = sorted(({"text": h, "score": score_hook(h) + (hooks_mod.BONUS if hooks_mod.formula_of(h) else 0), "formula": hooks_mod.formula_of(h)} for h in dict.fromkeys(hooks) if not BAD_OPEN.search(h)), key=lambda x: -x["score"])
        if style["id"] == "counted-list":              # the counted-list hook is a plain English statement: the viewer-attention score alone ranked a Hindi question first and replaced the hook the beats were written for
            scored = choose_hook(scored, str(beats[0].get("line") or "") if beats else "")
        if scored and beats:
            beats[0]["line"] = scored[0]["text"]       # best hook wins; it must still pass the checks below
        script = {"style": style["id"], "hook": scored[0]["text"] if scored else "", "hooks": scored[:6], "hook_formula": (scored[0].get("formula") if scored else "") or "", "beats": beats,
                  "cta": str(data.get("cta") or (beats[-1].get("line") if beats else "")), "linkedin_english": str(data.get("linkedin_english") or ""),
                  "marketing": {"keyword": marketingskills.cta_for(focus)["keyword"], "gets": marketingskills.cta_for(focus)["gets"], "pillar": marketingskills.pillar(today)}, "language": "hinglish", "facts": real_facts, "topic": sheet.get("topic"), "service": focus.get("id") or focus.get("name"), "keyword": sheet.get("keyword")}
        script = repair_missing(script, style, ask, focus, sheet)
        bad = check_all(script, sheet, style, focus, ask)
        for _round in range(repair_rounds):                  # concrete feedback: rewrite ONLY the failing beats, keep the rest word for word
            if not bad:
                return finish(script, sheet, focus)
            scriptlessons.record(bad)
            per, glob = by_beat(bad, script.get("beats") or [])
            if glob or not per:
                break                                        # a whole-script problem: only a fresh draft can fix it
            script, changed = repair_beats(script, per, style, ask, focus, sheet, voice)
            if not changed:
                break
            bad = check_all(script, sheet, style, focus, ask)
        if bad:                                              # last resort before a fresh draft: one strict rewrite that may only restate the facts
            per, glob = by_beat(bad, script.get("beats") or [])
            if per and not glob:
                script, changed = repair_beats(script, per, style, ask, focus, sheet, voice, strict=True)
                if changed:
                    bad = check_all(script, sheet, style, focus, ask)
        if not bad:
            return finish(script, sheet, focus)
        if all(is_soft(x) for x in bad):                     # style remarks and the model meaning check are advisory: they never block a script by themselves
            return finish(script, sheet, focus, [f"style remark (not blocking): {x}"[:200] for x in bad[:3]])
        scriptlessons.record(bad)
        fixes = "Your last script was rejected: " + "; ".join(bad[:6]) + ". Fix exactly these and keep everything else."
    raise ValueError("no valid script after targeted repairs - " + fixes[:300])
