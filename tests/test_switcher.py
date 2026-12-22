"""Testy parowania jazd, dziennika i kolejności kroków wymiany (bez Garmina — atrapa)."""

import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from datetime import date, datetime
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from fit_signature import FitSummary, read_summary  # noqa: E402
from garmin_upload import ActivityNotFound, GarminError  # noqa: E402
from library import Entry  # noqa: E402
import switcher as sw  # noqa: E402

T0 = datetime(2025, 3, 10, 18, 0).timestamp()   # czas lokalny 10.03.2025 18:00


def ride(name: str, start: float, minutes: float, hr: int | None = 140, folder: str = "new", size: int = 1000):
    s = FitSummary(start=start, elapsed_s=minutes * 60, timer_s=minutes * 60, distance_m=minutes * 500,
                   avg_power=200, avg_hr=hr, manufacturer=260)
    return Entry(Path(f"C:/{folder}/{name}"), size, start, s)


def act(aid: int, start: float, minutes: float, type_key="indoor_cycling", manufacturer="GARMIN",
        name="Kolarstwo w pomieszczeniu", device=3503001687, hr=135):
    return sw.GarminAct(aid, name, type_key, start, start + minutes * 60, device, manufacturer, hr,
                        {"activityId": aid, "activityName": name})


def find(groups, key):
    return next(g for g in groups if g.key == key)


