"""Offline: pixelfx placement rules, the lockup outro shape, and the shotcraft opus recipes."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent / "video-agent"
sys.path.insert(0, str(ROOT))
from agent import pixel_plan as P, opus as O, common as C  # noqa: E402

cfg = json.loads((ROOT / "config.json").read_text())
W = lambda *t: [{"text": x, "start": 0.4 * i, "end": 0.4 * i + 0.3} for i, x in enumerate(t)]
beats = ["hook", "pain", "fix", "pain", "payoff", "pain", "cta"]
words = [W("a")] * 2 + [W("we", "fix", "it")] + [W("a")] + [W("more", "bookings", "now")] + [W("a")] + [W("book", "a", "call")]
out = P.plan(beats, [4.0] * 7, words, [True] * 7, cfg, "t")
assert 0 not in out and len(out) <= cfg["pixelfx"]["max_per_video"], out
assert all(abs(a - b) > 1 for a in out for b in out if a != b), out       # never neighbours
assert out[6]["effect"] in ("confetti", "firework-burst")
assert out[4]["effect"] == "coin-collect" and out[4]["atSecond"] == 0.4, out      # starts on "bookings"
assert P.plan(beats, [4.0] * 7, words, [True] * 7, {"pixelfx": {"enabled": False}}, "t") == {}
assert P.plan(beats, [4.0] * 7, words, [True] * 7, cfg, "t") == out              # deterministic

assert C.outro_seconds(cfg) == cfg["look"]["outro_lockup_seconds"]
c2 = json.loads(json.dumps(cfg)); c2["look"]["outro_style"] = "classic"
assert C.outro_seconds(c2) == c2["video"].get("outro_seconds", C.outro_seconds(c2))

# shotcraft recipes
gp = {"layout": "title", "heading": "Your website should book clients", "kicker": "SIMPLE", "times": {"heading": 0.2}}
sp = O.extra_spec("underline", dict(gp), W("your", "website", "should", "book", "clients"), 5.0)
assert sp and sp["id"] == "marker-underline-title" and sp["props"]["mark"] in ("website", "clients"), sp
assert " ".join(x for x in (sp["props"]["lead"], sp["props"]["mark"], sp["props"]["tail"]) if x) == gp["heading"], sp
assert O.extra_spec("underline", dict(gp, heading="Hi"), [], 5.0) is None
sp = O.extra_spec("impact", dict(gp, heading="Stop"), W("stop"), 4.0)
assert sp and sp["props"]["word"] == "Stop" and sp["id"] == "impact-punch"
assert O.extra_spec("impact", gp, [], 4.0) is None                             # more than one word
print("video_pixel_plan_test OK")
short = P.plan(beats, [2.2] * 7, words, [True] * 7, cfg, "t")
assert all(f["atSecond"] >= 0 and f["atSecond"] + f["seconds"] <= 2.2 for f in short.values()), short
print("pixel bounds OK")
