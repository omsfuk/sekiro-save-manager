"""Generate structurally faithful Sekiro BND4 S0000.sl2 sample files matching real game saves."""

from __future__ import annotations

import hashlib
import struct
from typing import List, Tuple

from .bnd4 import (
    SEKIRO_FIRST_SLOT_OFFSET,
    SEKIRO_SLOT_COUNT,
    SEKIRO_SLOT_STRIDE,
    SEKIRO_USER_DATA10_OFFSET,
)
from .boss_db import ELITE_CATALOG
from .event_flags import init_event_flag_header, set_event_flag
from .item_db import ITEM_TYPE_ARMOR, ITEM_TYPE_GOOD, ITEM_TYPE_WEAPON
from .records import (
    R1006_ARMOR,
    R1006_QUICK_ITEMS,
    R1006_WEAPONS,
    R1007_COUNT,
    R1007_ENTRIES,
    R1007_ENTRY_SIZE,
    R1009_MAGIC,
    R1009_PALETTE,
    R1009_PALETTE_COUNT,
    R1009_PALETTE_RGBA,
    R1012_POSITION,
    R1012_QUAT_W,
    R1012_ROT_Y,
    R1013_ENTRIES_BASE,
    R1013_ENTRY_COUNT,
    R1013_ENTRY_SIZE,
    R1014_ENTRIES_BASE,
    R1014_ENTRY_COUNT,
    R1014_ENTRY_MAP_ID,
    R1014_ENTRY_SCENE_ID,
    R1014_ENTRY_SIZE,
    R1015_LIVE_COUNT,
    R1015_RECORDS,
    R1015_RECORD_SIZE,
    R1016_COUNT,
    R1016_ENTRIES,
    R1016_ENTRY_SIZE,
    R1003_EQUIP_HANDLES,
    R1003_GAITEM,
    R1003_GAITEM_OUTFIT_VALUE,
    R1003_GAITEM_ID,
    R1003_GAITEM_ID_PREFIX,
    R1003_GAITEM_PARAM,
    R1003_GAITEM_QTY,
    R1003_GAITEM_STRIDE,
    R1011_FINGERPRINT,
    R1011_ROWS,
    R1011_ROW_UNIT,
    R1011_ROW_A,
    R1011_ROW_B,
    R1016_TAIL_SIZE,
    R1002_ENTRY_SIZE,
    R1002_ID_COUNT,
    R1002_ID_LIST,
    R1002_TABLE,
    RECORD_ACQUIRED_GOODS,
    RECORD_APPEARANCE,
    RECORD_EVENT_FLAGS,
    RECORD_INVENTORY_BLOCK,
    RECORD_LOADOUT,
    RECORD_PROGRESS_FLAGS,
    RECORD_SLOT_HEADER,
    RECORD_STATS,
    RECORD_TERMINATOR,
    RECORD_UNKNOWN_1005,
    RECORD_UNKNOWN_1008,
    RECORD_UNKNOWN_1010,
    RECORD_UNKNOWN_1011,
    RECORD_UNKNOWN_1013,
    RECORD_UNKNOWN_1014,
    RECORD_UNKNOWN_1015,
    RECORD_UNKNOWN_1016,
    RECORD_WORLD_TRANSFORM,
    RECORD_HEADER_SIZE,
    RECORD_TRAILER_SIZE,
)
from .slot_parser import (
    OFFSET_ATTACK_POWER,
    OFFSET_CURRENT_XP,
    OFFSET_DEATHS,
    OFFSET_GLOBAL_STEAM_ID,
    OFFSET_GOURD_USES,
    OFFSET_GUARD,
    OFFSET_HP,
    OFFSET_INVENTORY,
    OFFSET_KEY_ITEMS,
    OFFSET_NG_PLUS,
    OFFSET_SEN,
    OFFSET_SKILL_POINTS,
    OFFSET_SPIRIT_EMBLEMS,
    OFFSET_STEAM_ID,
    OFFSET_STORAGE,
    OFFSET_TOTAL_SEN,
    OFFSET_TOTAL_SKILL_POINTS,
    OFFSET_TOTAL_XP,
    OFFSET_UD10_ACTIVE_FLAGS,
    OFFSET_UD10_SUMMARY_BASE,
    OFFSET_VITALITY_TIER,
    UD10_SUMMARY_STRIDE,
)

USER_DATA10_BLOCK_SIZE = 0x60010
USER_DATA11_OFFSET = SEKIRO_USER_DATA10_OFFSET + USER_DATA10_BLOCK_SIZE  # 0xA603B0
USER_DATA11_BLOCK_SIZE = 0x100020
TOTAL_SAMPLE_SIZE = USER_DATA11_OFFSET + USER_DATA11_BLOCK_SIZE  # 0xB603D0 (11,928,528 bytes)

