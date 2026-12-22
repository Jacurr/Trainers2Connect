"""Pliki .fit pobierane z konta (feedu) Zwifta albo MyWhoosh.

Pobrane pliki trafiają do jednego folderu i dalej aplikacja traktuje go jak zwykły folder z treningami.
Nazwa pliku jak u Zwifta (RRRR-MM-DD-GG-MM-SS.fit, czas lokalny startu; MyWhoosh z przedrostkiem),
data modyfikacji = koniec jazdy (żeby automatyczna wysyłka nie brała starych jazd za nowe).
Spis _feed.json pamięta, który plik należy do której aktywności — plik pobiera się ponownie, gdy Zwift poda dla aktywności inny plik albo inny
czas końca (aktywność zapisana jeszcze w trakcie jazdy).
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from feed_common import FeedActivity, FeedError, FeedNeedsLogin, FeedNoFile, FeedOffline
from files import write_text
from fit_signature import FitError, read_summary
from zwift_api import PAGE

INDEX_NAME = "_feed.json"
FEED_FIT_DAYS = 30            # domyślnie: pliki aktywności z ostatnich dni (liczbę dni zmienia się w Ustawieniach)
FEED_MAX_DAYS = 9999
ACTS_PER_DAY = 5              # zapas przy liczeniu stron feedu dla długiego okresu
SAVE_EVERY = 20               # co ile plików zapisywać spis (przerwane pobieranie nie zaczyna od zera)
SETTLE_S = 5 * 60             # świeżej aktywności dajemy chwilę — Zwift mógł jeszcze dopisywać plik
NOFILE_RETRY_S = 86400        # aktywność bez pliku .fit na serwerze: kolejna próba po dobie


@dataclass
class FeedSync:
    downloaded: list[str] = field(default_factory=list)   # nazwy nowych/odświeżonych plików
    failed: list[str] = field(default_factory=list)       # komunikaty błędów
    names: dict[str, dict] = field(default_factory=dict)  # nazwa pliku (małe litery) → {"name", "id"}
    activities: int = 0


def file_name(act: FeedActivity, taken: set[str], prefix: str = "", start: float | None = None) -> str:
    base = prefix + datetime.fromtimestamp(start or act.start).strftime("%Y-%m-%d-%H-%M-%S")
    name = f"{base}.fit"
    if name.lower() in taken:                  # dwie aktywności w tej samej sekundzie
        name = f"{base}-{act.id}.fit"
    return name


def file_times(data: bytes) -> tuple[float, float] | None:
    """Początek i koniec jazdy zapisane w pliku .fit."""
    try:
        s = read_summary(data)
    except (FitError, IndexError, ValueError):
        return None
    return (s.start, s.start + (s.elapsed_s or 0)) if s.start else None


def load_index(folder: Path) -> dict:
    try:
        data = json.loads((folder / INDEX_NAME).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def sync_feed(client, folder: Path, days: int = FEED_FIT_DAYS, now: float | None = None,
              progress=None) -> FeedSync:
    """Pobiera do `folder` pliki .fit aktywności z ostatnich `days` dni, których jeszcze tam nie ma."""
    now = time.time() if now is None else now
    folder.mkdir(parents=True, exist_ok=True)
    index = load_index(folder)
    page = getattr(client, "page_size", PAGE)
    prefix, pause = getattr(client, "file_prefix", ""), getattr(client, "pause_s", 0)
    acts = client.activities(now - days * 86400, max_pages=max(40, days * ACTS_PER_DAY // page + 1))
    out = FeedSync(activities=len(acts))
    taken = {rec.get("file", "").lower() for rec in index.values()}
    changed = tried = False

    def save_index() -> None:
        write_text(folder / INDEX_NAME, json.dumps(index, indent=1, ensure_ascii=False))

    for act in sorted(acts, key=lambda a: a.start):
        if act.start < now - days * 86400 or (act.end or act.start) > now - SETTLE_S:
            continue
        rec = index.get(act.id)
        if rec and now - rec.get("nofile", 0) < NOFILE_RETRY_S:
            continue
        path = folder / rec["file"] if rec and rec.get("file") else None
        if path and (not act.fit_url or rec.get("url") == act.fit_url) and rec.get("end") == act.end:
            # pobrany wcześniej; jeśli go nie ma, to usunięto go z folderu (np. „Wyczyść krótkie”) — nie wraca
            out.names[path.name.lower()] = {"name": act.name, "id": act.id}
            continue
        if pause and tried:
            time.sleep(pause)
        tried = True
        try:
            data = client.download_fit(act)
        except (FeedNeedsLogin, FeedOffline):    # dalsze pliki też by się nie pobrały
            if changed:
                save_index()
            raise
        except FeedError as e:
            out.failed.append(f"{datetime.fromtimestamp(act.start):%d.%m.%Y %H:%M} {act.name}: {e}")
            if isinstance(e, FeedNoFile) and not path:
                index[act.id] = {"nofile": now, "start": act.start, "name": act.name}
                changed = True
            continue
        times = file_times(data) if getattr(client, "times_from_file", False) else None
        name = path.name if path else file_name(act, taken, prefix, times and times[0])
        target = folder / name
        tmp = target.with_suffix(".part")
        tmp.write_bytes(data)
        os.replace(tmp, target)
        t = times[1] if times else act.end or act.start
        os.utime(target, (t, t))
        index[act.id] = {"file": name, "url": act.fit_url, "start": act.start, "end": act.end, "name": act.name}
        taken.add(name.lower())
        changed = True
        out.downloaded.append(name)
        out.names[name.lower()] = {"name": act.name, "id": act.id}
        if len(out.downloaded) % SAVE_EVERY == 0:
            save_index()
        if progress:
            progress(len(out.downloaded))
    if changed:
        save_index()
    return out
