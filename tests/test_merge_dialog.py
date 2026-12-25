"""Okno scalania: wybór jazd, świat każdej z nich, nazwa i liczniki po zmianie wyboru."""

import queue
import sys
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]

from dialogs import MergeDialog  # noqa: E402
from fit_merge import merge_fit  # noqa: E402
from fit_signature import ZWIFT_WORLDS, FitSummary, read_summary  # noqa: E402
from merge_preview import Merged, MergeRide, Preview, project, route_preview, stats_rows  # noqa: E402
from test_errors import START, TempCase, fit  # noqa: E402
from test_fit_merge import shifted  # noqa: E402


class PlaceTest(unittest.TestCase):
    def test_place(self):
        self.assertEqual(FitSummary(manufacturer=260, lat=-11.64, lon=166.95).place(), "Watopia")
        self.assertEqual(FitSummary(manufacturer=331, lat=51.5, lon=-0.12).place(), "MyWhoosh")      # nie Londyn
        self.assertEqual(FitSummary(manufacturer=260).place(), "bez trasy GPS")
        self.assertEqual(FitSummary(manufacturer=260, lat=0.0, lon=0.0).place(), "nieznany świat")


class RoutePreviewTest(unittest.TestCase):
    """Podgląd trasy; reguła jest wspólna ze scalaniem (fit_merge.loses_route, sprawdzana w test_fit_merge)."""

    AT = {"Makuri Islands": (-10.77, 165.84), "Watopia": (-11.64, 166.95), "Szkocja": (55.64, -5.22), "Nowy Jork": (40.78, -73.97)}

    def preview(self, *rides):
        return route_preview([MergeRide("x", start, "", place, s, False, self.AT.get(place)) for start, place, s in rides])

    def test_far_worlds_lose_route(self):
        route, lost = self.preview(("12:23", "Makuri Islands", 1461), ("12:48", "Szkocja", 1206), ("13:10", "Nowy Jork", 1131),
                                   ("13:29", "Makuri Islands", 1289), ("13:51", "Makuri Islands", 1519))
        self.assertEqual(route, "Trasa na mapie: Makuri Islands (12:23, 13:29, 13:51)")
        self.assertTrue(lost.startswith("Bez trasy na mapie: Szkocja (12:48), Nowy Jork (13:10). "), lost)
        self.assertIn("350 km od najdłuższej (13:51)", lost)

    def test_longest_ride_decides(self):
        route, lost = self.preview(("12:23", "Makuri Islands", 600), ("12:48", "Szkocja", 1206))
        self.assertIn("Szkocja (12:48)", route)
        self.assertIn("Makuri Islands (12:23)", lost)

    def test_neighbours_stay_together(self):
        route, lost = self.preview(("12:00", "Watopia", 600), ("13:00", "Makuri Islands", 900))
        self.assertIn("Watopia (12:00) + Makuri Islands (13:00). Mapa", route)
        self.assertEqual(lost, "")

    def test_files_without_gps(self):
        self.assertEqual(self.preview(("12:00", "", 600), ("13:00", "", 900)), ("Trasa na mapie: brak", ""))


class ProjectTest(unittest.TestCase):
    def test_north_up_and_inside(self):
        (px,) = project([[(10.0, 20.0), (10.1, 20.0), (10.1, 20.3)]], 400, 200, 10)
        self.assertGreater(px[0][1], px[1][1])                # północ u góry
        self.assertGreater(px[2][0], px[1][0])                # wschód po prawej
        self.assertTrue(all(9 <= x <= 391 and 9 <= y <= 191 for x, y in px), px)

    def test_one_place_and_nothing(self):
        self.assertEqual(project([[(1.0, 2.0), (1.0, 2.0)], []], 100, 50, 5), [[(50, 25)], []])
        self.assertEqual(project([[], []], 100, 50, 5), [[], []])


