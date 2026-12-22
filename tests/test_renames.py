"""Testy nazw ze Stravy (API, bez sieci): odpowiedzi Stravy, logowanie OAuth, dopasowanie i plan zmian."""

import json
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import strava_api as sa  # noqa: E402
from fit_signature import FitSummary  # noqa: E402
from library import Entry  # noqa: E402
from renames import (GarminAct, RenameLog, full_rides, our_rides_from_history,  # noqa: E402
                     rename_plan)

T0 = datetime(2026, 12, 10, 17, 0, tzinfo=timezone.utc).timestamp()


def iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sact(aid, ts, name, elapsed=3600, typ="Ride"):
    return {"id": aid, "name": name, "sport_type": typ, "type": typ, "start_date": iso(ts),
            "start_date_local": "ignored", "elapsed_time": elapsed}


def gact(aid, ts, minutes, type_key="road_biking", name="Kolarstwo", manufacturer="GARMIN"):
    return GarminAct(aid, name, type_key, ts, ts + minutes * 60, None, manufacturer)


def ride(fname, ts, minutes):
    s = FitSummary(start=ts, elapsed_s=minutes * 60, timer_s=minutes * 60)
    return Entry(Path("C:/Zwift/Activities") / fname, 1000, ts, s)


class StravaParseTest(unittest.TestCase):
    def test_from_api_uses_utc_start(self):
        a = sa.StravaAct.from_api(sact(5, T0, " Popołudniowa jazda ", 1800, "VirtualRide"))
        self.assertEqual((a.id, a.name, a.type, a.start, a.elapsed_s),
                         ("5", "Popołudniowa jazda", "VirtualRide", T0, 1800))
        self.assertIsNone(sa.StravaAct.from_api({"id": 1, "name": "x"}))

    def test_authorize_url(self):
        u = sa.authorize_url("123", "http://127.0.0.1:5000/", "st")
        self.assertIn("client_id=123", u)
        self.assertIn("scope=read%2Cactivity%3Aread_all", u)
        self.assertIn("redirect_uri=http%3A%2F%2F127.0.0.1%3A5000%2F", u)


class FakeResp:
    def __init__(self, status=200, data=None, headers=None):
        self.status_code, self._data, self.headers = status, data, headers or {}
        self.ok = 200 <= status < 300
        self.text = json.dumps(data) if data is not None else ""

    def json(self):
        return self._data


class StravaClientTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.c = sa.StravaClient(self.tmp / "strava_tokens.json")

    def test_browser_login_via_local_redirect(self):
        """Przeglądarka „klika Autoryzuj”: wywołuje redirect_uri z kodem — klient wymienia go na token."""
        def fake_browser(url):
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(url).query)
            back = f"{q['redirect_uri'][0]}?state={q['state'][0]}&code=KOD&scope=read,activity:read_all"
            threading.Thread(target=lambda: urllib.request.urlopen(back, timeout=5).read(), daemon=True).start()

        token = {"access_token": "A", "refresh_token": "R", "expires_at": 9e9,
                 "athlete": {"id": 7, "firstname": "Jan", "lastname": "K", "city": "x"}}
        with mock.patch.object(self.c.session, "post", return_value=FakeResp(200, token)) as post:
            self.c.login_in_browser("123", "s" * 40, open_url=fake_browser, timeout_s=10)
        self.assertEqual(post.call_args.kwargs["data"]["code"], "KOD")
        self.assertEqual(post.call_args.kwargs["data"]["grant_type"], "authorization_code")
        saved = json.loads((self.tmp / "strava_tokens.json").read_text(encoding="utf-8"))
        self.assertEqual((saved["refresh_token"], saved["client_id"]), ("R", "123"))
        self.assertEqual(self.c.athlete, "Jan K")
        self.assertNotIn("city", saved["athlete"])

    def test_private_activities_permission(self):
        for scope, private in (("read,activity:read_all", True), ("read,activity:read", False), (None, False)):
            self.c.tok = {"scope": scope}
            self.assertEqual(self.c.sees_private, private)

    def test_denied_and_timeout(self):
        def deny(url):
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(url).query)
            back = f"{q['redirect_uri'][0]}?state={q['state'][0]}&error=access_denied"

            def go():
                try:
                    urllib.request.urlopen(back, timeout=5).close()
                except urllib.error.HTTPError as e:   # strona odpowiada 400
                    e.close()
            threading.Thread(target=go, daemon=True).start()

        with self.assertRaises(sa.StravaError):
            self.c.login_in_browser("123", "s" * 40, open_url=deny, timeout_s=10)
        with self.assertRaises(sa.StravaError):
            self.c.login_in_browser("123", "s" * 40, open_url=lambda u: None, timeout_s=1)

    def test_bad_client_refresh_and_paging(self):
        bad = FakeResp(400, {"message": "Bad Request",
                             "errors": [{"resource": "Application", "field": "client_id", "code": "invalid"}]})
        self.c.tok = {"client_id": "1", "client_secret": "s", "refresh_token": "R"}
        with mock.patch.object(self.c.session, "post", return_value=bad):
            with self.assertRaises(sa.StravaBadClient):
                self.c._refresh()
        # token wygasł → odświeżenie, potem dwie strony (200 + 1)
        self.c.tok = {"client_id": "1", "client_secret": "s", "refresh_token": "R", "access_token": "old",
                      "expires_at": 0}
        page1 = [sact(i, T0 + i * 60, f"A{i}") for i in range(200)]
        page2 = [sact(999, T0 - 86400, "Najstarsza")]
        new_tok = FakeResp(200, {"access_token": "new", "refresh_token": "R2", "expires_at": 9e9})
        with mock.patch.object(self.c.session, "post", return_value=new_tok), \
                mock.patch.object(self.c.session, "get",
                                  side_effect=[FakeResp(200, page1, {"X-RateLimit-Usage": "2,2"}),
                                               FakeResp(200, page2)]) as get:
            acts = self.c.activities(T0 - 2 * 86400, T0 + 86400)
        self.assertEqual(len(acts), 201)
        self.assertEqual(acts[0].name, "Najstarsza")
        self.assertEqual(get.call_args_list[1].kwargs["params"]["page"], 2)
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer new")
        self.assertEqual(self.c.tok["refresh_token"], "R2")

    def test_401_and_429(self):
        self.c.tok = {"access_token": "A", "expires_at": 9e9}
        with mock.patch.object(self.c.session, "get", return_value=FakeResp(401, {})):
            with self.assertRaises(sa.StravaNeedsLogin):
                self.c.activities(0, 1)
        with mock.patch.object(self.c.session, "get", return_value=FakeResp(429, {})):
            with self.assertRaises(sa.StravaRateLimited):
                self.c.activities(0, 1)