class GroupingTest(unittest.TestCase):
    D1, D2 = date(2025, 1, 1), date(2025, 12, 31)

    def test_simple_pair_and_untouched_run(self):
        rides = [ride("a.fit", T0, 60)]
        acts = [act(1, T0 + 120, 58), act(2, T0 - 5 * 3600, 45, "running", name="Bieg")]
        g, = sw.build_groups(rides, acts, self.D1, self.D2, set())
        self.assertEqual(g.state, sw.READY)
        self.assertEqual([a.id for a in g.delete], [1])
        self.assertTrue(g.default_checked)

    def test_warmup_and_race_merge_into_one_watch_activity(self):
        rides = [ride("w.fit", T0, 15), ride("r.fit", T0 + 17 * 60, 40)]
        acts = [act(1, T0 + 60, 58)]
        g, = sw.build_groups(rides, acts, self.D1, self.D2, set())
        self.assertEqual(len(g.rides), 2)
        self.assertEqual(g.key, "w.fit")
        self.assertTrue(any("osobne" in n for n in g.notes))
        self.assertFalse(any("scal" in n for n in g.notes))

    def test_zwift_direct_duplicate_is_deleted_too(self):
        rides = [ride("a.fit", T0, 60)]
        acts = [act(1, T0, 60), act(2, T0 + 30, 60, "virtual_ride", "ZWIFT", "Zwift - Watopia", 3825981698)]
        g, = sw.build_groups(rides, acts, self.D1, self.D2, set())
        self.assertEqual(sorted(a.id for a in g.delete), [1, 2])

    def test_non_cycling_overlap_is_conflict(self):
        rides = [ride("a.fit", T0, 60)]
        acts = [act(1, T0, 60, "strength_training", name="Siła")]
        g, = sw.build_groups(rides, acts, self.D1, self.D2, set())
        self.assertEqual(g.state, sw.CONFLICT)
        self.assertFalse(g.checkable)

    def test_no_pair_is_upload_only_unchecked(self):
        g, = sw.build_groups([ride("a.fit", T0, 60)], [], self.D1, self.D2, set())
        self.assertEqual(g.state, sw.UPLOAD_ONLY)
        self.assertTrue(g.checkable)
        self.assertFalse(g.default_checked)

    def test_small_overlap_is_not_a_pair(self):
        rides = [ride("a.fit", T0, 60)]
        acts = [act(1, T0 + 57 * 60, 60)]      # wspólne 3 minuty
        g, = sw.build_groups(rides, acts, self.D1, self.D2, set())
        self.assertEqual(g.state, sw.UPLOAD_ONLY)

    def test_ours_done_and_delete_only(self):
        rides = [ride("a.fit", T0, 60), ride("b.fit", T0 + 86400, 60)]
        acts = [act(10, T0, 60, device=1234567890),                    # nasza (podpis = serial)
                act(11, T0 + 86400, 60), act(12, T0 + 86400, 60, device=None)]
        gs = sw.build_groups(rides, acts, self.D1, self.D2, our_ids={12}, serial=1234567890)
        self.assertEqual(find(gs, "a.fit").state, sw.DONE)
        b = find(gs, "b.fit")
        self.assertEqual(b.state, sw.DELETE_ONLY)
        self.assertEqual([a.id for a in b.delete], [11])

    def test_just_deleted_activity_still_listed_by_garmin_counts_as_gone(self):
        rides = [ride("a.fit", T0, 60)]
        acts = [act(1, T0, 60), act(99, T0, 60, device=None)]    # 1 usunięta, 99 nasza nowa
        g, = sw.build_groups(rides, acts, self.D1, self.D2, our_ids={99}, gone={1})
        self.assertEqual(g.state, sw.DONE)
        g, = sw.build_groups(rides, acts, self.D1, self.D2, our_ids={99})
        self.assertEqual(g.state, sw.DELETE_ONLY)

    def test_much_longer_watch_recording_is_unchecked(self):
        for minutes, checked in ((60, True), (75, True), (95, False), (180, False)):
            g, = sw.build_groups([ride("a.fit", T0, 60)], [act(1, T0, minutes)], self.D1, self.D2, set())
            self.assertEqual((g.state, g.default_checked), (sw.READY, checked), minutes)
            self.assertEqual(any("dłużej" in n for n in g.notes), minutes > 70)

    def test_recording_past_midnight_takes_both_rides(self):
        midnight = datetime(2026, 11, 2).timestamp()
        rides = [ride("a.fit", midnight - 40 * 60, 30), ride("b.fit", midnight + 5 * 60, 50),
                 ride("c.fit", midnight + 10 * 3600, 60)]
        acts = [act(1, midnight - 45 * 60, 105), act(2, midnight + 10 * 3600, 60)]
        for d1, d2 in ((date(2026, 10, 1), date(2026, 11, 1)), (date(2026, 11, 2), date(2026, 11, 2))):
            groups = sw.build_groups(rides, acts, d1, d2, set())
            g = find(groups, "a.fit")
            self.assertEqual([sw.ride_key(e) for e in g.rides], ["a.fit", "b.fit"])
            self.assertEqual([a.id for a in g.delete], [1])
            self.assertEqual(len(groups), 1 if d2.day == 1 else 2)      # jazda „c” tylko, gdy jest w okresie

    def test_serial_of_own_watch(self):
        rides = [ride("a.fit", T0, 60)]
        g, = sw.build_groups(rides, [act(1, T0 - 40, 62, device=555)], self.D1, self.D2, set(), serial=555)
        self.assertEqual((g.state, [a.id for a in g.delete]), (sw.READY, [1]))         # nagranie z tego zegarka
        g, = sw.build_groups(rides, [act(1, T0, 60, device=555)], self.D1, self.D2, set(), serial=555)
        self.assertEqual(g.state, sw.DONE)                                             # wysłana z pliku
        g, = sw.build_groups(rides, [act(1, T0 - 40, 62, device=555)], self.D1, self.D2, {1}, serial=555)
        self.assertEqual(g.state, sw.DONE)                                             # znana z historii
        merged = [ride("a.fit", T0, 20), ride("b.fit", T0 + 1800, 60)]
        g, = sw.build_groups(merged, [act(1, T0, 90, device=555)], self.D1, self.D2, set(), serial=555)
        self.assertEqual(g.state, sw.DONE)                                             # scalona z dwóch plików

    def test_missing_hr_is_warned_and_unchecked(self):
        g, = sw.build_groups([ride("a.fit", T0, 60, hr=None)], [act(1, T0, 60, hr=130)],
                             self.D1, self.D2, set())
        self.assertEqual(g.state, sw.READY)
        self.assertFalse(g.default_checked)

    def test_same_file_in_two_folders_counts_once_and_range(self):
        rides = [ride("a.fit", T0, 60, folder="old"), ride("a.fit", T0, 60, folder="new"),
                 ride("old.fit", datetime(2024, 6, 1, 18).timestamp(), 60)]
        gs = sw.build_groups(rides, [act(1, T0, 60)], self.D1, self.D2, set())
        self.assertEqual([g.key for g in gs], ["a.fit"])

    def test_title_always_from_zwift(self):
        g, = sw.build_groups([ride("a.fit", T0, 60)], [act(1, T0, 60, name="Wyścig ligowy")],
                             self.D1, self.D2, set())
        self.assertEqual(sw.titles_for(g, lambda e: "Zwift - Watopia"), {"a.fit": "Zwift - Watopia"})
        for default in ("Kolarstwo w pomieszczeniu", "Jazda na rowerze treningowym", "Zwift - Watopia"):
            g.delete[0].name = default
            self.assertEqual(sw.titles_for(g, lambda e: "Zwift - Feed"), {"a.fit": "Zwift - Feed"})

    def test_titles_each_ride_own_feed_name_even_if_watch_renamed(self):
        rides = [ride("w.fit", T0, 15), ride("r.fit", T0 + 17 * 60, 40)]
        g, = sw.build_groups(rides, [act(1, T0, 60, name="Wyścig ligowy")], self.D1, self.D2, set())
        self.assertEqual(sw.titles_for(g, lambda e: "feed " + e.path.stem), {"w.fit": "feed w", "r.fit": "feed r"})

    def test_partly_uploaded_session_uploads_only_the_rest(self):
        rides = [ride("w.fit", T0, 15), ride("r.fit", T0 + 17 * 60, 40)]
        acts = [act(1, T0, 60), act(99, T0, 15, device=None)]     # 99 = już wysłana rozgrzewka
        g, = sw.build_groups(rides, acts, self.D1, self.D2, our_ids={99})
        self.assertEqual(g.state, sw.READY)
        self.assertEqual(g.covered, {"w.fit": 99})
        self.assertEqual([a.id for a in g.delete], [1])


