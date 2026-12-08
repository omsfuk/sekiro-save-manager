"""Tests for the Record 1003 / 1014 / 1016 deltas added to ``parser.diff``."""

from __future__ import annotations

import unittest

from sekiro_manager.parser import compare_saves, generate_sample_save, parse_save_file
from sekiro_manager.parser.diff import SlotDiff


class TestDiffNewFieldsDefault(unittest.TestCase):
    """An untouched SlotDiff must not claim these kinds of change."""

    def test_defaults_are_empty(self) -> None:
        diff = SlotDiff(slot_index=0, was_active=True, is_active=True)
        self.assertEqual(diff.outfit_value_changes, [])
        self.assertEqual(diff.streamed_scenes_added, [])
        self.assertEqual(diff.streamed_scenes_removed, [])
        self.assertEqual(diff.entity_ids_added, [])
        self.assertEqual(diff.entity_ids_removed, [])
        self.assertEqual(diff.gaitem_count_old, 0)
        self.assertEqual(diff.gaitem_count_new, 0)

    def test_no_changes_means_no_changes(self) -> None:
        diff = SlotDiff(slot_index=0, was_active=True, is_active=True)
        self.assertFalse(diff.has_changes)

    def test_outfit_change_counts_as_a_change(self) -> None:
        diff = SlotDiff(
            slot_index=0,
            was_active=True,
            is_active=True,
            outfit_value_changes=["狼 (头部) 1→2"],
        )
        self.assertTrue(diff.has_changes)

    def test_scene_change_counts_as_a_change(self) -> None:
        diff = SlotDiff(
            slot_index=0, was_active=True, is_active=True, streamed_scenes_added=["苇名城 主城"]
        )
        self.assertTrue(diff.has_changes)

    def test_entity_change_counts_as_a_change(self) -> None:
        diff = SlotDiff(
            slot_index=0, was_active=True, is_active=True, entity_ids_added=[0x10F796]
        )
        self.assertTrue(diff.has_changes)

    def test_gaitem_count_change_counts_as_a_change(self) -> None:
        diff = SlotDiff(
            slot_index=0, was_active=True, is_active=True,
            gaitem_count_old=10, gaitem_count_new=11,
        )
        self.assertTrue(diff.has_changes)


class TestCompareSavesNewFields(unittest.TestCase):
    """End-to-end comparison between the two generated sample variants."""

    def setUp(self) -> None:
        self.save_a = parse_save_file(generate_sample_save(variant=0))
        self.save_b = parse_save_file(generate_sample_save(variant=1))
        self.diff = compare_saves(self.save_a, self.save_b, "A", "B")

    def slot_diff(self, index: int) -> SlotDiff:
        return next(d for d in self.diff.slot_diffs if d.slot_index == index)

    def test_diff_completes(self) -> None:
        self.assertTrue(self.diff.slot_diffs)

    def test_gaitem_counts_are_recorded(self) -> None:
        slot = self.slot_diff(0)
        self.assertEqual(slot.gaitem_count_old, len(self.save_a.slots[0].gaitem_entries))
        self.assertEqual(slot.gaitem_count_new, len(self.save_b.slots[0].gaitem_entries))

    def test_entity_deltas_are_consistent_with_the_snapshots(self) -> None:
        """Added/removed entity ids must match the underlying entity lists exactly."""
        slot = self.slot_diff(0)
        ids_a = {r.entity_id for r in self.save_a.slots[0].entity_refs}
        ids_b = {r.entity_id for r in self.save_b.slots[0].entity_refs}
        self.assertEqual(set(slot.entity_ids_added), ids_b - ids_a)
        self.assertEqual(set(slot.entity_ids_removed), ids_a - ids_b)
        # Disjoint by construction.
        self.assertFalse(set(slot.entity_ids_added) & set(slot.entity_ids_removed))

    def test_scene_deltas_are_consistent_with_the_snapshots(self) -> None:
        slot = self.slot_diff(0)

        def streamed(analysis_slot) -> set:
            return {
                r.map_id
                for r in analysis_slot.area_catalogue_rows
                if r.is_streamed and r.map_id != 0x59000063
            }

        a, b = streamed(self.save_a.slots[0]), streamed(self.save_b.slots[0])
        # Names are reported, but the counts must line up with the raw sets.
        self.assertEqual(len(slot.streamed_scenes_added), len(b - a))
        self.assertEqual(len(slot.streamed_scenes_removed), len(a - b))

    def test_sentinel_map_is_never_reported(self) -> None:
        """The always-present sentinel map must not pollute scene deltas."""
        for slot in self.diff.slot_diffs:
            self.assertNotIn("区域 m89_00", slot.streamed_scenes_added)

    def test_outfit_change_format(self) -> None:
        """Outfit changes are rendered as 'name old→new'."""
        for slot in self.diff.slot_diffs:
            for text in slot.outfit_value_changes:
                self.assertIn("→", text)

    def test_inactive_slots_contribute_nothing(self) -> None:
        """A slot inactive on both sides must produce no deltas at all."""
        for slot in self.diff.slot_diffs:
            if slot.was_active or slot.is_active:
                continue
            self.assertEqual(slot.outfit_value_changes, [])
            self.assertEqual(slot.streamed_scenes_added, [])
            self.assertEqual(slot.entity_ids_added, [])


if __name__ == "__main__":
    unittest.main()
