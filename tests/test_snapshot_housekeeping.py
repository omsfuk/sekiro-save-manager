"""Tests for snapshot housekeeping: multi-select deletion and the pre-restore backup toggle.

Both features exist because the snapshot list filled up with automatic "restore point"
entries that were tedious to remove one at a time.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QAbstractItemView, QApplication, QMessageBox

from sekiro_manager.config import AppConfig
from sekiro_manager.ui.main_window import MainWindow


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


def _real_save() -> str:
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return ""
    path = Path(appdata) / "Sekiro" / "76561198426185461" / "S0000.sl2"
    return str(path) if path.exists() else ""


class _DialogRecorder:
    """Replace modal dialogs so tests never block, while recording what was asked."""

    def __init__(self, answers: dict | None = None) -> None:
        self.questions: list[str] = []
        self.infos: list[str] = []
        self.warnings: list[str] = []
        self._answers = answers or {}

    def install(self) -> "_DialogRecorder":
        recorder = self

        def question(_parent, title, text, *args, **kwargs):
            recorder.questions.append(f"{title}|{text}")
            haystack = f"{title} {text}"
            # Longest key first so "确认批量删除" wins over the shorter "批量删除".
            for key in sorted(recorder._answers, key=len, reverse=True):
                if key in haystack:
                    return recorder._answers[key]
            return QMessageBox.Yes

        def information(_parent, title, text, *args, **kwargs):
            recorder.infos.append(f"{title}|{text}")

        def warning(_parent, title, text, *args, **kwargs):
            recorder.warnings.append(f"{title}|{text}")

        self._orig = (
            QMessageBox.question,
            QMessageBox.information,
            QMessageBox.warning,
        )
        QMessageBox.question = staticmethod(question)
        QMessageBox.information = staticmethod(information)
        QMessageBox.warning = staticmethod(warning)
        return self

    def uninstall(self) -> None:
        QMessageBox.question, QMessageBox.information, QMessageBox.warning = self._orig


class _WindowCase(unittest.TestCase):
    def setUp(self) -> None:
        self.app = _app()
        self.tmp = tempfile.mkdtemp(prefix="sek_house_")
        self.save_path = _real_save()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _window(self, **cfg_overrides) -> MainWindow:
        cfg = AppConfig()
        cfg.backup_dir = os.path.join(self.tmp, "snapshots")
        cfg.save_file_path = self.save_path
        for key, value in cfg_overrides.items():
            setattr(cfg, key, value)
        win = MainWindow(
            app=self.app, config=cfg, config_path=os.path.join(self.tmp, "config.json")
        )
        win.show()
        return win

    def _make_snapshots(self, win: MainWindow, count: int, tag: str = "测试") -> int:
        if not self.save_path:
            self.skipTest("real save not available")
        for i in range(count):
            win.backup_manager.create_snapshot(
                self.save_path, name=f"测试快照{i}", tag=tag, source="manual"
            )
        win._refresh_snapshot_list()
        return win.snapshot_list.count()


class TestMultiSelection(_WindowCase):
    def test_list_allows_multi_selection(self) -> None:
        win = self._window()
        try:
            self.assertEqual(
                win.snapshot_list.selectionMode(), QAbstractItemView.ExtendedSelection
            )
        finally:
            win.close()

    def test_selected_snapshots_returns_each_row_once(self) -> None:
        win = self._window()
        try:
            total = self._make_snapshots(win, 3)
            if total == 0:
                self.skipTest("no snapshots created")
            win.snapshot_list.selectAll()
            records = win._selected_snapshots()
            self.assertEqual(len(records), total)
            ids = [r.id for r in records]
            self.assertEqual(len(ids), len(set(ids)), "重复记录")
        finally:
            win.close()

    def test_delete_removes_every_selected(self) -> None:
        win = self._window()
        recorder = _DialogRecorder().install()
        try:
            self._make_snapshots(win, 3)
            win.snapshot_list.selectAll()
            before = win.snapshot_list.count()
            win._delete_selected_snapshots()
            self.assertLess(win.snapshot_list.count(), before)
            self.assertEqual(win.snapshot_list.count(), 0)
        finally:
            recorder.uninstall()
            win.close()

    def test_delete_asks_for_confirmation(self) -> None:
        win = self._window()
        recorder = _DialogRecorder().install()
        try:
            self._make_snapshots(win, 2)
            win.snapshot_list.selectAll()
            win._delete_selected_snapshots()
            self.assertTrue(recorder.questions, "批量删除应请求确认")
        finally:
            recorder.uninstall()
            win.close()

    def test_cancel_keeps_snapshots(self) -> None:
        win = self._window()
        recorder = _DialogRecorder(
            answers={"批量删除": QMessageBox.No, "确认批量删除": QMessageBox.No}
        ).install()
        try:
            self._make_snapshots(win, 2)
            win.snapshot_list.selectAll()
            before = win.snapshot_list.count()
            win._delete_selected_snapshots()
            self.assertEqual(win.snapshot_list.count(), before, "取消后不应删除")
        finally:
            recorder.uninstall()
            win.close()

    def test_legacy_pinned_record_deletes_without_protection_prompt(self) -> None:
        """Legacy pinned=True snapshots must delete directly without stale pin-protection prompts."""
        win = self._window()
        recorder = _DialogRecorder().install()
        try:
            self._make_snapshots(win, 2)
            for rec in list(win.backup_manager.records):
                win.backup_manager.update_snapshot(rec.id, pinned=True)
            win._refresh_snapshot_list()
            win.snapshot_list.selectAll()
            win._delete_selected_snapshots()
            self.assertEqual(win.snapshot_list.count(), 0)
            self.assertFalse(any("置顶" in text for text in recorder.questions + recorder.infos))
        finally:
            recorder.uninstall()
            win.close()

    def test_delete_with_no_selection_is_noop(self) -> None:
        win = self._window()
        recorder = _DialogRecorder().install()
        try:
            win.snapshot_list.clear()
            win._delete_selected_snapshots()
            self.assertEqual(win.snapshot_list.count(), 0)
            self.assertFalse(recorder.questions, "无选中时不应弹确认框")
        finally:
            recorder.uninstall()
            win.close()


class TestBackupBeforeRestoreToggle(_WindowCase):
    def test_config_default_is_disabled(self) -> None:
        self.assertFalse(AppConfig().backup_before_restore)

    def test_config_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg = AppConfig()
            cfg.backup_before_restore = True
            cfg.save(path)
            self.assertTrue(AppConfig.load(path).backup_before_restore)

    def test_enabled_creates_safety_backup(self) -> None:
        win = self._window(backup_before_restore=True)
        try:
            before = win.snapshot_list.count()
            win._create_safety_backup_for_path(Path(self.save_path))
            win._refresh_snapshot_list()
            self.assertGreater(win.snapshot_list.count(), before)
        finally:
            win.close()

    def test_disabled_skips_safety_backup(self) -> None:
        win = self._window(backup_before_restore=False)
        try:
            before = win.snapshot_list.count()
            win._create_safety_backup_for_path(Path(self.save_path))
            win._refresh_snapshot_list()
            self.assertEqual(win.snapshot_list.count(), before, "关闭后不应生成保护备份")
        finally:
            win.close()

    def test_skipping_is_reported_not_silent(self) -> None:
        win = self._window(backup_before_restore=False)
        try:
            win._create_safety_backup_for_path(Path(self.save_path))
            message = win.statusBar().currentMessage()
            self.assertIn("跳过", message)
        finally:
            win.close()

    def test_missing_attribute_defaults_to_disabled(self) -> None:
        """Older config objects without the field default to False (no auto-backup clutter)."""
        win = self._window()
        try:
            if hasattr(win.config, "backup_before_restore"):
                del win.config.backup_before_restore
            before = win.snapshot_list.count()
            win._create_safety_backup_for_path(Path(self.save_path))
            win._refresh_snapshot_list()
            self.assertEqual(win.snapshot_list.count(), before)
        finally:
            win.close()


class TestSettingsDialogControl(_WindowCase):
    def test_checkbox_exists_and_reflects_config(self) -> None:
        from sekiro_manager.ui.dialogs import SettingsDialog

        default_dialog = SettingsDialog(AppConfig())
        try:
            self.assertTrue(hasattr(default_dialog, "backup_before_restore"))
            self.assertFalse(default_dialog.backup_before_restore.isChecked())
        finally:
            default_dialog.deleteLater()

        cfg = AppConfig()
        cfg.backup_before_restore = True
        dialog = SettingsDialog(cfg)
        try:
            self.assertTrue(dialog.backup_before_restore.isChecked())
        finally:
            dialog.deleteLater()

    def test_checkbox_label_mentions_backup(self) -> None:
        from sekiro_manager.ui.dialogs import SettingsDialog

        dialog = SettingsDialog(AppConfig())
        try:
            text = dialog.backup_before_restore.text()
            self.assertTrue(text)
            self.assertTrue("备份" in text or "保护" in text)
        finally:
            dialog.deleteLater()

    def test_quick_load_double_press_checkbox_persists(self) -> None:
        from sekiro_manager.ui.dialogs import SettingsDialog

        cfg = AppConfig()
        dialog = SettingsDialog(cfg)
        try:
            self.assertTrue(dialog.quick_load_hotkey_enabled.isChecked())
            self.assertTrue(dialog.quick_load_confirm_double_press.isChecked())
            dialog.quick_load_confirm_double_press.setChecked(False)
            updated = dialog.apply_to_config(AppConfig())
            self.assertFalse(updated.quick_load_confirm_double_press)
        finally:
            dialog.deleteLater()


class TestAnchoredQuickLoad(_WindowCase):
    def test_anchored_target_overrides_latest_and_clears_on_delete(self) -> None:
        from sekiro_manager.parser import generate_sample_save

        win = self._window()
        try:
            early_bytes = generate_sample_save(variant=0)
            late_bytes = generate_sample_save(variant=1)
            Path(self.save_path).write_bytes(early_bytes)
            rec_early, _ = win.backup_manager.create_snapshot(
                self.save_path, name="弦一郎战前", source="manual", deduplicate=False
            )
            self.assertIsNotNone(rec_early)

            Path(self.save_path).write_bytes(late_bytes)
            rec_late, _ = win.backup_manager.create_snapshot(
                self.save_path, name="最新进度", source="manual", deduplicate=False
            )
            self.assertIsNotNone(rec_late)

            # Anchor the earlier snapshot; resolve_quick_load_target must prefer it.
            win.set_anchored_snapshot(rec_early.id)
            target, is_anchored = win.resolve_quick_load_target()
            self.assertTrue(is_anchored)
            self.assertEqual(target.id, rec_early.id)

            # Deleting the anchored snapshot clears the anchor and falls back to latest.
            win.backup_manager.delete_snapshot(rec_early.id)
            fallback, is_anchored2 = win.resolve_quick_load_target()
            self.assertFalse(is_anchored2)
            self.assertEqual(fallback.id, rec_late.id)
            self.assertEqual(win.config.anchored_snapshot_id, "")
        finally:
            win.close()

    def test_double_press_arms_then_restores_within_deadline(self) -> None:
        from sekiro_manager.parser import generate_sample_save

        win = self._window()
        try:
            early_bytes = generate_sample_save(variant=0)
            late_bytes = generate_sample_save(variant=1)
            Path(self.save_path).write_bytes(early_bytes)
            rec_early, _ = win.backup_manager.create_snapshot(
                self.save_path, name="Boss战前", source="manual", deduplicate=False
            )
            win.set_anchored_snapshot(rec_early.id)

            # Simulate player progressing/dying in live save.
            Path(self.save_path).write_bytes(late_bytes)

            # 1st press only arms (must NOT overwrite S0000.sl2).
            win.perform_quick_load()
            self.assertEqual(Path(self.save_path).read_bytes(), late_bytes)
            self.assertEqual(win._armed_quick_load_id, rec_early.id)
            self.assertIn("再按一次", win.statusBar().currentMessage())

            # Expired window should re-arm instead of restoring.
            win._armed_quick_load_deadline -= 10.0
            win.perform_quick_load()
            self.assertEqual(Path(self.save_path).read_bytes(), late_bytes)
            self.assertEqual(win._armed_quick_load_id, rec_early.id)

            # 2nd press within 3 seconds restores the anchored snapshot.
            win.perform_quick_load()
            self.assertEqual(Path(self.save_path).read_bytes(), early_bytes)
            self.assertIsNone(win._armed_quick_load_id)
        finally:
            win.close()

    def test_single_press_restores_when_double_confirm_disabled(self) -> None:
        from sekiro_manager.parser import generate_sample_save

        win = self._window(quick_load_confirm_double_press=False)
        try:
            early_bytes = generate_sample_save(variant=0)
            late_bytes = generate_sample_save(variant=1)
            Path(self.save_path).write_bytes(early_bytes)
            rec_early, _ = win.backup_manager.create_snapshot(
                self.save_path, name="直接读档目标", source="manual", deduplicate=False
            )
            win.set_anchored_snapshot(rec_early.id)
            Path(self.save_path).write_bytes(late_bytes)

            win.perform_quick_load()
            self.assertEqual(Path(self.save_path).read_bytes(), early_bytes)
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
