"""Cofanie zmian nazw i podmian (undo.py) — na atrapie Garmina."""

import io
import json
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import switcher as sw  # noqa: E402
import undo  # noqa: E402
from garmin_upload import ActivityNotFound, GarminError  # noqa: E402
from renames import RenameLog  # noqa: E402
from tests.test_switcher import SAMPLE  # noqa: E402


class FakeNames:
    def __init__(self, names: dict[int, str]):
        self.names, self.calls = dict(names), []

    def activity_name(self, aid):
        if aid not in self.names:
            raise ActivityNotFound("brak")
        return self.names[aid]

    def rename(self, aid, title):
        self.calls.append((aid, title))
        self.names[aid] = title


class NamesUndoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_changes_listed_newest_first_without_undone(self):
        data = {"1": {"old": "Bieg", "new": "Poranny", "source": "Strava", "at": "2026-12-01T10:00:00"},
                "2": {"old": "Jazda", "new": "Wieczorna", "source": "Strava", "at": "2026-12-02T10:00:00"},
                "3": {"old": "A", "new": "B", "source": "Strava", "at": "2026-12-03T10:00:00", "undone": "x"},
                "4": {"old": "Same", "new": "Same", "source": "Strava", "at": "2026-12-04T10:00:00"}}
        self.assertEqual([c.id for c in undo.name_changes(data)], [2, 1])

    def test_revert_only_when_name_is_ours(self):
        gw = FakeNames({1: "Poranny", 2: "Zmieniona ręcznie", 3: "Bieg"})
        mk = lambda i, old, new: undo.NameChange(i, old, new, "Strava", "2026-12-01T10:00:00")  # noqa: E731
        self.assertEqual(undo.revert_name(gw, mk(1, "Bieg", "Poranny")), undo.RESTORED)
        self.assertEqual(undo.revert_name(gw, mk(2, "Bieg", "Poranny")), undo.CHANGED)
        self.assertEqual(undo.revert_name(gw, mk(3, "Bieg", "Poranny")), undo.ALREADY)
        self.assertEqual(undo.revert_name(gw, mk(9, "Bieg", "Poranny")), undo.MISSING)
        self.assertEqual(gw.calls, [(1, "Bieg")])

    def test_rename_log_undone_flag_cleared_by_new_rename(self):
        log = RenameLog(self.tmp / "renames.json")
        log.record(5, "Bieg", "Poranny", "Strava")
        log.mark_undone(5)
        log.flush()
        self.assertEqual(RenameLog(self.tmp / "renames.json").undone_ids(), {5})
        log.record(5, "Bieg", "Poranny", "Strava")
        self.assertEqual(log.undone_ids(), set())
        self.assertEqual(log.data["5"]["old"], "Bieg")


class FakeGarmin:
    def __init__(self, ids=(900, 901), find_id=None, gone=()):
        self.calls, self.ids, self.find_id, self.gone = [], list(ids), find_id, set(gone)

    def send(self, path, mode):
        self.calls.append(("send", Path(path).suffix, mode))
        aid = self.ids.pop(0) if self.ids else None
        return f"https://connect.garmin.com/modern/activity/{aid}" if aid else "wysłano"

    def find_new(self, start, exclude):
        self.calls.append(("find",))
        return self.find_id

    def rename(self, aid, title):
        self.calls.append(("rename", aid, title))

    def delete(self, aid):
        self.calls.append(("delete", aid))
        if aid in self.gone:
            raise ActivityNotFound("brak")


