"""Pobieranie plików .fit z feedu Zwifta do folderu (bez sieci — klient udawany)."""

import shutil
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from zwift_api import ZwiftActivity, ZwiftClient, ZwiftError, ZwiftOffline, fit_url, is_fit, parse_activity  # noqa: E402
from zwift_feed import INDEX_NAME, load_index, sync_feed  # noqa: E402

FIT = bytes([14, 0x10, 0, 0, 0, 0, 0, 0]) + b".FIT" + b"\0\0" + b"x" * 20
NOW = datetime(2026, 12, 20, 12, 0, 0).timestamp()


class FakeClient:
    def __init__(self, acts, fail=()):
        self.acts, self.fail, self.calls = acts, set(fail), []

    def activities(self, oldest, max_pages=40):
        self.max_pages = max_pages
        return list(self.acts)

    def download_fit(self, act):
        self.calls.append(act.id)
        if act.id in self.fail:
            raise ZwiftError("HTTP 404")
        return FIT


def act(aid, hours_ago, name="Ride", minutes=60, url="u"):
    start = NOW - hours_ago * 3600
    return ZwiftActivity(aid, name, start, None, start + minutes * 60, url and f"https://b.s3.amazonaws.com/{url}{aid}")


class ParseTest(unittest.TestCase):
    def test_fit_url_and_end(self):
        a = parse_activity({"id": 5, "name": "W", "startDate": "2026-12-18T17:00:00Z", "movingTimeInMs": 3600000,
                            "fitFileBucket": "s3-fit-prd-uswest2-zwift", "fitFileKey": "prod/1/abc"})
        self.assertEqual(a.fit_url, "https://s3-fit-prd-uswest2-zwift.s3.amazonaws.com/prod/1/abc")
        self.assertEqual(a.end - a.start, 3600)
        self.assertEqual(fit_url({}), "")

    def test_is_fit(self):
        self.assertTrue(is_fit(FIT))
        self.assertFalse(is_fit(b"<html>error</html>" * 3))


class ClientErrorsTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.c = ZwiftClient(self.dir / "zwift_tokens.json")
        self.c.tok, self.c.access, self.c.access_until = {"profile_id": "1"}, "A", time.time() + 999

    def test_ride_without_file_is_asked_for_once_a_day(self):
        now = time.time()
        acts = [ZwiftActivity("stara", "Jazda", now - 3 * 86400, end=now - 3 * 86400 + 3600),
                ZwiftActivity("nowa", "Jazda", now - 7200, end=now - 3600)]        # plik może się jeszcze pojawić
        with mock.patch.object(self.c, "activities", return_value=acts), \
                mock.patch.object(self.c, "_get", return_value={}) as get:
            for _ in range(3):
                sync_feed(self.c, self.dir / "feed", 30)
        self.assertEqual([c.args[0] for c in get.call_args_list],
                         ["/activities/stara", "/activities/nowa", "/activities/nowa", "/activities/nowa"])

    def test_no_connection_stops_the_download(self):
        now = time.time()
        acts = [ZwiftActivity(str(i), "Jazda", now - (i + 2) * 86400, end=now - (i + 1.9) * 86400) for i in range(5)]
        with mock.patch.object(self.c, "activities", return_value=acts), \
                mock.patch.object(self.c.session, "get", side_effect=requests.ConnectionError) as get:
            self.assertRaises(ZwiftOffline, sync_feed, self.c, self.dir / "feed", 30)
        self.assertEqual(get.call_count, 1)
        with mock.patch.object(self.c.session, "post", side_effect=requests.ConnectionError):
            self.assertRaises(ZwiftOffline, self.c.login_with_password, "a@b.c", "test")


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_downloads_once_with_names_and_mtime(self):
        a = act("1", 5, "Zwift - Watopia")
        c = FakeClient([a])
        res = sync_feed(c, self.dir, now=NOW)
        name = datetime.fromtimestamp(a.start).strftime("%Y-%m-%d-%H-%M-%S") + ".fit"
        self.assertEqual(res.downloaded, [name])
        self.assertEqual(res.names[name.lower()], {"name": "Zwift - Watopia", "id": "1"})
        self.assertEqual((self.dir / name).read_bytes(), FIT)
        self.assertAlmostEqual((self.dir / name).stat().st_mtime, a.end, delta=1)
        res2 = sync_feed(c, self.dir, now=NOW)
        self.assertEqual((res2.downloaded, c.calls), ([], ["1"]))
        self.assertIn(name.lower(), res2.names)

    def test_redownloads_when_activity_grew(self):
        c = FakeClient([act("1", 5, minutes=30)])
        sync_feed(c, self.dir, now=NOW)
        c.acts = [act("1", 5, minutes=60)]
        res = sync_feed(c, self.dir, now=NOW)
        self.assertEqual(len(res.downloaded), 1)
        self.assertEqual(len(list(self.dir.glob("*.fit"))), 1)

    def test_skips_fresh_and_old_and_reports_failures(self):
        c = FakeClient([act("new", 0.5, minutes=28), act("old", 24 * 40), act("bad", 3), act("ok", 2)],
                       fail={"bad"})
        res = sync_feed(c, self.dir, now=NOW)
        self.assertEqual(c.calls, ["bad", "ok"])
        self.assertEqual(len(res.downloaded), 1)
        self.assertEqual(len(res.failed), 1)
        self.assertEqual(set(load_index(self.dir)), {"ok"})
        self.assertTrue((self.dir / INDEX_NAME).exists())

    def test_long_range_and_deleted_file_stays_deleted(self):
        c = FakeClient([act("1", 24 * 400), act("2", 5)])
        self.assertEqual(len(sync_feed(c, self.dir, days=30, now=NOW).downloaded), 1)
        res = sync_feed(c, self.dir, days=3650, now=NOW)
        self.assertEqual((c.calls, len(res.downloaded)), (["2", "1"], 1))
        self.assertGreater(c.max_pages, 300)          # długi okres nie kończy się na 40 stronach feedu
        (self.dir / res.downloaded[0]).unlink()       # np. „Wyczyść krótkie”
        self.assertEqual(sync_feed(c, self.dir, days=3650, now=NOW).downloaded, [])

    def test_offline_stops_and_keeps_index(self):
        class Offline(FakeClient):
            def download_fit(self, a):
                if a.id == "2":
                    raise ZwiftOffline("brak sieci")
                return super().download_fit(a)
        c = Offline([act("1", 9), act("2", 7), act("3", 5)])
        with self.assertRaises(ZwiftOffline):
            sync_feed(c, self.dir, now=NOW)
        self.assertEqual((c.calls, set(load_index(self.dir))), (["1"], {"1"}))

    def test_same_second_gets_unique_name(self):
        a, b = act("1", 5), act("2", 5)
        res = sync_feed(FakeClient([a, b]), self.dir, now=NOW)
        self.assertEqual(len(set(res.downloaded)), 2)


if __name__ == "__main__":
    unittest.main()
