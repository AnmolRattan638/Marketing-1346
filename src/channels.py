"""Which channels and formats are on. The numbers (6 Instagram followers, carousels at 2-3 views, stories at 1-3, Bluesky at 2 followers, reels losing ~80% of viewers in the first seconds) say that
posting everywhere every day only spent credits. This file reads the switches in config/services.json so they can be changed without touching code:

    "paused_platforms": ["bluesky"]            nothing is written to or posted on these
    "instagram": {"feed_posts": false,         the automatic image / carousel posts on Instagram are off (only reels, which you post yourself, remain)
                  "reel_weekdays": [0,1,3,4],  the days the agent makes a reel (Monday=0); Wednesday is your own manual reel, so 5 reels a week at most
                  "second_reel": false}        no second (part 2) reel a day

  python -m src.channels reel-today            exit 0 when today is a reel day, 1 when it is not
"""
from __future__ import annotations

import datetime as dt
import sys

from . import config


def _ig(brand: dict) -> dict:
    return (brand or {}).get("instagram") or {}


def paused(brand: dict, platform: str) -> bool:
    return platform in ((brand or {}).get("paused_platforms") or [])


def feed_posts(brand: dict) -> bool:
    return _ig(brand).get("feed_posts", True) is not False


def second_reel(brand: dict) -> bool:
    return _ig(brand).get("second_reel", True) is not False


STORIES = config.ROOT / "video-agent" / "showcase" / "stories.json"


def planned_story(day: dt.date | None = None) -> str:
    """The hand-written showcase story booked for this date ('' = none). A booked day belongs to it: no other reel is made."""
    wanted = (day or dt.date.today()).isoformat()
    return next((n for n, s in config.load_json(STORIES, {}).items() if s.get("date") == wanted), "")


def reel_day(brand: dict, day: dt.date | None = None) -> bool:
    if planned_story(day):
        return False
    days = _ig(brand).get("reel_weekdays")
    return True if not days else (day or dt.date.today()).weekday() in days


SHOWCASE, STANDARD = "showcase-reel.yml", "video-agent-fast.yml"


def reel_workflow(brand: dict, day: dt.date | None = None) -> str:
    """Which workflow makes today's reel: the fixed motion-graphics design on instagram.showcase_weekdays (none by default), otherwise the usual video agent."""
    return SHOWCASE if (day or dt.date.today()).weekday() in (_ig(brand).get("showcase_weekdays") or []) else STANDARD


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "reel-workflow":
        print(reel_workflow(config.services()))
        raise SystemExit(0)
    if cmd == "story-today":
        raise SystemExit(0 if planned_story() else 1)
    raise SystemExit(0 if cmd == "reel-today" and reel_day(config.services()) else 1)
