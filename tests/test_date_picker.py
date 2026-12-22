"""Kalendarzyk przy polach dat: siatka miesiąca i przesuwanie o miesiące."""

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from date_picker import add_months, clamp, month_grid  # noqa: E402
from ui_common import parse_day  # noqa: E402


class CalendarTest(unittest.TestCase):
    def test_grid_starts_on_monday_and_covers_month(self):
        for y, m in ((2026, 2), (2026, 3), (2026, 12), (2028, 2)):
            g = month_grid(y, m)
            self.assertEqual((len(g), g[0].weekday()), (42, 0))
            self.assertIn(date(y, m, 1), g[:7])
            self.assertGreater(g[-1], date(y, m, 28))

    def test_add_months(self):
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))
        self.assertEqual(add_months(date(2026, 12, 21), 1), date(2027, 1, 21))
        self.assertEqual(add_months(date(2026, 1, 15), -1), date(2025, 12, 15))

    def test_clamp(self):
        self.assertEqual(clamp(date(1, 1, 1)), date(1990, 1, 1))
        self.assertEqual(clamp(date(2026, 5, 5)), date(2026, 5, 5))

    def test_typed_dates(self):
        for t in ("2026-10-01", "2026-10-1", "1.10.2026", "01.10.2026", "01-10-2026", "2026.10.01", " 2026/10/01 "):
            self.assertEqual(parse_day(t), date(2026, 10, 1), t)
        for t in ("", "2026-10", "2026-13-01", "abc"):
            self.assertIsNone(parse_day(t), t)


if __name__ == "__main__":
    unittest.main()
