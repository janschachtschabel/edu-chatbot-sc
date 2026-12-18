"""Was der bereitgestellte MCP-Server kann (Plan 2026-11-14, N3).

Chatbot und MCP-Server werden getrennt bereitgestellt. Einen neuen Parameter des Servers — zuerst
``collection``, eine Sammlung über ihren Titel — darf der Chatbot dem Modell erst anbieten, wenn der
Server ihn kennt: Der ältere Stand lehnt den Aufruf ab oder verwirft Unbekanntes, und das Modell
verlöre einen Zug. Ein Schalter im Deploy wäre eine Handlung mehr, die vergessen wird; der Server
sagt es selbst (``tools/list``).

Ein Takt (:func:`starte`) fragt beim Start und danach alle fünf Minuten — je Prozess, ohne
gemeinsamen Speicher: Die Antwort ist klein genug und für alle Prozesse gleich. Gefragt wird die
eine Adresse des Hauptservers (Studio, sonst ``MCP_SERVER_URL``); eine je Einbettung gibt es nicht.

**Unbekannt heißt „kann es nicht“.** Bis zur ersten Antwort bleibt alles beim Alten. Scheitert eine
spätere Abfrage, gilt der letzte Stand noch für :data:`FEHLVERSUCHE_BIS_UNBEKANNT` Abfragen — ein
kurzer Ausfall nimmt dem Modell nichts weg —, danach wieder „unbekannt“: Antwortet der Server nach
einem Rückbau dauerhaft nicht auf ``tools/list``, böte der Chatbot sonst ohne Ende an, was es
dort nicht mehr gibt (Review N3, Befund 6).
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any, Final

from boerdi.domain import mcp_vertrag
from boerdi.domain.fremdwerkzeug import BESCHREIBUNG_HOECHSTENS, flach
from boerdi.obs.drossel import gedrosselt
from boerdi.services.config_loader.mcp import hauptserver_adresse, hauptserver_vertrag

logger = logging.getLogger(__name__)

TAKT_S: Final = 300.0
#: Nach einer gescheiterten Abfrage früher wieder: Der Start trifft oft einen noch kalten Server.
TAKT_NACH_FEHLER_S: Final = 30.0
FEHLVERSUCHE_BIS_UNBEKANNT: Final = 3
#: Eine Warnung je Viertelstunde und Prozess, nicht je Fehlversuch (Hausregel seit Paket 19, N-15).
_WARN_ABSTAND_S: Final = 900.0

#: Werkzeug → Parameter → seine Aufzählungswerte (leer ohne ``enum``); leer, solange der Server
#: nicht geantwortet hat.
_parameter: dict[str, dict[str, frozenset[str]]] = {}
#: Plan 2026-12-17, Teil B (B1): je Werkzeug in der Reihenfolge des Servers Name beim Server,
#: interner Name, Beschreibung (gekürzt), Eingabeschema und ``annotations`` — für Werkzeuge, die
#: der Katalog nicht kennt (``services/mcp/unbekannte_werkzeuge``).
_angaben: list[dict[str, Any]] = []
_fehlversuche = 0
#: Paket K, Review A2: wann der Server ein Werkzeug zuletzt nannte (Uhr :data:`_jetzt`) — bleibt,
#: wenn eine spätere Liste es nicht mehr nennt (Neustart des MCP: „vor Kurzem noch da“).
_gesehen: dict[str, float] = {}
_jetzt = time.monotonic


#: Plan 2026-12-09: die am Handschlag erkannte Server-Linie (``None``: noch keine Auskunft).
_erkannt: str | None = None
#: Werkzeugverwaltung (Plan 2026-12-09): ``serverInfo.name`` und Zeitpunkt (UTC, ISO) der
#: zuletzt übernommenen Liste — nur für die Anzeige im Studio.
_software: str = ""
_abgerufen_um: str | None = None
#: S11: Adresse und Linie, mit denen der Stand geholt und übersetzt wurde — wechselt eins davon
#: (Studio, auch in einem anderen Prozess), gilt der Stand nicht mehr.
_quelle: tuple[str, str] | None = None


def hauptserver_jetzt() -> tuple[str, str]:
    """Adresse und eingestellte Linie des Hauptservers, wie sie gerade gelten."""
    return hauptserver_adresse(), hauptserver_vertrag()


def _pruefe_quelle() -> None:
    if _quelle is not None and _quelle != hauptserver_jetzt():
        logger.info("MCP-Fähigkeiten: Hauptserver gewechselt, Stand verworfen")
        vergessen()
        _gleich_neu_holen()


#: Review 10.12. (4): der laufende Sofort-Abruf nach einem Wechsel (höchstens einer)
_sofort: asyncio.Task[bool] | None = None
#: Review 10.12. (Befund 4): für welchen Hauptserver :data:`_sofort` läuft — ein Abruf beim alten
#: zählt nach einem Wechsel nicht als „läuft schon“.
_sofort_quelle: tuple[str, str] | None = None
#: Durchtest 10.12.: so lange wartet ein Aufruf höchstens auf den Handschlag; danach gilt wlo-1.8.
_LINIE_WARTEN_S: Final = 8.0
#: … und so lange nach einem vergeblichen Handschlag fragt nicht jeder Aufruf erneut.
_LINIE_ERNEUT_S: Final = 30.0
#: Wann und für welchen Hauptserver zuletzt vergeblich gefragt wurde — ein neuer Server wartet
#: nicht auf die Sperre des alten (Review 10.12., Befund 4).
_linie_versuch: tuple[float, tuple[str, str]] | None = None


def _gleich_neu_holen() -> None:
    """Nach einem Wechsel in einem anderen Prozess (oder über einen rohen Schreibweg) nicht bis
    zum nächsten Takt mit der alten Linie rufen — einmal im Hintergrund nachfragen."""
    try:
        schleife = asyncio.get_running_loop()
    except RuntimeError:
        return  # ohne Ereignisschleife (Skript, Test) holt der Takt
    if not _sofort_laeuft():
        _sofort_starten(schleife, "mcp-faehigkeiten-wechsel")


def _sofort_laeuft() -> bool:
    return (_sofort is not None and not _sofort.done()
            and _sofort_quelle == hauptserver_jetzt())


def _sofort_starten(schleife: asyncio.AbstractEventLoop, name: str) -> None:
    global _sofort, _sofort_quelle
    _sofort_quelle = hauptserver_jetzt()
    _sofort = schleife.create_task(nachfragen(), name=name)


def linie() -> str:
    """Die Server-Linie des Hauptservers: ``MCP_CONTRACT``, sonst die erkannte, sonst ``wlo-1.8``.
    Die Werkzeugnamen hier sind immer die internen (``domain/mcp_vertrag``)."""
    gesetzt = hauptserver_vertrag()
    if gesetzt != "auto":
        return gesetzt
    _pruefe_quelle()
    return _erkannt or mcp_vertrag.WLO_18


async def linie_bestimmt() -> str:
    """Wie :func:`linie`, aber vor dem ersten Handschlag wird erst gefragt (Durchtest 10.12.).

    Ohne das gingen Aufrufe vor dem ersten Takt — beim Start das Vokabular, nach einem Wechsel
    der erste Zug — mit den Namen von wlo-1.8 an einen core-Server und scheiterten. Alle
    gleichzeitigen Aufrufe teilen einen Abruf; antwortet der Server nicht, fragt erst nach
    :data:`_LINIE_ERNEUT_S` wieder einer, sonst verdoppelte ein Ausfall jeden Aufruf.
    """
    global _linie_versuch
    if hauptserver_vertrag() != "auto":
        return linie()
    _pruefe_quelle()
    laeuft = _sofort_laeuft()
    if _erkannt is None and (laeuft or _linie_versuch is None
                             or _linie_versuch[1] != hauptserver_jetzt()
                             or _jetzt() - _linie_versuch[0] >= _LINIE_ERNEUT_S):
        if not laeuft:
            _linie_versuch = (_jetzt(), hauptserver_jetzt())
            _sofort_starten(asyncio.get_running_loop(), "mcp-faehigkeiten-linie")
        assert _sofort is not None
        try:
            await asyncio.wait_for(asyncio.shield(_sofort), _LINIE_WARTEN_S)
        except TimeoutError:
            logger.info("MCP-Fähigkeiten: Handschlag dauert — Aufruf mit Linie %s", linie())
    return linie()


def erkannte_linie() -> str | None:
    """Die am Handschlag erkannte Linie, auch wenn die Art fest eingestellt ist (``None``: noch
    keine Auskunft) — für die Warnung im Studio bei einem Widerspruch."""
    _pruefe_quelle()
    return _erkannt


def kennt(werkzeug: str, parameter: str) -> bool:
    """Führt der Server ``parameter`` an ``werkzeug``? ``False``, solange das offen ist."""
    _pruefe_quelle()
    return parameter in _parameter.get(werkzeug, {})


def bekannt() -> bool:
    """Liegt eine Werkzeugliste des Servers vor? Ohne sie gilt der Katalog (Plan 2026-12-09)."""
    _pruefe_quelle()
    return bool(_parameter)


def kennt_werkzeug(werkzeug: str) -> bool:
    """Führt der Server ``werkzeug`` überhaupt? ``False``, solange das offen ist (Rückmeldung
    16.11., Review m6: die Ablage nach WLO ist ab Werk an — angeboten nur, wenn der Server die
    Stapel-Ablage kennt; sonst scheiterte sie erst nach der Vorschau)."""
    _pruefe_quelle()
    return werkzeug in _parameter


def alter(werkzeug: str) -> float | None:
    """Sekunden, seit der Server ``werkzeug`` zuletzt nannte — ``None``, wenn noch nie."""
    _pruefe_quelle()
    zuletzt = _gesehen.get(werkzeug)
    return None if zuletzt is None else _jetzt() - zuletzt


def kennt_wert(werkzeug: str, parameter: str, wert: str) -> bool:
    """Nennt der Server ``wert`` in der Aufzählung (``enum``) von ``parameter``? N2 (2026-11-14):
    ein neuer Wert an einem alten Parameter, etwa ``contentType`` an ``vocabulary``."""
    _pruefe_quelle()
    return wert in _parameter.get(werkzeug, {}).get(parameter, frozenset())


def uebernehmen(werkzeuge: Iterable[Mapping[str, Any]], *, software: str | None = None,
                quelle: tuple[str, str] | None = None) -> bool:
    """Die Werkzeugliste des Servers übernehmen (Form von ``discover_server_tools``).

    Eine leere Liste ist keine Auskunft: Der Server führt immer Werkzeuge, und „kann nichts
    mehr“ nach einer kaputten Antwort nähme dem Modell alles Neue weg. Dann bleibt der Stand.

    ``software`` ist ``serverInfo.name`` aus dem Handschlag (Plan 2026-12-09): daran hängt die
    Server-Linie, und die Namen des Servers werden in die internen übersetzt.

    ``quelle`` ist :func:`hauptserver_jetzt` beim Start des Abrufs: hat der Hauptserver seither
    gewechselt, gehört die Liste zum alten — sie wird nicht übernommen.
    """
    global _parameter, _angaben, _fehlversuche, _erkannt, _software, _abgerufen_um, _quelle
    _pruefe_quelle()
    if quelle is not None and quelle != hauptserver_jetzt():
        logger.info("MCP-Fähigkeiten: Liste vom vorigen Hauptserver verworfen")
        return False
    werkzeuge = [w for w in werkzeuge if isinstance(w, Mapping)]
    # Review: die Linie erst mit brauchbarer Liste übernehmen (unten), aber mit ihr übersetzen.
    kandidat = (mcp_vertrag.erkennen(software, (str(w.get("name") or "") for w in werkzeuge))
                if software is not None else None)
    gesetzt = hauptserver_vertrag()
    zur_linie = gesetzt if gesetzt != "auto" else (kandidat or _erkannt or mcp_vertrag.WLO_18)
    neu: dict[str, dict[str, frozenset[str]]] = {}
    angaben: list[dict[str, Any]] = []
    for w in werkzeuge:
        if not isinstance(w, Mapping):
            continue
        name = w.get("name")
        schema = w.get("input_schema")
        eigenschaften = schema.get("properties") if isinstance(schema, Mapping) else None
        if isinstance(name, str) and name:
            neu[mcp_vertrag.intern(name, zur_linie)] = {
                str(p): _aufzaehlung(s) for p, s in eigenschaften.items()} if isinstance(
                eigenschaften, Mapping) else {}
            angaben.append(_angabe(w, name, mcp_vertrag.intern(name, zur_linie)))
    if not neu:
        return False
    if kandidat is not None and kandidat != _erkannt:
        logger.info("MCP-Server-Linie: %s (serverInfo.name %r)", kandidat, software)
        _erkannt = kandidat
    if kandidat is not None and gesetzt not in ("auto", kandidat):
        # Auswertung 10.12.: eine falsch festgelegte Art übersetzt jeden Namen falsch — das Modell
        # bekommt kein Werkzeug, und nichts fiele auf
        gedrosselt(logger, logging.WARNING, "mcp-linie-widerspruch", _WARN_ABSTAND_S,
                   "MCP-Hauptserver: Art fest auf %s, der Server meldet sich als %s (%r)",
                   gesetzt, kandidat, software)
    _parameter = neu
    _angaben = angaben
    _fehlversuche = 0
    if software is not None:
        _software = software
    _abgerufen_um = datetime.now(UTC).isoformat(timespec="seconds")
    _quelle = quelle or hauptserver_jetzt()
    jetzt = _jetzt()
    _gesehen.update(dict.fromkeys(neu, jetzt))
    return True


_HINWEISE: Final = ("readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")


def _angabe(w: Mapping[str, Any], name: str, intern: str) -> dict[str, Any]:
    """B1: was ein unbekanntes Werkzeug zum Anbieten braucht — Beschreibung gekürzt wie bei einem
    fremden Server, ``annotations`` nur als Wahrheitswerte (fehlt etwas, gilt es als schreibend)."""
    roh = w.get("annotations")
    hinweise = {k: roh[k] for k in _HINWEISE
                if isinstance(roh, Mapping) and isinstance(roh.get(k), bool)}
    schema = w.get("input_schema")
    return {"name": name, "intern": intern,
            "description": flach(w.get("description"), BESCHREIBUNG_HOECHSTENS),
            "input_schema": dict(schema) if isinstance(schema, Mapping) else {},
            "annotations": hinweise}


def angaben() -> list[dict[str, Any]]:
    """B1: die Angaben je Werkzeug (Reihenfolge des Servers) — leer, solange keine Liste gilt."""
    _pruefe_quelle()
    return list(_angaben) if _parameter else []


def _aufzaehlung(schema: Any) -> frozenset[str]:
    werte = schema.get("enum") if isinstance(schema, Mapping) else None
    if not isinstance(werte, list):
        return frozenset()
    return frozenset(w for w in werte if isinstance(w, str))


def vergessen() -> None:
    """Den Stand leeren (Tests)."""
    global _parameter, _fehlversuche, _erkannt, _software, _abgerufen_um, _quelle, _linie_versuch
    global _angaben
    _parameter = {}
    _angaben = []
    _fehlversuche = 0
    _erkannt = None
    _linie_versuch = None
    _gesehen.clear()
    _software, _abgerufen_um, _quelle = "", None, None


def stand() -> dict[str, frozenset[str]]:
    """Werkzeugverwaltung: je Werkzeug (interner Name) die Parameter, die der Server nennt."""
    _pruefe_quelle()
    return {name: frozenset(parameter) for name, parameter in _parameter.items()}


def software() -> str:
    """``serverInfo.name`` der zuletzt übernommenen Liste (leer: unbekannt)."""
    _pruefe_quelle()
    return _software


def abgerufen_um() -> str | None:
    """Wann die gültige Liste übernommen wurde (UTC, ISO) — ``None``: keine."""
    _pruefe_quelle()
    return _abgerufen_um if _parameter else None


def _gescheitert(grund: str) -> None:
    """Eine Abfrage ohne brauchbare Antwort: zählen, gedrosselt warnen, nach der dritten in Folge
    den Stand verwerfen."""
    global _parameter, _fehlversuche, _software
    _fehlversuche += 1
    gedrosselt(logger, logging.WARNING, "mcp-faehigkeiten", _WARN_ABSTAND_S,
               "MCP-Fähigkeiten: Abfrage gescheitert (%s)", grund)
    if _fehlversuche >= FEHLVERSUCHE_BIS_UNBEKANNT and _parameter:
        _parameter = {}
        _software = ""
        logger.warning("MCP-Fähigkeiten: %d Abfragen in Folge gescheitert, Stand verworfen",
                       _fehlversuche)


async def _abfragen() -> bool:
    """Handschlag und Werkzeugliste des Hauptservers in einem Abruf übernehmen."""
    from boerdi.services.mcp import transport

    quelle = hauptserver_jetzt()
    entdeckt = await transport.discover_server("")
    return uebernehmen(entdeckt.get("tools") or [],
                       software=(entdeckt.get("server") or {}).get("software") or "",
                       quelle=quelle)


async def erkunden() -> bool:
    """Den Server einmal fragen. ``False``, wenn er nicht (brauchbar) geantwortet hat."""
    quelle = hauptserver_jetzt()
    try:
        gelungen = await _abfragen()
    except Exception as err:  # noqa: BLE001 — der nächste Takt fragt wieder
        _gescheitert(type(err).__name__)
        return False
    if not gelungen and quelle != hauptserver_jetzt():
        # Review 10.12. (NIT 8): die Liste gehörte zum vorigen Server — kein Fehlversuch; der
        # Wechsel hat den neuen Abruf schon angestoßen (``_pruefe_quelle``)
        return False
    if not gelungen:
        _gescheitert("keine Werkzeuge genannt")
        return False
    logger.debug("MCP-Fähigkeiten: %d Werkzeuge", len(_parameter))
    return True


async def nachfragen() -> bool:
    """Paket K, zweites Review (Z7): außer der Reihe fragen (etwa nach „unbekanntes Werkzeug“).
    Ein Fehlschlag zählt hier **nicht** zu :data:`FEHLVERSUCHE_BIS_UNBEKANNT` — sonst verwürfen
    ein paar Nachfragen während eines Neustarts des MCP alle Fähigkeiten; das bleibt dem Takt."""
    try:
        return await _abfragen()
    except Exception as err:  # noqa: BLE001 — der Takt fragt ohnehin wieder
        logger.info("MCP-Fähigkeiten: Nachfrage gescheitert (%s)", type(err).__name__)
        return False


async def _schleife() -> None:
    while True:
        gelungen = False
        try:
            gelungen = await erkunden()
        except Exception:  # noqa: BLE001 — der Takt darf nicht still enden
            gedrosselt(logger, logging.WARNING, "mcp-faehigkeiten-takt", _WARN_ABSTAND_S,
                       "MCP-Fähigkeiten: Takt gescheitert", exc_info=True)
        await asyncio.sleep(TAKT_S if gelungen else TAKT_NACH_FEHLER_S)


def starte() -> asyncio.Task[None]:
    """Den Takt im Hintergrund starten (erste Abfrage sofort); der Aufrufer bricht die Aufgabe
    beim Herunterfahren ab."""
    return asyncio.create_task(_schleife(), name="mcp-faehigkeiten-takt")
