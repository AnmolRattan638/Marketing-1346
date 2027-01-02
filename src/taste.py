"""Anmol's own taste for the reel writer: the rules and the lines in config/taste.md, as one prompt block. A missing or empty file adds nothing."""
from __future__ import annotations

from . import config

PATH = config.ROOT / "config" / "taste.md"
LIMIT = 1200          # the script prompt is already large: some free models reject an oversized request


def block() -> str:
    text = PATH.read_text(encoding="utf-8") if PATH.exists() else ""
    lines = [x.strip() for x in text.splitlines() if x.strip().startswith("- ")]
    if not lines:
        return ""
    return "\nTHE OWNER'S TASTE (his own calls; follow them unless a rule above about facts or promises says otherwise):\n" + "\n".join(lines)[:LIMIT] + "\n"
