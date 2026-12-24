"""Testy pracy w tle: zakres feedu Zwifta, zapis renames.json partiami, autostart kopii (bez sieci)."""

import queue
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import app as A  # noqa: E402
import background  # noqa: E402
from fit_signature import FitSummary  # noqa: E402
from library import Entry  # noqa: E402
from renames import RenameLog  # noqa: E402

DAY = 86400


def ride(name: str, days_ago: float) -> Entry:
    ts = time.time() - days_ago * DAY
    return Entry(Path("C:/Zwift/Activities") / name, 1000, ts, FitSummary(start=ts, elapsed_s=3600, timer_s=3600))


def fake_app(full_sync_at: float = 1.0):
    """Minimalny obiekt z polami, których używają _sync_zwift / _refresh_worker / _auto_worker."""
    zwift = mock.Mock(logged_in=True)
    zwift.activities.return_value = []
    zwift.has_saved_tokens.return_value = True
    names = mock.Mock(feed={})
    names.update_feed.return_value = 0
    fake = SimpleNamespace(zwift=zwift, names=names, q=queue.Queue(), log=lambda m: None,
                           settings=SimpleNamespace(zwift_full_sync_at=full_sync_at, from_feed=False,
                                                    source_dirs=lambda: [Path(".")]),
                           history=mock.Mock(), entries={}, cache=None, added=set(), _garmin_pause_until=0.0)
    fake._process_worker = mock.Mock(return_value=[])
    fake._ensure_garmin = mock.Mock(return_value=True)
    fake._sync_zwift = lambda *a, **k: A.App._sync_zwift(fake, *a, **k)
    fake._sync_zwift_full = lambda *a, **k: A.App._sync_zwift_full(fake, *a, **k)
    fake._is_new = lambda e: True
    fake.feeds = {"mywhoosh": SimpleNamespace(file_prefix="mywhoosh-")}
    fake._is_other = lambda e: A.App._is_other(fake, e)
    fake._auto_allowed = lambda e: A.App._auto_allowed(fake, e)
    fake._download_others = mock.Mock()
    return fake


class FeedRangeTest(unittest.TestCase):
    def setUp(self):
        self.files = [ride("old.fit", 400), ride("month.fit", 20), ride("new.fit", 1)]

    def oldest_asked(self, fake) -> float:
        return fake.zwift.activities.call_args[0][0]

    def test_recent_only_by_default(self):
        fake = fake_app()
        self.assertTrue(A.App._sync_zwift(fake, self.files))
        # najstarszy plik z ostatnich 30 dni minus dzień zapasu — nie plik sprzed 400 dni
        self.assertGreater(self.oldest_asked(fake), time.time() - (A.FEED_RECENT_DAYS + 2) * DAY)

    def test_full_when_asked(self):
        fake = fake_app()
        A.App._sync_zwift(fake, self.files, recent_days=None)
        self.assertLess(self.oldest_asked(fake), time.time() - 399 * DAY)

    def test_nothing_recent_means_no_request(self):
        fake = fake_app()
        self.assertTrue(A.App._sync_zwift(fake, [ride("old.fit", 400)]))
        fake.zwift.activities.assert_not_called()

    def test_refresh_does_full_sync_once(self):
        for full_at, expect_full in ((0.0, True), (123.0, False)):
            fake = fake_app(full_sync_at=full_at)
            fake._update_ftp = mock.Mock()
            with mock.patch.object(A, "scan_folders", return_value=self.files):
                A.App._refresh_worker(fake)
            fake._update_ftp.assert_called_once_with(force=True)
            items = []
            while not fake.q.empty():
                items.append(fake.q.get()[0])
            self.assertEqual("feed_full_done" in items, expect_full)
            if expect_full:
                self.assertLess(self.oldest_asked(fake), time.time() - 399 * DAY)
            else:
                self.assertGreater(self.oldest_asked(fake), time.time() - (A.FEED_RECENT_DAYS + 2) * DAY)

    def test_auto_worker_syncs_only_new_files(self):
        fake = fake_app()
        fake.settings = SimpleNamespace(from_feed=False, source_dirs=lambda: [Path(".")], auto_send=True,
                                        auto_since=0.0, mywhoosh_since=0.0)
        fake.cache, fake._auto_waiting = None, set()
        new = ride("new.fit", 200 / DAY)       # zapisany 200 s temu — czeka na nazwę z feedu
        with mock.patch.object(A, "scan_folders", return_value=self.files + [new]), \
                mock.patch.object(A, "auto_candidates", return_value=[new]):
            fake.names.feed = {}
            A.App._auto_worker(fake)          # czeka na nazwę z feedu — nic nie wysyła
        oldest = self.oldest_asked(fake)
        self.assertAlmostEqual(oldest, new.start.timestamp() - DAY, delta=5)
        fake._process_worker.assert_not_called()
        fake._download_others.assert_called_once_with(quiet=True)

    def test_mywhoosh_ride_does_not_wait_for_zwift_name(self):
        fake = fake_app()
        fake.settings = SimpleNamespace(from_feed=False, source_dirs=lambda: [Path(".")], auto_send=True,
                                        auto_since=0.0, mywhoosh_since=0.0)
        fake.history.get.return_value = None
        new = ride("mywhoosh-new.fit", 200 / DAY)
        with mock.patch.object(A, "scan_folders", return_value=[new]), \
                mock.patch.object(A, "auto_candidates", return_value=[new]):
            A.App._auto_worker(fake)
        fake.zwift.activities.assert_not_called()
        self.assertEqual(fake._process_worker.call_args[0][0], [new.key])


