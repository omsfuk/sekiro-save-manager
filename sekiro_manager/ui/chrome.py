"""Custom painted Ashina window chrome, sumi-e parchment canvas, and brush controls."""

from __future__ import annotations

from collections import OrderedDict
from typing import Optional, Tuple

from PyQt5.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QFrame, QLabel, QLineEdit, QPushButton, QWidget

from sekiro_manager.ui import palette as P
from sekiro_manager.ui import textures as T
from sekiro_manager.ui.fonts import body_font, calligraphy_font
from sekiro_manager.ui.icons import load_art_pixmap


class _PaperCanvas(QWidget):
    """Full-window aged washi canvas with per-page sumi-e illustrations and ink perimeter."""

    _MAX_ART_CACHE = 24

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("PaperCanvas")
        self._page_mode: str = "library"
        self._scaled_art_cache: "OrderedDict[Tuple[str, str, int], QPixmap]" = OrderedDict()

    def set_page_mode(self, mode: str) -> None:
        if self._page_mode != mode:
            self._page_mode = mode
            self.update()

    def _get_scaled_art(self, asset_name: str, mode: str, target_dim: int) -> Optional[QPixmap]:
        if target_dim <= 0:
            return None
        key = (asset_name, mode, target_dim)
        cached = self._scaled_art_cache.get(key)
        if cached is not None:
            self._scaled_art_cache.move_to_end(key)
            return cached

        pixmap = load_art_pixmap(asset_name)
        if pixmap is None or pixmap.isNull():
            return None

        scaled = (
            pixmap.scaledToWidth(target_dim, Qt.SmoothTransformation)
            if mode == "w"
            else pixmap.scaledToHeight(target_dim, Qt.SmoothTransformation)
        )
        self._scaled_art_cache[key] = scaled
        self._scaled_art_cache.move_to_end(key)
        while len(self._scaled_art_cache) > self._MAX_ART_CACHE:
            self._scaled_art_cache.popitem(last=False)
        return scaled

    def _draw_scaled(
        self,
        painter: QPainter,
        asset_name: str,
        target_w: int,
        pos_fn,
        opacity: float = 1.0,
    ) -> None:
        scaled = self._get_scaled_art(asset_name, "w", target_w)
        if scaled is None or scaled.isNull():
            return
        x, y = pos_fn(scaled.width(), scaled.height())
        painter.save()
        painter.setOpacity(opacity)
        painter.drawPixmap(int(x), int(y), scaled)
        painter.restore()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        rect = self.rect()
        w, h = rect.width(), rect.height()

        T.paint_paper(painter, rect, 0)

        top_offset = 52  # Sit seamlessly just under the 58px lacquer title bar.
        if self._page_mode == "library":
            self._draw_scaled(
                painter,
                "library_castle_tr.png",
                min(460, int(w * 0.60)),
                lambda cw, _ch: (w - cw + 12, top_offset - 8),
                opacity=0.85,
            )
            scaled_m = self._get_scaled_art("library_maple_tl.png", "w", min(300, int(w * 0.40)))
            if scaled_m is not None and not scaled_m.isNull():
                painter.save()
                # Keep maple branch cleanly framed above 存档列表 without overlapping search bar.
                painter.setClipRect(QRect(0, 0, w, top_offset + 126))
                painter.setOpacity(0.95)
                painter.drawPixmap(-6, top_offset - 42, scaled_m)
                painter.restore()
            self._draw_scaled(
                painter,
                "library_wolf_bl.png",
                int(w * 0.96),
                lambda _ww, wh: (-28, h - wh + 14),
                opacity=0.95,
            )
        else:
            scaled = self._get_scaled_art("detail_hero_art.png", "h", 244)
            if scaled is not None and not scaled.isNull():
                painter.save()
                # Clip right at the tab baseline so Wolf rests directly on top of the tab rule.
                painter.setClipRect(QRect(0, 0, w, top_offset + 148 + 47))
                painter.setOpacity(0.96)
                painter.drawPixmap(w - scaled.width() + 24, top_offset - 16, scaled)
                painter.restore()
            self._draw_scaled(
                painter,
                "detail_maple_br.png",
                min(155, int(w * 0.21)),
                lambda mw, mh: (w - mw + 6, h - mh + 6),
                opacity=0.88,
            )

        T.draw_ink_frame(painter, rect)
        painter.end()


