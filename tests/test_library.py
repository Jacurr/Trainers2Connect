"""Testy odczytu podsumowań, listy treningów i historii."""

import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import files  # noqa: E402
from fit_signature import FitSummary, read_summary, rewrite_signature, zwift_world  # noqa: E402
from library import (Entry, History, Names, SummaryCache, auto_candidates, cleanup_candidates,  # noqa: E402
                     match_feed, scan_folder)

ZWIFT_FIT = Path(os.environ.get("ZWIFT_FIT", HERE.parent.parent / "Zwift_Cadence_in_Control.fit"))


@unittest.skipUnless(ZWIFT_FIT.exists(), f"brak pliku testowego {ZWIFT_FIT}")
class SummaryTest(unittest.TestCase):
    def test_zwift_session(self):
        s = read_summary(ZWIFT_FIT.read_bytes())
        self.assertEqual(datetime.fromtimestamp(s.start, timezone.utc),
                         datetime(2026, 12, 16, 18, 38, 45, tzinfo=timezone.utc))
        self.assertEqual(s.elapsed_s, 3537.0)
        self.assertAlmostEqual(s.distance_m, 32548.13, places=2)
        self.assertEqual((s.avg_power, s.avg_hr, s.sport, s.manufacturer), (221, 140, "rower", 260))
        self.assertIsNotNone(s.ascent_m)

    def test_world_and_workout(self):
        s = read_summary(ZWIFT_FIT.read_bytes())
        self.assertAlmostEqual(s.lat, -11.637, places=2)
        self.assertAlmostEqual(s.lon, 166.95, places=1)
        self.assertEqual(s.world, "Watopia")
        self.assertTrue(s.workout)          # "Cadence in Control" to trening z mocą docelową
        self.assertEqual(s.default_name(), "Watopia – trening")

    def test_after_rewrite_is_garmin(self):
        s = read_summary(rewrite_signature(ZWIFT_FIT.read_bytes()).data)
        self.assertEqual((s.manufacturer, s.product), (1, 4267))
        self.assertEqual(s.default_name(), "Watopia – trening")   # nazwa nie zależy od podpisu


class WorldTest(unittest.TestCase):
    def test_known_and_unknown(self):
        self.assertEqual(zwift_world(-10.796, 165.813), "Makuri Islands")
        self.assertEqual(zwift_world(48.867, 2.316), "Paryż")
        self.assertEqual(zwift_world(37.54, -77.432), "Richmond")
        self.assertEqual(zwift_world(68.4, 14.5), "")
        self.assertEqual(zwift_world(None, None), "")
        self.assertEqual(FitSummary(manufacturer=260).default_name(), "Zwift – jazda")

    def test_other_platforms_are_not_named_after_zwift_worlds(self):
        for manufacturer, name in ((331, "MyWhoosh – jazda"), (260, "Londyn – jazda"),
                                   (1, "Londyn – jazda")):          # 1 — jazda ze Zwifta po zmianie podpisu
            s = FitSummary(manufacturer=manufacturer, lat=51.5, lon=-0.12)
            self.assertEqual(s.default_name(), name)


