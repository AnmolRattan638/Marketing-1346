"""Offline: the fixed 5-day reel plan (config/reel_plan.json, src/reel_plan.py) and its hook-up in the Daily draft and Second reel runs."""
import copy, json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); import _all_channels; assert _all_channels.ALL_ON  # these tests are about the mechanics with every channel on
from src import reel_plan as R
from src.agents import scriptwriter

days = json.loads((ROOT / "config" / "reel_plan.json").read_text(encoding="utf-8"))["days"]
winners = {k: days.pop(k) for k in ["2026-12-25", "2026-12-28", "2026-12-29"]}           # one reel a day, built like the 1.4k-view reel
for day, (e,) in winners.items():
    m = e["master_script"]
    assert R.problems(e) == [] and R.get(day, 1)["id"] == e["id"] and R.get(day, 2) is None, (day, R.problems(e))
    assert m["hook"] == m["beats"][0]["line"] and m["cta"] == m["beats"][-1]["line"] and m["opening"] == "slam"
    assert 60 <= sum(len(b["line"].split()) for b in m["beats"]) <= 118, day
assert list(days) == ["2026-12-12", "2026-12-13", "2026-12-14", "2026-12-15", "2026-12-16"], list(days)
ids = []
for day, reels in days.items():
    assert len(reels) == 2, day
    for slot, e in enumerate(reels, 1):
        assert R.problems(e) == [], (day, slot, R.problems(e))
        assert R.get(day, slot)["id"] == e["id"]
        ids.append(e["id"])
        m = e["master_script"]
        assert m["hook"] == m["beats"][0]["line"] and m["cta"] == m["beats"][-1]["line"]
        assert m["marketing"]["keyword"] in m["cta"], (e["id"], "the CTA must say its keyword")
        words = sum(len(b["line"].split()) for b in m["beats"])
        assert 60 <= words <= 110, (e["id"], words)
        for b in m["beats"]:
            if b.get("example"):
                assert scriptwriter.example_ok(b), (e["id"], b["beat"], "an example beat needs the hypothetical cue")
            elif b["beat"] != "cta":
                assert not any(ch.isdigit() for ch in b["line"]), (e["id"], b["beat"], "figures only in flagged example beats")
assert len(set(ids)) == 10, ids                                            # ten different scripts
assert len({days[d][0]["hook_type"] for d in days}) >= 4                    # slot 1 rotates through the hook types
for t in {days[d][s]["hook_type"] for d in days for s in (0, 1)}:           # each type once in each slot, so the test is not confounded with posting order
    assert sum(days[d][0]["hook_type"] == t for d in days) == 1 and sum(days[d][1]["hook_type"] == t for d in days) == 1, t
for d in days:
    assert days[d][0]["hook_type"] != days[d][1]["hook_type"], d            # the two reels of a day use different hooks

# safe fallbacks: no entry for the date, no such slot, or a script the voice would mispronounce -> None (the pipeline then writes its own)
assert R.get("2026-12-17", 1) is None and R.get("2026-12-12", 3) is None and R.get("2026-12-12", 0) is None
real = R._load
bad = copy.deepcopy(real())
bad["2026-12-12"][0]["master_script"]["beats"][1]["line"] = "Check your SERP and 2BHK now"
R._load = lambda: bad
assert R.get("2026-12-12", 1) is None and R.get("2026-12-12", 2)["id"] == "B1"
R._load = real

# hook-up: reel 1 hands the plan's script to the video and the pipeline's own script can never overwrite it; reel 2 saves and starts the plan's script
import os
os.environ.pop("GITHUB_ACTIONS", None)
from src import run_daily
src2 = (ROOT / "src" / "run_reel2.py").read_text(encoding="utf-8")
assert "reel_plan.get(today, 2)" in src2
src1 = (ROOT / "src" / "run_daily.py").read_text(encoding="utf-8")
assert "reel_plan.get(today, 1)" in src1 and "FIXED_REEL" in src1
e = days["2026-12-12"][0]
run_daily.FIXED_REEL[:] = [e]
os.environ.update(GITHUB_ACTIONS="true", GITHUB_TOKEN="x")
assert run_daily.hand_off_to_video({"beats": [{"beat": "pain"}]}, {"id": "website"}) is False      # the pipeline's own script is refused
run_daily.FIXED_REEL.clear()
print("reel plan test OK")
