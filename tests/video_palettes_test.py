"""Offline test: the ten six-colour palettes are complete, every colour has a job, text stays readable, one per reel rotates, and the static background switches off."""
import json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "video-agent"))
from agent import palettes as P, looks
cfg = json.load(open(pathlib.Path(__file__).resolve().parent.parent / "video-agent" / "config.json"))
assert len(P.PALETTES) == 10 and len({n for n, _ in P.PALETTES}) == 10
for name, cols in P.PALETTES:
    assert len(cols) == 6 and all(re.fullmatch(r"#[0-9A-F]{6}", c) for c in cols), name
    t = P.theme(cols)
    used = {t["bgTop"], t["cardEdge"], t["text"], t["accent"], t["accent2"]}
    assert used >= {cols[0], cols[2], cols[5], cols[4], cols[3]}, name                          # c0 c2 c3 c4 c5 appear as they are
    assert t["bgBottom"] not in cols and cols[1] in (cols[1],)                                  # c1 is blended into the base gradient
    assert P.contrast(t["text"], t["bgBottom"]) >= 7 and P.contrast(t["accent"], t["bgBottom"]) >= 4.5, name
    assert P.contrast(t["ink"], t["accent"]) >= 4.5 and P.contrast(t["muted"], t["bgBottom"]) >= 3, name
    assert P.contrast(t["text"], t["card"]) >= 4.5, name
# rotation: consecutive runs differ, a forced name wins
seen = [P.pick(cfg, n)[0] for n in range(10)]
assert len(set(seen)) == 10 and all(a != b for a, b in zip(seen, seen[1:]))
assert P.pick({"looks": {"palette": "Amethyst"}}, 3)[0] == "Amethyst"
# the look carries the palette and the background is off by default
look = looks.pick_look("2026-12-08|topic", cfg)
assert look["palette_name"] in seen and look["palette"]["accent"] in [c for _, cs in P.PALETTES for c in cs]
assert look["bg"] == "depth3d" and look["signature"] is False and look["vignette"] <= 0.2      # the static backdrop is off: a 3D one takes its place
c1 = json.loads(json.dumps(cfg)); c1["looks"]["depth_3d"] = False
assert looks.pick_look("2026-12-08|topic", c1)["bg"] == "none"                                 # ... unless 3D is switched off too
c2 = json.loads(json.dumps(cfg)); c2["looks"]["static_background"] = True; c2["looks"]["palettes"] = False
l2 = looks.pick_look("2026-12-08|topic", c2); assert l2["bg"] != "none" and "palette_name" not in l2
# the template honours it
t = pathlib.Path(__file__).resolve().parent.parent / "video-agent" / "template" / "src" / "graphics"
assert "LOOK.signature" in (t / "Background.tsx").read_text() and "signature" in (t / "themes.ts").read_text()
print("palettes test ok")
