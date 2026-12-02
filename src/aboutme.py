"""What we build and why choose us, for the REEL writer: the points in config/about_me.json -> reel_why_us, as one prompt block.
The LinkedIn writer reads the same file, so both stay on one set of facts."""
import json

from . import config

PATH = config.ROOT / "config" / "about_me.json"


def points(service_id: str) -> list[str]:
    try:
        d = json.loads(PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    return [str(x) for x in ((d.get("reel_why_us") or {}).get(str(service_id or "")) or []) if str(x).strip()]


def block(service_id: str) -> str:
    pts = points(service_id)
    if not pts:
        return ""
    return ("WHAT WE BUILD AND WHY CHOOSE US (real; use one of these as the substance of the fix or payoff when it fits the topic; say how things WORK, never a promised result, a price, a client name or a guarantee):\n"
            + "\n".join(f"  - {p}" for p in pts) + "\n")
