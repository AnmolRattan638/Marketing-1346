"""Sarvam keys from several accounts (credits and rate limits are per account). Set any of: SARVAM_API_KEY, SARVAM_API_KEY_2 ... _9, or SARVAM_API_KEYS (comma list).
A run starts from a random key (the load and the credits are spread); when that key is refused (no credit, 401/402/403) or stays rate limited (429), the run moves to the next
key at once and does not try the dead one again."""
import os
import random

_DEAD: set[str] = set()
_START: list[int] = []


def keys() -> list[str]:
    found = [os.environ.get("SARVAM_API_KEY", "")]
    found += [os.environ.get(f"SARVAM_API_KEY_{i}", "") for i in range(2, 10)]
    found += os.environ.get("SARVAM_API_KEYS", "").split(",")
    return list(dict.fromkeys(k.strip() for k in found if k and k.strip()))


def live() -> list[str]:
    """Keys not yet refused in this run, starting from this run's random key."""
    ks = keys()
    if not ks:
        return []
    if not _START:
        _START.append(random.randrange(len(ks)))
    i = _START[0] % len(ks)
    return [k for k in ks[i:] + ks[:i] if k not in _DEAD]


def mark_dead(key: str) -> None:
    _DEAD.add(key)
