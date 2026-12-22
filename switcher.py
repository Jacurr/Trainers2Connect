"""Wymiana historii: jazdy z zegarka w Garmin Connect → te same jazdy z plików Zwifta albo MyWhoosh
(niżej „plik Zwifta” i „jazda Zwifta” oznacza też pliki MyWhoosh).

Bez okna — logika do testów:
  • build_groups  — paruje pliki Zwifta z aktywnościami Garmina po czasie (pokrywanie się),
  • Journal       — co już zrobiono (wznawianie po przerwie, nasze nowe aktywności),
  • replace_group — jedna wymiana: kopia oryginału → wysyłka pliku Zwifta → usunięcie starych.

Kolejność w replace_group jest celowa: stare aktywności usuwamy dopiero wtedy, gdy mamy ich
kopię na dysku i gdy Garmin potwierdził nową aktywność (znamy jej ID).

Przeniesione z Zwift2GarminSwitcher (okno „Podmiana aktywności w Garmin Connect”). Zmiana nazw
(Zwift/Strava) jest w renames.py.
"""

from __future__ import annotations

import io
import json
import re
import threading
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fit_signature import DEFAULT_SERIAL, is_fit, read_summary, rewrite_signature
from garmin_upload import ActivityNotFound, DuplicateActivity, GarminError, activity_id_from
from library import Entry
from i18n import tr

MIN_OVERLAP_SHARE = 0.5      # część krótszej z dwóch jazd, która musi się pokrywać
MIN_OVERLAP_S = 10 * 60      # …albo co najmniej tyle minut wspólnych
# producent podany przez Garmina → platforma, która sama wysłała tam jazdę
PLATFORMS = {"ZWIFT": "Zwift", "MYWHOOSH": "MyWhoosh"}
WATCH_LONGER_S = 10 * 60     # zegarek nagrał o tyle dłużej → uwaga (np. rozgrzewka poza Zwiftem)
WATCH_MUCH_LONGER_S = 30 * 60    # …a o tyle dłużej — jazda domyślnie niezaznaczona (może tam być inny trening)
SAME_START_S = 2             # aktywność wysłana z pliku zaczyna się i kończy razem z nim, zegarek włącza się ręcznie
SAME_END_S = 60

# domyślne nazwy aktywności z zegarka — takie zastępujemy nazwą z feedu Zwifta;
# nazwę zmienioną przez użytkownika w Garminie zostawiamy
DEFAULT_GARMIN_NAMES = {
    "kolarstwo w pomieszczeniu", "indoor cycling", "kolarstwo", "cycling", "jazda na rowerze",
    "jazda na rowerze treningowym", "jazda na rowerze stacjonarnym", "indoor bike", "indoor ride",
    "kolarstwo szosowe", "road cycling", "jazda wirtualna", "virtual ride", "virtual cycling",
    "kolarstwo wirtualne", "rower", "ride", "bike",
}


def is_cycling(type_key: str) -> bool:
    k = (type_key or "").lower()
    return "cycling" in k or "biking" in k or "ride" in k or k in ("bmx", "cyclocross", "e_bike_fitness")


def _gmt(value) -> float | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace(" ", "T")).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


@dataclass
class GarminAct:
    id: int
    name: str
    type_key: str
    start: float
    end: float
    device_id: int | None = None
    manufacturer: str = ""
    avg_hr: float | None = None
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_api(cls, a: dict) -> "GarminAct | None":
        start = _gmt(a.get("startTimeGMT"))
        if start is None or a.get("activityId") is None:
            return None
        dur = a.get("elapsedDuration") or a.get("duration") or 0
        return cls(int(a["activityId"]), str(a.get("activityName") or ""),
                   str((a.get("activityType") or {}).get("typeKey") or ""), start, start + float(dur),
                   a.get("deviceId"), str(a.get("manufacturer") or ""), a.get("averageHR"), a)

    @property
    def minutes(self) -> int:
        return round((self.end - self.start) / 60)

    @property
    def source(self) -> str:
        name = PLATFORMS.get(self.manufacturer.upper())
        return tr("{name} bezpośrednio").format(name=name) if name else tr("zegarek")

    @property
    def custom_name(self) -> bool:
        n = self.name.strip().lower()
        return bool(n) and n not in DEFAULT_GARMIN_NAMES and not n.startswith("zwift")


def ride_key(e: Entry) -> str:
    return e.path.name.lower()


