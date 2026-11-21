"""Plan 2026-11-20, Paket H (sicherheitsrelevant): „Gliederungsdatei in WLO behalten?“ — welche
Knoten ein Ablauf über ``wlo_delete_own_content`` löschen lassen darf.

Der MCP-Server löscht nur eigene, unbenutzte, nicht öffentliche Datensätze im persönlichen Bereich.
Welcher davon eine Gliederungsdatei DIESES Uploads war, weiß er nicht — das weist der Chatbot nach
(:func:`loeschbar`), fail closed:

- der Server führt das Werkzeug (``eigene_loeschung.gefuehrt``), und die Person ist in diesem Zug
  **persönlich angemeldet**;
- **dieser Lauf**: der Teil ``ablage`` stammt aus dem Upload-Block, den der Lauf mit einer fertigen
  Ablage in WLO beantwortet hat (:data:`BLOCK` im Lauf, gesetzt von ``treiber.weiter`` über
  :func:`merken`). Anders als ``upload_zustimmung.BLOCK`` wird die Marke vom Start des
  Metadaten-Flows nicht verbraucht — gefragt wird erst am Ende des Ablaufs. Ein Direktstart, ein
  neu gestarteter Lauf oder ein Lauf ohne WLO-Upload hat keine;
- **derselbe Aufrufer**: die Marke ``aufrufer`` im Teil ist die dieses Zugs;
- **nur reine Gliederungsdateien**: Rolle genau ``struktur``, vom Server bestätigt
  (``rolle_bestaetigt``) — nie ``beides`` (auch Inhalt) und nie ``inhalt``;
- **nur frische Knoten**: ``stand: stored`` und ``neu: true``, nicht in ``frueher``, und die
  Kennung steht in keinem anderen Eintrag der Ablage;
- höchstens :data:`eigene_loeschung.HOECHSTENS` Knoten (Entscheid: mehr bietet der Ablauf nicht
  an — geteilt wird nicht, jede Freigabe soll das Ganze zeigen).

Gelöscht wird nie von hier aus: der Schritt legt nur vor (Vorschau des MCP in der Freigabe-Box,
Paket S), eingelöst wird nach dem Knopf unter der Vorschau im Vorlauf. An beiden Stellen — und bei
„Plan fortsetzen“ — öffnet nur die geprüfte Bindung die Erlaubnis des MCP-Clients
(:func:`beim_vorlegen`, :func:`mit_erlaubnis`); ohne sie sendet der Client nichts
(``services/mcp/eigene_loeschung``). Die Gründe stehen im Log, ohne Kennungen.

H-Review (Plan 2026-11-20, „H-Review behoben“):

- **Gefragt wird nur, wenn der Löschschritt auch vorlegen könnte** (``vorlegbar``: Schreibrecht,
  im Studio nicht ausgeschaltet, die Einbettung erlaubt es) — sonst führte „Aus WLO löschen“ still
  zum Ende, und die Person hielte die Datei für gelöscht. Kann der Schritt doch nicht vorlegen
  (etwa abgemeldet zwischen Frage und Klick), sagt der Lauf es (:func:`nicht_vorbereitet`).
- **Steht die Bindung beim Einlösen nicht mehr**, wird gar nicht erst gerufen
  (:func:`mit_erlaubnis`): ein eigener Satz statt „WLO hat abgelehnt“ — WLO hat den Aufruf nie
  gesehen —, und der Lauf wartet weiter.
- **„bleibt in WLO“ steht nur da, wenn der Server es gesagt hat** (:func:`bericht`).
- Nach dem Löschen gelten die Knoten in der Ablage nicht mehr als abgelegt (:func:`geloeschte`,
  ``vorgang_teil.ohne_geloeschte``).
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Final

from boerdi.api.schemas import ChatResponse, DebugInfo
from boerdi.domain import abnahme_chip
from boerdi.i18n import bot_text, resolve_locale
from boerdi.services import zustimmung_pruefen
from boerdi.services.ablage import vorgang_teil
from boerdi.services.ablauf import platzhalter, upload_zustimmung
from boerdi.services.mcp import eigene_loeschung
from boerdi.services.mcp.auth import has_personal_auth
from boerdi.ui_module.rollen import STRUKTUR

logger = logging.getLogger(__name__)

WERKZEUG: Final = eigene_loeschung.WERKZEUG
#: Der Upload-Block, den dieser Lauf mit einer fertigen Ablage in WLO beantwortet hat (Schlüssel im
#: Lauf) — bleibt bis zum Ende des Laufs.
BLOCK: Final = "wlo_upload_block"
#: Der Teil, den der Dienst ``gliederung_in_wlo`` schreibt: ``{dateien: [{node_id, name}], …}``.
TYP: Final = "wlo.gliederung@1"
BERICHT_TYP: Final = "wlo.gliederung-bericht@1"
_NAME_ZEICHEN: Final = 120
#: Die Gründe des Servers mit eigenem Satz (``action.ablauf.gliederung.grund.<code>``).
_GRUENDE: Final = frozenset({"not_found", "not_own", "not_in_home", "in_use", "is_public",
                             "is_reference", "not_checked", "is_a_collection", "is_a_folder",
                             "not_a_record"})
#: Status ohne Löschen, die nicht „bleibt, weil …“ heißen.
_STATUS: Final = {"unverified": "unbestaetigt", "failed": "gescheitert", "pending": "offen"}
#: H-Review: was nach einem abgebrochenen Plan feststeht — gelöscht, oder vom Server behalten.
_ENDGUELTIG: Final = frozenset({"deleted", "kept"})
#: H-Review: die Einträge des ersten Abschnitts eines Plans, der danach offen blieb (Schlüssel im
#: Lauf, ``freigabe_zug.nach_einloesen``) — scheitert die Fortsetzung, sagt der Bericht je Datei,
#: was feststeht (:func:`nach_abbruch`).
PLAN_STAND: Final = "plan_stand"
#: H-Review, Befund 2: Gründe einer fehlenden Bindung mit eigenem Satz
#: (``action.ablauf.gliederung.bindung.<grund>``) — jeder andere heißt ``sonst``.
_BINDUNG_GRUENDE: Final = frozenset({"ohne_werkzeug", "ohne_anmeldung"})
_OFFEN: Final = "_pending_write"


def merken(lauf: dict[str, Any], antwort: Any, block_id: Any) -> None:
    """``treiber.weiter`` am Upload-Schritt: eine fertige Ablage in WLO (``upload_zustimmung.
    bindet``) merkt ihren Block am Lauf. Eine andere Antwort ändert nichts — was ein früherer
    Upload dieses Laufs in WLO abgelegt hat, liegt dort weiter."""
    if upload_zustimmung.bindet(antwort) and isinstance(block_id, str) and block_id:
        lauf[BLOCK] = block_id


def _grund(ablage: Any, lauf: Any, vorlegbar: bool = True) -> str | None:
    """Warum hier nichts löschbar ist — ``None``, wenn die Bindung steht. ``vorlegbar`` (H-Review,
    Befund 1): könnte der Löschschritt in diesem Zug vorlegen?"""
    if not vorlegbar:
        return "nicht_vorlegbar"
    if not eigene_loeschung.gefuehrt():
        return "ohne_werkzeug"
    if not has_personal_auth():
        return "ohne_anmeldung"
    if not isinstance(ablage, dict) or ablage.get("format") != vorgang_teil.TYP:
        return "ohne_ablage"
    block = lauf.get(BLOCK) if isinstance(lauf, Mapping) else None
    if not isinstance(block, str) or not block or ablage.get("block_id") != block:
        return "anderer_block"
    marke = vorgang_teil.aufrufer_marke()
    if not marke or ablage.get("aufrufer") != marke:
        return "anderer_aufrufer"
    return None


def _rein(e: Any) -> bool:
    return (isinstance(e, dict) and e.get("stand") == "stored" and e.get("neu") is True
            and e.get("rolle") == STRUKTUR and e.get("rolle_bestaetigt") is True
            and isinstance(e.get("node_id"), str) and bool(e["node_id"]))


def loeschbar(ablage: Any, lauf: Any, *, vorlegbar: bool = True) -> list[dict[str, str]]:
    """Die reinen Gliederungsdateien, die dieser Lauf frisch in WLO abgelegt hat —
    ``[{node_id, name}]`` in der Reihenfolge der Ablage; leer, wenn eine Bedingung fehlt."""
    if (grund := _grund(ablage, lauf, vorlegbar)) is not None:
        logger.info("Gliederung in WLO: nichts löschbar (%s)", grund)
        return []
    inhalte = [e for e in ablage.get("inhalte") or [] if isinstance(e, dict)]
    # eine Kennung, die auch anders dasteht (Material, früherer Stapel), ist keine reine Gliederung
    andere = {e.get("node_id") for e in inhalte if not _rein(e)}
    andere |= {e.get("node_id") for e in ablage.get("frueher") or [] if isinstance(e, dict)}
    dateien: dict[str, str] = {}
    for e in inhalte:
        if _rein(e) and e["node_id"] not in andere:
            name = str(e.get("name") or e.get("titel") or "").strip()[:_NAME_ZEICHEN]
            dateien.setdefault(e["node_id"], name or "—")
    if len(dateien) > eigene_loeschung.HOECHSTENS:
        logger.info("Gliederung in WLO: mehr als %d Dateien — nicht angeboten",
                    eigene_loeschung.HOECHSTENS)
        return []
    return [{"node_id": kennung, "name": name} for kennung, name in dateien.items()]


def deckt(ablage: Any, lauf: Any, kennungen: Any) -> bool:
    """Sind ``kennungen`` (die ``nodeIds`` eines Aufrufs) eine Teilmenge der löschbaren Knoten
    dieses Laufs — eine nicht leere Liste ohne Doppel?"""
    if (not isinstance(kennungen, list) or not kennungen
            or not all(isinstance(k, str) and k for k in kennungen)
            or len(set(kennungen)) != len(kennungen)):
        return False
    return set(kennungen) <= {d["node_id"] for d in loeschbar(ablage, lauf)}


# ── Dienste des Ablaufs ───────────────────────────────────────────────────────────────────────

def _name(datei: Mapping[str, Any]) -> str:
    """Der Dateiname für einen Satz: Eingabe der Person, also ohne Markdown-Wirkung."""
    return platzhalter.entschaerft(str(datei.get("name") or "")[:_NAME_ZEICHEN])


def in_wlo(ablage: Any, lauf: Any, sprache: str, *, vorlegbar: bool) -> dict[str, Any] | None:
    """Dienst ``gliederung_in_wlo``: der Teil mit den löschbaren Gliederungsdateien und dem Satz
    dazu — ``None`` ohne (der Schritt nimmt ``bei_fehler``: keine Frage). Liest nur.

    ``vorlegbar`` (H-Review, Befund 1) ist Pflicht: gefragt wird nur, wenn der Löschschritt in
    diesem Zug auch vorlegen könnte."""
    dateien = loeschbar(ablage, lauf, vorlegbar=vorlegbar)
    if not dateien:
        return None
    if len(dateien) == 1:
        text = bot_text(sprache, "action.ablauf.gliederung.eine", name=_name(dateien[0]))
    else:
        zeilen = [bot_text(sprache, "action.ablauf.gliederung.zeile", name=_name(d))
                  for d in dateien]
        text = "\n".join([bot_text(sprache, "action.ablauf.gliederung.mehrere"),
                          *(f"- {z}" for z in zeilen)])
    return {"format": TYP, "anzahl": len(dateien), "dateien": dateien, "text": text}


def kurz(wert: Any) -> str:
    """Die Kurzbeschreibung des Teils (Leiste, Kennzeile der KI): nur die Zahl."""
    n = wert.get("anzahl") if isinstance(wert, dict) else None
    return f"{n} Gliederungsdatei{'' if n == 1 else 'en'} in WLO" if isinstance(n, int) else "—"


def _satz(datei: Mapping[str, Any], eintrag: Mapping[str, Any], sprache: str) -> tuple[str, bool]:
    name, status = _name(datei), eintrag.get("status")
    if status == "deleted":
        return bot_text(sprache, "action.ablauf.gliederung.geloescht", name=name), True
    if status == "kept":
        code = eintrag.get("code")
        grund = bot_text(sprache, "action.ablauf.gliederung.grund."
                         + (code if code in _GRUENDE else "sonst"))
        return (bot_text(sprache, "action.ablauf.gliederung.behalten", name=name, grund=grund),
                False)
    # H-Review, Befund 3: ohne Eintrag oder mit unbekanntem Status steht nichts fest — „bleibt in
    # WLO“ wäre eine Behauptung, die niemand geprüft hat
    art = _STATUS.get(status, "unbestaetigt") if isinstance(status, str) else "unbestaetigt"
    return bot_text(sprache, f"action.ablauf.gliederung.{art}", name=name), False


def bericht(ergebnis: Any, gliederung: Any, sprache: str) -> dict[str, Any] | None:
    """Dienst ``gliederung_bericht``: je Datei ein Satz aus dem Ergebnis des Servers (``items
    [{nodeId, status, code?}]``) — gelöscht, behalten mit Grund (nur bei ``kept``), gescheitert,
    noch offen; ohne Eintrag oder mit unbekanntem Status: nicht bestätigt. Ohne Netz."""
    dateien = gliederung.get("dateien") if isinstance(gliederung, dict) else None
    dateien = [d for d in dateien or []
               if isinstance(d, dict) and isinstance(d.get("node_id"), str)]
    if not dateien:
        return None
    eintraege = ergebnis.get("items") if isinstance(ergebnis, dict) else None
    je = {e["nodeId"]: e for e in eintraege or []
          if isinstance(e, dict) and isinstance(e.get("nodeId"), str)}
    saetze = [_satz(d, je.get(d["node_id"]) or {}, sprache) for d in dateien]
    zeilen = [s for s, _weg in saetze]
    text = zeilen[0] if len(zeilen) == 1 else "\n".join(f"- {z}" for z in zeilen)
    return {"format": BERICHT_TYP, "text": text, "geloescht": sum(1 for _s, weg in saetze if weg)}


def bericht_kurz(wert: Any) -> str:
    n = wert.get("geloescht") if isinstance(wert, dict) else None
    return f"{n} aus WLO gelöscht" if isinstance(n, int) else "—"


def geloeschte(ergebnis: Any) -> list[str]:
    """H-Review: die Kennungen, die der Server als gelöscht meldet (``status: deleted``)."""
    eintraege = ergebnis.get("items") if isinstance(ergebnis, dict) else None
    return [e["nodeId"] for e in eintraege or []
            if isinstance(e, dict) and e.get("status") == "deleted"
            and isinstance(e.get("nodeId"), str)]


def nach_abbruch(stand: Any) -> dict[str, Any]:
    """H-Review, Befund 1: das Ergebnis eines Plans, der nicht zu Ende lief (``stand``: die
    Einträge seines letzten bekannten Abschnitts). Nur was feststeht, bleibt — gelöscht oder vom
    Server behalten; alles andere fehlt und heißt im Bericht „nicht bestätigt“."""
    fest = [{k: e[k] for k in ("nodeId", "status", "code") if k in e}
            for e in (stand if isinstance(stand, list) else [])
            if isinstance(e, dict) and e.get("status") in _ENDGUELTIG
            and isinstance(e.get("nodeId"), str)]
    return {"complete": False, "items": fest}


def nicht_vorbereitet(lauf: Mapping[str, Any], sprache: str) -> str:
    """H-Review, Befund 1: der Satz, wenn der Löschschritt nicht vorlegen konnte — der Lauf geht
    nie still zu ``bei_fehler``. Nach einem angelaufenen Plan steht „nichts gelöscht“ nicht fest."""
    return bot_text(sprache, "action.ablauf.gliederung.nichtVorbereitetPlan"
                    if lauf.get("plan_angelaufen")
                    else "action.ablauf.gliederung.nichtVorbereitet")


# ── Die Erlaubnis des MCP-Clients öffnen ──────────────────────────────────────────────────────

@contextmanager
def beim_vorlegen(name: str, args: Mapping[str, Any], ablage: Any, lauf: Any, *,
                  simulation: bool = False) -> Iterator[bool]:
    """Darf der Treiber ``name`` mit ``args`` vorlegen? Für jedes andere Werkzeug ja. Für
    :data:`WERKZEUG` nur, wenn die ``nodeIds`` löschbare Knoten dieses Laufs sind (:func:`deckt`)
    — dann ist für die Dauer des Blocks die Erlaubnis des MCP-Clients offen. Die Simulation legt
    einer Attrappe vor (kein MCP): sie prüft den Weg, die Erlaubnis bleibt zu."""
    if name != WERKZEUG or simulation:
        yield True
        return
    kennungen = args.get("nodeIds")
    if not deckt(ablage, lauf, kennungen):
        logger.warning("Gliederung in WLO: Löschen nicht vorgelegt — Knoten nicht aus dem Upload "
                       "dieses Laufs")
        yield False
        return
    with eigene_loeschung.erlaubnis(kennungen):
        yield True


async def _bindung(session: Any, req: Any, entities: dict[str, Any],
                   merkposten: Any) -> tuple[frozenset[str] | None, str]:
    """Die Knoten, für die eine offene Abnahme (oder ein offener Plan) von :data:`WERKZEUG`
    eingelöst werden darf, sonst ``None`` mit dem Grund: die Abnahme trägt die Marke eines Laufs,
    dieser Lauf wartet in diesem Gespräch auf genau diese Freigabe, und ihre ``nodeIds`` sind JETZT
    löschbare Knoten des Laufs (Ablage und Anmeldung neu gelesen — nicht der Stand der
    Vorschau)."""
    # zyklenfrei erst zur Laufzeit: ``treiber`` bindet dieses Modul beim Import
    from boerdi.services import arbeitsstand, vorgaenge
    from boerdi.services.ablauf import freigabe_zug, treiber
    from boerdi.services.ablauf import zug_basis as basis

    marke = merkposten.get(freigabe_zug.MARKE)
    args = merkposten.get("args")
    kennungen = args.get("nodeIds") if isinstance(args, dict) else None
    if not isinstance(marke, dict) or not marke.get("id"):
        logger.warning("Gliederung in WLO: Abnahme ohne Lauf — nicht eingelöst")
        return None, "sonst"
    aufrufer = arbeitsstand.aufrufer_fuer(req.session_id)
    vw = arbeitsstand.verweis(entities, aufrufer)
    v = await vorgaenge.lesen(session, vw["id"], aufrufer) if vw else None
    lauf = (v.akte or {}).get("lauf") if v is not None else None
    wartet = (v is not None and basis.gehoert_hierher(v, req.session_id)
              and isinstance(lauf, dict) and lauf.get("status") == treiber.WARTET_FREIGABE
              and lauf.get("ablauf") == marke.get("ablauf")
              and lauf.get("schritt") == marke.get("schritt")
              and lauf.get("freigabe_id") == marke.get("id"))
    ablage = (await arbeitsstand.teil_lader(session, req.session_id, entities)(vorgang_teil.TEIL)
              if wartet else None)
    await basis.frei(session)           # M7: gleich danach ruft das Einlösen den MCP
    if not wartet or not deckt(ablage, lauf, kennungen):
        logger.warning("Gliederung in WLO: Abnahme nicht an diesen Lauf gebunden — nicht "
                       "eingelöst")
        grund = _grund(ablage, lauf) if wartet else None
        return None, grund if grund in _BINDUNG_GRUENDE else "sonst"
    return frozenset(kennungen), ""


async def knoten_der_abnahme(session: Any, req: Any, entities: dict[str, Any],
                             merkposten: Any) -> frozenset[str] | None:
    """Die Knoten, für die ``merkposten`` eingelöst werden darf (:func:`_bindung`) — ``None``,
    wenn es ein anderes Werkzeug ist oder die Bindung nicht (mehr) steht."""
    if not isinstance(merkposten, dict) or merkposten.get("tool") != WERKZEUG:
        return None
    return (await _bindung(session, req, entities, merkposten))[0]


def _will_einloesen(req: Any, session_state: dict[str, Any], merkposten: Any) -> bool:
    """Geht dieser Zug ans Einlösen der Abnahme — dieselbe Frage wie der Anfang von
    ``write_approval.redeem_write_approval`` (Knopf mit passender Kennung, Urteil des Zugs, oder
    die Abnahme liegt ohne Urteil bereit)?"""
    from boerdi.services import write_approval  # zyklenfrei erst zur Laufzeit

    # Abschluss-Review H (A-4): mit dem Zustand des Zugs — neben einer Modul-Antwort ist es an
    # jeder Stelle kein Chip-Zug
    chip = write_approval.chip_kennung(req, session_state)
    if getattr(req, "action", None) and chip is None:
        return False
    if session_state.get(zustimmung_pruefen.UNKLAR_MERKER):
        return True
    return (abnahme_chip.passt(chip, merkposten) if chip is not None
            else zustimmung_pruefen.zugestimmt(session_state, req.message))


async def _nicht_gebunden(session: Any, req: Any, session_state: dict[str, Any], grund: str,
                          *, plan: bool) -> ChatResponse:
    """H-Review, Befund 2: die Bindung steht nicht mehr — gerufen wird nichts. Bis hier lief das
    Einlösen trotzdem, der MCP-Client lehnte lokal ab, und die Person las „WLO hat die Änderung
    abgelehnt“, obwohl WLO den Aufruf nie sah; der Lauf endete. Jetzt: ein eigener Satz mit dem
    Grund, die Abnahme fällt (auch in der Datenbank), der Lauf wartet weiter — die Knöpfe dazu
    („Vorschau erneut zeigen“, „In WLO behalten“) hängt ``freigabe_zug.nach_einloesen`` an. Ein
    offener Plan bleibt: er hat womöglich schon gelöscht, „Plan fortsetzen“ steht wieder da."""
    from boerdi.services import plan_fortsetzen, write_approval  # zyklenfrei erst zur Laufzeit

    lang = resolve_locale(req.environment.locale)
    if not plan:
        session_state.setdefault("entities", {}).pop(_OFFEN, None)
    text = bot_text(lang, "action.ablauf.gliederung."
                    + ("nichtFortgesetzt" if plan else "nichtFreigegeben"),
                    grund=bot_text(lang, f"action.ablauf.gliederung.bindung.{grund}"))
    debug = DebugInfo(pattern="M18", tools_called=[],
                      entities={"tool": WERKZEUG, "reason": "bindung_fehlt"})
    await write_approval._persist(session, req, session_state, text, debug)
    return ChatResponse(session_id=req.session_id, content=text, debug=debug,
                        quick_replies=[plan_fortsetzen.knopf(lang)] if plan else [])


async def mit_erlaubnis[T](session: Any, req: Any, session_state: dict[str, Any],
                           merkposten: Any, aufruf: Callable[[], Awaitable[T]], *,
                           plan: bool = False) -> T | ChatResponse:
    """``aufruf`` (das Einlösen einer Abnahme oder, mit ``plan``, „Plan fortsetzen“) ausführen.
    Für jedes andere Werkzeug unverändert. Für :data:`WERKZEUG` nur mit geöffneter Erlaubnis,
    wenn die Bindung steht (:func:`_bindung`); steht sie nicht, wird ``aufruf`` NICHT gerufen —
    zurück kommt der Satz dazu (:func:`_nicht_gebunden`). Ein Zug, der gar nicht einlösen will,
    geht unverändert weiter: das Einlösen sagt dort selbst nein, und der MCP-Client lehnte das
    Werkzeug ohne Erlaubnis ohnehin ab."""
    if not isinstance(merkposten, dict) or merkposten.get("tool") != WERKZEUG:
        return await aufruf()
    if not plan and not _will_einloesen(req, session_state, merkposten):
        return await aufruf()
    frei, grund = await _bindung(session, req, session_state.setdefault("entities", {}),
                                 merkposten)
    if frei is None:
        return await _nicht_gebunden(session, req, session_state, grund, plan=plan)
    with eigene_loeschung.erlaubnis(frei):
        return await aufruf()
