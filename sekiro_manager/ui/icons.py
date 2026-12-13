"""Sekiro-themed artwork loader, vector iconography, hankō kanji seals, and framed portraits."""

from __future__ import annotations

import math
import random
import sys
from collections import OrderedDict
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
    QRadialGradient,
)

from sekiro_manager.ui import palette as P
from sekiro_manager.ui import textures
from sekiro_manager.ui.fonts import calligraphy_font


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
ART_DIR = ASSETS_DIR / "art"
IDOLS_DIR = ASSETS_DIR / "idols"

BOSS_PORTRAIT_FILES: Dict[str, str] = {
    "gyoubu": "boss_gyoubu.jpg",
    "lady_butterfly": "boss_lady_butterfly.jpg",
    "genichiro": "boss_genichiro.jpg",
    "screen_monkeys": "boss_screen_monkeys.jpg",
    "guardian_ape": "boss_guardian_ape.jpg",
    "headless_ape": "boss_headless_ape.jpg",
    "corrupted_monk": "boss_corrupted_monk.jpg",
    "great_shinobi_owl": "boss_great_shinobi_owl.jpg",
    "owl_father": "boss_owl_father.jpg",
    "true_monk": "boss_true_monk.jpg",
    "divine_dragon": "boss_divine_dragon.jpg",
    "isshin_shura": "boss_isshin_shura.jpg",
    "demon_of_hatred": "boss_demon_of_hatred.jpg",
    "sword_saint_isshin": "boss_sword_saint_isshin.jpg",
    "inner_genichiro": "boss_inner_genichiro.jpg",
    "inner_father": "boss_inner_father.jpg",
    "inner_isshin": "boss_inner_isshin.jpg",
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
_ART_PIXMAP_CACHE: Dict[str, Optional[QPixmap]] = {}
_LOGO_CACHE: Dict[int, QPixmap] = {}
_BANNER_CACHE: Optional[QPixmap] = None
_BANNER_LOADED = False
_SEAL_CACHE: Dict[Tuple[str, str, str, str, int], QPixmap] = {}
_ICON_CACHE: Dict[Tuple[str, int, str], QIcon] = {}
_PORTRAIT_CACHE: Dict[Tuple[str, str, str, str, int], QPixmap] = {}
_BOSS_BANNER_CACHE: Dict[str, Optional[QPixmap]] = {}
_IDOL_PIXMAP_CACHE: "OrderedDict[Tuple[int, int], Optional[QPixmap]]" = OrderedDict()
_WASHI_TEXTURE: Optional[QPixmap] = None


def load_boss_banner_pixmap(boss_id: str) -> Optional[QPixmap]:
    """Load and cache the official Reflection-of-Strength boss artwork (656x384)."""
    if not boss_id:
        return None
    if boss_id in _BOSS_BANNER_CACHE:
        return _BOSS_BANNER_CACHE[boss_id]
    fname = BOSS_PORTRAIT_FILES.get(boss_id)
    if not fname:
        _BOSS_BANNER_CACHE[boss_id] = None
        return None
    img = _load_image_cached(PORTRAITS_DIR / fname)
    pm = None if img is None else QPixmap.fromImage(img)
    _BOSS_BANNER_CACHE[boss_id] = pm
    return pm


def load_idol_pixmap(picture_id: int, tod: int = 0) -> Optional[QPixmap]:
    """Load and LRU-cache an official Sculptor's Idol travel photo (864x288) for a world TOD."""
    pid = int(picture_id or 0)
    if pid <= 0:
        return None
    t = max(0, min(3, int(tod or 0)))
    key = (pid, t)
    if key in _IDOL_PIXMAP_CACHE:
        _IDOL_PIXMAP_CACHE.move_to_end(key)
        return _IDOL_PIXMAP_CACHE[key]

    path: Optional[Path] = None
    for cand in range(t, 0, -1):
        cand_path = IDOLS_DIR / f"{pid:08d}_t{cand}.jpg"
        if cand_path.exists():
            path = cand_path
            break
    if path is None:
        path = IDOLS_DIR / f"{pid:08d}.jpg"

    img = _load_image_cached(path)
    pm = None if img is None else QPixmap.fromImage(img)
    _IDOL_PIXMAP_CACHE[key] = pm
    _IDOL_PIXMAP_CACHE.move_to_end(key)
    while len(_IDOL_PIXMAP_CACHE) > 96:
        _IDOL_PIXMAP_CACHE.popitem(last=False)
    return pm


def load_art_pixmap(rel_path: str) -> Optional[QPixmap]:
    """Load and cache an image under ``assets/art/``."""
    if rel_path not in _ART_PIXMAP_CACHE:
        path = ART_DIR / rel_path
        img = _load_image_cached(path)
        _ART_PIXMAP_CACHE[rel_path] = None if img is None else QPixmap.fromImage(img)
    return _ART_PIXMAP_CACHE[rel_path]


def load_scene_pixmap(motif: str) -> Optional[QPixmap]:
    """Return the pre-matted sumi-e scene strip for a card motif."""
    mapping = {
        "torii": "scenes/scene_outskirts.png",
        "castle": "scenes/scene_castle.png",
        "duel": "scenes/scene_castle.png",
        "water": "scenes/scene_mibu.png",
        "forest": "scenes/scene_mibu.png",
        "valley": "scenes/scene_mibu.png",
        "palace": "scenes/scene_palace.png",
        "temple": "scenes/scene_outskirts.png",
        "dungeon": "scenes/scene_mibu.png",
    }
    rel = mapping.get(motif, "scenes/scene_outskirts.png")
    return load_art_pixmap(rel)


def load_washi_texture() -> QPixmap:
    """Return a small, cached washi paper texture."""
    global _WASHI_TEXTURE
    if _WASHI_TEXTURE is not None:
        return _WASHI_TEXTURE

    side = 384
    texture = QPixmap(side, side)
    texture.fill(QColor("#EBD5BD"))
    painter = QPainter(texture)
    painter.setRenderHint(QPainter.Antialiasing, True)

    wash = QRadialGradient(side * 0.46, side * 0.38, side * 0.78)
    wash.setColorAt(0.0, QColor("#F5E7D2"))
    wash.setColorAt(0.68, QColor("#EBD5BD"))
    wash.setColorAt(1.0, QColor("#D2B492"))
    painter.fillRect(0, 0, side, side, QBrush(wash))

    rng = random.Random(26)
    for _ in range(2300):
        x = rng.randrange(side)
        y = rng.randrange(side)
        alpha = rng.randrange(10, 28)
        color = QColor(102, 75, 43, alpha) if rng.random() < 0.73 else QColor(255, 249, 226, alpha)
        painter.setPen(QPen(color, rng.choice((0.4, 0.6, 0.8))))
        length = rng.choice((0.5, 1.0, 1.5, 2.0))
        painter.drawLine(QPointF(x, y), QPointF(x + length, y + rng.choice((-0.5, 0, 0.5))))

    painter.setPen(QPen(QColor(117, 86, 50, 24), 0.65))
    for _ in range(180):
        x = rng.randrange(side)
        y = rng.randrange(side)
        painter.drawLine(x, y, x + rng.randrange(4, 18), y + rng.randrange(-1, 2))
    painter.end()
    _WASHI_TEXTURE = texture
    return texture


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
    return calligraphy_font(pixel_size, bold=bold)


def _draw_fallback_crest(painter: QPainter, size: int) -> None:
    """Circular golden-brass crest with three Ashina mitsu-domoe commas."""
    cx = size / 2.0
    cy = size / 2.0
    r = size * 0.45

    # Warm gold outer disc fill + deep ink border matching the reference emblem
    painter.setPen(QPen(QColor("#E3C47D"), max(1.3, size * 0.045)))
    painter.setBrush(QBrush(QColor("#D2A953")))
    painter.drawEllipse(QPointF(cx, cy), r, r)

    # Inner dark lacquer ring
    painter.setPen(QPen(QColor("#1A1511"), max(1.0, size * 0.04)))
    painter.setBrush(QBrush(QColor("#171310")))
    painter.drawEllipse(QPointF(cx, cy), r * 0.78, r * 0.78)

    # Three golden tomoe / comma motifs inside
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor("#E6C67A")))
    for angle in (0.0, 120.0, 240.0):
        painter.save()
        painter.translate(cx, cy)
        painter.rotate(angle)
        head_y = -r * 0.42
        painter.drawEllipse(QPointF(0, head_y), r * 0.16, r * 0.16)
        tail = QPainterPath()
        tail.moveTo(-r * 0.14, head_y)
        tail.cubicTo(-r * 0.12, head_y - r * 0.24, r * 0.26, head_y - r * 0.22, r * 0.34, head_y + r * 0.08)
        tail.cubicTo(r * 0.22, head_y - r * 0.04, r * 0.04, head_y + r * 0.06, -r * 0.02, head_y + r * 0.14)
        tail.closeSubpath()
        painter.drawPath(tail)
        painter.restore()

    painter.setBrush(QBrush(QColor("#E6C67A")))
    painter.drawEllipse(QPointF(cx, cy), r * 0.08, r * 0.08)


