"""Testy scalania plików FIT."""

import os
import struct
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from fit_merge import MESG_LAP, _parse, _Writer, fit_file, merge_fit  # noqa: E402
from fit_signature import FIT_EPOCH, ZWIFT_WORLDS, FitError, fit_crc, read_summary, rewrite_signature  # noqa: E402
from tests.test_errors import START, fit  # noqa: E402

T0 = START - FIT_EPOCH

ZWIFT_FIT = Path(os.environ.get("ZWIFT_FIT", HERE.parent.parent / "Zwift_Cadence_in_Control.fit"))


def shifted(data: bytes, seconds: int, dlat_deg: float = 0, dlon_deg: float = 0) -> bytes:
    """Kopia pliku z czasami przesuniętymi o `seconds` (i opcjonalnie pozycją o `dlat_deg` i `dlon_deg` stopni)."""
    msgs, profile = _parse(data)
    w = _Writer()
    for m in msgs:
        m = m.copy()
        if dlat_deg and m.d.global_num == 20 and m.get(0) is not None:
            m.set(0, m.get(0) + dlat_deg * 2 ** 31 / 180)
        if dlon_deg and m.d.global_num == 20 and m.get(1) is not None:
            m.set(1, m.get(1) + dlon_deg * 2 ** 31 / 180)
        for num in (253, 2) if m.d.global_num in (18, MESG_LAP) else (253,):
            v = m.get(num)
            if v is not None:
                m.set(num, v + seconds)
        w.write(m)
    hdr = bytearray(14)
    hdr[0], hdr[1:4], hdr[8:12] = 14, profile, b".FIT"
    hdr[4:8] = struct.pack("<I", len(w.out))
    hdr[12:14] = struct.pack("<H", fit_crc(bytes(hdr[:12])))
    body = bytes(hdr) + bytes(w.out)
    return body + struct.pack("<H", fit_crc(body))


class PauseTest(unittest.TestCase):
    """Przerwa między jazdami jest pauzą niezależnie od tego, czy pliki zapisały własne start i stop."""

    def timeline(self, *parts) -> list[str]:
        data = merge_fit([fit(60, start=START + at, timer=timer) for at, timer in parts]).data
        msgs, _ = _parse(rewrite_signature(data).data)
        out = []
        for m in msgs:
            if m.d.global_num == 21:
                out.append(f"{ {0: 'start', 4: 'stop'}[m.get(1)]} {(m.get(253) - T0) // 100}")
            elif m.d.global_num == 20 and out[-1:] != ["jazda"]:
                out.append("jazda")
        return out

    def test_missing_pause_is_added(self):
        self.assertEqual(self.timeline((0, False), (600, False)), ["jazda", "stop 0", "start 6", "jazda"])

    def test_own_events_are_not_doubled(self):
        own = ["start 0", "jazda", "stop 0", "start 6", "jazda", "stop 6"]
        self.assertEqual(self.timeline((0, True), (600, True)), own)
        self.assertEqual(self.timeline((0, True), (600, False)), own[:-1])
        self.assertEqual(self.timeline((0, False), (600, True)), own[1:])

    def test_no_gap_no_pause(self):
        self.assertEqual(self.timeline((0, False), (60, False)), ["jazda"])


class EndTest(unittest.TestCase):
    """MyWhoosh i zegarki Garmina zapisują w czasie sesji jej początek, a Zwift chwilę zapisania pliku."""

    @staticmethod
    def ride(seconds: int, at: int, session_time: int) -> bytes:
        """Jazda, która zaczyna się po `at` s, z czasem sesji `session_time` s od jej początku."""
        msgs, profile = _parse(fit(seconds, start=START + at))
        w = _Writer()
        for m in msgs:
            if m.d.global_num == 18:
                m.set(253, T0 + at + session_time)
            w.write(m)
        return fit_file(w.out, profile)

    def test_session_time_equal_to_start(self):
        res = merge_fit([self.ride(600, 0, 0), self.ride(300, 1000, 0)])
        s = read_summary(res.data)
        self.assertEqual((s.start, s.elapsed_s, res.gaps_s), (START, 1300, [400]))
        msgs, _ = _parse(res.data)
        self.assertEqual([m.get(253) - T0 for m in msgs if m.d.global_num == 21], [600, 1000])      # pauza między jazdami
        self.assertEqual([m.get(253) - T0 for m in msgs if m.d.global_num == 18], [1300])

    def test_overlap_is_noticed(self):
        self.assertRaises(FitError, merge_fit, [self.ride(600, 0, 0), self.ride(300, 500, 0)])
        merge_fit([self.ride(600, 0, 0), self.ride(300, 600, 0)])                                   # jedna tuż po drugiej

    def test_time_of_saving_counts_as_before(self):
        res = merge_fit([self.ride(600, 0, 700), self.ride(300, 1000, 350)])
        self.assertEqual((read_summary(res.data).elapsed_s, res.gaps_s), (1350, [300]))


