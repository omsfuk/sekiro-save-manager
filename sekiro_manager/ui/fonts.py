"""Type scale for the Ashina look.

Registers the bundled ``MaShanZheng-Regular.ttf`` brush-calligraphy face for
titles, tabs, action slabs, big progress numerals, and hanko seals, paired with
a crisp serif/humanist sans for small metadata and UI controls.

Resolution is lazy because ``QFontDatabase`` is only reliable after a
``QApplication`` exists -- and pure-logic tests import ``theme`` without ever
creating a ``QApplication``.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional, Tuple

from PyQt5.QtGui import QFont, QFontDatabase
from PyQt5.QtWidgets import QApplication

# Calligraphy brush face: bundled Ma Shan Zheng first, then system KaiTi fallbacks.
_CALLIGRAPHY_CANDIDATES: Tuple[str, ...] = (
    "Ma Shan Zheng",
    "STKaiti",
    "KaiTi",
    "Noto Serif SC Black",
    "Noto Serif SC",
    "Microsoft YaHei UI",
)

# Display: heavy serif fallback when Ma Shan Zheng isn't appropriate (e.g. tables).
_DISPLAY_CANDIDATES: Tuple[str, ...] = (
    "Noto Serif SC Black",
    "Source Han Serif SC Heavy",
    "Songti SC Black",
    "STZhongsong",
    "Noto Serif SC",
    "Source Han Serif SC",
    "Songti SC",
    "SimSun",
    "Microsoft YaHei UI",
)

# UI text: humanist sans, legible at 11-13px.
_BODY_CANDIDATES: Tuple[str, ...] = (
    "Microsoft YaHei UI",
    "Noto Sans SC",
    "Source Han Sans SC",
    "PingFang SC",
    "Segoe UI",
)

_resolved_calligraphy: Optional[str] = None
_resolved_display: Optional[str] = None
_resolved_body: Optional[str] = None
_bundled_loaded: bool = False
_bundled_calligraphy_family: Optional[str] = None


def _qt_ready() -> bool:
    """True once a QGuiApplication exists."""
    return QApplication.instance() is not None


def _fonts_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "sekiro_manager" / "ui" / "assets" / "fonts"
        if bundled.exists():
            return bundled
    return Path(__file__).resolve().parent / "assets" / "fonts"


def _ensure_bundled_fonts() -> None:
    """Load bundled TTF fonts into Qt's font database once a QApplication exists."""
    global _bundled_loaded, _bundled_calligraphy_family
    if _bundled_loaded or not _qt_ready():
        return
    _bundled_loaded = True
    ttf = _fonts_dir() / "MaShanZheng-Regular.ttf"
    if not ttf.exists():
        return
    try:
        font_id = QFontDatabase.addApplicationFont(str(ttf))
        if font_id >= 0:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                _bundled_calligraphy_family = families[0]
    except Exception:
        pass


def _first_available(candidates: Tuple[str, ...]) -> Optional[str]:
    """First installed family, or None when the font database is unavailable."""
    if not _qt_ready():
        return None
    _ensure_bundled_fonts()
    try:
        installed = set(QFontDatabase().families())
    except Exception:
        return None
    for name in candidates:
        if name in installed:
            return name
    return None


def calligraphy_family() -> str:
    global _resolved_calligraphy
    if _resolved_calligraphy is None:
        _ensure_bundled_fonts()
        if _bundled_calligraphy_family:
            _resolved_calligraphy = _bundled_calligraphy_family
            return _resolved_calligraphy
        resolved = _first_available(_CALLIGRAPHY_CANDIDATES)
        if resolved is None:
            return _CALLIGRAPHY_CANDIDATES[0]
        _resolved_calligraphy = resolved
    return _resolved_calligraphy


def display_family() -> str:
    global _resolved_display
    if _resolved_display is None:
        resolved = _first_available(_DISPLAY_CANDIDATES)
        if resolved is None:
            return _DISPLAY_CANDIDATES[0]
        _resolved_display = resolved
    return _resolved_display


def body_family() -> str:
    global _resolved_body
    if _resolved_body is None:
        resolved = _first_available(_BODY_CANDIDATES)
        if resolved is None:
            return _BODY_CANDIDATES[0]
        _resolved_body = resolved
    return _resolved_body


def calligraphy_font(pixel_size: int, italic: bool = False, bold: bool = False) -> QFont:
    """Brush-calligraphy face used for titles, brand, tabs, seals, and hero numerals."""
    font = QFont(calligraphy_family())
    font.setPixelSize(max(8, int(pixel_size)))
    font.setItalic(italic)
    if bold:
        font.setBold(True)
    font.setLetterSpacing(QFont.AbsoluteSpacing, max(0.4, pixel_size * 0.025))
    return font


def display_font(pixel_size: int, weight: QFont.Weight = QFont.Black) -> QFont:
    """Heavy display face used for headings and card titles."""
    font = QFont(calligraphy_family())
    font.setPixelSize(max(8, int(pixel_size)))
    font.setWeight(weight)
    font.setBold(True)
    font.setLetterSpacing(QFont.AbsoluteSpacing, max(0.5, pixel_size * 0.03))
    return font


def heading_font(pixel_size: int) -> QFont:
    """Section headings: crisp calligraphy/serif face."""
    font = QFont(calligraphy_family())
    font.setPixelSize(max(8, int(pixel_size)))
    font.setWeight(QFont.DemiBold)
    font.setBold(True)
    font.setLetterSpacing(QFont.AbsoluteSpacing, max(0.4, pixel_size * 0.02))
    return font


def body_font(pixel_size: int, bold: bool = False) -> QFont:
    """UI text: labels, chips, metadata lines, table cells."""
    font = QFont(body_family())
    font.setPixelSize(max(8, int(pixel_size)))
    font.setWeight(QFont.DemiBold if bold else QFont.Normal)
    font.setBold(bold)
    return font


def reset_cache() -> None:
    """Drop memoised family names (used by tests that swap font databases)."""
    global _resolved_calligraphy, _resolved_display, _resolved_body, _bundled_loaded, _bundled_calligraphy_family
    _resolved_calligraphy = None
    _resolved_display = None
    _resolved_body = None
    _bundled_loaded = False
    _bundled_calligraphy_family = None


def families_in_use() -> Tuple[str, str]:
    """Expose the resolved families for diagnostics and tests."""
    return calligraphy_family(), body_family()
