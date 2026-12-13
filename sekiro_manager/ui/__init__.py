"""PyQt5 GUI components for the Sekiro Save Manager."""

from .icons import (
    create_kanji_seal_pixmap,
    create_sekiro_icon,
    get_boss_portrait_pixmap,
    get_elite_portrait_pixmap,
    get_item_icon,
    get_snapshot_icon,
    load_app_logo_pixmap,
)
from .main_window import MainWindow
from .theme import create_app_icon

__all__ = [
    "MainWindow",
    "SEKIRO_QSS",
    "create_app_icon",
    "create_kanji_seal_pixmap",
    "create_sekiro_icon",
    "get_boss_portrait_pixmap",
    "get_elite_portrait_pixmap",
    "get_item_icon",
    "get_snapshot_icon",
    "load_app_logo_pixmap",
]


def __getattr__(name: str):
    if name == "SEKIRO_QSS":
        from . import theme

        return theme.SEKIRO_QSS
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
