"""Diff engine comparing two Sekiro SaveFileAnalysis objects across stats and inventory."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .item_db import lookup_item
from .slot_parser import InventoryItem, SaveFileAnalysis, SlotData


@dataclass
class StatDelta:
    key: str
    label: str
    old_val: int
    new_val: int

    @property
    def delta(self) -> int:
        return self.new_val - self.old_val


@dataclass
class ItemChange:
    change_type: str  # "added" | "removed" | "changed"
    section_cn: str
    raw_id: int
    name_cn: str
    name_en: str
    old_qty: int
    new_qty: int

    @property
    def delta(self) -> int:
        return self.new_qty - self.old_qty


@dataclass
class SlotDiff:
    slot_index: int
    was_active: bool
    is_active: bool
    stat_deltas: List[StatDelta] = field(default_factory=list)
    item_changes: List[ItemChange] = field(default_factory=list)
    newly_defeated_bosses: List[str] = field(default_factory=list)
    newly_defeated_elites: List[str] = field(default_factory=list)
    # --- Record-chain derived deltas ---
    old_saved_str: str = "-"
    new_saved_str: str = "-"
    old_loadout: List[str] = field(default_factory=list)
    new_loadout: List[str] = field(default_factory=list)
    loadout_added: List[str] = field(default_factory=list)
    loadout_removed: List[str] = field(default_factory=list)
    old_position: Optional[List[float]] = None
    new_position: Optional[List[float]] = None
    newly_acquired_goods: List[str] = field(default_factory=list)
    # --- Equipment instances (Record 1003 gaitem) ---
    # Each entry is "name=value" for outfit counters that changed, or "name +1/-1" style.
    outfit_value_changes: List[str] = field(default_factory=list)
    gaitem_count_old: int = 0
    gaitem_count_new: int = 0
    # --- Streamed scene set (Record 1014) ---
    streamed_scenes_added: List[str] = field(default_factory=list)
    streamed_scenes_removed: List[str] = field(default_factory=list)
    # --- Transient entity snapshot (Record 1016) ---
    entity_ids_added: List[int] = field(default_factory=list)
    entity_ids_removed: List[int] = field(default_factory=list)

    @property
    def is_equipment_changed(self) -> bool:
        return bool(self.loadout_added or self.loadout_removed)

    @property
    def location_moved(self) -> bool:
        if not self.old_position or not self.new_position:
            return False
        return any(abs(a - b) > 1.0 for a, b in zip(self.old_position, self.new_position))

    @property
    def has_changes(self) -> bool:
        return (
            self.was_active != self.is_active
            or any(d.delta != 0 for d in self.stat_deltas)
            or bool(self.item_changes)
            or bool(self.newly_defeated_bosses)
            or bool(self.newly_defeated_elites)
            or self.is_equipment_changed
            or bool(self.newly_acquired_goods)
            or bool(self.outfit_value_changes)
            or self.gaitem_count_old != self.gaitem_count_new
            or bool(self.streamed_scenes_added)
            or bool(self.streamed_scenes_removed)
            or bool(self.entity_ids_added)
            or bool(self.entity_ids_removed)
        )


@dataclass
class SaveDiff:
    label_a: str
    label_b: str
    slot_diffs: List[SlotDiff] = field(default_factory=list)

    @property
    def total_stat_changes(self) -> int:
        return sum(1 for sd in self.slot_diffs for d in sd.stat_deltas if d.delta != 0)

    @property
    def total_item_changes(self) -> int:
        return sum(len(sd.item_changes) for sd in self.slot_diffs)


def _index_items(items: List[InventoryItem]) -> Dict[Tuple[str, int], InventoryItem]:
    indexed: Dict[Tuple[str, int], InventoryItem] = {}
    for item in items:
        key = (item.section, item.raw_id)
        if key in indexed:
            prev = indexed[key]
            indexed[key] = InventoryItem(
                section=prev.section,
                section_cn=prev.section_cn,
                offset=prev.offset,
                raw_id=prev.raw_id,
                category=prev.category,
                category_cn=prev.category_cn,
                subcategory=prev.subcategory,
                name_cn=prev.name_cn,
                name_en=prev.name_en,
                quantity=prev.quantity + item.quantity,
                is_known=prev.is_known,
            )
        else:
            indexed[key] = item
    return indexed


def _diff_slot(slot_a: SlotData | None, slot_b: SlotData | None, idx: int) -> SlotDiff:
    was_active = bool(slot_a and slot_a.is_active)
    is_active = bool(slot_b and slot_b.is_active)

    def val(s: SlotData | None, attr: str) -> int:
        return int(getattr(s, attr, 0) or 0) if (s and s.is_active) else 0

    stat_specs = [
        ("ng_plus", "周目 (NG+)"),
        ("playtime_seconds", "游玩时长 (秒)"),
        ("deaths", "死亡次数"),
        ("hp", "当前生命值 (HP)"),
        ("effective_max_hp", "最大生命值 (Max HP)"),
        ("guard", "当前躯干 (Posture)"),
        ("effective_max_guard", "最大躯干 (Max Posture)"),
        ("attack_power", "攻击力 (Attack Power)"),
        ("gourd_uses", "伤药葫芦次数"),
        ("sen", "当前佛钱 (Sen)"),
        ("total_sen", "累计佛钱 (Total Sen)"),
        ("spirit_emblems", "随身纸人"),
        ("stored_emblems", "仓库纸人"),
        ("skill_points", "可用技能点"),
        ("total_skill_points", "累计获得技能点"),
        ("current_xp", "当前技能经验"),
        ("remnant_count", "已击败 Boss 总数"),
    ]

    stat_deltas: List[StatDelta] = []
    for attr, label in stat_specs:
        old_v = val(slot_a, attr)
        new_v = val(slot_b, attr)
        stat_deltas.append(StatDelta(key=attr, label=label, old_val=old_v, new_val=new_v))

    items_a = _index_items(slot_a.items if (slot_a and slot_a.is_active) else [])
    items_b = _index_items(slot_b.items if (slot_b and slot_b.is_active) else [])

    all_keys = sorted(set(items_a.keys()) | set(items_b.keys()), key=lambda k: (k[0], k[1]))
    item_changes: List[ItemChange] = []
    for key in all_keys:
        ia = items_a.get(key)
        ib = items_b.get(key)
        if ia is None and ib is not None:
            item_changes.append(
                ItemChange(
                    change_type="added",
                    section_cn=ib.section_cn,
                    raw_id=ib.raw_id,
                    name_cn=ib.name_cn,
                    name_en=ib.name_en,
                    old_qty=0,
                    new_qty=ib.quantity,
                )
            )
        elif ia is not None and ib is None:
            item_changes.append(
                ItemChange(
                    change_type="removed",
                    section_cn=ia.section_cn,
                    raw_id=ia.raw_id,
                    name_cn=ia.name_cn,
                    name_en=ia.name_en,
                    old_qty=ia.quantity,
                    new_qty=0,
                )
            )
        elif ia is not None and ib is not None and ia.quantity != ib.quantity:
            item_changes.append(
                ItemChange(
                    change_type="changed",
                    section_cn=ib.section_cn,
                    raw_id=ib.raw_id,
                    name_cn=ib.name_cn,
                    name_en=ib.name_en,
                    old_qty=ia.quantity,
                    new_qty=ib.quantity,
                )
            )

    defeated_a = (
        {s.boss.boss_id for s in slot_a.boss_progress.defeated_list}
        if (slot_a and slot_a.is_active and slot_a.boss_progress)
        else set()
    )
    newly_defeated = (
        [
            s.boss.name_cn
            for s in slot_b.boss_progress.defeated_list
            if s.boss.boss_id not in defeated_a
        ]
        if (slot_b and slot_b.is_active and slot_b.boss_progress)
        else []
    )

    elites_a = (
        {s.elite.elite_id for s in slot_a.elite_progress.defeated_list}
        if (slot_a and slot_a.is_active and slot_a.elite_progress)
        else set()
    )
    newly_defeated_elites = (
        [
            s.elite.name_cn
            for s in slot_b.elite_progress.defeated_list
            if s.elite.elite_id not in elites_a
        ]
        if (slot_b and slot_b.is_active and slot_b.elite_progress)
        else []
    )

    # --- Record-chain derived deltas: loadout, save time, world position, acquired goods ---
    loadout_a = set(slot_a.loadout_names) if (slot_a and slot_a.is_active) else set()
    loadout_b = set(slot_b.loadout_names) if (slot_b and slot_b.is_active) else set()

    acquired_a = set(slot_a.acquired_goods_ids) if (slot_a and slot_a.is_active) else set()
    acquired_b = set(slot_b.acquired_goods_ids) if (slot_b and slot_b.is_active) else set()
    newly_acquired: List[str] = []
    if acquired_b - acquired_a:
        for pid in sorted(acquired_b - acquired_a):
            info = lookup_item(0xB0000000 | pid)
            newly_acquired.append(info.name_cn)

    # --- Record 1003: outfit counter changes and gaitem instance count ---
    active_a = bool(slot_a and slot_a.is_active)
    active_b = bool(slot_b and slot_b.is_active)

    def _outfit_map(s: SlotData | None) -> Dict[int, int]:
        if not (s and s.is_active):
            return {}
        return {
            e.param_id: e.outfit_value
            for e in (s.gaitem_entries or [])
            if e.type_mask == 0x10000000
        }

    outfits_a = _outfit_map(slot_a)
    outfits_b = _outfit_map(slot_b)
    outfit_changes: List[str] = []
    for pid in sorted(set(outfits_a) | set(outfits_b)):
        old_v = outfits_a.get(pid, 0)
        new_v = outfits_b.get(pid, 0)
        if old_v == new_v:
            continue
        info = lookup_item(0x90000000 | pid)
        name = info.name_cn if info.is_known else f"#{pid}"
        outfit_changes.append(f"{name} {old_v}→{new_v}")

    # --- Record 1014: streamed scene set ---
    def _streamed(s: SlotData | None) -> Dict[int, str]:
        if not (s and s.is_active):
            return {}
        return {
            r.map_id: (r.area_name or r.map_id_hex)
            for r in (s.area_catalogue_rows or [])
            if r.is_streamed
        }

    scenes_a = _streamed(slot_a)
    scenes_b = _streamed(slot_b)
    # The sentinel map is always present; ignore it so it does not mask real moves.
    ignore = {0x59000063}
    scenes_added = sorted(
        scenes_b[k] for k in set(scenes_b) - set(scenes_a) if k not in ignore
    )
    scenes_removed = sorted(
        scenes_a[k] for k in set(scenes_a) - set(scenes_b) if k not in ignore
    )

    # --- Record 1016: transient entity references ---
    ents_a = {r.entity_id for r in (slot_a.entity_refs or [])} if active_a else set()
    ents_b = {r.entity_id for r in (slot_b.entity_refs or [])} if active_b else set()

    def _pos(s: SlotData | None) -> Optional[List[float]]:
        if s and s.is_active and s.world_position is not None:
            return [round(s.world_position.x, 2), round(s.world_position.y, 2), round(s.world_position.z, 2)]
        return None

    return SlotDiff(
        slot_index=idx,
        was_active=was_active,
        is_active=is_active,
        stat_deltas=stat_deltas,
        item_changes=item_changes,
        newly_defeated_bosses=newly_defeated,
        newly_defeated_elites=newly_defeated_elites,
        old_saved_str=(slot_a.last_saved_str if (slot_a and slot_a.is_active) else "-"),
        new_saved_str=(slot_b.last_saved_str if (slot_b and slot_b.is_active) else "-"),
        old_loadout=sorted(loadout_a),
        new_loadout=sorted(loadout_b),
        loadout_added=sorted(loadout_b - loadout_a),
        loadout_removed=sorted(loadout_a - loadout_b),
        old_position=_pos(slot_a),
        new_position=_pos(slot_b),
        newly_acquired_goods=newly_acquired,
        outfit_value_changes=outfit_changes,
        gaitem_count_old=len(slot_a.gaitem_entries) if active_a else 0,
        gaitem_count_new=len(slot_b.gaitem_entries) if active_b else 0,
        streamed_scenes_added=scenes_added,
        streamed_scenes_removed=scenes_removed,
        entity_ids_added=sorted(ents_b - ents_a),
        entity_ids_removed=sorted(ents_a - ents_b),
    )


def compare_saves(
    save_a: SaveFileAnalysis,
    save_b: SaveFileAnalysis,
    label_a: str = "基准存档 (A)",
    label_b: str = "目标存档 (B)",
) -> SaveDiff:
    """Compare two SaveFileAnalysis instances across all 10 character slots."""
    map_a = {s.slot_index: s for s in save_a.slots}
    map_b = {s.slot_index: s for s in save_b.slots}

    slot_diffs: List[SlotDiff] = []
    for idx in range(10):
        sa = map_a.get(idx)
        sb = map_b.get(idx)
        if not ((sa and sa.is_active) or (sb and sb.is_active)):
            continue
        slot_diffs.append(_diff_slot(sa, sb, idx))

    return SaveDiff(label_a=label_a, label_b=label_b, slot_diffs=slot_diffs)
