"""Tests for official Sculptor's Idol metadata, bundled photos, and delegate rendering."""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace
from PyQt5.QtCore import QRect
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtWidgets import QApplication, QListWidget, QListWidgetItem, QStyle, QStyleOptionViewItem

from sekiro_manager.parser.boss_db import BOSS_CATALOG, MAP_ORDER
from sekiro_manager.parser.idol_db import (
    IDOL_CATALOG,
    default_idol_picture_for_area,
    infer_world_tod,
    lookup_idol,
)
from sekiro_manager.parser.item_db import ITEM_TYPE_GOOD
from sekiro_manager.ui.icons import IDOLS_DIR, load_boss_banner_pixmap, load_idol_pixmap
from sekiro_manager.ui.snapshot_delegate import SNAPSHOT_ROW_ROLE, SnapshotItemDelegate, SnapshotRow


class TestIdolCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._app = QApplication.instance() or QApplication([])

    def test_catalog_has_all_55_idols_and_unique_pictures(self) -> None:
        self.assertEqual(len(IDOL_CATALOG), 55)
        pic_ids = set()
        for idol in IDOL_CATALOG:
            self.assertTrue(idol.name_cn.strip(), msg=str(idol))
            self.assertTrue(idol.area_cn.strip(), msg=str(idol))
            self.assertNotIn(idol.picture_id, pic_ids, msg=f"Duplicate picture_id: {idol}")
            pic_ids.add(idol.picture_id)
            img_path = IDOLS_DIR / f"{idol.picture_id:08d}.jpg"
            self.assertTrue(img_path.is_file(), msg=f"Missing idol photo: {img_path}")

    def test_lookup_known_spawn_ids(self) -> None:
        expected = {
            1002950: "龙泉河畔 平田宅邸",
            1102950: "破旧寺院",
            1112957: "天守阁上层 苇名流道场",
            2502951: "朱桥",
        }
        for spawn_id, name_cn in expected.items():
            idol = lookup_idol(spawn_id)
            self.assertIsNotNone(idol, msg=str(spawn_id))
            self.assertEqual(idol.name_cn, name_cn)

    def test_default_idol_covers_every_map_order_region(self) -> None:
        for region in MAP_ORDER:
            pic_id = default_idol_picture_for_area(region)
            img_path = IDOLS_DIR / f"{pic_id:08d}.jpg"
            self.assertTrue(img_path.is_file(), msg=f"{region} -> {img_path}")

    def test_delegate_paints_official_idol_photo_selected_and_unselected(self) -> None:
        from PyQt5.QtGui import QPixmap

        app = self._app
        lw = QListWidget()
        lw.resize(640, 240)
        lw.setItemDelegate(SnapshotItemDelegate(lw))
        for selected_row, pic_id, loc, idol_name in (
            (True, 9201000, "平田宅邸", "龙泉河畔 平田宅邸"),
            (False, 2201117, "苇名城 主城", "天守阁上层 苇名流道场"),
        ):
            row = SnapshotRow(
                title=f"{loc} · 手动备份",
                tag="Boss战前",
                time="2026-12-13 17:40:00",
                journey="",
                location=loc,
                idol_name=idol_name,
                idol_picture_id=pic_id,
            )
            pm = load_idol_pixmap(pic_id)
            self.assertIsNotNone(pm)
            self.assertFalse(pm.isNull())
            item = QListWidgetItem(row.plain_text())
            item.setData(SNAPSHOT_ROW_ROLE, row)
            lw.addItem(item)
            if selected_row:
                lw.setCurrentItem(item)

        lw.show()
        app.processEvents()
        canvas = QPixmap(lw.size())
        lw.render(canvas)
        lw.close()
        self.assertFalse(canvas.isNull())

    def test_tod_variant_files_and_decoding(self) -> None:
        variant_files = sorted(IDOLS_DIR.glob("*_t[123].jpg"))
        self.assertEqual(len(variant_files), 79)
        for p in variant_files:
            img = QImage(str(p))
            self.assertFalse(img.isNull(), msg=f"Undecodable TOD image: {p}")

        pm_morning = load_idol_pixmap(1201100, tod=0)
        pm_night = load_idol_pixmap(1201100, tod=3)
        self.assertIsNotNone(pm_morning)
        self.assertIsNotNone(pm_night)
        self.assertNotEqual(pm_morning.toImage(), pm_night.toImage())

        pm_poison_1 = load_idol_pixmap(7201704, tod=1)
        pm_poison_3 = load_idol_pixmap(7201704, tod=3)
        self.assertIsNotNone(pm_poison_1)
        self.assertIsNotNone(pm_poison_3)
        self.assertEqual(pm_poison_1.toImage(), pm_poison_3.toImage())

    def test_infer_world_tod_progression(self) -> None:
        def _g(pid: int):
            return SimpleNamespace(category="good", raw_id=ITEM_TYPE_GOOD | pid)

        self.assertEqual(infer_world_tod([], None, 0), 0)
        self.assertEqual(infer_world_tod([_g(5202)]), 1)  # Genichiro memory
        self.assertEqual(infer_world_tod([_g(2400)]), 1)  # Mortal Blade only -> Noon
        self.assertEqual(infer_world_tod([_g(2400), _g(2500), _g(2501)]), 2)  # All 3 relics -> Dusk
        self.assertEqual(infer_world_tod([], [5306]), 2)  # Great Shinobi Owl remnant -> Dusk
        self.assertEqual(infer_world_tod([_g(5209)]), 3)  # Divine Dragon -> Night
        self.assertEqual(infer_world_tod([], None, 1102957), 3)  # Flames of Hatred idol -> Night

    def test_all_17_official_boss_banners_load(self) -> None:
        _ = self._app
        for boss in BOSS_CATALOG:
            pm = load_boss_banner_pixmap(boss.boss_id)
            self.assertIsNotNone(pm, msg=boss.boss_id)
            self.assertFalse(pm.isNull(), msg=boss.boss_id)
            self.assertGreater(pm.width(), pm.height(), msg=boss.boss_id)


if __name__ == "__main__":
    unittest.main()
