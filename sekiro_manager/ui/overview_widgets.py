"""Character overview tab illustrated scroll cards and shinobi ledger strip."""

from __future__ import annotations

from typing import List, Optional

from PyQt5.QtCore import QRect, QRectF, Qt
from PyQt5.QtGui import QColor, QFontMetrics, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import QFrame, QLabel, QSizePolicy, QWidget

from sekiro_manager.ui import palette as P
from sekiro_manager.ui import textures as T
from sekiro_manager.ui.fonts import body_font, calligraphy_font
from sekiro_manager.ui.item_art import get_item_illustration_pixmap


class _HeroStatCard(QFrame):
    """Upper-row illustrated character scroll card with brush progress bar."""

    def __init__(
        self,
        title: str,
        art_kind: str,
        bar_hex: str = "#9B2514",
        asset_file: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("HeroStatCard")
        self._title = title
        self._art_kind = art_kind
        self._bar_color = QColor(bar_hex)
        self._value = "-"
        self._sub = ""
        self._ratio_pct: Optional[int] = None
        self._pixmap = get_item_illustration_pixmap(art_kind, size=68, tint=bar_hex, asset_file=asset_file)
        self.setFixedHeight(180)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        # Labels queried by unit tests
        self.title_lbl = QLabel(title, self)
        self.value_lbl = QLabel("-", self)
        self.sub_lbl = QLabel("", self)
        for lbl in (self.title_lbl, self.value_lbl, self.sub_lbl):
            lbl.hide()

    def set_data(self, value: str, sub: str, ratio_pct: Optional[int] = None) -> None:
        self._value = value
        self._sub = sub
        self._ratio_pct = None if ratio_pct is None else max(0, min(100, int(ratio_pct)))
        self.value_lbl.setText(value)
        self.sub_lbl.setText(sub)
        self.update()

    def paintEvent(self, event) -> None:
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        bg = QColor(250, 241, 228, 178 if self.underMouse() else 142)
        border = QColor(P.VERMILION) if self.underMouse() else QColor(142, 118, 88, 185)
        p.setBrush(bg)
        p.setPen(QPen(border, 1.0))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 2.5, 2.5)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(175, 148, 108, 82), 0.9))
        p.drawRoundedRect(QRectF(4.0, 4.0, w - 8.0, h - 8.0), 1.5, 1.5)

        p.drawPixmap(int((w - 68) / 2.0), 8, self._pixmap)
        T.paint_display_text(
            p, QRectF(10, 76, w - 20, 24), self._title, 18, P.INK_SOFT, align=int(Qt.AlignCenter), ink_bold=False
        )
        T.paint_display_text(
            p, QRectF(10, 101, w - 20, 34), self._value, 26, P.INK, align=int(Qt.AlignCenter), ink_bold=True
        )

        bx, by, bw, bh = 18.0, 139.0, max(20.0, w - 36.0), 8.0
        p.setBrush(QColor(122, 100, 66, 40))
        p.setPen(QPen(QColor(150, 128, 96, 130), 0.8))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), 1.5, 1.5)
        ratio = (self._ratio_pct or 0) / 100.0
        fill_w = int(bw * ratio)
        if fill_w > 0:
            slab = T.brush_band(
                max(10, fill_w), 10, self._bar_color, seed=sum(ord(c) for c in self._title), torn_edges=True, dry_end=False, bristles=False
            )
            p.drawPixmap(int(bx), int(by - 1), slab)

        p.setFont(body_font(10))
        p.setPen(P.INK_MUTED)
        sub_elided = QFontMetrics(p.font()).elidedText(self._sub, Qt.ElideRight, max(40, int(w - 20)))
        p.drawText(QRectF(10, 152, w - 20, 20), int(Qt.AlignCenter), sub_elided)
        p.end()


