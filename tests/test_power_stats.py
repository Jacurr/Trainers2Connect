"""Testy TSS, IF i mocy znormalizowanej dopisywanych do pliku jazdy oraz FTP z profilu Zwift / MyWhoosh.
Pliki FIT są tu sztuczne, a odpowiedzi serwisów udawane."""

import json
import sys
import tempfile
import time
import tkinter as tk
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import app as A  # noqa: E402
import dialogs  # noqa: E402
import settings as cfg  # noqa: E402
import switcher as sw  # noqa: E402
import theme  # noqa: E402
from feed_common import FeedError, FeedNeedsLogin, FeedOffline  # noqa: E402
from fit_merge import _parse, merge_fit  # noqa: E402
from fit_signature import fit_crc, read_summary, rewrite_signature  # noqa: E402
from mywhoosh_api import MyWhooshClient  # noqa: E402
from power_stats import normalized_power, power_stats, sign_ride, valid_ftp  # noqa: E402
from test_errors import LINK, FakeApp, TempCase  # noqa: E402
from test_other_feeds import ClientCase, reply  # noqa: E402
from test_watch_merge import ENUM, T0, U8, U16, U32, U32Z, msg, pack  # noqa: E402
from zwift_api import ZwiftClient  # noqa: E402

FTP = 250
SESSION, RECORD = 18, 20


def ride(power, at=0, step=1, sport=2, timer=None, extra=()) -> bytes:
    """Jazda w układzie Zwifta: podsumowanie na końcu, bez NP, TSS, IF i FTP. power — moc kolejnych punktów co step s."""
    a, n = T0 + at, len(power) * step
    msgs = [msg(0, (0, ENUM, 4), (1, U16, 260), (2, U16, 0), (3, U32Z, 1), (4, U32, a)),
            msg(23, (253, U32, a), (0, U8, 0), (2, U16, 260), (3, U32Z, 1), (4, U16, 0))]
    msgs += [msg(RECORD, (253, U32, a + i * step), (7, U16, p), (3, U8, 140), (5, U32, i * 800)) for i, p in enumerate(power)]
    ms = (n if timer is None else timer) * 1000
    msgs += [msg(19, (253, U32, a + n), (254, U16, 0), (2, U32, a), (7, U32, ms), (8, U32, ms), (9, U32, n * 800)),
             msg(SESSION, (253, U32, a + n), (2, U32, a), (5, ENUM, sport), (7, U32, ms), (8, U32, ms), (9, U32, n * 800),
                 (20, U16, 200), *extra),
             msg(34, (253, U32, a + n), (0, U32, ms), (1, U16, 1))]
    return pack(msgs)


def session(data: bytes):
    found = [m for m in _parse(data)[0] if m.d.global_num == SESSION]
    assert len(found) == 1
    return found[0]


def values(data: bytes) -> tuple:
    s = session(data)
    return s.get(34), s.get(35), s.get(36), s.get(45)


class FormulaTest(unittest.TestCase):
    def test_steady_power(self):
        self.assertAlmostEqual(normalized_power([200] * 600), 200)

    def test_changing_power_counts_more_than_average(self):
        power = ([100] * 60 + [300] * 60) * 10
        # wzór wprost z definicji: średnia krocząca 30 s, czwarta potęga, średnia, czwarty pierwiastek
        roll = [sum(power[i:i + 30]) / 30 for i in range(len(power) - 29)]
        self.assertAlmostEqual(normalized_power(power), (sum(x ** 4 for x in roll) / len(roll)) ** 0.25)
        self.assertGreater(normalized_power(power), 200)

    def test_too_short(self):
        self.assertIsNone(normalized_power([200] * 29))

    def test_hour_at_ftp_is_100(self):
        s = power_stats(ride([FTP] * 3600), FTP)
        self.assertAlmostEqual(s.tss, 100)
        self.assertAlmostEqual(s.intensity, 1)

    def test_sparse_points(self):
        """Zapis co 2 s: okno 30 s to nadal 30 s, nie 30 punktów."""
        power = [100, 100, 100, 100, 300, 300, 300, 300] * 40
        dense = [p for p in power for _ in range(2)]
        self.assertAlmostEqual(power_stats(ride(power, step=2), FTP).np, normalized_power(dense[:-1]))

    def test_time_from_timer(self):
        """Postój nie dolicza się do TSS — liczy się czas jazdy z podsumowania."""
        self.assertAlmostEqual(power_stats(ride([FTP] * 3600, timer=1800), FTP).tss, 50)


