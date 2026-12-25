"""Lista treningów z folderu, pamięć podręczna podsumowań i historia wysyłek."""

from __future__ import annotations

import json
import re
import threading
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from files import write_text
from fit_signature import FitError, FitSummary, read_summary
from i18n import tr

SKIP_NAMES = {"inprogressactivity.fit"}
SHORT_SECONDS = 120
ID_SEP = "|"                 # nie może wystąpić w nazwie pliku
_NAME_TS = re.compile(r"(\d{4})-(\d{2})-(\d{2})-(\d{2})-(\d{2})-(\d{2})")


@dataclass
class Entry:
    path: Path
    size: int
    mtime: float
    summary: FitSummary | None
    error: str = ""

    @property
    def key(self) -> str:
        return str(self.path)

    @property
    def _dated_name(self) -> bool:
        """Nazwa z datą (Zwift, MyWhoosh) wskazuje jedną jazdę; „activity.fit” może być każdą."""
        return bool(_NAME_TS.search(self.path.name)) or not (self.summary and self.summary.start)

    @property
    def file_id(self) -> str:
        """Klucz w historii i nazwach: nazwa pliku (ta sama jazda bywa w kilku folderach), a gdy nie ma w niej daty —
        także początek jazdy."""
        name = self.path.name.lower()
        return name if self._dated_name else f"{name}{ID_SEP}{int(self.summary.start)}"

    @property
    def out_stem(self) -> str:
        """Początek nazwy pliku wynikowego — różny dla różnych jazd z plików o tej samej nazwie."""
        name = self.path.name
        stem = name[:-7] if name.lower().endswith(".fit.gz") else self.path.stem
        return stem if self._dated_name else f"{stem}_{self.start:%Y-%m-%d-%H-%M-%S}"

    @property
    def start(self) -> datetime:
        if self.summary and self.summary.start:
            return datetime.fromtimestamp(self.summary.start)
        m = _NAME_TS.search(self.path.name)
        if m:
            return datetime(*map(int, m.groups()))
        return datetime.fromtimestamp(self.mtime)

    @property
    def is_short(self) -> bool:
        s = self.summary
        return s is None or (s.elapsed_s or 0) < SHORT_SECONDS

    @property
    def default_name(self) -> str:
        return self.summary.default_name() if self.summary else tr("Plik FIT")


class SummaryCache:
    VERSION = 4  # zwiększ, gdy FitSummary dostaje nowe pola albo inaczej się liczy

    def __init__(self, path: Path):
        self.path = path
        try:
            self.data: dict = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}
        self.dirty = False

    def get(self, p: Path, size: int, mtime: float) -> FitSummary | None:
        rec = self.data.get(str(p))
        if rec and rec.get("v") == self.VERSION and rec.get("size") == size and rec.get("mtime") == mtime:
            try:
                return FitSummary(**rec["summary"])
            except TypeError:
                return None
        return None

    def put(self, p: Path, size: int, mtime: float, s: FitSummary) -> None:
        self.data[str(p)] = {"v": self.VERSION, "size": size, "mtime": mtime, "summary": asdict(s)}
        self.dirty = True

    def save(self) -> None:
        if self.dirty:
            write_text(self.path, json.dumps(self.data))
            self.dirty = False


def scan_folder(folder: Path, cache: SummaryCache, progress=None) -> list[Entry]:
    """Zwraca treningi z folderu (najnowsze pierwsze)."""
    if not folder.is_dir():
        raise FileNotFoundError(tr("Folder nie istnieje: {folder}").format(folder=folder))
    files = [p for p in folder.iterdir()
             if p.is_file() and p.suffix.lower() in (".fit", ".gz") and p.name.lower() not in SKIP_NAMES
             and (p.suffix.lower() == ".fit" or p.name.lower().endswith(".fit.gz"))]
    entries: list[Entry] = []
    reads = 0
    for p in files:
        try:
            st = p.stat()
        except OSError:            # plik zniknął w trakcie wczytywania
            continue
        summary = cache.get(p, st.st_size, st.st_mtime)
        error = ""
        if summary is None:
            reads += 1
            if progress and reads % 50 == 0:
                progress(reads, len(files))
            try:
                summary = read_summary(p.read_bytes())
                cache.put(p, st.st_size, st.st_mtime, summary)
            except (FitError, OSError, IndexError, ValueError) as e:
                error = str(e) or tr("nie można odczytać pliku")
        entries.append(Entry(p, st.st_size, st.st_mtime, summary, error))
    cache.save()
    entries.sort(key=lambda e: e.start, reverse=True)
    return entries


