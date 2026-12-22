"""Testy zmiany podpisu FIT. Uruchom: python -m unittest discover -s tests"""

import gzip
import io
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import fitparse  # noqa: E402

from fit_signature import FitError, rewrite_signature  # noqa: E402

ZWIFT_FIT = Path(os.environ.get("ZWIFT_FIT", HERE.parent.parent / "Zwift_Cadence_in_Control.fit"))
SAMPLE_FIT = os.environ.get("SAMPLE_FIT")  # opcjonalnie: plik-wzorzec z podpisem Garmina

SIG_FIELDS = {"manufacturer", "product", "garmin_product", "serial_number"}


def messages(data: bytes):
    ff = fitparse.FitFile(io.BytesIO(data), check_crc=True)
    out = []
    for m in ff.get_messages():
        vals = {}
        for f in m.fields:
            if f.value is not None or f.name not in vals:
                vals[f.name] = f.value
        out.append((m.name, vals))
    return out


@unittest.skipUnless(ZWIFT_FIT.exists(), f"brak pliku testowego {ZWIFT_FIT}")
class RewriteZwiftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.orig = ZWIFT_FIT.read_bytes()
        cls.res = rewrite_signature(cls.orig)
        cls.a = messages(cls.orig)
        cls.b = messages(cls.res.data)  # fitparse sprawdza CRC

    def test_signature_before_after(self):
        self.assertEqual(self.res.before.manufacturer, 260)  # zwift
        self.assertEqual(self.res.file_id_changed, 1)
        self.assertEqual(self.res.device_info_changed, 1)
        self.assertEqual(self.res.warnings, [])

    def test_new_signature(self):
        fid = dict(self.b)["file_id"]
        self.assertEqual(fid["manufacturer"], "garmin")
        self.assertEqual(fid["garmin_product"], 4267)
        self.assertEqual(fid["serial_number"], 1234567890)
        dev = dict(self.b)["device_info"]
        self.assertEqual(dev["manufacturer"], "garmin")
        self.assertEqual(dev["garmin_product"], 4267)
        self.assertEqual(dev["serial_number"], 1234567890)
        self.assertEqual(dev["software_version"], 5.62)

    def test_everything_else_identical(self):
        self.assertEqual(len(self.a), len(self.b))
        for (na, va), (nb, vb) in zip(self.a, self.b):
            self.assertEqual(na, nb)
            if na in ("file_id", "device_info"):
                va = {k: v for k, v in va.items() if k not in SIG_FIELDS}
                vb = {k: v for k, v in vb.items() if k not in SIG_FIELDS}
            self.assertEqual(va, vb, f"różnica w wiadomości {na}")

    def test_size_grows_only_by_added_fields(self):
        # file_id dostaje pole serial_number (+4 B w definicji/danych).
        self.assertLess(abs(len(self.res.data) - len(self.orig)), 64)

    def test_gzip_input(self):
        res = rewrite_signature(gzip.compress(self.orig))
        self.assertEqual(res.data, self.res.data)

    def test_idempotent(self):
        again = rewrite_signature(self.res.data)
        self.assertEqual(again.data, self.res.data)
        self.assertEqual(again.before.manufacturer, 1)

    @unittest.skipUnless(SAMPLE_FIT, "ustaw SAMPLE_FIT, by porównać z wzorcem")
    def test_matches_sample_signature(self):
        sample = messages(Path(SAMPLE_FIT).read_bytes())
        for name in ("file_id", "device_info"):
            want = {k: v for k, v in dict(sample)[name].items() if k in SIG_FIELDS and v is not None}
            got = {k: v for k, v in dict(self.b)[name].items() if k in SIG_FIELDS and v is not None}
            self.assertEqual(got, want)


class BadInputTest(unittest.TestCase):
    def test_not_fit(self):
        with self.assertRaises(FitError):
            rewrite_signature(b"<?xml version='1.0'?><gpx></gpx>")


if __name__ == "__main__":
    unittest.main()
