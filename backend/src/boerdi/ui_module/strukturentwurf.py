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

import re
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
#: Länge der Kennung eines Punkts (Schlüssel v2) — die eine Grenze, auch für den Abgleich.
KENNUNG_ZEICHEN: Final = 64
KENNUNG: Final = rf"^[A-Za-z0-9_-]{{1,{KENNUNG_ZEICHEN}}}$"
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


#: Plan 2026-12-16 (MS-E1, MS-E7): höchstens so viele Werte je Feld in der GENERIERUNG —
#: Werkzeug-Argumente, KI-Text, Anfrage an das Verfahren (``frame``).
RAHMEN_WERTE: Final = 20
#: MS-E7 (Nutzer 17.12.): höchstens so viele Werte je Feld im GESPEICHERTEN Entwurf — von Hand
#: gesetzt oder vom Rückweg der Redaktion. Eine Schutzgrenze über der Größe der Vokabulare
#: (Fach 70 + Hochschulfächer 344); nichts davon geht verloren.
GESPEICHERT_WERTE: Final = 500
#: MS-E3: Argument des Werkzeugs → Feld des Vokabulars (``themenbaum_v2.vokabular``).
RAHMEN_FELDER: Final = {"fach": "fach", "bildungsstufe": "stufe", "zielgruppe": "rolle"}
#: MS-Fix BE, Befund 6: so trennt ein Text mehrere Werte („Sekundarstufe I, Sekundarstufe II“).
_LISTE: Final = re.compile(r"[,;]")
#: Schreibweisen für Zielgruppen, die das Vokabular ``intendedEndUserRole`` nicht als Alternativ-
#: label führt.
_ROLLEN: Final = {
    "lehrkraft": "Lehrer/in", "lehrkräfte": "Lehrer/in", "lehrer/innen": "Lehrer/in",
    "lehrerinnen und lehrer": "Lehrer/in", "schüler/in": "Lerner/in",
    "schüler/innen": "Lerner/in", "schülerinnen und schüler": "Lerner/in",
    "lerner": "Lerner/in", "lernerin": "Lerner/in",
}


def werte(wert: Any, hoechstens: int | None = RAHMEN_WERTE) -> list[str]:
    """MS-E3: ein Text oder eine Liste von Texten → Liste (Leerraum zusammengezogen, ohne Leere und
    Doppel, höchstens ``hoechstens``; ``None``: alle). Anderes zählt nicht."""
    roh = [wert] if isinstance(wert, str) else wert if isinstance(wert, (list, tuple)) else []
    aus: list[str] = []
    for w in roh:
        text = _text(w, 300)
        if text and text.casefold() not in {a.casefold() for a in aus}:
            aus.append(text)
    return aus[:hoechstens]


#: MS-Fix2 BE, Befund 9: der Hinweis an die Person, wenn ein Feld gekürzt wurde (auch
#: ``strukturentwurf_vokabular``).
NAME: Final = {"fach": "Fach", "bildungsstufe": "Bildungsstufe", "zielgruppe": "Zielgruppe"}
GEKUERZT: Final = "{name}: mehr als {n} Werte – nur die ersten {n} übernommen."
#: Review-Befund 1 (MS-E7): der Rahmen einer Vorlage wird nur für die Erzeugung gekürzt.
GEKUERZT_VORLAGE: Final = ("{name}: mehr als {n} Werte – für die Erzeugung nur die ersten {n} "
                           "berücksichtigt; der Entwurf behält alle.")


def gekuerzt_satz(argument: str, *, vorlage: bool = False) -> str:
    return (GEKUERZT_VORLAGE if vorlage else GEKUERZT).format(name=NAME[argument], n=RAHMEN_WERTE)


def abbilden(argument: str, wert: Any) -> tuple[list[str], list[str]]:
    """MS-E3: jeden Wert von ``fach``/``bildungsstufe``/``zielgruppe`` (Label, Alternativlabel
    oder URI) einzeln auf das Vokabular → (URIs ohne Doppel, Freitext ohne Treffer), je höchstens
    :data:`RAHMEN_WERTE` (ob gekürzt wurde, sagt :func:`abbildung`)."""
    uris, frei, _gekuerzt = abbildung(argument, wert)
    return uris, frei


def abbildung(argument: str, wert: Any) -> tuple[list[str], list[str], bool]:
    """Wie :func:`abbilden`, dazu ob die URIs über :data:`RAHMEN_WERTE` hinausgingen (MS-Fix2
    BE, Befund 9: nie still gekürzt; MS-Fix3, Befund 3: nur die URIs — Freitext geht nicht in
    den Rahmen). Freitext nur bis :data:`FACH_ZEICHEN`; eine
    Bildungsstufe zuerst über die WLO-Labels (:func:`bildungsstufe`)."""
    from boerdi.themenbaum_v2 import vokabular

    feld: Any = RAHMEN_FELDER[argument]

    def eine(text: str) -> str | None:
        if text.startswith(("http://", "https://")) and vokabular.kennt(feld, text):
            return vokabular.normalisiert(text)
        if feld == "stufe":
            return vokabular.uri_fuer(feld, bildungsstufe(text) or text)
        if feld == "rolle":
            return vokabular.uri_fuer(feld, _ROLLEN.get(text.casefold(), text))
        return vokabular.uri_fuer(feld, text)

    uris: list[str] = []
    frei: list[str] = []
    for text in werte(wert, None):
        # MS-Fix BE, Befund 6: zuerst der ganze Text (Fach-Labels tragen Kommas: „Arbeit,
        # Wirtschaft, Technik“); ohne Treffer die Teile an „,“/„;“ einzeln — trifft keiner, bleibt
        # der Text ganz Freitext
        teile = [t for t in (" ".join(t.split()) for t in _LISTE.split(text)) if t]
        if (uri := eine(text)) is not None:
            treffer = [(text, uri)]
        elif len(teile) > 1 and any(eine(t) for t in teile):
            treffer = [(t, eine(t)) for t in teile]
        else:
            treffer = [(text, None)]
        for stueck, gefunden in treffer:
            if gefunden:
                if gefunden not in uris:
                    uris.append(gefunden)
            elif len(stueck) <= FACH_ZEICHEN and stueck not in frei:
                frei.append(stueck)
    return uris[:RAHMEN_WERTE], frei[:RAHMEN_WERTE], len(uris) > RAHMEN_WERTE


def als_angabe(werte_: list[str]) -> str | list[str] | None:
    """Freitext unter ``boerdi``: ein Wert als Text (Form wie bisher), mehrere als Liste."""
    if not werte_:
        return None
    return werte_[0] if len(werte_) == 1 else list(werte_[:RAHMEN_WERTE])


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
