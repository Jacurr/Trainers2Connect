"""Uszkodzone pliki i błędy Garmina: lista, kolejka okna i wysyłka mają działać dalej. Pliki FIT są tu sztuczne,
więc te testy nie potrzebują żadnego pliku z treningiem."""

import gzip
import queue
import struct
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import MethodType, SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import garminconnect  # noqa: E402

import app as A  # noqa: E402
import garmin_upload as gu  # noqa: E402
from fit_signature import FIT_EPOCH, SEMICIRCLE, Definition, FieldDef, FitError, fit_crc, is_fit, read_summary  # noqa: E402
from library import Entry, History, SummaryCache, auto_candidates, cleanup_candidates, scan_folder  # noqa: E402
from switcher import Journal  # noqa: E402

START = 1_790_000_000
LINK = gu.ACTIVITY_URL.format(5)


def fit(seconds: int, session: bool = True, start: int = START, gps: bool = True, timer: bool = False, created: int = 0,
        serial: int = 77) -> bytes:
    """Mały plik FIT: file_id (z datą utworzenia, gdy podana), punkt co sekundę i (opcjonalnie) podsumowanie oraz zdarzenia
    start/stop."""
    t0 = start - FIT_EPOCH
    lat, lon = (int(-11.64 / SEMICIRCLE), int(166.95 / SEMICIRCLE)) if gps else (0x7FFFFFFF, 0x7FFFFFFF)
    out = bytearray(Definition(0, False, [FieldDef(0, 1, 0), FieldDef(1, 2, 0x84), FieldDef(2, 2, 0x84),
                                          FieldDef(3, 4, 0x8C), *([FieldDef(4, 4, 0x86)] if created else [])], []).encode(0x40))
    out += b"\x00" + struct.pack("<BHHI", 4, 260, 1, serial) + (struct.pack("<I", created - FIT_EPOCH) if created else b"")
    event = Definition(21, False, [FieldDef(253, 4, 0x86), FieldDef(0, 1, 0), FieldDef(1, 1, 0)], []).encode(0x43)
    if timer:
        out += event + b"\x03" + struct.pack("<IBB", t0, 0, 0)
    out += Definition(20, False, [FieldDef(253, 4, 0x86), FieldDef(0, 4, 0x85), FieldDef(1, 4, 0x85)], []).encode(0x41)
    for i in range(seconds + 1):
        out += b"\x01" + struct.pack("<Iii", t0 + i, lat, lon)
    if timer:
        out += b"\x03" + struct.pack("<IBB", t0 + seconds, 0, 4)
    if session:
        out += Definition(18, False, [FieldDef(253, 4, 0x86), FieldDef(2, 4, 0x86), FieldDef(7, 4, 0x86)], []).encode(0x42)
        out += b"\x02" + struct.pack("<III", t0 + seconds, t0, seconds * 1000)
    head = bytes([14, 0x20, 0, 0]) + struct.pack("<I", len(out)) + b".FIT"
    data = head + struct.pack("<H", fit_crc(head)) + bytes(out)
    return data + struct.pack("<H", fit_crc(data))


