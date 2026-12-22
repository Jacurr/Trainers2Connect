"""Folder na przetworzone pliki i kopie zapasowe: podfoldery, dawne ustawienia, kopia nazw, szukanie kopii."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import settings as cfg  # noqa: E402
import undo  # noqa: E402
from renames import RenameLog  # noqa: E402


class TmpTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)


class FoldersTest(TmpTest):
    def test_subfolders_and_old_settings(self):
        out = self.dir / "Trainers2Connect"
        with mock.patch.multiple(cfg, APP_DIR=self.dir, CONFIG_PATH=self.dir / "config.json"):
            cfg.CONFIG_PATH.write_text(json.dumps({"output_dir": str(out), "switch_backup_dir": "X:\\dawny"}),
                                       encoding="utf-8")
            s = cfg.Settings.load()
            s.make_output_dirs()
            s.save()
            self.assertNotIn("switch_backup_dir", json.loads(cfg.CONFIG_PATH.read_text(encoding="utf-8")))
        self.assertEqual({p.name for p in out.iterdir()}, {"Przetworzone pliki", "Kopie aktywności", "Kopie nazw"})
        self.assertEqual((s.processed_dir, s.activity_backup_dir, s.names_backup_path),
                         (out / "Przetworzone pliki", out / "Kopie aktywności", out / "Kopie nazw" / "renames.json"))


class FindBackupTest(TmpTest):
    def changes(self, *folders):
        rec = {"state": "done", "deleted": [111], "new_ids": {"a.fit": 555},
               "backups": [str(self.dir / "OneDrive" / "2026-12-17_16-07_111_Trening.zip")]}
        return undo.switch_changes({"a.fit": rec}, folders)[0]

    def test_moved_backup_is_found_by_name(self):
        moved = self.dir / "nowy"
        moved.mkdir()
        self.assertFalse(self.changes(moved).can_undo)
        p = moved / "2026-12-17_16-07_111_Trening.zip"
        p.write_bytes(b"x")
        self.assertFalse(self.changes().can_undo)                       # bez folderów: tylko zapisana ścieżka
        c = self.changes(self.dir / "brak", moved)
        self.assertTrue(c.can_undo)
        self.assertEqual([b.path for b in c.backups], [p])


class NamesCopyTest(TmpTest):
    def test_copy_follows_log_and_restores_it(self):
        main, copy = self.dir / "app" / "renames.json", self.dir / "Kopie nazw" / "renames.json"
        log = RenameLog(main, copy)
        self.assertFalse(copy.exists())                                  # nic nie zmieniono — nie ma czego kopiować
        log.record(5, "Bieg", "Poranny", "Strava")
        log.flush()
        self.assertEqual(copy.read_bytes(), main.read_bytes())
        for broken in (main.unlink, lambda: main.write_text("{uszkodzony", encoding="utf-8")):
            broken()
            self.assertEqual(RenameLog(main, copy).data["5"]["old"], "Bieg")

    def test_existing_names_are_copied_at_once(self):
        main = self.dir / "renames.json"
        first = RenameLog(main)
        first.record(5, "Bieg", "Poranny", "Strava")
        first.flush()
        log = RenameLog(main, self.dir / "a" / "renames.json")
        log.set_copy(self.dir / "b" / "renames.json")
        for d in "ab":
            self.assertEqual((self.dir / d / "renames.json").read_bytes(), main.read_bytes())

    def test_copy_error_does_not_stop_renaming(self):
        (self.dir / "plik").write_text("x")
        log = RenameLog(self.dir / "renames.json", self.dir / "plik" / "renames.json")    # folder nie do utworzenia
        log.record(5, "Bieg", "Poranny", "Strava")
        log.flush()
        self.assertIn("5", RenameLog(self.dir / "renames.json").data)


if __name__ == "__main__":
    unittest.main()
