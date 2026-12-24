"""Treningi z konta MyWhoosh (nieoficjalne API — to samo, z którego korzysta event.mywhoosh.com).

Hasło nie jest zapisywane — tylko token. MyWhoosh nie ma znanego sposobu odświeżania tokenu: gdy wygaśnie,
trzeba zalogować się ponownie.
"""

from __future__ import annotations

import base64
import json
import time
import uuid

from feed_common import (FeedActivity, FeedBadCredentials, FeedClient, FeedError, FeedNeedsLogin, FeedNoFile,
                         FeedOffline, parse_time)
from files import write_text
from i18n import tr

LOGIN_URL = "https://services.mywhoosh.com/http-service/api/login"
API = "https://service14.mywhoosh.com/v2/rider/profile"
PROFILE_URL = "https://event.mywhoosh.com/api/auth/get-default-data-for-rider-profile"


def token_expiry(token: str) -> float | None:
    """Ważność tokenu JWT (czas uniksowy) albo None, gdy token jej nie podaje."""
    try:
        part = token.split(".")[1]
        exp = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))).get("exp")
        return float(exp) if exp else None
    except (IndexError, ValueError, AttributeError, TypeError):
        return None


def activity_items(data) -> list[dict] | None:
    """Lista aktywności z odpowiedzi: [..], {"data": [..]} albo {"data": {"results": [..]}}."""
    for _ in range(3):
        if isinstance(data, list):
            return [i for i in data if isinstance(i, dict)]
        if not isinstance(data, dict) or data.get("error") is True:
            return None
        data = data.get("results", data.get("data"))
    return [i for i in data if isinstance(i, dict)] if isinstance(data, list) else None


def total_pages(data) -> int | None:
    """Liczba stron listy ({"data": {"results": [..], "totalPages": 2}}) albo None, gdy serwer jej nie podał."""
    data = data.get("data") if isinstance(data, dict) else None
    try:
        return int(data["totalPages"])
    except (KeyError, TypeError, ValueError):
        return None


def parse_activity(a: dict) -> FeedActivity | None:
    aid = a.get("id") or a.get("_id")
    raw = next((a[k] for k in ("date", "startTime", "createdAt", "timestamp") if a.get(k)), None)
    start = parse_time(int(raw) if isinstance(raw, str) and raw.isdigit() else raw)
    if not aid or start is None:
        return None
    name = str(a.get("name") or a.get("title") or "").strip() or "MyWhoosh"
    return FeedActivity(str(aid), name, start, fit_url=str(a.get("activityFileId") or ""))


