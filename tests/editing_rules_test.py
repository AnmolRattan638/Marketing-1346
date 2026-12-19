import os; os.environ["REEL_STYLE"] = "current"      # these tests are about the current rules (the old-style test is in classic_test.py)
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "video-agent"))
from agent import cadence, clips, looks

# cadence: no gap longer than MAX_GAP, pulses land on word ends
words = [{"end": float(x)} for x in range(1, 9)]
ev = sorted([0.0, *cadence.fill([], 9.0, words), 9.0])
assert all(b - a <= cadence.MAX_GAP + 0.01 for a, b in zip(ev, ev[1:])), ev
assert all(t in {w["end"] for w in words} for t in cadence.fill([], 9.0, words))
assert cadence.fill([], 2.0, None) == [] and cadence.fill([1.0, 3.0, 5.0], 6.0, None) == []

# cuts fall on word ends, are at least 0.8 s apart, never inside a word
cp = clips.cut_points([{"end": 1.0}, {"end": 2.1}, {"end": 3.0}], 120, 30, 3)
assert cp == [0, 30, 90, 120], cp
assert clips.cut_points(None, 90, 30, 3) == [0, 30, 60, 90]
assert clips.cut_points([{"end": 1.0}], 90, 30, 1) == [0, 90]

# transitions: settle only on scene 1, punchy beats arrive with motion, never the same twice in a row
look = {"transitions": "mixed"}
prev, seen = None, []
for i, b in enumerate(["pain", "poke", "fix", "payoff", "rehook", "recap", "cta"]):
    t = looks.pick_transition({"beat": b, "transition": "settle"}, i, look, {}, prev)
    assert (t == "settle") == (i == 0) and t != prev, (i, t)
    if b in ("poke", "rehook", "cta"):
        assert t in looks.PUNCHY, (b, t)
    prev = t
assert looks.pick_transition({"transition": "iris", "beat": "fix"}, 3, look, {}, "zoom") == "iris"
print("editing rules ok")

# the compulsory trio: a real proof, an exploding caption, a word behind his head
from agent import avatar, effects_rule as er, proof

sc = [{"beat": b, "narration": "x " * 6} for b in ("pain", "poke", "fix", "payoff", "cta")]
assert er.ensure_proof(sc, None) is None and not er.proof_indices(sc)
note = er.ensure_proof(sc, "hotel")
assert note and er.proof_indices(sc) == {3}, note       # the payoff scene (nearest the 60% mark) becomes the proof
assert er.ensure_proof(sc, "hotel") is None             # one is enough
assert er.explode_slot(["pain", "poke", "rehook", "cta"], [True] * 4) == 2
assert er.explode_slot(["pain", "poke", "fix", "cta"], [True] * 4, {1}) == 2 and er.explode_slot(["a", "b"], [True] * 2) is None
caps = er.caption_plan([True, True, True, True], "pill", "s", er.explode_slot(["pain", "poke", "fix", "cta"], [True] * 4))
assert caps.count("explode") == 1 and caps[1] == "explode", caps
cuts = [{"f": 0, "n": 100, "frame": "full", "alpha": True}]
w = avatar.behind_word("Most customers search before they call", cuts, 100)
assert w and w["text"] == "SEARCH", w      # short and punchy: 4-8 letters
assert avatar.behind_word("Hello there", [{"f": 0, "n": 100, "frame": "none", "alpha": True}], 100) is None
assert avatar.behind_word("Hello there", [{"f": 0, "n": 100, "frame": "full"}], 100) is None
assert proof.pick("x") is None or isinstance(proof.pick("x"), str)
print("trio ok")

# no empty screens, months spoken in full, hook variants
from agent import graphics, speech_text

g = graphics.repair_graphic({"narration": "Maine cafe ko WhatsApp message kiya", "graphic": {"layout": "step", "mock": {"type": "proof", "items": ["cafe"]}}})
assert g["layout"] == "step" and g["mock"]["type"] == "proof" and g["heading"], g
g = graphics.repair_graphic({"narration": "Customers phone par website dekhte hain", "graphic": {"layout": "nope"}})
assert g["layout"] == "title" and g["heading"] == "CUSTOMERS WEBSITE DEKHTE", g
assert graphics.resolve_graphic({"graphic": g}, [], 4.0) is not None
assert "November" in speech_text.clean("23 Nov tak reply nahi aaya") and "October" in speech_text.clean("21 Oct ko")
assert set(graphics.HOOK_VARIANTS) == {"phone", "slam", "zig"}
print("repairs ok")

