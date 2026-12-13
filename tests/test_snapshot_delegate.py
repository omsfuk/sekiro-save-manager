"""Tests for the snapshot-list colour delegate.

The list used to render as one flat colour, so region and boss labels were indistinguishable
from ordinary stats. These tests pin the semantics: every region has its own hue, boss and
elite are visually distinct, and row layout never silently drops a label.
"""

from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import QApplication, QListWidget, QListWidgetItem, QStyleOptionViewItem
from PyQt5.QtCore import QRect

from sekiro_manager.parser.boss_db import MAP_ORDER
from sekiro_manager.ui.snapshot_delegate import (
    BOSS_COLOR,
    BOSS_INNER_COLOR,
    ELITE_COLOR,
    REGION_COLORS,
    SNAPSHOT_ROW_ROLE,
    SnapshotItemDelegate,
    SnapshotRow,
    boss_color,
    region_color,
)


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


class TestRegionColours(unittest.TestCase):
    def test_every_region_in_map_order_has_a_colour(self) -> None:
        for region in MAP_ORDER:
            self.assertIn(region, REGION_COLORS, f"区域 {region} 缺少配色")

    def test_regions_are_visually_distinct(self) -> None:
        """No two regions may share a colour, or the highlight stops being informative."""
        seen: dict[str, str] = {}
        for region, hex_color in REGION_COLORS.items():
            key = hex_color.lower()
            self.assertNotIn(key, seen, f"{region} 与 {seen.get(key)} 配色重复")
            seen[key] = region

    def test_region_color_returns_valid_colour(self) -> None:
        for region in MAP_ORDER:
            color = region_color(region)
            self.assertIsInstance(color, QColor)
            self.assertTrue(color.isValid())

    def test_unknown_region_falls_back(self) -> None:
        color = region_color("某个不存在的区域")
        self.assertTrue(color.isValid())
        # Fallback must still be visible, not pure black.
        self.assertGreater(color.lightness(), 60)

    def test_empty_region_falls_back(self) -> None:
        self.assertTrue(region_color("").isValid())

    def test_partial_region_name_matches(self) -> None:
        """Suffixed names like '苇名城 主城 (内府)' should still resolve."""
        self.assertEqual(region_color("苇名城 主城 (内府)"), region_color("苇名城 主城"))


class TestBossColours(unittest.TestCase):
    def test_boss_and_elite_differ(self) -> None:
        self.assertNotEqual(boss_color("鬼形部", "boss").name(), boss_color("孤影众", "elite").name())

    def test_boss_colour_is_red_ish(self) -> None:
        color = boss_color("鬼形部", "boss")
        self.assertGreater(color.red(), color.green())
        self.assertGreater(color.red(), color.blue())

    def test_inner_boss_is_gold(self) -> None:
        """心中 variants read as gold regardless of the passed kind."""
        self.assertEqual(boss_color("心中 弦一郎", "boss").name(), QColor(BOSS_INNER_COLOR).name())
        self.assertEqual(boss_color("心中 一心", "elite").name(), QColor(BOSS_INNER_COLOR).name())

    def test_kind_none_defaults_to_boss(self) -> None:
        self.assertEqual(boss_color("鬼形部").name(), QColor(BOSS_COLOR).name())

    def test_elite_colour_applied(self) -> None:
        self.assertEqual(boss_color("孤影众", "elite").name(), QColor(ELITE_COLOR).name())


class TestSnapshotRow(unittest.TestCase):
    def _row(self, **kw) -> SnapshotRow:
        base = dict(
            title="手动快照", tag="Boss战前", time="2026-12-06 19:23:45",
            journey="二周目 (NG+)", location="苇名城 城邑", boss="鬼形部",
            boss_kind="boss", playtime="11:19:36", stats="攻15 · 血1120 · 钱47,604",
        )
        base.update(kw)
        return SnapshotRow(**base)

    def test_plain_text_contains_labels(self) -> None:
        text = self._row().plain_text()
        for fragment in ("手动快照", "苇名城 城邑", "鬼形部", "攻15"):
            self.assertIn(fragment, text)

    def test_pinned_prefix(self) -> None:
        self.assertTrue(self._row(pinned=True).plain_text().startswith("★"))

    def test_compact_time_drops_year_for_current_year(self) -> None:
        from datetime import datetime

        now = datetime.now()
        row = self._row(time=now.strftime("%Y-%m-%d %H:%M:%S"))
        compact = row.compact_time()
        self.assertNotIn(str(now.year), compact)
        self.assertIn(":", compact)

    def test_compact_time_keeps_year_for_other_years(self) -> None:
        row = self._row(time="2019-03-22 10:00:00")
        self.assertIn("2019", row.compact_time())

    def test_compact_time_passthrough_when_unparseable(self) -> None:
        self.assertEqual(self._row(time="未知时间").compact_time(), "未知时间")

    def test_compact_time_empty(self) -> None:
        self.assertEqual(self._row(time="").compact_time(), "")


