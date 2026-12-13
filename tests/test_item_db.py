"""Tests for the curated Sekiro item database.

Names here were cross-checked against ``soulsmods/Paramdex/SDT/Names/EquipParam*.txt``
(the authoritative param row-name dump) rather than guessed, so these assertions double
as regression guards for the prosthetic-series / outfit-slot corrections.
"""

import unittest

from sekiro_manager.parser.item_db import (
    ITEM_TYPE_ARMOR,
    ITEM_TYPE_GOOD,
    ITEM_TYPE_WEAPON,
    _ARMOR_DB,
    _GOODS_DB,
    _WEAPONS_DB,
    lookup_area_name,
    lookup_item,
)


class TestItemLookupBasics(unittest.TestCase):
    def test_type_masks_are_decoded(self) -> None:
        weapon = lookup_item(ITEM_TYPE_WEAPON | 70000)
        self.assertEqual(weapon.category, "weapon")
        self.assertEqual(weapon.param_id, 70000)
        self.assertEqual(weapon.type_mask, ITEM_TYPE_WEAPON)
        self.assertTrue(weapon.is_known)

        armor = lookup_item(ITEM_TYPE_ARMOR | 101000)
        self.assertEqual(armor.category, "armor")
        self.assertEqual(armor.param_id, 101000)

        good = lookup_item(ITEM_TYPE_GOOD | 1000)
        self.assertEqual(good.category, "good")
        self.assertEqual(good.param_id, 1000)

    def test_unknown_ids_still_produce_a_category_label(self) -> None:
        info = lookup_item(ITEM_TYPE_WEAPON | 0x0009FFF)
        self.assertFalse(info.is_known)
        self.assertEqual(info.category, "weapon")
        self.assertIn("未知", info.name_cn)
        self.assertTrue(info.subcategory)

    def test_empty_slot_placeholder(self) -> None:
        info = lookup_item(ITEM_TYPE_WEAPON | 110000)
        self.assertTrue(info.is_known)
        self.assertIn("空手", info.name_cn)


class TestProstheticSeries(unittest.TestCase):
    """The 70xxx-79xxx block is one series per tool, tiers interleaved.

    A previous revision of the database had Flame Vent / Axe / Firecracker shifted by
    one series; these assertions pin the Paramdex-verified mapping.
    """

    EXPECTED_SERIES = {
        70000: "手里剑",
        71000: "爆竹",
        72000: "吹火筒",
        73000: "机关斧",
        74000: "雾鸦",
        75000: "锈丸",
        76000: "机关伞",
        77000: "神隐",
        78000: "机关长枪",
        79000: "口哨",
    }

    def test_each_series_starts_with_the_right_tool(self) -> None:
        for param_id, keyword in self.EXPECTED_SERIES.items():
            info = lookup_item(ITEM_TYPE_WEAPON | param_id)
            self.assertTrue(info.is_known, msg=f"{param_id} should be known")
            self.assertIn(keyword, info.name_cn, msg=f"{param_id} -> {info.name_cn}")

    def test_malcontent_is_finger_whistle_tier3(self) -> None:
        # Malcontent = Finger Whistle LV3 (minor key), NOT a Divine Abduction entry.
        self.assertIn("爱哭鬼", lookup_item(ITEM_TYPE_WEAPON | 79200).name_cn)
        self.assertNotIn("爱哭鬼", lookup_item(ITEM_TYPE_WEAPON | 77200).name_cn)
        self.assertIn("捐赠簿", lookup_item(ITEM_TYPE_WEAPON | 77200).name_cn)

    def test_phantom_kunai_is_shuriken_tier3b(self) -> None:
        # Phantom Kunai lives in the Shuriken series (70300), not in the goods table.
        self.assertIn("幻影苦无", lookup_item(ITEM_TYPE_WEAPON | 70300).name_cn)

    def test_virtual_weapon_entries_are_labeled(self) -> None:
        for param_id in (701000, 702000, 712000, 762000, 792000):
            info = lookup_item(ITEM_TYPE_WEAPON | param_id)
            self.assertEqual(info.subcategory, "假想武器", msg=str(param_id))

    def test_umbrella_and_lazulite_prosthetics_match_paramdex(self) -> None:
        self.assertIn("朱雀", lookup_item(ITEM_TYPE_WEAPON | 76200).name_cn)
        self.assertIn("凤凰", lookup_item(ITEM_TYPE_WEAPON | 76300).name_cn)
        self.assertIn("琉璃手里剑", lookup_item(ITEM_TYPE_WEAPON | 70500).name_cn)
        self.assertIn("琉璃锈丸", lookup_item(ITEM_TYPE_WEAPON | 75300).name_cn)


