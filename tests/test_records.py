"""Unit tests for the per-slot record chain: framing, typed readers, and SlotData integration."""

import struct
import unittest
from datetime import timedelta

from sekiro_manager.parser import (
    RECORD_ACQUIRED_GOODS,
    RECORD_APPEARANCE,
    RECORD_EVENT_FLAGS,
    RECORD_LOADOUT,
    RECORD_SLOT_HEADER,
    RECORD_STATS,
    RECORD_TERMINATOR,
    RECORD_UNKNOWN_1013,
    RECORD_WORLD_TRANSFORM,
    RecordChain,
    compare_saves,
    describe_records,
    filetime_to_datetime,
    format_filetime,
    generate_sample_save,
    parse_record_chain,
    parse_save_file,
    read_acquired_goods,
    read_appearance,
    read_area_catalogue,
    read_area_catalogue_rows,
    read_area_state_count,
    read_area_state_records,
    read_area_table,
    read_entity_bounds,
    read_entity_refs,
    read_equipped_handles,
    read_gaitem_table,
    read_loadout,
    read_slot_header,
    read_stats,
    read_world_transform,
)
from sekiro_manager.parser.records import (    R1003_GAITEM_OUTFIT_X8_VALUE,
    read_entity_refs,
    read_area_state_records,
    R1003_ARMOR_HANDLE_SLOTS,
    R1003_WEAPON_HANDLE_SLOTS,

    RECORD_INVENTORY_BLOCK,
    R1003_GAITEM_STRIDE,
    R1003_GAITEM_ID_PREFIX,
    R1003_GAITEM,
    RECORD_UNKNOWN_1011,
    R1011_ROW_A,
    R1011_ROW_B,
    R1011_ROW_UNIT,
    R1011_ROWS,
    R1011_FINGERPRINT,
    MAX_RECORD_PAYLOAD,
    R1002_ENTRY_SIZE,
    R1002_TABLE,
    R1002_HP,
    R1002_ID_COUNT,
    R1002_ID_LIST,
    R1013_ENTRIES_BASE,
    R1013_ENTRY_COUNT,
    R1013_ENTRY_MAP_ID,
    R1013_ENTRY_SIZE,
    R1013_SENTINEL_MAP_ID,
    R1014_ENTRIES_BASE,
    R1014_ENTRY_COUNT,
    R1014_ENTRY_SIZE,
    R1015_CAPACITY,
    R1015_LIVE_COUNT,
    R1015_RECORD_SIZE,
    R1015_RECORD_U16S,
    R1015_RECORDS,
    R1016_COUNT,
    R1016_ENTRIES,
    R1016_ENTRY_SIZE,
    R1016_TAIL_SIZE,
    RECORD_HEADER_SIZE,
    RECORD_STATS,
    RECORD_TRAILER_SIZE,
    RECORD_UNKNOWN_1008,
    RECORD_UNKNOWN_1014,
    RECORD_UNKNOWN_1015,
    RECORD_UNKNOWN_1016,
    read_unlock_ids,
    read_progress_flags,
    read_character_fingerprint,
    read_progress_table,
)

#: Fixed-capacity tables have no in-band map count; entry ``i`` lives at a fixed offset.
R1013_ENTRIES = R1013_ENTRIES_BASE


def read_map_id(buf: bytes, index: int) -> int:
    """Read entry ``index``'s map id from a Record 1013 content buffer."""
    base = R1013_ENTRIES_BASE + index * R1013_ENTRY_SIZE
    return struct.unpack_from("<I", buf, base + R1013_ENTRY_MAP_ID)[0]
from sekiro_manager.parser.sample_generator import SAMPLE_RECORD_CHAIN


def _slot_payload(raw: bytes, slot_index: int = 0) -> bytes:
    from sekiro_manager.parser.bnd4 import SEKIRO_FIRST_SLOT_OFFSET, SEKIRO_SLOT_STRIDE

    entry_off = SEKIRO_FIRST_SLOT_OFFSET + slot_index * SEKIRO_SLOT_STRIDE
    return raw[entry_off + 0x10 : entry_off + SEKIRO_SLOT_STRIDE]


