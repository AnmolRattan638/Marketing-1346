"""Offline test: Opus scenes use only the script's words, never invent a figure, never touch proofs/devices, time themselves to the scene."""
import json, pathlib, random, sys
from datetime import date
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "video-agent"))
from agent import opus as O, clips
cfg = json.load(open(pathlib.Path(__file__).resolve().parent.parent / "video-agent" / "config.json"))
assert cfg["opus"]["enabled"] and "opus" in clips.FULL and O.CATALOG.exists()

def gp(layout="title", heading="Teen kaam", items=(), heading2="", chips=(), mock=None, kicker=""):
    return {"layout": layout, "heading": heading, "heading2": heading2, "kicker": kicker, "chips": list(chips), "mock": mock, "items": list(items),
            "times": {"heading": 0.3, "mock": 0, "items": [1.0, 1.8, 2.6, 3.4], "chips": 3.8}, "sfx": []}
def run(g, n=1, seed="x", sec=7.0, narration=""):
    voiced = [(f"s{i}", {"narration": narration}, sec, None, []) for i in range(n)]
    gr = {f"s{i}": (g if n == 1 else g[i]) for i in range(n)}
    return O.apply(gr, voiced, {**cfg, "opus": {**cfg["opus"], "max_per_video": 9}}, seed), gr

# recipes follow the script
d, g = run(gp(heading="Hotel ki sachai", items=["Website hai to booking aayegi", "Engine ke bina enquiry"])); assert d[0]["recipe"] == "myth"
p = g["s0"]["opus"]["props"]; assert g["s0"]["layout"] == "opus" and g["s0"]["opus"]["id"] == "myth-vs-fact" and p["myth"].startswith("Website") and p["factStamp"] == "SACH"
d, g = run(gp(heading="Seedhi booking", items=["Direct booking", "Date chuno", "Room pakka"], chips=["Book now"], kicker="Teen click"))
c = g["s0"]["opus"]; assert c["id"] == "appointment-booking-calendar" or c["id"] == "step-process-numbered"
for seed in range(40):                                                                   # the calendar is picked sometimes; when it is, nothing is invented
    d, g = run(gp(heading="Seedhi booking", items=["Direct booking", "Date chuno", "Room pakka"], chips=["Book now"]), seed=str(seed))
    if d and d[0]["recipe"] == "calendar":
        p = g["s0"]["opus"]["props"]; assert p["serviceTitle"] == "Direct booking" and p["confirmLabel"] == "Book now" and p["confirmedNote"] == ""
        assert date(p["year"], p["month"], p["selectedDay"]).weekday() < 5 and p["selectedDay"] not in O.UNAVAILABLE; break
else: raise AssertionError("calendar never chosen")
d, g = run(gp(heading="Teen kaam", items=["Pehla", "Doosra", "Teesra"]), seed="a", )
spec = O.spec_for("steps", gp(items=["Pehla", "Doosra", "Teesra"]), 7.0)
assert [s["title"] for s in spec["props"]["steps"]] == ["Pehla", "Doosra", "Teesra"] and all(s["text"] == "" for s in spec["props"]["steps"])
assert 14 <= spec["props"]["stagger"] <= 36
# a figure is the counter's job, one item is not enough, a short scene is skipped
assert not run(gp(heading="850+ leads", items=["a", "b", "c"]))[0]
assert O.spec_for("steps", gp(items=["only"]), 7.0) is None
assert not run(gp(items=["Pehla", "Doosra", "Teesra"]), sec=3.0)[0]
# colours come from the catalog so the renderer can paint them from the palette
assert "background" in O.spec_for("steps", gp(items=["a", "b"]), 7.0)["colorProps"]
# nothing from the motions' demo content leaks in
txt = json.dumps(O.spec_for("myth", gp(items=["Ek", "Do"]), 7.0)) + json.dumps(O.spec_for("steps", gp(items=["Ek", "Do"]), 7.0))
assert "brains" not in txt and "Sign up" not in txt and "VERIFIED" not in txt
# proofs, device mock-ups, hook scenes are left alone
for bad in (gp(mock={"type": "proof", "items": ["x"]}, layout="step", items=["a", "b", "c"]), gp(mock={"type": "chat", "items": ["a", "b"]}, layout="step"), gp(layout="punch", items=["a", "b"])):
    assert not run(bad)[0], bad
# max_per_video is respected
lst = [gp(heading=f"Kaam {i}", items=["Ek", "Do", "Teen"]) for i in range(8)]
voiced = [(f"s{i}", {}, 7.0, None, []) for i in range(8)]
assert len(O.apply({f"s{i}": lst[i] for i in range(8)}, voiced, cfg, "x")) <= cfg["opus"]["max_per_video"]
print("video_opus_test OK")
