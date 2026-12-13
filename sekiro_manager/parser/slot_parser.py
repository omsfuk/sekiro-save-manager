"""Sekiro character slot parser, USER_DATA010 profile summary parser, inventory scanner, and SteamID patcher."""

from __future__ import annotations

import hashlib
import os
import struct
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

from .bnd4 import BND4Archive, BND4Entry, parse_bnd4, recalculate_all_md5
from .boss_db import (
    BossProgressSummary,
    EliteProgressSummary,
    analyze_boss_progress,
    analyze_elite_progress,
)
from .event_flags import EventFlagTable
from .idol_db import default_idol_picture_for_area, infer_world_tod, lookup_idol
from .item_db import (
    ITEM_TYPE_ARMOR,
    ITEM_TYPE_GOOD,
    ITEM_TYPE_WEAPON,
    lookup_area_name,
    lookup_item,
)
from .records import (
    RECORD_APPEARANCE,
    RECORD_ACQUIRED_GOODS,
    RECORD_LOADOUT,
    RECORD_SLOT_HEADER,
    RECORD_WORLD_TRANSFORM,
    RecordChain,
    format_filetime,
    parse_record_chain,
    read_acquired_goods,
    read_appearance,
    read_area_catalogue_rows,
    read_area_state_count,
    read_area_state_records,
    read_area_table,
    read_entity_bounds,
    read_entity_refs,
    read_equipped_handles,
    read_gaitem_table,
    read_character_fingerprint,
    read_loadout,
    read_progress_flags,
    read_progress_table,
    read_unlock_ids,
    read_slot_header,
    read_world_transform,
)

# Relative to each USER_DATA000..009 payload (entry.data_offset + 0x10)
OFFSET_STEAM_ID = 0x33E54
OFFSET_NG_PLUS = 0x33F34
OFFSET_DEATHS = 0x33F50
OFFSET_HP = 0x3446C
OFFSET_MAX_HP_CANDIDATES = (0x34470, 0x34474)
OFFSET_GUARD = 0x34488
OFFSET_MAX_GUARD_CANDIDATES = (0x3448C, 0x34490)
OFFSET_VITALITY_TIER = 0x34498
OFFSET_ATTACK_POWER = 0x3449C
OFFSET_SEN = 0x344D0
OFFSET_TOTAL_SEN = 0x344D4
OFFSET_GOURD_USES = 0x34562
OFFSET_SPIRIT_EMBLEMS = 0x3459A
OFFSET_TOTAL_SKILL_POINTS = 0x345A8
OFFSET_TOTAL_XP = 0x345AC
OFFSET_CURRENT_XP = 0x345B4
OFFSET_SKILL_POINTS = 0x345BC

OFFSET_INVENTORY = 0x8F70C
SIZE_INVENTORY = 0x7000
OFFSET_KEY_ITEMS = 0x9670C
SIZE_KEY_ITEMS = 0x2000
OFFSET_STORAGE = 0x987A0
SIZE_STORAGE = 0x9000

# Relative to USER_DATA010 payload (entry.data_offset + 0x10)
OFFSET_GLOBAL_STEAM_ID = 0x24
OFFSET_UD10_ACTIVE_FLAGS = 0xD4
OFFSET_UD10_SUMMARY_BASE = 0x104
UD10_SUMMARY_STRIDE = 0x218

# Offsets relative to each USER_DATA010 summary entry base
UD10_OFF_SAVE_FILETIME = 0x1DC  # u64 Windows FILETIME of the per-slot last save
UD10_OFF_VITALITY = 0x1EC  # u32 vitality level (mirrors Record 1002)
UD10_OFF_ATTACK = 0x1F0  # u32 attack power (mirrors Record 1002)
UD10_OFF_EQUIPPED_WEAPONS = 0x150  # 6 x u32 with 0x80000000 type nibble
UD10_OFF_EQUIPPED_ARMOR = 0x180  # 4 x u32 with 0x90000000 type nibble
UD10_EQUIPPED_WEAPON_COUNT = 6
UD10_EQUIPPED_ARMOR_COUNT = 4

VALID_ITEM_TYPES = {ITEM_TYPE_WEAPON, ITEM_TYPE_ARMOR, ITEM_TYPE_GOOD}


@dataclass
class InventoryItem:
    section: str  # "inventory" | "key_items" | "storage"
    section_cn: str
    offset: int
    raw_id: int
    category: str
    category_cn: str
    subcategory: str
    name_cn: str
    name_en: str
    quantity: int
    is_known: bool = True


@dataclass
class ProfileSummaryEntry:
    slot_index: int
    active_flag: int
    playtime_seconds: int
    summary_total_sen: int
    map_hex: int
    area_code: int
    area_name: str
    save_filetime: int = 0
    save_time_str: str = "-"
    summary_vitality: int = 0
    summary_attack_power: int = 0
    equipped_weapons: Tuple[int, ...] = ()
    equipped_armor: Tuple[int, ...] = ()


@dataclass
class EquippedItem:
    """A resolved equipment entry from Record 1006."""

    slot_index: int
    kind: str  # "weapon" | "armor" | "quick"
    param_id: int
    raw_id: int
    name_cn: str
    name_en: str
    subcategory: str
    is_known: bool = True


@dataclass
class AcquiredGood:
    """An entry of Record 1007 (goods the slot has obtained at least once)."""

    param_id: int
    raw_id: int
    name_cn: str
    name_en: str
    subcategory: str
    is_known: bool = True


@dataclass
class WorldPosition:
    x: float
    y: float
    z: float
    rot_y: float
    quaternion_w: float

    @property
    def coord_str(self) -> str:
        return f"X {self.x:.1f} · Y {self.y:.1f} · Z {self.z:.1f}"

    @property
    def facing_degrees(self) -> float:
        """Convert the yaw in radians to a 0-360 degree heading."""
        import math

        return (math.degrees(self.rot_y) + 360.0) % 360.0


