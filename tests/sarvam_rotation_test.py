import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "video-agent"))
for k in [k for k in os.environ if k.startswith("SARVAM")]:
    del os.environ[k]
os.environ.update({"SARVAM_API_KEY": "k1", "SARVAM_API_KEY_3": "k3", "SARVAM_API_KEYS": "k4, k1"})
from agent import sarvam, sarvamkeys

assert sorted(sarvamkeys.keys()) == ["k1", "k3", "k4"]
assert sorted(sarvamkeys.live()) == ["k1", "k3", "k4"]

# a key out of credit (401) or rate limited (429) is retired and the next one serves; it is not tried again
used = []


def fake(key, text, model, speaker, params):
    used.append(key)
    if key != "k3":
        raise RuntimeError("Sarvam key refused (403)" if key == "k1" else "Sarvam rate limit (429)")
    return b"audio"


sarvam._request = fake
assert sarvam._request_any("x", "m", "s", (1, 0, 1)) == b"audio"
assert "k3" in used and sorted(sarvamkeys._DEAD) == sorted(k for k in used if k != "k3")
used.clear()
assert sarvam._request_any("x", "m", "s", (1, 0, 1)) == b"audio" and used == ["k3"]

# every key dead -> one clear error
sarvamkeys._DEAD.update({"k1", "k3", "k4"})
try:
    sarvam._request_any("x", "m", "s", (1, 0, 1))
    raise SystemExit("should fail")
except RuntimeError as e:
    assert "all Sarvam keys" in str(e)
print("sarvam rotation ok")
