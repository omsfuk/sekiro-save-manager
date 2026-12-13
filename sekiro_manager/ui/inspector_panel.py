"""Player-facing save details: brush-styled tabs, progress hero, portrait wall, inventory & stats."""

from __future__ import annotations

import logging
import math
from pathlib import Path
from typing import Callable, List, Optional

from PyQt5.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PyQt5.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QListView,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from sekiro_manager.parser import SaveFileAnalysis, SlotData
from sekiro_manager.parser.idol_db import WORLD_TOD_LABELS
from sekiro_manager.parser.slot_migration import move_slot
from sekiro_manager.ui import palette as P
from sekiro_manager.ui import textures as T
from sekiro_manager.ui.boss_widgets import (
    _BossProgressTile,
    _ProgressHeroWidget,
    show_encounter_detail_dialog,
)
from sekiro_manager.ui.fonts import calligraphy_font
from sekiro_manager.ui.icons import (
    create_sekiro_icon,
    get_boss_portrait_pixmap,
    get_elite_portrait_pixmap,
    get_item_icon,
    load_boss_banner_pixmap,
    load_idol_pixmap,
)
from sekiro_manager.ui.inventory_widgets import (
    ITEM_ROW_ROLE,
    _BrushFilterButton,
    _IntTableItem,
    _ItemGalleryDelegate,
    _ItemSearchLineEdit,
)
from sekiro_manager.ui.item_art import item_display_priority
from sekiro_manager.ui.overview_widgets import (
    _HeroStatCard,
    _LedgerStatCard,
    _ShinobiLedgerStrip,
)

_log = logging.getLogger(__name__)
_HIDDEN_SYSTEM_SUBCATS = frozenset({"系统标记", "系统动作", "系统解锁", "技能解禁", "假想武器"})

_EQUIPPABLE_COMBAT_ART_IDS = frozenset({
    5100, 5200, 5300, 5400, 5500, 5600, 5700, 5800, 5900, 6000, 6100,
    7000, 7100, 7200, 7300, 7400, 7500, 7600, 7700,
})
_COMBAT_ART_SUPERSEDES = {
    7000: 5200,
    7100: 5300,
    7200: 5600,
    7300: 5700,
    7400: 5800,
    7500: 5900,
    7600: 6000,
}


def summarize_prosthetics(slot: SlotData) -> tuple[int, int, List[str]]:
    """Group unlocked prosthetics by the 10 base tool families and return (family_count, total_tiers, highest_tier_names)."""
    families: dict[int, list[tuple[int, str]]] = {}
    equipped_family_order: list[int] = []
    seen_param_ids: set[int] = set()

    def _collect(entries, from_equipped: bool) -> None:
        for entry in entries:
            if not from_equipped and getattr(entry, "category", "weapon") != "weapon":
                continue
            pid = entry.raw_id & 0x0FFFFFFF
            if not (70000 <= pid < 80000):
                continue
            seen_param_ids.add(pid)
            family = pid // 1000
            clean_name = entry.name_cn.replace("忍义手：", "")
            bucket = families.setdefault(family, [])
            if (pid, clean_name) not in bucket:
                bucket.append((pid, clean_name))
            if from_equipped and family not in equipped_family_order:
                equipped_family_order.append(family)

    _collect(slot.equipped_weapons, from_equipped=True)
    _collect(slot.items, from_equipped=False)

    ordered_families = equipped_family_order + [
        fam for fam in sorted(families) if fam not in equipped_family_order
    ]
    highest_names: List[str] = []
    for fam in ordered_families:
        _, best_name = max(families[fam], key=lambda pair: pair[0])
        highest_names.append(best_name)
    return len(families), len(seen_param_ids), highest_names


def summarize_combat_arts(slot: SlotData) -> List[str]:
    """Return unique unlocked equippable combat art names, collapsing base tiers superseded by upgrades."""
    ordered_entries: list[tuple[int, str]] = []
    seen_pids: set[int] = set()

    def _collect(entries, from_equipped: bool) -> None:
        for entry in entries:
            if not from_equipped and getattr(entry, "category", "weapon") != "weapon":
                continue
            pid = entry.raw_id & 0x0FFFFFFF
            if pid not in _EQUIPPABLE_COMBAT_ART_IDS or pid in seen_pids:
                continue
            seen_pids.add(pid)
            clean_name = entry.name_cn.replace("流派招式：", "").replace("秘传招式：", "")
            ordered_entries.append((pid, clean_name))

    _collect(slot.equipped_weapons, from_equipped=True)
    _collect(slot.items, from_equipped=False)

    superseded = {
        base_pid
        for upg_pid, base_pid in _COMBAT_ART_SUPERSEDES.items()
        if upg_pid in seen_pids
    }
    arts: List[str] = []
    for pid, name in ordered_entries:
        if pid in superseded:
            continue
        if name not in arts:
            arts.append(name)
    return arts


