"""Sekiro-themed artwork loader, vector iconography, hankō kanji seals, and framed portraits."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional, Tuple

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

def _resolve_assets_dir() -> Path:
    """Resolve bundled UI assets directory in both source and PyInstaller frozen mode."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        bundled = Path(meipass) / "sekiro_manager" / "ui" / "assets"
        if bundled.exists():
            return bundled
    return Path(__file__).resolve().parent / "assets"


ASSETS_DIR = _resolve_assets_dir()
PORTRAITS_DIR = ASSETS_DIR / "portraits"

BOSS_PORTRAIT_FILES: Dict[str, str] = {
    "gyoubu": "boss_gyoubu.png",
    "lady_butterfly": "boss_lady_butterfly.png",
    "genichiro": "boss_genichiro.png",
    "screen_monkeys": "boss_screen_monkeys.png",
    "guardian_ape": "boss_guardian_ape.png",
    "headless_ape": "boss_headless_ape.png",
    "corrupted_monk": "boss_corrupted_monk.png",
    "great_shinobi_owl": "boss_great_shinobi_owl.png",
    "owl_father": "boss_owl_father.png",
    "true_monk": "boss_true_monk.png",
    "divine_dragon": "boss_divine_dragon.png",
    "isshin_shura": "boss_isshin_shura.png",
    "demon_of_hatred": "boss_demon_of_hatred.png",
    "sword_saint_isshin": "boss_sword_saint_isshin.png",
    "inner_genichiro": "boss_inner_genichiro.png",
    "inner_father": "boss_inner_father.png",
    "inner_isshin": "boss_inner_isshin.png",
}

ELITE_PORTRAIT_FILES: Dict[str, str] = {
    "leader_shigenori_yamauchi": "elite_shigenori.png",
    "general_naomori_kawarada": "elite_kawarada.png",
    "general_tenzen_yamauchi": "elite_tenzen.png",
    "general_kuranosuke_matsumoto": "elite_matsumoto.png",
    "seven_spears_shikibu": "elite_shikibu.png",
    "seven_spears_shume": "elite_shume.png",
    "lone_shadow_longswordsman": "elite_longswordsman.png",
    "lone_shadow_vilehand": "elite_vilehand.png",
    "lone_shadow_masanaga_castle": "elite_masanaga.png",
    "lone_shadow_masanaga_hirata": "elite_masanaga.png",
    "juzou_hirata": "elite_juzou.png",
    "tokujiro_glutton": "elite_tokujiro.png",
    "juzou_hirata_revisit": "elite_juzou.png",
    "shigekichi_red_guard": "elite_shigekichi.png",
    "chained_ogre": "elite_ogre.png",
    "shinobi_hunter_enshin": "elite_enshin.png",
    "blazing_bull": "elite_blazing_bull.png",
    "ashina_elite_jinsuke": "elite_jinsuke.png",
    "armored_warrior": "elite_armored_warrior.png",
    "centipede_senun": "elite_centipede.png",
    "snake_eyes_shirafuji": "elite_shirafuji.png",
    "centipede_giraffe": "elite_centipede.png",
    "snake_eyes_shirahagi": "elite_shirahagi.png",
    "mist_noble": "elite_mist_noble.png",
    "orin_water": "elite_orin.png",
    "chained_ogre_castle": "elite_ogre.png",
    "ashina_elite_ujinari": "elite_ujinari.png",
    "sakura_bull": "elite_sakura_bull.png",
    "okami_leader_shizu": "elite_shizu.png",
    "headless_outskirts": "elite_headless.png",
    "headless_castle": "elite_headless.png",
    "headless_valley": "elite_headless.png",
    "headless_forest": "elite_headless.png",
    "headless_palace": "elite_headless.png",
    "shichimen_dungeon": "elite_shichimen.png",
    "shichimen_burrow": "elite_shichimen.png",
    "shichimen_palace": "elite_shichimen.png",
}

_ELITE_CATEGORY_FALLBACK: Dict[str, str] = {
    "general": "elite_kawarada.png",
    "spears": "elite_shikibu.png",
    "lone_shadow": "elite_longswordsman.png",
    "drunkard": "elite_juzou.png",
    "headless": "elite_headless.png",
    "shichimen": "elite_shichimen.png",
    "area_elite": "elite_ogre.png",
}