class _StatusDot(QWidget):
    """Circular indicator dot next to '游戏状态：未运行'."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._color = QColor("#8E8376")
        self.setFixedSize(12, 16)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_color(self, color: QColor) -> None:
        self._color = color
        self.update()

    def paintEvent(self, event) -> None:
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        p.setBrush(self._color)
        p.drawEllipse(QPointF(self.width() / 2.0, self.height() / 2.0 + 0.5), 4.4, 4.4)
        p.end()


class _BrandTitleLabel(QLabel):
    """Bold ink-weighted calligraphy brand title for the top lacquer bar."""

    def __init__(self, text: str = "苇名藏书阁", parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("BrandTitle")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setMinimumSize(142, 36)

    def paintEvent(self, event) -> None:
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        T.paint_display_text(
            p,
            QRectF(self.rect()),
            self.text(),
            29,
            P.LACQUER_INK,
            align=int(Qt.AlignLeft | Qt.AlignVCenter),
            ink_bold=True,
        )
        p.end()


class _AshinaBannerFrame(QFrame):
    """Flush top lacquer bar with Ashina crest, brand calligraphy, game status and window controls."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._drag_origin: Optional[QPoint] = None
        self._window_origin: Optional[QPoint] = None

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and not self.window().isMaximized():
            self._drag_origin = event.globalPos()
            self._window_origin = self.window().frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.LeftButton:
            self.window().move(self._window_origin + event.globalPos() - self._drag_origin)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_origin = None
        self._window_origin = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.window()._toggle_window_state()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect()
        painter.fillRect(rect.adjusted(0, 0, 0, -6), QColor(P.LACQUER))
        T.draw_lacquer_bottom_edge(painter, rect)
        painter.end()


class _BrushTitleLabel(QLabel):
    """Calligraphy title with a slanted crimson brush slash on the left and optional brush underline."""

    def __init__(
        self,
        text: str = "",
        font_size: int = 38,
        with_underline: bool = False,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(text, parent)
        self._font_size = font_size
        self._with_underline = with_underline
        self.setMinimumHeight(int(font_size * 1.35) + (12 if with_underline else 4))
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def sizeHint(self) -> QSize:
        fm = QFontMetrics(calligraphy_font(self._font_size))
        w = fm.horizontalAdvance(self.text()) + 34
        h = int(self._font_size * 1.35) + (12 if self._with_underline else 4)
        return QSize(max(120, w), h)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)

        slash_w = 18.0
        T.draw_title_slash(painter, 0, 4, self._font_size * 0.92, P.VERMILION)

        text_rect = QRectF(slash_w, 0, self.width() - slash_w, self._font_size * 1.25)
        drawn_w = T.paint_display_text(
            painter,
            text_rect,
            self.text(),
            self._font_size,
            P.INK,
            align=int(Qt.AlignLeft | Qt.AlignVCenter),
        )
        if self._with_underline:
            rule_w = max(drawn_w + 18, 175.0)
            T.draw_brush_underline(painter, 6, text_rect.bottom() + 2, min(rule_w, self.width() - 12), P.VERMILION)
        painter.end()


