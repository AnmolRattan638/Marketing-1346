"""Groq keys from several organizations (limits are per organization). Set any of: GROQ_API_KEY, GROQ_API_KEY_2, GROQ_API_KEY_3 ... or GROQ_API_KEYS (comma list).
Every call starts from a different key (random start) so the load spreads; a 429 moves on to the next key at once."""
try:
    import fcntl
except ImportError:       # Windows: no file lock
    fcntl = None
import hashlib
import json
import os
import random
import re
import tempfile
import time


def keys() -> list[str]:
    found = [os.environ.get("GROQ_API_KEY", "")]
    found += [os.environ.get(f"GROQ_API_KEY_{i}", "") for i in range(2, 10)]
    found += os.environ.get("GROQ_API_KEYS", "").split(",")
    out = list(dict.fromkeys(k.strip() for k in found if k and k.strip()))
    return out


def rotated() -> list[str]:
    ks = keys()
    if len(ks) > 1:
        i = random.randrange(len(ks))
        ks = ks[i:] + ks[:i]
    return ks


_STATE: dict = {}       # (key, model) -> {"until", "last"}: Groq limits are per organization AND per model
_DAY = re.compile(r"per day|\bRPD\b|\bTPD\b|\bASD\b|per hour|\bASH\b", re.I)
PACE = 6.2              # the free tier allows 10 requests a minute per key and model



# ---- the rate state is shared by every process of the job (this one and the video agent): a small json file under a lock, keys stored only as a hash ----
def _store():
    return os.getenv("GROQ_STATE_FILE") or os.path.join(tempfile.gettempdir(), f"groq_rate_state_{time.strftime('%Y%m%d', time.gmtime())}.json")


def _sig(key, model):
    return hashlib.sha1(str(key).encode()).hexdigest()[:12] + "|" + model


class _Lock:
    def __enter__(self):
        self.f = None
        try:
            self.f = open(_store() + ".lock", "a")
            if fcntl:
                fcntl.flock(self.f, fcntl.LOCK_EX)
        except Exception:
            pass
        return self

    def __exit__(self, *a):
        try:
            if self.f:
                if fcntl:
                    fcntl.flock(self.f, fcntl.LOCK_UN)
                self.f.close()
        except Exception:
            pass


def _read():
    try:
        with open(_store()) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _write(d):
    try:
        tmp = _store() + f".{os.getpid()}"
        with open(tmp, "w") as f:
            json.dump(d, f)
        os.replace(tmp, _store())
    except Exception:
        pass


def _merge(table, key, model, disk):
    st, e = table.setdefault((key, model), {}), disk.get(_sig(key, model))
    if isinstance(e, dict):
        for f in ("until", "last"):
            try:
                v = float(e.get(f) or 0)
            except (TypeError, ValueError):
                continue                      # a foreign or hand-edited file never crashes a call
            if v > st.get(f, 0) and v < time.time() + 7 * 86400 and v == v:      # finite and sane: a huge or NaN value in a foreign file never reaches time.sleep
                st[f] = v
    return st


def cool(key: str, model: str, message: str = "") -> None:
    """A 429: a daily limit rests this key for this model for the rest of the run, a per-minute one for about a minute. Shared with the other processes."""
    until = time.time() + (6 * 3600 if _DAY.search(str(message)) else 65)
    with _Lock():
        disk = _read()
        st = _merge(_STATE, key, model, disk)
        st["until"] = max(st.get("until", 0), until)
        disk[_sig(key, model)] = {"until": st["until"], "last": st.get("last", 0)}
        _write(disk)


def pick(model: str) -> list[str]:
    """Keys for this model, least recently used first, skipping resting ones. All resting: a short rest (up to ~70 s) is waited out and only the keys that really woke are used;
    a daily one returns [] (nothing is wasted)."""
    ks = keys()
    with _Lock():
        disk = _read()
        for k in ks:
            _merge(_STATE, k, model, disk)           # what the other processes learned
    until = lambda k: _STATE.get((k, model), {}).get("until", 0)
    ready = [k for k in ks if until(k) <= time.time()]
    if ks and not ready:
        wake = min(until(k) for k in ks)
        if wake - time.time() > 70:
            return []
        time.sleep(max(0, wake - time.time()) + 0.5)
        ready = [k for k in ks if until(k) <= time.time()]
    return sorted(ready, key=lambda k: _STATE.get((k, model), {}).get("last", 0))


def pace(key: str, model: str) -> None:
    """Reserve the next slot for this key and model (10 requests a minute) across ALL processes, then wait for it."""
    with _Lock():
        disk = _read()
        st = _merge(_STATE, key, model, disk)
        slot = max(time.time(), st.get("last", 0) + PACE)
        st["last"] = slot
        disk[_sig(key, model)] = {"until": st.get("until", 0), "last": slot}
        _write(disk)
    wait = slot - time.time()
    if wait > 0:
        time.sleep(wait)