_RAW_IMAGE_CACHE: Dict[str, Optional[QImage]] = {}
_LOGO_CACHE: Dict[int, QPixmap] = {}
_BANNER_CACHE: Optional[QPixmap] = None
_BANNER_LOADED = False
_SEAL_CACHE: Dict[Tuple[str, str, str, str, int], QPixmap] = {}
_ICON_CACHE: Dict[Tuple[str, int, str], QIcon] = {}
_PORTRAIT_CACHE: Dict[Tuple[str, str, str, str, int], QPixmap] = {}


def _load_image_cached(path: Path) -> Optional[QImage]:
    key = str(path)
    if key not in _RAW_IMAGE_CACHE:
        if path.exists():
            img = QImage(str(path))
            _RAW_IMAGE_CACHE[key] = None if img.isNull() else img
        else:
            _RAW_IMAGE_CACHE[key] = None
    return _RAW_IMAGE_CACHE[key]


def _make_calligraphy_font(pixel_size: int, bold: bool = True) -> QFont:
    font = QFont()
    font.setFamilies(["STKaiti", "KaiTi", "FangSong", "Microsoft YaHei UI", "Segoe UI"])
    font.setPixelSize(max(8, pixel_size))
    font.setBold(bold)
    return font


def _draw_fallback_crest(painter: QPainter, size: int) -> None:
    cx = size / 2.0
    cy = size / 2.0
    r = size * 0.45

    painter.setPen(QPen(QColor("#D9B44A"), max(1.5, size * 0.045)))
    painter.setBrush(QBrush(QColor("#1A1715")))
    painter.drawEllipse(QPointF(cx, cy), r, r)

    painter.setPen(QPen(QColor("#A8382B"), max(1.0, size * 0.025)))
    painter.drawEllipse(QPointF(cx, cy), r * 0.78, r * 0.78)

    # Crossed shinobi blades
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor("#E8C967")))
    for sign in (-1.0, 1.0):
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(sign * 34.0)
        blade = QPolygonF(
            [
                QPointF(-size * 0.035, size * 0.25),
                QPointF(size * 0.035, size * 0.25),
                QPointF(size * 0.024, -size * 0.25),
                QPointF(0.0, -size * 0.34),
                QPointF(-size * 0.024, -size * 0.25),
            ]
        )
        painter.drawPolygon(blade)
        painter.restore()

    painter.setBrush(QBrush(QColor("#C83E2B")))
    diamond = QPolygonF(
        [
            QPointF(cx, cy - size * 0.09),
            QPointF(cx + size * 0.08, cy),
            QPointF(cx, cy + size * 0.09),
            QPointF(cx - size * 0.08, cy),
        ]
    )
    painter.drawPolygon(diamond)