class SignRideTest(unittest.TestCase):
    def test_values_written(self):
        res, stats = sign_ride(ride([200] * 1800), 4267, 1234567890, FTP)
        self.assertEqual(values(res.data), (200, 320, 800, FTP))          # TSS 32,0 · IF 0,800
        self.assertIn("TSS 32", str(stats))
        self.assertEqual(res.warnings, [])
        s = read_summary(res.data)
        self.assertEqual((s.manufacturer, s.product, s.avg_power, s.timer_s), (1, 4267, 200, 1800))
        self.assertEqual(fit_crc(res.data[:-2]), int.from_bytes(res.data[-2:], "little"))

    def test_rest_of_file_unchanged(self):
        data = ride([200] * 300)
        plain, full = (_parse(x)[0] for x in (rewrite_signature(data).data, sign_ride(data, 4267, 1234567890, FTP)[0].data))
        self.assertEqual(len(plain), len(full))
        for a, b in zip(plain, full):
            self.assertEqual(a.d.global_num, b.d.global_num)
            if a.d.global_num != SESSION:
                self.assertEqual(a.body, b.body)
            else:
                self.assertEqual(a.body, b.body[:len(a.body)])

    def test_without_ftp_file_as_before(self):
        data = ride([200] * 300)
        res, stats = sign_ride(data, 4267, 1234567890)
        self.assertIsNone(stats)
        self.assertEqual(res.data, rewrite_signature(data).data)

    def test_nothing_to_count(self):
        for data in (ride([0] * 300), ride([200] * 20), ride([200] * 300, sport=1)):     # bez mocy, za krótka, bieg
            res, stats = sign_ride(data, 4267, 1234567890, FTP)
            self.assertIsNone(stats)
            self.assertEqual(res.data, rewrite_signature(data).data)

    def test_own_tss_kept(self):
        data = ride([200] * 300, extra=((34, U16, 211), (35, U16, 99), (36, U16, 700), (45, U16, 300)))
        res, stats = sign_ride(data, 4267, 1234567890, FTP)
        self.assertIsNone(stats)
        self.assertEqual(values(res.data), (211, 99, 700, 300))

    def test_empty_fields_filled(self):
        """Plik ma te pola, ale puste — wpisujemy w nie wartości zamiast dodawać drugie."""
        data = ride([200] * 1800, extra=((34, U16, None), (35, U16, None), (36, U16, None), (45, U16, None)))
        res, _ = sign_ride(data, 4267, 1234567890, FTP)
        self.assertEqual(values(res.data), (200, 320, 800, FTP))
        self.assertEqual(len([f for f in session(res.data).d.fields if f.num == 35]), 1)

    def test_merged_rides(self):
        """Rozgrzewka i wyścig w jednym pliku: TSS z obu, przerwa się nie liczy."""
        merged = merge_fit([ride([150] * 600), ride([250] * 1200, at=1500)]).data
        _, stats = sign_ride(merged, 4267, 1234567890, FTP)
        self.assertEqual(stats.timer_s, 1800)
        self.assertAlmostEqual(stats.np, normalized_power([150] * 600 + [250] * 1200), places=6)

    def test_replacement(self):
        """Podmiana aktywności korzysta z FTP tak samo jak zwykła wysyłka."""
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "jazda.fit"
            src.write_bytes(ride([200] * 1800))
            entry = SimpleNamespace(path=src, out_stem="jazda")
            cfg = sw.RunConfig(Path(d) / "out", Path(d) / "bak", 4267, 1234567890, ftp=lambda e: FTP)
            out, _, notes = sw.prepare_file(entry, cfg)
            self.assertEqual(values(out.read_bytes()), (200, 320, 800, FTP))
            self.assertEqual(notes, [])


def client(ftp=None, connected: bool = True, error: Exception | None = None, prefix: str = ""):
    """Udawane połączone konto Zwift albo MyWhoosh."""
    c = mock.Mock(logged_in=connected, has_saved_tokens=lambda: connected, file_prefix=prefix)
    c.ftp.return_value, c.ftp.side_effect = ftp, error
    return c


def myw(player) -> dict:
    return {"data": {"user": {"userData": {"data": {"PlayerData": player}}}}}