class _LedgerStatCard(QFrame):
    """Lower-row antique ledger card with illustration, corner brackets & faint kanji stamp."""

    def __init__(
        self,
        title: str,
        art_kind: str,
        watermark_char: str = "",
        asset_file: Optional[str] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("LedgerStatCard")
        self._title = title
        self._watermark = watermark_char[:1]
        self._value = "-"
        self._sub = ""
        self._pixmap = get_item_illustration_pixmap(art_kind, size=54, asset_file=asset_file)
        self.setFixedHeight(144)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.title_lbl = QLabel(title, self)
        self.value_lbl = QLabel("-", self)
        self.sub_lbl = QLabel("", self)
        for lbl in (self.title_lbl, self.value_lbl, self.sub_lbl):
            lbl.hide()

    def set_data(self, value: str, sub: str, ratio_pct: Optional[int] = None) -> None:
        del ratio_pct
        self._value = value
        self._sub = sub
        self.value_lbl.setText(value)
        self.sub_lbl.setText(sub)
        self.update()

    def paintEvent(self, event) -> None:
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        bg = QColor(248, 238, 222, 165 if self.underMouse() else 128)
        border = QColor(P.VERMILION) if self.underMouse() else QColor(142, 118, 88, 175)
        p.setBrush(bg)
        p.setPen(QPen(border, 1.0))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 2.5, 2.5)

        # Delicate brass-ink corner brackets
        p.setPen(QPen(QColor(137, 105, 58, 84), 1.1))
        arm, m = 7, 4
        p.drawLine(m, m, m + arm, m)
        p.drawLine(m, m, m, m + arm)
        p.drawLine(w - m, m, w - m - arm, m)
        p.drawLine(w - m, m, w - m, m + arm)
        p.drawLine(m, h - m, m + arm, h - m)
        p.drawLine(m, h - m, m, h - m - arm)
        p.drawLine(w - m, h - m, w - m - arm, h - m)
        p.drawLine(w - m, h - m, w - m, h - m - arm)

        if self._watermark:
            p.setFont(calligraphy_font(60))
            p.setPen(QColor(150, 120, 82, 26))
            p.drawText(QRectF(w - 68, h - 70, 62, 64), int(Qt.AlignCenter), self._watermark)

        p.drawPixmap(12, 12, self._pixmap)
        T.paint_display_text(
            p,
            QRectF(68, 20, max(40, w - 78), 26),
            self._title,
            18,
            P.INK_SOFT,
            align=int(Qt.AlignLeft | Qt.AlignVCenter),
            ink_bold=False,
        )
        T.paint_display_text(
            p,
            QRectF(14, 70, max(40, w - 28), 36),
            self._value,
            27,
            P.INK,
            align=int(Qt.AlignLeft | Qt.AlignVCenter),
            ink_bold=True,
        )
        p.setFont(body_font(11))
        p.setPen(P.INK_MUTED)
        sub_elided = QFontMetrics(p.font()).elidedText(self._sub, Qt.ElideRight, max(40, int(w - 28)))
        p.drawText(QRectF(14, 111, max(40, w - 28), 22), int(Qt.AlignLeft | Qt.AlignVCenter), sub_elided)
        p.end()


class _ShinobiLedgerStrip(QFrame):
    """Scroll summary panel for prosthetics, combat arts, and current journey status."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("ShinobiLedgerStrip")
        self._lines: List[str] = []
        self._idol_pixmap: Optional[QPixmap] = None
        self._idol_label: str = ""
        self.setMinimumHeight(148)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def lines(self) -> List[str]:
        return list(self._lines)

    def set_lines(self, lines: List[str]) -> None:
        self._lines = list(lines)
        self.update()

    def set_idol_photo(self, pixmap: Optional[QPixmap], idol_label: str = "") -> None:
        self._idol_pixmap = pixmap if (pixmap is not None and not pixmap.isNull()) else None
        self._idol_label = (idol_label or "").strip()
        self.update()

    def paintEvent(self, event) -> None:
        del event
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        p.setBrush(QColor(246, 235, 218, 118))
        p.setPen(QPen(QColor(142, 118, 88, 155), 1.0))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 2.5, 2.5)

        p.fillRect(QRectF(16, 16, 4, 20), P.VERMILION)
        T.paint_display_text(p, QRectF(28, 12, 240, 28), "忍义手与流派要览", 21, P.INK, ink_bold=False)

        has_photo = self._idol_pixmap is not None and w >= 520
        text_limit = max(80, int(w - (272 if has_photo else 48)))

        p.setFont(body_font(12))
        p.setPen(P.INK_SOFT)
        fm = QFontMetrics(p.font())
        shown = self._lines or ["• 尚未加载存档档案"]
        for i, line in enumerate(shown[:3]):
            text = line.replace("·", "•").replace("・", "•") if "Ma Shan Zheng" in str(p.font().family()) else line
            elided = fm.elidedText(text, Qt.ElideRight, text_limit)
            p.drawText(QRectF(24, 52 + i * 28, text_limit, 24), int(Qt.AlignLeft | Qt.AlignVCenter), elided)

        if has_photo and self._idol_pixmap is not None:
            pw, ph = 216, 108
            px = int(w - pw - 18)
            py = int((h - ph) // 2)
            photo_rect = QRect(px, py, pw, ph)
            scaled = self._idol_pixmap.scaled(pw, ph, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            sx = max(0, (scaled.width() - pw) // 2)
            sy = max(0, (scaled.height() - ph) // 2)
            p.drawPixmap(photo_rect, scaled.copy(sx, sy, pw, ph))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(138, 108, 68, 220), 1.2))
            p.drawRect(photo_rect)
            if self._idol_label:
                cap_h = 22
                cap_rect = QRectF(px, py + ph - cap_h, pw, cap_h)
                p.fillRect(cap_rect, QColor(20, 15, 11, 185))
                p.setFont(body_font(10))
                p.setPen(QColor("#EFE1C6"))
                cap_txt = QFontMetrics(p.font()).elidedText(f"鬼佛：{self._idol_label}", Qt.ElideRight, pw - 14)
                p.drawText(cap_rect.adjusted(7, 0, -7, 0), int(Qt.AlignRight | Qt.AlignVCenter), cap_txt)
        p.end()
