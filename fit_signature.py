"""Zmiana podpisu urządzenia w pliku FIT (producent, produkt, numer seryjny).

Moduł przepisuje plik na poziomie bajtów: wszystkie wiadomości poza
file_id (global 0) i device_info (global 23, urządzenie "creator") są
kopiowane bez zmian; na życzenie uzupełniane są też wskazane pola
podsumowania jazdy (session, global 18 — zob. power_stats.py).
Na końcu przeliczane są rozmiar danych i sumy CRC.

Użycie z linii poleceń:
    python fit_signature.py wejscie.fit wyjscie.fit [--product 4267] [--serial 1234567890]
"""

from __future__ import annotations

import argparse
import gzip
import struct
import zlib
from dataclasses import dataclass, field
from i18n import tr

# --- stałe profilu FIT ------------------------------------------------------

MESG_FILE_ID = 0
MESG_DEVICE_INFO = 23

MANUFACTURER_GARMIN = 1

# numery pól
FILE_ID_MANUFACTURER = 1
FILE_ID_PRODUCT = 2
FILE_ID_SERIAL = 3
FILE_ID_PRODUCT_NAME = 8

DEV_INFO_DEVICE_INDEX = 0
DEV_INFO_MANUFACTURER = 2
DEV_INFO_SERIAL = 3
DEV_INFO_PRODUCT = 4
DEV_INFO_PRODUCT_NAME = 27

# typy bazowe
BASE_UINT8 = 0x02
BASE_STRING = 0x07
BASE_UINT16 = 0x84
BASE_UINT32Z = 0x8C

DEVICE_INDEX_CREATOR = 0

MANUFACTURER_NAMES = {
    1: "garmin", 15: "dynastream", 23: "suunto", 32: "wahoo_fitness",
    255: "development", 260: "zwift", 265: "strava", 267: "bryton",
    282: "the_sufferfest", 289: "hammerhead", 294: "coros",
}

# Domyślny podpis — taki jak w pliku-wzorcu z Pobranych.
DEFAULT_PRODUCT = 4267
DEFAULT_SERIAL = 1234567890

_CRC_TABLE = (
    0x0000, 0xCC01, 0xD801, 0x1400, 0xF001, 0x3C00, 0x2800, 0xE401,
    0xA001, 0x6C00, 0x7800, 0xB401, 0x5000, 0x9C01, 0x8801, 0x4400,
)


class FitError(Exception):
    """Plik nie jest poprawnym plikiem FIT albo ma nieobsługiwaną budowę."""


def fit_crc(data: bytes, crc: int = 0) -> int:
    table = _CRC_TABLE
    for byte in data:
        tmp = table[crc & 0xF]
        crc = (crc >> 4) & 0x0FFF
        crc = crc ^ tmp ^ table[byte & 0xF]
        tmp = table[crc & 0xF]
        crc = (crc >> 4) & 0x0FFF
        crc = crc ^ tmp ^ table[(byte >> 4) & 0xF]
    return crc


def manufacturer_name(code: int | None) -> str:
    if code is None:
        return tr("brak")
    return MANUFACTURER_NAMES.get(code, str(code))


# --- struktury --------------------------------------------------------------

@dataclass
class FieldDef:
    num: int
    size: int
    base: int


@dataclass
class Definition:
    global_num: int
    big_endian: bool
    fields: list[FieldDef]
    dev_fields: list[tuple[int, int, int]]  # (num, size, dev_data_index)
    reserved: int = 0
    # Jeśli definicja została rozszerzona, tu trafia nowa lista pól.
    out_fields: list[FieldDef] | None = None

    @property
    def size(self) -> int:
        return sum(f.size for f in self.fields) + sum(d[1] for d in self.dev_fields)

    def encode(self, header: int) -> bytes:
        fields = self.out_fields if self.out_fields is not None else self.fields
        out = bytearray([header, self.reserved, 1 if self.big_endian else 0])
        out += struct.pack(">H" if self.big_endian else "<H", self.global_num)
        out.append(len(fields))
        for f in fields:
            out += bytes((f.num, f.size, f.base))
        if self.dev_fields:
            out.append(len(self.dev_fields))
            for num, size, idx in self.dev_fields:
                out += bytes((num, size, idx))
        return bytes(out)


