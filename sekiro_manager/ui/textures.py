"""Procedural and asset-backed sumi-e art: washi paper, brush strokes, seals, plates.

Everything painterly lives here so QSS stays minimal and clean. Expensive pixel
passes (washi paper scaling, duotone/watercolor plates, seals, brush slabs) are
memoised in module caches.
"""

from __future__ import annotations

import hashlib
import math
import random
import sys
from collections import OrderedDict
from pathlib import Path
from typing import Dict, Optional, Tuple, TypeVar

from PyQt5.QtCore import QPointF, QRect, QRectF, Qt
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    qRgb,
)

from sekiro_manager.ui import palette as P
from sekiro_manager.ui.fonts import calligraphy_family, calligraphy_font, display_family, display_font

# --- Caches ------------------------------------------------------------------------

_V = TypeVar("_V")

_PAPER_CACHE: "OrderedDict[Tuple[int, int, int], QPixmap]" = OrderedDict()
_WASHI_ART_CACHE: Optional[QPixmap] = None
_WASHI_SCALED_CACHE: "OrderedDict[Tuple[int, int], QPixmap]" = OrderedDict()
_DUOTONE_CACHE: "OrderedDict[Tuple[int, int, int], QImage]" = OrderedDict()
_PLATE_CACHE: "OrderedDict[Tuple[int, str], QImage]" = OrderedDict()
_STROKE_CACHE: "OrderedDict[Tuple[int, int, str, int], QPixmap]" = OrderedDict()
_MAPLE_CACHE: "OrderedDict[Tuple[int, int, int], QPixmap]" = OrderedDict()
_SEAL_CACHE: "OrderedDict[Tuple[str, str, str, int], QPixmap]" = OrderedDict()
_SUMI_CACHE: "OrderedDict[Tuple[str, str, str, int], QPixmap]" = OrderedDict()


def _lru_get(cache: "OrderedDict[object, _V]", key: object) -> Optional[_V]:
    val = cache.get(key)
    if val is not None:
        cache.move_to_end(key)
    return val


def _lru_put(cache: "OrderedDict[object, _V]", key: object, value: _V, maxsize: int) -> None:
    cache[key] = value
    cache.move_to_end(key)
    while len(cache) > maxsize:
        cache.popitem(last=False)


def _assets_art_dir() -> Path:
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "sekiro_manager" / "ui" / "assets" / "art"
        if bundled.exists():
            return bundled
    return Path(__file__).resolve().parent / "assets" / "art"


def _seed_for(text: str) -> int:
    """Stable seed so the same name always produces the same brushwork."""
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big")


def _is_heavy_face() -> bool:
    fam = calligraphy_family()
    return "Ma Shan Zheng" in fam or any(tag in display_family() for tag in ("Black", "Heavy", "Ultra", "Bold"))


# --- Display text ------------------------------------------------------------------


def paint_display_text(
    painter: QPainter,
    rect: QRectF,
    text: str,
    pixel_size: int,
    color: QColor,
    align: int = int(Qt.AlignLeft | Qt.AlignVCenter),
    faux_bold: Optional[bool] = None,
    ink_bold: Optional[bool] = None,
) -> float:
    """Draw calligraphy display text with optional heavy-ink weight boost."""
    if "Ma Shan Zheng" in calligraphy_family():
        text = text.replace("·", "•").replace("・", "•")
    font = calligraphy_font(pixel_size)
    painter.save()
    painter.setFont(font)
    painter.setPen(color)
    if ink_bold is None:
        ink_bold = pixel_size >= 24
    if faux_bold is None:
        faux_bold = not _is_heavy_face()
    if ink_bold:
        dx = max(0.55, pixel_size * 0.017)
        dy = max(0.45, pixel_size * 0.013)
        painter.drawText(rect.translated(dx, 0), align, text)
        painter.drawText(rect.translated(0, dy), align, text)
        painter.drawText(rect.translated(dx * 0.75, dy * 0.8), align, text)
    elif faux_bold and pixel_size >= 16:
        offset = max(0.4, pixel_size * 0.018)
        painter.drawText(rect.translated(offset, 0), align, text)
        painter.drawText(rect.translated(0, offset * 0.6), align, text)
    painter.drawText(rect, align, text)
    width = QFontMetricsF(font).horizontalAdvance(text)
    painter.restore()
    return width


# --- Paper & frame -----------------------------------------------------------------


def _load_washi_art() -> Optional[QPixmap]:
    global _WASHI_ART_CACHE
    if _WASHI_ART_CACHE is None:
        path = _assets_art_dir() / "washi_paper.png"
        if path.exists():
            pm = QPixmap(str(path))
            if not pm.isNull():
                _WASHI_ART_CACHE = pm
    return _WASHI_ART_CACHE


