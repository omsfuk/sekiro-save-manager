"""Tests for slot relocation (moving a character between save slots)."""

from __future__ import annotations

import os
import struct
import unittest
from pathlib import Path

from sekiro_manager.parser import parse_save_file
from sekiro_manager.parser.bnd4 import SEKIRO_FIRST_SLOT_OFFSET, SEKIRO_SLOT_COUNT, SEKIRO_SLOT_STRIDE
from sekiro_manager.parser.slot_migration import (
    compact_to_first,
    move_slot,
    slot_block_offset,
)
from sekiro_manager.parser.slot_parser import (
    OFFSET_UD10_ACTIVE_FLAGS,
    OFFSET_UD10_SUMMARY_BASE,
    UD10_SUMMARY_STRIDE,
    _match_entry,
)

from sekiro_manager.parser.sample_generator import generate_sample_save


def _active_flags(raw: bytes) -> list[int]:
    analysis = parse_save_file(raw)
    ud10 = _match_entry(analysis.archive.entries, 10)
    off = ud10.payload_offset + OFFSET_UD10_ACTIVE_FLAGS
    return list(raw[off : off + 10])


def _summary_row(raw: bytes, index: int) -> bytes:
    analysis = parse_save_file(raw)
    ud10 = _match_entry(analysis.archive.entries, 10)
    off = ud10.payload_offset + OFFSET_UD10_SUMMARY_BASE + index * UD10_SUMMARY_STRIDE
    return raw[off : off + UD10_SUMMARY_STRIDE]


class TestSlotBlockOffset(unittest.TestCase):
    def test_offsets_follow_stride(self) -> None:
        self.assertEqual(slot_block_offset(0), SEKIRO_FIRST_SLOT_OFFSET)
        self.assertEqual(slot_block_offset(1), SEKIRO_FIRST_SLOT_OFFSET + SEKIRO_SLOT_STRIDE)
        self.assertEqual(
            slot_block_offset(9), SEKIRO_FIRST_SLOT_OFFSET + 9 * SEKIRO_SLOT_STRIDE
        )


class TestMoveSlot(unittest.TestCase):
    def setUp(self) -> None:
        self.raw = generate_sample_save(variant=0)
        self.analysis = parse_save_file(self.raw)
        self.active = [s.slot_index for s in self.analysis.active_slots]

    def test_rejects_out_of_range(self) -> None:
        for src, dst in ((-1, 0), (0, 10), (10, 0), (0, -1)):
            with self.assertRaises(ValueError):
                move_slot(self.raw, src, dst)

    def test_rejects_same_slot(self) -> None:
        with self.assertRaises(ValueError):
            move_slot(self.raw, 3, 3)

    def test_rejects_empty_source(self) -> None:
        empty = next(
            (s.slot_index for s in self.analysis.slots if not (s.is_active or s.has_residual_data)),
            None,
        )
        if empty is None:
            self.skipTest("sample save has no fully empty slot")
        with self.assertRaises(ValueError):
            move_slot(self.raw, empty, 0)

    def test_move_into_free_slot_preserves_character(self) -> None:
        free = next(
            (s.slot_index for s in self.analysis.slots if not (s.is_active or s.has_residual_data)),
            None,
        )
        src = self.active[0]
        if free is None:
            self.skipTest("sample save has no free slot")
        expected_atk = self.analysis.slots[src].attack_power
        moved, report = move_slot(self.raw, src, free)
        self.assertEqual(report["mode"], "move")
        after = parse_save_file(moved)
        by_index = {s.slot_index: s for s in after.slots}
        self.assertEqual(by_index[free].attack_power, expected_atk)
        # Source is emptied and deactivated.
        self.assertFalse(by_index[src].is_active)
        self.assertEqual(_active_flags(moved)[src], 0)
        self.assertEqual(_active_flags(moved)[free], 1)

    def test_all_md5_valid_after_move(self) -> None:
        src = self.active[0]
        dst = next(i for i in range(SEKIRO_SLOT_COUNT) if i != src)
        moved, report = move_slot(self.raw, src, dst)
        self.assertGreater(report["md5_updated_count"], 0)
        self.assertTrue(parse_save_file(moved).all_md5_valid)

    def test_file_size_unchanged(self) -> None:
        src = self.active[0]
        dst = next(i for i in range(SEKIRO_SLOT_COUNT) if i != src)
        moved, _ = move_slot(self.raw, src, dst)
        self.assertEqual(len(moved), len(self.raw))

    def test_swap_preserves_both_characters(self) -> None:
        if len(self.active) < 2:
            self.skipTest("need two active slots to test a swap")
        a, b = self.active[0], self.active[1]
        atk_a = self.analysis.slots[a].attack_power
        atk_b = self.analysis.slots[b].attack_power
        moved, report = move_slot(self.raw, a, b)
        self.assertEqual(report["mode"], "swap")
        after = parse_save_file(moved)
        by_index = {s.slot_index: s for s in after.slots}
        self.assertEqual(by_index[b].attack_power, atk_a)
        self.assertEqual(by_index[a].attack_power, atk_b)
        # Both stay active -- nothing is destroyed.
        self.assertTrue(by_index[a].is_active)
        self.assertTrue(by_index[b].is_active)

    def test_swap_moves_summary_rows_too(self) -> None:
        if len(self.active) < 2:
            self.skipTest("need two active slots")
        a, b = self.active[0], self.active[1]
        before_a = _summary_row(self.raw, a)
        before_b = _summary_row(self.raw, b)
        moved, _ = move_slot(self.raw, a, b)
        self.assertEqual(_summary_row(moved, b), before_a)
        self.assertEqual(_summary_row(moved, a), before_b)

    def test_input_bytes_not_mutated(self) -> None:
        src = self.active[0]
        dst = next(i for i in range(SEKIRO_SLOT_COUNT) if i != src)
        snapshot = bytes(self.raw)
        move_slot(self.raw, src, dst)
        self.assertEqual(self.raw, snapshot)

    def test_compact_to_first(self) -> None:
        if len(self.analysis.active_slots) != 1:
            self.skipTest("compact_to_first targets single-character saves")
        keep = self.active[0]
        moved, report = compact_to_first(self.raw, keep)
        after = parse_save_file(moved)
        self.assertEqual(after.slots[0].attack_power, self.analysis.slots[keep].attack_power)
        self.assertTrue(after.all_md5_valid)


class TestRealSaveMigration(unittest.TestCase):
    """Read-only check against the real save, when present."""

    def _real_path(self) -> Path | None:
        appdata = os.environ.get("APPDATA")
        if not appdata:
            return None
        path = Path(appdata) / "Sekiro" / "76561198426185461" / "S0000.sl2"
        return path if path.exists() else None

    def test_real_save_swap_round_trip(self) -> None:
        path = self._real_path()
        if path is None:
            self.skipTest("real save not available")
        raw = path.read_bytes()
        before_hash = __import__("hashlib").sha256(raw).hexdigest()
        analysis = parse_save_file(raw)
        active = [s.slot_index for s in analysis.active_slots]
        if len(active) < 2:
            self.skipTest("real save has fewer than two active slots")
        a, b = active[0], active[1]
        # Swap a<->b then back; the result must match the original byte for byte.
        swapped, _ = move_slot(raw, a, b)
        restored, _ = move_slot(swapped, a, b)
        self.assertEqual(restored, raw)
        self.assertTrue(parse_save_file(swapped).all_md5_valid)
        # The real file on disk must never change.
        self.assertEqual(
            __import__("hashlib").sha256(path.read_bytes()).hexdigest(), before_hash
        )


if __name__ == "__main__":
    unittest.main()