@dataclass
class Signature:
    manufacturer: int | None = None
    product: int | None = None
    serial: int | None = None

    def __str__(self) -> str:
        none = tr("brak")
        return tr("producent {manufacturer}, produkt {product}, nr seryjny {serial}").format(
            manufacturer=manufacturer_name(self.manufacturer),
            product=self.product if self.product is not None else none,
            serial=self.serial if self.serial is not None else none)


@dataclass
class RewriteResult:
    data: bytes
    before: Signature
    after: Signature
    file_id_changed: int = 0
    device_info_changed: int = 0
    warnings: list[str] = field(default_factory=list)


# --- pomocnicze kodowanie wartości -----------------------------------------

_INVALID = {BASE_UINT8: 0xFF, BASE_UINT16: 0xFFFF, BASE_UINT32Z: 0, BASE_STRING: 0}


def _decode_uint(raw: bytes, big_endian: bool) -> int:
    return int.from_bytes(raw, "big" if big_endian else "little")


def _encode_uint(value: int, size: int, big_endian: bool) -> bytes:
    if value >= 1 << (8 * size):
        raise FitError(tr("wartość {value} nie mieści się w polu o rozmiarze {size} B").format(value=value, size=size))
    return value.to_bytes(size, "big" if big_endian else "little")


def _invalid_bytes(f: FieldDef, big_endian: bool) -> bytes:
    if f.base == BASE_STRING:
        return bytes(f.size)
    inv = _INVALID.get(f.base, 0xFFFFFFFF)
    if inv == 0:
        return bytes(f.size)
    return _encode_uint(inv & ((1 << (8 * f.size)) - 1), f.size, big_endian)


def _uint_or_none(raw: bytes | None, base: int, big_endian: bool) -> int | None:
    if raw is None:
        return None
    v = _decode_uint(raw, big_endian)
    if base == BASE_UINT32Z and v == 0:
        return None
    if v == (1 << (8 * len(raw))) - 1:
        return None
    return v


# --- główna funkcja ----------------------------------------------------------

def _maybe_gunzip(data: bytes) -> bytes:
    if data[:2] == b"\x1f\x8b":
        try:
            return gzip.decompress(data)
        except (OSError, EOFError, zlib.error) as e:      # ucięte albo uszkodzone archiwum
            raise FitError(tr("uszkodzony plik")) from e
    return data


def is_fit(data: bytes) -> bool:
    try:
        data = _maybe_gunzip(data)
    except FitError:
        return False
    return len(data) >= 12 and data[8:12] == b".FIT"


