"""Testy łączenia nagrania z zegarka z plikiem jazdy. Pliki FIT są tu sztuczne — żaden trening nie jest potrzebny."""

import random
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from fit_merge import Msg, _parse, _Writer, fit_file  # noqa: E402
from fit_signature import FIT_EPOCH, SEMICIRCLE, Definition, FieldDef, FitError, fit_crc, read_summary  # noqa: E402
from watch_merge import _without, merge_watch  # noqa: E402

START = 1_790_000_000
T0 = START - FIT_EPOCH
U8, S8, ENUM, U16, S32, U32, U32Z = 0x02, 0x01, 0x00, 0x84, 0x85, 0x86, 0x8C
SIZE = {U8: 1, S8: 1, ENUM: 1, U16: 2, S32: 4, U32: 4, U32Z: 4}
SERIAL = 3_500_000_001
_rnd = random.Random(7)
HEART = [130]                              # wspólny przebieg tętna: indeks to sekunda od T0 - 500
for _ in range(9000):
    HEART.append(min(185, max(95, HEART[-1] + _rnd.choice((-2, -1, 0, 1, 2)))))


def msg(num: int, *fields: tuple, dev: bytes = b"") -> Msg:
    """fields: (numer pola, typ, wartość)"""
    d = Definition(num, False, [FieldDef(n, SIZE[b], b) for n, b, _ in fields], [(0, len(dev), 0)] if dev else [])
    m = Msg(d, bytearray(d.size))
    for n, _, v in fields:
        m.clear(n) if v is None else m.set(n, v)
    if dev:
        m.body[-len(dev):] = dev
    return m


def pack(msgs: list[Msg]) -> bytes:
    w = _Writer()
    for m in msgs:
        w.write(m)
    return fit_file(w.out, b"\x20\x00\x00")


def heart(t: int) -> int:
    return HEART[t - T0 + 500]


