"""Offline tests for the old-style reel test (video-agent/agent/classic.py): it is on for 5 reels, then reverts by itself."""
import json, os, pathlib, sys, tempfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "video-agent"))
os.environ.pop("REEL_STYLE", None); os.environ.pop("REEL_HOOK_ARM", None)
from agent import classic, clips, experiment, looks, effects_rule, avatar

tmp = pathlib.Path(tempfile.mkdtemp()); state = tmp / "experiments.json"
cfg = {"classic_test": {"enabled": True, "reels": 5}}
assert classic.active(cfg, state) and classic.done(state) == 0
# counting: only entries marked classic count, and the 5th one switches it off
for k in range(5):
    assert classic.active(cfg, state), k
    state.write_text(json.dumps((json.loads(state.read_text()) if state.exists() else []) + [{"arm": "phone", "style": "classic"}]))
assert classic.done(state) == 5 and not classic.active(cfg, state)
assert not classic.active({}, state) and not classic.active({"classic_test": {"enabled": False}}, tmp / "none.json")
os.environ["REEL_STYLE"] = "classic"; assert classic.active({}, state)
os.environ["REEL_STYLE"] = "current"; assert not classic.active(cfg, tmp / "none.json")
os.environ.pop("REEL_STYLE")

# the real config has the test on, and the experiment arm is an old opening (never proof) while it runs
real = json.loads((ROOT / "video-agent" / "config.json").read_text())
assert real["classic_test"] == {"enabled": False, "reels": 5}      # switched off 25 Dec: scripts now follow the winning reel
arms = []
for k in range(4):
    a = experiment.pick_arm(cfg, tmp / "fresh.json")
    arms.append(a)
    (tmp / "fresh.json").write_text(json.dumps([{"arm": a, "style": "classic"}] * (k + 1)))
assert set(arms) == {"phone", "slam"}, arms

# the entry says which style it was
out = tmp / "run"; out.mkdir()
experiment.record(out, {"topic": "t", "arm": "phone"}, tmp / "rec.json")
assert json.loads((out / "experiment.json").read_text())["style"] in ("classic", "current")

# old transitions: the planner's own, no PUNCHY/SOFT matching
look = {"transitions": "mixed"}
os.environ["REEL_STYLE"] = "classic"
assert looks.pick_transition({"transition": "settle", "beat": "pain"}, 2, look, {}, "zoom") == "settle"
assert avatar.behind_word("Cafe owners lose customers", [{"alpha": True, "frame": "full", "f": 0}], 90) is None
assert effects_rule.caption_plan([False] * 6, "pill", "x", explode_at=2) == effects_rule.caption_plan([False] * 6, "pill", "x", explode_at=None)
# the old zoom steps are kept next to the current ones
assert clips.ALPHA_ZOOMS_CLASSIC == (1.0, 1.05, 1.1) and clips.ALPHA_ZOOMS == (1.0, 1.07, 1.14)
os.environ["REEL_STYLE"] = "current"
assert looks.pick_transition({"transition": "settle", "beat": "pain"}, 2, look, {}, "zoom") != "settle"

# the script side loads the same switch
from src.agents import scriptwriter
os.environ["REEL_STYLE"] = "classic"
assert scriptwriter.classic_test() and scriptwriter.pick_style([]).get("id") != "counted-list"
assert not [p for p in scriptwriter.language_problems([{"beat": "pain", "line": "Kya aapka cafe raat ko message miss karta hai?"}])]
assert scriptwriter.language_problems([{"beat": "cta", "line": "Comment WEBSITE aur main aapko bhejunga"}])
os.environ["REEL_STYLE"] = "current"
assert not scriptwriter.classic_test() and scriptwriter.pick_style([]).get("id") == "counted-list"
assert scriptwriter.language_problems([{"beat": "pain", "line": "Kya aapka cafe raat ko message miss karta hai?"}])
print("classic_test ok")
