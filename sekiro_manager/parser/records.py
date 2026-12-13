"""Sekiro (v1.06) per-slot record chain parser: framing plus typed record accessors.

Every ``USER_DATA000`` .. ``USER_DATA009`` payload is not a flat struct but a chain of
length-prefixed records::

    record header (0x10):
        u32 marker        # 0xFFFFFFFF for the first record of a chain, 0 afterwards
        u32 record_id     # 1000, 1001, ... see RECORD_* below
        u32 version       # per record type (1000 -> 101, 1002/1016 -> 106, ...)
        u32 payload_size  # bytes of payload following the header
    payload[payload_size]
    trailer (0x10)        # record-specific tail data, read as "re-read through padding"

    next_header = header_offset + 0x10 + payload_size + 0x10

Field offsets exposed here are *payload-relative* (i.e. relative to the byte right after
the record header). The legacy absolute offsets in :mod:`sekiro_manager.parser.slot_parser`
are equal to ``record_payload_offset + intra_offset`` for the real 1 MB slot layout, which
is what the sample generator and the SteamID patcher still rely on.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

RECORD_EVENT_FLAGS = 1000
RECORD_SLOT_HEADER = 1001
RECORD_STATS = 1002
RECORD_INVENTORY_BLOCK = 1003
RECORD_PROGRESS_FLAGS = 1004
RECORD_UNKNOWN_1005 = 1005
RECORD_LOADOUT = 1006
RECORD_ACQUIRED_GOODS = 1007
RECORD_UNKNOWN_1008 = 1008
RECORD_APPEARANCE = 1009
RECORD_UNKNOWN_1010 = 1010
RECORD_UNKNOWN_1011 = 1011
RECORD_WORLD_TRANSFORM = 1012
RECORD_UNKNOWN_1013 = 1013
RECORD_UNKNOWN_1014 = 1014
RECORD_UNKNOWN_1015 = 1015
RECORD_UNKNOWN_1016 = 1016
RECORD_TERMINATOR = 1018

RECORD_IDS: Tuple[int, ...] = (
    RECORD_EVENT_FLAGS,
    RECORD_SLOT_HEADER,
    RECORD_STATS,
    RECORD_INVENTORY_BLOCK,
    RECORD_PROGRESS_FLAGS,
    RECORD_UNKNOWN_1005,
    RECORD_LOADOUT,
    RECORD_ACQUIRED_GOODS,
    RECORD_UNKNOWN_1008,
    RECORD_APPEARANCE,
    RECORD_UNKNOWN_1010,
    RECORD_UNKNOWN_1011,
    RECORD_WORLD_TRANSFORM,
    RECORD_UNKNOWN_1013,
    RECORD_UNKNOWN_1014,
    RECORD_UNKNOWN_1015,
    RECORD_UNKNOWN_1016,
    RECORD_TERMINATOR,
)

RECORD_NAMES_CN: Dict[int, str] = {
    RECORD_EVENT_FLAGS: "事件标记位图",
    RECORD_SLOT_HEADER: "槽位角色档案",
    RECORD_STATS: "属性与技能数值",
    RECORD_INVENTORY_BLOCK: "背包 / 装备数据块",
    RECORD_PROGRESS_FLAGS: "进度标记",
    RECORD_UNKNOWN_1005: "常量表 1005（不随角色变化）",
    RECORD_LOADOUT: "装备与快捷栏",
    RECORD_ACQUIRED_GOODS: "已获得物品表",
    RECORD_UNKNOWN_1008: "常量表 1008（不随角色变化）",
    RECORD_APPEARANCE: "外观 / 捏脸配色",
    RECORD_UNKNOWN_1010: "常量索引表 1010（不随角色变化）",
    RECORD_UNKNOWN_1011: "填充占位表 1011",
    RECORD_WORLD_TRANSFORM: "世界坐标与朝向",
    RECORD_UNKNOWN_1013: "区域表 1013（固定 32 槽）",
    RECORD_UNKNOWN_1014: "区域目录 1014（固定 32 槽）",
    RECORD_UNKNOWN_1015: "实体记录表 1015（固定容量）",
    RECORD_UNKNOWN_1016: "实体引用表 1016",
    RECORD_TERMINATOR: "链结束标记",
}

# --- Record 1001: character profile header -------------------------------------------
# The 0x138-byte payload carries identity + deaths; playtime and map_hex live in the
# 0x10-byte record trailer (verified against USER_DATA010's summary table on 9 slots).
R1001_STEAM_ID = 0x14
R1001_NG_PLUS = 0xF4
R1001_DEATHS = 0x110
R1001_BONFIRE_SPAWN_OFFSET = 0x118
R1001_LAST_BONFIRE_OFFSET = 0x128
R1001_TRAILER_PLAYTIME = 2  # trailer word index -> playtime seconds
R1001_TRAILER_MAP_HEX = 3  # trailer word index -> packed map hex

# --- Record 1002: unlock / progress id list ------------------------------------------
# Record 1002 is not only stats: at content+0xC8 there is a u32 count followed by
# `count` u32 ids at content+0xCC. Verified on all 9 populated slots: the region between
# the end of the list (0xCC + count*4) and the next known field (HP at +0x4D4) is
# entirely zero, which pins the list boundary.
#
# The ids use a packed/serialised encoding; observed values include 112094, 1110090,
# 5100090, 5000000, 63111092 -- i.e. they are NOT plain param ids. Their meaning is
# unidentified, so the reader exposes the raw ids only.
# --- Record 1002: unlock-id list encoding (reverse engineered) -------------------------
# `u32 count @+0xC8`, then `count x u32` ids @+0xCC.
#
# 130 of the 131 ids on the 100 % save follow `value = P * 1000 + suffix` exactly:
#   * `suffix` is in {90..99} for all 130 (the low three decimal digits are not a byte field)
#   * the single exception is `5000000`, whose suffix is 0
#
# `P` is a *nested decimal category id*, not an EquipParam id (lookup_item finds nothing):
#   * 4-digit P = `district_digit * 1000 + category_code`
#     districts observed: 1..6
#     category codes observed: 100 / 110 / 111 / 112 / 130 / 150 / 170 / 200 / 250
#   * 5-digit P = `5 or 6` followed by a 4-digit code (e.g. 64112, 66110)
#   * 3-digit P: 110, 112
#
# The suffix set {90..99} suggests a sub-index within the category (the same P carries
# several suffixes, e.g. P=1110 spans 111090..111098). What the combination unlocks is
# still unidentified -- only the encoding is known.
R1002_ID_COUNT = 0xC8
R1002_ID_LIST = 0xCC

R1002_HP = 0x4D4

# --- Record 1002: second table at +0x658 -----------------------------------------------
# Verified geometry on all 9 populated slots: the non-zero run starting at content+0x658
# is an exact multiple of 8 bytes (61 / 63 / 74 / 0 / 0 / 0 / 0 / 0 / 42 entries), and the
# bytes right after it are zero. Each entry is `[u32 id][u32 flags]`.
#
# The three u32 at +0x64C/+0x650/+0x654 sit immediately before the table and are also
# per-slot (e.g. slot3 = 86 / 47 / 26, slot1 = 996 / 39 / 22, slot4 = 0 / 0 / 0 -- i.e.
# zero exactly when the table is empty), so they look like a header for it. Their
# individual meaning is unidentified.
#
# The `flags` word is a packed bitfield rather than a plain enum: observed values are
# 0x0140000B, 0x0340000D, 0x0A40000D, 0x0540000E ... i.e. `0x<count>4000<index>` with
# 0x400000 constant in the middle. The `id` word is likewise an unrelated id space
# (0x8C0002B9, 0x5E000000, 0xCC000000, ...), so both are exposed raw.
R1002_TABLE_HEADER = 0x64C
R1002_TABLE = 0x658
R1002_ENTRY_SIZE = 8

# --- Record 1004: small flag block ----------------------------------------------------
# content = 0x2C. Bytes 0x00..0x17 are zero; two u32 carry per-slot state:
#   +0x18 = 0x00000834 on slots 1/2/3/5/6, 0xFFFFFFFF on slots 4/7/8/9
#   +0x1C = a small value on those same slots, 0xFFFFFFFF on the others
#
# The +0x1C value is a low-9-bit flag set sitting on a common base: 0x14C (332) with
# varying low bits, giving 0x14C / 0x151 / 0x156 / 0x158. Bits 6 (0x40) and 8 (0x100) are
# set in every populated slot. The all-0xFF pair marks "not populated".
#
# The populated/unpopulated split does NOT track progress: slot 3 (100%, 203 deaths) and
# slot 1 (8 attack) both hold 0x834/0x156, while slot 9 (83 deaths) is all 0xFF. So these
# are state/version markers rather than progression values; meaning unidentified.
R1004_FLAG_A = 0x18
R1004_FLAG_B = 0x1C
R1004_UNSET = 0xFFFFFFFF

# --- Record 1003: gaitem (equipment instance) table ------------------------------------
# content = 0x6C19C. The table starts at content+0x500 with a fixed 0x3C-byte stride and
# runs up to the inventory block at content+0x5A10C, i.e. (0x5A10C-0x500)/0x3C = 6127
# pre-allocated slots.
#
# Verified on all 9 populated slots: every slot is either empty (first word 0 or
# 0xFFFFFFFF) or carries a real instance. Populated entries look like:
#
#   +0x00  u32 instance_id   = 0x80800000 | seq   (dense ascending: ...0015, 0016, 0020...)
#   +0x04  u32 param_id      = e.g. 110000        (falls in the prosthetic/equipment range)
#   +0x08 ..                 zeros
#   +0x10  u32 quantity      = 1
#   +0x14 ..                 zeros
#
# Populated counts per slot: 83 / 95 / 108 / 36 / 51 / 87 / 35 / 37 / 43.
R1003_GAITEM = 0x500
R1003_GAITEM_END = 0x5A10C
R1003_GAITEM_STRIDE = 0x3C
R1003_GAITEM_ID = 0x00
R1003_GAITEM_PARAM = 0x04
R1003_GAITEM_QTY = 0x10
# `+0x08` / `+0x0C` are only populated for outfit/protector entries (type_mask
# 0x10000000). `+0x08` is a constant 999 on every populated slot.
#
# `+0x0C` was earlier labelled an "armour upgrade level 0..7"; that reading is WRONG and
# has been retracted. Facts established from all 9 slots:
#   * observed range is 0..9 (slot 1 reaches 9 for both head and leg), never negative.
#   * head (param 100000) and leg (param 103000) ALWAYS carry the same value -- 9 of 9
#     slots, zero counter-examples.
#   * it does NOT correlate with progress: the 100%-complete slot 3 has 7, while slot 7
#     (2 bosses, 3 attack) has 8. So it is not a completion/upgrade score.
#   * only the "Wolf" outfit set carries non-zero values; every "Ashina Ninja" outfit
#     (400000/401000/402000/403000/431000) is 0 on all slots.
#   * it does change between saves: in a 215-second before/after pair, four outfit entries
#     went +1 (6->7, 6->7, 2->3, 1->2) while `+0x08` stayed at 999.
# Sekiro has no armour upgrading system at all, so the name is deliberately neutral.
# Semantics remain UNIDENTIFIED; treat it as an opaque per-outfit counter.
R1003_GAITEM_OUTFIT_X8 = 0x08
R1003_GAITEM_OUTFIT_VALUE = 0x0C
R1003_GAITEM_OUTFIT_X8_VALUE = 999
R1003_GAITEM_ID_PREFIX = 0x80800000

# --- Record 1003: equipped-instance handle array (right after the gaitem table) --------
# At content+0x5A014 there is a plain u32 array that ends exactly where the inventory
# block starts (content+0x5A10C). The array holds the instance_ids of the *currently
# equipped* items, in the same order as Record 1006's slots:
#
#   array index 33..38  -> six weapon/prosthetic slots  (Record 1006 +0x14..+0x2C)
#   array index 45..48  -> four armour slots            (Record 1006 +0x44..+0x50)
#
# Verified on all 9 populated slots: exactly 10 handles, always at indices 33-38 and
# 45-48, and each handle resolves through the gaitem table to the same param_id that
# Record 1006 reports for the corresponding slot. Example (slot 3):
#
#   0x8080002D -> param 70000   (prosthetic)   == 1006 weapon slot 0
#   0x80800087 -> param 7700                   == 1006 weapon slot 1
#   0x90800054 -> param 101000  (armour)      == 1006 armour slot 1
#
# So this array is the link between "what is equipped" (1006, param ids) and
# "which concrete instance it is" (1003 gaitem table, instance ids).
R1003_EQUIP_HANDLES = 0x5A014
R1003_WEAPON_HANDLE_SLOTS = (33, 34, 35, 36, 37, 38)
R1003_ARMOR_HANDLE_SLOTS = (45, 46, 47, 48)

# --- Record 1011: fixed-capacity table of 16-byte all-sentinel rows + fingerprint ------
# content = 0xC0C. Layout:
#   +0x000 .. +0x020    zero header
#   +0x020 .. +0xBE0    repeating 16-byte unit: `FF FF FF FF 00 00 00 00`
#   +0xBE0 .. +0xBEC    12 bytes of genuine per-slot data
#   +0xBF0              one small u32 (7/7/7/0/1/7/0/0/0)
#   rest                zero
#
# The repeating unit means this is NOT random filler: it is a fixed-capacity table whose
# rows are all still at their sentinel (0xFFFFFFFF) value, i.e. an *empty* table. That is
# the same pattern as record 1005 (all-sentinel rows), just many more rows.
#
# The 12 per-slot bytes at +0xBE0 are the only populated data. Neither u32, f32 nor u16
# interpretations line up with any known stat, so they are exposed raw as a fingerprint.
R1011_ROW_UNIT = 0x20
R1011_ROWS = 0x20
R1011_FINGERPRINT = 0xBE0
R1011_FINGERPRINT_SIZE = 12
R1011_TAIL_WORD = 0xBF0
#: The table uses **two alternating row shapes**, both all-sentinel: 64 rows of pattern A
#: and 30 rows of pattern B (total exactly 94). Both decode as "empty slot" sentinels --
#: A = ``FF*8 00*4 FF*4 FF*8 00*4 FF*4``, B = ``FF*4 00*4`` repeated four times.
R1011_ROW_A = bytes.fromhex("ffffffffffffffff" "00000000" "ffffffffffffffff" "ffffffff" "00000000" "ffffffff")
R1011_ROW_B = bytes.fromhex("ffffffff" "00000000" "ffffffff" "00000000" "ffffffff" "00000000" "ffffffff" "00000000")
R1002_MAX_HP = (0x4D8, 0x4DC)
R1002_GUARD = 0x4F0
R1002_MAX_GUARD = (0x4F4, 0x4F8)
R1002_VITALITY_TIER = 0x500
R1002_ATTACK_POWER = 0x504
R1002_SEN = 0x538
R1002_TOTAL_SEN = 0x53C
R1002_GOURD_USES = 0x5CA
R1002_MAX_EMBLEMS = 0x602
R1002_TOTAL_SKILL_POINTS = 0x610
R1002_TOTAL_XP = 0x614
R1002_CURRENT_XP = 0x61C
R1002_SKILL_POINTS = 0x624

# --- Record 1006: equipped loadout ---------------------------------------------------
R1006_WEAPONS = 0x14  # 6 x u32
R1006_WEAPON_COUNT = 6
R1006_ARMOR = 0x44  # 4 x u32
R1006_ARMOR_COUNT = 4
R1006_QUICK_ITEMS = 0x74  # 4 x u32
R1006_QUICK_ITEM_COUNT = 4
R1006_EMPTY = 0xFFFFFFFF

# --- Record 1007: acquired (and often already consumed) goods ------------------------
R1007_COUNT = 0x14
R1007_ENTRIES = 0x18
R1007_ENTRY_SIZE = 0x08
R1007_ENTRY_TYPE_MASK = 0x40000000

# --- Record 1009: appearance / face palette ------------------------------------------
R1009_MAGIC = 0x18  # b"FACE"
R1009_FACE_SLOT_COUNT = 0x1C
R1009_FACE_VALUE = 0x20
R1009_PALETTE = 0x48
R1009_PALETTE_COUNT = 9
R1009_PALETTE_RGBA = 4

# --- Record 1012: world transform ----------------------------------------------------
R1012_POSITION = 0x14  # 3 x f32 (x, y, z)
R1012_QUAT_W = 0x20  # f32, 1.0 when upright
R1012_ROT_Y = 0x28  # f32
R1012_FLAG_A = 0x34  # small u32, e.g. 0x292C0001
R1012_FLAG_B = 0x38  # u32, e.g. 0x00007FF4
R1012_CHAIN_INDEX = 0x3C  # small u32, differs per slot

# --- Record 1013: fixed 32-slot per-area table ---------------------------------------
# Content model (see RecordChain.record_content): content = 0x14 + 32 * 0x208, where
# content = payload[payload_size] + the following 16 bytes. 0x14 + 32*0x208 == 0x4114 ==
# payload_size(0x4104) + 0x10, an exact fit on every slot.
#
# Each 0x208-byte entry starts with [u32 count][u32 map_id]:
#   - map_id uses the SAME encoding as record 1001's trailer word 3 (map_hex). Verified
#     per slot: slot 4 holds 0x14000000 at entry 0 and its map_hex is also 0x14000000.
#   - count is a live-entry counter *inside* the entry, not the table length.
# The table is FIXED CAPACITY: all 32 entries are always allocated. Only a handful carry
# a map id, and the last one is the sentinel 0x59000063 (m89_00). 1013 therefore holds the
# maps the slot has actually touched, NOT a map-completion list -- a 100%-complete save
# carries only two real entries.
R1013_ENTRY_COUNT = 32
R1013_ENTRIES_BASE = 0x14
R1013_ENTRY_SIZE = 0x208
R1013_ENTRY_LIVE_COUNT = 0x00  # u32, live records inside this entry (semantics unclear)
R1013_ENTRY_MAP_ID = 0x04  # u32, encoded like record 1001 trailer word 3
R1013_SENTINEL_MAP_ID = 0x59000063

# --- Record 1014: fixed 32-slot per-area block, 4x larger entries --------------------
# content = 0x14 + 32 * 0x808 (exact fit on every slot). Entry header is
# [u32 @+0x00 = 0x14 / 0][u32 map_id @+0x04][u32 scene_id @+0x08] and the map_id
# encoding matches 1013/1001.
#
# SOLVED (verified on all 9 slots):
#   * only 20 of the 32 entries carry a map id; entries 20..31 are all-zero on every
#     slot, i.e. pre-allocated but unused.
#   * +0x08 is a fixed *scene id* bound 1:1 to the map id -- not per-character progress:
#         0x0B000000 -> 1509    0x0B010000 -> 1674    0x0B020000 ->  801
#         0x0D000000 ->  277    0x14000000 -> 1622    0x19000000 ->  771
#         0x59000063 ->    1
#     Every other catalogue map sits at 0.
#   * The set of maps whose +0x08 is non-zero is exactly "the area the player is in plus
#     its neighbours": slot 3 (player in 0x0B000000) has 0x0B000000 + 0x0B010000,
#     slot 4/8 (player in 0x0B020000) have 0x0B010000 + 0x0B020000 + 0x0D000000,
#     slot 5 (player in 0x14000000) has only 0x14000000, slot 6 only 0x19000000.
#     So this field is the "currently streamed scene set", not progress.
#   * The remaining 0x7FC bytes of each entry are zero on every slot.
R1014_ENTRY_COUNT = 32
R1014_ENTRIES_BASE = 0x14
R1014_ENTRY_SIZE = 0x808
R1014_ENTRY_LIVE_COUNT = 0x00
R1014_ENTRY_MAP_ID = 0x04
R1014_ENTRY_SCENE_ID = 0x08

# --- Record 1015: fixed-capacity list of 0x34-byte entity records --------------------
# content = 0x14 + 2048 * 0x34 (exact fit: 0x14 + 2048*0x34 = 0x1A014 = payload_size+0x10).
#   u32 count @ content+0x14, then `count` records at 0x18 + i*0x34, contiguous from
#   index 0. Each record is 26 x u16.
# Verified on all 9 slots: the predicted end (0x18 + count*0x34) lands 0-2 bytes past the
# last non-zero byte. Per-entry field semantics are NOT identified.
R1015_LIVE_COUNT = 0x14
R1015_RECORDS = 0x18
R1015_CAPACITY = 2048
R1015_RECORD_SIZE = 0x34
R1015_RECORD_U16S = 26
#: Content length = 0x14 (header incl. count) + capacity * record size.
R1015_CONTENT_SIZE = R1015_LIVE_COUNT + R1015_CAPACITY * R1015_RECORD_SIZE

# --- Record 1015: 52-byte entity records -- internal layout ----------------------------
# Each record is 26 x u16. Verified on the populated slots (77 records total across
# slots 4/6/7/8), the fields group as:
#
#   u16[ 0]        entity sequence id      (slot8: 10187, 20187, 30187 -- +10000 steps)
#   u16[ 1]        small tag               (9, 10, ...)
#   u16[ 2:11]     THREE 3-component int16 vectors, stored back-to-back
#   u16[11]        zero
#   u16[12:21]     THREE more 3-component int16 vectors
#   u16[21:24]     zero
#   u16[24]        per-record unique word  (77/77 distinct -- looks like an id/hash)
#   u16[25]        small counter           (range 9..511)
#
# The vectors are int16 (values > 32767 are negative): e.g. slot7 record0 has
# 1070 / -388 / -1441. In many records the three repeats are identical and several
# components are zero, which is the signature of a rotation/basis triple rather than
# arbitrary numbers. Treat the meaning as unidentified and expose raw values.
R1015_SEQ = 0x00
R1015_TAG = 0x01
R1015_VECTORS_A = 0x02  # 9 x u16 -> three 3-component vectors
R1015_VECTORS_B = 0x0C  # 9 x u16 -> three 3-component vectors
R1015_UNIQUE = 0x18
R1015_COUNTER = 0x19
R1015_VECTOR_COMPONENTS = 3

# --- Record 1016: entity reference table + fixed 0x400-byte coordinate tail ----------
# content = 0x13A28 = payload_size(0x13A18) + 0x10.
#   u32 count @ content+0x18        -> number of 12-byte entries
#   count x 12 bytes @ content+0x1C -> [u32 entity_id][u32 f1][u32 f2]
#   fixed 0x400-byte tail @ content+0x13628 (= content_len - 0x400)
#
# Verified on all 9 populated slots: the entry area always ends well before the tail
# (worst case slot 6: 53*12 + 0x1C = 0x298 vs tail start 0x13628), and the tail always
# starts exactly 0x400 bytes before the end of the content.
#
# The entry `entity_id` values are dense consecutive runs such as 0x10D07E..0x10D085 and
# 0x10F78E..0x10F796, which is the Sekiro entity-id space. `f1` takes only a handful of
# small values (0, 0x0A, 0x14) and `f2` a handful of small flag words (0, 0x100,
# 0x10000, 0x20001, 0x20101, 0x10100) -- their meaning is unidentified.
#
# The 0x400 tail holds f32 coordinate data using 0x7F7FFFEE (+inf) / 0xFF7FFFEE (-inf) as
# "unbounded" sentinels, i.e. bounds/volume records. It is *not* the player transform
# (record 1012 holds that); its exact meaning is unidentified.
R1016_COUNT = 0x18
R1016_ENTRIES = 0x1C
R1016_ENTRY_SIZE = 12
R1016_ENTRY_ID = 0x00
R1016_ENTRY_F1 = 0x04
R1016_ENTRY_F2 = 0x08
#: Tail occupies the last this-many bytes of the record content.
R1016_TAIL_SIZE = 0x400
R1016_TAIL_UNBOUND_HI = 0x7F7FFFEE
R1016_TAIL_UNBOUND_LO = 0xFF7FFFEE

# --- Records that carry no per-character information --------------------------------
# Verified identical byte-for-byte across all 9 populated slots of a real save, i.e. they
# are constant tables baked into the client, not character progress.
STATIC_RECORD_IDS: Tuple[int, ...] = (
    RECORD_UNKNOWN_1005,
    RECORD_UNKNOWN_1008,
    RECORD_UNKNOWN_1010,
)

#: Record 1011 is a preallocated table filled with 0xFFFFFFFF separators (65.7% of the
#: payload) + 0x00000000 gaps (33.9%); only ~11 bytes per slot carry anything, and those
#: bytes are a small per-slot fingerprint. Not usable as game data.
FILLER_RECORD_IDS: Tuple[int, ...] = (RECORD_UNKNOWN_1011,)

MAX_RECORD_PAYLOAD = 0x80000
RECORD_HEADER_SIZE = 0x10
RECORD_TRAILER_SIZE = 0x10

_FILETIME_EPOCH = datetime(1601, 1, 1)


@dataclass(frozen=True)
class SlotRecord:
    """One framed record inside a slot payload."""

    record_id: int
    version: int
    marker: int
    header_offset: int
    payload_offset: int
    payload_size: int
    trailer_offset: int

    @property
    def name_cn(self) -> str:
        return RECORD_NAMES_CN.get(self.record_id, f"记录 {self.record_id}")

    @property
    def end_offset(self) -> int:
        return self.trailer_offset + RECORD_TRAILER_SIZE


@dataclass
class RecordChain:
    """Parsed record chain of a single slot payload (all offsets payload-relative)."""

    records: Dict[int, SlotRecord]
    order: List[int]
    payload: bytes
    complete: bool = False

    def __contains__(self, record_id: object) -> bool:
        return record_id in self.records

    def __len__(self) -> int:
        return len(self.records)

    def get(self, record_id: int) -> Optional[SlotRecord]:
        return self.records.get(record_id)

    def record_payload(self, record_id: int) -> Optional[bytes]:
        rec = self.records.get(record_id)
        if rec is None:
            return None
        return self.payload[rec.payload_offset : rec.payload_offset + rec.payload_size]

    def record_content(self, record_id: int) -> Optional[bytes]:
        """Return the record's *content*: ``payload[payload_size] + the 16-byte tail``.

        The bytes after the declared payload size are not a separate "trailer" field --
        they are the tail of the record's own data, and several records overflow into
        them. Verified: record 1008 declares ``payload_size = 0x20`` but its 3rd..6th
        ``(u16, u16)`` pairs sit at content offsets ``0x20``..``0x2C``, i.e. inside those
        16 bytes. Record lengths therefore always fit ``0x14 + n * stride`` against
        ``payload_size + 0x10``; see ``DOC`` section 5.
        """
        rec = self.records.get(record_id)
        if rec is None:
            return None
        end = rec.trailer_offset + RECORD_TRAILER_SIZE
        if end > len(self.payload):
            end = len(self.payload)
        return self.payload[rec.payload_offset : end]

    def trailer_words(self, record_id: int) -> Tuple[int, int, int, int]:
        rec = self.records.get(record_id)
        if rec is None:
            return (0, 0, 0, 0)
        end = len(self.payload)
        if rec.trailer_offset + RECORD_TRAILER_SIZE > end:
            return (0, 0, 0, 0)
        return struct.unpack_from("<4I", self.payload, rec.trailer_offset)

    def intra(self, record_id: int, intra_offset: int) -> int:
        """Translate a record-payload-relative offset into an absolute payload offset."""
        rec = self.records.get(record_id)
        if rec is None or intra_offset < 0 or intra_offset > rec.payload_size:
            return -1
        return rec.payload_offset + intra_offset

    @property
    def versions(self) -> Dict[int, int]:
        return {rid: rec.version for rid, rec in self.records.items()}

    @property
    def total_size(self) -> int:
        if not self.order:
            return 0
        last = self.records[self.order[-1]]
        return last.end_offset


def parse_record_chain(payload: bytes) -> RecordChain:
    """Walk the record chain of a slot payload.

    Lenient by design: a payload holding only the legacy 0x33E10-byte Record 1000 block
    (as produced by ``generate_sample_save``) yields a single-entry chain, and an empty or
    truncated payload yields an empty chain.
    """
    records: Dict[int, SlotRecord] = {}
    order: List[int] = []
    cursor = 0
    limit = len(payload)
    complete = False

    while cursor + RECORD_HEADER_SIZE <= limit:
        marker, record_id, version, size = struct.unpack_from("<4I", payload, cursor)
        if record_id == 0 or size > MAX_RECORD_PAYLOAD:
            break
        payload_offset = cursor + RECORD_HEADER_SIZE
        trailer_offset = payload_offset + size
        if trailer_offset + RECORD_TRAILER_SIZE > limit:
            break
        record = SlotRecord(
            record_id=record_id,
            version=version,
            marker=marker,
            header_offset=cursor,
            payload_offset=payload_offset,
            payload_size=size,
            trailer_offset=trailer_offset,
        )
        if record_id not in records:
            records[record_id] = record
            order.append(record_id)
        cursor = record.end_offset
        complete = True

    return RecordChain(records=records, order=order, payload=payload, complete=complete)


# --- Typed accessors -----------------------------------------------------------------


def _u8(buf: bytes, offset: int) -> int:
    return buf[offset] if 0 <= offset < len(buf) else 0


def _u32(buf: bytes, offset: int) -> int:
    if 0 <= offset and offset + 4 <= len(buf):
        return struct.unpack_from("<I", buf, offset)[0]
    return 0


def _u64(buf: bytes, offset: int) -> int:
    if 0 <= offset and offset + 8 <= len(buf):
        return struct.unpack_from("<Q", buf, offset)[0]
    return 0


def _f32(buf: bytes, offset: int) -> float:
    if 0 <= offset and offset + 4 <= len(buf):
        return struct.unpack_from("<f", buf, offset)[0]
    return 0.0


@dataclass(frozen=True)
class SlotHeader:
    """Record 1001 -- per-slot character profile mirror (also duplicated in USER_DATA010)."""

    steam_id: int
    ng_plus: int
    deaths: int
    playtime_seconds: int
    map_hex: int
    bonfire_spawn_id: int = 0
    last_bonfire_spawn_id: int = 0


@dataclass(frozen=True)
class EquipSlot:
    """A single equipped entry decoded from Record 1006."""

    slot_index: int
    kind: str  # "weapon" | "armor" | "quick"
    raw_id: int  # 0 when empty
    param_id: int
    empty: bool


def read_slot_header(chain: RecordChain) -> Optional[SlotHeader]:
    """Record 1001 -- playtime and map_hex are read from the record trailer."""
    rec = chain.get(RECORD_SLOT_HEADER)
    if rec is None:
        return None
    buf = chain.payload[rec.payload_offset : rec.payload_offset + rec.payload_size]
    if len(buf) < R1001_DEATHS + 4:
        return None
    trailer = chain.trailer_words(RECORD_SLOT_HEADER)
    bonfire_spawn_id = 0
    last_bonfire_spawn_id = 0
    if len(buf) >= R1001_LAST_BONFIRE_OFFSET + 4:
        raw_cur = _u32(buf, R1001_BONFIRE_SPAWN_OFFSET)
        raw_last = _u32(buf, R1001_LAST_BONFIRE_OFFSET)
        bonfire_spawn_id = 0 if raw_cur == 0xFFFFFFFF else raw_cur
        last_bonfire_spawn_id = 0 if raw_last == 0xFFFFFFFF else raw_last
    return SlotHeader(
        steam_id=_u64(buf, R1001_STEAM_ID),
        ng_plus=_u8(buf, R1001_NG_PLUS),
        deaths=_u32(buf, R1001_DEATHS),
        playtime_seconds=trailer[R1001_TRAILER_PLAYTIME],
        map_hex=trailer[R1001_TRAILER_MAP_HEX],
        bonfire_spawn_id=bonfire_spawn_id,
        last_bonfire_spawn_id=last_bonfire_spawn_id,
    )


def read_stats(chain: RecordChain) -> Optional[Dict[str, int]]:
    """Record 1002 core stats, keyed like the legacy OFFSET_* constants."""
    rec = chain.get(RECORD_STATS)
    if rec is None:
        return None
    buf = chain.payload[rec.payload_offset : rec.payload_offset + rec.payload_size]
    if len(buf) < R1002_SKILL_POINTS + 4:
        return None

    hp = _u32(buf, R1002_HP)
    max_hp = 0
    for cand in R1002_MAX_HP:
        val = _u32(buf, cand)
        if 100 <= val <= 5000 and val >= hp:
            max_hp = val
            break
    if max_hp == 0:
        max_hp = hp

    guard = _u32(buf, R1002_GUARD)
    max_guard = 0
    for cand in R1002_MAX_GUARD:
        val = _u32(buf, cand)
        if 50 <= val <= 5000 and val >= guard:
            max_guard = val
            break
    if max_guard == 0:
        max_guard = guard

    return {
        "hp": hp,
        "max_hp": max_hp,
        "guard": guard,
        "max_guard": max_guard,
        "vitality_tier": _u32(buf, R1002_VITALITY_TIER),
        "attack_power": _u8(buf, R1002_ATTACK_POWER),
        "sen": _u32(buf, R1002_SEN),
        "total_sen": _u32(buf, R1002_TOTAL_SEN),
        "gourd_uses": _u8(buf, R1002_GOURD_USES),
        "max_emblems": _u8(buf, R1002_MAX_EMBLEMS),
        "total_skill_points": _u32(buf, R1002_TOTAL_SKILL_POINTS),
        "total_xp": _u32(buf, R1002_TOTAL_XP),
        "current_xp": _u32(buf, R1002_CURRENT_XP),
        "skill_points": _u32(buf, R1002_SKILL_POINTS),
    }


def read_loadout(chain: RecordChain) -> Optional[List[EquipSlot]]:
    """Record 1006 -- equipped weapons, outfits and quick items.

    Slot record stores ``param_id`` only; USER_DATA010 stores the same values OR-ed with
    the type nibble (0x80000000 weapon / 0x90000000 armor / 0x40000000 good).
    """
    rec = chain.get(RECORD_LOADOUT)
    if rec is None:
        return None
    buf = chain.payload[rec.payload_offset : rec.payload_offset + rec.payload_size]
    if len(buf) < R1006_QUICK_ITEMS + R1006_QUICK_ITEM_COUNT * 4:
        return None

    entries: List[EquipSlot] = []

    for i in range(R1006_WEAPON_COUNT):
        raw = _u32(buf, R1006_WEAPONS + i * 4)
        empty = raw == R1006_EMPTY or raw == 0
        entries.append(
            EquipSlot(
                slot_index=i,
                kind="weapon",
                raw_id=0 if empty else raw,
                param_id=0 if empty else (raw & 0x0FFFFFFF),
                empty=empty,
            )
        )
    for i in range(R1006_ARMOR_COUNT):
        raw = _u32(buf, R1006_ARMOR + i * 4)
        empty = raw == R1006_EMPTY or raw == 0
        entries.append(
            EquipSlot(
                slot_index=i,
                kind="armor",
                raw_id=0 if empty else raw,
                param_id=0 if empty else (raw & 0x0FFFFFFF),
                empty=empty,
            )
        )
    for i in range(R1006_QUICK_ITEM_COUNT):
        raw = _u32(buf, R1006_QUICK_ITEMS + i * 4)
        empty = raw == R1006_EMPTY or raw == 0
        entries.append(
            EquipSlot(
                slot_index=i,
                kind="quick",
                raw_id=0 if empty else raw,
                param_id=0 if empty else (raw & 0x0FFFFFFF),
                empty=empty,
            )
        )
    return entries


def read_acquired_goods(chain: RecordChain) -> Optional[List[int]]:
    """Record 1007 -- goods the character has ever obtained.

    Unlike the inventory section, entries here persist after the item is consumed, which
    makes this the most reliable source for boss memories / remnants.
    """
    rec = chain.get(RECORD_ACQUIRED_GOODS)
    if rec is None:
        return None
    buf = chain.payload[rec.payload_offset : rec.payload_offset + rec.payload_size]
    count = _u32(buf, R1007_COUNT)
    if count <= 0 or count > 512:
        return []

    out: List[int] = []
    for i in range(count):
        pos = R1007_ENTRIES + i * R1007_ENTRY_SIZE
        if pos + 4 > len(buf):
            break
        out.append(_u32(buf, pos) & 0x0FFFFFFF)
    return out


def read_world_transform(chain: RecordChain) -> Optional[Dict[str, float]]:
    """Record 1012 -- player world position and facing."""
    rec = chain.get(RECORD_WORLD_TRANSFORM)
    if rec is None:
        return None
    buf = chain.payload[rec.payload_offset : rec.payload_offset + rec.payload_size]
    if len(buf) < R1012_ROT_Y + 4:
        return None
    x = _f32(buf, R1012_POSITION)
    y = _f32(buf, R1012_POSITION + 4)
    z = _f32(buf, R1012_POSITION + 8)
    if abs(x) > 100000 or abs(y) > 100000 or abs(z) > 100000:
        return None
    return {
        "x": x,
        "y": y,
        "z": z,
        "quat_w": _f32(buf, R1012_QUAT_W),
        "rot_y": _f32(buf, R1012_ROT_Y),
        "flag_a": _u32(buf, R1012_FLAG_A),
        "flag_b": _u32(buf, R1012_FLAG_B),
        "chain_index": _u32(buf, R1012_CHAIN_INDEX),
    }


def read_area_table(chain: RecordChain) -> Optional[List[Dict[str, int]]]:
    """Record 1013 -- fixed 32-slot per-area table.

    Returns ``[{"map_id", "live_count"}, ...]`` for entries that carry a non-zero map id,
    in slot order, with the trailing sentinel entry (``0x59000063``) removed.

    **Structure is verified; semantics are only partly known.** ``content = 0x14 +
    32 * 0x208`` is an exact fit on every slot, each entry starts with
    ``[u32 live_count][u32 map_id]``, and ``map_id`` uses the same encoding as record
    1001's trailer word 3 (``map_hex``) -- verified per slot. This is a *fixed-capacity*
    table: all 32 entries are always allocated and only a few carry a map id.

    This is **not** a map-completion list. A 100%-complete save stores only two real
    entries. What ``live_count`` measures is unidentified, hence the neutral name.
    """
    rec = chain.get(RECORD_UNKNOWN_1013)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1013) or b""

    out: List[Dict[str, int]] = []
    for i in range(R1013_ENTRY_COUNT):
        base = R1013_ENTRIES_BASE + i * R1013_ENTRY_SIZE
        if base + 8 > len(buf):
            break
        map_id = _u32(buf, base + R1013_ENTRY_MAP_ID)
        if map_id == 0 or map_id == R1013_SENTINEL_MAP_ID:
            continue
        out.append(
            {
                "map_id": map_id,
                "live_count": _u32(buf, base + R1013_ENTRY_LIVE_COUNT),
            }
        )
    return out


def read_area_catalogue_rows(chain: RecordChain) -> Optional[List[Dict[str, int]]]:
    """Record 1014 -- the fixed 32-slot area catalogue, with the scene id included.

    Returns ``[{"index", "map_id", "scene_id"}, ...]`` for the entries that carry a map id
    (20 of 32 on every save; entries 20..31 are all-zero).

    ``scene_id`` (``+0x08``) is bound 1:1 to the map id and is non-zero only for the area
    the player is in plus its immediate neighbours -- i.e. the currently streamed scene set.
    See the ``R1014_*`` constants for the verified mapping.
    """
    rec = chain.get(RECORD_UNKNOWN_1014)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1014) or b""

    rows: List[Dict[str, int]] = []
    for i in range(R1014_ENTRY_COUNT):
        base = R1014_ENTRIES_BASE + i * R1014_ENTRY_SIZE
        if base + R1014_ENTRY_SCENE_ID + 4 > len(buf):
            break
        map_id = _u32(buf, base + R1014_ENTRY_MAP_ID)
        if map_id == 0:
            continue
        rows.append(
            {
                "index": i,
                "map_id": map_id,
                "scene_id": _u32(buf, base + R1014_ENTRY_SCENE_ID),
            }
        )
    return rows


def read_area_catalogue(chain: RecordChain) -> Optional[List[int]]:
    """Record 1014 -- the fixed 32-slot area catalogue (map ids only).

    ``content = 0x14 + 32 * 0x808`` (exact fit). Same ``[u32 count][u32 map_id]`` entry
    header as record 1013, but here roughly 20 of the 32 entries carry a map id on every
    save, so this is the area catalogue rather than per-slot progress. Verified: the map
    set of record 1013 is a subset of this one.
    """
    rec = chain.get(RECORD_UNKNOWN_1014)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1014) or b""

    out: List[int] = []
    for i in range(R1014_ENTRY_COUNT):
        base = R1014_ENTRIES_BASE + i * R1014_ENTRY_SIZE
        if base + 8 > len(buf):
            break
        map_id = _u32(buf, base + R1014_ENTRY_MAP_ID)
        if map_id == 0:
            continue
        out.append(map_id)
    return out


def read_area_state_count(chain: RecordChain) -> Optional[int]:
    """Record 1015 -- number of live 0x34-byte entity records (count only).

    The count is trustworthy: ``content = 0x14 + 2048 * 0x34`` is a fixed-capacity buffer
    and the live records occupy the prefix ``0x18 + i*0x34``. Verified on all 9 slots --
    the predicted end lands 0-2 bytes past the last non-zero byte. The per-record field
    semantics are still unidentified, so the record bodies are not exposed.
    """
    rec = chain.get(RECORD_UNKNOWN_1015)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1015) or b""
    if len(buf) < R1015_LIVE_COUNT + 4:
        return None
    return _u32(buf, R1015_LIVE_COUNT)


def read_entity_refs(chain: RecordChain) -> Optional[List[Dict[str, int]]]:
    """Record 1016 -- table of 12-byte entity references.

    Returns ``[{"entity_id", "f1", "f2"}, ...]`` in stored order.

    **Structure is verified on all 9 populated slots**; semantics are not.
    ``content = 0x13A28``: ``u32 count`` at ``+0x18``, then ``count`` 12-byte entries at
    ``+0x1C``, then a fixed ``0x400``-byte coordinate tail (see ``read_entity_bounds``).
    The entry area always ends before the tail starts.

    ``entity_id`` values form dense consecutive runs in the Sekiro entity-id space
    (``0x10D07E..0x10D085``, ``0x10F78E..0x10F796``). ``f1`` takes only a few small values
    (0, 0x0A, 0x14) and ``f2`` a few small flag words, so this looks like a per-entity
    state/flags list; their meaning is unidentified, hence the neutral names.
    """
    rec = chain.get(RECORD_UNKNOWN_1016)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1016) or b""
    if len(buf) < R1016_ENTRIES:
        return []

    count = _u32(buf, R1016_COUNT)
    if count <= 0 or count > 4096:
        return []

    out: List[Dict[str, int]] = []
    for i in range(count):
        base = R1016_ENTRIES + i * R1016_ENTRY_SIZE
        if base + R1016_ENTRY_SIZE > len(buf):
            break
        out.append(
            {
                "entity_id": _u32(buf, base + R1016_ENTRY_ID),
                "f1": _u32(buf, base + R1016_ENTRY_F1),
                "f2": _u32(buf, base + R1016_ENTRY_F2),
            }
        )
    return out


def read_entity_bounds(chain: RecordChain) -> Optional[List[float]]:
    """Record 1016 tail -- fixed last ``0x400`` bytes, read as 256 ``f32`` values.

    The tail always occupies exactly the final ``0x400`` bytes of the record content
    (verified on all 9 populated slots). It holds coordinate/bounds data; values equal to
    the sentinels ``0x7F7FFFEE`` / ``0xFF7FFFEE`` mean "unbounded". Its precise meaning is
    unidentified -- it is *not* the player transform (record 1012 covers that).
    """
    rec = chain.get(RECORD_UNKNOWN_1016)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1016) or b""
    if len(buf) < R1016_TAIL_SIZE:
        return None
    tail = buf[len(buf) - R1016_TAIL_SIZE :]
    return list(struct.unpack_from("<%df" % (R1016_TAIL_SIZE // 4), tail, 0))


def read_unlock_ids(chain: RecordChain) -> Optional[List[int]]:
    """Record 1002 -- the ``u32 count`` + ``count`` u32 ids list at ``+0xC8`` / ``+0xCC``.

    **Structure verified:** on all 9 populated slots the bytes between the list end
    (``0xCC + count*4``) and the next known field (HP at ``+0x4D4``) are entirely zero,
    which pins the boundary exactly.

    The ids are a packed/serialised encoding, not plain param ids: observed values include
    ``112094``, ``1110090``, ``5100090``, ``5000000``, ``63111092``. What they enumerate is
    unidentified, so raw values are returned unchanged.
    """
    rec = chain.get(RECORD_STATS)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_STATS) or b""
    if len(buf) < R1002_ID_LIST:
        return []

    count = _u32(buf, R1002_ID_COUNT)
    if count <= 0 or count > 1024:
        return []

    out: List[int] = []
    for i in range(count):
        pos = R1002_ID_LIST + i * 4
        if pos + 4 > len(buf):
            break
        out.append(_u32(buf, pos))
    return out


def read_progress_table(chain: RecordChain) -> Optional[List[Dict[str, int]]]:
    """Record 1002 -- the 8-byte-entry table at content ``+0x658``.

    Returns ``[{"id", "flags"}, ...]`` in stored order, or ``None`` when record 1002 is
    missing.

    **Geometry verified on all 9 populated slots:** the non-zero run that starts at
    ``+0x658`` is an exact multiple of 8 bytes (61 / 63 / 74 / 0 / 0 / 0 / 0 / 0 / 42
    entries) and is immediately followed by zero bytes, which pins both the stride and
    the entry count without needing an explicit count field.

    The three ``u32`` at ``+0x64C`` / ``+0x650`` / ``+0x654`` sit right before the table
    and go to zero exactly when the table is empty, so they belong to it as a header;
    their individual meaning is unidentified.

    Neither field is a plain param id: ``id`` values look like ``0x8C0002B9`` /
    ``0x5E000000`` / ``0xCC000000``, and ``flags`` is a packed bitfield of the form
    ``0x<count>4000<index>`` (e.g. ``0x0140000B``, ``0x0A40000D``). Both are returned raw.
    """
    rec = chain.get(RECORD_STATS)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_STATS) or b""
    if len(buf) <= R1002_TABLE:
        return []

    out: List[Dict[str, int]] = []
    for pos in range(R1002_TABLE, len(buf) - R1002_ENTRY_SIZE + 1, R1002_ENTRY_SIZE):
        entry_id, flags = struct.unpack_from("<II", buf, pos)
        if entry_id == 0 and flags == 0:
            # End of the populated prefix; the rest of the region is zero.
            break
        out.append({"id": entry_id, "flags": flags})
    return out


def read_progress_flags(chain: RecordChain) -> Optional[Dict[str, int]]:
    """Record 1004 -- the two ``u32`` state words at ``+0x18`` / ``+0x1C``.

    Returns ``{"flag_a", "flag_b"}`` where ``0xFFFFFFFF`` means "not populated".

    ``flag_b`` is a low-9-bit flag set on a common ``0x14C`` base (observed values
    ``0x14C`` / ``0x151`` / ``0x156`` / ``0x158``; bits ``0x40`` and ``0x100`` always set).
    The populated/unpopulated split does not track progress -- slot 3 (100 %, 203 deaths)
    and slot 1 (attack 8) both hold ``0x834`` / ``0x156`` while slot 9 (83 deaths) is all
    ``0xFF`` -- so these are state/version markers. Meaning unidentified.
    """
    rec = chain.get(RECORD_PROGRESS_FLAGS)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_PROGRESS_FLAGS) or b""
    if len(buf) < R1004_FLAG_B + 4:
        return None
    return {
        "flag_a": _u32(buf, R1004_FLAG_A),
        "flag_b": _u32(buf, R1004_FLAG_B),
    }


def read_character_fingerprint(chain: RecordChain) -> Optional[Dict[str, int]]:
    """Record 1011 -- the 12 varying bytes, exposed as a raw per-slot fingerprint.

    Record 1011 is otherwise near-static filler (only 12 of its 3084 content bytes differ
    across all 9 populated slots). Those bytes live at ``+0xBE0`` (three ``u32``) and
    ``+0xBF0`` (one small ``u32``). Neither ``u32`` nor ``f32`` nor ``u16`` readings line
    up with any known stat, so only the raw words are returned; the meaning is unidentified.
    """
    rec = chain.get(RECORD_UNKNOWN_1011)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1011) or b""
    if len(buf) < R1011_TAIL_WORD + 4:
        return None
    return {
        "word0": _u32(buf, R1011_FINGERPRINT),
        "word1": _u32(buf, R1011_FINGERPRINT + 4),
        "word2": _u32(buf, R1011_FINGERPRINT + 8),
        "tail": _u32(buf, R1011_TAIL_WORD),
    }


def read_equipped_handles(chain: RecordChain) -> Optional[Dict[str, List[int]]]:
    """Record 1003 -- the array of instance ids for the *currently equipped* items.

    Returns ``{"weapons": [...6 ids], "armor": [...4 ids]}``.

    The array starts at content ``+0x5A014`` and runs to the inventory block at
    ``+0x5A10C``. On all 9 populated slots exactly 10 handles are present, always at
    array indices 33-38 (weapons/prosthetics) and 45-48 (armour). Each handle resolves
    through the gaitem table to the same ``param_id`` that Record 1006 reports for the
    matching slot -- so this array links "what is equipped" to "which instance it is".
    """
    rec = chain.get(RECORD_INVENTORY_BLOCK)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_INVENTORY_BLOCK) or b""
    needed = R1003_EQUIP_HANDLES + (max(R1003_ARMOR_HANDLE_SLOTS) + 1) * 4
    if len(buf) < needed:
        return {"weapons": [], "armor": []}

    def _at(index: int) -> int:
        return _u32(buf, R1003_EQUIP_HANDLES + index * 4)

    return {
        "weapons": [_at(i) for i in R1003_WEAPON_HANDLE_SLOTS],
        "armor": [_at(i) for i in R1003_ARMOR_HANDLE_SLOTS],
    }


def read_gaitem_table(chain: RecordChain) -> Optional[List[Dict[str, int]]]:
    """Record 1003 -- the fixed-capacity equipment-instance (gaitem) table.

    Returns the **populated** entries only, as ``[{"index", "instance_id", "param_word",
    "type_mask", "param_id", "quantity"}, ...]``.

    Verified on all 9 populated slots: the table starts at content ``+0x500`` with a
    ``0x3C`` stride and runs to the inventory block at ``+0x5A10C`` (6127 slots). Every
    slot either is empty (first word ``0`` / ``0xFFFFFFFF``) or holds a real instance whose
    ``instance_id`` is ``0x80800000 | seq`` with a dense ascending ``seq``.

    The second word is a *typed* param word, not a bare id: ``type_mask = param_word &
    0xF0000000`` and ``param_id = param_word & 0x0FFFFFFF``. Observed masks are ``0x00000000``
    (prosthetics/items, e.g. 70000 / 71000 / 73000) and ``0x10000000`` (outfits, e.g.
    100000 / 112000 / 131000 / 141000).
    """
    rec = chain.get(RECORD_INVENTORY_BLOCK)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_INVENTORY_BLOCK) or b""
    if len(buf) < R1003_GAITEM + R1003_GAITEM_STRIDE:
        return []

    out: List[Dict[str, int]] = []
    for i, pos in enumerate(range(R1003_GAITEM, min(R1003_GAITEM_END, len(buf)), R1003_GAITEM_STRIDE)):
        if pos + R1003_GAITEM_STRIDE > len(buf):
            break
        instance_id = _u32(buf, pos + R1003_GAITEM_ID)
        if instance_id in (0, 0xFFFFFFFF):
            continue
        param_word = _u32(buf, pos + R1003_GAITEM_PARAM)
        out.append(
            {
                "index": i,
                "instance_id": instance_id,
                "param_word": param_word,
                "type_mask": param_word & 0xF0000000,
                "param_id": param_word & 0x0FFFFFFF,
                "quantity": _u32(buf, pos + R1003_GAITEM_QTY),
                # Only meaningful for armour entries (type_mask 0x10000000); 0 otherwise.
                "outfit_value": _u32(buf, pos + R1003_GAITEM_OUTFIT_VALUE)
                if (param_word & 0xF0000000) == 0x10000000
                else 0,
            }
        )
    return out


def read_area_state_records(chain: RecordChain) -> Optional[List[Dict[str, object]]]:
    """Record 1015 -- the populated 52-byte entity records, decoded into fields.

    Returns ``[{"index", "seq", "tag", "vectors_a", "vectors_b", "unique", "counter"},
    ...]`` where the two ``vectors_*`` entries are lists of three ``(x, y, z)`` int16
    tuples and ``unique`` / ``counter`` are the trailing words.

    **Field grouping verified on the 77 populated records** (slots 4 / 6 / 7 / 8); see
    ``R1015_SEQ`` for the layout. The vectors are int16 (values above 32767 are negative),
    appear as three back-to-back 3-component groups, and are frequently identical with zero
    components -- the signature of a rotation/basis triple. What they orient is
    unidentified, so the values are returned raw.
    """
    rec = chain.get(RECORD_UNKNOWN_1015)
    if rec is None:
        return None
    buf = chain.record_content(RECORD_UNKNOWN_1015) or b""
    if len(buf) < R1015_RECORDS:
        return []

    count = _u32(buf, R1015_LIVE_COUNT)
    if count <= 0 or count > R1015_CAPACITY:
        return []

    def _vec(off: int) -> List[Tuple[int, int, int]]:
        out: List[Tuple[int, int, int]] = []
        for k in range(3):
            base = off + k * R1015_VECTOR_COMPONENTS * 2
            xyz = struct.unpack_from("<3h", buf, base)
            out.append((int(xyz[0]), int(xyz[1]), int(xyz[2])))
        return out

    records: List[Dict[str, object]] = []
    for i in range(count):
        base = R1015_RECORDS + i * R1015_RECORD_SIZE
        if base + R1015_RECORD_SIZE > len(buf):
            break
        words = struct.unpack_from("<%dH" % R1015_RECORD_U16S, buf, base)
        records.append(
            {
                "index": i,
                "seq": int(words[R1015_SEQ]),
                "tag": int(words[R1015_TAG]),
                "vectors_a": _vec(base + R1015_VECTORS_A * 2),
                "vectors_b": _vec(base + R1015_VECTORS_B * 2),
                "unique": int(words[R1015_UNIQUE]),
                "counter": int(words[R1015_COUNTER]),
            }
        )
    return records


def read_appearance(chain: RecordChain) -> Optional[Dict[str, object]]:
    """Record 1009 -- the ``FACE`` appearance record (colors default to 0x808080FF)."""
    rec = chain.get(RECORD_APPEARANCE)
    if rec is None:
        return None
    buf = chain.payload[rec.payload_offset : rec.payload_offset + rec.payload_size]
    if len(buf) < R1009_PALETTE + 4:
        return None
    has_face_magic = buf[R1009_MAGIC : R1009_MAGIC + 4] == b"FACE"
    palette: List[Tuple[int, int, int, int]] = []
    for i in range(R1009_PALETTE_COUNT):
        pos = R1009_PALETTE + i * R1009_PALETTE_RGBA
        if pos + 4 > len(buf):
            break
        palette.append((buf[pos], buf[pos + 1], buf[pos + 2], buf[pos + 3]))
    return {
        "has_face_magic": has_face_magic,
        "face_slot_count": _u32(buf, R1009_FACE_SLOT_COUNT),
        "face_value": _u32(buf, R1009_FACE_VALUE),
        "palette": palette,
        "is_default_palette": all(c == (0x80, 0x80, 0x80, 0xFF) for c in palette) if palette else False,
    }


def filetime_to_datetime(value: int) -> Optional[datetime]:
    """Convert a Windows FILETIME (100 ns ticks since 1601-01-01 UTC) to naive local time."""
    if value <= 0 or value > 0x2FFFFFFFFFFFFFFF:
        return None
    try:
        return _FILETIME_EPOCH + timedelta(microseconds=value // 10)
    except (OverflowError, ValueError):
        return None


def format_filetime(value: int) -> str:
    """Render a FILETIME as a local ``YYYY-MM-DD HH:MM:SS`` string, or ``-``."""
    dt = filetime_to_datetime(value)
    if dt is None:
        return "-"
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def describe_records(chain: RecordChain) -> List[Tuple[int, int, int, str]]:
    """Return ``(record_id, version, payload_size, name_cn)`` rows for UI / diagnostics."""
    rows: List[Tuple[int, int, int, str]] = []
    for rid in chain.order:
        rec = chain.records[rid]
        rows.append((rec.record_id, rec.version, rec.payload_size, rec.name_cn))
    return rows