@dataclass
class AppearanceInfo:
    has_face_record: bool
    face_slot_count: int
    face_value: int
    palette: List[Tuple[int, int, int, int]] = field(default_factory=list)
    is_default_palette: bool = False

    @property
    def palette_hex(self) -> str:
        return " ".join(f"{r:02X}{g:02X}{b:02X}" for r, g, b, _a in self.palette)


@dataclass
class AreaCatalogueRow:
    """One entry of Record 1014's fixed 32-slot area catalogue.

    ``scene_id`` is bound 1:1 to ``map_id`` and is non-zero only for the area the player
    is in plus its immediate neighbours (the currently streamed scene set).
    """

    index: int
    map_id: int
    scene_id: int = 0
    area_name: str = ""

    @property
    def map_id_hex(self) -> str:
        return f"0x{self.map_id:08X}"

    @property
    def is_streamed(self) -> bool:
        """True when this area was streamed in at save time (non-zero scene id)."""
        return bool(self.scene_id)


@dataclass
class EntityStateRecord:
    """One 52-byte record from Record 1015, field-decoded.

    ``vectors_a`` / ``vectors_b`` are each three ``(x, y, z)`` int16 triples. The
    grouping is verified (77 records); what the vectors orient is unidentified.
    """

    index: int
    seq: int
    tag: int
    vectors_a: List[Tuple[int, int, int]] = field(default_factory=list)
    vectors_b: List[Tuple[int, int, int]] = field(default_factory=list)
    unique: int = 0
    counter: int = 0


@dataclass
class GaitemEntry:
    """One populated slot of Record 1003's equipment-instance (gaitem) table.

    ``instance_id`` is ``0x80800000 | seq``; ``param_id`` points into the equipment param
    space. See ``records.read_gaitem_table`` for the evidence.
    """

    index: int
    instance_id: int
    param_word: int
    type_mask: int
    param_id: int
    quantity: int
    outfit_value: int = 0

    @property
    def instance_id_hex(self) -> str:
        return f"0x{self.instance_id:08X}"


@dataclass
class ProgressEntry:
    """One 8-byte entry of the Record 1002 table at ``+0x658``.

    ``entry_id`` and ``flags`` are raw values in unfamiliar id/bitfield spaces; see
    ``records.read_progress_table`` for the evidence and the packed-flag format.
    """

    entry_id: int
    flags: int

    @property
    def entry_id_hex(self) -> str:
        return f"0x{self.entry_id:08X}"

    @property
    def flags_hex(self) -> str:
        return f"0x{self.flags:08X}"


@dataclass
class EntityRef:
    """One 12-byte entry of Record 1016 -- an entity reference.

    ``entity_id`` is a Sekiro entity id. ``f1`` / ``f2`` take only a handful of small
    values; their meaning is unidentified. See ``records.read_entity_refs``.
    """

    entity_id: int
    f1: int
    f2: int

    @property
    def entity_id_hex(self) -> str:
        return f"0x{self.entity_id:06X}"


@dataclass
class AreaStateRow:
    """One entry of Record 1013 -- the fixed 32-slot per-area table.

    ``map_id`` uses the same encoding as record 1001's trailer word 3 (``map_hex``) and
    matches a real Sekiro area. ``live_count`` is the ``u32`` living at entry ``+0x00``;
    its exact meaning is unidentified. See ``records.read_area_table`` for the evidence.
    """

    map_id: int
    live_count: int
    area_name: str = ""
    is_known_area: bool = False

    @property
    def map_id_hex(self) -> str:
        return f"0x{self.map_id:08X}"

    @property
    def area_id(self) -> int:
        """Backwards-compatible alias for ``map_id``."""
        return self.map_id


