"""Zmiana nazw aktywności w Garmin Connect (logika bez okna — do testów).

  • każda aktywność → nazwa tej samej aktywności na Stravie (pobrana przez API Stravy),
  • treningi ze Zwifta (wysłane przez nas, od Zwifta albo pokrywające się z plikiem Zwifta z folderu):
    zwift="strava" (domyślnie) — też nazwa ze Stravy, a bez odpowiednika na Stravie nazwa z listy
    Trainers2Connect (ręcznie zmieniona albo z feedu Zwifta); zwift="list" — zawsze nazwa z listy;
    zwift="skip" — treningi Zwift zostają bez zmian (Ustawienia: wyłączone nazwy treningów Zwift).

Przeniesione z Zwift2GarminSwitcher; tam nazwy ze Stravy pochodziły z eksportu konta (CSV).
"""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from library import Entry
from switcher import GarminAct, overlaps, ride_key, ride_span  # noqa: F401 — wspólne z podmianą
from switcher import dedupe as full_rides  # pełne, czytelne jazdy; ten sam plik liczy się raz


def our_rides_from_history(history_data: dict) -> dict[int, str]:
    """Aktywność w Garminie wysłana przez Trainers2Connect → plik (klucz historii), z linku w historii."""
    out = {}
    marker = "/modern/activity/"
    for key, rec in (history_data or {}).items():
        info = str((rec or {}).get("info") or "")
        if marker in info:
            tail = info.rsplit(marker, 1)[1].split("?")[0].strip("/ ")
            if tail.isdigit():
                out[int(tail)] = key
    return out


@dataclass
class Rename:
    act: GarminAct
    new: str
    source: str              # "Zwift" albo "Strava"
    undone: bool = False     # tę zmianę już kiedyś cofnięto — w oknie niezaznaczona, automat ją pomija


def rename_plan(acts: list[GarminAct], rides: list[Entry], zwift_name: Callable[[Entry], str | None],
                strava_name: Callable[[float, float], str | None] | None = None,
                our_rides: dict[int, str] | None = None, zwift: str = "strava"
                ) -> tuple[list[Rename], dict[str, int]]:
    """Jakie nazwy zmienić w Garmin Connect (patrz opis modułu). Zwraca plan i liczniki."""
    our_rides = our_rides or {}
    by_key = {ride_key(e): e for e in rides}
    spans = [(ride_span(e), e) for e in rides]
    plan: list[Rename] = []
    stats = {"zwift": 0, "zwift_unknown": 0, "zwift_skipped": 0, "other": 0, "no_strava": 0}
    for a in sorted(acts, key=lambda x: x.start):
        if a.end <= a.start:
            continue
        ride = by_key.get(our_rides.get(a.id, ""))
        if ride is None:
            best = 0.0
            for sp, e in spans:
                if overlaps(sp, (a.start, a.end)):
                    common = min(sp[1], a.end) - max(sp[0], a.start)
                    if common > best:
                        ride, best = e, common
        if ride is not None or a.id in our_rides or a.manufacturer.upper() == "ZWIFT":
            stats["zwift"] += 1
            if zwift == "skip":
                stats["zwift_skipped"] += 1
                continue
            if zwift == "strava" and strava_name is not None:
                name = strava_name(a.start, a.end)
                if name:
                    if name != a.name:
                        plan.append(Rename(a, name, "Strava"))
                    continue
            name = zwift_name(ride) if ride is not None else None
            if not name:
                stats["zwift_unknown"] += 1
            elif name != a.name:
                plan.append(Rename(a, name, "Zwift"))
            continue
        stats["other"] += 1
        if strava_name is None:
            continue
        name = strava_name(a.start, a.end)
        if name is None:
            stats["no_strava"] += 1
        elif name != a.name:
            plan.append(Rename(a, name, "Strava"))
    return plan, stats


class RenameLog:
    """%USERPROFILE%\\.trainers2connect\\renames.json — stare nazwy (do cofnięcia: undo.py).

    Zapis partiami: co SAVE_EVERY wpisów i przez flush() na koniec zmiany nazw (przy 1700 zmianach
    zapis całego pliku po każdej oznaczałby setki MB zapisu).

    copy — kopia zapasowa tego pliku w folderze użytkownika: zapisywana razem z nim, a czytana tylko wtedy,
    gdy właściwego pliku nie ma albo jest uszkodzony."""

    SAVE_EVERY = 20

    def __init__(self, path: Path, copy: Path | None = None):
        self.path = path
        self.copy: Path | None = None
        self.lock = threading.Lock()
        self._unsaved = 0
        self.data: dict = {}
        for p in (path, copy):
            try:
                data = json.loads(p.read_text(encoding="utf-8")) if p else None
            except (OSError, ValueError):
                continue
            if isinstance(data, dict):
                self.data = data
                break
        self.set_copy(copy)

    def set_copy(self, copy: Path | None) -> None:
        """Miejsce kopii zapasowej (po zmianie folderu w Ustawieniach) — od razu z obecną zawartością."""
        with self.lock:
            self.copy = copy
            if self.data:
                self._save_copy(json.dumps(self.data, indent=1, ensure_ascii=False))

    def _save_copy(self, text: str) -> None:
        """Błąd kopii (np. odłączony dysk) nie przerywa zmiany nazw — właściwy plik jest już zapisany."""
        if self.copy is None:
            return
        try:
            if self.copy.is_file() and self.copy.read_text(encoding="utf-8") == text:
                return
            self.copy.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.copy.with_suffix(".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(self.copy)
        except (OSError, ValueError):
            pass

    def record(self, activity_id: int, old: str, new: str, source: str) -> None:
        """Po kilku zmianach z rzędu cofnięcie wraca do nazwy sprzed pierwszej — chyba że w międzyczasie nazwę zmienił
        użytkownik (old to nie nasza poprzednia): wtedy do tej jego."""
        with self.lock:
            prev = self.data.get(str(activity_id)) or {}
            if prev.get("new") == old:
                old = prev.get("old", old)
            self.data[str(activity_id)] = {"old": old, "new": new, "source": source,
                                           "at": datetime.now().isoformat(timespec="seconds")}
            self._unsaved += 1
            if self._unsaved >= self.SAVE_EVERY:
                self._save()

    def flush(self) -> None:
        with self.lock:
            if self._unsaved:
                self._save()

    def mark_undone(self, activity_id: int) -> None:
        """Zmianę cofnięto (undo.py) — wpis zostaje ze znacznikiem; ponowna zmiana nazwy go usuwa."""
        with self.lock:
            rec = self.data.get(str(activity_id))
            if rec is not None:
                rec["undone"] = datetime.now().isoformat(timespec="seconds")
                self._unsaved += 1
                if self._unsaved >= self.SAVE_EVERY:
                    self._save()

    def undone_ids(self) -> set[int]:
        with self.lock:
            return {int(k) for k, r in self.data.items() if k.isdigit() and isinstance(r, dict) and r.get("undone")}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        text = json.dumps(self.data, indent=1, ensure_ascii=False)
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(self.path)
        self._unsaved = 0
        self._save_copy(text)
