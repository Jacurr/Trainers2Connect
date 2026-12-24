"""Łączenie nagrania z zegarka Garmin z tą samą jazdą z pliku Zwifta albo MyWhoosh („plik jazdy”).

Wynik to jedna jazda = jeden plik FIT. Z pliku jazdy pochodzą: oś czasu, trasa, wysokość, prędkość, dystans, przewyższenie,
okrążenia i pauzy. Z zegarka: tętno, moc, kadencja, stamina, oddech, Body Battery, temperatura i HRV.
Zaniki mocy i sekundy, których zegarek nie nagrał, uzupełnia plik jazdy. Jedno nagranie z zegarka może służyć kilku jazdom
(rozgrzewka i wyścig): podsumowanie każdej liczymy od nowa z jej własnych punktów.

Podpis urządzenia zmienia potem switcher.prepare_with_watch — na wybrane w aplikacji, jak w każdej innej jeździe. Dlatego tu
usuwamy też model i wersję oprogramowania zegarka z opisu jego wbudowanych czujników.

Data utworzenia pliku (file_id) zostaje z pliku jazdy: Garmin przekazuje jazdę do Stravy także w trybie „import”, a Strava po tej
dacie poznaje, że ma ją już ze Zwifta, i odrzuca duplikat (próba 2026-12-24; z inną datą jazda pojawiała się tam drugi raz).

Efekt treningowy i obciążenie z zegarka dotyczą całego nagrania i jego własnej mocy, więc domyślnie ich nie przenosimy —
Garmin liczy je sam po wysłaniu pliku, tak jak dla zwykłej jazdy ze Zwifta.

FTP w zegarku bywa nieaktualne albo zaniżone (zaniki mocy w nagraniach, tu uzupełnione), więc TSS i IF liczymy z FTP
podanego przez aplikację (profil Zwift / MyWhoosh albo Ustawienia), a z zegarka tylko, gdy innego nie ma.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from fit_merge import (E_EVENT, E_TYPE, EVENT_TIMER, F_MESSAGE_INDEX, F_TIMESTAMP, MESG_ACTIVITY, MESG_EVENT, MESG_LAP,
                       SEMICIRCLE, TIMER_START, TIMER_STOP_ALL, Msg, _km, _parse, _timer_event, _Writer, fit_file)
from fit_signature import (DEV_INFO_DEVICE_INDEX, DEV_INFO_PRODUCT, DEVICE_INDEX_CREATOR, FILE_ID_MANUFACTURER, MANUFACTURER_GARMIN,
                           MESG_DEVICE_INFO, MESG_FILE_ID, MESG_RECORD, MESG_SESSION, Definition, FieldDef, FitError)
from i18n import tr
from power_stats import S_FTP, normalized_power

MESG_SPORT = 12
MESG_ZONES = 7                          # ustawienia stref w zegarku, też z FTP
ZONES_FTP = 3
MESG_EFFECT = 140                       # efekt treningowy, obciążenie, regeneracja (wyliczenia zegarka)
WHOLE_RECORDING = {216, 113, 312, 313}  # strefy, rekordy i podziały policzone dla całego nagrania
STREAM = {78, 104, 233}                 # HRV i dane pomocnicze zapisywane między punktami
VIRTUAL = 58                            # sub_sport „virtual_activity”
FILE_ID_CREATED = 4
MESG_FILE_CREATOR = 49                  # wersja oprogramowania urządzenia
DEV_INFO_SOFTWARE, DEV_INFO_SOURCE, SOURCE_LOCAL = 5, 25, 5     # source_type „local”: część samego zegarka
S_EFFECT, S_EFFECT_FIELDS = 24, {137, 168, 188}     # aerobowy; beztlenowy, obciążenie, główna korzyść

SINT32, UINT32, UINT16 = 0x85, 0x86, 0x84
LAT, LON, ALT, DIST, SPEED, HR, CAD, POWER, ACC_POWER = 0, 1, 78, 5, 73, 3, 4, 7, 29
OLD_ALT, OLD_SPEED = 2, 6               # starszy zapis tych samych wielkości (ta sama skala)
FROM_RIDE = {LAT, LON, ALT, DIST, SPEED, OLD_ALT, OLD_SPEED, ACC_POWER}    # tych pól zegarka nie przepisujemy

LAG_SEARCH_S = 120       # w takim zakresie szukamy przesunięcia zegarów
LAG_WARN_S = 15
LAG_MIN_COMMON = 120     # tyle wspólnych sekund potrzeba, żeby porównać przebiegi
HR_DIFF_WARN = 10
MISSING_WARN = 0.1       # część jazdy bez zegarka, od której ostrzegamy
JUMP_KM, EDGE_S = 0.5, 60      # przeskok na start/metę w pierwszej lub ostatniej minucie
DROPOUT_W = 50           # zegarek: kręcisz, a moc 0; plik jazdy: co najmniej tyle — zanik czujnika

# pole okrążenia ← pole sesji
LAP_FROM_SESSION = {253: 253, 2: 2, 7: 7, 8: 8, 9: 9, 10: 10, 11: 11, 41: 48, 110: 124, 111: 125, 21: 22, 22: 23, 15: 16,
                    16: 17, 17: 18, 18: 19, 80: 92, 19: 20, 20: 21, 33: 34, 50: 57, 51: 58, 124: 150, 136: 169, 137: 170,
                    145: 178, 155: 196, 3: 3, 4: 4, 5: 38, 6: 39}


@dataclass
class WatchMerge:
    data: bytes
    lag_s: int = 0           # o tyle sekund zegar jazdy wyprzedza zegarek
    filled_s: int = 0        # sekundy, których zegarek nie nagrał
    dropouts_s: int = 0      # sekundy z uzupełnionym zanikiem mocy
    warnings: list[str] = field(default_factory=list)


def _of(msgs: list[Msg], num: int) -> list[Msg]:
    return [m for m in msgs if m.d.global_num == num]


def _by_time(msgs: list[Msg]) -> dict[int, Msg]:
    return {t: m for m in _of(msgs, MESG_RECORD) if (t := m.get(F_TIMESTAMP)) is not None}


def _extend(m: Msg, fields: list[tuple[int, int]]) -> Msg:
    """Kopia wiadomości z dodatkowymi (pustymi) polami, których nie miała; bez pól programisty."""
    size = sum(f.size for f in m.d.fields)
    have = {f.num for f in m.d.fields}
    new = [FieldDef(n, 2 if base == UINT16 else 4, base) for n, base in fields if n not in have]
    out = Msg(Definition(m.d.global_num, m.d.big_endian, m.d.fields + new, []), m.body[:size] + bytes(sum(f.size for f in new)))
    for f in new:
        out.clear(f.num)
    return out


def _without(m: Msg, nums: set[int]) -> Msg:
    fields, body, p = [], bytearray(), 0
    for f in m.d.fields:
        if f.num not in nums:
            fields.append(f)
            body += m.body[p:p + f.size]
        p += f.size
    return Msg(Definition(m.d.global_num, m.d.big_endian, fields, m.d.dev_fields), body + m.body[p:])


def _filled(m: Msg, values: dict[int, float | None]) -> Msg:
    """Kopia z nowymi wartościami; None — „brak danych”."""
    m = m.copy()
    for num, v in values.items():
        if v is None:
            m.clear(num)
        else:
            m.set(num, v)
    return m


def _mean(values: list) -> float | None:
    return sum(values) / len(values) if values else None


def _clock_lag(watch: dict[int, Msg], ride: dict[int, Msg]) -> tuple[int, float | None]:
    """(o ile sekund zegar jazdy wyprzedza zegarek, średnia różnica tętna przy tym przesunięciu).
    Porównujemy przebieg tętna (0 to brak czujnika); gdy plik jazdy go nie ma — mocy (wtedy bez różnicy tętna)."""
    for num in (HR, POWER):
        w, r = ({t: v for t, m in msgs.items() if (v := m.get(num)) is not None and (v or num == POWER)}
                for msgs in (watch, ride))
        best = None
        for lag in range(-LAG_SEARCH_S, LAG_SEARCH_S + 1):
            diff = [abs(v - r[t + lag]) for t, v in w.items() if t + lag in r]
            if len(diff) >= LAG_MIN_COMMON:
                score = (sum(diff) / len(diff), abs(lag), lag)
                best = min(best, score) if best else score
        if best:
            return best[2], best[0] if num == HR else None
    return 0, None


def _blank_record(records: list[Msg]) -> Msg:
    """Pusty punkt ze wszystkimi polami, jakie zegarek zapisywał, i miejscem na trasę z pliku jazdy."""
    fields: dict[int, FieldDef] = {}
    for d in {id(m.d): m.d for m in records}.values():
        for f in d.fields:
            fields.setdefault(f.num, f)
    d = Definition(MESG_RECORD, records[0].d.big_endian, list(fields.values()), [])
    out = _extend(Msg(d, bytearray(d.size)), [(LAT, SINT32), (LON, SINT32), (ALT, UINT32), (SPEED, UINT32), (DIST, UINT32),
                                              (ACC_POWER, UINT32)])
    for f in out.d.fields:
        out.clear(f.num)
    return out


def _cut_teleports(records: list[Msg]) -> None:
    """Zwift potrafi na początku albo na końcu przenieść kolarza na start lub metę; te punkty tracą pozycję i wysokość,
    inaczej do zjazdów doliczyłby się przeskok."""
    lo, hi = 0, len(records)
    pos = [(r.get(LAT), r.get(LON)) for r in records]
    for i in range(1, len(records)):
        a, b = pos[i - 1], pos[i]
        if None in a + b or _km((a[0] * SEMICIRCLE, a[1] * SEMICIRCLE), (b[0] * SEMICIRCLE, b[1] * SEMICIRCLE)) <= JUMP_KM:
            continue
        if i < EDGE_S:
            lo = i
        elif len(records) - i < EDGE_S:
            hi = min(hi, i)
    for r in records[:lo] + records[hi:]:
        for num in (LAT, LON, ALT):
            r.clear(num)


class _Stats:
    """Pola sesji policzone z połączonych punktów (cała jazda albo okrążenie)."""

    def __init__(self, session: Msg, records: list[Msg], ftp: int = 0):
        self.s = session
        self.ftp = ftp or session.get(S_FTP)
        self.rest = session.get(196) or 0                      # kalorie spoczynkowe całego nagrania
        self.active = max((session.get(11) or 0) - self.rest, 0)
        self.work = session.get(48) or sum(r.get(POWER) or 0 for r in records) or 1
        self.timer = session.get(8) or session.get(7) or 1

    def __call__(self, rs: list[Msg], start: int, elapsed: int, timer: int, dist: int, ascent: int | None) -> dict:
        def col(num: int) -> list[int]:
            return [v for v in (r.get(num) for r in rs) if v is not None]

        def ends(v: list) -> tuple:
            return (v[0], v[-1]) if v else (None, None)

        def span(v: list) -> tuple:
            return (min(v), max(v)) if v else (None, None)

        power = [r.get(POWER) or 0 for r in rs]
        cad, hr, temp, breath = col(CAD), [v for v in col(HR) if v], col(13), col(108)
        alt = [v / 5 - 500 for v in col(ALT)]
        lat, lon, potential, stamina, battery = col(LAT), col(LON), col(137), col(138), col(143)
        total = sum(power)
        np = normalized_power(power)
        intensity = np / self.ftp if np and self.ftp else None
        # kalorii i utraty wody nie ma w punktach: aktywne dzielimy według pracy, spoczynkowe według czasu
        share = total / self.work
        rest = self.rest * timer / self.timer
        cadence = _mean(cad) or 0
        heights = [round((v + 500) * 5) for v in (_mean(alt), min(alt), max(alt))] if alt else [None] * 3
        (lat0, lat1), (lon0, lon1), (pot0, pot1), (bat0, bat1) = ends(lat), ends(lon), ends(potential), ends(battery)
        (south, north), (west, east) = span(lat), span(lon)
        return {
            253: start, 2: start, 7: elapsed, 8: timer, 9: dist, 10: sum(cad) / 60, 11: self.active * share + rest,
            48: total, 124: dist * 10_000 / timer if timer else None, 125: span(col(SPEED))[1], 22: ascent,
            23: sum(max(a - b, 0) for a, b in zip(alt, alt[1:])), 16: _mean(hr), 17: span(hr)[1],
            18: int(cadence), 92: cadence % 1 * 128, 19: span(cad)[1], 20: _mean(power), 21: span(power)[1], 34: np,
            35: timer / 3.6e6 * intensity ** 2 * 1000 if intensity else None, 36: intensity * 1000 if intensity else None,
            57: _mean(temp), 58: span(temp)[1], 150: span(temp)[0], 169: _mean(breath), 170: span(breath)[1],
            180: span(breath)[0], 178: (self.s.get(178) or 0) * share or None, 196: rest or None,
            205: pot0, 206: pot1, 207: span(stamina)[0], 215: bat0, 216: bat1, 3: lat0, 4: lon0, 38: lat1, 39: lon1,
            29: north, 30: east, 31: south, 32: west, 126: heights[0], 127: heights[1], 128: heights[2]}


def merge_watch(watch: bytes, ride: bytes, keep_effect: bool = False, ftp: int = 0) -> WatchMerge:
    """Jazda z pliku `ride` z danymi z nagrania zegarka `watch`. keep_effect — zostaw efekt treningowy i obciążenie
    policzone przez zegarek (mają sens tylko wtedy, gdy nagranie obejmuje samą tę jazdę). ftp — do TSS i IF; 0 — z zegarka."""
    wm, profile = _parse(watch)
    rm, _ = _parse(ride)
    head = _of(wm, MESG_FILE_ID)
    if not head or head[0].get(FILE_ID_MANUFACTURER) != MANUFACTURER_GARMIN:
        raise FitError(tr("nagranie nie pochodzi z urządzenia Garmin"))
    ws, rs, watch_laps = _of(wm, MESG_SESSION), _of(rm, MESG_SESSION), _of(wm, MESG_LAP)
    if len(ws) != 1 or not watch_laps:
        raise FitError(tr("nieznany układ nagrania z zegarka"))
    if len(rs) != 1:
        raise FitError(tr("plik jazdy nie ma podsumowania"))
    w, r = _by_time(wm), _by_time(rm)
    if not w or not r:
        raise FitError(tr("w pliku nie ma punktów jazdy"))
    lag, hr_diff = _clock_lag(w, r)
    times = sorted(r)
    t0, t1, w0 = times[0], times[-1], min(w)
    res = WatchMerge(b"", lag)
    res.filled_s = sum(1 for t in times if t - lag not in w)
    if res.filled_s == len(times):
        raise FitError(tr("nagranie z zegarka nie obejmuje tej jazdy"))
    if abs(lag) > LAG_WARN_S:
        res.warnings.append(tr("zegarek i plik jazdy różnią się o {n} s — dane przesunięto").format(n=abs(lag)))
    if hr_diff is not None and hr_diff > HR_DIFF_WARN:
        res.warnings.append(tr("tętno z zegarka i z pliku jazdy różni się średnio o {n} — sprawdź, czy to ten sam "
                               "trening").format(n=round(hr_diff)))
    if res.filled_s > MISSING_WARN * len(times):
        res.warnings.append(tr("zegarek nie nagrał {n} min tej jazdy — tętno, moc i kadencja są tam z pliku jazdy").format(
            n=max(1, round(res.filled_s / 60))))

    records = _merge_records(w, r, times, lag, res)
    _cut_teleports(records)

    # podsumowanie jazdy i okrążenia z pliku jazdy, policzone z połączonych punktów
    stats = _Stats(ws[0], list(w.values()), ftp)
    elapsed = rs[0].get(7) or (t1 - t0) * 1000
    timer = rs[0].get(8) or elapsed
    dist = rs[0].get(9) or records[-1].get(DIST) or 0
    session = stats(records, t0, elapsed, timer, dist, rs[0].get(22))
    laps = []
    ride_laps = sorted((m for m in _of(rm, MESG_LAP) if m.get(2) is not None), key=lambda m: m.get(2))
    for i, m in enumerate(ride_laps):
        start = max(m.get(2), t0) if i else t0
        end = ride_laps[i + 1].get(2) if i + 1 < len(ride_laps) else t1 + 1
        part = [x for x in records if start <= x.get(F_TIMESTAMP) < end]
        if part and m.get(8):
            v = stats(part, start, m.get(7) or m.get(8), m.get(8), m.get(9) or 0, m.get(21))
            laps.append({**{lap: v[s] for lap, s in LAP_FROM_SESSION.items()}, 24: m.get(24)})
    if not laps:
        laps = [{lap: session[s] for lap, s in LAP_FROM_SESSION.items()}]
    for i, v in enumerate(laps):
        v.update({F_MESSAGE_INDEX: i, 39: VIRTUAL})
    session.update({6: VIRTUAL, 25: 0, 26: len(laps), S_FTP: stats.ftp})
    if not keep_effect:
        session[S_EFFECT] = 0

    res.data = fit_file(_write(wm, rm, records, session, laps, timer, t0, t1, w0, lag, keep_effect), profile)
    return res


def _merge_records(w: dict[int, Msg], r: dict[int, Msg], times: list[int], lag: int, res: WatchMerge) -> list[Msg]:
    blank = _blank_record(list(w.values()))
    out, total = [], 0
    for t in times:
        a, b, m = r[t], w.get(t - lag), blank.copy()
        if b is not None:
            p = 0
            for f in b.d.fields:
                q, g = m._find(f.num)
                if f.num not in FROM_RIDE and g and g.size == f.size:
                    m.body[q:q + g.size] = b.body[p:p + f.size]
                p += f.size
        m.set(F_TIMESTAMP, t)
        for num, old in ((LAT, None), (LON, None), (DIST, None), (ALT, OLD_ALT), (SPEED, OLD_SPEED)):
            v = a.get(num)
            m.set(num, v if v is not None or old is None else a.get(old))
        for num in (HR, CAD, POWER):
            if m.get(num) is None or (num == HR and not m.get(HR)):
                m.set(num, a.get(num))
        if m.get(POWER) == 0 and m.get(CAD) and (a.get(POWER) or 0) > DROPOUT_W:
            m.set(POWER, a.get(POWER))
            res.dropouts_s += 1
        total += m.get(POWER) or 0
        m.set(ACC_POWER, total)
        out.append(m)
    return out


def _write(wm: list[Msg], rm: list[Msg], records: list[Msg], session: dict, laps: list[dict], timer: int, t0: int, t1: int,
           w0: int, lag: int, keep_effect: bool) -> bytearray:
    """Zapis w układzie zegarka: nowsze mają podsumowanie przed punktami, starsze za nimi."""
    first = next(i for i, m in enumerate(wm) if m.d.global_num == MESG_RECORD)
    before, after = wm[:first], wm[first:]
    delta = t0 - w0
    created = next((m.get(FILE_ID_CREATED) for m in _of(rm, MESG_FILE_ID)), None)
    out = _Writer()

    def put(m: Msg, at: int) -> None:
        g = m.d.global_num
        if g == MESG_FILE_ID:
            m = _filled(m, {FILE_ID_CREATED: created or t0})
        elif g == MESG_SESSION:
            power = [(n, UINT16) for n in (34, 35, 36, S_FTP)] if session[36] else []      # zegarek bez FTP nie ma tych pól
            m = _filled(_extend(m, [(126, UINT32), (127, UINT32), (128, UINT32)] + power), {**session, F_TIMESTAMP: at})
            m = m if keep_effect else _without(m, S_EFFECT_FIELDS)
        elif g == MESG_LAP:
            for v in laps:
                out.write(_filled(m, v if at == t0 else {**v, F_TIMESTAMP: v[2] + round(v[7] / 1000)}))
            return
        elif g == MESG_ACTIVITY:
            local = m.get(5)
            shift = (local - m.get(F_TIMESTAMP)) if local is not None and m.get(F_TIMESTAMP) is not None else None
            if at == t0:
                local = None if local is None else local + delta
            elif shift is not None:
                local = at + shift
            m = _filled(m, {F_TIMESTAMP: at, 0: timer, 1: 1, 5: local})
        elif g == MESG_ZONES and session[S_FTP]:
            m = _filled(m, {ZONES_FTP: session[S_FTP]})
        elif g == MESG_SPORT:
            m = _filled(m, {1: VIRTUAL})
        elif g == MESG_FILE_CREATOR:
            m = _filled(m, {0: None})
        elif g == MESG_DEVICE_INFO:
            own = m.get(DEV_INFO_SOURCE) == SOURCE_LOCAL
            creator = m.get(DEV_INFO_DEVICE_INDEX) == DEVICE_INDEX_CREATOR          # jego model zmienia podpis
            m = _filled(m, {F_TIMESTAMP: at, **({DEV_INFO_SOFTWARE: None} if own or creator else {}),
                            **({DEV_INFO_PRODUCT: None} if own and not creator else {})})
        elif g == 162:                                          # powiązanie zegara urządzenia z czasem — kilka pól czasu
            m = m.copy()
            for f in m.d.fields:
                v = m.get(f.num)
                if f.size == 4 and v and abs(v - w0) < 86400:
                    m.set(f.num, v + delta)
        elif m.get(F_TIMESTAMP) is not None:
            m = _filled(m, {F_TIMESTAMP: at})
        out.write(m)

    template = _of(wm, MESG_EVENT)

    def event(t: int, kind: int) -> Msg:
        return _filled(template[0], {F_TIMESTAMP: t, 3: 0, E_EVENT: EVENT_TIMER, E_TYPE: kind, 4: 0}) if template \
            else _timer_event(t, kind)

    skipped = WHOLE_RECORDING | STREAM | {MESG_EVENT} | (set() if keep_effect else {MESG_EFFECT})
    summary = {MESG_LAP, MESG_SESSION, MESG_ACTIVITY} | ({MESG_EFFECT} if keep_effect else set())
    written: set[int] = set()
    for m in before:
        g = m.d.global_num
        if g in skipped or (g in (MESG_LAP, MESG_SESSION, MESG_ACTIVITY) and g in written):
            continue
        written.add(g)
        put(m, t0)

    stream: dict[int, list[Msg]] = {}
    now = w0
    for m in after:
        if m.d.global_num == MESG_RECORD:
            now = m.get(F_TIMESTAMP) or now
        elif m.d.global_num in STREAM:
            stream.setdefault(now + lag, []).append(m)
    pauses: dict[int, list[int]] = {}
    for m in _of(rm, MESG_EVENT):
        t = m.get(F_TIMESTAMP)
        if m.get(E_EVENT) == EVENT_TIMER and t is not None and t0 < t < t1 and m.get(E_TYPE) is not None:
            pauses.setdefault(t, []).append(m.get(E_TYPE))
    out.write(event(t0, TIMER_START))
    for m in records:
        t = m.get(F_TIMESTAMP)
        for kind in pauses.get(t, []):
            out.write(event(t, kind))
        out.write(m)
        for x in stream.get(t, []):
            out.write(x)
    out.write(event(t1, TIMER_STOP_ALL))

    end = t0 + round(session[7] / 1000)
    for g in (MESG_LAP, MESG_EFFECT, MESG_SESSION, MESG_ACTIVITY):      # kolejność jak w pliku zegarka
        m = next((m for m in after if m.d.global_num == g), None)
        if g in summary and g not in written and m is not None:
            put(m, max(end, t1))
    return out.out
