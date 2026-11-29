import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.agents import scriptwriter as sw

assert sw.is_soft("poke: script is 76 words, the reel must stay under 68 (about 20-25 seconds); tighten")
assert sw.is_soft("pain: line has 19 words (want 5-14; explain it in full spoken sentences)")
assert sw.is_soft("proof: no real proof is cited; cite exactly one of p1, p2 in the poke or payoff beat")
assert not sw.is_soft("poke: script is 140 words, the reel must stay under 68 (about 20-25 seconds)")
assert not sw.is_soft("pain: line has 40 words (want 5-14; explain it")
assert not sw.is_soft("cta: must ask for the keyword")
print("soft length ok")
