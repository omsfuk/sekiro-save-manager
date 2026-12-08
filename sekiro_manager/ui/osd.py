"""Non-intrusive floating top-right OSD notification banner for global hotkey actions."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from .icons import load_app_logo_pixmap


class OsdNotification(QWidget):
    """Frameless, click-through, non-activating top-right status banner."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.FramelessWindowHint
            | Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self._card = QFrame()
        self._card.setStyleSheet(
            """
            QFrame {
                background-color: rgba(18, 21, 25, 238);
                border: 1px solid #7CB8C9;
                border-radius: 10px;
            }
            """
        )
        card_layout = QHBoxLayout(self._card)
        card_layout.setContentsMargins(16, 12, 18, 12)
        card_layout.setSpacing(12)

        self._accent = QFrame()
        self._accent.setFixedWidth(4)
        self._accent.setStyleSheet("background-color: #7CB8C9; border-radius: 2px;")
        card_layout.addWidget(self._accent)

        self._logo = QLabel()
        self._logo.setFixedSize(32, 32)
        self._logo.setStyleSheet("border: none; background: transparent;")
        self._logo.setPixmap(load_app_logo_pixmap(32))
        card_layout.addWidget(self._logo)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)

        self._title = QLabel("只狼存档管理器")
        self._title.setStyleSheet(
            "color: #EAE6DE; font-size: 14px; font-weight: 700; border: none; background: transparent;"
        )
        self._body = QLabel("")
        self._body.setStyleSheet(
            "color: #ECE6DA; font-size: 12px; border: none; background: transparent;"
        )
        text_col.addWidget(self._title)
        text_col.addWidget(self._body)
        card_layout.addLayout(text_col)

        outer.addWidget(self._card)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def show_message(
        self,
        title: str,
        message: str,
        level: str = "info",
        duration_ms: int = 2500,
    ) -> None:
        color_map = {
            "info": "#7CB8C9",
            "success": "#6EC49C",
            "error": "#D64A3E",
        }
        accent_color = color_map.get(level, "#7CB8C9")
        self._card.setStyleSheet(
            f"""
            QFrame {{
                background-color: rgba(18, 21, 25, 240);
                border: 1px solid {accent_color};
                border-radius: 10px;
            }}
            """
        )
        self._accent.setStyleSheet(f"background-color: {accent_color}; border-radius: 2px;")
        self._title.setStyleSheet(
            f"color: {accent_color}; font-size: 14px; font-weight: 700; border: none; background: transparent;"
        )
        self._title.setText(title)
        self._body.setText(message)
        self.adjustSize()

        screen = QApplication.primaryScreen()
        if screen is not None:
            geom = screen.availableGeometry()
            x = geom.right() - self.width() - 28
            y = geom.top() + 28
            self.move(max(geom.left() + 10, x), max(geom.top() + 10, y))

        self.show()
        self.raise_()
        self._hide_timer.start(duration_ms)