class _BrushActionButton(QPushButton):
    """Organic vermilion brush-slab primary action button ('快速备份')."""

    def __init__(self, text: str = "快速备份", parent: Optional[QWidget] = None) -> None:
        super().__init__(text, parent)
        self.setObjectName("PrimaryGoldBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(192, 52)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        color = P.VERMILION_BRIGHT if self.underMouse() else P.VERMILION
        if self.isDown():
            color = P.VERMILION_DEEP
        slab = T.brush_band(w, h, color, seed=11, torn_edges=True, dry_end=True, bristles=True)
        painter.drawPixmap(0, 0, slab)

        icon_size = 19
        font = calligraphy_font(26)
        painter.setFont(font)
        fm = QFontMetrics(font)
        tw = fm.horizontalAdvance(self.text())
        total_w = icon_size + 8 + tw
        start_x = (w - total_w) / 2.0
        icon_rect = QRectF(start_x, (h - icon_size) / 2.0, icon_size, icon_size)
        T.draw_book_icon(painter, icon_rect, QColor("#FAF0DE"))

        T.paint_display_text(
            painter,
            QRectF(start_x + icon_size + 8, 0, tw + 8, h - 2),
            self.text(),
            26,
            QColor("#FAF0DE"),
            align=int(Qt.AlignLeft | Qt.AlignVCenter),
            ink_bold=True,
        )
        painter.end()


class _SearchLineEdit(QLineEdit):
    """Search box with crisp vector magnifying glass and embedded filter button."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("SearchEdit")
        self.setFixedHeight(36)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        T.draw_search_icon(painter, QRectF(9, (self.height() - 16) / 2.0, 16, 16), P.INK_MUTED)
        painter.end()


class _HeroMetaRow(QWidget):
    """Metadata row below detail hero title: [calendar] time | [pin] location [tag pill]."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._time_text: str = ""
        self._loc_text: str = ""
        self._tag_text: str = ""
        self.setFixedHeight(28)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)

    def set_meta(self, time_text: str, loc_text: str, tag_text: str) -> None:
        self._time_text = time_text
        self._loc_text = loc_text
        self._tag_text = tag_text
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)

        font = body_font(14)
        painter.setFont(font)
        fm = QFontMetrics(font)
        h = self.height()
        x = 20.0

        if self._time_text:
            T.draw_calendar_icon(painter, QRectF(x, (h - 15) / 2.0, 15, 15), P.INK_SOFT)
            x += 19
            painter.setPen(P.INK_SOFT)
            tw = fm.horizontalAdvance(self._time_text)
            painter.drawText(QRectF(x, 0, tw + 2, h), int(Qt.AlignLeft | Qt.AlignVCenter), self._time_text)
            x += tw + 10

        if self._loc_text:
            if self._time_text:
                painter.setPen(QPen(QColor(115, 95, 72, 130), 1.0))
                painter.drawLine(QPointF(x, 6), QPointF(x, h - 6))
                x += 10
            T.draw_pin_icon(painter, QRectF(x, (h - 15) / 2.0, 15, 15), P.INK_SOFT)
            x += 18
            painter.setPen(P.INK_SOFT)
            lw = fm.horizontalAdvance(self._loc_text)
            painter.drawText(QRectF(x, 0, lw + 2, h), int(Qt.AlignLeft | Qt.AlignVCenter), self._loc_text)
            x += lw + 10

        if self._tag_text:
            tag_font = body_font(12, bold=True)
            tfm = QFontMetrics(tag_font)
            painter.setFont(tag_font)
            cw = tfm.horizontalAdvance(self._tag_text) + 16
            chip = QRectF(x, (h - 24) / 2.0, cw, 24)
            painter.setBrush(QColor("#DFC3A0"))
            painter.setPen(QPen(QColor("#A58967"), 0.9))
            painter.drawRoundedRect(chip, 1.5, 1.5)
            painter.setPen(QColor("#3A2A1B"))
            painter.drawText(chip, int(Qt.AlignCenter), self._tag_text)

        painter.end()


class _DetailHeroFrame(QFrame):
    """Transparent detail header (artwork is painted seamlessly on the underlying paper canvas)."""

    def paintEvent(self, event) -> None:
        del event
