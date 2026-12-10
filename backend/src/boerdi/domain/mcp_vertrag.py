"""Server-Linien des Hauptservers und ihre Werkzeugnamen (Plan 2026-12-09, generische Anbindung).

Der Chatbot spricht intern die Namen des WLO-MCP 1.8 (``search_wlo_all``, ``wlo_create_content``
…) — an rund 65 Stellen im Code und in den Seeds. Statt sie alle umzuschreiben, bleiben sie die
**internen Schlüssel**; übersetzt wird nur an der Grenze zum Hauptserver:

- hinaus in ``transport.call_tool`` (:func:`fuer_server`),
- herein in ``faehigkeiten.uebernehmen`` (:func:`intern`), damit jede bestehende Wache
  (``kennt_werkzeug``) auch beim anderen Server richtig antwortet,
- im Antworttext (:func:`text_intern`), damit der Server dem Modell keine Namen nennt, die es so
  nicht angeboten bekommt.

Eine Linie, die hier fehlt, braucht nur einen Eintrag in :data:`UMBENANNT` — fehlende Werkzeuge
erkennt die Laufzeit an der Werkzeugliste des Servers (``faehigkeiten``). :data:`FEHLT` ist die
geprüfte Liste dazu (Testwächter und Anzeige), keine Sperre.

Rein: keine I/O.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any, Final

#: Der heutige WLO-MCP (``serverInfo.name`` ``wlo-mcp``, Stand 1.6–1.8).
WLO_18: Final = "wlo-1.8"
#: ``edu-sharing-mcp`` 2.x (github.com/janschachtschabel/edu-sharing-mcp), profilfähig.
CORE: Final = "core"
LINIEN: Final = (WLO_18, CORE)

#: ``serverInfo.name`` → Linie. Unbekannt heißt: der heutige Server (es ändert sich nichts).
_AUS_SERVERINFO: Final[Mapping[str, str]] = {"edu-sharing-mcp": CORE, "wlo-mcp": WLO_18}

_SCHREIBEN_OHNE_VORSATZ: Final = (
    "add_to_collection", "remove_from_collection", "create_collection", "rename_collection",
    "delete_collection", "create_content", "update_content", "delete_content", "submit_content",
    "suggest_metadata", "list_suggestions", "decide_suggestion", "set_topic_page",
    "auth_status", "health_check",
)

#: Interner Name → Name beim Server, je Linie. Nicht genannt heißt: gleicher Name.
#: Geprüft am Code ``4458722`` (tests/fixtures/mcp_core/tools_list.json).
UMBENANNT: Final[Mapping[str, Mapping[str, str]]] = {
    WLO_18: {},
    CORE: {
        "search_wlo_all": "search_all",
        "search_wlo_content": "search_content",
        "search_wlo_collections": "search_collections",
        "search_wlo_topic_pages": "search_topic_pages",
        "search_wlo_within_collection": "search_within_collection",
        "count_wlo_content_matches": "count_content_matches",
        "lookup_wlo_vocabulary": "lookup_vocabulary",
        "lookup_wlo_publishers": "lookup_publishers",
        "get_compendium_text": "get_collection_text",
        "wlo_update_compendium": "update_collection_text",
        "get_wlo_content_text": "get_content_text",
        "get_subject_portals": "list_top_collections",
        **{f"wlo_{name}": name for name in _SCHREIBEN_OHNE_VORSATZ},
    },
}

#: Katalogwerkzeuge, die die Linie (noch) nicht führt — Stand ``4458722``. Nur Doku und Wächter:
#: was angeboten wird, entscheidet die Werkzeugliste des Servers.
FEHLT: Final[Mapping[str, frozenset[str]]] = {
    WLO_18: frozenset(),
    CORE: frozenset({
        "get_url_text",
        "wlo_create_collection_tree", "wlo_move_collection", "wlo_order_collection",
        "wlo_list_collection_proposals", "wlo_decide_collection_proposal",
        "wlo_attach_fulltext", "wlo_attach_fulltexts", "wlo_delete_own_content",
        "wlo_add_to_collections", "wlo_remove_from_collections", "wlo_delete_collections",
        "wlo_update_contents", "wlo_submit_contents",
    }),
}

_ZURUECK: Final[Mapping[str, Mapping[str, str]]] = {
    linie: {server: intern for intern, server in tabelle.items()}
    for linie, tabelle in UMBENANNT.items()
}
#: Ein Werkzeugname als ganzes Wort (kein Buchstabe, keine Ziffer, kein ``_`` davor oder danach).
_WORT: Final[Mapping[str, re.Pattern[str] | None]] = {
    linie: (re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(
        re.escape(n) for n in sorted(tabelle, key=len, reverse=True)) + r")(?![A-Za-z0-9_])")
        if tabelle else None)
    for linie, tabelle in _ZURUECK.items()
}


def _pruefe(linie: str) -> str:
    if linie not in UMBENANNT:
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
    for linie, tabelle in UMBENANNT.items():
        if any(server in namen and intern not in namen for intern, server in tabelle.items()):
            return linie
    return WLO_18


#: Werkzeugnamen, an denen ein Server der edu-sharing-Familie erkennbar ist — intern wie beim
#: Server.
_FAMILIE: Final[frozenset[str]] = frozenset(
    name for tabelle in UMBENANNT.values() for paar in tabelle.items() for name in paar)


def zur_familie(software: str | None, werkzeuge: Iterable[str]) -> bool:
    """Kann der Server Hauptserver sein (Vorschlag C, Review 10.12.)? Ja, wenn er sich als eine
    bekannte Linie meldet oder Werkzeuge einer Linie führt (etwa ein Vorschaltrechner mit eigenem
    Namen). Ein beliebiger anderer MCP-Server gehört unter die weiteren Server."""
    return (software or "").strip() in _AUS_SERVERINFO or not _FAMILIE.isdisjoint(werkzeuge)


def fuer_server(intern: str, linie: str) -> str:
    """Der Name, unter dem der Server der Linie das Werkzeug führt."""
    return UMBENANNT[_pruefe(linie)].get(intern, intern)


def intern(server_name: str, linie: str) -> str:
    """Der interne Name zu einem Namen des Servers (unbekannte bleiben, wie sie sind)."""
    return _ZURUECK[_pruefe(linie)].get(server_name, server_name)


#: Eine Adresse im Text (Schema, ``://``, bis Leerraum oder spitze Klammer) — darin bleibt ein
#: Werkzeugname stehen (Review 10.12.); sonst zeigte ein Link danach auf einen anderen Pfad.
_ADRESSE: Final = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s<>]*")


def text_intern(text: str, linie: str) -> str:
    """Werkzeugnamen des Servers in einem Text durch die internen ersetzen — außer in Adressen."""
    muster = _WORT[_pruefe(linie)]
    if muster is None or not text:
        return text
    zurueck = _ZURUECK[linie]
    teile: list[str] = []
    anfang = 0
    for adresse in _ADRESSE.finditer(text):
        teile.append(muster.sub(lambda m: zurueck[m.group(1)], text[anfang:adresse.start()]))
        teile.append(adresse.group(0))
        anfang = adresse.end()
    teile.append(muster.sub(lambda m: zurueck[m.group(1)], text[anfang:]))
    return "".join(teile)