# the proof card lands with the heading, not seconds into an empty screen
_w = [{"text": t, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, t in enumerate("Maine cafe ko WhatsApp message kiya tak reply nahi aaya kyun".split())]
_g = graphics.resolve_graphic({"narration": "x", "graphic": {"layout": "step", "heading": "CAFE", "mock": {"type": "proof", "items": ["cafe"]}}}, _w, 6.0)
assert _g and _g["mock"]["type"] == "proof" and _g["times"]["mock"] <= 1.0, _g and _g["times"]
print("proof early ok")

# experiment arms rotate, can be forced, and never fail a reel
import json, os, tempfile
from agent import experiment as ex

tmp = pathlib.Path(tempfile.mkdtemp()); st = tmp / "experiments.json"
os.environ.pop("REEL_HOOK_ARM", None)
seen = []
for k in range(8):
    arm = ex.pick_arm({}, st); seen.append(arm)
    ex.record(tmp, {"arm": arm}, st)
assert seen[:4] == seen[4:] and set(seen) == set(ex.ARMS), seen
assert ex.pick_arm({"experiment": {"arm": "zig"}}, st) == "zig"
os.environ["REEL_HOOK_ARM"] = "proof"; assert ex.pick_arm({}, st) == "proof"; del os.environ["REEL_HOOK_ARM"]
assert json.loads((tmp / "experiment.json").read_text())["arm"] == seen[-1] and len(json.loads(st.read_text())) == 8
ex.record(pathlib.Path("/nonexistent/x"), {"arm": "x"}, pathlib.Path("/nonexistent/x/s.json"))      # an unwritable folder is ignored

# the proof opening: real screenshot when a proof exists, else the phone; the presenter is hidden on that scene
g = graphics.resolve_graphic({"narration": "x", "graphic": {"layout": "hook", "hook_variant": "proof", "hook_proof": "cafe"}}, _w, 3.0)
assert g["hook"]["variant"] == "proof" and g["hook"]["proof"]["src"].endswith("cafe.jpg"), g["hook"]
g = graphics.resolve_graphic({"narration": "x", "graphic": {"layout": "hook", "hook_variant": "proof", "hook_proof": "nope"}}, _w, 3.0)
assert g["hook"]["variant"] in graphics.HOOK_VARIANTS and "proof" not in g["hook"]
g = graphics.resolve_graphic({"narration": "x", "graphic": {"layout": "hook", "hook_variant": "slam"}}, _w, 3.0)
assert g["hook"]["variant"] == "slam"
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.agents import scriptwriter as _sw          # the short budget
assert _sw.TOTAL_WORDS == (80, 118)          # 30-45 s, the length the viral reels share
print("experiment ok")

# English hook and CTA, short COMPLETE sentences everywhere
_sw.TOTAL_WORDS = (45, 68)      # these short fixtures only test the language rules
ok = [{"beat": "pain", "line": "Listen if you own a cafe. Your WhatsApp is losing customers."},
      {"beat": "poke", "line": "Customer ne raat 11 baje message kiya. Aapne subah reply diya. Tab tak woh chala gaya."},
      {"beat": "cta", "line": "Want this for your cafe? Comment BOT. I will send you a short checklist."}]
assert _sw.language_problems(ok) == [], _sw.language_problems(ok)
hi = [{"beat": "pain", "line": "Cafe ka WhatsApp raat 11 baje baja, reply subah tak nahi aaya aur customer chala gaya kyunki kisi ne usse jawab nahi diya aur woh seedha dusri jagah chala gaya"}] + ok[1:2] + [{"beat": "cta", "line": "Comment BOT likho aur main checklist bhejunga"}]
pr = _sw.language_problems(hi)
assert any(p.startswith("pain: language:") for p in pr) and any(p.startswith("pain: sentences:") for p in pr) and any(p.startswith("cta: language:") for p in pr), pr
assert all(_sw.is_soft(p) for p in pr)
long_body = ok[:1] + [{"beat": "poke", "line": "Customer ne raat ko message kiya aur aapne subah reply diya isliye woh dusre business ke paas chala gaya kyunki usse jawab nahi mila."}]
assert any(p.startswith("poke: sentences:") for p in _sw.language_problems(long_body))
assert not _sw.language_problems(ok[:1] + [{"beat": "poke", "line": "Body can be Hinglish ya English, but short."}])
assert "carousel" in _sw.TEASE and not _sw.HINGLISH.search(_sw.TEASE)
print("language ok")
