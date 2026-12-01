import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "video-agent"))
from agent import manifest, proof, sarvam

# "barbaad" must reach the voice as बर्बाद (it was read as "baarbaad"), in any case and with punctuation
for w in ("barbaad", "Barbaad", "barbad", "BARBAAD"):
    assert "बर्बाद" in sarvam.speakable(f"ghante {w}, karte hain"), w
assert "बर्बादी" in sarvam.speakable("barbadi hai")

# the opening orbit states only what the real screenshot shows
c = proof.orbit_chips("cafe")
assert c[0].startswith("✓✓") and "0 replies" in c and any(x.startswith("Sent ") for x in c), c
assert "AI replied in 1 min" in proof.orbit_chips("chatbot")
assert proof.orbit_chips("nope") == []
plan = {"title": "t", "scenes": [{"graphic": {"mock": {"type": "proof", "items": ["chatbot"]}}}, {}]}
assert "AI replied in 1 min" in manifest._orbit_chips(plan)          # the chips follow the proof the reel actually shows
assert manifest._orbit_chips({"title": "t", "scenes": [{}]})          # no proof scene: today's rotating proof
print("orbit + barbaad ok")