def paper_texture(size: int = 512, tone: int = 0) -> QPixmap:
    """Fallback procedural washi tile when the artwork asset is unavailable."""
    key = (size, tone, 0)
    cached = _lru_get(_PAPER_CACHE, key)
    if cached is not None:
        return cached

    pm = QPixmap(size, size)
    base = QColor(P.PAPER)
    if tone:
        base = QColor(P.PAPER_DEEP) if tone < 0 else QColor(P.PAPER_LIGHT)
    pm.fill(base)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    rng = random.Random(0x5EED + tone)

    def wrapped_line(x1: float, y1: float, x2: float, y2: float, pen: QPen) -> None:
        painter.setPen(pen)
        painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        for dx in (-size, 0, size):
            for dy in (-size, 0, size):
                if dx == 0 and dy == 0:
                    continue
                if -8 < x1 + dx < size + 8 and -8 < y1 + dy < size + 8:
                    painter.drawLine(QPointF(x1 + dx, y1 + dy), QPointF(x2 + dx, y2 + dy))

    for _ in range(2400):
        x = rng.uniform(0, size)
        y = rng.uniform(0, size)
        alpha = rng.randrange(7, 22)
        color = QColor(96, 78, 52, alpha) if rng.random() < 0.76 else QColor(255, 250, 234, alpha)
        length = rng.choice((0.6, 1.2, 1.8, 2.6))
        wrapped_line(x, y, x + length, y + rng.choice((-0.6, 0.0, 0.6)), QPen(color, rng.choice((0.45, 0.6, 0.85))))

    for _ in range(140):
        x = rng.uniform(0, size)
        y = rng.uniform(0, size)
        wrapped_line(x, y, x + rng.randrange(6, 26), y + rng.randrange(-2, 3), QPen(QColor(120, 98, 68, 15), 0.7))

    painter.end()
    _lru_put(_PAPER_CACHE, key, pm, 8)
    return pm


