"""The real results of Anmol's own Instagram reels: the fixed showcase design against the older reels, from data/analytics.json
(filled by the Analytics sync workflow). Sent with the weekly reel research; `python -m src.reel_results` prints it."""
import datetime as dt
import statistics

from . import config

MARK, NO_VOICE, FUNNY = "Sample website by AR Designs", "(no voice)", "(funny)"      # written by video-agent/showcase/script.py
NEEDED = 4            # fewer reels than this in a group is noise, so no verdict is given


def groups(posts, now, days=60, settle_hours=48):
    out = {"Older reels": [], "New design, with voice": [], "New design, no voice": [], "New design, funny story": []}
    for p in posts:
        text = p.get("text") or ""
        new = MARK in text
        if p.get("platform") != "instagram" or not (new or p.get("format") == "reel"):
            continue
        try:
            age = now - dt.datetime.fromisoformat(str(p.get("published_at")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if not dt.timedelta(hours=settle_hours) <= age <= dt.timedelta(days=days):
            continue          # a reel is still collecting views in its first two days
        name = ("Older reels" if not new else "New design, funny story" if FUNNY in text else
                "New design, no voice" if NO_VOICE in text else "New design, with voice")
        out[name].append(p.get("metrics") or {})
    return out


def _median(rows, key):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return statistics.median(vals) if vals else None


def report(data=None, now=None):
    data = data if data is not None else config.load_json(config.DATA / "analytics.json", {})
    now = now or dt.datetime.now(dt.timezone.utc)
    lines = ["Your Instagram reels, real numbers (last 60 days, reels older than 2 days)"]
    for name, rows in groups(data.get("posts") or [], now).items():
        if not rows:
            lines.append(f"- {name}: none yet")
            continue
        views, skip, watch = (_median(rows, k) for k in ("views", "skip_rate", "avg_watch_s"))
        parts = [f"{len(rows)} reels"]
        if views is not None:
            parts.append(f"typical {views:g} views")
        if skip is not None:
            parts.append(f"{skip:.0f}% skip early")
        if watch is not None:
            parts.append(f"watched {watch:.1f}s")
        if len(rows) < NEEDED:
            parts.append(f"too few to judge, needs {NEEDED}")
        lines.append(f"- {name}: " + ", ".join(parts))
    return "\n".join(lines)


if __name__ == "__main__":
    print(report())
