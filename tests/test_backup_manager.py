"""Unit tests for BackupManager snapshot creation, deduplication, pruning, and atomic restore."""

import tempfile
import unittest
from pathlib import Path

from sekiro_manager.core import BackupManager
from sekiro_manager.parser import generate_sample_save


class TestBackupManager(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.game_dir = self.root / "game"
        self.game_dir.mkdir(parents=True, exist_ok=True)
        self.sl2 = self.game_dir / "S0000.sl2"
        self.bak = self.game_dir / "S0000.sl2.bak"
        self.backup_dir = self.root / "snapshots"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_snapshot_dedup_and_metadata(self) -> None:
        data0 = generate_sample_save(variant=0)
        self.sl2.write_bytes(data0)
        self.bak.write_bytes(data0)

        mgr = BackupManager(self.backup_dir, max_auto_backups=5)
        rec1, _ = mgr.create_snapshot(self.sl2, name="初版", source="auto", tag="自动备份", deduplicate=True)
        self.assertIsNotNone(rec1)
        self.assertEqual(rec1.summary.get("attack_power"), 4)

        # Same hash should be skipped when deduplicate=True
        rec_dup, _ = mgr.create_snapshot(self.sl2, source="auto", tag="自动备份", deduplicate=True)
        self.assertIsNone(rec_dup)

        mgr.update_snapshot(
            rec1.id,
            name="玄一郎前",
            tag="Boss战前",
            note="准备弹反",
            pinned=True,
            map_name="苇名城 主城",
            boss_id="genichiro",
            boss_kind="boss",
            boss_name="苇名弦一郎",
        )
        reloaded = BackupManager(self.backup_dir, max_auto_backups=5)
        self.assertEqual(len(reloaded.records), 1)
        self.assertEqual(reloaded.records[0].name, "玄一郎前")
        self.assertTrue(reloaded.records[0].pinned)
        self.assertEqual(reloaded.records[0].map_name, "苇名城 主城")
        self.assertEqual(reloaded.records[0].boss_id, "genichiro")
        self.assertEqual(reloaded.records[0].boss_kind, "boss")
        self.assertEqual(reloaded.records[0].boss_name, "苇名弦一郎")

    def test_auto_prune_respects_pinned(self) -> None:
        mgr = BackupManager(self.backup_dir, max_auto_backups=2)
        base = bytearray(generate_sample_save(variant=0))

        # Create 4 distinct auto backups; pin the oldest one
        created = []
        for i in range(4):
            base[0x400 + i] = (base[0x400 + i] + i + 1) % 256
            self.sl2.write_bytes(bytes(base))
            rec, _ = mgr.create_snapshot(self.sl2, name=f"auto-{i}", source="auto", tag="自动备份")
            self.assertIsNotNone(rec)
            if i == 0:
                mgr.update_snapshot(rec.id, pinned=True)
            created.append(rec)

        remaining_ids = {r.id for r in mgr.records}
        self.assertIn(created[0].id, remaining_ids)  # pinned must survive
        self.assertEqual(len(mgr.records), 3)  # 1 pinned + 2 latest unpinned auto

    def test_atomic_restore_creates_pre_restore_and_syncs_bak(self) -> None:
        data0 = generate_sample_save(variant=0)
        data1 = generate_sample_save(variant=1)
        self.sl2.write_bytes(data0)

        mgr = BackupManager(self.backup_dir)
        snap0, _ = mgr.create_snapshot(self.sl2, name="周目1", source="manual")
        self.assertIsNotNone(snap0)

        # Advance game save to variant 1
        self.sl2.write_bytes(data1)

        ok, _msg, pre_rec = mgr.restore_snapshot(snap0.id, self.sl2, sync_bak=True)
        self.assertTrue(ok)
        self.assertIsNotNone(pre_rec)
        self.assertEqual(pre_rec.source, "pre_restore")
        self.assertEqual(self.sl2.read_bytes(), data0)
        self.assertTrue(self.bak.exists())
        self.assertEqual(self.bak.read_bytes(), data0)


if __name__ == "__main__":
    unittest.main()