def rewrite_signature(data: bytes,
                      product: int = DEFAULT_PRODUCT,
                      serial: int = DEFAULT_SERIAL,
                      manufacturer: int = MANUFACTURER_GARMIN,
                      session: dict[int, int] | None = None) -> RewriteResult:
    """Zwraca nowy plik FIT z podpisem producent/produkt/nr seryjny. session — wartości do wpisania w podsumowaniu
    jazdy (numer pola → wartość w skali FIT); pola, których plik nie ma, są dodawane jako uint16."""
    data = _maybe_gunzip(bytes(data))
    if len(data) < 14 or data[8:12] != b".FIT":
        raise FitError(tr("to nie jest plik FIT (brak sygnatury .FIT)"))

    hsize = data[0]
    if hsize not in (12, 14):
        raise FitError(tr("nieobsługiwany rozmiar nagłówka: {hsize}").format(hsize=hsize))
    data_size = struct.unpack("<I", data[4:8])[0]
    end = hsize + data_size
    if end + 2 > len(data):
        raise FitError(tr("plik jest ucięty (rozmiar danych w nagłówku większy niż plik)"))

    warnings: list[str] = []
    stored_crc = struct.unpack("<H", data[end:end + 2])[0]
    if fit_crc(data[:end]) != stored_crc:
        warnings.append(tr("suma CRC oryginalnego pliku się nie zgadzała — przeliczono nową"))
    if len(data) > end + 2:
        warnings.append(tr("plik zawierał dodatkowe dane za pierwszym plikiem FIT — pominięto je"))

    before = Signature()
    after = Signature(manufacturer, product, serial)
    result_counts = {"file_id": 0, "device_info": 0}

    defs: dict[int, Definition] = {}
    out = bytearray()
    pos = hsize

    def transform(d: Definition, body: bytes) -> bytes:
        if d.out_fields is None:
            return body
        # rozbij na pola
        values: dict[int, bytes] = {}
        p = 0
        for f in d.fields:
            values[f.num] = body[p:p + f.size]
            p += f.size
        dev_raw = body[p:]

        overrides: dict[int, int | bytes] = {}
        if d.global_num == MESG_FILE_ID:
            fbase = {f.num: f.base for f in d.fields}
            if before.manufacturer is None and before.product is None:
                before.manufacturer = _uint_or_none(values.get(FILE_ID_MANUFACTURER), BASE_UINT16, d.big_endian)
                before.product = _uint_or_none(values.get(FILE_ID_PRODUCT), BASE_UINT16, d.big_endian)
                before.serial = _uint_or_none(values.get(FILE_ID_SERIAL), fbase.get(FILE_ID_SERIAL, BASE_UINT32Z), d.big_endian)
            overrides = {FILE_ID_MANUFACTURER: manufacturer, FILE_ID_PRODUCT: product,
                         FILE_ID_SERIAL: serial, FILE_ID_PRODUCT_NAME: b""}
            result_counts["file_id"] += 1
        elif d.global_num == MESG_DEVICE_INFO:
            idx_raw = values.get(DEV_INFO_DEVICE_INDEX)
            is_creator = idx_raw is not None and idx_raw[0] == DEVICE_INDEX_CREATOR
            if is_creator:
                overrides = {DEV_INFO_MANUFACTURER: manufacturer, DEV_INFO_PRODUCT: product,
                             DEV_INFO_SERIAL: serial, DEV_INFO_PRODUCT_NAME: b""}
                result_counts["device_info"] += 1
        elif d.global_num == MESG_SESSION:
            overrides = dict(session)

        new = bytearray()
        for f in d.out_fields:
            if f.num in overrides:
                v = overrides[f.num]
                if isinstance(v, bytes):  # wyczyść nazwę produktu
                    new += bytes(f.size)
                else:
                    new += _encode_uint(v, f.size, d.big_endian)
            elif f.num in values:
                new += values[f.num]
            else:
                new += _invalid_bytes(f, d.big_endian)
        return bytes(new) + dev_raw

    while pos < end:
        header = data[pos]
        if header & 0x80:  # nagłówek ze skompresowanym czasem
            local = (header >> 5) & 0x3
            d = defs.get(local)
            if d is None:
                raise FitError(tr("brak definicji dla lokalnego typu {local} (bajt {pos})").format(local=local, pos=pos))
            body = data[pos + 1:pos + 1 + d.size]
            out.append(header)
            out += transform(d, body)
            pos += 1 + d.size
        elif header & 0x40:  # definicja
            local = header & 0x0F
            has_dev = bool(header & 0x20)
            reserved = data[pos + 1]
            big = data[pos + 2] == 1
            gnum = struct.unpack(">H" if big else "<H", data[pos + 3:pos + 5])[0]
            nf = data[pos + 5]
            p = pos + 6
            fields = [FieldDef(data[p + i * 3], data[p + i * 3 + 1], data[p + i * 3 + 2]) for i in range(nf)]
            p += nf * 3
            dev_fields: list[tuple[int, int, int]] = []
            if has_dev:
                nd = data[p]
                p += 1
                dev_fields = [(data[p + i * 3], data[p + i * 3 + 1], data[p + i * 3 + 2]) for i in range(nd)]
                p += nd * 3
            d = Definition(gnum, big, fields, dev_fields, reserved)
            if gnum in (MESG_FILE_ID, MESG_DEVICE_INFO) or (gnum == MESG_SESSION and session):
                if gnum == MESG_FILE_ID:
                    needed = [(FILE_ID_MANUFACTURER, 2, BASE_UINT16), (FILE_ID_PRODUCT, 2, BASE_UINT16),
                              (FILE_ID_SERIAL, 4, BASE_UINT32Z)]
                elif gnum == MESG_SESSION:
                    needed = [(n, 2, BASE_UINT16) for n in session]
                else:
                    needed = [(DEV_INFO_MANUFACTURER, 2, BASE_UINT16), (DEV_INFO_PRODUCT, 2, BASE_UINT16),
                              (DEV_INFO_SERIAL, 4, BASE_UINT32Z)]
                present = {f.num for f in fields}
                d.out_fields = list(fields) + [FieldDef(n, s, b) for n, s, b in needed if n not in present]
                out += d.encode(header)
            else:
                out += data[pos:p]
            defs[local] = d
            pos = p
        else:  # wiadomość z danymi
            local = header & 0x0F
            d = defs.get(local)
            if d is None:
                raise FitError(tr("brak definicji dla lokalnego typu {local} (bajt {pos})").format(local=local, pos=pos))
            body = data[pos + 1:pos + 1 + d.size]
            out.append(header)
            out += transform(d, body)
            pos += 1 + d.size

    if pos != end:
        raise FitError(tr("ostatnia wiadomość wychodzi poza obszar danych — plik uszkodzony"))
    if result_counts["file_id"] == 0:
        raise FitError(tr("w pliku nie ma wiadomości file_id"))
    if result_counts["device_info"] == 0:
        warnings.append(tr("brak device_info dla urządzenia 'creator' — zmieniono tylko file_id"))

    hdr = bytearray(data[:hsize])
    hdr[4:8] = struct.pack("<I", len(out))
    if hsize == 14:
        hdr[12:14] = struct.pack("<H", fit_crc(bytes(hdr[:12])))
    body = bytes(hdr) + bytes(out)
    final = body + struct.pack("<H", fit_crc(body))

    return RewriteResult(final, before, after, result_counts["file_id"],
                         result_counts["device_info"], warnings)


