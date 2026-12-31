"""Urządzenia Garmin do wyboru w podpisie pliku FIT.

Numery produktów (garmin_product) z oficjalnego profilu Garmin FIT SDK 21.225.
"""

from __future__ import annotations
from i18n import tr

# (grupa, nazwa, ID produktu)
DEVICES: list[tuple[str, str, int]] = [
    ("Trenażer", "Tacx NEO 2T Smart", 4267),
    ("Trenażer", "Tacx NEO 2 Smart", 4266),
    ("Trenażer", "Tacx NEO Smart", 4265),
    ("Trenażer", "Tacx NEO Smart Bike", 4268),
    ("Trenażer", "Tacx Flux 2 Smart", 4275),
    ("Trenażer", "Tacx Flux / Flux S Smart", 4274),
    ("Trenażer", "Tacx Flow Smart", 4270),
    ("Trenażer", "Tacx Vortex Smart", 4271),
    ("Aplikacja", "Tacx Training App (Windows)", 20533),
    ("Licznik", "Edge 1060", 4962),
    ("Licznik", "Edge 1050", 4440),
    ("Licznik", "Edge 1040", 3843),
    ("Licznik", "Edge 1030 Plus", 3570),
    ("Licznik", "Edge 1030", 2713),
    ("Licznik", "Edge 850", 4634),
    ("Licznik", "Edge 840", 4062),
    ("Licznik", "Edge 830", 3122),
    ("Licznik", "Edge 550", 4633),
    ("Licznik", "Edge 540", 4061),
    ("Licznik", "Edge 530", 3121),
    ("Licznik", "Edge 520 Plus", 3112),
    ("Licznik", "Edge 130 Plus", 3558),
    ("Licznik", "Edge MTB", 4655),
    ("Licznik", "Edge Explore 2", 4169),
    ("Zegarek", "fēnix 9 Pro Solar 51 mm", 4956),
    ("Zegarek", "fēnix 9 Pro Solar 47 mm", 4955),
    ("Zegarek", "fēnix 9 Pro 51 mm", 4954),
    ("Zegarek", "fēnix 9 Pro 47 mm", 4953),
    ("Zegarek", "fēnix 9 Pro 43 mm", 4952),
    ("Zegarek", "fēnix 9", 5134),
    ("Zegarek", "fēnix 9 43 mm", 5133),
    ("Zegarek", "fēnix 8 Pro", 4631),
    ("Zegarek", "fēnix 8", 4536),
    ("Zegarek", "fēnix 7X Pro Solar", 4376),
    ("Zegarek", "fēnix 7 Pro Solar", 4375),
    ("Zegarek", "fēnix 7X", 3907),
    ("Zegarek", "fēnix 7", 3906),
    ("Zegarek", "epix Pro (gen 2) 51 mm", 4314),
    ("Zegarek", "epix (gen 2)", 3943),
    ("Zegarek", "Enduro 4", 5169),
    ("Zegarek", "Enduro 3", 4575),
    ("Zegarek", "Enduro 2", 4341),
    ("Zegarek", "Enduro", 3638),
    ("Zegarek", "Forerunner 970", 4565),
    ("Zegarek", "Forerunner 965", 4315),
    ("Zegarek", "Forerunner 955", 4024),
    ("Zegarek", "Forerunner 945 LTE", 3652),
    ("Zegarek", "Forerunner 945", 3113),
    ("Zegarek", "Forerunner 935", 2691),
    ("Zegarek", "Forerunner 570", 4570),
    ("Zegarek", "Forerunner 265", 4257),
    ("Zegarek", "Forerunner 255", 3992),
    ("Zegarek", "Venu 4", 4643),
    ("Zegarek", "Venu 3", 4260),
    ("Zegarek", "vivoactive 6", 4625),
    ("Zegarek", "Instinct 3 AMOLED 45 mm", 4586),
    ("Zegarek", "Legacy Saga – Rey", 3498),
    ("Zegarek", "Legacy Saga – Darth Vader", 3499),
    ("Zegarek", "Legacy Hero – Captain Marvel", 3500),
    ("Zegarek", "Legacy Hero – First Avenger", 3501),
]

CUSTOM = "Inne — własne ID produktu"


def label(group: str, name: str, pid: int) -> str:
    return f"{tr(group)}: {name}  ({pid})"


def custom() -> str:
    """Pozycja „Inne — własne ID produktu” w bieżącym języku."""
    return tr(CUSTOM)


def labels() -> list[str]:
    return [label(*d) for d in DEVICES] + [custom()]


def name_of(pid: int) -> str:
    for _g, name, p in DEVICES:
        if p == pid:
            return name
    return tr("produkt {pid}").format(pid=pid)


def label_of(pid: int) -> str:
    for d in DEVICES:
        if d[2] == pid:
            return label(*d)
    return custom()


def pid_of(lbl: str) -> int | None:
    for d in DEVICES:
        if label(*d) == lbl:
            return d[2]
    return None
