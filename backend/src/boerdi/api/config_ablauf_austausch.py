"""Abläufe als YAML austauschen (Plan 2026-12-01, IE-2 und IE-4).

``POST /api/config/ablauf-import-vorbereiten`` — eine YAML-Datei für den Import vorbereiten, ohne
zu schreiben: lesen (nur ``safe_load``), auf Wunsch eine neue Kennung, **immer** ``aktiv: false``,
Modell und Prüfung; dazu, ob die Kennung schon vergeben ist (mit Version für „Ersetzen“).
Gespeichert wird danach über ``PUT /api/config/file`` — derselbe Weg wie der Reiter „Rohtext“, mit
denselben Prüfungen, Fassungen und Sicherungen. Ein eigener Schreibweg hier liefe auseinander.

``GET /api/config/ablauf-anleitung`` — die Anleitung für eine KI als Markdown
(``services/ablauf/anleitung``).

Export braucht keinen Endpunkt: das Studio lädt den Text von ``GET /api/config/file``.
"""

from __future__ import annotations

import asyncio
from typing import Any

import yaml
from fastapi import APIRouter, HTTPException, Security
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from boerdi.api.config_ablauf import AblaufBefund, AblaufPruefung, pruefbericht
from boerdi.api.config_guards import modell_fehler
from boerdi.api.config_kennungen import ablauf_kennung_gueltig
from boerdi.api.deps import Lang, require_studio_key
from boerdi.domain.config_models.ablauf import ORDNER, AblaufArea
from boerdi.i18n import msg
from boerdi.services import config_loader as cl
from boerdi.services import seed_io
from boerdi.services.ablauf import anleitung

router = APIRouter(prefix="/api/config", tags=["config"],
                   dependencies=[Security(require_studio_key)])

#: Größer als jeder Werks-Ablauf (der Themenbaum hat rund 60 KB) — und klein genug für einen
#: Speicher-Aufruf.
MAX_ZEICHEN = 300_000


class ImportAnfrage(BaseModel):
    inhalt: str = Field(max_length=MAX_ZEICHEN)
    #: Eine neue Kennung (etwa für „Als Kopie“); leer: die Kennung aus der Datei.
    kennung: str | None = Field(default=None, max_length=40)


class ImportVorbereitet(BaseModel):
    kennung: str
    titel: str
    #: Der Pfad für ``PUT /api/config/file``.
    pfad: str
    #: Der Text, der gespeichert würde (``aktiv: false``, ggf. mit neuer Kennung).
    inhalt: str
    #: Gibt es die Kennung schon? Dann mit ihrer Version — „Ersetzen“ schreibt bedingt.
    vorhanden: bool
    version: int | None = None
    pruefung: AblaufPruefung


@router.post("/ablauf-import-vorbereiten", response_model=ImportVorbereitet)
async def ablauf_import_vorbereiten(anfrage: ImportAnfrage, lang: Lang) -> ImportVorbereitet:
    # Review IE, Befund 1: Lesen, Modell und Prüfung laufen in einem Thread — eine große oder
    # verschachtelte Datei hielte sonst jeden Chat-Zug dieses Workers an.
    ablauf, inhalt, pruefung = await asyncio.to_thread(_vorbereiten, anfrage, lang)
    bestand = await cl.read_area(f"{ORDNER}/{ablauf.id}")
    return ImportVorbereitet(
        kennung=ablauf.id, titel=ablauf.titel.get("de") or next(iter(ablauf.titel.values()), ""),
        pfad=f"{ORDNER}/{ablauf.id}.yaml", inhalt=inhalt,
        vorhanden=bestand is not None, version=bestand[1] if bestand else None,
        pruefung=pruefung)


def _vorbereiten(anfrage: ImportAnfrage, lang: str) -> tuple[AblaufArea, str, AblaufPruefung]:
    """Lesen, Modell, Prüfung und der gespeicherte Text — alles im Thread (zweites Review IE,
    Befund 6: auch das Serialisieren)."""
    daten = _lesen(anfrage.inhalt, lang)
    if anfrage.kennung:
        daten["id"] = anfrage.kennung
    # IE-2: ein importierter Ablauf wirkt erst, wenn die Redaktion ihn getestet und eingeschaltet
    # hat — auch beim Ersetzen eines eingeschalteten.
    daten["aktiv"] = False
    if fehler := modell_fehler(f"{ORDNER}/{daten.get('id')}", daten):
        raise HTTPException(status_code=422, detail=fehler)
    ablauf = AblaufArea.model_validate(daten)
    pruefung = pruefbericht(ablauf, lang)
    # Review IE, Befund 14: eine reservierte Kennung („katalog“) schon hier nennen, nicht erst beim
    # Speichern (dort 400 von ``pruefe_kennung``).
    if not ablauf_kennung_gueltig(ablauf.id):
        pruefung.befunde.insert(0, AblaufBefund(
            schritt=None, nr=None, text=msg(lang, "ablaeufe.import_kennung", value=ablauf.id)))
    return ablauf, cl.serialize_area(daten), pruefung


def _lesen(inhalt: str, lang: str) -> dict[str, Any]:
    """Die Datei als Dokument, so wie ``PUT /api/config/file`` sie speichern würde — 400 bei
    unlesbarem YAML, bei Aliasen oder einer Wurzel, die keine Abbildung ist (der Fehlertext des
    Parsers nennt Zeile und Spalte).

    Review IE, Befund 1: ohne Aliase (``seed_io.lade_ohne_alias``) — die Datei kommt von außen
    (eine KI, eine weitergereichte Datei); Aliase teilen Objekte, und neun Ebenen mit je neun
    Verweisen sind neun hoch neun Einträge für Prüfung und Speichern."""
    try:
        daten = seed_io.lade_ohne_alias(inhalt)
    except seed_io.YamlAlias as e:
        raise HTTPException(400, msg(lang, "ablaeufe.import_alias")) from e
    except yaml.YAMLError as e:
        raise HTTPException(400, msg(lang, "file.unreadable", error=e)) from e
    except RecursionError as e:
        # zweites Review IE, Befund 5: tausendfach verschachtelt — eine Meldung statt 500
        raise HTTPException(400, msg(lang, "ablaeufe.import_tief")) from e
    if not isinstance(daten, dict):
        raise HTTPException(400, msg(lang, "ablaeufe.import_kein_ablauf"))
    try:
        return seed_io.normalize_json_keys(daten)
    except RecursionError as e:
        raise HTTPException(400, msg(lang, "ablaeufe.import_tief")) from e


@router.get("/ablauf-anleitung", response_class=PlainTextResponse)
async def ablauf_anleitung() -> PlainTextResponse:
    return PlainTextResponse(anleitung.text(), media_type="text/markdown; charset=utf-8")
