"""Offscreen PyQt5 UI smoke test for MainWindow, 5 inspector tabs, Diff, and SettingsDialog."""

import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PyQt5.QtWidgets import QApplication

from sekiro_manager.config import AppConfig, get_project_root
from sekiro_manager.core.hotkeys import MOD_NOREPEAT, build_feedback_wav, parse_hotkey_combo
from sekiro_manager.parser import find_encounter
from sekiro_manager.ui import MainWindow, SEKIRO_QSS
from sekiro_manager.ui.theme import build_stylesheet
from sekiro_manager.ui.snapshot_delegate import SNAPSHOT_ROW_ROLE
from sekiro_manager.ui.icons import (
    ASSETS_DIR,
    BOSS_PORTRAIT_FILES,
    ELITE_PORTRAIT_FILES,
    PORTRAITS_DIR,
    _resolve_assets_dir,
)
from sekiro_manager.ui.dialogs import BossQuickSaveDialog, EditSnapshotDialog, SettingsDialog


class TestUiSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(build_stylesheet())

    def test_main_window_end_to_end_offscreen(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cfg = AppConfig(
                backup_dir=str(tmp_dir / "snapshots"),
                hotkeys_enabled=False,
                auto_watch_enabled=False,
                osd_enabled=False,
                sound_enabled=False,
                minimize_to_tray=False,
            )
            cfg_path = tmp_dir / "config.json"

            win = MainWindow(
                config=cfg,
                config_path=cfg_path,
                app=self.app,
                enable_tray=False,
                enable_hotkeys=False,
            )

            # Generate demo sample save + initial comparison snapshot
            sample_path = win.create_demo_sample(silent=True)
            self.assertTrue(sample_path.exists())
            self.assertGreaterEqual(win.snapshot_list.count(), 1)

            # NOTE: the diff tab was removed from the UI (SaveInspectorPanel no
            # longer exposes run_diff / diff_stat_table), so there is nothing to
            # assert here. The stale assertions were dropped rather than left
            # raising AttributeError and masking real regressions.

            # Verify quick save + Boss preset Map->Boss save + cascading filters
            before_count = win.snapshot_list.count()
            win.perform_quick_save(source="manual", custom_name="UI冒烟测试快照")
            self.assertEqual(win.snapshot_list.count(), before_count + 1)

            win._rebuild_boss_preset_menu()
            self.assertGreaterEqual(len(win.boss_preset_menu.actions()), 10)
            gen_opt = find_encounter("genichiro")
            self.assertIsNotNone(gen_opt)
            win.perform_boss_quick_save(gen_opt)
            self.assertEqual(win.snapshot_list.count(), before_count + 2)
            gen_rec = win.backup_manager.records[0]
            self.assertEqual(gen_rec.map_name, "苇名城 主城")
            self.assertEqual(gen_rec.boss_id, "genichiro")
            self.assertEqual(gen_rec.tag, "Boss战前")
            self.assertFalse(gen_rec.pinned)

            # Filter by map and boss
            from sekiro_manager.ui.inspector_panel import _BossProgressTile, _IntTableItem

            map_idx = win.snap_map_combo.findData("苇名城 主城")
            self.assertGreaterEqual(map_idx, 0)
            win.snap_map_combo.setCurrentIndex(map_idx)
            boss_idx = win.snap_boss_combo.findData("genichiro")
            self.assertGreaterEqual(boss_idx, 0)
            win.snap_boss_combo.setCurrentIndex(boss_idx)
            self.assertEqual(win.snapshot_list.count(), 1)
            # Cards no longer carry a QListWidgetItem icon: the region artwork is
            # painted directly by SnapshotItemDelegate (see _region_scene). Assert
            # the row payload instead, which is what the delegate renders.
            self.assertIsNotNone(
                win.snapshot_list.item(0).data(SNAPSHOT_ROW_ROLE),
                "卡片应携带 SnapshotRow 供 delegate 绘制",
            )
            win.snap_map_combo.setCurrentIndex(0)
            win.snap_boss_combo.setCurrentIndex(0)
            self.assertEqual(win.snapshot_list.count(), before_count + 2)

            # Boss progress filter pills switch cleanly between all / remaining / defeated
            win.inspector.set_boss_filter("remaining")
            self.assertEqual(
                len(win.inspector.boss_gallery_container.findChildren(_BossProgressTile)),
                2,  # demo variant=1 has 2 remaining Inner bosses (心中义父 / 心中一心)
            )
            win.inspector.set_boss_filter("defeated")
            self.assertEqual(
                len(win.inspector.boss_gallery_container.findChildren(_BossProgressTile)),
                51,  # 13 base + 1 inner boss defeated + 37 elites
            )
            win.inspector.set_boss_filter("all")

            # Verify BossQuickSaveDialog constructs cleanly & returns classification values
            qdlg = BossQuickSaveDialog(default_map="苇名城 主城", default_boss_id="genichiro", parent=win)
            qvals = qdlg.values()
            self.assertEqual(qvals[4], "苇名城 主城")
            self.assertEqual(qvals[5], "genichiro")
            self.assertEqual(qvals[6], "boss")
            self.assertEqual(qvals[7], "苇名弦一郎")
            qdlg.close()

            # Inspector tabs: v1.3.x consolidated to three player-facing tabs
            # (攻略进度 / 物品 / 角色信息). The old diff / tools / hex tabs were
            # removed from the product, so asserting six would be wrong.
            self.assertEqual(win.inspector.tabs.count(), 3)
            self.assertEqual(
                [win.inspector.tabs.tabText(i) for i in range(3)],
                ["攻略进度", "物品", "角色信息"],
            )
            self.assertTrue((ASSETS_DIR / "logo_crest.png").exists())
            self.assertTrue((ASSETS_DIR / "banner_ashina.png").exists())
            for fname in set(BOSS_PORTRAIT_FILES.values()) | set(ELITE_PORTRAIT_FILES.values()):
                self.assertTrue((PORTRAITS_DIR / fname).exists(), f"Missing portrait {fname}")

            # Boss progress is now a portrait wall, not a table. 17 bosses plus
            # 37 elites must still all be present.
            tiles = win.inspector.boss_gallery_container.findChildren(_BossProgressTile)
            self.assertEqual(len(tiles), 54)
            for tab_idx in range(win.inspector.tabs.count()):
                win.inspector.tabs.setCurrentIndex(tab_idx)
                self.app.processEvents()

            # --- Reverse-engineered record cards (P0) ---
            # NOTE: the record cards (card_equipment / card_scene / card_unlock),
            # the structural health table (health_table), the raw region viewer
            # (hex_region_combo / raw_table) and the advanced diff table
            # (diff_adv_table) belonged to the diff / tools / hex tabs, which were
            # removed from the product in v1.3.x. Their assertions are gone; the
            # checks below cover what the inspector actually renders now.

            # --- Character overview tab still reports the core stats ---
            self.assertIn("1120", win.inspector.card_hp.value_lbl.text())
            self.assertTrue(win.inspector.card_journey.value_lbl.text())
            self.assertEqual(len(win.inspector.shinobi_ledger.lines()), 3)

            # --- Inventory tab populates both illustrated gallery and sortable table ---
            self.assertGreater(win.inspector.inv_table.rowCount(), 0)
            self.assertGreater(win.inspector.inv_gallery_list.count(), 0)
            # Numeric sort order check on _IntTableItem
            self.assertLess(_IntTableItem(9), _IntTableItem(100))
            self.assertEqual(win.inspector.inv_view_stack.currentIndex(), 0)
            win.inspector.inv_view_toggle_btn.click()
            self.assertEqual(win.inspector.inv_view_stack.currentIndex(), 1)
            win.inspector.inv_view_toggle_btn.click()
            self.assertEqual(win.inspector.inv_view_stack.currentIndex(), 0)
            self.assertTrue(win.inspector.inv_count_lbl.text())

            # Library / detail lacquer bar buttons & snapshot detail view
            self.assertTrue(hasattr(win, "live_bar_btn"))
            self.assertTrue(hasattr(win, "detail_edit_btn"))
            win.snapshot_list.setCurrentRow(0)
            win._view_selected_snapshot()
            self.assertFalse(win.detail_restore_btn.isHidden())
            self.assertFalse(win.detail_edit_btn.isHidden())
            self.assertTrue(win.live_bar_btn.isHidden())
            win.back_to_library()
            self.assertTrue(win.detail_edit_btn.isHidden())
            self.assertFalse(win.live_bar_btn.isHidden())

            # EditSnapshotDialog renders cleanly with 1-click cascading Boss/Area menu
            edlg = EditSnapshotDialog(
                "天守阁·弦一郎战前",
                "Boss战前",
                "二阶段注意雷反",
                True,
                parent=win,
                map_name="苇名城 主城",
                boss_id="genichiro",
            )
            self.assertEqual(
                edlg.classification(),
                ("苇名城 主城", "genichiro", "boss", "苇名弦一郎"),
            )
            edlg.close()

            # Verify default hotkey settings: F10 quick save, Shift+F9 quick-load enabled by default
            self.assertEqual(AppConfig().hotkey_quick_save, "F10")
            self.assertEqual(AppConfig().hotkey_quick_load, "Shift+F9")
            self.assertTrue(AppConfig().hotkey_quick_load_enabled)
            self.assertTrue(AppConfig().quick_load_confirm_double_press)
            self.assertEqual(parse_hotkey_combo("F10"), (0, 0x79))
            self.assertEqual(win.quick_save_btn.text(), "快速备份")
            self.assertIn("F10", win.quick_save_btn.toolTip())
            # Restore moved from a header button into the 更多 menu; assert the
            # action exists and dynamically reflects anchor state.
            win._sync_restore_quick_action()
            restore_actions = [
                a.text() for a in win.advanced_menu.actions() if "恢复最新备份" in a.text()
            ]
            self.assertEqual(restore_actions, ["恢复最新备份"])

            # Quick save from main button (source="manual") must tag as "快速备份",
            # and anchoring it must flip the menu action to "恢复锚定备份".
            win.perform_quick_save(source="manual")
            latest_rec = win.backup_manager.records[0]
            self.assertEqual(latest_rec.tag, "快速备份")
            win.set_anchored_snapshot(latest_rec.id)
            self.assertEqual(win.restore_quick_action.text(), "恢复锚定备份")
            win.set_anchored_snapshot("")
            self.assertEqual(win.restore_quick_action.text(), "恢复最新备份")

            # Verify feedback WAV chime synthesis & SettingsDialog sound button
            save_wav = build_feedback_wav("save")
            self.assertTrue(save_wav.startswith(b"RIFF"))
            self.assertIn(b"WAVE", save_wav[:16])
            self.assertGreater(len(save_wav), 1000)

            # Verify SettingsDialog constructs cleanly and preserves/toggles quick-load hotkey
            dlg = SettingsDialog(win.config, win)
            self.assertIn("苇名藏书阁", dlg.windowTitle())
            self.assertEqual(win.osd._title.text(), "苇名藏书阁")
            self.assertIsNotNone(dlg.test_sound_btn)
            self.assertTrue(dlg.quick_load_hotkey_enabled.isChecked())
            self.assertTrue(dlg.hk_quick_load.isEnabled())
            dlg.apply_to_config(win.config)
            self.assertTrue(win.config.hotkey_quick_load_enabled)
            dlg.quick_load_hotkey_enabled.setChecked(False)
            self.assertFalse(dlg.hk_quick_load.isEnabled())
            dlg.apply_to_config(win.config)
            self.assertFalse(win.config.hotkey_quick_load_enabled)
            dlg.close()

            win._quit_app()
            win.close()

    def test_duotone_cache_does_not_alias_distinct_images(self) -> None:
        """Each portrait must get its own duotone plate.

        Regression: ``duotone`` used ``id(image)`` in its cache key. Callers pass
        short-lived crops, and CPython reuses freed addresses, so a later portrait
        silently reused an earlier portrait's plate -- the badge wall showed the
        wrong boss. Keying on QImage.cacheKey() keeps identical inputs cached
        without aliasing different ones.
        """
        from PyQt5.QtGui import QColor, QImage

        from sekiro_manager.ui import textures

        def make(value: int) -> QImage:
            img = QImage(8, 8, QImage.Format_ARGB32)
            img.fill(QColor(value, value, value))
            return img

        dark, light = QColor("#000000"), QColor("#FFFFFF")
        first = textures.duotone(make(10), dark, light)
        # A different image created after the first was released: with an id()
        # key this could land on the first image's address and reuse its plate.
        second = textures.duotone(make(240), dark, light)

        self.assertNotEqual(
            first.pixel(0, 0),
            second.pixel(0, 0),
            "distinct source images shared one duotone plate",
        )
        # Same content must still hit the cache.
        self.assertEqual(second.pixel(0, 0), textures.duotone(make(240), dark, light).pixel(0, 0))

    def test_frozen_mode_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            fake_exe = tmp_dir / "dist" / "SekiroSaveManager.exe"
            fake_exe.parent.mkdir(parents=True, exist_ok=True)
            fake_exe.write_bytes(b"")

            with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "executable", str(fake_exe)
            ):
                self.assertEqual(get_project_root(), fake_exe.resolve().parent)

            meipass_dir = tmp_dir / "_MEI_test"
            bundled_assets = meipass_dir / "sekiro_manager" / "ui" / "assets"
            bundled_assets.mkdir(parents=True, exist_ok=True)

            with patch.object(sys, "_MEIPASS", str(meipass_dir), create=True):
                self.assertEqual(_resolve_assets_dir(), bundled_assets)


if __name__ == "__main__":
    unittest.main()