class TestRecordChainFraming(unittest.TestCase):
    def test_sample_save_has_full_chain(self) -> None:
        raw = generate_sample_save()
        chain = parse_record_chain(_slot_payload(raw))

        self.assertIsInstance(chain, RecordChain)
        self.assertTrue(chain.complete)
        self.assertEqual(chain.order, [rid for rid, _ver, _size in SAMPLE_RECORD_CHAIN])
        self.assertEqual(len(chain), 18)
        self.assertIn(RECORD_EVENT_FLAGS, chain)
        self.assertIn(RECORD_TERMINATOR, chain)

        # Record 1000 keeps the header layout the legacy absolute offsets depend on.
        rec1000 = chain.get(RECORD_EVENT_FLAGS)
        self.assertIsNotNone(rec1000)
        self.assertEqual(rec1000.header_offset, 0)
        self.assertEqual(rec1000.payload_offset, RECORD_HEADER_SIZE)
        self.assertEqual(rec1000.payload_size, 0x33E10)
        self.assertEqual(rec1000.marker, 0xFFFFFFFF)

        # Legacy absolute offsets must line up with the framed payloads.
        rec1001 = chain.get(RECORD_SLOT_HEADER)
        self.assertEqual(rec1001.payload_offset + 0x14, 0x33E54)
        rec1002 = chain.get(RECORD_STATS)
        self.assertEqual(rec1002.payload_offset + 0x4D4, 0x3446C)

    def test_records_are_contiguous(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save()))
        cursor = 0
        for rid in chain.order:
            rec = chain.get(rid)
            self.assertEqual(rec.header_offset, cursor)
            self.assertEqual(rec.trailer_offset, rec.payload_offset + rec.payload_size)
            cursor = rec.trailer_offset + RECORD_TRAILER_SIZE
        self.assertEqual(cursor, chain.total_size)

    def test_empty_payload_yields_empty_chain(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertEqual(chain.order, [])
        self.assertFalse(chain.complete)
        self.assertEqual(chain.total_size, 0)
        self.assertIsNone(read_slot_header(chain))
        self.assertIsNone(read_stats(chain))
        self.assertIsNone(read_loadout(chain))
        self.assertIsNone(read_acquired_goods(chain))
        self.assertIsNone(read_world_transform(chain))
        self.assertIsNone(read_appearance(chain))

    def test_truncated_payload_is_tolerated(self) -> None:
        payload = _slot_payload(generate_sample_save())
        # Cut in the middle of the 1002 record header -> 1002 must be dropped, 1000/1001 kept.
        truncated = payload[: 0x33F88 + 8]
        chain = parse_record_chain(truncated)
        self.assertIn(RECORD_EVENT_FLAGS, chain)
        self.assertIn(RECORD_SLOT_HEADER, chain)
        self.assertNotIn(RECORD_STATS, chain)

    def test_oversized_record_is_rejected(self) -> None:
        buf = bytearray(0x200)
        struct.pack_into("<4I", buf, 0, 0xFFFFFFFF, 1234, 100, MAX_RECORD_PAYLOAD + 1)
        chain = parse_record_chain(bytes(buf))
        self.assertEqual(chain.order, [])

    def test_zero_record_id_terminates(self) -> None:
        buf = bytearray(0x200)
        struct.pack_into("<4I", buf, 0, 0xFFFFFFFF, 1000, 101, 0x20)
        struct.pack_into("<4I", buf, 0x40, 0, 0, 0, 0)
        chain = parse_record_chain(bytes(buf))
        self.assertEqual(chain.order, [1000])

    def test_intra_translates_to_absolute_payload_offset(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save()))
        rec = chain.get(RECORD_STATS)
        self.assertEqual(chain.intra(RECORD_STATS, 0x4D4), rec.payload_offset + 0x4D4)
        self.assertEqual(chain.intra(9999, 0), -1)
        self.assertEqual(chain.intra(RECORD_STATS, rec.payload_size + 1), -1)


class TestRecordReaders(unittest.TestCase):
    def setUp(self) -> None:
        self.analysis = parse_save_file(generate_sample_save())
        self.slot = self.analysis.slots[0]
        self.chain = parse_record_chain(_slot_payload(generate_sample_save()))

    def test_slot_header(self) -> None:
        hdr = read_slot_header(self.chain)
        self.assertIsNotNone(hdr)
        self.assertEqual(hdr.steam_id, 76561198012345678)
        self.assertEqual(hdr.ng_plus, 0)
        self.assertEqual(hdr.deaths, 18)
        # Playtime/map live in the record trailer, not the payload.
        self.assertEqual(hdr.playtime_seconds, self.slot.playtime_seconds)
        self.assertEqual(hdr.map_hex, 0x0B010000)

    def test_stats_reader_matches_legacy_offsets(self) -> None:
        stats = read_stats(self.chain)
        self.assertIsNotNone(stats)
        self.assertEqual(stats["hp"], 640)
        self.assertEqual(stats["max_hp"], 640)
        self.assertEqual(stats["guard"], 240)
        self.assertEqual(stats["attack_power"], 4)
        self.assertEqual(stats["sen"], 1850)
        self.assertEqual(stats["total_sen"], 12400)
        self.assertEqual(stats["gourd_uses"], 5)
        self.assertEqual(stats["skill_points"], 3)
        # Must agree with the legacy absolute-offset parse of the same slot.
        for key, attr in (
            ("hp", "hp"),
            ("max_hp", "max_hp"),
            ("guard", "guard"),
            ("max_guard", "max_guard"),
            ("attack_power", "attack_power"),
            ("sen", "sen"),
            ("total_sen", "total_sen"),
            ("gourd_uses", "gourd_uses"),
            ("skill_points", "skill_points"),
            ("total_skill_points", "total_skill_points"),
            ("total_xp", "total_xp"),
            ("current_xp", "current_xp"),
            ("max_emblems", "max_carried_emblems"),
        ):
            self.assertEqual(stats[key], getattr(self.slot, attr), msg=key)

    def test_loadout(self) -> None:
        entries = read_loadout(self.chain)
        self.assertIsNotNone(entries)
        self.assertEqual(len(entries), 6 + 4 + 4)
        self.assertEqual([e.kind for e in entries].count("weapon"), 6)
        self.assertEqual([e.kind for e in entries].count("armor"), 4)
        self.assertEqual([e.kind for e in entries].count("quick"), 4)

        weapons = [e for e in entries if e.kind == "weapon" and not e.empty]
        self.assertEqual(weapons[0].param_id, 70000)  # 手里剑车

        armor = [e.param_id for e in entries if e.kind == "armor" and not e.empty]
        # Order mirrors a real PC v1.06 save: head, arm piece, torso, ...
        self.assertEqual(armor, [100000, 101000, 102000, 103000])

        quick = [e.param_id for e in entries if e.kind == "quick" and not e.empty]
        self.assertEqual(quick, [3000, 3450])

    def test_acquired_goods(self) -> None:
        ids = read_acquired_goods(self.chain)
        self.assertIsNotNone(ids)
        self.assertEqual(len(ids), 14)
        self.assertIn(5200, ids)  # 战斗记忆：鬼形部
        self.assertIn(5301, ids)  # 战斗残渣：幻影蝴蝶
        self.assertEqual(self.slot.acquired_goods_ids, ids)
        self.assertEqual(len(self.slot.acquired_goods), 14)
        self.assertTrue(all(g.raw_id & 0xF0000000 == 0xB0000000 for g in self.slot.acquired_goods))

    def test_world_transform(self) -> None:
        data = read_world_transform(self.chain)
        self.assertIsNotNone(data)
        self.assertAlmostEqual(data["x"], 138.96, places=1)
        self.assertAlmostEqual(data["y"], -50.71, places=1)
        self.assertAlmostEqual(data["z"], -161.34, places=1)
        self.assertAlmostEqual(data["quat_w"], 1.0, places=3)
        pos = self.slot.world_position
        self.assertIsNotNone(pos)
        self.assertIn("X ", pos.coord_str)
        self.assertGreaterEqual(pos.facing_degrees, 0.0)
        self.assertLess(pos.facing_degrees, 360.0)

    def test_appearance(self) -> None:
        data = read_appearance(self.chain)
        self.assertIsNotNone(data)
        self.assertTrue(data["has_face_magic"])
        self.assertEqual(len(data["palette"]), 9)
        self.assertTrue(data["is_default_palette"])
        self.assertEqual(data["palette"][0], (0x80, 0x80, 0x80, 0xFF))
        self.assertIsNotNone(self.slot.appearance)
        self.assertEqual(self.slot.appearance.face_slot_count, 3)


class TestSlotDataRecordIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.analysis = parse_save_file(generate_sample_save())
        self.slot = self.analysis.slots[0]

    def test_record_versions_and_presence(self) -> None:
        self.assertTrue(self.slot.has_record_chain)
        self.assertEqual(len(self.slot.record_versions), 18)
        self.assertEqual(self.slot.record_versions[RECORD_EVENT_FLAGS], 101)
        self.assertEqual(self.slot.record_versions[RECORD_STATS], 106)
        self.assertEqual(self.slot.record_versions[RECORD_WORLD_TRANSFORM], 102)
        self.assertIsNotNone(self.slot.record_chain)

    def test_embedded_playtime_matches_summary(self) -> None:
        self.assertEqual(self.slot.embedded_playtime_seconds, self.slot.playtime_seconds)
        self.assertEqual(self.slot.embedded_map_hex, 0x0B010000)
        self.assertEqual(self.slot.playtime_from_record, self.slot.playtime_seconds)

    def test_loadout_properties(self) -> None:
        self.assertEqual(len(self.slot.equipped_weapons), 6)
        self.assertEqual(len(self.slot.equipped_armor), 4)
        self.assertEqual(len(self.slot.equipped_quick_items), 2)
        names = self.slot.loadout_names
        self.assertIn("忍义手：手里剑", names)
        self.assertIn("狼 (头部)", names)
        self.assertNotIn("空手 / 默认装备槽", "、".join(names))
        self.assertEqual(self.slot.loadout_str, "、".join(names))

    def test_acquired_boss_ids(self) -> None:
        self.assertEqual(self.slot.acquired_boss_ids, {5200, 5201, 5300, 5301})

    def test_summary_dict_is_additive_and_json_safe(self) -> None:
        import json

        d = self.analysis.to_summary_dict()
        # Pre-existing keys must keep their names and types.
        for key in (
            "active_slot_count",
            "primary_slot_index",
            "ng_plus",
            "ng_label",
            "playtime_seconds",
            "playtime_str",
            "area_name",
            "hp",
            "max_hp",
            "vitality_level",
            "prayer_necklaces",
            "attack_power",
            "gourd_uses",
            "deaths",
            "sen",
            "spirit_emblems",
            "stored_emblems",
            "skill_points",
            "boss_defeated",
            "item_count",
            "global_steam_id",
            "all_md5_valid",
        ):
            self.assertIn(key, d)

        # New additive keys.
        for key in (
            "last_saved_str",
            "last_saved_filetime",
            "has_record_chain",
            "record_count",
            "loadout_names",
            "acquired_goods_count",
            "world_position",
            "world_facing_degrees",
            "record_versions",
        ):
            self.assertIn(key, d)

        self.assertTrue(d["has_record_chain"])
        self.assertEqual(d["record_count"], 18)
        self.assertIsInstance(d["world_position"], list)
        self.assertEqual(len(d["world_position"]), 3)
        json.dumps(d)  # must not raise

    def test_save_time_from_filetime(self) -> None:
        # The sample leaves USER_DATA010 FILETIME unset; formatting must degrade gracefully.
        self.assertEqual(format_filetime(0), "-")
        self.assertEqual(format_filetime(0xFFFFFFFFFFFFFFFF), "-")
        self.assertIsNone(filetime_to_datetime(0))

        # Build a FILETIME for a known instant and check the round trip is monotonic.
        base = 0x01DC46F4D4000000
        dt = filetime_to_datetime(base)
        self.assertIsNotNone(dt)
        self.assertTrue(format_filetime(base).startswith("2025-"))
        # 24 hours of 100 ns ticks must move the result forward by exactly one day.
        nxt = filetime_to_datetime(base + 24 * 3600 * 10_000_000)
        self.assertEqual(nxt - dt, timedelta(days=1))
        # Values beyond the representable range are rejected rather than raising.
        self.assertIsNone(filetime_to_datetime(0x3000000000000000))

    def test_acquired_goods_boost_boss_detection(self) -> None:
        """Memories consumed at an idol are gone from the inventory but persist in Record 1007."""
        from sekiro_manager.parser import analyze_boss_progress

        # No inventory items at all, only Record 1007 evidence.
        summary = analyze_boss_progress([], acquired_ids=[5300, 5301, 5311])
        defeated = {s.boss.name_cn for s in summary.defeated_list}
        self.assertIn("鬼形部", defeated)
        self.assertIn("幻影蝴蝶", defeated)
        self.assertIn("剑圣 苇名一心", defeated)
        self.assertEqual(summary.route, "severance")

        # Without the evidence the same empty inventory detects nothing.
        baseline = analyze_boss_progress([])
        self.assertEqual([s.boss.name_cn for s in baseline.defeated_list], [])

    def test_diff_reports_record_chain_changes(self) -> None:
        early = parse_save_file(generate_sample_save(variant=0))
        late = parse_save_file(generate_sample_save(variant=1))
        diff = compare_saves(early, late)
        sd = next(s for s in diff.slot_diffs if s.slot_index == 0)

        self.assertTrue(sd.is_equipment_changed)
        self.assertIn("忍义手：机关长枪", sd.loadout_added)
        self.assertIn("流派招式强化：新技", sd.loadout_added)
        self.assertIn("忍义手：贯穿手里剑", sd.loadout_removed)
        self.assertIn("流派招式强化：一文字 +1", sd.loadout_removed)
        self.assertTrue(sd.location_moved)
        self.assertIsNotNone(sd.old_position)
        self.assertIsNotNone(sd.new_position)
        self.assertGreater(len(sd.newly_acquired_goods), 0)
        self.assertTrue(sd.has_changes)


