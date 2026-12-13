"""Tests for the global hotkey layer.

The original bug this file guards against: hotkeys were registered successfully but never
fired, because delivery relied on ``QAbstractNativeEventFilter`` which does not receive
WM_HOTKEY on Windows. The manager now owns a dedicated Win32 message-pump thread.
"""

from __future__ import annotations

import ctypes
import sys
import unittest

from sekiro_manager.config import AppConfig
from sekiro_manager.core.hotkeys import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    format_hotkey,
    parse_hotkey_combo,
)

IS_WINDOWS = sys.platform == "win32"


class TestParseHotkeyCombo(unittest.TestCase):
    def test_plain_function_key(self) -> None:
        self.assertEqual(parse_hotkey_combo("F10"), (0, 0x79))

    def test_function_key_range(self) -> None:
        # F1 = 0x70 ... F24 = 0x87
        for i, expected in ((1, 0x70), (10, 0x79), (12, 0x7B), (24, 0x87)):
            self.assertEqual(parse_hotkey_combo(f"F{i}"), (0, expected))

    def test_with_control(self) -> None:
        self.assertEqual(parse_hotkey_combo("Ctrl+F6"), (MOD_CONTROL, 0x75))

    def test_with_alt(self) -> None:
        self.assertEqual(parse_hotkey_combo("Alt+F10"), (MOD_ALT, 0x79))

    def test_with_multiple_modifiers(self) -> None:
        mods, vk = parse_hotkey_combo("Ctrl+Shift+S")
        self.assertEqual(mods, MOD_CONTROL | MOD_SHIFT)
        self.assertEqual(vk, 0x53)

    def test_case_insensitive(self) -> None:
        self.assertEqual(parse_hotkey_combo("ctrl+f6"), parse_hotkey_combo("CTRL+F6"))

    def test_letter_and_digit_keys(self) -> None:
        self.assertEqual(parse_hotkey_combo("K")[1], 0x4B)
        self.assertEqual(parse_hotkey_combo("7")[1], 0x37)

    def test_numpad(self) -> None:
        self.assertEqual(parse_hotkey_combo("NUMPAD5")[1], 0x65)

    def test_named_keys(self) -> None:
        self.assertEqual(parse_hotkey_combo("SPACE")[1], 0x20)
        self.assertEqual(parse_hotkey_combo("ESC")[1], 0x1B)
        self.assertEqual(parse_hotkey_combo("PAGEUP")[1], 0x21)


    def test_empty_raises(self) -> None:
        for bad in ("", "   ", "+"):
            with self.assertRaises(ValueError):
                parse_hotkey_combo(bad)

    def test_missing_main_key_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey_combo("Ctrl+Shift")

    def test_multiple_main_keys_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey_combo("F10+F11")

    def test_unknown_key_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_hotkey_combo("NOTAKEY")



class TestDefaultConfig(unittest.TestCase):
    def test_default_quick_save_is_f10(self) -> None:
        """F11 is commonly grabbed by Steam, so F10 is the shipped default."""
        self.assertEqual(AppConfig().hotkey_quick_save, "F10")

    def test_default_quick_load_shift_f9_with_double_press_confirm(self) -> None:
        cfg = AppConfig()
        self.assertEqual(cfg.hotkey_quick_load, "Shift+F9")
        self.assertTrue(cfg.hotkey_quick_load_enabled)
        self.assertTrue(cfg.quick_load_confirm_double_press)

    def test_default_combos_all_parse(self) -> None:
        cfg = AppConfig()
        for combo in (cfg.hotkey_quick_save, cfg.hotkey_tagged_save, cfg.hotkey_quick_load):
            parse_hotkey_combo(combo)

    def test_arm_chime_is_valid_and_distinct_from_load(self) -> None:
        from sekiro_manager.core.hotkeys import build_feedback_wav

        arm_wav = build_feedback_wav("arm")
        load_wav = build_feedback_wav("load")
        self.assertTrue(arm_wav.startswith(b"RIFF"))
        self.assertNotEqual(arm_wav, load_wav)


