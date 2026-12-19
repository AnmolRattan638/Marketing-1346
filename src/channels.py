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


def reel_day(brand: dict, day: dt.date | None = None) -> bool:
    days = _ig(brand).get("reel_weekdays")
    return True if not days else (day or dt.date.today()).weekday() in days


if __name__ == "__main__":
    raise SystemExit(0 if len(sys.argv) > 1 and sys.argv[1] == "reel-today" and reel_day(config.services()) else 1)
