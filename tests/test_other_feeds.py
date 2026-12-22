"""Konto MyWhoosh (bez sieci — odpowiedzi udawane)."""

import base64
import json
import shutil
import sys
import tempfile
import time
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import settings as cfg  # noqa: E402
import zwift_feed  # noqa: E402
from app import App  # noqa: E402
from feed_common import (FeedActivity, FeedBadCredentials, FeedError, FeedNeedsLogin, FeedNoFile,  # noqa: E402
                         FeedOffline, fit_bytes)
from fit_signature import FitSummary  # noqa: E402
import mywhoosh_login  # noqa: E402
from mywhoosh_api import MyWhooshClient, token_expiry  # noqa: E402
import switcher  # noqa: E402
from library import Entry  # noqa: E402

FIT = bytes([14, 0x10, 0, 0, 0, 0, 0, 0]) + b".FIT" + b"\0\0" + b"x" * 20
GPX = b'\xef\xbb\xbf<?xml version="1.0"?><gpx version="1.1"></gpx>'


def reply(status=200, data=None, text="", cookies=None, **headers):
    r = requests.Response()
    r.status_code = status
    r._content = (json.dumps(data) if data is not None else text).encode("utf-8")
    r.headers.update({k.replace("_", "-"): v for k, v in headers.items()})
    for k, v in (cookies or {}).items():
        r.cookies.set(k, v)
    return r


def jwt(exp) -> str:
    return "h." + base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=") + ".s"


class ClientCase(unittest.TestCase):
    def client(self, cls, *replies, tok=None):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        c = cls(Path(d.name) / "tokens.json")
        if tok:
            c.tok = tok
            c._save()
        c._session = mock.Mock(cookies=requests.cookies.RequestsCookieJar())
        c._session.request.side_effect = list(replies)
        return c

    @staticmethod
    def sent(c, i=-1):
        call = c._session.request.call_args_list[i]
        return call.args[1], call.kwargs


class FitBytesTest(unittest.TestCase):
    def test_formats(self):
        import gzip
        self.assertEqual(fit_bytes(FIT, "X"), FIT)
        self.assertEqual(fit_bytes(gzip.compress(FIT), "X"), FIT)
        with self.assertRaisesRegex(FeedNoFile, "GPX"):
            fit_bytes(GPX, "MyWhoosh")
        with self.assertRaises(FeedError) as e:
            fit_bytes(b"<html>" * 10, "X")
        self.assertNotIsInstance(e.exception, FeedNoFile)


