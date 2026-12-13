"""Main application window for the Sekiro save manager."""

from __future__ import annotations

import logging
import os
import sys
import time
from pathlib import Path
from typing import List, Optional, Tuple

from PyQt5.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PyQt5.QtGui import (
    QColor,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
)
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QAction,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from sekiro_manager import APP_NAME, __version__
from sekiro_manager.config import AppConfig
from sekiro_manager.core import (
    BackupManager,
    GlobalHotkeyManager,
    SaveFileWatcher,
    SnapshotRecord,
    discover_sekiro_saves,
    is_sekiro_running,
    play_feedback_sound,
)
from sekiro_manager.parser import (
    EncounterOption,
    MAP_ORDER,
    default_idol_picture_for_area,
    find_encounter,
    generate_sample_save,
    get_encounters_by_map,
    parse_save_file,
)
from sekiro_manager.ui.chrome import (
    _AshinaBannerFrame,
    _BrandTitleLabel,
    _BrushActionButton,
    _BrushTitleLabel,
    _DetailHeroFrame,
    _HeroMetaRow,
    _PaperCanvas,
    _SearchLineEdit,
    _StatusDot,
)
from sekiro_manager.ui.dialogs import (
    BossQuickSaveDialog,
    EditSnapshotDialog,
    SettingsDialog,
    _EncounterMenuButton,
)
from sekiro_manager.ui.icons import (
    create_sekiro_icon,
    get_boss_portrait_pixmap,
    get_elite_portrait_pixmap,
    load_app_logo_pixmap,
)
from sekiro_manager.ui.inspector_panel import SaveInspectorPanel
from sekiro_manager.ui.osd import OsdNotification
from sekiro_manager.ui.snapshot_delegate import (
    SNAPSHOT_ROW_ROLE,
    SnapshotItemDelegate,
    SnapshotRow,
)
from sekiro_manager.ui.theme import create_app_icon

_log = logging.getLogger(__name__)


def _running_under_test_runner() -> bool:
    if os.environ.get("SEKIRO_DISABLE_HOTKEYS", "").strip() not in ("", "0", "false", "False"):
        return True
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return True
    argv0 = os.path.basename(sys.argv[0] or "").lower()
    if argv0.startswith(("pytest", "py.test")):
        return True
    if "unittest" in sys.modules:
        return True
    return False


