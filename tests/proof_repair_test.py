import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from datetime import date
from src import proof_facts as pf
from src.agents import scriptwriter as sw

today = date(2026, 11, 29)
beats = [{"beat": b, "line": "x", "facts": []} for b in ("pain", "poke", "fix", "payoff", "cta")]
bad = pf.required(beats, today)
assert len(bad) == 1 and bad[0].startswith("poke: proof: no real proof is cited") and "p1:" in bad[0], bad
per, glob = sw.by_beat(bad, beats)
assert list(per) == ["poke"] and not glob, (per, glob)          # targeted repair, not a whole new draft
assert sw.is_soft(bad[0])
beats[1]["facts"] = ["p1"]
assert pf.required(beats, today) == []
beats[3]["facts"] = ["p2"]
bad = pf.required(beats, today)
per, glob = sw.by_beat(bad, beats)
assert list(per) == ["payoff"] and not glob
beats[3]["facts"] = []
beats[0]["facts"] = ["p1"]; beats[1]["facts"] = []
per, glob = sw.by_beat(pf.required(beats, today), beats)
assert list(per) == ["pain"] and not glob
print("proof repair ok")

# the picture: a proof the planner put on a stat/numeral scene must still be drawn (it used to be dropped, leaving "1 AI Reply" and no screenshot)
import tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "video-agent"))
from agent import graphics, proof as vproof, common
vproof.WORK = common.WORK = pathlib.Path(tempfile.mkdtemp())
for layout in ("numeral", "punch", "title"):
    sc = {"graphic": {"layout": layout, "heading": "1 AI Reply", "mock": {"type": "proof", "items": ["chatbot"]}}}
    r = graphics.resolve_graphic(sc, [], 6.0)
    assert r and r["layout"] == "step" and r["mock"] and r["mock"]["type"] == "proof", (layout, r)
print("proof picture ok")

# placement: the code puts the proof on the beat that cites it, whatever the planner drew; the before/after and demo scenes keep away from it
from agent import effects_rule, scenarios


def reel(cited_mock_on=None):
    sc = [{"beat": b, "graphic": {"layout": "title", "heading": b.upper()}} for b in ("pain", "poke", "rehook", "fix", "payoff", "recap", "cta")]
    sc[1]["graphic"].update({"layout": "step", "mock": {"type": "browser", "items": ["x"]}})        # what the planner drew on the poke scene
    if cited_mock_on:
        sc[cited_mock_on]["graphic"]["mock"] = {"type": "proof", "items": ["gym"]}                  # a stray second proof
    return sc


sc = reel(cited_mock_on=5)
note = effects_rule.place_proof(sc, "poke", "cafe")
assert "poke" in note and sc[1]["graphic"]["mock"] == {"type": "proof", "title": "", "items": ["cafe"]} and sc[1]["graphic"]["layout"] == "step"
assert sc[5]["graphic"]["mock"] is None and sum(effects_rule.is_proof(s) for s in sc) == 1
voiced = [(f"s{i}", s, 3.0, None, []) for i, s in enumerate(sc)]
assert scenarios.target_index(voiced) == 4                       # payoff keeps the before/after
sc = reel()
effects_rule.place_proof(sc, "payoff", "chatbot")
voiced = [(f"s{i}", s, 3.0, None, []) for i, s in enumerate(sc)]
assert effects_rule.is_proof(sc[4]) and scenarios.target_index(voiced) == 5          # the proof owns the payoff, so the before/after moves to the recap
assert scenarios.demo_target(voiced, 5) in (3, 1)
sc = reel()
effects_rule.place_proof(sc, "cta", "cafe")                       # a cited beat that cannot hold it (hook/cta): poke/payoff instead
assert effects_rule.is_proof(sc[1]) or effects_rule.is_proof(sc[4])
print("proof placement ok")