# --- szybki odczyt podsumowania (do listy treningów) -------------------------

MESG_SESSION = 18
FIT_EPOCH = 631065600  # 1989-12-31 00:00:00 UTC

SPORT_NAMES = {0: "inny", 1: "bieg", 2: "rower", 5: "pływanie", 11: "chód", 17: "wędrówka"}


MESG_RECORD = 20
FIELD_TIMESTAMP = 253
MESG_FIELD_DESCRIPTION = 206
SEMICIRCLE = 180 / 2 ** 31

# Środki światów Zwifta (wirtualne współrzędne GPS) — do automatycznej nazwy.
ZWIFT_WORLDS = (
    ("Watopia", -11.64, 166.95),
    ("Makuri Islands", -10.77, 165.83),
    ("Crit City", -10.38, 165.80),
    ("Francja", -21.70, 166.17),
    ("Nowy Jork", 40.77, -73.97),
    ("Londyn", 51.50, -0.12),
    ("Richmond", 37.54, -77.43),
    ("Paryż", 48.86, 2.31),
    ("Innsbruck", 47.27, 11.40),
    ("Yorkshire", 53.99, -1.55),
    ("Szkocja", 55.90, -5.20),
)
WORLD_RADIUS_KM = 120
OTHER_PLATFORMS = {331: "MyWhoosh"}      # producent wpisany w pliku


def zwift_world(lat: float | None, lon: float | None) -> str:
    if lat is None or lon is None:
        return ""
    import math
    best, best_d = "", WORLD_RADIUS_KM
    for name, wl, wo in ZWIFT_WORLDS:
        dx = (lon - wo) * 111.3 * math.cos(math.radians((lat + wl) / 2))
        dy = (lat - wl) * 111.3
        d = math.hypot(dx, dy)
        if d < best_d:
            best, best_d = name, d
    return best


