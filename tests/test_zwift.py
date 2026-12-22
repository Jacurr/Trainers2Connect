"""Testy odczytu odpowiedzi Zwifta i dopasowania nazw z feedu do plików (bez sieci)."""

import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from library import Names, SummaryCache, match_feed, scan_folder  # noqa: E402
from zwift_api import ZwiftActivity, ZwiftClient, parse_activity, parse_time  # noqa: E402

ZWIFT_FIT = Path(os.environ.get("ZWIFT_FIT", HERE.parent.parent / "Zwift_Cadence_in_Control.fit"))
SESSION_START = datetime(2026, 12, 16, 18, 38, 45, tzinfo=timezone.utc).timestamp()


class ParseTest(unittest.TestCase):
    def test_times(self):
        t = datetime(2026, 12, 18, 17, 11, 24, tzinfo=timezone.utc).timestamp()
        self.assertEqual(parse_time("2026-12-18T17:11:24.000+0000"), t)
        self.assertEqual(parse_time("2026-12-18T17:11:24Z"), t)
        self.assertEqual(parse_time("2026-12-18T18:11:24+01:00"), t)
        self.assertEqual(parse_time(t * 1000), t)
        self.assertIsNone(parse_time("wczoraj"))

    def test_activity_shapes(self):
        a = parse_activity({"id": 123, "id_str": "123", "name": "Zwift - Tempus Fugit in Watopia",
                            "startDate": "2026-12-18T17:11:24.000+0000", "distanceInMeters": 21280.9})
        self.assertEqual((a.id, a.name, a.distance_m), ("123", "Zwift - Tempus Fugit in Watopia", 21280.9))
        b = parse_activity({"activity": {"id": 7, "name": "Workout", "startDate": "2026-12-18T17:11:24Z"}})
        self.assertEqual(b.id, "7")
        self.assertIsNone(parse_activity({"id": 1}))


class PagingTest(unittest.TestCase):
    def test_stops_at_oldest(self):
        c = ZwiftClient(Path(tempfile.gettempdir()) / "nie_istnieje.json")
        c.tok = {"profile_id": "42"}
        base = datetime(2026, 12, 18, tzinfo=timezone.utc).timestamp()
        all_items = [{"id": i, "name": f"A{i}", "startDate": base - i * 86400} for i in range(120)]
        calls = []

        def fake_get(path, params=None):
            calls.append(params["start"])
            return all_items[params["start"]:params["start"] + params["limit"]]

        c._get = fake_get
        acts = c.activities(oldest=base - 60 * 86400)
        self.assertEqual(calls, [0, 50])            # trzecia strona niepotrzebna
        self.assertEqual(acts[0].name, "A0")


@unittest.skipUnless(ZWIFT_FIT.exists(), f"brak pliku testowego {ZWIFT_FIT}")
class MatchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        src = self.tmp / "Activities"
        src.mkdir()
        shutil.copy(ZWIFT_FIT, src / "2026-12-16-19-38-03.fit")
        (src / "2026-12-16-19-33-09.fit").write_bytes(b"\x0e\x10" + b"\x00" * 6 + b".FIT" + b"\x00" * 4)
        self.entries = scan_folder(src, SummaryCache(self.tmp / "c.json"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_match_nearest_and_skip_short(self):
        acts = [
            ZwiftActivity("1", "Zwift - Cadence in Control", SESSION_START + 20),
            ZwiftActivity("2", "Inna jazda", SESSION_START + 3 * 3600),      # poza oknem
            ZwiftActivity("3", "Zwift - Watopia", SESSION_START - 330),       # dalej niż "1"
        ]
        m = match_feed(self.entries, acts)
        self.assertEqual(m, {"2026-12-16-19-38-03.fit": {"name": "Zwift - Cadence in Control", "id": "1"}})

    def test_names_priority(self):
        n = Names(self.tmp / "names.json", self.tmp / "zwift_names.json")
        e = next(x for x in self.entries if not x.is_short)
        self.assertEqual(n.get(e), "Watopia – trening")
        self.assertEqual(n.update_feed({e.path.name.lower(): {"name": "Zwift - Cadence in Control", "id": "1"}}), 1)
        n2 = Names(self.tmp / "names.json", self.tmp / "zwift_names.json")
        self.assertEqual(n2.get(e), "Zwift - Cadence in Control")
        n2.set(e, "Moja nazwa")
        self.assertEqual(n2.get(e), "Moja nazwa")
        n2.set(e, "")
        self.assertEqual(n2.get(e), "Zwift - Cadence in Control")


if __name__ == "__main__":
    unittest.main()
