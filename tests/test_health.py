"""Tests for the structural health diagnosis (``sekiro_manager.parser.health``)."""

from __future__ import annotations

import os
import tempfile
import unittest

from sekiro_manager.parser import (
    HealthFinding,
    HealthReport,
    diagnose_save,
    generate_sample_save,
    parse_save_file,
)
from sekiro_manager.parser.slot_parser import SaveFileAnalysis


def _parse_sample(variant: int = 0) -> SaveFileAnalysis:
    raw = generate_sample_save(variant=variant)
    fd, path = tempfile.mkstemp(suffix=".sl2")
    os.close(fd)
    try:
        with open(path, "wb") as handle:
            handle.write(raw)
        return parse_save_file(path)
    finally:
        os.unlink(path)


class TestHealthReportDataclass(unittest.TestCase):
    """The small report container."""

    def test_empty_report_is_healthy(self) -> None:
        report = HealthReport()
        self.assertTrue(report.is_healthy)
        self.assertEqual(report.problems, [])

    def test_summary_counts(self) -> None:
        report = HealthReport(
            findings=[
                HealthFinding("ok", "a", "fine", ""),
                HealthFinding("warn", "b", "bad", ""),
                HealthFinding("info", "c", "note", ""),
            ]
        )
        self.assertFalse(report.is_healthy)
        self.assertEqual(len(report.problems), 1)
        self.assertIn("1 项可疑", report.summary)

    def test_slot_label(self) -> None:
        self.assertEqual(HealthFinding("warn", "x", "t", "d", slot_index=2).slot_label, "槽位 3")
        self.assertEqual(HealthFinding("warn", "x", "t", "d").slot_label, "整档")

    def test_is_problem_tracks_level(self) -> None:
        self.assertTrue(HealthFinding("warn", "x", "t", "d").is_problem)
        self.assertFalse(HealthFinding("info", "x", "t", "d").is_problem)
        self.assertFalse(HealthFinding("ok", "x", "t", "d").is_problem)


class TestDiagnoseSampleSave(unittest.TestCase):
    """Diagnosis over generated sample saves (no real save needed)."""

    def test_returns_a_report(self) -> None:
        report = diagnose_save(_parse_sample(0))
        self.assertIsInstance(report, HealthReport)
        self.assertTrue(report.findings)

    def test_sample_is_structurally_healthy(self) -> None:
        """Generated samples satisfy every constraint, so no warnings should fire."""
        report = diagnose_save(_parse_sample(0))
        self.assertTrue(report.is_healthy, [f.code for f in report.problems])

    def test_md5_check_is_reported(self) -> None:
        report = diagnose_save(_parse_sample(0))
        self.assertTrue(any(f.code == "md5_ok" for f in report.findings))

    def test_transient_record_notice_is_always_present(self) -> None:
        """Records 1015/1016 exist in samples, so the do-not-edit notice must appear."""
        report = diagnose_save(_parse_sample(0))
        notices = [f for f in report.findings if f.code == "transient_records"]
        self.assertEqual(len(notices), 1)
        self.assertEqual(notices[0].level, "info")
        self.assertIn("1015", notices[0].title)

    def test_variant_1_also_diagnoses(self) -> None:
        report = diagnose_save(_parse_sample(1))
        self.assertTrue(report.findings)

    def test_no_slots(self) -> None:
        analysis = SaveFileAnalysis.__new__(SaveFileAnalysis)
        object.__setattr__(analysis, "slots", [])
        report = diagnose_save(analysis)
        self.assertFalse(report.is_healthy)
        self.assertEqual(report.problems[0].code, "no_slots")


class TestDiagnoseDetectsProblems(unittest.TestCase):
    """Inject faults into a parsed sample and confirm they are caught."""

    def _analysis(self) -> SaveFileAnalysis:
        return _parse_sample(0)

    def test_bad_md5_is_flagged(self) -> None:
        analysis = self._analysis()
        for slot in analysis.slots:
            if slot.has_record_chain:
                slot.md5_valid = False
                break
        report = diagnose_save(analysis)
        self.assertTrue(any(f.code == "md5_invalid" for f in report.problems))

    def test_short_record_chain_is_flagged(self) -> None:
        analysis = self._analysis()
        target = next(s for s in analysis.slots if s.has_record_chain)
        # Truncate the chain ordering to simulate a shortened record chain.
        order = target.record_chain.order
        del order[:-3]
        report = diagnose_save(analysis)
        self.assertTrue(any(f.code == "chain_short" for f in report.problems))

    def test_outfit_value_out_of_range_is_flagged(self) -> None:
        analysis = self._analysis()
        target = None
        entry = None
        for slot in analysis.slots:
            for e in slot.gaitem_entries:
                if e.type_mask == 0x10000000:
                    target, entry = slot, e
                    break
            if entry is not None:
                break
        self.assertIsNotNone(entry, "sample should contain an outfit entry")
        entry.outfit_value = 42
        report = diagnose_save(analysis)
        self.assertTrue(
            any(f.code == "outfit_value_out_of_range" for f in report.problems),
            [f.code for f in report.findings],
        )

    def test_unresolved_handles_are_flagged(self) -> None:
        analysis = self._analysis()
        target = next(s for s in analysis.slots if s.equipped_handles and s.gaitem_entries)
        # Break every weapon handle so they cannot resolve to a gaitem instance.
        target.equipped_handles["weapons"] = [0xDEAD0000 + i for i in range(6)]
        report = diagnose_save(analysis)
        self.assertTrue(any(f.code == "handles_unresolved" for f in report.problems))

    def test_outfit_head_leg_mismatch_is_noted(self) -> None:
        analysis = self._analysis()
        target = None
        for slot in analysis.slots:
            by_pid = {
                e.param_id: e for e in slot.gaitem_entries if e.type_mask == 0x10000000
            }
            if 100000 in by_pid and 103000 in by_pid:
                target = slot
                by_pid[100000].outfit_value = 1
                by_pid[103000].outfit_value = 2
                break
        self.assertIsNotNone(target, "sample should carry head and leg outfits")
        report = diagnose_save(analysis)
        self.assertTrue(any(f.code == "outfit_head_leg_mismatch" for f in report.findings))


if __name__ == "__main__":
    unittest.main()
