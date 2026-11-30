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
