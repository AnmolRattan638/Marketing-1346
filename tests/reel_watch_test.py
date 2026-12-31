import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import reel_watch as rw

TOKEN = "SECRET-TOKEN-123"


class R:
    def __init__(self, d):
        self.d = d

    def json(self):
        return self.d


def reel(n, views, url="https://cdn/x.mp4"):
    return {"id": str(n), "media_type": "VIDEO", "view_count": views, "media_url": url, "comments_count": 3, "permalink": f"https://ig/{n}"}


def get(url, params=None, timeout=None):
    if url.endswith("me/accounts"):
        return R({"data": [{"id": "p"}, {"id": "q", "instagram_business_account": {"id": "42"}}]})
    if url.endswith("debug_token"):
        return R({"data": {"expires_at": 1000 + 5 * 86400, "data_access_expires_at": 1000 + 90 * 86400}})
    if "username(bad)" in params["fields"]:
        return R({"error": {"message": f"nope {TOKEN}"}})
    return R({"business_discovery": {"followers_count": 10, "media": {"data": [
        reel(1, 100), reel(2, 900, None), reel(3, 300), {"id": "4", "media_type": "IMAGE", "view_count": 5}]}}})


assert rw.own_id(TOKEN, get) == "42"
typical, reels = rw.rank(rw.discover("42", "good", TOKEN, 25, get))
assert typical == 300 and [m["id"] for m in reels] == ["2", "3", "1"] and reels[0]["times_typical"] == 3.0
try:
    rw.discover("42", "a){evil", TOKEN, 25, get)
    raise AssertionError("bad handle accepted")
except RuntimeError:
    pass

cfg = {"accounts": ["good", "bad"], "reels_per_account": 25, "watch_per_account": 1, "max_video_mb": 1}
seen = {k: "x" for k in ("hook_text", "first_3s", "structure", "pace", "text_and_sound", "cta", "seconds")}
report, watched, problems = rw.run(cfg, TOKEN, get=get, fetch=lambda u, m: b"v" if u else None, see=lambda v: seen,
                                   think=lambda n: [{"hook": "Your cafe, online"}])
assert watched == 1 and "300 views (1.0x typical)" in report and "Your cafe, online" in report, report
assert len(problems) == 1 and TOKEN not in report and "***" in report, report
assert "expires in" in rw.expiry_warning(TOKEN, get, now=1000) and rw.expiry_warning(TOKEN, get, now=1000 - 30 * 86400) == ""
assert rw.download("http://insecure/x.mp4", 10) is None
print("reel watch OK")

# main() itself: loads the real settings file and sends the report
import os
sent = []
os.environ["META_DISCOVERY_TOKEN"] = TOKEN
rw.tg.send = sent.append
rw.run = lambda cfg, token: (f"{len(cfg['accounts'])} accounts", 0, [])
rw.main()
assert len(sent) == 2 and sent[0].startswith("Your Instagram reels") and sent[1] == "6 accounts", sent
print("reel watch main OK")

# Gemini out of allowance: the second watcher takes over
def spent(*a):
    raise RuntimeError("HTTP 429")


rw.vision._vision_call = spent
rw.reel_eyes.watch = lambda v: {"hook_text": "hi", "scenes": [{"visual": "a page"}], "cta": "comment"}
out = rw.watch(b"v")
assert out["hook_text"] == "hi" and out["first_3s"] == "a page" and out["cta"] == "comment", out
print("reel watch fallback OK")
