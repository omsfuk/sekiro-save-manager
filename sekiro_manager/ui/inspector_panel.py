"""Deep binary save inspector panel with 5 tabs: Overview, Inventory, Diff, Integrity/SteamID, Hex."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from PyQt5.QtCore import QRectF, QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from sekiro_manager.parser import (
    SaveDiff,
    SaveFileAnalysis,
    SlotData,
    compare_saves,
    parse_save_file,
    patch_steam_id_and_fix_md5,
    recalculate_all_md5,
)
from sekiro_manager.parser.health import diagnose_save
from sekiro_manager.parser.item_db import lookup_item
from sekiro_manager.parser.records import describe_records
from sekiro_manager.parser.slot_parser import (
    OFFSET_HP,
    OFFSET_STEAM_ID,
    format_hex_dump,
)
from sekiro_manager.ui.icons import (
    create_sekiro_icon,
    get_boss_portrait_pixmap,
    get_elite_portrait_pixmap,
    get_item_icon,
)


class _StatCard(QFrame):
    def __init__(
        self,
        title: str,
        bar_name: str = "",
        icon_kind: str = "",
        watermark_char: str = "",
        icon_color: str = "#C8C3B9",
    ) -> None:
        super().__init__()
        self.setObjectName("StatCard")
        self._watermark_char = watermark_char
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)

        hdr = QHBoxLayout()
        hdr.setSpacing(6)
        if icon_kind:
            icon_lbl = QLabel()
            icon_lbl.setFixedSize(18, 18)
            icon_lbl.setStyleSheet("background: transparent; border: none;")
            icon_lbl.setPixmap(create_sekiro_icon(icon_kind, 18, icon_color).pixmap(18, 18))
            hdr.addWidget(icon_lbl)
        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("MutedLabel")
        hdr.addWidget(self.title_lbl, 1)
        layout.addLayout(hdr)

        self.value_lbl = QLabel("-")
        self.value_lbl.setObjectName("StatValue")
        self.sub_lbl = QLabel("")
        self.sub_lbl.setObjectName("StatSub")
        self.sub_lbl.setWordWrap(True)

        self.progress = QProgressBar()
        if bar_name:
            self.progress.setObjectName(bar_name)
        self.progress.setRange(0, 100)
        self.progress.setValue(0)

        layout.addWidget(self.value_lbl)
        layout.addWidget(self.progress)
        layout.addWidget(self.sub_lbl)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()
        # Subtle Ashina steel-ash corner L-brackets
        pen = QPen(QColor(180, 188, 198, 56), 1.2)
        painter.setPen(pen)
        arm = 7
        m = 4
        # Top-left
        painter.drawLine(m, m, m + arm, m)
        painter.drawLine(m, m, m, m + arm)
        # Top-right
        painter.drawLine(w - m, m, w - m - arm, m)
        painter.drawLine(w - m, m, w - m, m + arm)
        # Bottom-left
        painter.drawLine(m, h - m, m + arm, h - m)
        painter.drawLine(m, h - m, m, h - m - arm)
        # Bottom-right
        painter.drawLine(w - m, h - m, w - m - arm, h - m)
        painter.drawLine(w - m, h - m, w - m, h - m - arm)

        if self._watermark_char:
            font = QFont()
            font.setFamilies(["STKaiti", "KaiTi", "Microsoft YaHei UI"])
            font.setPixelSize(44)
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor(210, 215, 222, 16))
            painter.drawText(QRectF(w - 58, h - 54, 52, 50), Qt.AlignCenter, self._watermark_char[:1])

        painter.end()

    def set_data(self, value: str, sub: str, ratio_pct: Optional[int] = None) -> None:
        self.value_lbl.setText(value)
        self.sub_lbl.setText(sub)
        if ratio_pct is None:
            self.progress.hide()
        else:
            self.progress.show()
            self.progress.setValue(max(0, min(100, int(ratio_pct))))


class _PortraitCard(QFrame):
    """Dark-lacquer Sekiro portrait gallery card with framed avatar and status badge."""

    def __init__(
        self,
        pixmap: QPixmap,
        idx_label: str,
        name_cn: str,
        name_en: str,
        status_txt: str,
        category_txt: str,
        area_txt: str,
        color: QColor,
        defeated: bool,
    ) -> None:
        super().__init__()
        self.setObjectName("PortraitCard")
        self.setProperty("defeated", "true" if defeated else "false")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(10)

        avatar = QLabel()
        avatar.setFixedSize(76, 76)
        avatar.setStyleSheet("background: transparent; border: none;")
        avatar.setPixmap(pixmap)
        outer.addWidget(avatar)

        info = QVBoxLayout()
        info.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)
        name_lbl = QLabel(f"{idx_label} · {name_cn}")
        name_lbl.setStyleSheet(f"font-weight: 700; font-size: 13px; color: {color.name()};")
        name_lbl.setWordWrap(True)
        top_row.addWidget(name_lbl, 1)
        info.addLayout(top_row)

        en_lbl = QLabel(name_en)
        en_lbl.setObjectName("MutedLabel")
        info.addWidget(en_lbl)

        meta_lbl = QLabel(f"{category_txt} · {area_txt}")
        meta_lbl.setObjectName("StatSub")
        meta_lbl.setWordWrap(True)
        info.addWidget(meta_lbl)

        status_lbl = QLabel(status_txt)
        status_lbl.setStyleSheet(
            f"color: {color.name()}; font-size: 11px; font-weight: 600;"
        )
        info.addWidget(status_lbl)
        outer.addLayout(info, 1)


class SaveInspectorPanel(QWidget):
    """Displays parsed Sekiro save data, diff comparisons, integrity tools, and raw hex."""

    file_modified = pyqtSignal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._analysis: Optional[SaveFileAnalysis] = None
        self._source_label: str = "未加载存档"
        self._selected_slot_idx: int = 0
        self._compare_sources_provider: Optional[Callable[[], List[Tuple[str, str]]]] = None
        self._pre_write_backup_cb: Optional[Callable[[Path], None]] = None

        self._build_ui()

    def set_compare_sources_provider(
        self, provider: Callable[[], List[Tuple[str, str]]]
    ) -> None:
        self._compare_sources_provider = provider
        self.refresh_diff_sources()

    def set_pre_write_backup_callback(self, cb: Callable[[Path], None]) -> None:
        self._pre_write_backup_cb = cb

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        # Top source & 10-slot selector bar
        top_card = QFrame()
        top_card.setObjectName("PanelCard")
        top_layout = QVBoxLayout(top_card)
        top_layout.setContentsMargins(12, 10, 12, 10)
        top_layout.setSpacing(8)

        meta_row = QHBoxLayout()
        self.source_title_lbl = QLabel("未加载存档")
        self.source_title_lbl.setObjectName("SectionTitle")
        self.md5_badge = QLabel("MD5: -")
        self.md5_badge.setObjectName("BadgeGold")
        self.steam_badge = QLabel("SteamID: -")
        self.steam_badge.setObjectName("BadgeGold")
        self.size_lbl = QLabel("")
        self.size_lbl.setObjectName("MutedLabel")

        meta_row.addWidget(self.source_title_lbl, 1)
        meta_row.addWidget(self.steam_badge)
        meta_row.addWidget(self.md5_badge)
        meta_row.addWidget(self.size_lbl)
        top_layout.addLayout(meta_row)

        slot_row = QHBoxLayout()
        slot_row.setSpacing(5)
        slot_lbl = QLabel("角色槽位：")
        slot_lbl.setObjectName("MutedLabel")
        slot_row.addWidget(slot_lbl)

        self.slot_buttons: List[QPushButton] = []
        for idx in range(10):
            btn = QPushButton(f"槽位 {idx + 1}")
            btn.setObjectName("SlotPill")
            btn.setCheckable(True)
            btn.setProperty("active", "false")
            btn.clicked.connect(lambda checked, i=idx: self.select_slot(i))
            self.slot_buttons.append(btn)
            slot_row.addWidget(btn, 1)

        top_layout.addLayout(slot_row)
        root.addWidget(top_card)

        # Tabs with Sekiro vector icons
        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(18, 18))
        self.tabs.addTab(self._build_overview_tab(), create_sekiro_icon("idol", 18, "#7CB8C9"), "角色总览")
        self.tabs.addTab(self._build_boss_tab(), create_sekiro_icon("boss", 18, "#D64A3E"), "Boss 与精英")
        self.tabs.addTab(self._build_inventory_tab(), create_sekiro_icon("gourd", 18, "#6EC49C"), "物品与仓库")
        self.tabs.addTab(self._build_diff_tab(), create_sekiro_icon("diff", 18, "#C8C3B9"), "存档对比")
        self.tabs.addTab(self._build_tools_tab(), create_sekiro_icon("seal", 18, "#7CB8C9"), "校验修复与迁移")
        self.tabs.addTab(self._build_hex_tab(), create_sekiro_icon("hex", 18, "#8E949B"), "底层结构检视")
        root.addWidget(self.tabs, 1)

    def _build_overview_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # Identity Banner
        id_card = QFrame()
        id_card.setObjectName("StatCard")
        id_row = QHBoxLayout(id_card)
        id_row.setContentsMargins(12, 8, 12, 8)
        self.slot_identity_lbl = QLabel("请选择有效角色槽位")
        self.slot_identity_lbl.setStyleSheet("font-weight: 700; font-size: 14px; color: #EFECE6;")
        self.slot_area_badge = QLabel("区域: -")
        self.slot_area_badge.setObjectName("BadgeGold")
        self.slot_playtime_badge = QLabel("时长: -")
        self.slot_playtime_badge.setObjectName("BadgeGold")
        self.slot_ng_badge = QLabel("周目: -")
        self.slot_ng_badge.setObjectName("BadgeGold")
        self.slot_steam_match_badge = QLabel("SteamID 校验: -")
        self.slot_steam_match_badge.setObjectName("BadgeOk")
        id_row.addWidget(self.slot_identity_lbl, 1)
        id_row.addWidget(self.slot_area_badge)
        id_row.addWidget(self.slot_playtime_badge)
        id_row.addWidget(self.slot_ng_badge)
        id_row.addWidget(self.slot_steam_match_badge)
        layout.addWidget(id_card)

        # 8 Stat Cards (2 rows x 4 cols)
        grid = QGridLayout()
        grid.setSpacing(10)

        self.card_hp = _StatCard("生命值 / 体力 (Vitality)", "HpBar", icon_kind="bead", watermark_char="体", icon_color="#D45548")
        self.card_guard = _StatCard("架势 / 躯干 (Posture)", "GuardBar", icon_kind="posture", watermark_char="架", icon_color="#D49A48")
        self.card_atk = _StatCard("攻击力 (Attack Power)", icon_kind="katana", watermark_char="攻", icon_color="#DEDAD2")
        self.card_gourd = _StatCard("伤药葫芦 (Healing Gourd)", icon_kind="gourd", watermark_char="葫", icon_color="#6EC49C")
        self.card_sen = _StatCard("佛钱 (Sen)", icon_kind="sen", watermark_char="钱", icon_color="#BFA46F")
        self.card_emblem = _StatCard("纸人 (Spirit Emblems)", icon_kind="emblem", watermark_char="纸", icon_color="#85C4D6")
        self.card_skill = _StatCard("技能点与经验 (Skills & XP)", icon_kind="scroll", watermark_char="技", icon_color="#C8C3B9")
        self.card_journey = _StatCard("游玩时长与死亡 (Journey)", icon_kind="death", watermark_char="死", icon_color="#C83E2B")

        grid.addWidget(self.card_hp, 0, 0)
        grid.addWidget(self.card_guard, 0, 1)
        grid.addWidget(self.card_atk, 0, 2)
        grid.addWidget(self.card_gourd, 0, 3)
        grid.addWidget(self.card_sen, 1, 0)
        grid.addWidget(self.card_emblem, 1, 1)
        grid.addWidget(self.card_skill, 1, 2)
        grid.addWidget(self.card_journey, 1, 3)
        layout.addLayout(grid)

        # 10-slot summary table
        tbl_lbl = QLabel("全槽位概览（点击行可切换当前检视槽位）")
        tbl_lbl.setObjectName("SectionTitle")
        layout.addWidget(tbl_lbl)

        self.slots_table = QTableWidget(0, 15)
        self.slots_table.verticalHeader().setVisible(False)
        self.slots_table.setHorizontalHeaderLabels(
            [
                "槽位",
                "状态",
                "所在区域",
                "游玩时长",
                "最后保存",
                "周目",
                "生命值",
                "攻击力",
                "Boss",
                "葫芦",
                "佛钱",
                "纸人(身/仓)",
                "技能点",
                "死亡",
                "MD5",
            ]
        )
        self.slots_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.slots_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.slots_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.slots_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.slots_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.slots_table.setAlternatingRowColors(True)
        self.slots_table.setMinimumHeight(250)
        self.slots_table.cellClicked.connect(self._on_slot_table_clicked)
        layout.addWidget(self.slots_table)

        # Extended per-slot archive (Record 1001..1016 chain)
        ext_lbl = QLabel("进阶档案（来自槽位记录链 Record 1001–1016，已逆向验证）")
        ext_lbl.setObjectName("SectionTitle")
        layout.addWidget(ext_lbl)

        ext_row = QHBoxLayout()
        ext_row.setSpacing(10)
        self.card_save_time = _StatCard(
            "最后保存时间 (USER_DATA010 FILETIME)",
            icon_kind="idol",
            watermark_char="存",
            icon_color="#7CB8C9",
        )
        self.card_loadout = _StatCard(
            "当前装备 / 快捷栏 (Record 1006)",
            icon_kind="katana",
            watermark_char="装",
            icon_color="#DEDAD2",
        )
        self.card_location = _StatCard(
            "世界坐标与朝向 (Record 1012)",
            icon_kind="seal",
            watermark_char="位",
            icon_color="#BFA46F",
        )
        ext_row.addWidget(self.card_save_time, 1)
        ext_row.addWidget(self.card_loadout, 1)
        ext_row.addWidget(self.card_location, 1)
        layout.addLayout(ext_row)

        # --- Reverse-engineered detail cards: equipment instances + streamed scenes ---
        ext_row2 = QHBoxLayout()
        ext_row2.setSpacing(10)
        self.card_equipment = _StatCard(
            "装备实例与装束数据 (Record 1003 gaitem)",
            icon_kind="katana",
            watermark_char="强",
            icon_color="#DEDAD2",
        )
        self.card_scene = _StatCard(
            "已加载场景与区域目录 (Record 1013/1014)",
            icon_kind="idol",
            watermark_char="景",
            icon_color="#7CB8C9",
        )
        self.card_unlock = _StatCard(
            "解锁进度与角色指纹 (Record 1002/1011)",
            icon_kind="seal",
            watermark_char="解",
            icon_color="#C8C3B9",
        )
        ext_row2.addWidget(self.card_equipment, 1)
        ext_row2.addWidget(self.card_scene, 1)
        ext_row2.addWidget(self.card_unlock, 1)
        layout.addLayout(ext_row2)

        self.record_table = QTableWidget(0, 4)
        self.record_table.setHorizontalHeaderLabels(["记录 ID", "版本", "载荷大小", "中文名称"])
        self.record_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.record_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.record_table.setAlternatingRowColors(True)
        self.record_table.setMaximumHeight(220)
        layout.addWidget(self.record_table)

        scroll.setWidget(container)
        return scroll

    def _build_boss_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        self.card_boss_base = _StatCard("本篇 Boss 进度", icon_kind="boss", watermark_char="斩", icon_color="#D64A3E")
        self.card_boss_inner = _StatCard("心中连战 Boss (1.05 免费更新)", icon_kind="star", watermark_char="心", icon_color="#D66A5E")
        self.card_elite_summary = _StatCard("全精英敌人进度 (37 位)", icon_kind="idol", watermark_char="精", icon_color="#7CB8C9")
        self.card_boss_pending = _StatCard("待鬼佛强化战斗记忆", icon_kind="scroll", watermark_char="忆", icon_color="#C8C3B9")
        cards_row.addWidget(self.card_boss_base, 1)
        cards_row.addWidget(self.card_boss_inner, 1)
        cards_row.addWidget(self.card_elite_summary, 1)
        cards_row.addWidget(self.card_boss_pending, 1)
        layout.addLayout(cards_row)

        filter_row = QHBoxLayout()
        filter_lbl = QLabel("筛选显示：")
        filter_lbl.setObjectName("MutedLabel")
        self.boss_filter_combo = QComboBox()
        self.boss_filter_combo.addItem("全部：主线 Boss + 全精英 (54)", "all")
        self.boss_filter_combo.addItem("仅主线 / 心中 Boss (17)", "boss_only")
        self.boss_filter_combo.addItem("全部精英敌人 (37)", "elite_only")
        self.boss_filter_combo.addItem("仅武士大将 / 苇名七本枪 (6)", "elite_samurai")
        self.boss_filter_combo.addItem("仅孤影众 / 酒鬼重藏系 (8)", "elite_shadow_drunk")
        self.boss_filter_combo.addItem("仅各地精英 (15)", "elite_area")
        self.boss_filter_combo.addItem("仅五无首 / 三七面武士 (8)", "elite_apparition")
        self.boss_filter_combo.addItem("已击败 (全部)", "defeated")
        self.boss_filter_combo.addItem("尚未击败 (全部)", "remaining")
        self.boss_filter_combo.currentIndexChanged.connect(self._refresh_boss_tab)

        self.boss_search_edit = QLineEdit()
        self.boss_search_edit.setPlaceholderText("搜索 Boss / 精英名 / 地点（如 武士大将、七本枪、孤影众）...")
        self.boss_search_edit.textChanged.connect(self._refresh_boss_tab)

        self.boss_view_list_btn = QPushButton("图文列表")
        self.boss_view_list_btn.setCheckable(True)
        self.boss_view_list_btn.setChecked(True)
        self.boss_view_list_btn.setIcon(create_sekiro_icon("list", 15, "#C8C3B9"))
        self.boss_view_list_btn.clicked.connect(lambda: self.set_boss_view_mode("list"))

        self.boss_view_gallery_btn = QPushButton("头像画廊")
        self.boss_view_gallery_btn.setCheckable(True)
        self.boss_view_gallery_btn.setIcon(create_sekiro_icon("gallery", 15, "#C8C3B9"))
        self.boss_view_gallery_btn.clicked.connect(lambda: self.set_boss_view_mode("gallery"))

        self.boss_count_lbl = QLabel("显示 0 / 54")
        self.boss_count_lbl.setObjectName("MutedLabel")
        filter_row.addWidget(filter_lbl)
        filter_row.addWidget(self.boss_filter_combo)
        filter_row.addWidget(self.boss_search_edit, 1)
        filter_row.addWidget(self.boss_view_list_btn)
        filter_row.addWidget(self.boss_view_gallery_btn)
        filter_row.addWidget(self.boss_count_lbl)
        layout.addLayout(filter_row)

        self.boss_view_stack = QStackedWidget()

        self.boss_table = QTableWidget(0, 6)
        self.boss_table.setHorizontalHeaderLabels(
            ["#", "名称", "击败状态", "分类", "出现地点", "判定依据 / 奖励"]
        )
        self.boss_table.setIconSize(QSize(48, 48))
        self.boss_table.verticalHeader().setDefaultSectionSize(58)
        self.boss_table.verticalHeader().setVisible(False)
        self.boss_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.boss_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.boss_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        self.boss_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.boss_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.boss_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.boss_table.setAlternatingRowColors(True)
        self.boss_view_stack.addWidget(self.boss_table)

        self.boss_gallery_scroll = QScrollArea()
        self.boss_gallery_scroll.setWidgetResizable(True)
        self.boss_gallery_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.boss_gallery_scroll.setFrameShape(QFrame.NoFrame)
        self.boss_gallery_container = QWidget()
        self.boss_gallery_grid = QGridLayout(self.boss_gallery_container)
        self.boss_gallery_grid.setContentsMargins(2, 2, 2, 2)
        self.boss_gallery_grid.setSpacing(10)
        self.boss_gallery_scroll.setWidget(self.boss_gallery_container)
        self.boss_view_stack.addWidget(self.boss_gallery_scroll)

        layout.addWidget(self.boss_view_stack, 1)
        return w

    def set_boss_view_mode(self, mode: str) -> None:
        is_gallery = mode == "gallery"
        self.boss_view_list_btn.setChecked(not is_gallery)
        self.boss_view_gallery_btn.setChecked(is_gallery)
        self.boss_view_stack.setCurrentIndex(1 if is_gallery else 0)

    def _build_inventory_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        filter_row = QHBoxLayout()
        self.inv_section_combo = QComboBox()
        self.inv_section_combo.addItem("全部区域", "all")
        self.inv_section_combo.addItem("常规背包", "inventory")
        self.inv_section_combo.addItem("贵重物品", "key_items")
        self.inv_section_combo.addItem("仓库储存", "storage")
        self.inv_section_combo.currentIndexChanged.connect(self._refresh_inventory_table)

        self.inv_cat_combo = QComboBox()
        self.inv_cat_combo.addItem("全部分类", "all")
        self.inv_cat_combo.addItem("道具 / 物品", "good")
        self.inv_cat_combo.addItem("武器 / 义手 / 招式", "weapon")
        self.inv_cat_combo.addItem("外貌 / 装束", "armor")
        self.inv_cat_combo.currentIndexChanged.connect(self._refresh_inventory_table)

        self.inv_search_edit = QLineEdit()
        self.inv_search_edit.setPlaceholderText("搜索物品中文名 / 英文名 / 十六进制 ID...")
        self.inv_search_edit.textChanged.connect(self._refresh_inventory_table)

        self.inv_count_lbl = QLabel("共 0 项")
        self.inv_count_lbl.setObjectName("MutedLabel")

        filter_row.addWidget(QLabel("区域："))
        filter_row.addWidget(self.inv_section_combo)
        filter_row.addWidget(QLabel("类型："))
        filter_row.addWidget(self.inv_cat_combo)
        filter_row.addWidget(self.inv_search_edit, 1)
        filter_row.addWidget(self.inv_count_lbl)
        layout.addLayout(filter_row)

        self.inv_table = QTableWidget(0, 7)
        self.inv_table.setIconSize(QSize(20, 20))
        self.inv_table.setHorizontalHeaderLabels(
            ["中文名称", "英文名称", "分类", "数量", "区域", "Raw ID", "文件偏移"]
        )
        self.inv_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.inv_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.inv_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.inv_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.inv_table.setAlternatingRowColors(True)
        self.inv_table.setSortingEnabled(True)
        layout.addWidget(self.inv_table, 1)
        return w

    def _build_diff_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        bar = QHBoxLayout()
        self.diff_a_combo = QComboBox()
        self.diff_b_combo = QComboBox()
        swap_btn = QPushButton("交换 A/B")
        swap_btn.clicked.connect(self._swap_diff_sources)
        run_btn = QPushButton("立即对比")
        run_btn.setObjectName("PrimaryGoldBtn")
        run_btn.clicked.connect(self.run_diff)

        bar.addWidget(QLabel("基准 (A)："))
        bar.addWidget(self.diff_a_combo, 1)
        bar.addWidget(QLabel("目标 (B)："))
        bar.addWidget(self.diff_b_combo, 1)
        bar.addWidget(swap_btn)
        bar.addWidget(run_btn)
        layout.addLayout(bar)

        self.diff_summary_lbl = QLabel("请选择两个存档（如快照与当前游戏存档）并点击「立即对比」。")
        self.diff_summary_lbl.setObjectName("MutedLabel")
        layout.addWidget(self.diff_summary_lbl)

        stat_lbl = QLabel("角色属性变化 (A → B)")
        stat_lbl.setObjectName("SectionTitle")
        layout.addWidget(stat_lbl)

        self.diff_stat_table = QTableWidget(0, 5)
        self.diff_stat_table.setHorizontalHeaderLabels(["槽位", "属性项", "存档 A", "存档 B", "变化 (Δ)"])
        self.diff_stat_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.diff_stat_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.diff_stat_table.setAlternatingRowColors(True)
        self.diff_stat_table.setMaximumHeight(230)
        layout.addWidget(self.diff_stat_table)

        item_lbl = QLabel("物品 / 数量变化 (A → B)")
        item_lbl.setObjectName("SectionTitle")
        layout.addWidget(item_lbl)

        self.diff_item_table = QTableWidget(0, 7)
        self.diff_item_table.setHorizontalHeaderLabels(
            ["槽位", "变更类型", "物品名称", "区域", "A 数量", "B 数量", "净变化"]
        )
        self.diff_item_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.diff_item_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.diff_item_table.setAlternatingRowColors(True)
        layout.addWidget(self.diff_item_table, 1)

        # --- Reverse-engineered record changes (1003 outfits / 1014 scenes / 1016 entities) ---
        adv_lbl = QLabel("进阶记录变化（Record 1003 装束计数 / 1014 场景集合 / 1016 实体快照）")
        adv_lbl.setObjectName("SectionTitle")
        layout.addWidget(adv_lbl)

        self.diff_adv_table = QTableWidget(0, 4)
        self.diff_adv_table.setHorizontalHeaderLabels(["槽位", "记录", "项目", "变化 (A → B)"])
        self.diff_adv_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        self.diff_adv_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.diff_adv_table.setAlternatingRowColors(True)
        self.diff_adv_table.setMaximumHeight(200)
        layout.addWidget(self.diff_adv_table)
        return w

    def _build_tools_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # Integrity Table
        hdr = QHBoxLayout()
        lbl = QLabel("BND4 分块 MD5 校验详情")
        lbl.setObjectName("SectionTitle")
        self.repair_md5_btn = QPushButton("一键修复全部 MD5 校验和")
        self.repair_md5_btn.setObjectName("PrimaryGoldBtn")
        self.repair_md5_btn.clicked.connect(self._on_repair_md5)
        hdr.addWidget(lbl, 1)
        hdr.addWidget(self.repair_md5_btn)
        layout.addLayout(hdr)

        # --- Structural health diagnosis (reverse-engineered checks) ---
        health_hdr = QHBoxLayout()
        health_lbl = QLabel("存档结构体检（基于已逆向验证的记录约束）")
        health_lbl.setObjectName("SectionTitle")
        health_hdr.addWidget(health_lbl, 1)
        layout.addLayout(health_hdr)

        self.health_summary_lbl = QLabel("尚未体检。")
        self.health_summary_lbl.setObjectName("MutedLabel")
        self.health_summary_lbl.setWordWrap(True)
        layout.addWidget(self.health_summary_lbl)

        self.health_table = QTableWidget(0, 4)
        self.health_table.setHorizontalHeaderLabels(["级别", "范围", "检查项", "说明"])
        self.health_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.health_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.health_table.setAlternatingRowColors(True)
        self.health_table.setMinimumHeight(150)
        self.health_table.setMaximumHeight(210)
        self.health_table.setWordWrap(True)
        layout.addWidget(self.health_table)

        self.md5_table = QTableWidget(0, 6)
        self.md5_table.setHorizontalHeaderLabels(
            ["分块名", "起始偏移", "大小", "存储 MD5", "计算 MD5", "校验状态"]
        )
        self.md5_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.md5_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.md5_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.md5_table.setAlternatingRowColors(True)
        layout.addWidget(self.md5_table, 1)

        # SteamID Migration Card
        mig_card = QFrame()
        mig_card.setObjectName("PanelCard")
        mig_layout = QVBoxLayout(mig_card)
        mig_layout.setContentsMargins(12, 10, 12, 10)
        mig_layout.setSpacing(8)

        mig_title = QLabel("跨账号 SteamID64 迁移与重签名")
        mig_title.setObjectName("SectionTitle")
        mig_desc = QLabel(
            "将外来存档的 USER_DATA10 及全部有效角色槽位批量改写为你的 17 位 SteamID64，并自动重算所有分块 MD5。"
        )
        mig_desc.setObjectName("MutedLabel")
        mig_desc.setWordWrap(True)

        row = QHBoxLayout()
        self.target_steam_edit = QLineEdit()
        self.target_steam_edit.setPlaceholderText("输入 17 位目标 SteamID64（例如 76561198012345678）")
        fill_local_btn = QPushButton("读取本机 SteamID")
        fill_local_btn.clicked.connect(self._fill_local_steam_id)
        export_mig_btn = QPushButton("迁移并另存为 .sl2")
        export_mig_btn.setObjectName("PrimaryGoldBtn")
        export_mig_btn.clicked.connect(self._on_migrate_steam_id)

        row.addWidget(self.target_steam_edit, 1)
        row.addWidget(fill_local_btn)
        row.addWidget(export_mig_btn)

        mig_layout.addWidget(mig_title)
        mig_layout.addWidget(mig_desc)
        mig_layout.addLayout(row)
        layout.addWidget(mig_card)
        return w

    def _build_hex_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        top = QHBoxLayout()
        lbl = QLabel("BND4 容器头信息 & 原始字节十六进制转储")
        lbl.setObjectName("SectionTitle")
        self.hex_region_combo = QComboBox()
        self.hex_region_combo.addItem("BND4 文件头 (0x00000000)", "bnd4")
        self.hex_region_combo.addItem("当前槽位属性区 (HP / 攻击力 / 佛钱)", "stats")
        self.hex_region_combo.addItem("当前槽位 SteamID 区", "slot_steam")
        self.hex_region_combo.addItem("USER_DATA10 全局区", "ud10")
        self.hex_region_combo.addItem("解锁 ID 列表 (Record 1002 +0xCC)", "unlock_ids")
        self.hex_region_combo.addItem("进度标志表 (Record 1002 +0x64C)", "progress")
        self.hex_region_combo.addItem("实体引用表 (Record 1016)", "entities")
        self.hex_region_combo.addItem("区域目录 (Record 1014)", "catalogue")
        self.hex_region_combo.currentIndexChanged.connect(self._refresh_hex_tab)
        top.addWidget(lbl, 1)
        top.addWidget(self.hex_region_combo)
        layout.addLayout(top)

        self.bnd4_table = QTableWidget(0, 2)
        self.bnd4_table.setHorizontalHeaderLabels(["字段", "解析值"])
        self.bnd4_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.bnd4_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.bnd4_table.setMaximumHeight(190)
        layout.addWidget(self.bnd4_table)

        self.raw_table = QTableWidget(0, 4)
        self.raw_table.setHorizontalHeaderLabels(["序号", "键 / ID", "值", "备注"])
        self.raw_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.raw_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.raw_table.setAlternatingRowColors(True)
        self.raw_table.setMaximumHeight(230)
        self.raw_table.hide()
        layout.addWidget(self.raw_table)

        self.hex_view = QPlainTextEdit()
        self.hex_view.setReadOnly(True)
        mono = QFont("Consolas", 10)
        mono.setStyleHint(QFont.Monospace)
        self.hex_view.setFont(mono)
        layout.addWidget(self.hex_view, 1)
        return w

    # --- Public Data Binding ---

    def set_analysis(self, analysis: Optional[SaveFileAnalysis], source_label: str = "") -> None:
        self._analysis = analysis
        self._source_label = source_label or (analysis.file_name if analysis else "未加载存档")

        if analysis is None:
            self.source_title_lbl.setText("尚未加载存档")
            self.md5_badge.setText("MD5: -")
            self.steam_badge.setText("SteamID: -")
            self.size_lbl.setText("")
            for i, btn in enumerate(self.slot_buttons):
                btn.setText(f"槽位 {i + 1}")
                btn.setProperty("active", "false")
                btn.setChecked(False)
                btn.style().unpolish(btn)
                btn.style().polish(btn)
            self._clear_views()
            return

        self.source_title_lbl.setText(self._source_label)
        if analysis.all_md5_valid:
            self.md5_badge.setText("MD5 校验: 全部通过")
            self.md5_badge.setObjectName("BadgeOk")
        else:
            self.md5_badge.setText("MD5 校验: 存在异常")
            self.md5_badge.setObjectName("BadgeWarn")
        self.md5_badge.style().unpolish(self.md5_badge)
        self.md5_badge.style().polish(self.md5_badge)

        sid_text = str(analysis.global_steam_id) if analysis.global_steam_id else "未绑定"
        self.steam_badge.setText(f"全局 SteamID: {sid_text}")

        size_mb = analysis.file_size / (1024 * 1024)
        self.size_lbl.setText(f"{size_mb:.2f} MB · 修改于 {analysis.mtime_str}")

        slot_map = {s.slot_index: s for s in analysis.slots}
        for i, btn in enumerate(self.slot_buttons):
            s = slot_map.get(i)
            if s and s.is_active:
                btn.setText(f"槽{i + 1} · 攻{s.attack_power}")
                btn.setProperty("active", "true")
            else:
                btn.setText(f"槽位 {i + 1}")
                btn.setProperty("active", "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        # Auto-pick active slot if current slot is empty
        current_slot = slot_map.get(self._selected_slot_idx)
        if not (current_slot and current_slot.is_active):
            if analysis.active_slots:
                self._selected_slot_idx = analysis.active_slots[0].slot_index
            else:
                self._selected_slot_idx = 0

        self.select_slot(self._selected_slot_idx)
        self._refresh_slots_table()
        self._refresh_tools_tab()
        self.refresh_diff_sources()

    def select_slot(self, slot_idx: int) -> None:
        self._selected_slot_idx = max(0, min(9, slot_idx))
        for i, btn in enumerate(self.slot_buttons):
            btn.setChecked(i == self._selected_slot_idx)
        self._refresh_slot_overview()
        self._refresh_boss_tab()
        self._refresh_inventory_table()
        self._refresh_hex_tab()

    def _current_slot(self) -> Optional[SlotData]:
        if self._analysis is None:
            return None
        return next((s for s in self._analysis.slots if s.slot_index == self._selected_slot_idx), None)

    def _clear_views(self) -> None:
        self.slot_identity_lbl.setText("未加载存档")
        self.slot_area_badge.setText("区域: -")
        self.slot_playtime_badge.setText("时长: -")
        for card in (
            self.card_hp,
            self.card_guard,
            self.card_atk,
            self.card_gourd,
            self.card_sen,
            self.card_emblem,
            self.card_skill,
            self.card_journey,
            self.card_boss_base,
            self.card_boss_inner,
            self.card_elite_summary,
            self.card_boss_pending,
            self.card_save_time,
            self.card_loadout,
            self.card_location,
            self.card_equipment,
            self.card_scene,
            self.card_unlock,
        ):
            card.set_data("-", "", None)
        self.boss_table.setRowCount(0)
        self.slots_table.setRowCount(0)
        self.record_table.setRowCount(0)
        self.inv_table.setRowCount(0)
        self.md5_table.setRowCount(0)
        self.bnd4_table.setRowCount(0)
        self.health_table.setRowCount(0)
        self.health_summary_lbl.setText("尚未体检。")
        self.raw_table.setRowCount(0)
        self.raw_table.hide()
        self.hex_view.clear()

    def _refresh_slot_overview(self) -> None:
        slot = self._current_slot()
        if slot is None or (not slot.is_active and not slot.has_residual_data):
            status = "空槽位（尚未创建角色）" if slot is not None else "无槽位数据"
            self.slot_identity_lbl.setText(f"槽位 {self._selected_slot_idx + 1} — {status}")
            self.slot_area_badge.setText("区域: -")
            self.slot_playtime_badge.setText("时长: -")
            self.slot_ng_badge.setText("周目: -")
            self.slot_steam_match_badge.setText("SteamID: -")
            for card in (
                self.card_hp,
                self.card_guard,
                self.card_atk,
                self.card_gourd,
                self.card_sen,
                self.card_emblem,
                self.card_skill,
                self.card_journey,
            ):
                card.set_data("-", "空槽位", None)
            for card in (self.card_save_time, self.card_loadout, self.card_location):
                card.set_data("-", "空槽位", None)
            self.record_table.setRowCount(0)
            return

        prefix = " [已删除残留数据]" if (not slot.is_active and slot.has_residual_data) else ""
        self.slot_identity_lbl.setText(
            f"槽位 {slot.display_slot} ({slot.entry_name}){prefix} · SteamID: {slot.steam_id or '未知'}"
        )
        self.slot_area_badge.setText(f"区域: {slot.area_name}")
        self.slot_playtime_badge.setText(f"时长: {slot.playtime_str}")
        self.slot_ng_badge.setText(slot.ng_label)

        global_sid = self._analysis.global_steam_id if self._analysis else 0
        if global_sid and slot.steam_id == global_sid:
            self.slot_steam_match_badge.setText("SteamID 一致")
            self.slot_steam_match_badge.setObjectName("BadgeOk")
        elif slot.steam_id == 0:
            self.slot_steam_match_badge.setText("SteamID 为空")
            self.slot_steam_match_badge.setObjectName("BadgeWarn")
        else:
            self.slot_steam_match_badge.setText("SteamID 与全局不匹配")
            self.slot_steam_match_badge.setObjectName("BadgeWarn")
        self.slot_steam_match_badge.style().unpolish(self.slot_steam_match_badge)
        self.slot_steam_match_badge.style().polish(self.slot_steam_match_badge)

        max_hp = slot.effective_max_hp
        hp_pct = round(slot.hp * 100 / max_hp) if max_hp > 0 else 0
        if slot.vitality_level is not None:
            vit_sub = (
                f"体力 Lv.{slot.vitality_level} · 佛珠串 {slot.prayer_necklaces}/10"
                f" ({slot.prayer_beads_used}/40 颗)"
            )
        else:
            vit_sub = f"最大生命值：{max_hp}"
        self.card_hp.set_data(f"{slot.hp} / {max_hp}", vit_sub, hp_pct)

        max_guard = slot.effective_max_guard
        guard_pct = round(slot.guard * 100 / max_guard) if max_guard > 0 else 0
        self.card_guard.set_data(
            f"{slot.guard} / {max_guard}",
            f"躯干上限：{max_guard}",
            guard_pct,
        )

        atk_pct = round(min(99, slot.attack_power) * 100 / 99)
        if slot.boss_progress is not None:
            bp = slot.boss_progress
            rem_note = (
                f"已击败 Boss {bp.defeated_all} 个 (本篇 {bp.defeated_base}/{bp.reachable_base_total}"
                f" · 心中 {bp.defeated_inner}/3)"
            )
        else:
            rem_note = f"战斗记忆 {slot.remnant_count} 个 · 上限 99"
        self.card_atk.set_data(f"{slot.attack_power}", rem_note, atk_pct)

        gourd_pct = round(min(10, slot.gourd_uses) * 100 / 10)
        self.card_gourd.set_data(
            f"{slot.gourd_uses} / 10",
            f"已使用葫芦种子 {max(0, slot.gourd_uses - 1)} / 9",
            gourd_pct,
        )

        self.card_sen.set_data(
            f"{slot.sen:,}",
            f"历史累计获取：{slot.total_sen:,} 钱",
            None,
        )

        emb_cap = slot.max_carried_emblems if slot.max_carried_emblems > 0 else 20
        self.card_emblem.set_data(
            f"{slot.spirit_emblems} / {emb_cap}",
            f"仓库储存：{slot.stored_emblems:,} 个",
            round(min(emb_cap, slot.spirit_emblems) * 100 / emb_cap) if emb_cap > 0 else 0,
        )

        self.card_skill.set_data(
            f"{slot.skill_points} 点",
            f"累计 {slot.total_skill_points} 点 · 当前经验 {slot.current_xp:,} / 总经验 {slot.total_xp:,}",
            None,
        )

        self.card_journey.set_data(
            slot.playtime_str,
            f"{slot.area_name} · 死亡 {slot.deaths} 次",
            None,
        )

        self._refresh_extended_archive(slot)

    def _refresh_extended_archive(self, slot: SlotData) -> None:
        """Populate the record-chain cards (save time, loadout, world position) plus record table."""
        populated = slot.is_active or slot.has_residual_data
        if not populated:
            for card in (self.card_save_time, self.card_loadout, self.card_location):
                card.set_data("-", "空槽位", None)
            self.record_table.setRowCount(0)
            return

        # Save time (from USER_DATA010 summary entry FILETIME)
        embed_note = (
            f"槽内记录 1001 副本：{slot.embedded_playtime_seconds} 秒"
            if slot.embedded_playtime_seconds > 0
            else "槽内记录链未找到 Record 1001"
        )
        self.card_save_time.set_data(
            slot.last_saved_str if slot.last_saved_str not in ("", "-") else "未知",
            embed_note,
            None,
        )

        # Equipped loadout (Record 1006)
        if slot.equipment:
            weapon_names = [e.name_cn for e in slot.equipped_weapons if e.param_id != 110000]
            armor_names = [e.name_cn for e in slot.equipped_armor]
            quick_names = [e.name_cn for e in slot.equipped_quick_items]
            parts = []
            if weapon_names:
                parts.append("义手/招式: " + "、".join(weapon_names))
            if armor_names:
                parts.append("装束: " + "、".join(armor_names))
            if quick_names:
                parts.append("快捷: " + "、".join(quick_names))
            self.card_loadout.set_data(
                f"{len(weapon_names)} 武装 · {len(armor_names)} 装束 · {len(quick_names)} 快捷",
                "\n".join(parts) if parts else "全部为空",
                None,
            )
        else:
            self.card_loadout.set_data("-", "无 Record 1006 装备记录", None)

        # World position (Record 1012)
        pos = slot.world_position
        if pos is not None:
            self.card_location.set_data(
                pos.coord_str,
                f"朝向 {pos.facing_degrees:.0f}° (rotY {pos.rot_y:.3f} rad) · 四元数 w={pos.quaternion_w:.2f}",
                None,
            )
        else:
            self.card_location.set_data("-", "无 Record 1012 坐标记录", None)

        self._refresh_equipment_card(slot)
        self._refresh_scene_card(slot)
        self._refresh_unlock_card(slot)

        # Record chain listing
        rows = describe_records(slot.record_chain) if slot.record_chain else []
        self.record_table.setRowCount(len(rows))
        for row, (rid, ver, size, name_cn) in enumerate(rows):
            cells = [str(rid), f"v{ver}", f"0x{size:X}", name_cn]
            for col, text in enumerate(cells):
                item = QTableWidgetItem(text)
                if col != 3:
                    item.setTextAlignment(Qt.AlignCenter)
                unknown = name_cn.startswith("未知记录")
                if unknown:
                    item.setForeground(QColor("#8E949B"))
                self.record_table.setItem(row, col, item)

    def _refresh_equipment_card(self, slot: SlotData) -> None:
        """Record 1003 -- equipment instances, equipped handles and armour upgrade levels.

        The gaitem table stores every owned equipment *instance* (``instance_id`` +
        ``param_word``), and the handle array at ``+0x5A014`` names the 10 currently
        equipped instances. Armour entries additionally carry an upgrade level 0..7 at
        ``+0x0C`` (reverse-engineered from a real before/after save pair).
        """
        entries = slot.gaitem_entries
        handles = slot.equipped_handles or {}
        if not entries:
            self.card_equipment.set_data("-", "无 Record 1003 装备实例表", None)
            return

        by_instance = {e.instance_id: e for e in entries}

        def _outfit_name(param_id: int) -> str:
            info = lookup_item(0x90000000 | param_id)
            return info.name_cn if info and info.is_known else f"#{param_id}"

        # Equipped instances, resolved through the handle array. Name them via Record
        # 1006's already-resolved slots: gaitem stores a bare param id for weapons
        # (no type nibble), so lookup_item on the raw param word would miss.
        name_by_pid: Dict[int, str] = {}
        for eq in list(slot.equipped_weapons or []) + list(slot.equipped_armor or []):
            if eq.param_id:
                name_by_pid.setdefault(eq.param_id, eq.name_cn)
        equipped_lines: List[str] = []
        for handle in list(handles.get("weapons", [])) + list(handles.get("armor", [])):
            entry = by_instance.get(handle)
            if entry is None or entry.param_id == 110000:
                continue
            name = name_by_pid.get(entry.param_id) or f"#{entry.param_id}"
            if len(equipped_lines) < 5:
                equipped_lines.append(name)

        # Outfit entries with a non-zero opaque counter at +0x0C (range 0..9).
        # NOTE: this is NOT an upgrade level -- Sekiro has no armour upgrading. The field
        # is still unidentified; head and leg always share the same value.
        outfit_rows: List[str] = []
        for entry in entries:
            if entry.type_mask != 0x10000000 or not entry.outfit_value:
                continue
            outfit_rows.append(f"{_outfit_name(entry.param_id)}={entry.outfit_value}")
        outfit_rows.sort()

        value = f"{len(entries)} 个装备实例"
        if outfit_rows:
            value += f" · {len(outfit_rows)} 套装束有值"
        sub_parts: List[str] = []
        if equipped_lines:
            sub_parts.append("当前装备: " + "、".join(equipped_lines))
        if outfit_rows:
            sub_parts.append("装束计数(+0x0C): " + "、".join(outfit_rows[:6]))
        if not sub_parts:
            sub_parts.append("无装备数据")
        self.card_equipment.set_data(value, "\n".join(sub_parts), None)

    def _refresh_scene_card(self, slot: SlotData) -> None:
        """Records 1013/1014 -- per-map state and the currently streamed scene set.

        ``1014``'s ``+0x08`` is a scene id bound 1:1 to the map id; it is non-zero only for
        the area the player is in plus its immediate neighbours, i.e. the scene set that was
        streamed in at save time.
        """
        rows = slot.area_catalogue_rows
        if not rows:
            self.card_scene.set_data("-", "无 Record 1014 区域目录", None)
            return

        streamed = [r for r in rows if r.is_streamed]
        scene_names: List[str] = []
        for row in streamed:
            scene_names.append(row.area_name or row.map_id_hex)

        value = f"{len(streamed)} 个场景已加载"
        sub_parts = ["场景集合: " + "、".join(scene_names[:5])] if scene_names else ["无已加载场景"]
        area_count = len(slot.area_table or [])
        sub_parts.append(f"区域目录 {len(rows)} 条 · 进度表 {area_count} 个区域")
        self.card_scene.set_data(value, "\n".join(sub_parts), None)

    def _refresh_unlock_card(self, slot: SlotData) -> None:
        """Records 1002/1011/1016 -- unlock ids, progress flags, fingerprint, entity refs."""
        parts: List[str] = []
        unlock = slot.unlock_id_count
        progress = slot.progress_entry_count
        entities = slot.entity_ref_count
        states = slot.entity_state_count

        value = f"{unlock} 项解锁"
        if progress:
            parts.append(f"进度表 {progress} 条")
        if entities:
            parts.append(f"实体引用 {entities} 个")
        if states:
            parts.append(f"实体状态 {states} 条")
        flags = slot.progress_flags or {}
        if flags.get("flag_a") not in (None, 0xFFFFFFFF):
            parts.append(f"状态字 0x{int(flags['flag_a']):X}")
        fp = slot.character_fingerprint or {}
        if fp.get("word0") or fp.get("word1"):
            parts.append(f"指纹 {int(fp.get('word0', 0)):08X}-{int(fp.get('word1', 0)):08X}")
        if not parts:
            parts.append("无附加记录")
        self.card_unlock.set_data(value, "\n".join(parts), None)

    def _refresh_slots_table(self) -> None:
        if self._analysis is None:
            self.slots_table.setRowCount(0)
            return
        self.slots_table.setRowCount(len(self._analysis.slots))
        for row, s in enumerate(self._analysis.slots):
            populated = s.is_active or s.has_residual_data
            if s.is_active:
                status_text = "有效"
            elif s.has_residual_data:
                status_text = "已删(残留)"
            else:
                status_text = "空"
            if s.boss_progress is not None and populated:
                bp = s.boss_progress
                boss_cell = f"{bp.defeated_base}/{bp.reachable_base_total}"
                if bp.defeated_inner > 0:
                    boss_cell += f"+{bp.defeated_inner}"
            else:
                boss_cell = "-"
            save_time_cell = s.last_saved_str if (populated and s.last_saved_str not in ("", "-")) else "-"
            values = [
                f"槽位 {s.display_slot}",
                status_text,
                s.area_name if populated else "-",
                s.playtime_str if populated else "-",
                save_time_cell,
                s.ng_label if populated else "-",
                f"{s.hp}/{s.effective_max_hp}" if populated else "-",
                str(s.attack_power) if populated else "-",
                boss_cell,
                f"{s.gourd_uses}/10" if populated else "-",
                f"{s.sen:,}" if populated else "-",
                f"{s.spirit_emblems}/{s.stored_emblems}" if populated else "-",
                str(s.skill_points) if populated else "-",
                str(s.deaths) if populated else "-",
                "有效" if s.md5_valid else "异常",
            ]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignCenter)
                if not s.is_active:
                    item.setForeground(QColor("#787066"))
                elif col == 14:
                    item.setForeground(QColor("#6FE3A4" if s.md5_valid else "#FF8A7A"))
                elif col == 4 and s.last_saved_str not in ("", "-"):
                    item.setForeground(QColor("#8FB6C4"))
                self.slots_table.setItem(row, col, item)

    def _refresh_boss_tab(self) -> None:
        slot = self._current_slot()
        if slot is None or (not slot.is_active and not slot.has_residual_data) or slot.boss_progress is None:
            for card in (
                self.card_boss_base,
                self.card_boss_inner,
                self.card_elite_summary,
                self.card_boss_pending,
            ):
                card.set_data("-", "空槽位", None)
            self.boss_count_lbl.setText("显示 0 / 54")
            self.boss_table.setRowCount(0)
            self._clear_boss_gallery()
            return

        bp = slot.boss_progress
        ep = slot.elite_progress
        base_pct = round(bp.defeated_base * 100 / bp.reachable_base_total) if bp.reachable_base_total else 0
        self.card_boss_base.set_data(
            f"{bp.defeated_base} / {bp.reachable_base_total}",
            f"当前判定路线：{bp.route_cn}",
            base_pct,
        )

        inner_pct = round(bp.defeated_inner * 100 / bp.total_inner)
        inner_done_names = "、".join(s.boss.name_cn for s in bp.defeated_list if s.boss.category == "inner")
        self.card_boss_inner.set_data(
            f"{bp.defeated_inner} / {bp.total_inner}",
            f"已通关：{inner_done_names}" if inner_done_names else "尚未通关心中连战 Boss",
            inner_pct,
        )

        if ep is not None:
            elite_pct = round(ep.defeated_count * 100 / ep.total_count) if ep.total_count else 0
            self.card_elite_summary.set_data(
                f"{ep.defeated_count} / {ep.total_count}",
                (
                    f"武士大将 {ep.general_defeated}/{ep.general_total} · "
                    f"七本枪 {ep.spears_defeated}/{ep.spears_total} · "
                    f"孤影 {ep.lone_shadow_defeated}/{ep.lone_shadow_total} · "
                    f"五无首 {ep.headless_defeated}/{ep.headless_total} · "
                    f"七面 {ep.shichimen_defeated}/{ep.shichimen_total}"
                ),
                elite_pct,
            )
        else:
            self.card_elite_summary.set_data("-", "", None)

        pending = bp.pending_memory_list
        pending_names = "、".join(s.boss.name_cn for s in pending)
        self.card_boss_pending.set_data(
            f"{len(pending)} 个",
            f"待强化：{pending_names}" if pending_names else "所有已获战斗记忆均已在鬼佛使用",
            None,
        )

        mode = self.boss_filter_combo.currentData()
        query = self.boss_search_edit.text().strip().lower()
        table_rows = []
        state_colors = {
            "defeated_consumed": QColor("#78D4B2"),
            "defeated_pending": QColor("#D9B46E"),
            "remaining": QColor("#E88276"),
            "locked_other_route": QColor("#6E747C"),
        }
        elite_state_colors = {
            "defeated": QColor("#78D4B2"),
            "defeated_prev_ng": QColor("#D9B46E"),
            "remaining": QColor("#E88276"),
        }
        elite_group_categories = {
            "elite_samurai": {"general", "spears"},
            "elite_shadow_drunk": {"lone_shadow", "drunkard"},
            "elite_area": {"area_elite"},
            "elite_apparition": {"headless", "shichimen"},
        }

        def matches_query(*parts: str) -> bool:
            if not query:
                return True
            haystack = " ".join(parts).lower()
            return query in haystack

        if mode in ("all", "boss_only", "defeated", "remaining"):
            for bs in bp.statuses:
                if mode == "defeated" and not bs.defeated:
                    continue
                if mode == "remaining" and bs.state != "remaining":
                    continue
                b = bs.boss
                if not matches_query(b.name_cn, b.name_en, b.category_cn, b.area_cn, b.reward_note):
                    continue
                pm_small = get_boss_portrait_pixmap(b.boss_id, b.category, bs.state, size=48, fallback_char=b.name_cn[:1])
                pm_large = get_boss_portrait_pixmap(b.boss_id, b.category, bs.state, size=76, fallback_char=b.name_cn[:1])
                table_rows.append(
                    (
                        f"B{b.order}",
                        b.name_cn,
                        b.name_en,
                        bs.state_cn,
                        b.category_cn,
                        b.area_cn,
                        b.reward_note,
                        state_colors.get(bs.state, QColor("#ECE6DA")),
                        bs.state == "locked_other_route",
                        bs.defeated,
                        pm_small,
                        pm_large,
                    )
                )

        if mode != "boss_only" and ep is not None:
            allowed_cats = elite_group_categories.get(mode)
            for es in ep.statuses:
                if allowed_cats is not None and es.elite.category not in allowed_cats:
                    continue
                if mode == "defeated" and not es.defeated:
                    continue
                if mode == "remaining" and es.defeated:
                    continue
                el = es.elite
                if not matches_query(
                    el.name_cn, el.name_en, el.category_cn, el.area_cn, el.evidence_cn, str(el.defeat_flag)
                ):
                    continue
                pm_small = get_elite_portrait_pixmap(el.elite_id, el.category, es.state, size=48, fallback_char=el.name_cn[:1])
                pm_large = get_elite_portrait_pixmap(el.elite_id, el.category, es.state, size=76, fallback_char=el.name_cn[:1])
                table_rows.append(
                    (
                        f"E{el.order}",
                        el.name_cn,
                        el.name_en,
                        es.state_cn,
                        el.category_cn,
                        el.area_cn,
                        f"{el.evidence_cn}  [Flag {el.defeat_flag}]",
                        elite_state_colors.get(es.state, QColor("#FF8A7A")),
                        False,
                        es.defeated,
                        pm_small,
                        pm_large,
                    )
                )

        total_catalog = len(bp.statuses) + (len(ep.statuses) if ep is not None else 0)
        self.boss_count_lbl.setText(f"显示 {len(table_rows)} / {total_catalog}")
        self.boss_table.setRowCount(len(table_rows))
        for r, (idx_lbl, name_cn, name_en, status_txt, cat_txt, area_txt, note_txt, color, dim_all, _defeated, pm_small, _pm_large) in enumerate(table_rows):
            vals = (idx_lbl, f"{name_cn} ({name_en})", status_txt, cat_txt, area_txt, note_txt)
            for c, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if c == 1:
                    cell.setIcon(QIcon(pm_small))
                if c in (0, 2, 3):
                    cell.setTextAlignment(Qt.AlignCenter)
                if dim_all or c in (1, 2):
                    cell.setForeground(color)
                self.boss_table.setItem(r, c, cell)
            self.boss_table.setRowHeight(r, 58)

        self._rebuild_boss_gallery(table_rows)

    def _clear_boss_gallery(self) -> None:
        while self.boss_gallery_grid.count():
            item = self.boss_gallery_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _rebuild_boss_gallery(self, rows: List[tuple]) -> None:
        self._clear_boss_gallery()
        cols = 2
        for idx, (idx_lbl, name_cn, name_en, status_txt, cat_txt, area_txt, _note, color, _dim, defeated, _pm_s, pm_large) in enumerate(rows):
            card = _PortraitCard(
                pixmap=pm_large,
                idx_label=idx_lbl,
                name_cn=name_cn,
                name_en=name_en,
                status_txt=status_txt,
                category_txt=cat_txt,
                area_txt=area_txt,
                color=color,
                defeated=defeated,
            )
            self.boss_gallery_grid.addWidget(card, idx // cols, idx % cols)
        self.boss_gallery_grid.setRowStretch((len(rows) + cols - 1) // cols, 1)

    def _on_slot_table_clicked(self, row: int, _col: int) -> None:
        if self._analysis and 0 <= row < len(self._analysis.slots):
            self.select_slot(self._analysis.slots[row].slot_index)

    def _refresh_inventory_table(self) -> None:
        slot = self._current_slot()
        if slot is None or not slot.is_active:
            self.inv_table.setRowCount(0)
            self.inv_count_lbl.setText("共 0 项")
            return

        sec_filter = self.inv_section_combo.currentData()
        cat_filter = self.inv_cat_combo.currentData()
        query = self.inv_search_edit.text().strip().lower()

        filtered = []
        for it in slot.items:
            if sec_filter != "all" and it.section != sec_filter:
                continue
            if cat_filter != "all" and it.category != cat_filter:
                continue
            if query:
                hay = f"{it.name_cn} {it.name_en} 0x{it.raw_id:08x} {it.subcategory}".lower()
                if query not in hay:
                    continue
            filtered.append(it)

        self.inv_count_lbl.setText(f"显示 {len(filtered)} / {len(slot.items)} 项")
        self.inv_table.setSortingEnabled(False)
        self.inv_table.setRowCount(len(filtered))

        for row, it in enumerate(filtered):
            cells = [
                it.name_cn,
                it.name_en,
                f"{it.category_cn} ({it.subcategory})",
                str(it.quantity),
                it.section_cn,
                f"0x{it.raw_id:08X}",
                f"0x{it.offset:08X}",
            ]
            for col, text in enumerate(cells):
                cell = QTableWidgetItem(text)
                if col == 0:
                    cell.setIcon(get_item_icon(it.category, it.subcategory, it.raw_id, 20))
                if col in (3, 4, 5, 6):
                    cell.setTextAlignment(Qt.AlignCenter)
                if not it.is_known and col == 0:
                    cell.setForeground(QColor("#8E949B"))
                elif col == 3:
                    cell.setForeground(QColor("#A8DCEB"))
                self.inv_table.setItem(row, col, cell)

        self.inv_table.setSortingEnabled(True)

    # --- Diff Tab ---

    def refresh_diff_sources(self) -> None:
        if self._compare_sources_provider is None:
            return
        prev_a = self.diff_a_combo.currentData()
        prev_b = self.diff_b_combo.currentData()
        sources = self._compare_sources_provider()

        self.diff_a_combo.blockSignals(True)
        self.diff_b_combo.blockSignals(True)
        self.diff_a_combo.clear()
        self.diff_b_combo.clear()

        for label, path_str in sources:
            self.diff_a_combo.addItem(label, path_str)
            self.diff_b_combo.addItem(label, path_str)

        if prev_a:
            idx = self.diff_a_combo.findData(prev_a)
            if idx >= 0:
                self.diff_a_combo.setCurrentIndex(idx)

        restored_b = False
        if prev_b:
            idx = self.diff_b_combo.findData(prev_b)
            if idx >= 0:
                self.diff_b_combo.setCurrentIndex(idx)
                restored_b = True
        if (not restored_b or self.diff_b_combo.currentIndex() == self.diff_a_combo.currentIndex()) and self.diff_b_combo.count() > 1:
            alt = 1 if self.diff_a_combo.currentIndex() == 0 else 0
            self.diff_b_combo.setCurrentIndex(alt)

        self.diff_a_combo.blockSignals(False)
        self.diff_b_combo.blockSignals(False)

    def compare_paths(self, path_a: str, path_b: str) -> None:
        self.refresh_diff_sources()
        idx_a = self.diff_a_combo.findData(path_a)
        idx_b = self.diff_b_combo.findData(path_b)
        if idx_a >= 0:
            self.diff_a_combo.setCurrentIndex(idx_a)
        if idx_b >= 0:
            self.diff_b_combo.setCurrentIndex(idx_b)
        self.tabs.setCurrentIndex(3)
        self.run_diff()

    def _swap_diff_sources(self) -> None:
        ia = self.diff_a_combo.currentIndex()
        ib = self.diff_b_combo.currentIndex()
        if ia >= 0 and ib >= 0:
            self.diff_a_combo.setCurrentIndex(ib)
            self.diff_b_combo.setCurrentIndex(ia)
            self.run_diff()

    def run_diff(self) -> None:
        path_a = self.diff_a_combo.currentData()
        path_b = self.diff_b_combo.currentData()
        if not path_a or not path_b:
            self.diff_summary_lbl.setText("当前可用于对比的存档不足两个（请先至少保存一个快照）。")
            return
        try:
            analysis_a = parse_save_file(path_a)
            analysis_b = parse_save_file(path_b)
        except Exception as exc:
            QMessageBox.warning(self, "对比失败", f"解析对比存档时出错：{exc}")
            return

        diff = compare_saves(
            analysis_a,
            analysis_b,
            self.diff_a_combo.currentText(),
            self.diff_b_combo.currentText(),
        )
        self._render_diff(diff)

    def _render_diff(self, diff: SaveDiff) -> None:
        newly_bosses: List[str] = []
        newly_elites: List[str] = []
        for sd in diff.slot_diffs:
            for bname in sd.newly_defeated_bosses:
                newly_bosses.append(f"槽{sd.slot_index + 1}:{bname}")
            for ename in sd.newly_defeated_elites:
                newly_elites.append(f"槽{sd.slot_index + 1}:{ename}")
        boss_msg = f" ｜ 新击败 Boss：{'、'.join(newly_bosses)}" if newly_bosses else ""
        elite_msg = f" ｜ 新击败核心精英：{'、'.join(newly_elites)}" if newly_elites else ""
        equip_changes = sum(1 for sd in diff.slot_diffs if sd.is_equipment_changed)
        moved = sum(1 for sd in diff.slot_diffs if sd.location_moved)
        acquired_total = sum(len(sd.newly_acquired_goods) for sd in diff.slot_diffs)
        extra_bits = []
        if equip_changes:
            extra_bits.append(f"{equip_changes} 个槽位配装变更")
        if acquired_total:
            extra_bits.append(f"新获得 {acquired_total} 件物品")
        if moved:
            extra_bits.append(f"{moved} 个槽位位置变动")
        adv_total = sum(
            len(sd.outfit_value_changes)
            + len(sd.streamed_scenes_added)
            + len(sd.streamed_scenes_removed)
            + len(sd.entity_ids_added)
            + len(sd.entity_ids_removed)
            for sd in diff.slot_diffs
        )
        if adv_total:
            extra_bits.append(f"{adv_total} 项进阶记录变化")
        extra_msg = f" ｜ {'、'.join(extra_bits)}" if extra_bits else ""
        self.diff_summary_lbl.setText(
            f"对比完成：共发现 {diff.total_stat_changes} 项属性变化，{diff.total_item_changes} 项物品变化{boss_msg}{elite_msg}{extra_msg}。"
        )

        stat_rows = []
        item_rows = []
        for sd in diff.slot_diffs:
            slot_label = f"槽位 {sd.slot_index + 1}"
            for d in sd.stat_deltas:
                if d.delta != 0:
                    stat_rows.append((slot_label, d.label, str(d.old_val), str(d.new_val), d.delta))
            for ic in sd.item_changes:
                item_rows.append((slot_label, ic))

        adv_rows = []
        for sd in diff.slot_diffs:
            slot_label = f"槽位 {sd.slot_index + 1}"
            for text in sd.outfit_value_changes:
                adv_rows.append((slot_label, "1003 装束", text, "计数变更"))
            for name in sd.streamed_scenes_added:
                adv_rows.append((slot_label, "1014 场景", name, "进入加载集合"))
            for name in sd.streamed_scenes_removed:
                adv_rows.append((slot_label, "1014 场景", name, "离开加载集合"))
            if sd.gaitem_count_old != sd.gaitem_count_new:
                adv_rows.append(
                    (
                        slot_label,
                        "1003 实例",
                        "装备实例总数",
                        f"{sd.gaitem_count_old} → {sd.gaitem_count_new}",
                    )
                )
            for eid in sd.entity_ids_added:
                adv_rows.append((slot_label, "1016 实体", f"0x{eid:08X}", "新增"))
            for eid in sd.entity_ids_removed:
                adv_rows.append((slot_label, "1016 实体", f"0x{eid:08X}", "移除"))

        self.diff_stat_table.setRowCount(len(stat_rows))
        for r, (slot_lbl, label, old_s, new_s, delta) in enumerate(stat_rows):
            delta_str = f"+{delta}" if delta > 0 else str(delta)
            for c, txt in enumerate((slot_lbl, label, old_s, new_s, delta_str)):
                cell = QTableWidgetItem(txt)
                cell.setTextAlignment(Qt.AlignCenter)
                if c == 4:
                    cell.setForeground(QColor("#6FE3A4" if delta > 0 else "#FF8A7A"))
                self.diff_stat_table.setItem(r, c, cell)

        type_cn = {"added": "新增", "removed": "失去", "changed": "数量变更"}
        self.diff_item_table.setRowCount(len(item_rows))
        for r, (slot_lbl, ic) in enumerate(item_rows):
            delta_str = f"+{ic.delta}" if ic.delta > 0 else str(ic.delta)
            vals = (
                slot_lbl,
                type_cn.get(ic.change_type, ic.change_type),
                f"{ic.name_cn} ({ic.name_en})",
                ic.section_cn,
                str(ic.old_qty),
                str(ic.new_qty),
                delta_str,
            )
            for c, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if c in (0, 1, 3, 4, 5, 6):
                    cell.setTextAlignment(Qt.AlignCenter)
                if c in (1, 6):
                    cell.setForeground(QColor("#6FE3A4" if ic.delta > 0 else "#FF8A7A"))

        self.diff_adv_table.setRowCount(len(adv_rows))
        for r, (slot_lbl, record, item_txt, change_txt) in enumerate(adv_rows):
            for c, txt in enumerate((slot_lbl, record, item_txt, change_txt)):
                cell = QTableWidgetItem(txt)
                if c != 2:
                    cell.setTextAlignment(Qt.AlignCenter)
                if c == 3:
                    good = change_txt in ("新增", "进入加载集合", "计数变更")
                    cell.setForeground(QColor("#6FE3A4" if good else "#FF8A7A"))
                self.diff_adv_table.setItem(r, c, cell)
                self.diff_item_table.setItem(r, c, cell)

    # --- Tools & Integrity Tab ---

    def _refresh_tools_tab(self) -> None:
        if self._analysis is None:
            self.md5_table.setRowCount(0)
            self.repair_md5_btn.setEnabled(False)
            self._refresh_health_table()
            return

        entries = self._analysis.archive.entries
        self.md5_table.setRowCount(len(entries))
        for r, e in enumerate(entries):
            vals = (
                e.name,
                f"0x{e.data_offset:08X}",
                f"0x{e.compressed_size:X} ({e.compressed_size:,} B)",
                e.stored_md5_hex,
                e.computed_md5_hex,
                "通过" if e.md5_valid else "校验不匹配",
            )
            for c, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if c in (0, 1, 2, 5):
                    cell.setTextAlignment(Qt.AlignCenter)
                if c == 5:
                    cell.setForeground(QColor("#6FE3A4" if e.md5_valid else "#FF8A7A"))
                self.md5_table.setItem(r, c, cell)

        can_write_file = (
            bool(self._analysis.source_path)
            and self._analysis.source_path != "<memory>"
            and Path(self._analysis.source_path).exists()
        )
        self.repair_md5_btn.setEnabled(can_write_file)
        self._refresh_health_table()

    def _refresh_health_table(self) -> None:
        """Render the structural health report (see parser/health.py)."""
        if self._analysis is None:
            self.health_summary_lbl.setText("尚未体检。")
            self.health_table.setRowCount(0)
            return

        report = diagnose_save(self._analysis)
        self.health_summary_lbl.setText(report.summary)

        level_cn = {"warn": "需注意", "info": "提示", "ok": "通过"}
        level_color = {
            "warn": QColor("#FF8A7A"),
            "info": QColor("#D9B46E"),
            "ok": QColor("#6FE3A4"),
        }

        self.health_table.setRowCount(len(report.findings))
        for r, finding in enumerate(report.findings):
            vals = (level_cn.get(finding.level, finding.level), finding.slot_label, finding.title, finding.detail)
            for c, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if c in (0, 1):
                    cell.setTextAlignment(Qt.AlignCenter)
                if c == 0:
                    cell.setForeground(level_color.get(finding.level, QColor("#ECE6DA")))
                self.health_table.setItem(r, c, cell)
        self.health_table.resizeRowsToContents()

    def _on_repair_md5(self) -> None:
        if self._analysis is None or self._analysis.source_path == "<memory>":
            return
        target = Path(self._analysis.source_path)
        if not target.exists():
            return

        if self._pre_write_backup_cb is not None:
            self._pre_write_backup_cb(target)

        try:
            fixed_bytes, count = recalculate_all_md5(target.read_bytes())
            tmp = target.with_name(f".{target.name}.md5tmp")
            tmp.write_bytes(fixed_bytes)
            os.replace(tmp, target)
        except Exception as exc:
            QMessageBox.critical(self, "修复失败", f"重算 MD5 时发生错误：{exc}")
            return

        QMessageBox.information(
            self,
            "MD5 修复完成",
            f"已为 {count} 个 USER_DATA 分块重新计算并写入有效的 MD5 校验和。",
        )
        self.file_modified.emit(str(target))

    def _fill_local_steam_id(self) -> None:
        from sekiro_manager.core.locator import discover_sekiro_saves

        saves = discover_sekiro_saves()
        for s in saves:
            if s.steam_id.isdigit() and len(s.steam_id) >= 15:
                self.target_steam_edit.setText(s.steam_id)
                return
        if self._analysis and self._analysis.global_steam_id:
            self.target_steam_edit.setText(str(self._analysis.global_steam_id))
            return
        QMessageBox.information(
            self, "未检测到本机 SteamID", "未在 %APPDATA%\\Sekiro 中找到数字 SteamID 目录，请手动输入。"
        )

    def _on_migrate_steam_id(self) -> None:
        if self._analysis is None:
            QMessageBox.warning(self, "提示", "请先加载一个存档文件。")
            return
        raw_sid = self.target_steam_edit.text().strip()
        if not raw_sid.isdigit():
            QMessageBox.warning(self, "输入无效", "请输入纯数字的 17 位 SteamID64。")
            return

        new_sid = int(raw_sid)
        try:
            patched_bytes, report = patch_steam_id_and_fix_md5(self._analysis.raw_bytes, new_sid)
        except Exception as exc:
            QMessageBox.critical(self, "迁移失败", f"SteamID 迁移失败：{exc}")
            return

        default_dir = (
            str(Path(self._analysis.source_path).parent)
            if self._analysis.source_path != "<memory>"
            else ""
        )
        dest_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存迁移后的 S0000.sl2",
            str(Path(default_dir) / "S0000_migrated.sl2") if default_dir else "S0000_migrated.sl2",
            "Sekiro Save (*.sl2);;All Files (*)",
        )
        if not dest_path:
            return

        try:
            Path(dest_path).write_bytes(patched_bytes)
        except OSError as exc:
            QMessageBox.critical(self, "写入失败", f"保存文件失败：{exc}")
            return

        slots_str = ", ".join(str(i + 1) for i in report["patched_slots"]) or "无"
        QMessageBox.information(
            self,
            "迁移成功",
            f"已将 SteamID 迁移为 {new_sid}：\n"
            f"- 已修改槽位：{slots_str}\n"
            f"- 已重算 MD5 分块：{report['md5_updated_count']} 个\n"
            f"- 保存至：{dest_path}",
        )

    # --- Binary Hex Tab ---

    def _refresh_hex_tab(self) -> None:
        if self._analysis is None:
            self.bnd4_table.setRowCount(0)
            self.raw_table.setRowCount(0)
            self.raw_table.hide()
            self.hex_view.clear()
            return

        h = self._analysis.archive.header
        rows = [
            ("魔数 (Magic)", h.magic),
            ("字节序 (Endianness)", "Little-Endian (<)" if h.endianness == "<" else "Big-Endian (>)"),
            ("条目数量 (File Count)", str(h.file_count)),
            ("主头大小 (Header Size)", f"0x{h.header_size:X}"),
            ("版本时间戳 (Timestamp)", h.timestamp or "-"),
            ("条目头大小 (Entry Header Size)", f"0x{h.entry_header_size:X}"),
            ("数据区起始 (Data Start)", f"0x{h.data_start_offset:X}"),
            ("Unicode 文件名", "UTF-16LE" if h.unicode_flag else "Shift-JIS"),
            ("格式标志 (Format / Extended)", f"0x{h.format_flags:02X} / 0x{h.extended:02X}"),
            (
                "布局解析方式",
                "Sekiro 标准偏移回退" if self._analysis.archive.used_fallback_layout else "BND4 目录表精确解析",
            ),
        ]
        self.bnd4_table.setRowCount(len(rows))
        for r, (k, v) in enumerate(rows):
            self.bnd4_table.setItem(r, 0, QTableWidgetItem(k))
            self.bnd4_table.setItem(r, 1, QTableWidgetItem(v))

        region = self.hex_region_combo.currentData()
        slot = self._current_slot()
        data = self._analysis.raw_bytes
        if region == "bnd4":
            dump = format_hex_dump(data, 0, 0x200)
        elif region == "stats" and slot is not None:
            dump = format_hex_dump(data, slot.payload_offset + slot.anchor_shift + OFFSET_HP - 0x20, 0x160)
        elif region == "slot_steam" and slot is not None:
            dump = format_hex_dump(
                data, slot.payload_offset + slot.anchor_shift + OFFSET_STEAM_ID - 0x10, 0x120
            )
        elif region == "ud10":
            ud10 = next(
                (e for e in self._analysis.archive.entries if e.index == 10 or e.name == "USER_DATA10"),
                None,
            )
            off = ud10.data_offset if ud10 else 0
            dump = format_hex_dump(data, off, 0x180)
        else:
            dump = "(无可用偏移)"
        self.hex_view.setPlainText(dump)

        self._refresh_raw_table(region, slot)

    def _refresh_raw_table(self, region: str, slot: Optional[SlotData]) -> None:
        """Populate the raw-table view for the reverse-engineered record regions.

        These records (1002 unlock ids, 1002 progress flags, 1014 catalogue, 1016 entities)
        are decoded structurally but their *semantics* are only partly understood, so they
        are surfaced as raw key/value rows rather than as interpreted game facts.
        """
        rows: List[tuple] = []
        headers = ["序号", "键 / ID", "值", "备注"]

        if slot is None or not slot.has_record_chain:
            self.raw_table.hide()
            return

        if region == "unlock_ids":
            headers = ["序号", "解锁 ID", "十进制拆分", "备注"]
            ids = slot.unlock_ids or []
            for i, uid in enumerate(ids):
                prefix = uid // 1000
                suffix = uid % 1000
                note = "哨兵 5,000,000" if uid == 5000000 else "分类码 %d + 后缀 %d" % (prefix, suffix)
                rows.append((str(i), str(uid), "P=%d / s=%d" % (prefix, suffix), note))
        elif region == "progress":
            headers = ["序号", "进度 ID", "标志位", "备注"]
            for i, entry in enumerate(slot.progress_entries or []):
                rows.append((str(i), f"0x{entry.entry_id:08X}", f"0x{entry.flags:08X}", ""))
            flags = slot.progress_flags or {}
            if flags:
                rows.insert(
                    0,
                    (
                        "-",
                        "header flag_a",
                        f"0x{int(flags.get('flag_a', 0)):X}",
                        "记录头部状态字",
                    ),
                )
                rows.insert(
                    1,
                    (
                        "-",
                        "header flag_b",
                        f"0x{int(flags.get('flag_b', 0)):X}",
                        "记录头部状态字",
                    ),
                )
        elif region == "entities":
            headers = ["序号", "实体 ID", "f1 / f2", "备注"]
            for i, ref in enumerate(slot.entity_refs or []):
                note = ""
                if ref.f1 == 0x0A and ref.f2 == 0x10000:
                    note = "主状态 (0x0A/0x10000)"
                elif ref.f1 == 0 and ref.f2 == 0:
                    note = "无标志"
                elif ref.f2 & 0x100:
                    note = "含标志位 0x100"
                rows.append((str(i), f"0x{ref.entity_id:08X}", f"0x{ref.f1:X} / 0x{ref.f2:X}", note))
        elif region == "catalogue":
            headers = ["序号", "地图 ID", "场景 ID", "区域名"]
            for row in slot.area_catalogue_rows or []:
                rows.append(
                    (
                        str(row.index),
                        row.map_id_hex,
                        str(row.scene_id) if row.scene_id else "-",
                        row.area_name or ("已加载" if row.is_streamed else "未加载"),
                    )
                )

        if not rows:
            self.raw_table.setRowCount(0)
            self.raw_table.hide()
            return

        self.raw_table.setHorizontalHeaderLabels(headers)
        self.raw_table.setRowCount(len(rows))
        for r, vals in enumerate(rows):
            for c, txt in enumerate(vals):
                cell = QTableWidgetItem(txt)
                if c in (0, 1, 2):
                    cell.setTextAlignment(Qt.AlignCenter)
                self.raw_table.setItem(r, c, cell)
        self.raw_table.show()
