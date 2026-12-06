"""Groq keys from several organizations (limits are per organization). Set any of: GROQ_API_KEY, GROQ_API_KEY_2, GROQ_API_KEY_3 ... or GROQ_API_KEYS (comma list).
Every call starts from a different key (random start) so the load spreads; a 429 moves on to the next key at once."""
import os
import random
import re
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
_DAY = re.compile(r"per day|\bRPD\b|\bTPD\b|\bASD\b", re.I)
PACE = 6.2              # the free tier allows 10 requests a minute per key and model


def cool(key: str, model: str, message: str = "") -> None:
    """A 429: a daily limit rests this key for this model for the rest of the run, a per-minute one for about a minute."""
    _STATE.setdefault((key, model), {})["until"] = time.time() + (6 * 3600 if _DAY.search(str(message)) else 65)


def pick(model: str) -> list[str]:
    """Keys for this model, least recently used first, skipping resting ones. All resting: a short rest (up to ~70 s) is waited out and only the keys that really woke are used;
    a daily one returns [] (nothing is wasted)."""
    ks = keys()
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
    st = _STATE.setdefault((key, model), {})
    wait = PACE - (time.time() - st.get("last", 0))
    if wait > 0:
        time.sleep(wait)
    st["last"] = time.time()