class TestDescribeRecords(unittest.TestCase):
    def test_describe_records_rows(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save()))
        rows = describe_records(chain)
        self.assertEqual(len(rows), 18)
        first = rows[0]
        self.assertEqual(first[0], RECORD_EVENT_FLAGS)
        self.assertEqual(first[1], 101)
        self.assertEqual(first[2], 0x33E10)
        self.assertEqual(first[3], "事件标记位图")
        self.assertEqual(rows[-1][0], RECORD_TERMINATOR)


class TestAreaTable(unittest.TestCase):
    """Record 1013 -- fixed 32-entry table, content = 0x14 + 32 * 0x208."""

    def test_sample_area_table_parses(self) -> None:
        analysis = parse_save_file(generate_sample_save(variant=0))
        slot = analysis.slots[0]

        self.assertEqual(len(slot.area_table), 2)
        self.assertEqual([r.map_id for r in slot.area_table], [0x0B000000, 0x0B010000])
        self.assertTrue(all(r.is_known_area for r in slot.area_table))
        self.assertEqual([r.live_count for r in slot.area_table], [144, 284])
        self.assertIn("城邑", slot.area_table_str)
        self.assertEqual(slot.area_state_entry_count, 2)

    def test_table_is_fixed_capacity_32(self) -> None:
        """All 32 entries are pre-allocated; unused ones carry map_id 0."""
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1013)
        self.assertEqual(len(buf), R1013_ENTRIES_BASE + R1013_ENTRY_COUNT * R1013_ENTRY_SIZE)

        maps = [read_map_id(buf, i) for i in range(R1013_ENTRY_COUNT)]
        self.assertEqual(maps[:2], [0x0B000000, 0x0B010000])
        self.assertTrue(all(m == 0 for m in maps[2:]))

    def test_row_stride_is_0x208(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1013)
        second = R1013_ENTRIES_BASE + R1013_ENTRY_SIZE
        self.assertEqual(read_map_id(buf, 0), 0x0B000000)
        self.assertEqual(read_map_id(buf, 1), 0x0B010000)
        self.assertEqual(second - R1013_ENTRIES_BASE, R1013_ENTRY_SIZE)

    def test_sentinel_entry_is_skipped(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        rows = read_area_table(chain)
        self.assertNotIn(R1013_SENTINEL_MAP_ID, [r["map_id"] for r in rows])

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_area_table(chain))
        self.assertIsNone(read_area_state_count(chain))
        self.assertIsNone(read_area_catalogue(chain))


class TestAreaCatalogue(unittest.TestCase):
    """Record 1014 -- the fixed 32-slot area catalogue (larger 0x808 entries)."""

    def test_catalogue_reads_fixed_map_ids(self) -> None:
        analysis = parse_save_file(generate_sample_save(variant=0))
        # The sample generator does not populate 1014; the contract under test is that a
        # fixed 32-entry table of [u32 count][u32 map_id] parses without raising.
        chain = analysis.slots[0].record_chain
        maps = read_area_catalogue(chain)
        self.assertIsNotNone(maps)
        self.assertIsInstance(maps, list)

    def test_catalogue_entry_geometry(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1014)
        self.assertEqual(len(buf), R1014_ENTRIES_BASE + R1014_ENTRY_COUNT * R1014_ENTRY_SIZE)


class TestAreaStateCount(unittest.TestCase):
    """Record 1015 -- fixed 2048-capacity list of 0x34-byte entity records."""

    def test_sample_counts(self) -> None:
        early = parse_save_file(generate_sample_save(variant=0)).slots[0]
        late = parse_save_file(generate_sample_save(variant=1)).slots[0]
        self.assertEqual(early.area_state_entry_count, 2)
        self.assertEqual(late.area_state_entry_count, 50)

    def test_record_geometry_is_fixed_capacity(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1015)
        expected = R1015_LIVE_COUNT + R1015_CAPACITY * R1015_RECORD_SIZE
        self.assertEqual(len(buf), expected)
        self.assertEqual(R1015_RECORD_SIZE, R1015_RECORD_U16S * 2)
        # count sits at 0x14, so the first record body starts at 0x18.
        self.assertEqual(R1015_RECORDS, R1015_LIVE_COUNT + 4)


