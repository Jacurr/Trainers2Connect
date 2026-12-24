"""Nazwy aktywności z konta Zwift (nieoficjalne API, to samo co aplikacja Zwift Companion).

Hasło nie jest zapisywane — tylko token odświeżania w pliku JSON.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from feed_common import (FeedActivity as ZwiftActivity, FeedBadCredentials as ZwiftBadCredentials,
                         FeedError as ZwiftError, FeedNeedsLogin as ZwiftNeedsLogin, FeedNoFile as ZwiftNoFile,
                         FeedOffline as ZwiftOffline, _requests, is_fit, parse_time)
from files import write_text
from i18n import tr


AUTH_URL = "https://secure.zwift.com/auth/realms/zwift/protocol/openid-connect/token"
API = "https://us-or-rly101.zwift.com/api"
CLIENT_ID = "Zwift_Mobile_Link"
HEADERS = {"Accept": "application/json", "User-Agent": "Zwift/1.0 (trainers2connect)"}
PAGE = 50
FRESH_S = 86400              # tak długo brak pliku .fit może być chwilowy (jazda trwa albo Zwift jeszcze zapisuje)


def parse_activity(item: dict) -> ZwiftActivity | None:
    a = item.get("activity") if isinstance(item.get("activity"), dict) else item
    name = a.get("name") or a.get("activityName") or a.get("title")
    start = parse_time(a.get("startDate") or a.get("startDateTime") or a.get("startTime") or a.get("start"))
    aid = next((a[k] for k in ("id_str", "id", "activityId") if a.get(k) is not None), None)
    if not name or start is None or aid is None:
        return None
    dist = a.get("distanceInMeters") or a.get("distance")
    end = parse_time(a.get("endDate") or a.get("endDateTime") or a.get("endTime"))
    ms = a.get("movingTimeInMs") or a.get("elapsedTimeInMs")
    if end is None and isinstance(ms, (int, float)) and ms > 0:
        end = start + ms / 1000
    return ZwiftActivity(str(aid), str(name).strip(), start, float(dist) if dist else None, end, fit_url(a))


def fit_url(a: dict) -> str:
    """Adres pliku .fit aktywności: pola fitFileBucket + fitFileKey z feedu albo ze szczegółów aktywności."""
    bucket, key = a.get("fitFileBucket"), a.get("fitFileKey")
    if not bucket or not key:
        return ""
    return f"https://{bucket}.s3.amazonaws.com/{str(key).lstrip('/')}"


class ZwiftClient:
    def __init__(self, token_path: Path):
        self.token_path = token_path
        self._session = None              # requests.Session — tworzona przy pierwszym zapytaniu
        self.tok: dict = {}
        self.access = ""
        self.access_until = 0.0

    # --------------------------------------------------------- logowanie
    @property
    def session(self):
        if self._session is None:
            self._session = _requests().Session()
            self._session.headers.update(HEADERS)
        return self._session

    def has_saved_tokens(self) -> bool:
        return self.token_path.exists()

    @property
    def logged_in(self) -> bool:
        return bool(self.access) and time.time() < self.access_until

    def _token_request(self, data: dict) -> None:
        try:
            r = self.session.post(AUTH_URL, data={"client_id": CLIENT_ID, **data}, timeout=30)
        except _requests().RequestException as e:
            raise ZwiftOffline(tr("brak połączenia z Zwift ({__name__})").format(__name__=e.__class__.__name__)) from e
        if r.status_code in (400, 401):
            try:
                err = r.json().get("error", "")
            except ValueError:
                err = ""
            if data.get("grant_type") == "password":
                raise ZwiftBadCredentials(tr("Zwift odrzucił e-mail lub hasło. Użyj danych, którymi logujesz się na "
                                             "zwift.com (przy logowaniu przez Apple/Google ustaw najpierw hasło do "
                                             "konta Zwift)."))
            raise ZwiftNeedsLogin(tr("logowanie do Zwift wygasło ({x}) — zaloguj się ponownie").format(x=err or r.status_code))
        if r.status_code == 429:
            raise ZwiftOffline(tr("Zwift: za dużo prób logowania — spróbuj za kilka minut"))
        if not r.ok:
            raise ZwiftError(tr("Zwift: błąd logowania HTTP {status_code}").format(status_code=r.status_code))
        t = r.json()
        self.access = t["access_token"]
        self.access_until = time.time() + int(t.get("expires_in", 300)) - 30
        self.tok["refresh_token"] = t.get("refresh_token", self.tok.get("refresh_token"))
        self._save()

    def _save(self) -> None:
        write_text(self.token_path, json.dumps(self.tok))

    def login_with_password(self, email: str, password: str) -> None:
        self.tok = {}
        self._token_request({"grant_type": "password", "username": email, "password": password})
        self.tok["profile_id"] = str(self._get("/profiles/me")["id"])
        self._save()

    def login_with_tokens(self) -> None:
        try:
            self.tok = json.loads(self.token_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise ZwiftNeedsLogin(tr("brak zapisanego logowania do Zwift")) from e
        if not self.tok.get("refresh_token"):
            raise ZwiftNeedsLogin(tr("brak zapisanego logowania do Zwift"))
        self._token_request({"grant_type": "refresh_token", "refresh_token": self.tok["refresh_token"]})
        if not self.tok.get("profile_id"):
            self.tok["profile_id"] = str(self._get("/profiles/me")["id"])
            self._save()

    def logout(self) -> None:
        self.tok, self.access, self.access_until = {}, "", 0.0
        try:
            self.token_path.unlink()
        except FileNotFoundError:
            pass

    # --------------------------------------------------------------- API
    def _get(self, path: str, params: dict | None = None):
        if not self.logged_in:
            if self.tok.get("refresh_token"):
                self._token_request({"grant_type": "refresh_token", "refresh_token": self.tok["refresh_token"]})
            else:
                raise ZwiftNeedsLogin(tr("nie zalogowano do Zwift"))
        try:
            r = self.session.get(API + path, params=params, timeout=30,
                                 headers={"Authorization": f"Bearer {self.access}"})
        except _requests().RequestException as e:
            raise ZwiftOffline(tr("brak połączenia z Zwift ({__name__})").format(__name__=e.__class__.__name__)) from e
        if r.status_code == 401:
            raise ZwiftNeedsLogin(tr("logowanie do Zwift wygasło — zaloguj się ponownie"))
        if not r.ok:
            raise ZwiftError(tr("Zwift: HTTP {status_code} dla {path}").format(status_code=r.status_code, path=path))
        try:
            return r.json()
        except ValueError as e:
            raise ZwiftError(tr("Zwift: nieoczekiwana odpowiedź dla {path}").format(path=path)) from e

    def activities(self, oldest: float, max_pages: int = 40) -> list[ZwiftActivity]:
        """Aktywności od najnowszej do pierwszej starszej niż `oldest` (czas uniksowy)."""
        pid = self.tok.get("profile_id") or str(self._get("/profiles/me")["id"])
        out: dict[str, ZwiftActivity] = {}
        for page in range(max_pages):
            data = self._get(f"/profiles/{pid}/activities", {"start": page * PAGE, "limit": PAGE})
            items = data if isinstance(data, list) else (data.get("activities") or data.get("data") or [])
            acts = [a for a in (parse_activity(i) for i in items if isinstance(i, dict)) if a]
            new = [a for a in acts if a.id not in out]
            for a in new:
                out[a.id] = a
            if not new or len(items) < PAGE or min(a.start for a in acts) < oldest:
                break
        return sorted(out.values(), key=lambda a: a.start, reverse=True)

    def ftp(self):
        """FTP z profilu, tak jak podał je Zwift (sprawdza je power_stats.valid_ftp)."""
        profile = self._get("/profiles/me")
        return profile.get("ftp") if isinstance(profile, dict) else None

    def download_fit(self, act: ZwiftActivity) -> bytes:
        """Plik .fit aktywności z konta Zwift. Gdy feed nie podał adresu — pyta o szczegóły aktywności."""
        url = act.fit_url
        if not url:
            url = fit_url(self._get(f"/activities/{act.id}"))
        if not url:
            error = ZwiftError if time.time() - act.start < FRESH_S else ZwiftNoFile
            raise error(tr("Zwift: aktywność {id} nie ma pliku .fit").format(id=act.id))
        try:
            r = self.session.get(url, timeout=60)
        except _requests().RequestException as e:
            raise ZwiftOffline(tr("brak połączenia z Zwift ({__name__})").format(__name__=e.__class__.__name__)) from e
        if not r.ok:
            raise ZwiftError(tr("Zwift: HTTP {status_code} przy pobieraniu pliku .fit").format(status_code=r.status_code))
        if not is_fit(r.content):
            raise ZwiftError(tr("Zwift: pobrany plik nie jest plikiem .fit"))
        return r.content
