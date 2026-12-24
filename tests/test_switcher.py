"""Testy parowania jazd, dziennika i kolejności kroków wymiany (bez Garmina — atrapa)."""

import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from fit_merge import _parse  # noqa: E402
from fit_signature import FitError, FitSummary, read_summary  # noqa: E402
from garmin_upload import ActivityNotFound, GarminError  # noqa: E402
from library import Entry  # noqa: E402
from tests import test_watch_merge as wm  # noqa: E402
import switcher as sw  # noqa: E402
import undo  # noqa: E402

T0 = datetime(2025, 3, 10, 18, 0).timestamp()   # czas lokalny 10.03.2025 18:00


def ride(name: str, start: float, minutes: float, hr: int | None = 140, folder: str = "new", size: int = 1000):
    s = FitSummary(start=start, elapsed_s=minutes * 60, timer_s=minutes * 60, distance_m=minutes * 500,
                   avg_power=200, avg_hr=hr, manufacturer=260)
    return Entry(Path(f"C:/{folder}/{name}"), size, start, s)


def act(aid: int, start: float, minutes: float, type_key="indoor_cycling", manufacturer="GARMIN",
        name="Kolarstwo w pomieszczeniu", device=3400000001, hr=135):
    return sw.GarminAct(aid, name, type_key, start, start + minutes * 60, device, manufacturer, hr,
                        {"activityId": aid, "activityName": name, "activityType": {"typeKey": type_key},
                         "startTimeGMT": datetime.fromtimestamp(start, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")})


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


class WatchPlanTest(unittest.TestCase):
    """Tryb „dołącz dane z zegarka”: co wysłać i co usunąć."""
    D1, D2 = date(2025, 1, 1), date(2025, 12, 31)
    WATCH = 3400000001

    def plan(self, rides, acts, our_ids=(), watch=True, **kw):
        g, = sw.build_groups(rides, acts, self.D1, self.D2, set(our_ids), serial=1234567890, watch=watch, **kw)
        return g

    def sent(self, aid, start, minutes, device=1234567890, name="Zwift - Watopia"):
        return act(aid, start, minutes, "virtual_ride", name=name, device=device)

    def test_both_rides_take_data_from_one_recording(self):
        g = self.plan([ride("w.fit", T0, 15), ride("r.fit", T0 + 17 * 60, 40)], [act(1, T0 + 60, 58)])
        self.assertEqual((g.state, {k: a.id for k, a in g.watch.items()}), (sw.READY, {"w.fit": 1, "r.fit": 1}))
        self.assertEqual(([a.id for a in g.delete], g.resend), ([1], {}))
        self.assertTrue(g.default_checked)
        self.assertEqual(self.plan(g.rides, [act(1, T0 + 60, 58)], watch=False).watch, {})

    def test_ride_sent_by_background_upload_is_sent_again_with_watch_data(self):
        rides, acts = [ride("a.fit", T0, 60)], [act(1, T0 + 30, 61), self.sent(99, T0, 60, name="Wyścig ligowy")]
        g = self.plan(rides, acts, {99})
        self.assertEqual((g.state, g.default_checked), (sw.READY, True))
        self.assertEqual(sorted(a.id for a in g.delete), [1, 99])
        self.assertEqual([sw.ride_key(e) for e in g.to_send({})], ["a.fit"])
        self.assertEqual(g.to_send({"a.fit": 200}), [])                               # połączona już wysłana
        self.assertEqual(sw.titles_for(g, lambda e: "Zwift - Feed"), {"a.fit": "Wyścig ligowy"})
        sw.classify(g, False)                                                         # wyłączenie wraca do zwykłej podmiany
        self.assertEqual((g.state, [a.id for a in g.delete], g.to_send({}), g.resend), (sw.DELETE_ONLY, [1], [], {}))
        self.assertEqual(sw.titles_for(g, lambda e: "Zwift - Feed"), {"a.fit": "Zwift - Feed"})

    def test_joined_ride_is_done(self):
        rides = [ride("a.fit", T0, 60)]
        for merged, ours in (({7}, set()), (set(), set())):                           # z dziennika i wgrana ręcznie
            g = self.plan(rides, [self.sent(7, T0, 60, device=self.WATCH)], ours, merged=merged)
            self.assertEqual((g.state, g.delete, g.merged), (sw.DONE, [], {7}))
            self.assertEqual(self.plan(rides, [self.sent(7, T0, 60, device=self.WATCH)], ours, merged=merged,
                                       watch=False).state, sw.DONE)
        for watch in (True, False):                                                   # start z pierwszym punktem jazdy
            g = self.plan(rides, [self.sent(7, T0 + 8, 59.7, device=self.WATCH)], {555}, watch=watch)
            self.assertEqual((g.state, g.delete), (sw.DONE, []))

    def test_joined_ride_missing_from_journal_is_recognised_by_its_serial(self):
        """Wysyłka bez wpisu w dzienniku, a nagranie z zegarka jest jeszcze w Garminie: nie wysyłamy jazdy drugi raz."""
        self.assertEqual([sw.joined_serial(n) for n in (1234567890, 0xFFFFFFFE)], [1234567891, 0xFFFFFFFD])
        rides, joined = [ride("a.fit", T0, 60)], self.sent(7, T0, 60, device=1234567891)
        for watch in (True, False):
            g = self.plan(rides, [act(1, T0 + 30, 61), joined], watch=watch)
            self.assertEqual((g.state, [a.id for a in g.delete], g.to_send({})), (sw.DELETE_ONLY, [1], []))

    def test_joined_ride_with_leftovers(self):
        """Przerwane po wysłaniu połączonej: zostało nagranie i wersja bez danych z zegarka."""
        rides = [ride("a.fit", T0, 60)]
        acts = [act(1, T0 + 30, 61), self.sent(99, T0, 60), self.sent(200, T0, 60, device=self.WATCH)]
        for watch in (True, False):
            g = self.plan(rides, acts, {99, 200}, merged={200}, watch=watch)
            self.assertEqual((g.state, sorted(a.id for a in g.delete), g.to_send({})), (sw.DELETE_ONLY, [1, 99], []))

    def test_upload_from_another_tool_is_not_taken_for_joined(self):
        g = self.plan([ride("a.fit", T0, 60)], [act(1, T0 + 30, 61), self.sent(5, T0, 60, device=555)])
        self.assertEqual((g.state, sorted(a.id for a in g.delete), g.watch["a.fit"].id), (sw.READY, [1, 5], 1))

    def test_no_recording_means_plain_replacement(self):
        g = self.plan([ride("a.fit", T0, 60)], [act(2, T0, 60, "virtual_ride", "ZWIFT", "Zwift - Watopia", 38)])
        self.assertEqual((g.state, g.watch, [a.id for a in g.delete]), (sw.READY, {}, [2]))

    def test_single_merged_upload_is_not_split(self):
        rides = [ride("w.fit", T0, 15), ride("r.fit", T0 + 17 * 60, 40)]
        acts = [act(1, T0 + 30, 58), self.sent(99, T0, 57)]
        g = self.plan(rides, acts, {99})
        self.assertEqual((g.state, g.watch, [a.id for a in g.delete], g.default_checked), (sw.DELETE_ONLY, {}, [1], False))
        self.assertTrue(self.plan(rides, acts, {99}, watch=False).default_checked)

    def test_missing_hr_is_no_problem_when_watch_has_it(self):
        g = self.plan([ride("a.fit", T0, 60, hr=None)], [act(1, T0, 60, hr=130)])
        self.assertTrue(g.default_checked)

    def saved(self, start, minutes, covers=("a.fit",), aid=1, record="a.fit"):
        return sw.SavedRecording(aid, "Kolarstwo", "indoor_cycling", start, start + minutes * 60, manufacturer="GARMIN",
                                 backup=Path("1.zip"), record=record, covers=frozenset(covers))

    def test_replaced_ride_can_take_data_from_backup(self):
        rides, acts, saved = [ride("a.fit", T0, 60)], [self.sent(99, T0, 60, name="Wyścig")], [self.saved(T0 + 30, 61)]
        g = self.plan(rides, acts, {99}, saved=saved)
        self.assertEqual((g.state, g.checkable, g.default_checked), (sw.ADD_WATCH, True, False))
        self.assertEqual(([a.id for a in g.delete], g.watch["a.fit"].id, g.resend["a.fit"].id), ([99], 1, 99))
        self.assertEqual(sw.titles_for(g, lambda e: "Zwift - Feed"), {"a.fit": "Wyścig"})
        self.assertEqual(len(g.notes), 1)                                             # pół minuty bez nagrania to nie uwaga
        late = self.plan(rides, acts, {99}, saved=[self.saved(T0 + 600, 50)])
        self.assertIn("10 min", late.notes[0])
        sw.classify(g, False)
        self.assertEqual((g.state, g.checkable, g.delete, g.watch), (sw.DONE, False, [], {}))

    def test_backup_is_used_only_where_it_belongs(self):
        rides, acts = [ride("a.fit", T0, 60)], [self.sent(99, T0, 60)]
        joined = [self.sent(7, T0, 60, device=self.WATCH)]
        for saved in (self.saved(T0, 60, covers=("b.fit",)), self.saved(T0 + 7200, 60)):  # inna jazda, inna pora
            self.assertEqual(self.plan(rides, acts, {99}, saved=[saved]).state, sw.DONE)
        self.assertEqual(self.plan(rides, joined, saved=[self.saved(T0, 60)], merged={7}).state, sw.DONE)
        g = self.plan(rides, [], saved=[self.saved(T0, 60)])                          # jazdy nie ma już w Garminie
        self.assertEqual((g.state, g.watch, g.default_checked), (sw.UPLOAD_ONLY, {}, False))
        g = self.plan(rides, [act(3, T0, 60), *acts], {99}, saved=[self.saved(T0, 60)])   # nagranie jest w Garminie
        self.assertEqual((g.state, g.watch["a.fit"].id, g.record), (sw.READY, 3, "a.fit"))
        g = self.plan(rides, [act(4, T0, 60, "strength_training"), *acts], {99}, saved=[self.saved(T0, 60)])
        self.assertEqual((g.state, g.watch), (sw.CONFLICT, {}))

    def test_undone_ride_can_be_selected_again(self):
        rides, acts = [ride("a.fit", T0, 60)], [act(1, T0, 60)]
        for watch in (True, False):
            g = self.plan(rides, acts, undone={"a.fit"}, watch=watch)
            self.assertEqual((g.state, g.checkable, g.default_checked), (sw.UNDONE, True, False))
            self.assertEqual(([a.id for a in g.delete], list(g.watch)), ([1], ["a.fit"] if watch else []))
        self.assertFalse(self.plan(rides, [], undone={"a.fit"}).checkable)

    def test_replaced_stay(self):
        rides, acts = [ride("a.fit", T0, 60)], [act(1, T0, 60)]
        g = self.plan(rides, acts)
        g.state, g.replaced = sw.DONE, True
        sw.classify(g, False)
        self.assertEqual(g.state, sw.DONE)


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

    def __init__(self, backup_ok=True, ids=(555, 556, 557), find_id=None, gone=(), fit=None):
        self.calls = []
        self.backup_ok, self.ids, self.find_id, self.gone = backup_ok, list(ids), find_id, set(gone)
        self.fit = fit or SAMPLE.read_bytes()
        self.missing = set()

    def exists(self, aid):
        return aid not in self.missing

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


class WatchReplaceTest(unittest.TestCase):
    """Podmiana z danymi z zegarka na sztucznych plikach (jeden zegarek, dwie jazdy)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.journal = sw.Journal(self.tmp / "journal.json")
        self.cfg = sw.RunConfig(self.tmp / "out", self.tmp / "bak", 4267, 1234567890)
        self.logs = []

    def group(self, spans=((0, 300), (400, 600)), sent=(), recording=(-20, 1100)):
        rides = []
        for i, (at, n) in enumerate(spans):
            p = self.tmp / f"{'ab'[i]}.fit"
            p.write_bytes(wm.ride(at, n))
            rides.append(Entry(p, p.stat().st_size, wm.START + at, read_summary(p.read_bytes())))
        acts = [act(1, wm.START + recording[0], recording[1] / 60)]
        acts += [act(90 + i, wm.START + spans[i][0], spans[i][1] / 60, "virtual_ride", device=1234567890, name=f"Z {i}")
                 for i in sent]
        day = datetime.fromtimestamp(wm.START).date()
        g, = sw.build_groups(rides, acts, day, day, {90, 91}, serial=1234567890, watch=True)
        return g

    def run_group(self, g, gw):
        return sw.replace_group(g, gw, self.journal, self.cfg, sw.titles_for(g, lambda e: e.path.stem), self.logs.append)

    def outputs(self):
        return [_parse(p.read_bytes())[0] for p in sorted((self.tmp / "out").iterdir())]

    def test_two_joined_activities_replace_one_recording(self):
        gw = FakeGarmin(fit=wm.watch(-20, 1100))
        self.assertEqual(self.run_group(self.group(), gw), [555, 556])
        self.assertEqual([c[0] for c in gw.calls], ["backup", "send", "rename", "send", "rename", "delete"])
        self.assertEqual(self.journal.merged_ids(), {555, 556})
        for msgs, n in zip(self.outputs(), (301, 601)):
            recs = [m for m in msgs if m.d.global_num == 20]
            self.assertEqual((len(recs), recs[0].get(137) is not None, recs[0].get(0) is not None), (n, True, True))
            self.assertEqual([next(m for m in msgs if m.d.global_num == 0).get(n) for n in (1, 2, 3)], [1, 4267, 1234567891])

    def test_joined_file_has_no_trace_of_the_watch(self):
        """Podpis wybranego urządzenia, a data utworzenia z pliku jazdy: po niej Strava poznaje duplikat jazdy ze Zwifta."""
        self.run_group(self.group(), FakeGarmin(fit=wm.with_devices(wm.watch(-20, 1100))))
        for p, msgs in zip(sorted((self.tmp / "out").iterdir()), self.outputs()):
            self.assertNotIn(wm.SERIAL.to_bytes(4, "little"), p.read_bytes())
            self.assertEqual([[m.get(n) for n in (0, 2, 3, 4, 5)] for m in msgs if m.d.global_num == 23],
                             [[0, 1, 1234567891, 4267, None], [1, 1, None, None, None], [2, 123, 55, 3, 100]])
            self.assertEqual([m.get(0) for m in msgs if m.d.global_num == 49], [None])
        self.assertFalse([x for x in self.logs if "uwaga" in x and "creator" in x])
        created = [next(m for m in msgs if m.d.global_num == 0).get(4) for msgs in self.outputs()]
        self.assertEqual(created, [wm.T0 - 63, wm.T0 + 400 - 63])

    def test_ftp_reaches_joined_file(self):
        self.cfg.ftp = lambda e: 400
        self.run_group(self.group(), FakeGarmin(fit=wm.watch(-20, 1100)))
        for msgs in self.outputs():
            session, = (m for m in msgs if m.d.global_num == 18)
            self.assertEqual((session.get(36), session.get(45)), (500, 400))

    def test_earlier_uploads_are_replaced_and_backed_up(self):
        g, gw = self.group(sent=(0, 1)), FakeGarmin(fit=wm.watch(-20, 1100))
        self.assertEqual(self.run_group(g, gw), [555, 556])
        self.assertEqual(sorted(c[1] for c in gw.calls if c[0] == "backup"), [1, 90, 91])
        self.assertEqual(sorted(c[1] for c in gw.calls if c[0] == "delete"), [1, 90, 91])
        self.assertEqual([c[2] for c in gw.calls if c[0] == "rename"], ["Z 0", "Z 1"])
        self.assertEqual(len(self.journal.get(g.key)["backups"]), 3)                  # do cofnięcia podmiany

    def test_joined_by_hand_leaves_only_deleting(self):
        """Dziennik zna wersję bez danych z zegarka, a połączoną wgrano ręcznie obok niej."""
        g = self.group(((0, 600),), sent=(0,), recording=(-20, 640))
        self.journal.update(g.key, new_ids={"a.fit": 90}, state="done")
        joined = act(200, wm.START, 10, "virtual_ride", device=3400000001)
        day = datetime.fromtimestamp(wm.START).date()
        g, = sw.build_groups(g.rides, [*g.acts, joined], day, day, {90}, serial=1234567890, watch=True)
        gw = FakeGarmin(fit=wm.watch(-20, 640))
        self.assertEqual(self.run_group(g, gw), [200])
        self.assertEqual(sorted(c for c in gw.calls if c[0] != "backup"), [("delete", 1), ("delete", 90)])
        self.assertEqual(self.journal.merged_ids(), {200})                            # nie wraca jako „do uzupełnienia”

    def test_joining_can_be_undone(self):
        self.run_group(self.group(sent=(0, 1)), FakeGarmin(fit=wm.watch(-20, 1100)))
        change, = undo.switch_changes(self.journal.data)
        self.assertTrue(change.can_undo)
        gw = FakeGarmin(fit=wm.watch(-20, 1100), ids=(701, 702, 703))
        self.assertEqual(undo.undo_switch(change, gw, self.journal, self.tmp / "undo", self.logs.append), [701, 702, 703])
        self.assertEqual([c for c in gw.calls if c[0] == "delete"], [("delete", 555), ("delete", 556)])
        self.assertEqual(self.journal.undone_keys(), {"a.fit"})

    def test_interrupted_joining_resumes(self):
        g, gw = self.group(sent=(0, 1)), FakeGarmin(fit=wm.watch(-20, 1100), ids=(555, None))
        with self.assertRaises(GarminError):
            self.run_group(g, gw)
        self.assertNotIn("delete", [c[0] for c in gw.calls])
        gw = FakeGarmin(fit=wm.watch(-20, 1100), ids=(600,))
        self.assertEqual(self.run_group(g, gw), [555, 600])
        self.assertEqual(sorted(c[1] for c in gw.calls if c[0] == "delete"), [1, 90, 91])
        self.assertEqual([c[0] for c in gw.calls].count("send"), 1)

    # ------------------------------------------------ jazdy podmienione wcześniej bez danych z zegarka
    DAY = datetime.fromtimestamp(wm.START).date()

    def replaced_earlier(self):
        """Zwykła podmiana dwóch jazd; zwraca pliki jazd i ich aktywności (555, 556)."""
        g = self.group()
        sw.classify(g, False)
        self.assertEqual(self.run_group(g, FakeGarmin(fit=wm.watch(-20, 1100))), [555, 556])
        acts = [act(555 + i, sw.ride_span(e)[0], e.summary.elapsed_s / 60, "virtual_ride", device=1234567890, name=f"Z {i}")
                for i, e in enumerate(g.rides)]
        return g.rides, acts

    def analyze(self, rides, acts, watch=True):
        saved = undo.saved_recordings(self.journal.data, [], self.DAY, self.DAY)
        return sw.build_groups(rides, acts, self.DAY, self.DAY, self.journal.our_ids(), serial=1234567890,
                               gone=self.journal.deleted_ids(), undone=self.journal.undone_keys(),
                               merged=self.journal.merged_ids(), watch=watch, saved=saved)

    def test_replaced_rides_get_watch_data_one_by_one(self):
        rides, acts = self.replaced_earlier()
        shutil.rmtree(self.tmp / "out")
        self.cfg.watch_effect = True                                                  # nagranie dwóch jazd: i tak liczy Garmin
        a, b = self.analyze(rides, acts)
        self.assertEqual([(g.key, g.record, g.state) for g in (a, b)],
                         [("a.fit", "a.fit", sw.ADD_WATCH), ("b.fit", "a.fit", sw.ADD_WATCH)])
        gw = FakeGarmin(fit=wm.ride(400, 600), ids=(700,))
        self.assertEqual(self.run_group(b, gw), [700])
        self.assertEqual([c for c in gw.calls if c[0] != "backup"],
                         [("send", self.sent_name(b), "import"), ("rename", 700, "Z 1"), ("delete", 556)])
        out, = self.outputs()
        self.assertEqual(next(m for m in out if m.d.global_num == 0).get(3), 1234567891)
        self.assertEqual(next(m for m in out if m.d.global_num == 18).get(24), 0)
        rec = self.journal.get("a.fit")
        self.assertEqual((rec["new_ids"], rec["merged"], rec["state"]), ({"a.fit": 555, "b.fit": 700}, [700], "done"))
        self.assertEqual([k for k in self.journal.data], ["a.fit"])
        new = act(700, acts[1].start, 10, "virtual_ride", device=1234567891)
        self.assertEqual([g.state for g in self.analyze(rides, [acts[0], new])], [sw.ADD_WATCH, sw.DONE])

        # cofnięcie przywraca samo nagranie z zegarka, bez wersji jazdy, którą zastąpiła połączona
        change, = undo.switch_changes(self.journal.data)
        self.assertEqual(([b.old_id for b in change.backups], change.new_ids), ([1], {"a.fit": 555, "b.fit": 700}))

    def sent_name(self, g):
        return f"{g.rides[0].out_stem}_zegarek_garmin.fit"

    def test_interrupted_supplement_is_finished_in_the_same_record(self):
        rides, acts = self.replaced_earlier()
        b = self.analyze(rides, acts)[1]
        gw = FakeGarmin(fit=wm.ride(400, 600), ids=(700,))
        with mock.patch.object(gw, "delete", side_effect=GarminError("limit")), self.assertRaises(GarminError):
            self.run_group(b, gw)
        new = act(700, acts[1].start, 10, "virtual_ride", device=1234567891)
        for watch in (True, False):
            g = self.analyze(rides, [*acts, new], watch)[1]
            self.assertEqual((g.state, [a.id for a in g.delete], g.record), (sw.DELETE_ONLY, [556], "a.fit"))
        gw = FakeGarmin()
        self.assertEqual(self.run_group(g, gw), [700])
        self.assertEqual(gw.calls, [("delete", 556)])
        self.assertEqual([k for k in self.journal.data], ["a.fit"])
        self.assertEqual(len(undo.switch_changes(self.journal.data)[0].backups), 1)

    def test_nothing_changes_when_backup_cannot_be_joined(self):
        rides, acts = self.replaced_earlier()
        g = self.analyze(rides, acts)[0]
        g.rides[0].path.write_bytes(wm.ride(0, 300, session=False))
        gw = FakeGarmin()
        with self.assertRaises(FitError):
            self.run_group(g, gw)
        self.assertEqual([c[0] for c in gw.calls], ["backup"])
        self.assertEqual(self.journal.get("a.fit")["new_ids"], {"a.fit": 555, "b.fit": 556})

    def test_unreadable_or_distant_backup_is_not_offered(self):
        rides, acts = self.replaced_earlier()
        far = date(2020, 1, 1)
        self.assertEqual(undo.saved_recordings(self.journal.data, [], far, far), [])
        for p in (self.tmp / "bak").glob("*.zip"):
            p.write_bytes(b"uszkodzona")
        self.assertEqual([g.state for g in self.analyze(rides, acts)], [sw.DONE, sw.DONE])

    def test_undone_ride_replaced_again_can_be_undone_again(self):
        rides, _ = self.replaced_earlier()
        change, = undo.switch_changes(self.journal.data)
        undo.undo_switch(change, FakeGarmin(ids=(801,)), self.journal, self.tmp / "undo", self.logs.append)
        g, = self.analyze(rides, [act(801, wm.START - 20, 1100 / 60)])
        self.assertEqual((g.state, g.checkable, len(g.watch)), (sw.UNDONE, True, 2))
        self.assertEqual(self.run_group(g, FakeGarmin(fit=wm.watch(-20, 1100), ids=(901, 902))), [901, 902])
        change, = undo.switch_changes(self.journal.data)
        self.assertEqual(([b.old_id for b in change.backups], sorted(change.new_ids.values())), ([801], [901, 902]))
        gw = FakeGarmin(ids=(950,))
        self.assertEqual(undo.undo_switch(change, gw, self.journal, self.tmp / "undo", self.logs.append), [950])
        self.assertEqual([c for c in gw.calls if c[0] == "delete"], [("delete", 901), ("delete", 902)])
        self.assertTrue({1, 555, 556, 801} <= self.journal.deleted_ids())

    def test_nothing_changes_when_joining_fails(self):
        g = self.group()
        g.rides[1].path.write_bytes(wm.ride(400, 600, session=False))                 # druga jazda uszkodzona
        gw = FakeGarmin(fit=wm.watch(-20, 1100))
        with self.assertRaises(FitError):
            self.run_group(g, gw)
        self.assertEqual([c[0] for c in gw.calls], ["backup"])

    def test_effect_from_watch_only_for_a_recording_of_one_ride(self):
        self.cfg.watch_effect = True
        self.run_group(self.group(), FakeGarmin(fit=wm.watch(-20, 1100)))
        effects = [next(m for m in x if m.d.global_num == 18).get(24) for x in self.outputs()]
        self.assertEqual(effects, [0, 0])
        shutil.rmtree(self.tmp / "out")
        shutil.rmtree(self.tmp / "bak")
        self.journal = sw.Journal(self.tmp / "journal2.json")
        self.run_group(self.group(((0, 600),), recording=(-20, 640)), FakeGarmin(fit=wm.watch(-20, 640)))
        self.assertEqual([next(m for m in x if m.d.global_num == 18).get(24) for x in self.outputs()], [39])

    def test_activity_removed_by_hand_is_not_trusted(self):
        """Dziennik zna nową aktywność, której już nie ma: nagranie z zegarka nie może zniknąć bez wysłania jazdy."""
        g = self.group(((0, 600),), recording=(-20, 640))
        self.journal.update(g.key, new_ids={"a.fit": 777}, state="done")
        gw = FakeGarmin(fit=wm.watch(-20, 640))
        gw.missing = {777}
        self.assertEqual(self.run_group(g, gw), [555])
        self.assertEqual([c[0] for c in gw.calls], ["backup", "send", "rename", "delete"])


if __name__ == "__main__":
    unittest.main()