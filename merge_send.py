"""Wysyłka scalonego treningu i usunięcie pojedynczych jazd, które zastępuje (logika bez okna — do testów).

Scalony plik przejmuje datę utworzenia pierwszej z jazd. Garmin rozpoznaje duplikat po tej dacie razem z numerem seryjnym
urządzenia, a Strava po samej dacie (sprawdzone 2026-12-24). Dlatego scalony trening dostaje inny numer (switcher.merged_serial),
a dla Stravy także datę przesuniętą o STRAVA_SHIFT_S. Pojedyncze jazdy usuwamy dopiero
wtedy, gdy scalony jest na liście aktywności w Garmin Connect w całej długości, i zawsze po zapisaniu kopii.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from fit_merge import file_created
from fit_signature import FitError
from garmin_upload import ActivityNotFound, DuplicateActivity, GarminError, GarminNeedsLogin, activity_id_from
from i18n import tr
from library import Entry
from switcher import (SAME_END_S, SAME_START_S, VIRTUAL_RIDE, GarminAct, RunConfig, backup_activity, joined_serial, merged_serial,
                      ride_span)

STRAVA_SHIFT_S = 2       # o tyle przesuwamy datę utworzenia pliku, żeby Strava nie wzięła go za duplikat pierwszej jazdy
MAX_SHIFT_S = 60         # mniej niż najkrótsza jazda, więc data nie trafi na następną z nich
FIND_TRIES, FIND_WAIT_S = 12, 5.0       # Garmin pokazuje nową aktywność na liście po kilku–kilkunastu sekundach


def strava_shift(first: Path, previous: Path) -> int:
    """Przesunięcie daty utworzenia pliku względem pierwszej jazdy. Gdy te jazdy były już scalane (previous — tamten plik), data
    jest o kolejne STRAVA_SHIFT_S późniejsza, żeby nie powtórzyć daty treningu, który ktoś usunął i scala jeszcze raz."""
    try:
        used = (file_created(previous.read_bytes()) or 0) - (file_created(first.read_bytes()) or 0)
    except (OSError, FitError):
        return STRAVA_SHIFT_S
    return used + STRAVA_SHIFT_S if STRAVA_SHIFT_S <= used <= MAX_SHIFT_S - STRAVA_SHIFT_S else STRAVA_SHIFT_S


class MergedRejected(GarminError):
    """Garmin uznał scalony plik za duplikat, a scalonego treningu tam nie ma."""


class OtherMerged(MergedRejected):
    """W Garminie jest scalony trening z innego zestawu tych jazd — drugi policzyłby je podwójnie."""


@dataclass
class MergedSent:
    id: int | None                     # None — wysłano, ale Garmin jeszcze go nie pokazuje
    already: bool = False              # scalony był tam już wcześniej, nie wysyłamy go drugi raz
    deleted: list[int] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)     # co trzeba sprawdzić albo dokończyć ręcznie


def _same_span(a: GarminAct, span: tuple[float, float]) -> bool:
    return abs(a.start - span[0]) <= SAME_START_S and abs(a.end - span[1]) <= SAME_END_S


def _listed(gw, span: tuple[float, float]) -> list[GarminAct]:
    day = timedelta(days=1)
    lo, hi = datetime.fromtimestamp(span[0]) - day, datetime.fromtimestamp(span[1]) + day
    acts = (GarminAct.from_api(a) for a in gw.list_activities(lo.date().isoformat(), hi.date().isoformat()))
    return [a for a in acts if a]


def singles(acts: list[GarminAct], rides: list[Entry], serial: int, ours: set[int],
            with_watch: set[int]) -> tuple[list[GarminAct], list[GarminAct]]:
    """Pojedyncze aktywności wysłane z plików tych jazd: (do usunięcia, z danymi z zegarka — zostają, bo scalona ich nie ma).
    Nagrania z zegarka i aktywności, co do których nie ma pewności, nie są na żadnej z list."""
    spans = [ride_span(e) for e in rides]
    out: list[GarminAct] = []
    watch: list[GarminAct] = []
    for a in acts:
        if a.type_key != VIRTUAL_RIDE or not any(_same_span(a, s) for s in spans):
            continue
        if a.id in with_watch or a.device_id == joined_serial(serial):
            watch.append(a)
        elif a.device_id == serial or (a.device_id is None and a.id in ours):
            out.append(a)
    return out, watch


def send_merged(path: Path, span: tuple[float, float], rides: list[Entry], gw, cfg: RunConfig, title: str, remove: bool,
                ours: set[int], with_watch: set[int], log: Callable[[str], None], step: Callable[[str], None] = lambda s: None,
                wait: Callable[[float], None] | None = None, other: set[int] | frozenset[int] = frozenset()) -> MergedSent:
    """Wysyła scalony trening i — gdy remove — usuwa pojedyncze jazdy. Można uruchomić ponownie po przerwaniu: scalonego, który
    już jest w Garminie, nie wysyła drugi raz.

    span — początek i koniec scalonego treningu; ours, with_watch — ID aktywności wysłanych przez aplikację i tych z danymi
    z zegarka; other — ID scalonych treningów z innego zestawu tych jazd (mogą mieć ten sam początek i koniec); gw — GarminUploader (albo atrapa): list_activities, send, rename, download_original, delete."""
    number = merged_serial(cfg.serial)

    def find(acts: list[GarminAct], aid: int | None = None) -> GarminAct | None:
        return next((a for a in acts if _same_span(a, span) and (a.id == aid if aid else a.device_id == number)), None)

    acts = _listed(gw, span)
    if old := next((a for a in acts if a.id in other), None):
        raise OtherMerged(tr("W Garmin Connect jest już trening „{name}” ({start:%H:%M}), scalony z innego zestawu tych jazd. Usuń go tam "
                             "(a także na Stravie, jeśli się na niej pojawił) i scal jazdy jeszcze raz.").format(
            name=old.name, start=datetime.fromtimestamp(old.start)))
    act = find(acts)
    res = MergedSent(act.id if act else None, already=act is not None)
    if act is None:
        step(tr("wysyłanie do Garmina…"))
        try:
            res.id = activity_id_from(gw.send(path, cfg.mode))
        except DuplicateActivity as e:
            act = find(_listed(gw, span))
            if act is None:
                raise MergedRejected(tr("Garmin uznał scalony trening za duplikat i go nie przyjął. Może tam być inny scalony trening, który "
                                        "zaczyna się tą samą jazdą — usuń go i spróbuj ponownie.")) from e
            res.id, res.already = act.id, True
        for n in range(FIND_TRIES):
            if act:
                break
            if n:
                (wait or time.sleep)(FIND_WAIT_S)
            step(tr("czekam, aż Garmin pokaże scalony trening…"))
            try:
                acts = _listed(gw, span)
            except GarminNeedsLogin:
                raise
            except GarminError:             # już wysłany — chwilowy błąd listy nie może wyglądać na nieudaną wysyłkę
                continue
            act = find(acts, res.id) or find(acts)
        if act:
            res.id = act.id
    if res.id and title and not (act and act.name == title):
        step(tr("nadawanie nazwy w Garmin…"))
        try:
            gw.rename(res.id, title)
        except GarminNeedsLogin:
            raise
        except GarminError as e:
            log(tr("  nie udało się nadać nazwy ({ex})").format(ex=e))
    if act is None:
        res.problems.append(tr("Garmin jeszcze go nie pokazuje. Sprawdź za kilka minut w Garmin Connect, czy się pojawił."))
        if remove:
            res.problems.append(tr("Pojedyncze jazdy zostały w Garmin Connect. Usuń je ręcznie, gdy scalony trening już tam będzie."))
    if act is None or not remove:
        return res

    old, watch = singles(acts, rides, cfg.serial, ours, with_watch)
    old = [a for a in old if a.id != act.id]
    for a in watch:
        res.problems.append(tr("Jazda „{name}” ({start:%H:%M}) została w Garmin Connect, bo ma dane z zegarka, których nie ma w "
                               "scalonym treningu.").format(name=a.name, start=datetime.fromtimestamp(a.start)))
    if missing := len(rides) - len(old) - len(watch):
        log(tr("  nie znaleziono w Garmin Connect pojedynczych jazd: {n} z {total} (nie było ich tam albo są już usunięte)").format(
            n=missing, total=len(rides)))
    try:
        if old:
            cfg.backup_dir.mkdir(parents=True, exist_ok=True)
        for a in old:                       # najpierw wszystkie kopie: bez kompletu niczego nie usuwamy
            step(tr("kopia zapasowa…"))
            log(tr("  kopia: {name}").format(name=backup_activity(a, gw, cfg).name))
        for n, a in enumerate(old, 1):
            step(tr("usuwanie pojedynczych jazd ({n}/{total})…").format(n=n, total=len(old)))
            try:
                gw.delete(a.id)
                log(tr("  usunięto: {x} ({id}, {source}, {minutes} min)").format(
                    x=a.name or a.type_key, id=a.id, source=tr("wysłana wcześniej"), minutes=a.minutes))
            except ActivityNotFound:
                log(tr("  aktywności {id} już nie ma w Garminie").format(id=a.id))
            res.deleted.append(a.id)
    except GarminNeedsLogin:
        raise
    except (GarminError, OSError) as e:
        res.problems.append(tr("Nie usunięto wszystkich pojedynczych jazd ({e}). Usuń pozostałe ręcznie w Garmin Connect.").format(e=e))
    return res