def paint_paper(painter: QPainter, rect: QRect, tone: int = 0) -> None:
    """Fill ``rect`` with aged Japanese washi parchment and warm edge vignette."""
    if rect.width() <= 0 or rect.height() <= 0:
        return
    washi = _load_washi_art()
    if washi is not None and not washi.isNull():
        key = (rect.width(), rect.height())
        scaled = _lru_get(_WASHI_SCALED_CACHE, key)
        if scaled is None:
            expanded = washi.scaled(rect.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            sx = max(0, (expanded.width() - rect.width()) // 2)
            sy = max(0, (expanded.height() - rect.height()) // 2)
            scaled = expanded.copy(sx, sy, rect.width(), rect.height())
            _lru_put(_WASHI_SCALED_CACHE, key, scaled, 8)
        painter.drawPixmap(rect.topLeft(), scaled)
    else:
        painter.drawTiledPixmap(rect, paper_texture(512, tone))

    # Warm antique vignette around the edges to frame the page.
    vignette = QRadialGradient(
        rect.center().x(), rect.center().y() * 0.94, max(rect.width(), rect.height()) * 0.78
    )
    vignette.setColorAt(0.0, QColor(255, 248, 232, 14))
    vignette.setColorAt(0.68, QColor(92, 68, 42, 10))
    vignette.setColorAt(1.0, QColor(62, 42, 24, 52))
    painter.fillRect(rect, QBrush(vignette))


def draw_ink_frame(painter: QPainter, rect: QRect) -> None:
    """Hand-inked outer perimeter frame hugging the parchment sheet."""
    painter.save()
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor(24, 18, 14, 210), 2.0))
    painter.drawRect(rect.adjusted(1, 1, -1, -1))
    painter.setPen(QPen(QColor(68, 48, 30, 85), 1.0))
    painter.drawRect(rect.adjusted(3, 3, -3, -3))
    painter.restore()


def draw_lacquer_bottom_edge(painter: QPainter, rect: QRect) -> None:
    """Organic rough hand-brushed ink edge under the lacquer title bar."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    rng = random.Random(42)
    w = rect.width()
    y_base = rect.bottom() - 5
    path = QPainterPath()
    path.moveTo(0, y_base - 4)
    steps = max(72, w // 9)
    for i in range(steps + 1):
        x = w * i / steps
        wave = math.sin(i * 0.35) * 1.1 + rng.uniform(-1.8, 3.2)
        path.lineTo(x, y_base + wave)
    path.lineTo(w, y_base - 6)
    path.lineTo(0, y_base - 6)
    path.closeSubpath()
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(18, 17, 16, 240))
    painter.drawPath(path)

    for _ in range(26):
        sx = rng.uniform(4, max(20, w - 8))
        sw = rng.uniform(14, 58)
        sy = y_base + rng.uniform(0.2, 4.6)
        painter.setPen(
            QPen(QColor(22, 18, 15, rng.randrange(85, 185)), rng.uniform(0.9, 2.3), Qt.SolidLine, Qt.RoundCap)
        )
        painter.drawLine(QPointF(sx, sy), QPointF(min(w - 1, sx + sw), sy + rng.uniform(-0.9, 0.9)))
    painter.restore()


# --- Brush strokes & calligraphy marks ---------------------------------------------


def brush_band(
    width: int,
    height: int,
    color: QColor,
    seed: int = 0,
    torn_edges: bool = True,
    dry_end: bool = True,
    bristles: bool = True,
) -> QPixmap:
    """Wet ink brush swipe with organic tapered ends, used for primary slabs/tabs."""
    key = (width, height, color.name(QColor.HexArgb), seed)
    cached = _lru_get(_STROKE_CACHE, key)
    if cached is not None:
        return cached

    pm = QPixmap(max(1, width), max(1, height))
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)

    rng = random.Random(seed or 17)
    top: list[QPointF] = []
    bottom: list[QPointF] = []
    steps = max(20, width // 3)
    phase = rng.uniform(0, math.tau)
    for index in range(steps + 1):
        t = index / steps
        x = width * t
        bulge = 0.48 + 0.08 * math.sin(phase + t * 5.3) + 0.03 * math.sin(phase * 2.1 + t * 15.0)
        bulge = max(0.34, min(0.56, bulge))
        if dry_end:
            left_taper = max(0.0, 1.0 - min(1.0, t / 0.10)) * 0.20
            right_taper = max(0.0, 1.0 - min(1.0, (1.0 - t) / 0.14)) * 0.24
            taper = left_taper + right_taper
        else:
            taper = 0.0
        jitter = rng.uniform(-0.025, 0.025) if torn_edges else 0.0
        half = max(0.08, min(0.49, bulge - taper))
        center = 0.5 + jitter
        top.append(QPointF(x, max(0.0, (center - half) * height)))
        bottom.append(QPointF(x, min(float(height), (center + half) * height)))

    path = QPainterPath()
    path.moveTo(top[0])
    for point in top[1:]:
        path.lineTo(point)
    for point in reversed(bottom):
        path.lineTo(point)
    path.closeSubpath()

    # Soft feathered ink bleed around the edges.
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor(color.red(), color.green(), color.blue(), 64))
    painter.drawPath(path.translated(0.8, 1.0))

    fill = QLinearGradient(0, 0, width, height)
    fill.setColorAt(0.0, color.lighter(110))
    fill.setColorAt(0.50, color)
    fill.setColorAt(1.0, color.darker(118))
    painter.setBrush(QBrush(fill))
    painter.drawPath(path)

    # Bristle streaks at the trailing ends for a hand-brushed look.
    if bristles:
        painter.setClipPath(path)
        painter.setBrush(Qt.NoBrush)
        for _ in range(max(5, width // 20)):
            y = rng.uniform(height * 0.12, height * 0.88)
            pen_color = (
                QColor(255, 240, 220, rng.randrange(14, 34))
                if rng.random() < 0.65
                else QColor(42, 8, 4, rng.randrange(12, 28))
            )
            painter.setPen(QPen(pen_color, rng.uniform(0.6, 1.5)))
            painter.drawLine(
                QPointF(rng.uniform(0, width * 0.28), y + rng.uniform(-1.0, 1.0)),
                QPointF(rng.uniform(width * 0.62, width), y + rng.uniform(-0.8, 0.8)),
            )
        painter.setClipping(False)

        # Tiny dry-brush flicks exiting both left and right edges.
        for _ in range(3):
            fy = rng.uniform(height * 0.24, height * 0.76)
            fx1 = width * rng.uniform(0.0, 0.05)
            fx2 = width * rng.uniform(0.06, 0.15)
            painter.setPen(
                QPen(
                    QColor(color.red(), color.green(), color.blue(), rng.randrange(115, 190)),
                    rng.uniform(0.9, 2.0),
                    Qt.SolidLine,
                    Qt.RoundCap,
                )
            )
            painter.drawLine(QPointF(fx1, fy + rng.uniform(-1.3, 1.3)), QPointF(fx2, fy))
        for _ in range(4):
            fy = rng.uniform(height * 0.22, height * 0.78)
            fx1 = width * rng.uniform(0.84, 0.94)
            fx2 = width * rng.uniform(0.95, 1.0)
            painter.setPen(QPen(QColor(color.red(), color.green(), color.blue(), rng.randrange(120, 200)), rng.uniform(1.0, 2.2), Qt.SolidLine, Qt.RoundCap))
            painter.drawLine(QPointF(fx1, fy), QPointF(fx2, fy + rng.uniform(-1.5, 1.5)))

    painter.end()
    _lru_put(_STROKE_CACHE, key, pm, 128)
    return pm


def draw_title_slash(painter: QPainter, x: float, y: float, height: float, color: QColor = None) -> None:
    """Bold slanted vermilion calligraphy brush flick to the left of a page title."""
    color = color or P.VERMILION
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)

    p1 = QPointF(x + height * 0.36, y + height * 0.04)
    p2 = QPointF(x + height * 0.01, y + height * 0.96)
    ctrl_l = QPointF(x + height * 0.14, y + height * 0.44)
    ctrl_r = QPointF(x + height * 0.25, y + height * 0.52)

    slash = QPainterPath()
    slash.moveTo(p1.x() - 2.2, p1.y())
    slash.quadTo(ctrl_l.x() - 2.3, ctrl_l.y(), p2.x(), p2.y())
    slash.quadTo(ctrl_r.x() + 2.2, ctrl_r.y(), p1.x() + 2.8, p1.y() + 1.2)
    slash.closeSubpath()

    painter.setBrush(QColor(color.red(), color.green(), color.blue(), 232))
    painter.drawPath(slash)
    painter.restore()


def draw_brush_underline(painter: QPainter, x: float, y: float, width: float, color: QColor = None) -> None:
    """Continuous tapered dry-brush stroke sitting under a page title."""
    color = color or P.VERMILION
    if width <= 4:
        return
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)

    rng = random.Random(int(width * 13 + x) & 0xFFFF)
    steps = max(24, int(width // 6))
    top: list[QPointF] = []
    bottom: list[QPointF] = []
    for i in range(steps + 1):
        t = i / steps
        px = x + width * t
        arch = -math.sin(t * math.pi) * 1.4 + rng.uniform(-0.35, 0.35)
        thickness = max(0.4, 5.8 * ((1.0 - t) ** 0.72))
        if t < 0.05:
            thickness *= 0.65 + (t / 0.05) * 0.35
        top.append(QPointF(px, y + arch - thickness * 0.5))
        bottom.append(QPointF(px, y + arch + thickness * 0.5))

    path = QPainterPath()
    path.moveTo(top[0])
    for pt in top[1:]:
        path.lineTo(pt)
    for pt in reversed(bottom):
        path.lineTo(pt)
    path.closeSubpath()

    grad = QLinearGradient(x, y, x + width, y)
    grad.setColorAt(0.0, QColor(color.red(), color.green(), color.blue(), 238))
    grad.setColorAt(0.65, QColor(color.red(), color.green(), color.blue(), 202))
    grad.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 55))
    painter.setBrush(QBrush(grad))
    painter.drawPath(path)

    painter.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 105), 1.0, Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(QPointF(x + width * 0.50, y + 1.6), QPointF(x + width * 0.96, y + 0.3))
    painter.restore()


def draw_gold_swoosh(painter: QPainter, x: float, y: float, width: float) -> None:
    """Bold tapered ochre-gold brush flourish sweeping up-right beneath hero progress numerals."""
    if width <= 8:
        return
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)

    steps = 32
    top: list[QPointF] = []
    bottom: list[QPointF] = []
    for i in range(steps + 1):
        t = i / steps
        px = x + width * t
        curve = (1.0 - t) * 4.5 - math.sin(t * math.pi * 0.9) * 3.8
        thick = max(0.5, 10.5 * ((1.0 - t * 0.88) ** 0.9) * (0.45 + 0.55 * math.sin(min(1.0, t / 0.12) * math.pi * 0.5)))
        top.append(QPointF(px, y + curve - thick * 0.48))
        bottom.append(QPointF(px, y + curve + thick * 0.52))

    path = QPainterPath()
    path.moveTo(top[0])
    for pt in top[1:]:
        path.lineTo(pt)
    for pt in reversed(bottom):
        path.lineTo(pt)
    path.closeSubpath()

    grad = QLinearGradient(x, y, x + width, y)
    grad.setColorAt(0.0, QColor("#D29B3C"))
    grad.setColorAt(0.55, QColor(185, 132, 46, 215))
    grad.setColorAt(1.0, QColor(185, 132, 46, 35))
    painter.setBrush(QBrush(grad))
    painter.drawPath(path)

    # Subtle tapered dry-brush trailing bristle lines at upper-right tip.
    painter.setPen(QPen(QColor(196, 146, 54, 140), 1.3, Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(QPointF(x + width * 0.72, y - 2.6), QPointF(x + width * 1.04, y - 4.8))
    painter.setPen(QPen(QColor(185, 132, 46, 95), 0.9, Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(QPointF(x + width * 0.80, y - 0.6), QPointF(x + width * 1.07, y - 2.3))
    painter.restore()


def draw_hairline(painter: QPainter, x1: float, y: float, x2: float, color: QColor = None) -> None:
    """A one-pixel rule that fades out at both ends, like an inked edge."""
    color = color or P.BRASS_PALE
    gradient = QLinearGradient(x1, 0, x2, 0)
    gradient.setColorAt(0.0, QColor(color.red(), color.green(), color.blue(), 0))
    gradient.setColorAt(0.10, color)
    gradient.setColorAt(0.90, color)
    gradient.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 0))
    painter.setPen(QPen(QBrush(gradient), 1.0))
    painter.drawLine(QPointF(x1, y), QPointF(x2, y))


# --- Crisp mini vector icons -------------------------------------------------------


def draw_calendar_icon(painter: QPainter, rect: QRectF, color: QColor) -> None:
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(color, 1.15, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    box = rect.adjusted(1.5, 2.5, -1.5, -1.5)
    painter.drawRoundedRect(box, 1.2, 1.2)
    painter.drawLine(QPointF(box.left(), box.top() + box.height() * 0.34), QPointF(box.right(), box.top() + box.height() * 0.34))
    painter.drawLine(QPointF(box.left() + box.width() * 0.28, box.top() - 1.5), QPointF(box.left() + box.width() * 0.28, box.top() + 1.2))
    painter.drawLine(QPointF(box.right() - box.width() * 0.28, box.top() - 1.5), QPointF(box.right() - box.width() * 0.28, box.top() + 1.2))
    painter.restore()


def draw_pin_icon(painter: QPainter, rect: QRectF, color: QColor) -> None:
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    cx = rect.center().x()
    top = rect.top() + 1.5
    r = min(rect.width(), rect.height()) * 0.28
    pin = QPainterPath()
    pin.moveTo(cx, rect.bottom() - 1.0)
    pin.cubicTo(cx - r * 1.5, top + r * 2.1, cx - r * 1.25, top, cx, top)
    pin.cubicTo(cx + r * 1.25, top, cx + r * 1.5, top + r * 2.1, cx, rect.bottom() - 1.0)
    painter.setPen(QPen(color, 1.15, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush)
    painter.drawPath(pin)
    painter.setBrush(color)
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(QPointF(cx, top + r * 0.95), r * 0.36, r * 0.36)
    painter.restore()


def draw_book_icon(painter: QPainter, rect: QRectF, color: QColor) -> None:
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(QPen(color, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush)
    b = rect.adjusted(2, 1.5, -2, -1.5)
    painter.drawRoundedRect(b, 1.5, 1.5)
    painter.drawLine(QPointF(b.left() + b.width() * 0.25, b.top()), QPointF(b.left() + b.width() * 0.25, b.bottom()))
    painter.drawLine(QPointF(b.left() + b.width() * 0.45, b.top() + b.height() * 0.36), QPointF(b.right() - 2.5, b.top() + b.height() * 0.36))
    painter.drawLine(QPointF(b.left() + b.width() * 0.45, b.top() + b.height() * 0.62), QPointF(b.right() - 2.5, b.top() + b.height() * 0.62))
    painter.restore()


def draw_search_icon(painter: QPainter, rect: QRectF, color: QColor) -> None:
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(QPen(color, 1.4, Qt.SolidLine, Qt.RoundCap))
    painter.setBrush(Qt.NoBrush)
    r = min(rect.width(), rect.height()) * 0.30
    c = QPointF(rect.left() + rect.width() * 0.42, rect.top() + rect.height() * 0.42)
    painter.drawEllipse(c, r, r)
    painter.drawLine(QPointF(c.x() + r * 0.72, c.y() + r * 0.72), QPointF(rect.right() - 2.2, rect.bottom() - 2.2))
    painter.restore()


# --- Sun, maple, mountains (kept for fallback / callers) ---------------------------


def draw_sun(painter: QPainter, center: QPointF, radius: float, color: QColor = None) -> None:
    color = color or P.VERMILION
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setPen(Qt.NoPen)

    def blob(strength: float, scale: float) -> None:
        path = QPainterPath()
        steps = 44
        wobble = random.Random(int(radius * 7) + 5)
        noise = [wobble.uniform(0.955, 1.045) for _ in range(steps)]
        for index in range(steps + 1):
            angle = math.tau * index / steps
            r = radius * scale * noise[index % steps]
            point = QPointF(center.x() + math.cos(angle) * r, center.y() + math.sin(angle) * r)
            if index == 0:
                path.moveTo(point)
            else:
                path.lineTo(point)
        path.closeSubpath()
        painter.setBrush(QColor(color.red(), color.green(), color.blue(), int(strength)))
        painter.drawPath(path)

    blob(34, 1.04)
    blob(92, 0.995)
    blob(150, 0.965)
    painter.restore()


def maple_branch(width: int, height: int, seed: int = 0) -> QPixmap:
    key = (width, height, seed)
    cached = _lru_get(_MAPLE_CACHE, key)
    if cached is not None:
        return cached

    pm = QPixmap(max(1, width), max(1, height))
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    rng = random.Random(931 + seed)

    def leaf(center: QPointF, size: float, angle: float, alpha: int) -> None:
        painter.save()
        painter.translate(center)
        painter.rotate(angle)
        painter.setPen(Qt.NoPen)
        for index in range(5):
            painter.save()
            painter.rotate(-144 + index * 72)
            lobe = size * rng.uniform(0.88, 1.08)
            wide = size * rng.uniform(0.34, 0.44)
            base = QColor(int(rng.uniform(138, 178)), int(rng.uniform(32, 56)), int(rng.uniform(22, 40)), alpha)
            painter.setBrush(base)
            path = QPainterPath()
            path.moveTo(0, 0)
            path.cubicTo(wide, -lobe * 0.34, wide * 0.62, -lobe * 0.82, 0, -lobe)
            path.cubicTo(-wide * 0.62, -lobe * 0.82, -wide, -lobe * 0.34, 0, 0)
            painter.drawPath(path)
            painter.restore()
        painter.restore()

    origin = QPointF(-width * 0.05, height * 0.13)
    mid = QPointF(width * 0.34, height * 0.04)
    tip = QPointF(width * 0.88, height * 0.33)
    painter.setPen(QPen(QColor(52, 38, 29, 200), 4.5, Qt.SolidLine, Qt.RoundCap))
    p = QPainterPath(origin)
    p.quadTo(mid, tip)
    painter.drawPath(p)

    for index in range(5):
        t = 0.20 + index * 0.15
        point = QPointF(
            (1 - t) ** 2 * origin.x() + 2 * (1 - t) * t * mid.x() + t * t * tip.x(),
            (1 - t) ** 2 * origin.y() + 2 * (1 - t) * t * mid.y() + t * t * tip.y(),
        )
        leaf(QPointF(point.x() + rng.uniform(-20, 35), point.y() + rng.uniform(10, 60)), rng.uniform(28, 42), rng.uniform(-45, 65), 185)

    painter.end()
    _lru_put(_MAPLE_CACHE, key, pm, 32)
    return pm


def draw_mountain_ink(painter: QPainter, rect: QRect, alpha: int = 26) -> None:
    painter.save()
    painter.setPen(Qt.NoPen)
    base = QPainterPath()
    base.moveTo(rect.left(), rect.bottom())
    peaks = [(0.00, 0.62), (0.20, 0.58), (0.33, 0.34), (0.56, 0.30), (0.80, 0.40), (1.00, 0.48)]
    points = [QPointF(rect.left() + rect.width() * px, rect.top() + rect.height() * py) for px, py in peaks]
    base.lineTo(points[0])
    for index in range(len(points) - 1):
        current, nxt = points[index], points[index + 1]
        cx = (current.x() + nxt.x()) / 2
        base.cubicTo(cx, current.y(), cx, nxt.y(), nxt.x(), nxt.y())
    base.lineTo(rect.right(), rect.bottom())
    base.closeSubpath()
    color = QColor(P.INK_SOFT)
    color.setAlpha(alpha)
    painter.setBrush(color)
    painter.drawPath(base)
    painter.restore()


# --- Image treatment ---------------------------------------------------------------


def _fast_percentile_range(src_argb: QImage, gray: QImage) -> Tuple[int, int]:
    width, height = gray.width(), gray.height()
    if width <= 0 or height <= 0:
        return 0, 255
    step = max(1, min(width, height) // 48)
    argb_bits = memoryview(src_argb.constBits().asarray(src_argb.byteCount()))
    gray_bits = memoryview(gray.constBits().asarray(gray.byteCount()))
    a_bpl = src_argb.bytesPerLine()
    g_bpl = gray.bytesPerLine()
    samples = []
    for y in range(0, height, step):
        a_row = y * a_bpl
        g_row = y * g_bpl
        for x in range(0, width, step):
            if argb_bits[a_row + x * 4 + 3]:
                samples.append(gray_bits[g_row + x])
    if samples:
        samples.sort()
        low = samples[int(len(samples) * 0.05)]
        high = samples[min(len(samples) - 1, int(len(samples) * 0.95))]
        if high - low >= 24:
            return low, high
    return 0, 255


def duotone(image: QImage, dark: QColor, light: QColor) -> QImage:
    """Map luminance onto an ink->paper ramp, keeping alpha, using C++ Indexed8 LUT."""
    key = (image.cacheKey(), dark.rgba(), light.rgba())
    cached = _lru_get(_DUOTONE_CACHE, key)
    if cached is not None:
        return cached

    width, height = image.width(), image.height()
    if width <= 0 or height <= 0:
        return QImage()

    src_argb = image.convertToFormat(QImage.Format_ARGB32)
    gray = src_argb.convertToFormat(QImage.Format_Grayscale8)
    low, high = _fast_percentile_range(src_argb, gray)
    span = max(1, high - low)

    dr, dg, db = dark.red(), dark.green(), dark.blue()
    lr, lg, lb = light.red(), light.green(), light.blue()
    table = []
    for lum in range(256):
        t = (lum - low) / span
        if t < 0.0:
            t = 0.0
        elif t > 1.0:
            t = 1.0
        t = t ** 0.85
        table.append(qRgb(int(dr + (lr - dr) * t), int(dg + (lg - dg) * t), int(db + (lb - db) * t)))

    g_bpl = gray.bytesPerLine()
    raw_bytes = bytes(gray.constBits().asarray(gray.byteCount()))
    indexed = QImage(raw_bytes, width, height, g_bpl, QImage.Format_Indexed8)
    indexed.setColorTable(table)
    out = indexed.convertToFormat(QImage.Format_ARGB32)

    if src_argb.hasAlphaChannel():
        p = QPainter(out)
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.drawImage(0, 0, src_argb)
        p.end()

    _lru_put(_DUOTONE_CACHE, key, out, 256)
    return out


def watercolor_ink_plate(image: QImage) -> QImage:
    """Rich full-color grading with subtle warm-gold lift for defeated medallions."""
    key = (image.cacheKey(), "watercolor_v5")
    cached = _lru_get(_PLATE_CACHE, key)
    if cached is not None:
        return cached

    if image.width() <= 0 or image.height() <= 0:
        return QImage()

    src = image.convertToFormat(QImage.Format_ARGB32)
    out = src.copy()
    p = QPainter(out)
    p.setCompositionMode(QPainter.CompositionMode_SoftLight)
    p.fillRect(out.rect(), QColor(255, 232, 196, 38))
    p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
    p.fillRect(out.rect(), QColor(246, 214, 162, 24))
    if src.hasAlphaChannel():
        p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
        p.drawImage(0, 0, src)
    p.end()

    _lru_put(_PLATE_CACHE, key, out, 160)
    return out


def silhouette_plate(image: QImage) -> QImage:
    """Soft misty-taupe silhouette disc for route-locked bosses."""
    key = (image.cacheKey(), "silhouette_v3")
    cached = _lru_get(_PLATE_CACHE, key)
    if cached is not None:
        return cached

    if image.width() <= 0 or image.height() <= 0:
        return QImage()

    small = image.scaled(22, 22, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    blurred = small.scaled(image.width(), image.height(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    toned = duotone(blurred, QColor(126, 114, 99), QColor(180, 167, 150))
    out = QImage(image.size(), QImage.Format_ARGB32)
    out.fill(0)
    p = QPainter(out)
    p.setOpacity(0.90)
    p.drawImage(0, 0, toned)
    p.end()

    _lru_put(_PLATE_CACHE, key, out, 160)
    return out


def crop_cover(image: QImage, width: int, height: int, focus_x: float = 0.5, focus_y: float = 0.5) -> QImage:
    """Scale-and-crop to exactly fill ``width x height``."""
    if width <= 0 or height <= 0 or image.isNull():
        return QImage()
    scaled = image.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    if scaled.width() < width or scaled.height() < height:
        scaled = scaled.scaled(width, height, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    x = int(max(0, min(scaled.width() - width, (scaled.width() - width) * focus_x)))
    y = int(max(0, min(scaled.height() - height, (scaled.height() - height) * focus_y)))
    return scaled.copy(x, y, width, height)


def feather_left(painter: QPainter, rect: QRect, paper: QColor, span_ratio: float = 0.55) -> None:
    span = max(1, int(rect.width() * span_ratio))
    gradient = QLinearGradient(rect.left(), 0, rect.left() + span, 0)
    gradient.setColorAt(0.0, QColor(paper.red(), paper.green(), paper.blue(), 255))
    gradient.setColorAt(0.55, QColor(paper.red(), paper.green(), paper.blue(), 150))
    gradient.setColorAt(1.0, QColor(paper.red(), paper.green(), paper.blue(), 0))
    painter.fillRect(QRect(rect.left(), rect.top(), span, rect.height()), QBrush(gradient))


def feather_bottom(painter: QPainter, rect: QRect, paper: QColor, span_ratio: float = 0.30) -> None:
    span = max(1, int(rect.height() * span_ratio))
    gradient = QLinearGradient(0, rect.bottom() - span, 0, rect.bottom())
    gradient.setColorAt(0.0, QColor(paper.red(), paper.green(), paper.blue(), 0))
    gradient.setColorAt(1.0, QColor(paper.red(), paper.green(), paper.blue(), 235))
    painter.fillRect(QRect(rect.left(), rect.bottom() - span, rect.width(), span), QBrush(gradient))


# --- Silhouettes -------------------------------------------------------------------


def silhouette_pixmap(char: str, size: int, tone: str = "stone") -> QPixmap:
    """Ink-wash placeholder medallion for entries with no portrait on file."""
    key = (char, tone, "seal", size)
    cached = _lru_get(_SUMI_CACHE, key)
    if cached is not None:
        return cached

    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)

    rect = QRectF(0, 0, size, size)
    wash = QRadialGradient(size * 0.44, size * 0.38, size * 0.72)
    wash.setColorAt(0.0, QColor(204, 192, 174, 225) if tone != "locked" else QColor(178, 168, 152, 225))
    wash.setColorAt(1.0, QColor(152, 140, 122, 215) if tone != "locked" else QColor(138, 128, 114, 215))
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(wash))
    painter.drawEllipse(rect)

    painter.setFont(calligraphy_font(int(size * 0.44)))
    painter.setPen(QColor(86, 74, 62, 210))
    painter.drawText(rect, Qt.AlignCenter, char[:1])
    painter.end()
    _lru_put(_SUMI_CACHE, key, pm, 96)
    return pm


# --- Seals -------------------------------------------------------------------------


def seal_pixmap(char: str, style: str = "vermilion", size: int = 26) -> QPixmap:
    """Round hanko stamp used for victory ("胜"), locked ("锁"), and memory seals."""
    key = (char, style, "", size)
    cached = _lru_get(_SEAL_CACHE, key)
    if cached is not None:
        return cached

    fills = {
        "vermilion": (QColor("#A82414"), QColor("#FFF8EC")),
        "brass": (QColor("#8F6A2B"), QColor("#FAF0DA")),
        "stone": (QColor("#73685C"), QColor("#F7F0E4")),
    }
    fill, ink = fills.get(style, fills["vermilion"])

    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.TextAntialiasing, True)

    rect = QRectF(1.0, 1.0, size - 2.0, size - 2.0)
    painter.setPen(Qt.NoPen)
    painter.setBrush(fill)
    painter.drawEllipse(rect)

    # Subtle uneven stamp ink texture along the edge.
    rng = random.Random(_seed_for(char + style) & 0xFFFF)
    for _ in range(5):
        painter.setBrush(QColor(fill.red(), fill.green(), fill.blue(), rng.randrange(28, 72)))
        painter.drawEllipse(
            QRectF(
                rect.left() + rng.uniform(-0.8, 0.8),
                rect.top() + rng.uniform(-0.8, 0.8),
                rect.width(),
                rect.height(),
            )
        )

    # Crisp subtle paper rim separation so overlapping seals stay legible.
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor(246, 232, 212, 160), 0.9))
    painter.drawEllipse(rect.adjusted(-0.4, -0.4, 0.4, 0.4))

    font: QFont = calligraphy_font(int(size * 0.64))
    painter.setFont(font)
    painter.setPen(ink)
    text_rect = rect.adjusted(0, -size * 0.04, 0, 0)
    painter.drawText(text_rect.translated(0.45, 0), Qt.AlignCenter, char[:1])
    painter.drawText(text_rect, Qt.AlignCenter, char[:1])
    painter.end()

    _lru_put(_SEAL_CACHE, key, pm, 32)
    return pm


def draw_panel(painter: QPainter, rect: QRectF, radius: float = 2.0, wash: QColor = None) -> None:
    """Paper panel with a hairline ink border -- the base card treatment."""
    painter.save()
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(QBrush(wash or P.PANEL_WASH))
    painter.setPen(QPen(P.PANEL_BORDER, 1.0))
    painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    painter.setBrush(Qt.NoBrush)
    painter.setPen(
        QPen(QColor(P.PANEL_BORDER.red(), P.PANEL_BORDER.green(), P.PANEL_BORDER.blue(), 62), 1.0)
    )
    painter.drawRoundedRect(
        rect.adjusted(3.5, 3.5, -3.5, -3.5), max(1.0, radius - 0.5), max(1.0, radius - 0.5)
    )
    painter.restore()
