"""Unit tests for logging, atomic config persistence, lazy exports, and LRU caches."""

from __future__ import annotations

import logging
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sekiro_manager.config import AppConfig
from sekiro_manager.logging_setup import setup_logging


class TestEngineeringImprovements(unittest.TestCase):
    def test_setup_logging_is_idempotent_and_writes_file(self) -> None:
        logger = logging.getLogger("sekiro_manager")
        orig_handlers = list(logger.handlers)
        with tempfile.TemporaryDirectory() as tmp:
            try:
                tmp_dir = Path(tmp)
                setup_logging(tmp_dir)
                count_after_first = len(logger.handlers)
                setup_logging(tmp_dir)
                self.assertEqual(len(logger.handlers), count_after_first)
                logger.info("engineering test log entry")
                for h in logger.handlers:
                    h.flush()
                log_file = tmp_dir / "app.log"
                self.assertTrue(log_file.exists())
                self.assertIn("engineering test log entry", log_file.read_text(encoding="utf-8"))
            finally:
                for h in list(logger.handlers):
                    if h not in orig_handlers:
                        h.close()
                        logger.removeHandler(h)

    def test_atomic_config_save_and_corrupted_load_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(hotkey_quick_save="F9", backup_before_restore=True)
            cfg.save(cfg_path)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])
            loaded = AppConfig.load(cfg_path)
            self.assertEqual(loaded.hotkey_quick_save, "F9")
            self.assertTrue(loaded.backup_before_restore)

            cfg_path.write_text("{corrupted json", encoding="utf-8")
            with self.assertLogs("sekiro_manager.config", level="WARNING"):
                fallback = AppConfig.load(cfg_path)
            self.assertEqual(fallback.hotkey_quick_save, "F10")

    def test_parser_lazy_exports_defer_diff_and_health_imports(self) -> None:
        code = (
            "import sys, sekiro_manager.parser as p; "
            "assert 'sekiro_manager.parser.diff' not in sys.modules; "
            "assert 'sekiro_manager.parser.health' not in sys.modules; "
            "fn1 = p.compare_saves; fn2 = p.diagnose_save; "
            "assert callable(fn1) and callable(fn2)"
        )
        res = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=15)
        self.assertEqual(res.returncode, 0, msg=res.stderr)


if __name__ == "__main__":
    unittest.main()
