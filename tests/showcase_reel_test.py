"""The fixed showcase reel: its story, its caption, which days use it, and the results report."""
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "video-agent")]

from showcase import script  # noqa: E402
from src import channels, config, reel_results  # noqa: E402


def test_every_concept_follows_the_research():
    concepts = json.loads((ROOT / "video-agent" / "showcase" / "concepts.json").read_text(encoding="utf-8"))
    rules = config.load_json(ROOT / "config" / "reel_research.json", {})["design_rules"]
    assert sorted(concepts) == sorted(script.ORDER)
    for c in concepts.values():
        beats = script.beats(c)
        starts, total = script.timeline(beats, [0] * len(beats))
        assert total <= rules["max_seconds"]
        payoff = starts[[b["id"] for b in beats].index("desk")]
        assert payoff / total >= rules["late_payoff_after_fraction"]
        assert rules["comment_word"] in beats[-1]["head"]
        assert c["domain"].endswith("-anmolrattan.netlify.app")           # only his own samples
        shots = ROOT / "video-agent" / "showcase" / "shots"
        meta = json.loads((shots / f"{c['kind']}.json").read_text(encoding="utf-8"))
        assert all((shots / f"{c['kind']}_{n}.jpg").exists() for n in ("hero", "list", "contact", "desk"))
        assert meta["button"] and meta["whatsapp"]                      # the reel says "one button" and "one tap to WhatsApp"
        for voiced in (True, False):
            first = script.post_caption(c, voiced)[:160]          # analytics keeps only this much
            assert script.MARK in first and (script.NO_VOICE in first) is not voiced
            assert "not a client project" in script.post_caption(c, voiced)


def test_a_long_line_stretches_its_beat():
    beats = [{"min": 2.0}, {"min": 2.0}]
    assert script.timeline(beats, [script.RATE * 4, 0]) == ([0.0, 4.3], 6.3)


def test_rotation_and_voice():
    tue, thu = dt.date(2027, 1, 5), dt.date(2027, 1, 7)
    assert script.voiced(tue) and script.voiced(thu) and not script.voiced(thu + dt.timedelta(weeks=1))
    days = [tue + dt.timedelta(weeks=w, days=d) for w in range(8) for d in (0, 2)]          # Tuesdays and Thursdays
    assert sum(not script.voiced(d) for d in days) == len(days) // 4                          # voice comes first
    for offset in (0, 2):
        assert {script.pick(tue + dt.timedelta(days=offset, weeks=w)) for w in range(3)} == set(script.ORDER)


def test_only_listed_days_use_the_new_design():
    brand = {"instagram": {"showcase_weekdays": [1, 3]}}
    assert channels.reel_workflow(brand, dt.date(2027, 1, 5)) == channels.SHOWCASE
    assert channels.reel_workflow(brand, dt.date(2027, 1, 4)) == channels.STANDARD
    assert channels.reel_workflow({}, dt.date(2027, 1, 5)) == channels.STANDARD


def test_results_compare_like_with_like():
    assert (reel_results.MARK, reel_results.NO_VOICE) == (script.MARK, script.NO_VOICE)
    now = dt.datetime(2027, 1, 20, tzinfo=dt.timezone.utc)

    def post(text, day, views, fmt="reel"):
        return {"platform": "instagram", "format": fmt, "text": text, "published_at": f"2027-01-{day:02d}T10:00:00.000Z",
                "metrics": {"views": views, "skip_rate": 60.0, "avg_watch_s": None}}

    data = {"posts": [post("old one", 5, 10), post("old two", 6, 30), post(f"x\n{script.MARK}.", 7, 90, "video"),
                      post(f"x\n{script.MARK} {script.NO_VOICE}.", 8, 40), post("too fresh", 19, 999), post("carousel", 5, 5, "carousel")]}
    g = reel_results.groups(data["posts"], now)
    assert [len(v) for v in g.values()] == [2, 1, 1, 0]
    text = reel_results.report(data, now)
    assert "Older reels: 2 reels, typical 20 views, 60% skip early, too few to judge" in text
    assert "with voice: 1 reels, typical 90 views" in text
    assert "none yet" in reel_results.report({}, now)


def test_booked_stories():
    stories = json.loads((ROOT / "video-agent" / "showcase" / "stories.json").read_text(encoding="utf-8"))
    concepts = json.loads((ROOT / "video-agent" / "showcase" / "concepts.json").read_text(encoding="utf-8"))
    pals = (ROOT / "video-agent" / "showcase" / "pals.js").read_text(encoding="utf-8")
    assert len({s["date"] for s in stories.values()}) == len(stories)
    for name, s in stories.items():
        assert f"\n{name}:`" in pals and [b["id"] for b in s["beats"]] == ["hook", "pain", "first", "list", "contact", "cta"]
        assert script.timeline(s["beats"], [0] * 6)[1] <= 35 and "SITE" in s["beats"][-1]["head"]
        first = script.story_caption(s, concepts[s["concept"]])[:160]
        assert script.MARK in first and script.FUNNY in first
        day = dt.date.fromisoformat(s["date"])
        assert channels.planned_story(day) == name and not channels.reel_day({}, day)          # the usual reel stays off that day
    assert reel_results.FUNNY == script.FUNNY
    assert script.planned(dt.datetime(2027, 1, 3, 13), stories) == "samosa"
    assert script.planned(dt.datetime(2027, 1, 3, 23, 30), stories) == "" and script.planned(dt.datetime(2027, 1, 9, 13), stories) == ""


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
