"""Tests for the remembered-slot feature ("reopen on the character I was playing")."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from sekiro_manager.config import AppConfig
from sekiro_manager.ui.main_window import MainWindow


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


class TestConfigRoundTrip(unittest.TestCase):
    def test_new_fields_have_safe_defaults(self) -> None:
        cfg = AppConfig()
        self.assertEqual(cfg.last_slot_index, -1)
        self.assertEqual(cfg.last_slot_save_key, "")

    def test_fields_persist_through_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            cfg = AppConfig()
            cfg.last_slot_index = 4
            cfg.last_slot_save_key = "abc123"
            cfg.save(path)
            loaded = AppConfig.load(path)
            self.assertEqual(loaded.last_slot_index, 4)
            self.assertEqual(loaded.last_slot_save_key, "abc123")

    def test_unknown_keys_are_ignored(self) -> None:
        """An old config file must still load after new fields appear."""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text(
                json.dumps({"last_slot_index": 2, "some_old_key": True}), encoding="utf-8"
            )
            loaded = AppConfig.load(path)
            self.assertEqual(loaded.last_slot_index, 2)


class TestSlotKeyScoping(unittest.TestCase):
    def test_same_path_same_key(self) -> None:
        a = MainWindow._slot_key_for_path(r"C:\saves\S0000.sl2")
        b = MainWindow._slot_key_for_path(r"C:\saves\S0000.sl2")
        self.assertEqual(a, b)
        self.assertTrue(a)

    def test_path_comparison_is_case_insensitive(self) -> None:
        self.assertEqual(
            MainWindow._slot_key_for_path(r"C:\Saves\S0000.sl2"),
            MainWindow._slot_key_for_path(r"c:\saves\s0000.sl2"),
        )

    def test_different_paths_differ(self) -> None:
        a = MainWindow._slot_key_for_path(r"C:\one\S0000.sl2")
        b = MainWindow._slot_key_for_path(r"C:\two\S0000.sl2")
        self.assertNotEqual(a, b)

    def test_empty_path_yields_empty_key(self) -> None:
        self.assertEqual(MainWindow._slot_key_for_path(None), "")
        self.assertEqual(MainWindow._slot_key_for_path(""), "")


class TestRememberedSlotInUi(unittest.TestCase):
    """Exercise persistence callbacks the way the inspector uses them."""

    def setUp(self) -> None:
        self.app = _app()
        self._tmp = tempfile.TemporaryDirectory()
        self.cfg_path = Path(self._tmp.name) / "config.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _window(self) -> MainWindow:
        win = MainWindow(app=self.app)
        # Redirect config persistence into the temp dir so the real config is untouched.
        win._config_path = self.cfg_path
        win.config = AppConfig()
        win.inspector.set_slot_persistence(win._persist_slot_index, win._recall_slot_index)
        return win

    @staticmethod
    def _set_save_path(win: MainWindow, path: str) -> None:
        """Point the window at a specific save file.

        ``_active_save_path`` prefers the combo selection, so tests must set the combo (not
        just ``config.save_file_path``) to simulate a real loaded save.
        """
        win.save_path_combo.blockSignals(True)
        win.save_path_combo.clear()
        if path:
            win.save_path_combo.addItem(f"[测试] {path}", path)
            win.save_path_combo.setCurrentIndex(0)
        win.save_path_combo.blockSignals(False)
        win.config.save_file_path = path

    def test_persist_then_recall(self) -> None:
        win = self._window()
        try:
            self._set_save_path(win, r"C:\saves\S0000.sl2")
            win._persist_slot_index(3)
            self.assertEqual(win._recall_slot_index(), 3)
        finally:
            win.close()

    def test_recall_ignores_other_save_file(self) -> None:
        win = self._window()
        try:
            self._set_save_path(win, r"C:\saves\A\S0000.sl2")
            win._persist_slot_index(5)
            # Switching to a different save must not inherit the other save's slot.
            self._set_save_path(win, r"C:\saves\B\S0000.sl2")
            self.assertEqual(win._recall_slot_index(), -1)
        finally:
            win.close()

    def test_recall_returns_minus_one_when_never_saved(self) -> None:
        win = self._window()
        try:
            self._set_save_path(win, r"C:\saves\fresh\S0000.sl2")
            self.assertEqual(win._recall_slot_index(), -1)
        finally:
            win.close()

    def test_persist_is_written_to_disk(self) -> None:
        win = self._window()
        try:
            self._set_save_path(win, r"C:\saves\S0000.sl2")
            win._persist_slot_index(6)
            self.assertTrue(self.cfg_path.exists())
            reloaded = AppConfig.load(self.cfg_path)
            self.assertEqual(reloaded.last_slot_index, 6)
            self.assertEqual(
                reloaded.last_slot_save_key,
                MainWindow._slot_key_for_path(r"C:\saves\S0000.sl2"),
            )
        finally:
            win.close()

    def test_persist_without_path_writes_nothing(self) -> None:
        win = self._window()
        try:
            self._set_save_path(win, "")
            win._persist_slot_index(2)
            self.assertFalse(self.cfg_path.exists())
        finally:
            win.close()

    def test_inspector_select_slot_triggers_persist(self) -> None:
        win = self._window()
        try:
            self._set_save_path(win, r"C:\saves\S0000.sl2")
            # The window loads a live save at construction, so a slot switch should stick.
            win.inspector.select_slot(2)
            self.assertEqual(win._recall_slot_index(), 2)
        finally:
            win.close()


if __name__ == "__main__":
    unittest.main()