class TestCombatArtsAndPassives(unittest.TestCase):
    def test_ashina_passives_are_not_mislabeled_as_secret_arts(self) -> None:
        expected_passives = {
            660400: "忍者之眼",
            660600: "登鲤",
            660700: "下鲤",
            660800: "流水",
            681000: "对空忍杀",
        }
        for param_id, keyword in expected_passives.items():
            info = lookup_item(ITEM_TYPE_WEAPON | param_id)
            self.assertEqual(info.subcategory, "常驻技能", msg=str(param_id))
            self.assertIn(keyword, info.name_cn, msg=str(param_id))

    def test_medicine_and_breath_passives_are_not_ninjutsu(self) -> None:
        for param_id in (640200, 640300, 660000):
            info = lookup_item(ITEM_TYPE_WEAPON | param_id)
            self.assertEqual(info.subcategory, "常驻技能", msg=str(param_id))

    def test_equippable_combat_arts_and_unlock_flags(self) -> None:
        self.assertIn("秘传·龙闪", lookup_item(ITEM_TYPE_WEAPON | 5400).name_cn)
        self.assertIn("秘传·一心", lookup_item(ITEM_TYPE_WEAPON | 6100).name_cn)
        self.assertIn("一字斩·二连", lookup_item(ITEM_TYPE_WEAPON | 7100).name_cn)
        self.assertIn("秘传·飞渡漩涡云", lookup_item(ITEM_TYPE_WEAPON | 7200).name_cn)
        self.assertIn("秘传·樱舞", lookup_item(ITEM_TYPE_WEAPON | 7700).name_cn)
        self.assertEqual(lookup_item(ITEM_TYPE_WEAPON | 410000).subcategory, "技能解禁")
        self.assertEqual(lookup_item(ITEM_TYPE_WEAPON | 670000).subcategory, "技能解禁")

    def test_weapon_asset_map_files_exist(self) -> None:
        from sekiro_manager.ui import item_art

        for pid, filename in item_art._WEAPONS_ASSET_MAP.items():
            self.assertTrue(
                (item_art.ITEMS_DIR / filename).is_file(),
                msg=f"Missing asset for weapon {pid}: {filename}",
            )

    def test_prosthetic_and_combat_art_summarizers(self) -> None:
        from types import SimpleNamespace
        from sekiro_manager.ui.inspector_panel import summarize_combat_arts, summarize_prosthetics

        def _w(pid: int):
            info = lookup_item(ITEM_TYPE_WEAPON | pid)
            return SimpleNamespace(
                raw_id=info.raw_id,
                category=info.category,
                subcategory=info.subcategory,
                name_cn=info.name_cn,
            )

        def _eq(pid: int):
            info = lookup_item(ITEM_TYPE_WEAPON | pid)
            # EquippedItem in slot_parser only exposes raw_id / subcategory / name_cn (no .category).
            return SimpleNamespace(
                raw_id=info.raw_id,
                subcategory=info.subcategory,
                name_cn=info.name_cn,
            )

        slot = SimpleNamespace(
            equipped_weapons=[_eq(70200), _eq(5300)],
            items=[
                _w(70000), _w(70100), _w(70200),
                _w(71000), _w(71100),
                _w(701000),  # virtual weapon ignored
                _w(5100), _w(5300), _w(7100),  # 7100 supersedes 5300
                _w(210000), _w(410000),  # skill-tree unlock flags ignored
                _w(660700), _w(660800),  # passives ignored
            ],
        )
        fam_cnt, tier_cnt, names = summarize_prosthetics(slot)
        self.assertEqual(fam_cnt, 2)
        self.assertEqual(tier_cnt, 5)
        self.assertEqual(names, ["穿刺陀螺", "弹簧式爆竹"])

        arts = summarize_combat_arts(slot)
        self.assertEqual(arts, ["旋风斩", "一字斩·二连"])


