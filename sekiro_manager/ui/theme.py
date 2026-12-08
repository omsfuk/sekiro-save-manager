"""Sekiro: Shadows Die Twice authentic Ashina Slate, Washi Ivory, Idol Cyan & Shinobi Vermilion theme."""

from __future__ import annotations

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

SEKIRO_QSS = """
QMainWindow, QDialog, QWidget {
    background-color: #0F1114;
    color: #EAE6DE;
    font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif;
    font-size: 13px;
}

QFrame#ToolbarCard, QFrame#PanelCard, QFrame#StatCard {
    background-color: #16191D;
    border: 1px solid #2B3139;
    border-radius: 8px;
}

QFrame#BannerToolbar {
    background-color: #111417;
    border: 1px solid #353C45;
    border-radius: 10px;
}

QFrame#StatCard {
    background-color: #15181C;
    border: 1px solid #2A3038;
}

QFrame#StatCard:hover {
    border-color: #5E9CAE;
}

QFrame#PortraitCard {
    background-color: #171A1F;
    border: 1px solid #2B3139;
    border-radius: 8px;
}

QFrame#PortraitCard[defeated="true"] {
    background-color: #1A1D22;
    border-color: #614341;
}

QFrame#PortraitCard:hover {
    border-color: #C83E2B;
}

QLabel#TitleLogo {
    color: #E2DDD3;
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 1px;
}

QLabel#BrandTitle {
    color: #F2EEE6;
    font-family: "STKaiti", "KaiTi", "Microsoft YaHei UI", serif;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 2px;
    background: transparent;
}

QLabel#BrandSub {
    color: #8E969E;
    font-size: 11px;
    letter-spacing: 1px;
    background: transparent;
}

QLabel#SectionTitle {
    color: #E2DDD3;
    font-size: 14px;
    font-weight: 700;
}

QLabel#MutedLabel {
    color: #8E949B;
    font-size: 12px;
}

QLabel#StatValue {
    color: #F3EFE7;
    font-size: 20px;
    font-weight: 700;
}

QLabel#StatSub {
    color: #A6AAB0;
    font-size: 12px;
}

QLabel#BadgeOk {
    background-color: rgba(82, 160, 152, 0.16);
    color: #7DD4C8;
    border: 1px solid #3B7D78;
    border-radius: 4px;
    padding: 2px 8px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#BadgeWarn {
    background-color: rgba(196, 62, 50, 0.20);
    color: #F28E82;
    border: 1px solid #B8332A;
    border-radius: 4px;
    padding: 2px 8px;
    font-weight: 600;
    font-size: 12px;
}

QLabel#BadgeGold {
    background-color: rgba(170, 178, 188, 0.12);
    color: #D5D9DE;
    border: 1px solid #454D56;
    border-radius: 4px;
    padding: 2px 8px;
    font-weight: 600;
    font-size: 12px;
}

QPushButton {
    background-color: #1E2228;
    color: #EAE6DE;
    border: 1px solid #343B44;
    border-radius: 6px;
    padding: 6px 13px;
    font-weight: 600;
}

QPushButton:hover {
    background-color: #272C34;
    border-color: #78B0C2;
    color: #FFFFFF;
}

QPushButton:pressed {
    background-color: #171A1F;
}

QPushButton:disabled {
    color: #5C626A;
    border-color: #252A30;
    background-color: #14171B;
}

QPushButton#PrimaryGoldBtn {
    background-color: #8F2720;
    color: #FFF3EE;
    border: 1px solid #C94538;
}

QPushButton#PrimaryGoldBtn:hover {
    background-color: #A93128;
    border-color: #DF5A4D;
}

QPushButton#VermilionBtn {
    background-color: #261819;
    color: #F2B4AC;
    border: 1px solid #A6342C;
}

QPushButton#VermilionBtn:hover {
    background-color: #3A1F20;
    border-color: #D44E44;
    color: #FFF0EE;
}

QPushButton#SlotPill {
    background-color: #171A1E;
    color: #7D848D;
    border: 1px solid #2A3038;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 12px;
}

QPushButton#SlotPill[active="true"] {
    color: #DFDBD2;
    border-color: #3B424B;
    background-color: #20242A;
}

QPushButton#SlotPill:checked {
    background-color: #1C2A30;
    color: #A8DCEB;
    border: 1px solid #6CA9BC;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {
    background-color: #14171B;
    color: #EAE6DE;
    border: 1px solid #2F363F;
    border-radius: 6px;
    padding: 5px 8px;
    selection-background-color: #2E5563;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus {
    border-color: #6CA9BC;
}

QComboBox::drop-down {
    border: none;
    width: 22px;
}

QComboBox QAbstractItemView {
    background-color: #171A1F;
    color: #EAE6DE;
    border: 1px solid #3D454F;
    selection-background-color: #26353D;
}

QMenu {
    background-color: #171A1F;
    color: #EAE6DE;
    border: 1px solid #3D454F;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 10px;
    border-radius: 4px;
}

QMenu::item:selected {
    background-color: #26353D;
    color: #F2EEE6;
}

QMenu::separator {
    height: 1px;
    background: #2C323B;
    margin: 4px 8px;
}

QTabWidget::pane {
    border: 1px solid #2B3139;
    background-color: #14171B;
    border-radius: 6px;
    top: -1px;
}

QTabBar::tab {
    background-color: #171A1F;
    color: #8E949B;
    border: 1px solid #2B3139;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 16px;
    margin-right: 4px;
    font-weight: 600;
}

QTabBar::tab:selected {
    background-color: #1E2228;
    color: #F2EEE6;
    border-color: #3A424C;
    border-top: 2px solid #C83E2B;
}

QTabBar::tab:hover:!selected {
    color: #EAE6DE;
    background-color: #1B1F25;
}

QListWidget {
    background-color: #121518;
    border: 1px solid #2B3139;
    border-radius: 6px;
    outline: none;
    padding: 4px;
}

QListWidget::item {
    background-color: #171A1F;
    border: 1px solid #272D35;
    border-radius: 6px;
    padding: 8px 10px;
    margin-bottom: 5px;
}

QListWidget::item:selected {
    background-color: #1D272D;
    border: 1px solid #6CA9BC;
    color: #F2F0EC;
}

QListWidget::item:hover:!selected {
    background-color: #1E2229;
    border-color: #3E4752;
}

QTableWidget, QHeaderView::section, QTableCornerButton::section {
    background-color: #14171B;
    color: #EAE6DE;
    gridline-color: #242930;
    border: 1px solid #2B3139;
}

QTableCornerButton::section {
    background-color: #1C2026;
    border: none;
    border-bottom: 1px solid #353C45;
    border-right: 1px solid #262C34;
}

QTableWidget {
    border-radius: 6px;
    alternate-background-color: #171B20;
    selection-background-color: #24343D;
    selection-color: #F5F2EC;
}

QHeaderView::section {
    background-color: #1C2026;
    color: #D6D1C7;
    padding: 6px 8px;
    font-weight: 700;
    border: none;
    border-bottom: 1px solid #353C45;
    border-right: 1px solid #262C34;
}

QProgressBar {
    background-color: #101215;
    border: 1px solid #2B3139;
    border-radius: 4px;
    height: 10px;
    text-align: center;
    color: transparent;
}

QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #3C7080, stop:1 #7EB8C9);
    border-radius: 3px;
}

QProgressBar#HpBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7A1F1A, stop:1 #CE3E32);
}

QProgressBar#GuardBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8E5B20, stop:1 #D49840);
}

QCheckBox {
    spacing: 8px;
    color: #EAE6DE;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #454D57;
    border-radius: 4px;
    background-color: #14171B;
}

QCheckBox::indicator:checked {
    background-color: #B8332A;
    border-color: #D9564A;
}

QSplitter::handle {
    background-color: #22262C;
    width: 3px;
}

QScrollBar:vertical {
    background: #13161A;
    width: 10px;
    border-radius: 5px;
}

QScrollBar::handle:vertical {
    background: #333A43;
    min-height: 24px;
    border-radius: 5px;
}

QScrollBar::handle:vertical:hover {
    background: #5B6673;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    height: 0px;
    width: 0px;
}

QScrollBar:horizontal {
    background: #13161A;
    height: 10px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal {
    background: #333A43;
    min-width: 24px;
    border-radius: 5px;
}

QScrollBar::handle:horizontal:hover {
    background: #5B6673;
}

QStatusBar {
    background-color: #13161A;
    color: #8E949B;
    border-top: 1px solid #262B32;
}
"""


