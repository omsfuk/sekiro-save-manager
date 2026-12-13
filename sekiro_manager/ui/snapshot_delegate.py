"""Snapshot rows painted as ink-wash picture cards matching the Ashina design."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from PyQt5.QtCore import QPointF, QRect, QRectF, QSize, Qt
from PyQt5.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PyQt5.QtWidgets import QStyle, QStyleOptionViewItem, QStyledItemDelegate

from sekiro_manager.parser.idol_db import default_idol_picture_for_area
from sekiro_manager.ui import palette as P
from sekiro_manager.ui import textures as T
from sekiro_manager.ui.fonts import body_font, calligraphy_font
from sekiro_manager.ui.icons import load_idol_pixmap, load_scene_pixmap

# --- Region palette ----------------------------------------------------------------
REGION_COLORS: Dict[str, str] = {name: color.name() for name, color in P.REGION_INK.items()}

REGION_FALLBACK_COLOR = P.REGION_INK_FALLBACK.name()

BOSS_COLOR = P.VERMILION.name()
ELITE_COLOR = P.WARNING.name()
BOSS_INNER_COLOR = P.BRASS.name()


def region_color(region: str) -> QColor:
    """Return the ink tint for a region name."""
    return P.region_ink(region)


def boss_color(boss_name: str, kind: Optional[str] = None) -> QColor:
    """Return the accent colour for a boss/elite label."""
    if "心中" in boss_name:
        return QColor(BOSS_INNER_COLOR)
    if kind == "elite":
        return QColor(ELITE_COLOR)
    return QColor(BOSS_COLOR)


# --- Scene helpers -----------------------------------------------------------------

_SCENE_SCALED_CACHE: "OrderedDict[Tuple[object, int, int, bool], QPixmap]" = OrderedDict()

_REGION_MOTIF: Dict[str, str] = {
    "苇名城 城邑": "torii",
    "平田宅邸": "torii",
    "苇名城 主城": "castle",
    "苇名城 贮水城区": "water",
    "金刚山 仙峰寺": "temple",
    "坠落之谷": "valley",
    "地牢 / 弃牢": "dungeon",
    "苇名之底": "forest",
    "源之宫": "palace",
    "稀世强者连战": "duel",
}


def _motif_for(region: str) -> str:
    if not region:
        return "torii"
    if region in _REGION_MOTIF:
        return _REGION_MOTIF[region]
    for name, motif in _REGION_MOTIF.items():
        if name and (name in region or region in name):
            return motif
    return "torii"


def _scene_for_card(
    region: str,
    width: int,
    height: int,
    selected: bool,
    idol_picture_id: int = 0,
    world_tod: int = 0,
) -> Optional[QPixmap]:
    """Scale and blend the official Sculptor's Idol photo (or sumi-e fallback) for a snapshot card."""
    pid = int(idol_picture_id or 0) or default_idol_picture_for_area(region)
    tod = max(0, min(3, int(world_tod or 0)))
    raw_idol = load_idol_pixmap(pid, tod=tod) if pid else None
    is_official = raw_idol is not None and not raw_idol.isNull()
    if is_official:
        art_key: object = ("idol", pid, tod)
        raw = raw_idol
    else:
        motif = _motif_for(region)
        art_key = ("motif", motif)
        raw = load_scene_pixmap(motif)
    if raw is None or raw.isNull():
        return None

    key = (art_key, width, height, selected)
    cached = _SCENE_SCALED_CACHE.get(key)
    if cached is not None:
        _SCENE_SCALED_CACHE.move_to_end(key)
        return cached

    scaled = raw.scaled(width, height, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
    sx = max(0, (scaled.width() - width) * 2 // 3 if is_official else scaled.width() - width)
    sy = max(0, (scaled.height() - height) // 2)
    cropped = scaled.copy(sx, sy, width, height)

    if selected:
        if is_official:
            # Keep the real Idol photograph recognizable while harmonizing with the warm crimson card.
            tinted = QPixmap(cropped)
            tp = QPainter(tinted)
            tp.fillRect(QRect(0, 0, width, height), QColor(72, 14, 10, 108))
            tp.end()
            cropped = tinted
        else:
            img = cropped.toImage().convertToFormat(QImage.Format_ARGB32)
            dark_img = T.duotone(img, QColor("#170504"), QColor("#3E0C07"))
            cropped = QPixmap.fromImage(dark_img)

    # Smooth left-edge dissolve so there is zero seam against the text area.
    out = QPixmap(width, height)
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.drawPixmap(0, 0, cropped)
    p.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    mask = QLinearGradient(0, 0, width, 0)
    mask.setColorAt(0.0, QColor(0, 0, 0, 0))
    mask.setColorAt(0.28, QColor(0, 0, 0, 115))
    mask.setColorAt(0.60, QColor(0, 0, 0, 235))
    mask.setColorAt(1.0, QColor(0, 0, 0, 255))
    p.fillRect(QRect(0, 0, width, height), QBrush(mask))
    p.end()

    _SCENE_SCALED_CACHE[key] = out
    _SCENE_SCALED_CACHE.move_to_end(key)
    while len(_SCENE_SCALED_CACHE) > 96:
        _SCENE_SCALED_CACHE.popitem(last=False)
    return out


# --- Row model ---------------------------------------------------------------------


@dataclass
class SnapshotRow:
    """Snapshot metadata needed to paint one card."""

    title: str
    tag: str
    time: str
    journey: str
    location: str = ""
    boss: str = ""
    boss_kind: Optional[str] = None
    playtime: str = ""
    stats: str = ""
    note: str = ""
    pinned: bool = False
    anchored: bool = False
    idol_name: str = ""
    idol_picture_id: int = 0
    world_tod: int = 0

    def compact_time(self) -> str:
        """Shorter time label: drops current year, keeps other years."""
        text = (self.time or "").strip()
        if not text:
            return ""
        try:
            from datetime import datetime

            dt = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
        except Exception:
            return text
        now = datetime.now()
        if dt.year == now.year:
            return dt.strftime("%m-%d %H:%M")
        return dt.strftime("%Y-%m-%d")

    def display_time_short(self) -> str:
        """Full date without seconds (``YYYY-MM-DD HH:MM``) matching the reference."""
        text = (self.time or "").strip()
        if not text:
            return ""
        try:
            from datetime import datetime

            dt = datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
            return dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return text[:16] if len(text) >= 16 else text

    def detail_line(self) -> str:
        parts = [part for part in (self.compact_time(), self.journey, self.playtime) if part]
        return " · ".join(parts)

    def plain_text(self) -> str:
        """Full fallback text; search and accessibility depend on it."""
        prefix = "★ " if self.pinned else ""
        head = [self.title]
        meta = [part for part in (self.compact_time(), self.location, self.journey) if part]
        labels = [part for part in (self.tag, self.boss) if part]
        tail = [part for part in (self.stats, self.playtime, self.note) if part]
        lines = [prefix + " · ".join(head + labels)]
        if meta:
            lines.append(" · ".join(meta))
        if tail:
            lines.append(" · ".join(tail))
        return "\n".join(lines)


SNAPSHOT_ROW_ROLE = Qt.UserRole + 1
PLACEHOLDER_ROLE = Qt.UserRole + 20


# --- Delegate ----------------------------------------------------------------------


class SnapshotItemDelegate(QStyledItemDelegate):
    """Paint compact 2-line ink-wash save cards with right-side sumi-e scenery."""

    PAD_X = 20
    PAD_Y = 14
    MIN_HEIGHT = 98
    TAG_HEIGHT = 24
    PINNED_MARK = "★"

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._title_font = calligraphy_font(28)
        self._detail_font = body_font(13)
        self._tag_font = body_font(11, bold=True)

    # -- metrics ---------------------------------------------------------------

    def _wrap(self, text: str, font: QFont, width: int) -> int:
        if not text or width <= 0:
            return 0
        metrics = QFontMetrics(font)
        lines = 1
        used = 0
        for char in text:
            advance = metrics.horizontalAdvance(char)
            if used + advance > width:
                lines += 1
                used = advance
            else:
                used += advance
        return lines

    def _measure_lines(self, row: SnapshotRow, width: int) -> int:
        """Estimate content lines so narrow panels expand height cleanly."""
        text_width = max(60, width - self.PAD_X * 2)
        lines = self._wrap(("★ " if row.pinned else "") + row.title, self._title_font, text_width)
        meta = " · ".join(part for part in (row.display_time_short(), row.location, row.tag) if part)
        lines += self._wrap(meta, self._detail_font, text_width)
        if row.boss:
            lines += self._wrap(row.boss, self._tag_font, text_width)
        if row.note:
            lines += self._wrap(row.note, self._detail_font, text_width)
        return max(1, lines)

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        row = index.data(SNAPSHOT_ROW_ROLE)
        if not isinstance(row, SnapshotRow):
            return super().sizeHint(option, index)
        width = max(option.rect.width(), 220)
        title_h = QFontMetrics(self._title_font).height()
        detail_h = QFontMetrics(self._detail_font).height()
        height = self.PAD_Y * 2 + title_h + 8 + max(detail_h, self.TAG_HEIGHT)
        return QSize(width, max(self.MIN_HEIGHT, height))

    # -- painting --------------------------------------------------------------

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        row = index.data(SNAPSHOT_ROW_ROLE)
        if not isinstance(row, SnapshotRow):
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        selected = bool(option.state & QStyle.State_Selected)
        hovered = bool(option.state & QStyle.State_MouseOver)
        card = option.rect.adjusted(3, 2, -3, -3)

        self._paint_card_body(painter, card, selected, hovered)
        self._paint_art(painter, card, row, selected)
        self._paint_card_border(painter, card, selected, hovered)
        self._paint_text(painter, card, row, selected)

        painter.restore()

    def _paint_card_body(self, painter: QPainter, card: QRect, selected: bool, hovered: bool) -> None:
        rounded = QPainterPath()
        rounded.addRoundedRect(QRectF(card), 2.0, 2.0)
        if selected:
            grad = QLinearGradient(card.left(), card.top(), card.right(), card.bottom())
            grad.setColorAt(0.0, QColor("#72170B"))
            grad.setColorAt(0.50, QColor("#982515"))
            grad.setColorAt(1.0, QColor("#B9442A"))
            painter.fillPath(rounded, QBrush(grad))

            # Mottled warm ember glow behind the castle silhouette & subtle ink vignette.
            painter.save()
            painter.setClipPath(rounded)
            ember = QRadialGradient(
                card.left() + card.width() * 0.76,
                card.top() + card.height() * 0.44,
                max(card.width() * 0.45, 90.0),
            )
            ember.setColorAt(0.0, QColor(218, 92, 52, 85))
            ember.setColorAt(0.55, QColor(186, 54, 28, 35))
            ember.setColorAt(1.0, QColor(120, 22, 12, 0))
            painter.fillRect(card, QBrush(ember))

            vignette = QLinearGradient(card.left(), card.top(), card.left(), card.bottom())
            vignette.setColorAt(0.0, QColor(28, 6, 4, 24))
            vignette.setColorAt(0.55, QColor(28, 6, 4, 0))
            vignette.setColorAt(1.0, QColor(22, 5, 3, 55))
            painter.fillRect(card, QBrush(vignette))
            painter.restore()
        else:
            bg = QColor(248, 238, 224, 148 if hovered else 96)
            painter.fillPath(rounded, bg)

    def _paint_card_border(self, painter: QPainter, card: QRect, selected: bool, hovered: bool) -> None:
        if selected:
            # Multi-pass luminous warm gold border matching reference glow.
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(232, 188, 86, 85), 5.0))
            painter.drawRoundedRect(QRectF(card).adjusted(-0.5, -0.5, 0.5, 0.5), 2.5, 2.5)
            painter.setPen(QPen(QColor(238, 198, 104, 155), 2.6))
            painter.drawRoundedRect(QRectF(card).adjusted(0.2, 0.2, -0.2, -0.2), 2.0, 2.0)
            painter.setPen(QPen(QColor("#E6BD5A"), 1.4))
            painter.drawRoundedRect(QRectF(card).adjusted(0.8, 0.8, -0.8, -0.8), 1.8, 1.8)
        else:
            border_color = QColor(P.VERMILION) if hovered else QColor(138, 114, 86, 190)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(border_color, 1.0))
            painter.drawRoundedRect(QRectF(card).adjusted(0.5, 0.5, -0.5, -0.5), 2.0, 2.0)

    def _paint_art(self, painter: QPainter, card: QRect, row: SnapshotRow, selected: bool) -> None:
        art_w = min(int(card.width() * 0.48), 320)
        art_w = max(art_w, min(140, card.width() // 2))
        art = QRect(card.right() - art_w, card.top() + 1, art_w, card.height() - 2)
        if art.width() < 24:
            return

        scene = _scene_for_card(
            row.location, art.width(), art.height(), selected, row.idol_picture_id, row.world_tod
        )
        if scene is None:
            return

        painter.save()
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(card).adjusted(1, 1, -1, -1), 2.0, 2.0)
        painter.setClipPath(clip)
        painter.setOpacity(0.94 if selected else 0.90)
        painter.drawPixmap(art.topLeft(), scene)
        painter.restore()

    def _paint_text(self, painter: QPainter, card: QRect, row: SnapshotRow, selected: bool) -> None:
        left = card.left() + self.PAD_X
        text_right = card.left() + int(card.width() * 0.74)
        text_right = max(left + 120, min(text_right, card.right() - 24))
        width = text_right - left

        title_color = QColor("#FFF7E6") if selected else P.INK
        meta_color = QColor(255, 240, 218, 238) if selected else P.INK_SOFT

        title = row.title.replace("·", "•").replace("・", "•")
        title_metrics = QFontMetrics(self._title_font)
        title_rect = QRectF(left, card.top() + self.PAD_Y - 3, width, title_metrics.height() + 3)
        T.paint_display_text(
            painter,
            title_rect,
            title_metrics.elidedText(title, Qt.ElideRight, int(width)),
            28,
            title_color,
            ink_bold=True,
        )

        row_y = title_rect.bottom() + 6
        row_h = max(QFontMetrics(self._detail_font).height(), self.TAG_HEIGHT)
        detail_metrics = QFontMetrics(self._detail_font)
        painter.setFont(self._detail_font)
        x = float(left)

        date_str = row.display_time_short()
        if date_str:
            icon_rect = QRectF(x, row_y + (row_h - 14) / 2, 14, 14)
            T.draw_calendar_icon(painter, icon_rect, meta_color)
            x += 18
            painter.setPen(meta_color)
            dw = detail_metrics.horizontalAdvance(date_str)
            painter.drawText(QRectF(x, row_y, dw + 2, row_h), int(Qt.AlignLeft | Qt.AlignVCenter), date_str)
            x += dw + 10

        base_loc = (row.location or "").strip()
        idol_str = (row.idol_name or "").strip()
        if base_loc and idol_str and idol_str not in base_loc and base_loc not in idol_str:
            loc_str = f"{base_loc} · {idol_str}"
        else:
            loc_str = base_loc or idol_str
        if loc_str:
            if date_str:
                sep_color = QColor(255, 232, 200, 130) if selected else QColor(120, 100, 78, 135)
                painter.setPen(QPen(sep_color, 1.0))
                painter.drawLine(QPointF(x, row_y + 4), QPointF(x, row_y + row_h - 4))
                x += 10
            pin_rect = QRectF(x, row_y + (row_h - 14) / 2, 14, 14)
            T.draw_pin_icon(painter, pin_rect, meta_color)
            x += 17
            avail = max(40.0, text_right - x - 75)
            shown_loc = detail_metrics.elidedText(loc_str, Qt.ElideRight, int(avail))
            lw = detail_metrics.horizontalAdvance(shown_loc)
            painter.setPen(meta_color)
            painter.drawText(QRectF(x, row_y, lw + 2, row_h), int(Qt.AlignLeft | Qt.AlignVCenter), shown_loc)
            x += lw + 10

        # Inline chips: optional anchor badge ahead of tag and boss chips
        tag = (row.tag or "").strip()
        boss = (row.boss or "").strip()
        chip_y = row_y + (row_h - self.TAG_HEIGHT) / 2
        tag_metrics = QFontMetrics(self._tag_font)
        painter.setFont(self._tag_font)
        chips = []
        if row.anchored:
            chips.append(("锚定", "anchor"))
        chips.extend(((tag, "tag"), (boss, "boss")))
        for text, kind in chips:
            if not text or x >= text_right - 36:
                continue
            if kind == "boss" and tag and text in row.title:
                continue
            label = tag_metrics.elidedText(text, Qt.ElideRight, int(max(30, text_right - x - 14)))
            chip_w = tag_metrics.horizontalAdvance(label) + 16
            chip = QRectF(x, chip_y, chip_w, self.TAG_HEIGHT)
            if kind == "anchor":
                if selected:
                    fill = QColor("#F5DE9E")
                    ink = QColor("#2B180D")
                    border = QColor("#C49A4A")
                else:
                    fill = QColor("#3A2814")
                    ink = QColor("#F0D594")
                    border = QColor("#C49A4A")
            elif selected:
                fill = QColor("#E9D2A8")
                ink = QColor("#2B180D")
                border = QColor("#B8935B")
            elif kind == "boss":
                fill = QColor("#F3DFCC")
                ink = QColor(P.VERMILION)
                border = QColor(155, 37, 20, 130)
            else:
                fill = QColor("#DFC3A0")
                ink = QColor("#3A2A1B")
                border = QColor("#A58967")
            painter.setBrush(fill)
            painter.setPen(QPen(border, 0.9))
            painter.drawRoundedRect(chip, 1.5, 1.5)
            painter.setPen(ink)
            painter.drawText(chip, int(Qt.AlignCenter), label)
            x += chip_w + 6