class MatchTest(unittest.TestCase):
    def idx(self, *items):
        return sa.StravaIndex([sa.StravaAct.from_api(i) for i in items])

    def test_same_start_wins_over_overlap(self):
        idx = self.idx(sact(1, T0 - 600, "Inna, nachodząca", 7200), sact(2, T0 + 30, "Ta sama"))
        self.assertEqual(idx.name_for(T0, T0 + 3600), "Ta sama")
        self.assertIsNone(idx.name_for(T0 + 5 * 86400, T0 + 5 * 86400 + 600))

    def test_overlap_when_start_differs(self):
        self.assertEqual(self.idx(sact(1, T0 + 300, "Przycięta", 3000)).name_for(T0, T0 + 3600), "Przycięta")


class PlanTest(unittest.TestCase):
    def setUp(self):
        self.strava = sa.StravaIndex([sa.StravaAct.from_api(a) for a in (
            sact(1, T0 - 86400, "Popołudniowa jazda"), sact(2, T0 - 2 * 86400, "Bieg nad Wisłą", typ="Run"),
            sact(3, T0, "Strava dla Zwifta"))])

    def plan(self, acts, rides=(), our=None, names=None, zwift="list"):
        names = names if names is not None else {}
        return rename_plan(acts, list(rides), lambda e: names.get(e.path.name.lower()),
                           self.strava.name_for, our or {}, zwift=zwift)

    def zwift_case(self):
        rides = [ride("z.fit", T0, 60), ride("w.fit", T0 + 7 * 86400, 60)]
        acts = [gact(5, T0, 60, "virtual_ride", name="Wyścig (z zegarka)"),     # na Stravie: „Strava dla Zwifta”
                gact(9, T0 + 7 * 86400, 60, "virtual_ride", name="stara")]    # nie ma na Stravie → nazwa z listy
        return acts, rides, {"z.fit": "Zwift - Race", "w.fit": "Zwift - Watopia"}

    def test_zwift_trainings_default_strava_then_list(self):
        acts, rides, names = self.zwift_case()
        plan, st = self.plan(acts, rides, names=names, zwift="strava")
        self.assertEqual([(r.act.id, r.new, r.source) for r in plan],
                         [(5, "Strava dla Zwifta", "Strava"), (9, "Zwift - Watopia", "Zwift")])
        self.assertEqual(st["zwift"], 2)

    def test_default_mode_is_strava(self):
        acts, rides, names = self.zwift_case()
        plan, _ = rename_plan(acts, rides, lambda e: names.get(e.path.name), self.strava.name_for, {})
        self.assertEqual(plan[0].source, "Strava")

    def test_zwift_trainings_skipped(self):
        acts, rides, names = self.zwift_case()
        plan, st = self.plan(acts + [gact(1, T0 - 86400, 60, name="Kolarstwo")], rides, names=names, zwift="skip")
        self.assertEqual([(r.act.id, r.source) for r in plan], [(1, "Strava")])
        self.assertEqual((st["zwift"], st["zwift_skipped"]), (2, 2))

    def test_others_from_strava(self):
        plan, st = self.plan([gact(1, T0 - 86400, 60, name="Kolarstwo szosowe"),
                              gact(2, T0 - 2 * 86400, 60, "running", name="Bieg"),
                              gact(3, T0 - 10 * 86400, 60, "walking", name="Spacer")])
        self.assertEqual([(r.act.id, r.new, r.source) for r in plan],
                         [(2, "Bieg nad Wisłą", "Strava"), (1, "Popołudniowa jazda", "Strava")])
        self.assertEqual((st["other"], st["no_strava"]), (3, 1))

    def test_zwift_trainings_get_zwift_names_not_strava(self):
        rides = [ride("z.fit", T0, 60), ride("y.fit", T0 + 5 * 86400, 60)]
        acts = [gact(5, T0, 60, "virtual_ride", name="Wyścig (z zegarka)"),          # pokrywa się z z.fit
                gact(6, T0 + 3 * 86400, 30, "virtual_ride", manufacturer="ZWIFT", name="Zwift - X"),  # bez pliku
                gact(7, T0 + 9 * 86400, 60, name="Zwift - Y"),                        # wysłana przez nas
                gact(8, T0 + 5 * 86400, 60, name="bez nazwy")]                      # plik bez znanej nazwy
        plan, st = self.plan(acts, rides, our={7: "y.fit"}, names={"z.fit": "Zwift - Race"})
        self.assertEqual([(r.act.id, r.new, r.source) for r in plan], [(5, "Zwift - Race", "Zwift")])
        self.assertEqual((st["zwift"], st["zwift_unknown"]), (4, 3))

    def test_unchanged_and_without_strava(self):
        plan, _ = self.plan([gact(1, T0 - 86400, 60, name="Popołudniowa jazda")])
        self.assertEqual(plan, [])
        plan, _ = rename_plan([gact(1, T0 - 86400, 60)], [], lambda e: None, None, {})
        self.assertEqual(plan, [])


