"""Przejście ze starej nazwy (Zwift2Garmin): foldery z danymi, ścieżki w ustawieniach i autostart.

Wywoływane raz, na początku main(), zanim aplikacja cokolwiek wczyta. Kolejność jest taka, żeby po przerwaniu
w dowolnym miejscu następne uruchomienie dokończyło pracę:
  1. foldery w Dokumentach dostają nową nazwę (zmiana nazwy — pliki nie są kopiowane ani usuwane),
  2. w plikach .json stare ścieżki zmieniają się na nowe,
  3. na końcu .zwift2garmin staje się .trainers2connect — dopóki tego nie ma, przejście nie jest skończone.
Folderu, którego nie da się przenieść (zajęty albo nowy już istnieje i nie jest pusty), nie ruszamy: aplikacja dalej
używa go pod starą ścieżką.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import settings as cfg

OLD_NAME = "Zwift2Garmin"
OLD_APP_DIR = Path.home() / ".zwift2garmin"
PATH_FIELDS = {"feed_dir": "Feed Zwifta", "mywhoosh_dir": "Feed MyWhoosh", "output_dir": ""}


def needed() -> bool:
    return any(OLD_APP_DIR.glob("*.json")) and not cfg.CONFIG_PATH.exists()


def _document_dirs() -> list[Path]:
    home = Path.home()
    return [cfg.documents_dir(), home / "Documents", home / "Dokumenty",
            home / "OneDrive" / "Documents", home / "OneDrive" / "Dokumenty"]


def _old_folders(config: dict) -> list[Path]:
    """Foldery „Zwift2Garmin” w Dokumentach, w których aplikacja trzyma dane (domyślny i te z ustawień)."""
    docs = _document_dirs()
    out = [docs[0] / OLD_NAME]
    for f in PATH_FIELDS:
        p = Path(str(config.get(f) or ""))
        out += [q for q in (p, *p.parents) if q.name.lower() == OLD_NAME.lower()
                and any(cfg.same_path(q.parent, d) for d in docs)]
    return list({os.path.normcase(p): p for p in out}.values())


def _move_folder(old: Path) -> Path | None:
    """Nowa ścieżka folderu albo None, gdy zostaje pod starą."""
    new = old.with_name(cfg.APP_NAME)
    if old.is_dir():
        try:
            if new.is_dir():
                new.rmdir()               # tylko pusty; z plikami w środku — wyjątek i nic nie ruszamy
            old.rename(new)
        except OSError:
            return None
    return new if new.is_dir() else None  # przeniesiony teraz albo przy poprzednim, przerwanym uruchomieniu


def _replace(value, moved: list[tuple[str, str]]):
    """Zamienia początek ścieżek we wszystkich tekstach (także kluczach) struktury JSON."""
    if isinstance(value, dict):
        return {_replace(k, moved): _replace(v, moved) for k, v in value.items()}
    if isinstance(value, list):
        return [_replace(v, moved) for v in value]
    if isinstance(value, str):
        for old, new in moved:
            rest = value[len(old):]
            if value[:len(old)].lower() == old.lower() and (not rest or rest[0] in "\\/"):
                return new + rest
    return value


def _write(path: Path, data) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def run() -> list[str]:
    """Przenosi dane ze starej wersji. Zwraca nowe ścieżki folderów. OSError — nie udało się (nic nie zginęło,
    następne uruchomienie spróbuje jeszcze raz)."""
    if not needed():
        return []
    try:
        config = json.loads((OLD_APP_DIR / "config.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):   # samo logowanie, bez zapisanych ustawień — albo plik uszkodzony
        config = {}                           # (aplikacja i tak wczyta wtedy ustawienia domyślne)
    if not isinstance(config, dict):
        config = {}
    moved = [(str(old), str(new)) for old in _old_folders(config) if (new := _move_folder(old))]
    for p in sorted(OLD_APP_DIR.glob("*.json")):
        if "token" in p.name:
            continue
        try:
            data = config if p.name == "config.json" else json.loads(p.read_text(encoding="utf-8"))
        except ValueError:                    # uszkodzony plik przenosimy bez zmian
            continue
        new_data = _replace(data, moved)
        if p.name == "config.json":           # folder domyślny został pod starą nazwą — trzeba go zapisać wprost
            for f, sub in PATH_FIELDS.items():
                old = _document_dirs()[0] / OLD_NAME / sub
                if f not in new_data and old.is_dir():
                    new_data[f] = str(old)
        if new_data != data:
            _write(p, new_data)
    if cfg.APP_DIR.is_dir():                  # np. sam dziennik błędów z nieudanego uruchomienia
        for p in cfg.APP_DIR.iterdir():
            if not (OLD_APP_DIR / p.name).exists():
                p.rename(OLD_APP_DIR / p.name)
            else:
                p.unlink()
        cfg.APP_DIR.rmdir()
    OLD_APP_DIR.rename(cfg.APP_DIR)
    return [str(cfg.APP_DIR), *(new for _, new in moved)]
