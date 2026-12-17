"""Server-Linien des Hauptservers und ihre Werkzeugnamen (Plan 2026-12-09, generische Anbindung).

Der Chatbot spricht intern die Namen des WLO-MCP 1.8 (``search_wlo_all``, ``wlo_create_content``
…) — an rund 65 Stellen im Code und in den Seeds. Statt sie alle umzuschreiben, bleiben sie die
**internen Schlüssel**; übersetzt wird nur an der Grenze zum Hauptserver:

- hinaus in ``transport.call_tool`` (:func:`fuer_server`),
- herein in ``faehigkeiten.uebernehmen`` (:func:`intern`), damit jede bestehende Wache
  (``kennt_werkzeug``) auch beim anderen Server richtig antwortet,
- im Antworttext (:func:`text_intern`), damit der Server dem Modell keine Namen nennt, die es so
  nicht angeboten bekommt.

Zuordnung per Regel (Plan 2026-12-17): je Linie ergibt sich der Name beim Server aus dem
internen (:data:`REGEL`); gelistet sind nur echte Umbenennungen (:data:`ABWEICHEND`). Ob ein
Werkzeug da ist, entscheidet die Werkzeugliste des Servers (``faehigkeiten``), keine Liste hier —
zieht der Server ein Werkzeug nach, wird es ohne Code-Änderung genutzt. Der Rückweg kennt die
internen Namen aus ``services/mcp/katalog_namen`` (zur Laufzeit geladen); ein Servername, den die
Regel aus keinem internen ergibt, bleibt, wie er ist.

Rein: keine I/O.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from functools import cache
from typing import Any, Final

#: Der heutige WLO-MCP (``serverInfo.name`` ``wlo-mcp``, Stand 1.6–1.8).
WLO_18: Final = "wlo-1.8"
#: ``edu-sharing-mcp`` 2.x (github.com/janschachtschabel/edu-sharing-mcp), profilfähig.
CORE: Final = "core"
LINIEN: Final = (WLO_18, CORE)

#: ``serverInfo.name`` → Linie. Unbekannt heißt: der heutige Server (es ändert sich nichts).
_AUS_SERVERINFO: Final[Mapping[str, str]] = {"edu-sharing-mcp": CORE, "wlo-mcp": WLO_18}

#: Interner Name → Name beim Server, je Linie: nur, was die Regel nicht ergibt.
#: Geprüft am Code ``b360678`` (tests/fixtures/mcp_core/tools_list.json).
ABWEICHEND: Final[Mapping[str, Mapping[str, str]]] = {
    WLO_18: {},
    CORE: {
        "get_compendium_text": "get_collection_text",
        "wlo_update_compendium": "update_collection_text",
        "get_subject_portals": "list_top_collections",
    },
}

#: ``wlo_`` vorn oder ``_wlo`` mitten im Namen (``search_wlo_all``, ``get_wlo_content_text``).
_VORSATZ: Final = re.compile(r"^wlo_|_wlo(?=_)")


def _ohne_vorsatz(name: str) -> str:
    return _VORSATZ.sub("", name, count=1)


#: Die Regel je Linie: interner Name → Name beim Server, wenn :data:`ABWEICHEND` nichts sagt.
REGEL: Final = {WLO_18: lambda name: name, CORE: _ohne_vorsatz}


def _interne_namen() -> frozenset[str]:
    # zur Laufzeit: der Katalog liegt in ``services`` (dieses Modul bleibt ohne I/O)
    from boerdi.services.mcp.katalog_namen import rueckweg_namen

    return rueckweg_namen()


@cache
def _zurueck(linie: str) -> Mapping[str, str]:
    """Name beim Server → interner Name, nur wo sie sich unterscheiden."""
    tabelle = {}
    for name in _interne_namen():
        server = fuer_server(name, linie)
        if server != name:
            tabelle[server] = name
    return tabelle


@cache
def _wort(linie: str) -> re.Pattern[str] | None:
    """Ein Servername der Linie als ganzes Wort (kein Buchstabe, keine Ziffer, kein ``_`` davor
    oder danach); ``None``, wenn die Linie nichts umbenennt."""
    tabelle = _zurueck(linie)
    if not tabelle:
        return None
    return re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(
        re.escape(n) for n in sorted(tabelle, key=len, reverse=True)) + r")(?![A-Za-z0-9_])")


def _pruefe(linie: str) -> str:
    if linie not in ABWEICHEND:
        raise ValueError(f"unbekannte Server-Linie: {linie!r}")
    return linie


def aus_serverinfo(name: str | None) -> str:
    """Die Linie zu ``serverInfo.name`` aus dem Handschlag; unbekannt → :data:`WLO_18`."""
    return _AUS_SERVERINFO.get((name or "").strip(), WLO_18)


#: Auswahlwerte, die eine Linie anders schreibt: Linie → (internes Werkzeug, Parameter) → intern →
#: Server. Gemessen am Code von ``edu-sharing-mcp`` (``collection-overview.ts``).
WERTE: Final[Mapping[str, Mapping[tuple[str, str], Mapping[str, str]]]] = {
    WLO_18: {},
    CORE: {("get_collection_overview", "include"): {"compendium": "collectionText"}},
}


#: Fehlercodes, die eine Linie anders schreibt: Linie → (Code, ``reason`` oder ``None`` für jeden)
#: → interner Code (Plan 2026-12-17, E3). Gemessen am Code von ``edu-sharing-mcp``
#: (``curation-shared.ts`` ``confirmOrExplain``, ``failure-code.ts``). ``confirm_invalid`` mit
#: ``unknown`` (Schlüssel schon benutzt) bleibt bewusst: er wird nicht neu vorgelegt.
FEHLERCODES: Final[Mapping[str, Mapping[tuple[str, str | None], str]]] = {
    WLO_18: {},
    CORE: {("confirm_invalid", "expired"): "confirm_expired",
           ("confirm_invalid", "mismatch"): "confirm_mismatch",
           ("auth_required", None): "login_required",
           # Review 17.12. (MINOR 3): Volltexte (``fulltext.ts``) — bei wlo-1.8 ist der Grund der
           # Code; ``write_approval`` zeigt für sie den Grund bzw. legt neu vor.
           **{("rejected", grund): grund for grund in (
               "would_replace_file", "link_record", "exists", "not_a_record",
               "changed_since_preview")},
           # „nichts zu ändern“ heißt bei wlo-1.8 ``no_change`` (Satz ``write.grund.noChange``)
           ("nothing_to_do", None): "no_change"},
}


def fehler_intern(fehler: Mapping[str, Any], linie: str) -> dict[str, Any]:
    """``structuredContent.error`` mit dem internen Code (eine Kopie; sonst unverändert)."""
    tabelle = FEHLERCODES[_pruefe(linie)]
    code, grund = fehler.get("code"), fehler.get("reason")
    if not isinstance(code, str):
        return dict(fehler)
    neu = tabelle.get((code, grund if isinstance(grund, str) else None)) or tabelle.get(
        (code, None))
    return {**fehler, "code": neu} if neu else dict(fehler)


def argumente_fuer_server(intern: str, argumente: Mapping[str, Any] | None,
                          linie: str) -> dict[str, Any]:
    """``argumente`` mit den Auswahlwerten der Linie (Einzelwert oder Liste); sonst unverändert."""
    _pruefe(linie)
    neu = dict(argumente or {})
    for (werkzeug, parameter), tabelle in WERTE[linie].items():
        if werkzeug != intern or parameter not in neu:
            continue
        wert = neu[parameter]
        neu[parameter] = ([tabelle.get(w, w) if isinstance(w, str) else w for w in wert]
                          if isinstance(wert, list) else tabelle.get(wert, wert)
                          if isinstance(wert, str) else wert)
    return neu


def erkennen(software: str | None, werkzeuge: Iterable[str]) -> str:
    """Die Linie aus ``serverInfo.name`` — oder, wenn der Name unbekannt ist (etwa ein
    Vorschaltrechner mit eigenem Namen), aus der Werkzeugliste: führt sie die Namen einer Linie
    statt der internen, ist es diese Linie."""
    if (software or "").strip() in _AUS_SERVERINFO:
        return aus_serverinfo(software)
    namen = set(werkzeuge)
    for linie in LINIEN:
        if any(server in namen and intern not in namen
               for server, intern in _zurueck(linie).items()):
            return linie
    return WLO_18


@cache
def _familie() -> frozenset[str]:
    """Werkzeugnamen, an denen ein Server der edu-sharing-Familie erkennbar ist — intern wie beim
    Server (nur die, die eine Linie umbenennt; ``search`` oder ``fetch`` führt jeder)."""
    return frozenset(name for linie in LINIEN for paar in _zurueck(linie).items()
                     for name in paar)


def zur_familie(software: str | None, werkzeuge: Iterable[str]) -> bool:
    """Kann der Server Hauptserver sein (Vorschlag C, Review 10.12.)? Ja, wenn er sich als eine
    bekannte Linie meldet oder Werkzeuge einer Linie führt (etwa ein Vorschaltrechner mit eigenem
    Namen). Ein beliebiger anderer MCP-Server gehört unter die weiteren Server."""
    return (software or "").strip() in _AUS_SERVERINFO or not _familie().isdisjoint(werkzeuge)


def fuer_server(intern: str, linie: str) -> str:
    """Der Name, unter dem der Server der Linie das Werkzeug führt. Die Regel gilt nur für bekannte
    interne Namen (Review 17.12., MINOR 1): ein fremder oder verschriebener geht roh hinaus —
    spiegelbildlich zu :func:`intern`."""
    abweichend = ABWEICHEND[_pruefe(linie)].get(intern)
    if abweichend:
        return abweichend
    return REGEL[linie](intern) if intern in _interne_namen() else intern


def intern(server_name: str, linie: str) -> str:
    """Der interne Name zu einem Namen des Servers (unbekannte bleiben, wie sie sind)."""
    return _zurueck(_pruefe(linie)).get(server_name, server_name)


#: Eine Adresse im Text (Schema, ``://``, bis Leerraum oder spitze Klammer) — darin bleibt ein
#: Werkzeugname stehen (Review 10.12.); sonst zeigte ein Link danach auf einen anderen Pfad.
_ADRESSE: Final = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s<>]*")


def text_intern(text: str, linie: str) -> str:
    """Werkzeugnamen des Servers in einem Text durch die internen ersetzen — außer in Adressen."""
    muster = _wort(_pruefe(linie))
    if muster is None or not text:
        return text
    zurueck = _zurueck(linie)
    teile: list[str] = []
    anfang = 0
    for adresse in _ADRESSE.finditer(text):
        teile.append(muster.sub(lambda m: zurueck[m.group(1)], text[anfang:adresse.start()]))
        teile.append(adresse.group(0))
        anfang = adresse.end()
    teile.append(muster.sub(lambda m: zurueck[m.group(1)], text[anfang:]))
    return "".join(teile)