class MainWindow(QMainWindow):
    """Primary desktop window for everyday Sekiro save management."""

    _RESIZE_MARGIN = 6

    def __init__(
        self,
        config: Optional[AppConfig] = None,
        config_path: Optional[Path] = None,
        app: Optional[QApplication] = None,
        enable_tray: bool = True,
        enable_hotkeys: bool = True,
    ) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)
        self.setWindowIcon(create_app_icon(64))
        self.setMinimumSize(680, 740)
        self.resize(760, 940)
        self.setAcceptDrops(True)
        self.setMouseTracking(True)

        self._resize_edge: str = ""
        self._resize_start_pos: Optional[QPoint] = None
        self._resize_start_geom: Optional[QRect] = None

        self._test_mode = _running_under_test_runner()
        if self._test_mode:
            enable_hotkeys = False
            enable_tray = False

        self._config_path = config_path or AppConfig.default_config_path()
        self.config = config or AppConfig.load(self._config_path)
        self._app = app or QApplication.instance()
        self._force_quit = False
        self._view_mode = "library"  # "library" | "live" | "snapshot"
        self._armed_quick_load_id: Optional[str] = None
        self._armed_quick_load_deadline: float = 0.0
        self._armed_quick_load_timer = QTimer(self)
        self._armed_quick_load_timer.setSingleShot(True)
        self._armed_quick_load_timer.timeout.connect(self._disarm_quick_load)

        self.backup_manager = BackupManager(
            self.config.backup_dir,
            max_auto_backups=self.config.max_auto_backups,
        )
        self.watcher = SaveFileWatcher(self)
        self.watcher.save_modified.connect(self._on_watched_save_modified)

        self.osd = OsdNotification()
        self.hotkey_manager: Optional[GlobalHotkeyManager] = None
        if enable_hotkeys:
            self.hotkey_manager = GlobalHotkeyManager(self._app, self)
            self.hotkey_manager.triggered.connect(self._on_hotkey_triggered)

        self._tray_icon: Optional[QSystemTrayIcon] = None

        self._build_ui()
        if enable_tray:
            self._init_tray()

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(3000)
        self._poll_timer.timeout.connect(self._refresh_game_status)
        self._poll_timer.start()

        self._discover_and_select_save()
        self._refresh_snapshot_catalog()
        self._refresh_game_status()
        self._apply_runtime_services()

    # --- UI Construction ---

    def _build_ui(self) -> None:
        self._paper_canvas = _PaperCanvas()
        self._paper_canvas.setMouseTracking(True)
        self.setCentralWidget(self._paper_canvas)
        root = QVBoxLayout(self._paper_canvas)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # --- Top lacquer bar (58px, flush to window edge) ---
        toolbar = _AshinaBannerFrame()
        toolbar.setObjectName("BannerToolbar")
        toolbar.setFixedHeight(58)
        tb = QHBoxLayout(toolbar)
        tb.setContentsMargins(14, 6, 12, 10)
        tb.setSpacing(7)

        self.logo_img_lbl = QLabel()
        self.logo_img_lbl.setFixedSize(36, 36)
        self.logo_img_lbl.setStyleSheet("background: transparent; border: none;")
        self.logo_img_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.logo_img_lbl.setPixmap(load_app_logo_pixmap(36))
        tb.addWidget(self.logo_img_lbl)

        brand_title = _BrandTitleLabel("苇名藏书阁")
        tb.addWidget(brand_title)

        sep = QFrame()
        sep.setFixedSize(1, 16)
        sep.setStyleSheet("background: rgba(196, 184, 168, 120); border: none;")
        tb.addWidget(sep)

        status_wrap = QHBoxLayout()
        status_wrap.setSpacing(5)
        self._status_dot = _StatusDot()
        status_wrap.addWidget(self._status_dot)
        self.game_status_badge = QLabel("游戏状态：未运行")
        self.game_status_badge.setObjectName("BadgeGold")
        self.game_status_badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        status_wrap.addWidget(self.game_status_badge)
        tb.addLayout(status_wrap)

        tb.addStretch(1)
        self.live_bar_btn = QPushButton("当前存档")
        self.live_bar_btn.setObjectName("LacquerActionBtn")
        self.live_bar_btn.setFixedHeight(25)
        self.live_bar_btn.setFixedWidth(74)
        self.live_bar_btn.setToolTip("查看游戏正在使用的当前存档（S0000.sl2）")
        self.live_bar_btn.clicked.connect(self.show_live_save)
        self.live_bar_btn.hide()
        tb.addWidget(self.live_bar_btn)

        self._detail_bar_slot_idx = tb.count()
        self.detail_anchor_btn = QPushButton("锚定读档")
        self.detail_anchor_btn.setObjectName("LacquerActionBtn")
        self.detail_anchor_btn.setFixedHeight(25)
        self.detail_anchor_btn.setFixedWidth(78)
        self.detail_anchor_btn.setToolTip(f"将此备份设为 {self.config.hotkey_quick_load} 快速读档目标")
        self.detail_anchor_btn.clicked.connect(self._toggle_anchor_selected_snapshot)
        self.detail_anchor_btn.hide()
        tb.addWidget(self.detail_anchor_btn)

        self.detail_edit_btn = QPushButton("编辑信息")
        self.detail_edit_btn.setObjectName("LacquerActionBtn")
        self.detail_edit_btn.setFixedHeight(25)
        self.detail_edit_btn.setFixedWidth(74)
        self.detail_edit_btn.setToolTip("编辑备份名称、标签、Boss 关联与备注")
        self.detail_edit_btn.clicked.connect(self._edit_selected_snapshot)
        self.detail_edit_btn.hide()
        tb.addWidget(self.detail_edit_btn)

        self.detail_restore_btn = QPushButton("恢复到游戏")
        self.detail_restore_btn.setObjectName("LacquerActionBtn")
        self.detail_restore_btn.setFixedHeight(25)
        self.detail_restore_btn.setFixedWidth(92)
        self.detail_restore_btn.clicked.connect(self._restore_selected_snapshot)
        self.detail_restore_btn.hide()
        tb.addWidget(self.detail_restore_btn)
        self._toolbar_layout = tb

        self.save_path_combo = QComboBox(self)
        self.save_path_combo.hide()
        self.save_path_combo.currentIndexChanged.connect(self._on_save_path_changed)

        self.quick_save_btn = _BrushActionButton("快速备份")
        self.quick_save_btn.setToolTip(f"快速备份 ({self.config.hotkey_quick_save})")
        self.quick_save_btn.clicked.connect(lambda: self.perform_quick_save(source="manual"))

        self.advanced_menu = QMenu(self)
        self.advanced_menu.aboutToShow.connect(self._sync_restore_quick_action)
        self.save_path_menu = self.advanced_menu.addMenu("切换游戏存档")
        self.save_path_menu.aboutToShow.connect(self._rebuild_save_path_menu)
        self.advanced_menu.addAction("查看当前游戏存档", self.show_live_save)
        self.advanced_menu.addSeparator()
        self.boss_preset_menu = self.advanced_menu.addMenu("Boss 战前一键备份")
        self.boss_preset_menu.aboutToShow.connect(self._rebuild_boss_preset_menu)
        self.restore_quick_action = self.advanced_menu.addAction("恢复最新备份", self._confirm_and_restore_latest)
        self.advanced_menu.addSeparator()
        self.tools_menu = self.advanced_menu.addMenu("更多工具")
        self.tools_menu.addAction("扫描本机存档", self._discover_and_select_save)
        self.tools_menu.addAction("选择游戏存档文件…", self._browse_save_file)
        self.tools_menu.addAction("导入外部存档…", self._import_external_save)
        self.tools_menu.addSeparator()
        self.slot_migration_action = self.tools_menu.addAction("角色槽位迁移…")
        self.watch_action = QAction("自动监听存档变化", self)
        self.watch_action.setCheckable(True)
        self.watch_action.setChecked(self.config.auto_watch_enabled)
        self.watch_action.toggled.connect(self._on_toggle_watch)
        self.advanced_menu.addAction(self.watch_action)
        self.advanced_menu.addAction("设置…", self.open_settings)

        more_btn = QPushButton("")
        more_btn.setObjectName("HeaderBtn")
        more_btn.setIcon(create_sekiro_icon("more_dots", 15, "#C2B6A4"))
        more_btn.setIconSize(QSize(15, 15))
        more_btn.setToolTip("菜单与设置")
        more_btn.setMenu(self.advanced_menu)
        tb.addWidget(more_btn)

        self.window_min_btn = QPushButton("")
        self.window_min_btn.setObjectName("WindowControlBtn")
        self.window_min_btn.setIcon(create_sekiro_icon("win_min", 15, "#D4C8B4"))
        self.window_min_btn.setIconSize(QSize(15, 15))
        self.window_min_btn.setToolTip("最小化")
        self.window_min_btn.clicked.connect(self.showMinimized)
        tb.addWidget(self.window_min_btn)
        self.window_max_btn = QPushButton("")
        self.window_max_btn.setObjectName("WindowControlBtn")
        self.window_max_btn.setIcon(create_sekiro_icon("win_max", 15, "#D4C8B4"))
        self.window_max_btn.setIconSize(QSize(15, 15))
        self.window_max_btn.setToolTip("最大化 / 还原")
        self.window_max_btn.clicked.connect(self._toggle_window_state)
        tb.addWidget(self.window_max_btn)
        self.window_close_btn = QPushButton("")
        self.window_close_btn.setObjectName("WindowCloseBtn")
        self.window_close_btn.setIcon(create_sekiro_icon("win_close", 15, "#D4C8B4"))
        self.window_close_btn.setIconSize(QSize(15, 15))
        self.window_close_btn.setToolTip("关闭")
        self.window_close_btn.clicked.connect(self.close)
        tb.addWidget(self.window_close_btn)

        root.addWidget(toolbar)

        self.content_stack = QStackedWidget()

        # --- Library page -------------------------------------------------------
        self.library_page = QWidget()
        self.library_page.setObjectName("LibraryPage")
        library_layout = QVBoxLayout(self.library_page)
        library_layout.setContentsMargins(24, 108, 24, 16)
        library_layout.setSpacing(8)

        list_header = QHBoxLayout()
        list_header.setContentsMargins(0, 0, 0, 0)
        list_header.setSpacing(12)
        title = _BrushTitleLabel("存档列表", font_size=52, with_underline=True)
        list_header.addWidget(title)
        list_header.addStretch(1)
        list_header.addWidget(self.quick_save_btn, 0, Qt.AlignVCenter)
        library_layout.addLayout(list_header)

        # Left-aligned 56%-width search box with embedded filter toggle inside right margin.
        search_row = QHBoxLayout()
        search_row.setContentsMargins(0, 4, 0, 6)
        search_row.setSpacing(8)
        self.snap_search_edit = _SearchLineEdit()
        self.snap_search_edit.setPlaceholderText("搜索存档…")
        self.snap_search_edit.setClearButtonEnabled(True)
        self.snap_search_edit.setMinimumWidth(280)
        self.snap_search_edit.setMaximumWidth(400)
        self.snap_search_edit.textChanged.connect(self._refresh_snapshot_list)

        self._filter_toggle_action = self.snap_search_edit.addAction(
            create_sekiro_icon("list", 14, "#7C6A56"),
            QLineEdit.TrailingPosition,
        )
        self._filter_toggle_action.setCheckable(True)
        self._filter_toggle_action.setToolTip("按地图 / Boss 筛选")
        self._filter_toggle_action.toggled.connect(lambda checked: self._filter_bar.setVisible(checked))
        search_row.addWidget(self.snap_search_edit, 1)
        search_row.addStretch(1)
        library_layout.addLayout(search_row)

        # Collapsible 1-click cascading location/Boss filter bar (synced with hidden combos for tests).
        self._syncing_filter = False
        self._filter_bar = QWidget()
        fh = QHBoxLayout(self._filter_bar)
        fh.setContentsMargins(0, 0, 0, 4)
        fh.setSpacing(8)
        self.snap_map_combo = QComboBox(self._filter_bar)
        self.snap_map_combo.addItem("全部地图", "all")
        self.snap_map_combo.currentIndexChanged.connect(self._on_snap_map_filter_changed)
        self.snap_map_combo.hide()
        self.snap_boss_combo = QComboBox(self._filter_bar)
        self.snap_boss_combo.setIconSize(QSize(20, 20))
        self.snap_boss_combo.addItem("全部 Boss / 精英", "all")
        self.snap_boss_combo.currentIndexChanged.connect(self._on_snap_boss_filter_changed)
        self.snap_boss_combo.hide()

        self.snap_filter_menu_btn = _EncounterMenuButton(include_unassigned=True, parent=self._filter_bar)
        self.snap_filter_menu_btn.setText("筛选：全部地点 / Boss")
        self.snap_filter_menu_btn.selectionChanged.connect(self._on_filter_menu_picked)
        self._reset_filter_btn = QPushButton("重置")
        self._reset_filter_btn.setFixedHeight(30)
        self._reset_filter_btn.setEnabled(False)
        self._reset_filter_btn.clicked.connect(self._reset_snapshot_filters)
        fh.addWidget(self.snap_filter_menu_btn, 1)
        fh.addWidget(self._reset_filter_btn)
        self._filter_bar.hide()
        library_layout.addWidget(self._filter_bar)
        self._refresh_snap_boss_combo()

        self.snapshot_list = QListWidget()
        self.snapshot_list.setWordWrap(False)
        self.snapshot_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.snapshot_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.snapshot_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.snapshot_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.snapshot_list.customContextMenuRequested.connect(self._show_snapshot_context_menu)
        self.snapshot_list.setItemDelegate(SnapshotItemDelegate(self.snapshot_list))
        self.snapshot_list.itemDoubleClicked.connect(lambda *_: self._view_selected_snapshot())
        library_layout.addWidget(self.snapshot_list, 1)

        self.snap_empty_lbl = QLabel(self.snapshot_list)
        self.snap_empty_lbl.setObjectName("MutedLabel")
        self.snap_empty_lbl.setAlignment(Qt.AlignCenter)
        self.snap_empty_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.snap_empty_lbl.hide()
        self.content_stack.addWidget(self.library_page)

        # --- Detail page --------------------------------------------------------
        self.detail_page = QWidget()
        self.detail_page.setObjectName("DetailPage")
        detail_layout = QVBoxLayout(self.detail_page)
        detail_layout.setContentsMargins(0, 0, 0, 0)
        detail_layout.setSpacing(0)

        detail_header = _DetailHeroFrame()
        detail_header.setObjectName("HeroHeader")
        detail_header.setFixedHeight(148)
        dh = QVBoxLayout(detail_header)
        dh.setContentsMargins(24, 12, 24, 2)
        dh.setSpacing(4)

        self.back_to_list_btn = QPushButton("存档列表")
        self.back_to_list_btn.setObjectName("BackLinkBtn")
        self.back_to_list_btn.setIcon(create_sekiro_icon("back_arrow", 14, "#1B1512"))
        self.back_to_list_btn.setIconSize(QSize(14, 14))
        self.back_to_list_btn.setCursor(Qt.PointingHandCursor)
        self.back_to_list_btn.clicked.connect(self.back_to_library)
        back_row = QHBoxLayout()
        back_row.setContentsMargins(0, 0, 0, 0)
        back_row.addWidget(self.back_to_list_btn)
        back_row.addStretch(1)
        dh.addLayout(back_row)

        self.detail_title_lbl = _BrushTitleLabel("存档详情", font_size=48, with_underline=False)
        dh.addWidget(self.detail_title_lbl)

        self._hero_meta_row = _HeroMetaRow()
        dh.addWidget(self._hero_meta_row)
        self.detail_note_lbl = QLabel("")
        self.detail_note_lbl.setObjectName("MutedLabel")
        self.detail_note_lbl.setContentsMargins(20, 0, 0, 0)
        self.detail_note_lbl.hide()
        dh.addWidget(self.detail_note_lbl)
        dh.addStretch(1)
        detail_layout.addWidget(detail_header)

        self.inspector = SaveInspectorPanel()
        self.inspector.set_slot_persistence(self._persist_slot_index, self._recall_slot_index)

        # Host slot selector & slot migration cleanly in the lacquer top bar during detail view.
        self._toolbar_layout.insertWidget(self._detail_bar_slot_idx, self.inspector.slot_combo)
        self.slot_migration_action.triggered.connect(self.inspector.open_slot_migration)

        detail_layout.addWidget(self.inspector, 1)
        self.content_stack.addWidget(self.detail_page)
        self.content_stack.setCurrentWidget(self.library_page)
        root.addWidget(self.content_stack, 1)

        # Hide status bar to match the borderless washi canvas mockup.
        self.statusBar().hide()

    # --- Frameless Resize Support ---

    def _hit_test_edge(self, pos: QPoint) -> str:
        if self.isMaximized():
            return ""
        m = self._RESIZE_MARGIN
        edge = ""
        if pos.y() <= m:
            edge += "T"
        elif pos.y() >= self.height() - m:
            edge += "B"
        if pos.x() <= m:
            edge += "L"
        elif pos.x() >= self.width() - m:
            edge += "R"
        return edge

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.XButton1 and self._view_mode != "library":
            self.back_to_library()
            event.accept()
            return
        if event.button() == Qt.LeftButton:
            edge = self._hit_test_edge(event.pos())
            if edge:
                self._resize_edge = edge
                self._resize_start_pos = event.globalPos()
                self._resize_start_geom = self.geometry()
                event.accept()
                return
        super().mousePressEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self._view_mode != "library":
            self.back_to_library()
            event.accept()
            return
        if self._view_mode == "library" and self.snapshot_list.hasFocus():
            if event.key() in (Qt.Key_Return, Qt.Key_Enter):
                self._view_selected_snapshot()
                event.accept()
                return
            if event.key() == Qt.Key_Delete:
                self._delete_selected_snapshots()
                event.accept()
                return
        super().keyPressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._resize_edge and self._resize_start_pos is not None and self._resize_start_geom is not None:
            delta = event.globalPos() - self._resize_start_pos
            g = QRect(self._resize_start_geom)
            min_w, min_h = self.minimumWidth(), self.minimumHeight()
            if "L" in self._resize_edge:
                new_left = min(g.right() - min_w + 1, g.left() + delta.x())
                g.setLeft(new_left)
            if "R" in self._resize_edge:
                g.setWidth(max(min_w, g.width() + delta.x()))
            if "T" in self._resize_edge:
                new_top = min(g.bottom() - min_h + 1, g.top() + delta.y())
                g.setTop(new_top)
            if "B" in self._resize_edge:
                g.setHeight(max(min_h, g.height() + delta.y()))
            self.setGeometry(g)
            event.accept()
            return
        edge = self._hit_test_edge(event.pos())
        if edge in ("TL", "BR"):
            self.setCursor(Qt.SizeFDiagCursor)
        elif edge in ("TR", "BL"):
            self.setCursor(Qt.SizeBDiagCursor)
        elif edge in ("L", "R"):
            self.setCursor(Qt.SizeHorCursor)
        elif edge in ("T", "B"):
            self.setCursor(Qt.SizeVerCursor)
        else:
            self.unsetCursor()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._resize_edge = ""
        self._resize_start_pos = None
        self._resize_start_geom = None
        super().mouseReleaseEvent(event)

    def _toggle_window_state(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.window_max_btn.setIcon(create_sekiro_icon("win_max", 13, "#B5AA9A"))
        else:
            self.showMaximized()
            self.window_max_btn.setIcon(create_sekiro_icon("win_restore", 13, "#B5AA9A"))

    def _sync_empty_overlay(self) -> None:
        if not hasattr(self, "snap_empty_lbl"):
            return
        self.snap_empty_lbl.setGeometry(self.snapshot_list.rect().adjusted(0, 40, 0, 0))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._sync_empty_overlay()

    def _init_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(create_app_icon(64), self)
        tray.setToolTip(APP_NAME)
        menu = QMenu()

        act_show = QAction("显示主窗口", self)
        act_show.triggered.connect(self._restore_from_tray)
        act_save = QAction("快速备份", self)
        act_save.triggered.connect(lambda: self.perform_quick_save(source="hotkey"))
        act_load = QAction("快速读档（锚定/最新）", self)
        act_load.triggered.connect(lambda: self.perform_quick_load(require_confirm=True))
        act_quit = QAction("退出程序", self)
        act_quit.triggered.connect(self._quit_app)

        menu.addAction(act_show)
        menu.addSeparator()
        menu.addAction(act_save)
        menu.addAction(act_load)
        menu.addSeparator()
        menu.addAction(act_quit)

        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray_icon = tray

    def _restore_from_tray(self) -> None:
        self._refresh_game_status()
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._restore_from_tray()

    def _quit_app(self) -> None:
        self._force_quit = True
        self.close()

    # --- Discovery & Active Save ---

    def _active_save_path(self) -> Optional[Path]:
        data = self.save_path_combo.currentData()
        if data:
            return Path(str(data))
        if self.config.save_file_path:
            return Path(self.config.save_file_path)
        return None

    def _discover_and_select_save(self) -> None:
        discovered = discover_sekiro_saves()
        self.save_path_combo.blockSignals(True)
        self.save_path_combo.clear()
        seen_paths = set()
        for idx, loc in enumerate(discovered, 1):
            path = Path(loc.sl2_path)
            path_str = str(path)
            seen_paths.add(path_str.lower())
            self.save_path_combo.addItem(f"本机存档 {idx}", path_str)
            self.save_path_combo.setItemData(self.save_path_combo.count() - 1, path_str, Qt.ToolTipRole)
        if self.config.save_file_path and Path(self.config.save_file_path).exists():
            cfg_str = str(Path(self.config.save_file_path))
            if cfg_str.lower() not in seen_paths:
                self.save_path_combo.insertItem(0, f"已选存档 · {Path(cfg_str).name}", cfg_str)
                self.save_path_combo.setItemData(0, cfg_str, Qt.ToolTipRole)
            idx = self.save_path_combo.findData(cfg_str)
            if idx >= 0:
                self.save_path_combo.setCurrentIndex(idx)
        elif self.save_path_combo.count() > 0:
            self.save_path_combo.setCurrentIndex(0)
            self.config.save_file_path = str(self.save_path_combo.currentData())
        else:
            self.save_path_combo.addItem("未选择存档", "")
        self.save_path_combo.blockSignals(False)
        self._on_save_path_changed()

    def _set_active_save_path(self, path: Path) -> None:
        p_str = str(path)
        self.save_path_combo.blockSignals(True)
        idx = self.save_path_combo.findData(p_str)
        if idx < 0:
            self.save_path_combo.insertItem(0, f"已选存档 · {path.name}", p_str)
            self.save_path_combo.setItemData(0, p_str, Qt.ToolTipRole)
            idx = 0
        self.save_path_combo.setCurrentIndex(idx)
        self.save_path_combo.blockSignals(False)
        self.config.save_file_path = p_str
        self.config.save(self._config_path)
        self._on_save_path_changed()

    def _on_save_path_changed(self) -> None:
        path = self._active_save_path()
        if path is not None:
            self.config.save_file_path = str(path)
            self.config.save(self._config_path)
        self._restart_watcher_if_enabled()
        self._refresh_live_save_button()
        if self._view_mode == "live":
            self.show_live_save()

    @staticmethod
    def _slot_key_for_path(path: Optional[str]) -> str:
        if not path:
            return ""
        try:
            import hashlib

            return hashlib.sha256(str(path).lower().encode("utf-8")).hexdigest()[:16]
        except Exception as exc:
            _log.warning("Failed to hash save path %s: %s", path, exc)
            return ""

    def _persist_slot_index(self, slot_idx: int) -> None:
        key = self._slot_key_for_path(self._active_save_path())
        if not key:
            return
        if self.config.last_slot_save_key == key and self.config.last_slot_index == slot_idx:
            return
        self.config.last_slot_index = slot_idx
        self.config.last_slot_save_key = key
        try:
            self.config.save(self._config_path)
        except Exception as exc:
            _log.warning("Failed to save last_slot_index: %s", exc)

    def _recall_slot_index(self) -> int:
        key = self._slot_key_for_path(self._active_save_path())
        if not key or self.config.last_slot_save_key != key:
            return -1
        return self.config.last_slot_index

    def _browse_save_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择只狼 S0000.sl2 存档文件", "", "Sekiro Save (*.sl2);;All Files (*)"
        )
        if file_path:
            self._set_active_save_path(Path(file_path))

    def create_demo_sample(self, silent: bool = False) -> Path:
        sample_dir = Path(self.config.backup_dir).parent / "sample"
        sample_dir.mkdir(parents=True, exist_ok=True)
        sample_sl2 = sample_dir / "S0000.sl2"

        if not self.backup_manager.records:
            early_bytes = generate_sample_save(variant=0)
            sample_sl2.write_bytes(early_bytes)
            self.backup_manager.create_snapshot(
                sample_sl2,
                name="天守阁·弦一郎战前",
                source="manual",
                tag="Boss战前",
                note="自动生成的示例快照，可用于预览存档列表与攻略进度。",
                pinned=False,
            )

        late_bytes = generate_sample_save(variant=1)
        sample_sl2.write_bytes(late_bytes)
        self._set_active_save_path(sample_sl2)
        self._refresh_snapshot_catalog()
        self.show_live_save()

        if not silent:
            self._notify("已生成示例存档", f"已加载演示存档 {sample_sl2.name}", level="success")
        return sample_sl2

    # --- Runtime Services ---

    def _apply_runtime_services(self) -> None:
        if self.hotkey_manager is not None:
            if self.config.hotkeys_enabled:
                actions = {
                    "quick_save": self.config.hotkey_quick_save,
                    "tagged_save": self.config.hotkey_tagged_save,
                }
                if self.config.hotkey_quick_load_enabled:
                    actions["quick_load"] = self.config.hotkey_quick_load
                result = self.hotkey_manager.register_actions(actions)
                failed = [msg for ok, msg in result.values() if not ok]
                if failed:
                    _log.warning("Hotkey registration conflicts: %s", "; ".join(failed))
            else:
                self.hotkey_manager.unregister_all()
        self.quick_save_btn.setText("快速备份")
        self.quick_save_btn.setToolTip(f"快速备份 ({self.config.hotkey_quick_save})")
        self._disarm_quick_load()
        if self._view_mode == "snapshot":
            self._update_detail_anchor_button(self._selected_snapshot())
        self.watch_action.blockSignals(True)
        self.watch_action.setChecked(self.config.auto_watch_enabled)
        self.watch_action.blockSignals(False)
        self._restart_watcher_if_enabled()

    def _restart_watcher_if_enabled(self) -> None:
        self.watcher.stop()
        path = self._active_save_path()
        if self.config.auto_watch_enabled and path is not None and path.parent.exists():
            self.watcher.start(path, self.config.auto_watch_debounce_sec)

    def _on_toggle_watch(self, checked: bool) -> None:
        self.config.auto_watch_enabled = checked
        self.config.save(self._config_path)
        self._apply_runtime_services()
        self.statusBar().showMessage("已开启自动监听。" if checked else "已关闭自动监听。")

    def _refresh_game_status(self) -> None:
        running, _pid = is_sekiro_running()
        if running:
            self._status_dot.set_color(QColor("#8EC47A"))
            self.game_status_badge.setText("游戏状态：运行中")
            self.game_status_badge.setObjectName("BadgeOk")
            self.game_status_badge.setStyleSheet("color: #9DC38C; background: transparent; border: none;")
        else:
            self._status_dot.set_color(QColor("#8E8376"))
            self.game_status_badge.setText("游戏状态：未运行")
            self.game_status_badge.setObjectName("BadgeGold")
            self.game_status_badge.setStyleSheet("color: #D6CBB8; background: transparent; border: none;")

    def _on_hotkey_triggered(self, action: str) -> None:
        if action == "quick_save":
            self.perform_quick_save(source="hotkey")
        elif action == "quick_load":
            if self.config.hotkey_quick_load_enabled:
                self.perform_quick_load()
        elif action == "tagged_save":
            self.perform_tagged_save()

    def _on_watched_save_modified(self, _path_str: str) -> None:
        path = self._active_save_path()
        if path is None or not path.exists():
            return
        rec, msg = self.backup_manager.create_snapshot(path, source="auto", tag="自动备份", deduplicate=True)
        if rec is not None:
            self._refresh_snapshot_catalog()
            self._refresh_live_save_button()
            if self._view_mode == "live":
                self.show_live_save()
            self.statusBar().showMessage(msg)

    def _notify(
        self,
        title: str,
        msg: str,
        level: str = "info",
        sound: str = "save",
        duration_ms: int = 2500,
    ) -> None:
        self.statusBar().showMessage(f"{title}: {msg}")
        if self.config.osd_enabled:
            self.osd.show_message(title, msg, level=level, duration_ms=duration_ms)
        if self.config.sound_enabled and sound:
            play_feedback_sound(sound)

    def _current_live_area_name(self) -> str:
        analysis = getattr(self.inspector, "_analysis", None)
        if analysis is not None and analysis.primary_slot is not None:
            area = analysis.primary_slot.area_name
            if area in MAP_ORDER:
                return area
        return ""

    def _encounter_menu_icon(self, opt: EncounterOption, size: int = 24) -> QIcon:
        if opt.kind == "boss":
            pm = get_boss_portrait_pixmap(
                opt.target_id, opt.category, "clean", size=size, fallback_char=opt.name_cn[:1]
            )
        else:
            pm = get_elite_portrait_pixmap(
                opt.target_id, opt.category, "clean", size=size, fallback_char=opt.name_cn[:1]
            )
        return QIcon(pm)

    def _populate_encounter_submenu(self, target_menu: QMenu, opts: List[EncounterOption], callback) -> None:
        bosses = [o for o in opts if o.kind == "boss"]
        elites = [o for o in opts if o.kind == "elite"]
        for opt in bosses:
            act = target_menu.addAction(self._encounter_menu_icon(opt, 24), f"[Boss] {opt.name_cn}")
            act.triggered.connect(lambda _checked=False, o=opt: callback(o))
        if elites:
            if bosses:
                elite_sub = target_menu.addMenu(
                    create_sekiro_icon("idol", 16, "#7CB8C9"), f"精英敌人 ({len(elites)})"
                )
            else:
                elite_sub = target_menu
            for opt in elites:
                act = elite_sub.addAction(self._encounter_menu_icon(opt, 24), f"[精英] {opt.name_cn}")
                act.triggered.connect(lambda _checked=False, o=opt: callback(o))

    def _rebuild_save_path_menu(self) -> None:
        self.save_path_menu.clear()
        if self.save_path_combo.count() == 0:
            empty = self.save_path_menu.addAction("未发现游戏存档")
            empty.setEnabled(False)
            return
        for index in range(self.save_path_combo.count()):
            path = str(self.save_path_combo.itemData(index) or "")
            if path:
                p = Path(path)
                label = f"{p.parent.name} · {p.name}" if p.parent.name else p.name
            else:
                label = self.save_path_combo.itemText(index)
            action = self.save_path_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(index == self.save_path_combo.currentIndex())
            action.setToolTip(path or label)
            action.triggered.connect(
                lambda _checked=False, row=index: self.save_path_combo.setCurrentIndex(row)
            )

    def _rebuild_boss_preset_menu(self) -> None:
        self.boss_preset_menu.clear()

        by_map = dict(get_encounters_by_map())
        current_area = self._current_live_area_name()
        if current_area and current_area in by_map:
            cur_sub = self.boss_preset_menu.addMenu(
                create_sekiro_icon("star", 16, "#7CB8C9"),
                f"当前区域：{current_area}",
            )
            self._populate_encounter_submenu(cur_sub, by_map[current_area], self.perform_boss_quick_save)
            self.boss_preset_menu.addSeparator()
        for map_name, opts in get_encounters_by_map():
            boss_cnt = sum(1 for o in opts if o.kind == "boss")
            elite_cnt = len(opts) - boss_cnt
            sub = self.boss_preset_menu.addMenu(
                create_sekiro_icon("boss" if boss_cnt else "idol", 16, "#DF6B5E" if boss_cnt else "#7CB8C9"),
                f"{map_name}  ({boss_cnt} Boss / {elite_cnt} 精英)",
            )
            self._populate_encounter_submenu(sub, opts, self.perform_boss_quick_save)

    def perform_boss_quick_save(self, opt: EncounterOption) -> None:
        self.perform_quick_save(
            source="manual",
            custom_name=f"{opt.name_cn} 战前",
            tag="Boss战前",
            map_name=opt.map_name,
            boss_id=opt.target_id,
            boss_kind=opt.kind,
            boss_name=opt.name_cn,
            pinned=False,
        )

    def perform_quick_save(
        self,
        source: str = "hotkey",
        custom_name: str = "",
        tag: str = "",
        note: str = "",
        pinned: bool = False,
        map_name: str = "",
        boss_id: str = "",
        boss_kind: str = "",
        boss_name: str = "",
    ) -> None:
        path = self._active_save_path()
        if path is None or not path.exists():
            self._notify("快速备份失败", "未找到有效的 S0000.sl2 存档路径。", level="error", sound="error")
            return

        used_tag = tag or "快速备份"
        rec, msg = self.backup_manager.create_snapshot(
            path,
            name=custom_name,
            source=source,
            tag=used_tag,
            note=note,
            pinned=pinned,
            deduplicate=False,
            map_name=map_name,
            boss_id=boss_id,
            boss_kind=boss_kind,
            boss_name=boss_name,
        )
        if rec is None:
            self._notify("快速备份失败", msg, level="error", sound="error")
            return

        self._refresh_snapshot_catalog()
        if self._view_mode == "live":
            self.show_live_save()
        self._notify("存档备份已保存", rec.name, level="success", sound="save")

    def perform_tagged_save(self) -> None:
        self._restore_from_tray()
        dlg = BossQuickSaveDialog(default_map=self._current_live_area_name(), parent=self)
        if dlg.exec_() == BossQuickSaveDialog.Accepted:
            name, tag, note, pinned, map_name, boss_id, boss_kind, boss_name = dlg.values()
            self.perform_quick_save(
                source="manual",
                custom_name=name,
                tag=tag,
                note=note,
                pinned=pinned,
                map_name=map_name,
                boss_id=boss_id,
                boss_kind=boss_kind,
                boss_name=boss_name,
            )

    def _sync_restore_quick_action(self) -> None:
        if not hasattr(self, "restore_quick_action"):
            return
        _target, is_anchored = self.resolve_quick_load_target()
        self.restore_quick_action.setText("恢复锚定备份" if is_anchored else "恢复最新备份")

    def _confirm_and_restore_latest(self) -> None:
        target, _is_anchored = self.resolve_quick_load_target()
        if target is None:
            QMessageBox.information(self, "无法恢复", "备份库中还没有可恢复的备份。")
            return
        self._confirm_and_restore(target)

    def _disarm_quick_load(self) -> None:
        self._armed_quick_load_id = None
        self._armed_quick_load_deadline = 0.0
        if self._armed_quick_load_timer.isActive():
            self._armed_quick_load_timer.stop()

    def resolve_quick_load_target(self) -> Tuple[Optional[SnapshotRecord], bool]:
        """Return (snapshot, is_anchored), falling back to latest if anchor is unset or stale."""
        anchored_id = (getattr(self.config, "anchored_snapshot_id", "") or "").strip()
        if anchored_id:
            anchored = self.backup_manager.get_by_id(anchored_id)
            if anchored is not None:
                return anchored, True
            self.config.anchored_snapshot_id = ""
            try:
                self.config.save(self._config_path)
            except OSError:
                pass
        return self.backup_manager.get_latest_restorable(), False

    def set_anchored_snapshot(self, snapshot_id: str) -> None:
        """Pin or clear the persistent quick-load target snapshot and update UI."""
        self.config.anchored_snapshot_id = (snapshot_id or "").strip()
        try:
            self.config.save(self._config_path)
        except OSError as exc:
            _log.warning("Failed to save anchored_snapshot_id: %s", exc)
        self._disarm_quick_load()
        self._refresh_snapshot_list()
        if self._view_mode == "snapshot":
            self._update_detail_anchor_button(self._selected_snapshot())
        if self.config.anchored_snapshot_id:
            rec = self.backup_manager.get_by_id(self.config.anchored_snapshot_id)
            name = rec.name if rec is not None else self.config.anchored_snapshot_id
            self._notify("已锚定快速读档目标", f"{name}（按两次 {self.config.hotkey_quick_load} 快速恢复）", level="info", sound="info")
        else:
            self._notify("已取消锚定", f"{self.config.hotkey_quick_load} 将恢复最新备份", level="info", sound="")
        self._sync_restore_quick_action()

    def _toggle_anchor_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            return
        if getattr(self.config, "anchored_snapshot_id", "") == rec.id:
            self.set_anchored_snapshot("")
        else:
            self.set_anchored_snapshot(rec.id)

    def _update_detail_anchor_button(self, record: Optional[SnapshotRecord]) -> None:
        if not hasattr(self, "detail_anchor_btn"):
            return
        is_anchored = record is not None and getattr(self.config, "anchored_snapshot_id", "") == record.id
        hk = getattr(self.config, "hotkey_quick_load", "Shift+F9") or "Shift+F9"
        if is_anchored:
            self.detail_anchor_btn.setText("已锚定")
            self.detail_anchor_btn.setToolTip(f"当前已锚定为 {hk} 快速读档目标（点击取消）")
        else:
            self.detail_anchor_btn.setText("锚定读档")
            self.detail_anchor_btn.setToolTip(f"将此备份设为 {hk} 快速读档目标")

    def perform_quick_load(self, require_confirm: Optional[bool] = None) -> None:
        target, is_anchored = self.resolve_quick_load_target()
        if target is None:
            self._disarm_quick_load()
            self._notify("无法恢复", "备份库中还没有可恢复的备份。", level="error", sound="error")
            return

        need_confirm = (
            getattr(self.config, "quick_load_confirm_double_press", True)
            if require_confirm is None
            else require_confirm
        )
        if need_confirm:
            now = time.monotonic()
            if self._armed_quick_load_id == target.id and now <= self._armed_quick_load_deadline:
                self._disarm_quick_load()
                self._do_restore_record(target)
                return

            hk = getattr(self.config, "hotkey_quick_load", "Shift+F9") or "Shift+F9"
            label = "锚定目标" if is_anchored else "最新备份"
            self._armed_quick_load_id = target.id
            self._armed_quick_load_deadline = now + 3.0
            self._armed_quick_load_timer.start(3000)
            self._notify(
                f"再按一次 {hk} 确认恢复",
                f"{label}：{target.name}（3 秒内有效）",
                level="info",
                sound="arm",
                duration_ms=3000,
            )
            return

        self._disarm_quick_load()
        self._do_restore_record(target)

    def _do_restore_record(self, rec: SnapshotRecord) -> None:
        target = self._active_save_path()
        if target is None:
            self._notify("恢复失败", "未设置目标 S0000.sl2 路径。", level="error", sound="error")
            return

        self.watcher.suppress_for(4.0)
        ok, msg, _pre = self.backup_manager.restore_snapshot(
            rec.id,
            target,
            sync_bak=self.config.sync_bak_on_restore,
            create_pre_backup=getattr(self.config, "backup_before_restore", False),
        )
        self._refresh_snapshot_catalog()
        if ok:
            if self._view_mode == "live":
                self.show_live_save()
            running, _ = is_sekiro_running()
            tip = "若游戏正在运行，请先退回标题画面后再点「继续游戏」读取。" if running else msg
            self._notify("备份已写回游戏", f"{rec.name} — {tip}", level="success", sound="load")
        else:
            self._notify("恢复失败", msg, level="error", sound="error")

    # --- Snapshot List Operations ---

    def _refresh_live_save_button(self) -> None:
        path = self._active_save_path()
        has_live = path is not None and path.exists()
        if hasattr(self, "live_bar_btn"):
            self.live_bar_btn.setVisible(self._view_mode == "library" and has_live)

    def _create_safety_backup_for_path(self, target: Path) -> None:
        if not getattr(self.config, "backup_before_restore", False):
            self.statusBar().showMessage("已按设置跳过恢复前自动备份")
            return
        self.watcher.suppress_for(3.0)
        self.backup_manager.create_snapshot(
            target,
            name=f"修改前自动保护 ({target.name})",
            source="pre_restore",
            tag="恢复前备份",
            deduplicate=False,
        )
        self._refresh_snapshot_catalog()

    def _selected_snapshot(self) -> Optional[SnapshotRecord]:
        item = self.snapshot_list.currentItem()
        if item is None:
            return None
        snap_id = item.data(Qt.UserRole)
        return self.backup_manager.get_by_id(snap_id)

    @staticmethod
    def _display_snapshot_title(record: SnapshotRecord) -> str:
        defaults = {
            "hotkey": ("快速存档", "快速备份"),
            "auto": ("自动备份", "自动备份"),
            "manual": ("手动快照", "快速备份"),
            "pre_restore": ("恢复前自动保护", "恢复前保护"),
        }
        prefix, compact = defaults.get(record.source, ("", ""))
        if prefix and (
            record.name == prefix
            or record.name.startswith(f"{prefix} [")
            or record.name.startswith(f"{prefix} ")
        ):
            return compact
        return record.name

    def _sync_filter_menu_from_combos(self) -> None:
        if getattr(self, "_syncing_filter", False) or not hasattr(self, "snap_filter_menu_btn"):
            return
        m = self.snap_map_combo.currentData() or "all"
        b = self.snap_boss_combo.currentData() or "all"
        self._syncing_filter = True
        try:
            opt = find_encounter(b) if b != "all" else None
            self.snap_filter_menu_btn._option = opt
            self.snap_filter_menu_btn._map_name = opt.map_name if opt is not None else ("" if m == "all" else m)
            self.snap_filter_menu_btn._sync_label()
            if m == "all" and b == "all":
                self.snap_filter_menu_btn.setText("筛选：全部地点 / Boss")
        finally:
            self._syncing_filter = False
        self._update_filter_indicator()

    def _on_filter_menu_picked(self) -> None:
        if getattr(self, "_syncing_filter", False):
            return
        self._syncing_filter = True
        try:
            map_name, boss_id, _kind, _bname = self.snap_filter_menu_btn.selected_classification()
            m_target = map_name or "all"
            m_idx = self.snap_map_combo.findData(m_target)
            self.snap_map_combo.blockSignals(True)
            self.snap_map_combo.setCurrentIndex(m_idx if m_idx >= 0 else 0)
            self.snap_map_combo.blockSignals(False)
            self._refresh_snap_boss_combo()
            b_target = boss_id or "all"
            b_idx = self.snap_boss_combo.findData(b_target)
            self.snap_boss_combo.blockSignals(True)
            self.snap_boss_combo.setCurrentIndex(b_idx if b_idx >= 0 else 0)
            self.snap_boss_combo.blockSignals(False)
            if not map_name and not boss_id:
                self.snap_filter_menu_btn.setText("筛选：全部地点 / Boss")
        finally:
            self._syncing_filter = False
        self._update_filter_indicator()
        self._refresh_snapshot_list()

    def _reset_snapshot_filters(self) -> None:
        self._syncing_filter = True
        try:
            self.snap_map_combo.blockSignals(True)
            self.snap_map_combo.setCurrentIndex(0)
            self.snap_map_combo.blockSignals(False)
            self._refresh_snap_boss_combo()
            self.snap_boss_combo.blockSignals(True)
            self.snap_boss_combo.setCurrentIndex(0)
            self.snap_boss_combo.blockSignals(False)
            self.snap_filter_menu_btn._pick("", None)
            self.snap_filter_menu_btn.setText("筛选：全部地点 / Boss")
        finally:
            self._syncing_filter = False
        self._update_filter_indicator()
        self._refresh_snapshot_list()

    def _update_filter_indicator(self) -> None:
        m = self.snap_map_combo.currentData() or "all"
        b = self.snap_boss_combo.currentData() or "all"
        active = (m != "all") or (b != "all")
        if hasattr(self, "_filter_toggle_action"):
            self._filter_toggle_action.setIcon(
                create_sekiro_icon("list", 14, "#9B2514" if active else "#7C6A56")
            )
            self._filter_toggle_action.setToolTip(
                "筛选已生效（点击展开或重置）" if active else "按地图 / Boss 筛选"
            )
        if hasattr(self, "_reset_filter_btn"):
            self._reset_filter_btn.setEnabled(active)

    def _on_snap_map_filter_changed(self) -> None:
        self._refresh_snap_boss_combo()
        self._sync_filter_menu_from_combos()
        self._refresh_snapshot_list()

    def _on_snap_boss_filter_changed(self) -> None:
        self._sync_filter_menu_from_combos()
        self._refresh_snapshot_list()

    def _refresh_snap_boss_combo(self) -> None:
        selected_map = self.snap_map_combo.currentData() or "all"
        prev_boss = self.snap_boss_combo.currentData()

        self.snap_boss_combo.blockSignals(True)
        self.snap_boss_combo.clear()
        self.snap_boss_combo.addItem("全部 Boss / 精英", "all")

        by_map = dict(get_encounters_by_map())
        if selected_map != "all":
            opts = by_map.get(selected_map, [])
        else:
            seen_ids = set()
            opts = []
            for rec in self.backup_manager.records:
                if rec.boss_id and rec.boss_id not in seen_ids:
                    found = find_encounter(rec.boss_id)
                    if found is not None:
                        seen_ids.add(rec.boss_id)
                        opts.append(found)
            if not opts:
                for _m, m_opts in get_encounters_by_map():
                    for opt in m_opts:
                        if opt.kind == "boss":
                            opts.append(opt)

        for opt in opts:
            prefix = "[Boss]" if opt.kind == "boss" else "[精英]"
            self.snap_boss_combo.addItem(
                self._encounter_menu_icon(opt, 20), f"{prefix} {opt.name_cn}", opt.target_id
            )

        b_idx = self.snap_boss_combo.findData(prev_boss)
        if b_idx >= 0:
            self.snap_boss_combo.setCurrentIndex(b_idx)
        self.snap_boss_combo.blockSignals(False)

    def _refresh_snap_map_combo(self) -> None:
        current_map = self.snap_map_combo.currentData() or "all"
        map_counts: dict = {}
        for record in self.backup_manager.records:
            area = record.map_name or (record.summary or {}).get("area_name", "")
            if area in MAP_ORDER:
                map_counts[area] = map_counts.get(area, 0) + 1
        self.snap_map_combo.blockSignals(True)
        self.snap_map_combo.clear()
        self.snap_map_combo.addItem("全部地图", "all")
        for area in MAP_ORDER:
            count = map_counts.get(area, 0)
            self.snap_map_combo.addItem(f"{area} ({count})" if count else area, area)
        match = self.snap_map_combo.findData(current_map)
        if match >= 0:
            self.snap_map_combo.setCurrentIndex(match)
        self.snap_map_combo.blockSignals(False)
        self._refresh_snap_boss_combo()

    def _refresh_snapshot_catalog(self) -> None:
        """Refresh map/boss filter options and reload snapshot cards after record mutations."""
        self._refresh_snap_map_combo()
        self._refresh_snapshot_list()

    def _refresh_snapshot_list(self) -> None:
        previous = self._selected_snapshot()
        previous_id = previous.id if previous else None
        query = self.snap_search_edit.text().strip().casefold()
        selected_map = self.snap_map_combo.currentData() or "all"
        selected_boss = self.snap_boss_combo.currentData() or "all"
        ordered = sorted(
            self.backup_manager.records,
            key=lambda record: record.created_at,
            reverse=True,
        )
        self.snapshot_list.blockSignals(True)
        self.snapshot_list.clear()
        anchored_id = (getattr(self.config, "anchored_snapshot_id", "") or "").strip()
        shown = 0
        for record in ordered:
            summary = record.summary or {}
            location = record.map_name or summary.get("area_name", "")
            location = location if location and location != "未知区域" else ""
            idol_name = (summary.get("idol_name") or "").strip()
            idol_picture_id = int(summary.get("idol_picture_id") or 0) or default_idol_picture_for_area(location)
            world_tod = int(summary.get("world_tod") or 0)
            boss_label = record.boss_name.strip()
            if selected_map != "all" and location != selected_map:
                continue
            if selected_boss != "all" and record.boss_id != selected_boss:
                continue
            if query and query not in f"{record.name} {record.tag} {location} {idol_name} {boss_label} {record.note}".casefold():
                continue
            is_anchored = bool(anchored_id) and record.id == anchored_id
            tag_label = record.tag or "未分类"
            row = SnapshotRow(
                title=self._display_snapshot_title(record),
                tag=tag_label,
                time=record.display_time,
                journey="",
                location=location,
                boss=boss_label,
                note=record.note,
                pinned=False,
                anchored=is_anchored,
                idol_name=idol_name,
                idol_picture_id=idol_picture_id,
                world_tod=world_tod,
            )
            item = QListWidgetItem(row.plain_text())
            item.setData(Qt.UserRole, record.id)
            item.setData(SNAPSHOT_ROW_ROLE, row)
            tip_parts = [record.name, record.display_time]
            if is_anchored:
                tip_parts.append(f"★ 已锚定为 {self.config.hotkey_quick_load} 快速读档目标")
            place_tip = f"{location} · {idol_name}" if (location and idol_name and idol_name not in location) else (location or idol_name)
            if place_tip or boss_label:
                tip_parts.append(" · ".join(p for p in (place_tip, boss_label) if p))
            if record.note:
                tip_parts.append(f"备注：{record.note}")
            item.setToolTip("\n".join(tip_parts) + "\n双击或按回车查看详情")
            self.snapshot_list.addItem(item)
            shown += 1
        self._update_filter_indicator()
        if shown == 0:
            active_path = self._active_save_path()
            if not self.backup_manager.records:
                if active_path is None or not active_path.exists():
                    empty_msg = "尚未检测到游戏存档。请点击右上角「···」→「更多工具」选择 S0000.sl2。"
                else:
                    empty_msg = "还没有存档备份。点击右上角「快速备份」创建第一份。"
            else:
                empty_msg = "没有符合筛选条件的备份。"
            self.snap_empty_lbl.setText(empty_msg)
            self._sync_empty_overlay()
            self.snap_empty_lbl.show()
        else:
            self.snap_empty_lbl.hide()
        if previous_id:
            for index in range(self.snapshot_list.count()):
                if self.snapshot_list.item(index).data(Qt.UserRole) == previous_id:
                    self.snapshot_list.setCurrentRow(index)
                    break
        elif shown:
            self.snapshot_list.setCurrentRow(0)
        self.snapshot_list.blockSignals(False)
        current = self.snapshot_list.currentItem()
        if current is not None:
            self.snapshot_list.scrollToItem(current, QAbstractItemView.PositionAtTop)
        self.snapshot_list.verticalScrollBar().setValue(0)
        self._refresh_live_save_button()

    def _show_snapshot_context_menu(self, pos) -> None:
        item = self.snapshot_list.itemAt(pos)
        if item is None:
            return
        if not item.isSelected():
            self.snapshot_list.setCurrentItem(item)
        record = self._selected_snapshot()
        if record is None:
            return
        selected_recs = self._selected_snapshots()
        del_label = f"批量删除选中的 {len(selected_recs)} 份备份…" if len(selected_recs) > 1 else "删除此备份…"
        menu = QMenu(self)
        menu.addAction("查看存档详情", self._view_selected_snapshot)
        menu.addAction("恢复到游戏", self._restore_selected_snapshot)
        is_anchored = getattr(self.config, "anchored_snapshot_id", "") == record.id
        anchor_label = (
            "取消快速读档锚定"
            if is_anchored
            else f"设为快速读档锚定 ({self.config.hotkey_quick_load})"
        )
        menu.addAction(anchor_label, lambda r_id=record.id, active=is_anchored: self.set_anchored_snapshot("" if active else r_id))
        menu.addSeparator()
        menu.addAction("编辑备份信息…", self._edit_selected_snapshot)
        menu.addSeparator()
        menu.addAction(del_label, self._delete_selected_snapshots)
        menu.exec_(self.snapshot_list.mapToGlobal(pos))

    def _confirm_and_restore(self, rec: SnapshotRecord) -> None:
        running, _ = is_sekiro_running()
        auto_bak = getattr(self.config, "backup_before_restore", False)
        parts = [f"确定将备份「{rec.name}」写回到当前游戏存档（S0000.sl2）吗？"]
        if running:
            parts.append(
                "\n\n⚠️ 检测到《只狼》正在运行：请先在游戏内退回【标题画面】，恢复后再点「继续游戏」读取，否则游戏内存会覆盖写回的存档。"
            )
        if auto_bak:
            parts.append("\n• 写回前会自动备份一份当前的 S0000.sl2。")
        else:
            parts.append("\n• 将直接覆盖当前游戏存档（如需恢复前自动备份，可在设置中开启）。")

        ans = QMessageBox.question(
            self,
            "确认恢复存档",
            "".join(parts),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if ans == QMessageBox.Yes:
            self._do_restore_record(rec)

    def _restore_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            QMessageBox.information(self, "提示", "请先选择一份备份。")
            return
        self._confirm_and_restore(rec)

    def _edit_selected_snapshot(self) -> None:
        record = self._selected_snapshot()
        if record is None:
            return
        dialog = EditSnapshotDialog(
            record.name,
            record.tag,
            record.note,
            record.pinned,
            self,
            map_name=record.map_name,
            boss_id=record.boss_id,
            boss_kind=record.boss_kind,
            boss_name=record.boss_name,
        )
        if dialog.exec_() == EditSnapshotDialog.Accepted:
            name, tag, note, pinned = dialog.values()
            map_name, boss_id, boss_kind, boss_name = dialog.classification()
            self.backup_manager.update_snapshot(
                record.id,
                name=name,
                tag=tag,
                note=note,
                pinned=pinned,
                map_name=map_name,
                boss_id=boss_id,
                boss_kind=boss_kind,
                boss_name=boss_name,
            )
            self._refresh_snapshot_catalog()
            if self._view_mode == "snapshot":
                self._view_selected_snapshot()

    def _selected_snapshots(self) -> List[SnapshotRecord]:
        records: List[SnapshotRecord] = []
        seen = set()
        for item in self.snapshot_list.selectedItems():
            snap_id = item.data(Qt.UserRole)
            if not snap_id or snap_id in seen:
                continue
            record = self.backup_manager.get_by_id(snap_id)
            if record is not None:
                seen.add(snap_id)
                records.append(record)
        return records

    def _delete_selected_snapshots(self) -> None:
        records = self._selected_snapshots()
        if not records:
            record = self._selected_snapshot()
            records = [record] if record is not None else []
        if not records:
            return

        targets = list(records)
        if len(targets) == 1:
            answer = QMessageBox.question(
                self, "删除快照", f"确定删除「{targets[0].name}」吗？此操作不可撤销。",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
        else:
            answer = QMessageBox.question(
                self, "确认批量删除",
                f"确定删除选中的 {len(targets)} 份快照吗？此操作不可撤销。",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
        if answer != QMessageBox.Yes:
            return

        removed = 0
        deleted_ids = {record.id for record in targets}
        for record in targets:
            if self.backup_manager.delete_snapshot(record.id):
                removed += 1
        if getattr(self.config, "anchored_snapshot_id", "") in deleted_ids:
            self.config.anchored_snapshot_id = ""
            try:
                self.config.save(self._config_path)
            except OSError:
                pass
            self._disarm_quick_load()
        self._refresh_snapshot_catalog()
        self.back_to_library()
        self._notify("已删除", f"{removed} 份快照", level="info", sound="")

    def _delete_selected_snapshot(self) -> None:
        self._delete_selected_snapshots()

    def _import_external_save(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入外部 Sekiro .sl2 存档", "", "Sekiro Save (*.sl2);;All Files (*)"
        )
        if not path:
            return
        rec, msg = self.backup_manager.import_external_save(path)
        self._refresh_snapshot_catalog()
        if rec is not None:
            self._notify("导入成功", rec.name, level="success", sound="save")
        else:
            QMessageBox.warning(self, "导入失败", msg)

    # --- Inspector View Modes ---

    def show_live_save(self) -> None:
        self._view_mode = "live"
        self._paper_canvas.set_page_mode("detail")
        self.content_stack.setCurrentWidget(self.detail_page)
        self.detail_title_lbl.setText("当前游戏存档")
        path = self._active_save_path()
        self.live_bar_btn.hide()
        self.detail_anchor_btn.hide()
        self.detail_edit_btn.hide()
        self.detail_restore_btn.hide()
        self.detail_note_lbl.hide()
        if path is None or not path.exists():
            self._hero_meta_row.set_meta("", "未找到游戏存档文件", "")
            self.inspector.set_analysis(None)
            return
        self._hero_meta_row.set_meta("", path.name, "当前存档")
        try:
            analysis = parse_save_file(path)
            slot = analysis.primary_slot
            if slot is not None:
                live_loc = (
                    f"{slot.area_name} · {slot.idol_name}"
                    if slot.idol_name and slot.idol_name not in (slot.area_name or "")
                    else (slot.area_name or slot.idol_name or path.name)
                )
                self._hero_meta_row.set_meta(slot.playtime_str, live_loc, "当前存档")
            self.inspector.set_analysis(analysis, path.name)
        except Exception as exc:
            _log.exception("Failed to parse live save %s", path)
            self.inspector.set_analysis(None)
            self.statusBar().showMessage(f"解析存档失败：{exc}")

    def _view_selected_snapshot(self) -> None:
        record = self._selected_snapshot()
        if record is None:
            return
        snapshot_path = self.backup_manager.get_snapshot_path(record)
        if not snapshot_path.exists():
            QMessageBox.warning(self, "文件缺失", f"快照文件不存在：{snapshot_path}")
            return
        self._view_mode = "snapshot"
        self._paper_canvas.set_page_mode("detail")
        self.content_stack.setCurrentWidget(self.detail_page)
        self.detail_title_lbl.setText(self._display_snapshot_title(record))
        location = record.map_name or (record.summary or {}).get("area_name", "")
        loc_clean = location if (location and location != "未知区域") else ""
        short_time = (record.display_time or "")[:16]
        self._hero_meta_row.set_meta(short_time, loc_clean, record.tag or "")
        note_clean = (record.note or "").strip()
        if note_clean:
            self.detail_note_lbl.setText(f"备注：{note_clean.replace(chr(10), ' ')}")
            self.detail_note_lbl.setToolTip(note_clean)
            self.detail_note_lbl.show()
        else:
            self.detail_note_lbl.clear()
            self.detail_note_lbl.hide()
        self.live_bar_btn.hide()
        self._update_detail_anchor_button(record)
        self.detail_anchor_btn.show()
        self.detail_edit_btn.show()
        self.detail_restore_btn.setEnabled(True)
        self.detail_restore_btn.show()
        self.detail_restore_btn.setText("恢复到游戏")
        try:
            analysis = parse_save_file(snapshot_path)
            pslot = analysis.primary_slot
            if pslot is not None and (pslot.idol_name or pslot.idol_picture_id):
                snap_loc = (
                    f"{loc_clean} · {pslot.idol_name}"
                    if loc_clean and pslot.idol_name and pslot.idol_name not in loc_clean
                    else (loc_clean or pslot.idol_name)
                )
                self._hero_meta_row.set_meta(short_time, snap_loc, record.tag or "")
                summary = record.summary if isinstance(record.summary, dict) else {}
                if (
                    summary.get("idol_picture_id") != pslot.idol_picture_id
                    or summary.get("idol_name") != pslot.idol_name
                    or summary.get("world_tod") != pslot.world_tod
                ):
                    summary["idol_spawn_id"] = pslot.idol_spawn_id
                    summary["idol_name"] = pslot.idol_name
                    summary["idol_picture_id"] = pslot.idol_picture_id
                    summary["world_tod"] = pslot.world_tod
                    record.summary = summary
                    try:
                        self.backup_manager.save_index()
                    except Exception:
                        pass
                    self._refresh_snapshot_list()
            self.inspector.set_analysis(analysis, record.name)
        except Exception as exc:
            _log.exception("Failed to parse snapshot %s", snapshot_path)
            QMessageBox.warning(self, "解析失败", f"无法读取此存档：{exc}")

    def back_to_library(self) -> None:
        self._view_mode = "library"
        self._paper_canvas.set_page_mode("library")
        self.inspector.slot_combo.hide()
        self.detail_anchor_btn.hide()
        self.detail_edit_btn.hide()
        self.detail_restore_btn.hide()
        self.detail_note_lbl.hide()
        self.content_stack.setCurrentWidget(self.library_page)
        self._refresh_live_save_button()

    def _reload_current_view(self) -> None:
        if self._view_mode == "snapshot":
            self._view_selected_snapshot()
        elif self._view_mode == "live":
            self.show_live_save()
        else:
            self._refresh_live_save_button()

    # --- Settings & Window Events ---

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.config, self)
        if dlg.exec_() == SettingsDialog.Accepted:
            old_dir = Path(self.config.backup_dir)
            dlg.apply_to_config(self.config)
            self.config.save(self._config_path)
            self.backup_manager.max_auto_backups = self.config.max_auto_backups
            if Path(self.config.backup_dir) != old_dir:
                self.backup_manager.set_backup_dir(self.config.backup_dir)
                self._refresh_snapshot_catalog()
            self._apply_runtime_services()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".sl2"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            local = url.toLocalFile()
            if local.lower().endswith(".sl2"):
                rec, msg = self.backup_manager.import_external_save(local)
                self._refresh_snapshot_catalog()
                if rec is not None:
                    self._notify("已拖入并导入存档", rec.name, level="success", sound="save")
                else:
                    QMessageBox.warning(self, "导入失败", msg)
                break

    def closeEvent(self, event) -> None:
        if (
            not self._force_quit
            and self.config.minimize_to_tray
            and self._tray_icon is not None
            and self._tray_icon.isVisible()
        ):
            event.ignore()
            self.hide()
            self._tray_icon.showMessage(
                APP_NAME,
                "已最小化到系统托盘，全局快捷键仍在后台运行。",
                QSystemTrayIcon.Information,
                2000,
            )
            return

        self._poll_timer.stop()
        self.watcher.stop()
        if self.hotkey_manager is not None:
            self.hotkey_manager.shutdown()
        if self._tray_icon is not None:
            self._tray_icon.hide()
        self.osd.close()
        event.accept()
