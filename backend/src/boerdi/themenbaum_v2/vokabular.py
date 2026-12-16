"""Vokabulare für Fach, Bildungsstufe und Zielgruppe — aus dem mitgelieferten Schnappschuss.

Der Schnappschuss (``daten/*.json``) ist der des Themenbaumgenerators (Stand siehe
``generated_at``, OEH/SkoHub-Vokabulare). Kein Netz zur Laufzeit: das Modul wählt aus genau
diesen Werten, und die Prüfung der Rückwege der Redaktion kennt sie ohne MCP-Aufruf.

Erneuern: die vier Dateien aus ``app/vocab/data/`` des Generators kopieren, danach die Kopie des
Widgets neu erzeugen (``cd frontend && node scripts/entwurf-vokabular.mjs``). Zuletzt geprüft am
16.12.2026 (TV-7): Schnappschuss ``2026-11-24`` gleich dem Generator und gleich SkoHub
(``vocabs.openeduhub.de/w3id.org/openeduhub/vocabs/<name>/index.json``) — 70 Fächer, 12 Stufen,
7 Rollen, 344 Hochschulfächer.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Final, Literal

Feld = Literal["fach", "stufe", "rolle"]

_DATEN: Final = Path(__file__).parent / "daten"
#: Welche Schnappschüsse ein Feld kennt. Fach: die Schulfächer (Auswahl) und — nur zum Erkennen —
#: die Hochschulfächersystematik, die der Generator für die Hochschule nutzt.
_SCHEMATA: Final[dict[str, tuple[str, ...]]] = {
    "fach": ("discipline", "hochschulfaechersystematik"),
    "stufe": ("educationalContext",),
    "rolle": ("intendedEndUserRole",),
}
_AUSWAHL: Final[dict[str, str]] = {
    "fach": "discipline", "stufe": "educationalContext", "rolle": "intendedEndUserRole"}


def normalisiert(uri: str) -> str:
    """Eine URI wie im Schnappschuss: ``http://w3id.org/…``, ohne ``/`` am Ende."""
    uri = uri.strip().rstrip("/")
    if uri.startswith("https://w3id.org/"):
        uri = "http://" + uri.removeprefix("https://")
    return uri


@cache
def _schema(name: str) -> dict:
    return json.loads((_DATEN / f"{name}.json").read_text(encoding="utf-8"))


@cache
def _labels(feld: str) -> dict[str, str]:
    aus: dict[str, str] = {}
    for name in _SCHEMATA[feld]:
        aus.update(_schema(name)["labels"])
    return aus


@cache
def _nach_label(feld: str) -> dict[str, str]:
    """Label und Alternativlabel (klein) → URI; die Auswahlliste gewinnt bei Gleichstand."""
    aus: dict[str, str] = {}
    for name in reversed(_SCHEMATA[feld]):
        for eintrag in _schema(name).get("entries") or []:
            for text in (eintrag["label"], *eintrag.get("alt", [])):
                aus[text.casefold()] = eintrag["uri"]
    return aus


def kennt(feld: Feld, uri: str) -> bool:
    return normalisiert(uri) in _labels(feld)


def label(feld: Feld, uri: str) -> str | None:
    return _labels(feld).get(normalisiert(uri))


def uri_fuer(feld: Feld, text: str) -> str | None:
    """Die URI zu einem Label (auch Alternativlabel) — oder ``None``."""
    return _nach_label(feld).get(" ".join(text.split()).casefold()) if text else None


def optionen(feld: Feld) -> list[dict[str, str]]:
    """``{uri, label}`` für Auswahlfelder, nach Label sortiert."""
    eintraege = _schema(_AUSWAHL[feld]).get("entries") or []
    return sorted(({"uri": e["uri"], "label": e["label"]} for e in eintraege),
                  key=lambda o: o["label"].casefold())


def stand() -> str:
    """Das älteste ``generated_at`` der Schnappschüsse."""
    return min(_schema(n)["generated_at"] for namen in _SCHEMATA.values() for n in namen)
