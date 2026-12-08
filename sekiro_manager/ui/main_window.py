"""Main application window for Sekiro Save Manager & Binary Save Analyzer."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from PyQt5.QtCore import QSize, Qt, QTimer
from PyQt5.QtGui import QBrush, QColor, QDragEnterEvent, QDropEvent, QLinearGradient, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from sekiro_manager import APP_NAME, __version__
from sekiro_manager.config import AppConfig, get_default_data_dir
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
    find_encounter,
    generate_sample_save,
    get_encounters_by_map,
    parse_save_file,
)
from sekiro_manager.ui.dialogs import BossQuickSaveDialog, EditSnapshotDialog, SettingsDialog
from sekiro_manager.ui.icons import (
    create_kanji_seal_pixmap,
    create_sekiro_icon,
    get_boss_portrait_pixmap,
    get_elite_portrait_pixmap,
    get_snapshot_icon,
    load_app_logo_pixmap,
    load_banner_pixmap,
)
from sekiro_manager.ui.inspector_panel import SaveInspectorPanel
from sekiro_manager.ui.osd import OsdNotification
from sekiro_manager.ui.theme import create_app_icon


class _AshinaBannerFrame(QFrame):
    """Top toolbar frame with Ashina sumi-e panorama, obsidian scrim, and gold trim."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        rect = self.rect()
        path = QPainterPath()
        path.addRoundedRect(1.0, 1.0, max(1.0, rect.width() - 2.0), max(1.0, rect.height() - 2.0), 10.0, 10.0)
        painter.setClipPath(path)

        banner = load_banner_pixmap()
        if banner is not None and not banner.isNull():
            scaled = banner.scaled(rect.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            sx = max(0, (scaled.width() - rect.width()) // 2)
            sy = max(0, (scaled.height() - rect.height()) // 2)
            painter.setOpacity(0.50)
            painter.drawPixmap(0, 0, scaled, sx, sy, rect.width(), rect.height())
            painter.setOpacity(1.0)

        scrim = QLinearGradient(0, 0, rect.width(), 0)
        scrim.setColorAt(0.0, QColor(14, 17, 20, 228))
        scrim.setColorAt(0.45, QColor(16, 19, 23, 188))
        scrim.setColorAt(1.0, QColor(14, 17, 20, 222))
        painter.fillRect(rect, QBrush(scrim))

        # Shinobi vermilion bottom hairline accent
        painter.setPen(QPen(QColor(184, 51, 42, 145), 1.2))
        painter.drawLine(14, rect.height() - 2, rect.width() - 14, rect.height() - 2)
        painter.end()


class MainWindow(QMainWindow):
    """Primary desktop window orchestrating save management, hotkeys, watcher, and analysis."""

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
        self.setWindowIcon(create_app_icon(64))
        self.resize(1340, 840)
        self.setAcceptDrops(True)

        self._config_path = config_path or AppConfig.default_config_path()
        self.config = config or AppConfig.load(self._config_path)
        self._app = app or QApplication.instance()
        self._force_quit = False
        self._view_mode = "live"  # "live" | "snapshot"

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
        self._refresh_snapshot_list()
        self._refresh_game_status()
        self._apply_runtime_services()

    # --- UI Construction ---

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 10, 10, 8)
        root.setSpacing(10)

        # Top Toolbar Card with Ashina sumi-e banner
        toolbar = _AshinaBannerFrame()
        toolbar.setObjectName("BannerToolbar")
        tb_layout = QVBoxLayout(toolbar)
        tb_layout.setContentsMargins(14, 10, 14, 10)
        tb_layout.setSpacing(8)

        row1 = QHBoxLayout()
        row1.setSpacing(10)

        self.logo_img_lbl = QLabel()
        self.logo_img_lbl.setFixedSize(44, 44)
        self.logo_img_lbl.setStyleSheet("background: transparent; border: none;")
        self.logo_img_lbl.setPixmap(load_app_logo_pixmap(44))
        row1.addWidget(self.logo_img_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        brand_row = QHBoxLayout()
        brand_row.setSpacing(6)
        logo = QLabel("苇名藏书阁 · 只狼存档管理器")
        logo.setObjectName("BrandTitle")
        self.seal_lbl = QLabel()
        self.seal_lbl.setFixedSize(22, 22)
        self.seal_lbl.setStyleSheet("background: transparent; border: none;")
        self.seal_lbl.setPixmap(create_kanji_seal_pixmap("忍", size=22))
        brand_row.addWidget(logo)
        brand_row.addWidget(self.seal_lbl)
        brand_row.addStretch(1)

        brand_sub = QLabel("SEKIRO: SHADOWS DIE TWICE · 苇名古卷存档守护与深度解析")
        brand_sub.setObjectName("BrandSub")
        title_col.addLayout(brand_row)
        title_col.addWidget(brand_sub)
        row1.addLayout(title_col)

        self.game_status_badge = QLabel("游戏状态: 检测中")
        self.game_status_badge.setObjectName("BadgeGold")
        row1.addWidget(self.game_status_badge)

        self.hotkey_status_badge = QLabel("快捷键: 未启用")
        self.hotkey_status_badge.setObjectName("BadgeGold")
        row1.addWidget(self.hotkey_status_badge)

        row1.addStretch(1)

        self.quick_save_btn = QPushButton("快速备份")
        self.quick_save_btn.setObjectName("PrimaryGoldBtn")
        self.quick_save_btn.setIcon(create_sekiro_icon("save", 18, "#FFF8E6"))
        self.quick_save_btn.clicked.connect(lambda: self.perform_quick_save(source="manual"))

        self.boss_preset_menu = QMenu(self)
        self.boss_preset_menu.aboutToShow.connect(self._rebuild_boss_preset_menu)
        self.boss_preset_save_btn = QPushButton("Boss战前存档")
        self.boss_preset_save_btn.setIcon(create_sekiro_icon("boss", 18, "#DF6B5E"))
        self.boss_preset_save_btn.setStyleSheet("padding: 6px 22px 6px 13px;")
        self.boss_preset_save_btn.setMenu(self.boss_preset_menu)

        self.quick_load_btn = QPushButton("恢复最新快照")
        self.quick_load_btn.setObjectName("VermilionBtn")
        self.quick_load_btn.setIcon(create_sekiro_icon("restore", 18, "#F2B4AC"))
        self.quick_load_btn.clicked.connect(self.perform_quick_load)

        self.watch_toggle_btn = QPushButton("自动监听: 关")
        self.watch_toggle_btn.setCheckable(True)
        self.watch_toggle_btn.setChecked(self.config.auto_watch_enabled)
        self.watch_toggle_btn.setIcon(create_sekiro_icon("watch", 18, "#7CB8C9"))
        self.watch_toggle_btn.clicked.connect(self._on_toggle_watch)

        settings_btn = QPushButton("设置 / 快捷键")
        settings_btn.setIcon(create_sekiro_icon("settings", 18, "#C8C3B9"))
        settings_btn.clicked.connect(self.open_settings)

        row1.addWidget(self.quick_save_btn)
        row1.addWidget(self.boss_preset_save_btn)
        row1.addWidget(self.quick_load_btn)
        row1.addWidget(self.watch_toggle_btn)
        row1.addWidget(settings_btn)
        tb_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(8)

        path_lbl = QLabel("目标存档：")
        path_lbl.setObjectName("MutedLabel")
        self.save_path_combo = QComboBox()
        self.save_path_combo.setMinimumWidth(420)
        self.save_path_combo.currentIndexChanged.connect(self._on_save_path_changed)

        refresh_saves_btn = QPushButton("扫描本机存档")
        refresh_saves_btn.clicked.connect(self._discover_and_select_save)

        browse_save_btn = QPushButton("选择 .sl2...")
        browse_save_btn.clicked.connect(self._browse_save_file)

        sample_btn = QPushButton("生成示例存档 (演示)")
        sample_btn.clicked.connect(self.create_demo_sample)

        row2.addWidget(path_lbl)
        row2.addWidget(self.save_path_combo, 1)
        row2.addWidget(refresh_saves_btn)
        row2.addWidget(browse_save_btn)
        row2.addWidget(sample_btn)
        tb_layout.addLayout(row2)

        root.addWidget(toolbar)

        # Main Splitter
        splitter = QSplitter(Qt.Horizontal)

        # Left Pane: Snapshot List
        left_card = QFrame()
        left_card.setObjectName("PanelCard")
        left_card.setMinimumWidth(360)
        left_card.setMaximumWidth(500)
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(10, 10, 10, 10)
        left_layout.setSpacing(8)

        lhdr = QHBoxLayout()
        lhdr.setSpacing(6)
        lseal = QLabel()
        lseal.setFixedSize(20, 20)
        lseal.setPixmap(create_kanji_seal_pixmap("卷", "#6E221A", "#E6A38A", "#FFF5E8", size=20))
        ltitle = QLabel("存档快照库")
        ltitle.setObjectName("SectionTitle")
        self.snap_count_lbl = QLabel("0 份")
        self.snap_count_lbl.setObjectName("MutedLabel")
        lhdr.addWidget(lseal)
        lhdr.addWidget(ltitle, 1)
        lhdr.addWidget(self.snap_count_lbl)
        left_layout.addLayout(lhdr)

        filter_row = QHBoxLayout()
        self.snap_search_edit = QLineEdit()
        self.snap_search_edit.setPlaceholderText("搜索名称 / 地图 / Boss / 攻击力...")
        self.snap_search_edit.textChanged.connect(self._refresh_snapshot_list)
        self.snap_tag_combo = QComboBox()
        self.snap_tag_combo.addItem("全部标签", "all")
        self.snap_tag_combo.currentIndexChanged.connect(self._refresh_snapshot_list)
        filter_row.addWidget(self.snap_search_edit, 1)
        filter_row.addWidget(self.snap_tag_combo)
        left_layout.addLayout(filter_row)

        boss_filter_row = QHBoxLayout()
        boss_filter_row.setSpacing(6)
        self.snap_map_combo = QComboBox()
        self.snap_map_combo.addItem("全部地图", "all")
        self.snap_map_combo.currentIndexChanged.connect(self._on_snap_map_filter_changed)
        self.snap_boss_combo = QComboBox()
        self.snap_boss_combo.setIconSize(QSize(20, 20))
        self.snap_boss_combo.addItem("全部 Boss / 精英", "all")
        self.snap_boss_combo.currentIndexChanged.connect(self._refresh_snapshot_list)
        boss_filter_row.addWidget(self.snap_map_combo, 1)
        boss_filter_row.addWidget(self.snap_boss_combo, 1)
        left_layout.addLayout(boss_filter_row)

        self.snapshot_list = QListWidget()
        self.snapshot_list.setIconSize(QSize(36, 36))
        self.snapshot_list.setWordWrap(True)
        self.snapshot_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.snapshot_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.snapshot_list.customContextMenuRequested.connect(self._show_snapshot_context_menu)
        self.snapshot_list.currentItemChanged.connect(self._on_snapshot_selected)
        self.snapshot_list.itemDoubleClicked.connect(lambda _it: self._view_selected_snapshot())
        left_layout.addWidget(self.snapshot_list, 1)

        # Snapshot action bar
        act_row1 = QHBoxLayout()
        self.btn_restore = QPushButton("恢复到游戏")
        self.btn_restore.setObjectName("VermilionBtn")
        self.btn_restore.clicked.connect(self._restore_selected_snapshot)

        self.btn_edit_snap = QPushButton("编辑备注")
        self.btn_edit_snap.clicked.connect(self._edit_selected_snapshot)

        self.btn_pin_snap = QPushButton("置顶")
        self.btn_pin_snap.clicked.connect(self._toggle_pin_selected_snapshot)

        act_row1.addWidget(self.btn_restore)
        act_row1.addWidget(self.btn_edit_snap)
        act_row1.addWidget(self.btn_pin_snap)
        left_layout.addLayout(act_row1)

        act_row2 = QHBoxLayout()
        self.btn_diff_live = QPushButton("与当前对比")
        self.btn_diff_live.clicked.connect(self._diff_selected_with_live)

        self.btn_import_snap = QPushButton("导入 .sl2")
        self.btn_import_snap.clicked.connect(self._import_external_save)

        self.btn_export_snap = QPushButton("导出")
        self.btn_export_snap.clicked.connect(self._export_selected_snapshot)

        self.btn_delete_snap = QPushButton("删除")
        self.btn_delete_snap.clicked.connect(self._delete_selected_snapshot)

        act_row2.addWidget(self.btn_diff_live)
        act_row2.addWidget(self.btn_import_snap)
        act_row2.addWidget(self.btn_export_snap)
        act_row2.addWidget(self.btn_delete_snap)
        left_layout.addLayout(act_row2)

        splitter.addWidget(left_card)

        # Right Pane: View mode toggle + SaveInspectorPanel
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(6)

        mode_bar = QHBoxLayout()
        self.view_live_btn = QPushButton("正在检视：当前实时游戏存档")
        self.view_live_btn.setCheckable(True)
        self.view_live_btn.setChecked(True)
        self.view_live_btn.setIcon(create_sekiro_icon("idol", 16, "#7CB8C9"))
        self.view_live_btn.clicked.connect(self.show_live_save)

        self.view_snap_btn = QPushButton("检视选中快照")
        self.view_snap_btn.setCheckable(True)
        self.view_snap_btn.setIcon(create_sekiro_icon("scroll", 16, "#C8C3B9"))
        self.view_snap_btn.clicked.connect(self._view_selected_snapshot)

        reload_btn = QPushButton("重新解析")
        reload_btn.clicked.connect(self._reload_current_view)

        mode_bar.addWidget(self.view_live_btn)
        mode_bar.addWidget(self.view_snap_btn)
        mode_bar.addStretch(1)
        mode_bar.addWidget(reload_btn)
        right_layout.addLayout(mode_bar)

        self.inspector = SaveInspectorPanel()
        self.inspector.set_compare_sources_provider(self._get_compare_sources)
        self.inspector.set_pre_write_backup_callback(self._create_safety_backup_for_path)
        self.inspector.file_modified.connect(self._on_inspector_file_modified)
        right_layout.addWidget(self.inspector, 1)

        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)

        root.addWidget(splitter, 1)
        self.statusBar().showMessage("就绪 · 拖拽任意 S0000.sl2 到窗口即可解析或导入")

    def _init_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        tray = QSystemTrayIcon(create_app_icon(64), self)
        tray.setToolTip(APP_NAME)
        menu = QMenu()

        act_show = QAction("显示主窗口", self)
        act_show.triggered.connect(self._restore_from_tray)
        act_save = QAction("立即快速备份", self)
        act_save.triggered.connect(lambda: self.perform_quick_save(source="hotkey"))
        act_load = QAction("恢复最新快照", self)
        act_load.triggered.connect(self.perform_quick_load)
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
        for loc in discovered:
            p_str = str(loc.sl2_path)
            seen_paths.add(p_str.lower())
            self.save_path_combo.addItem(f"[本机 Steam:{loc.steam_id}] {p_str}", p_str)

        if self.config.save_file_path and Path(self.config.save_file_path).exists():
            cfg_str = str(Path(self.config.save_file_path))
            if cfg_str.lower() not in seen_paths:
                self.save_path_combo.insertItem(0, f"[已选存档] {cfg_str}", cfg_str)
            idx = self.save_path_combo.findData(cfg_str)
            if idx >= 0:
                self.save_path_combo.setCurrentIndex(idx)
        elif self.save_path_combo.count() > 0:
            self.save_path_combo.setCurrentIndex(0)
            self.config.save_file_path = str(self.save_path_combo.currentData())

        self.save_path_combo.blockSignals(False)
        self._on_save_path_changed()

    def _set_active_save_path(self, path: Path) -> None:
        p_str = str(path)
        self.save_path_combo.blockSignals(True)
        idx = self.save_path_combo.findData(p_str)
        if idx < 0:
            self.save_path_combo.insertItem(0, f"[自定义] {p_str}", p_str)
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
        if self._view_mode == "live":
            self.show_live_save()

    def _browse_save_file(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择只狼 S0000.sl2 存档文件", "", "Sekiro Save (*.sl2);;All Files (*)"
        )
        if file_path:
            self._set_active_save_path(Path(file_path))

    def create_demo_sample(self, silent: bool = False) -> Path:
        """Generate a valid demo S0000.sl2 file and pre-populate one comparison snapshot."""
        sample_dir = Path(self.config.backup_dir).parent / "sample"
        sample_dir.mkdir(parents=True, exist_ok=True)
        sample_sl2 = sample_dir / "S0000.sl2"

        # First create an earlier snapshot variant if snapshot list is empty
        if not self.backup_manager.records:
            early_bytes = generate_sample_save(variant=0)
            sample_sl2.write_bytes(early_bytes)
            self.backup_manager.create_snapshot(
                sample_sl2,
                name="示例：天守阁·弦一郎战前",
                source="manual",
                tag="Boss战前",
                note="自动生成的示例初始快照，可用于测试存档对比 (Diff) 与恢复。",
                pinned=True,
            )

        # Write variant=1 as active live save
        late_bytes = generate_sample_save(variant=1)
        sample_sl2.write_bytes(late_bytes)
        self._set_active_save_path(sample_sl2)
        self._refresh_snapshot_list()
        self.show_live_save()

        if not silent:
            self._notify(
                "已生成示例存档",
                f"已加载演示存档 {sample_sl2.name}（含 2 个有效槽位与对比快照）",
                level="success",
            )
        return sample_sl2

    # --- Runtime Services (Hotkeys, Watcher, Process Polling) ---

    def _apply_runtime_services(self) -> None:
        # Hotkeys
        if self.hotkey_manager is not None:
            if self.config.hotkeys_enabled:
                actions = {
                    "quick_save": self.config.hotkey_quick_save,
                    "tagged_save": self.config.hotkey_tagged_save,
                }
                if self.config.hotkey_quick_load_enabled:
                    actions["quick_load"] = self.config.hotkey_quick_load
                res = self.hotkey_manager.register_actions(actions)
                ok_count = sum(1 for ok, _ in res.values() if ok)
                if ok_count == len(res):
                    if self.config.hotkey_quick_load_enabled:
                        self.hotkey_status_badge.setText(
                            f"快捷键: {self.config.hotkey_quick_save} / {self.config.hotkey_quick_load}"
                        )
                    else:
                        self.hotkey_status_badge.setText(
                            f"快捷键: 备份 {self.config.hotkey_quick_save}（恢复快捷键已关）"
                        )
                    self.hotkey_status_badge.setObjectName("BadgeOk")
                else:
                    failed = [msg for ok, msg in res.values() if not ok]
                    self.hotkey_status_badge.setText(f"快捷键部分冲突 ({ok_count}/{len(res)})")
                    self.hotkey_status_badge.setObjectName("BadgeWarn")
                    self.hotkey_status_badge.setToolTip("\n".join(failed))
            else:
                self.hotkey_manager.unregister_all()
                self.hotkey_status_badge.setText("快捷键: 已禁用")
                self.hotkey_status_badge.setObjectName("BadgeGold")
            self.hotkey_status_badge.style().unpolish(self.hotkey_status_badge)
            self.hotkey_status_badge.style().polish(self.hotkey_status_badge)

        self.quick_save_btn.setText(f"快速备份 ({self.config.hotkey_quick_save})")
        self.quick_load_btn.setText(
            f"恢复最新 ({self.config.hotkey_quick_load})"
            if self.config.hotkey_quick_load_enabled
            else "恢复最新快照"
        )
        self.watch_toggle_btn.setChecked(self.config.auto_watch_enabled)
        self.watch_toggle_btn.setText(
            "自动监听: 开" if self.config.auto_watch_enabled else "自动监听: 关"
        )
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
        self.statusBar().showMessage(
            "已开启自动监听：每次只狼写入 S0000.sl2 后将自动生成去重备份。"
            if checked
            else "已关闭自动监听。"
        )

    def _refresh_game_status(self) -> None:
        running, pid = is_sekiro_running()
        if running:
            self.game_status_badge.setText(f"只狼运行中 (PID {pid})")
            self.game_status_badge.setObjectName("BadgeOk")
        else:
            self.game_status_badge.setText("只狼未运行")
            self.game_status_badge.setObjectName("BadgeGold")
        self.game_status_badge.style().unpolish(self.game_status_badge)
        self.game_status_badge.style().polish(self.game_status_badge)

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
        rec, msg = self.backup_manager.create_snapshot(
            path,
            source="auto",
            tag="自动备份",
            deduplicate=True,
        )
        if rec is not None:
            self._refresh_snapshot_list()
            if self._view_mode == "live":
                self.show_live_save()
            self.statusBar().showMessage(msg)

    # --- Save & Restore Actions ---

    def _notify(self, title: str, msg: str, level: str = "info", sound: str = "save") -> None:
        self.statusBar().showMessage(f"{title}: {msg}")
        if self.config.osd_enabled:
            self.osd.show_message(title, msg, level=level)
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
        from PyQt5.QtGui import QIcon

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

    def _rebuild_boss_preset_menu(self) -> None:
        self.boss_preset_menu.clear()
        custom_act = self.boss_preset_menu.addAction(
            create_sekiro_icon("scroll", 16, "#C8C3B9"),
            f"弹窗选择地图 / Boss 存档 ({self.config.hotkey_tagged_save})...",
        )
        custom_act.triggered.connect(self.perform_tagged_save)

        by_map = dict(get_encounters_by_map())
        current_area = self._current_live_area_name()
        if current_area and current_area in by_map:
            self.boss_preset_menu.addSeparator()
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
            pinned=True,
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

        used_tag = tag or ("快速存档" if source == "hotkey" else "手动快照")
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

        self._refresh_snapshot_list()
        if self._view_mode == "live":
            self.show_live_save()
        self._notify("存档快照已保存", rec.name, level="success", sound="save")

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

    def perform_quick_load(self) -> None:
        latest = self.backup_manager.get_latest_restorable()
        if latest is None:
            self._notify("无法恢复", "快照库中还没有可恢复的备份。", level="error", sound="error")
            return
        self._do_restore_record(latest)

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
        )
        self._refresh_snapshot_list()
        if ok:
            if self._view_mode == "live":
                self.show_live_save()
            running, _ = is_sekiro_running()
            tip = "若游戏正在运行，请先退回标题画面后再点「继续游戏」读取。" if running else msg
            self._notify("快照已恢复", f"{rec.name} — {tip}", level="success", sound="load")
        else:
            self._notify("恢复失败", msg, level="error", sound="error")

    def _create_safety_backup_for_path(self, target: Path) -> None:
        self.watcher.suppress_for(3.0)
        self.backup_manager.create_snapshot(
            target,
            name=f"修改前自动保护 ({target.name})",
            source="pre_restore",
            tag="恢复前备份",
            deduplicate=True,
        )
        self._refresh_snapshot_list()

    def _on_inspector_file_modified(self, _path_str: str) -> None:
        self._reload_current_view()

    # --- Snapshot List Operations ---

    def _selected_snapshot(self) -> Optional[SnapshotRecord]:
        item = self.snapshot_list.currentItem()
        if item is None:
            return None
        snap_id = item.data(Qt.UserRole)
        return self.backup_manager.get_by_id(snap_id)

    def _on_snap_map_filter_changed(self) -> None:
        self._refresh_snap_boss_combo()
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
            self.snap_boss_combo.addItem(self._encounter_menu_icon(opt, 20), f"{prefix} {opt.name_cn}", opt.target_id)

        b_idx = self.snap_boss_combo.findData(prev_boss)
        if b_idx >= 0:
            self.snap_boss_combo.setCurrentIndex(b_idx)
        self.snap_boss_combo.blockSignals(False)

    def _refresh_snapshot_list(self) -> None:
        prev_rec = self._selected_snapshot()
        prev_id = prev_rec.id if prev_rec else None

        # Refresh tag filter items
        current_tag = self.snap_tag_combo.currentData()
        tags = sorted({r.tag for r in self.backup_manager.records if r.tag})
        self.snap_tag_combo.blockSignals(True)
        self.snap_tag_combo.clear()
        self.snap_tag_combo.addItem("全部标签", "all")
        for t in tags:
            self.snap_tag_combo.addItem(t, t)
        t_idx = self.snap_tag_combo.findData(current_tag)
        if t_idx >= 0:
            self.snap_tag_combo.setCurrentIndex(t_idx)
        self.snap_tag_combo.blockSignals(False)

        # Refresh map filter counts
        current_map = self.snap_map_combo.currentData() or "all"
        map_counts: dict[str, int] = {}
        for r in self.backup_manager.records:
            m = r.map_name or (r.summary or {}).get("area_name", "")
            if m in MAP_ORDER:
                map_counts[m] = map_counts.get(m, 0) + 1
        self.snap_map_combo.blockSignals(True)
        self.snap_map_combo.clear()
        self.snap_map_combo.addItem("全部地图", "all")
        for m in MAP_ORDER:
            cnt = map_counts.get(m, 0)
            self.snap_map_combo.addItem(f"{m} ({cnt})" if cnt else m, m)
        m_idx = self.snap_map_combo.findData(current_map)
        if m_idx >= 0:
            self.snap_map_combo.setCurrentIndex(m_idx)
        self.snap_map_combo.blockSignals(False)
        self._refresh_snap_boss_combo()

        tag_filter = self.snap_tag_combo.currentData()
        map_filter = self.snap_map_combo.currentData()
        boss_filter = self.snap_boss_combo.currentData()
        query = self.snap_search_edit.text().strip().lower()

        # Sort pinned first, then created_at desc
        ordered = sorted(
            self.backup_manager.records,
            key=lambda r: (1 if r.pinned else 0, r.created_at),
            reverse=True,
        )

        self.snapshot_list.blockSignals(True)
        self.snapshot_list.clear()
        shown = 0
        for rec in ordered:
            if tag_filter and tag_filter != "all" and rec.tag != tag_filter:
                continue
            s = rec.summary or {}
            rec_map = rec.map_name or s.get("area_name", "")
            if map_filter and map_filter != "all" and rec_map != map_filter:
                continue
            if boss_filter and boss_filter != "all" and rec.boss_id != boss_filter:
                continue
            if query:
                hay = (
                    f"{rec.name} {rec.tag} {rec.note} {rec.map_name} {rec.boss_name} "
                    f"{s.get('ng_label', '')} {s.get('attack_power', '')}"
                ).lower()
                if query not in hay:
                    continue

            pin_prefix = "★ [置顶] " if rec.pinned else ""
            atk = s.get("attack_power", "-")
            hp = s.get("hp", "-")
            max_hp = s.get("max_hp", "-")
            sen = s.get("sen", "-")
            sen_str = f"{sen:,}" if isinstance(sen, int) else str(sen)
            ng = s.get("ng_label", "-")
            area = s.get("area_name", "")
            pt = s.get("playtime_str", "")
            loc_str = f" · {rec.map_name or area}" if (rec.map_name or (area and area != "未知区域")) else ""
            boss_str = f" · {rec.boss_name}" if rec.boss_name else ""
            pt_str = f" · {pt}" if pt and pt != "00:00:00" else ""
            line1 = f"{pin_prefix}{rec.name}"
            line2 = f"[{rec.tag}] {rec.display_time} · {ng}{loc_str}{boss_str}{pt_str}\n攻{atk} · 血{hp}/{max_hp} · 钱{sen_str}"
            if rec.note:
                line2 += f" · 备注: {rec.note[:40]}"

            item = QListWidgetItem(f"{line1}\n{line2}")
            item.setData(Qt.UserRole, rec.id)
            opt = find_encounter(rec.boss_id) if rec.boss_id else None
            if opt is not None:
                item.setIcon(self._encounter_menu_icon(opt, 36))
            else:
                item.setIcon(get_snapshot_icon(rec.tag, rec.source, rec.pinned, 34))
            if rec.pinned:
                item.setForeground(QColor("#E8DFCC"))
            self.snapshot_list.addItem(item)
            shown += 1

        self.snap_count_lbl.setText(f"{shown} / {len(self.backup_manager.records)} 份")
        if prev_id:
            for i in range(self.snapshot_list.count()):
                if self.snapshot_list.item(i).data(Qt.UserRole) == prev_id:
                    self.snapshot_list.setCurrentRow(i)
                    break
        self.snapshot_list.blockSignals(False)
        self.inspector.refresh_diff_sources()

    def _on_snapshot_selected(self, current: Optional[QListWidgetItem], _prev) -> None:
        if current is None:
            return
        if self._view_mode == "snapshot":
            self._view_selected_snapshot()

    def _show_snapshot_context_menu(self, pos) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            return
        menu = QMenu(self)
        menu.addAction("检视此快照数据", self._view_selected_snapshot)
        menu.addAction("恢复此快照到游戏", self._restore_selected_snapshot)
        menu.addAction("与当前实时存档对比", self._diff_selected_with_live)
        menu.addSeparator()
        classify_menu = menu.addMenu(create_sekiro_icon("boss", 16, "#DF6B5E"), "快速归类到地图 / Boss")
        for map_name, opts in get_encounters_by_map():
            m_sub = classify_menu.addMenu(map_name)
            self._populate_encounter_submenu(
                m_sub,
                opts,
                lambda opt, r=rec: self._assign_snapshot_encounter(r, opt),
            )
        menu.addAction("编辑名称 / 标签 / 备注", self._edit_selected_snapshot)
        menu.addAction("取消置顶" if rec.pinned else "置顶保护", self._toggle_pin_selected_snapshot)
        menu.addAction("导出 .sl2 文件", self._export_selected_snapshot)
        menu.addSeparator()
        menu.addAction("删除此快照", self._delete_selected_snapshot)
        menu.exec_(self.snapshot_list.mapToGlobal(pos))

    def _restore_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            QMessageBox.information(self, "提示", "请先在左侧选择一个快照。")
            return
        ans = QMessageBox.question(
            self,
            "确认恢复快照",
            f"确定将快照「{rec.name}」写回到当前游戏存档吗？\n（恢复前会自动备份当前存档，请确保游戏处于标题界面或未在存档中）",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if ans == QMessageBox.Yes:
            self._do_restore_record(rec)

    def _assign_snapshot_encounter(self, rec: SnapshotRecord, opt: EncounterOption) -> None:
        new_tag = rec.tag
        if rec.tag in ("快速存档", "手动快照", "自动备份", ""):
            new_tag = "Boss战前"
        self.backup_manager.update_snapshot(
            rec.id,
            tag=new_tag,
            map_name=opt.map_name,
            boss_id=opt.target_id,
            boss_kind=opt.kind,
            boss_name=opt.name_cn,
        )
        self._refresh_snapshot_list()
        self.statusBar().showMessage(f"已归类快照「{rec.name}」到 {opt.map_name} · {opt.name_cn}")

    def _edit_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            return
        dlg = EditSnapshotDialog(
            rec.name,
            rec.tag,
            rec.note,
            rec.pinned,
            self,
            map_name=rec.map_name,
            boss_id=rec.boss_id,
            boss_kind=rec.boss_kind,
            boss_name=rec.boss_name,
        )
        if dlg.exec_() == EditSnapshotDialog.Accepted:
            name, tag, note, pinned = dlg.values()
            map_name, boss_id, boss_kind, boss_name = dlg.classification()
            self.backup_manager.update_snapshot(
                rec.id,
                name=name,
                tag=tag,
                note=note,
                pinned=pinned,
                map_name=map_name,
                boss_id=boss_id,
                boss_kind=boss_kind,
                boss_name=boss_name,
            )
            self._refresh_snapshot_list()

    def _toggle_pin_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            return
        self.backup_manager.update_snapshot(rec.id, pinned=not rec.pinned)
        self._refresh_snapshot_list()

    def _delete_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            return
        ans = QMessageBox.question(
            self,
            "确认删除",
            f"确定永久删除快照「{rec.name}」吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            self.backup_manager.delete_snapshot(rec.id)
            self._refresh_snapshot_list()
            if self._view_mode == "snapshot":
                self.show_live_save()

    def _import_external_save(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "导入外部 Sekiro .sl2 存档", "", "Sekiro Save (*.sl2);;All Files (*)"
        )
        if not path:
            return
        rec, msg = self.backup_manager.import_external_save(path)
        self._refresh_snapshot_list()
        if rec is not None:
            self._notify("导入成功", rec.name, level="success", sound="save")
        else:
            QMessageBox.warning(self, "导入失败", msg)

    def _export_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, "导出快照为 .sl2", "S0000.sl2", "Sekiro Save (*.sl2);;All Files (*)"
        )
        if not dest:
            return
        ok, msg = self.backup_manager.export_snapshot(rec.id, dest)
        if ok:
            self.statusBar().showMessage(msg)
        else:
            QMessageBox.warning(self, "导出失败", msg)

    def _diff_selected_with_live(self) -> None:
        rec = self._selected_snapshot()
        live = self._active_save_path()
        if rec is None or live is None or not live.exists():
            QMessageBox.information(self, "提示", "请先确保存在当前实时存档并选择一个快照。")
            return
        snap_path = self.backup_manager.get_snapshot_path(rec)
        self.inspector.compare_paths(str(snap_path), str(live))

    # --- Inspector View Modes ---

    def show_live_save(self) -> None:
        self._view_mode = "live"
        self.view_live_btn.setChecked(True)
        self.view_snap_btn.setChecked(False)
        path = self._active_save_path()
        if path is None or not path.exists():
            self.inspector.set_analysis(None)
            return
        try:
            analysis = parse_save_file(path)
            self.inspector.set_analysis(analysis, f"当前游戏存档：{path}")
        except Exception as exc:
            self.inspector.set_analysis(None)
            self.statusBar().showMessage(f"解析存档失败：{exc}")

    def _view_selected_snapshot(self) -> None:
        rec = self._selected_snapshot()
        if rec is None:
            self.view_snap_btn.setChecked(False)
            self.view_live_btn.setChecked(True)
            return
        snap_path = self.backup_manager.get_snapshot_path(rec)
        if not snap_path.exists():
            QMessageBox.warning(self, "文件缺失", f"快照文件不存在：{snap_path}")
            return
        self._view_mode = "snapshot"
        self.view_live_btn.setChecked(False)
        self.view_snap_btn.setChecked(True)
        try:
            analysis = parse_save_file(snap_path)
            self.inspector.set_analysis(analysis, f"快照预览：{rec.name} ({rec.display_time})")
        except Exception as exc:
            QMessageBox.warning(self, "解析失败", f"解析快照失败：{exc}")

    def _reload_current_view(self) -> None:
        if self._view_mode == "snapshot":
            self._view_selected_snapshot()
        else:
            self.show_live_save()

    def _get_compare_sources(self) -> List[Tuple[str, str]]:
        sources: List[Tuple[str, str]] = []
        live = self._active_save_path()
        if live is not None and live.exists():
            sources.append((f"[当前游戏存档] {live.name}", str(live)))
        for rec in self.backup_manager.records:
            p = self.backup_manager.get_snapshot_path(rec)
            if p.exists():
                sources.append((f"[快照] {rec.name} ({rec.display_time})", str(p)))
        return sources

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
                self._refresh_snapshot_list()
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
                self._refresh_snapshot_list()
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