#: Canonical PC v1.06 slot record chain: ``(record_id, version, payload_size)``.
#: Payload sizes match a real save byte-for-byte, so the legacy absolute offsets in
#: ``slot_parser`` (e.g. ``OFFSET_STEAM_ID = 0x33E54``) land on the same bytes as in-game.
SAMPLE_RECORD_CHAIN = (
    (RECORD_EVENT_FLAGS, 101, 0x33E10),  # 1000 event flags
    (RECORD_SLOT_HEADER, 102, 0x138),  # 1001 profile header
    (RECORD_STATS, 106, 0x1648),  # 1002 stats
    (RECORD_INVENTORY_BLOCK, 101, 0x6C18C),  # 1003 inventory block
    (RECORD_PROGRESS_FLAGS, 100, 0x1C),  # 1004
    (RECORD_UNKNOWN_1005, 100, 0x74),  # 1005
    (RECORD_LOADOUT, 100, 0xA4),  # 1006 loadout
    (RECORD_ACQUIRED_GOODS, 100, 0x4004),  # 1007 acquired goods
    (RECORD_UNKNOWN_1008, 100, 0x20),  # 1008
    (RECORD_APPEARANCE, 100, 0xF4),  # 1009 appearance
    (RECORD_UNKNOWN_1010, 100, 0xA4),  # 1010
    (RECORD_UNKNOWN_1011, 100, 0xBFC),  # 1011
    (RECORD_WORLD_TRANSFORM, 102, 0x50),  # 1012 world transform
    (RECORD_UNKNOWN_1013, 102, 0x4104),  # 1013
    (RECORD_UNKNOWN_1014, 102, 0x10104),  # 1014
    (RECORD_UNKNOWN_1015, 100, 0x1A004),  # 1015
    (RECORD_UNKNOWN_1016, 106, 0x13A18),  # 1016
    (RECORD_TERMINATOR, 102, 0x0),  # 1018 terminator
)

#: ``record_id -> (payload_offset, payload_size)`` for a canonical slot payload.
SAMPLE_RECORD_LAYOUT = {}
_cursor = 0
for _rid, _ver, _size in SAMPLE_RECORD_CHAIN:
    SAMPLE_RECORD_LAYOUT[_rid] = (_cursor + RECORD_HEADER_SIZE, _size)
    _cursor += RECORD_HEADER_SIZE + _size + RECORD_TRAILER_SIZE
SAMPLE_CHAIN_END = _cursor  # 0xE84E4


