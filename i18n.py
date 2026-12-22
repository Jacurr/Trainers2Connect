"""Język interfejsu: polski (tekst w kodzie) albo angielski (słownik w i18n_en.py).

Teksty w kodzie są po polsku i przechodzą przez tr(); w trybie angielskim tr() zwraca tłumaczenie
(brak tłumaczenia — tekst polski). Szablony z polami ({n}) tłumaczy się przed .format().
Język ustawia App przy starcie (set_language), zanim powstaną okna — dlatego tr() wołamy w chwili
wyświetlania, nie przy imporcie modułu (stałe modułu tłumaczy się w miejscu użycia)."""

from __future__ import annotations

LANGUAGES = {"system": "Jak w Windows", "pl": "Polski", "en": "English"}
_lang = "pl"
_en: dict[str, str] | None = None


def windows_language() -> str:
    """'pl', gdy język interfejsu Windows jest polski, inaczej 'en'."""
    try:
        import ctypes
        return "pl" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x15 else "en"
    except (AttributeError, OSError):
        return "pl"


def resolve(mode: str) -> str:
    return mode if mode in ("pl", "en") else windows_language()


def set_language(mode: str) -> str:
    global _lang, _en
    _lang = resolve(mode)
    if _lang == "en" and _en is None:
        from i18n_en import EN
        _en = EN
    return _lang


def current() -> str:
    return _lang


def tr(text: str) -> str:
    if _lang == "pl" or not _en:
        return text
    return _en.get(text, text)


def language_labels() -> dict[str, str]:
    """Etykiety wyboru języka (nazwy języków zawsze w swoim języku, „Jak w Windows” tłumaczone)."""
    return {k: tr(v) if k == "system" else v for k, v in LANGUAGES.items()}
