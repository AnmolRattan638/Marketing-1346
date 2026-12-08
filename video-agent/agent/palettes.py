"""The ten colour palettes (six colours each, dark to light) the reels are painted with. One palette per reel, rotating, never the same twice in a row.

Every one of the six colours has a job, so none is left out:
  c0 background top and the ink on buttons   c1 background bottom (c0 -> c1)  c2 card edge and the shade of cards   c3 second accent (gradients, glow)
  c4 the accent (headings, icons, buttons)   c5 text and the "hot" highlight   (muted text is c4 eased toward c5, a card is the background lifted toward c2)
"""
from __future__ import annotations

from datetime import date

PALETTES = (
    ("Midnight Emerald", ("#071D16", "#0E3B2E", "#174D38", "#2E7D5B", "#5EBE97", "#D6F7E8")),
    ("Sunset Coral", ("#351016", "#A52E36", "#E25454", "#FF806A", "#FFB29D", "#FFE5DE")),
    ("Arctic Ice", ("#0B2A3D", "#104E6F", "#1E7EA0", "#4DB6D6", "#A9E4F7", "#E6F8FF")),
    ("Royal Sapphire", ("#091747", "#0D2C8E", "#1746A2", "#3B82F6", "#7DB2FF", "#E6F0FF")),
    ("Champagne Gold", ("#2E1A05", "#5C3311", "#A66B2E", "#D1A450", "#F2D7A4", "#FFF5E1")),
    ("Dusty Rose", ("#381A27", "#6E2D40", "#98546D", "#C27C92", "#E7A9BA", "#F7E4E9")),
    ("Deep Ocean", ("#062C30", "#0B6B6E", "#0FA3A8", "#2ED4C7", "#82ECE4", "#D9FAF6")),
    ("Neon Lime", ("#0B1405", "#1F3D0D", "#4A7C0E", "#8FD728", "#C7F45B", "#EAFED6")),
    ("Amethyst", ("#24103D", "#4B1E7A", "#7038A5", "#A56DE2", "#D6B6F5", "#F3E8FF")),
    ("Burnt Copper", ("#3B1F0E", "#6A2E14", "#A14E22", "#D2693C", "#E8A067", "#FCE9D8")),
)


def _mix(a: str, b: str, k: float) -> str:
    x, y = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(f"{round(int(x[i:i + 2], 16) * (1 - k) + int(y[i:i + 2], 16) * k):02X}" for i in (0, 2, 4))


def _rgba(h: str, a: float) -> str:
    h = h.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def _lum(h: str) -> float:
    h = h.lstrip("#")
    ch = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    ch = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def theme(colors: tuple[str, ...]) -> dict:
    """The six colours as the reel's theme (the keys template/src/graphics/theme.ts reads)."""
    c0, c1, c2, c3, c4, c5 = colors
    bot = _mix(c0, c1, 0.55)                       # the poster look: a dark base that glows toward the second shade, never a bright slab behind the words
    return {"bgTop": c0, "bgBottom": bot, "card": _mix(bot, c2, 0.3), "cardEdge": c2, "ink": c0, "text": c5, "muted": _mix(c4, c5, 0.3),
            "accent": c4, "accent2": c3, "hot": c5, "ok": c4, "glow": _rgba(c4, 0.45), "glowSoft": _rgba(c4, 0.14)}


def pick(cfg: dict, n: int) -> tuple[str, dict]:
    """(name, theme): rotates by day + run number so back-to-back reels differ; `looks.palette` forces one by name."""
    names = [p[0] for p in PALETTES]
    forced = ((cfg.get("looks") or {}).get("palette"))
    idx = names.index(forced) if forced in names else (date.today().toordinal() * 3 + n) % len(PALETTES)
    return PALETTES[idx][0], theme(PALETTES[idx][1])
