"""Testy listy urządzeń Garmin."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import devices  # noqa: E402
from fit_signature import DEFAULT_PRODUCT  # noqa: E402


class DevicesTest(unittest.TestCase):
    def test_unique_ids_and_roundtrip(self):
        ids = [p for _g, _n, p in devices.DEVICES]
        self.assertEqual(len(ids), len(set(ids)))
        for p in ids:
            self.assertTrue(1 <= p <= 0xFFFE)
            self.assertEqual(devices.pid_of(devices.label_of(p)), p)

    def test_default_is_tacx_neo_2t(self):
        self.assertEqual(devices.name_of(DEFAULT_PRODUCT), "Tacx NEO 2T Smart")

    def test_custom(self):
        self.assertEqual(devices.label_of(12345), devices.CUSTOM)
        self.assertIsNone(devices.pid_of(devices.CUSTOM))
        self.assertEqual(devices.name_of(12345), "produkt 12345")


if __name__ == "__main__":
    unittest.main()
