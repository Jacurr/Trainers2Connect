"""Nazwy aktywności ze Stravy przez oficjalne API (OAuth).

Strava nie daje wspólnego klucza dla programów na komputerze, więc każdy zakłada własną
„aplikację API” (strava.com/settings/api; od czerwca 2026 zwykle wymaga subskrypcji) i wpisuje tu jej Client ID i Client Secret.
Logowanie odbywa się w przeglądarce na stronie Stravy; po zgodzie Strava przekierowuje na
http://127.0.0.1:<port>/ — tam czeka na chwilę lokalny serwer, który odbiera kod.
Hasło do Stravy nie przechodzi przez aplikację. Zapisywany jest tylko token (strava_tokens.json).

Wymagany zakres: activity:read_all (także aktywności „tylko ja”) — aplikacja tylko czyta listę aktywności.
Wyjątek: przeniesienie nazwy i opisów do scalonego treningu (strava_merge.py). Dopiero gdy ktoś z tego korzysta,
prosimy o zgodę activity:write.
"""

from __future__ import annotations

import bisect
import json
import secrets
import threading
import time
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse


from zwift_api import parse_time
from i18n import tr

def _requests():
    """Biblioteka requests ładowana przy pierwszym zapytaniu (ok. 0,3 s startu aplikacji)."""
    import requests
    return requests


AUTHORIZE_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
API = "https://www.strava.com/api/v3"
SETTINGS_URL = "https://www.strava.com/settings/api"
SCOPE = "read,activity:read_all"
WRITE_SCOPE = "activity:write"
PER_PAGE = 200               # maksimum Stravy
LOGIN_TIMEOUT_S = 180

MATCH_START_S = 120          # ta sama aktywność w Garminie i na Stravie: start różni się najwyżej o tyle
SEARCH_WINDOW_S = 12 * 3600


class StravaError(Exception):
    pass


class StravaNeedsLogin(StravaError):
    pass


class StravaBadClient(StravaError):
    """Strava odrzuciła Client ID / Client Secret."""


class StravaRateLimited(StravaError):
    pass


@dataclass
class StravaAct:
    id: str
    name: str
    type: str
    start: float              # czas uniksowy (UTC)
    elapsed_s: float

    @classmethod
    def from_api(cls, a: dict) -> "StravaAct | None":
        start = parse_time(a.get("start_date"))
        if start is None or a.get("id") is None:
            return None
        return cls(str(a["id"]), str(a.get("name") or "").strip(),
                   str(a.get("sport_type") or a.get("type") or ""), start,
                   float(a.get("elapsed_time") or 0))


# ------------------------------------------------------------------ logowanie
def authorize_url(client_id: str, redirect_uri: str, state: str, write: bool = False) -> str:
    return AUTHORIZE_URL + "?" + urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
        "approval_prompt": "auto", "scope": f"{SCOPE},{WRITE_SCOPE}" if write else SCOPE, "state": state,
    })


_PAGE = """<!DOCTYPE html><html lang="pl"><head><meta charset="utf-8"><title>Trainers2Connect</title>
<style>body{{font-family:Segoe UI,sans-serif;background:#1c1c1c;color:#eee;display:flex;
align-items:center;justify-content:center;height:90vh}}div{{max-width:520px;text-align:center}}
h1{{font-size:22px}}</style></head><body><div><h1>{title}</h1><p>{text}</p></div></body></html>"""