class WorldsTest(unittest.TestCase):
    """Która trasa GPS zostaje po scaleniu jazd z różnych światów Zwifta."""

    def loses_gps(self, longer: str, shorter: str) -> bool:
        at = {name: (lat, lon) for name, lat, lon in ZWIFT_WORLDS}
        base = at["Watopia"]                      # fit() zapisuje jazdę w Watopii
        files = [shifted(fit(s), wait, at[w][0] - base[0], at[w][1] - base[1])
                 for w, s, wait in ((longer, 120, 0), (shorter, 60, 600))]
        return bool(merge_fit(files).gps_removed)

    def test_only_neighbours_keep_both_routes(self):
        near = [{"Watopia", "Makuri Islands"}, {"Watopia", "Crit City"}, {"Makuri Islands", "Crit City"},
                {"Londyn", "Yorkshire"}, {"Londyn", "Paryż"}, {"Yorkshire", "Szkocja"}]
        names = [name for name, _, _ in ZWIFT_WORLDS]
        for a in names:
            for b in names:
                with self.subTest(longer=a, shorter=b):
                    self.assertEqual(self.loses_gps(a, b), a != b and {a, b} not in near)


@unittest.skipUnless(ZWIFT_FIT.exists(), f"brak pliku testowego {ZWIFT_FIT}")
class MergeTest(unittest.TestCase):
    def setUp(self):
        self.a = ZWIFT_FIT.read_bytes()
        self.sa = read_summary(self.a)
        self.gap = 600
        self.b = shifted(self.a, int(self.sa.elapsed_s) + self.gap)

    def test_writer_roundtrip(self):
        s = read_summary(shifted(self.a, 0))
        self.assertEqual((s.start, s.distance_m, s.avg_power), (self.sa.start, self.sa.distance_m, self.sa.avg_power))

    def test_merge_sums_and_order(self):
        res = merge_fit([self.b, self.a])          # kolejność wejścia bez znaczenia
        self.assertEqual(res.parts, 2)
        self.assertEqual(len(res.gaps_s), 1)
        s = read_summary(res.data)
        self.assertEqual(s.start, self.sa.start)
        self.assertAlmostEqual(s.distance_m, 2 * self.sa.distance_m, places=1)
        self.assertAlmostEqual(s.timer_s, 2 * self.sa.timer_s, places=0)
        self.assertGreater(s.elapsed_s, s.timer_s)                    # przerwa wliczona w czas całkowity
        self.assertEqual(s.avg_power, self.sa.avg_power)
        self.assertEqual(s.ascent_m, 2 * self.sa.ascent_m)

    def test_records_continuous(self):
        res = merge_fit([self.a, self.b])
        msgs, _ = _parse(res.data)
        recs = [m for m in msgs if m.d.global_num == 20]
        ts = [m.get(253) for m in recs]
        dist = [m.get(5) for m in recs if m.get(5) is not None]
        self.assertEqual(ts, sorted(ts))
        self.assertEqual(dist, sorted(dist))
        laps = [m.get(254) for m in msgs if m.d.global_num == MESG_LAP]
        self.assertEqual(laps, list(range(len(laps))))
        self.assertEqual(sum(1 for m in msgs if m.d.global_num == 18), 1)
        self.assertEqual(sum(1 for m in msgs if m.d.global_num == 0), 1)

    def test_signature_after_merge(self):
        s = read_summary(rewrite_signature(merge_fit([self.a, self.b]).data, product=3843).data)
        self.assertEqual((s.manufacturer, s.product), (1, 3843))

    def test_same_place_keeps_gps(self):
        self.assertEqual(merge_fit([self.a, self.b]).gps_removed, [])

    def test_other_world_loses_gps(self):
        far = shifted(self.a, -int(self.sa.elapsed_s) - 3600, dlat_deg=40)   # wcześniej, 4000 km dalej
        res = merge_fit([self.b, far])
        self.assertEqual(len(res.gps_removed), 1)
        msgs, _ = _parse(res.data)
        recs = [m for m in msgs if m.d.global_num == 20]
        half = len(recs) // 2
        no_gps = [all(m.get(0) is None for m in part) for part in (recs[:half], recs[half:])]
        self.assertEqual(sorted(no_gps), [False, True])                    # jedna jazda bez GPS…
        stripped = recs[:half] if no_gps[0] else recs[half:]
        self.assertTrue(any(m.get(7) is not None for m in stripped))       # …ale z mocą

    def test_overlap_refused(self):
        with self.assertRaises(FitError):
            merge_fit([self.a, self.a])

    def test_needs_two(self):
        with self.assertRaises(FitError):
            merge_fit([self.a])


if __name__ == "__main__":
    unittest.main()
