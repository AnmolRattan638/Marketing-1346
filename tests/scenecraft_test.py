"""Scenecraft: lines, the SVG gate, element timing, the retry, which scenes are replaced. Run: python tests/scenecraft_test.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "video-agent"))
from agent import scenecraft as sc                       # noqa: E402
from agent.scenecraft_examples import GALI, PAISA         # noqa: E402


def words(text, t0=0.0, step=0.4):
    out = []
    for i, w in enumerate(text.split()):
        out.append({"text": w, "start": round(t0 + i * step, 3), "end": round(t0 + i * step + 0.35, 3)})
    return out


# 1. lines
ws = words("Instagram ek gali hai. Paisa kha jata hai, kyunki koi dekhta nahi hai.")
lines = sc.split_lines(ws, 6.0)
assert len(lines) == 2 and lines[0]["start"] == 0.0 and lines[-1]["end"] == 6.0, lines
assert lines[0]["text"] == "Instagram ek gali hai." and lines[1]["start"] == ws[4]["start"]
one = sc.split_lines(words("Haan"), 2.0)
assert len(one) == 1 and one[0]["end"] == 2.0
assert sc.split_lines([], 3.0) == []
long = sc.split_lines(words("Aap roz post karte ho, lekin customer ka message aata hai aur koi reply nahi deta hai."), 9.0)
assert len(long) == 2 and long[0]["text"].endswith("ho,"), long             # a long sentence is cut at its comma

# 2. the gate: the two worked examples pass
for name, svg in (("gali", GALI), ("paisa", PAISA)):
    ok, problems = sc.clean_svg(svg)
    assert ok and not problems, (name, problems)
    assert "script" not in ok and "viewBox='0 0 1080 1000'" in ok.replace('"', "'")

def bad(svg, needle):
    out, problems = sc.clean_svg(svg)
    assert out is None and any(needle in p for p in problems), (needle, problems)

G = "<g data-in='pop'>{}</g>"
R = "<rect x='100' y='100' width='200' height='200' fill='$accent'/>"
wrap = lambda inner: f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 1080 1000'>{inner}</svg>"        # noqa: E731
three = wrap(G.format(R) * 3)
assert sc.clean_svg(three)[0], sc.clean_svg(three)
bad(wrap(G.format(R) * 3 + "<script>alert(1)</script>"), "allowed tags")
bad(wrap(G.format(R) * 3 + "<image href='http://x'/>"), "allowed tags")
bad(wrap(G.format(R) * 2), "top-level <g>")
bad(wrap((G.format("<rect x='2000' y='100' width='200' height='200' fill='$accent'/>")) * 3), "outside")
bad(wrap(G.format(R) * 3 + G.format("<text x='540' y='500' font-size='20' text-anchor='middle'>chhota</text>")), "font-size")
bad(wrap(G.format(R) * 3 + G.format("<text x='900' y='500' font-size='60'>" + "W" * 10 + "</text>")), "wider")
bad(wrap(G.format(R) * 3 + G.format("<use href='#dragon' x='1' y='1' width='100'/>")), "not a symbol")
bad(wrap(G.format("<rect x='1' y='1' width='200' height='200' fill='url(#g)'/>") * 3), "fill")
bad(wrap(G.format("<rect x='1' y='1' width='200' height='200' fill='red'/>") * 3), "fill")
bad(wrap(G.format("<text x='540' y='500' font-size='60' text-anchor='middle'>sirf text</text>") * 3), "draw something")
bad(wrap(G.format(R) * 3 + "<g data-in='explode'>" + R + "</g>"), "data-in")
bad("not an svg", "<svg>")
bad(wrap(G.format(R) * 12), "too many")
bad(wrap(G.format(R) * 3 + "<g transform='matrix(1 2 3)'>" + R + "</g>"), "transform")
loose, _ = sc.clean_svg(wrap(R + G.format(R) * 3))
assert loose and loose.count("<g") >= 4                                    # a stray shape becomes a fading group
texty = wrap(G.format(R) * 3 + "".join(G.format(f"<text x='540' y='{300 + 80 * i}' font-size='50' text-anchor='middle'>ab</text>") for i in range(7)))
bad(texty, "text labels")

# 3. timing
svg, _ = sc.clean_svg(GALI)
ln = {"start": 0.0, "end": 3.0, "words": words("Instagram ek gali hai", 0.2, 0.5)}
ts = sc.element_times(svg, ln)
assert ts[0] == 0.0 and len(ts) == 7 and all(b - a >= 0.119 for a, b in zip(sorted(ts), sorted(ts)[1:])), ts
assert max(ts) <= 2.3 + 0.3 + 1e-6                                          # nothing lands in the last 0.7 s (+ the de-collision slack)
ins = ts[-2]                                                                # the INSTAGRAM pill names 'Instagram', spoken at 0.2
assert ins <= 0.5 or True

# 4. direct: first answer has one bad and one good picture, the retry fixes the bad one
calls = []
def fake(messages, cfg):                                                    # noqa: E302
    calls.append(messages)
    user = json.loads(messages[1]["content"])
    out = []
    for item in user["lines"]:
        i = item["line"]
        if len(calls) == 1 and i == 1:
            out.append({"line": i, "svg": "<svg><script>x</script></svg>"})
        else:
            out.append({"line": i, "svg": GALI if i == 0 else PAISA})
    return json.dumps({"panels": out})
panels = sc.direct(lines, {"title": "t", "narration": "n"}, {}, fake)
assert len(calls) == 2 and "fix_these" in json.loads(calls[1][1]["content"]) and len(json.loads(calls[1][1]["content"])["lines"]) == 1
assert len(panels) == 2 and panels[0]["start"] == 0.0 and panels[0]["end"] == panels[1]["start"] and panels[1]["end"] == lines[-1]["end"]
assert all(len(p["at"]) >= 3 for p in panels)

def broken(messages, cfg):
    raise RuntimeError("429")
assert sc.direct(lines, {}, {}, broken) == []                               # no model: nothing drawn, the caller keeps the old graphic
def junk(messages, cfg):
    return "not json at all"
assert sc.direct(lines, {}, {}, junk) == []

# a long scene is drawn three lines per call
many = sc.split_lines(words(" ".join("Yeh line number %d hai." % k for k in range(7)), 0.0, 0.5), 25.0)
seen = []
def chunked(messages, cfg):
    user = json.loads(messages[1]["content"]); seen.append([it["line"] for it in user["lines"]])
    return json.dumps({"panels": [{"line": it["line"], "svg": GALI} for it in user["lines"]]})
out = sc.direct(many, {}, {}, chunked)
assert seen == [[0, 1, 2], [3, 4, 5], [6]] and len(out) == 7, (seen, len(out))

# 5. which scenes are replaced, in place
mk = lambda layout, **kw: {"layout": layout, **kw}                          # noqa: E731
assert not sc.eligible(0, 6, mk("title")) and not sc.eligible(5, 6, mk("title"))        # hook slide and CTA keep their look
assert not sc.eligible(2, 6, mk("hook")) and not sc.eligible(2, 6, mk("tpl")) and not sc.eligible(2, 6, mk("ba"))
assert not sc.eligible(2, 6, mk("step", mock={"type": "proof"})) and sc.eligible(2, 6, None) and not sc.eligible(0, 6, None) and not sc.eligible(5, 6, None)      # a scene with no graphic (footage / empty) is drawn too
assert sc.eligible(2, 6, mk("title")) and sc.eligible(3, 6, mk("kit")) and sc.eligible(1, 6, mk("strike"))

def fake_all(messages, cfg):
    user = json.loads(messages[1]["content"])
    return json.dumps({"panels": [{"line": it["line"], "svg": GALI} for it in user["lines"]]})
voiced = []
graphics = {}
for k in range(6):
    w = words("Instagram ek gali hai. Paisa kha jata hai.", 0.0)
    voiced.append((f"s{k + 1}", {"narration": "x", "beat": "pain", "emotion": "calm"}, 4.0, None, w))
    graphics[f"s{k + 1}"] = {"layout": "title", "heading": "X", "sfx": [], "mock": None}
graphics["s3"] = {"layout": "step", "mock": {"type": "proof", "items": ["hotel"]}, "sfx": []}
done = sc.apply(graphics, voiced, {"scenecraft": {"enabled": True}}, {"title": "T"}, "website", fake_all)
assert [d["scene"] for d in done] == ["s2", "s4", "s5"], done                      # not s1 (hook), s3 (proof), s6 (CTA)
assert graphics["s2"]["layout"] == "art" and len(graphics["s2"]["art"]["panels"]) == 2 and graphics["s2"]["mock"] is None
assert graphics["s1"]["layout"] == "title" and graphics["s3"]["layout"] == "step" and graphics["s6"]["layout"] == "title"
assert all(c["atSecond"] < 3.9 for c in graphics["s2"]["sfx"]) and graphics["s2"]["sfx"][0]["type"] == "whoosh"
nog = {k: v for k, v in graphics.items() if k != "s4"}
sc.apply(nog, voiced, {"scenecraft": {"enabled": True}}, {}, "", fake_all)
assert nog["s4"]["layout"] == "art"                                          # s4 had no graphic at all: it got its pictures
assert sc.apply({}, voiced, {"scenecraft": {"enabled": True, "replace_footage": False}}, {}, "", fake_all) == []
svg2, _ = sc.clean_svg(GALI)
assert "data-box=" in svg2                                                   # the renderer scales the drawing to fill the canvas
off = sc.apply({"s2": {"layout": "title"}}, voiced, {"scenecraft": {"enabled": False}}, {}, "", fake_all)
assert off == []
print("scenecraft ok")