@dataclass
class FitSummary:
    start: float | None = None        # czas uniksowy (UTC)
    elapsed_s: float | None = None
    timer_s: float | None = None
    distance_m: float | None = None
    sport: str = ""
    avg_power: int | None = None
    avg_hr: int | None = None
    ascent_m: int | None = None       # przewyższenie (total_ascent)
    manufacturer: int | None = None
    product: int | None = None
    lat: float | None = None          # pierwsza pozycja
    lon: float | None = None
    workout: bool = False             # trening strukturalny (moc docelowa w większości punktów)

    @property
    def world(self) -> str:
        return zwift_world(self.lat, self.lon)

    def place(self) -> str:
        """Gdzie była jazda, do pokazania w oknie: świat Zwifta albo nazwa innej platformy."""
        if self.manufacturer in OTHER_PLATFORMS:       # ich trasy bywają w miejscach światów Zwifta (Londyn, Paryż…)
            return OTHER_PLATFORMS[self.manufacturer]
        if self.lat is None or self.lon is None:
            return tr("bez trasy GPS")
        return tr(self.world) if self.world else tr("nieznany świat")

    def default_name(self) -> str:
        kind = tr("trening") if self.workout else tr("jazda")
        if self.manufacturer in OTHER_PLATFORMS:       # ich trasy bywają w miejscach światów Zwifta (Londyn, Paryż…)
            return f"{OTHER_PLATFORMS[self.manufacturer]} – {kind}"
        if self.manufacturer == 260 or self.world:      # Zwift
            return f"{tr(self.world) if self.world else 'Zwift'} – {kind}"
        return kind.capitalize()


def read_summary(data: bytes) -> FitSummary:
    """Czyta podsumowanie, pierwszą pozycję i rodzaj jazdy bez pełnego dekodowania.
    Każdy uszkodzony plik kończy się wyjątkiem FitError."""
    try:
        return _read_summary(_maybe_gunzip(bytes(data)))
    except (struct.error, IndexError, ValueError) as e:
        raise FitError(tr("uszkodzony plik")) from e


