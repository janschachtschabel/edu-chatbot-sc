"""Grenzen und Werte des Strukturentwurfs (Paket U2, Plan 2026-11-04 T-3/T-8).

Die Blockdaten sind seit TV-3 (Plan 2026-12-15) ein Baum v2 (``themenbaum_v2.baum`` liest,
``baum_bau`` baut und prüft). Hier stehen die Grenzen, die dort gelten (Tiefe, Zahl der Punkte,
Textlängen, Inhalte), die Normalform von Fach und Bildungsstufe aus Argumenten (T-8: die
Bildungsstufe nur aus der festen Liste der WLO-Labels, sonst gar nicht — ein geratener Wert sähe
aus wie ein erkannter), :func:`knoten_aus` für Punkte aus WLO-Daten (``strukturentwurf_bestand``)
und :func:`neue_kennung`. TV-6: das alte Format ``wlo.sammlungsstruktur@1`` und seine Helfer sind
entfernt.

Schema: ``frontend/projects/ui-module/src/ui-strukturentwurf/manifest.json`` (``eingabe``).

Rein und ohne I/O.
"""

from __future__ import annotations

from typing import Any, Final

HOECHSTENS_OBEN: Final = 30
HOECHSTENS_KINDER: Final = 15
HOECHSTE_TIEFE: Final = 4
HOECHSTENS_KNOTEN: Final = 250
TITEL_ZEICHEN: Final = 120
BESCHREIBUNG_ZEICHEN: Final = 300
KEYWORDS: Final = 8
KEYWORD_ZEICHEN: Final = 40
FACH_ZEICHEN: Final = 60
KENNUNG: Final = r"^[A-Za-z0-9_-]{1,64}$"
#: TG-3f: Inhalte (Dateiverweise) im ganzen Entwurf — wie ``upload_antwort.MAX_DATEIEN``.
HOECHSTENS_INHALTE: Final = 500

#: Die Bildungsstufen-Labels des WLO-Vokabulars (wie in den Werkzeugbeschreibungen,
#: ``services/mcp/tool_defs``) — und die Schreibweisen, die Modell und Person dafür nehmen.
#: Review N3 (MINOR 7): dazu die übrigen Labels des Vokabulars ``educationalContext`` (Schnappschuss
#: ``tests/schnappschuss_bildungsstufen.json``) — sonst verwürfe der Abgleich echte Treffer.
BILDUNGSSTUFEN: Final = ("Elementarbereich", "Primarstufe", "Sekundarstufe I", "Sekundarstufe II",
                         "Berufliche Bildung", "Hochschule", "Erwachsenenbildung", "Fortbildung",
                         "Schule", "Förderschule", "Fernunterricht", "Informelles Lernen")
_SYNONYME: Final = {
    "grundschule": "Primarstufe", "kita": "Elementarbereich", "kindergarten": "Elementarbereich",
    "sekundarstufe 1": "Sekundarstufe I", "sek i": "Sekundarstufe I", "sek 1": "Sekundarstufe I",
    "sekundarstufe 2": "Sekundarstufe II", "sek ii": "Sekundarstufe II",
    "sek 2": "Sekundarstufe II", "oberstufe": "Sekundarstufe II",
    "berufsschule": "Berufliche Bildung", "universität": "Hochschule",
    "weiterbildung": "Fortbildung",
}
_STUFEN: Final = {s.lower(): s for s in BILDUNGSSTUFEN} | _SYNONYME


def _text(wert: Any, deckel: int) -> str:
    return " ".join(wert.split())[:deckel] if isinstance(wert, str) else ""


def bildungsstufe(wert: Any) -> str | None:
    """Das WLO-Label einer Bildungsstufe — oder ``None``, wenn es keines ist."""
    return _STUFEN.get(_text(wert, 80).lower()) or None


def fach(wert: Any) -> str | None:
    """Ein Fach als kurzes Label (≤ 60 Zeichen) — oder ``None``."""
    text = _text(wert, FACH_ZEICHEN + 1)
    return text if text and len(text) <= FACH_ZEICHEN else None


def _keywords(wert: Any) -> list[str]:
    if not isinstance(wert, list):
        return []
    aus: list[str] = []
    for w in wert:
        text = _text(w, KEYWORD_ZEICHEN)
        if text and text.lower() not in {a.lower() for a in aus}:
            aus.append(text)
    return aus[:KEYWORDS]


def knoten_aus(roh: Any, kennung: str, *, wurzel: dict[str, Any]) -> dict[str, Any] | None:
    """Ein bereinigter Knoten OHNE Kinder aus Modell- oder WLO-Daten; ``None`` ohne Titel.

    Fach und Bildungsstufe nur, wenn erkannt und anders als an der ``wurzel``."""
    if not isinstance(roh, dict) or not (titel := _text(roh.get("titel"), TITEL_ZEICHEN)):
        return None
    knoten: dict[str, Any] = {"id": kennung, "titel": titel}
    if beschreibung := _text(roh.get("beschreibung"), BESCHREIBUNG_ZEICHEN):
        knoten["beschreibung"] = beschreibung
    if keywords := _keywords(roh.get("keywords")):
        knoten["keywords"] = keywords
    for feld, form in (("fach", fach), ("bildungsstufe", bildungsstufe)):
        if (wert := form(roh.get(feld))) and wert != wurzel.get(feld):
            knoten[feld] = wert
    return knoten


def neue_kennung(eltern: str | None, vergeben: set[str]) -> str:
    """Die nächste freie Kennung unter ``eltern`` (``k1`` → ``k1-1``, ``k1-2`` …; oben ``k1``,
    ``k2`` …) — und gleich vergeben."""
    praefix = f"{eltern}-" if eltern else "k"
    nummer = 1
    while f"{praefix}{nummer}" in vergeben:
        nummer += 1
    kennung = f"{praefix}{nummer}"
    if len(kennung) > 40:                 # tiefe Pfade aus langen WLO-Kennungen
        kennung = f"k{len(vergeben) + 1}"
        while kennung in vergeben:
            kennung += "x"
    vergeben.add(kennung)
    return kennung