def load_app_logo_pixmap(size: int = 48) -> QPixmap:
    """Return the small gold Ashina crest used in the custom title bar."""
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

    _draw_fallback_crest(painter, size)

    painter.end()
    _LOGO_CACHE[size] = pm
    return pm


def load_wolf_hero_pixmap() -> Optional[QPixmap]:
    """Return the bundled Sekiro portrait for the detail-page hero crop."""
    img = _load_image_cached(ASSETS_DIR / "wolf_hero_fandom.png")
    if img is None:
        return None
    return QPixmap.fromImage(img)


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
    bg_hex: str = "#A22511",
    border_hex: str = "#E6A38A",
    text_hex: str = "#FAF0E0",
    size: int = 24,
) -> QPixmap:
    """Render a traditional circular Japanese hankō seal stamp with a kanji glyph."""
    key = (char, bg_hex, border_hex, text_hex, size)
    if key in _SEAL_CACHE:
        return _SEAL_CACHE[key]

    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)

    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)

    outer = QRectF(1.0, 1.0, size - 2.0, size - 2.0)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(QColor(bg_hex)))
    painter.drawEllipse(outer)

    painter.setPen(QColor(text_hex))
    painter.setFont(_make_calligraphy_font(int(size * 0.62), bold=True))
    painter.drawText(QRectF(0, -size * 0.03, size, size), Qt.AlignCenter, char[:1])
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
        if kind == "boss":
            p.setPen(pen)
            p.drawArc(QRectF(cx - s * 0.34, s * 0.12, s * 0.68, s * 0.44), 195 * 16, 150 * 16)
            p.drawEllipse(QPointF(cx, s * 0.56), s * 0.24, s * 0.24)
            p.setBrush(QBrush(QColor("#9B2514")))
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
        p.setPen(thin_pen)
        p.drawEllipse(QPointF(cx, cy), s * 0.30, s * 0.30)
        p.setBrush(QBrush(c))
        p.setPen(Qt.NoPen)
        for idx in range(6):
            ang = idx * (2.0 * math.pi / 6.0) - math.pi / 2.0
            bx = cx + s * 0.30 * math.cos(ang)
            by = cy + s * 0.30 * math.sin(ang)
            p.drawEllipse(QPointF(bx, by), s * 0.085, s * 0.085)
    elif kind == "posture":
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
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, s * 0.35), s * 0.15, s * 0.14)
        p.drawEllipse(QPointF(cx, s * 0.66), s * 0.23, s * 0.21)
        p.drawLine(QPointF(cx - s * 0.06, s * 0.16), QPointF(cx + s * 0.06, s * 0.16))
    elif kind == "sen":
        p.setPen(pen)
        p.drawEllipse(QPointF(cx, cy), s * 0.34, s * 0.34)
        hole = QRectF(cx - s * 0.11, cy - s * 0.11, s * 0.22, s * 0.22)
        p.drawRect(hole)
    elif kind == "emblem":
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
        p.setPen(pen)
        p.drawRoundedRect(QRectF(s * 0.20, s * 0.22, s * 0.60, s * 0.56), 2.5, 2.5)
        p.drawLine(QPointF(s * 0.32, s * 0.40), QPointF(s * 0.68, s * 0.40))
        p.drawLine(QPointF(s * 0.32, s * 0.58), QPointF(s * 0.60, s * 0.58))
    elif kind == "death":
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
    elif kind == "win_min":
        p.setPen(QPen(c, max(1.3, s * 0.08), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(s * 0.24, cy), QPointF(s * 0.76, cy))
    elif kind == "win_max":
        p.setPen(QPen(c, max(1.2, s * 0.08), Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52))
    elif kind == "win_restore":
        p.setPen(QPen(c, max(1.1, s * 0.075), Qt.SolidLine, Qt.SquareCap, Qt.MiterJoin))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(s * 0.20, s * 0.34, s * 0.44, s * 0.44))
        p.drawLine(QPointF(s * 0.34, s * 0.34), QPointF(s * 0.34, s * 0.22))
        p.drawLine(QPointF(s * 0.34, s * 0.22), QPointF(s * 0.78, s * 0.22))
        p.drawLine(QPointF(s * 0.78, s * 0.22), QPointF(s * 0.78, s * 0.66))
        p.drawLine(QPointF(s * 0.78, s * 0.66), QPointF(s * 0.64, s * 0.66))
    elif kind == "win_close":
        p.setPen(QPen(c, max(1.3, s * 0.085), Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(s * 0.26, s * 0.26), QPointF(s * 0.74, s * 0.74))
        p.drawLine(QPointF(s * 0.74, s * 0.26), QPointF(s * 0.26, s * 0.74))
    elif kind == "more_dots":
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        r = max(1.1, s * 0.075)
        for dx in (0.24, 0.50, 0.76):
            p.drawEllipse(QPointF(s * dx, cy), r, r)
    elif kind == "back_arrow":
        p.setPen(QPen(c, max(1.3, s * 0.095), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawLine(QPointF(s * 0.78, cy), QPointF(s * 0.22, cy))
        p.drawLine(QPointF(s * 0.44, s * 0.28), QPointF(s * 0.22, cy))
        p.drawLine(QPointF(s * 0.44, s * 0.72), QPointF(s * 0.22, cy))

    p.end()
    icon = QIcon(pm)
    _ICON_CACHE[key] = icon
    return icon


def _render_framed_portrait(
    filename: Optional[str],
    fallback_char: str,
    state: str,
    category: str,
    is_boss: bool,
    size: int,
    variant_badge: str = "",
) -> QPixmap:
    """Round watercolor-ink medallion matching the reference art.

    - Defeated: warm muted watercolor-ink portrait + circular vermilion "胜" (or ochre "忆"/"前") seal.
    - Undefeated: desaturated ink-sketch portrait, no seal.
    - Locked: soft grey silhouette disc + circular stone-grey "锁" seal.
    No hard concentric red/white border rings and no top-left square corner tags.
    """
    del category, is_boss, variant_badge
    defeated = state in ("defeated_consumed", "defeated_pending", "defeated", "defeated_prev_ng", "clean")
    locked = state == "locked_other_route"
    dpr = 2
    px_size = size * dpr
    pm = QPixmap(px_size, px_size)
    pm.fill(Qt.transparent)
    pm.setDevicePixelRatio(dpr)

    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)

    seal_box = max(26, int(size * 0.37)) if defeated else max(24, int(size * 0.34))
    disc = size - seal_box * 0.16
    frame_rect = QRectF(1.0, 1.0, disc, disc)

    img = _load_image_cached(PORTRAITS_DIR / filename) if filename else None
    clip = QPainterPath()
    clip.addEllipse(frame_rect)

    p.save()
    p.setClipPath(clip)
    if img is not None:
        target = int(disc * dpr)
        scaled = img.scaled(target, target, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        sx = max(0, (scaled.width() - target) // 2)
        excess_y = max(0, scaled.height() - target)
        if img.height() > img.width() * 1.15:
            sy = int(excess_y * 0.06)
        else:
            sy = int(excess_y * 0.22)
        sy = max(0, min(sy, excess_y))
        cropped = scaled.copy(sx, sy, target, target)
        if defeated:
            cropped = textures.watercolor_ink_plate(cropped)
            p.setOpacity(1.0)
        elif locked:
            cropped = textures.silhouette_plate(cropped)
            p.setOpacity(0.58)
        else:
            cropped = textures.duotone(cropped, QColor("#6E6760"), QColor("#E2D8C8"))
            p.setOpacity(0.62)
        p.drawImage(frame_rect, cropped)
        p.setOpacity(1.0)
    else:
        if not defeated:
            p.setOpacity(0.58 if locked else 0.62)
        plate = textures.silhouette_pixmap(fallback_char[:1], int(disc), tone="locked" if locked else "stone")
        p.drawPixmap(frame_rect, plate, QRectF(0, 0, plate.width(), plate.height()))
        p.setOpacity(1.0)

    # Whisper-soft radial parchment edge blend so medallions feel painted onto paper.
    edge_blend = QRadialGradient(frame_rect.center(), disc * 0.50)
    edge_blend.setColorAt(0.0, QColor(0, 0, 0, 0))
    edge_blend.setColorAt(0.86, QColor(0, 0, 0, 0))
    edge_blend.setColorAt(1.0, QColor(235, 213, 189, 72 if defeated else 120))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(edge_blend))
    p.drawEllipse(frame_rect)
    p.restore()

    p.setBrush(Qt.NoBrush)
    if defeated:
        is_pending = state in ("defeated_pending", "defeated_prev_ng")
        outer_rim = QColor(178, 136, 62, 180) if is_pending else QColor(214, 170, 84, 195)
        inner_rim = QColor("#8F6A2B") if is_pending else QColor("#A82414")
        p.setPen(QPen(outer_rim, 2.2))
        p.drawEllipse(frame_rect)
        p.setPen(QPen(inner_rim, 1.6))
        p.drawEllipse(frame_rect.adjusted(1.0, 1.0, -1.0, -1.0))
    else:
        p.setPen(QPen(QColor(110, 98, 84, 58), 0.9))
        p.drawEllipse(frame_rect)

    # Circular hanko status stamp overlapping bottom-right rim.
    seal_spec: Optional[Tuple[str, str]] = None
    if state in ("defeated_consumed", "defeated"):
        seal_spec = ("胜", "vermilion")
    elif state == "defeated_pending":
        seal_spec = ("忆", "brass")
    elif state == "locked_other_route":
        seal_spec = ("锁", "stone")
    elif state == "defeated_prev_ng":
        seal_spec = ("前", "brass")

    if seal_spec is not None:
        sb = seal_box
        seal_pm = textures.seal_pixmap(seal_spec[0], style=seal_spec[1], size=sb)
        p.drawPixmap(int(size - sb + 1), int(size - sb + 1), seal_pm)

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

    pm = _render_framed_portrait(
        filename=BOSS_PORTRAIT_FILES.get(boss_id),
        fallback_char=fallback_char,
        state=state,
        category=category,
        is_boss=True,
        size=size,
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


def get_item_icon(
    category: str,
    subcategory: str,
    raw_id: int,
    size: int = 20,
    name_cn: str = "",
    name_en: str = "",
) -> QIcon:
    """Return a Wiki PNG icon when mapped for this item, falling back to a vector icon."""
    from sekiro_manager.ui import item_art

    asset = item_art.resolve_item_asset(category, subcategory, raw_id, name_cn, name_en)
    if asset is not None:
        pm = item_art.get_item_illustration_pixmap(
            "bag", size=size, asset_file=asset
        )
        if not pm.isNull():
            return QIcon(pm)

    sub = subcategory or ""
    if "战斗记忆" in sub:
        return create_sekiro_icon("boss", size, "#9B2514")
    if "佛珠" in sub:
        return create_sekiro_icon("bead", size, "#8D4B40")
    if "降灵" in sub or "糖" in sub:
        return create_sekiro_icon("idol", size, "#796A45")
    if "恢复" in sub or "回生" in sub:
        return create_sekiro_icon("gourd", size, "#5A6E44")
    if "消耗" in sub or (raw_id & 0x0FFFFFFF) == 1000:
        return create_sekiro_icon("emblem", size, "#7C6A4A")
    if "秘籍" in sub or "情报" in sub or "书" in sub:
        return create_sekiro_icon("scroll", size, "#745B39")
    if "钱" in sub or "素材" in sub:
        return create_sekiro_icon("sen", size, "#9A742F")
    if category == "weapon":
        return create_sekiro_icon("katana", size, "#5F5140")
    if category == "armor":
        return create_sekiro_icon("seal", size, "#76654A")
    return create_sekiro_icon("bag", size, "#77664D")


def get_snapshot_icon(tag: str, source: str, pinned: bool, size: int = 34) -> QIcon:
    """Return a Sekiro circular seal QIcon for compatibility callers."""
    if pinned:
        pm = create_kanji_seal_pixmap("★", "#383126", "#C4B082", "#F5EBD4", size=size)
    elif source == "pre_restore" or "恢复前" in tag:
        pm = create_kanji_seal_pixmap("护", "#4D2120", "#C9736B", "#FFF4EE", size=size)
    elif source == "auto" or "自动" in tag:
        pm = create_kanji_seal_pixmap("佛", "#1A3E47", "#7EC0D1", "#EDF9FC", size=size)
    elif "Boss" in tag or "结局" in tag:
        pm = create_kanji_seal_pixmap("战", "#9B2514", "#DF7C70", "#FFF4EE", size=size)
    else:
        pm = create_kanji_seal_pixmap("存", "#262C33", "#9CA6B0", "#F0F2F5", size=size)
    return QIcon(pm)
