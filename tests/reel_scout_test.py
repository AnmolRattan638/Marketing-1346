import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import config, reel_scout as rs

NOW = dt.datetime(2026, 12, 31, tzinfo=dt.timezone.utc)


def reel(n, views, caption=""):
    return {"id": str(n), "media_type": "VIDEO", "view_count": views, "media_url": "https://cdn/x.mp4", "caption": caption,
            "comments_count": 5, "like_count": 10, "timestamp": "2026-12-17T10:00:00+0000"}


found = {"followers_count": 100, "media_count": 9, "media": {"data": [reel(1, 1000, "Comment SITE"), reel(2, 100), reel(3, 200), reel(4, 300), reel(5, 400)]}}
row = rs.profile("a", found, NOW)
assert row["typical_views"] == 300 and row["best_views"] == 1000 and row["cta_in_top"] == 1.0 and row["cta_in_rest"] == 0.0, row
assert row["reels_per_week"] == 2.7 and row["typical_per_follower"] == 3.0, row


class R:
    def __init__(self, d):
        self.d = d

    def json(self):
        return self.d


def get(url, params=None, timeout=None):
    if url.endswith("me/accounts"):
        return R({"data": [{"instagram_business_account": {"id": "1"}}]})
    if "username(gone)" in params["fields"]:
        return R({"error": {"message": "not found"}})
    return R({"business_discovery": found})


cfg = {"candidates": ["a", "gone"], "reels_per_account": 30, "default_per_account": 3, "videos_total": 3, "max_video_mb": 1}
assert rs.run(cfg, "T", get=get, fetch=lambda u, m: b"v", see=lambda v: {"voiceover": False}, now=NOW) == 3
assert config.load_json(config.ROOT / "config" / "reel_scout.json", {})["candidates"]


def broken(video):
    raise ValueError("quota")


calls = []
assert rs.run({**cfg, "default_per_account": 9, "videos_total": 9}, "T", get=get, fetch=lambda u, m: calls.append(u) or b"v", see=broken, now=NOW) == 0
assert len(calls) == 4, calls
print("reel scout OK")
