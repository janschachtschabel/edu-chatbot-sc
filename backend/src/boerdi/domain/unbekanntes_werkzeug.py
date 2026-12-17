"""Unbekannte Werkzeuge des Hauptservers — welche das Modell bekommt (Plan 2026-12-17, Teil B).

Der edu-sharing-MCP (Linie ``core``) zieht die Fähigkeiten des WLO-MCP nach und bekommt neue. Ein
Werkzeug, das der Katalog des Chatbots nicht kennt, soll ohne Code-Änderung nutzbar sein — sicher.
Vorlage ist der fremde Server (``domain/fremdwerkzeug``); diese Regeln kommen dazu:

- **Namensraum** ``wlo-mcp__<name beim server>`` (:data:`PRAEFIX`): kollisionsfrei zum Katalog
  (kein Katalogname trägt den Trenner) und zu jedem weiteren Server (der Hauptserver ist dort
  ausgenommen). Damit gilt jede Regel, die am Trenner hängt, auch hier: Fremdtext-Rahmen,
  Einbettungsmodus ``read-only`` nur lesende, ``curate`` keine, Trockenlauf in Probe und
  automatisierten Läufen, Datenschutz-Sperre bei persönlichen Daten.
- **Lesend** heißt ``annotations.readOnlyHint`` ausdrücklich ``true``, nicht
  ``destructiveHint: true`` und kein Schlüsselfeld im Eingabeschema (:func:`lesend`). Fehlt
  ``annotations`` oder der Hinweis, gilt das Werkzeug als schreibend. Ein Werkzeug, das sich lesend
  nennt, aber einen Bestätigungs-/Fortsetzungsschlüssel nimmt, schreibt (Review Teil B, MAJOR-1).
  Ein lesend gekennzeichnetes ohne Schlüsselfeld, das trotzdem schreibt, ist das Restrisiko eines
  lügenden Hauptservers (offene Befunde).
- **Schalter am Hauptserver:** lesende sind ab Werk an (``werkzeuge_aus`` schaltet ab), schreibende
  ab Werk aus (``werkzeuge_an`` schaltet ein) — beides mit dem Namen beim Server.
- **Budget** (:data:`WERKZEUGE_HOECHSTENS_IM_ANGEBOT`, :data:`ZEICHEN_HOECHSTENS_IM_ANGEBOT`): jede
  Definition reist in jedem Modellaufruf mit. Was darüber liegt, zeigt nur das Studio
  (:data:`UEBER_BUDGET`). Gezählt wird nach den Schaltern (wer abwählt, macht Platz), zuerst die
  lesenden, dann die schreibenden: schreibende bekommt nur, wer angemeldet ist — sie sollen den
  anderen keinen Platz nehmen, und ein lesendes ist mit und ohne Anmeldung gleich angeboten.
- **Kein ``confirmToken`` im Angebot:** den setzt nie das Modell (``domain/write_confirm``).

Rein: keine I/O; Werkzeugliste und Schalter reicht der Aufrufer herein
(``services/mcp/unbekannte_werkzeuge``).
"""

from __future__ import annotations

import json
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Any, Final

from boerdi.domain.fremdwerkzeug import TRENNER, _durchsicht, modellpraefix

#: Kennung des Hauptservers in der Registry (wie ``config_loader.mcp._PRIMARY_ID``).
PRIMAER_ID: Final = "wlo-mcp"
PRAEFIX: Final = modellpraefix(PRIMAER_ID) + TRENNER
#: Vorsatz der Beschreibung für das Modell.
VORSATZ: Final = "Werkzeug des Repository-Servers, ohne Karten"

#: B3: so viele unbekannte Werkzeuge höchstens im Angebot an das Modell …
WERKZEUGE_HOECHSTENS_IM_ANGEBOT: Final = 8
#: … und so viele Zeichen Definition (JSON) zusammen — rund 3 000 Tokens. Zum Vergleich: der
#: Katalog hat rund 45 Werkzeuge; acht weitere mittelgroße wären knapp ein Sechstel mehr.
ZEICHEN_HOECHSTENS_IM_ANGEBOT: Final = 12_000
UEBER_BUDGET: Final = "ueber_budget"

#: Werkzeuge, die der core führt, die aber Dubletten des Katalogs sind: ``search``/``fetch`` (die
#: Form der OpenAI-Connectoren) suchen wie ``search_wlo_all`` — nur ohne Karten. Angeboten lenkten
#: sie das Modell von der Suche mit Karten weg.
NICHT_ANBIETEN: Final = frozenset({"search", "fetch"})