def _read_summary(data: bytes) -> FitSummary:
    if len(data) < 12 or data[8:12] != b".FIT":
        raise FitError(tr("to nie jest plik FIT"))
    hsize = data[0]
    data_size = struct.unpack("<I", data[4:8])[0]
    if data_size == 0 and len(data) > hsize + 2:      # zapis przerwany, zanim w nagłówku znalazł się rozmiar
        raise FitError(tr("plik jest ucięty"))
    end = min(hsize + data_size, len(data))
    defs: dict[int, Definition] = {}
    s = FitSummary()
    pos = hsize
    target_key: tuple[int, int] | None = None   # (developer_data_index, numer pola) "target_power"
    n_records = n_target = 0
    first_rec: tuple[Definition, int] | None = None     # pierwszy i ostatni punkt jazdy (definicja, pozycja)
    last_rec: tuple[Definition, int] | None = None

    def layout(d: Definition) -> tuple:
        # układ pola zapisany na samej definicji: (lat_off, lon_off, tp_off, tp_size)
        cached = getattr(d, "_layout", None)
        if cached is None or cached[0] != target_key:
            off, lat_off, lon_off, tp_off, tp_size = 0, None, None, None, 0
            for f in d.fields:
                if f.num == 0 and f.size == 4:
                    lat_off = off
                elif f.num == 1 and f.size == 4:
                    lon_off = off
                off += f.size
            for num, size, idx in d.dev_fields:
                if target_key == (idx, num):
                    tp_off, tp_size = off, size
                off += size
            cached = (target_key, (lat_off, lon_off, tp_off, tp_size))
            d._layout = cached  # type: ignore[attr-defined]
        return cached[1]

    def fields_of(d: Definition, body: bytes) -> dict[int, bytes]:
        out, p = {}, 0
        for f in d.fields:
            out[f.num] = body[p:p + f.size]
            p += f.size
        return out

    def uint(v: dict[int, bytes], num: int, big: bool, base: int = BASE_UINT16):
        raw = v.get(num)
        return _uint_or_none(raw, base, big) if raw else None

    while pos < end:
        header = data[pos]
        if header & 0x80:
            d = defs.get((header >> 5) & 0x3)
            if d is None:
                raise FitError(tr("uszkodzony plik"))
            body_pos, size = pos + 1, d.size
        elif header & 0x40:
            local = header & 0x0F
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
            defs[local] = Definition(gnum, big, fields, dev)
            pos = p
            continue
        else:
            d = defs.get(header & 0x0F)
            if d is None:
                raise FitError(tr("uszkodzony plik"))
            body_pos, size = pos + 1, d.size

        if d.global_num == MESG_RECORD:
            n_records += 1
            last_rec = (d, body_pos)
            first_rec = first_rec or last_rec
            lat_off, lon_off, tp_off, tp_size = layout(d)
            order = ">" if d.big_endian else "<"
            if s.lat is None and lat_off is not None and lon_off is not None:
                lat = struct.unpack(order + "i", data[body_pos + lat_off:body_pos + lat_off + 4])[0]
                lon = struct.unpack(order + "i", data[body_pos + lon_off:body_pos + lon_off + 4])[0]
                if lat not in (0, 0x7FFFFFFF) and lon != 0x7FFFFFFF:
                    s.lat, s.lon = lat * SEMICIRCLE, lon * SEMICIRCLE
            if tp_off is not None:
                raw = data[body_pos + tp_off:body_pos + tp_off + tp_size]
                v = int.from_bytes(raw, "big" if d.big_endian else "little")
                if 0 < v < (1 << (8 * tp_size)) - 1:
                    n_target += 1
        elif d.global_num == MESG_FIELD_DESCRIPTION:
            v = fields_of(d, data[body_pos:body_pos + size])
            name = (v.get(3) or b"").split(b"\0")[0].decode("utf-8", "ignore")
            if name == "target_power" and v.get(0) and v.get(1):
                target_key = (v[0][0], v[1][0])
        elif d.global_num in (MESG_FILE_ID, MESG_SESSION):
            v = fields_of(d, data[body_pos:body_pos + size])
            big = d.big_endian
            if d.global_num == MESG_FILE_ID and s.manufacturer is None:
                s.manufacturer = uint(v, FILE_ID_MANUFACTURER, big)
                s.product = uint(v, FILE_ID_PRODUCT, big)
            elif d.global_num == MESG_SESSION and s.start is None:
                st = uint(v, 2, big, 0x86)
                s.start = st + FIT_EPOCH if st is not None else None
                el = uint(v, 7, big, 0x86)
                s.elapsed_s = el / 1000 if el is not None else None
                tm = uint(v, 8, big, 0x86)
                s.timer_s = tm / 1000 if tm is not None else None
                dist = uint(v, 9, big, 0x86)
                s.distance_m = dist / 100 if dist is not None else None
                sp = uint(v, 5, big, BASE_UINT8)
                s.sport = SPORT_NAMES.get(sp, str(sp)) if sp is not None else ""
                s.avg_power = uint(v, 20, big)
                s.avg_hr = uint(v, 16, big, BASE_UINT8)
                s.ascent_m = uint(v, 22, big)
        pos = body_pos + size
    s.workout = n_records > 0 and n_target / n_records >= 0.5
    if s.start is None or not s.elapsed_s:
        # bez podsumowania (np. Zwift przerwał zapis) czas jazdy wynika z punktów — to nie jest pusty plik
        if hsize + data_size > len(data):
            raise FitError(tr("plik jest ucięty"))
        if first_rec and last_rec:
            t0, t1 = (uint(fields_of(d, data[p:p + d.size]), FIELD_TIMESTAMP, d.big_endian, 0x86)
                      for d, p in (first_rec, last_rec))
            if t0 is not None and t1 is not None:
                s.start = s.start or t0 + FIT_EPOCH
                s.elapsed_s = float(max(t1 - t0, 0))
    return s


def main() -> None:
    ap = argparse.ArgumentParser(description="Zmienia podpis urządzenia w pliku FIT na Garmin.")
    ap.add_argument("wejscie")
    ap.add_argument("wyjscie")
    ap.add_argument("--product", type=int, default=DEFAULT_PRODUCT)
    ap.add_argument("--serial", type=int, default=DEFAULT_SERIAL)
    a = ap.parse_args()
    with open(a.wejscie, "rb") as fh:
        res = rewrite_signature(fh.read(), a.product, a.serial)
    with open(a.wyjscie, "wb") as fh:
        fh.write(res.data)
    print(f"Przed: {res.before}")
    print(f"Po:    {res.after}")
    print(f"Zmienione wiadomości: file_id {res.file_id_changed}, device_info {res.device_info_changed}")
    for w in res.warnings:
        print("Uwaga:", w)


if __name__ == "__main__":
    main()