class HelpersTest(unittest.TestCase):
    def test_our_rides_from_history_and_full_rides(self):
        hist = {"a.fit": {"status": "sent", "info": "https://connect.garmin.com/modern/activity/123"},
                "b.fit": {"status": "duplicate", "info": "Ta aktywność już jest"},
                "c.fit": {"status": "merged", "info": "https://connect.garmin.com/modern/activity/456/"}}
        self.assertEqual(our_rides_from_history(hist), {123: "a.fit", 456: "c.fit"})
        short = Entry(Path("s.fit"), 10, T0, FitSummary(start=T0, elapsed_s=30))
        broken = Entry(Path("x.fit"), 10, T0, None, "błąd")
        self.assertEqual([e.path.name for e in full_rides([short, broken, ride("ok.fit", T0, 60)])], ["ok.fit"])

    def test_switcher_journal_imported_once(self):
        import settings as cfg
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        src = tmp / "sw" / "journal.json"
        src.parent.mkdir()
        src.write_text('{"a.fit": {"new_ids": {"a.fit": 5}, "deleted": [1]}}', encoding="utf-8")
        with mock.patch.multiple(cfg, APP_DIR=tmp / "z2g", JOURNAL_PATH=tmp / "z2g" / "journal.json",
                                 SWITCHER_JOURNAL=src):
            self.assertTrue(cfg.import_switcher_journal())
            self.assertFalse(cfg.import_switcher_journal())      # już jest — nie nadpisuje
        import switcher as sw
        j = sw.Journal(tmp / "z2g" / "journal.json")
        self.assertEqual((j.our_ids(), j.deleted_ids()), ({5}, {1}))

    def test_rename_log_keeps_first_old_name(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        log = RenameLog(tmp / "renames.json")
        log.record(20, "Garmin", "Strava 1", "Strava")
        log.record(20, "Moja własna", "Strava 2", "Strava")      # w międzyczasie zmieniona ręcznie
        self.assertEqual((log.data["20"]["old"], log.data["20"]["new"]), ("Moja własna", "Strava 2"))
        log.record(10, "Pierwsza", "Druga", "Strava")
        log.record(10, "Druga", "Trzecia", "Strava")
        log.flush()                         # zapis partiami — na koniec zmiany nazw
        data = RenameLog(tmp / "renames.json").data
        self.assertEqual((data["10"]["old"], data["10"]["new"]), ("Pierwsza", "Trzecia"))


if __name__ == "__main__":
    unittest.main()
