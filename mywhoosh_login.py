"""Logowanie do MyWhoosh na jego własnej stronie, w osobnym oknie przeglądarki (WebView2).

Logowanie jak w grze MyWhoosh odrzuca, gdy konto jest używane na innym urządzeniu — strona tego nie robi.
Hasło i „Nie jestem robotem” wypełnia człowiek na stronie MyWhoosh; aplikacja odczytuje tylko token, który strona
zapisuje po zalogowaniu. Okno działa w osobnym procesie, bo i ono, i Tkinter potrzebują głównego wątku.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

from i18n import tr
from mywhoosh_api import MyWhooshClient

LOGIN_ARG = "--mywhoosh-login"
ORIGIN = "https://event.mywhoosh.com"
PAGE = ORIGIN + "/auth/login"
OK, CANCELLED, UNAVAILABLE = 0, 3, 4         # kody zakończenia (1 i 2 zwraca sam Python przy błędzie)
POLL_S = 1.0
_JS = ("JSON.stringify({origin: location.origin, token: localStorage.getItem('webToken'),"
       " user: localStorage.getItem('webUser')})")


def page_login(raw, origin: str = ORIGIN) -> dict | None:
    """Token i e-mail z odpowiedzi strony; None — jeszcze niezalogowano albo to inna strona."""
    try:
        data = json.loads(raw)
        token = data["token"]
        if data["origin"] != origin or not isinstance(token, str) or token in ("", "null", "undefined"):
            return None
    except (KeyError, TypeError, ValueError):
        return None
    try:
        email = json.loads(data.get("user") or "{}").get("email")
    except (AttributeError, TypeError, ValueError):
        email = None
    return {"token": token, "email": email if isinstance(email, str) else ""}


def command() -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, LOGIN_ARG]
    return [sys.executable, str(Path(__file__).resolve().with_name("app.py")), LOGIN_ARG]


def open_login() -> int:
    """Otwiera okno logowania i czeka na jego zamknięcie (wątek w tle aplikacji)."""
    try:
        code = subprocess.run(command(), check=False).returncode
    except OSError:
        return UNAVAILABLE
    return code if code in (OK, CANCELLED) else UNAVAILABLE


def run(token_path: Path, page: str = PAGE, origin: str = ORIGIN) -> int:
    """Główna funkcja procesu z oknem. Token zapisuje sama, nie przechodzi więc przez wiersz polecenia ani log."""
    try:
        import webview
    except Exception as e:  # noqa: BLE001 — brak pakietu albo .NET
        print(f"MyWhoosh: brak okna przeglądarki ({e.__class__.__name__}: {e})", file=sys.stderr)
        return UNAVAILABLE
    result = {"code": CANCELLED}
    window = webview.create_window(
        tr("Logowanie do MyWhoosh — {host}").format(host=origin.split("//")[1]), page, width=1000, height=820)

    def watch() -> None:
        if webview.renderer != "edgechromium":       # bez WebView2 zostaje stary silnik IE — strona w nim nie działa
            result["code"] = UNAVAILABLE
            window.destroy()
            return
        while not window.events.closed.is_set():
            try:
                found = page_login(window.evaluate_js(_JS), origin)
            except Exception:  # noqa: BLE001 — strona właśnie się przeładowuje albo okno się zamyka
                found = None
            if found:
                client = MyWhooshClient(token_path)
                client.save_web_login(found["token"], found["email"])
                result["code"] = OK
                window.destroy()
                return
            time.sleep(POLL_S)

    try:
        # tryb prywatny: okno nie zostawia na dysku ciasteczek ani zapisanych haseł
        webview.start(watch, gui="edgechromium", private_mode=True)
    except Exception as e:  # noqa: BLE001
        print(f"MyWhoosh: okno przeglądarki nie działa ({e.__class__.__name__}: {e})", file=sys.stderr)
        return UNAVAILABLE
    return result["code"]
