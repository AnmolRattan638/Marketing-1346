"""The fixed story of a showcase reel, told over real pictures of the live sample sites. On-screen headlines are English, the voice is Hinglish
in Devanagari for Sarvam. The order follows what the watched hits had in common: one promise up front, one site that keeps moving, a late payoff."""
import datetime as dt

ORDER = ["cafe", "gym", "resort"]          # the portfolio samples that are finished enough to show


def beats(c: dict) -> list[dict]:
    k = c["kind"]
    return [
        {"id": "hook", "eyebrow": "SAMPLE WEBSITE", "head": f"Make your {k} website *look like this*", "say": f"अपने {k} की website को ऐसा बनाइए।", "min": 2.4},
        {"id": "first", "eyebrow": "FIRST SCREEN", "head": "One clear *button*", "say": "पहली screen पर साफ़ बात, और एक button।", "min": 2.6},
        {"id": "list", "eyebrow": c["list_word"].upper(), "head": f"{c['list_word']} with *prices*", "say": c["list_say"], "min": 4.4},
        {"id": "contact", "eyebrow": "ENQUIRY", "head": "One tap to *WhatsApp*", "say": "और एक tap में WhatsApp पर बात।", "min": 3.4},
        {"id": "desk", "eyebrow": "ANY SCREEN", "head": "Phone and *laptop*", "say": "Phone पर भी, laptop पर भी।", "min": 3.0},
        {"id": "cta", "eyebrow": "", "head": "Want yours? | Comment *SITE*", "say": "अपने business के लिए चाहिए? Comment कीजिए SITE।", "min": 3.2},
    ]


MARK = "Sample website by AR Designs"      # second line of every caption: analytics keeps only the first 160 characters, and the results report finds these reels by it
NO_VOICE = "(no voice)"
FUNNY = "(funny)"          # a story with the one illogical character
RATE = 44100


def post_caption(c: dict, voiced: bool = True) -> str:
    k = c["kind"]
    return (f"Make your {k} website look like this 👇\n{MARK}{'' if voiced else ' ' + NO_VOICE}, not a client project.\n\n"
            f"• A clear first screen\n• {c['list_word']} with prices\n• One tap to WhatsApp\n• Works on phone and laptop\n\n"
            f"Apne {k} ke liye aisi website chahiye? Comment SITE.\n\n#websitedesign #{k} #smallbusiness #dehradun #webdesign")


def story_caption(story: dict, c: dict) -> str:
    title, body, tag = story["caption"]
    return (f"{title}\n{MARK} {FUNNY}, not a client project.\n\n{body}\n\nApne {c['kind']} ke liye chahiye? Comment SITE.\n\n"
            f"#websitedesign {tag} #smallbusiness #dehradun #webdesign")


def planned(now: dt.datetime, plan: dict) -> str:
    """The story to post now: today's, and only between 10:00 and 23:00 IST, so a very late start never posts the next day's reel at midnight."""
    if not 10 <= now.hour < 23:
        return ""
    return next((n for n, s in plan.items() if s["date"] == now.date().isoformat()), "")


def pick(day) -> str:
    """The sample moves on every week; Thursday runs one ahead of Tuesday, so each day gets all three."""
    return ORDER[(day.isocalendar()[1] + (day.weekday() >= 3)) % len(ORDER)]


def voiced(day) -> bool:
    """Voice comes first. Only every second Thursday (even ISO weeks) runs motion graphics only, as a small test the weekly report compares."""
    return not (day.weekday() == 3 and day.isocalendar()[1] % 2 == 0)


def timeline(beats: list[dict], samples: list[int]) -> tuple[list[float], float]:
    """Each beat lasts as long as its spoken line needs (samples of audio), never less than its minimum."""
    starts, t = [], 0.0
    for b, n in zip(beats, samples):
        starts.append(round(t, 3))
        t += max(b["min"], n / RATE + 0.3)
    return starts, round(t, 3)