def scan_folders(folders: list[Path], cache: SummaryCache, progress=None, on_missing=None) -> list[Entry]:
    """Treningi z kilku folderów (najnowsze pierwsze). Ten sam plik w obu folderach Zwifta liczy się raz
    (czytelny i większy wygrywa). Folder, którego nie ma, jest pomijany (on_missing dostaje komunikat)."""
    seen: dict[str, Entry] = {}
    for folder in folders:
        try:
            found = scan_folder(folder, cache, progress)
        except FileNotFoundError as e:
            if on_missing:
                on_missing(str(e))
            continue
        for e in found:
            other = seen.get(e.path.name.lower())
            if other is None or (not e.error, e.size) > (not other.error, other.size):
                seen[e.path.name.lower()] = e
    return sorted(seen.values(), key=lambda e: e.start, reverse=True)


AUTO_MIN_AGE_S = 90          # plik musi „odleżeć” — Zwift mógł jeszcze go dopisywać
FEED_WAIT_S = 15 * 60        # ile czekać na nazwę z feedu Zwifta, zanim wyślemy z automatyczną


def auto_candidates(entries: list[Entry], history: "History", since: float, now: float) -> list[Entry]:
    """Nowe treningi do automatycznej wysyłki: zapisane po włączeniu opcji, pełne, jeszcze nieobsłużone
    (także nieudane — tych nie ponawiamy automatycznie)."""
    return [e for e in entries
            if not e.error and not e.is_short
            and e.mtime >= since and now - e.mtime >= AUTO_MIN_AGE_S
            and history.get(e) is None]


CLEANUP_MIN_AGE_S = 5 * 60   # świeżo zapisanych plików nie usuwamy


def cleanup_candidates(entries: list[Entry], folders: list[Path], now: float) -> list[Entry]:
    """Krótkie pliki (< 2 min) do usunięcia z folderów treningów. Nie rusza plików nieczytelnych
    (mogą być uszkodzoną, ale prawdziwą jazdą), spoza tych folderów ani świeżo zapisanych."""
    allowed = set()
    for folder in folders:
        try:
            allowed.add(folder.resolve())
        except OSError:
            allowed.add(folder)
    out = []
    for e in entries:
        if e.error or not e.is_short or now - e.mtime < CLEANUP_MIN_AGE_S:
            continue
        try:
            inside = e.path.resolve().parent in allowed
        except OSError:
            inside = False
        if inside:
            out.append(e)
    return out


MATCH_WINDOW_S = 15 * 60


def match_feed(entries: list[Entry], activities) -> dict[str, dict]:
    """Przypisuje aktywności z feedu Zwifta do plików po godzinie startu (1:1, najbliższe).

    Porównuje start aktywności z początkiem sesji w pliku i z godziną w nazwie pliku
    (Zwift tworzy plik przy wejściu do gry, a sesja zaczyna się przy starcie jazdy).
    """
    pairs = []
    for e in entries:
        if e.error or e.is_short:
            continue
        times = [e.summary.start] if e.summary and e.summary.start else []
        m = _NAME_TS.search(e.path.name)
        if m:
            times.append(datetime(*map(int, m.groups())).timestamp())
        if not times:
            continue
        for a in activities:
            d = min(abs(a.start - t) for t in times)
            if d <= MATCH_WINDOW_S:
                pairs.append((d, e.file_id, a))
    pairs.sort(key=lambda p: p[0])
    out: dict[str, dict] = {}
    used: set[str] = set()
    for _d, key, a in pairs:
        if key in out or a.id in used:
            continue
        out[key] = {"name": a.name, "id": a.id}
        used.add(a.id)
    return out


class Names:
    """Nazwy aktywności: zmienione ręcznie > z feedu Zwifta > automatyczne (klucz: Entry.file_id)."""

    def __init__(self, path: Path, feed_path: Path | None = None):
        self.path = path
        self.feed_path = feed_path
        self.data: dict = self._load(path)
        self.feed: dict = self._load(feed_path) if feed_path else {}

    @staticmethod
    def _load(p: Path) -> dict:
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def auto(self, e: Entry) -> str:
        """Nazwa bez ręcznej zmiany: z feedu Zwifta albo automatyczna."""
        f = self.feed.get(e.file_id)
        return (f or {}).get("name") or e.default_name

    def known(self, e: Entry) -> str | None:
        """Nazwa zmieniona ręcznie albo z feedu (None — jest tylko automatyczna)."""
        # sama nazwa pliku — wpisy sprzed rozróżniania jazd z plików o tej samej nazwie
        return (self.data.get(e.file_id) or self.data.get(e.path.name.lower())
                or (self.feed.get(e.file_id) or {}).get("name"))

    def get(self, e: Entry) -> str:
        return self.known(e) or e.default_name

    def update_feed(self, mapping: dict[str, dict]) -> int:
        """Dopisuje nazwy z feedu; zwraca liczbę nowych/zmienionych."""
        changed = sum(1 for k, v in mapping.items() if self.feed.get(k) != v)
        if changed and self.feed_path:
            self.feed.update(mapping)
            write_text(self.feed_path, json.dumps(self.feed, indent=1, ensure_ascii=False))
        return changed

    def set(self, e: Entry, name: str) -> None:
        name = name.strip()
        self.data.pop(e.path.name.lower(), None)
        self.data.pop(e.file_id, None)
        if name and name != self.auto(e):
            self.data[e.file_id] = name
        write_text(self.path, json.dumps(self.data, indent=1, ensure_ascii=False))