@dataclass
class SlotData:
    slot_index: int  # 0..9
    entry_name: str
    data_offset: int
    payload_offset: int
    payload_size: int
    md5_valid: bool
    is_active: bool = False
    has_residual_data: bool = False
    anchor_shift: int = 0

    steam_id: int = 0
    ng_plus: int = 0
    deaths: int = 0
    hp: int = 0
    max_hp: int = 0
    guard: int = 0
    max_guard: int = 0
    attack_power: int = 0
    sen: int = 0
    total_sen: int = 0
    gourd_uses: int = 0
    spirit_emblems: int = 0  # Carried spirit emblems (from inventory or max cap)
    max_carried_emblems: int = 0
    stored_emblems: int = 0
    skill_points: int = 0  # Unspent / available skill points (0x345BC)
    total_skill_points: int = 0
    current_xp: int = 0
    total_xp: int = 0

    playtime_seconds: int = 0
    map_hex: int = 0
    area_code: int = 0
    area_name: str = "未知区域"
    idol_spawn_id: int = 0
    idol_name: str = ""
    idol_picture_id: int = 0
    world_tod: int = 0

    vitality_level: Optional[int] = None
    prayer_necklaces: Optional[int] = None
    prayer_beads_used: Optional[int] = None
    remnant_count: int = 0
    boss_progress: Optional[BossProgressSummary] = None
    elite_progress: Optional[EliteProgressSummary] = None

    items: List[InventoryItem] = field(default_factory=list)

    # --- Extended data derived from the per-slot record chain (Record 1001..1016) ---
    record_chain: Optional[RecordChain] = None
    record_versions: Dict[int, int] = field(default_factory=dict)
    has_record_chain: bool = False
    last_saved_filetime: int = 0
    last_saved_str: str = "-"
    equipment: List[EquippedItem] = field(default_factory=list)
    acquired_goods: List[AcquiredGood] = field(default_factory=list)
    acquired_goods_ids: List[int] = field(default_factory=list)
    world_position: Optional[WorldPosition] = None
    appearance: Optional[AppearanceInfo] = None
    embedded_playtime_seconds: int = 0
    embedded_map_hex: int = 0
    area_table: List[AreaStateRow] = field(default_factory=list)
    area_state_entry_count: int = 0
    entity_refs: List[EntityRef] = field(default_factory=list)
    entity_bounds: List[float] = field(default_factory=list)
    unlock_ids: List[int] = field(default_factory=list)
    progress_entries: List[ProgressEntry] = field(default_factory=list)
    progress_flags: Dict[str, int] = field(default_factory=dict)
    character_fingerprint: Dict[str, int] = field(default_factory=dict)
    gaitem_entries: List[GaitemEntry] = field(default_factory=list)
    equipped_handles: Dict[str, List[int]] = field(default_factory=dict)
    entity_state_records: List[EntityStateRecord] = field(default_factory=list)
    area_catalogue_rows: List[AreaCatalogueRow] = field(default_factory=list)

    @property
    def entity_ref_count(self) -> int:
        return len(self.entity_refs)

    @property
    def unlock_id_count(self) -> int:
        return len(self.unlock_ids)

    @property
    def progress_entry_count(self) -> int:
        return len(self.progress_entries)

    @property
    def gaitem_entry_count(self) -> int:
        return len(self.gaitem_entries)

    @property
    def entity_state_count(self) -> int:
        return len(self.entity_state_records)

    @property
    def streamed_scene_count(self) -> int:
        return sum(1 for r in self.area_catalogue_rows if r.scene_id)

    @property
    def entity_ids(self) -> List[int]:
        return [r.entity_id for r in self.entity_refs]

    @property
    def area_table_str(self) -> str:
        """Human-readable dump of Record 1013, e.g. ``城邑 · 主城``."""
        if not self.area_table:
            return "-"
        parts = []
        for row in self.area_table:
            label = row.area_name or row.map_id_hex
            parts.append(f"{label}({row.live_count})")
        return " · ".join(parts)

    @property
    def display_slot(self) -> int:
        return self.slot_index + 1

    @property
    def equipped_weapons(self) -> List[EquippedItem]:
        return [e for e in self.equipment if e.kind == "weapon"]

    @property
    def equipped_armor(self) -> List[EquippedItem]:
        return [e for e in self.equipment if e.kind == "armor"]

    @property
    def equipped_quick_items(self) -> List[EquippedItem]:
        return [e for e in self.equipment if e.kind == "quick"]

    @property
    def loadout_names(self) -> List[str]:
        """Names of all non-placeholder equipment entries, in slot order."""
        names: List[str] = []
        for entry in self.equipment:
            if entry.param_id == 110000:  # 0x0001ADB0 = unarmed / empty placeholder
                continue
            names.append(entry.name_cn)
        return names

    @property
    def loadout_str(self) -> str:
        names = self.loadout_names
        return "、".join(names) if names else "-"

    @property
    def acquired_boss_ids(self) -> set:
        """Memory (52xx) and remnant (53xx) param ids recorded in Record 1007."""
        return {pid for pid in self.acquired_goods_ids if 5200 <= pid <= 5322}

    @property
    def playtime_from_record(self) -> Optional[int]:
        if not self.has_record_chain or RECORD_SLOT_HEADER not in (self.record_chain or {}):
            return None
        return self.embedded_playtime_seconds or None

    @property
    def ng_label(self) -> str:
        if self.ng_plus <= 0:
            return "一周目 (NG)"
        return f"第 {self.ng_plus + 1} 周目 (NG+{self.ng_plus})"

    @property
    def playtime_str(self) -> str:
        if self.playtime_seconds <= 0:
            return "00:00:00"
        h, rem = divmod(self.playtime_seconds, 3600)
        m, s = divmod(rem, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    @property
    def effective_max_hp(self) -> int:
        return self.max_hp if self.max_hp > 0 else self.hp

    @property
    def effective_max_guard(self) -> int:
        return self.max_guard if self.max_guard > 0 else self.guard


@dataclass
class SaveFileAnalysis:
    source_path: str
    file_name: str
    file_size: int
    mtime: float
    sha256: str
    archive: BND4Archive
    global_steam_id: int
    slots: List[SlotData] = field(default_factory=list)
    raw_bytes: bytes = b""

    @property
    def active_slots(self) -> List[SlotData]:
        return [s for s in self.slots if s.is_active]

    @property
    def primary_slot(self) -> Optional[SlotData]:
        active = self.active_slots
        if active:
            return active[0]
        return self.slots[0] if self.slots else None

    @property
    def all_md5_valid(self) -> bool:
        return self.archive.all_md5_valid

    @property
    def mtime_str(self) -> str:
        if self.mtime <= 0:
            return "-"
        return datetime.fromtimestamp(self.mtime).strftime("%Y-%m-%d %H:%M:%S")

    def to_summary_dict(self) -> dict:
        """Return a compact JSON-serializable summary for snapshot indexing."""
        slot = self.primary_slot
        return {
            "active_slot_count": len(self.active_slots),
            "primary_slot_index": slot.slot_index if slot else 0,
            "ng_plus": slot.ng_plus if slot else 0,
            "ng_label": slot.ng_label if slot else "-",
            "playtime_seconds": slot.playtime_seconds if slot else 0,
            "playtime_str": slot.playtime_str if slot else "00:00:00",
            "area_name": slot.area_name if slot else "未知区域",
            "idol_spawn_id": slot.idol_spawn_id if slot else 0,
            "idol_name": slot.idol_name if slot else "",
            "idol_picture_id": slot.idol_picture_id if slot else 0,
            "world_tod": slot.world_tod if slot else 0,
            "hp": slot.hp if slot else 0,
            "max_hp": slot.effective_max_hp if slot else 0,
            "vitality_level": slot.vitality_level if slot else None,
            "prayer_necklaces": slot.prayer_necklaces if slot else None,
            "attack_power": slot.attack_power if slot else 0,
            "gourd_uses": slot.gourd_uses if slot else 0,
            "deaths": slot.deaths if slot else 0,
            "sen": slot.sen if slot else 0,
            "spirit_emblems": slot.spirit_emblems if slot else 0,
            "stored_emblems": slot.stored_emblems if slot else 0,
            "skill_points": slot.skill_points if slot else 0,
            "boss_defeated": slot.boss_progress.defeated_all if (slot and slot.boss_progress) else 0,
            "boss_base_defeated": slot.boss_progress.defeated_base if (slot and slot.boss_progress) else 0,
            "boss_route_total": slot.boss_progress.reachable_base_total if (slot and slot.boss_progress) else 14,
            "boss_route_cn": slot.boss_progress.route_cn if (slot and slot.boss_progress) else "-",
            "elite_defeated": slot.elite_progress.defeated_count if (slot and slot.elite_progress) else 0,
            "elite_total": slot.elite_progress.total_count if (slot and slot.elite_progress) else 37,
            "item_count": len(slot.items) if slot else 0,
            "global_steam_id": self.global_steam_id,
            "all_md5_valid": self.all_md5_valid,
            # --- Additive keys from the per-slot record chain (Record 1001..1016) ---
            "last_saved_str": slot.last_saved_str if slot else "-",
            "last_saved_filetime": slot.last_saved_filetime if slot else 0,
            "embedded_playtime_seconds": slot.embedded_playtime_seconds if slot else 0,
            "has_record_chain": slot.has_record_chain if slot else False,
            "record_count": len(slot.record_versions) if slot else 0,
            "primary_weapon": slot.loadout_names[0] if (slot and slot.loadout_names) else "-",
            "loadout_str": slot.loadout_str if slot else "-",
            "loadout_names": slot.loadout_names if slot else [],
            "acquired_goods_count": len(slot.acquired_goods) if slot else 0,
            "world_position": (
                [round(slot.world_position.x, 2), round(slot.world_position.y, 2), round(slot.world_position.z, 2)]
                if (slot and slot.world_position)
                else None
            ),
            "world_facing_degrees": (
                round(slot.world_position.facing_degrees, 1) if (slot and slot.world_position) else None
            ),
            "record_versions": dict(slot.record_versions) if slot else {},
            # --- Additive keys from Record 1013 / 1015 ---
            "area_table_str": slot.area_table_str if slot else "-",
            "area_table_ids": [row.map_id for row in slot.area_table] if slot else [],
            "area_table_count": len(slot.area_table) if slot else 0,
            "area_state_entry_count": slot.area_state_entry_count if slot else 0,
            # --- Additive keys from Record 1016 ---
            "entity_ref_count": len(slot.entity_refs) if slot else 0,
            "entity_ids": [r.entity_id for r in slot.entity_refs] if slot else [],
            "unlock_id_count": len(slot.unlock_ids) if slot else 0,
            "progress_entry_count": len(slot.progress_entries) if slot else 0,
            "progress_flags": dict(slot.progress_flags) if slot else {},
            "character_fingerprint": dict(slot.character_fingerprint) if slot else {},
            "gaitem_entry_count": len(slot.gaitem_entries) if slot else 0,
            "equipped_handles": dict(slot.equipped_handles) if slot else {},
            "streamed_scene_count": slot.streamed_scene_count if slot else 0,
            "entity_state_count": len(slot.entity_state_records) if slot else 0,
        }


def _safe_u8(buf: bytes, offset: int) -> int:
    if 0 <= offset < len(buf):
        return buf[offset]
    return 0


def _safe_u16(buf: bytes, offset: int) -> int:
    if 0 <= offset and offset + 2 <= len(buf):
        return struct.unpack_from("<H", buf, offset)[0]
    return 0


def _safe_u32(buf: bytes, offset: int) -> int:
    if 0 <= offset and offset + 4 <= len(buf):
        return struct.unpack_from("<I", buf, offset)[0]
    return 0


def _safe_u64(buf: bytes, offset: int) -> int:
    if 0 <= offset and offset + 8 <= len(buf):
        return struct.unpack_from("<Q", buf, offset)[0]
    return 0


def _looks_like_steam_id64(val: int) -> bool:
    return 76561197960265728 <= val <= 76561202255233023


def _derive_vitality(
    vitality_tier: int,
    max_hp: int,
) -> Tuple[Optional[int], Optional[int], Optional[int]]:
    """Derive (vitality_level, prayer_necklaces, prayer_beads_used).

    In real Sekiro saves, 0x34498 holds `1 + necklaces` (1..11 => Vitality 10..20).
    Cross-check with Max HP formula (320 + necklaces * 80).
    """
    if 1 <= vitality_tier <= 11:
        necklaces = vitality_tier - 1
        expected_hp = 320 + necklaces * 80
        if max_hp == 0 or abs(max_hp - expected_hp) <= 8:
            return 10 + necklaces, necklaces, necklaces * 4
    if 320 <= max_hp <= 1120:
        necklaces = round((max_hp - 320) / 80)
        if 0 <= necklaces <= 10 and abs(max_hp - (320 + necklaces * 80)) <= 4:
            return 10 + necklaces, necklaces, necklaces * 4
    return None, None, None


def _scan_item_section(
    payload: bytes,
    base_offset: int,
    size: int,
    section_key: str,
    section_cn: str,
    payload_file_offset: int,
) -> List[InventoryItem]:
    """Parse Sekiro's 16-byte (gaitem_handle, param_word, quantity, sort_key) records."""
    if base_offset < 0 or base_offset >= len(payload):
        return []
    end = min(len(payload), base_offset + size)
    region = payload[base_offset:end]
    if len(region) < 12:
        return []

    # Primary: real Sekiro 16-byte (handle, param_word, qty, sort_key)
    native_items: List[InventoryItem] = []
    limit16 = len(region) - 15
    for pos in range(0, limit16, 16):
        handle, param_word, qty, sort_key = struct.unpack_from("<IIII", region, pos)
        if handle == 0 or param_word == 0xFFFFFFFF or qty == 0:
            continue
        type_mask = handle & 0xF0000000
        if type_mask not in VALID_ITEM_TYPES:
            continue
        param_id = param_word & 0x0FFFFFFF
        if param_id == 0 or not (1 <= qty <= 9999):
            continue
        # Skip default unarmed filler slots
        if (
            type_mask == ITEM_TYPE_WEAPON
            and param_id == 110000
            and (sort_key & 0xFFFFF000) == 0xFFFFF000
        ):
            continue

        raw_id = type_mask | param_id
        info = lookup_item(raw_id)
        native_items.append(
            InventoryItem(
                section=section_key,
                section_cn=section_cn,
                offset=payload_file_offset + base_offset + pos,
                raw_id=raw_id,
                category=info.category,
                category_cn=info.category_cn,
                subcategory=info.subcategory,
                name_cn=info.name_cn,
                name_en=info.name_en,
                quantity=qty,
                is_known=info.is_known,
            )
        )
        if len(native_items) >= 600:
            break

    if native_items:
        return native_items

    # Fallback: synthetic 16-byte (item_id, handle, qty, pad) or 12-byte (item_id, qty, pad)
    fallback: List[InventoryItem] = []
    for pos in range(0, limit16, 16):
        raw_id, _handle, qty, _pad = struct.unpack_from("<IIII", region, pos)
        if (raw_id & 0xF0000000) in VALID_ITEM_TYPES and 1 <= qty <= 9999:
            info = lookup_item(raw_id)
            fallback.append(
                InventoryItem(
                    section=section_key,
                    section_cn=section_cn,
                    offset=payload_file_offset + base_offset + pos,
                    raw_id=raw_id,
                    category=info.category,
                    category_cn=info.category_cn,
                    subcategory=info.subcategory,
                    name_cn=info.name_cn,
                    name_en=info.name_en,
                    quantity=qty,
                    is_known=info.is_known,
                )
            )
    return fallback


def _resolve_equipment(chain: RecordChain) -> List[EquippedItem]:
    """Resolve Record 1006 slot entries into bilingual equipment metadata."""
    raw_entries = read_loadout(chain)
    if not raw_entries:
        return []

    type_mask_by_kind = {
        "weapon": ITEM_TYPE_WEAPON,
        "armor": ITEM_TYPE_ARMOR,
        "quick": ITEM_TYPE_GOOD,
    }
    resolved: List[EquippedItem] = []
    for entry in raw_entries:
        if entry.empty:
            continue
        raw_id = type_mask_by_kind[entry.kind] | entry.param_id
        info = lookup_item(raw_id)
        resolved.append(
            EquippedItem(
                slot_index=entry.slot_index,
                kind=entry.kind,
                param_id=entry.param_id,
                raw_id=raw_id,
                name_cn=info.name_cn,
                name_en=info.name_en,
                subcategory=info.subcategory,
                is_known=info.is_known,
            )
        )
    return resolved


def _resolve_acquired_goods(chain: RecordChain) -> Tuple[List[AcquiredGood], List[int]]:
    """Resolve Record 1007 into bilingual metadata plus the raw param id list."""
    param_ids = read_acquired_goods(chain)
    if not param_ids:
        return [], []
    resolved: List[AcquiredGood] = []
    for param_id in param_ids:
        raw_id = ITEM_TYPE_GOOD | param_id
        info = lookup_item(raw_id)
        resolved.append(
            AcquiredGood(
                param_id=param_id,
                raw_id=raw_id,
                name_cn=info.name_cn,
                name_en=info.name_en,
                subcategory=info.subcategory,
                is_known=info.is_known,
            )
        )
    return resolved, param_ids


def _build_world_position(chain: RecordChain) -> Optional[WorldPosition]:
    data = read_world_transform(chain)
    if not data:
        return None
    # Reject obviously non-positional values (heap leftovers / sentinels).
    if data["quat_w"] < -1.5 or data["quat_w"] > 1.5:
        return None
    return WorldPosition(
        x=float(data["x"]),
        y=float(data["y"]),
        z=float(data["z"]),
        rot_y=float(data["rot_y"]),
        quaternion_w=float(data["quat_w"]),
    )


def _build_appearance(chain: RecordChain) -> Optional[AppearanceInfo]:
    data = read_appearance(chain)
    if not data:
        return None
    return AppearanceInfo(
        has_face_record=bool(data["has_face_magic"]),
        face_slot_count=int(data["face_slot_count"]),
        face_value=int(data["face_value"]),
        palette=list(data["palette"]),  # type: ignore[arg-type]
        is_default_palette=bool(data["is_default_palette"]),
    )


def _build_area_table(chain: RecordChain) -> List[AreaStateRow]:
    """Resolve Record 1013 map ids to area names (best effort)."""
    raw = read_area_table(chain)
    if not raw:
        return []
    rows: List[AreaStateRow] = []
    for item in raw:
        map_id = int(item["map_id"])
        name = lookup_area_name(0, map_id)
        rows.append(
            AreaStateRow(
                map_id=map_id,
                live_count=int(item["live_count"]),
                area_name=name or "",
                is_known_area=bool(name),
            )
        )
    return rows


def _build_entity_refs(chain: RecordChain) -> List[EntityRef]:
    """Record 1016 -- entity reference table."""
    raw = read_entity_refs(chain)
    if not raw:
        return []
    return [
        EntityRef(entity_id=int(r["entity_id"]), f1=int(r["f1"]), f2=int(r["f2"]))
        for r in raw
    ]


def _build_area_catalogue_rows(chain: RecordChain) -> List[AreaCatalogueRow]:
    """Record 1014 -- the area catalogue with scene ids."""
    raw = read_area_catalogue_rows(chain)
    if not raw:
        return []
    return [
        AreaCatalogueRow(
            index=int(r["index"]),
            map_id=int(r["map_id"]),
            scene_id=int(r.get("scene_id", 0)),
            area_name=lookup_area_name(0, int(r["map_id"])) or "",
        )
        for r in raw
    ]


def _build_entity_state_records(chain: RecordChain) -> List[EntityStateRecord]:
    """Record 1015 -- the field-decoded 52-byte entity records."""
    raw = read_area_state_records(chain)
    if not raw:
        return []
    return [
        EntityStateRecord(
            index=int(r["index"]),
            seq=int(r["seq"]),
            tag=int(r["tag"]),
            vectors_a=[tuple(v) for v in r["vectors_a"]],
            vectors_b=[tuple(v) for v in r["vectors_b"]],
            unique=int(r["unique"]),
            counter=int(r["counter"]),
        )
        for r in raw
    ]


def _build_gaitem_entries(chain: RecordChain) -> List[GaitemEntry]:
    """Record 1003 -- the populated equipment-instance (gaitem) slots."""
    raw = read_gaitem_table(chain)
    if not raw:
        return []
    return [
        GaitemEntry(
            index=int(r["index"]),
            instance_id=int(r["instance_id"]),
            param_word=int(r["param_word"]),
            type_mask=int(r["type_mask"]),
            param_id=int(r["param_id"]),
            quantity=int(r["quantity"]),
            outfit_value=int(r.get("outfit_value", 0)),
        )
        for r in raw
    ]


def _build_progress_entries(chain: RecordChain) -> List[ProgressEntry]:
    """Record 1002 -- the 8-byte-entry table at ``+0x658``."""
    raw = read_progress_table(chain)
    if not raw:
        return []
    return [
        ProgressEntry(entry_id=int(r["id"]), flags=int(r["flags"])) for r in raw
    ]


def _detect_anchor_shift(payload: bytes, global_steam_id: int) -> int:
    candidates = (0, -0x10, 0x310)
    if _looks_like_steam_id64(global_steam_id):
        for shift in candidates:
            if _safe_u64(payload, OFFSET_STEAM_ID + shift) == global_steam_id:
                return shift
    for shift in candidates:
        sid = _safe_u64(payload, OFFSET_STEAM_ID + shift)
        if _looks_like_steam_id64(sid):
            return shift
    return 0


def _parse_ud10_profiles(
    data: bytes, ud10_entry: Optional[BND4Entry]
) -> Tuple[int, bool, Dict[int, ProfileSummaryEntry]]:
    if ud10_entry is None or ud10_entry.payload_size < OFFSET_GLOBAL_STEAM_ID + 8:
        return 0, False, {}

    ud10 = data[ud10_entry.payload_offset : ud10_entry.payload_offset + ud10_entry.payload_size]
    global_steam_id = _safe_u64(ud10, OFFSET_GLOBAL_STEAM_ID)

    flags = list(ud10[OFFSET_UD10_ACTIVE_FLAGS : OFFSET_UD10_ACTIVE_FLAGS + 10])
    profiles: Dict[int, ProfileSummaryEntry] = {}
    has_summary_table = False

    if len(ud10) >= OFFSET_UD10_SUMMARY_BASE + 10 * UD10_SUMMARY_STRIDE:
        for i in range(10):
            base = OFFSET_UD10_SUMMARY_BASE + i * UD10_SUMMARY_STRIDE
            u0, playtime_sec, tot_sen, map_hex, area_code = struct.unpack_from("<5I", ud10, base)
            flag_val = flags[i] if i < len(flags) else 0
            if flag_val or playtime_sec or area_code:
                has_summary_table = True
            save_ft = _safe_u64(ud10, base + UD10_OFF_SAVE_FILETIME)
            summary_vit = _safe_u32(ud10, base + UD10_OFF_VITALITY)
            summary_atk = _safe_u32(ud10, base + UD10_OFF_ATTACK)
            weapons = tuple(
                _safe_u32(ud10, base + UD10_OFF_EQUIPPED_WEAPONS + k * 4)
                for k in range(UD10_EQUIPPED_WEAPON_COUNT)
            )
            armor = tuple(
                _safe_u32(ud10, base + UD10_OFF_EQUIPPED_ARMOR + k * 4)
                for k in range(UD10_EQUIPPED_ARMOR_COUNT)
            )
            profiles[i] = ProfileSummaryEntry(
                slot_index=i,
                active_flag=flag_val,
                playtime_seconds=playtime_sec,
                summary_total_sen=tot_sen,
                map_hex=map_hex,
                area_code=area_code,
                area_name=lookup_area_name(area_code, map_hex),
                save_filetime=save_ft,
                save_time_str=format_filetime(save_ft),
                summary_vitality=summary_vit,
                summary_attack_power=summary_atk,
                equipped_weapons=weapons,
                equipped_armor=armor,
            )

    return global_steam_id, has_summary_table, profiles


def _parse_single_slot(
    data: bytes,
    entry: BND4Entry,
    slot_idx: int,
    global_steam_id: int,
    has_profile_table: bool,
    profile: Optional[ProfileSummaryEntry],
) -> SlotData:
    payload_off = entry.payload_offset
    payload_size = entry.payload_size
    payload = data[payload_off : payload_off + payload_size]

    shift = _detect_anchor_shift(payload, global_steam_id)

    chain = parse_record_chain(payload)
    has_chain = RECORD_SLOT_HEADER in chain
    embedded_header = read_slot_header(chain) if has_chain else None

    steam_id = _safe_u64(payload, OFFSET_STEAM_ID + shift)
    ng_plus = _safe_u8(payload, OFFSET_NG_PLUS + shift)
    deaths = _safe_u32(payload, OFFSET_DEATHS + shift)
    hp = _safe_u32(payload, OFFSET_HP + shift)

    if embedded_header is not None:
        if _looks_like_steam_id64(embedded_header.steam_id):
            steam_id = embedded_header.steam_id
        if embedded_header.deaths:
            deaths = embedded_header.deaths
        if embedded_header.ng_plus:
            ng_plus = embedded_header.ng_plus

    max_hp = 0
    for cand in OFFSET_MAX_HP_CANDIDATES:
        val = _safe_u32(payload, cand + shift)
        if 100 <= val <= 5000 and val >= hp:
            max_hp = val
            break
    if max_hp == 0 and 1 <= hp <= 5000:
        max_hp = hp

    guard = _safe_u32(payload, OFFSET_GUARD + shift)
    max_guard = 0
    for cand in OFFSET_MAX_GUARD_CANDIDATES:
        val = _safe_u32(payload, cand + shift)
        if 50 <= val <= 5000 and val >= guard:
            max_guard = val
            break
    if max_guard == 0 and 1 <= guard <= 5000:
        max_guard = guard

    vitality_tier = _safe_u32(payload, OFFSET_VITALITY_TIER + shift)
    attack_power = _safe_u8(payload, OFFSET_ATTACK_POWER + shift)
    sen = _safe_u32(payload, OFFSET_SEN + shift)
    total_sen = _safe_u32(payload, OFFSET_TOTAL_SEN + shift)
    gourd_uses = _safe_u8(payload, OFFSET_GOURD_USES + shift)

    max_emblems_u16 = _safe_u16(payload, OFFSET_SPIRIT_EMBLEMS + shift)
    max_emblems_u8 = _safe_u8(payload, OFFSET_SPIRIT_EMBLEMS + shift)
    max_carried_emblems = max_emblems_u16 if max_emblems_u16 <= 99 else max_emblems_u8

    total_skill_points = _safe_u32(payload, OFFSET_TOTAL_SKILL_POINTS + shift)
    total_xp = _safe_u32(payload, OFFSET_TOTAL_XP + shift)
    current_xp = _safe_u32(payload, OFFSET_CURRENT_XP + shift)
    skill_points = _safe_u32(payload, OFFSET_SKILL_POINTS + shift)

    vitality_lv, necklaces, beads_used = _derive_vitality(vitality_tier, max_hp if max_hp > 0 else hp)

    items: List[InventoryItem] = []
    inv_items = _scan_item_section(
        payload, OFFSET_INVENTORY + shift, SIZE_INVENTORY, "inventory", "常规背包", payload_off
    )
    key_items = _scan_item_section(
        payload, OFFSET_KEY_ITEMS + shift, SIZE_KEY_ITEMS, "key_items", "贵重物品", payload_off
    )
    storage_items = _scan_item_section(
        payload, OFFSET_STORAGE + shift, SIZE_STORAGE, "storage", "仓库储存", payload_off
    )
    items.extend(inv_items)
    items.extend(key_items)
    items.extend(storage_items)

    # Extract carried & stored Spirit Emblems (Param ID 1000 under 0xB0000000)
    carried_emblem_item = next(
        (it for it in inv_items if it.category == "good" and (it.raw_id & 0x0FFFFFFF) == 1000),
        None,
    )
    stored_emblem_item = next(
        (it for it in storage_items if it.category == "good" and (it.raw_id & 0x0FFFFFFF) == 1000),
        None,
    )
    carried_emblems = (
        carried_emblem_item.quantity if carried_emblem_item is not None else max_carried_emblems
    )
    stored_emblems = stored_emblem_item.quantity if stored_emblem_item is not None else 0

    event_flags = EventFlagTable(payload)
    acquired_goods, acquired_ids = _resolve_acquired_goods(chain) if has_chain else ([], [])
    boss_progress = analyze_boss_progress(items, acquired_ids=acquired_ids)
    elite_progress = analyze_elite_progress(items, event_flags=event_flags)
    remnant_count = boss_progress.defeated_all

    has_payload_data = any(
        [
            _looks_like_steam_id64(steam_id),
            hp > 0,
            attack_power > 0,
            sen > 0,
            len(items) > 0,
        ]
    )

    if has_profile_table and profile is not None:
        is_active = bool(profile.active_flag)
        has_residual_data = (not is_active) and has_payload_data
        playtime_seconds = profile.playtime_seconds
        map_hex = profile.map_hex
        area_code = profile.area_code
        area_name = profile.area_name
        if total_sen == 0 and profile.summary_total_sen > 0:
            total_sen = profile.summary_total_sen
    else:
        is_active = has_payload_data
        has_residual_data = False
        playtime_seconds = 0
        map_hex = 0
        area_code = 0
        area_name = "未知区域"

    # Prefer the USER_DATA010 summary values, but fall back to the slot's own Record 1001
    # copy when the global table is missing (e.g. hand-built or truncated saves).
    embedded_playtime = embedded_header.playtime_seconds if embedded_header else 0
    embedded_map_hex = embedded_header.map_hex if embedded_header else 0
    if playtime_seconds == 0 and embedded_playtime > 0:
        playtime_seconds = embedded_playtime
    if (map_hex == 0 or map_hex == 0xFFFFFFFF) and embedded_map_hex:
        map_hex = embedded_map_hex
        area_name = lookup_area_name(area_code, map_hex)

    idol_spawn_id = 0
    idol_name = ""
    idol_picture_id = 0
    if embedded_header is not None:
        matched_idol = lookup_idol(embedded_header.bonfire_spawn_id) or lookup_idol(
            embedded_header.last_bonfire_spawn_id
        )
        if matched_idol is not None:
            idol_spawn_id = matched_idol.spawn_id
            idol_name = matched_idol.name_cn
            idol_picture_id = matched_idol.picture_id
    if not idol_picture_id and area_name and area_name != "未知区域":
        idol_picture_id = default_idol_picture_for_area(area_name)
    world_tod = infer_world_tod(items, acquired_ids, idol_spawn_id)

    last_saved_filetime = profile.save_filetime if profile is not None else 0
    last_saved_str = profile.save_time_str if profile is not None else "-"

    equipment = _resolve_equipment(chain) if has_chain else []
    world_position = _build_world_position(chain) if has_chain else None
    appearance = _build_appearance(chain) if has_chain else None
    area_table = _build_area_table(chain) if has_chain else []
    area_state_count = (read_area_state_count(chain) or 0) if has_chain else 0
    entity_refs = _build_entity_refs(chain) if has_chain else []
    entity_bounds = (read_entity_bounds(chain) or []) if has_chain else []
    unlock_ids = (read_unlock_ids(chain) or []) if has_chain else []
    progress_entries = _build_progress_entries(chain) if has_chain else []
    progress_flags = (read_progress_flags(chain) or {}) if has_chain else {}
    character_fingerprint = (read_character_fingerprint(chain) or {}) if has_chain else {}
    gaitem_entries = _build_gaitem_entries(chain) if has_chain else []
    equipped_handles = (read_equipped_handles(chain) or {}) if has_chain else {}
    entity_state_records = _build_entity_state_records(chain) if has_chain else []
    area_catalogue_rows = _build_area_catalogue_rows(chain) if has_chain else []

    return SlotData(
        slot_index=slot_idx,
        entry_name=entry.name,
        data_offset=entry.data_offset,
        payload_offset=payload_off,
        payload_size=payload_size,
        md5_valid=entry.md5_valid,
        is_active=is_active,
        has_residual_data=has_residual_data,
        anchor_shift=shift,
        steam_id=steam_id,
        ng_plus=ng_plus,
        deaths=deaths,
        hp=hp,
        max_hp=max_hp,
        guard=guard,
        max_guard=max_guard,
        attack_power=attack_power,
        sen=sen,
        total_sen=total_sen,
        gourd_uses=gourd_uses,
        spirit_emblems=carried_emblems,
        max_carried_emblems=max_carried_emblems,
        stored_emblems=stored_emblems,
        skill_points=skill_points,
        total_skill_points=total_skill_points,
        current_xp=current_xp,
        total_xp=total_xp,
        playtime_seconds=playtime_seconds,
        map_hex=map_hex,
        area_code=area_code,
        area_name=area_name,
        idol_spawn_id=idol_spawn_id,
        idol_name=idol_name,
        idol_picture_id=idol_picture_id,
        world_tod=world_tod,
        vitality_level=vitality_lv,
        prayer_necklaces=necklaces,
        prayer_beads_used=beads_used,
        remnant_count=remnant_count,
        boss_progress=boss_progress,
        elite_progress=elite_progress,
        items=items,
        record_chain=chain,
        record_versions=chain.versions,
        has_record_chain=has_chain,
        last_saved_filetime=last_saved_filetime,
        last_saved_str=last_saved_str,
        equipment=equipment,
        acquired_goods=acquired_goods,
        acquired_goods_ids=acquired_ids,
        world_position=world_position,
        appearance=appearance,
        embedded_playtime_seconds=embedded_playtime,
        embedded_map_hex=embedded_map_hex,
        area_table=area_table,
        area_state_entry_count=area_state_count,
        entity_refs=entity_refs,
        entity_bounds=entity_bounds,
        unlock_ids=unlock_ids,
        progress_entries=progress_entries,
        progress_flags=progress_flags,
        character_fingerprint=character_fingerprint,
        gaitem_entries=gaitem_entries,
        equipped_handles=equipped_handles,
        entity_state_records=entity_state_records,
        area_catalogue_rows=area_catalogue_rows,
    )


def _match_entry(entries: List[BND4Entry], idx: int) -> Optional[BND4Entry]:
    names = {f"USER_DATA{idx:02d}", f"USER_DATA{idx:03d}"}
    return next((e for e in entries if e.index == idx or e.name.upper() in names), None)


def parse_save_file(path_or_bytes: Union[str, Path, bytes]) -> SaveFileAnalysis:
    """Parse a Sekiro S0000.sl2 file from path or raw bytes into a SaveFileAnalysis."""
    if isinstance(path_or_bytes, (bytes, bytearray)):
        data = bytes(path_or_bytes)
        source_path = "<memory>"
        file_name = "S0000.sl2"
        mtime = 0.0
    else:
        p = Path(path_or_bytes)
        data = p.read_bytes()
        source_path = str(p)
        file_name = p.name
        try:
            mtime = os.path.getmtime(p)
        except OSError:
            mtime = 0.0

    sha256 = hashlib.sha256(data).hexdigest()
    archive = parse_bnd4(data)

    ud10_entry = _match_entry(archive.entries, 10)
    global_steam_id, has_profile_table, profiles = _parse_ud10_profiles(data, ud10_entry)

    slots: List[SlotData] = []
    for idx in range(10):
        entry = _match_entry(archive.entries, idx)
        if entry is None:
            continue
        slots.append(
            _parse_single_slot(
                data,
                entry,
                idx,
                global_steam_id,
                has_profile_table,
                profiles.get(idx),
            )
        )

    return SaveFileAnalysis(
        source_path=source_path,
        file_name=file_name,
        file_size=len(data),
        mtime=mtime,
        sha256=sha256,
        archive=archive,
        global_steam_id=global_steam_id,
        slots=slots,
        raw_bytes=data,
    )


def patch_steam_id_and_fix_md5(data: bytes, new_steam_id: int) -> Tuple[bytes, dict]:
    """Patch USER_DATA010 and all active/populated character slots to new_steam_id and recalculate MD5s."""
    if not (0 < new_steam_id < 2**64):
        raise ValueError("SteamID64 必须是有效的 64 位正整数。")

    analysis = parse_save_file(data)
    buf = bytearray(data)
    packed_id = struct.pack("<Q", new_steam_id)

    patched_global = False
    ud10 = _match_entry(analysis.archive.entries, 10)
    if ud10 is not None and ud10.payload_offset + OFFSET_GLOBAL_STEAM_ID + 8 <= len(buf):
        off = ud10.payload_offset + OFFSET_GLOBAL_STEAM_ID
        buf[off : off + 8] = packed_id
        patched_global = True

    patched_slots: List[int] = []
    for slot in analysis.slots:
        if not (slot.is_active or slot.has_residual_data):
            continue
        off = slot.payload_offset + slot.anchor_shift + OFFSET_STEAM_ID
        if off + 8 <= len(buf):
            buf[off : off + 8] = packed_id
            patched_slots.append(slot.slot_index)

    fixed_bytes, md5_updated = recalculate_all_md5(bytes(buf))
    report = {
        "old_global_steam_id": analysis.global_steam_id,
        "new_steam_id": new_steam_id,
        "patched_global": patched_global,
        "patched_slots": patched_slots,
        "md5_updated_count": md5_updated,
    }
    return fixed_bytes, report


def format_hex_dump(data: bytes, base_offset: int, length: int = 256) -> str:
    """Format a slice of raw bytes as a readable hex + ASCII table."""
    if base_offset < 0 or base_offset >= len(data):
        return "(偏移超出文件范围)"
    end = min(len(data), base_offset + length)
    lines: List[str] = []
    for row_off in range(base_offset, end, 16):
        chunk = data[row_off : min(end, row_off + 16)]
        hex_part = " ".join(f"{b:02X}" for b in chunk)
        ascii_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{row_off:08X}  {hex_part:<47}  |{ascii_part}|")
    return "\n".join(lines)