class MyWhooshTest(ClientCase):
    def test_login_saves_token_not_password(self):
        c = self.client(MyWhooshClient, reply(data={"Success": True, "AccessToken": jwt(time.time() + 9999),
                                                    "WhooshId": 7}))
        c.login_with_password("a@b.c", "sekret")
        self.assertTrue(c.logged_in)
        self.assertNotIn("sekret", c.token_path.read_text(encoding="utf-8"))
        self.assertEqual(c.tok["whoosh_id"], "7")

    def test_device_confirmation_keeps_the_same_device(self):
        no = {"Success": False, "LoginType": 6, "Message": "Device trust required"}
        yes = {"Success": True, "AccessToken": "t", "WhooshId": 7}
        c = self.client(MyWhooshClient, reply(data=no), reply(data=yes), reply(data=yes))
        with self.assertRaisesRegex(FeedError, "Device trust required") as e:
            c.login_with_password("a", "b")
        self.assertNotIsInstance(e.exception, FeedBadCredentials)
        c.login_with_password("a", "b")
        c.logout()
        c.login_with_password("a", "b")
        self.assertEqual(len({x.kwargs["json"]["DeviceId"] for x in c._session.request.call_args_list}), 1)

    def test_account_in_use_elsewhere_is_not_a_device_confirmation(self):
        c = self.client(MyWhooshClient, reply(data={"Success": False,
                                                    "Message": "You are already logged in from another device."}))
        with self.assertRaisesRegex(FeedError, "Zamknij MyWhoosh") as e:
            c.login_with_password("a", "b")
        self.assertNotIsInstance(e.exception, FeedBadCredentials)

    def test_bad_password_and_expired_token(self):
        c = self.client(MyWhooshClient, reply(data={"Success": False, "Message": "Email address or password"}))
        with self.assertRaisesRegex(FeedBadCredentials, "Email address or password"):
            c.login_with_password("a", "b")
        self.assertFalse(c.has_saved_tokens())
        c = self.client(MyWhooshClient, tok={"token": jwt(1000), "whoosh_id": "7"})
        with self.assertRaises(FeedNeedsLogin):
            c.login_with_tokens()
        self.assertIsNone(token_expiry("nieprzezroczysty"))

    def test_pages_until_old_or_repeated(self):
        tok = {"token": "t", "whoosh_id": "7"}
        p1 = {"data": {"results": [{"id": "a", "name": "Jazda A", "date": 2_000_000, "activityFileId": "fa"},
                                   {"id": "b", "date": "1900000"}]}}
        p2 = {"data": [{"_id": "c", "title": "C", "startTime": "1970-01-10T00:00:00Z"}]}
        c = self.client(MyWhooshClient, reply(data=p1), reply(data=p2), tok=tok)
        acts = c.activities(oldest=1_000_000)
        self.assertEqual([(a.id, a.name, a.fit_url) for a in acts],
                         [("a", "Jazda A", "fa"), ("b", "MyWhoosh", ""), ("c", "C", "")])
        self.assertEqual(self.sent(c)[1]["json"]["page"], 2)
        c = self.client(MyWhooshClient, reply(data=p1), reply(data=p1), tok=tok)   # serwer pomija numer strony
        self.assertEqual(len(c.activities(oldest=0)), 2)
        with self.assertRaises(FeedError):
            self.client(MyWhooshClient, reply(data={"data": [{"inne": 1}]}), tok=tok).activities(0)

    def test_whole_history_ends_at_last_page(self):
        tok = {"token": "t"}
        row = lambda i: {"id": str(i), "date": 2_000_000 - i, "activityFileId": f"f{i}"}  # noqa: E731
        one = {"error": False, "data": {"results": [row(1), row(2)], "totalPages": 1, "currentPage": 1}}
        c = self.client(MyWhooshClient, reply(data=one), tok=tok)
        self.assertEqual(len(c.activities(oldest=0)), 2)              # nie pyta o stronę, której nie ma
        no_total = {"data": {"results": [row(1), row(2)]}}
        for end in (reply(data={"error": False, "data": None}), reply(data={"error": True, "data": None}), reply(404)):
            c = self.client(MyWhooshClient, reply(data=no_total), end, tok=tok)
            self.assertEqual(len(c.activities(oldest=0)), 2)
        for bad, exc in ((reply(401), FeedNeedsLogin), (reply(500), FeedOffline)):
            with self.assertRaises(exc):
                self.client(MyWhooshClient, reply(data=no_total), bad, tok=tok).activities(0)

    def test_download(self):
        tok = {"token": "t", "whoosh_id": "7"}
        c = self.client(MyWhooshClient, reply(data={"error": False, "data": "https://s3/x"}), tok=tok)
        file = reply()
        file._content = FIT
        with mock.patch.object(requests, "get", return_value=file) as get:
            self.assertEqual(c.download_fit(FeedActivity("a", "A", 0, fit_url="fa")), FIT)
        self.assertEqual(self.sent(c)[1]["json"], {"key": "7", "fileId": "fa"})
        self.assertNotIn("Authorization", get.call_args.kwargs["headers"])      # token nie idzie na serwer plików
        with self.assertRaises(FeedNoFile):
            c.download_fit(FeedActivity("a", "A", 0))
        with self.assertRaises(FeedNeedsLogin):
            self.client(MyWhooshClient, reply(401), tok=tok).activities(0)