def create_app_icon(size: int = 64) -> QIcon:
    """Return the Sekiro crest app icon, preferring the generated sumi-e crest artwork."""
    from .icons import ASSETS_DIR, load_app_logo_pixmap

    if (ASSETS_DIR / "logo_crest.png").exists():
        return QIcon(load_app_logo_pixmap(size))

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)

    cx = size / 2.0
    cy = size / 2.0
    r = size * 0.44

    # Dark Ashina slate circle background
    painter.setBrush(QBrush(QColor("#14171B")))
    painter.setPen(QPen(QColor("#A8B0B8"), max(2.0, size * 0.05)))
    painter.drawEllipse(QPointF(cx, cy), r, r)

    # Inner vermilion ring
    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor("#C83E2B"), max(1.5, size * 0.03)))
    painter.drawEllipse(QPointF(cx, cy), r * 0.72, r * 0.72)

    # Stylized ivory shinobi crest
    diamond = QPolygonF(
        [
            QPointF(cx, cy - r * 0.62),
            QPointF(cx + r * 0.24, cy),
            QPointF(cx, cy + r * 0.62),
            QPointF(cx - r * 0.24, cy),
        ]
    )
    painter.setBrush(QBrush(QColor("#E2DDD3")))
    painter.setPen(Qt.NoPen)
    painter.drawPolygon(diamond)

    # Center crimson core
    painter.setBrush(QBrush(QColor("#C83E2B")))
    painter.drawEllipse(QPointF(cx, cy), r * 0.14, r * 0.14)

    painter.end()
    return QIcon(pixmap)