class ProfileTest(ClientCase):
    def test_zwift(self):
        c = ZwiftClient(Path("nie_istnieje.json"))
        with mock.patch.object(c, "_get", return_value={"id": 1, "ftp": 296}) as get:
            self.assertEqual(c.ftp(), 296)
        get.assert_called_once_with("/profiles/me")

    def test_mywhoosh(self):
        c = self.client(MyWhooshClient, reply(data=myw({"PlayerPersonalStruct": {"PlayerFtp": 296}})), tok={"token": "t"})
        self.assertEqual(c.ftp(), 296)
        url, kw = self.sent(c)
        self.assertTrue(url.startswith("https://event.mywhoosh.com/"), url)
        self.assertEqual(kw["headers"]["Authorization"], "Bearer t")

    def test_mywhoosh_changed_or_expired(self):
        for data in (myw({}), {"data": None}, []):
            with self.assertRaises(FeedError):
                self.client(MyWhooshClient, reply(data=data), tok={"token": "t"}).ftp()
        with self.assertRaises(FeedNeedsLogin):
            self.client(MyWhooshClient, reply(401), tok={"token": "t"}).ftp()

    def test_valid_ftp(self):
        self.assertEqual([valid_ftp(v) for v in (296, "296", 249.6, " 50 ")], [296, 296, 250, 50])
        for bad in (None, 0, 49, 1000, "", "abc", "nan", "inf", "²", -200, [], {}):
            self.assertIsNone(valid_ftp(bad), bad)


class AppTest(TempCase):
    """Wysyłka z okna głównego (i automatyczna) oraz scalanie — z FTP z profilu albo własnym."""

    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.multiple(cfg, APP_DIR=self.dir, CONFIG_PATH=self.dir / "config.json"))

    def make(self, *datas: bytes, names=(), zwift=None, mywhoosh=None, **settings):
        fake = FakeApp(self.dir, mock.Mock(logged_in=True, **{"send.return_value": LINK, "name_uploaded.return_value": LINK}))
        fake.settings = cfg.Settings(output_dir=str(self.dir / "out"), activities_dir=str(self.acts), use_activities_dir=True,
                                     use_old_activities_dir=False, **settings)
        fake.zwift = zwift or client(connected=False)
        fake.feeds = {"mywhoosh": mywhoosh or client(connected=False)}
        fake.feeds["mywhoosh"].file_prefix = "mywhoosh-"
        for i, data in enumerate(datas):
            p = self.acts / (names[i] if names else f"r{i}.fit")
            p.write_bytes(data)
            e = A.Entry(p, 1, 0.0, read_summary(data))
            fake.entries[e.key] = e
        return fake

    def send(self, fake) -> list[tuple]:
        fake._process_worker(list(fake.entries), dict.fromkeys(fake.entries, "Jazda"), True)
        return [values(Path(c.args[0]).read_bytes()) for c in fake.uploader.send.call_args_list]

    def test_own_ftp(self):
        fake = self.make(ride([200] * 1800), zwift=client(300), ftp_auto=False, ftp=FTP)
        self.assertEqual(self.send(fake), [(200, 320, 800, FTP)])
        self.assertTrue(any("TSS 32" in x for x in fake.logs), fake.logs)
        fake.zwift.ftp.assert_not_called()

    def test_without_ftp(self):
        for settings in ({"ftp_auto": False}, {"ftp": FTP}):         # puste pole; „z profilu” bez połączonego konta
            fake = self.make(ride([200] * 1800), **settings)
            self.assertEqual(self.send(fake), [(None,) * 4])
            self.assertFalse(any("TSS" in x for x in fake.logs), fake.logs)

    def test_each_platform_has_its_own_ftp(self):
        fake = self.make(ride([200] * 1800), ride([200] * 1800), names=("r0.fit", "mywhoosh-1.fit"),
                         zwift=client(FTP), mywhoosh=client("400"))
        self.assertEqual(self.send(fake), [(200, 320, 800, FTP), (200, 125, 500, 400)])
        saved = cfg.Settings.load()
        self.assertEqual((saved.ftp_zwift, saved.ftp_mywhoosh), (FTP, 400))

    def test_other_platform_when_own_unknown(self):
        fake = self.make(ride([200] * 1800), names=("mywhoosh-1.fit",), zwift=client(FTP))
        self.assertEqual(self.send(fake), [(200, 320, 800, FTP)])

    def test_last_known_when_offline(self):
        """Brak połączenia z profilem nie zatrzymuje wysyłki."""
        for error in (FeedOffline("brak sieci"), FeedNeedsLogin("wygasło")):
            fake = self.make(ride([200] * 1800), zwift=client(error=error), ftp_zwift=FTP)
            self.assertEqual(self.send(fake), [(200, 320, 800, FTP)])
            self.assertTrue(any(str(error) in x for x in fake.logs), fake.logs)
            fake.zwift.logout.assert_not_called()

    def test_nonsense_from_profile_is_ignored(self):
        fake = self.make(ride([200] * 1800), zwift=client(0), ftp_zwift=FTP)
        self.assertEqual(self.send(fake), [(200, 320, 800, FTP)])

    def test_asked_once_an_hour_unless_forced(self):
        fake = self.make(zwift=client(FTP))
        for _ in range(3):
            fake._update_ftp()
        self.assertEqual(fake.zwift.ftp.call_count, 1)
        fake.zwift.ftp.return_value = 260
        fake._update_ftp(force=True)                              # start i „Odśwież”
        self.assertEqual((fake.zwift.ftp.call_count, fake.settings.ftp_zwift), (2, 260))
        fake._ftp_checked["zwift"] = time.time() - A.FTP_PAUSE_S - 1
        fake._update_ftp()
        self.assertEqual(fake.zwift.ftp.call_count, 3)

    def test_logout_forgets_ftp(self):
        fake = self.make(zwift=client(FTP))
        fake._update_ftp()
        fake._forget_ftp("zwift")
        self.assertEqual((cfg.Settings.load().ftp_zwift, fake.settings.ftp_for("zwift"), fake._ftp_checked), (0, 0, {}))

    def test_merged_file_has_tss(self):
        fake = self.make(ride([200] * 900), ride([200] * 900, at=2000), zwift=client(FTP))
        fake.uploader.list_activities.return_value = []
        with mock.patch("merge_send.time.sleep"), mock.patch.object(fake, "call_main", create=True):
            fake._merge_worker(list(fake.entries.values()), "Razem", True)
        self.assertEqual(values(Path(fake.uploader.send.call_args.args[0]).read_bytes()), (200, 320, 800, FTP))


