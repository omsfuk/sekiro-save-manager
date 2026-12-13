"""Ashina ink-wash stylesheet.

The stylesheet handles typography, borders, spacing and flat/translucent
surfaces. Painterly elements -- washi paper, brush slabs, seals, corner foliage,
hero silhouettes -- are painted inside custom widget ``paintEvent``s.
"""

from __future__ import annotations

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QBrush, QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

from sekiro_manager.ui.fonts import body_family, calligraphy_family, display_family
from sekiro_manager.ui.palette import (
    BRASS,
    BRASS_LIGHT,
    INK,
    INK_MUTED,
    INK_SOFT,
    INK_STRONG,
    LACQUER,
    LACQUER_INK,
    LACQUER_MUTED,
    PANEL_BORDER,
    PAPER_DEEP,
    PAPER_LIGHT,
    SUCCESS,
    VERMILION,
    VERMILION_BRIGHT,
    VERMILION_DEEP,
    WARNING,
)


def build_stylesheet() -> str:
    """Compose the app stylesheet from the current palette and fonts.

    Built at call time so bundled fonts registered after ``QApplication``
    creation are picked up cleanly.
    """
    body = body_family()
    callig = calligraphy_family()
    display = display_family()
    return f"""
QMainWindow {{
    background-color: {LACQUER.name()};
    color: {INK.name()};
}}

QDialog, QMessageBox {{
    background-color: #EFE0CC;
    color: {INK.name()};
}}

QWidget {{
    color: {INK.name()};
    font-family: "{body}";
    font-size: 13px;
}}

QDialog QLabel, QMessageBox QLabel {{
    color: {INK.name()};
    background: transparent;
}}

QWidget#PaperCanvas, QWidget#BossTab, QWidget#InventoryTab, QWidget#OverviewTab,
QWidget#BossGalleryContainer, QWidget#InvGalleryContainer, QWidget#OverviewScrollContainer,
QWidget#LibraryPage, QWidget#DetailPage, QFrame#HeroHeader {{
    background: transparent;
    border: none;
}}

/* --- Surfaces ---------------------------------------------------------------- */

QFrame#PanelCard {{
    background: transparent;
    border: none;
}}

QFrame#SlotSelector {{
    background: transparent;
    border: none;
}}

QFrame#BannerToolbar {{
    background: transparent;
    border: none;
}}

QFrame#StatCard {{
    background: rgba(246, 235, 219, 195);
    border: 1px solid {PANEL_BORDER.name()};
    border-radius: 2px;
}}

QFrame#StatCard:hover {{
    border-color: {VERMILION.name()};
}}

QFrame#BossProgressTile {{
    background: transparent;
    border: none;
}}

QFrame#BossProgressTile:hover {{
    background: rgba(155, 37, 20, 18);
    border-radius: 40px;
}}

/* --- Display type ------------------------------------------------------------ */

QLabel#BrandTitle {{
    color: {LACQUER_INK.name()};
    font-family: "{callig}";
    font-size: 29px;
    font-weight: 400;
    letter-spacing: 2px;
    background: transparent;
}}

QLabel#BrandSub {{
    color: {LACQUER_MUTED.name()};
    font-family: "{body}";
    font-size: 11px;
    letter-spacing: 2px;
    background: transparent;
}}

QLabel#DisplayTitle {{
    color: {INK.name()};
    font-family: "{callig}";
    font-size: 38px;
    font-weight: 400;
    letter-spacing: 2px;
    background: transparent;
    border: none;
    padding: 0;
}}

QLabel#HeroTitle {{
    color: {INK.name()};
    font-family: "{callig}";
    font-size: 36px;
    font-weight: 400;
    letter-spacing: 2px;
    background: transparent;
    border: none;
}}

QLabel#HeroMeta {{
    color: {INK_SOFT.name()};
    font-family: "{body}";
    font-size: 12px;
    background: transparent;
    border: none;
}}

QLabel#SectionTitle {{
    color: {INK.name()};
    font-family: "{callig}";
    font-size: 25px;
    font-weight: 400;
    letter-spacing: 1px;
    border: none;
    border-left: 4px solid {VERMILION.name()};
    padding-left: 10px;
    background: transparent;
}}

QLabel#ProgressHero {{
    color: {INK.name()};
    font-family: "{callig}";
    font-size: 34px;
    font-weight: 400;
    letter-spacing: 1px;
    background: transparent;
}}

QLabel#MutedLabel {{
    color: {INK_MUTED.name()};
    font-size: 12px;
    background: transparent;
}}

QLabel#StatValue {{
    color: {INK.name()};
    font-family: "{display}";
    font-size: 22px;
    font-weight: 900;
    background: transparent;
}}

QLabel#StatSub {{
    color: {INK_MUTED.name()};
    font-size: 12px;
    background: transparent;
}}

/* --- Badges ------------------------------------------------------------------ */

QLabel#BadgeOk, QLabel#BadgeWarn, QLabel#BadgeGold {{
    border: none;
    background: transparent;
    padding: 2px 6px;
    font-size: 12px;
    font-weight: 400;
    letter-spacing: 0.5px;
}}

QLabel#BadgeOk {{
    color: #9DC38C;
}}

QLabel#BadgeWarn {{
    color: #E2A95C;
}}

QLabel#BadgeGold {{
    color: #D6CBB8;
    font-size: 13px;
}}

/* --- Buttons ----------------------------------------------------------------- */

QPushButton {{
    background: rgba(246, 235, 219, 200);
    color: {INK.name()};
    border: 1px solid {PANEL_BORDER.name()};
    border-radius: 2px;
    padding: 6px 13px;
    font-weight: 600;
}}

QPushButton:hover {{
    background: #FBF1E4;
    border-color: {VERMILION.name()};
    color: {VERMILION_DEEP.name()};
}}

QPushButton:pressed {{
    background: {PAPER_DEEP.name()};
}}

QPushButton:disabled {{
    color: #A2947F;
    border-color: #CCC0A8;
    background: rgba(232, 224, 206, 130);
}}

QPushButton#PrimaryGoldBtn {{
    background: transparent;
    color: #FFF4E0;
    border: none;
    padding: 8px 18px;
    font-family: "{callig}";
    font-size: 20px;
    font-weight: 400;
    letter-spacing: 1px;
}}

QPushButton#VermilionBtn {{
    background-color: {VERMILION_DEEP.name()};
    color: #FFF1DD;
    border: 1px solid {BRASS.name()};
    font-weight: 600;
    padding: 4px 10px;
    font-size: 12px;
}}

QPushButton#VermilionBtn:hover {{
    background-color: {VERMILION.name()};
    border-color: {BRASS_LIGHT.name()};
}}

QPushButton#HeaderBtn {{
    background: transparent;
    color: {LACQUER_MUTED.name()};
    border: 1px solid transparent;
    padding: 3px 6px;
    font-size: 14px;
    font-weight: 600;
}}

QPushButton#HeaderBtn::menu-indicator {{
    image: none;
    width: 0px;
}}

QPushButton#HeaderBtn:hover {{
    background: rgba(227, 196, 125, 28);
    border-color: rgba(196, 154, 74, 140);
    color: {LACQUER_INK.name()};
}}

QPushButton#BackLinkBtn {{
    background: transparent;
    color: {INK.name()};
    border: none;
    border-bottom: 1.2px solid rgba(59, 46, 36, 165);
    border-radius: 0px;
    padding: 1px 4px 3px 0px;
    font-size: 13px;
    font-weight: 700;
}}

QPushButton#BackLinkBtn:hover {{
    color: {VERMILION.name()};
    border-bottom-color: {VERMILION.name()};
    background: transparent;
}}

QPushButton#HeroGhostBtn {{
    background: rgba(235, 213, 189, 95);
    color: {INK_SOFT.name()};
    border: 1px solid rgba(142, 123, 103, 95);
    border-radius: 2px;
    padding: 2px 8px;
    max-height: 24px;
    font-size: 11px;
    font-weight: 600;
}}

QPushButton#HeroGhostBtn::menu-indicator {{
    image: none;
    width: 0px;
}}

QTabWidget QComboBox {{
    background: rgba(235, 213, 189, 105);
    border: 1px solid rgba(142, 123, 103, 95);
    padding: 2px 8px;
    max-height: 24px;
    font-size: 11px;
}}

QPushButton#HeroGhostBtn:hover {{
    background: rgba(246, 235, 219, 220);
    border-color: {VERMILION.name()};
    color: {VERMILION.name()};
}}

QPushButton#FilterToggleBtn {{
    background: rgba(244, 230, 210, 120);
    color: {INK_MUTED.name()};
    border: 1px solid rgba(142, 123, 103, 150);
    border-radius: 2px;
    padding: 4px 9px;
    font-size: 12px;
}}

QPushButton#FilterToggleBtn:hover, QPushButton#FilterToggleBtn:checked {{
    background: rgba(155, 37, 20, 24);
    border-color: {VERMILION.name()};
    color: {VERMILION.name()};
}}

QPushButton#ViewToggleBtn {{
    background: rgba(246, 236, 220, 125);
    color: {INK_SOFT.name()};
    border: 1px solid rgba(140, 116, 88, 155);
    border-radius: 2px;
    padding: 3px 9px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#ViewToggleBtn:hover, QPushButton#ViewToggleBtn:checked {{
    background: rgba(250, 240, 224, 195);
    border-color: {VERMILION.name()};
    color: {VERMILION.name()};
}}

QPushButton#EncounterMenuBtn {{
    text-align: left;
    background: rgba(250, 242, 229, 235);
    color: {INK.name()};
    border: 1px solid {PANEL_BORDER.name()};
    border-radius: 2px;
    padding: 6px 24px 6px 10px;
    font-weight: 500;
}}

QPushButton#EncounterMenuBtn:hover, QPushButton#EncounterMenuBtn:pressed {{
    background: #FBF1E4;
    border-color: {VERMILION.name()};
    color: {INK.name()};
}}

QPushButton#LacquerActionBtn {{
    background: transparent;
    color: #D6CBB8;
    border: 1px solid rgba(196, 154, 74, 85);
    border-radius: 2px;
    padding: 3px 10px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#LacquerActionBtn:hover {{
    background: rgba(155, 37, 20, 175);
    border-color: {BRASS_LIGHT.name()};
    color: #FFF4E0;
}}

QComboBox#LacquerCombo {{
    background: rgba(36, 31, 26, 210);
    color: #E3D8C5;
    border: 1px solid rgba(166, 155, 141, 90);
    border-radius: 2px;
    padding: 2px 18px 2px 8px;
    font-size: 11px;
}}

QPushButton#WindowControlBtn, QPushButton#WindowCloseBtn {{
    min-width: 28px;
    max-width: 28px;
    min-height: 28px;
    max-height: 28px;
    padding: 0;
    background: transparent;
    color: #D4C8B4;
    border: 1px solid transparent;
    font-size: 14px;
    font-weight: 500;
}}

QPushButton#WindowControlBtn:hover {{
    background: rgba(227, 196, 125, 30);
    color: #FFF1D1;
}}

QPushButton#WindowCloseBtn:hover {{
    background: {VERMILION_DEEP.name()};
    color: #FFF4DE;
}}

QPushButton#LiveSaveBtn {{
    text-align: left;
    background: rgba(246, 235, 219, 200);
    border: 1px solid {PANEL_BORDER.name()};
    color: {INK.name()};
    padding: 6px 12px;
}}

/* --- Inputs ------------------------------------------------------------------ */

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
    background: rgba(247, 236, 220, 175);
    color: {INK.name()};
    border: 1px solid {PANEL_BORDER.name()};
    border-radius: 2px;
    padding: 6px 10px;
    selection-background-color: {VERMILION.name()};
    selection-color: #FFF5E1;
}}

QLineEdit#SearchEdit {{
    background: rgba(244, 229, 210, 75);
    color: {INK.name()};
    border: 1px solid #7C6A56;
    border-radius: 2px;
    padding: 5px 28px 5px 30px;
    font-size: 13px;
}}

QLineEdit#ItemSearchEdit {{
    background: rgba(244, 229, 210, 78);
    color: {INK.name()};
    border: 1px solid #7C6A56;
    border-radius: 2px;
    padding: 4px 24px 4px 28px;
    font-size: 12px;
}}

QLineEdit#ItemSearchEdit:focus {{
    background: rgba(248, 238, 224, 185);
    border-color: {VERMILION.name()};
}}

QLineEdit#SearchEdit:focus {{
    background: rgba(248, 238, 224, 185);
    border-color: {VERMILION.name()};
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QTextEdit:focus, QPlainTextEdit:focus {{
    border-color: {VERMILION.name()};
}}

QComboBox::drop-down {{
    border: none;
    width: 20px;
}}

QComboBox QAbstractItemView {{
    background-color: {PAPER_LIGHT.name()};
    color: {INK.name()};
    border: 1px solid {PANEL_BORDER.name()};
    selection-background-color: {VERMILION.name()};
    selection-color: #FFF5E1;
    outline: none;
}}

QGroupBox {{
    background: rgba(248, 240, 226, 140);
    border: 1px solid {PANEL_BORDER.name()};
    margin-top: 12px;
    padding: 10px 8px 8px 8px;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
    color: {INK_SOFT.name()};
    font-weight: 700;
}}

/* --- Menus ------------------------------------------------------------------- */

QMenu {{
    background-color: {PAPER_LIGHT.name()};
    color: {INK.name()};
    border: 1px solid {PANEL_BORDER.name()};
    padding: 4px;
}}

QMenu::item {{
    padding: 6px 24px 6px 12px;
    border-radius: 1px;
}}

QMenu::item:selected {{
    background-color: {VERMILION.name()};
    color: #FFF5E1;
}}

QMenu::separator {{
    height: 1px;
    background: #D0C0A0;
    margin: 4px 8px;
}}

/* --- Tabs -------------------------------------------------------------------- */

QTabWidget::pane {{
    border: none;
    background: transparent;
    top: 0px;
}}

QTabBar {{
    background: transparent;
    border: none;
}}

/* --- Lists / tables / scroll -------------------------------------------------- */

QListWidget {{
    background: transparent;
    border: none;
    outline: none;
    padding: 2px 0;
}}

QListWidget::item {{
    background: transparent;
    border: none;
    padding: 0;
    margin: 0 0 10px 0;
}}

QListWidget#InvGalleryList {{
    background: transparent;
    border: none;
    outline: none;
    padding: 2px 0;
}}

QListWidget#InvGalleryList::item {{
    background: transparent;
    border: none;
    padding: 0;
    margin: 0;
}}

QTableWidget, QHeaderView::section, QTableCornerButton::section {{
    background-color: rgba(247, 236, 220, 210);
    color: {INK.name()};
    gridline-color: #D3C1A6;
    border: 1px solid {PANEL_BORDER.name()};
}}

QTableWidget {{
    alternate-background-color: rgba(235, 216, 192, 120);
    selection-background-color: {VERMILION.name()};
    selection-color: #FFF5E1;
}}

QHeaderView::section {{
    background-color: #E2CCB0;
    color: {INK_SOFT.name()};
    padding: 8px 10px;
    font-weight: 700;
    border: none;
    border-bottom: 1px solid {PANEL_BORDER.name()};
}}

QProgressBar {{
    background: rgba(122, 100, 66, 30);
    border: 1px solid #B59D7B;
    border-radius: 1px;
    height: 8px;
    text-align: center;
    color: transparent;
}}

QProgressBar::chunk {{
    background-color: {VERMILION.name()};
}}

QProgressBar#HpBar::chunk {{
    background-color: {VERMILION_DEEP.name()};
}}

QProgressBar#GuardBar::chunk {{
    background-color: {BRASS.name()};
}}

QCheckBox {{
    spacing: 8px;
    color: {INK_SOFT.name()};
}}

QCheckBox::indicator {{
    width: 15px;
    height: 15px;
    border: 1px solid #9E8565;
    border-radius: 1px;
    background: #F7EEE0;
}}

QCheckBox::indicator:checked {{
    background: {VERMILION.name()};
    border-color: {BRASS.name()};
}}

QScrollBar:vertical {{
    background: transparent;
    width: 7px;
    margin: 2px 0;
}}

QScrollBar::handle:vertical {{
    background: rgba(138, 114, 84, 130);
    min-height: 28px;
    border-radius: 3px;
}}

QScrollBar::handle:vertical:hover {{
    background: {VERMILION.name()};
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 7px;
    margin: 0 2px;
}}

QScrollBar::handle:horizontal {{
    background: rgba(138, 114, 84, 130);
    min-width: 28px;
    border-radius: 3px;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    height: 0;
    width: 0;
}}

QScrollBar::add-page, QScrollBar::sub-page {{
    background: transparent;
}}

/* --- Chrome ------------------------------------------------------------------ */

QStatusBar {{
    background-color: {LACQUER.name()};
    color: #B9AC93;
    border-top: 1px solid {BRASS.name()};
    font-size: 12px;
}}

QStatusBar::item {{
    border: none;
}}

QToolTip {{
    background-color: {PAPER_LIGHT.name()};
    color: {INK.name()};
    border: 1px solid {PANEL_BORDER.name()};
    padding: 5px 8px;
}}
"""