class TestDelegateLayout(unittest.TestCase):
    def setUp(self) -> None:
        self.app = _app()
        self.list = QListWidget()
        self.list.resize(370, 800)
        self.delegate = SnapshotItemDelegate(self.list)
        self.list.setItemDelegate(self.delegate)

    def tearDown(self) -> None:
        self.list.deleteLater()

    def _add(self, row: SnapshotRow) -> None:
        item = QListWidgetItem(row.plain_text())
        item.setData(SNAPSHOT_ROW_ROLE, row)
        self.list.addItem(item)

    def _row(self, **kw) -> SnapshotRow:
        base = dict(
            title="手动快照", tag="Boss战前", time="2026-12-06 19:23:45",
            journey="二周目 (NG+)", location="苇名城 城邑", boss="鬼形部",
            boss_kind="boss", playtime="11:19:36", stats="攻15 · 血1120 · 钱47,604",
        )
        base.update(kw)
        return SnapshotRow(**base)

    def test_size_hint_positive(self) -> None:
        self._add(self._row())
        opt = QStyleOptionViewItem()
        opt.rect = QRect(0, 0, 300, 100)
        size = self.delegate.sizeHint(opt, self.list.model().index(0, 0))
        self.assertGreater(size.height(), 40)
        self.assertGreater(size.width(), 0)

    def test_long_labels_require_more_height(self) -> None:
        """Wrapping must be reflected in the height, or text gets clipped."""
        short = self.delegate._measure_lines(self._row(location="源之宫", boss=""), 300)
        long = self.delegate._measure_lines(
            self._row(location="苇名城 贮水城区", boss="孤影众 太刀足"), 120
        )
        self.assertGreater(long, short)

    def test_measure_lines_counts_optional_parts(self) -> None:
        minimal = self._row(location="", boss="", journey="", playtime="", stats="", note="")
        self.assertGreaterEqual(self.delegate._measure_lines(minimal, 300), 1)
        full = self._row(note="剑圣三阶段前")
        self.assertGreater(
            self.delegate._measure_lines(full, 300),
            self.delegate._measure_lines(minimal, 300),
        )

    def test_unknown_row_type_falls_back(self) -> None:
        """Items without a SnapshotRow must not crash the delegate."""
        self.list.addItem(QListWidgetItem("裸文本"))
        opt = QStyleOptionViewItem()
        opt.rect = QRect(0, 0, 300, 100)
        size = self.delegate.sizeHint(opt, self.list.model().index(0, 0))
        self.assertGreater(size.height(), 0)


class TestDelegateRenders(unittest.TestCase):
    """Smoke-test actual painting so a bad paint path cannot pass unnoticed."""

    def test_paint_does_not_raise(self) -> None:
        from PyQt5.QtGui import QPixmap

        app = _app()
        lst = QListWidget()
        lst.resize(360, 300)
        lst.setItemDelegate(SnapshotItemDelegate(lst))
        row = SnapshotRow(
            title="手动快照", tag="Boss战前", time="2026-12-06 19:23:45",
            journey="二周目 (NG+)", location="苇名城 贮水城区", boss="孤影众 太刀足",
            boss_kind="elite", playtime="11:19:36", stats="攻15 · 血1120 · 钱47,604",
            note="测试备注",
        )
        item = QListWidgetItem(row.plain_text())
        item.setData(SNAPSHOT_ROW_ROLE, row)
        lst.addItem(item)
        lst.show()
        app.processEvents()
        pixmap = QPixmap(lst.size())
        lst.render(pixmap)
        lst.close()
        self.assertFalse(pixmap.isNull())


if __name__ == "__main__":
    unittest.main()