class PreviewTest(TempCase):
    def rides(self, *starts: int) -> list[MergeRide]:
        out = []
        for n, at in enumerate(starts):
            p = self.acts / f"p{n}.fit"
            p.write_bytes(fit(600, start=START + at))
            s = read_summary(p.read_bytes())
            out.append(MergeRide("x", "", "", s.place(), 600, False, (s.lat, s.lon), p))
        return out

    def result(self, rides, *jobs):
        pv = Preview(rides)
        self.addCleanup(pv.close)
        kind, tracks = pv.out.get(timeout=20)
        self.assertEqual(kind, "tracks")
        for j in jobs:
            pv.ask(j)
        while True:
            _, job, m = pv.out.get(timeout=20)
            if job == jobs[-1]:
                return tracks, m

    def test_same_as_real_merge(self):
        rides = self.rides(0, 700, 1400)
        tracks, m = self.result(rides, (0, 1, 2), (0, 2))
        self.assertEqual([len(t) for t in tracks], [601] * 3)
        self.assertEqual(m, Merged(read_summary(merge_fit([rides[i].path.read_bytes() for i in (0, 2)]).data)))
        self.assertEqual(dict(stats_rows(m))["Z przerwami"], "0:33:20")

    def test_overlap_is_explained(self):
        _, m = self.result(self.rides(0, 300), (0, 1))
        self.assertIn("nakładają się", m.error)

    def test_missing_file(self):
        rides = self.rides(0, 700)
        rides[1].path.unlink()
        tracks, m = self.result(rides, (0, 1))
        self.assertEqual((len(tracks[0]), tracks[1], m.summary), (601, [], None))
        self.assertTrue(m.error)

    def test_far_ride_has_no_track_after_merge(self):
        """Mapka pomija dokładnie te jazdy, które tracą trasę w scalonym pliku."""
        from fit_merge import ride_track
        at = {n: (la, lo) for n, la, lo in ZWIFT_WORLDS}
        base, far = at["Watopia"], at["Londyn"]
        a, b = fit(600), shifted(fit(300), 700, far[0] - base[0], far[1] - base[1])
        self.assertEqual(ride_track(merge_fit([a, b]).data), ride_track(a))


class MergeDialogTest(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(f"bez ekranu: {e}")
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        self.root.ui = {"bg": "#1c1c1c", "scale": 1.0}

    def dialog(self, send=True, in_garmin=(True, False, True)):
        rides = [MergeRide(n, "12:00", "0:10:00", w, s, g) for (n, w, s), g in zip(
            (("Krótka", "Watopia", 600), ("Długa", "Szkocja", 1800), ("Średnia", "Watopia", 900)), in_garmin)]
        with mock.patch.object(MergeDialog, "show"), mock.patch("dialogs.Preview") as pv:
            pv.return_value.out = queue.SimpleQueue()
            return MergeDialog(self.root, "Treningi", rides, send, True, True)

    def test_results_of_old_choice_are_ignored(self):
        d = self.dialog()
        out = d.preview.out
        self.toggle(d, 1)
        out.put(("tracks", [[], [], []]))
        out.put(("merged", (0, 1, 2), Merged(FitSummary(distance_m=9000))))
        d._poll()
        self.assertEqual(d.stats[0].cget("text"), "…")
        out.put(("merged", (0, 2), Merged(FitSummary(distance_m=5000))))
        d._poll()
        self.assertEqual(d.stats[0].cget("text"), "5.00 km")

    def test_impossible_merge_blocks_button(self):
        d = self.dialog()
        d._show_stats(Merged(error="nie da się"))
        d._ok()
        self.assertIsNone(d.result)
        self.toggle(d, 1)
        self.assertEqual((str(d.btn_ok.cget("state")), d.lbl_error.cget("text")), ("normal", ""))

    def toggle(self, d, i):
        d.var_rides[i].set(not d.var_rides[i].get())
        d._on_rides()

    def test_all_chosen_at_start(self):
        d = self.dialog()
        d._ok()
        self.assertEqual(d.result, ([0, 1, 2], "Długa", True, True))

    def test_only_one_world(self):
        d = self.dialog()
        self.toggle(d, 1)
        self.assertEqual(d.e_name.get(), "Średnia")          # najdłuższa z wybranych
        self.assertIn("2 z 3", d.lbl_count.cget("text"))
        d._ok()
        self.assertEqual(d.result, ([0, 2], "Średnia", True, True))

    def test_own_name_stays(self):
        d = self.dialog()
        d.e_name.delete(0, "end")
        d.e_name.insert(0, "Moja")
        self.toggle(d, 1)
        d._ok()
        self.assertEqual(d.result[1], "Moja")

    def test_one_ride_is_not_enough(self):
        d = self.dialog()
        self.toggle(d, 0)
        self.toggle(d, 1)
        self.assertEqual(str(d.btn_ok.cget("state")), "disabled")
        d._ok()                                               # Enter
        self.assertIsNone(d.result)
        self.toggle(d, 0)
        self.assertEqual(str(d.btn_ok.cget("state")), "normal")

    def test_nothing_to_delete_without_chosen_ride_in_garmin(self):
        d = self.dialog(in_garmin=(False, True, False))
        self.assertIn("1", d.chk_remove.cget("text"))
        self.toggle(d, 1)
        self.assertEqual(str(d.chk_remove.cget("state")), "disabled")
        d._ok()
        self.assertFalse(d.result[2])

    def test_save_only(self):
        d = self.dialog(send=False)
        self.assertIsNone(d.chk_remove)
        d._ok()
        self.assertEqual(d.result[2:], (False, False))


if __name__ == "__main__":
    unittest.main()
