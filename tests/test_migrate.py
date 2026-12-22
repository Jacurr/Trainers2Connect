"""Testy przejścia ze starej nazwy (Zwift2Garmin): foldery, ścieżki w plikach i autostart — na folderach tymczasowych."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import background  # noqa: E402
import migrate  # noqa: E402
import settings as cfg  # noqa: E402


class MigrateData(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.docs, self.docs2 = self.home / "Documents", self.home / "Dokumenty"
        self.old, self.new = self.home / ".zwift2garmin", self.home / ".trainers2connect"
        for p in (self.docs / "Zwift2Garmin" / "Feed Zwifta", self.docs2 / "Zwift2Garmin" / "Kopie aktywności", self.old):
            p.mkdir(parents=True)
        (self.docs / "Zwift2Garmin" / "Feed Zwifta" / "a.fit").write_bytes(b"A")
        (self.docs2 / "Zwift2Garmin" / "Kopie aktywności" / "b.zip").write_bytes(b"B")
        for target, name, value in ((migrate, "OLD_APP_DIR", self.old), (cfg, "APP_DIR", self.new),
                                    (cfg, "CONFIG_PATH", self.new / "config.json"),
                                    (cfg, "documents_dir", lambda: self.docs), (Path, "home", lambda: self.home)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def write(self, name, data):
        (self.old / name).write_text(json.dumps(data), encoding="utf-8")

    def read(self, name):
        return json.loads((self.new / name).read_text(encoding="utf-8"))

    def fill(self):
        self.write("config.json", {"feed_dir": str(self.docs / "Zwift2Garmin" / "Feed Zwifta"), "language": "pl",
                                   "output_dir": str(self.docs2 / "Zwift2Garmin"), "activities_dir": "C:\\Zwift"})
        self.write("history.json", {"k": {"path": str(self.docs / "Zwift2Garmin" / "Feed Zwifta" / "a.fit")}})
        self.write("summary_cache.json", {str(self.docs / "Zwift2Garmin" / "Feed Zwifta" / "a.fit"): [1, 2]})
        self.write("journal.json", {"j": {"backups": [str(self.docs2 / "Zwift2Garmin" / "Kopie aktywności" / "b.zip"),
                                                      str(self.docs2 / "Zwift2GarminSwitcher" / "c.zip")]}})
        self.write("garmin_tokens.json", {"t": str(self.docs / "Zwift2Garmin")})

    def check_moved(self):
        self.assertFalse(self.old.exists())
        self.assertFalse((self.docs / "Zwift2Garmin").exists())
        fit = self.docs / "Trainers2Connect" / "Feed Zwifta" / "a.fit"
        self.assertEqual(fit.read_bytes(), b"A")
        self.assertEqual(self.read("config.json")["feed_dir"], str(fit.parent))
        self.assertEqual(self.read("config.json")["output_dir"], str(self.docs2 / "Trainers2Connect"))
        self.assertEqual(self.read("config.json")["activities_dir"], "C:\\Zwift")
        self.assertEqual(self.read("history.json")["k"]["path"], str(fit))
        self.assertEqual(list(self.read("summary_cache.json")), [str(fit)])
        first, second = self.read("journal.json")["j"]["backups"]
        self.assertEqual(Path(first).read_bytes(), b"B")
        self.assertIn("Zwift2GarminSwitcher", second)          # dawna osobna aplikacja — jej kopii nie ruszamy

    def test_moves_everything(self):
        self.fill()
        tokens = (self.old / "garmin_tokens.json").read_bytes()
        self.assertTrue(migrate.needed())
        migrate.run()
        self.check_moved()
        self.assertEqual((self.new / "garmin_tokens.json").read_bytes(), tokens)
        self.assertFalse(migrate.needed())
        self.assertEqual(migrate.run(), [])

    def test_finishes_after_interruption(self):
        self.fill()
        with mock.patch.object(migrate, "_write", side_effect=OSError("dysk")):
            self.assertRaises(OSError, migrate.run)
        self.assertTrue(migrate.needed())
        migrate.run()
        self.check_moved()

    def test_leaves_folder_when_new_one_has_files(self):
        self.fill()
        (self.docs / "Trainers2Connect").mkdir()
        (self.docs / "Trainers2Connect" / "x.txt").write_text("x")
        migrate.run()
        self.assertTrue((self.docs / "Zwift2Garmin" / "Feed Zwifta" / "a.fit").exists())
        self.assertEqual(self.read("config.json")["feed_dir"], str(self.docs / "Zwift2Garmin" / "Feed Zwifta"))
        self.assertEqual(self.read("config.json")["output_dir"], str(self.docs2 / "Trainers2Connect"))

    def test_login_without_settings(self):
        self.write("garmin_tokens.json", {"t": 1})
        self.assertTrue(migrate.needed())
        migrate.run()
        self.assertEqual(self.read("garmin_tokens.json"), {"t": 1})
        self.assertTrue((self.docs / "Trainers2Connect" / "Feed Zwifta" / "a.fit").exists())

    def test_damaged_settings_do_not_block_start(self):
        for text in ('{"feed_dir": "C:', "[]", ""):
            with self.subTest(text):
                self.fill()
                (self.old / "config.json").write_text(text, encoding="utf-8")
                migrate.run()
                self.assertFalse(migrate.needed())
                self.assertTrue((self.docs / "Trainers2Connect" / "Feed Zwifta" / "a.fit").exists())
                self.assertIn("k", self.read("history.json"))
                self.assertEqual(cfg.Settings.load().language, cfg.Settings().language)
                for p in (self.new, self.docs / "Trainers2Connect"):
                    shutil.rmtree(p)
                (self.docs / "Zwift2Garmin" / "Feed Zwifta").mkdir(parents=True)
                (self.docs / "Zwift2Garmin" / "Feed Zwifta" / "a.fit").write_bytes(b"A")
                self.old.mkdir()

    def test_damaged_settings_keep_folder_left_under_old_name(self):
        self.fill()
        (self.old / "config.json").write_text("{", encoding="utf-8")
        (self.docs / "Trainers2Connect").mkdir()
        (self.docs / "Trainers2Connect" / "x.txt").write_text("x")
        migrate.run()
        self.assertEqual(self.read("config.json")["feed_dir"], str(self.docs / "Zwift2Garmin" / "Feed Zwifta"))

    def test_new_settings_are_not_overwritten(self):
        self.fill()
        self.new.mkdir()
        (self.new / "config.json").write_text("{}")
        self.assertFalse(migrate.needed())
        self.assertEqual(migrate.run(), [])
        self.assertTrue((self.old / "config.json").exists())


class MigrateAutostart(unittest.TestCase):
    def run_with(self, old, new=None, blocked=False):
        values = {background.OLD_APP_ID: old, background.APP_ID: new}
        with mock.patch.object(background, "autostart_command", side_effect=lambda n=background.APP_ID: values[n]), \
                mock.patch.object(background, "autostart_blocked_by_windows", return_value=blocked), \
                mock.patch.object(background, "set_autostart") as setter, \
                mock.patch("winreg.OpenKey"), mock.patch("winreg.DeleteValue") as delete:
            background.migrate_autostart()
        return setter, delete

    def test_old_program_is_replaced_by_this_copy(self):
        setter, delete = self.run_with('"C:\\Nie ma\\Zwift2Garmin.exe" --tray')
        setter.assert_called_once_with(True, None)
        self.assertEqual(delete.call_args.args[1], "Zwift2Garmin")

    def test_existing_other_copy_keeps_its_command(self):
        cmd = f'"{sys.executable}" --tray'
        setter, _ = self.run_with(cmd)
        setter.assert_called_once_with(True, cmd)

    def test_nothing_to_do_or_blocked(self):
        setter, delete = self.run_with(None)
        self.assertFalse(setter.called or delete.called)
        setter, delete = self.run_with('"C:\\Nie ma\\Zwift2Garmin.exe"', blocked=True)
        self.assertFalse(setter.called)
        self.assertTrue(delete.called)


if __name__ == "__main__":
    unittest.main()