_CACHED_QSS: Optional[str] = None


def __getattr__(name: str):
    if name == "SEKIRO_QSS":
        global _CACHED_QSS
        if _CACHED_QSS is None:
            _CACHED_QSS = build_stylesheet()
        return _CACHED_QSS
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def create_app_icon(size: int = 64) -> QIcon:
    """Return the Ashina crest app icon."""
    from .icons import ASSETS_DIR, load_app_logo_pixmap

    ico = ASSETS_DIR / "app.ico"
    if ico.exists():
        icon = QIcon(str(ico))
        if not icon.isNull() and not icon.pixmap(size, size).isNull():
            return icon

    logo = ASSETS_DIR / "logo_crest.png"
    if logo.exists():
        return QIcon(load_app_logo_pixmap(size))

    return QIcon(_fallback_crest(size))


def _fallback_crest(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)

    cx = size / 2.0
    cy = size / 2.0
    r = size * 0.44

    painter.setBrush(QBrush(QColor(INK_STRONG)))
    painter.setPen(QPen(QColor(LACQUER_INK), max(2.0, size * 0.05)))
    painter.drawEllipse(QPointF(cx, cy), r, r)

    painter.setBrush(Qt.NoBrush)
    painter.setPen(QPen(QColor(VERMILION), max(1.5, size * 0.03)))
    painter.drawEllipse(QPointF(cx, cy), r * 0.72, r * 0.72)

    diamond = QPolygonF(
        [
            QPointF(cx, cy - r * 0.62),
            QPointF(cx + r * 0.24, cy),
            QPointF(cx, cy + r * 0.62),
            QPointF(cx - r * 0.24, cy),
        ]
    )
    painter.setBrush(QBrush(QColor(LACQUER_INK)))
    painter.setPen(Qt.NoPen)
    painter.drawPolygon(diamond)

    painter.setBrush(QBrush(QColor(VERMILION)))
    painter.drawEllipse(QPointF(cx, cy), r * 0.14, r * 0.14)

    painter.end()
    return pixmap
