"""Kreska między dniami na liście treningów (bez okna: lista i kreski to atrapy)."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ui_common import DayLines, day_breaks  # noqa: E402

ROW, HEAD = 40, 30


class FakeTree:
    """Lista o wysokości `shown` wierszy, przewinięta do wiersza `top`."""

    def __init__(self, days, shown=100, top=0):
        self.days, self.shown, self.top, self.idle = days, shown, top, []

    def bind(self, *_a, **_k):
        pass

    def after_idle(self, fn):
        self.idle.append(fn)
        return len(self.idle)

    def get_children(self):
        return tuple(range(len(self.days)))

    def yview(self):
        n = max(len(self.days), 1)
        return self.top / n, min(1.0, (self.top + self.shown) / n)

    def bbox(self, i):
        return (0, HEAD + (i - self.top) * ROW, 500, ROW) if self.top <= i < self.top + self.shown else ""


class DayLinesTest(unittest.TestCase):
    def lines(self, tree, by_date=True):
        d = DayLines(tree, lambda k: tree.days[k], lambda: by_date, "#777777", 1.0)
        d._line = mock.Mock
        return d

    def tops(self, d) -> list[int]:
        d.refresh()
        d.tree.idle.pop()()
        return [ln.place.call_args.kwargs["y"] + 1 for ln in d.lines if ln.method_calls[-1][0] == "place"]

    def test_breaks(self):
        self.assertEqual([day_breaks(x) for x in ([], [1], [1, 1], [2, 2, 1, 1, 2])], [[], [], [], [2, 4]])

    def test_line_lies_on_top_of_first_row_of_another_day(self):
        self.assertEqual(self.tops(self.lines(FakeTree([24] * 5 + [23] * 2 + [21]))), [HEAD + 5 * ROW, HEAD + 7 * ROW])

    def test_scrolled_list(self):
        d = self.lines(FakeTree([24] * 5 + [23] * 2 + [21] * 9, shown=4))
        for top, want in ((0, []), (2, [HEAD + 3 * ROW]), (4, [HEAD + ROW, HEAD + 3 * ROW]), (5, [HEAD + 2 * ROW]), (12, [])):
            d.tree.top = top
            self.assertEqual(self.tops(d), want, top)

    def test_no_lines_when_sorted_by_other_column(self):
        self.assertEqual(self.tops(self.lines(FakeTree([1, 2, 3]), by_date=False)), [])
        self.assertEqual(self.tops(self.lines(FakeTree([]))), [])

    def test_many_changes_are_drawn_once(self):
        d = self.lines(FakeTree([1, 2]))
        for _ in range(5):
            d.refresh()
        self.assertEqual(len(d.tree.idle), 1)


if __name__ == "__main__":
    unittest.main()
