"""Inventory tab widgets: brush filter pills, search edit, gallery delegate, numeric table item."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPen
from PyQt5.QtWidgets import (
    QLineEdit,
    QPushButton,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QTableWidgetItem,
    QWidget,
)

from sekiro_manager.ui import palette as P
from sekiro_manager.ui import textures as T
from sekiro_manager.ui.fonts import body_font, calligraphy_font
from sekiro_manager.ui.item_art import get_item_pixmap_for_item

ITEM_ROW_ROLE = Qt.UserRole + 2


class _BrushFilterButton(QPushButton):
    """Brush-slab checkable filter pill for the inventory and boss toolbars."""

    def __init__(self, label: str, section_key: str, seed: int = 7, parent: Optional[QWidget] = None) -> None:
        super().__init__(label, parent)
        self.section_key = section_key
        self._seed = seed
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        fm = QFontMetrics(body_font(12, bold=True))
        self.setFixedSize(max(62, fm.horizontalAdvance(label) + 24), 28)

    def paintEvent(self, event) -> None:
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        w, h = self.width(), self.height()
        if self.isChecked():
            slab = T.brush_band(w, h, P.VERMILION, seed=self._seed, torn_edges=True, dry_end=True, bristles=False)
            p.drawPixmap(0, 0, slab)
            p.setFont(body_font(12, bold=True))
            p.setPen(QColor("#FAF0DE"))
        else:
            fill = QColor(250, 240, 224, 175 if self.underMouse() else 120)
            border = P.VERMILION if self.underMouse() else QColor(140, 116, 88, 155)
            p.setBrush(fill)
            p.setPen(QPen(border, 1.0))
            p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 2.0, 2.0)
            p.setFont(body_font(12))
            p.setPen(P.VERMILION if self.underMouse() else P.INK_SOFT)
        p.drawText(QRectF(0, 0, w, h - 1), int(Qt.AlignCenter), self.text())
        p.end()


class _ItemSearchLineEdit(QLineEdit):
    """Inventory search field with crisp vector magnifying glass."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ItemSearchEdit")
        self.setFixedHeight(28)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        p = QPainter(self)
        T.draw_search_icon(p, QRectF(8, (self.height() - 14) / 2.0, 14, 14), P.INK_MUTED)
        p.end()


class _ItemGalleryDelegate(QStyledItemDelegate):
    """Virtual delegate painting sumi-e Wiki-illustrated item cards at zero widget overhead."""

    CARD_HEIGHT = 160

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._card_width: int = 224

    def set_card_width(self, width: int) -> None:
        self._card_width = max(168, int(width))

    def sizeHint(self, option: QStyleOptionViewItem, index) -> QSize:
        del option, index
        return QSize(self._card_width, self.CARD_HEIGHT)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        payload = index.data(ITEM_ROW_ROLE)
        if payload is None:
            super().paint(painter, option, index)
            return

        item, loc_short, sub_label = payload
        hovered = bool(option.state & QStyle.State_MouseOver)
        card = QRectF(option.rect).adjusted(4.0, 3.0, -4.0, -7.0)
        w, h = card.width(), card.height()
        if w < 40 or h < 40:
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        # Aged parchment card surface + inner hairline
        bg = QColor(251, 243, 230, 182 if hovered else 134)
        border = QColor(P.VERMILION) if hovered else QColor(145, 122, 92, 175)
        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(card, 2.5, 2.5)
        painter.setBrush(Qt.NoBrush)
        painter.setPen(QPen(QColor(175, 148, 108, 72), 0.8))
        painter.drawRoundedRect(card.adjusted(3.0, 3.0, -3.0, -3.0), 1.5, 1.5)

        # Location seal top-left
        pill = QRectF(card.left() + 8, card.top() + 8, 34, 18)
        painter.setBrush(QColor("#E3CBB0"))
        painter.setPen(QPen(QColor("#AC906D"), 0.8))
        painter.drawRoundedRect(pill, 1.5, 1.5)
        painter.setFont(body_font(10, bold=True))
        painter.setPen(P.INK_SOFT)
        painter.drawText(pill, int(Qt.AlignCenter), loc_short)

        # Quantity stamp top-right
        painter.setFont(calligraphy_font(18, italic=True))
        painter.setPen(QColor("#A22511"))
        painter.drawText(
            QRectF(card.right() - 68, card.top() + 7, 58, 22),
            int(Qt.AlignRight | Qt.AlignVCenter),
            f"×{item.quantity}",
        )

        # Centered Wiki/sumi-e illustration (rendered/cached lazily on first visible paint)
        art_size = 82
        pm = get_item_pixmap_for_item(item, size=art_size)
        painter.drawPixmap(int(card.left() + (w - art_size) / 2.0), int(card.top() + 14), pm)

        # Calligraphy name + subcategory
        name = item.name_cn.replace("·", "•").replace("・", "•")
        name_font = calligraphy_font(18)
        nfm = QFontMetrics(name_font)
        elided_name = nfm.elidedText(name, Qt.ElideRight, max(40, int(w - 16)))
        name_color = P.INK if item.is_known else P.INK_MUTED
        T.paint_display_text(
            painter,
            QRectF(card.left() + 8, card.top() + 99, w - 16, 26),
            elided_name,
            18,
            name_color,
            align=int(Qt.AlignCenter),
            ink_bold=False,
        )

        sub_font = body_font(11)
        sfm = QFontMetrics(sub_font)
        elided_sub = sfm.elidedText(sub_label, Qt.ElideRight, max(40, int(w - 16)))
        painter.setFont(sub_font)
        painter.setPen(P.INK_MUTED)
        painter.drawText(QRectF(card.left() + 8, card.top() + 126, w - 16, 20), int(Qt.AlignCenter), elided_sub)
        painter.restore()


class _IntTableItem(QTableWidgetItem):
    """Numeric QTableWidgetItem so Quantity sorts numerically (9 < 100)."""

    def __init__(self, value: int) -> None:
        super().__init__(str(value))
        self._num = int(value)

    def __lt__(self, other: QTableWidgetItem) -> bool:
        if isinstance(other, _IntTableItem):
            return self._num < other._num
        return super().__lt__(other)