def ride_span(e: Entry) -> tuple[float, float]:
    s = e.summary
    start = s.start if s and s.start else e.start.timestamp()
    return start, start + float((s.elapsed_s if s else 0) or 0)


def overlaps(a: tuple[float, float], b: tuple[float, float]) -> bool:
    o = min(a[1], b[1]) - max(a[0], b[0])
    if o <= 0:
        return False
    shorter = max(min(a[1] - a[0], b[1] - b[0]), 60)
    return o >= MIN_OVERLAP_SHARE * shorter or o >= MIN_OVERLAP_S


def dedupe(entries: list[Entry]) -> list[Entry]:
    """Pełne, czytelne jazdy; ten sam plik w starym i nowym folderze Zwifta liczy się raz."""
    seen: dict[str, Entry] = {}
    for e in entries:
        if e.error or e.is_short or not e.summary or not e.summary.start:
            continue
        key = e.path.name.lower()
        if key not in seen or e.size > seen[key].size:
            seen[key] = e
    return sorted(seen.values(), key=lambda e: e.summary.start)


# ----------------------------------------------------------------- grupy
READY = "ready"              # jest plik Zwifta i aktywność do usunięcia
UPLOAD_ONLY = "upload_only"  # plik Zwifta bez pary w Garminie
DELETE_ONLY = "delete_only"  # nasza aktywność już jest, zostały stare do usunięcia
DONE = "done"                # wymieniono (nasza aktywność jest, starych nie ma)
CONFLICT = "conflict"        # w tym czasie jest aktywność inna niż kolarska — nie ruszamy
UNDONE = "undone"            # podmianę cofnięto (undo.py) — nie proponujemy jej ponownie


@dataclass
class Group:
    rides: list[Entry]
    acts: list[GarminAct]                  # wszystkie pokrywające się aktywności Garmina
    delete: list[GarminAct] = field(default_factory=list)
    ours: list[GarminAct] = field(default_factory=list)
    other: list[GarminAct] = field(default_factory=list)
    covered: dict[str, int] = field(default_factory=dict)   # jazda (nazwa pliku) → nasza aktywność
    state: str = READY
    notes: list[str] = field(default_factory=list)

    @property
    def key(self) -> str:
        return self.rides[0].path.name.lower() if self.rides else f"garmin-{self.acts[0].id}"

    @property
    def start(self) -> float:
        return ride_span(self.rides[0])[0] if self.rides else self.acts[0].start

    @property
    def default_checked(self) -> bool:
        return self.state in (READY, DELETE_ONLY) and not any(n.startswith("!") for n in self.notes)

    @property
    def checkable(self) -> bool:
        return self.state in (READY, DELETE_ONLY, UPLOAD_ONLY)