class TestOutfitSlots(unittest.TestCase):
    def test_default_wolf_slots(self) -> None:
        expected = {
            100000: "头部",
            101000: "躯干",
            102000: "义手左臂",
            103000: "腿部",
        }
        for param_id, slot_cn in expected.items():
            info = lookup_item(ITEM_TYPE_ARMOR | param_id)
            self.assertIn(slot_cn, info.name_cn, msg=f"{param_id} -> {info.name_cn}")

    def test_outfit_sets_are_grouped(self) -> None:
        self.assertIn("修罗", lookup_item(ITEM_TYPE_ARMOR | 300000).name_cn)
        self.assertIn("苇名忍者", lookup_item(ITEM_TYPE_ARMOR | 400000).name_cn)
        self.assertIn("天狗", lookup_item(ITEM_TYPE_ARMOR | 500000).name_cn)

    def test_unbroken_blade_torso_variants(self) -> None:
        # Each outfit has a "with Mortal Blade" and a "no Mortal Blade" torso variant.
        self.assertIn("持不死斩", lookup_item(ITEM_TYPE_ARMOR | 101000).name_cn)
        self.assertIn("无不死斩", lookup_item(ITEM_TYPE_ARMOR | 131000).name_cn)
        self.assertNotIn("持不死斩", lookup_item(ITEM_TYPE_ARMOR | 131000).name_cn)
        self.assertIn("无刀", lookup_item(ITEM_TYPE_ARMOR | 141000).name_cn)
        self.assertIn("持不死斩", lookup_item(ITEM_TYPE_ARMOR | 401000).name_cn)
        self.assertIn("无不死斩", lookup_item(ITEM_TYPE_ARMOR | 431000).name_cn)


