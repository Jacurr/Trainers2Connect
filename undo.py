"""Cofanie zmian w Garmin Connect (logika bez okna — do testów).

  • nazwy  — renames.json ma starą nazwę każdej zmienionej aktywności; cofnięcie przywraca ją, ale tylko
             gdy w Garminie nadal jest nazwa nadana przez aplikację (ręcznej zmiany nie ruszamy).
             Cofnięta aktywność dostaje w renames.json znacznik „undone” — automatyczne nazwy ją
             pomijają, a okno „Nazwy ze Stravy” pokazuje ją niezaznaczoną.
  • podmiana — dziennik (journal.json) ma kopie usuniętych aktywności (ZIP z Garmina) i ID nowych
             aktywności ze Zwifta. Cofnięcie: każda kopia wraca do Garmina jako import (bez wysyłki do
             Stravy), dostaje dawną nazwę, a dopiero gdy wszystkie wróciły — aktywności ze Zwifta są
             usuwane. Jazda dostaje w dzienniku stan „undone” i okno podmiany samo jej nie proponuje.

Te same kopie służą do dołączenia danych z zegarka do jazd podmienionych bez nich (saved_recordings).
"""

from __future__ import annotations

import json
import re
import zipfile
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

from fit_signature import FitError, read_summary
from garmin_upload import ActivityNotFound, DuplicateActivity, GarminError, activity_id_from
from i18n import tr
from switcher import UNDONE, SavedRecording, fit_from_backup


# ----------------------------------------------------------------- nazwy
@dataclass
class NameChange:
    id: int
    old: str
    new: str
    source: str
    at: str                       # kiedy zmieniono (ISO)

    @property
    def day(self) -> str:
        return self.at[:10]


def name_changes(log_data: dict) -> list[NameChange]:
    """Zmiany nazw z renames.json, które można cofnąć (najnowsze najpierw)."""
    out = []
    for k, r in (log_data or {}).items():
        if not k.isdigit() or not isinstance(r, dict) or r.get(UNDONE):
            continue
        old, new = str(r.get("old") or ""), str(r.get("new") or "")
        if old and new and old != new:
            out.append(NameChange(int(k), old, new, str(r.get("source") or ""), str(r.get("at") or "")))
    out.sort(key=lambda c: (c.at, c.id), reverse=True)
    return out


# wyniki revert_name
RESTORED, CHANGED, ALREADY, MISSING = "restored", "changed", "already", "missing"


def revert_name(gw, c: NameChange) -> str:
    """Przywraca starą nazwę jednej aktywności. gw: activity_name(id), rename(id, nazwa)."""
    try:
        current = gw.activity_name(c.id)
    except ActivityNotFound:
        return MISSING
    if current == c.old:
        return ALREADY
    if current != c.new:
        return CHANGED                       # ktoś zmienił nazwę po nas — nie ruszamy
    gw.rename(c.id, c.old)
    return RESTORED


# ----------------------------------------------------------------- podmiana
_ID_IN_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}_(\d+)_")


@dataclass
class Backup:
    path: Path
    old_id: int | None
    name: str                     # nazwa aktywności przed usunięciem (z pliku .json obok kopii)
    start: float | None = None    # z metadanych kopii (GMT); dokładny start czyta się z pliku FIT


@dataclass
class SwitchChange:
    key: str                      # klucz w dzienniku (nazwa pierwszego pliku Zwifta)
    at: str
    backups: list[Backup]
    new_ids: dict[str, int]       # plik Zwifta → nasza aktywność do usunięcia
    missing: list[str] = field(default_factory=list)   # kopie, których nie ma na dysku

    @property
    def can_undo(self) -> bool:
        return bool(self.backups) and not self.missing

    @property
    def start(self) -> float | None:
        starts = [b.start for b in self.backups if b.start]
        return min(starts) if starts else None


def _gmt(value) -> float | None:
    if not value:
        return None
    try:
        from datetime import timezone
        return datetime.fromisoformat(str(value).replace(" ", "T")).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def _backup_info(p: Path) -> Backup:
    m = _ID_IN_NAME.match(p.name)
    meta = {}
    try:
        meta = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    old_id = meta.get("activityId") or (int(m.group(1)) if m else None)
    name = str(meta.get("activityName") or "")
    return Backup(p, int(old_id) if old_id else None, name, _gmt(meta.get("startTimeGMT")))


def _find_backup(p: Path, folders: Iterable[Path]) -> Path | None:
    """Kopia pod ścieżką z dziennika albo — po przeniesieniu folderu — plik o tej samej nazwie w `folders`
    (nazwa zawiera ID aktywności, więc nie da się pomylić kopii)."""
    return next((q for q in (p, *(d / p.name for d in folders)) if q.is_file()), None)