class SettingsTest(TempCase):
    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.multiple(cfg, APP_DIR=self.dir, CONFIG_PATH=self.dir / "config.json"))

    def test_old_config(self):
        cfg.CONFIG_PATH.write_text(json.dumps({"serial": 5}), encoding="utf-8")
        s = cfg.Settings.load()
        self.assertEqual((s.ftp_auto, s.ftp, s.ftp_for("zwift")), (True, 0, 0))

    def test_window(self):
        try:
            root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(str(e))
        root.withdraw()
        self.addCleanup(root.destroy)
        root.ui = theme.apply(root, "light")
        cfg.Settings(output_dir=str(self.dir / "out"), activities_dir=str(self.acts), use_activities_dir=True,
                     use_old_activities_dir=False, ftp_zwift=296).save()
        with mock.patch.object(dialogs.Dialog, "show"), mock.patch.object(dialogs.messagebox, "showerror") as error, \
                mock.patch.object(dialogs.background, "set_autostart"):
            dlg = dialogs.SettingsDialog(root, cfg.Settings.load())
            self.assertEqual((dlg.var_ftp_auto.get(), str(dlg.e_ftp["state"])), (True, "disabled"))
            dlg.var_ftp_auto.set(False)
            dlg._on_ftp()
            self.assertEqual(str(dlg.e_ftp["state"]), "normal")
            for bad in ("49", "1000", "250 W", "-5", "²"):
                dlg.var_ftp.set(bad)
                dlg._save()
                self.assertFalse(dlg.saved, bad)
            self.assertEqual(error.call_count, 5)
            dlg.var_ftp.set(" 282 ")
            dlg._save()
            s = cfg.Settings.load()
            self.assertEqual((dlg.saved, s.ftp_for("zwift"), s.ftp_zwift, error.call_count), (True, 282, 296, 5))
            dlg = dialogs.SettingsDialog(root, s)                   # z powrotem „z profilu”: pole się nie liczy
            self.assertEqual((dlg.var_ftp_auto.get(), dlg.var_ftp.get()), (False, "282"))
            dlg.var_ftp_auto.set(True)
            dlg.var_ftp.set("x")
            dlg._save()
            s = cfg.Settings.load()
            self.assertEqual((s.ftp_for("zwift"), s.ftp, error.call_count), (296, 282, 5))
            dlg = dialogs.SettingsDialog(root, s)
            dlg.var_ftp_auto.set(False)
            dlg.var_ftp.set("")
            dlg._save()
            self.assertEqual(cfg.Settings.load().ftp_for("zwift"), 0)


if __name__ == "__main__":
    unittest.main()