@unittest.skipUnless(SAMPLE, "brak pliku FIT ze Zwifta do testu")
class SwitchUndoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.bak = self.tmp / "bak"
        self.bak.mkdir()
        self.journal = sw.Journal(self.tmp / "journal.json")
        self.logs = []

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def add_backup(self, old_id: int, name: str) -> Path:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(f"{old_id}_ACTIVITY.fit", SAMPLE.read_bytes())
        p = self.bak / f"2026-12-17_16-07_{old_id}_{name}.zip"
        p.write_bytes(buf.getvalue())
        p.with_suffix(".json").write_text(json.dumps({"activityId": old_id, "activityName": name,
                                                      "startTimeGMT": "2026-12-17 15:07:13"}), encoding="utf-8")
        return p

    def make(self, backups, new_ids, key="2026-12-17-16-07-13.fit"):
        self.journal.update(key, backups=[str(p) for p in backups], new_ids=new_ids,
                            deleted=[111], state="done")
        return [c for c in undo.switch_changes(self.journal.data) if c.key == key][0]

    def test_listed_with_names_from_backup(self):
        c = self.make([self.add_backup(111, "Kolarstwo w pomieszczeniu")], {"a.fit": 555})
        self.assertTrue(c.can_undo)
        self.assertEqual((c.backups[0].old_id, c.backups[0].name), (111, "Kolarstwo w pomieszczeniu"))
        self.assertEqual(c.new_ids, {"a.fit": 555})

    def test_order_restore_rename_then_delete_ours(self):
        c = self.make([self.add_backup(111, "Trening")], {"a.fit": 555, "b.fit": 556})
        gw = FakeGarmin()
        self.assertEqual(undo.undo_switch(c, gw, self.journal, self.tmp / "out", self.logs.append), [900])
        self.assertEqual(gw.calls, [("send", ".fit", "import"), ("rename", 900, "Trening"),
                                    ("delete", 555), ("delete", 556)])
        self.assertEqual(self.journal.undone_keys(), {c.key})
        self.assertEqual(undo.switch_changes(self.journal.data), [])      # nie do cofnięcia drugi raz
        self.assertEqual(list((self.tmp / "out").glob("*")), [])          # plik tymczasowy usunięty

    def test_not_confirmed_keeps_zwift_activities(self):
        c = self.make([self.add_backup(111, "Trening")], {"a.fit": 555})
        gw = FakeGarmin(ids=(), find_id=None)
        with self.assertRaises(GarminError):
            undo.undo_switch(c, gw, self.journal, self.tmp / "out", self.logs.append)
        self.assertFalse(any(x[0] == "delete" for x in gw.calls))
        self.assertEqual(self.journal.get(c.key)["state"], "done")

    def test_resume_after_interruption(self):
        c = self.make([self.add_backup(111, "Trening"), self.add_backup(112, "Drugi")], {"a.fit": 555})
        gw = FakeGarmin(ids=(900,), find_id=None)       # druga kopia nie dostaje ID → przerwanie
        with self.assertRaises(GarminError):
            undo.undo_switch(c, gw, self.journal, self.tmp / "out", self.logs.append)
        gw2 = FakeGarmin(ids=(901,))
        undo.undo_switch(c, gw2, self.journal, self.tmp / "out", self.logs.append)
        self.assertEqual([x for x in gw2.calls if x[0] == "send"], [("send", ".fit", "import")])
        self.assertEqual(self.journal.get(c.key)["restored"], {c.backups[0].path.name: 900,
                                                                c.backups[1].path.name: 901})

    def test_missing_backup_blocks_undo(self):
        p = self.add_backup(111, "Trening")
        c = self.make([p], {"a.fit": 555})
        p.unlink()
        c = undo.switch_changes(self.journal.data)[0]
        self.assertFalse(c.can_undo)
        gw = FakeGarmin()
        with self.assertRaises(GarminError):
            undo.undo_switch(c, gw, self.journal, self.tmp / "out", self.logs.append)
        self.assertEqual(gw.calls, [])

    def test_already_deleted_zwift_activity_is_fine(self):
        c = self.make([self.add_backup(111, "Trening")], {"a.fit": 555})
        undo.undo_switch(c, FakeGarmin(gone={555}), self.journal, self.tmp / "out", self.logs.append)
        self.assertEqual(self.journal.get(c.key)["state"], sw.UNDONE)


if __name__ == "__main__":
    unittest.main()