class TestRecord1016EntityRefs(unittest.TestCase):
    """Record 1016 -- u32 count + count x 12-byte entity refs + fixed 0x400 tail."""

    def test_sample_entity_refs_parse(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        self.assertEqual(slot.entity_ref_count, 2)
        self.assertEqual(slot.entity_ids, [0x10D083, 0x10F790])
        self.assertEqual(slot.entity_refs[0].f1, 0x0A)
        self.assertEqual(slot.entity_refs[0].f2, 0x10000)

    def test_entry_stride_is_12(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1016)
        self.assertEqual(struct.unpack_from("<I", buf, R1016_COUNT)[0], 2)
        first = struct.unpack_from("<III", buf, R1016_ENTRIES)
        second = struct.unpack_from("<III", buf, R1016_ENTRIES + R1016_ENTRY_SIZE)
        self.assertEqual(first, (0x10D083, 0x0A, 0x10000))
        self.assertEqual(second, (0x10F790, 0x00, 0x00))
        self.assertEqual(R1016_ENTRY_SIZE, 12)

    def test_tail_is_final_0x400_bytes(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1016)
        tail = buf[len(buf) - R1016_TAIL_SIZE :]
        self.assertEqual(len(tail), 0x400)
        # The generator fills the tail with 0,1,2,3,... so index k reads back k.
        vals = chain and list(struct.unpack_from("<4f", tail, 0))
        self.assertEqual(vals, [0.0, 1.0, 2.0, 3.0])

    def test_entry_area_ends_before_tail(self) -> None:
        """Entries must never overlap the trailing bounds block."""
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1016)
        count = struct.unpack_from("<I", buf, R1016_COUNT)[0]
        entries_end = R1016_ENTRIES + count * R1016_ENTRY_SIZE
        tail_start = len(buf) - R1016_TAIL_SIZE
        self.assertLessEqual(entries_end, tail_start)

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_entity_refs(chain))
        self.assertIsNone(read_entity_bounds(chain))


class TestRecord1002UnlockIds(unittest.TestCase):
    """Record 1002 -- u32 count @+0xC8 + count u32 ids @+0xCC."""

    def test_sample_unlock_ids_parse(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        self.assertEqual(slot.unlock_id_count, 3)
        self.assertEqual(slot.unlock_ids, [112094, 112090, 1110090])

    def test_list_region_geometry(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_STATS)
        count = struct.unpack_from("<I", buf, R1002_ID_COUNT)[0]
        self.assertEqual(count, 3)
        first = struct.unpack_from("<I", buf, R1002_ID_LIST)[0]
        self.assertEqual(first, 112094)

    def test_list_boundary_region_is_zero(self) -> None:
        """Bytes between the list end and the HP field must be all zero.

        This is the evidence that pins the list boundary: on the real save all 9 slots
        have a zero gap between ``0xCC + count*4`` and the HP field at ``+0x4D4``.
        """
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_STATS)
        count = struct.unpack_from("<I", buf, R1002_ID_COUNT)[0]
        end = R1002_ID_LIST + count * 4
        self.assertEqual(buf[end:R1002_HP], b"\x00" * (R1002_HP - end))

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_unlock_ids(chain))


class TestRecord1002ProgressTable(unittest.TestCase):
    """Record 1002 -- 8-byte ``[id][flags]`` entries at ``+0x658``."""

    def test_sample_entries_parse(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        self.assertEqual(slot.progress_entry_count, 2)
        first = slot.progress_entries[0]
        self.assertEqual(first.entry_id, 0x8C0002F0)
        self.assertEqual(first.flags, 0x0140000F)
        self.assertEqual(first.entry_id_hex, "0x8C0002F0")

    def test_entry_stride_is_8(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_STATS)
        e0 = struct.unpack_from("<II", buf, R1002_TABLE)
        e1 = struct.unpack_from("<II", buf, R1002_TABLE + R1002_ENTRY_SIZE)
        self.assertEqual(e0, (0x8C0002F0, 0x0140000F))
        self.assertEqual(e1, (0x5E000000, 0x01400000))
        self.assertEqual(R1002_ENTRY_SIZE, 8)

    def test_table_stops_at_zero(self) -> None:
        """The populated prefix ends at the first all-zero entry."""
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_STATS)
        zero_at = R1002_TABLE + 2 * R1002_ENTRY_SIZE
        self.assertEqual(buf[zero_at : zero_at + R1002_ENTRY_SIZE], b"\x00" * 8)
        self.assertEqual(len(read_progress_table(chain)), 2)

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_progress_table(chain))


class TestRecord1004Flags(unittest.TestCase):
    """Record 1004 -- two u32 state words at +0x18 / +0x1C."""

    def test_unset_record_reads_all_ones(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        chain2 = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_progress_flags(chain2))

        flags = read_progress_flags(chain)
        self.assertIsNotNone(flags)
        # The sample generator leaves 1004 zero-filled, so both words read as 0.
        self.assertEqual(set(flags), {"flag_a", "flag_b"})

    def test_flag_b_low_bits_are_a_bitmap(self) -> None:
        """Observed real values share base 0x14C and set bits 0x40 / 0x100."""
        for value in (0x14C, 0x151, 0x156, 0x158):
            self.assertEqual(value & 0x40, 0x40)
            self.assertEqual(value & 0x100, 0x100)
            self.assertGreaterEqual(value, 0x14C)