def watch(at: int = 0, seconds: int = 1000, summary_first: bool = True, clock: int = 0, skip=(), dropouts=(),
          manufacturer: int = 1, dev: bytes = b"") -> bytes:
    """Nagranie zegarka od T0+at. clock — o tyle sekund zegar zegarka się spóźnia; skip — sekundy bez zapisu."""
    a, b = T0 + at - clock, T0 + at - clock + seconds
    head = [msg(0, (0, ENUM, 4), (1, U16, manufacturer), (2, U16, 4376), (3, U32Z, SERIAL), (4, U32, a)),
            msg(12, (0, ENUM, 2), (1, ENUM, 6))]
    done = a if summary_first else b
    summary = [
        msg(19, (253, U32, done), (254, U16, 0), (2, U32, a), (7, U32, seconds * 1000), (8, U32, seconds * 1000),
            (9, U32, 0), (15, U8, 1), (19, U16, 1), (24, ENUM, 7), (39, ENUM, 6), (41, U32, 1)),
        msg(140, (253, U32, done), (4, U8, 39)),
        msg(18, (253, U32, done), (2, U32, a), (3, S32, None), (4, S32, None), (5, ENUM, 2), (6, ENUM, 6),
            (7, U32, seconds * 1000), (8, U32, seconds * 1000), (9, U32, 0), (11, U16, 500), (16, U8, 1), (17, U8, 1),
            (18, U8, 1), (20, U16, 1), (21, U16, 1), (22, U16, 0), (23, U16, 0), (24, U8, 39), (25, U16, 0), (26, U16, 1),
            (34, U16, 1), (35, U16, 1), (36, U16, 1), (45, U16, 250), (48, U32, 200 * seconds), (137, U8, 12),
            (168, S32, 148 * 65536), (188, ENUM, 3), (196, U16, 100), (205, U8, 1), (206, U8, 1), (207, U8, 1)),
        msg(34, (253, U32, done), (0, U32, seconds * 1000), (1, U16, 1), (5, U32, done + 3600))]
    recs = []
    for i in range(seconds + 1):
        if i in skip:
            continue
        true = T0 + at + i                 # prawdziwa chwila; zegarek zapisuje ją według swojego zegara
        recs.append(msg(20, (253, U32, a + i), (3, U8, heart(true)), (4, U8, 90), (5, U32, None),
                        (7, U16, 0 if i in dropouts else 200), (13, S8, 21), (137, U8, 100 - i // 20), (138, U8, 90 - i // 20),
                        dev=dev))
        recs.append(msg(78, (0, U16, i)))
    start = msg(21, (253, U32, a), (3, U32, 0), (0, ENUM, 0), (1, ENUM, 0), (4, U8, 0))
    stop = msg(21, (253, U32, b), (3, U32, 0), (0, ENUM, 0), (1, ENUM, 4), (4, U8, 0))
    zones = [msg(216, (253, U32, done), (0, U16, 18))]
    return pack(head + [start] + (summary + zones if summary_first else []) + recs + [stop]
                + ([] if summary_first else summary[:2] + zones + summary[2:]))


def ride(at: int = 0, seconds: int = 600, hr: bool | int = True, laps: int = 1, pause: int = 0, session: bool = True,
         jump: int = 0) -> bytes:
    """Jazda Zwifta od T0+at: 8 m/s, 210 W, lekko pod górę. hr=0 — zapisane zera, False — brak danych."""
    a = T0 + at
    recs = []
    for i in range(seconds + 1):
        lat = -11.6 + i * 7e-5 + (0.5 if jump and i >= seconds - jump else 0)
        recs.append(msg(20, (253, U32, a + i), (0, S32, lat / SEMICIRCLE), (1, S32, 166.9 / SEMICIRCLE),
                        (2, U16, (100 + i / 10 + 500) * 5), (5, U32, i * 800), (6, U16, 8000), (7, U16, 210),
                        (3, U8, None if hr is False else heart(a + i) if hr is True else hr), (4, U8, 88)))
        if pause and i == seconds // 2:
            recs.append(msg(21, (253, U32, a + i), (0, ENUM, 0), (1, ENUM, 4)))
            recs.append(msg(21, (253, U32, a + i + 1), (0, ENUM, 0), (1, ENUM, 0)))
    step = seconds // laps
    out = [msg(0, (0, ENUM, 4), (1, U16, 260), (2, U16, 1), (3, U32Z, 77), (4, U32, a - 63))] + recs
    out += [msg(19, (253, U32, a + step * (i + 1)), (254, U16, i), (2, U32, a + step * i), (7, U32, step * 1000),
                (8, U32, step * 1000), (9, U32, step * 800), (21, U16, step / 10), (24, ENUM, 0)) for i in range(laps)]
    if session:
        out.append(msg(18, (253, U32, a + seconds), (2, U32, a), (7, U32, seconds * 1000), (8, U32, seconds * 1000),
                       (9, U32, seconds * 800), (22, U16, seconds / 10), (5, ENUM, 2), (6, ENUM, 58)))
    return pack(out)


def with_zones(data: bytes) -> bytes:
    """To samo nagranie z ustawieniami stref zegarka (FTP 250 W)."""
    msgs, _ = _parse(data)
    return pack(msgs[:1] + [msg(7, (1, U8, 188), (3, U16, 250))] + msgs[1:])


def with_devices(data: bytes) -> bytes:
    """To samo nagranie z opisem urządzeń: zegarek, jego wbudowany czujnik i pasek tętna z własnym numerem."""
    def device(i: int, maker: int, serial: int | None, product: int, software: int, source: int) -> Msg:
        return msg(23, (253, U32, T0), (0, U8, i), (2, U16, maker), (3, U32Z, serial), (4, U16, product), (5, U16, software),
                   (25, ENUM, source))
    msgs, _ = _parse(data)
    extra = [msg(49, (0, U16, 2808)), device(0, 1, SERIAL, 4376, 2808, 5), device(1, 1, None, 4376, 2808, 5),
             device(2, 123, 55, 3, 100, 1)]
    return pack(msgs[:1] + extra + msgs[1:])


def of(data: bytes, num: int) -> list[Msg]:
    return [m for m in _parse(data)[0] if m.d.global_num == num]


class MergeWatchTest(unittest.TestCase):
    def test_ride_keeps_its_course_and_gets_watch_data(self):
        for summary_first in (True, False):
            with self.subTest(summary_first=summary_first):
                res = merge_watch(watch(-30, 700, summary_first), ride())
                d = res.data
                self.assertEqual(fit_crc(d[:-2]), int.from_bytes(d[-2:], "little"))
                self.assertEqual((res.lag_s, res.filled_s, res.dropouts_s, res.warnings), (0, 0, 0, []))
                s = read_summary(d)
                self.assertEqual((s.start, s.elapsed_s, s.distance_m, s.manufacturer, s.product),
                                 (START, 600, 4800, 1, 4376))
                recs = of(d, 20)
                self.assertEqual([m.get(253) for m in recs], list(range(T0, T0 + 601)))
                m = recs[100]
                self.assertEqual((m.get(3), m.get(4), m.get(7), m.get(137), m.get(13)), (heart(T0 + 100), 90, 200, 94, 21))
                self.assertEqual((m.get(5), m.get(73), m.get(78)), (80000, 8000, 3050))
                self.assertAlmostEqual(m.get(0) * SEMICIRCLE, -11.593, places=3)
                session, = of(d, 18)
                self.assertEqual((session.get(6), session.get(20), session.get(22), session.get(23)), (58, 200, 60, 0))
                self.assertEqual((session.get(205), session.get(206), session.get(48)), (99, 69, 200 * 601))
                self.assertEqual(session.get(16), round(sum(heart(T0 + i) for i in range(601)) / 601))
                activity, = of(d, 34)
                self.assertEqual((activity.get(0), activity.get(5) - activity.get(253)), (600_000, 3600))
                self.assertEqual([(m.get(253) - T0, m.get(1)) for m in of(d, 21)], [(0, 0), (600, 4)])
                self.assertEqual(of(d, 216), [])
                self.assertEqual(len(of(d, 78)), 601)
                self.assertEqual(of(d, 0)[0].get(4), T0 - 63)      # data z pliku jazdy: po niej Strava poznaje duplikat

    def test_training_effect_is_left_to_garmin_unless_asked(self):
        for summary_first in (True, False):
            plain = merge_watch(watch(summary_first=summary_first), ride()).data
            session, = of(plain, 18)
            self.assertEqual((session.get(24), session.get(137), session.get(168), of(plain, 140)), (0, None, None, []))
            kept = merge_watch(watch(summary_first=summary_first), ride(), keep_effect=True).data
            session, = of(kept, 18)
            self.assertEqual((session.get(24), session.get(137), session.get(168)), (39, 12, 148 * 65536))
            self.assertEqual(len(of(kept, 140)), 1)

    def test_ftp_from_profile_before_the_one_from_watch(self):
        """Zegarek zapisał 250 W; moc 200 W przez 600 s. TSS i IF w skali FIT (×10, ×1000)."""
        def values(ftp, **kw):
            data = merge_watch(with_zones(watch(**kw)), ride(), ftp=ftp).data
            session, = of(data, 18)
            return [session.get(n) for n in (34, 35, 36, 45)] + [of(data, 7)[0].get(3)]

        for summary_first in (True, False):
            self.assertEqual(values(0, summary_first=summary_first), [200, 107, 800, 250, 250])
            self.assertEqual(values(400, summary_first=summary_first), [200, 42, 500, 400, 400])

    def test_watch_without_ftp(self):
        msgs, _ = _parse(watch())
        bare = pack([_without(m, {35, 36, 45}) if m.d.global_num == 18 else m for m in msgs])
        session, = of(merge_watch(bare, ride()).data, 18)
        self.assertEqual([session.get(n) for n in (34, 35, 36, 45)], [200, None, None, None])
        session, = of(merge_watch(bare, ride(), ftp=400).data, 18)
        self.assertEqual([session.get(n) for n in (34, 35, 36, 45)], [200, 42, 500, 400])

    def test_one_recording_serves_two_rides(self):
        w = watch(-20, 1500)
        a, b = merge_watch(w, ride(0, 300)).data, merge_watch(w, ride(400, 1000)).data
        self.assertEqual([read_summary(x).start for x in (a, b)], [START, START + 400])
        sa, sb = of(a, 18)[0], of(b, 18)[0]
        self.assertEqual((sa.get(205), sa.get(206)), (99, 84))
        self.assertEqual((sb.get(205), sb.get(206)), (79, 29))
        self.assertAlmostEqual(sa.get(11) + sb.get(11), 500 * 1300 / 1500, delta=2)     # kalorie dzielą się, nie powtarzają
        self.assertEqual([len(of(x, 78)) for x in (a, b)], [301, 1001])

    def test_clock_difference_is_found(self):
        for clock, warned in ((0, False), (7, False), (-9, False), (73, True)):
            res = merge_watch(watch(-100, 900, clock=clock), ride())
            self.assertEqual((res.lag_s, bool(res.warnings)), (clock, warned))
            self.assertEqual([m.get(3) for m in of(res.data, 20)], [heart(T0 + i) for i in range(601)])

    def test_gaps_and_power_dropouts_come_from_the_ride(self):
        res = merge_watch(watch(0, 600, skip=range(50, 60), dropouts=range(200, 206)), ride())
        self.assertEqual((res.filled_s, res.dropouts_s, res.warnings), (10, 6, []))
        recs = of(res.data, 20)
        self.assertEqual({m.get(7) for m in recs[50:60]} | {m.get(7) for m in recs[200:206]}, {210})
        self.assertEqual((recs[55].get(3), recs[55].get(137)), (heart(T0 + 55), None))

    def test_late_start_is_warned(self):
        res = merge_watch(watch(200, 600), ride())
        self.assertEqual((res.filled_s, len(res.warnings)), (200, 1))
        self.assertTrue(all(m.get(3) and m.get(7) for m in of(res.data, 20)))

    def test_ride_without_heart_rate(self):
        for hr in (False, 0):
            res = merge_watch(watch(0, 600), ride(hr=hr))
            self.assertEqual(res.warnings, [])
            self.assertEqual(of(res.data, 18)[0].get(17), max(heart(T0 + i) for i in range(601)))

    def test_laps_and_pauses_of_the_ride(self):
        d = merge_watch(watch(-5, 700), ride(laps=3, pause=1)).data
        laps = of(d, 19)
        self.assertEqual([(m.get(254), m.get(2) - T0, m.get(9), m.get(39)) for m in laps],
                         [(0, 0, 160_000, 58), (1, 200, 160_000, 58), (2, 400, 160_000, 58)])
        self.assertEqual(of(d, 18)[0].get(26), 3)
        self.assertEqual([(m.get(253) - T0, m.get(1)) for m in of(d, 21)], [(0, 0), (300, 4), (301, 0), (600, 4)])

    def test_jump_to_finish_does_not_count_as_descent(self):
        d = merge_watch(watch(), ride(jump=20)).data
        recs = of(d, 20)
        self.assertEqual([recs[i].get(0) is None for i in (0, 579, 580, 600)], [False, False, True, True])
        self.assertEqual(recs[600].get(5), 480_000)

    def test_extra_app_fields_of_the_watch_do_not_break_the_file(self):
        d = merge_watch(watch(dev=b"\x01\x02\x03"), ride()).data
        self.assertEqual((of(d, 20)[10].get(3), of(d, 20)[10].get(5)), (heart(T0 + 10), 8000))

    def test_wrong_files_are_refused(self):
        for w, r in ((watch(5000), ride()), (watch(manufacturer=32), ride()), (watch(), ride(session=False)),
                     (watch()[:5000], ride()), (ride(), ride()), (b"PK", ride())):
            with self.assertRaises(FitError):
                merge_watch(w, r)


if __name__ == "__main__":
    unittest.main()
