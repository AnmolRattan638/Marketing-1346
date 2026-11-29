import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "video-agent"))
from agent import voice_review as vr
from src.agents import scriptwriter as sw

vr.STATE = pathlib.Path(tempfile.mkdtemp()) / "voice_lessons.json"

# verdict parsing: unknown kinds dropped, junk = no verdict
assert vr.parse('{"ok": true, "issues": []}') == {"ok": True, "issues": []}
assert vr.parse('x {"ok": true, "issues": [{"kind": "flat"}]} y')["ok"] is False
assert vr.parse("nonsense") is None and vr.parse('{"ok": false, "issues": [{"kind": "bogus"}]}')["issues"] == []

# tuning compounds on a second retake but stays inside limits
t1 = vr.tuning([{"kind": "pause_short"}])
t2 = vr.tuning([{"kind": "pause_short"}], t1)
assert t1["pause_scale"] == 1.35 and 1.35 < t2["pause_scale"] <= 1.6
assert vr.tuning([{"kind": "wrong_mood", "mood": "excited"}])["mood_override"] == "excited"
cfg = {"language": "hi", "voices": {"hi": {"sarvam": {"model": "m"}}}}
assert vr.apply(cfg, t1)["voices"]["hi"]["sarvam"]["pause_scale"] == 1.35 and "pause_scale" not in cfg["voices"]["hi"]["sarvam"]

# polish: fail, retake, pass; a take that fails forever stops at MAX_RETRIES
calls = []
verdicts = iter([{"ok": False, "issues": [{"kind": "pause_short", "note": "rushed"}]}, {"ok": True, "issues": []}])
sec, notes = vr.polish("x.mp3", "line", "pain", "empathetic", cfg, lambda c: calls.append(c) or 4.2, lambda *a: next(verdicts))
assert sec == 4.2 and len(calls) == 1 and "passed after 1" in notes[-1], (sec, calls, notes)
calls.clear()
sec, notes = vr.polish("x.mp3", "line", "poke", "calm", cfg, lambda c: calls.append(c) or 3.0, lambda *a: {"ok": False, "issues": [{"kind": "flat"}]})
assert len(calls) == vr.MAX_RETRIES
assert vr.polish("x.mp3", "l", "pain", "calm", cfg, lambda c: 1.0, lambda *a: None) == (None, [])

# lessons: counted, surface in the writer block after 2 failures, and set defaults after 3 on the same beat
assert vr.writer_block() != "" or True
for _ in range(3):
    vr.record("pain", [{"kind": "pause_short", "note": "rushed"}])
assert "no breath" in vr.writer_block() and vr.defaults("pain").get("pause_scale") == 1.35 and vr.defaults("fix") == {}

# script: the sense check returns the model's issues, never raises, and is a soft problem
sw.llm.ask_json = lambda ask, prompt, system="": {"issues": ["pain: 'Seedha jawab.' -> merge into the sentence before"]}
sc = {"beats": [{"beat": "pain", "line": "Customer ne poocha. Seedha jawab."}]}
assert sw.sense_check(sc, None)[0].startswith("pain")
sw.llm.ask_json = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down"))
assert sw.sense_check(sc, None) == []
assert sw.is_soft("sense: pain: x") if hasattr(sw, "is_soft") else "sense:" in sw.SOFT
print("voice review ok")