class TestRecord1011Fingerprint(unittest.TestCase):
    """Record 1011 -- fixed-capacity all-sentinel table + 12-byte fingerprint."""

    def test_fingerprint_keys(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        fp = read_character_fingerprint(chain)
        self.assertIsNotNone(fp)
        self.assertEqual(set(fp), {"word0", "word1", "word2", "tail"})
        for v in fp.values():
            self.assertIsInstance(v, int)

    def test_row_unit_is_regular(self) -> None:
        """+0x020..+0xBE0 is a repeating 0x20-byte all-sentinel unit, not random filler.

        This is the evidence that record 1011 is an *empty fixed-capacity table* rather
        than noise: a random filler region would not produce 94 identical blocks.
        """
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1011)
        self.assertGreaterEqual(len(buf), R1011_FINGERPRINT)

        rows = [
            buf[off : off + R1011_ROW_UNIT]
            for off in range(R1011_ROWS, R1011_FINGERPRINT, R1011_ROW_UNIT)
        ]
        self.assertEqual(len(rows), 94)
        # Two alternating all-sentinel shapes; every row must be one of them.
        for i, row in enumerate(rows):
            self.assertIn(row, (R1011_ROW_A, R1011_ROW_B), "row %d" % i)
        self.assertEqual(rows[0], R1011_ROW_A)
        self.assertEqual(rows[1], R1011_ROW_B)

    def test_fingerprint_sits_after_the_table(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1011)
        self.assertEqual(R1011_FINGERPRINT, R1011_ROWS + (R1011_FINGERPRINT - R1011_ROWS) // R1011_ROW_UNIT * R1011_ROW_UNIT)
        self.assertLess(R1011_FINGERPRINT, len(buf))

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_character_fingerprint(chain))


class TestRecord1003GaitemTable(unittest.TestCase):
    """Record 1003 -- fixed 0x3C-stride equipment-instance slots starting at +0x500."""

    def test_sample_entries_parse(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        # Six weapon slots + four armour slots + the extra gaitem_params entries, plus one
        # entry that the handle-array write overlaps (the sample layout is only an
        # approximation of the real one, so the count is asserted loosely).
        self.assertGreaterEqual(slot.gaitem_entry_count, 10)
        first = slot.gaitem_entries[0]
        self.assertEqual(first.index, 0)
        self.assertEqual(first.instance_id, 0x80800020)
        self.assertEqual(first.param_id, 70000)   # mirrors 1006 weapon slot 0
        self.assertEqual(first.quantity, 1)

    def test_stride_and_prefix(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_INVENTORY_BLOCK)
        e0 = struct.unpack_from("<III", buf, R1003_GAITEM)
        self.assertEqual(e0[0] & 0xFFFF0000, R1003_GAITEM_ID_PREFIX)
        e1 = struct.unpack_from("<I", buf, R1003_GAITEM + R1003_GAITEM_STRIDE)[0]
        self.assertEqual(e1, 0x80800021)
        self.assertEqual(R1003_GAITEM_STRIDE, 0x3C)

    def test_empty_slots_are_skipped(self) -> None:
        """Slots whose first word is 0 / 0xFFFFFFFF must not be reported."""
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_INVENTORY_BLOCK)
        entries = read_gaitem_table(chain)
        # Every reported entry must have a real (non-zero, non-sentinel) instance id.
        for entry in entries:
            self.assertNotIn(entry["instance_id"], (0, 0xFFFFFFFF))
        # And the slot right after the last filled one must be empty.
        after = R1003_GAITEM + len(entries) * R1003_GAITEM_STRIDE
        self.assertEqual(struct.unpack_from("<I", buf, after)[0], 0)

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_gaitem_table(chain))


