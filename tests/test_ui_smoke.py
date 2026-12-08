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
from sekiro_manager.ui.icons import (
    ASSETS_DIR,
    BOSS_PORTRAIT_FILES,
    ELITE_PORTRAIT_FILES,
    PORTRAITS_DIR,
    _resolve_assets_dir,
)
from sekiro_manager.ui.dialogs import BossQuickSaveDialog, SettingsDialog


class TestUiSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(SEKIRO_QSS)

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

            # Trigger Diff between live save (variant 1) and initial snapshot (variant 0)
            win.inspector.run_diff()
            self.assertGreater(win.inspector.diff_stat_table.rowCount(), 0)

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
            self.assertTrue(gen_rec.pinned)

            # Filter by map and boss
            map_idx = win.snap_map_combo.findData("苇名城 主城")
            self.assertGreaterEqual(map_idx, 0)
            win.snap_map_combo.setCurrentIndex(map_idx)
            boss_idx = win.snap_boss_combo.findData("genichiro")
            self.assertGreaterEqual(boss_idx, 0)
            win.snap_boss_combo.setCurrentIndex(boss_idx)
            self.assertEqual(win.snapshot_list.count(), 1)
            self.assertFalse(win.snapshot_list.item(0).icon().isNull())
            win.snap_map_combo.setCurrentIndex(0)
            win.snap_boss_combo.setCurrentIndex(0)
            self.assertEqual(win.snapshot_list.count(), before_count + 2)

            # Verify BossQuickSaveDialog constructs cleanly & returns classification values
            qdlg = BossQuickSaveDialog(default_map="苇名城 主城", default_boss_id="genichiro", parent=win)
            qvals = qdlg.values()
            self.assertEqual(qvals[4], "苇名城 主城")
            self.assertEqual(qvals[5], "genichiro")
            self.assertEqual(qvals[6], "boss")
            self.assertEqual(qvals[7], "苇名弦一郎")
            qdlg.close()

            # Cycle through all 6 inspector tabs and verify Boss + Elite table (17 + 37 = 54)
            self.assertEqual(win.inspector.tabs.count(), 6)
            self.assertEqual(win.inspector.boss_table.rowCount(), 54)
            self.assertTrue((ASSETS_DIR / "logo_crest.png").exists())
            self.assertTrue((ASSETS_DIR / "banner_ashina.png").exists())
            for fname in set(BOSS_PORTRAIT_FILES.values()) | set(ELITE_PORTRAIT_FILES.values()):
                self.assertTrue((PORTRAITS_DIR / fname).exists(), f"Missing portrait {fname}")
            first_name_cell = win.inspector.boss_table.item(0, 1)
            self.assertIsNotNone(first_name_cell)
            self.assertFalse(first_name_cell.icon().isNull())

            samurai_idx = win.inspector.boss_filter_combo.findData("elite_samurai")
            self.assertGreaterEqual(samurai_idx, 0)
            win.inspector.boss_filter_combo.setCurrentIndex(samurai_idx)
            self.assertEqual(win.inspector.boss_table.rowCount(), 6)
            win.inspector.boss_search_edit.setText("武士大将")
            self.assertEqual(win.inspector.boss_table.rowCount(), 4)
            win.inspector.set_boss_view_mode("gallery")
            self.app.processEvents()
            self.assertEqual(win.inspector.boss_view_stack.currentIndex(), 1)
            self.assertGreater(win.inspector.boss_gallery_grid.count(), 0)
            win.inspector.set_boss_view_mode("list")
            self.assertEqual(win.inspector.boss_view_stack.currentIndex(), 0)
            win.inspector.boss_search_edit.clear()
            win.inspector.boss_filter_combo.setCurrentIndex(0)
            self.assertEqual(win.inspector.boss_table.rowCount(), 54)
            for tab_idx in range(win.inspector.tabs.count()):
                win.inspector.tabs.setCurrentIndex(tab_idx)
                self.app.processEvents()

            # --- Reverse-engineered record cards (P0) ---
            # Equipment card shows the gaitem instance count and outfit counters.
            self.assertIn("装备实例", win.inspector.card_equipment.value_lbl.text())
            self.assertTrue(win.inspector.card_equipment.sub_lbl.text())
            # Scene card reports how many scenes were streamed in at save time.
            self.assertIn("场景已加载", win.inspector.card_scene.value_lbl.text())
            self.assertTrue(win.inspector.card_scene.sub_lbl.text())
            # Unlock card reports the decoded unlock-id count.
            self.assertIn("解锁", win.inspector.card_unlock.value_lbl.text())

            # --- Structural health diagnosis (P2) ---
            self.assertGreater(win.inspector.health_table.rowCount(), 0)
            self.assertTrue(win.inspector.health_summary_lbl.text())
            health_headers = [
                win.inspector.health_table.horizontalHeaderItem(c).text()
                for c in range(win.inspector.health_table.columnCount())
            ]
            self.assertEqual(health_headers, ["级别", "范围", "检查项", "说明"])

            # --- Raw record views (P3): each decodable region must populate the table ---
            region_expectations = {
                "unlock_ids": ("序号", "解锁 ID"),
                "progress": ("序号", "进度 ID"),
                "entities": ("序号", "实体 ID"),
                "catalogue": ("序号", "地图 ID"),
            }
            for region, expected_headers in region_expectations.items():
                idx = win.inspector.hex_region_combo.findData(region)
                self.assertGreaterEqual(idx, 0, f"missing hex region {region}")
                win.inspector.hex_region_combo.setCurrentIndex(idx)
                self.app.processEvents()
                actual = tuple(
                    win.inspector.raw_table.horizontalHeaderItem(c).text()
                    for c in range(2)
                )
                self.assertEqual(actual, expected_headers, f"region {region}")
                self.assertGreater(
                    win.inspector.raw_table.rowCount(), 0, f"region {region} produced no rows"
                )

            # --- Advanced diff table (P1) is wired up ---
            self.assertIsNotNone(win.inspector.diff_adv_table)
            diff_headers = [
                win.inspector.diff_adv_table.horizontalHeaderItem(c).text()
                for c in range(win.inspector.diff_adv_table.columnCount())
            ]
            self.assertEqual(diff_headers, ["槽位", "记录", "项目", "变化 (A → B)"])

            # Verify default hotkey settings: F11 quick save, quick-load hotkey disabled by default
            self.assertEqual(AppConfig().hotkey_quick_save, "F11")
            self.assertFalse(AppConfig().hotkey_quick_load_enabled)
            self.assertEqual(parse_hotkey_combo("F11"), (MOD_NOREPEAT, 0x7A))
            self.assertEqual(win.quick_save_btn.text(), "快速备份 (F11)")
            self.assertEqual(win.quick_load_btn.text(), "恢复最新快照")

            # Verify feedback WAV chime synthesis & SettingsDialog sound button
            save_wav = build_feedback_wav("save")
            self.assertTrue(save_wav.startswith(b"RIFF"))
            self.assertIn(b"WAVE", save_wav[:16])
            self.assertGreater(len(save_wav), 1000)

            # Verify SettingsDialog constructs cleanly and preserves/toggles quick-load hotkey
            dlg = SettingsDialog(win.config, win)
            self.assertIsNotNone(dlg.test_sound_btn)
            self.assertFalse(dlg.quick_load_hotkey_enabled.isChecked())
            self.assertFalse(dlg.hk_quick_load.isEnabled())
            dlg.apply_to_config(win.config)
            self.assertFalse(win.config.hotkey_quick_load_enabled)
            dlg.quick_load_hotkey_enabled.setChecked(True)
            self.assertTrue(dlg.hk_quick_load.isEnabled())
            dlg.apply_to_config(win.config)
            self.assertTrue(win.config.hotkey_quick_load_enabled)
            dlg.close()

            win._quit_app()
            win.close()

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