class _BrushTabBar(QTabBar):
    """Calligraphy tabs: vermilion brush slab on the active tab, ink hairlines between others."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setDrawBase(False)
        self.setExpanding(False)

    def tabSizeHint(self, index: int) -> QSize:
        font = calligraphy_font(24)
        fm = QFontMetricsF(font)
        w = max(116, int(fm.horizontalAdvance(self.tabText(index))) + 48)
        return QSize(w, 48)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setRenderHint(QPainter.TextAntialiasing, True)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

        # Full-width brushed dark-ink baseline along the bottom of the tab strip.
        T.draw_hairline(painter, 18, self.height() - 2, self.width() - 18, QColor(62, 46, 32, 175))

        current = self.currentIndex()
        count = self.count()
        for idx in range(count):
            r = self.tabRect(idx)
            is_active = idx == current
            if is_active:
                slab_w = max(114, r.width() + 4)
                slab_h = 38
                slab = T.brush_band(
                    slab_w, slab_h, P.VERMILION, seed=21 + idx, torn_edges=True, dry_end=True, bristles=True
                )
                sx = r.center().x() - slab_w // 2
                sy = r.center().y() - slab_h // 2 - 2
                painter.drawPixmap(sx, sy, slab)
                T.draw_brush_underline(painter, sx + 2, sy + slab_h + 1, slab_w - 4, P.VERMILION_BRIGHT)
                T.paint_display_text(
                    painter,
                    QRectF(r).adjusted(0, -3, 0, -1),
                    self.tabText(idx),
                    24,
                    QColor("#FAF0DF"),
                    align=int(Qt.AlignCenter),
                    ink_bold=True,
                )
            else:
                T.paint_display_text(
                    painter,
                    QRectF(r).adjusted(0, -3, 0, -1),
                    self.tabText(idx),
                    23,
                    P.INK_SOFT,
                    align=int(Qt.AlignCenter),
                    ink_bold=False,
                )

            if idx < count - 1 and not is_active and (idx + 1) != current:
                vx = r.right()
                painter.setPen(QPen(QColor(115, 95, 72, 105), 1.0))
                painter.drawLine(QPointF(vx, r.top() + 11), QPointF(vx, r.bottom() - 11))

        painter.end()


class SaveInspectorPanel(QWidget):
    """Displays a save’s boss progress, inventory, and basic character details."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._analysis: Optional[SaveFileAnalysis] = None
        self._selected_slot_idx: int = 0
        self._gallery_columns: int = 0
        self._inv_gallery_columns: int = 0
        self._boss_filter_mode: str = "all"
        self._last_filtered_items: list = []
        self._gallery_relayout_pending: bool = False
        self._slot_persist_cb: Optional[Callable[[int], None]] = None
        self._slot_recall_cb: Optional[Callable[[], int]] = None

        self._build_ui()

    def set_slot_persistence(
        self,
        persist: Callable[[int], None],
        recall: Callable[[], int],
    ) -> None:
        """Install callbacks used to remember the last inspected slot across restarts."""
        self._slot_persist_cb = persist
        self._slot_recall_cb = recall

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(2)

        self.tabs = QTabWidget()
        self.tabs.setTabBar(_BrushTabBar())
        self.tabs.setIconSize(QSize(18, 18))
        self.tabs.addTab(self._build_boss_tab(), "攻略进度")
        self.tabs.addTab(self._build_inventory_tab(), "物品")
        self.tabs.addTab(self._build_overview_tab(), "角色信息")
        self.tabs.setCurrentIndex(0)
        self.tabs.setDocumentMode(True)

        self.slot_combo = QComboBox(self)
        self.slot_combo.setObjectName("LacquerCombo")
        self.slot_combo.setFixedSize(78, 25)
        self.slot_combo.currentIndexChanged.connect(
            lambda idx: self.select_slot(int(self.slot_combo.itemData(idx)))
            if idx >= 0 and self.slot_combo.itemData(idx) is not None
            else None
        )
        self.slot_combo.hide()

        root.addWidget(self.tabs, 1)

    def _build_overview_tab(self) -> QWidget:
        w = QWidget()
        w.setObjectName("OverviewTab")
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.overview_scroll = scroll

        container = QWidget()
        container.setObjectName("OverviewScrollContainer")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(24, 10, 24, 16)
        layout.setSpacing(12)

        self.slot_identity_lbl = QLabel("角色信息")
        self.slot_identity_lbl.setObjectName("SectionTitle")
        self.slot_area_badge = QLabel("地点：-")
        self.slot_area_badge.setObjectName("MutedLabel")
        self.slot_ng_badge = QLabel("周目：-")
        self.slot_ng_badge.setObjectName("MutedLabel")
        self.slot_playtime_badge = QLabel("剩余技能点：-")
        self.slot_playtime_badge.setObjectName("MutedLabel")

        meta = QHBoxLayout()
        meta.setContentsMargins(0, 2, 0, 2)
        meta.setSpacing(8)
        meta.addWidget(self.slot_identity_lbl)
        meta.addStretch(1)
        meta.addWidget(self.slot_area_badge)
        sep1 = QFrame()
        sep1.setFixedSize(1, 12)
        sep1.setStyleSheet("background: rgba(138, 114, 84, 140); border: none;")
        meta.addWidget(sep1)
        meta.addWidget(self.slot_ng_badge)
        sep2 = QFrame()
        sep2.setFixedSize(1, 12)
        sep2.setStyleSheet("background: rgba(138, 114, 84, 140); border: none;")
        meta.addWidget(sep2)
        meta.addWidget(self.slot_playtime_badge)
        layout.addLayout(meta)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: rgba(142, 118, 88, 130); border: none;")
        layout.addWidget(divider)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        self.card_hp = _HeroStatCard("生命", "bead", "#9B2514", asset_file="prayer_bead_necklace.png")
        self.card_atk = _HeroStatCard("攻击力", "katana", "#8A4A1F", asset_file="kusabimaru.png")
        self.card_gourd = _HeroStatCard("伤药葫芦", "gourd", "#5A6E44", asset_file="healing_gourd.png")
        for card in (self.card_hp, self.card_atk, self.card_gourd):
            top_row.addWidget(card, 1)
        layout.addLayout(top_row)

        bot_row = QHBoxLayout()
        bot_row.setSpacing(12)
        self.card_sen = _LedgerStatCard("佛钱", "sen", "钱", asset_file="sen.png")
        self.card_emblem = _LedgerStatCard("纸人", "emblem", "纸", asset_file="spirit_emblem.png")
        self.card_journey = _LedgerStatCard("游玩时长", "clock", "时", asset_file="homeward_idol.png")
        for card in (self.card_sen, self.card_emblem, self.card_journey):
            bot_row.addWidget(card, 1)
        layout.addLayout(bot_row)

        self.shinobi_ledger = _ShinobiLedgerStrip()
        layout.addWidget(self.shinobi_ledger)
        layout.addStretch(1)

        scroll.setWidget(container)
        outer.addWidget(scroll, 1)
        return w

    def _build_boss_tab(self) -> QWidget:
        w = QWidget()
        w.setObjectName("BossTab")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(14, 2, 14, 8)
        layout.setSpacing(4)

        self.progress_hero = _ProgressHeroWidget()
        layout.addWidget(self.progress_hero)

        boss_ctrl_row = QHBoxLayout()
        boss_ctrl_row.setContentsMargins(10, 0, 10, 2)
        boss_ctrl_row.setSpacing(6)
        self._boss_filter_buttons: List[_BrushFilterButton] = []
        for idx, (lbl, mode_key) in enumerate(
            (("全部", "all"), ("未击败", "remaining"), ("已击败", "defeated"))
        ):
            btn = _BrushFilterButton(lbl, mode_key, seed=31 + idx)
            btn.setChecked(idx == 0)
            btn.clicked.connect(lambda _chk=False, key=mode_key: self.set_boss_filter(key))
            self._boss_filter_buttons.append(btn)
            boss_ctrl_row.addWidget(btn)
        boss_ctrl_row.addStretch(1)
        legend_lbl = QLabel("胜 已击败 · 锁 另一路线限定 · 点击头像查详情")
        legend_lbl.setObjectName("MutedLabel")
        boss_ctrl_row.addWidget(legend_lbl)
        layout.addLayout(boss_ctrl_row)

        self.boss_gallery_scroll = QScrollArea()
        self.boss_gallery_scroll.setWidgetResizable(True)
        self.boss_gallery_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.boss_gallery_scroll.setFrameShape(QFrame.NoFrame)
        self.boss_gallery_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self.boss_gallery_container = QWidget()
        self.boss_gallery_container.setObjectName("BossGalleryContainer")
        self.boss_gallery_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        self.boss_gallery_layout = QVBoxLayout(self.boss_gallery_container)
        self.boss_gallery_layout.setSizeConstraint(QLayout.SetMinimumSize)
        self.boss_gallery_layout.setContentsMargins(2, 2, 2, 10)
        self.boss_gallery_layout.setSpacing(8)
        self.boss_gallery_scroll.setWidget(self.boss_gallery_container)
        layout.addWidget(self.boss_gallery_scroll, 1)
        return w

    def _build_inventory_tab(self) -> QWidget:
        w = QWidget()
        w.setObjectName("InventoryTab")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(24, 10, 24, 12)
        layout.setSpacing(8)

        # Hidden two-way state combo synced with brush filter buttons (preserves programmatic/test access).
        self.inv_section_combo = QComboBox(w)
        self.inv_section_combo.addItem("全部物品", "all")
        self.inv_section_combo.addItem("随身背包", "inventory")
        self.inv_section_combo.addItem("贵重物品", "key_items")
        self.inv_section_combo.addItem("仓库", "storage")
        self.inv_section_combo.currentIndexChanged.connect(self._on_inv_combo_changed)
        self.inv_section_combo.hide()

        filter_row = QHBoxLayout()
        filter_row.setContentsMargins(0, 0, 0, 0)
        filter_row.setSpacing(6)
        self._inv_filter_buttons: List[_BrushFilterButton] = []
        for idx, (lbl, sec_key) in enumerate(
            (("全部", "all"), ("随身背包", "inventory"), ("贵重物品", "key_items"), ("仓库", "storage"))
        ):
            btn = _BrushFilterButton(lbl, sec_key, seed=7 + idx)
            btn.setChecked(idx == 0)
            btn.clicked.connect(lambda _chk=False, key=sec_key: self._select_inv_section(key))
            self._inv_filter_buttons.append(btn)
            filter_row.addWidget(btn)

        self.inv_search_edit = _ItemSearchLineEdit()
        self.inv_search_edit.setPlaceholderText("搜索物品…")
        self.inv_search_edit.setClearButtonEnabled(True)
        self.inv_search_edit.textChanged.connect(self._refresh_inventory_table)
        filter_row.addWidget(self.inv_search_edit, 1)

        self.inv_view_toggle_btn = QPushButton("切至列表")
        self.inv_view_toggle_btn.setObjectName("ViewToggleBtn")
        self.inv_view_toggle_btn.setCheckable(True)
        self.inv_view_toggle_btn.setFixedHeight(28)
        self.inv_view_toggle_btn.setIcon(create_sekiro_icon("list", 13, "#4A3C31"))
        self.inv_view_toggle_btn.setIconSize(QSize(13, 13))
        self.inv_view_toggle_btn.setToolTip("切换图鉴卡片 / 表格视图")
        self.inv_view_toggle_btn.toggled.connect(self._on_toggle_inventory_view)
        filter_row.addWidget(self.inv_view_toggle_btn)

        self.inv_count_lbl = QLabel("共 0 项")
        self.inv_count_lbl.setObjectName("MutedLabel")
        filter_row.addWidget(self.inv_count_lbl)
        layout.addLayout(filter_row)

        heading_row = QHBoxLayout()
        heading_row.setContentsMargins(0, 4, 0, 0)
        self.inv_section_heading = QLabel("随身行囊与秘传")
        self.inv_section_heading.setObjectName("SectionTitle")
        heading_row.addWidget(self.inv_section_heading)
        heading_row.addStretch(1)
        layout.addLayout(heading_row)

        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: rgba(142, 118, 88, 130); border: none;")
        layout.addWidget(divider)

        self.inv_view_stack = QStackedWidget()

        self.inv_gallery_list = QListWidget()
        self.inv_gallery_list.setObjectName("InvGalleryList")
        self.inv_gallery_list.setViewMode(QListView.IconMode)
        self.inv_gallery_list.setResizeMode(QListView.Adjust)
        self.inv_gallery_list.setMovement(QListView.Static)
        self.inv_gallery_list.setWrapping(True)
        self.inv_gallery_list.setSpacing(0)
        self.inv_gallery_list.setUniformItemSizes(True)
        self.inv_gallery_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.inv_gallery_list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.inv_gallery_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.inv_gallery_list.setMouseTracking(True)
        self._inv_gallery_delegate = _ItemGalleryDelegate(self.inv_gallery_list)
        self.inv_gallery_list.setItemDelegate(self._inv_gallery_delegate)
        self.inv_empty_lbl = QLabel("未找到符合条件的物品", self.inv_gallery_list)
        self.inv_empty_lbl.setObjectName("MutedLabel")
        self.inv_empty_lbl.setAlignment(Qt.AlignCenter)
        self.inv_empty_lbl.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.inv_empty_lbl.hide()
        self.inv_view_stack.addWidget(self.inv_gallery_list)

        self.inv_table = QTableWidget(0, 4)
        self.inv_table.setIconSize(QSize(20, 20))
        self.inv_table.setHorizontalHeaderLabels(["物品", "分类", "数量", "位置"])
        self.inv_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for column, width in ((1, 196), (2, 68), (3, 104)):
            self.inv_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.Fixed)
            self.inv_table.setColumnWidth(column, width)
        self.inv_table.setWordWrap(False)
        self.inv_table.verticalHeader().setVisible(False)
        self.inv_table.verticalHeader().setDefaultSectionSize(32)
        self.inv_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.inv_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.inv_table.setAlternatingRowColors(True)
        self.inv_table.setSortingEnabled(True)
        self.inv_view_stack.addWidget(self.inv_table)

        layout.addWidget(self.inv_view_stack, 1)
        return w

    def _select_inv_section(self, sec_key: str) -> None:
        idx = self.inv_section_combo.findData(sec_key)
        if idx >= 0 and idx != self.inv_section_combo.currentIndex():
            self.inv_section_combo.setCurrentIndex(idx)
        else:
            self._sync_inv_filter_buttons()
            self._refresh_inventory_table()

    def _on_inv_combo_changed(self, _index: int) -> None:
        self._sync_inv_filter_buttons()
        self._refresh_inventory_table()

    def _sync_inv_filter_buttons(self) -> None:
        current = self.inv_section_combo.currentData() or "all"
        for btn in self._inv_filter_buttons:
            btn.setChecked(btn.section_key == current)

    def _on_toggle_inventory_view(self, checked: bool) -> None:
        if checked:
            self.inv_view_stack.setCurrentWidget(self.inv_table)
            self.inv_view_toggle_btn.setText("切至图鉴")
            self.inv_view_toggle_btn.setIcon(create_sekiro_icon("gallery", 13, "#4A3C31"))
        else:
            self.inv_view_stack.setCurrentWidget(self.inv_gallery_list)
            self.inv_view_toggle_btn.setText("切至列表")
            self.inv_view_toggle_btn.setIcon(create_sekiro_icon("list", 13, "#4A3C31"))
            self._update_inv_grid_size()

    # --- Public Data Binding ---

    def set_analysis(self, analysis: Optional[SaveFileAnalysis], source_label: str = "") -> None:
        del source_label
        self._analysis = analysis
        self.slot_combo.blockSignals(True)
        self.slot_combo.clear()
        if analysis is not None:
            active = [slot for slot in analysis.slots if slot.is_active]
            for slot in active:
                self.slot_combo.addItem(f"角色 {slot.display_slot}", slot.slot_index)
                self.slot_combo.setItemData(
                    self.slot_combo.count() - 1,
                    f"角色 {slot.display_slot} · {slot.area_name or '未知地点'}",
                    Qt.ToolTipRole,
                )
            self.slot_combo.setVisible(len(active) > 1)
            if active:
                timestamped = [slot for slot in active if slot.last_saved_filetime > 0]
                if timestamped:
                    slot_idx = max(timestamped, key=lambda slot: slot.last_saved_filetime).slot_index
                else:
                    remembered = self._recalled_slot_index()
                    slot_idx = (
                        remembered
                        if any(x.slot_index == remembered for x in active)
                        else active[0].slot_index
                    )
                combo_idx = self.slot_combo.findData(slot_idx)
                self.slot_combo.setCurrentIndex(combo_idx if combo_idx >= 0 else 0)
                self._selected_slot_idx = slot_idx
            else:
                self._selected_slot_idx = 0
        else:
            self.slot_combo.hide()
            self._selected_slot_idx = 0
        self.slot_combo.blockSignals(False)
        if analysis is None:
            self._clear_views()
            return
        self.select_slot(self._selected_slot_idx)

    def _recalled_slot_index(self) -> int:
        if self._slot_recall_cb is None:
            return -1
        try:
            value = int(self._slot_recall_cb())
        except Exception as exc:
            _log.warning("Failed to recall last slot index: %s", exc)
            return -1
        return value if 0 <= value <= 9 else -1

    def select_slot(self, slot_idx: int) -> None:
        self._selected_slot_idx = max(0, min(9, int(slot_idx)))
        combo_idx = self.slot_combo.findData(self._selected_slot_idx)
        if combo_idx >= 0 and combo_idx != self.slot_combo.currentIndex():
            self.slot_combo.blockSignals(True)
            self.slot_combo.setCurrentIndex(combo_idx)
            self.slot_combo.blockSignals(False)
        self._refresh_slot_overview()
        self._refresh_boss_tab()
        self._refresh_inventory_table()
        if self._slot_persist_cb is not None:
            try:
                self._slot_persist_cb(self._selected_slot_idx)
            except Exception as exc:
                _log.warning("Failed to persist slot index: %s", exc)

    def _current_slot(self) -> Optional[SlotData]:
        if self._analysis is None:
            return None
        return next((s for s in self._analysis.slots if s.slot_index == self._selected_slot_idx), None)

    def _clear_views(self) -> None:
        self.slot_identity_lbl.setText("角色信息")
        self.slot_area_badge.setText("地点：-")
        self.slot_playtime_badge.setText("剩余技能点：-")
        self.slot_ng_badge.setText("周目：-")
        for card in (self.card_hp, self.card_atk, self.card_gourd, self.card_sen, self.card_emblem, self.card_journey):
            card.set_data("-", "", None)
        self.progress_hero.set_progress(0, 54, "尚未加载存档")
        self._clear_boss_gallery()
        self.inv_table.setRowCount(0)
        self.inv_count_lbl.setText("共 0 项")
        self._last_filtered_items = []
        self._rebuild_inventory_gallery([])
        self.shinobi_ledger.set_lines([])
        self.shinobi_ledger.set_idol_photo(None, "")

    def _refresh_slot_overview(self) -> None:
        slot = self._current_slot()
        if slot is None or not slot.is_active:
            self.slot_identity_lbl.setText("未找到有效角色")
            self.slot_area_badge.setText("地点：-")
            self.slot_playtime_badge.setText("剩余技能点：-")
            self.slot_ng_badge.setText("周目：-")
            self.shinobi_ledger.set_idol_photo(None, "")
            for card in (self.card_hp, self.card_atk, self.card_gourd, self.card_sen, self.card_emblem, self.card_journey):
                card.set_data("-", "", None)
            self.shinobi_ledger.set_lines([])
            return

        self.slot_identity_lbl.setText(f"角色 {slot.display_slot} • 狼")
        loc_badge = (
            f"{slot.area_name} · {slot.idol_name}"
            if slot.idol_name and slot.idol_name not in (slot.area_name or "")
            else (slot.area_name or slot.idol_name or "未知地点")
        )
        self.slot_area_badge.setText(loc_badge)
        self.slot_ng_badge.setText(slot.ng_label)
        self.slot_playtime_badge.setText(f"剩余技能点 {slot.skill_points}")

        max_hp = slot.effective_max_hp
        hp_pct = round(slot.hp * 100 / max_hp) if max_hp > 0 else 0
        vit_sub = (
            f"体力 {slot.vitality_level} 阶 · 已串 {slot.prayer_necklaces or 0} 串佛珠"
            if slot.vitality_level
            else "佛珠强化 · 当前体力"
        )
        self.card_hp.set_data(f"{slot.hp} / {max_hp}", vit_sub, hp_pct)

        atk_pct = round(min(20, slot.attack_power) * 100 / 20) if slot.attack_power <= 20 else 100
        rem_sub = (
            f"已铭记 {slot.remnant_count} 份战斗记忆"
            if slot.remnant_count > 0
            else "战斗记忆强化 · 攻击力量"
        )
        self.card_atk.set_data(str(slot.attack_power), rem_sub, atk_pct)

        gourd_pct = round(min(10, slot.gourd_uses) * 100 / 10)
        gourd_sub = "葫芦种子已满 · 永真亲传" if slot.gourd_uses >= 10 else f"当前可用 {slot.gourd_uses} / 10 次"
        self.card_gourd.set_data(f"{slot.gourd_uses} / 10", gourd_sub, gourd_pct)

        sen_sub = f"累计获取 {slot.total_sen:,} 佛钱" if slot.total_sen else "随身携带 · 可购置备品"
        self.card_sen.set_data(f"{slot.sen:,}", sen_sub, None)

        emb_cap = slot.max_carried_emblems if slot.max_carried_emblems > 0 else 20
        emb_sub = f"仓库备存 {slot.stored_emblems:,} · 上限 {emb_cap}" if slot.stored_emblems else f"随身携带上限 {emb_cap}"
        self.card_emblem.set_data(
            f"{slot.spirit_emblems} / {emb_cap}",
            emb_sub,
            round(min(emb_cap, slot.spirit_emblems) * 100 / emb_cap) if emb_cap else 0,
        )

        journey_sub = f"死亡 {slot.deaths} 次 · 体力 {slot.vitality_level} 阶"
        self.card_journey.set_data(slot.playtime_str, journey_sub, None)

        family_count, total_tiers, prosthetics = summarize_prosthetics(slot)
        arts = summarize_combat_arts(slot)
        key_relics = [
            it.name_cn
            for it in slot.items
            if it.section == "key_items"
            and it.is_known
            and ("战斗" not in it.subcategory)
            and ("情报" not in it.subcategory)
            and it.subcategory not in _HIDDEN_SYSTEM_SUBCATS
        ]
        defeated_bosses = sum(1 for st in (slot.boss_progress.statuses if slot.boss_progress else []) if st.defeated)
        total_bosses = len(slot.boss_progress.statuses) if slot.boss_progress else 17

        prosthetic_preview = " / ".join(prosthetics[:3]) + (" 等" if len(prosthetics) > 3 else "")
        line1 = (
            f"• 忍义手改造：已解锁 {family_count} / 10 类（共 {total_tiers} 阶 · {prosthetic_preview}）"
            if family_count > 0
            else "• 忍义手改造：暂未检索到已解锁忍具"
        )
        arts_preview = " · ".join(arts[:3]) + (" 等" if len(arts) > 3 else "")
        line2 = (
            f"• 流派与秘传：已习得 {len(arts)} 项 · {arts_preview}（余 {slot.skill_points} 技能点）"
            if arts
            else f"• 流派与秘传：暂未习得流派招式（余 {slot.skill_points} 技能点）"
        )
        relic_preview = "、".join(key_relics[:3]) + (" 等" if len(key_relics) > 3 else "")
        line3_relic = f"（关键遗物：{relic_preview}）" if key_relics else f"（首领战绩 {defeated_bosses}/{total_bosses}）"
        place_str = (
            f"{slot.area_name} · {slot.idol_name}"
            if slot.idol_name and slot.idol_name not in (slot.area_name or "")
            else (slot.area_name or slot.idol_name or "苇名之地")
        )
        line3 = f"• 当前护身与路线：{place_str} {line3_relic}"
        self.shinobi_ledger.set_lines([line1, line2, line3])
        world_tod = max(0, min(3, int(getattr(slot, "world_tod", 0) or 0)))
        base_idol_label = (slot.idol_name or slot.area_name or "").strip()
        tod_text = WORLD_TOD_LABELS.get(world_tod, "")
        idol_caption = f"{base_idol_label} · {tod_text}" if (base_idol_label and tod_text) else base_idol_label
        self.shinobi_ledger.set_idol_photo(
            load_idol_pixmap(getattr(slot, "idol_picture_id", 0), tod=world_tod),
            idol_caption,
        )
        self.shinobi_ledger.setToolTip(
            "\n".join(
                (
                    f"忍义手 ({family_count}/10 类，共 {total_tiers} 阶): {'、'.join(prosthetics) if prosthetics else '无'}",
                    f"流派与秘传 ({len(arts)}): {'、'.join(arts) if arts else '无'}",
                    f"关键遗物 ({len(key_relics)}): {'、'.join(key_relics) if key_relics else '无'}",
                )
            )
        )

    def set_boss_filter(self, mode: str) -> None:
        if mode not in ("all", "remaining", "defeated"):
            mode = "all"
        self._boss_filter_mode = mode
        for btn in getattr(self, "_boss_filter_buttons", []):
            btn.setChecked(btn.section_key == mode)
        self._refresh_boss_tab()

    def _refresh_boss_tab(self) -> None:
        slot = self._current_slot()
        if slot is None or not slot.is_active or slot.boss_progress is None:
            self.progress_hero.set_progress(0, 54, "尚无攻略进度")
            self._clear_boss_gallery()
            return

        bp = slot.boss_progress
        ep = slot.elite_progress
        boss_statuses = list(bp.statuses)
        elite_statuses = list(ep.statuses) if ep is not None else []
        total = len(boss_statuses) + len(elite_statuses)
        completed = sum(1 for status in boss_statuses if status.defeated) + sum(
            1 for status in elite_statuses if status.defeated
        )
        self.progress_hero.set_progress(completed, total)

        boss_rows = []
        for status in boss_statuses:
            boss = status.boss
            locked = status.state == "locked_other_route"
            state_text = "路线限定（另一结局路线）" if locked else ("已击败" if status.defeated else "未击败")
            portrait = get_boss_portrait_pixmap(
                boss.boss_id, boss.category, status.state, size=90, fallback_char=boss.name_cn[:1]
            )
            boss_rows.append(
                (
                    portrait,
                    boss.name_cn,
                    state_text,
                    status.defeated,
                    locked,
                    f"{boss.name_cn} ({boss.name_en})\n{state_text} · {boss.area_cn}\n点击查看详情",
                    (boss.name_en, boss.area_cn, boss.category_cn, boss.reward_note, boss.boss_id),
                )
            )

        elite_rows = []
        for status in elite_statuses:
            elite = status.elite
            state_text = status.state_cn or ("已击败" if status.defeated else "尚未击败")
            portrait = get_elite_portrait_pixmap(
                elite.elite_id, elite.category, status.state, size=90, fallback_char=elite.name_cn[:1]
            )
            elite_rows.append(
                (
                    portrait,
                    elite.name_cn,
                    state_text,
                    status.defeated,
                    False,
                    f"{elite.name_cn} ({elite.name_en})\n{state_text} · {elite.area_cn}\n点击查看详情",
                    (elite.name_en, elite.area_cn, elite.category_cn, elite.evidence_cn, ""),
                )
            )

        self._rebuild_boss_gallery(boss_rows, elite_rows)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._schedule_gallery_relayout()

    def _schedule_gallery_relayout(self) -> None:
        if self._analysis is None or self._gallery_relayout_pending:
            return
        self._gallery_relayout_pending = True
        QTimer.singleShot(0, self._relayout_gallery)

    def _relayout_gallery(self) -> None:
        self._gallery_relayout_pending = False
        if self._analysis is None:
            return
        width = max(1, self.boss_gallery_scroll.viewport().width())
        columns = max(5, min(7, (width + 8) // 98))
        if columns != self._gallery_columns:
            self._refresh_boss_tab()
        self._update_inv_grid_size()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._schedule_gallery_relayout()

    def _clear_layout_widgets(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            child_layout = item.layout()
            widget = item.widget()
            if child_layout is not None:
                self._clear_layout_widgets(child_layout)
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

    def _clear_boss_gallery(self) -> None:
        self._clear_layout_widgets(self.boss_gallery_layout)

    def _rebuild_boss_gallery(self, boss_rows: List[tuple], elite_rows: List[tuple]) -> None:
        self._clear_boss_gallery()
        groups = (("Boss 与心中连战", boss_rows), ("精英敌人", elite_rows))
        available_width = max(1, self.boss_gallery_scroll.viewport().width())
        columns = max(5, min(7, (available_width + 8) // 98))
        self._gallery_columns = columns
        mode = self._boss_filter_mode
        any_shown = False
        for title, all_rows in groups:
            if not all_rows:
                continue
            defeated_total = sum(1 for r in all_rows if r[3])
            if mode == "remaining":
                rows = [r for r in all_rows if not r[3] and not r[4]]
            elif mode == "defeated":
                rows = [r for r in all_rows if r[3]]
            else:
                rows = all_rows
            if not rows:
                continue
            any_shown = True
            heading_row = QHBoxLayout()
            heading_row.setContentsMargins(2, 6, 2, 0)
            heading = QLabel(title)
            heading.setObjectName("SectionTitle")
            heading_row.addWidget(heading)
            heading_row.addStretch(1)
            sub_lbl = QLabel(f"{defeated_total} / {len(all_rows)}")
            sub_lbl.setObjectName("MutedLabel")
            heading_row.addWidget(sub_lbl)
            self.boss_gallery_layout.addLayout(heading_row)

            divider = QFrame()
            divider.setFixedHeight(1)
            divider.setStyleSheet("background: rgba(142, 118, 88, 130); border: none;")
            self.boss_gallery_layout.addWidget(divider)

            grid_host = QWidget()
            grid_host.setObjectName("BossGalleryContainer")
            grid_host.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            grid = QGridLayout(grid_host)
            grid.setContentsMargins(2, 4, 2, 6)
            grid.setHorizontalSpacing(7)
            grid.setVerticalSpacing(8)
            for idx, entry in enumerate(rows):
                portrait, name, state, defeated, locked, tooltip = entry[:6]
                detail = entry[6] if len(entry) > 6 else ("", "", title, "", "")
                en_name, area_cn, cat_cn, reward_cn = detail[:4]
                boss_id = detail[4] if len(detail) > 4 else ""
                tile = _BossProgressTile(
                    portrait,
                    name,
                    state,
                    defeated,
                    locked,
                    on_click=lambda pm=portrait, nc=name, ne=en_name, ac=area_cn, cc=cat_cn, st=state, rw=reward_cn, bid=boss_id: (
                        show_encounter_detail_dialog(
                            self,
                            pm,
                            nc,
                            ne,
                            ac,
                            cc,
                            st,
                            rw,
                            banner=load_boss_banner_pixmap(bid) if bid else None,
                        )
                    ),
                )
                tile.setToolTip(tooltip)
                grid.addWidget(tile, idx // columns, idx % columns, Qt.AlignCenter)
            rows_count = math.ceil(len(rows) / columns)
            for r in range(rows_count):
                grid.setRowMinimumHeight(r, _BossProgressTile.TILE_HEIGHT)
            grid_host.setFixedHeight(
                rows_count * _BossProgressTile.TILE_HEIGHT + max(0, rows_count - 1) * 8 + 10
            )
            for col in range(columns):
                grid.setColumnStretch(col, 1)
            self.boss_gallery_layout.addWidget(grid_host)
        if not any_shown and (boss_rows or elite_rows):
            msg = (
                "当前筛选下所有目标均已击败。"
                if mode == "remaining"
                else "尚未击败任何对应目标。"
            )
            empty_lbl = QLabel(msg)
            empty_lbl.setObjectName("MutedLabel")
            empty_lbl.setAlignment(Qt.AlignCenter)
            empty_lbl.setMinimumHeight(120)
            self.boss_gallery_layout.addWidget(empty_lbl)
        self.boss_gallery_layout.activate()
        self.boss_gallery_container.setMinimumHeight(self.boss_gallery_layout.sizeHint().height())

    def _update_inv_grid_size(self) -> None:
        vp = self.inv_gallery_list.viewport().size()
        vw = vp.width() if vp.width() > 60 else max(690, self.width() - 54)
        cols = 4 if vw >= 880 else 3
        self._inv_gallery_columns = cols
        cell_w = max(172, (vw - 12) // cols)
        self._inv_gallery_delegate.set_card_width(cell_w)
        self.inv_gallery_list.setGridSize(QSize(cell_w, _ItemGalleryDelegate.CARD_HEIGHT + 10))
        if hasattr(self, "inv_empty_lbl"):
            self.inv_empty_lbl.setGeometry(self.inv_gallery_list.rect())

    def _rebuild_inventory_gallery(self, items: list) -> None:
        self._update_inv_grid_size()
        self.inv_gallery_list.setUpdatesEnabled(False)
        self.inv_gallery_list.clear()

        if not items:
            self.inv_gallery_list.setUpdatesEnabled(True)
            self.inv_empty_lbl.setGeometry(self.inv_gallery_list.rect())
            self.inv_empty_lbl.show()
            return

        self.inv_empty_lbl.hide()
        sorted_items = sorted(items, key=item_display_priority)
        loc_map = {"inventory": "随身", "key_items": "贵重", "storage": "仓库"}
        for item in sorted_items:
            if item.category == "armor":
                loc_short = "装束" if item.section == "inventory" else loc_map.get(item.section, "物品")
            elif "已装备" in item.name_cn or item.subcategory == "主武器":
                loc_short = "装备"
            else:
                loc_short = loc_map.get(item.section, item.section_cn[:2] or "物品")

            sub = item.subcategory or item.category_cn or "道具"
            en_line = f"{item.name_en}\n" if item.name_en and item.name_en != item.name_cn else ""
            tip = (
                f"{item.name_cn}\n{en_line}分类：{sub} · 位置：{item.section_cn}\n"
                f"数量：{item.quantity} · ID：0x{item.raw_id:08X}"
            )
            li = QListWidgetItem()
            li.setData(ITEM_ROW_ROLE, (item, loc_short, sub))
            li.setToolTip(tip)
            self.inv_gallery_list.addItem(li)

        self.inv_gallery_list.scrollToTop()
        self.inv_gallery_list.setUpdatesEnabled(True)

    def _refresh_inventory_table(self) -> None:
        slot = self._current_slot()
        if slot is None or not slot.is_active:
            self.inv_table.setRowCount(0)
            self.inv_count_lbl.setText("共 0 项")
            self.inv_section_heading.setText("随身行囊与秘传")
            self._last_filtered_items = []
            self._rebuild_inventory_gallery([])
            return

        section = self.inv_section_combo.currentData() or "all"
        heading_map = {
            "all": "随身行囊与秘传",
            "inventory": "随身背包",
            "key_items": "贵重物品与秘传",
            "storage": "鬼佛仓库藏品",
        }
        self.inv_section_heading.setText(heading_map.get(section, "随身行囊与秘传"))

        query = self.inv_search_edit.text().strip().casefold()
        show_system = any(tok in query for tok in ("系统", "调试", "解禁", "假想"))
        filtered = []
        for item in slot.items:
            if section != "all" and item.section != section:
                continue
            pid = item.raw_id & 0x0FFFFFFF
            if not show_system and (item.subcategory in _HIDDEN_SYSTEM_SUBCATS or pid == 910000):
                continue
            if query and query not in f"{item.name_cn} {item.name_en} {item.subcategory}".casefold():
                continue
            filtered.append(item)

        self._last_filtered_items = filtered
        self.inv_count_lbl.setText(f"共 {len(filtered)} 项")
        self.inv_table.setSortingEnabled(False)
        self.inv_table.setRowCount(len(filtered))
        for row, item in enumerate(filtered):
            category = item.category_cn
            if item.subcategory and item.subcategory != item.category_cn:
                category = f"{category} · {item.subcategory}"
            values = (item.name_cn, category, item.quantity, item.section_cn)
            for col, val in enumerate(values):
                cell = _IntTableItem(int(val)) if col == 2 else QTableWidgetItem(str(val))
                if col == 0:
                    cell.setIcon(
                        get_item_icon(
                            item.category,
                            item.subcategory,
                            item.raw_id,
                            20,
                            item.name_cn,
                            item.name_en,
                        )
                    )
                    if not item.is_known:
                        cell.setForeground(QColor("#8C7A66"))
                elif col == 2:
                    cell.setTextAlignment(Qt.AlignCenter)
                    cell.setForeground(P.INK_SOFT)
                self.inv_table.setItem(row, col, cell)
        self.inv_table.setSortingEnabled(True)
        self._rebuild_inventory_gallery(filtered)

    def open_slot_migration(self) -> None:
        if self._analysis is None:
            QMessageBox.information(self, "槽位迁移", "请先打开一个存档。")
            return
        active_slots = [slot for slot in self._analysis.slots if slot.is_active]
        if not active_slots:
            QMessageBox.information(self, "槽位迁移", "当前存档没有可迁移的角色。")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("高级功能 · 角色槽位迁移")
        dialog.setMinimumWidth(390)
        layout = QVBoxLayout(dialog)
        intro = QLabel("将角色移动到其他存档槽位。目标槽位已有角色时会与源角色互换，结果另存为新文件。")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        source_combo = QComboBox()
        for slot in active_slots:
            source_combo.addItem(
                f"槽位 {slot.display_slot} · 攻击力 {slot.attack_power} · {slot.area_name}",
                slot.slot_index,
            )
        target_combo = QComboBox()
        for slot_idx in range(10):
            target = next((candidate for candidate in self._analysis.slots if candidate.slot_index == slot_idx), None)
            suffix = " · 已有角色（将互换）" if target and target.is_active else " · 空槽位"
            target_combo.addItem(f"槽位 {slot_idx + 1}{suffix}", slot_idx)
        current_source = source_combo.findData(self._selected_slot_idx)
        if current_source >= 0:
            source_combo.setCurrentIndex(current_source)
        form.addRow("迁移来源", source_combo)
        form.addRow("目标槽位", target_combo)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel | QDialogButtonBox.Ok)
        buttons.button(QDialogButtonBox.Ok).setText("继续")
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec_() == QDialog.Accepted:
            self._migrate_slot_indices(int(source_combo.currentData()), int(target_combo.currentData()))

    def _migrate_slot_indices(self, src: int, dst: int) -> None:
        if self._analysis is None:
            return
        if src == dst:
            QMessageBox.information(self, "无需迁移", "源槽位与目标槽位相同。")
            return
        target_slot = next((slot for slot in self._analysis.slots if slot.slot_index == dst), None)
        will_swap = bool(target_slot and target_slot.is_active)
        prompt = f"确定把槽位 {src + 1} 的角色迁移到槽位 {dst + 1} 吗？"
        if will_swap:
            prompt += f"\n\n目标槽位 {dst + 1} 已有角色（攻击力 {target_slot.attack_power}），两者会互换位置。"
        prompt += "\n\n迁移结果将另存为新文件，不会覆盖当前存档。"
        if QMessageBox.question(self, "确认迁移", prompt, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        try:
            migrated, report = move_slot(self._analysis.raw_bytes, src, dst)
        except Exception as exc:
            QMessageBox.critical(self, "迁移失败", f"槽位迁移失败：{exc}")
            return
        default_dir = str(Path(self._analysis.source_path).parent) if self._analysis.source_path != "<memory>" else ""
        dest_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存迁移后的存档",
            str(Path(default_dir) / "S0000_slotmoved.sl2") if default_dir else "S0000_slotmoved.sl2",
            "Sekiro Save (*.sl2);;All Files (*)",
        )
        if not dest_path:
            return
        try:
            Path(dest_path).write_bytes(migrated)
        except OSError as exc:
            QMessageBox.critical(self, "写入失败", f"保存文件失败：{exc}")
            return
        mode = "互换" if report["mode"] == "swap" else "移动"
        QMessageBox.information(
            self,
            "迁移完成",
            f"角色已{mode}到槽位 {dst + 1}。\n已重算校验数据：{report['md5_updated_count']} 项\n\n保存至：{dest_path}",
        )
