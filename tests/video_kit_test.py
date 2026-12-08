"""Offline test: element-kit scenes pick a recipe from the script's own graphic, use only its words, time every element on its spoken word, never touch proofs/devices."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "video-agent"))
from agent import kit as K, clips
cfg = json.load(open(pathlib.Path(__file__).resolve().parent.parent / "video-agent" / "config.json"))
assert cfg["kit"]["enabled"] and "kit" in clips.FULL

def gp(layout="title", heading="Teen cheezein", items=(), heading2="", chips=(), mock=None):
    return {"layout": layout, "heading": heading, "heading2": heading2, "kicker": "", "chips": list(chips), "mock": mock, "items": list(items),
            "times": {"heading": 0.3, "mock": 0, "items": [1.0, 1.8, 2.6, 3.4], "chips": 3.8}, "sfx": []}
def run(g, n=1, seed="x"):
    voiced = [(f"s{i}", {"narration": ""}, 5.0, None, []) for i in range(n)]
    gr = {f"s{i}": (g if n == 1 else g[i]) for i in range(n)}
    return K.apply(gr, voiced, cfg, seed), gr

# recipes follow the script
d, g = run(gp(heading="850+ leads found")); assert d[0]["recipe"] == "counter" and g["s0"]["kit"]["value"] == 850 and g["s0"]["kit"]["suffix"] == "+"
d, g = run(gp(heading="Seedhi booking", items=["Deluxe room", "Dates", "Pay now"])); assert d[0]["recipe"] == "slots" and g["s0"]["kit"]["confirm"]
d, g = run(gp(heading="Enquiry", heading2="Booking")); assert d[0]["recipe"] == "toggle" and g["s0"]["kit"]["off"] == "Enquiry" and g["s0"]["kit"]["on"] == "Booking"
d, g = run(gp(heading="Teen kaam", items=["Pehla", "Doosra", "Teesra"])); assert d[0]["recipe"] in ("journey", "stack")
d, g = run(gp(heading="Mera hotel")); assert d[0]["recipe"] == "focus"
d, g = run(gp(heading="Guest kahan gaya", items=["Mera hotel", "Competitor"])); assert d[0]["recipe"] == "rivals" and g["s0"]["kit"]["items"] == ["Mera hotel", "Competitor"]
d, g = run(gp(heading="Guest ne search kiya", items=["best hotel near me", "Rooms nahi dikhe", "Booking gayi"])); assert d[0]["recipe"] == "guest" and len(g["s0"]["kit"]["items"]) == 3
assert K.spec_for("guest", gp(items=["only", "two"]), 5.0) is None
# a counter without a number in the script is never made up
assert K.spec_for("counter", gp(heading="No figure here"), 5.0) is None
# only the script's words
d, g = run(gp(heading="Teen kaam", items=["Pehla", "Doosra", "Teesra"], chips=["Ready"]))
txt = json.dumps(g["s0"]["kit"]); assert "Acme" not in txt and "$" not in txt
k = g["s0"]["kit"]; assert g["s0"]["layout"] == "kit" and g["s0"]["items"] == [] and g["s0"]["mock"] is None
assert all(b > a for a, b in zip(k["times"]["items"], k["times"]["items"][1:])) and k["times"]["items"][-1] <= 5.0 - 0.8
assert g["s0"]["sfx"][0]["type"] == "pop" and all(c["atSecond"] < 4.9 for c in g["s0"]["sfx"])
# real proofs, device mock-ups, punch and hook scenes are left alone; short scenes too
for bad in (gp(mock={"type": "proof", "items": ["x"]}, layout="step", items=["a"]), gp(mock={"type": "chat", "items": ["a", "b"]}, layout="step"), gp(layout="punch"), gp(layout="hook")):
    d, g = run(bad); assert not d, bad
assert not K.apply({"s0": gp()}, [("s0", {}, 2.0, None, [])], cfg, "x")
# at most max_per_video, recipes do not repeat back to back for list scenes
lst = [gp(heading=f"Kaam {i}", items=["Ek", "Do", "Teen"]) for i in range(6)]
d, g = run(lst, n=6); assert len(d) == 4, d
rs = [x["recipe"] for x in d]; assert all(a != b for a, b in zip(rs, rs[1:])), rs
# off switch
c2 = dict(cfg, kit={"enabled": False}); assert not K.apply({"s0": gp()}, [("s0", {}, 5.0, None, [])], c2, "x")
# the component is wired
root = pathlib.Path(__file__).resolve().parent.parent / "video-agent" / "template" / "src"
assert 'layout === "kit"' in (root / "sequences" / "GraphicScene.tsx").read_text()
import re
src = (root / "elements" / "kit.tsx").read_text() + (root / "elements" / "KitScene.tsx").read_text()
assert not re.search(r"#[0-9a-fA-F]{3,6}\b", src), "off-brand hex in the element kit"
print("kit test ok")