class MyWhooshWebLoginTest(ClientCase):
    def test_reads_token_only_from_mywhoosh_page(self):
        raw = lambda **k: json.dumps({"origin": mywhoosh_login.ORIGIN, "token": "t", "user": None} | k)  # noqa: E731
        self.assertEqual(mywhoosh_login.page_login(raw(user='{"email": "a@b.c"}')), {"token": "t", "email": "a@b.c"})
        self.assertEqual(mywhoosh_login.page_login(raw(user="[]"))["email"], "")
        for bad in (raw(token=None), raw(token="undefined"), raw(origin="https://evil.test"), None, "", "[]"):
            self.assertIsNone(mywhoosh_login.page_login(bad), bad)

    def test_saved_web_token_lists_and_downloads(self):
        c = self.client(MyWhooshClient, reply(data={"error": False, "data": "https://s3/x"}))
        c.save_web_login("t", "a@b.c")
        c.tok = {}
        c.login_with_tokens()
        file = reply()
        file._content = FIT
        with mock.patch.object(requests, "get", return_value=file):
            self.assertEqual(c.download_fit(FeedActivity("a", "A", 0, fit_url="fa")), FIT)
        self.assertEqual(self.sent(c)[1]["json"], {"fileId": "fa"})

    def test_exit_codes(self):
        for code, expect in ((0, mywhoosh_login.OK), (3, mywhoosh_login.CANCELLED), (4, mywhoosh_login.UNAVAILABLE),
                             (1, mywhoosh_login.UNAVAILABLE)):
            with mock.patch.object(mywhoosh_login.subprocess, "run", return_value=SimpleNamespace(returncode=code)):
                self.assertEqual(mywhoosh_login.open_login(), expect)

    def app(self):
        c = self.client(MyWhooshClient)
        c.save_web_login("t", "a@b.c")
        app = SimpleNamespace(feeds={"mywhoosh": c}, settings=mock.Mock(mywhoosh_on=False, mywhoosh_email=""),
                              log=mock.Mock(), q=mock.Mock(), _refresh_worker=mock.Mock(),
                              call_main=mock.Mock(return_value=None))
        app._feed_logged_in = lambda *a: App._feed_logged_in(app, *a)
        return app

    def test_app_uses_page_then_falls_back_to_dialog(self):
        for code, on, dialogs in ((mywhoosh_login.OK, True, 0), (mywhoosh_login.CANCELLED, False, 0),
                                  (mywhoosh_login.UNAVAILABLE, False, 1)):
            app = self.app()
            with mock.patch.object(mywhoosh_login, "open_login", return_value=code):
                App._login_feed(app, "mywhoosh")
            self.assertEqual((app.settings.mywhoosh_on, app.call_main.call_count), (on, dialogs))
            self.assertEqual(app._refresh_worker.called, on)
        self.assertEqual(app.settings.mywhoosh_email, "")


class BotProtectionTest(ClientCase):
    def test_stops_at_once(self):
        c = self.client(MyWhooshClient, reply(403, text="<title>Just a moment...</title>",
                                              content_type="text/html; charset=UTF-8"), tok={"token": "t"})
        with self.assertRaisesRegex(FeedOffline, "Dodaj plik"):
            c.activities(0)
        self.assertEqual(c._session.request.call_count, 1)


class SyncTest(unittest.TestCase):
    def test_times_from_file_prefix_and_missing_file(self):
        now = 1_800_000_000.0
        calls = []

        class Fake:
            file_prefix, times_from_file, page_size = "mywhoosh-", True, 20

            def activities(self, oldest, max_pages=40):
                return [FeedActivity("1", "Jazda", now - 9000), FeedActivity("2", "GPX", now - 8000)]

            def download_fit(self, act):
                calls.append(act.id)
                if act.id == "2":
                    raise FeedNoFile("tylko GPX")
                return FIT
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(zwift_feed, "read_summary",
                                  return_value=FitSummary(start=now - 10000, elapsed_s=3600)):
            res = zwift_feed.sync_feed(Fake(), Path(d), now=now)
            name = time.strftime("mywhoosh-%Y-%m-%d-%H-%M-%S.fit", time.localtime(now - 10000))
            self.assertEqual((res.downloaded, len(res.failed)), ([name], 1))
            self.assertAlmostEqual((Path(d) / name).stat().st_mtime, now - 6400, delta=1)
            zwift_feed.sync_feed(Fake(), Path(d), now=now + 3600)
            self.assertEqual(calls, ["1", "2"])                 # o brakujący plik nie pytamy co chwilę
            zwift_feed.sync_feed(Fake(), Path(d), now=now + 90000)
            self.assertEqual(calls, ["1", "2", "2"])


class SettingsTest(unittest.TestCase):
    def test_enabled_accounts_add_folders(self):
        s = cfg.Settings(fit_source="feed", feed_dir="z", mywhoosh_dir="m")
        self.assertEqual(s.source_dirs(), [Path("z")])
        s.mywhoosh_on = True
        self.assertEqual(s.source_dirs(), [Path("z"), Path("m")])
        self.assertEqual(s.zwift_dirs(), [Path("z")])           # same foldery Zwifta

    def test_removed_source_in_old_config_is_ignored(self):
        """Ustawienia z wersji, która obserwowała jeszcze folder Rouvy: wczytują się, a zapis gubi te pola."""
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cfg, "CONFIG_PATH", Path(d) / "config.json"):
            cfg.CONFIG_PATH.write_text(json.dumps({
                "fit_source": "feed", "feed_dir": "z", "feed_days": 7, "use_activities_dir": True,
                "rouvy_on": True, "rouvy_since": 100.0, "rouvy_dir": "r", "show_rouvy": False}), encoding="utf-8")
            s = cfg.Settings.load()
            self.assertEqual((s.feed_days, s.source_dirs()), (7, [Path("z")]))
            s.save()
            self.assertNotIn("rouvy", cfg.CONFIG_PATH.read_text(encoding="utf-8"))