class TempCase(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.acts = self.dir / "Activities"
        self.acts.mkdir()

    def scan(self) -> dict[str, Entry]:
        return {e.path.name: e for e in scan_folder(self.acts, SummaryCache(self.dir / "cache.json"))}


class DamagedFilesTest(TempCase):
    def test_ride_without_summary_is_not_empty(self):
        s = read_summary(fit(3600, session=False))
        self.assertEqual((s.start, s.elapsed_s), (START, 3600))
        self.assertEqual(read_summary(fit(3600)).elapsed_s, 3600)
        self.assertEqual(read_summary(fit(30, session=False)).elapsed_s, 30)

    def test_only_really_short_files_go_to_recycle_bin(self):
        ride = fit(3600)
        unfinished = bytearray(ride)
        unfinished[4:8] = bytes(4)                               # zapis przerwany przed uzupełnieniem nagłówka
        files = {"cala.fit": ride, "bez_sesji.fit": fit(3600, session=False), "ucieta.fit": ride[:len(ride) // 2],
                 "naglowek.fit": bytes(unfinished), "krotka.fit": fit(30), "krotka_bez_sesji.fit": fit(30, session=False),
                 "pusta.fit": ride[:4] + bytes(4) + b".FIT" + bytes(4)}
        for name, data in files.items():
            (self.acts / name).write_bytes(data)
        entries = self.scan()
        later = time.time() + 3600
        self.assertEqual({e.path.name for e in cleanup_candidates(list(entries.values()), [self.acts], later)},
                         {"krotka.fit", "krotka_bez_sesji.fit", "pusta.fit"})
        self.assertEqual({n for n, e in entries.items() if e.error}, {"ucieta.fit", "naglowek.fit"})
        self.assertEqual({e.path.name for e in auto_candidates(list(entries.values()), History(self.dir / "h.json"),
                                                               0, later)}, {"cala.fit", "bez_sesji.fit"})

    def test_every_cut_gives_fit_error(self):
        plain = fit(3, gps=False)
        for data in (plain, gzip.compress(plain)):
            for n in range(len(data)):
                try:
                    read_summary(data[:n])
                except FitError:
                    pass
        self.assertFalse(is_fit(gzip.compress(plain)[:40]))

    def test_damaged_file_does_not_hide_others(self):
        (self.acts / "dobry.fit").write_bytes(fit(600))
        (self.acts / "zly.fit.gz").write_bytes(gzip.compress(fit(600))[:200])
        entries = self.scan()
        self.assertFalse(entries["dobry.fit"].error)
        self.assertTrue(entries["zly.fit.gz"].error)

    def test_file_vanishing_during_scan(self):
        for name in ("a.fit", "b.fit"):
            (self.acts / name).write_bytes(fit(600))
        real = Path.stat

        def stat(p, **kw):
            if p.name == "a.fit":
                raise FileNotFoundError(p)
            return real(p, **kw)

        with mock.patch.object(Path, "is_file", lambda p: True), mock.patch.object(Path, "stat", stat):
            self.assertEqual(set(self.scan()), {"b.fit"})


class FakeApp:
    """Metody App na obiekcie bez okna."""

    blocked = A.App.blocked

    def __init__(self, folder: Path, uploader):
        self.settings = SimpleNamespace(processed_dir=folder / "out", product=3288, serial=1, garmin_mode="import",
                                        from_feed=False, auto_send=True, auto_since=0.0, garmin_email="",
                                        source_dirs=lambda: [folder], zwift_dirs=lambda: [folder], ftp_auto=False,
                                        ftp_for=lambda source: 0, activity_backup_dir=folder / "kopie")
        self.feeds, self._ftp_checked = {}, {}
        self.uploader, self.history, self.cache = uploader, History(folder / "history.json"), None
        self.q, self.logs = queue.Queue(), []
        self.entries, self.checked, self.added = {}, set(), set()
        self.journal = Journal(folder / "journal.json")
        self.instance, self.busy, self.garmin_checking, self._garmin_pause_until = None, True, True, 0.0
        self._auto_tries, self._auto_login_warned = {}, False
        self._queued, self._ui_busy, self._busy_owner, self.running = None, False, None, False
        self.zwift = mock.Mock(logged_in=False, has_saved_tokens=lambda: False)
        self.names = mock.Mock(get=lambda e: e.path.stem)
        self.after, self._fill_tree, self._window_hidden = mock.Mock(), mock.Mock(), lambda: False
        self._download_others, self._auto_allowed = mock.Mock(), lambda e: True

    def log(self, text):
        self.logs.append(text)

    def __getattr__(self, name):
        return MethodType(getattr(A.App, name), self)

    def sent_to_window(self) -> list[tuple]:
        return list(self.q.queue)


class UploadTest(TempCase):
    def make(self, n: int = 1, **uploader):
        fake = FakeApp(self.dir, mock.Mock(logged_in=True, **uploader))
        for i in range(n):
            p = self.acts / f"r{i}.fit"
            p.write_bytes(fit(600, start=START + i * 4000))
            e = Entry(p, 1, time.time() - 600, read_summary(p.read_bytes()))
            fake.entries[e.key] = e
        return fake, list(fake.entries), {k: f"Nazwa {i}" for i, k in enumerate(fake.entries)}

    def test_name_is_set_also_when_garmin_returns_id(self):
        api = mock.Mock()
        api.import_activity.return_value = {"detailedImportResult": {"successes": [{"internalId": 5}]}}
        fake, keys, names = self.make()
        fake.uploader = gu.GarminUploader(self.dir / "t.json")
        fake.uploader.api = api
        self.assertEqual(fake._process_worker(keys, names, True), ["Nazwa 0"])
        api.set_activity_name.assert_called_once_with("5", "Nazwa 0")
        api.get_activities_by_date.assert_not_called()           # ID znane — nie trzeba szukać
        self.assertEqual(fake.history.get(fake.entries[keys[0]])["info"], LINK)

    def test_merged_ride_is_named_too(self):
        fake, _, _ = self.make(2, **{"send.return_value": LINK, "list_activities.return_value": []})
        with mock.patch("merge_send.time.sleep"), mock.patch.object(fake, "call_main", create=True):
            fake._merge_worker(list(fake.entries.values()), "Razem", True)
        self.assertTrue(all((r["status"], r["info"]) == ("merged", LINK) for r in fake.history.data.values()), fake.logs)
        fake.uploader.rename.assert_called_once_with(5, "Razem")

    def test_rate_limit_stops_sending_and_pauses_auto(self):
        fake, keys, names = self.make(3, **{"send.side_effect": gu.GarminRateLimited("limit")})
        self.assertEqual(fake._process_worker(keys, names, True, interactive=False), [])
        self.assertEqual(fake.uploader.send.call_count, 1)
        self.assertEqual(fake.history.data, {})                  # nie „nieudane” — automat wyśle je później
        with mock.patch.object(A, "scan_folders", return_value=list(fake.entries.values())):
            fake._auto_worker()
            self.assertEqual(fake.uploader.send.call_count, 1)
            fake._garmin_pause_until, fake.uploader.send.side_effect = 0.0, None
            fake.uploader.send.return_value = fake.uploader.name_uploaded.return_value = LINK
            fake._auto_worker()
        self.assertEqual(fake.uploader.send.call_count, 4)

    def auto(self, fake) -> list[str]:
        """Jedno sprawdzenie automatu po przerwie; zwraca powiadomienia."""
        fake.q, fake._garmin_pause_until = queue.Queue(), 0.0
        with mock.patch.object(A, "scan_folders", return_value=list(fake.entries.values())):
            fake._auto_worker()
        return [m[1] for m in fake.sent_to_window() if m[0] == "notify"]

    def test_auto_retries_and_then_tells(self):
        fake, _, _ = self.make(1, **{"send.side_effect": gu.GarminError("brak sieci")})
        for _ in range(A.AUTO_TRIES - 1):
            self.assertEqual(self.auto(fake), [])
            self.assertGreater(fake._garmin_pause_until, time.time())
            self.assertEqual(fake.history.data, {})
        text, = self.auto(fake)
        self.assertIn("r0", text)
        self.assertEqual(self.auto(fake), [])                    # koniec prób — bez kolejnych powiadomień
        self.assertEqual(fake.uploader.send.call_count, A.AUTO_TRIES)

    def test_auto_recovers_after_network_failure(self):
        fake, _, _ = self.make(1, **{"send.side_effect": [gu.GarminError("brak sieci"), LINK],
                                     "name_uploaded.return_value": LINK})
        self.assertEqual(self.auto(fake), [])
        self.assertEqual(self.auto(fake), ["Wysłano do Garmin Connect: r0"])

    def test_auto_does_not_retry_rejected_file(self):
        api = mock.Mock()
        api.import_activity.return_value = {"detailedImportResult": {"failures": [{"messages": [{"content": "zły"}]}]}}
        fake, _, _ = self.make()
        fake.uploader = gu.GarminUploader(self.dir / "t.json")
        fake.uploader.api = api
        self.assertEqual(len(self.auto(fake)), 1)
        self.assertEqual(self.auto(fake), [])
        self.assertEqual(api.import_activity.call_count, 1)

    def test_manual_failure_is_recorded_at_once(self):
        fake, keys, names = self.make(1, **{"send.side_effect": gu.GarminError("brak sieci")})
        fake._process_worker(keys, names, True)
        self.assertEqual([r["status"] for r in fake.history.data.values()], ["failed"])

    def test_missing_login_is_told_once(self):
        fake, _, _ = self.make()
        fake.uploader = gu.GarminUploader(self.dir / "t.json")
        self.assertEqual([len(self.auto(fake)) for _ in range(3)], [1, 0, 0])
        self.assertFalse((self.dir / "out").exists())            # bez logowania pliki nie są przetwarzane w kółko
        fake.uploader.token_path.write_text("{}")
        with mock.patch.object(garminconnect.Garmin, "login",
                               side_effect=garminconnect.GarminConnectConnectionError("offline")):
            fake._auto_login_warned = False
            self.assertEqual(self.auto(fake), [])                 # brak sieci to nie brak logowania

    def test_nearest_activity_is_named(self):
        def item(aid, shift):
            when = datetime.fromtimestamp(START + shift, timezone.utc)
            return {"activityId": aid, "deviceId": 1, "startTimeGMT": f"{when:%Y-%m-%d %H:%M:%S}"}

        api = mock.Mock(**{"get_activities_by_date.return_value": [item(1, -40), item(2, 0)]})
        self.assertEqual(gu.find_uploaded(api, START, 1), 2)     # 1 — nagranie zegarka z tym samym numerem

    def test_rate_limit_at_login(self):
        token = self.dir / "t.json"
        token.write_text("{}")
        fake, keys, names = self.make(3)
        fake.uploader = gu.GarminUploader(token)
        fake._refresh_worker = lambda: None
        with mock.patch.object(garminconnect.Garmin, "login",
                               side_effect=garminconnect.GarminConnectTooManyRequestsError("429")) as login:
            self.assertRaises(gu.GarminRateLimited, fake.uploader.login_with_tokens)
            fake._startup_worker()
            self.assertIn(("garmin",), fake.sent_to_window())     # kafelek nie zostaje na „Sprawdzam…”
            login.reset_mock()
            fake._process_worker(keys, names, True, interactive=False)
            self.assertEqual(login.call_count, 1)
        self.assertTrue(token.exists())
        self.assertGreater(fake._garmin_pause_until, time.time())

    def test_tiles_are_released_when_refresh_fails(self):
        fake, _, _ = self.make()
        fake._refresh_worker = mock.Mock(side_effect=RuntimeError("x"))
        self.assertRaises(RuntimeError, fake._startup_worker)
        self.assertEqual(fake.sent_to_window(), [("garmin",), ("zwift",)])

    def test_expired_session_asks_for_login(self):
        u = gu.GarminUploader(self.dir / "t.json")
        for call in (lambda: u.list_activities("2026-01-01", "2026-01-02"), lambda: u.download_original(1),
                     lambda: u.delete(1), lambda: u.exists(1), lambda: u.activity_name(1), lambda: u.rename(1, "x")):
            self.assertRaises(gu.GarminNeedsLogin, call)
        u.api = mock.Mock(**{"delete_activity.side_effect": garminconnect.GarminConnectAuthenticationError("401")})
        self.assertRaises(gu.GarminNeedsLogin, u.delete, 1)
        self.assertFalse(u.logged_in)


class WindowQueueTest(TempCase):
    def make(self):
        fake = FakeApp(self.dir, mock.Mock())
        for name in ("a", "b", "dodany"):
            p = self.dir / f"{name}.fit"
            p.write_bytes(b"x")
            e = Entry(p, 1, 0.0, None)
            fake.entries[e.key] = e
        return fake, list(fake.entries.values())

    def test_error_in_one_message_does_not_stop_the_queue(self):
        fake, _ = self.make()
        fake.settings.save = mock.Mock(side_effect=OSError("brak miejsca"))
        fake._set_busy = mock.Mock()
        fake.q.put(("feed_full_done",))
        fake.q.put(("done",))
        fake._poll()
        fake._set_busy.assert_called_once_with(False)
        fake.after.assert_called_once()
        self.assertTrue(any("brak miejsca" in m for m in fake.logs))

    def test_broken_log_does_not_loop(self):
        fake, _ = self.make()
        fake.log = lambda text: fake.q.put(("log", text))
        fake._append_log = mock.Mock(side_effect=RuntimeError("x"))
        fake.log("a")
        with mock.patch.object(A.traceback, "print_exc"):
            fake._poll()
        fake._append_log.assert_called_once()
        fake.after.assert_called_once()

    def quiet_task(self):
        """Aplikacja w trakcie cichego sprawdzania w tle; zadania ruszają od razu, bez wątków."""
        fake, _ = self.make()
        fake.shown = []

        def set_busy(busy, ui=True):
            fake.busy = busy
            if ui:
                fake._ui_busy = busy
                fake.shown.append(busy)

        fake._set_busy = set_busy
        fake.busy = False
        thread = mock.patch.object(A.threading, "Thread", lambda target, daemon: mock.Mock(start=target))
        with mock.patch.object(A.threading, "Thread"):
            fake.run_bg(mock.Mock(), quiet=True)                 # wątek „trwa” — nie wysłał jeszcze „done”
        thread.start()
        self.addCleanup(thread.stop)
        self.assertEqual((fake.busy, fake.blocked), (True, False))
        return fake

    def test_click_during_background_check_is_not_lost(self):
        fake, task, second = self.quiet_task(), mock.Mock(), mock.Mock()
        fake.run_bg(task, 1, 2, owner="okno")
        task.assert_not_called()
        self.assertTrue(fake.blocked)                            # okno od razu pokazuje pracę
        fake.run_bg(second)                                      # przyciski są już wyłączone
        fake.q.put(("done",))
        fake._poll()
        task.assert_called_once_with(1, 2)
        second.assert_not_called()
        self.assertEqual((fake.busy, fake.blocked, fake._queued), (False, False, None))

    def test_quiet_check_does_not_queue(self):
        fake, task = self.quiet_task(), mock.Mock()
        fake.run_bg(task, quiet=True)
        fake.q.put(("done",))
        fake._poll()
        task.assert_not_called()

    def test_stop_drops_waiting_task(self):
        fake, task = self.quiet_task(), mock.Mock()
        fake.run_bg(task)
        fake.on_stop()
        self.assertEqual((fake.busy, fake.blocked), (True, False))
        fake.q.put(("done",))
        fake._poll()
        task.assert_not_called()
        self.assertFalse(fake.busy)

    def test_quit_ends_the_loop(self):
        fake, _ = self.make()
        fake.quit_app = lambda: True
        fake.q.put(("quit",))
        fake._poll()
        fake.after.assert_not_called()

    def test_added_file_stays_on_the_list(self):
        fake, (a, b, extra) = self.make()
        fake.added, fake.checked = {extra.key}, {extra.key, b.key}
        fake.q.put(("entries", [a]))
        fake._poll()
        self.assertEqual((set(fake.entries), fake.checked), ({a.key, extra.key}, {extra.key}))
        extra.path.unlink()                                       # usunięty z dysku znika też z listy
        fake.q.put(("entries", [a]))
        fake._poll()
        self.assertEqual(set(fake.entries), {a.key})

    def test_added_file_is_not_a_change_in_folders(self):
        fake, (a, b, extra) = self.make()
        fake.added = {extra.key}
        for found, changed in (([a, b], False), ([a], True)):
            fake.q = queue.Queue()
            with mock.patch.object(A, "scan_folders", return_value=found), \
                    mock.patch.object(A, "auto_candidates", return_value=[]):
                fake._auto_worker()
            self.assertEqual([m[0] for m in fake.sent_to_window()], ["entries"] if changed else [])


if __name__ == "__main__":
    unittest.main()