@unittest.skipUnless(IS_WINDOWS, "the low-level keyboard hook is Windows-only")
class TestHotkeyManagerRegistry(unittest.TestCase):
    """Exercise the manager without relying on real key input."""

    def _manager(self):
        from PyQt5.QtWidgets import QApplication

        from sekiro_manager.core.hotkeys import GlobalHotkeyManager

        app = QApplication.instance() or QApplication([])
        manager = GlobalHotkeyManager(app)
        return manager, app

    def test_manager_installs_keyboard_hook(self) -> None:
        manager, _app = self._manager()
        try:
            self.assertIsNotNone(manager._hook)
            self.assertTrue(manager._hook.is_alive())
        finally:
            manager.shutdown()

    def test_hook_is_active(self) -> None:
        """A low-level hook cannot be 'occupied', so it must always install."""
        manager, _app = self._manager()
        try:
            self.assertTrue(manager.is_active)
        finally:
            manager.shutdown()

    def test_register_succeeds_for_free_combo(self) -> None:
        manager, _app = self._manager()
        try:
            results = manager.register_actions({"quick_save": "F10"})
            ok, msg = results["quick_save"]
            self.assertTrue(ok, msg)
            self.assertIn("F10", msg)
            self.assertIn("quick_save", manager._action_binding)
        finally:
            manager.shutdown()

    def test_register_builds_binding_lookup(self) -> None:
        manager, _app = self._manager()
        try:
            manager.register_actions({"quick_save": "F10", "tagged_save": "Ctrl+F6"})
            # (mods, vk) -> action
            self.assertEqual(manager._hook._bindings[(0, 0x79)], "quick_save")
            self.assertEqual(manager._hook._bindings[(MOD_CONTROL, 0x75)], "tagged_save")
        finally:
            manager.shutdown()

    def test_empty_combo_reports_error(self) -> None:
        manager, _app = self._manager()
        try:
            ok, msg = manager.register_actions({"quick_save": ""})["quick_save"]
            self.assertFalse(ok)
            self.assertIn("未设置", msg)
        finally:
            manager.shutdown()

    def test_invalid_combo_reports_error(self) -> None:
        manager, _app = self._manager()
        try:
            ok, msg = manager.register_actions({"quick_save": "NOTAKEY"})["quick_save"]
            self.assertFalse(ok)
            self.assertTrue(msg)
        finally:
            manager.shutdown()

    def test_shutdown_clears_state(self) -> None:
        manager, _app = self._manager()
        manager.register_actions({"quick_save": "F10"})
        manager.shutdown()
        self.assertEqual(manager._action_binding, {})
        self.assertIsNone(manager._hook)

    def test_unregister_all_clears_bindings(self) -> None:
        manager, _app = self._manager()
        try:
            manager.register_actions({"quick_save": "F10"})
            manager.unregister_all()
            self.assertEqual(manager._action_binding, {})
            self.assertEqual(manager._hook._bindings, {})
        finally:
            manager.shutdown()

    def test_hook_callback_emits_signal(self) -> None:
        manager, _app = self._manager()
        received = []
        try:
            manager.triggered.connect(lambda action: received.append(action))
            manager._on_combo_from_hook("quick_save")
            self.assertEqual(received, ["quick_save"])
        finally:
            manager.shutdown()

    def test_repeated_registration_is_stable(self) -> None:
        manager, _app = self._manager()
        try:
            for _ in range(3):
                manager.register_actions({"quick_save": "F10"})
            self.assertEqual(len(manager._action_binding), 1)
        finally:
            manager.shutdown()

    def test_simulated_keypress_fires_action(self) -> None:
        """Drive the hook procedure directly with a synthetic KBDLLHOOKSTRUCT."""
        from sekiro_manager.core import hotkeys as HK

        manager, _app = self._manager()
        received = []
        try:
            manager.triggered.connect(lambda a: received.append(a))
            manager.register_actions({"quick_save": "F10"})
            hook = manager._hook
            info = HK.KBDLLHOOKSTRUCT()
            info.vkCode = 0x79  # F10
            info.scanCode = 0
            info.flags = 0
            info.time = 0
            info.dwExtraInfo = None
            addr = ctypes.addressof(info)
            # WM_KEYDOWN -> should fire exactly once
            hook._hook_proc(0, HK.WM_KEYDOWN, addr)
            self.assertEqual(received, ["quick_save"])
            # Auto-repeat must not fire again while the key is held.
            hook._hook_proc(0, HK.WM_KEYDOWN, addr)
            self.assertEqual(received, ["quick_save"])
            # Release then press again -> fires again.
            hook._hook_proc(0, HK.WM_KEYUP, addr)
            hook._hook_proc(0, HK.WM_KEYDOWN, addr)
            self.assertEqual(received, ["quick_save", "quick_save"])
        finally:
            manager.shutdown()

if __name__ == "__main__":
    unittest.main()
