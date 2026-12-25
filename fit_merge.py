"""Scalanie kilku plików FIT (np. rozgrzewka i wyścig z jednego dnia) w jeden trening.

Rekordy, zdarzenia i okrążenia wszystkich plików trafiają do jednego pliku w kolejności
czasu. Między plikami jest pauza (zdarzenie stop → start, jak naciśnięcie stop na liczniku): z plików, a gdy któryś
jej nie zapisał — dopisana.
Dystans kolejnych plików jest doliczany do poprzednich, okrążenia są numerowane od nowa,
a sesja i aktywność są przeliczane: sumy (dystans, czas jazdy, kalorie, przewyższenie),
średnie ważone czasem jazdy (moc, tętno, kadencja) i maksima.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field

from fit_signature import (
    FIT_EPOCH, MESG_DEVICE_INFO, MESG_FIELD_DESCRIPTION, MESG_FILE_ID, MESG_RECORD, MESG_SESSION,
    Definition, FieldDef, FitError, _maybe_gunzip, fit_crc,
)
from i18n import tr

MESG_LAP = 19
MESG_EVENT = 21
MESG_ACTIVITY = 34
MESG_FILE_CREATOR = 49
MESG_DEVELOPER_DATA_ID = 207

FIRST_ONLY = {MESG_FILE_ID, MESG_FILE_CREATOR}
# opis urządzenia, pól i ustawień — z kolejnych plików tylko wtedy, gdy się różni
META = {MESG_DEVICE_INFO, MESG_FIELD_DESCRIPTION, MESG_DEVELOPER_DATA_ID, 2, 3, 7, 12, 26, 27}

F_TIMESTAMP = 253
F_MESSAGE_INDEX = 254
FILE_CREATED = 4
REC_DISTANCE = 5
REC_ACCUMULATED_POWER = 29

# sesja (numery pól z profilu FIT)
S_START_TIME, S_LAT, S_LON = 2, 3, 4
S_SPORT = 5
S_ELAPSED, S_TIMER, S_DISTANCE = 7, 8, 9
S_AVG_SPEED, S_ENH_AVG_SPEED = 14, 124
S_FIRST_LAP, S_NUM_LAPS = 25, 26
S_NP, S_TSS, S_IF = 34, 35, 36
S_SUM = (10, 11, 13, 22, 23, 35, 48, 59)          # cykle, kalorie, kcal tłuszczu, podjazdy, zjazdy, TSS, praca, czas ruchu
S_MAX = (15, 17, 19, 21, 58, 125)                 # maks. prędkość, tętno, kadencja, moc, temperatura
S_MIN = (64,)                                     # min. tętno
S_AVG = (16, 18, 20, 57)                          # śr. tętno, kadencja, moc, temperatura
S_BOX_MAX, S_BOX_MIN = (29, 30), (31, 32)         # narożniki NE / SW
A_TIMER, A_NUM_SESSIONS = 0, 1
E_EVENT, E_TYPE = 0, 1
EVENT_TIMER = 0
TIMER_START, TIMER_STOP_ALL = 0, 4
TIMER_STOPS = {1, TIMER_STOP_ALL, 8, 9}            # stop, stop_all, stop_disable, stop_disable_all
TIMER_EVENT = Definition(MESG_EVENT, False, [FieldDef(F_TIMESTAMP, 4, 0x86), FieldDef(E_EVENT, 1, 0x00),
                                             FieldDef(E_TYPE, 1, 0x00)], [])
REC_LAT, REC_LON = 0, 1
LAP_POSITIONS = (3, 4, 5, 6)                      # start/koniec okrążenia
SEMICIRCLE = 180 / 2 ** 31
# Jazda, która zaczęła się dalej od najdłuższej, traci GPS, żeby mapa nie rysowała linii przez pół globu. W tej granicy są
# sąsiednie światy Zwifta: Watopia, Makuri Islands i Crit City (do ok. 196 km), Londyn i Yorkshire (293), Yorkshire i Szkocja
# (298–362, zależnie od startu) oraz Londyn i Paryż (341); następną parę dzieli ponad 450 km.
SAME_PLACE_KM = 350

_UNSIGNED = {0x00: 1, 0x02: 1, 0x0A: 1, 0x84: 2, 0x8B: 2, 0x86: 4, 0x8C: 4, 0x8F: 8, 0x90: 8}
_SIGNED = {0x01: 1, 0x83: 2, 0x85: 4, 0x8E: 8}
_ZERO_INVALID = {0x0A, 0x8B, 0x8C, 0x90}


@dataclass
class Msg:
    d: Definition
    body: bytearray

    def _find(self, num: int) -> tuple[int, FieldDef | None]:
        p = 0
        for f in self.d.fields:
            if f.num == num:
                return p, f
            p += f.size
        return 0, None

    def get(self, num: int) -> int | None:
        p, f = self._find(num)
        if f is None:
            return None
        raw = bytes(self.body[p:p + f.size])
        order = "big" if self.d.big_endian else "little"
        if _UNSIGNED.get(f.base) == f.size:
            v = int.from_bytes(raw, order)
            if v == (1 << (8 * f.size)) - 1 or (f.base in _ZERO_INVALID and v == 0):
                return None
            return v
        if _SIGNED.get(f.base) == f.size:
            v = int.from_bytes(raw, order, signed=True)
            return None if v == (1 << (8 * f.size - 1)) - 1 else v
        return None

    def set(self, num: int, value: int | None) -> None:
        p, f = self._find(num)
        if f is None or value is None:
            return
        order = "big" if self.d.big_endian else "little"
        value = int(round(value))
        if _UNSIGNED.get(f.base) == f.size:
            value = max(0, min(value, (1 << (8 * f.size)) - 2))
            self.body[p:p + f.size] = value.to_bytes(f.size, order)
        elif _SIGNED.get(f.base) == f.size:
            lim = 1 << (8 * f.size - 1)
            value = max(-lim, min(value, lim - 2))
            self.body[p:p + f.size] = value.to_bytes(f.size, order, signed=True)

    def clear(self, num: int) -> None:
        """Ustawia pole na wartość „brak danych”."""
        p, f = self._find(num)
        if f is None:
            return
        if _SIGNED.get(f.base) == f.size:
            inv = ((1 << (8 * f.size - 1)) - 1).to_bytes(f.size, "big" if self.d.big_endian else "little")
        elif f.base in _ZERO_INVALID:
            inv = bytes(f.size)
        else:
            inv = b"\xff" * f.size
        self.body[p:p + f.size] = inv

    def copy(self) -> "Msg":
        return Msg(self.d, bytearray(self.body))


@dataclass
class _Part:
    start: int            # czas FIT (s od 1989-12-31)
    end: int
    msgs: list[Msg]
    session: Msg
    activity: Msg | None
    profile: bytes        # bajty 1–3 nagłówka (protokół, wersja profilu)


@dataclass
class MergeResult:
    data: bytes
    parts: int
    gaps_s: list[int] = field(default_factory=list)   # przerwy między plikami
    warnings: list[str] = field(default_factory=list)
    gps_removed: list[int] = field(default_factory=list)   # czasy startu (uniksowe) jazd bez GPS w wyniku


def _first_position(msgs: list[Msg]) -> tuple[float, float] | None:
    for m in msgs:
        if m.d.global_num == MESG_RECORD:
            lat, lon = m.get(REC_LAT), m.get(REC_LON)
            if lat is not None and lon is not None and (lat, lon) != (0, 0):
                return lat * SEMICIRCLE, lon * SEMICIRCLE
    return None


def ride_track(data: bytes) -> list[tuple[float, float]]:
    """Trasa jazdy: kolejne pozycje w stopniach."""
    out = []
    for m in _parse(data)[0]:
        if m.d.global_num == MESG_RECORD:
            lat, lon = m.get(REC_LAT), m.get(REC_LON)
            if lat is not None and lon is not None and (lat, lon) != (0, 0):
                out.append((lat * SEMICIRCLE, lon * SEMICIRCLE))
    return out


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    import math
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(min(1.0, math.sqrt(h)))


def loses_route(rides: list[tuple[float, tuple[float, float] | None]]) -> list[bool]:
    """Które ze scalanych jazd tracą trasę GPS: te, które zaczęły się dalej niż SAME_PLACE_KM od najdłuższej (w odległym
    świecie Zwifta). rides — (czas jazdy, pierwsza pozycja albo None) w kolejności startu; z tego samego korzysta podgląd w oknie."""
    ref = max(rides, key=lambda r: r[0])[1] if rides else None
    return [bool(ref and pos and _km(ref, pos) > SAME_PLACE_KM) for _, pos in rides]


def _end(msgs: list[Msg], session: Msg) -> int | None:
    """Koniec jazdy. MyWhoosh i zegarki Garmina wpisują w czasie sesji jej początek, więc liczy się też ostatni punkt i długość
    jazdy. Zwift wpisuje chwilę zapisania, zwykle trochę po ostatnim punkcie."""
    ends = _vals([session, *(m for m in msgs if m.d.global_num == MESG_RECORD)], F_TIMESTAMP)
    start, elapsed = session.get(S_START_TIME), session.get(S_ELAPSED)
    if start is not None and elapsed is not None:
        ends.append(start + elapsed // 1000)
    return max(ends, default=None)


def _parse(data: bytes) -> tuple[list[Msg], bytes]:
    data = _maybe_gunzip(bytes(data))
    if len(data) < 14 or data[8:12] != b".FIT":
        raise FitError(tr("to nie jest plik FIT"))
    hsize = data[0]
    if hsize not in (12, 14):
        raise FitError(tr("nieobsługiwany rozmiar nagłówka: {hsize}").format(hsize=hsize))
    end = hsize + struct.unpack("<I", data[4:8])[0]
    if end > len(data):
        raise FitError(tr("plik jest ucięty"))
    defs: dict[int, Definition] = {}
    msgs: list[Msg] = []
    pos = hsize
    while pos < end:
        header = data[pos]
        if header & 0x80:
            raise FitError(tr("plik używa skróconych znaczników czasu — scalanie takich plików nie jest obsługiwane"))
        if header & 0x40:
            big = data[pos + 2] == 1
            gnum = struct.unpack(">H" if big else "<H", data[pos + 3:pos + 5])[0]
            nf = data[pos + 5]
            p = pos + 6
            fields = [FieldDef(data[p + i * 3], data[p + i * 3 + 1], data[p + i * 3 + 2]) for i in range(nf)]
            p += nf * 3
            dev: list[tuple[int, int, int]] = []
            if header & 0x20:
                nd = data[p]
                dev = [(data[p + 1 + i * 3], data[p + 2 + i * 3], data[p + 3 + i * 3]) for i in range(nd)]
                p += 1 + nd * 3
            defs[header & 0x0F] = Definition(gnum, big, fields, dev)
            pos = p
            continue
        d = defs.get(header & 0x0F)
        if d is None:
            raise FitError(tr("brak definicji dla lokalnego typu {x} (bajt {pos})").format(x=header & 0x0F, pos=pos))
        msgs.append(Msg(d, bytearray(data[pos + 1:pos + 1 + d.size])))
        pos += 1 + d.size
    if pos != end:
        raise FitError(tr("ostatnia wiadomość wychodzi poza obszar danych — plik uszkodzony"))
    return msgs, bytes(data[1:4])


def _def_key(d: Definition) -> tuple:
    return (d.global_num, d.big_endian, tuple((f.num, f.size, f.base) for f in d.fields), tuple(d.dev_fields))


class _Writer:
    """Zapisuje wiadomości, przydzielając lokalne numery definicji na nowo."""

    def __init__(self) -> None:
        self.out = bytearray()
        self.slot_of: dict[tuple, int] = {}
        self.key_in: list[tuple | None] = [None] * 16
        self.next = 0

    def write(self, m: Msg) -> None:
        key = _def_key(m.d)
        local = self.slot_of.get(key)
        if local is None:
            local, self.next = self.next, (self.next + 1) % 16
            old = self.key_in[local]
            if old is not None:
                del self.slot_of[old]
            self.key_in[local], self.slot_of[key] = key, local
            hdr = 0x40 | local | (0x20 if m.d.dev_fields else 0)
            self.out += Definition(m.d.global_num, m.d.big_endian, m.d.fields, m.d.dev_fields).encode(hdr)
        self.out.append(local)
        self.out += m.body


def fit_file(messages: bytes, profile: bytes) -> bytes:
    """Kompletny plik: nagłówek (profile — jego bajty 1–3), wiadomości i sumy kontrolne."""
    hdr = bytes([14]) + profile + struct.pack("<I", len(messages)) + b".FIT"
    body = hdr + struct.pack("<H", fit_crc(hdr)) + bytes(messages)
    return body + struct.pack("<H", fit_crc(body))


def _vals(msgs: list[Msg], num: int) -> list[int]:
    return [v for v in (m.get(num) for m in msgs) if v is not None]


def _timer_event(timestamp: int, kind: int) -> Msg:
    return Msg(TIMER_EVENT, bytearray(struct.pack("<IBB", timestamp, EVENT_TIMER, kind)))


def _timer_kinds(part: _Part) -> list[int | None]:
    return [m.get(E_TYPE) for m in part.msgs if m.d.global_num == MESG_EVENT and m.get(E_EVENT) == EVENT_TIMER]


def file_created(data: bytes) -> int | None:
    """Data utworzenia pliku (file_id), w sekundach czasu FIT."""
    return next((m.get(FILE_CREATED) for m in _parse(data)[0] if m.d.global_num == MESG_FILE_ID), None)


def merge_fit(datas: list[bytes], created_shift_s: int = 0) -> MergeResult:
    """Skleja pliki FIT jednego sportu w jeden trening (kolejność wg czasu startu).
    created_shift_s — o ile przesunąć datę utworzenia pliku, przejętą z pierwszej jazdy (po niej Strava rozpoznaje duplikaty)."""
    if len(datas) < 2:
        raise FitError(tr("do scalenia potrzebne są co najmniej dwa pliki"))
    parts: list[_Part] = []
    for i, data in enumerate(datas, 1):
        msgs, profile = _parse(data)
        sessions = [m for m in msgs if m.d.global_num == MESG_SESSION]
        if len(sessions) != 1:
            raise FitError(tr("plik nr {i} ma {n} sesji — scalać można tylko pojedyncze treningi").format(i=i, n=len(sessions)))
        s = sessions[0]
        start, end = s.get(S_START_TIME), _end(msgs, s)
        if start is None or end is None:
            raise FitError(tr("plik nr {i} nie ma czasu startu lub końca").format(i=i))
        acts = [m for m in msgs if m.d.global_num == MESG_ACTIVITY]
        parts.append(_Part(start, end, msgs, s, acts[-1] if acts else None, profile))
    parts.sort(key=lambda p: p.start)
    if len({p.session.get(S_SPORT) for p in parts}) > 1:
        raise FitError(tr("treningi mają różne dyscypliny sportu — nie da się ich scalić"))
    gaps = []
    for a, b in zip(parts, parts[1:]):
        if b.start < a.end:
            raise FitError(tr("treningi nakładają się w czasie — nie da się ich scalić"))
        gaps.append(b.start - a.end)

    timers = [p.session.get(S_TIMER) or 0 for p in parts]
    strip = loses_route([(t, _first_position(p.msgs)) for t, p in zip(timers, parts)])

    w = _Writer()
    seen_meta: set[tuple] = set()
    dist_off = power_off = 0
    n_laps = 0
    for i, part in enumerate(parts):
        last_dist = last_power = None
        timer_kinds = _timer_kinds(part)
        if i and gaps[i - 1] and timer_kinds[:1] != [TIMER_START]:
            w.write(_timer_event(part.start, TIMER_START))
        for m in part.msgs:
            g = m.d.global_num
            if g in (MESG_SESSION, MESG_ACTIVITY) or (i and g in FIRST_ONLY):
                continue
            if g in META:
                k = (_def_key(m.d), bytes(m.body))
                if k in seen_meta:
                    continue
                seen_meta.add(k)
            m = m.copy()
            if g == MESG_RECORD:
                dist = m.get(REC_DISTANCE)
                if dist is not None:
                    last_dist = dist
                    m.set(REC_DISTANCE, dist + dist_off)
                pw = m.get(REC_ACCUMULATED_POWER)
                if pw is not None:
                    last_power = pw
                    m.set(REC_ACCUMULATED_POWER, pw + power_off)
                if strip[i]:
                    m.clear(REC_LAT)
                    m.clear(REC_LON)
            elif g == MESG_FILE_ID and (created := m.get(FILE_CREATED)) is not None:
                m.set(FILE_CREATED, created + created_shift_s)
            elif g == MESG_LAP:
                m.set(F_MESSAGE_INDEX, n_laps)
                n_laps += 1
                if strip[i]:
                    for n in LAP_POSITIONS:
                        m.clear(n)
            w.write(m)
        if i < len(gaps) and gaps[i] and not (timer_kinds and timer_kinds[-1] in TIMER_STOPS):
            w.write(_timer_event(part.end, TIMER_STOP_ALL))
        dist_off += last_dist if last_dist is not None else (part.session.get(S_DISTANCE) or 0)
        power_off += last_power or 0

    sessions = [p.session for p in parts]
    kept = [p.session for p, s in zip(parts, strip) if not s]       # z GPS (najdłuższa zawsze tu jest)
    first, last = parts[0], parts[-1]
    timer = sum(timers)
    tmpl = sessions[max(range(len(sessions)), key=lambda j: timers[j])]
    S = tmpl.copy()
    S.set(F_TIMESTAMP, last.end)
    S.set(S_START_TIME, first.start)
    S.set(S_LAT, kept[0].get(S_LAT))
    S.set(S_LON, kept[0].get(S_LON))
    S.set(S_ELAPSED, (last.end - first.start) * 1000)
    S.set(S_TIMER, timer)
    S.set(F_MESSAGE_INDEX, 0)
    S.set(S_FIRST_LAP, 0)
    S.set(S_NUM_LAPS, n_laps)
    for n in S_SUM:
        if (v := _vals(sessions, n)):
            S.set(n, sum(v))
    for n in S_MAX:
        if (v := _vals(sessions, n)):
            S.set(n, max(v))
    for n in S_MIN:
        if (v := _vals(sessions, n)):
            S.set(n, min(v))
    for n in S_BOX_MAX:
        if (v := _vals(kept, n)):
            S.set(n, max(v))
    for n in S_BOX_MIN:
        if (v := _vals(kept, n)):
            S.set(n, min(v))
    for n in S_AVG:
        pairs = [(s.get(n), t) for s, t in zip(sessions, timers) if s.get(n) is not None and t]
        if pairs:
            S.set(n, sum(v * t for v, t in pairs) / sum(t for _, t in pairs))
    dist = sum(_vals(sessions, S_DISTANCE))
    S.set(S_DISTANCE, dist)
    if timer:
        speed = dist * 10_000 / timer          # (dist/100 m) / (timer/1000 s) · 1000
        S.set(S_AVG_SPEED, speed)
        S.set(S_ENH_AVG_SPEED, speed)
    np_pairs = [(s.get(S_NP), t) for s, t in zip(sessions, timers) if s.get(S_NP) and t]
    if np_pairs:
        np_new = (sum(v ** 4 * t for v, t in np_pairs) / sum(t for _, t in np_pairs)) ** 0.25
        if tmpl.get(S_NP) and tmpl.get(S_IF):
            S.set(S_IF, tmpl.get(S_IF) * np_new / tmpl.get(S_NP))
        S.set(S_NP, np_new)
    w.write(S)

    warnings = []
    if last.activity is not None:
        A = last.activity.copy()
        A.set(A_TIMER, timer)
        A.set(A_NUM_SESSIONS, 1)
        w.write(A)
    else:
        warnings.append(tr("pliki nie miały wiadomości activity — scalony plik też jej nie ma"))

    removed = [p.start + FIT_EPOCH for p, s in zip(parts, strip) if s]
    return MergeResult(fit_file(w.out, first.profile), len(parts), gaps, warnings, removed)
