"""Foldery treningów (nowy i stary adres), przejęcie dawnych ustawień i sortowanie list."""

import json
import sys
import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import ttk
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import library  # noqa: E402
import settings as cfg  # noqa: E402
from fit_signature import FitSummary  # noqa: E402
from ui_common import ColumnSorter, text_key  # noqa: E402


class SettingsTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.new, self.old = self.dir / "new", self.dir / "old"
        self.new.mkdir()
        self.old.mkdir()
        for name, value in (("CONFIG_PATH", self.dir / "config.json"), ("APP_DIR", self.dir),
                            ("default_activities_dir", lambda: str(self.new)),
                            ("default_old_activities_dir", lambda: str(self.old))):
            p = mock.patch.object(cfg, name, value)
            p.start()
            self.addCleanup(p.stop)

    def load(self, **data):
        data.setdefault("old_activities_dir", str(self.old))
        cfg.CONFIG_PATH.write_text(json.dumps(data), encoding="utf-8")
        return cfg.Settings.load()

    def test_single_folder_settings_are_taken_over(self):
        self.assertEqual(self.load(activities_dir=str(self.new)).source_dirs(), [self.new])
        s = self.load(activities_dir=str(self.old))
        self.assertEqual((s.source_dirs(), s.activities_dir), ([self.old], str(self.new)))
        own = self.dir / "own"
        self.assertEqual(self.load(activities_dir=str(own)).source_dirs(), [own])

    def test_choice_is_saved(self):
        s = self.load(activities_dir=str(self.new))
        s.use_old_activities_dir, s.feed_days = True, 365
        s.save()
        s = cfg.Settings.load()
        self.assertEqual((s.source_dirs(), s.feed_days), ([self.new, self.old], 365))
        s.use_activities_dir = False
        self.assertEqual(s.source_dirs(), [self.old])
        s.fit_source = "feed"
        self.assertEqual(s.source_dirs(), [Path(s.feed_dir)])

    def test_same_folder_twice_counts_once(self):
        s = self.load(activities_dir=str(self.new), old_activities_dir=str(self.new), use_activities_dir=True,
                      use_old_activities_dir=True)
        self.assertEqual(s.source_dirs(), [self.new])

    def test_old_folder_found_when_documents_point_elsewhere(self):
        mock.patch.stopall()
        real = self.dir / "Dokumenty" / "Zwift" / "Activities"
        real.mkdir(parents=True)
        with mock.patch.object(cfg.Path, "home", return_value=self.dir), \
                mock.patch.object(cfg, "documents_dir", return_value=self.dir / "Documents"):
            self.assertEqual(ORIG_OLD(), str(real))


ORIG_OLD = cfg.default_old_activities_dir


class ScanTest(unittest.TestCase):
    def test_two_folders_without_duplicates(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d) / "a", Path(d) / "b"
            a.mkdir()
            b.mkdir()
            (a / "2026-05-01-10-00-00.fit").write_bytes(b"x" * 10)
            (b / "2026-05-01-10-00-00.fit").write_bytes(b"x" * 20)
            (b / "2020-01-01-10-00-00.fit").write_bytes(b"x" * 10)
            missing = []
            with mock.patch.object(library, "read_summary", return_value=FitSummary(elapsed_s=3600)):
                found = library.scan_folders([a, b, Path(d) / "c"], library.SummaryCache(Path(d) / "s.json"),
                                             on_missing=missing.append)
            self.assertEqual([(e.path.parent.name, e.path.name[:4]) for e in found], [("b", "2026"), ("b", "2020")])
            self.assertEqual(len(missing), 1)


class SorterTest(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(str(e))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.data = {"a": (10.0, "Łódź"), "b": (9.5, "Zwift"), "c": (None, ""), "d": (100.0, "lato")}
        self.tree = ttk.Treeview(self.root, columns=("dist", "name"))
        self.tree.heading("dist", text="Dystans")
        self.fill()
        self.sorter = ColumnSorter(self.tree, lambda k, c: self.data[k][0] if c == "dist" else text_key(self.data[k][1]))

    def fill(self):
        self.tree.delete(*self.tree.get_children())
        for k in self.data:
            self.tree.insert("", "end", iid=k, tags=("done",))

    def order(self):
        return "".join(self.tree.get_children())

    def test_numbers_both_ways_empty_last(self):
        self.sorter.click("dist")
        self.assertEqual(self.order(), "badc")
        self.assertIn("▲", self.tree.heading("dist", "text"))
        self.sorter.click("dist")
        self.assertEqual(self.order(), "dabc")
        self.assertEqual([self.tree.item(k, "tags") for k in "da"], [("done",), ("done", "alt")])

    def test_polish_text_and_refill_keeps_order(self):
        self.sorter.click("name")
        self.assertEqual(self.order(), "dabc")
        self.fill()
        self.sorter.apply()
        self.assertEqual(self.order(), "dabc")
        self.assertEqual(self.tree.heading("dist", "text"), "Dystans")


if __name__ == "__main__":
    unittest.main()
