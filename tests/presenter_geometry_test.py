"""Caption lanes vs his head (video-agent/template/src/graphics/presenterGeometry.ts), run through node: the lane is ONE value per cut, it never overlaps the face band at any frame, and a placed style
either clears his face or is swapped for the base caption. (An independent review found the first version gliding captions across his face between lanes.)"""
import json, os, subprocess
T = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "video-agent", "template")
JS = r'''
const ts = require("typescript"), fs = require("fs");
const src = fs.readFileSync("src/graphics/presenterGeometry.ts", "utf8");
const m = { exports: {} };
new Function("module", "exports", ts.transpileModule(src, { compilerOptions: { module: "commonjs" } }).outputText)(m, m.exports);
const g = m.exports, out = [];
const cut = (zoom, frame, push) => ({ f: 100, n: 100, zoom, frame, alpha: true, push });
for (const z of [1.0, 1.06, 1.07, 1.12, 1.14, 1.25, 1.5]) for (const frame of ["full", "compact"]) for (const push of [undefined, 1.0]) {
  const c = cut(z, frame, push), lane = g.laneAt([c], 100, 0.66, 0.6);
  const centres = new Set(), bad = [];
  for (let f = 100; f < 200; f++) {
    const l = g.laneAt([c], f, 0.66, 0.6); centres.add(l.centre);
    const sc = g.alphaScale(c, f - 100, 0.66, 0.6), top = g.hoodTop(sc), chin = g.chinY(sc), y = l.centre;
    if (y > top - 60 && y < chin + 120) bad.push([f, Math.round(y), Math.round(top), Math.round(chin)]);     // a caption line (about +-60 high) on the face
  }
  out.push({ z, frame, push: push ?? "def", lanes: centres.size, bad: bad.length, first: bad[0] || null });
}
const styles = {};
for (const [name, t, h] of [["glass",600,170],["giant",420,270],["explode",700,250],["orbit",860,320],["goldcta",1180,220],["wallink",400,220]]) {
  for (const z of [1.0, 1.25, 1.5]) {
    const c = cut(z, "full"), lane = g.laneAt([c], 120, 0.66, 0.6), d = g.placedDrop(t, h, lane);
    if (d === null) continue;                                     // swapped for the base caption
    const top = t + d, bottom = top + h;
    styles[`${name}@${z}`] = !(bottom > lane.faceTop && top < lane.faceBottom);   // clear of the face band
  }
}
const hook = g.hoodTop(g.alphaScale(cut(1.12, "full", 1.0), 100, 0.66, 0.6));
console.log(JSON.stringify({ out, styles, hook, none: g.laneAt([], 5, 0.66, 0.6) }));
'''
r = subprocess.run(["node", "-e", JS], cwd=T, capture_output=True, text=True, timeout=120)
assert r.returncode == 0, r.stderr[-800:]
d = json.loads(r.stdout.strip().splitlines()[-1])
assert all(x["lanes"] == 1 for x in d["out"]), [x for x in d["out"] if x["lanes"] != 1]          # one lane per cut: no glide, no flip-flop
assert all(x["bad"] == 0 for x in d["out"]), [x for x in d["out"] if x["bad"]][:3]                   # no caption on his face at any frame
assert d["styles"] and all(d["styles"].values()), d["styles"]                                         # every placed style clears the face or is swapped
assert d["hook"] >= 670, d["hook"]                                                                    # the opening (no push) keeps its head where it was: below the headline
assert d["none"] is None
print("presenter geometry ok")