class MyWhooshClient(FeedClient):
    service = "MyWhoosh"
    file_prefix = "mywhoosh-"

    @property
    def logged_in(self) -> bool:
        token = self.tok.get("token")
        return bool(token) and (token_expiry(token) or float("inf")) > time.time() + 60

    def _device_id(self) -> str:
        """Stały identyfikator tej instalacji. MyWhoosh każe potwierdzić nowe urządzenie mailem, więc losowy przy
        każdej próbie nigdy nie zostałby uznany; zostaje też po wylogowaniu."""
        path = self.token_path.with_name("mywhoosh_device.txt")
        try:
            return str(uuid.UUID(path.read_text(encoding="ascii").strip()))
        except (OSError, ValueError):
            device = str(uuid.uuid4())
        try:
            write_text(path, device, encoding="ascii")
        except OSError:
            pass
        return device

    def login_with_password(self, email: str, password: str) -> None:
        r = self._send("POST", LOGIN_URL, json={
            "Username": email, "Password": password, "Platform": "Android", "Action": 1001,
            "CorrelationId": str(uuid.uuid4()), "DeviceId": self._device_id(), "Authorization": ""})
        try:
            data = r.json()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            raise self._changed()
        if r.status_code in (400, 401, 403) or not data.get("Success"):
            message = " ".join(str(data.get("Message") or data.get("message") or f"HTTP {r.status_code}").split())[:200]
            if "already logged" in message.lower():       # jedna sesja na konto; zapisany token tego nie wymaga
                raise FeedError(tr("Twoje konto MyWhoosh jest teraz używane na innym urządzeniu, a MyWhoosh pozwala "
                                   "tylko na jedno naraz. Zamknij MyWhoosh wszędzie (komputer, telefon, tablet, "
                                   "telewizor), odczekaj kilka minut i zaloguj się tu ponownie.\n\n"
                                   "Odpowiedź MyWhoosh: {message}").format(message=message))
            if "device" in message.lower():
                raise FeedError(tr("MyWhoosh prosi o potwierdzenie nowego urządzenia. Otwórz wiadomość od MyWhoosh "
                                   "(sprawdź też spam), potwierdź urządzenie i zaloguj się tu ponownie.\n\n"
                                   "Odpowiedź MyWhoosh: {message}").format(message=message))
            raise FeedBadCredentials(tr("MyWhoosh odrzucił logowanie: „{message}”. Użyj e-maila i hasła konta "
                                        "MyWhoosh (przy logowaniu przez Apple/Google ustaw najpierw hasło).")
                                     .format(message=message))
        if not data.get("AccessToken") or not data.get("WhooshId"):
            raise self._changed()
        self.tok = {"token": data["AccessToken"], "whoosh_id": str(data["WhooshId"])}
        self._save()

    def save_web_login(self, token: str, email: str = "") -> None:
        """Token ze strony event.mywhoosh.com (logowanie w oknie przeglądarki — mywhoosh_login.py)."""
        self.tok = {"token": token, "email": email}
        self._save()

    def login_with_tokens(self) -> None:
        self._load("token")
        if not self.logged_in:
            raise self._expired()

    def _post(self, path: str, body: dict):
        if not self.tok.get("token"):
            raise FeedNeedsLogin(tr("nie zalogowano do {service}").format(service=self.service))
        url = path if path.startswith("https://") else f"{API}/{path}"
        r = self._send("POST", url, json=body, headers={"Authorization": f"Bearer {self.tok['token']}"})
        if r.status_code == 401:
            raise self._expired()
        if not r.ok:
            raise FeedError(tr("{service}: HTTP {status_code} dla {path}").format(
                service=self.service, status_code=r.status_code, path=path))
        try:
            return r.json()
        except ValueError as e:
            raise self._changed() from e

    def activities(self, oldest: float, max_pages: int = 40) -> list[FeedActivity]:
        """Aktywności od najnowszej do pierwszej starszej niż `oldest` (czas uniksowy)."""
        out: dict[str, FeedActivity] = {}
        for page in range(1, max_pages + 1):
            try:
                data = self._post("activities", {"page": page, "limit": self.page_size, "sortDate": "DESC"})
                items = activity_items(data)
                if items is None:
                    raise self._changed()
            except (FeedNeedsLogin, FeedOffline):
                raise
            except FeedError:
                if page == 1:
                    raise
                break                           # strona za końcem listy — zostaje to, co już mamy
            acts = [a for a in map(parse_activity, items) if a]
            if items and not acts:              # są aktywności, ale bez znanych pól
                raise self._changed()
            new = [a for a in acts if a.id not in out]
            out.update((a.id, a) for a in new)
            # serwer może oddawać inne strony niż prosimy — kończy pusta/powtórzona strona albo stara data
            if not new or min(a.start for a in new) < oldest or page >= (total_pages(data) or max_pages):
                break
        return sorted(out.values(), key=lambda a: a.start, reverse=True)

    def ftp(self):
        """FTP z profilu, tak jak podał je MyWhoosh (sprawdza je power_stats.valid_ftp)."""
        data = self._post(PROFILE_URL, {})
        try:
            return data["data"]["user"]["userData"]["data"]["PlayerData"]["PlayerPersonalStruct"]["PlayerFtp"]
        except (KeyError, TypeError) as e:
            raise self._changed() from e

    def download_fit(self, act: FeedActivity) -> bytes:
        if not act.fit_url:
            raise FeedNoFile(tr("{service} nie ma pliku .fit tej aktywności").format(service=self.service))
        body = {"fileId": act.fit_url}              # strona wysyła sam numer pliku, aplikacje MyWhoosh także konto
        if self.tok.get("whoosh_id"):
            body["key"] = self.tok["whoosh_id"]
        data = self._post("download-activity-file", body)
        if not isinstance(data, dict):
            raise self._changed()
        if data.get("error") or not isinstance(data.get("data"), str):
            raise FeedError(tr("{service} nie podał adresu pliku .fit").format(service=self.service))
        return self._download(data["data"])          # adres ważny ok. minuty
