"""Nazwa i opisy tras dla scalonego treningu na Stravie. Strava to atrapa; testy niczego nie wysyłają."""

import json
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

import app as A  # noqa: E402
import strava_api as sa  # noqa: E402
import strava_merge as sm  # noqa: E402
from fit_merge import file_created  # noqa: E402
from garmin_upload import ACTIVITY_URL  # noqa: E402
from library import Entry  # noqa: E402
from merge_send import strava_shift  # noqa: E402
from test_errors import START, FakeApp, TempCase, fit  # noqa: E402

RIDES = [(START, START + 1461.0), (START + 1508.0, START + 2714.0), (START + 2793.0, START + 3924.0)]
MERGED = (START, START + 3924.0)


class FakeStrava:
    logged_in = can_write = True

    def __init__(self):
        self.acts, self.calls = {}, []
        self.tok = {"client_id": "1", "client_secret": "s"}

    def add(self, aid: str, span, name="Zwift - Zone 2", text=None):
        self.acts[aid] = {"start": span[0], "elapsed": span[1] - span[0], "name": name, "description": text}

    def has_saved_tokens(self):
        return True

    def activities(self, after, before):
        return [sa.StravaAct(i, a["name"], "VirtualRide", a["start"], a["elapsed"]) for i, a in self.acts.items()
                if after <= a["start"] <= before]

    def activity(self, aid):
        return self.acts[aid]

    def update(self, aid, changes):
        self.calls.append((aid, changes))
        self.acts[aid].update(changes)


def strava(merged: bool = False) -> FakeStrava:
    s = FakeStrava()
    for i, (span, text) in enumerate(zip(RIDES, ("🗺️ Two Village Loop", "🗺️ Outer Scotland", None))):
        s.add(f"r{i}", span, text=text)
    s.add("bieg", (START - 9000, START - 6000), "Bieg", "mój opis")
    if merged:
        s.add("m", (START, START + 3926), "Wyścig wirtualny w porze lunchu")
    return s