def switch_changes(journal_data: dict, folders: Iterable[Path] = ()) -> list[SwitchChange]:
    """Zakończone podmiany z dziennika, z kopiami usuniętych aktywności (najnowsze jazdy najpierw).
    folders — gdzie szukać kopii, których nie ma pod zapisaną ścieżką."""
    folders = [d for d in dict.fromkeys(folders) if d.is_dir()]
    out = []
    for key, r in (journal_data or {}).items():
        if key.startswith("_") or not isinstance(r, dict) or r.get("state") != "done":
            continue
        paths = [Path(p) for p in r.get("backups") or []]
        if not paths or not r.get("deleted"):
            continue
        new_ids = {k: int(v) for k, v in (r.get("new_ids") or {}).items()}
        if not new_ids and r.get("new_id"):
            new_ids = {key: int(r["new_id"])}
        backups, missing = [], []
        for p in paths:
            found = _find_backup(p, folders)
            if found:
                backups.append(_backup_info(found))
            else:
                missing.append(str(p))
        out.append(SwitchChange(key, str(r.get("at") or ""), backups, new_ids, missing))
    out.sort(key=lambda c: (c.start or 0, c.key), reverse=True)
    return out


def saved_recordings(journal_data: dict, folders: Iterable[Path], date_from: date, date_to: date) -> list[SavedRecording]:
    """Aktywności usunięte przy podmianach z tego okresu, odczytane z kopii. Dokładny czas jest w pliku FIT, a rodzaj
    aktywności w metadanych obok niego. Kopii, której nie da się odczytać, nie bierzemy."""
    day, out = timedelta(days=1), []
    for c in switch_changes(journal_data, folders):
        for b in c.backups:
            if b.start and not date_from - day <= datetime.fromtimestamp(b.start).date() <= date_to + day:
                continue
            try:
                s = read_summary(fit_from_backup(b.path.read_bytes()))
                kind = (json.loads(b.path.with_suffix(".json").read_text(encoding="utf-8")).get("activityType") or {}).get("typeKey")
            except (OSError, ValueError, AttributeError, zipfile.BadZipFile, FitError, GarminError):
                continue
            if s.start and s.elapsed_s:
                out.append(SavedRecording(b.old_id or 0, b.name, str(kind or ""), s.start, s.start + s.elapsed_s,
                                          manufacturer="GARMIN" if s.manufacturer == 1 else "", backup=b.path, record=c.key,
                                          covers=frozenset(k.lower() for k in c.new_ids)))
    return out


def undo_switch(c: SwitchChange, gw, journal, out_dir: Path, log: Callable[[str], None],
                step: Callable[[str], None] = lambda s: None) -> list[int]:
    """Cofa jedną podmianę: kopie wracają do Garmina (import), dostają dawne nazwy; dopiero gdy wszystkie
    wróciły, usuwa aktywności ze Zwifta. Kroki zapisują się w dzienniku — po przerwaniu kończy od miejsca
    przerwania. Zwraca ID przywróconych aktywności.

    gw — GarminUploader (albo atrapa): send, find_new, rename, delete."""
    if c.missing:
        raise GarminError(tr("brak kopii na dysku: {path} — nic nie zmieniono").format(path=c.missing[0]))
    rec = journal.get(c.key)
    restored: dict[str, int] = {k: int(v) for k, v in (rec.get("restored") or {}).items()}
    ours = set(c.new_ids.values())
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. każda kopia z powrotem do Garmina
    for n, b in enumerate(c.backups, 1):
        bkey = b.path.name
        if bkey in restored:
            continue
        part = f" ({n}/{len(c.backups)})" if len(c.backups) > 1 else ""
        step(tr("przywracanie{part}…").format(part=part))
        fit = fit_from_backup(b.path.read_bytes())
        start = read_summary(fit).start or b.start
        tmp = out_dir / f"{b.path.stem}_przywrocona.fit"
        tmp.write_bytes(fit)
        new_id = None
        try:
            new_id = activity_id_from(gw.send(tmp, "import"))
        except DuplicateActivity:
            log(tr("  {name}: Garmin — ta aktywność już jest, szukam jej").format(name=b.path.name))
        exclude = ours | set(restored.values())
        if new_id is None or new_id in exclude:
            step(tr("szukam przywróconej aktywności{part}…").format(part=part))
            new_id = gw.find_new(start, exclude) if start else None
        if new_id is None:
            raise GarminError(tr("Garmin nie potwierdził przywróconej aktywności z kopii {name} — podmienione "
                                 "aktywności zostają nietknięte.").format(name=b.path.name))
        restored[bkey] = int(new_id)
        journal.update(c.key, restored=dict(restored))
        log(tr("  przywrócono {name}: aktywność {new_id}").format(name=b.path.name, new_id=new_id))
        if b.name:
            step(tr("nadawanie nazwy{part}…").format(part=part))
            try:
                gw.rename(int(new_id), b.name)
            except GarminError as ex:
                log(tr("  nie udało się nadać nazwy ({ex})").format(ex=ex))
        try:
            tmp.unlink()
        except OSError:
            pass

    # 2. usunięcie aktywności ze Zwifta — dopiero teraz
    done_del = set(rec.get("undo_deleted") or [])
    for aid in sorted(ours - done_del):
        step(tr("usuwanie podmienionej aktywności…"))
        try:
            gw.delete(aid)
            log(tr("  usunięto podmienioną aktywność: {id}").format(id=aid))
        except ActivityNotFound:
            log(tr("  aktywności {id} już nie ma w Garminie").format(id=aid))
        journal.update(c.key, undo_deleted=[aid])
    journal.update(c.key, state=UNDONE)
    return list(restored.values())
