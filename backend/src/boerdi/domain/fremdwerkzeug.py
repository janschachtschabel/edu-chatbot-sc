"""Welche Werkzeuge fremder MCP-Server das Modell bekommt (Paket 11, E).

Der WLO-Server hat einen festen, handgepflegten Katalog (``services/mcp/tool_defs*``) und eine
Mechanik, die an seinen Werkzeugnamen hängt: Schreib-Abnahme, Karten, Vokabular, vorbereitete
Anfragen. Ein fremder Server bekommt nichts davon und wird deshalb streng gehalten:

- **Übernommen statt live gefragt:** „Server hinzufügen“ → „Verbinden“ im Studio speichert Name,
  Beschreibung, Eingabeschema und ``readOnlyHint`` im Registry-Eintrag (``tool_schemas``). Im Zug
  fragt niemand den Server; angeboten wird, was die Redaktion übernommen hat.
- **Auswahl statt Lesend-Pflicht** (Nutzer-Entscheid 2026-12-04, ersetzt „nur lesend“ aus
  Paket 11): trägt der Server-Eintrag ``werkzeugauswahl: true`` (setzt das Studio beim Verbinden),
  wird jedes übernommene Werkzeug angeboten, das nicht abgewählt ist. Alt-Einträge ohne das
  Kennzeichen behalten den alten Filter (nur ``read_only``) — das alte Studio übernahm schreibende
  Werkzeuge ohne Schalter, sie würden sonst still aktiv (Review M1). Im Einbettungsmodus
  ``read-only`` gelten nur Werkzeuge mit ``read_only`` (``domain/host_capabilities``, Review M2).
  Was bleibt: kein Zugangsblock, keine vorbereitete Schreibanfrage, Adressprüfung beim Aufruf,
  gekürzte Antworten (``services/mcp/fremdwerkzeuge``).
- **Eigener Namensraum:** das Modell sieht ``<server-id>__<werkzeug>``. Kein Katalogname enthält
  den Trenner (ein Test hält das fest), also kann ein fremdes Werkzeug kein WLO-Werkzeug
  überdecken.
- **Abwählbar** je Werkzeug über ``werkzeuge_aus`` des Servers — derselbe Schalter wie beim
  WLO-Server (die Häkchen beim Verbinden schreiben ihn).

Rein: keine I/O, die Registry reicht der Aufrufer herein.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from boerdi.domain.werkzeug_freigabe import wirksam_aus

TRENNER = "__"
#: Grenze der Anbieter für Funktionsnamen: 30 für den Server, 2 Trenner, 32 für das Werkzeug —
#: so überlebt der Trenner jede Kürzung (Review Paket 11, #4).
_SERVER_TEIL, _WERKZEUG_TEIL = 30, 32
#: Größter Eingabeschema-Text, der angeboten wird (Review #6): jedes Schema reist in jedem Zug mit.
SCHEMA_HOECHSTENS = 8000
_UNGUELTIG = re.compile(r"[^A-Za-z0-9_-]")
#: Länge eines Servernamens in der Beschreibung für das Modell und im Studio (Review m1).
NAME_HOECHSTENS = 80
#: Länge der Werkzeugbeschreibung, die das Modell bekommt (Review 2, MINOR-2).
BESCHREIBUNG_HOECHSTENS = 900
#: Gründe, aus denen die Laufzeit ein übernommenes Werkzeug verwirft (Review m2).
SCHEMA_ZU_GROSS = "schema_zu_gross"
SCHEMA_UNGUELTIG = "schema_ungueltig"
NAMENSKOLLISION = "namenskollision"
NAME_UNGUELTIG = "name_ungueltig"
ZU_VIELE_WERKZEUGE = "zu_viele_werkzeuge"


@dataclass(frozen=True)
class FremdWerkzeug:
    modellname: str
    server_id: str
    url: str
    #: Der Name beim fremden Server — so wird er gerufen.
    name: str
    #: Die Definition für das Modell (OpenAI-Funktionsform, wie ``TOOL_DEFINITIONS``).
    definition: dict[str, Any]
    #: ``annotations.readOnlyHint`` des Servers — entscheidet im Einbettungsmodus ``read-only``.
    read_only: bool = False


def _unsichtbar(z: str) -> bool:
    """Variantenwähler und Hangul-Füllzeichen: sichtbar leer, aber kein Leerraum (Review 3,
    MINOR-2) — ein Name aus ihnen sähe leer aus und wäre es nicht."""
    o = ord(z)
    return (0xFE00 <= o <= 0xFE0F or 0xE0100 <= o <= 0xE01EF
            or o in (0x115F, 0x1160, 0x3164, 0xFFA0))


def flach(text: Any, hoechstens: int = NAME_HOECHSTENS) -> str:
    """Fremdtext für eine Zeile: Steuer- und Formatzeichen weg, Leerraum zusammengezogen."""
    # Steuer- und Formatzeichen (Kategorie C*, auch Zeilenumbrüche) werden zu Leerraum;
    # Variantenwähler und Füllzeichen fallen ganz weg.
    ohne = "".join(" " if unicodedata.category(z).startswith("C") else z
                   for z in str(text or "") if not _unsichtbar(z))
    return " ".join(ohne.split())[:hoechstens].strip()


def _hat_unsichtbare(text: str) -> bool:
    """Steuer-, Format- oder unsichtbare Zeichen (Variantenwähler, Füllzeichen)?"""
    return any(unicodedata.category(z).startswith("C") or _unsichtbar(z) for z in text)


#: Länge eines Prosa-Texts im Eingabeschema (``description``, ``title``) — großzügig, die
#: Gesamtgrenze ist ``SCHEMA_HOECHSTENS``.
SCHEMA_TEXT_HOECHSTENS = 2000
#: Nur diese Werte sind Prosa für das Modell; alles andere (``required``, ``enum``, ``const``,
#: ``default``, ``pattern``, Schlüssel) ist Vertrag mit dem Server und wird nie umgeschrieben
#: (Review 4, MINOR-3).
_PROSA = frozenset({"description", "title"})
#: Höchstens so viele Werkzeuge und so viel Schema je Server (Review 4, MINOR-8) — jedes
#: Schema reist in jedem Zug mit.
WERKZEUGE_HOECHSTENS = 64
SCHEMA_SUMME_HOECHSTENS = 64_000


def _schema_bereinigt(wert: Any) -> Any:
    """Nur Prosa (``description``/``title`` mit Text) bereinigt; sonst unverändert."""
    if isinstance(wert, dict):
        return {k: (flach(v, SCHEMA_TEXT_HOECHSTENS) if k in _PROSA and isinstance(v, str)
                    else _schema_bereinigt(v))
                for k, v in wert.items()}
    if isinstance(wert, list):
        return [_schema_bereinigt(v) for v in wert]
    return wert


def _schema_gueltig(wert: Any, schluessel: str = "") -> bool:
    """Kein Schlüssel und kein Vertragswert (``enum``, ``const``, ``required`` …) mit Steuer-,
    Format- oder unsichtbaren Zeichen — die würden umgeschrieben nicht mehr passen und blieben
    unbereinigt beim Modell (Review 4, MINOR-3). Prosa zählt nicht, sie wird bereinigt."""
    if isinstance(wert, dict):
        return all(isinstance(k, str) and not _hat_unsichtbare(k) and _schema_gueltig(v, k)
                   for k, v in wert.items())
    if isinstance(wert, list):
        return all(_schema_gueltig(v, schluessel) for v in wert)
    if isinstance(wert, str):
        return schluessel in _PROSA or not _hat_unsichtbare(wert)
    return True


def name_gueltig(name: Any) -> bool:
    """Die eine Namensregel für Laufzeit und Studio (Review 4, NIT-1). Ein Werkzeugname wird nie
    umgeschrieben (so wird er gerufen): leer, nur Leerraum, Leerraum am Rand oder Steuer-, Format-
    und unsichtbare Zeichen → das Werkzeug wird nicht angeboten (Review 3, MINOR-3)."""
    text = name if isinstance(name, str) else ""
    return bool(text.strip()) and text == text.strip() and not _hat_unsichtbare(text)


def alle_angeboten(server: Mapping[str, Any]) -> bool:
    """Hat das neue Studio die Werkzeuge ausgewählt (``werkzeugauswahl``)? Sonst Altbestand."""
    return server.get("werkzeugauswahl") is True


def angebotsfaehig(server: Mapping[str, Any], eintrag: Mapping[str, Any]) -> bool:
    """Darf dieses übernommene Werkzeug angeboten werden (vor dem Schalter ``werkzeuge_aus``)?"""
    return alle_angeboten(server) or eintrag.get("read_only") is True


def modellname(server_id: str, name: str) -> str:
    """``<server-id>__<werkzeug>``, nur aus erlaubten Zeichen, höchstens 64 lang."""
    server = _UNGUELTIG.sub("_", server_id)[:_SERVER_TEIL]
    return f"{server}{TRENNER}{_UNGUELTIG.sub('_', name)[:_WERKZEUG_TEIL]}"


def ist_fremd(name: str) -> bool:
    """Gehört ``name`` einem fremden Server? (Konvention: der Trenner.)"""
    return TRENNER in (name or "")


#: Vorsatz der Beschreibung für das Modell — ein unbekanntes Werkzeug des Hauptservers bekommt einen
#: eigenen (``domain/unbekanntes_werkzeug``).
EXTERN = "Externer Dienst"


def _definition(
    name: str, eintrag: Mapping[str, Any], server_name: str, vorsatz: str = EXTERN,
) -> dict[str, Any] | None:
    schema = eintrag.get("input_schema")
    if isinstance(schema, dict) and "type" not in schema:
        schema = {"type": "object", **schema}
    if not isinstance(schema, dict) or schema.get("type") != "object":
        schema = {"type": "object", "properties": {}}
    if not _schema_gueltig(schema):
        return None
    schema = _schema_bereinigt(schema)
    if len(json.dumps(schema, ensure_ascii=False, default=str)) > SCHEMA_HOECHSTENS:
        return None
    # Review 2, MINOR-2: Fremdtext — bereinigt und gekürzt, bevor er dem Modell angeboten wird.
    beschreibung = flach(eintrag.get("description"), BESCHREIBUNG_HOECHSTENS)
    return {"type": "function", "function": {
        "name": name,
        "description": f"[{vorsatz}: {server_name}] {beschreibung}".strip()[:1024],
        "parameters": schema,
    }}


def _adresse(url: str) -> str:
    return url.strip().rstrip("/").lower()


def modellpraefix(server_id: str) -> str:
    """Der Server-Teil des Modellnamens — zwei Kennungen mit demselben teilten sich den
    Namensraum (Review 4, MINOR-7)."""
    return _UNGUELTIG.sub("_", server_id)[:_SERVER_TEIL]


def _durchsicht(
    sid: str, server_name: str, eintraege: Iterable[Any], vergeben: set[str] | None = None,
    vorsatz: str = EXTERN,
) -> Iterator[tuple[Mapping[str, Any] | None, str | None, str, dict[str, Any] | None]]:
    """Die EINE Regel für Laufzeit (:func:`angebotene`) und Studio (:func:`verwerfgruende`):
    je Eintrag ``(eintrag, grund, modellname, definition)`` — ``grund`` None heißt angeboten.

    Der Reihe nach, das erste gewinnt: Name (:func:`name_gueltig`), Schema (Vertragswerte ohne
    unsichtbare Zeichen, nicht zu groß), Namenskollision, dann die Grenzen je Server
    (:data:`WERKZEUGE_HOECHSTENS`, :data:`SCHEMA_SUMME_HOECHSTENS`). Die Abwahl
    (``werkzeuge_aus``) kommt danach — sie verschiebt keine Kollision und keine Grenze: sonst
    rückte beim Abwählen eines Werkzeugs ein bisher verworfenes still ins Angebot (und beim
    Wiedereinschalten wieder heraus), und ein Modellname gehörte je nach Schalterstand mal dem
    einen, mal dem anderen Werkzeug. So bleibt das Angebot je Server stabil (Review 5, NIT-2).

    ``vergeben`` teilen sich alle Server eines Laufs (Review 5, MINOR-1): derselbe Modellname
    von zwei Servern — gleiche Kennung oder Trenner-Kollision ``a_``+``x`` / ``a``+``_x`` —
    gewinnt beim ersten, das spätere ist ``namenskollision``.
    """
    vergeben = set() if vergeben is None else vergeben
    zahl = summe = 0
    for eintrag in eintraege:
        if not isinstance(eintrag, Mapping):
            yield None, NAME_UNGUELTIG, "", None
            continue
        roh = eintrag.get("name")
        if not name_gueltig(roh):
            yield eintrag, NAME_UNGUELTIG, "", None
            continue
        mname = modellname(sid, roh)
        schema = eintrag.get("input_schema")
        if not _schema_gueltig(schema if isinstance(schema, dict) else {}):
            yield eintrag, SCHEMA_UNGUELTIG, mname, None
            continue
        definition = _definition(mname, eintrag, server_name, vorsatz)
        if definition is None:
            yield eintrag, SCHEMA_ZU_GROSS, mname, None
            continue
        if mname in vergeben or not ist_fremd(mname):
            yield eintrag, NAMENSKOLLISION, mname, None
            continue
        groesse = len(json.dumps(definition["function"]["parameters"], ensure_ascii=False,
                                 default=str))
        if zahl >= WERKZEUGE_HOECHSTENS or summe + groesse > SCHEMA_SUMME_HOECHSTENS:
            yield eintrag, ZU_VIELE_WERKZEUGE, mname, None
            continue
        vergeben.add(mname)
        zahl += 1
        summe += groesse
        yield eintrag, None, mname, definition


#: Grund: die Kennung des Servers fällt in den Namensraum des Hauptservers (Teil B).
NAMENSRAUM_BELEGT = "namensraum_hauptserver"


def _im_namensraum_des_hauptservers(sid: str, primaer_id: str) -> bool:
    eigener, haupt = modellpraefix(sid) + TRENNER, modellpraefix(primaer_id) + TRENNER
    return eigener.startswith(haupt) or haupt.startswith(eigener)


def _auswahl(
    servers: Iterable[Mapping[str, Any]], *, primaer_id: str, primaer_url: str,
) -> Iterator[tuple[str, str, Mapping[str, Any] | None, str | None, str, dict[str, Any] | None]]:
    """Je angebotsfähigem Eintrag aller weiteren Server ``(sid, url, eintrag, grund, modellname,
    definition)`` — mit EINEM ``vergeben`` über alle Server (Review 5, MINOR-1)."""
    vergeben: set[str] = set()
    for server in servers:
        sid = str(server.get("id") or "")
        url = str(server.get("url") or "")
        if not sid or sid == primaer_id or not url or not server.get("enabled", True):
            continue
        if primaer_url and _adresse(url) == _adresse(primaer_url):
            continue
        # Review 3, NIT-2: erst bereinigen, dann auf die Kennung zurückfallen.
        server_name = flach(server.get("name")) or flach(sid)
        eintraege = [e for e in server.get("tool_schemas") or []
                     if isinstance(e, Mapping) and angebotsfaehig(server, e)]
        if _im_namensraum_des_hauptservers(sid, primaer_id):
            # Plan 2026-12-17, Teil B (Review MINOR-2): ``wlo-mcp__…`` gehört den unbekannten
            # Werkzeugen des Hauptservers — ein weiterer Server darf ihn nicht teilen, sonst
            # liefe sein Werkzeug über deren Weg (Anmeldung der Person, Hauptserver-Adresse).
            for eintrag in eintraege:
                yield sid, url, eintrag, NAMENSRAUM_BELEGT, "", None
            continue
        for eintrag, grund, mname, definition in _durchsicht(sid, server_name, eintraege,
                                                             vergeben):
            yield sid, url, eintrag, grund, mname, definition


def angebotene(servers: Iterable[Mapping[str, Any]], *, primaer_id: str,
               primaer_url: str = "", auch_aus: bool = False) -> list[FremdWerkzeug]:
    """Die Werkzeuge fremder Server, die das Modell bekommen darf.

    ``auch_aus`` nimmt die im Studio abgeschalteten (``werkzeuge_aus``) mit — nur für die
    Werkzeugübersicht, die sie zeigen muss, damit man sie wieder einschalten kann (Paket 15).

    Ein Eintrag mit der Adresse des WLO-Servers fällt heraus (Review Paket 11, #3): der Transport
    gäbe ihm den Zugangsblock der Person (``transport._client_fabrik`` vergleicht Adressen).
    Modellnamen sind über alle Server eindeutig (Review 5, MINOR-1) — ``lesende_namen`` und
    ``rufen`` treffen also genau ein Werkzeug.
    """
    servers = list(servers)
    aus_je = {str(s.get("id") or ""): set(wirksam_aus(s, primaer=False, vorgabe=frozenset()))
              for s in servers}
    aus_der_liste: list[FremdWerkzeug] = []
    for sid, url, eintrag, grund, mname, definition in _auswahl(
            servers, primaer_id=primaer_id, primaer_url=primaer_url):
        if grund is not None or eintrag is None or definition is None:
            continue
        name = str(eintrag["name"])
        if name in aus_je.get(sid, set()) and not auch_aus:
            continue
        aus_der_liste.append(FremdWerkzeug(
            modellname=mname, server_id=sid, url=url, name=name, definition=definition,
            read_only=eintrag.get("read_only") is True))
    return aus_der_liste


def verworfene(servers: Iterable[Mapping[str, Any]], *, primaer_id: str,
               primaer_url: str = "") -> dict[str, dict[str, str]]:
    """Je Server-Kennung die gespeicherten Werkzeuge, die die Laufzeit verwirft, mit Grund —
    für die Studio-Ansicht (Review 5, MINOR-3). Dieselbe Regel wie :func:`angebotene`. Ein Name,
    dessen erstes Vorkommen angeboten wird, gilt nicht als verworfen."""
    angenommen: dict[str, set[str]] = {}
    aus: dict[str, dict[str, str]] = {}
    for sid, _url, eintrag, grund, _m, _d in _auswahl(
            servers, primaer_id=primaer_id, primaer_url=primaer_url):
        name = str(eintrag.get("name")) if eintrag is not None else ""
        if grund is None:
            angenommen.setdefault(sid, set()).add(name)
        elif eintrag is not None and name not in angenommen.get(sid, set()):
            aus.setdefault(sid, {}).setdefault(name, grund)
    return aus


def verwerfgruende(tools: Iterable[Mapping[str, Any]]) -> list[str | None]:
    """Je Position: verwürfe die Laufzeit dieses gemeldete Werkzeug, und warum (Review m2)?

    Dieselbe Regel wie :func:`angebotene` (:func:`_durchsicht`) — das Studio übernimmt
    verworfene nicht und zählt sie nicht als angeboten. Je Position (Review 2, NIT-1): bei
    doppeltem Namen trifft es nur das spätere.
    """
    return [grund for _e, grund, _m, _d in _durchsicht("s", "", list(tools))]