class AppRulesTest(unittest.TestCase):
    def test_auto_skips_rides_from_before_login(self):
        app = SimpleNamespace(feeds={"mywhoosh": MyWhooshClient(Path("x"))},
                              settings=cfg.Settings(mywhoosh_since=100.0))
        entry = lambda name, mtime: SimpleNamespace(path=Path(name), mtime=mtime)  # noqa: E731
        self.assertFalse(App._auto_allowed(app, entry("mywhoosh-1.fit", 50)))
        self.assertTrue(App._auto_allowed(app, entry("mywhoosh-1.fit", 150)))
        self.assertTrue(App._auto_allowed(app, entry("2026-01-01-10-00-00.fit", 50)))
        self.assertTrue(App._is_other(app, entry("mywhoosh-1.fit", 0)))
        self.assertFalse(App._is_other(app, entry("2026-01-01-10-00-00.fit", 0)))


class SourceFilterTest(unittest.TestCase):
    def setUp(self):
        s = cfg.Settings(use_activities_dir=True, activities_dir="z", use_old_activities_dir=False)
        self.app = app = SimpleNamespace(
            feeds={"mywhoosh": MyWhooshClient(Path("x"))}, settings=s, added=set(), _in_range=lambda e: True,
            var_source={k: mock.Mock(get=mock.Mock(return_value=True)) for k in ("zwift", "mywhoosh")})
        app._source_of = lambda e: App._source_of(app, e)

    @staticmethod
    def entry(name, manufacturer=None):
        return Entry(Path(name), 1, 0.0, FitSummary(manufacturer=manufacturer) if manufacturer else None)

    def test_source(self):
        for name, maker, expect in (("z/2026-01-01.fit", 260, "zwift"), ("z/uszkodzony.fit", None, "zwift"),
                                    ("m/mywhoosh-1.fit", 1, "mywhoosh"), ("d/pobrany.fit", 331, "mywhoosh"),
                                    ("d/edge.fit", 1, None)):
            self.assertEqual(App._source_of(self.app, self.entry(name, maker)), expect, name)

    def test_unticked_source_is_hidden_except_added_files(self):
        listed = lambda e: App._listed(self.app, e)  # noqa: E731
        ride, other = self.entry("m/mywhoosh-1.fit", 331), self.entry("d/edge.fit", 1)
        self.assertTrue(listed(ride))
        self.app.var_source["mywhoosh"].get.return_value = False
        self.assertFalse(listed(ride))
        self.assertTrue(listed(self.entry("z/a.fit", 260)))
        self.assertTrue(listed(other))                  # pliku spoza tych źródeł filtr nie dotyczy
        self.app.added.add(ride.key)
        self.assertTrue(listed(ride))