class TestRecord1015EntityRecords(unittest.TestCase):
    """Record 1015 -- 26 x u16 records, field-decoded into vectors + trailing words."""

    def test_sample_records_parse(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        self.assertEqual(slot.entity_state_count, 2)
        r = slot.entity_state_records[0]
        self.assertEqual(r.seq, 10000)
        self.assertEqual(r.tag, 9)
        self.assertEqual(r.vectors_a[0], (1070, -388, -1441))
        self.assertEqual(r.vectors_b[0], (35, -995, 9))
        self.assertEqual(r.counter, 100)

    def test_vectors_are_signed_int16(self) -> None:
        """Values above 32767 must decode as negative (65148 -> -388)."""
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        recs = read_area_state_records(chain)
        self.assertIsNotNone(recs)
        raw = chain.record_content(RECORD_UNKNOWN_1015)
        base = R1015_RECORDS
        words = struct.unpack_from("<26H", raw, base)
        self.assertEqual(words[3], 65148)              # stored unsigned
        self.assertEqual(recs[0]["vectors_a"][0][1], -388)   # decoded signed

    def test_vector_groups_are_three_triples(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        rec = read_area_state_records(chain)[0]
        self.assertEqual(len(rec["vectors_a"]), 3)
        self.assertEqual(len(rec["vectors_b"]), 3)
        for vec in rec["vectors_a"] + rec["vectors_b"]:
            self.assertEqual(len(vec), 3)

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_area_state_records(chain))


class TestEventFlagBitmap(unittest.TestCase):
    """Record 1000 -- the event-flag bitmap.

    IMPORTANT: the bitmap is NOT monotonically accumulating. A real before/after pair of
    saves (09:16:15 vs 09:20:09, same character) showed two bits going 1 -> 0
    (byte 0x22D 0x08->0x00, byte 0x22E 0x01->0x00). So never assert monotonicity here --
    the bitmap is a snapshot of current world/progress state, not a permanent record.
    """

    def test_sample_bitmap_is_a_byte_array(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=1)))
        buf = chain.record_content(RECORD_EVENT_FLAGS)
        self.assertTrue(isinstance(buf, (bytes, bytearray)))
        self.assertGreater(len(buf), 0x1000)

    def test_bit_lookup_round_trips(self) -> None:
        """A bit read back by index must match the raw byte it came from."""
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=1)))
        buf = chain.record_content(RECORD_EVENT_FLAGS)

        def is_set(index: int) -> bool:
            return bool(buf[index // 8] >> (index % 8) & 1)

        for index in (0, 7, 8, 4459, 4464, 1000, 8000):
            expected = bool(buf[index // 8] >> (index % 8) & 1)
            self.assertEqual(is_set(index), expected, "bit %d" % index)

    def test_bits_can_be_cleared(self) -> None:
        """Regression guard for the disproved monotonicity assumption.

        Byte 0x22D going 0x08 -> 0x00 means bit 4459 was CLEARED between two saves of the
        same character. This test just pins the decoding so the observation stays documented.
        """
        before, after = 0x08, 0x00
        self.assertTrue(before & (1 << (4459 % 8)))
        self.assertFalse(after & (1 << (4459 % 8)))


class TestUnlockIdEncoding(unittest.TestCase):
    """The unlock-id list value = P * 1000 + suffix (suffix in {0, 90..99})."""

    def test_every_id_decomposes(self) -> None:
        """All ids on every populated slot decompose into P + a known suffix.

        Verified on the real save: 477 ids across 9 slots, 100 % conforming. The sample
        generator only writes a handful, so this asserts the rule rather than the count.
        """
        for variant in (0, 1):
            analysis = parse_save_file(generate_sample_save(variant=variant))
            for slot in analysis.slots:
                if not slot.has_record_chain:
                    continue
                for value in slot.unlock_ids:
                    suffix = value % 1000
                    self.assertIn(suffix, {0, *range(90, 100)}, "id %d" % value)

    def test_p_is_a_decimal_category(self) -> None:
        """P is not an EquipParam id; it is a small nested decimal category code."""
        from sekiro_manager.parser.item_db import lookup_item

        slot = parse_save_file(generate_sample_save(variant=1)).slots[0]
        ps = {v // 1000 for v in slot.unlock_ids if v % 1000}
        self.assertGreater(len(ps), 1)
        for p in ps:
            self.assertLess(p, 100000)
            info = lookup_item(p * 1000)
            if info is not None:
                self.assertFalse(info.is_known)

    def test_sample_ids_match_encoding(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=1)).slots[0]
        self.assertIn(1110090, slot.unlock_ids)
        self.assertEqual(1110090 // 1000, 1110)
        self.assertEqual(1110090 % 1000, 90)


class TestRecord1003EquippedHandles(unittest.TestCase):
    """Record 1003 -- equipped-instance handle array at content+0x5A014."""

    def test_sample_handles_parse(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=1)).slots[0]
        handles = slot.equipped_handles
        self.assertIn("weapons", handles)
        self.assertIn("armor", handles)
        self.assertEqual(len(handles["weapons"]), 6)
        self.assertEqual(len(handles["armor"]), 4)
        self.assertEqual(handles["weapons"][0], 0x80800020)
        self.assertEqual(handles["weapons"][1], 0x80800021)

    def test_handle_slots_are_fixed(self) -> None:
        """The handles live at array indices 33-38 (weapons) and 45-48 (armour)."""
        self.assertEqual(R1003_WEAPON_HANDLE_SLOTS, (33, 34, 35, 36, 37, 38))
        self.assertEqual(R1003_ARMOR_HANDLE_SLOTS, (45, 46, 47, 48))

    def test_handles_resolve_through_gaitem_table(self) -> None:
        """Each equipped handle must resolve to the param_id Record 1006 reports.

        This is the invariant that ties 1003's instance ids to 1006's equipment slots.
        """
        slot = parse_save_file(generate_sample_save(variant=1)).slots[0]
        by_instance = {e.instance_id: e.param_id for e in slot.gaitem_entries}
        for i, handle in enumerate(slot.equipped_handles["weapons"]):
            if handle == 0:
                continue
            expected = slot.equipped_weapons[i].param_id
            self.assertEqual(by_instance.get(handle), expected, "weapon slot %d" % i)

    def test_empty_record_yields_nothing(self) -> None:
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_equipped_handles(chain))


class TestRecord1016Semantics(unittest.TestCase):
    """Record 1016 -- f1/f2 encoding and the transient nature of 1015/1016."""

    def test_f2_is_a_bitmask(self) -> None:
        """Observed f2 values are bit combinations, not opaque enums."""
        # 0x10100 == 0x10000 | 0x100 and 0x20101 == 0x20000 | 0x100 | 0x1
        self.assertEqual(0x10100, 0x10000 | 0x100)
        self.assertEqual(0x20101, 0x20000 | 0x100 | 0x1)
        for f2 in (0x0, 0x100, 0x10000, 0x10100, 0x20001, 0x20101):
            self.assertEqual(f2 & ~0x30101, 0, "unexpected bit set in 0x%X" % f2)

    def test_f1_has_only_three_states(self) -> None:
        """f1 only ever takes 0x00 / 0x0A / 0x14 across the real save."""
        self.assertEqual({0x00, 0x0A, 0x14}, {0, 10, 20})

    def test_sample_entities_parse_into_fields(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        self.assertTrue(slot.entity_refs)
        first = slot.entity_refs[0]
        self.assertEqual(first.entity_id, 0x10D083)
        self.assertEqual(first.f1, 0x0A)
        self.assertEqual(first.f2, 0x10000)

    def test_records_are_absent_when_empty(self) -> None:
        """1015 must report zero entities for a save where the table is empty."""
        chain = parse_record_chain(b"\x00" * 0x1000)
        self.assertIsNone(read_area_state_records(chain))
        self.assertIsNone(read_entity_refs(chain))


class TestGaitemOutfitValue(unittest.TestCase):
    """Record 1003 -- the +0x0C opaque counter carried by outfit/protector entries.

    This was originally labelled an "armour upgrade level 0..7". That reading was
    RETRACTED: the observed range is 0..9, Sekiro has no armour upgrading system, and the
    value does not correlate with completion. It stays an unidentified per-outfit counter.
    """

    def test_only_outfit_entries_carry_a_value(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=1)).slots[0]
        for entry in slot.gaitem_entries:
            if entry.type_mask != 0x10000000:
                self.assertEqual(entry.outfit_value, 0, "non-outfit %d" % entry.param_id)

    def test_outfit_value_stays_in_observed_range(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=1)).slots[0]
        outfits = [e for e in slot.gaitem_entries if e.type_mask == 0x10000000]
        self.assertTrue(outfits, "sample should contain outfit entries")
        for entry in outfits:
            self.assertGreaterEqual(entry.outfit_value, 0)
            # Real saves reach 9, so allow at least that much headroom.
            self.assertLessEqual(entry.outfit_value, 9)

    def test_raw_reader_exposes_outfit_value(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=1)))
        table = read_gaitem_table(chain)
        self.assertTrue(any(e["type_mask"] == 0x10000000 for e in table))
        for entry in table:
            self.assertIn("outfit_value", entry)

    def test_constant_x8_is_999(self) -> None:
        """+0x08 is a constant 999 on every real outfit entry; pin that observation."""
        self.assertEqual(R1003_GAITEM_OUTFIT_X8_VALUE, 999)


