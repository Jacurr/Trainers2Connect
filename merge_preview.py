"""Podgląd scalenia: statystyki, trasa na mapie i jazdy, których trasa zniknie (logika bez okna — do testów).

Statystyki pochodzą z prawdziwego scalenia wykonanego w pamięci, więc zgadzają się z tym, co trafi do Garmina."""

from __future__ import annotations

import math
import queue
import threading
from dataclasses import dataclass
from pathlib import Path

from fit_merge import SAME_PLACE_KM, loses_route, merge_fit, ride_track
from fit_signature import FitError, FitSummary, read_summary
from i18n import tr
from power_stats import PowerStats, power_stats
from ui_common import fmt_duration

Point = tuple[float, float]


@dataclass
class MergeRide:
    """Jazda na liście w oknie scalania."""
    name: str
    start: str            # godzina
    duration: str
    place: str            # świat Zwifta albo platforma
    length_s: float       # czas jazdy — scalony trening nazywa się jak najdłuższa
    in_garmin: bool       # jest w Garmin Connect jako osobna aktywność
    pos: Point | None = None       # początek trasy; None — plik bez GPS
    path: Path | None = None
    ftp: int = 0


@dataclass
class Merged:
    """Wynik próbnego scalenia: podsumowanie i TSS albo powód, dla którego tych jazd nie da się scalić."""
    summary: FitSummary | None = None
    power: PowerStats | None = None
    error: str = ""


def on_map(rides: list[MergeRide]) -> list[bool]:
    """Które z tych jazd będą miały trasę po scaleniu."""
    return [bool(r.pos) and not gone for r, gone in zip(rides, loses_route([(r.length_s, r.pos) for r in rides]))]


def route_preview(rides: list[MergeRide]) -> tuple[str, str]:
    """Co będzie na mapie po scaleniu tych jazd: (trasa scalonego treningu, jazdy, których trasa zniknie, albo "")."""
    shown = on_map(rides)
    places: dict[str, list[str]] = {}
    for r, there in zip(rides, shown):
        if there:
            places.setdefault(r.place, []).append(r.start)
    route = tr("Trasa na mapie: {places}").format(
        places=" + ".join(f"{place} ({', '.join(starts)})" for place, starts in places.items()) or tr("brak"))
    if len(places) > 1:
        route += tr(". Mapa może połączyć te światy prostą kreską.")
    lost = [r for r, there in zip(rides, shown) if r.pos and not there]
    if not lost:
        return route, ""
    return route, tr("Bez trasy na mapie: {rides}. Te jazdy zaczęły się ponad {km} km od najdłuższej ({longest}), więc ich ślad GPS nie "
                     "trafi do scalonego treningu. Dystans, czas, moc i tętno zostają.").format(
        rides=", ".join(f"{r.place} ({r.start})" for r in lost), km=SAME_PLACE_KM,
        longest=max(rides, key=lambda r: r.length_s).start)


def stats_rows(m: Merged | None) -> list[tuple[str, str]]:
    """Statystyki scalonego treningu: (nazwa, wartość). None — jeszcze się liczą."""
    s, p = (m.summary, m.power) if m else (None, None)

    def show(value, text) -> str:
        return "…" if m is None else text(value) if value else "–"

    return [
        (tr("Dystans"), show(s and s.distance_m, lambda v: f"{v / 1000:.2f} km")),
        (tr("Czas jazdy"), show(s and (s.timer_s or s.elapsed_s), fmt_duration)),
        (tr("Z przerwami"), show(s and s.elapsed_s, fmt_duration)),
        (tr("Wznios"), show(s and s.ascent_m, lambda v: f"{v} m")),
        (tr("Śr. moc"), show(s and s.avg_power, lambda v: f"{v} W")),
        (tr("Śr. tętno"), show(s and s.avg_hr, str)),
        ("TSS", show(p and p.tss, lambda v: f"{v:.0f}")),
        ("IF", show(p and p.intensity, lambda v: f"{v:.2f}")),
        (tr("Moc norm."), show(p and p.np, lambda v: f"{v:.0f} W")),
    ]


def project(tracks: list[list[Point]], width: int, height: int, pad: int) -> list[list[tuple[int, int]]]:
    """Trasy (szerokość, długość geogr.) w pikselach: wspólna skala, północ u góry, na środku pola."""
    points = [p for t in tracks for p in t]
    if not points:
        return [[] for _ in tracks]
    lats, lons = [p[0] for p in points], [p[1] for p in points]
    mid_lat, mid_lon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    k = math.cos(math.radians(mid_lat))
    dx, dy = (max(lons) - min(lons)) * k, max(lats) - min(lats)
    scale = min((width - 2 * pad) / dx if dx else math.inf, (height - 2 * pad) / dy if dy else math.inf)
    if math.isinf(scale):          # cała trasa w jednym punkcie
        scale = 0
    out = []
    for t in tracks:
        px: list[tuple[int, int]] = []
        for lat, lon in t:
            p = (round(width / 2 + (lon - mid_lon) * k * scale), round(height / 2 - (lat - mid_lat) * scale))
            if not px or p != px[-1]:
                px.append(p)
        out.append(px)
    return out


class Preview:
    """Czyta pliki i scala je na próbę w osobnym wątku. Wyniki trafiają do `out`: ("tracks", trasy jazd)
    i ("merged", wybór, Merged)."""

    def __init__(self, rides: list[MergeRide]) -> None:
        self.rides = rides
        self.out: queue.SimpleQueue = queue.SimpleQueue()
        self._jobs: queue.SimpleQueue = queue.SimpleQueue()
        threading.Thread(target=self._run, daemon=True).start()

    def ask(self, chosen: tuple[int, ...]) -> None:
        self._jobs.put(chosen)

    def close(self) -> None:
        self._jobs.put(None)

    def _run(self) -> None:
        datas: list[bytes | None] = []
        tracks: list[list[Point]] = []
        for r in self.rides:
            try:
                datas.append(r.path.read_bytes())
                tracks.append(ride_track(datas[-1]))
            except (OSError, FitError):
                datas[len(tracks):] = [None]
                tracks.append([])
        self.out.put(("tracks", tracks))
        while (job := self._jobs.get()) is not None:
            while not self._jobs.empty():             # wybór zmienił się w czasie liczenia — liczy się ostatni
                if (job := self._jobs.get()) is None:
                    return
            self.out.put(("merged", job, self._merge([datas[i] for i in job], self.rides[job[0]].ftp)))

    @staticmethod
    def _merge(datas: list[bytes | None], ftp: int) -> Merged:
        if None in datas:
            return Merged(error=tr("nie udało się odczytać pliku jazdy"))
        try:
            data = merge_fit(datas).data
            summary = read_summary(data)
        except FitError as e:
            return Merged(error=str(e))
        except Exception as e:  # noqa: BLE001 — uszkodzony plik nie może zatrzymać podglądu
            return Merged(error=f"{type(e).__name__}: {e}")
        try:
            return Merged(summary, power_stats(data, ftp))
        except FitError:           # TSS może nie być, scalanie działa bez niego
            return Merged(summary)