class History:
    """Które pliki zostały już wysłane do Garmin Connect (klucz: Entry.file_id)."""

    DONE = ("sent", "duplicate", "merged")
    UNDONE = "undone"        # cofnięto podmianę: w Garmin Connect jest znów aktywność z zegarka

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        try:
            self.data: dict = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def get(self, e: Entry) -> dict | None:
        rec = self.data.get(e.file_id)
        if rec is None:      # wpis sprzed rozróżniania jazd z plików o tej samej nazwie
            old = self.data.get(e.path.name.lower())
            if old and (not old.get("path") or Path(old["path"]) == e.path):
                rec = old
        return rec

    def is_done(self, e: Entry) -> bool:
        return (self.get(e) or {}).get("status") in self.DONE

    def is_open(self, e: Entry) -> bool:
        """Czeka na wysyłkę: ani nie wysłana, ani nie zostawiona zegarkowi (cofnięta podmiana)."""
        return (self.get(e) or {}).get("status") not in (*self.DONE, self.UNDONE)

    def other_merged(self, rides: list[Entry]) -> set[str]:
        """Linki scalonych treningów, w których są te jazdy, ale powstałych z innego ich zestawu (np. wcześniej scalono pięć,
        a teraz trzy z nich)."""
        chosen = {id(rec) for e in rides if (rec := self.get(e))}
        merged: dict[str, set[int]] = {}
        for rec in self.data.values():
            if rec.get("status") == "merged" and rec.get("info"):
                merged.setdefault(rec["info"], set()).add(id(rec))
        return {info for info, recs in merged.items() if recs & chosen and (recs != chosen or len(chosen) != len(rides))}

    def mark(self, e: Entry, status: str, info: str = "") -> None:
        with self.lock:
            name = e.path.name.lower()
            if name != e.file_id and self.get(e) is self.data.get(name):
                self.data.pop(name, None)            # dawny wpis tej jazdy zastępuje nowy
            self.data[e.file_id] = self._record(status, info, str(e.path))
            self._save()

    def mark_undone(self, name: str) -> None:
        """Podmianę cofnięto. Wpis zostaje (bez linku), bo bez niego automat uznałby jazdę za nową i wysłał ją jeszcze raz.
        name — nazwa pliku małymi literami (klucz dziennika podmian)."""
        with self.lock:
            keys = [k for k in self.data if k.split(ID_SEP)[0] == name] or [name]
            for k in keys:
                self.data[k] = self._record(self.UNDONE, "", (self.data.get(k) or {}).get("path", ""))
            self._save()

    @staticmethod
    def _record(status: str, info: str, path: str) -> dict:
        return {"status": status, "at": datetime.now().isoformat(timespec="seconds"), "info": info, "path": path}

    def _save(self) -> None:
        write_text(self.path, json.dumps(self.data, indent=1, ensure_ascii=False))

    def describe(self, e: Entry) -> str:
        rec = self.get(e)
        if not rec:
            return ""
        when = rec.get("at", "")
        try:
            when = datetime.fromisoformat(when).strftime("%d.%m %H:%M")
        except ValueError:
            pass
        return {
            "sent": tr("✔ wysłano {when}").format(when=when),
            "duplicate": tr("✔ już był w Garmin ({when})").format(when=when),
            "saved": tr("zapisano plik {when}").format(when=when),
            "merged": tr("✔ scalono i wysłano {when}").format(when=when),
            "merged_saved": tr("zapisano scalony plik {when}").format(when=when),
            "failed": tr("błąd wysyłki {when}").format(when=when),
            self.UNDONE: tr("cofnięto podmianę {when}").format(when=when),
        }.get(rec.get("status"), "")
