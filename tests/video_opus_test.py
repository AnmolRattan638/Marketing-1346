"""Offline test: Opus scenes use only the script's words, never invent a figure, never touch proofs/devices, time themselves to the scene."""
import json, pathlib, sys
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
assert spec["props"]["stagger"] == O.STEP_PER
# timing: the motion's key moments are warped onto the spoken times of the items (gp.times.items), whatever the scene length
def at(w, mf):                                                                           # scene second at which the motion reaches frame mf
    return next(sf for sf, m in w if m == mf) / 30
g2 = gp(heading="Teen kaam", items=["Pehla", "Doosra", "Teesra"]); g2["times"]["items"] = [1.2, 2.9, 4.1]
w = O.spec_for("steps", g2, 8.0)["warp"]
assert [at(w, O.STEP_T0 + O.STEP_PER * i) for i in range(3)] == [1.2, 2.9, 4.1]
g2["times"]["items"] = [2.0, 5.0, 7.0]; w = O.spec_for("steps", g2, 12.0)["warp"]
assert [at(w, O.STEP_T0 + O.STEP_PER * i) for i in range(3)] == [2.0, 5.0, 7.0]
gm = gp(heading="Sach kya hai", items=["Claim", "Correction"]); gm["times"]["items"] = [1.5, 4.0]
w = O.spec_for("myth", gm, 7.0)["warp"]; assert at(w, O.MYTH_FLIP) == 4.0 and at(w, O.MYTH_SETTLED) == 1.5 and 1.5 < at(w, O.MYTH_STAMP) < 4.0
gc = gp(heading="Seedhi booking", items=["Direct", "Date", "Room"], chips=["Book"]); gc["times"]["items"] = [1.2, 3.0, 4.6]
w = O.spec_for("calendar", gc, 7.0)["warp"]; assert (at(w, O.CAL_DAY), at(w, O.CAL_SLOT), at(w, O.CAL_CONFIRM)) == (1.2, 3.0, 4.6)
for w in (O.spec_for("calendar", gc, 7.0)["warp"], O.spec_for("myth", gm, 7.0)["warp"]):  # scene frames and motion frames both strictly increase
    assert all(b[0] > a[0] and b[1] > a[1] for a, b in zip(w, w[1:])) and w[0][0] >= 3
# an item spoken too late for its moment to finish: not an Opus scene
gl = gp(heading="Teen kaam", items=["Pehla", "Doosra", "Teesra"]); gl["times"]["items"] = [5.0, 5.8, 6.6]
assert O.spec_for("steps", gl, 7.0) is None or O.spec_for("steps", gl, 7.0)["warp"][-1][0] / 30 <= 6.5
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

# EXAMPLE scenes: spoken hypothetical figures become a funnel, only when the scene is flagged illustrative
import random as _r
ge = gp(heading="Maan lo 100 guests", items=["100 search", "30 click", "8 enquiry", "2 booking"], kicker="Ek hotel ka din"); ge["times"]["items"] = [1.4, 2.6, 3.8, 5.0]
assert O.stages_of(["100 search", "30 click", "8 enquiry", "2 booking"])[3] == {"label": "booking", "value": 2}
assert O.stages_of(["100 search", "300 click", "8 enquiry"]) is None and O.stages_of(["100 search", "30 click"]) is None and O.stages_of(["search", "click", "book"]) is None
assert O.choose(ge, "", 7.5, _r.Random(1)) != "funnel"                                    # figures on a scene that is not an EXAMPLE are never drawn as a funnel
ge["illustrative"] = True
assert O.choose(ge, "", 7.5, _r.Random(1)) == "funnel"
sp = O.spec_for("funnel", ge, 7.5)
assert [s["value"] for s in sp["props"]["stages"]] == [100, 30, 8, 2] and sp["id"] == "funnel-conversion"
assert [next(sf for sf, m in sp["warp"] if m == O.FUN_T0 + O.FUN_PER * i) / 30 for i in range(4)] == [1.4, 2.6, 3.8, 5.0]
ge2 = dict(ge); ge2["illustrative"] = False
assert O.spec_for("funnel", ge2, 7.5) is None
print("video_opus funnel OK")