class RenameLogBatchTest(unittest.TestCase):
    def test_saves_in_batches_and_on_flush(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "renames.json"
            log = RenameLog(p)
            for i in range(RenameLog.SAVE_EVERY - 1):
                log.record(i, "a", "b", "Strava")
            self.assertFalse(p.exists())
            log.record(999, "a", "b", "Strava")
            self.assertTrue(p.exists())
            log.record(1000, "x", "y", "Strava")
            self.assertNotIn("1000", RenameLog(p).data)
            log.flush()
            self.assertEqual(RenameLog(p).data["1000"]["old"], "x")


class AutostartTest(unittest.TestCase):
    def test_command_target(self):
        q = '"'
        self.assertEqual(background.command_target(f'{q}C:\\Apps\\Trainers2Connect.exe{q} --tray'),
                         Path("C:/Apps/Trainers2Connect.exe"))
        self.assertEqual(background.command_target(f'{q}C:\\Py\\pythonw.exe{q} {q}C:\\a b\\app.py{q} --tray'),
                         Path("C:/a b/app.py"))

    def test_repair_only_missing_target(self):
        with tempfile.TemporaryDirectory() as d:
            exists = Path(d) / "Trainers2Connect.exe"
            exists.write_bytes(b"")
            for cmd, should_fix in ((f'"{exists}" --tray', False), (f'"{Path(d) / "gone.exe"}" --tray', True),
                                    (None, False)):
                with mock.patch.object(background, "autostart_command", return_value=cmd), \
                        mock.patch.object(background, "set_autostart") as setter:
                    self.assertEqual(background.repair_autostart(), should_fix)
                    self.assertEqual(setter.called, should_fix)

    def test_is_this_copy(self):
        here = background.launch_command()
        with mock.patch.object(background, "autostart_command", return_value=here):
            self.assertTrue(background.autostart_is_this_copy())
        with mock.patch.object(background, "autostart_command", return_value='"C:\\Other\\Z.exe" --tray'):
            self.assertFalse(background.autostart_is_this_copy())
        with mock.patch.object(background, "autostart_command", return_value=None):
            self.assertIsNone(background.autostart_is_this_copy())


class EveryTest(unittest.TestCase):
    def test_reschedule_and_cancel(self):
        root = mock.Mock()
        root.after.side_effect = ["id1", "id2"]
        fired = []
        t = A.Every(root, lambda: fired.append(1))
        t.at(1000)
        t.at(500)                      # przesunięcie anuluje poprzednie
        root.after_cancel.assert_called_once_with("id1")
        t._fire()
        self.assertEqual(fired, [1])
        self.assertFalse(t.pending)


class CloseTest(unittest.TestCase):
    """X chowa aplikację do zasobnika, także gdy nic nie działa w tle."""

    def close(self, auto=False, names=False, available=True, times=1):
        fake = SimpleNamespace(settings=SimpleNamespace(auto_send=auto, auto_strava_names=names), tray=None, q=queue.Queue(),
                               _hidden_hint_shown=False, withdraw=mock.Mock(), quit_app=mock.Mock(), _sync_progress=mock.Mock())
        fake._ensure_tray = lambda: A.App._ensure_tray(fake)
        with mock.patch.object(background, "Tray", return_value=mock.Mock(available=available)) as tray:
            for _ in range(times):
                A.App.on_close(fake)
        self.assertEqual(tray.call_count, 1)
        return fake

    def test_hides_with_and_without_background_work(self):
        for auto, names in ((False, False), (True, False), (False, True), (True, True)):
            fake = self.close(auto, names, times=2)
            self.assertEqual((fake.withdraw.call_count, fake.quit_app.call_count), (2, 0))
            fake.tray.notify.assert_called_once()                       # podpowiedź tylko za pierwszym razem

    def test_quits_when_there_is_no_tray_icon(self):
        fake = self.close(available=False)
        fake.withdraw.assert_not_called()
        fake.quit_app.assert_called_once()


if __name__ == "__main__":
    unittest.main()