class ListPeriodTest(unittest.TestCase):
    TODAY = date(2026, 12, 22)

    def setUp(self):
        fake = mock.Mock(wraps=date)
        fake.today.side_effect = lambda: self.TODAY
        patcher = mock.patch("app.date", fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def app(self, settings):
        """Lista tuż po uruchomieniu z danymi ustawieniami."""
        a = SimpleNamespace(settings=settings, default_range=App.default_range, _fill_tree=mock.Mock())
        a.list_range, a._range_today = App.saved_range(a), self.TODAY
        a.var_from, a.var_to = (mock.Mock(get=mock.Mock(return_value=d.isoformat())) for d in a.list_range)
        return a

    def choose(self, a, d1, d2):
        a.var_from.get.return_value, a.var_to.get.return_value = d1, d2
        with mock.patch.object(cfg.Settings, "save") as save:
            self.assertTrue(App._apply_range(a))
        return save

    def test_default_until_set(self):
        a = self.app(cfg.Settings())
        self.assertEqual(a.list_range, (date(2026, 11, 22), self.TODAY))
        self.choose(a, "2026-11-22", "2026-12-22").assert_not_called()     # samo „Odśwież” niczego nie utrwala
        self.TODAY = date(2026, 12, 23)
        App._roll_range(a)
        self.assertEqual(a.list_range, (date(2026, 11, 23), date(2026, 12, 23)))

    def test_period_ending_today_reaches_the_current_day(self):
        s = cfg.Settings()
        a = self.app(s)
        self.choose(a, "2024-11-22", "2026-12-22").assert_called_once()
        self.TODAY = date(2027, 1, 5)
        expect = (date(2024, 11, 22), self.TODAY)
        self.assertEqual(self.app(s).list_range, expect)      # po ponownym uruchomieniu
        App._roll_range(a)
        self.assertEqual(a.list_range, expect)                # aplikacja działająca przez noc

    def test_closed_period_stays(self):
        s = cfg.Settings()
        self.choose(self.app(s), "2026-04-01", "2026-05-31")
        self.TODAY = date(2027, 1, 5)
        self.assertEqual(self.app(s).list_range, (date(2026, 4, 1), date(2026, 5, 31)))

    def test_damaged_dates_give_default(self):
        for d1, d2 in (("abc", ""), ("2026-12-01", "2026-11-01"), ("2030-01-01", "")):
            self.assertEqual(self.app(cfg.Settings(list_from=d1, list_to=d2)).list_range,
                             (date(2026, 11, 22), self.TODAY))


class SwitchSourcesTest(unittest.TestCase):
    """Okno podmiany: jazdy z MyWhoosh obok Zwifta."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for d in "zm":
            (self.tmp / d).mkdir()
        z, m = (str(self.tmp / d) for d in "zm")
        s = cfg.Settings(use_activities_dir=True, activities_dir=z, use_old_activities_dir=False,
                         mywhoosh_on=True, mywhoosh_dir=m)
        self.app = app = SimpleNamespace(settings=s, feeds={"mywhoosh": MyWhooshClient(Path("x"))},
                                         names=SimpleNamespace(get=lambda e: "Jazda"))
        app._source_of = lambda e: App._source_of(app, e)

    def entry(self, name, start=0.0, minutes=60, manufacturer=None):
        return Entry(self.tmp / name, 1, start, FitSummary(manufacturer=manufacturer, start=start,
                                                           elapsed_s=minutes * 60, avg_hr=140))

    def test_folders(self):
        with mock.patch.object(cfg, "zwift_activity_dirs", return_value=[]):
            self.assertEqual(App.switch_folders(self.app), [self.tmp / d for d in "zm"])
            self.app.settings.mywhoosh_on = False
            self.assertEqual(App.switch_folders(self.app), [self.tmp / "z"])

    def test_foreign_files_never_replace_anything(self):
        for name, expect in (("z/2026-01-01.fit", True), ("m/mywhoosh-1.fit", True), ("m/zegarek.fit", False)):
            self.assertIs(App._switchable(self.app, self.entry(name)), expect, name)

    def test_name_shows_platform(self):
        for name, maker, expect in (("z/a.fit", 260, "Jazda"), ("m/mywhoosh-1.fit", 331, "MyWhoosh: Jazda")):
            self.assertEqual(App.switch_name(self.app, self.entry(name, manufacturer=maker)), expect)
        self.app.names.get = lambda e: "MyWhoosh – jazda"
        self.assertEqual(App.switch_name(self.app, self.entry("m/mywhoosh-1.fit", manufacturer=331)),
                         "MyWhoosh – jazda")

    def test_watch_activity_pairs_with_mywhoosh(self):
        t0 = datetime(2026, 5, 18, 17, 0).timestamp()
        rides = [self.entry("m/mywhoosh-1.fit", t0), self.entry("m/mywhoosh-2.fit", t0 + 86400)]
        acts = [switcher.GarminAct(i, "Kolarstwo", "indoor_cycling", t0 + i * 86400 - 120, t0 + i * 86400 + 3700,
                                   5, "GARMIN", 140) for i in (0, 1)]
        gs = switcher.build_groups(rides, acts, date(2026, 5, 1), date(2026, 5, 31), set())
        self.assertEqual([(g.key, g.state, [a.id for a in g.delete]) for g in gs],
                         [("mywhoosh-1.fit", switcher.READY, [0]), ("mywhoosh-2.fit", switcher.READY, [1])])


if __name__ == "__main__":
    unittest.main()