#: Felder, die eine Änderung auslösen — nie im Angebot an das Modell.
_SCHLUESSEL: Final = ("confirmToken", "continuationToken", "batchToken")
#: … in jeder Schreibweise (2. Review, NIT-2): klein, ohne ``_``/``-``.
_SCHLUESSEL_NORMAL: Final = frozenset(f.lower() for f in _SCHLUESSEL)

#: Erste Zeile jeder eigenen Vorschau (``services/mcp/unbekannte_werkzeuge.vorschau``). Die
#: Anzeige (``write_anzeige.preview_for_display``) schneidet einen so beginnenden Text nie — er
#: trägt keinen Anschluss an den Aufrufer, und ein Wert darin darf ihn nicht vortäuschen.
EIGENE_VORSCHAU_KOPF: Final = (
    "Rückfrage des Chatbots — bisher wurde nichts gesendet und nichts geändert:")


def ist_schluesselname(name: Any) -> bool:
    """``confirmToken``/``continuationToken``/``batchToken`` in jeder Schreibweise
    (``confirm_token``, ``Batch-Token`` …)."""
    return (isinstance(name, str)
            and name.lower().replace("_", "").replace("-", "") in _SCHLUESSEL_NORMAL)

_HINWEIS_SCHREIBEND: Final = (" Schreibt erst nach Bestätigung durch die Person (Vorschau mit "
                              "Bestätigungs-Knopf); rufe es, um die Vorschau vorzulegen.")


@dataclass(frozen=True)
class Unbekannt:
    modellname: str
    #: Der Name beim Server — so wird es gerufen und im Studio geschaltet.
    name: str
    #: Definition für das Modell (OpenAI-Funktionsform); ``None``, wenn verworfen.
    definition: dict[str, Any] | None
    lesend: bool
    zerstoerend: bool
    #: Führt das Eingabeschema ``confirmToken`` (Vorschau und Schlüssel beim Server)?
    zweistufig: bool
    #: Steht der Schalter im Studio auf an?
    an: bool
    #: ``None``: angeboten (wenn ``an``); sonst der Grund, aus dem es nicht angeboten wird.
    grund: str | None


def ist_unbekannt(name: str) -> bool:
    """Gehört ``name`` dem Namensraum der unbekannten Werkzeuge des Hauptservers?"""
    return isinstance(name, str) and name.startswith(PRAEFIX)


def _mit_schluesselfeld(schema: Any, tiefe: int = 0) -> bool:
    """Führt ``schema`` irgendwo (auch verschachtelt, in jeder Schreibweise) ein Schlüsselfeld?"""
    if tiefe > 32:
        return True                      # zu tief verschachtelt: im Zweifel schreibend
    if isinstance(schema, list):
        return any(_mit_schluesselfeld(s, tiefe + 1) for s in schema)
    if not isinstance(schema, Mapping):
        return False
    eigenschaften = schema.get("properties")
    if isinstance(eigenschaften, Mapping) and any(ist_schluesselname(k) for k in eigenschaften):
        return True
    return any(_mit_schluesselfeld(v, tiefe + 1) for v in schema.values()
               if isinstance(v, Mapping | list))


def lesend(annotations: Any, schema: Any = None) -> bool:
    """Nur ein ausdrückliches ``readOnlyHint: true`` ohne ``destructiveHint: true`` — und ohne
    Schlüsselfeld im Eingabeschema ``schema`` (Review Teil B, MAJOR-1: sonst ginge ein vom Modell
    gesetzter Schlüssel unverändert hinaus und der des Servers ungeschwärzt an das Modell)."""
    return (isinstance(annotations, Mapping) and annotations.get("readOnlyHint") is True
            and annotations.get("destructiveHint") is not True
            and not _mit_schluesselfeld(schema))


def zerstoerend(annotations: Any, schema: Any = None) -> bool:
    """Ein schreibendes, das nicht ausdrücklich ``destructiveHint: false`` sagt (MCP: ohne Angabe
    gilt ``true``)."""
    if lesend(annotations, schema):
        return False
    return not (isinstance(annotations, Mapping) and annotations.get("destructiveHint") is False)


def zweistufig(schema: Any) -> bool:
    eigenschaften = schema.get("properties") if isinstance(schema, Mapping) else None
    return isinstance(eigenschaften, Mapping) and "confirmToken" in eigenschaften