def build_groups(entries: list[Entry], acts: list[GarminAct], date_from: date, date_to: date,
                 our_ids: set[int], serial: int | None = None, gone: set[int] = frozenset(),
                 undone: set[str] = frozenset()) -> list[Group]:
    """Paruje jazdy Zwifta z zakresu dat z pokrywającymi się w czasie aktywnościami Garmina.
    Pokrywające się elementy łączą się w grupy (np. rozgrzewka + wyścig w Zwifcie = jedna
    aktywność z zegarka). Każda jazda Zwifta trafia potem do Garmina jako osobna aktywność.
    Jazdy z sąsiednich dni są brane pod uwagę tylko razem z jazdą z okresu: aktywność z zegarka nagrana przez północ
    obejmuje obie, więc usunięcie jej wymaga wysłania obu."""
    day = timedelta(days=1)
    rides = [e for e in dedupe(entries) if date_from - day <= e.start.date() <= date_to + day]
    spans = [ride_span(e) for e in rides]
    # gone — usunięte przez nas (dziennik); lista Garmina potrafi je jeszcze chwilę zwracać
    acts = [a for a in acts if a.end > a.start and a.id not in gone]
    # union-find: indeksy 0..R-1 to jazdy Zwifta, R.. to aktywności Garmina
    parent = list(range(len(rides) + len(acts)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    linked = set()
    for i, sp in enumerate(spans):
        for j, a in enumerate(acts):
            if overlaps(sp, (a.start, a.end)):
                parent[find(i)] = find(len(rides) + j)
                linked.add(len(rides) + j)
    comps: dict[int, tuple[list[Entry], list[GarminAct]]] = {}
    for i, e in enumerate(rides):
        comps.setdefault(find(i), ([], []))[0].append(e)
    for j, a in enumerate(acts):
        if len(rides) + j in linked:
            comps.setdefault(find(len(rides) + j), ([], []))[1].append(a)

    groups = []
    for rs, gs in comps.values():
        if not any(date_from <= e.start.date() <= date_to for e in rs):
            continue
        g = Group(sorted(rs, key=lambda e: e.summary.start), sorted(gs, key=lambda a: a.start))
        for a in g.acts:
            if a.id in our_ids or _signed_by_us(a, g.rides, serial):
                g.ours.append(a)
            elif is_cycling(a.type_key):
                g.delete.append(a)
            else:
                g.other.append(a)
        for a in g.ours:          # które jazdy już mają swoją aktywność (wysłaną przez nas)
            for e in g.rides:
                if overlaps(ride_span(e), (a.start, a.end)):
                    g.covered.setdefault(ride_key(e), a.id)
        _classify(g)
        if g.key in undone and g.state != CONFLICT:
            g.state = UNDONE
            g.notes = [tr("podmianę cofnięto — jazda zostaje z aktywnością z zegarka")]
        groups.append(g)
    groups.sort(key=lambda g: g.start)
    return groups


def _signed_by_us(a: GarminAct, rides: list[Entry], serial: int | None) -> bool:
    """Aktywność spoza historii ma numer seryjny z Ustawień. Domyślnego numeru nie ma żadne urządzenie, ale ktoś mógł wpisać
    numer swojego zegarka — wtedy naszą poznajemy po tym, że zaczyna się i kończy razem z plikiem (scalona: z plikami)."""
    if serial is None or a.device_id != serial:
        return False
    spans = [ride_span(e) for e in rides]
    return serial == DEFAULT_SERIAL or (any(abs(a.start - s) <= SAME_START_S for s, _ in spans)
                                        and any(abs(a.end - end) <= SAME_END_S for _, end in spans))


def _classify(g: Group) -> None:
    if g.other:
        g.state = CONFLICT
        g.notes.append(tr("w tym czasie jest inna aktywność: ")
                       + ", ".join(f"{a.name or a.type_key} ({a.type_key})" for a in g.other))
        return
    if g.rides and all(ride_key(e) in g.covered for e in g.rides):
        g.state = DELETE_ONLY if g.delete else DONE
    elif g.delete:
        g.state = READY
    else:
        g.state = UPLOAD_ONLY
        g.notes.append(tr("brak aktywności w Garminie w tym czasie — tylko wysyłka (domyślnie pominięte)"))
    todo = [e for e in g.rides if ride_key(e) not in g.covered]
    if len(todo) > 1 and g.state in (READY, UPLOAD_ONLY):
        g.notes.append(tr("pliki jazd: {n} → osobne aktywności: {n}").format(n=len(todo)))
    if len(g.delete) > 1:
        g.notes.append(tr("do usunięcia {n} aktywności").format(n=len(g.delete)))
    no_hr = [e for e in todo if not (e.summary and e.summary.avg_hr)]
    if no_hr and g.state in (READY, UPLOAD_ONLY) and any(a.avg_hr for a in g.delete):
        g.notes.append(tr("! plik jazdy bez tętna, a zegarek je zmierzył — tętno zostałoby utracone (domyślnie "
                          "niezaznaczone)"))
    if g.delete:
        z = sum(ride_span(e)[1] - ride_span(e)[0] for e in g.rides)
        w = max(a.end for a in g.delete) - min(a.start for a in g.delete)
        if w - z > WATCH_MUCH_LONGER_S:
            g.notes.append(tr("! zegarek nagrał o {round} min dłużej niż trwa jazda z pliku — sprawdź, czy nie ma tam innego "
                              "treningu (domyślnie niezaznaczone)").format(round=round((w - z) / 60)))
        elif w - z > WATCH_LONGER_S:
            g.notes.append(tr("zegarek nagrał o {round} min dłużej niż trwa jazda z pliku").format(round=round((w - z) / 60)))


# ----------------------------------------------------------------- dziennik
class Journal:
    """%USERPROFILE%\\.trainers2connect\\journal.json — klucz: nazwa pierwszego pliku Zwifta.
    Przy pierwszym użyciu kopiowany z Zwift2GarminSwitcher (settings.import_switcher_journal)."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        try:
            self.data: dict = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def get(self, key: str) -> dict:
        return dict(self.data.get(key) or {})

    def update(self, key: str, **values) -> dict:
        with self.lock:
            rec = self.data.setdefault(key, {})
            for k, v in values.items():
                if isinstance(v, list) and isinstance(rec.get(k), list):
                    rec[k] = rec[k] + [x for x in v if x not in rec[k]]
                else:
                    rec[k] = v
            rec["at"] = datetime.now().isoformat(timespec="seconds")
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=1, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)
            return dict(rec)

    def _groups(self) -> list[dict]:
        return [r for k, r in self.data.items() if not k.startswith("_") and isinstance(r, dict)]

    def our_ids(self) -> set[int]:
        ids = set()
        for r in self._groups():
            if r.get("new_id"):
                ids.add(int(r["new_id"]))
            ids.update(int(i) for i in (r.get("new_ids") or {}).values())
        return ids

    def our_rides(self) -> dict[int, str]:
        """Nasza wysłana aktywność → plik Zwifta, z którego powstała."""
        return {int(i): k for r in self._groups() for k, i in (r.get("new_ids") or {}).items()}

    def deleted_ids(self) -> set[int]:
        return {int(i) for r in self._groups() for i in r.get("deleted", [])}

    def undone_keys(self) -> set[str]:
        """Jazdy, których podmianę cofnięto (undo.py)."""
        return {k for k, r in self.data.items() if not k.startswith("_") and isinstance(r, dict)
                and r.get("state") == UNDONE}

    def record_rename(self, activity_id: int, old: str, new: str, source: str) -> None:
        """Stara nazwa zostaje w dzienniku (klucz „_renames”) — zmianę można cofnąć ręcznie."""
        with self.lock:
            log = self.data.setdefault("_renames", {})
            prev = log.get(str(activity_id)) or {}
            log[str(activity_id)] = {"old": prev.get("old", old), "new": new, "source": source,
                                     "at": datetime.now().isoformat(timespec="seconds")}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=1, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self.path)


# ----------------------------------------------------------------- wymiana
@dataclass
class RunConfig:
    output_dir: Path
    backup_dir: Path
    product: int
    serial: int
    mode: str = "import"


def valid_backup(data: bytes) -> bool:
    """Garmin oddaje oryginał jako ZIP z plikiem FIT (czasem sam FIT)."""
    if not data:
        return False
    if is_fit(data):
        return True
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return any(is_fit(z.read(n)) for n in z.namelist())
    except (zipfile.BadZipFile, OSError, KeyError):
        return False


def _safe(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", text).strip()[:60]


def backup_path(backup_dir: Path, a: GarminAct) -> Path:
    when = datetime.fromtimestamp(a.start).strftime("%Y-%m-%d_%H-%M")
    return backup_dir / f"{when}_{a.id}_{_safe(a.name) or a.type_key}.zip"


def prepare_file(e: Entry, cfg: RunConfig) -> tuple[Path, float, list[str]]:
    """Jeden plik Zwifta z podpisem Garmina. Zwraca ścieżkę, start i uwagi."""
    data = e.path.read_bytes()
    sig = rewrite_signature(data, product=cfg.product, serial=cfg.serial)
    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    out = cfg.output_dir / f"{e.out_stem}_garmin.fit"
    out.write_bytes(sig.data)
    start = read_summary(sig.data).start or ride_span(e)[0]
    return out, start, list(sig.warnings)


def titles_for(g: Group, feed_name: Callable[[Entry], str]) -> dict[str, str]:
    """Nazwy nowych aktywności (klucz: nazwa pliku): trening ze Zwifta nazywa się tak jak w Zwifcie."""
    return {ride_key(e): feed_name(e) for e in g.rides}


def _backup(a: GarminAct, gw, cfg: RunConfig) -> Path:
    """Kopia aktywności przed usunięciem (jeśli już jest i jest poprawna, nie pobiera jej drugi raz)."""
    p = backup_path(cfg.backup_dir, a)
    if not (p.exists() and valid_backup(p.read_bytes())):
        data = gw.download_original(a.id)
        if not valid_backup(data):
            raise GarminError(tr("kopia aktywności {id} nie jest poprawnym plikiem — nic nie usunięto").format(id=a.id))
        p.write_bytes(data)
    elif p.with_suffix(".json").exists():
        return p
    meta = {k: a.raw.get(k) for k in ("activityId", "activityName", "startTimeLocal", "startTimeGMT",
                                      "activityType", "distance", "duration", "averageHR", "maxHR",
                                      "avgPower", "calories", "deviceId", "manufacturer",
                                      "aerobicTrainingEffect", "anaerobicTrainingEffect",
                                      "activityTrainingLoad", "description")}
    p.with_suffix(".json").write_text(json.dumps(meta, indent=1, ensure_ascii=False, default=str),
                                      encoding="utf-8")
    return p


def replace_group(g: Group, gw, journal: Journal, cfg: RunConfig, titles: dict[str, str],
                  log: Callable[[str], None], step: Callable[[str], None] = lambda s: None) -> list[int]:
    """Jedna wymiana: kopia starych → każda jazda Zwifta jako osobna aktywność → usunięcie starych.
    Zwraca ID nowych aktywności. Każdy krok zapisuje się w dzienniku, więc po przerwaniu (błąd,
    limit zapytań, zamknięcie) kolejne uruchomienie kończy od miejsca przerwania.

    gw — GarminUploader (albo atrapa w testach): download_original, send, find_new, rename, delete.
    """
    rec = journal.get(g.key)
    done_deleted = set(rec.get("deleted", []))
    to_delete = [a for a in g.delete if a.id not in done_deleted]

    # 1. kopia zapasowa każdej aktywności, którą usuniemy
    cfg.backup_dir.mkdir(parents=True, exist_ok=True)
    for a in to_delete:
        step(tr("kopia zapasowa…"))
        p = _backup(a, gw, cfg)
        # także kopia z przerwanej próby — bez wpisu w dzienniku nie dałoby się cofnąć podmiany
        journal.update(g.key, backups=[str(p)])
        log(tr("  kopia: {name}").format(name=p.name))

    # 2. każda jazda Zwifta osobno (pomijamy te, które już mają swoją aktywność)
    new_ids: dict[str, int] = {**g.covered, **{k: int(v) for k, v in (rec.get("new_ids") or {}).items()}}
    exclude = {a.id for a in g.acts}
    for n, e in enumerate(g.rides, 1):
        key = ride_key(e)
        if key in new_ids:
            continue
        part = f" ({n}/{len(g.rides)})" if len(g.rides) > 1 else ""
        step(tr("wysyłanie{part}…").format(part=part))
        out, start, notes = prepare_file(e, cfg)
        for w in notes:
            log(tr("  {name}: uwaga — {w}").format(name=e.path.name, w=w))
        new_id = None
        try:
            new_id = activity_id_from(gw.send(out, cfg.mode))
        except DuplicateActivity:
            log(tr("  {name}: Garmin — ten plik już był wysłany, szukam go").format(name=e.path.name))
        if new_id is None or new_id in exclude or new_id in new_ids.values():
            step(tr("szukam nowej aktywności{part}…").format(part=part))
            new_id = gw.find_new(start, exclude | set(new_ids.values()))
        if new_id is None:
            raise GarminError(tr("Garmin nie potwierdził aktywności z pliku {name} — stare zostają nietknięte. "
                                 "Plik: {out}").format(name=e.path.name, out=out))
        new_ids[key] = int(new_id)
        journal.update(g.key, new_ids=dict(new_ids))
        log(tr("  wysłano {name}: aktywność {new_id}").format(name=e.path.name, new_id=new_id))
        title = titles.get(key)
        if title:
            step(tr("nadawanie nazwy{part}…").format(part=part))
            try:
                gw.rename(int(new_id), title)
            except GarminError as ex:
                log(tr("  nie udało się nadać nazwy ({ex})").format(ex=ex))

    # 3. usunięcie starych — dopiero teraz (kopie są, każda jazda ma nową aktywność)
    if to_delete and any(ride_key(e) not in new_ids for e in g.rides):
        raise GarminError(tr("nie wszystkie jazdy mają nową aktywność — nie usuwam starych"))
    for a in to_delete:
        step(tr("usuwanie starej aktywności…"))
        try:
            gw.delete(a.id)
            log(tr("  usunięto: {x} ({id}, {source}, {minutes} min)").format(x=a.name or a.type_key, id=a.id, source=a.source, minutes=a.minutes))
        except ActivityNotFound:
            log(tr("  aktywności {id} już nie ma w Garminie").format(id=a.id))
        journal.update(g.key, deleted=[a.id])
    journal.update(g.key, state="done", new_ids=dict(new_ids))
    return [new_ids[ride_key(e)] for e in g.rides if ride_key(e) in new_ids]
