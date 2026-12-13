"""Settings and snapshot editing dialogs."""

from __future__ import annotations

from typing import List, Optional, Tuple

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from sekiro_manager.config import AppConfig
from sekiro_manager.core.hotkeys import parse_hotkey_combo, play_feedback_sound
from sekiro_manager.parser import EncounterOption, find_encounter, get_encounters_by_map
from sekiro_manager.ui.icons import get_boss_portrait_pixmap, get_elite_portrait_pixmap


DEFAULT_TAGS: List[str] = [
    "手动快照",
    "Boss战前",
    "结局分支",
    "速通练习",
    "全收集节点",
    "快速存档",
    "自动备份",
]


def _encounter_icon(opt: EncounterOption, size: int = 28) -> QIcon:
    if opt.kind == "boss":
        pm = get_boss_portrait_pixmap(
            opt.target_id, opt.category, "clean", size=size, fallback_char=opt.name_cn[:1]
        )
    else:
        pm = get_elite_portrait_pixmap(
            opt.target_id, opt.category, "clean", size=size, fallback_char=opt.name_cn[:1]
        )
    return QIcon(pm)


class _EncounterMenuButton(QPushButton):
    """Single-click cascading submenu picker: 地点 -> [Boss / 精英] -> immediate selection."""

    selectionChanged = pyqtSignal()

    def __init__(
        self,
        include_unassigned: bool = True,
        selected_map: str = "",
        selected_boss_id: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("EncounterMenuBtn")
        self.setCursor(Qt.PointingHandCursor)
        self.setIconSize(QSize(22, 22))
        self._include_unassigned = include_unassigned
        self._map_name = selected_map
        self._option: Optional[EncounterOption] = None

        encounters_by_map = dict(get_encounters_by_map())
        if selected_boss_id:
            found = find_encounter(selected_boss_id)
            if found is not None:
                self._option = found
                self._map_name = found.map_name
        elif not include_unassigned and encounters_by_map:
            first_map, first_opts = next(iter(encounters_by_map.items()))
            self._map_name = first_map
            self._option = first_opts[0] if first_opts else None

        menu = QMenu(self)
        if include_unassigned:
            clear_act = menu.addAction("不指定地点 / Boss")
            clear_act.triggered.connect(lambda: self._pick("", None))
            menu.addSeparator()

        for map_name, opts in encounters_by_map.items():
            boss_cnt = sum(1 for o in opts if o.kind == "boss")
            elite_cnt = len(opts) - boss_cnt
            sub = menu.addMenu(f"{map_name} ({boss_cnt} Boss / {elite_cnt} 精英)")
            if include_unassigned:
                map_only = sub.addAction(f"仅标记地点：{map_name}")
                map_only.triggered.connect(lambda _c=False, m=map_name: self._pick(m, None))
                sub.addSeparator()
            for opt in opts:
                prefix = "[Boss]" if opt.kind == "boss" else "[精英]"
                act = sub.addAction(_encounter_icon(opt, 22), f"{prefix} {opt.name_cn}")
                act.triggered.connect(lambda _c=False, m=map_name, o=opt: self._pick(m, o))

        self.setMenu(menu)
        self._sync_label()

    def _pick(self, map_name: str, opt: Optional[EncounterOption]) -> None:
        self._map_name = map_name
        self._option = opt
        self._sync_label()
        self.selectionChanged.emit()

    def _sync_label(self) -> None:
        if self._option is not None:
            self.setIcon(_encounter_icon(self._option, 22))
            self.setText(f"{self._option.map_name} · {self._option.name_cn}")
        elif self._map_name:
            self.setIcon(QIcon())
            self.setText(f"{self._map_name}（仅地点）")
        else:
            self.setIcon(QIcon())
            self.setText("不指定地点 / Boss")

    def selected_option(self) -> Optional[EncounterOption]:
        return self._option

    def selected_classification(self) -> Tuple[str, str, str, str]:
        if self._option is not None:
            return self._option.map_name, self._option.target_id, self._option.kind, self._option.name_cn
        return self._map_name, "", "", ""


class BossQuickSaveDialog(QDialog):
    """Quickly save and classify a Boss/Elite pre-fight checkpoint via 1-click cascading menu."""

    def __init__(
        self,
        default_map: str = "",
        default_boss_id: str = "",
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("自定义备份")
        self.setMinimumWidth(480)
        self._user_edited_name = False

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Preview card with 64x64 Boss/Elite portrait
        preview = QFrame()
        preview.setObjectName("StatCard")
        prev_row = QHBoxLayout(preview)
        prev_row.setContentsMargins(10, 10, 10, 10)
        prev_row.setSpacing(12)

        self.preview_avatar = QLabel()
        self.preview_avatar.setFixedSize(64, 64)
        self.preview_avatar.setStyleSheet("background: transparent; border: none;")
        prev_row.addWidget(self.preview_avatar)

        prev_info = QVBoxLayout()
        prev_info.setSpacing(2)
        self.preview_title = QLabel("请选择要备战的 Boss / 精英")
        self.preview_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #2C2117;")
        self.preview_meta = QLabel("")
        self.preview_meta.setObjectName("MutedLabel")
        self.preview_meta.setWordWrap(True)
        prev_info.addWidget(self.preview_title)
        prev_info.addWidget(self.preview_meta)
        prev_row.addLayout(prev_info, 1)
        layout.addWidget(preview)

        form = QFormLayout()
        form.setSpacing(9)

        self.encounter_btn = _EncounterMenuButton(
            include_unassigned=False,
            selected_map=default_map,
            selected_boss_id=default_boss_id,
        )

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("例如：苇名弦一郎 战前")
        self.name_edit.textEdited.connect(lambda _txt: setattr(self, "_user_edited_name", True))

        self.tag_combo = QComboBox()
        self.tag_combo.setEditable(True)
        for t in DEFAULT_TAGS:
            self.tag_combo.addItem(t)
        self.tag_combo.setCurrentText("Boss战前")

        self.note_edit = QTextEdit()
        self.note_edit.setFixedHeight(68)
        self.note_edit.setPlaceholderText("可选备注：糖 / 飞雪状态、义手搭配或打法要点…")

        form.addRow("地点 / Boss：", self.encounter_btn)
        form.addRow("快照名称：", self.name_edit)
        form.addRow("分类标签：", self.tag_combo)
        form.addRow("备注说明：", self.note_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("立即备份")
        buttons.button(QDialogButtonBox.Ok).setObjectName("VermilionBtn")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.encounter_btn.selectionChanged.connect(self._sync_preview)
        self._sync_preview()

    def _sync_preview(self) -> None:
        opt = self.encounter_btn.selected_option()
        if isinstance(opt, EncounterOption):
            if opt.kind == "boss":
                pm = get_boss_portrait_pixmap(
                    opt.target_id, opt.category, "clean", size=64, fallback_char=opt.name_cn[:1]
                )
            else:
                pm = get_elite_portrait_pixmap(
                    opt.target_id, opt.category, "clean", size=64, fallback_char=opt.name_cn[:1]
                )
            self.preview_avatar.setPixmap(pm)
            self.preview_title.setText(f"{opt.name_cn} ({opt.name_en})")
            self.preview_meta.setText(f"{opt.category_cn} · {opt.area_detail}")
            if not self._user_edited_name:
                self.name_edit.setText(f"{opt.name_cn} 战前")

    def values(self) -> Tuple[str, str, str, bool, str, str, str, str]:
        map_name, boss_id, boss_kind, boss_name = self.encounter_btn.selected_classification()
        default_name = f"{boss_name} 战前" if boss_name else ""
        return (
            self.name_edit.text().strip() or default_name,
            self.tag_combo.currentText().strip() or "Boss战前",
            self.note_edit.toPlainText().strip(),
            False,
            map_name,
            boss_id,
            boss_kind,
            boss_name,
        )


class EditSnapshotDialog(QDialog):
    """Edit snapshot labels and optional map/Boss association with a 1-click cascading selector."""

    def __init__(
        self,
        name: str,
        tag: str,
        note: str,
        pinned: bool,
        parent: Optional[QWidget] = None,
        map_name: str = "",
        boss_id: str = "",
        boss_kind: str = "",
        boss_name: str = "",
    ) -> None:
        super().__init__(parent)
        del boss_kind, boss_name
        self.setWindowTitle("编辑备份信息")
        self.setMinimumWidth(440)
        self._pinned = bool(pinned)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit(name)
        self.name_edit.setPlaceholderText("例如：天守阁·弦一郎 战前")
        self.tag_combo = QComboBox()
        self.tag_combo.setEditable(True)
        for value in DEFAULT_TAGS:
            self.tag_combo.addItem(value)
        if tag and self.tag_combo.findText(tag) == -1:
            self.tag_combo.addItem(tag)
        self.tag_combo.setCurrentText(tag or "手动快照")

        self.encounter_btn = _EncounterMenuButton(
            include_unassigned=True,
            selected_map=map_name,
            selected_boss_id=boss_id,
        )

        self.note_edit = QTextEdit()
        self.note_edit.setPlainText(note)
        self.note_edit.setFixedHeight(72)
        self.note_edit.setPlaceholderText("可选备注…")

        form.addRow("快照名称：", self.name_edit)
        form.addRow("分类标签：", self.tag_combo)
        form.addRow("地点 / Boss：", self.encounter_btn)
        form.addRow("备注说明：", self.note_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("保存")
        buttons.button(QDialogButtonBox.Ok).setObjectName("VermilionBtn")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self) -> tuple[str, str, str, bool]:
        return (
            self.name_edit.text().strip(),
            self.tag_combo.currentText().strip() or "手动快照",
            self.note_edit.toPlainText().strip(),
            self._pinned,
        )

    def classification(self) -> Tuple[str, str, str, str]:
        return self.encounter_btn.selected_classification()


class SettingsDialog(QDialog):
    """Application settings dialog for global hotkeys, auto-watch, backups, and alerts."""

    def __init__(self, config: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("设置 — 苇名藏书阁")
        self.setMinimumWidth(520)
        self._config = config

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Hotkeys Group
        hk_group = QGroupBox("全局快捷键（游戏内后台直接生效）")
        hk_form = QFormLayout(hk_group)
        hk_form.setSpacing(8)

        self.hotkeys_enabled = QCheckBox("启用系统级全局快捷键")
        self.hotkeys_enabled.setChecked(config.hotkeys_enabled)

        self.hk_quick_save = QLineEdit(config.hotkey_quick_save)
        self.quick_load_hotkey_enabled = QCheckBox("启用「快速读档」快捷键（恢复锚定目标，未锚定时恢复最新）")
        self.quick_load_hotkey_enabled.setChecked(config.hotkey_quick_load_enabled)
        self.hk_quick_load = QLineEdit(config.hotkey_quick_load)
        self.hk_quick_load.setEnabled(config.hotkey_quick_load_enabled)
        self.quick_load_hotkey_enabled.toggled.connect(self.hk_quick_load.setEnabled)

        self.quick_load_confirm_double_press = QCheckBox(
            "快捷键快速读档需在 3 秒内再按一次确认（防误触，推荐开启）"
        )
        self.quick_load_confirm_double_press.setChecked(
            getattr(config, "quick_load_confirm_double_press", True)
        )
        self.quick_load_confirm_double_press.setEnabled(config.hotkey_quick_load_enabled)
        self.quick_load_hotkey_enabled.toggled.connect(self.quick_load_confirm_double_press.setEnabled)

        self.hk_tagged_save = QLineEdit(config.hotkey_tagged_save)

        hint = QLabel("支持 F10、Shift+F9、Ctrl+F6 等组合；推荐先对某个 Boss 战前备份点击「锚定读档」，游戏内连按两次快捷键即可无切窗恢复。")
        hint.setObjectName("MutedLabel")
        hint.setWordWrap(True)

        hk_form.addRow("", self.hotkeys_enabled)
        hk_form.addRow("快速备份：", self.hk_quick_save)
        hk_form.addRow("", self.quick_load_hotkey_enabled)
        hk_form.addRow("快速读档（锚定/最新）：", self.hk_quick_load)
        hk_form.addRow("", self.quick_load_confirm_double_press)
        hk_form.addRow("命名标记备份：", self.hk_tagged_save)
        hk_form.addRow("", hint)
        layout.addWidget(hk_group)

        # Auto-watch & Backup Group
        bk_group = QGroupBox("自动监听与快照管理")
        bk_form = QFormLayout(bk_group)
        bk_form.setSpacing(8)

        self.auto_watch_enabled = QCheckBox("自动监听 S0000.sl2 变化并生成自动备份")
        self.auto_watch_enabled.setChecked(config.auto_watch_enabled)

        self.debounce_spin = QDoubleSpinBox()
        self.debounce_spin.setRange(0.5, 30.0)
        self.debounce_spin.setSingleStep(0.5)
        self.debounce_spin.setSuffix(" 秒")
        self.debounce_spin.setValue(config.auto_watch_debounce_sec)

        self.max_auto_spin = QSpinBox()
        self.max_auto_spin.setRange(3, 500)
        self.max_auto_spin.setSuffix(" 份")
        self.max_auto_spin.setValue(config.max_auto_backups)

        dir_row = QHBoxLayout()
        self.backup_dir_edit = QLineEdit(config.backup_dir)
        browse_btn = QPushButton("浏览…")
        browse_btn.clicked.connect(self._browse_backup_dir)
        dir_row.addWidget(self.backup_dir_edit)
        dir_row.addWidget(browse_btn)

        bk_form.addRow("", self.auto_watch_enabled)
        bk_form.addRow("写入防抖延迟：", self.debounce_spin)
        bk_form.addRow("自动备份保留上限：", self.max_auto_spin)
        bk_form.addRow("快照存储目录：", dir_row)
        layout.addWidget(bk_group)

        # Behavior & Feedback Group
        ui_group = QGroupBox("反馈与恢复策略")
        ui_form = QVBoxLayout(ui_group)
        ui_form.setSpacing(6)

        self.osd_enabled = QCheckBox("操作成功/失败时显示右上角悬浮提示 (OSD)")
        self.osd_enabled.setChecked(config.osd_enabled)

        sound_row = QHBoxLayout()
        self.sound_enabled = QCheckBox("触发快捷键时播放轻微提示音")
        self.sound_enabled.setChecked(config.sound_enabled)
        self.test_sound_btn = QPushButton("试听保存音")
        self.test_sound_btn.clicked.connect(lambda: play_feedback_sound("save"))
        sound_row.addWidget(self.sound_enabled, 1)
        sound_row.addWidget(self.test_sound_btn)

        self.sync_bak = QCheckBox("恢复存档时同步更新 S0000.sl2.bak（推荐开启）")
        self.sync_bak.setChecked(config.sync_bak_on_restore)

        self.backup_before_restore = QCheckBox(
            "恢复存档前先自动备份当前游戏存档（默认关闭）"
        )
        self.backup_before_restore.setChecked(config.backup_before_restore)
        self.backup_before_restore.setToolTip(
            "默认关闭，避免反复挑战 Boss 读档时在列表中堆积大量自动备份。\n"
            "若希望每次恢复前都留一份当前进度备份，可勾选此项。"
        )

        self.minimize_tray = QCheckBox("点击窗口关闭按钮时最小化到系统托盘")
        self.minimize_tray.setChecked(config.minimize_to_tray)

        ui_form.addWidget(self.osd_enabled)
        ui_form.addLayout(sound_row)
        ui_form.addWidget(self.sync_bak)
        ui_form.addWidget(self.backup_before_restore)
        ui_form.addWidget(self.minimize_tray)
        layout.addWidget(ui_group)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Ok).setText("应用并保存")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self._validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse_backup_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "选择快照保存目录", self.backup_dir_edit.text()
        )
        if chosen:
            self.backup_dir_edit.setText(chosen)

    def _validate_and_accept(self) -> None:
        combos = [
            ("快速保存快照", self.hk_quick_save.text().strip()),
            ("命名标记保存", self.hk_tagged_save.text().strip()),
        ]
        if self.quick_load_hotkey_enabled.isChecked():
            combos.append(("快速恢复最新快照", self.hk_quick_load.text().strip()))
        seen = {}
        if self.hotkeys_enabled.isChecked():
            for label, combo in combos:
                if not combo:
                    QMessageBox.warning(self, "快捷键无效", f"「{label}」不能为空。")
                    return
                try:
                    parsed = parse_hotkey_combo(combo)
                except ValueError as exc:
                    QMessageBox.warning(self, "快捷键无效", f"「{label}」设置错误：{exc}")
                    return
                if parsed in seen:
                    QMessageBox.warning(
                        self,
                        "快捷键冲突",
                        f"「{label}」与「{seen[parsed]}」使用了相同的按键组合。",
                    )
                    return
                seen[parsed] = label

        self.accept()

    def apply_to_config(self, cfg: AppConfig) -> AppConfig:
        cfg.hotkeys_enabled = self.hotkeys_enabled.isChecked()
        cfg.hotkey_quick_save = self.hk_quick_save.text().strip()
        cfg.hotkey_quick_load_enabled = self.quick_load_hotkey_enabled.isChecked()
        cfg.hotkey_quick_load = self.hk_quick_load.text().strip()
        cfg.quick_load_confirm_double_press = self.quick_load_confirm_double_press.isChecked()
        cfg.hotkey_tagged_save = self.hk_tagged_save.text().strip()
        cfg.auto_watch_enabled = self.auto_watch_enabled.isChecked()
        cfg.auto_watch_debounce_sec = float(self.debounce_spin.value())
        cfg.max_auto_backups = int(self.max_auto_spin.value())
        cfg.backup_dir = self.backup_dir_edit.text().strip() or cfg.backup_dir
        cfg.osd_enabled = self.osd_enabled.isChecked()
        cfg.sound_enabled = self.sound_enabled.isChecked()
        cfg.sync_bak_on_restore = self.sync_bak.isChecked()
        cfg.backup_before_restore = self.backup_before_restore.isChecked()
        cfg.minimize_to_tray = self.minimize_tray.isChecked()
        return cfg