def _write_record_chain(
    buf: bytearray,
    payload_off: int,
    playtime_sec: int = 0,
    map_hex: int = 0,
    acquired_goods: Tuple[int, ...] = (),
    loadout: Tuple[int, ...] = (),
    loadout_armor: Tuple[int, ...] = (),
    quick_items: Tuple[int, ...] = (),
    world_position: Tuple[float, float, float, float, float] = (0.0, 0.0, 0.0, 0.0, 1.0),
    area_table: Tuple[Tuple[int, int], ...] = (),
    area_state_count: int = 0,
    entity_refs: Tuple[Tuple[int, int, int], ...] = (),
    unlock_ids: Tuple[int, ...] = (),
    progress_entries: Tuple[Tuple[int, int], ...] = (),
    gaitem_params: Tuple[int, ...] = (),
) -> None:
    """Write all record headers/trailers plus the payloads the parser reads back."""
    cursor = payload_off
    for index, (record_id, version, size) in enumerate(SAMPLE_RECORD_CHAIN):
        marker = 0xFFFFFFFF if index == 0 else 0
        struct.pack_into("<4I", buf, cursor, marker, record_id, version, size)
        cursor += RECORD_HEADER_SIZE + size + RECORD_TRAILER_SIZE

    def _payload(record_id: int) -> int:
        return payload_off + SAMPLE_RECORD_LAYOUT[record_id][0]

    # --- Record 1001 trailer: word 2 = playtime seconds, word 3 = packed map hex ---
    rec1001_payload, rec1001_size = SAMPLE_RECORD_LAYOUT[RECORD_SLOT_HEADER]
    struct.pack_into(
        "<IIII",
        buf,
        payload_off + rec1001_payload + rec1001_size,
        0,
        0,
        playtime_sec & 0xFFFFFFFF,
        map_hex & 0xFFFFFFFF,
    )

    # --- Record 1006: equipped loadout (6 weapons, 4 armor, 4 quick items) ---
    base = _payload(RECORD_LOADOUT)
    for i in range(6):
        val = loadout[i] if i < len(loadout) else 0xFFFFFFFF
        struct.pack_into("<I", buf, base + R1006_WEAPONS + i * 4, val)
    for i in range(4):
        val = loadout_armor[i] if i < len(loadout_armor) else 0xFFFFFFFF
        struct.pack_into("<I", buf, base + R1006_ARMOR + i * 4, val)
    for i in range(4):
        val = quick_items[i] if i < len(quick_items) else 0xFFFFFFFF
        struct.pack_into("<I", buf, base + R1006_QUICK_ITEMS + i * 4, val)

    # --- Record 1007: acquired goods table ---
    base = _payload(RECORD_ACQUIRED_GOODS)
    struct.pack_into("<I", buf, base + R1007_COUNT, len(acquired_goods))
    for i, param_id in enumerate(acquired_goods):
        struct.pack_into(
            "<II", buf, base + R1007_ENTRIES + i * R1007_ENTRY_SIZE, 0x40000000 | param_id, 1
        )

    # --- Record 1009: appearance (FACE magic + default 0x808080FF palette) ---
    base = _payload(RECORD_APPEARANCE)
    struct.pack_into("<I", buf, base + 0x14, 0xFFFFFFFF)
    buf[base + R1009_MAGIC : base + R1009_MAGIC + 4] = b"FACE"
    struct.pack_into("<II", buf, base + 0x1C, 3, 0xF0)
    for i in range(R1009_PALETTE_COUNT):
        pos = base + R1009_PALETTE + i * R1009_PALETTE_RGBA
        struct.pack_into("<BBBB", buf, pos, 0x80, 0x80, 0x80, 0xFF)

    # --- Record 1012: world position / facing ---
    base = _payload(RECORD_WORLD_TRANSFORM)
    x, y, z, rot_y, quat_w = world_position
    struct.pack_into("<fff", buf, base + R1012_POSITION, x, y, z)
    struct.pack_into("<f", buf, base + R1012_QUAT_W, quat_w)
    struct.pack_into("<f", buf, base + R1012_ROT_Y, rot_y)

    # --- Record 1008: static 6-entry (u16, u16) table, identical on every save ---
    # Note the last four pairs sit past payload_size, i.e. inside the record's 16-byte
    # tail: content = 0x14 + u32 count + 6 * 4 = 0x30, while payload_size is only 0x20.
    base = _payload(RECORD_UNKNOWN_1008)
    struct.pack_into("<I", buf, base + 0x14, 6)
    for i, (a16, b16) in enumerate(((12, 1), (22, 2), (24, 3), (26, 4), (28, 5), (30, 6))):
        struct.pack_into("<HH", buf, base + 0x18 + i * 4, a16, b16)

    # --- Record 1003: gaitem (equipment instance) slots @+0x500, stride 0x3C ---
    inv_off = payload_off + SAMPLE_RECORD_LAYOUT[RECORD_INVENTORY_BLOCK][0]
    # The first six gaitem entries mirror Record 1006's weapon slots and the next four its
    # armour slots, so that the equipped-handle array resolves to the same param ids.
    gaitem_params = tuple(loadout[:6]) + tuple(loadout_armor[:4]) + tuple(gaitem_params)
    for i, pw in enumerate(gaitem_params):
        base = inv_off + R1003_GAITEM + i * R1003_GAITEM_STRIDE
        struct.pack_into("<I", buf, base + R1003_GAITEM_ID, R1003_GAITEM_ID_PREFIX | (0x20 + i))
        struct.pack_into("<I", buf, base + R1003_GAITEM_PARAM, pw)
        struct.pack_into("<I", buf, base + R1003_GAITEM_QTY, 1)
        # Outfit entries carry an opaque counter at +0x0C (observed range 0..9).
        if (pw & 0xF0000000) == 0x10000000:
            struct.pack_into("<I", buf, base + R1003_GAITEM_OUTFIT_VALUE, i % 10)

    # --- Record 1003: equipped-instance handle array @+0x5A014 (indices 33-38, 45-48) ---
    for i in range(len(gaitem_params)):
        if i < 6:
            slot_index = 33 + i
        elif i < 10:
            slot_index = 45 + (i - 6)
        else:
            continue
        struct.pack_into("<I", buf, inv_off + R1003_EQUIP_HANDLES + slot_index * 4,
                         R1003_GAITEM_ID_PREFIX | (0x20 + i))

    # --- Record 1011: fixed-capacity all-sentinel table + fingerprint ---
    base = _payload(RECORD_UNKNOWN_1011)
    for i, off in enumerate(range(R1011_ROWS, R1011_FINGERPRINT, R1011_ROW_UNIT)):
        row = R1011_ROW_A if i % 2 == 0 else R1011_ROW_B
        buf[base + off : base + off + R1011_ROW_UNIT] = row

    # --- Record 1016: entity reference table + fixed 0x400-byte coordinate tail ---
    base = _payload(RECORD_UNKNOWN_1016)
    struct.pack_into("<I", buf, base + R1016_COUNT, len(entity_refs))
    for i, (entity_id, f1, f2) in enumerate(entity_refs):
        struct.pack_into(
            "<III", buf, base + R1016_ENTRIES + i * R1016_ENTRY_SIZE, entity_id, f1, f2
        )
    # Tail sits at the very end of the record content (content_len - 0x400).
    rec1016_payload, rec1016_size = SAMPLE_RECORD_LAYOUT[RECORD_UNKNOWN_1016]
    tail_off = payload_off + rec1016_payload + rec1016_size + 0x10 - R1016_TAIL_SIZE
    if tail_off >= 0:
        for k in range(R1016_TAIL_SIZE // 4):
            struct.pack_into("<f", buf, tail_off + k * 4, float(k))
    base = _payload(RECORD_UNKNOWN_1013)
    for i in range(R1013_ENTRY_COUNT):
        entry = base + R1013_ENTRIES_BASE + i * R1013_ENTRY_SIZE
        if i < len(area_table):
            map_id, live = area_table[i]
        else:
            map_id, live = 0, 0
        struct.pack_into("<II", buf, entry, live, map_id)

    # --- Record 1014: fixed 32-slot area catalogue; only +0x04 map id and +0x08 scene id
    # are meaningful (entries past the populated ones stay all-zero). The first entry of
    # the catalogue carries the 0x14 marker at +0x00, matching the real save.
    base = _payload(RECORD_UNKNOWN_1014)
    for i in range(min(len(area_table), R1014_ENTRY_COUNT)):
        entry = base + R1014_ENTRIES_BASE + i * R1014_ENTRY_SIZE
        map_id = area_table[i][0]
        struct.pack_into("<I", buf, entry + R1014_ENTRY_MAP_ID, map_id)
        # Scene ids are bound 1:1 to the map id; give the player's own area a non-zero one.
        if i + 1 < len(area_table):
            scene_id = 1500 + i
        else:
            scene_id = 0
        struct.pack_into("<I", buf, entry + R1014_ENTRY_SCENE_ID, scene_id)
    struct.pack_into("<I", buf, base + R1014_ENTRIES_BASE, 0x14)

    # --- Record 1015: fixed 2048-capacity list of 0x34-byte entity records ---
    base = _payload(RECORD_UNKNOWN_1015)
    struct.pack_into("<I", buf, base + R1015_LIVE_COUNT, area_state_count)
    # Field layout: seq, tag, then 18 int16 (two 3x3 vector groups), 3 zeros, unique, counter.
    for i in range(min(area_state_count, 3)):
        words = [10000 + i * 10000, 9]            # 0: seq, 1: tag
        words += [1070, -388, -1441] * 3          # 2..10: vectors_a (3 x 3)
        words += [0] * 1                          # 11: zero
        words += [35, -995, 9] * 3                # 12..20: vectors_b (3 x 3)
        words += [0, 0, 0]                        # 21..23: zero
        words += [1000 + i, 100 + i]              # 24, 25: unique, counter
        assert len(words) == 26
        struct.pack_into("<26H", buf, base + R1015_RECORDS + i * R1015_RECORD_SIZE,
                         *[w & 0xFFFF for w in words])


def _write_real_inventory_entries(
    buf: bytearray,
    section_abs_offset: int,
    entries: List[Tuple[int, int]],
) -> None:
    """Write real Sekiro 16-byte (gaitem_handle, param_word, qty, sort_key) records."""
    for idx, (raw_id, qty) in enumerate(entries):
        pos = section_abs_offset + idx * 16
        type_mask = raw_id & 0xF0000000
        param_id = raw_id & 0x0FFFFFFF

        if type_mask == ITEM_TYPE_WEAPON:
            handle = 0x80800020 + idx
            param_word = param_id
        elif type_mask == ITEM_TYPE_ARMOR:
            handle = 0x90800020 + idx
            param_word = 0x10000000 | param_id
        else:
            handle = 0xB0000000 | param_id
            param_word = 0x40000000 | param_id

        sort_key = 0x00100100 + idx
        struct.pack_into("<IIII", buf, pos, handle, param_word, qty, sort_key)


def _write_ud10_profile(
    buf: bytearray,
    slot_idx: int,
    active: int,
    playtime_sec: int,
    total_sen: int,
    map_hex: int,
    area_code: int,
) -> None:
    ud10_payload = SEKIRO_USER_DATA10_OFFSET + 0x10
    buf[ud10_payload + OFFSET_UD10_ACTIVE_FLAGS + slot_idx] = active & 0xFF
    base = ud10_payload + OFFSET_UD10_SUMMARY_BASE + slot_idx * UD10_SUMMARY_STRIDE
    struct.pack_into("<5I", buf, base, 1 if active else 0, playtime_sec, total_sen, map_hex, area_code)


def _populate_slot(
    buf: bytearray,
    slot_idx: int,
    steam_id: int,
    ng_plus: int,
    deaths: int,
    hp: int,
    max_hp: int,
    guard: int,
    max_guard: int,
    vitality_tier: int,
    attack_power: int,
    sen: int,
    total_sen: int,
    gourd_uses: int,
    max_emblems: int,
    skill_points: int,
    total_skill_points: int,
    current_xp: int,
    total_xp: int,
    playtime_sec: int,
    map_hex: int,
    area_code: int,
    inv_items: List[Tuple[int, int]],
    key_items: List[Tuple[int, int]],
    storage_items: List[Tuple[int, int]],
    event_flags: Tuple[int, ...] = (),
    acquired_goods: Tuple[int, ...] = (),
    loadout: Tuple[int, ...] = (),
    loadout_armor: Tuple[int, ...] = (),
    quick_items: Tuple[int, ...] = (),
    world_position: Tuple[float, float, float, float, float] = (0.0, 0.0, 0.0, 0.0, 1.0),
    area_table: Tuple[Tuple[int, int], ...] = (),
    area_state_count: int = 0,
    entity_refs: Tuple[Tuple[int, int, int], ...] = (),
    unlock_ids: Tuple[int, ...] = (),
    progress_entries: Tuple[Tuple[int, int], ...] = (),
    gaitem_params: Tuple[int, ...] = (),
) -> None:
    entry_off = SEKIRO_FIRST_SLOT_OFFSET + slot_idx * SEKIRO_SLOT_STRIDE
    payload_off = entry_off + 0x10

    # Write the full Record 1000..1018 chain first so every framed header/size is correct.
    _write_record_chain(
        buf,
        payload_off,
        playtime_sec=playtime_sec,
        map_hex=map_hex,
        acquired_goods=acquired_goods,
        loadout=loadout,
        loadout_armor=loadout_armor,
        quick_items=quick_items,
        world_position=world_position,
        area_table=area_table,
        area_state_count=area_state_count,
        entity_refs=entity_refs,
        unlock_ids=unlock_ids,
        progress_entries=progress_entries,
        gaitem_params=gaitem_params,
    )

    init_event_flag_header(buf, payload_off)
    for flag_id in event_flags:
        set_event_flag(buf, payload_off, flag_id, True)

    struct.pack_into("<Q", buf, payload_off + OFFSET_STEAM_ID, steam_id)
    buf[payload_off + OFFSET_NG_PLUS] = ng_plus & 0xFF
    struct.pack_into("<I", buf, payload_off + OFFSET_DEATHS, deaths)
    struct.pack_into("<III", buf, payload_off + OFFSET_HP, hp, max_hp, max_hp)
    struct.pack_into("<III", buf, payload_off + OFFSET_GUARD, guard, max_guard, max_guard)
    struct.pack_into("<I", buf, payload_off + OFFSET_VITALITY_TIER, vitality_tier)
    buf[payload_off + OFFSET_ATTACK_POWER] = attack_power & 0xFF
    struct.pack_into("<II", buf, payload_off + OFFSET_SEN, sen, total_sen)
    buf[payload_off + OFFSET_GOURD_USES] = gourd_uses & 0xFF
    buf[payload_off + OFFSET_SPIRIT_EMBLEMS] = max_emblems & 0xFF
    struct.pack_into("<I", buf, payload_off + OFFSET_TOTAL_SKILL_POINTS, total_skill_points)
    struct.pack_into("<I", buf, payload_off + OFFSET_TOTAL_XP, total_xp)
    struct.pack_into("<I", buf, payload_off + OFFSET_CURRENT_XP, current_xp)
    struct.pack_into("<I", buf, payload_off + OFFSET_SKILL_POINTS, skill_points)

    # --- Record 1002 unlock-id list: u32 count @+0xC8, count u32 ids @+0xCC ---
    # SAMPLE_RECORD_LAYOUT[RECORD_STATS][0] is the slot-relative payload start of 1002,
    # and the record content starts exactly at that payload offset.
    stats_off = payload_off + SAMPLE_RECORD_LAYOUT[RECORD_STATS][0]
    struct.pack_into("<I", buf, stats_off + R1002_ID_COUNT, len(unlock_ids))
    for i, uid in enumerate(unlock_ids):
        struct.pack_into("<I", buf, stats_off + R1002_ID_LIST + i * 4, uid & 0xFFFFFFFF)

    # --- Record 1002 progress table: 8-byte [id][flags] entries @+0x658 ---
    for i, (entry_id, flags) in enumerate(progress_entries):
        struct.pack_into(
            "<II", buf, stats_off + R1002_TABLE + i * R1002_ENTRY_SIZE,
            entry_id & 0xFFFFFFFF, flags & 0xFFFFFFFF,
        )

    _write_real_inventory_entries(buf, payload_off + OFFSET_INVENTORY, inv_items)
    _write_real_inventory_entries(buf, payload_off + OFFSET_KEY_ITEMS, key_items)
    _write_real_inventory_entries(buf, payload_off + OFFSET_STORAGE, storage_items)

    _write_ud10_profile(buf, slot_idx, 1, playtime_sec, total_sen, map_hex, area_code)


def generate_sample_save(steam_id: int = 76561198012345678, variant: int = 0) -> bytes:
    """Create a realistic Sekiro S0000.sl2 save matching PC BND4 layout (12 entries, 11.38 MB).

    variant=0: Mid-game at Ashina Castle (before Genichiro).
    variant=1: Late / NG+1 state at Fountainhead Palace (after Isshin).
    """
    buf = bytearray(TOTAL_SAMPLE_SIZE)

    file_count = 12
    header_size = 0x40
    entry_header_size = 0x20
    data_start = SEKIRO_FIRST_SLOT_OFFSET

    buf[0:4] = b"BND4"
    buf[4] = 0
    buf[5] = 0
    struct.pack_into("<I", buf, 0x08, 0x00010000)
    struct.pack_into("<i", buf, 0x0C, file_count)
    struct.pack_into("<q", buf, 0x10, header_size)
    buf[0x18:0x20] = b"00000001"
    struct.pack_into("<q", buf, 0x20, entry_header_size)
    struct.pack_into("<q", buf, 0x28, data_start)
    buf[0x30] = 1
    buf[0x31] = 0x20
    buf[0x32] = 0

    names_cursor = header_size + file_count * entry_header_size  # 0x1C0
    for idx in range(file_count):
        name = f"USER_DATA{idx:03d}"
        name_bytes = name.encode("utf-16-le") + b"\x00\x00"
        name_off = names_cursor
        buf[name_off : name_off + len(name_bytes)] = name_bytes
        names_cursor += len(name_bytes)

        if idx < SEKIRO_SLOT_COUNT:
            data_off = SEKIRO_FIRST_SLOT_OFFSET + idx * SEKIRO_SLOT_STRIDE
            comp_size = SEKIRO_SLOT_STRIDE
        elif idx == 10:
            data_off = SEKIRO_USER_DATA10_OFFSET
            comp_size = USER_DATA10_BLOCK_SIZE
        else:
            data_off = USER_DATA11_OFFSET
            comp_size = USER_DATA11_BLOCK_SIZE

        eh_pos = header_size + idx * entry_header_size
        buf[eh_pos] = 0x50
        struct.pack_into("<i", buf, eh_pos + 4, -1)
        struct.pack_into("<qII", buf, eh_pos + 8, comp_size, data_off, name_off)

    ud10_payload = SEKIRO_USER_DATA10_OFFSET + 0x10
    struct.pack_into("<Q", buf, ud10_payload + OFFSET_GLOBAL_STEAM_ID, steam_id)

    if variant == 0:
        _populate_slot(
            buf,
            slot_idx=0,
            steam_id=steam_id,
            ng_plus=0,
            deaths=18,
            hp=640,
            max_hp=640,
            guard=240,
            max_guard=240,
            vitality_tier=5,  # 1 + 4 necklaces = Vitality 14 (640 HP)
            attack_power=4,
            sen=1850,
            total_sen=12400,
            gourd_uses=5,
            max_emblems=16,
            skill_points=3,
            total_skill_points=18,
            current_xp=840,
            total_xp=24500,
            playtime_sec=21900,  # 06:05:00
            map_hex=0x0B010000,
            area_code=1110,  # 苇名城 主城
            inv_items=[
                (ITEM_TYPE_WEAPON | 5000, 1),    # 楔丸
                (ITEM_TYPE_WEAPON | 70000, 1),   # 手里剑车
                (ITEM_TYPE_WEAPON | 71000, 1),   # 吹火筒
                (ITEM_TYPE_WEAPON | 72000, 1),   # 机关斧
                (ITEM_TYPE_WEAPON | 73000, 1),   # 忍义手鞭炮
                (ITEM_TYPE_WEAPON | 620000, 1),  # 忍者药理知识·甲 (赤鬼)
                (ITEM_TYPE_WEAPON | 660300, 1),  # 忍兽之业 (火牛)
                (ITEM_TYPE_ARMOR | 100000, 1),   # 狼默认外貌
                (ITEM_TYPE_GOOD | 3000, 5),      # 伤药葫芦
                (ITEM_TYPE_GOOD | 3020, 3),      # 药丸
                (ITEM_TYPE_GOOD | 3400, 4),      # 哼将糖
                (ITEM_TYPE_GOOD | 3410, 3),      # 刚躯糖
                (ITEM_TYPE_GOOD | 3250, 2),      # 神之飞雪
                (ITEM_TYPE_GOOD | 3290, 1),      # 龙胤露滴
                (ITEM_TYPE_GOOD | 3980, 1),      # 归佛
                (ITEM_TYPE_GOOD | 1000, 16),     # 纸人 (随身)
            ],
            key_items=[
                (ITEM_TYPE_GOOD | 2000, 1),      # 少主的守护铃
                (ITEM_TYPE_GOOD | 9000, 1),      # 忍者义手
                (ITEM_TYPE_GOOD | 2500, 1),      # 苇名流秘籍
                (ITEM_TYPE_GOOD | 2501, 1),      # 忍者体术秘籍
                (ITEM_TYPE_GOOD | 4100, 1),      # 第1串佛珠串
                (ITEM_TYPE_GOOD | 5300, 1),      # 战斗残渣：鬼形部
                (ITEM_TYPE_GOOD | 5301, 1),      # 战斗残渣：幻影蝴蝶
            ],
            storage_items=[
                (ITEM_TYPE_GOOD | 1000, 145),    # 纸人 (仓库)
                (ITEM_TYPE_GOOD | 6100, 12),     # 黑火药
                (ITEM_TYPE_GOOD | 6000, 18),     # 铁屑
                (ITEM_TYPE_GOOD | 3400, 9),      # 哼将糖 (仓库)
            ],
            event_flags=(
                11120390, 51112920,  # 武士大将 山内重则
                11100300, 6760,      # 武士大将 河原田直盛
                11100310, 6761,      # 赤鬼（虎口阶梯）
                11100301, 6762,      # 武士大将 山内典膳
                11000330, 6763,      # 忍者猎人 弥山院圆真
                11000300, 6764,      # 蚺蛇重藏（平田宅邸）
                11110440, 6765,      # 火牛
                11110410, 6766,      # 武士大将 松本内藏佑
            ),
            acquired_goods=(
                3000, 3020, 3400, 3410, 3250, 3290, 3980,
                5200, 5201, 5300, 5301,  # 战斗记忆/残渣：鬼形部、幻影蝴蝶
                6200, 6100, 6000,  # 义手素材
            ),
            loadout=(
                0x00011170,  # 70000 忍义手：手里剑
                0x00001BBC,  # 7100  流派招式强化：一文字 +1
                0x00011238,  # 70200 忍义手：贯穿手里剑
                0x0001ADB0,  # 110000 空手占位
                0x0001ADB0,
                0x0001ADB0,
            ),
            loadout_armor=(
                0x100186A0,  # 100000 狼 (头部)
                0x10018A88,  # 101000 狼 (躯干)
                0x10018E70,  # 102000 狼 (义手左臂)
                0x10019258,  # 103000 狼 (腿部)
            ),
            quick_items=(0x40000BB8, 0x40000D7A),  # 伤药葫芦 / 夜叉戮糖
            world_position=(138.96, -50.71, -161.34, -0.322, 1.0),  # 苇名城 城邑
            area_table=((0x0B000000, 144), (0x0B010000, 284)),  # 城邑 / 主城
            area_state_count=2,
            entity_refs=((0x10D083, 0x0A, 0x10000), (0x10F790, 0x00, 0x00)),
            unlock_ids=(112094, 112090, 1110090),
            progress_entries=((0x8C0002F0, 0x0140000F), (0x5E000000, 0x01400000)),
            gaitem_params=(110000, 110000),
        )
        _populate_slot(
            buf,
            slot_idx=1,
            steam_id=steam_id,
            ng_plus=0,
            deaths=4,
            hp=400,
            max_hp=400,
            guard=150,
            max_guard=150,
            vitality_tier=2,
            attack_power=2,
            sen=420,
            total_sen=3100,
            gourd_uses=3,
            max_emblems=15,
            skill_points=1,
            total_skill_points=6,
            current_xp=320,
            total_xp=4200,
            playtime_sec=5100,
            map_hex=0x0B000000,
            area_code=1100,  # 苇名城 城邑
            inv_items=[
                (ITEM_TYPE_WEAPON | 5000, 1),
                (ITEM_TYPE_WEAPON | 73000, 1),
                (ITEM_TYPE_GOOD | 3000, 3),
                (ITEM_TYPE_GOOD | 1000, 15),
            ],
            key_items=[
                (ITEM_TYPE_GOOD | 9000, 1),
            ],
            storage_items=[
                (ITEM_TYPE_GOOD | 1000, 40),
            ],
            event_flags=(
                11120390, 51112920,  # 武士大将 山内重则
                11100300, 6760,      # 武士大将 河原田直盛
            ),
            acquired_goods=(3000, 1000, 9000),
            loadout=(0x00011170, 0x0001ADB0, 0x0001ADB0, 0x0001ADB0, 0x0001ADB0, 0x0001ADB0),
            loadout_armor=(0x100186A0, 0x10018A88, 0x10018E70, 0x10019258),
            quick_items=(0x40000BB8,),
            world_position=(-128.55, 40.90, 223.58, -2.199, 1.0),
            area_table=((0x0B010000, 284), (0x0B020000, 64)),  # 主城 / 贮水城区
            area_state_count=1,
            entity_refs=((0x10F792, 0x0A, 0x10000), (0x10D083, 0x00, 0x00)),
            unlock_ids=(112094, 5100090),
            progress_entries=((0x8C000328, 0x0140000F),),
            gaitem_params=(110000,),
        )
    else:
        _populate_slot(
            buf,
            slot_idx=0,
            steam_id=steam_id,
            ng_plus=1,
            deaths=64,
            hp=1120,
            max_hp=1120,
            guard=420,
            max_guard=420,
            vitality_tier=11,  # 1 + 10 necklaces = Vitality 20 (1120 HP)
            attack_power=16,
            sen=24680,
            total_sen=98400,
            gourd_uses=10,
            max_emblems=20,
            skill_points=5,
            total_skill_points=63,
            current_xp=5641,
            total_xp=309188,
            playtime_sec=120332,  # 33:25:32
            map_hex=0x19000000,
            area_code=2500,  # 源之宫
            inv_items=[
                (ITEM_TYPE_WEAPON | 5000, 1),
                (ITEM_TYPE_WEAPON | 5100, 1),
                (ITEM_TYPE_WEAPON | 200300, 1),
                (ITEM_TYPE_WEAPON | 210000, 1),
                (ITEM_TYPE_WEAPON | 660400, 1),
                (ITEM_TYPE_WEAPON | 660600, 1),
                (ITEM_TYPE_WEAPON | 620000, 1),  # 赤鬼
                (ITEM_TYPE_WEAPON | 660300, 1),  # 火牛
                (ITEM_TYPE_WEAPON | 630000, 1),  # 铠甲武士
                (ITEM_TYPE_WEAPON | 660100, 1),  # 水生凛
                (ITEM_TYPE_WEAPON | 660500, 1),  # 樱牛
                (ITEM_TYPE_WEAPON | 772000, 1),  # 爱哭鬼
                (ITEM_TYPE_ARMOR | 131000, 1),
                (ITEM_TYPE_GOOD | 3000, 10),
                (ITEM_TYPE_GOOD | 3020, 3),
                (ITEM_TYPE_GOOD | 3350, 1),      # 哼将降灵
                (ITEM_TYPE_GOOD | 3360, 1),      # 夜叉戮降灵
                (ITEM_TYPE_GOOD | 3370, 1),      # 刚躯降灵
                (ITEM_TYPE_GOOD | 3380, 1),      # 阿攻降灵
                (ITEM_TYPE_GOOD | 3390, 1),      # 月隐降灵
                (ITEM_TYPE_GOOD | 3400, 5),
                (ITEM_TYPE_GOOD | 3440, 5),
                (ITEM_TYPE_GOOD | 3250, 5),
                (ITEM_TYPE_GOOD | 3720, 1),
                (ITEM_TYPE_GOOD | 3980, 1),
                (ITEM_TYPE_GOOD | 3990, 1),      # 纸人漂流 (弃牢七面)
                (ITEM_TYPE_GOOD | 1000, 20),
            ],
            key_items=[
                (ITEM_TYPE_GOOD | 2000, 1),
                (ITEM_TYPE_GOOD | 9000, 1),
                (ITEM_TYPE_GOOD | 9010, 1),
                (ITEM_TYPE_GOOD | 9060, 1),
                (ITEM_TYPE_GOOD | 9404, 1),      # 爱哭鬼指环 (猿巢七面)
                (ITEM_TYPE_GOOD | 4100, 1),
                (ITEM_TYPE_GOOD | 4109, 1),
                (ITEM_TYPE_GOOD | 5300, 1),
                (ITEM_TYPE_GOOD | 5301, 1),
                (ITEM_TYPE_GOOD | 5302, 1),
                (ITEM_TYPE_GOOD | 5303, 1),
                (ITEM_TYPE_GOOD | 5304, 1),
                (ITEM_TYPE_GOOD | 5305, 1),
                (ITEM_TYPE_GOOD | 5306, 1),
                (ITEM_TYPE_GOOD | 5307, 1),
                (ITEM_TYPE_GOOD | 5308, 1),
                (ITEM_TYPE_GOOD | 5309, 1),
                (ITEM_TYPE_GOOD | 5310, 1),
                (ITEM_TYPE_GOOD | 5311, 1),
                (ITEM_TYPE_GOOD | 5313, 1),
                (ITEM_TYPE_GOOD | 5320, 1),
            ],
            storage_items=[
                (ITEM_TYPE_GOOD | 1000, 697),
                (ITEM_TYPE_GOOD | 6400, 6),
                (ITEM_TYPE_GOOD | 6500, 4),
                (ITEM_TYPE_GOOD | 3400, 42),
                (ITEM_TYPE_GOOD | 3250, 30),
            ],
            event_flags=tuple(
                flag_id
                for elite in ELITE_CATALOG
                for flag_id in (elite.defeat_flag, elite.reward_flag)
            ),
            acquired_goods=tuple(
                [3000, 3020, 3350, 3360, 3370, 3380, 3390, 3400, 3440, 3250, 3720, 3980, 3990]
                # Severance run: every base boss except Isshin Ashina (5212/5312, Shura route)
                + [pid for pid in range(5200, 5214) if pid != 5212]
                + [pid for pid in range(5300, 5314) if pid != 5312]
                + [5320]  # Inner Genichiro remnant
            ),
            loadout=(
                0x00011170,  # 70000  忍义手：手里剑
                0x00001E14,  # 7700   流派招式强化：新技
                0x000130B0,  # 78000  忍义手：机关长枪
                0x0001ADB0,  # 110000 空手占位
                0x0001ADB0,
                0x0001ADB0,
            ),
            loadout_armor=(
                0x100186A0,  # 100000 狼 (头部)
                0x10018A88,  # 101000 狼 (躯干)
                0x10018E70,  # 102000 狼 (义手左臂)
                0x10019258,  # 103000 狼 (腿部)
            ),
            quick_items=(0x40000BB8, 0x40000D7A),  # 伤药葫芦 / 夜叉戮糖
            world_position=(-56.13, 124.13, 244.46, 2.369, 1.0),  # 源之宫
            area_table=((0x19000000, 199),),  # 源之宫
            area_state_count=50,
            entity_refs=((0x262D42, 0x0A, 0x10000), (0x262D41, 0x00, 0x00), (0x262D3E, 0x14, 0x20101)),
            unlock_ids=(112094, 112090, 1110090, 5100090, 5000000),
            progress_entries=((0x8C0002B9, 0x0140000F), (0x5E000000, 0x01400000), (0x5F000000, 0x01400000)),
            gaitem_params=(110000, 110000, 110000),
        )
        _populate_slot(
            buf,
            slot_idx=1,
            steam_id=steam_id,
            ng_plus=0,
            deaths=4,
            hp=400,
            max_hp=400,
            guard=150,
            max_guard=150,
            vitality_tier=2,
            attack_power=2,
            sen=420,
            total_sen=3100,
            gourd_uses=3,
            max_emblems=15,
            skill_points=1,
            total_skill_points=6,
            current_xp=320,
            total_xp=4200,
            playtime_sec=5100,
            map_hex=0x0B000000,
            area_code=1100,
            inv_items=[
                (ITEM_TYPE_WEAPON | 5000, 1),
                (ITEM_TYPE_WEAPON | 73000, 1),
                (ITEM_TYPE_GOOD | 3000, 3),
                (ITEM_TYPE_GOOD | 1000, 15),
            ],
            key_items=[
                (ITEM_TYPE_GOOD | 9000, 1),
            ],
            storage_items=[
                (ITEM_TYPE_GOOD | 1000, 40),
            ],
            event_flags=(
                11120390, 51112920,  # 武士大将 山内重则
                11100300, 6760,      # 武士大将 河原田直盛
            ),
        )

    # Calculate and write MD5 for all 12 BND4 entries
    for idx in range(SEKIRO_SLOT_COUNT):
        off = SEKIRO_FIRST_SLOT_OFFSET + idx * SEKIRO_SLOT_STRIDE
        buf[off : off + 16] = hashlib.md5(buf[off + 16 : off + SEKIRO_SLOT_STRIDE]).digest()

    buf[SEKIRO_USER_DATA10_OFFSET : SEKIRO_USER_DATA10_OFFSET + 16] = hashlib.md5(
        buf[SEKIRO_USER_DATA10_OFFSET + 16 : USER_DATA11_OFFSET]
    ).digest()

    buf[USER_DATA11_OFFSET : USER_DATA11_OFFSET + 16] = hashlib.md5(
        buf[USER_DATA11_OFFSET + 16 : TOTAL_SAMPLE_SIZE]
    ).digest()

    return bytes(buf)
