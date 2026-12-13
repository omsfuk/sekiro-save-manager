"""Boss & elite progression hero banner, clickable medallion tiles, and detail dialog."""

from __future__ import annotations

from typing import Callable, Optional

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPixmap
from PyQt5.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from sekiro_manager.ui import palette as P
from sekiro_manager.ui import textures as T
from sekiro_manager.ui.fonts import calligraphy_font


class _ProgressHeroWidget(QWidget):
    """Centered '已击败 28 / 54' hero readout with heavy italic crimson numeral and gold swoosh."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._completed: int = 0
        self._total: int = 54
        self._empty_text: str = ""
        self.setFixedHeight(104)

    def set_progress(self, completed: int, total: int, empty_text: str = "") -> None:
        self._completed = completed
        self._total = total
        self._empty_text = empty_text
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)

        rect = self.rect()
        if self._empty_text:
            painter.setFont(calligraphy_font(28))
            painter.setPen(P.INK_MUTED)
            painter.drawText(rect, int(Qt.AlignCenter), self._empty_text)
            painter.end()
            return

        prefix = "已击败"
        num_str = str(self._completed)
        suffix = f"/ {self._total}"

        f_prefix = calligraphy_font(44)
        f_num = calligraphy_font(80, italic=True)
        f_suffix = calligraphy_font(48, italic=True)

        m_pre = QFontMetricsF(f_prefix)
        m_num = QFontMetricsF(f_num)
        m_suf = QFontMetricsF(f_suffix)

        gap1 = 14.0
        gap2 = 12.0
        total_w = m_pre.horizontalAdvance(prefix) + gap1 + m_num.horizontalAdvance(num_str) + gap2 + m_suf.horizontalAdvance(suffix)

        x = (rect.width() - total_w) / 2.0
        base_y = rect.height() * 0.72

        def draw_inked(font: QFont, color: QColor, px: float, py: float, txt: str) -> None:
            painter.setFont(font)
            painter.setPen(color)
            painter.drawText(QPointF(px + 1.1, py), txt)
            painter.drawText(QPointF(px, py + 0.8), txt)
            painter.drawText(QPointF(px + 0.9, py + 0.7), txt)
            painter.drawText(QPointF(px, py), txt)

        draw_inked(f_prefix, P.INK, x, base_y - 4, prefix)
        x += m_pre.horizontalAdvance(prefix) + gap1

        num_x = x
        draw_inked(f_num, QColor("#9E1D0E"), x, base_y + 2, num_str)
        x += m_num.horizontalAdvance(num_str) + gap2

        draw_inked(f_suffix, P.INK, x, base_y - 3, suffix)

        # Bold upward-sweeping ochre-gold dry-brush swoosh under the numbers.
        swoosh_w = max(210.0, (x + m_suf.horizontalAdvance(suffix) - num_x) * 1.32)
        T.draw_gold_swoosh(painter, num_x - 16, base_y + 11, swoosh_w)
        painter.end()


class _BossProgressTile(QFrame):
    """Clickable circular ink-watercolor portrait medallion with hanko seal."""

    TILE_HEIGHT = 94
    PORTRAIT_SIZE = 90

    def __init__(
        self,
        pixmap: QPixmap,
        name: str,
        state: str,
        defeated: bool,
        locked: bool = False,
        on_click: Optional[Callable[[], None]] = None,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("BossProgressTile")
        self.setProperty("defeated", "true" if defeated else "false")
        self.setProperty("locked", "true" if locked else "false")
        self.setFixedSize(self.TILE_HEIGHT, self.TILE_HEIGHT)
        self.setToolTip(f"{name} · {state}（点击查看详情）")
        self._on_click = on_click
        if on_click is not None:
            self.setCursor(Qt.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(0)

        portrait = QLabel()
        portrait.setAlignment(Qt.AlignCenter)
        portrait.setStyleSheet("background: transparent; border: none;")
        portrait.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        portrait.setFixedSize(self.PORTRAIT_SIZE, self.PORTRAIT_SIZE)
        portrait.setPixmap(pixmap)
        layout.addWidget(portrait, 0, Qt.AlignCenter)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._on_click is not None and self.rect().contains(event.pos()):
            self._on_click()
            event.accept()
            return
        super().mouseReleaseEvent(event)


def show_encounter_detail_dialog(
    parent: Optional[QWidget],
    portrait: QPixmap,
    name_cn: str,
    name_en: str,
    area_cn: str,
    category_cn: str,
    state_text: str,
    reward_text: str,
    banner: Optional[QPixmap] = None,
) -> None:
    """Display a compact modal card with a Boss or Elite's official artwork, location, state, and drop."""
    dlg = QDialog(parent)
    dlg.setWindowTitle(name_cn)
    has_banner = banner is not None and not banner.isNull()
    dlg.setMinimumWidth(452 if has_banner else 380)
    v = QVBoxLayout(dlg)
    v.setSpacing(10)

    if has_banner and banner is not None:
        bw, bh = 428, 240
        scaled = banner.scaled(bw, bh, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
        sx = max(0, (scaled.width() - bw) // 2)
        sy = max(0, (scaled.height() - bh) // 2)
        banner_lbl = QLabel()
        banner_lbl.setFixedSize(bw, bh)
        banner_lbl.setAlignment(Qt.AlignCenter)
        banner_lbl.setStyleSheet(
            "background: #15110E; border: 1px solid #8A6D43; border-radius: 3px;"
        )
        banner_lbl.setPixmap(scaled.copy(sx, sy, bw, bh))
        v.addWidget(banner_lbl, 0, Qt.AlignCenter)

    head = QHBoxLayout()
    head.setSpacing(12)
    pic = QLabel()
    pic.setFixedSize(90, 90)
    pic.setPixmap(portrait)
    pic.setStyleSheet("background: transparent; border: none;")
    head.addWidget(pic)

    info = QVBoxLayout()
    info.setSpacing(4)
    t_lbl = QLabel(name_cn)
    t_lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #2B2017;")
    en_lbl = QLabel(name_en)
    en_lbl.setObjectName("MutedLabel")
    st_lbl = QLabel(f"状态：{state_text}")
    st_lbl.setStyleSheet("font-size: 12px; font-weight: 600; color: #8B2212;")
    cat_lbl = QLabel(f"分组：{category_cn}")
    cat_lbl.setObjectName("MutedLabel")
    info.addWidget(t_lbl)
    info.addWidget(en_lbl)
    info.addWidget(st_lbl)
    info.addWidget(cat_lbl)
    info.addStretch(1)
    head.addLayout(info, 1)
    v.addLayout(head)

    meta = QFrame()
    meta.setObjectName("StatCard")
    ml = QFormLayout(meta)
    ml.setSpacing(6)
    area_lbl = QLabel(area_cn)
    area_lbl.setWordWrap(True)
    rew_lbl = QLabel(reward_text or "-")
    rew_lbl.setWordWrap(True)
    ml.addRow("出没地点：", area_lbl)
    ml.addRow("击败掉落：", rew_lbl)
    v.addWidget(meta)

    btns = QDialogButtonBox(QDialogButtonBox.Close)
    btns.button(QDialogButtonBox.Close).setText("关闭")
    btns.rejected.connect(dlg.reject)
    btns.accepted.connect(dlg.accept)
    v.addWidget(btns)
    dlg.exec_()
