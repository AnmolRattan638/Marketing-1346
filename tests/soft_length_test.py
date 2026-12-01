import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.agents import scriptwriter as sw

assert sw.is_soft("poke: script is 76 words, the reel must stay under 68 (about 20-25 seconds); tighten")
assert sw.is_soft("pain: line has 19 words (want 5-14; explain it in full spoken sentences)")
assert sw.is_soft("proof: no real proof is cited; cite exactly one of p1, p2 in the poke or payoff beat")
assert not sw.is_soft("poke: script is 200 words, the reel must stay under 118 (about 30-45 seconds)")
assert not sw.is_soft("pain: line has 40 words (want 5-14; explain it")
assert not sw.is_soft("cta: must ask for the keyword")
print("soft length ok")

# counted list: 30-45 s budget, statement hook, rehook names the count (both soft: repaired in rounds, never lose the reel)
st = sw.BY_ID["counted-list"]
assert sw.TOTAL_WORDS == (80, 118) and st["beats"] == ["pain", "poke", "rehook", "fix", "payoff", "recap", "cta"]
mk = lambda hook, rh: {"beats": [{"beat": b, "line": l, "facts": []} for b, l in zip(st["beats"], [hook, "x", rh, "x", "x", "x", "x"])]}
bad = sw.problems(mk("Kya aapke hotel par booking button hai?", "Teen cheezein hain, teesri sabse zaroori."), {"facts": []}, st)
assert any(p.startswith("sentences: the hook must be a statement") for p in bad) and not any(p.startswith("loops:") for p in bad)
bad = sw.problems(mk("A hotel with only an enquiry form can lose guests while you sleep.", "Ek aur baat hai jo log miss karte hain."), {"facts": []}, st)
assert any(p.startswith("loops: the rehook must name the count") for p in bad) and not any("hook must be a statement" in p for p in bad)
assert all(sw.is_soft(p) for p in bad if p.startswith(("loops:", "sentences:")))
print("counted list ok")
