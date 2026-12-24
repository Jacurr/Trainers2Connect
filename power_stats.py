"""TSS, IF i moc znormalizowana (NP) jazdy, liczone z mocy zapisanej w pliku i z FTP (z profilu Zwift / MyWhoosh albo
wpisanego w Ustawieniach).

Zwift i MyWhoosh nie zapisują w pliku FTP, więc Garmin Connect nie pokazuje przy takiej jeździe TSS ani IF. Aplikacja
dopisuje te wartości do podsumowania jazdy przy zmianie podpisu; pozostałe dane zostają bez zmian.
"""

from __future__ import annotations

from dataclasses import dataclass

from fit_merge import F_TIMESTAMP, S_IF, S_NP, S_SPORT, S_TIMER, S_TSS, _parse
from fit_signature import MESG_RECORD, MESG_SESSION, FitError, RewriteResult, rewrite_signature
from i18n import tr

S_FTP = 45
REC_POWER = 7
CYCLING = 2
WINDOW_S = 30            # moc znormalizowana: średnia krocząca z 30 s
HOLD_S = 10              # zapis rzadszy niż co sekundę: moc trwa do następnego punktu; dłuższa przerwa to pauza
FTP_MIN, FTP_MAX = 50, 999


def valid_ftp(value) -> int | None:
    """FTP w watach z odpowiedzi serwisu albo z pola w Ustawieniach; None, gdy to nie jest sensowna liczba."""
    try:
        watts = round(float(value))
    except (TypeError, ValueError, OverflowError):
        return None
    return watts if FTP_MIN <= watts <= FTP_MAX else None


def normalized_power(power: list[int]) -> float | None:
    """Moc znormalizowana z mocy zapisanej co sekundę; None, gdy jazda trwa krócej niż 30 s."""
    if len(power) < WINDOW_S:
        return None
    run = sum(power[:WINDOW_S])
    total, n = (run / WINDOW_S) ** 4, 1
    for old, new in zip(power, power[WINDOW_S:]):
        run += new - old
        total += (run / WINDOW_S) ** 4
        n += 1
    return (total / n) ** 0.25


@dataclass
class PowerStats:
    np: float            # W
    ftp: int             # W
    timer_s: float

    @property
    def intensity(self) -> float:
        return self.np / self.ftp

    @property
    def tss(self) -> float:
        return self.timer_s / 3600 * self.intensity ** 2 * 100

    def session_fields(self) -> dict[int, int]:
        """Pola podsumowania w skali FIT."""
        return {S_NP: round(self.np), S_TSS: round(self.tss * 10), S_IF: round(self.intensity * 1000), S_FTP: self.ftp}

    def __str__(self) -> str:
        return tr("TSS {tss:.0f}, IF {intensity:.2f}, moc znormalizowana {np:.0f} W (FTP {ftp} W)").format(
            tss=self.tss, intensity=self.intensity, np=self.np, ftp=self.ftp)


def power_stats(data: bytes, ftp: int) -> PowerStats | None:
    """None, gdy nie ma czego liczyć: bez FTP, bez mocy, inny sport niż rower albo plik ma już własny TSS."""
    if not ftp:
        return None
    msgs, _ = _parse(data)
    sessions = [m for m in msgs if m.d.global_num == MESG_SESSION]
    if len(sessions) != 1 or sessions[0].get(S_SPORT) != CYCLING or sessions[0].get(S_TSS) is not None:
        return None
    points = [(t, m.get(REC_POWER) or 0) for m in msgs
              if m.d.global_num == MESG_RECORD and (t := m.get(F_TIMESTAMP)) is not None]
    power: list[int] = []
    for (t, watts), (after, _w) in zip(points, points[1:]):
        gap = after - t
        power += [watts] * (gap if 0 <= gap <= HOLD_S else 1)
    power += [watts for _t, watts in points[-1:]]
    np = normalized_power(power)
    if not np:
        return None
    timer = sessions[0].get(S_TIMER)
    return PowerStats(np, ftp, timer / 1000 if timer else len(power))


def sign_ride(data: bytes, product: int, serial: int, ftp: int = 0) -> tuple[RewriteResult, PowerStats | None]:
    """Plik jazdy z podpisem Garmina, a gdy podano FTP — także z TSS, IF i mocą znormalizowaną."""
    stats, problem = None, ""
    try:
        stats = power_stats(data, ftp)
    except FitError as e:          # tych wartości może nie być — podpis i wysyłka działają bez nich
        problem = tr("nie policzono TSS ({e})").format(e=e)
    res = rewrite_signature(data, product=product, serial=serial, session=stats.session_fields() if stats else None)
    if problem:
        res.warnings.append(problem)
    return res, stats