class SameNameTest(unittest.TestCase):
    """Historia i nazwy, gdy różne jazdy leżą w plikach o tej samej nazwie."""

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.history = History(self.dir / "history.json")

    @staticmethod
    def entry(path: str, start: float = 1_790_000_000.0) -> Entry:
        return Entry(Path(path), 1, start + 3600, FitSummary(start=start, elapsed_s=3600))

    def test_two_rides_in_activity_fit(self):
        a, b = self.entry("C:/a/activity.fit"), self.entry("C:/b/activity.fit", 1_790_100_000.0)
        self.history.mark(a, "sent", "x")
        self.assertEqual((self.history.is_done(a), self.history.is_done(b)), (True, False))
        self.assertTrue(self.history.is_done(self.entry("D:/kopia/Activity.fit")))      # ta sama jazda gdzie indziej
        self.assertNotEqual(a.out_stem, b.out_stem)
        names = Names(self.dir / "names.json")
        names.set(a, "Moja")
        self.assertEqual((names.get(a), names.get(b)), ("Moja", b.default_name))
        acts = [mock.Mock(id="1", start=a.summary.start), mock.Mock(id="2", start=b.summary.start)]
        self.assertEqual({v["id"] for v in match_feed([a, b], acts).values()}, {"1", "2"})

    def test_dated_names_keep_the_old_key(self):
        e = self.entry("C:/a/2026-12-16-19-38-03.fit.gz")
        self.assertEqual((e.file_id, e.out_stem), ("2026-12-16-19-38-03.fit.gz", "2026-12-16-19-38-03"))
        no_start = Entry(Path("C:/a/activity.fit"), 1, 0.0, None)
        self.assertEqual((no_start.file_id, no_start.out_stem), ("activity.fit", "activity"))

    def test_record_from_before_the_change(self):
        a, b = self.entry("C:/a/activity.fit"), self.entry("C:/b/activity.fit", 1_790_100_000.0)
        self.history.data["activity.fit"] = {"status": "sent", "info": "x", "path": str(a.path)}
        self.assertEqual((self.history.is_done(a), self.history.is_done(b)), (True, False))
        self.history.mark(b, "saved")
        self.assertTrue(self.history.is_done(a))
        self.history.mark(a, "failed")
        self.assertEqual(set(self.history.data), {a.file_id, b.file_id})
        self.assertFalse(self.history.is_done(a))

    def test_undone_replacement_is_not_sent_again(self):
        e = self.entry("C:/a/2026-12-16-19-38-03.fit")
        self.history.mark(e, "sent", "https://connect.garmin.com/modern/activity/7")
        for name in (e.file_id, "inny.fit"):                    # drugi: podmieniony dawną aplikacją, bez wpisu w historii
            self.history.mark_undone(name)
        h = History(self.dir / "history.json")
        self.assertEqual((h.is_done(e), h.is_open(e), h.get(e)["info"]), (False, False, ""))
        self.assertIn("cofnięto", h.describe(e))
        self.assertEqual(auto_candidates([e, self.entry("C:/a/inny.fit")], h, 0, e.mtime + 9999), [])
        h.mark(e, "sent")
        self.assertTrue(h.is_done(e))
        plain = self.entry("C:/a/activity.fit")
        h.mark(plain, "sent", "x")
        h.mark_undone("activity.fit")
        self.assertFalse(h.is_open(plain))


class SafeWriteTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / "sub" / "history.json"

    def test_interrupted_write_keeps_the_old_file(self):
        files.write_text(self.path, "stare ąę")
        with mock.patch.object(files.os, "fsync", side_effect=OSError("brak miejsca")):
            self.assertRaises(OSError, files.write_text, self.path, "nowe")
        self.assertEqual(self.path.read_text(encoding="utf-8"), "stare ąę")

    def test_waits_for_a_file_in_use(self):
        real, calls = files.os.replace, []

        def replace(a, b):
            calls.append(a)
            if len(calls) < 3:
                raise PermissionError(b)
            real(a, b)

        with mock.patch.object(files.os, "replace", replace), mock.patch.object(files.time, "sleep"):
            files.write_text(self.path, "nowe")
        self.assertEqual(self.path.read_text(encoding="utf-8"), "nowe")
        with mock.patch.object(files.os, "replace", side_effect=PermissionError), mock.patch.object(files.time, "sleep"):
            self.assertRaises(PermissionError, files.write_text, self.path, "x")

    def test_every_data_file_is_written_safely(self):
        """Zwykłe write_text zostaje tylko tam, gdzie plik i tak jest podmieniany albo nie jest danymi aplikacji."""
        allowed = {"files.py", "renames.py", "strava_api.py", "switcher.py", "migrate.py"}
        self.assertEqual({p.name for p in HERE.parent.glob("*.py")
                          if ".write_text(" in p.read_text(encoding="utf-8")} - allowed, set())


