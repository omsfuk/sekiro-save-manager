"""Unit tests for BND4 parsing, slot stats, vitality math, inventory scan, MD5 repair, SteamID patch, and Diff."""

import struct
import unittest

from sekiro_manager.parser import (
    EventFlagTable,
    MAP_ORDER,
    analyze_boss_progress,
    compare_saves,
    find_encounter,
    generate_sample_save,
    get_encounters_by_map,
    init_event_flag_header,
    parse_bnd4,
    parse_save_file,
    patch_steam_id_and_fix_md5,
    recalculate_all_md5,
    set_event_flag,
)
from sekiro_manager.parser.item_db import ITEM_TYPE_GOOD
from sekiro_manager.parser.slot_parser import OFFSET_SEN, InventoryItem


class TestSekiroParser(unittest.TestCase):
    def test_sample_save_parse_and_stats(self) -> None:
        steam_id = 76561198012345678
        raw = generate_sample_save(steam_id=steam_id, variant=0)

        archive = parse_bnd4(raw)
        self.assertEqual(archive.header.magic, "BND4")
        self.assertEqual(len(archive.entries), 12)
        self.assertTrue(archive.all_md5_valid)
        self.assertFalse(archive.used_fallback_layout)

        analysis = parse_save_file(raw)
        self.assertEqual(analysis.global_steam_id, steam_id)
        self.assertEqual(len(analysis.active_slots), 2)

        slot0 = analysis.slots[0]
        self.assertTrue(slot0.is_active)
        self.assertEqual(slot0.steam_id, steam_id)
        self.assertEqual(slot0.ng_plus, 0)
        self.assertEqual(slot0.deaths, 18)
        self.assertEqual(slot0.hp, 640)
        self.assertEqual(slot0.max_hp, 640)
        self.assertEqual(slot0.vitality_level, 14)
        self.assertEqual(slot0.prayer_necklaces, 4)
        self.assertEqual(slot0.prayer_beads_used, 16)
        self.assertEqual(slot0.guard, 240)
        self.assertEqual(slot0.attack_power, 4)
        self.assertEqual(slot0.gourd_uses, 5)
        self.assertEqual(slot0.sen, 1850)
        self.assertEqual(slot0.total_sen, 12400)
        self.assertEqual(slot0.spirit_emblems, 16)
        self.assertEqual(slot0.stored_emblems, 145)
        self.assertEqual(slot0.skill_points, 3)
        self.assertEqual(slot0.total_skill_points, 18)
        self.assertEqual(slot0.current_xp, 840)
        self.assertEqual(slot0.area_name, "苇名城 主城")
        self.assertEqual(slot0.playtime_str, "06:05:00")

        item_names = {it.name_cn for it in slot0.items}
        self.assertIn("伤药葫芦", item_names)
        self.assertIn("纸人", item_names)
        self.assertIn("归佛", item_names)
        self.assertIn("楔丸", item_names)
        self.assertIn("少主的守护铃", item_names)
        self.assertIn("黑色火硝", item_names)

    def test_md5_corruption_detection_and_repair(self) -> None:
        raw = bytearray(generate_sample_save(variant=0))
        analysis_ok = parse_save_file(bytes(raw))
        self.assertTrue(analysis_ok.all_md5_valid)

        # Mutate Sen inside slot 0 without updating MD5
        slot0 = analysis_ok.slots[0]
        sen_file_offset = slot0.payload_offset + OFFSET_SEN
        struct.pack_into("<I", raw, sen_file_offset, 99999)

        corrupted = parse_save_file(bytes(raw))
        self.assertFalse(corrupted.slots[0].md5_valid)
        self.assertFalse(corrupted.all_md5_valid)
        self.assertEqual(corrupted.slots[0].sen, 99999)

        fixed_bytes, count = recalculate_all_md5(bytes(raw))
        self.assertEqual(count, 12)
        repaired = parse_save_file(fixed_bytes)
        self.assertTrue(repaired.all_md5_valid)
        self.assertEqual(repaired.slots[0].sen, 99999)

    def test_steam_id_migration(self) -> None:
        old_id = 76561198012345678
        new_id = 76561198999888777
        raw = generate_sample_save(steam_id=old_id, variant=1)

        patched_bytes, report = patch_steam_id_and_fix_md5(raw, new_id)
        self.assertEqual(report["old_global_steam_id"], old_id)
        self.assertEqual(report["new_steam_id"], new_id)
        self.assertEqual(report["patched_slots"], [0, 1])

        migrated = parse_save_file(patched_bytes)
        self.assertEqual(migrated.global_steam_id, new_id)
        self.assertEqual(migrated.slots[0].steam_id, new_id)
        self.assertEqual(migrated.slots[1].steam_id, new_id)
        self.assertTrue(migrated.all_md5_valid)

    def test_diff_between_variants(self) -> None:
        save_a = parse_save_file(generate_sample_save(variant=0))
        save_b = parse_save_file(generate_sample_save(variant=1))
        diff = compare_saves(save_a, save_b)

        self.assertGreater(diff.total_stat_changes, 0)
        self.assertGreater(diff.total_item_changes, 0)

        slot0_diff = diff.slot_diffs[0]
        deltas = {d.key: d.delta for d in slot0_diff.stat_deltas}
        self.assertEqual(deltas["ng_plus"], 1)
        self.assertEqual(deltas["attack_power"], 12)  # 4 -> 16
        self.assertEqual(deltas["sen"], 24680 - 1850)
        self.assertEqual(deltas["gourd_uses"], 5)  # 5 -> 10
        self.assertIn("剑圣 苇名一心", slot0_diff.newly_defeated_bosses)
        self.assertIn("心中的弦一郎", slot0_diff.newly_defeated_bosses)
        self.assertIn("苇名七本枪 山内式部利胜", slot0_diff.newly_defeated_elites)
        self.assertIn("孤影众 太刀足", slot0_diff.newly_defeated_elites)
        self.assertIn("水生的凛", slot0_diff.newly_defeated_elites)
        self.assertIn("哼将无首（城邑）", slot0_diff.newly_defeated_elites)
        self.assertIn("七面武士（源之宫瀑布下）", slot0_diff.newly_defeated_elites)

    def test_boss_progress_routes_and_pending_memory(self) -> None:
        # Variant 0: early game (Gyoubu + Lady Butterfly defeated)
        early = parse_save_file(generate_sample_save(variant=0))
        bp0 = early.slots[0].boss_progress
        self.assertIsNotNone(bp0)
        self.assertEqual(bp0.route, "early")
        self.assertEqual(bp0.defeated_base, 2)
        self.assertEqual(bp0.reachable_base_total, 14)
        self.assertEqual([s.boss.name_cn for s in bp0.defeated_list], ["鬼形部", "幻影之蝶"])
        rem_names = {s.boss.name_cn for s in bp0.remaining_base_list}
        self.assertIn("苇名弦一郎", rem_names)
        self.assertIn("剑圣 苇名一心", rem_names)

        # Variant 1: severance endgame (all 13 base bosses + Inner Genichiro defeated)
        late = parse_save_file(generate_sample_save(variant=1))
        bp1 = late.slots[0].boss_progress
        self.assertIsNotNone(bp1)
        self.assertEqual(bp1.route, "severance")
        self.assertEqual(bp1.defeated_base, 13)
        self.assertEqual(bp1.reachable_base_total, 13)
        self.assertEqual(bp1.defeated_inner, 1)
        self.assertEqual([s.boss.name_cn for s in bp1.remaining_inner_list], ["心中的义父", "心中的一心"])
        shura_status = next(s for s in bp1.statuses if s.boss.boss_id == "isshin_shura")
        self.assertEqual(shura_status.state, "locked_other_route")

        # Synthetic Shura route with pending Memory 5212 (Isshin Ashina)
        shura_items = [
            InventoryItem(
                section="key_items",
                section_cn="贵重物品",
                offset=0,
                raw_id=ITEM_TYPE_GOOD | pid,
                category="good",
                category_cn="道具 / 物品",
                subcategory="战斗记忆",
                name_cn="战斗记忆/残渣",
                name_en="Memory/Remnant",
                quantity=1,
            )
            for pid in (5300, 5301, 5302, 5303, 5304, 5305, 5313, 5212)
        ]
        bp_shura = analyze_boss_progress(shura_items)
        self.assertEqual(bp_shura.route, "shura")
        self.assertEqual(bp_shura.defeated_base, 8)
        self.assertEqual(bp_shura.reachable_base_total, 8)
        self.assertEqual([s.boss.name_cn for s in bp_shura.pending_memory_list], ["苇名一心（修罗）"])

    def test_event_flag_bit_roundtrip(self) -> None:
        buf = bytearray(0x40000)
        init_event_flag_header(buf, 0)
        flags = (6760, 11100300, 11110410, 12500580, 51100950, 52500930)
        for fid in flags:
            self.assertTrue(set_event_flag(buf, 0, fid, True))

        table = EventFlagTable(bytes(buf))
        self.assertTrue(table.has_valid_header)
        for fid in flags:
            self.assertTrue(table.is_set(fid), f"Expected flag {fid} to be True")
        self.assertFalse(table.is_set(11120530))

        self.assertTrue(set_event_flag(buf, 0, 11110410, False))
        table2 = EventFlagTable(bytes(buf))
        self.assertFalse(table2.is_set(11110410))

    def test_elite_progress_detection(self) -> None:
        early = parse_save_file(generate_sample_save(variant=0))
        ep0 = early.slots[0].elite_progress
        self.assertIsNotNone(ep0)
        self.assertTrue(ep0.used_event_flags)
        self.assertEqual(ep0.total_count, 37)
        self.assertEqual(ep0.defeated_count, 8)
        self.assertEqual(ep0.general_defeated, 4)
        defeated_names0 = {s.elite.name_cn for s in ep0.defeated_list}
        for gen_name in (
            "组长 山内重则",
            "武士大将 河原田直盛",
            "武士大将 山内典膳",
            "武士大将 松本内藏佑",
        ):
            self.assertIn(gen_name, defeated_names0)
        self.assertEqual(ep0.headless_defeated, 0)

        late = parse_save_file(generate_sample_save(variant=1))
        ep1 = late.slots[0].elite_progress
        self.assertIsNotNone(ep1)
        self.assertTrue(ep1.used_event_flags)
        self.assertEqual(ep1.defeated_count, 37)
        self.assertEqual(ep1.general_defeated, 4)
        self.assertEqual(ep1.spears_defeated, 2)
        self.assertEqual(ep1.lone_shadow_defeated, 4)
        self.assertEqual(ep1.drunkard_defeated, 4)
        self.assertEqual(ep1.area_elite_defeated, 15)
        self.assertEqual(ep1.headless_defeated, 5)
        self.assertEqual(ep1.shichimen_defeated, 3)
        self.assertEqual(ep1.remaining_list, [])

    def test_map_encounter_catalog_completeness(self) -> None:
        grouped = get_encounters_by_map()
        self.assertEqual([m for m, _ in grouped], list(MAP_ORDER))
        all_opts = [opt for _m, opts in grouped for opt in opts]
        self.assertEqual(len(all_opts), 54)
        self.assertEqual(sum(1 for o in all_opts if o.kind == "boss"), 17)
        self.assertEqual(sum(1 for o in all_opts if o.kind == "elite"), 37)

        gen = find_encounter("genichiro")
        self.assertIsNotNone(gen)
        self.assertEqual(gen.map_name, "苇名城 主城")
        self.assertEqual(gen.kind, "boss")

        kaw = find_encounter("general_naomori_kawarada")
        self.assertIsNotNone(kaw)
        self.assertEqual(kaw.map_name, "苇名城 城邑")
        self.assertEqual(kaw.kind, "elite")


if __name__ == "__main__":
    unittest.main()