def load_app_logo_pixmap(size: int = 48) -> QPixmap:
    """Return a circular gold-rimmed Sekiro crest logo pixmap."""
    if size in _LOGO_CACHE:
        return _LOGO_CACHE[size]

    dpr = 2
    px = size * dpr
    pm = QPixmap(px, px)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)

    img = _load_image_cached(ASSETS_DIR / "logo_crest.png")
    margin = 2.0
    rect = QRectF(margin, margin, size - 2 * margin, size - 2 * margin)

    if img is not None:
        clip = QPainterPath()
        clip.addEllipse(rect)
        painter.save()
        painter.setClipPath(clip)
        scaled = img.scaled(px, px, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        sx = max(0, (scaled.width() - px) // 2)
        sy = max(0, (scaled.height() - px) // 2)
        cropped = scaled.copy(sx, sy, px, px)
        painter.drawImage(QRectF(0, 0, size, size), cropped)
        painter.restore()

        painter.setPen(QPen(QColor("#B8332A"), 1.2))
        painter.setBrush(Qt.NoBrush)
        inner_rect = rect.adjusted(1.5, 1.5, -1.5, -1.5)
        painter.drawEllipse(inner_rect)

        painter.setPen(QPen(QColor("#9AA4AE"), 1.6))
        painter.drawEllipse(rect)
    else:
        _draw_fallback_crest(painter, size)

    painter.end()
    _LOGO_CACHE[size] = pm
    return pm


def load_banner_pixmap() -> Optional[QPixmap]:
    """Return cached Ashina Castle sumi-e header banner pixmap, if available."""
    global _BANNER_CACHE, _BANNER_LOADED
    if _BANNER_LOADED:
        return _BANNER_CACHE
    _BANNER_LOADED = True
    img = _load_image_cached(ASSETS_DIR / "banner_ashina.png")
    if img is not None:
        _BANNER_CACHE = QPixmap.fromImage(img)
    return _BANNER_CACHE


def create_kanji_seal_pixmap(
    char: str,
    bg_hex: str = "#9E2A20",
    border_hex: str = "#E6A38A",
    text_hex: str = "#FFF5E8",
    size: int = 24,
) -> QPixmap:
    """Render a traditional Japanese hankō square seal stamp with a kanji glyph."""
    key = (char, bg_hex, border_hex, text_hex, size)
    if key in _SEAL_CACHE:
        return _SEAL_CACHE[key]

    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)

    outer = QRectF(1.0, 1.0, size - 2.0, size - 2.0)
    radius = max(2.5, size * 0.14)
    painter.setPen(QPen(QColor(border_hex), max(1.0, size * 0.06)))
    painter.setBrush(QBrush(QColor(bg_hex)))
    painter.drawRoundedRect(outer, radius, radius)

    inner_pad = max(2.6, size * 0.14)
    inner = QRectF(inner_pad, inner_pad, size - 2 * inner_pad, size - 2 * inner_pad)
    c_inner = QColor(border_hex)
    c_inner.setAlpha(115)
    painter.setPen(QPen(c_inner, max(0.7, size * 0.03)))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(inner, max(1.5, radius * 0.6), max(1.5, radius * 0.6))

    painter.setPen(QColor(text_hex))
    painter.setFont(_make_calligraphy_font(int(size * 0.56), bold=True))
    painter.drawText(QRectF(0, -size * 0.02, size, size), Qt.AlignCenter, char[:1])
    painter.end()

    _SEAL_CACHE[key] = pm
    return pm


def create_sekiro_icon(kind: str, size: int = 24, color: str = "#CFCBC2") -> QIcon:
    """Render a crisp 2x vector Sekiro-themed QIcon."""
    key = (kind, size, color)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]

    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)

    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)

    c = QColor(color)
    pen = QPen(c, max(1.4, size * 0.085), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    thin_pen = QPen(c, max(1.0, size * 0.06), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    s = float(size)
    cx = s / 2.0
    cy = s / 2.0

    if kind == "idol":
        # Sculptor's Idol silhouette
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, s * 0.28), s * 0.13, s * 0.13)
        body = QPolygonF(
            [
                QPointF(cx - s * 0.22, s * 0.72),
                QPointF(cx - s * 0.16, s * 0.44),
                QPointF(cx + s * 0.16, s * 0.44),
                QPointF(cx + s * 0.22, s * 0.72),
            ]
        )
        p.drawPolygon(body)
        p.drawLine(QPointF(s * 0.18, s * 0.84), QPointF(s * 0.82, s * 0.84))
        p.drawArc(QRectF(cx - s * 0.26, s * 0.12, s * 0.52, s * 0.42), 20 * 16, 140 * 16)
    elif kind in ("katana", "boss"):
        # Crossed katana or Oni horns + blade
        if kind == "boss":
            p.setPen(pen)
            p.drawArc(QRectF(cx - s * 0.34, s * 0.12, s * 0.68, s * 0.44), 195 * 16, 150 * 16)
            p.drawEllipse(QPointF(cx, s * 0.56), s * 0.24, s * 0.24)
            p.setBrush(QBrush(QColor("#C83E2B")))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(cx - s * 0.09, s * 0.53), s * 0.045, s * 0.045)
            p.drawEllipse(QPointF(cx + s * 0.09, s * 0.53), s * 0.045, s * 0.045)
        else:
            for sign in (-1.0, 1.0):
                p.save()
                p.translate(cx, cy)
                p.rotate(sign * 38.0)
                p.setPen(pen)
                p.drawLine(QPointF(0, -s * 0.36), QPointF(0, s * 0.34))
                p.drawLine(QPointF(-s * 0.12, s * 0.16), QPointF(s * 0.12, s * 0.16))
                p.restore()
    elif kind == "bead":
        # Prayer bead necklace loop
        p.setPen(thin_pen)
        p.drawEllipse(QPointF(cx, cy), s * 0.30, s * 0.30)
        p.setBrush(QBrush(c))
        p.setPen(Qt.NoPen)
        import math

        for idx in range(6):
            ang = idx * (2.0 * math.pi / 6.0) - math.pi / 2.0
            bx = cx + s * 0.30 * math.cos(ang)
            by = cy + s * 0.30 * math.sin(ang)
            p.drawEllipse(QPointF(bx, by), s * 0.085, s * 0.085)
    elif kind == "posture":
        # Tsuba / guard diamond bar
        p.setPen(pen)
        diamond = QPolygonF(
            [
                QPointF(cx, s * 0.14),
                QPointF(s * 0.84, cy),
                QPointF(cx, s * 0.86),
                QPointF(s * 0.16, cy),
            ]
        )
        p.drawPolygon(diamond)
        p.drawLine(QPointF(s * 0.28, cy), QPointF(s * 0.72, cy))
    elif kind in ("gourd", "bag"):
        # Calabash gourd silhouette
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, s * 0.35), s * 0.15, s * 0.14)
        p.drawEllipse(QPointF(cx, s * 0.66), s * 0.23, s * 0.21)
        p.drawLine(QPointF(cx - s * 0.06, s * 0.16), QPointF(cx + s * 0.06, s * 0.16))
    elif kind == "sen":
        # Square-hole Edo coin (Ryo / Mon)
        p.setPen(pen)
        p.drawEllipse(QPointF(cx, cy), s * 0.34, s * 0.34)
        hole = QRectF(cx - s * 0.11, cy - s * 0.11, s * 0.22, s * 0.22)
        p.drawRect(hole)
    elif kind == "emblem":
        # Spirit Emblem / paper talisman + soul flame
        p.setPen(pen)
        tal = QPolygonF(
            [
                QPointF(cx, s * 0.12),
                QPointF(s * 0.72, s * 0.34),
                QPointF(s * 0.64, s * 0.84),
                QPointF(s * 0.36, s * 0.84),
                QPointF(s * 0.28, s * 0.34),
            ]
        )
        p.drawPolygon(tal)
        p.drawLine(QPointF(cx, s * 0.34), QPointF(cx, s * 0.68))
    elif kind == "scroll":
        # Shinobi esoteric text scroll
        p.setPen(pen)
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.22, s * 0.60, s * 0.56), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.32, s * 0.40), QPointF(s * 0.68, s * 0.40))
        p.drawLine(QPointF(s * 0.32, s * 0.58), QPointF(s * 0.60, s * 0.58))
    elif kind == "death":
        # Crimson Resurrection / Death kanji mark
        p.setPen(pen)
        p.drawEllipse(QPointF(cx, cy), s * 0.34, s * 0.34)
        p.drawLine(QPointF(cx - s * 0.14, cy - s * 0.14), QPointF(cx + s * 0.14, cy + s * 0.14))
        p.drawLine(QPointF(cx + s * 0.14, cy - s * 0.14), QPointF(cx - s * 0.14, cy + s * 0.14))
    elif kind == "diff":
        p.setPen(pen)
        p.drawLine(QPointF(s * 0.20, s * 0.34), QPointF(s * 0.78, s * 0.34))
        p.drawLine(QPointF(s * 0.62, s * 0.20), QPointF(s * 0.78, s * 0.34))
        p.drawLine(QPointF(s * 0.62, s * 0.48), QPointF(s * 0.78, s * 0.34))
        p.drawLine(QPointF(s * 0.22, s * 0.66), QPointF(s * 0.80, s * 0.66))
        p.drawLine(QPointF(s * 0.38, s * 0.52), QPointF(s * 0.22, s * 0.66))
        p.drawLine(QPointF(s * 0.38, s * 0.80), QPointF(s * 0.22, s * 0.66))
    elif kind == "seal":
        p.setPen(pen)
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 3.0, 3.0)
        p.setFont(_make_calligraphy_font(int(s * 0.44), bold=True))
        p.drawText(QRectF(0, 0, s, s), Qt.AlignCenter, "印")
    elif kind == "hex":
        p.setPen(pen)
        hex_poly = QPolygonF(
            [
                QPointF(cx, s * 0.14),
                QPointF(s * 0.82, s * 0.32),
                QPointF(s * 0.82, s * 0.68),
                QPointF(cx, s * 0.86),
                QPointF(s * 0.18, s * 0.68),
                QPointF(s * 0.18, s * 0.32),
            ]
        )
        p.drawPolygon(hex_poly)
    elif kind == "save":
        p.setPen(pen)
        p.drawRoundedRect(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.32, s * 0.18), QPointF(s * 0.32, s * 0.44))
        p.drawLine(QPointF(s * 0.68, s * 0.18), QPointF(s * 0.68, s * 0.44))
        p.drawLine(QPointF(s * 0.32, s * 0.44), QPointF(s * 0.68, s * 0.44))
    elif kind == "restore":
        p.setPen(pen)
        p.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 35 * 16, 280 * 16)
        p.drawLine(QPointF(s * 0.20, s * 0.26), QPointF(s * 0.20, s * 0.46))
        p.drawLine(QPointF(s * 0.20, s * 0.46), QPointF(s * 0.40, s * 0.46))
    elif kind == "watch":
        p.setPen(pen)
        p.drawArc(QRectF(s * 0.16, s * 0.28, s * 0.68, s * 0.44), 0, 360 * 16)
        p.setBrush(QBrush(c))
        p.drawEllipse(QPointF(cx, cy), s * 0.11, s * 0.11)
    elif kind == "settings":
        p.setPen(pen)
        p.drawEllipse(QPointF(cx, cy), s * 0.16, s * 0.16)
        p.drawEllipse(QPointF(cx, cy), s * 0.32, s * 0.32)
    elif kind == "star":
        p.setPen(pen)
        pts = QPolygonF()
        import math

        for i in range(10):
            rad = s * 0.36 if i % 2 == 0 else s * 0.15
            ang = i * (math.pi / 5.0) - math.pi / 2.0
            pts.append(QPointF(cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        p.drawPolygon(pts)
    elif kind == "gallery":
        p.setPen(pen)
        for rx in (s * 0.18, s * 0.54):
            for ry in (s * 0.18, s * 0.54):
                p.drawRoundedRect(QRectF(rx, ry, s * 0.28, s * 0.28), 2.0, 2.0)
    elif kind == "list":
        p.setPen(pen)
        for ry in (s * 0.28, s * 0.50, s * 0.72):
            p.drawLine(QPointF(s * 0.20, ry), QPointF(s * 0.80, ry))

    p.end()
    icon = QIcon(pm)
    _ICON_CACHE[key] = icon
    return icon


def _dim_and_desaturate(img: QImage, keep_color_ratio: float = 0.25, brightness: float = 0.52) -> QImage:
    converted = img.convertToFormat(QImage.Format_ARGB32)
    out = QImage(converted.size(), QImage.Format_ARGB32)
    w, h = converted.width(), converted.height()
    for y in range(h):
        for x in range(w):
            px = converted.pixelColor(x, y)
            gray = int(px.red() * 0.299 + px.green() * 0.587 + px.blue() * 0.114)
            r = int((px.red() * keep_color_ratio + gray * (1.0 - keep_color_ratio)) * brightness)
            g = int((px.green() * keep_color_ratio + gray * (1.0 - keep_color_ratio)) * brightness)
            b = int((px.blue() * keep_color_ratio + gray * (1.0 - keep_color_ratio)) * brightness)
            out.setPixelColor(x, y, QColor(r, g, b, px.alpha()))
    return out


def _render_framed_portrait(
    filename: Optional[str],
    fallback_char: str,
    state: str,
    category: str,
    is_boss: bool,
    size: int,
    variant_badge: str = "",
) -> QPixmap:
    defeated = state in ("defeated_consumed", "defeated_pending", "defeated", "defeated_prev_ng", "clean")
    dpr = 2
    px_size = size * dpr
    pm = QPixmap(px_size, px_size)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)

    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    pad = 1.5
    frame_rect = QRectF(pad, pad, size - 2 * pad, size - 2 * pad)
    radius = max(5.0, size * 0.12)

    img = _load_image_cached(PORTRAITS_DIR / filename) if filename else None
    clip = QPainterPath()
    clip.addRoundedRect(frame_rect, radius, radius)

    p.save()
    p.setClipPath(clip)
    if img is not None:
        scaled = img.scaled(px_size, px_size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        sx = max(0, (scaled.width() - px_size) // 2)
        sy = max(0, (scaled.height() - px_size) // 2)
        cropped = scaled.copy(sx, sy, px_size, px_size)
        if not defeated:
            cropped = _dim_and_desaturate(cropped, keep_color_ratio=0.35, brightness=0.58)
        p.drawImage(QRectF(0, 0, size, size), cropped)
    else:
        grad = QLinearGradient(0, 0, size, size)
        grad.setColorAt(0.0, QColor("#29231D" if defeated else "#191715"))
        grad.setColorAt(1.0, QColor("#15120F"))
        p.fillRect(frame_rect, QBrush(grad))
        p.setPen(QColor("#D6D1C7" if defeated else "#666C75"))
        p.setFont(_make_calligraphy_font(int(size * 0.42), bold=True))
        p.drawText(frame_rect, Qt.AlignCenter, fallback_char[:1])

    # Subtle bottom-right dark vignette for stamp legibility
    vignette = QLinearGradient(0, size * 0.55, 0, size)
    vignette.setColorAt(0.0, QColor(0, 0, 0, 0))
    vignette.setColorAt(1.0, QColor(8, 7, 6, 155 if defeated else 180))
    p.fillRect(QRectF(0, size * 0.55, size, size * 0.45), QBrush(vignette))
    p.restore()

    # Outer frame border
    if not defeated:
        border_color = QColor("#3A4048")
        border_w = 1.4
    elif is_boss and category == "inner":
        border_color = QColor("#D64A3E")
        border_w = 2.0
    elif is_boss:
        border_color = QColor("#A8B0B8")
        border_w = 1.8
    else:
        border_color = QColor("#76808A")
        border_w = 1.5

    p.setPen(QPen(border_color, border_w))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(frame_rect, radius, radius)

    # Top-left variant micro-badge (心 / 父 / 真)
    if variant_badge:
        mb = max(14, int(size * 0.29))
        badge_pm = create_kanji_seal_pixmap(
            variant_badge,
            bg_hex="#7A221B" if category == "inner" else "#2A323B",
            border_hex="#DF8B80" if category == "inner" else "#9CA6B0",
            text_hex="#FFF7EC",
            size=mb,
        )
        p.drawPixmap(2, 2, badge_pm)

    # Bottom-right hankō corner stamp (斩 / 忆 / 封 / 破 / 前)
    seal_spec: Optional[Tuple[str, str, str, str]] = None
    if state == "defeated_consumed":
        seal_spec = ("斩", "#A6281E", "#F09C8A", "#FFF7EC")
    elif state == "defeated_pending":
        seal_spec = ("忆", "#7A5B22", "#D6B472", "#FFF8E6")
    elif state == "locked_other_route":
        seal_spec = ("封", "#262A30", "#68707A", "#AEB5BD")
    elif state == "defeated":
        seal_spec = ("破", "#962B20", "#E8A08E", "#FFF5E8")
    elif state == "defeated_prev_ng":
        seal_spec = ("前", "#6E5422", "#C9A86A", "#FFF6E2")

    if seal_spec is not None:
        sb = max(15, int(size * 0.34))
        seal_pm = create_kanji_seal_pixmap(
            seal_spec[0],
            bg_hex=seal_spec[1],
            border_hex=seal_spec[2],
            text_hex=seal_spec[3],
            size=sb,
        )
        p.drawPixmap(size - sb - 2, size - sb - 2, seal_pm)

    p.end()
    return pm


def get_boss_portrait_pixmap(
    boss_id: str,
    category: str,
    state: str,
    size: int = 48,
    fallback_char: str = "鬼",
) -> QPixmap:
    """Return a framed Sekiro portrait pixmap with corner hankō status stamp."""
    key = ("boss", boss_id, category, state, size)
    if key in _PORTRAIT_CACHE:
        return _PORTRAIT_CACHE[key]

    variant_badge = ""
    if category == "inner":
        variant_badge = "心"
    elif boss_id == "owl_father":
        variant_badge = "父"
    elif boss_id == "true_monk":
        variant_badge = "真"

    pm = _render_framed_portrait(
        filename=BOSS_PORTRAIT_FILES.get(boss_id),
        fallback_char=fallback_char,
        state=state,
        category=category,
        is_boss=True,
        size=size,
        variant_badge=variant_badge,
    )
    _PORTRAIT_CACHE[key] = pm
    return pm


def get_elite_portrait_pixmap(
    elite_id: str,
    category: str,
    state: str,
    size: int = 48,
    fallback_char: str = "将",
) -> QPixmap:
    """Return a framed Sekiro mini-boss portrait pixmap with corner hankō status stamp."""
    key = ("elite", elite_id, category, state, size)
    if key in _PORTRAIT_CACHE:
        return _PORTRAIT_CACHE[key]

    filename = ELITE_PORTRAIT_FILES.get(elite_id) or _ELITE_CATEGORY_FALLBACK.get(category)
    pm = _render_framed_portrait(
        filename=filename,
        fallback_char=fallback_char,
        state=state,
        category=category,
        is_boss=False,
        size=size,
    )
    _PORTRAIT_CACHE[key] = pm
    return pm


def get_item_icon(category: str, subcategory: str, raw_id: int, size: int = 20) -> QIcon:
    """Return a category-matched Sekiro vector icon for an inventory item row."""
    sub = subcategory or ""
    if "战斗记忆" in sub:
        return create_sekiro_icon("boss", size, "#D65A4E")
    if "佛珠" in sub:
        return create_sekiro_icon("bead", size, "#D46A5E")
    if "降灵" in sub or "糖" in sub:
        return create_sekiro_icon("idol", size, "#9888C9")
    if "恢复" in sub or "回生" in sub:
        return create_sekiro_icon("gourd", size, "#6EC49C")
    if "消耗" in sub or (raw_id & 0x0FFFFFFF) == 1000:
        return create_sekiro_icon("emblem", size, "#85C4D6")
    if "秘籍" in sub or "情报" in sub or "书" in sub:
        return create_sekiro_icon("scroll", size, "#CFCBC2")
    if "钱" in sub or "素材" in sub:
        return create_sekiro_icon("sen", size, "#BFA46F")
    if category == "weapon":
        return create_sekiro_icon("katana", size, "#D4CFC5")
    if category == "armor":
        return create_sekiro_icon("seal", size, "#9EA6AE")
    return create_sekiro_icon("bag", size, "#A8AEB5")


def get_snapshot_icon(tag: str, source: str, pinned: bool, size: int = 34) -> QIcon:
    """Return a Sekiro square seal QIcon for a snapshot list item."""
    if pinned:
        pm = create_kanji_seal_pixmap("★", "#383126", "#C4B082", "#F5EBD4", size=size)
    elif source == "pre_restore" or "恢复前" in tag:
        pm = create_kanji_seal_pixmap("护", "#4D2120", "#C9736B", "#FFF4EE", size=size)
    elif source == "auto" or "自动" in tag:
        pm = create_kanji_seal_pixmap("佛", "#1A3E47", "#7EC0D1", "#EDF9FC", size=size)
    elif "Boss" in tag or "结局" in tag:
        pm = create_kanji_seal_pixmap("战", "#7D241C", "#DF7C70", "#FFF4EE", size=size)
    else:
        pm = create_kanji_seal_pixmap("存", "#262C33", "#9CA6B0", "#F0F2F5", size=size)
    return QIcon(pm)
