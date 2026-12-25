"""Wysyłka scalonego treningu i usuwanie pojedynczych jazd. Pliki FIT są sztuczne, a Garmin to atrapa, która odrzuca duplikaty
tak jak prawdziwy: po dacie utworzenia razem z numerem seryjnym."""

import io
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import app as A  # noqa: E402
import merge_send as ms  # noqa: E402
from fit_merge import FILE_CREATED, _parse, merge_fit  # noqa: E402
from fit_signature import FIT_EPOCH, MESG_FILE_ID, read_summary  # noqa: E402
from garmin_upload import ACTIVITY_URL, ActivityNotFound, DuplicateActivity, GarminError, GarminNeedsLogin  # noqa: E402
from library import Entry  # noqa: E402
from switcher import Group, Journal, RunConfig, _signed_by_us, joined_serial, merged_serial  # noqa: E402
from test_errors import START, FakeApp, TempCase, fit  # noqa: E402

SERIAL = 1234


def identity(data: bytes) -> tuple[int, int]:
    f = next(m for m in _parse(data)[0] if m.d.global_num == MESG_FILE_ID)
    return f.get(FILE_CREATED), f.get(3)


class FakeGarmin:
    logged_in = True

    def __init__(self):
        self.acts: dict[int, dict] = {}
        self.files: dict[int, bytes] = {}
        self.calls: list[tuple] = []
        self.hidden = 0            # tyle razy lista nie pokaże jeszcze nowej aktywności
        self.fail: dict[str, Exception] = {}
        self.new: set[int] = set()

    def add(self, data: bytes, kind: str = "virtual_ride", device: int | None = -1, minutes: float | None = None) -> int:
        s, aid = read_summary(data), 100 + len(self.files)
        self.files[aid] = data
        self.acts[aid] = {"activityId": aid, "activityName": "Zwift - Zone 2", "activityType": {"typeKey": kind},
                          "startTimeGMT": datetime.fromtimestamp(s.start, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                          "elapsedDuration": minutes * 60 if minutes else s.elapsed_s, "manufacturer": "GARMIN",
                          "deviceId": identity(data)[1] if device == -1 else device}
        return aid

    def list_activities(self, lo, hi):
        if self.new and "list" in self.fail:
            raise self.fail["list"]
        if self.new and self.hidden:
            self.hidden -= 1
            return [a for i, a in self.acts.items() if i not in self.new]
        return list(self.acts.values())

    def send(self, path, mode):
        data = Path(path).read_bytes()
        self.calls.append(("send", mode))
        if identity(data) in [identity(self.files[i]) for i in self.acts]:
            raise DuplicateActivity("duplikat")
        self.new.add(aid := self.add(data))
        return "wysłano"

    def rename(self, aid, title):
        self.acts[aid]["activityName"] = title

    def download_original(self, aid):
        self.calls.append(("backup", aid))
        if "backup" in self.fail:
            raise self.fail["backup"]
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            z.writestr("a.fit", self.files[aid])
        return b.getvalue()

    def delete(self, aid):
        self.calls.append(("delete", aid))
        if "delete" in self.fail:
            raise self.fail["delete"]
        if aid not in self.acts:
            raise ActivityNotFound("brak")
        del self.acts[aid]

    def did(self, what: str) -> list:
        return [c[1] for c in self.calls if c[0] == what]


class MergeCase(TempCase):
    def setUp(self):
        super().setUp()
        self.gw, self.rides, self.logs = FakeGarmin(), [], []
        for i in range(3):
            p = self.acts / f"r{i}.fit"
            data = fit(600, start=START + i * 700, created=START + i * 700 - 60, serial=SERIAL)
            p.write_bytes(data)
            self.rides.append(Entry(p, 1, time.time(), read_summary(data)))
        self.cfg = RunConfig(self.dir / "out", self.dir / "kopie", 4267, SERIAL)

    def upload_singles(self) -> list[int]:
        return [self.gw.add(e.path.read_bytes()) for e in self.rides]

    def merged(self, serial: int | None = None, shift: int = 2) -> Path:
        from power_stats import sign_ride
        data = merge_fit([e.path.read_bytes() for e in self.rides], shift).data
        p = self.dir / "scalone.fit"
        p.write_bytes(sign_ride(data, 4267, serial or merged_serial(SERIAL))[0].data)
        return p

    def send(self, remove=True, path=None, ours=(), with_watch=()):
        path = path or self.merged()
        s = read_summary(path.read_bytes())
        return ms.send_merged(path, (s.start, s.start + s.elapsed_s), self.rides, self.gw, self.cfg, "Razem", remove, set(ours),
                              set(with_watch), self.logs.append, wait=lambda s: None)


class SendMergedTest(MergeCase):
    def test_singles_are_replaced_by_merged_one(self):
        old = self.upload_singles()
        watch = self.gw.add(fit(2000, start=START), "indoor_cycling", device=SERIAL)     # nagranie z zegarka zostaje
        self.gw.hidden = 3
        res = self.send()
        self.assertEqual((sorted(res.deleted), res.problems, res.already), (old, [], False))
        self.assertEqual(set(self.gw.acts), {watch, res.id})
        self.assertEqual(self.gw.acts[res.id]["activityName"], "Razem")
        self.assertEqual(self.gw.did("backup"), old)
        kinds = [c[0] for c in self.gw.calls]
        self.assertLess(max(i for i, k in enumerate(kinds) if k == "backup"), kinds.index("delete"))   # najpierw komplet kopii
        self.assertEqual(len(list((self.dir / "kopie").glob("*.zip"))), 3)

    def test_works_without_strava_date_too(self):
        self.upload_singles()
        self.assertEqual(len(self.send(path=self.merged(shift=0)).deleted), 3)

    def test_singles_stay_when_not_asked(self):
        old = self.upload_singles()
        res = self.send(remove=False)
        self.assertEqual((res.deleted, set(self.gw.acts)), ([], {*old, res.id}))
        self.assertEqual(self.gw.did("backup"), [])

    def test_rejected_duplicate_is_an_error(self):
        """Numer i data jak w pierwszej jeździe — tak wysyłała wersja 1.1."""
        old = self.upload_singles()
        with self.assertRaises(ms.MergedRejected):
            self.send(path=self.merged(serial=SERIAL, shift=0))
        self.assertEqual((set(self.gw.acts), self.gw.did("delete")), (set(old), []))

    def test_nothing_deleted_until_merged_is_visible(self):
        old = self.upload_singles()
        self.gw.hidden = 99
        res = self.send()
        self.assertEqual((res.id, res.deleted, len(res.problems)), (None, [], 2))
        self.assertLessEqual(set(old), set(self.gw.acts))

    def test_list_error_after_upload_is_not_a_failed_upload(self):
        self.upload_singles()
        self.gw.fail["list"] = GarminError("sieć")
        res = self.send()
        self.assertEqual((res.deleted, len(res.problems)), ([], 2))

    def test_only_full_length_activity_counts_as_merged(self):
        """Aktywność z numerem scalonej, ale krótsza (np. scalone wcześniej dwie jazdy), nie wystarczy, żeby coś usunąć."""
        self.upload_singles()
        part = self.gw.add(fit(1300, start=START, created=START - 60, serial=merged_serial(SERIAL)))
        res = self.send()
        self.assertNotEqual(res.id, part)
        self.assertEqual(self.gw.did("send"), ["import"])
        self.assertIn(part, self.gw.acts)

    def test_other_merged_part_blocks(self):
        """Scalone wcześniej jazdy 1–2 mają ten sam numer i datę co scalone 1–3."""
        self.gw.add(fit(1300, start=START, created=START - 58, serial=merged_serial(SERIAL)))
        with self.assertRaises(ms.MergedRejected):
            self.send()

    def test_interrupted_run_is_finished_without_second_upload(self):
        old = self.upload_singles()
        self.gw.fail["delete"] = GarminNeedsLogin("wygasło")
        with self.assertRaises(GarminNeedsLogin):
            self.send()
        self.gw.fail.clear()
        res = self.send()
        self.assertEqual((res.already, res.deleted, self.gw.did("send")), (True, old, ["import"]))
        self.assertEqual(self.gw.did("backup"), old)          # kopie z pierwszej próby wystarczą

    def test_no_copy_no_delete(self):
        old = self.upload_singles()
        self.gw.fail["backup"] = GarminError("limit")
        res = self.send()
        self.assertEqual((res.deleted, self.gw.did("delete"), len(res.problems)), ([], [], 1))
        self.assertLessEqual(set(old), set(self.gw.acts))

    def test_rides_with_watch_data_stay(self):
        old = self.upload_singles()
        self.gw.acts[old[0]]["deviceId"] = joined_serial(SERIAL)
        res = self.send(with_watch={old[1]})
        self.assertEqual((res.deleted, len(res.problems)), ([old[2]], 2))

    def test_unknown_activity_is_never_deleted(self):
        old = self.upload_singles()
        self.gw.acts[old[0]]["deviceId"] = 99                 # np. ten sam plik wysłany przez kogoś innego
        self.gw.acts[old[1]]["deviceId"] = None               # bez numeru: tylko gdy znamy ją z historii
        self.gw.acts[old[2]]["deviceId"] = None
        self.assertEqual(self.send(ours={old[2]}).deleted, [old[2]])
        self.assertTrue(any("2 z 3" in t or "2 of 3" in t for t in self.logs), self.logs)


class IdentityTest(MergeCase):
    def test_numbers_are_different_and_valid(self):
        for s in (1, SERIAL, 1234567890, 0xFFFFFFFC, 0xFFFFFFFD, 0xFFFFFFFE):
            n = {s, joined_serial(s), merged_serial(s)}
            self.assertEqual(len(n), 3, s)
            self.assertTrue(all(0 < x < 0xFFFFFFFF for x in n), s)

    def test_created_date_is_shifted_only_on_request(self):
        first = identity(self.rides[0].path.read_bytes())[0]
        self.assertEqual(first, START - 60 - FIT_EPOCH)
        self.assertEqual(identity(self.merged(shift=0).read_bytes()), (first, merged_serial(SERIAL)))
        self.assertEqual(identity(self.merged(shift=2).read_bytes()), (first + 2, merged_serial(SERIAL)))

    def test_merged_ride_is_recognised_as_ours(self):
        s = read_summary(self.merged().read_bytes())
        a = SimpleNamespace(device_id=merged_serial(SERIAL), start=s.start, end=s.start + s.elapsed_s)
        self.assertTrue(_signed_by_us(a, self.rides, SERIAL))
        a.device_id = joined_serial(SERIAL)
        self.assertFalse(_signed_by_us(a, self.rides, SERIAL))


class MergeWorkerTest(MergeCase):
    def app(self) -> FakeApp:
        f = FakeApp(self.dir, self.gw)
        f.settings.serial, f.settings.activity_backup_dir = SERIAL, self.dir / "kopie"
        f.journal, f.told = Journal(self.dir / "journal.json"), []
        f.call_main = lambda fn: f.told.append(1)
        f.entries = {e.key: e for e in self.rides}
        return f

    def run_merge(self, f: FakeApp, *args) -> None:
        with mock.patch.object(ms.time, "sleep"):
            f._merge_worker(self.rides, "Razem", *args)

    def texts(self, f: FakeApp) -> list[str]:
        return [m[2] for m in f.sent_to_window() if m[0] == "status"][-3:]

    def test_success_is_saved_with_link(self):
        old, f = self.upload_singles(), self.app()
        self.run_merge(f, True, True)
        aid, = self.gw.acts
        self.assertNotIn(aid, old)
        self.assertEqual({(r["status"], r["info"]) for r in f.history.data.values()}, {("merged", ACTIVITY_URL.format(aid))}, f.logs)
        self.assertEqual(f.told, [])

    def test_rejection_is_not_shown_as_sent(self):
        """Wcześniej odrzucony scalony plik dostawał status „scalono i wysłano”, a jazdy traciły link do swoich aktywności."""
        old, f = self.upload_singles(), self.app()
        f.history.mark(self.rides[0], "sent", ACTIVITY_URL.format(old[0]))
        with mock.patch.object(A, "merged_serial", lambda s: s), mock.patch.object(A, "strava_shift", lambda *a: 0):
            self.run_merge(f, True, True)
        self.assertEqual(f.history.get(self.rides[0])["info"], ACTIVITY_URL.format(old[0]))
        self.assertEqual([f.history.get(e)["status"] for e in self.rides], ["sent", "failed", "failed"])
        self.assertEqual(len(f.told), 1)
        self.assertFalse(any("✔" in t for t in self.texts(f)), self.texts(f))
        self.assertEqual(set(self.gw.acts), set(old))

    def test_saving_only_keeps_history_of_sent_rides(self):
        f = self.app()
        f.history.mark(self.rides[0], "sent", "link")
        self.run_merge(f, False)
        self.assertEqual([f.history.get(e)["status"] for e in self.rides], ["sent", "merged_saved", "merged_saved"])
        self.assertEqual(self.gw.calls, [])

    def test_part_of_merged_rides_is_not_taken_for_the_old_workout(self):
        """Scalone 1–3, a potem tylko 1 i 3: ten sam początek i koniec, ale inny trening."""
        self.upload_singles()
        f = self.app()
        self.run_merge(f, True, True)
        aid, = self.gw.acts
        every, self.rides = self.rides, [self.rides[0], self.rides[2]]
        self.run_merge(f, True, True)
        self.assertEqual((set(self.gw.acts), len(self.gw.did("send")), len(f.told)), ({aid}, 1, 1))
        self.assertEqual({f.history.get(e)["info"] for e in every}, {ACTIVITY_URL.format(aid)})      # historia bez zmian
        self.gw.delete(aid)                                   # użytkownik usunął tamten
        self.run_merge(f, True, True)
        new, = self.gw.acts
        self.assertNotEqual(new, aid)
        self.assertEqual([f.history.get(e)["info"] for e in every], [ACTIVITY_URL.format(i) for i in (new, aid, new)])

    def test_rides_between_merged_ones_can_be_merged_too(self):
        """Jazdy 1 i 4 (np. z Watopii) scalone osobno, a 2 i 3 (z Londynu), które były pomiędzy nimi, też osobno."""
        p = self.acts / "r3.fit"
        p.write_bytes(fit(600, start=START + 2100, created=START + 2040, serial=SERIAL))
        every = [*self.rides, Entry(p, 1, time.time(), read_summary(p.read_bytes()))]
        f = self.app()
        f.entries = {e.key: e for e in every}
        for self.rides in ([every[0], every[3]], every[1:3]):
            self.run_merge(f, True, True)
        self.assertEqual((len(self.gw.acts), f.told), (2, []), f.logs)

    def test_same_rides_again_are_not_sent_twice(self):
        f = self.app()
        for _ in range(2):
            self.run_merge(f, True, True)
        self.assertEqual((len(self.gw.did("send")), f.told), (1, []))

    def test_watch_ride_from_journal_stays(self):
        old, f = self.upload_singles(), self.app()
        f.journal.update("r0.fit", merged=[old[0]], new_ids={"r0.fit": old[0]})
        self.run_merge(f, True, True)
        self.assertIn(old[0], self.gw.acts)
        self.assertEqual((len(self.gw.acts), len(f.told)), (2, 1))


if __name__ == "__main__":
    import unittest
    unittest.main()