def wait_for_code(state: str, open_url: Callable[[str], None], timeout_s: float = LOGIN_TIMEOUT_S,
                  cancel: threading.Event | None = None) -> tuple[str, str, str]:
    """Uruchamia lokalny serwer, otwiera stronę zgody Stravy i czeka na przekierowanie.
    open_url dostaje adres strony zgody z redirect_uri tego serwera.
    Zwraca (kod, przyznany zakres, redirect_uri)."""
    result: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = parse_qs(urlparse(self.path).query)
            if "code" not in q and "error" not in q:
                self.send_response(404)
                self.end_headers()
                return
            if q.get("state", [""])[0] != state:
                ok, title, text = False, tr("Nieprawidłowe żądanie"), tr("Zacznij logowanie jeszcze raz z aplikacji.")
            elif "error" in q:
                result["error"] = q["error"][0]
                ok, title, text = False, tr("Nie połączono"), tr("Nie udzielono zgody. Możesz zamknąć tę kartę.")
            else:
                result["code"] = q["code"][0]
                result["scope"] = q.get("scope", [""])[0]
                ok, title, text = True, tr("Połączono ze Stravą"), tr("Możesz zamknąć tę kartę i wrócić do "
                                                                     "Trainers2Connect.")
            body = _PAGE.format(title=title, text=text).encode("utf-8")
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):  # bez wypisywania na konsolę
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.timeout = 0.5
    redirect = f"http://127.0.0.1:{server.server_address[1]}/"
    try:
        open_url(redirect)
        deadline = time.time() + timeout_s
        while not result and time.time() < deadline:
            if cancel is not None and cancel.is_set():
                raise StravaError(tr("logowanie przerwane"))
            server.handle_request()
    finally:
        server.server_close()
    if "error" in result:
        raise StravaError(tr("nie udzielono zgody na stronie Stravy"))
    if "code" not in result:
        raise StravaError(tr("nie dokończono logowania w przeglądarce w ciągu {n} min").format(n=int(timeout_s // 60)))
    return result["code"], result["scope"], redirect


# ------------------------------------------------------------------ klient
class StravaClient:
    def __init__(self, token_path: Path):
        self.token_path = token_path
        self._session = None              # requests.Session — tworzona przy pierwszym zapytaniu
        self.tok: dict = {}
        self.last_usage = ""        # nagłówek X-RateLimit-Usage z ostatniego zapytania

    # --------------------------------------------------------- logowanie
    @property
    def session(self):
        if self._session is None:
            self._session = _requests().Session()
            self._session.headers.update({"Accept": "application/json"})
        return self._session

    def has_saved_tokens(self) -> bool:
        return self.token_path.exists()

    @property
    def logged_in(self) -> bool:
        return bool(self.tok.get("access_token")) and time.time() < float(self.tok.get("expires_at", 0)) - 60

    @property
    def athlete(self) -> str:
        a = self.tok.get("athlete") or {}
        return " ".join(x for x in (a.get("firstname"), a.get("lastname")) if x)

    @property
    def sees_private(self) -> bool:
        """Zgoda obejmuje prywatne aktywności („tylko ja”); bez niej Strava ich w ogóle nie zwraca."""
        return "activity:read_all" in str(self.tok.get("scope") or "")

    @property
    def can_write(self) -> bool:
        """Zgoda obejmuje zmianę aktywności (nazwa i opis scalonego treningu). Przed pierwszym zapytaniem czyta zapisany token."""
        tok = self.tok
        if not tok:
            try:
                tok = json.loads(self.token_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return False
        return WRITE_SCOPE in str(tok.get("scope") or "")

    def _save(self) -> None:
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.token_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.tok), encoding="utf-8")
        tmp.replace(self.token_path)

    def _token_request(self, data: dict) -> None:
        try:
            r = self.session.post(TOKEN_URL, data=data, timeout=30)
        except _requests().RequestException as e:
            raise StravaError(tr("brak połączenia ze Stravą ({__name__})").format(__name__=e.__class__.__name__)) from e
        if r.status_code == 429:
            raise StravaRateLimited(tr("Strava ogranicza liczbę zapytań — spróbuj za 15 minut"))
        if r.status_code in (400, 401):
            text = r.text.lower()
            if "client" in text and ("invalid" in text or "not found" in text):
                raise StravaBadClient(tr("Strava odrzuciła Client ID lub Client Secret — sprawdź je na "
                                         "strava.com/settings/api"))
            if data.get("grant_type") == "refresh_token":
                raise StravaNeedsLogin(tr("logowanie do Stravy wygasło — połącz się ponownie"))
            raise StravaError(tr("Strava odrzuciła logowanie (HTTP {status_code})").format(status_code=r.status_code))
        if not r.ok:
            raise StravaError(tr("Strava: błąd logowania HTTP {status_code}").format(status_code=r.status_code))
        t = r.json()
        self.tok.update({k: t[k] for k in ("access_token", "refresh_token", "expires_at") if k in t})
        if t.get("athlete"):
            a = t["athlete"]
            self.tok["athlete"] = {k: a.get(k) for k in ("id", "firstname", "lastname")}
        self._save()

    def login_in_browser(self, client_id: str, client_secret: str,
                         open_url: Callable[[str], None] = webbrowser.open,
                         timeout_s: float = LOGIN_TIMEOUT_S, cancel: threading.Event | None = None,
                         write: bool = False) -> None:
        """Zgoda w przeglądarce → kod → token. Blokuje do zgody albo upływu czasu (wątek w tle).
        write — także zgoda na zmianę aktywności."""
        client_id, client_secret = str(client_id).strip(), str(client_secret).strip()
        if not client_id or not client_secret:
            raise StravaBadClient(tr("podaj Client ID i Client Secret swojej aplikacji API Stravy"))
        state = secrets.token_urlsafe(16)
        code, scope, _redirect = wait_for_code(
            state, lambda redirect: open_url(authorize_url(client_id, redirect, state, write)), timeout_s, cancel)
        if "activity:read" not in scope:
            raise StravaError(tr("nie zaznaczono zgody na odczyt aktywności — połącz się ponownie i zostaw "
                                 "zaznaczone „Wyświetl dane o swoich aktywnościach”"))
        self.tok = {"client_id": client_id, "client_secret": client_secret, "scope": scope}
        self._token_request({"client_id": client_id, "client_secret": client_secret, "code": code,
                             "grant_type": "authorization_code"})

    def login_with_tokens(self) -> None:
        try:
            self.tok = json.loads(self.token_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise StravaNeedsLogin(tr("brak zapisanego logowania do Stravy")) from e
        if not self.tok.get("refresh_token"):
            raise StravaNeedsLogin(tr("brak zapisanego logowania do Stravy"))
        if not self.logged_in:
            self._refresh()

    def _refresh(self) -> None:
        if not (self.tok.get("refresh_token") and self.tok.get("client_id") and self.tok.get("client_secret")):
            raise StravaNeedsLogin(tr("nie połączono ze Stravą"))
        self._token_request({"client_id": self.tok["client_id"], "client_secret": self.tok["client_secret"],
                             "refresh_token": self.tok["refresh_token"], "grant_type": "refresh_token"})

    def logout(self) -> None:
        tok, self.tok = self.tok, {}
        if tok.get("access_token"):     # cofnięcie zgody po stronie Stravy (jeśli się nie uda — trudno)
            try:
                self.session.post("https://www.strava.com/oauth/deauthorize",
                                  data={"access_token": tok["access_token"]}, timeout=10)
            except _requests().RequestException:
                pass
        try:
            self.token_path.unlink()
        except FileNotFoundError:
            pass

    # --------------------------------------------------------------- API
    def _get(self, path: str, params: dict | None = None):
        return self._call("get", path, params=params)

    def _call(self, method: str, path: str, **kwargs):
        if not self.logged_in:
            if not self.tok:
                self.login_with_tokens()
            else:
                self._refresh()
        try:
            r = getattr(self.session, method)(API + path, timeout=30, headers={"Authorization": f"Bearer {self.tok['access_token']}"},
                                              **kwargs)
        except _requests().RequestException as e:
            raise StravaError(tr("brak połączenia ze Stravą ({__name__})").format(__name__=e.__class__.__name__)) from e
        self.last_usage = r.headers.get("X-RateLimit-Usage", "")
        if r.status_code == 401:
            raise StravaNeedsLogin(tr("Strava odrzuciła token — połącz się ponownie"))
        if r.status_code == 429:
            raise StravaRateLimited(tr("Strava ogranicza liczbę zapytań (100 na 15 min, 1000 na dzień) — spróbuj za "
                                       "15 minut"))
        if not r.ok:
            raise StravaError(tr("Strava: HTTP {status_code} dla {path}").format(status_code=r.status_code, path=path))
        try:
            return r.json()
        except ValueError as e:
            raise StravaError(tr("Strava: nieoczekiwana odpowiedź dla {path}").format(path=path)) from e

    def activity(self, aid: str) -> dict:
        """Szczegóły jednej aktywności (na liście nie ma opisu)."""
        data = self._get(f"/activities/{aid}")
        return data if isinstance(data, dict) else {}

    def update(self, aid: str, changes: dict) -> None:
        """Zmienia nazwę lub opis aktywności (wymaga zgody activity:write)."""
        self._call("put", f"/activities/{aid}", data=changes)

    def activities(self, after: float, before: float, max_pages: int = 50,
                   progress: Callable[[int], None] | None = None) -> list[StravaAct]:
        """Aktywności zaczynające się między after a before (czas uniksowy)."""
        out: dict[str, StravaAct] = {}
        for page in range(1, max_pages + 1):
            items = self._get("/athlete/activities", {"after": int(after), "before": int(before),
                                                      "page": page, "per_page": PER_PAGE})
            if not isinstance(items, list):
                raise StravaError(tr("Strava: nieoczekiwana odpowiedź listy aktywności"))
            for a in (StravaAct.from_api(i) for i in items if isinstance(i, dict)):
                if a:
                    out[a.id] = a
            if progress:
                progress(len(out))
            if len(items) < PER_PAGE:
                break
        return sorted(out.values(), key=lambda a: a.start)


# ------------------------------------------------------------------ dopasowanie
def _overlaps(a: tuple[float, float], b: tuple[float, float]) -> bool:
    from switcher import overlaps
    return overlaps(a, b)


class StravaIndex:
    """Aktywności ze Stravy; szuka odpowiednika aktywności z Garmina (czasy w UTC po obu stronach)."""

    def __init__(self, acts: list[StravaAct]):
        self.acts = sorted(acts, key=lambda a: a.start)
        self.starts = [a.start for a in self.acts]

    def __len__(self) -> int:
        return len(self.acts)

    def match(self, start: float, end: float) -> StravaAct | None:
        """Ta sama chwila startu (±2 min), a jeśli takiej nie ma — największe pokrywanie się w czasie."""
        i = bisect.bisect_left(self.starts, start - SEARCH_WINDOW_S)
        j = bisect.bisect_right(self.starts, end + MATCH_START_S)
        best, best_key = None, None
        for a in self.acts[i:j]:
            d = abs(a.start - start)
            span = (a.start, a.start + a.elapsed_s)
            common = max(0.0, min(span[1], end) - max(span[0], start))
            if d <= MATCH_START_S:
                key = (0, d, -common)
            elif a.elapsed_s > 0 and _overlaps(span, (start, end)):
                key = (1, -common, d)
            else:
                continue
            if best_key is None or key < best_key:
                best, best_key = a, key
        return best

    def name_for(self, start: float, end: float) -> str | None:
        a = self.match(start, end)
        return a.name if a and a.name else None