class TestKeyGoods(unittest.TestCase):
    def test_prayer_bead_and_necklaces(self) -> None:
        self.assertIn("佛珠", lookup_item(ITEM_TYPE_GOOD | 4000).name_cn)
        self.assertIn("佛珠串", lookup_item(ITEM_TYPE_GOOD | 4100).name_cn)
        self.assertIn("佛珠串", lookup_item(ITEM_TYPE_GOOD | 4109).name_cn)

    def test_boss_memories_and_remnants(self) -> None:
        for pid in range(5200, 5214):
            self.assertIn("战斗记忆", lookup_item(ITEM_TYPE_GOOD | pid).name_cn)
        for pid in range(5300, 5314):
            self.assertIn("战斗残滓", lookup_item(ITEM_TYPE_GOOD | pid).name_cn)

    def test_prosthetic_upgrade_materials(self) -> None:
        self.assertIn("金刚屑", lookup_item(ITEM_TYPE_GOOD | 6020).name_cn)
        self.assertIn("黄色火硝", lookup_item(ITEM_TYPE_GOOD | 6200).name_cn)
        self.assertIn("雷汞", lookup_item(ITEM_TYPE_GOOD | 6210).name_cn)
        self.assertIn("源之琉璃", lookup_item(ITEM_TYPE_GOOD | 6400).name_cn)

    def test_mortal_blade_and_young_lords_bell_charm(self) -> None:
        # Regression: 9010 is 皇子の鈴 (Young Lord's Bell Charm), while real Mortal Blade is 2400.
        bell = lookup_item(ITEM_TYPE_GOOD | 9010)
        self.assertEqual(bell.name_cn, "少主的守护铃")
        self.assertEqual(bell.name_en, "Young Lord's Bell Charm")
        self.assertNotIn("不死斩", bell.name_cn)

        mortal = lookup_item(ITEM_TYPE_GOOD | 2400)
        self.assertEqual(mortal.name_cn, "不死斩")
        self.assertEqual(mortal.name_en, "Mortal Blade")

        mibu = lookup_item(ITEM_TYPE_GOOD | 2420)
        self.assertEqual(mibu.name_cn, "水生呼吸术")

    def test_consumables_sugars_confetti_and_key_goods_paramdex(self) -> None:
        expected = {
            3400: "哼将糖",
            3410: "夜叉戮糖",
            3420: "哈将糖",
            3450: "神之飞雪",
            3040: "噬神",
            3211: "赤备灭火粉",
            3250: "中毒药",
            3290: "咬物",
            5600: "龙胤露滴",
            3800: "纸人漂流",
            3990: "幻廊之铃",
            9404: "暗道的钥匙",
        }
        for pid, cn in expected.items():
            self.assertEqual(lookup_item(ITEM_TYPE_GOOD | pid).name_cn, cn, msg=str(pid))
        self.assertIn("爱哭鬼", lookup_item(ITEM_TYPE_GOOD | 9791).name_cn)

    def test_goods_asset_map_files_exist(self) -> None:
        from sekiro_manager.ui import item_art

        for pid, filename in item_art._GOODS_ASSET_MAP.items():
            self.assertTrue(
                (item_art.ITEMS_DIR / filename).is_file(),
                msg=f"Missing asset for good {pid}: {filename}",
            )
        for pid, filename in item_art._ARMOR_ASSET_MAP.items():
            self.assertTrue(
                (item_art.ITEMS_DIR / filename).is_file(),
                msg=f"Missing asset for armor {pid}: {filename}",
            )
        for kind, filename in item_art.KIND_FALLBACK_ASSET.items():
            self.assertTrue(
                (item_art.ITEMS_DIR / filename).is_file(),
                msg=f"Missing fallback asset for {kind}: {filename}",
            )

    def test_debug_id_is_not_mislabeled_as_an_item(self) -> None:
        # 910000 is a debug skill-unlock row, not 幻影苦无.
        info = lookup_item(ITEM_TYPE_GOOD | 910000)
        self.assertIn("调试", info.name_cn)


class TestDatabaseIntegrity(unittest.TestCase):
    def test_tables_are_non_trivial(self) -> None:
        self.assertGreater(len(_GOODS_DB), 200)
        self.assertGreater(len(_WEAPONS_DB), 100)
        self.assertGreater(len(_ARMOR_DB), 15)

    def test_no_duplicate_or_empty_entries(self) -> None:
        for table_name, table in (
            ("goods", _GOODS_DB),
            ("weapons", _WEAPONS_DB),
            ("armor", _ARMOR_DB),
        ):
            seen = set()
            for param_id, entry in table.items():
                self.assertEqual(len(entry), 3, msg=f"{table_name}:{param_id}")
                name_cn, name_en, sub = entry
                self.assertTrue(name_cn.strip(), msg=f"{table_name}:{param_id} cn")
                self.assertTrue(name_en.strip(), msg=f"{table_name}:{param_id} en")
                self.assertTrue(sub.strip(), msg=f"{table_name}:{param_id} sub")
                self.assertNotIn(param_id, seen, msg=f"{table_name}:{param_id}")
                seen.add(param_id)

    def test_area_and_map_resolution(self) -> None:
        self.assertEqual(lookup_area_name(1100), "苇名城 城邑")
        self.assertEqual(lookup_area_name(1110), "苇名城 主城")
        self.assertEqual(lookup_area_name(2000), "金刚山 仙峰寺")
        self.assertEqual(lookup_area_name(2500), "源之宫")
        # Fallback path must not raise on unknown codes.
        self.assertIsInstance(lookup_area_name(9999, 0x0B000000), str)


if __name__ == "__main__":
    unittest.main()