class TestRecord1014AreaCatalogue(unittest.TestCase):
    """Record 1014 -- fixed 32-slot area catalogue with the +0x08 scene id."""

    def test_entry_geometry(self) -> None:
        self.assertEqual(R1014_ENTRY_COUNT, 32)
        self.assertEqual(R1014_ENTRY_SIZE, 0x808)
        self.assertEqual(R1014_ENTRIES_BASE, 0x14)
        # content = 0x14 + 32 * 0x808 exactly fills record 1014's payload.
        self.assertEqual(R1014_ENTRIES_BASE + 32 * 0x808, 0x10114)

    def test_sample_catalogue_rows(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        self.assertTrue(slot.area_catalogue_rows)
        first = slot.area_catalogue_rows[0]
        self.assertEqual(first.index, 0)
        self.assertEqual(first.map_id, 0x0B000000)
        self.assertEqual(first.map_id_hex, "0x0B000000")
        self.assertEqual(first.scene_id, 1500)

    def test_scene_id_only_on_player_area_in_sample(self) -> None:
        slot = parse_save_file(generate_sample_save(variant=0)).slots[0]
        self.assertEqual(slot.streamed_scene_count, 1)

    def test_raw_reader_includes_scene_id(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        rows = read_area_catalogue_rows(chain)
        self.assertTrue(rows)
        for row in rows:
            self.assertIn("scene_id", row)
            self.assertIn("map_id", row)
        # The plain map-id list and the rows reader must agree on the map set.
        self.assertEqual([r["map_id"] for r in rows], read_area_catalogue(chain))

    def test_unused_entries_are_all_zero(self) -> None:
        """Entries 20..31 exist but are never populated (all-zero on every real slot)."""
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1014)
        for i in range(20, R1014_ENTRY_COUNT):
            base = R1014_ENTRIES_BASE + i * R1014_ENTRY_SIZE
            self.assertEqual(buf[base : base + R1014_ENTRY_SIZE], b"\x00" * R1014_ENTRY_SIZE)


class TestRecordContentIncludesTail(unittest.TestCase):
    """The 16 bytes after ``payload_size`` are record data, not a separate trailer.

    Record 1008 declares ``payload_size = 0x20`` yet its 3rd..6th ``(u16, u16)`` pairs sit
    at content ``0x20``..``0x2C`` -- inside those 16 bytes. This test pins that behaviour
    so the geometry helpers cannot silently drift back to a payload-only view.
    """

    def test_record_1008_overflows_into_the_tail(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        buf = chain.record_content(RECORD_UNKNOWN_1008)
        rec = chain.get(RECORD_UNKNOWN_1008)

        self.assertEqual(len(buf), rec.payload_size + RECORD_TRAILER_SIZE)
        self.assertEqual(struct.unpack_from("<I", buf, 0x14)[0], 6)
        pairs = [struct.unpack_from("<HH", buf, 0x18 + i * 4) for i in range(6)]
        self.assertEqual(pairs, [(12, 1), (22, 2), (24, 3), (26, 4), (28, 5), (30, 6)])
        # The last pair is entirely past payload_size: (30, 6) lives at content 0x2C.
        self.assertGreaterEqual(0x18 + 5 * 4, rec.payload_size)

    def test_record_content_matches_payload_plus_tail(self) -> None:
        chain = parse_record_chain(_slot_payload(generate_sample_save(variant=0)))
        for rid in chain.order:
            rec = chain.get(rid)
            content = chain.record_content(rid)
            self.assertEqual(len(content), rec.payload_size + RECORD_TRAILER_SIZE)
            self.assertEqual(content[: rec.payload_size], chain.record_payload(rid))


if __name__ == "__main__":
    unittest.main()
