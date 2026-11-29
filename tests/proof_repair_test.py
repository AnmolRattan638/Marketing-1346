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
