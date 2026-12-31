"""The fixed story of a showcase reel. On-screen headlines are English, the voice is Hinglish in Devanagari for Sarvam.
The order follows what the watched hits had in common: one promise up front, one design that keeps transforming, a late payoff."""
ORDER = ["cafe", "salon", "gym", "homestay"]


def beats(c: dict) -> list[dict]:
    k = c["kind"]
    return [
        {"id": "hook", "eyebrow": "", "head": f"Make your {k} website *look like this*", "say": f"अपने {k} की website को ऐसा बनाइए।", "min": 2.6},
        {"id": "wire", "eyebrow": "START", "head": "A *plain* page", "say": "शुरुआत एक plain page से।", "min": 2.0},
        {"id": "type", "eyebrow": "STEP 1", "head": "Big, *clear* words", "say": "पहले साफ़ और बड़े अक्षर, ताकि नाम तुरंत दिखे।", "min": 2.4},
        {"id": "colour", "eyebrow": "STEP 2", "head": "Your brand *colour*", "say": "फिर आपके brand का रंग।", "min": 2.2},
        {"id": "art", "eyebrow": "STEP 3", "head": c["menu_word"].rsplit(" ", 1)[0] + f" *{c['menu_word'].rsplit(' ', 1)[1]}*", "say": "उसके बाद design, और साफ़ साफ़ दाम।", "min": 2.8},
        {"id": "book", "eyebrow": "STEP 4", "head": "Booked in *one tap*", "say": "और एक tap में booking, बिना phone call के।", "min": 3.4},
        {"id": "moods", "eyebrow": "YOUR CHOICE", "head": "Same site, *three moods*", "say": "रंग पसंद नहीं? तीन moods देखिए।", "min": 3.0},
        {"id": "dark", "eyebrow": "LAST ONE", "head": "Now, *dark mode*", "say": "और अब, dark mode।", "min": 2.2},
        {"id": "cta", "eyebrow": "", "head": "Want yours? Comment *SITE*", "say": "अपने business के लिए चाहिए? Comment कीजिए SITE।", "min": 3.0},
    ]


MARK = "Concept design by AR Designs"      # second line of every caption: analytics keeps only the first 160 characters, and the results report finds these reels by it
NO_VOICE = "(no voice)"
RATE = 44100


def post_caption(c: dict, voiced: bool = True) -> str:
    k = c["kind"]
    return (f"Make your {k} website look like this 👇\n{MARK}{'' if voiced else ' ' + NO_VOICE}. Not a real business.\n\n"
            f"1. Big, clear words\n2. Your brand colour\n3. {c['menu_word']}\n4. Booking in one tap\n\n"
            f"Apne {k} ke liye aisa page chahiye? Comment SITE.\n\n#websitedesign #{k} #smallbusiness #dehradun #webdesign")


def pick(day) -> str:
    """The concept moves on every week; Thursday runs two places ahead of Tuesday, so each day gets all four in a month."""
    return ORDER[(day.isocalendar()[1] + 2 * (day.weekday() >= 3)) % len(ORDER)]


def voiced(day) -> bool:
    """A running test: voice early in the week, motion graphics only from Thursday. The weekly report compares the two."""
    return day.weekday() < 3


def timeline(beats: list[dict], samples: list[int]) -> tuple[list[float], float]:
    """Each beat lasts as long as its spoken line needs (samples of audio), never less than its minimum."""
    starts, t = [], 0.0
    for b, n in zip(beats, samples):
        starts.append(round(t, 3))
        t += max(b["min"], n / RATE + 0.3)
    return starts, round(t, 3)