class LogicTest(unittest.TestCase):
    def test_texts_are_read_in_order_and_written_with_name(self):
        for early in (False, True):                # scalony już jest na Stravie albo dopiero się pojawi
            s = strava(early)
            p = sm.prepare(s, RIDES, MERGED, "Zone 2 x3", now=5.0)
            self.assertEqual((p.text, p.singles, p.added), ("🗺️ Two Village Loop\n🗺️ Outer Scotland", ["r0", "r1", "r2"], 5.0))
            self.assertEqual(s.calls, [])
            if not early:
                self.assertEqual(sm.apply(s, p), (sm.WAIT, ""))
                s.add("m", MERGED, "Domyślna")
            self.assertEqual(sm.apply(s, p), (sm.DONE, "m"))
            self.assertEqual(s.calls, [("m", {"name": "Zone 2 x3", "description": p.text})])

    def test_texts_survive_deleting_singles(self):
        s = strava()
        p = sm.prepare(s, RIDES, MERGED, "Razem")
        s.acts.clear()
        s.add("m", MERGED, "Domyślna")
        self.assertEqual(sm.apply(s, p)[0], sm.DONE)
        self.assertIn("Outer Scotland", s.acts["m"]["description"])

    def test_edited_workout_is_left_alone(self):
        s = strava(True)
        s.acts["m"]["description"] = "Wpisane ręcznie"
        self.assertEqual(sm.apply(s, sm.prepare(s, RIDES, MERGED, "Razem")), (sm.HAS_TEXT, "m"))
        self.assertEqual(s.calls, [])

    def test_short_last_ride_does_not_mix_up_single_and_merged(self):
        """Po wyścigu tylko 80 s rozjazdu: pojedyncza i scalona prawie się nie różnią długością."""
        rides, merged = [(START, START + 3600.0), (START + 3610.0, START + 3690.0)], (START, START + 3690.0)
        s = FakeStrava()
        s.add("wyscig", rides[0], text="🗺️ Trasa")
        s.add("rozjazd", rides[1])
        p = sm.prepare(s, rides, merged, "Razem")
        self.assertEqual(sm.apply(s, p)[0], sm.WAIT)        # samej pojedynczej nie wolno wziąć za scaloną
        s.add("m", merged, "Domyślna")
        self.assertEqual(sm.apply(s, p), (sm.DONE, "m"))
        self.assertEqual(sm.prepare(s, rides, merged, "Razem").singles, ["wyscig", "rozjazd"])

    def test_same_route_is_listed_once_and_nothing_to_change(self):
        s = strava(True)
        for i in range(3):
            s.acts[f"r{i}"]["description"] = "🗺️ Neon Flats"
        self.assertEqual(sm.prepare(s, RIDES, MERGED, "x").text, "🗺️ Neon Flats")
        for i in range(3):
            s.acts[f"r{i}"]["description"] = ""
        self.assertEqual(sm.apply(s, sm.prepare(s, RIDES, MERGED, s.acts["m"]["name"]))[0], sm.DONE)
        self.assertEqual(s.calls, [])

    def test_store_survives_restart_and_damage(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x" / "strava_merged.json"
            store = sm.PendingStore(path)
            store.add(sm.Pending(1.0, 2.0, "a", "🗺️ x", ["1"], 3.0))
            store.add(sm.Pending(1.0, 2.0, "b", "y", [], 4.0))         # ten sam trening scalony ponownie
            self.assertEqual([p.name for p in sm.PendingStore(path).items], ["b"])
            again = sm.PendingStore(path)
            again.remove(again.items[0])
            self.assertEqual(sm.PendingStore(path).items, [])
            for bad in ("{", '[{"nieznane": 1}]', "5"):
                path.write_text(bad, encoding="utf-8")
                self.assertEqual(sm.PendingStore(path).items, [])


class ClientTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.c = sa.StravaClient(Path(d.name) / "t.json")

    def test_write_permission_only_on_request(self):
        self.assertNotIn("write", sa.authorize_url("1", "http://x", "s"))
        self.assertIn("activity%3Awrite", sa.authorize_url("1", "http://x", "s", write=True))
        self.assertFalse(self.c.can_write)
        self.c.token_path.write_text(json.dumps({"scope": "read,activity:read_all"}), encoding="utf-8")
        self.assertFalse(self.c.can_write)
        self.c.token_path.write_text(json.dumps({"scope": "read,activity:write,activity:read_all"}), encoding="utf-8")
        self.assertTrue(self.c.can_write)                 # jeszcze przed wczytaniem tokenu do pamięci
        self.c.tok = {"scope": "read"}
        self.assertFalse(self.c.can_write)

    def test_update_request(self):
        self.c.tok = {"access_token": "A", "expires_at": 9e9}
        r = SimpleNamespace(ok=True, status_code=200, headers={}, json=lambda: {})
        with mock.patch.object(self.c.session, "put", return_value=r) as put:
            self.c.update("7", {"description": "🗺️ x"})
        self.assertEqual(put.call_args.args, (sa.API + "/activities/7",))
        self.assertEqual(put.call_args.kwargs["data"], {"description": "🗺️ x"})


class AppTest(TempCase):
    def setUp(self):
        super().setUp()
        self.s = strava()
        f = self.f = FakeApp(self.dir, mock.Mock(logged_in=True))
        f.strava, f._strava_timer = self.s, mock.Mock()
        f.strava_cancel, f._strava_waiting = threading.Event(), False
        f._strava_todo = sm.PendingStore(self.dir / "todo.json")
        f.told = []
        f.call_main = lambda fn: f.told.append(1)
        self.rides = []
        for i, (a, b) in enumerate(RIDES):
            p = self.acts / f"r{i}.fit"
            p.write_bytes(fit(int(b - a), start=int(a), created=int(a), serial=1))
            self.rides.append(Entry(p, 1, 0.0, A.read_summary(p.read_bytes())))

    def merge(self, send=True, texts=True):
        from merge_send import MergedSent
        with mock.patch.object(A, "send_merged", return_value=MergedSent(5)) as sent:
            self.f._merge_worker(self.rides, "Razem", send, texts=texts)
        return sent

    def notes(self) -> list[str]:
        return [m[1] for m in self.f.sent_to_window() if m[0] == "notify"]

    def test_from_merge_to_strava(self):
        self.merge()
        self.assertEqual((len(self.f._strava_todo.items), self.f.told), (1, []), self.f.logs)
        self.assertIn(("strava_todo",), self.f.sent_to_window())
        self.f._strava_worker()                                   # jeszcze jej tam nie ma
        self.assertEqual((len(self.f._strava_todo.items), self.s.calls), (1, []))
        self.s.add("m", MERGED, "Domyślna")
        self.f._strava_worker()
        self.assertEqual(self.s.calls, [("m", {"name": "Razem", "description": "🗺️ Two Village Loop\n🗺️ Outer Scotland"})])
        self.assertEqual((self.f._strava_todo.items, len(self.notes())), ([], 1))

    def test_refused_permission_does_not_stop_merging(self):
        self.s.can_write = False
        self.s.login_in_browser = mock.Mock(side_effect=sa.StravaError("odmowa"))
        self.assertEqual(self.merge().call_count, 1)
        self.assertTrue(self.s.login_in_browser.call_args.kwargs["write"])
        self.assertEqual(self.f.history.get(self.rides[0])["info"], ACTIVITY_URL.format(5))
        self.assertEqual((self.f._strava_todo.items, self.f.told), ([], [1]))

    def test_without_texts_no_permission_asked(self):
        self.s.can_write = False
        self.s.login_in_browser = mock.Mock()
        self.merge(texts=False)
        self.s.login_in_browser.assert_not_called()
        self.assertEqual(self.f._strava_todo.items, [])

    def test_every_merge_has_its_own_file_date(self):
        """Strava rozpoznaje duplikat po samej dacie utworzenia: inna niż w pierwszej jeździe i niż przy poprzednim scaleniu
        (tamten trening mógł zostać usunięty), także w pliku tylko zapisanym."""
        shifts = []
        with mock.patch.object(A, "merge_fit", wraps=A.merge_fit) as merge:
            for i in range(31):
                self.merge(send=i % 2 == 0, texts=False)
                shifts.append(merge.call_args.args[1])
        self.assertEqual(shifts, [*range(2, 61, 2), 2], self.f.logs[-3:])
        out, = self.f.settings.processed_dir.glob("*_scalone_garmin.fit")
        self.assertEqual(file_created(out.read_bytes()), file_created(self.rides[0].path.read_bytes()) + 2)
        out.write_bytes(b"uszkodzony")
        self.assertEqual(strava_shift(self.rides[0].path, out), 2)

    def test_unreadable_texts_are_reported(self):
        self.s.activities = mock.Mock(side_effect=sa.StravaError("sieć"))
        self.merge()
        self.assertEqual((self.f._strava_todo.items, self.f.told), ([], [1]))

    def test_network_error_waits_and_old_entry_expires(self):
        self.merge()
        self.s.activities = mock.Mock(side_effect=sa.StravaRateLimited("limit"))
        self.f._strava_worker()
        self.assertEqual((len(self.f._strava_todo.items), self.notes()), (1, []))
        self.f._strava_todo.items[0].added = time.time() - sm.GIVE_UP_S - 1
        self.f._strava_worker()
        self.assertEqual((self.f._strava_todo.items, len(self.notes())), ([], 1))
        self.assertIn("Two Village Loop", self.f.logs[-1])        # opisy nie przepadają

    def test_timer(self):
        self.f._strava_schedule()
        self.f._strava_timer.at.assert_not_called()
        for age, delay in ((0, 60_000), (3600, 900_000)):
            self.f._strava_todo.items = [sm.Pending(1, 2, "a", "", [], time.time() - age)]
            self.f._strava_schedule()
            self.assertEqual(self.f._strava_timer.at.call_args.args, (delay,))

    def test_automatic_names_keep_name_of_merged_workout(self):
        """Strava nadaje scalonemu własną nazwę, zanim wpiszemy naszą — automat nie może jej skopiować do Garmina."""
        self.merge()
        self.s.add("m", MERGED, "Wyścig wirtualny w porze lunchu")
        gmt = lambda t: time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(t))   # noqa: E731
        self.f.uploader.list_activities.return_value = [
            {"activityId": i, "activityName": "Razem", "activityType": {"typeKey": "virtual_ride"}, "startTimeGMT": gmt(MERGED[0]),
             "elapsedDuration": MERGED[1] - MERGED[0], "manufacturer": "GARMIN"} for i in (5, 6)]
        self.f.rename_log, self.s.last_usage = mock.Mock(undone_ids=lambda: set()), ""
        self.f.settings.names_include_zwift = True
        day = A.datetime.fromtimestamp(START).date()
        for quiet, ids in ((True, [6]), (False, [5, 6])):
            plan, _ = self.f._plan_names(day, day, quiet=quiet, interactive=False)
            self.assertEqual([r.act.id for r in plan], ids)

    def test_single_or_already_merged(self):
        e, h = self.rides[0], self.f.history
        self.assertFalse(self.f._single_in_garmin(e))
        for status, info, single in (("sent", ACTIVITY_URL.format(1), True), ("duplicate", "", True),
                                     ("merged", ACTIVITY_URL.format(5), False), ("merged", "Ta aktywność już jest", True)):
            h.mark(e, status, info)
            self.assertEqual(self.f._single_in_garmin(e), single, (status, info))


if __name__ == "__main__":
    unittest.main()
