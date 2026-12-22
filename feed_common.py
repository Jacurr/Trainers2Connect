"""Wspólne dla kont, z których aplikacja pobiera treningi (Zwift, MyWhoosh): aktywność, błędy, narzędzia."""

from __future__ import annotations

import gzip
import json
import re
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from files import write_text
from i18n import tr

USER_AGENT = "Trainers2Connect/1.0.0"      # MyWhoosh: przedstawiamy się wprost, nie udajemy przeglądarki


def _requests():
    """Biblioteka requests ładowana przy pierwszym zapytaniu (ok. 0,3 s startu aplikacji)."""
    import requests
    return requests


class FeedError(Exception):
    pass


class FeedNeedsLogin(FeedError):
    pass


class FeedBadCredentials(FeedError):
    pass


class FeedOffline(FeedError):
    """Brak połączenia albo serwis odmawia — nie ma sensu próbować dalszych plików."""


class FeedNoFile(FeedError):
    """Serwis nie ma pliku .fit tej aktywności (np. daje tylko GPX) — kolejna próba dopiero po dobie."""


@dataclass
class FeedActivity:
    id: str
    name: str
    start: float            # czas uniksowy (UTC)
    distance_m: float | None = None
    end: float | None = None        # koniec jazdy (czas uniksowy), jeśli feed go podaje
    fit_url: str = ""               # Zwift: adres pliku .fit (S3); MyWhoosh: identyfikator pliku


def parse_time(value) -> float | None:
    """'2026-12-18T17:11:24.402+0000' / '...Z' / milisekundy → czas uniksowy."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value / 1000 if value > 1e11 else float(value)
    s = str(value).strip().replace("Z", "+00:00")
    s = re.sub(r"([+-]\d\d)(\d\d)$", r"\1:\2", s)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def is_fit(data: bytes) -> bool:
    """Nagłówek pliku FIT: rozmiar 12 lub 14 bajtów i znacznik „.FIT”."""
    return len(data) > 14 and data[0] in (12, 14) and data[8:12] == b".FIT"


def fit_bytes(data: bytes, service: str) -> bytes:
    """Pobrany plik (także spakowany gzip) jako .fit; FeedNoFile, gdy serwis dał GPX albo coś innego."""
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)
        except (OSError, EOFError, zlib.error):
            pass
    if is_fit(data):
        return data
    if b"<gpx" in data[:2000]:
        raise FeedNoFile(tr("{service} udostępnia ten trening tylko jako GPX, bez pliku .fit").format(service=service))
    raise FeedError(tr("{service}: pobrany plik nie jest plikiem .fit").format(service=service))


class FeedClient:
    """Podstawa klienta konta innego niż Zwift (MyWhoosh): token w pliku JSON i zapytania z obsługą błędów."""

    service = ""
    page_size = 20
    file_prefix = ""            # początek nazw plików — nie pomylą się z plikami Zwifta
    times_from_file = True      # początek i koniec jazdy bierzemy z pliku .fit (feed nie podaje ich pewnie)
    pause_s = 1.0               # przerwa między pobieranymi plikami

    def __init__(self, token_path: Path):
        self.token_path = token_path
        self._session = None
        self.tok: dict = {}

    @property
    def session(self):
        if self._session is None:
            self._session = _requests().Session()
            self._session.headers["User-Agent"] = USER_AGENT
        return self._session

    def has_saved_tokens(self) -> bool:
        return self.token_path.exists()

    def _save(self) -> None:
        write_text(self.token_path, json.dumps(self.tok))

    def _load(self, *required: str) -> None:
        try:
            tok = json.loads(self.token_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            tok = None
        if not isinstance(tok, dict) or not all(tok.get(k) for k in required):
            raise FeedNeedsLogin(tr("brak zapisanego logowania do {service}").format(service=self.service))
        self.tok = tok

    def logout(self) -> None:
        self.tok = {}
        self.token_path.unlink(missing_ok=True)

    def _expired(self) -> FeedNeedsLogin:
        return FeedNeedsLogin(tr("logowanie do {service} wygasło — zaloguj się ponownie").format(service=self.service))

    def _changed(self) -> FeedError:
        return FeedError(tr("{service}: nieoczekiwana odpowiedź — serwis mógł zmienić swój interfejs").format(
            service=self.service))

    def _send(self, method: str, url: str, **kw):
        """Zapytanie bez przekierowań. Brak sieci, limit zapytań i blokada przerywają pobieranie."""
        kw.setdefault("timeout", 60)
        kw.setdefault("allow_redirects", False)
        try:
            r = self.session.request(method, url, **kw)
        except _requests().RequestException as e:
            raise FeedOffline(tr("brak połączenia z {service} ({name})").format(
                service=self.service, name=e.__class__.__name__)) from e
        if r.status_code == 429:
            raise FeedOffline(tr("{service}: za dużo zapytań — spróbuj za kilkanaście minut").format(service=self.service))
        if r.status_code == 403 and "html" in r.headers.get("content-type", ""):
            raise FeedOffline(tr("{service} odrzuca połączenia aplikacji (ochrona przed botami). Pobierz plik .fit ręcznie na "
                                 "stronie {service} i dodaj go przyciskiem „Dodaj plik…”").format(
                service=self.service))
        if r.status_code >= 500:
            raise FeedOffline(tr("{service}: błąd serwera HTTP {status_code}").format(
                service=self.service, status_code=r.status_code))
        return r

    def _download(self, url: str) -> bytes:
        """Plik spod adresu podanego przez serwis — bez tokenu i ciasteczek konta."""
        if not url.startswith("https://"):
            raise self._changed()
        try:
            r = _requests().get(url, timeout=120, headers={"User-Agent": USER_AGENT})
        except _requests().RequestException as e:
            raise FeedOffline(tr("brak połączenia z {service} ({name})").format(
                service=self.service, name=e.__class__.__name__)) from e
        if not r.ok:
            raise FeedError(tr("{service}: HTTP {status_code} przy pobieraniu pliku .fit").format(
                service=self.service, status_code=r.status_code))
        return fit_bytes(r.content, self.service)
