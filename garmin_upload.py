"""Wysyłanie plików do Garmin Connect przez nieoficjalną bibliotekę garminconnect.

Hasło nie jest nigdzie zapisywane. Po pierwszym logowaniu biblioteka zapisuje
tokeny w pliku (domyślnie %USERPROFILE%\\.trainers2connect\\garmin_tokens.json),
więc kolejne uruchomienia nie pytają o hasło ani o kod MFA.

Do zmiany nazw i podmiany aktywności: lista aktywności, zmiana nazwy, pobranie oryginalnego
pliku (kopia zapasowa) i usuwanie.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING
from i18n import tr

if TYPE_CHECKING:
    from garminconnect import Garmin


def _lib():
    """Biblioteka garminconnect (z curl_cffi) ładowana dopiero przy pierwszym użyciu — to ok. 0,8 s
    startu aplikacji, a logowanie i tak odbywa się w wątku tła."""
    import garminconnect
    return garminconnect


class GarminError(Exception):
    pass


class GarminNeedsLogin(GarminError):
    pass


class GarminBadCredentials(GarminError):
    pass


class GarminRateLimited(GarminError):
    pass


class GarminRejected(GarminError):
    """Garmin odebrał plik i go odrzucił — ponowna wysyłka nic nie da."""


class DuplicateActivity(GarminError):
    pass


class ActivityNotFound(GarminError):
    pass


class GarminUploader:
    def __init__(self, token_path: Path):
        self.token_path = token_path
        self.api: Garmin | None = None

    @property
    def logged_in(self) -> bool:
        return self.api is not None

    def has_saved_tokens(self) -> bool:
        return self.token_path.exists()

    def login_with_tokens(self) -> None:
        if not self.has_saved_tokens():
            raise GarminNeedsLogin(tr("Brak zapisanego logowania do Garmin Connect."))
        gc = _lib()
        api = gc.Garmin()
        try:
            api.login(str(self.token_path))
        except gc.GarminConnectTooManyRequestsError as e:      # nie dziedziczy po ConnectionError
            raise GarminRateLimited(tr("Garmin ogranicza liczbę zapytań (HTTP 429). Odczekaj co najmniej "
                                       "kilkanaście minut i wznów.")) from e
        except gc.GarminConnectAuthenticationError as e:
            raise GarminNeedsLogin(tr("Zapisane logowanie wygasło: {e}").format(e=e)) from e
        except gc.GarminConnectConnectionError as e:
            raise GarminError(tr("Błąd połączenia z Garmin Connect: {e}").format(e=e)) from e
        self.api = api

    def login_with_password(self, email: str, password: str,
                            prompt_mfa: Callable[[], str]) -> None:
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        gc = _lib()
        api = gc.Garmin(email=email, password=password, prompt_mfa=prompt_mfa)
        try:
            api.login(str(self.token_path))
        except gc.GarminConnectTooManyRequestsError as e:
            raise GarminRateLimited(tr("Garmin chwilowo blokuje logowanie (za dużo prób). Odczekaj co najmniej "
                                       "kilkanaście minut.")) from e
        except gc.GarminConnectAuthenticationError as e:
            text = str(e)
            if "401" in text or "invalid" in text.lower():
                raise GarminBadCredentials(
                    tr("Garmin odrzucił e-mail lub hasło. Sprawdź, czy logujesz się tymi samymi danymi co na "
                       "connect.garmin.com. Jeśli wchodzisz tam przez Apple lub Google, najpierw ustaw hasło Garmin "
                       "(„Nie pamiętasz hasła?” na stronie logowania).")) from e
            raise GarminError(tr("Logowanie nieudane: {e}").format(e=e)) from e
        except gc.GarminConnectConnectionError as e:
            raise GarminError(tr("Błąd połączenia z Garmin Connect: {e}").format(e=e)) from e
        self.api = api

    def logout(self) -> None:
        self.api = None
        try:
            self.token_path.unlink()
        except FileNotFoundError:
            pass

    # ------------------------------------------------ lista, nazwy, kopia, usuwanie
    def _call(self, method: str, *args):
        """Wywołanie metody API z zamianą wyjątków biblioteki na nasze. Metoda jest podana nazwą, bo po wygaśnięciu
        logowania self.api to None — wtedy ma być GarminNeedsLogin, a nie AttributeError."""
        if self.api is None:
            raise GarminNeedsLogin(tr("Nie zalogowano do Garmin Connect."))
        gc = _lib()
        try:
            return getattr(self.api, method)(*args)
        except gc.GarminConnectTooManyRequestsError as e:
            raise GarminRateLimited(tr("Garmin ogranicza liczbę zapytań (HTTP 429). Odczekaj co najmniej "
                                       "kilkanaście minut i wznów — zrobione wymiany są zapamiętane.")) from e
        except gc.GarminConnectNotFoundError as e:
            raise ActivityNotFound(tr("Nie ma takiej aktywności w Garmin Connect.")) from e
        except gc.GarminConnectAuthenticationError as e:
            self.api = None
            raise GarminNeedsLogin(tr("Garmin odrzucił logowanie: {e}").format(e=e)) from e
        except gc.GarminConnectConnectionError as e:
            text = str(e)
            if "429" in text:
                raise GarminRateLimited(tr("Garmin ogranicza liczbę zapytań (HTTP 429). Odczekaj co najmniej "
                                           "kilkanaście minut i wznów.")) from e
            if "404" in text:
                raise ActivityNotFound(tr("Nie ma takiej aktywności w Garmin Connect.")) from e
            raise GarminError(text) from e

    def list_activities(self, date_from: str, date_to: str) -> list[dict]:
        """Aktywności z zakresu dat (RRRR-MM-DD, włącznie)."""
        return list(self._call("get_activities_by_date", date_from, date_to) or [])

    def download_original(self, activity_id: int) -> bytes:
        """Oryginalny plik aktywności (archiwum ZIP z plikiem FIT) — kopia zapasowa przed usunięciem."""
        fmt = _lib().Garmin.ActivityDownloadFormat.ORIGINAL
        return self._call("download_activity", str(activity_id), fmt)

    def delete(self, activity_id: int) -> None:
        self._call("delete_activity", str(activity_id))

    def exists(self, activity_id: int) -> bool:
        try:
            self._call("get_activity", str(activity_id))
            return True
        except ActivityNotFound:
            return False

    def activity_name(self, activity_id: int) -> str:
        """Bieżąca nazwa aktywności w Garmin Connect (ActivityNotFound, jeśli jej nie ma)."""
        data = self._call("get_activity", str(activity_id)) or {}
        return str(data.get("activityName") or "")

    def rename(self, activity_id: int, title: str) -> None:
        self._call("set_activity_name", str(activity_id), title)

    def find_new(self, start_utc: float, exclude: set[int]) -> int | None:
        """Po wysyłce: ID nowej aktywności — zaczynającej się o tej godzinie i nie z listy `exclude`
        (stare aktywności z zegarka, które za chwilę usuniemy)."""
        if self.api is None:
            return None
        return find_uploaded(self.api, start_utc, None, exclude=exclude)

    def name_uploaded(self, start_utc: float | None, serial: int | None, title: str,
                      aid: int | None = None) -> str | None:
        """Po wysyłce: znajdź aktywność (chyba że Garmin od razu podał jej ID), nadaj jej tytuł, zwróć link
        (albo None)."""
        if self.api is None:
            return None
        if aid is None and start_utc:
            aid = find_uploaded(self.api, start_utc, serial)
        if aid is None:
            return None
        if title:
            try:
                self.api.set_activity_name(str(aid), title)
            except Exception:  # noqa: BLE001 — nazwa to dodatek, link i tak zwracamy
                pass
        return ACTIVITY_URL.format(aid)

    def send(self, path: Path, mode: str = "import") -> str:
        """mode='import' — punkt importu aplikacji Garmin; 'upload' — zwykły upload. Przy obu Garmin może przekazać jazdę do
        Stravy (sprawdzone dla importu 2026-12-24); drugiej takiej samej Strava nie przyjmuje."""
        if self.api is None:
            raise GarminNeedsLogin(tr("Nie zalogowano do Garmin Connect."))
        gc = _lib()
        try:
            if mode == "upload":
                resp = self.api.upload_activity(str(path))
                return _describe(resp)
            resp = self.api.import_activity(str(path))
            return _describe(resp)
        except gc.GarminConnectTooManyRequestsError as e:
            raise GarminRateLimited(tr("Garmin ogranicza liczbę zapytań (HTTP 429). Odczekaj co najmniej "
                                       "kilkanaście minut i wznów.")) from e
        except gc.GarminConnectAuthenticationError as e:
            self.api = None
            raise GarminNeedsLogin(tr("Garmin odrzucił logowanie: {e}").format(e=e)) from e
        except gc.GarminConnectConnectionError as e:
            text = str(e)
            if "duplicate" in text.lower() or "409" in text:
                raise DuplicateActivity(tr("Ta aktywność już jest w Garmin Connect.")) from e
            raise GarminError(text) from e


ACTIVITY_URL = "https://connect.garmin.com/modern/activity/{}"


def activity_id_from(info: str) -> int | None:
    """ID aktywności z linku zwróconego przez send() (albo None)."""
    prefix = ACTIVITY_URL.format("")
    if info.startswith(prefix):
        try:
            return int(info[len(prefix):])
        except ValueError:
            return None
    return None


def find_uploaded(api: Garmin, start_utc: float, serial: int | None,
                  tries: int = 6, wait_s: float = 5.0, exclude: set[int] | None = None) -> int | None:
    """Szuka w Garmin Connect aktywności zaczynającej się o tej samej godzinie (±90 s)."""
    exclude = exclude or set()
    import time
    from datetime import datetime, timezone

    days = {datetime.fromtimestamp(start_utc + off).strftime("%Y-%m-%d") for off in (-86400, 0, 86400)}
    lo, hi = min(days), max(days)
    for attempt in range(tries):
        try:
            acts = api.get_activities_by_date(lo, hi)
        except Exception:  # noqa: BLE001
            acts = []
        found: list[tuple[float, int]] = []
        for a in acts:
            gmt = a.get("startTimeGMT")
            if not gmt:
                continue
            try:
                t = datetime.fromisoformat(str(gmt).replace(" ", "T")).replace(tzinfo=timezone.utc).timestamp()
            except ValueError:
                continue
            if int(a["activityId"]) in exclude:
                continue
            if abs(t - start_utc) <= 90 and (serial is None or a.get("deviceId") in (None, serial)):
                found.append((abs(t - start_utc), int(a["activityId"])))
        if found:                  # najbliższa: obok może być nagranie zegarka z tym samym numerem seryjnym
            return min(found)[1]
        if attempt < tries - 1:
            time.sleep(wait_s)
    return None


def _describe(resp) -> str:
    """Wyciąga ID aktywności z odpowiedzi Garmina, jeśli jest."""
    data = resp
    if hasattr(resp, "json"):
        try:
            data = resp.json()
        except ValueError:
            return tr("wysłano")
    if isinstance(data, dict):
        result = data.get("detailedImportResult", data)
        successes = result.get("successes") or []
        failures = result.get("failures") or []
        if failures:
            msgs = []
            for f in failures:
                for m in f.get("messages") or []:
                    msgs.append(str(m.get("content") or m.get("code")))
            text = "; ".join(msgs) or tr("odrzucono plik")
            if "duplicate" in text.lower() or "already exists" in text.lower():
                raise DuplicateActivity(tr("Ta aktywność już jest w Garmin Connect."))
            raise GarminRejected(tr("Garmin odrzucił plik: {text}").format(text=text))
        if successes:
            aid = successes[0].get("internalId")
            if aid:
                return ACTIVITY_URL.format(aid)
    return tr("wysłano (Garmin przetwarza plik)")