class JournalTest(unittest.TestCase):
    def test_update_merges_lists_and_persists(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            j = sw.Journal(tmp / "j.json")
            j.update("a.fit", deleted=[1])
            j.update("a.fit", deleted=[1, 2], new_id=99)
            j2 = sw.Journal(tmp / "j.json")
            self.assertEqual(j2.get("a.fit")["deleted"], [1, 2])
            self.assertEqual(j2.our_ids(), {99})
        finally:
            shutil.rmtree(tmp)


def _zip_with(data: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("123_ACTIVITY.fit", data)
    return buf.getvalue()


def _sample_fit() -> Path | None:
    env = os.environ.get("ZWIFT_FIT")
    if env and Path(env).exists():
        return Path(env)
    for d in (Path(os.environ.get("LOCALAPPDATA", "")) / "Zwift" / "Activities",
              HERE.parent.parent / "Zwift_Cadence_in_Control.fit"):
        if d.is_file():
            return d
        if d.is_dir():
            for p in sorted(d.glob("*.fit"), reverse=True):
                if p.name.lower() != "inprogressactivity.fit" and p.stat().st_size > 50_000:
                    return p
    return None


SAMPLE = _sample_fit()


class FakeGarmin:
    """Atrapa Garmina. `ids` — kolejne ID zwracane przez send (None = Garmin nie podał ID)."""

    def __init__(self, backup_ok=True, ids=(555, 556, 557), find_id=None, gone=()):
        self.calls = []
        self.backup_ok, self.ids, self.find_id, self.gone = backup_ok, list(ids), find_id, set(gone)
        self.fit = SAMPLE.read_bytes()

    def download_original(self, aid):
        self.calls.append(("backup", aid))
        return _zip_with(self.fit) if self.backup_ok else b"<html>error</html>"

    def send(self, path, mode):
        self.calls.append(("send", Path(path).name, mode))
        aid = self.ids.pop(0) if self.ids else None
        return f"https://connect.garmin.com/modern/activity/{aid}" if aid else "wysłano"

    def find_new(self, start, exclude):
        self.calls.append(("find", tuple(sorted(exclude))))
        return self.find_id

    def rename(self, aid, title):
        self.calls.append(("rename", aid, title))

    def delete(self, aid):
        self.calls.append(("delete", aid))
        if aid in self.gone:
            raise ActivityNotFound("brak")


@unittest.skipUnless(SAMPLE, "brak pliku FIT ze Zwifta do testu wymiany")
class ReplaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.data = SAMPLE.read_bytes()
        self.s = read_summary(self.data)
        self.group = self.make_group(["2025-03-10-18-00-00.fit"])
        self.journal = sw.Journal(self.tmp / "journal.json")
        self.cfg = sw.RunConfig(self.tmp / "out", self.tmp / "bak", 4267, 1234567890)
        self.logs = []

    def make_group(self, names):
        rides = []
        for n in names:
            p = self.tmp / n
            p.write_bytes(self.data)
            rides.append(Entry(p, len(self.data), self.s.start, self.s))
        watch = act(1, self.s.start, 60 * len(names))
        return sw.Group(rides, [watch], delete=[watch])

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_group(self, gw, group=None):
        g = group or self.group
        titles = {sw.ride_key(e): f"Zwift - {e.path.stem}" for e in g.rides}
        return sw.replace_group(g, gw, self.journal, self.cfg, titles, self.logs.append)

    def test_order_backup_send_rename_delete(self):
        gw = FakeGarmin()
        self.assertEqual(self.run_group(gw), [555])
        self.assertEqual([c[0] for c in gw.calls], ["backup", "send", "rename", "delete"])
        backups = list((self.tmp / "bak").glob("*.zip"))
        self.assertEqual(len(backups), 1)
        self.assertTrue(sw.valid_backup(backups[0].read_bytes()))
        self.assertTrue(list((self.tmp / "bak").glob("*.json")))
        out = self.tmp / "out" / "2025-03-10-18-00-00_garmin.fit"
        self.assertEqual(read_summary(out.read_bytes()).manufacturer, 1)    # podpis Garmina
        rec = self.journal.get(self.group.key)
        self.assertEqual((rec["state"], rec["deleted"]), ("done", [1]))
        self.assertEqual(rec["new_ids"], {"2025-03-10-18-00-00.fit": 555})
        self.assertEqual(self.journal.our_ids(), {555})

    def test_several_files_go_separately_then_one_delete(self):
        g = self.make_group(["w.fit", "r.fit"])
        gw = FakeGarmin()
        self.assertEqual(self.run_group(gw, g), [555, 556])
        self.assertEqual([c[0] for c in gw.calls], ["backup", "send", "rename", "send", "rename", "delete"])
        self.assertEqual([c[2] for c in gw.calls if c[0] == "rename"], ["Zwift - w", "Zwift - r"])
        day = f"{datetime.fromtimestamp(self.s.start):%Y-%m-%d-%H-%M-%S}"      # nazwy bez daty dostają datę jazdy
        self.assertEqual(sorted(p.name for p in (self.tmp / "out").iterdir()),
                         [f"r_{day}_garmin.fit", f"w_{day}_garmin.fit"])

    def test_second_file_unconfirmed_keeps_watch_activity_and_resumes(self):
        g = self.make_group(["w.fit", "r.fit"])
        gw = FakeGarmin(ids=(555, None), find_id=None)
        with self.assertRaises(GarminError):
            self.run_group(gw, g)
        self.assertNotIn("delete", [c[0] for c in gw.calls])
        self.assertEqual(gw.calls[-1], ("find", (1, 555)))     # stara i już wysłana wykluczone
        gw2 = FakeGarmin(ids=(600,))
        self.assertEqual(self.run_group(gw2, g), [555, 600])
        self.assertEqual([c[0] for c in gw2.calls], ["send", "rename", "delete"])   # kopia już jest

    def test_bad_backup_stops_before_anything_changes(self):
        gw = FakeGarmin(backup_ok=False)
        with self.assertRaises(GarminError):
            self.run_group(gw)
        self.assertEqual([c[0] for c in gw.calls], ["backup"])

    def test_unconfirmed_upload_does_not_delete(self):
        gw = FakeGarmin(ids=(), find_id=None)
        with self.assertRaises(GarminError):
            self.run_group(gw)
        self.assertNotIn("delete", [c[0] for c in gw.calls])
        self.assertEqual(gw.calls[-1], ("find", (1,)))          # stara aktywność wykluczona z wyszukiwania

    def test_resume_after_upload_only_deletes(self):
        self.journal.update(self.group.key, new_ids={"2025-03-10-18-00-00.fit": 777})
        gw = FakeGarmin()
        self.assertEqual(self.run_group(gw), [777])
        self.assertEqual([c[0] for c in gw.calls], ["backup", "delete"])

    def test_already_deleted_activity_is_fine(self):
        gw = FakeGarmin(gone={1})
        self.run_group(gw)
        self.assertEqual(self.journal.get(self.group.key)["deleted"], [1])

    def test_backup_from_interrupted_run_can_be_undone(self):
        """Aplikacja zamknięta tuż po zapisaniu kopii, a przed wpisem w dzienniku."""
        gw = FakeGarmin()
        with mock.patch.object(self.journal, "update", side_effect=OSError("przerwane")):
            self.assertRaises(OSError, self.run_group, gw)
        for p in (self.tmp / "bak").glob("*.json"):
            p.unlink()
        self.run_group(gw)
        self.assertEqual([c[0] for c in gw.calls].count("backup"), 1)      # poprawnej kopii nie pobiera drugi raz
        backup, = self.journal.get(self.group.key)["backups"]
        self.assertTrue(Path(backup).exists() and Path(backup).with_suffix(".json").exists())

    def test_existing_valid_backup_is_not_downloaded_again(self):
        gw = FakeGarmin()
        self.cfg.backup_dir.mkdir(parents=True)
        sw.backup_path(self.cfg.backup_dir, self.group.delete[0]).write_bytes(_zip_with(gw.fit))
        self.run_group(gw)
        self.assertNotIn("backup", [c[0] for c in gw.calls])


if __name__ == "__main__":
    unittest.main()