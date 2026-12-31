import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src import reel_eyes as eyes, reel_scout as rs

t = eyes.times_for(20)
assert len(t) == 18 and t[:3] == [0.0, 0.8, 1.6] and t == sorted(t) and t[-1] < 20, t
assert eyes.changes("pts_time:1.0 pts_time:1.2 pts_time:3.0") == 2
assert eyes.speech({"segments": [{"text": "la la", "no_speech_prob": 0.9, "avg_logprob": -0.2},
                                 {"text": " hello there ", "no_speech_prob": 0.1, "avg_logprob": -0.3}]}) == "hello there"


def spent(video):
    raise RuntimeError("HTTP 429 quota")


see = rs.with_fallback(spent, lambda v: {"by": "second"})
assert see(b"v") == {"by": "second"} and see(b"v") == {"by": "second"}

if shutil.which("ffmpeg"):
    with tempfile.TemporaryDirectory() as d:
        clip = Path(d) / "c.mp4"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=540x960:d=8", "-f", "lavfi", "-i", "sine=d=8",
                        "-shortest", "-pix_fmt", "yuv420p", str(clip)], check=True)
        eyes.transcribe = lambda sound: "one two three four five six seven" if sound else ""
        eyes.look = lambda sheets, prompt: '{"hook_text": "x", "sheets": %d}' % len(sheets)
        out = eyes.watch(clip.read_bytes())
        assert out["sheets"] == 2 and out["voiceover"] is True and out["seconds"] == 8, out
print("reel eyes OK")
