"""Offline tests for posting the finished reel to every connected video channel (video-agent/agent/reel_post.py)."""
import json, os, pathlib, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "video-agent"))
from agent import reel_post as rp

class R:
    def __init__(self, j=None, ok=True, code=200, text=""):
        self._j, self.ok, self.status_code, self.text = j or {}, ok, code, text
    def json(self): return self._j
    def raise_for_status(self):
        if not self.ok: raise RuntimeError(self.text)

class Http:
    def __init__(self, accounts, fail=()):
        self.accounts, self.fail, self.posts, self.puts = accounts, set(fail), [], 0
    def get(self, url, **k): return R({"accounts": [{"platform": p, "_id": "acc-" + p, "isActive": True} for p in self.accounts]})
    def post(self, url, **k):
        if url.endswith("/media/presign"): return R({"uploadUrl": "https://up/x", "publicUrl": "https://pub/x.mp4"})
        p = k["json"]["platforms"][0]["platform"]
        self.posts.append(k["json"])
        return R({"post": {"_id": "id-" + p}}) if p not in self.fail else R(ok=False, code=400, text="no")
    def put(self, url, **k): self.puts += 1; return R()

tmp = pathlib.Path(tempfile.mkdtemp()); video = tmp / "final.mp4"; video.write_bytes(b"x" * 10); state = tmp / "s.json"
cap, hook, ask = "HOOK\n\n→ a\n\nComment WEBSITE likho #SmallBusinessIndia " * 2, "Cafe owners lose 3 customers every night to slow replies.", "Comment WEBSITE and I'll send it."
http = Http(["instagram", "youtube", "linkedin", "bluesky", "tiktok"], fail={"threads"})
res = rp.post_all(http, "k", video, cap, hook, ask, list(rp.DEFAULT), "d|1", state)
assert http.puts == 1, "one upload, many posts"
assert res["instagram"].startswith("posted") and res["youtube"].startswith("posted") and res["bluesky"].startswith("posted"), res
assert "linkedin" not in res and res["facebook"].startswith("skipped") and res["threads"].startswith("skipped"), res
assert "tiktok" not in res and all(b["mediaItems"] == [{"url": "https://pub/x.mp4", "type": "video"}] for b in http.posts)
by = {b["platforms"][0]["platform"]: b for b in http.posts}
assert len(by["bluesky"]["content"]) <= 300 and by["youtube"]["platforms"][0]["platformSpecificData"]["title"].startswith("Cafe owners")
assert by["instagram"]["platforms"][0]["platformSpecificData"] == {"shareToFeed": True, "isAiGenerated": True} and by["youtube"]["platforms"][0]["platformSpecificData"]["containsSyntheticMedia"] is True
h4 = Http(["instagram"]); rp.post_all(h4, "k", video, cap, hook, ask, ["instagram"], "d|4", state, ai_label=False); assert h4.posts[0]["platforms"][0]["platformSpecificData"] == {"shareToFeed": True}
assert rp.settings({"reel_posting": {"enabled": True}})["ai_label"] is True
# never twice
assert rp.post_all(http, "k", video, cap, hook, ask, list(rp.DEFAULT), "d|1", state) == {"all": "skipped: this reel was already posted"}
# nothing connected = nothing uploaded; dry run sends nothing
h2 = Http([]); assert set(rp.post_all(h2, "k", video, cap, hook, ask, ["youtube"], "d|2", state).values()) == {"skipped: not connected in Zernio"} and h2.puts == 0
h3 = Http(["youtube"]); r3 = rp.post_all(h3, "k", video, cap, hook, ask, ["youtube"], "d|3", state, dry=True); assert h3.puts == 0 and not h3.posts and "dry run" in r3["youtube"]
# switches
assert rp.settings({}) is None and rp.settings({"reel_posting": {"enabled": True, "platforms": ["tiktok", "linkedin", "youtube"]}})["platforms"] == ["youtube"]
real = json.loads((ROOT / "video-agent" / "config.json").read_text()); assert rp.settings(real) and "tiktok" not in rp.settings(real)["platforms"]
# a reel the bots did not pass is held and says so; no key = silent no-op
sent = []; os.environ["ZERNIO_API_KEY"] = "k"
assert rp.run(real, video, {"scenes": [{"narration": "Hook line here."}]}, None, "website", False, sent.append, print, Http(["youtube"]), state) == {"all": "held: not worth posting"} and "NOT posted" in sent[0]
os.environ.pop("ZERNIO_API_KEY"); assert rp.run(real, video, {}, None, "", True, sent.append, print) is None
# Telegram only gets the reel when something went wrong
nm = rp.needs_manual
assert nm(None) and nm({}) and nm({"all": "held: not worth posting"}) and nm({"youtube": "skipped: not connected in Zernio"})
assert nm({"instagram": "posted 1", "youtube": "failed: 400 no"}) and nm({"youtube": "dry run: would post x"})
assert not nm({"instagram": "posted 1", "youtube": "posted 2", "bluesky": "skipped: not connected in Zernio"})
assert not nm({"all": "skipped: this reel was already posted"})
print("reel_post_test ok")
