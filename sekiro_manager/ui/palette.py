"""Sumi-e palette for the Ashina look.

Every colour used by the UI lives here so the art direction is one file, not a
scavenger hunt across delegates and stylesheets. The reference is a Japanese
ink-wash print: aged washi paper, warm sumi ink, one vermilion accent and a
muted brass/gold for rules and selection glows.

Naming is by *role* (``INK``, ``VERMILION``), not by shade, so the palette can be
retuned without touching call sites.
"""

from __future__ import annotations

from PyQt5.QtGui import QColor

# --- Paper -------------------------------------------------------------------------
# Warm aged washi parchment calibrated to the reference print.
PAPER = QColor("#EBD5BD")
PAPER_LIGHT = QColor("#F2E2CE")
PAPER_DEEP = QColor("#DEC3A3")
PAPER_SHADE = QColor("#C7A680")
PAPER_EDGE = QColor("#9F8363")

# Wash used behind cards and translucent controls.
PANEL_WASH = QColor(244, 232, 214, 185)
PANEL_WASH_SOFT = QColor(242, 226, 206, 130)
PANEL_BORDER = QColor("#A28B6D")
PANEL_BORDER_SOFT = QColor(162, 139, 109, 130)

# --- Ink ---------------------------------------------------------------------------
INK = QColor("#1B1512")
INK_STRONG = QColor("#110D0B")
INK_SOFT = QColor("#3B2E24")
INK_MUTED = QColor("#655444")
INK_FAINT = QColor("#8E7B67")
INK_GHOST = QColor(27, 21, 18, 42)

# --- Vermilion ---------------------------------------------------------------------
# The single accent. Used for brush title marks, primary action slab, active tab,
# selected save card, and the circular "胜" victory seal.
VERMILION = QColor("#9B2514")
VERMILION_DEEP = QColor("#821E10")
VERMILION_DARK = QColor("#59130B")
VERMILION_BRIGHT = QColor("#B32F1A")
VERMILION_PALE = QColor(155, 37, 20, 34)

# --- Brass / gold ------------------------------------------------------------------
BRASS = QColor("#C49A4A")
BRASS_LIGHT = QColor("#E3C47D")
GOLD_GLOW = QColor("#D8AE58")
BRASS_PALE = QColor(196, 154, 74, 95)

# --- Header lacquer (near-black bar at the top) -------------------------------------
LACQUER = QColor("#121110")
LACQUER_SOFT = QColor("#1E1B18")
LACQUER_INK = QColor("#F1E4CD")
LACQUER_MUTED = QColor("#A69B8D")

# --- Semantic ----------------------------------------------------------------------
SUCCESS = QColor("#4E6146")
WARNING = QColor("#8A5A22")
DANGER = QColor("#9B2514")

# Silhouette wash for locked or missing entries.
SILHOUETTE = QColor("#675D51")
SILHOUETTE_FILL = QColor("#A89B89")
SILHOUETTE_LOCKED = QColor("#8A7E6E")

# --- Per-region ink tint ------------------------------------------------------------
# Muted and close in value, while keeping all 10 regions visually distinct.
REGION_INK: dict[str, QColor] = {
    "苇名城 城邑": QColor("#6B5F4C"),
    "平田宅邸": QColor("#7A5A44"),
    "苇名城 主城": QColor("#6E6047"),
    "苇名城 贮水城区": QColor("#55655C"),
    "金刚山 仙峰寺": QColor("#736443"),
    "坠落之谷": QColor("#556349"),
    "地牢 / 弃牢": QColor("#655A66"),
    "苇名之底": QColor("#4F645F"),
    "源之宫": QColor("#7A555C"),
    "稀世强者连战": QColor("#8A3A2C"),
}

REGION_INK_FALLBACK = QColor("#6B5D4C")


def region_ink(region: str) -> QColor:
    """Ink tint for a region name, tolerant of suffix differences."""
    if not region:
        return QColor(REGION_INK_FALLBACK)
    if region in REGION_INK:
        return QColor(REGION_INK[region])
    for name, color in REGION_INK.items():
        if name and (name in region or region in name):
            return QColor(color)
    return QColor(REGION_INK_FALLBACK)