@unittest.skipUnless(ZWIFT_FIT.exists(), f"brak pliku testowego {ZWIFT_FIT}")
class ScanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.src = self.tmp / "Activities"
        self.src.mkdir()
        shutil.copy(ZWIFT_FIT, self.src / "2026-12-16-19-38-03.fit")
        shutil.copy(ZWIFT_FIT, self.src / "inProgressActivity.fit")   # ma być pominięty
        (self.src / "2026-12-16-19-33-09.fit").write_bytes(b"\x0e\x10" + b"\x00" * 6 + b".FIT" + b"\x00" * 4)
        (self.src / "notatka.txt").write_text("x")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_scan_and_cache(self):
        cache = SummaryCache(self.tmp / "cache.json")
        entries = scan_folder(self.src, cache)
        names = [e.path.name for e in entries]
        self.assertEqual(sorted(names), ["2026-12-16-19-33-09.fit", "2026-12-16-19-38-03.fit"])
        good = next(e for e in entries if e.path.name == "2026-12-16-19-38-03.fit")
        self.assertFalse(good.is_short)
        empty = next(e for e in entries if e.path.name == "2026-12-16-19-33-09.fit")
        self.assertTrue(empty.is_short)
        # drugi odczyt korzysta z pamięci podręcznej
        cache2 = SummaryCache(self.tmp / "cache.json")
        self.assertIsNotNone(cache2.get(good.path, good.size, good.mtime))

    def test_history(self):
        h = History(self.tmp / "history.json")
        p = Entry(self.src / "2026-12-16-19-38-03.fit", 1, 0.0, None)
        self.assertFalse(h.is_done(p))
        h.mark(p, "sent", "https://connect.garmin.com/modern/activity/1")
        self.assertTrue(History(self.tmp / "history.json").is_done(p))
        self.assertIn("wysłano", h.describe(p))

    def test_names(self):
        entry = next(e for e in scan_folder(self.src, SummaryCache(self.tmp / "c.json"))
                     if e.path.name == "2026-12-16-19-38-03.fit")
        n = Names(self.tmp / "names.json")
        self.assertEqual(n.get(entry), "Watopia – trening")
        n.set(entry, "  Cadence in Control  ")
        self.assertEqual(Names(self.tmp / "names.json").get(entry), "Cadence in Control")
        n.set(entry, "")                      # pusta nazwa = wróć do automatycznej
        self.assertEqual(Names(self.tmp / "names.json").get(entry), "Watopia – trening")

    def test_auto_candidates(self):
        import time as _t
        entries = scan_folder(self.src, SummaryCache(self.tmp / "c.json"))
        good = next(e for e in entries if not e.is_short)
        h = History(self.tmp / "history.json")
        now = _t.time()
        good.mtime = now - 300
        self.assertEqual(auto_candidates(entries, h, since=now - 600, now=now), [good])   # nowy i pełny
        self.assertEqual(auto_candidates(entries, h, since=now - 100, now=now), [])       # sprzed włączenia
        good.mtime = now - 30
        self.assertEqual(auto_candidates(entries, h, since=now - 600, now=now), [])       # jeszcze zapisywany
        good.mtime = now - 300
        h.mark(good, "failed", "x")
        self.assertEqual(auto_candidates(entries, h, since=now - 600, now=now), [])       # nieudanych nie ponawia

    def test_cleanup_candidates(self):
        now = 1_000_000.0
        folder = self.tmp / "acts"
        folder.mkdir(exist_ok=True)
        long_ = next(e for e in scan_folder(self.src, SummaryCache(self.tmp / "c2.json")) if not e.is_short)

        def mk(name, summary, mtime=now - 3600, error="", where=folder):
            return Entry(where / name, 100, mtime, summary, error)

        short_sum = type(long_.summary)(**{**long_.summary.__dict__, "elapsed_s": 30})
        short = mk("a.fit", short_sum)
        cands = cleanup_candidates([
            short,
            mk("b.fit", long_.summary),                       # długi
            mk("c.fit", None, error="uszkodzony"),           # nieczytelny
            mk("d.fit", short_sum, mtime=now - 60),          # świeży
            mk("e.fit", short_sum, where=self.tmp),          # spoza folderu
        ], [folder], now)
        self.assertEqual(cands, [short])

    def test_missing_folder(self):
        with self.assertRaises(FileNotFoundError):
            scan_folder(self.tmp / "brak", SummaryCache(self.tmp / "c.json"))


if __name__ == "__main__":
    unittest.main()