#: Review Teil B (NIT): so viele Namen je Schalter-Liste, so lang höchstens ein Name.
LISTE_HOECHSTENS: Final = 256
NAME_HOECHSTENS: Final = 128


def _name_ok(name: Any) -> bool:
    return (isinstance(name, str) and 0 < len(name) <= NAME_HOECHSTENS
            and name.isprintable() and name == name.strip())


def liste(server: Mapping[str, Any], feld: str) -> frozenset[str]:
    """Eine Schalter-Liste des Servers — nur eine echte Liste zählt (eine Zeichenkette schaltete
    sonst Buchstabe für Buchstabe; ``werkzeug_freigabe._gepflegt``); nur druckbare Namen bis
    :data:`NAME_HOECHSTENS` Zeichen, höchstens :data:`LISTE_HOECHSTENS` davon."""
    wert = server.get(feld)
    if not isinstance(wert, list | tuple):
        return frozenset()
    return frozenset([n for n in wert if _name_ok(n)][:LISTE_HOECHSTENS])


def _ohne_schluessel(definition: dict[str, Any], schreibend: bool) -> dict[str, Any]:
    fn = definition["function"]
    schema = dict(fn.get("parameters") or {})
    eigenschaften = {k: v for k, v in (schema.get("properties") or {}).items()
                     if not ist_schluesselname(k)}
    schema["properties"] = eigenschaften
    if isinstance(schema.get("required"), list):
        schema["required"] = [p for p in schema["required"] if not ist_schluesselname(p)]
    beschreibung = fn.get("description") or ""
    if schreibend:
        beschreibung = (beschreibung[:1024 - len(_HINWEIS_SCHREIBEND)] + _HINWEIS_SCHREIBEND)
    return {**definition, "function": {**fn, "description": beschreibung, "parameters": schema}}


def durchsicht(
    angaben: Iterable[Mapping[str, Any]], *, bekannt: Collection[str], aus: Collection[str],
    an: Collection[str], server_name: str,
) -> list[Unbekannt]:
    """Je unbekanntem Werkzeug (Reihenfolge des Servers) Einordnung, Schalter und Grund.

    ``angaben`` wie ``faehigkeiten.angaben`` (``name``, ``intern``, ``description``,
    ``input_schema``, ``annotations``); ``bekannt`` die internen Namen des Chatbots."""
    kandidaten = [a for a in angaben
                  if isinstance(a, Mapping) and a.get("intern") not in bekannt
                  and a.get("name") not in NICHT_ANBIETEN]
    ergebnis: list[Unbekannt] = []
    for eintrag, grund, mname, definition in _durchsicht(
            PRIMAER_ID, server_name, kandidaten, vorsatz=VORSATZ):
        if eintrag is None:
            continue
        name = str(eintrag.get("name") or "")
        hinweise, schema = eintrag.get("annotations"), eintrag.get("input_schema")
        ist_lesend = lesend(hinweise, schema)
        schalter = name not in aus if ist_lesend else name in an
        if definition is not None:
            definition = _ohne_schluessel(definition, not ist_lesend)
        ergebnis.append(Unbekannt(
            modellname=mname, name=name, definition=definition, lesend=ist_lesend,
            zerstoerend=zerstoerend(hinweise, schema), zweistufig=zweistufig(schema),
            an=schalter, grund=grund))
    return _budget(ergebnis)


def _budget(werkzeuge: list[Unbekannt]) -> list[Unbekannt]:
    """B3: eingeschaltete, nicht verworfene der Reihe nach zählen — erst die lesenden, dann die
    schreibenden; was darüber liegt, bekommt :data:`UEBER_BUDGET`. Reihenfolge bleibt."""
    ueber: set[str] = set()
    zahl = zeichen = 0
    for runde in (True, False):
        for w in werkzeuge:
            if w.lesend is not runde or not w.an or w.grund is not None:
                continue
            groesse = len(json.dumps(w.definition, ensure_ascii=False, default=str))
            if (zahl >= WERKZEUGE_HOECHSTENS_IM_ANGEBOT
                    or zeichen + groesse > ZEICHEN_HOECHSTENS_IM_ANGEBOT):
                ueber.add(w.modellname)
            else:
                zahl += 1
                zeichen += groesse
    return [replace(w, grund=UEBER_BUDGET) if w.modellname in ueber else w for w in werkzeuge]
