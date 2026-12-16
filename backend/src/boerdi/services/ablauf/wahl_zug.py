"""Schnellantworten eines Ablaufs im Zug (Paket AS-3a, Plan 2026-11-09 §5d, D2).

Ein Schritt mit ``optionen`` oder ``freitext`` wartet (``treiber.WARTET_WAHL``). Die Optionen stehen
als Direktaktion-Chips unter der Antwort (:func:`knoepfe`) — ``__action__|<Label>|ablauf_wahl|
{ablauf, schritt, wahl}`` — und zwar unter jeder Antwort, solange der Lauf wartet
(:func:`aktuelle_knoepfe`): tippt die Person etwas anderes, antwortet die KI, und die Wahl bleibt
der Weg „zurück zum Ablauf“.

- :func:`waehlen`: die Direktaktion ``ablauf_wahl`` — sie wirkt nur, wenn der Lauf dieser Person an
  genau diesem Schritt dieses Ablaufs in unveränderter Fassung wartet.
- :func:`getippt`: getippter Text, der einem Label entspricht, ist diese Wahl; an einem Schritt mit
  ``freitext`` ist sonst jeder Text die Antwort und wird ein Teil (:func:`nimmt_getippt` sagt es
  dem Preflight, ohne Datenbank). Er geht durch dieselbe Sicherheitsprüfung wie jede Nachricht.
  Greift er nicht (Lauf inzwischen anders), ist die Antwort ``None`` — der Zug geht den
  gewöhnlichen Weg.
- :func:`aufraeumen`: ein wartender Lauf, dessen Ablauf aus ist oder dessen Schritte sich änderten,
  wird abgebrochen (wie ``zug.wartet_auf``) — sonst sperrte er Wendungen und Modul-Auslöser, ohne
  dass ein Chip zurückführt (Review AS-3a, Befund 3).
- Eine Wendung an der wartenden Frage beantwortet ``wendung_zug`` (Durchtest Paket K, 19.11.);
  dessen Knopf „Hier weitermachen“ kommt als Wahl ``wendung_zug.HIER`` hierher (:func:`waehlen`).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterable
from typing import Any, Final

from boerdi.api.schemas import ChatRequest, ChatResponse
from boerdi.domain.config_models.ablauf import AblaufArea, Schritt
from boerdi.domain.wahl_knopf import AKTION as WAHL_AKTION
from boerdi.domain.wahl_knopf import TEXT_WAHL, als_getippt
from boerdi.i18n import resolve_locale
from boerdi.services import arbeitsstand, vorgaenge
from boerdi.services.ablauf import treiber, vorschlag
from boerdi.services.ablauf import zug_basis as basis
from boerdi.services.ablauf.ausloeser import laden
from boerdi.services.ablauf.pruefung import mit_wahl

logger = logging.getLogger(__name__)

AKTION: Final = WAHL_AKTION
#: G2a: die Wahl eines Chips, der wie getippter Text zählt (:func:`text_chip_gilt`).
TEXT: Final = TEXT_WAHL
#: So lang darf ein Label im Chip sein (die Prüfung deckelt bei 60).
_LABEL_ZEICHEN: Final = 60
#: WF-2 (Plan 2026-11-15): wo der Hinweis ``kein_treffer`` schon stand (``zug_basis``). Einmal je
#: Besuch des Schritts; danach geht getippter Text wie sonst an die KI.
KEIN_TREFFER_KEY: Final = basis.KEIN_TREFFER_KEY


def knoepfe(ablauf_id: str, wahl: dict[str, Any] | None) -> list[str]:
    """Die Chips der angebotenen Wahl (``treiber.Ausgabe.wahl``) — zuerst die Optionen, dahinter
    die Chips, die wie getippter Text zählen (G2a, Wahl :data:`TEXT`)."""
    if not wahl:
        return []
    paare = [*(wahl.get("optionen") or []), *((TEXT, t) for t in wahl.get("texte") or [])]
    return [f"__action__|{label[:_LABEL_ZEICHEN].replace('|', '/')}|{AKTION}|"
            + json.dumps({"ablauf": ablauf_id, "schritt": wahl["schritt"], "wahl": kennung},
                         ensure_ascii=False)
            for kennung, label in paare]


def _wartend(session_id: str, session_state: dict[str, Any]
             ) -> tuple[dict[str, Any], AblaufArea, Schritt] | None:
    """Lauf, Ablauf und Schritt, solange ein Lauf dieser Person auf eine Wahl wartet — nur der
    Verweis, ohne Datenbank (Preflight, Schnellantworten); nur, solange der Ablauf gilt."""
    vw = arbeitsstand.verweis(session_state.get("entities") or {},
                              arbeitsstand.aufrufer_fuer(session_id))
    lauf = (vw or {}).get("lauf")
    # MS-3: auch eine Mehrfachauswahl im Auswahlfeld (``wartet``) nimmt getippten Text
    if not isinstance(lauf, dict) or lauf.get("status") not in (treiber.WARTET_WAHL,
                                                                treiber.WARTET):
        return None
    ablauf = laden(lauf.get("ablauf"))
    if not treiber.gilt(ablauf, lauf):
        return None
    schritt = next((s for s in ablauf.schritte if s.id == lauf.get("schritt")), None)
    if schritt is None or not mit_wahl(schritt) or not treiber.wartet_auf_wahl(lauf, schritt):
        return None
    return lauf, ablauf, schritt


#: Für ``wendung_zug``: Lauf, Ablauf und Schritt einer wartenden Frage (nur aus dem Verweis).
wartende_frage = _wartend


def text_chip_gilt(req: Any, session_state: dict[str, Any]) -> bool:
    """G2a (Review G2, MAJOR 1): wird dieser Chip, der wie getippter Text zählt, Text? Wartet eine
    Frage, nur wenn es seine ist (Ablauf und Schritt aus dem Chip) — ein alter Chip wurde sonst die
    Antwort auf die Frage eines anderen Laufs. Wartet sonst ein Lauf, nur wenn er zum selben Ablauf
    gehört: dann zählt der Chip wie in der Tour als getippt (``endet_bei_text`` beendet ihn). Ohne
    wartenden Lauf ist er gewöhnlicher Text."""
    if not als_getippt(req.action, req.action_params):
        return False
    params = req.action_params
    if (frage := _wartend(req.session_id, session_state)) is not None:
        return frage[1].id == params.get("ablauf") and frage[2].id == params.get("schritt")
    vw = arbeitsstand.verweis(session_state.get("entities") or {},
                              arbeitsstand.aufrufer_fuer(req.session_id))
    lauf = (vw or {}).get("lauf")
    return not (isinstance(lauf, dict) and lauf.get("status") in treiber.WARTEND
                and lauf.get("ablauf") != params.get("ablauf"))


def platz_fuer_vorschlag(session_id: str, session_state: dict[str, Any], lang: str,
                         hoechstens: int | None = None) -> bool:
    """Passt neben die Chips einer wartenden Wahl noch ein Ablauf-Knopf? Die Chips bleiben ganz
    (``vorschlag.anhaengen(alle=True)``); füllen sie den Platz, fiele der Knopf weg, obwohl die KI
    ihn angekündigt hätte — dann bietet der Zug keinen Ablauf an (offen seit AS-5b)."""
    return len(aktuelle_knoepfe(session_id, session_state, lang)) < vorschlag.grenze(hoechstens)


def aktuelle_knoepfe(session_id: str, session_state: dict[str, Any], lang: str) -> list[str]:
    """Die Chips, solange ein Lauf dieser Person auf eine Wahl wartet — sonst leer. Wartet er im
    Auswahlfeld einer Mehrfachauswahl (``wartet``), ist es „Hier weitermachen“: jeder Zug schließt
    das alte Feld, der Knopf zeigt ein neues (MS-Fix2 BE, Befund 1)."""
    if (treffer := _wartend(session_id, session_state)) is None:
        return []
    lauf, ablauf, schritt = treffer
    if lauf.get("status") == treiber.WARTET:
        from boerdi.services.ablauf import wendung_zug  # zyklenfrei erst zur Laufzeit

        return [wendung_zug.hier_knopf(lang, ablauf.id, schritt.id)]
    return knoepfe(ablauf.id, treiber.wahl_angebot(schritt, lang))


wahl_aus_text = treiber.wahl_aus_text


def nimmt_getippt(session_id: str, session_state: dict[str, Any], text: str | None,
                  sprache: str | None = None) -> bool:
    """Nimmt der wartende Schritt dieser Person den getippten Text — als Wahl (gleich einem Label
    oder per Synonym), als Freitext oder für den Hinweis ``kein_treffer`` (WF-2)?"""
    if (treffer := _wartend(session_id, session_state)) is None:
        return False
    schritt = treffer[2]
    return (schritt.freitext is not None or wahl_aus_text(schritt, text, sprache) is not None
            or _hinweis_marke(session_id, session_state, schritt) is not None)


def _hinweis_marke(session_id: str, session_state: dict[str, Any], schritt: Schritt) -> str | None:
    """WF-2: die Marke für den Hinweis ``kein_treffer``, wenn er bei diesem Besuch des Schritts
    noch nicht stand — sonst ``None``. Nur ohne Freitext (der nähme jeden Text). Gelesen wird nur
    der Verweis der Sitzung (Review WF-2, Befund 3, hingenommen): hat eine zweite Sitzung den Lauf
    weitergeschoben, kommt der Hinweis des alten Schritts, und ein Klick sagt „gilt nicht mehr“."""
    if schritt.kein_treffer is None or schritt.freitext is not None:
        return None
    entities = session_state.get("entities") or {}
    vw = arbeitsstand.verweis(entities, arbeitsstand.aufrufer_fuer(session_id))
    if not vw:
        return None
    marke = f"{vw.get('id')}:{schritt.id}"
    return None if entities.get(KEIN_TREFFER_KEY) == marke else marke


async def still_beenden(session: Any, session_id: str, session_state: dict[str, Any]) -> bool:
    """Zweites Review WF, Befund M1: getippter Text, den der wartende Schritt (Wahl oder Seite)
    nicht nimmt, beendet einen Ablauf mit ``endet_bei_text`` still, ohne Antwort und ohne Chips —
    der Zug geht danach den gewöhnlichen Weg. Der Ausstieg wird gemerkt: die KI schlägt denselben
    Ablauf nicht gleich wieder vor. ``True``, wenn ein Lauf endete. Fehler lassen alles stehen."""
    entities = session_state.setdefault("entities", {})
    aufrufer = arbeitsstand.aufrufer_fuer(session_id)
    vw = arbeitsstand.verweis(entities, aufrufer)
    lauf = (vw or {}).get("lauf")
    if not isinstance(lauf, dict):
        return False
    ablauf = laden(lauf.get("ablauf"))
    if ablauf is None or not ablauf.endet_bei_text or not _wartet_still(ablauf, lauf):
        return False
    try:
        v = await vorgaenge.lesen(session, vw["id"], aufrufer)
        echt = (v.akte or {}).get("lauf") if v is not None else None
        if not isinstance(echt, dict) or not _wartet_still(ablauf, echt):
            basis.verweis_auffrischen(entities, v, aufrufer)
            return False
        if not await basis.abbrechen(session, v, echt, entities, aufrufer):
            return False
    except Exception as fehler:  # noqa: BLE001 — ohne Ende geht der Zug den gewöhnlichen Weg
        logger.warning("Ablauf: stilles Ende nicht möglich (%s)", type(fehler).__name__)
        return False
    basis.ausstieg_merken(session_state, ablauf.id)
    return True


def _wartet_still(ablauf: AblaufArea, lauf: dict[str, Any]) -> bool:
    """Wartet ``lauf`` an einer Wahl, einer Seite oder (MS-Fix2 BE, Befund 1) im Auswahlfeld einer
    Mehrfachauswahl — dort, wo getippter Text einen Ablauf mit ``endet_bei_text`` beendet?"""
    if lauf.get("status") in (treiber.WARTET_WAHL, treiber.WARTET_SEITE):
        return True
    schritt = next((s for s in ablauf.schritte if s.id == lauf.get("schritt")), None)
    return lauf.get("status") == treiber.WARTET and treiber.wartet_auf_wahl(lauf, schritt)


async def aufraeumen(session: Any, session_id: str, session_state: dict[str, Any]) -> None:
    """Review AS-3a, Befund 3: ein Lauf, der auf eine Wahl wartet, aber nicht mehr kann (Ablauf
    aus, Schritte geändert), wird abgebrochen — auch (MS-Fix3, Befund 1) ein Lauf im Auswahlfeld
    einer Mehrfachauswahl (``wartet`` an einer ``nachricht`` mit ``mehrfach``). Andere Läufe im
    Status ``wartet`` (Upload, Entwurf) bleiben unangetastet. Nur, wenn der Verweis so aussieht —
    sonst kein Lesen. Fehler beim Lesen lassen den Zug den gewöhnlichen Weg gehen."""
    entities = session_state.setdefault("entities", {})
    aufrufer = arbeitsstand.aufrufer_fuer(session_id)
    vw = arbeitsstand.verweis(entities, aufrufer)
    lauf = (vw or {}).get("lauf")
    status = lauf.get("status") if isinstance(lauf, dict) else None
    # Querschnitts-Review AS-7, Befund 3: auch eine wartende Führung — ohne Stand pingt das Widget
    # nie, und der tote Lauf sperrte Wendungen und Modul-Auslöser
    if status == treiber.WARTET_WAHL:
        noch_gut = _wartend(session_id, session_state) is not None
    elif status == treiber.WARTET_SEITE:
        from boerdi.services.ablauf import seite_zug

        noch_gut = seite_zug.wartend(session_id, session_state) is not None
    elif status == treiber.WARTET:
        ablauf = laden(lauf.get("ablauf"))
        schritt = (next((s for s in ablauf.schritte if s.id == lauf.get("schritt")), None)
                   if ablauf is not None else None)
        if ablauf is None or not treiber.wartet_auf_wahl(lauf, schritt):
            return
        noch_gut = treiber.gilt(ablauf, lauf)
    else:
        return
    if noch_gut:
        return
    try:
        v = await vorgaenge.lesen(session, vw["id"], aufrufer)
        await basis.frei(session)
        echt = (v.akte or {}).get("lauf") if v is not None else None
        if not isinstance(echt, dict) or echt.get("status") != status:
            basis.verweis_auffrischen(entities, v, aufrufer)
            return
        ablauf = laden(echt.get("ablauf"))
        schritt = (next((s for s in ablauf.schritte if s.id == echt.get("schritt")), None)
                   if ablauf is not None else None)
        if status == treiber.WARTET:
            # nur im Auswahlfeld — ein Lauf, der inzwischen am Upload/Entwurf wartet, bleibt
            if ablauf is None or not treiber.wartet_auf_wahl(echt, schritt):
                basis.verweis_auffrischen(entities, v, aufrufer)
                return
            passt = True
        else:
            passt = schritt is not None and (
                mit_wahl(schritt) if status == treiber.WARTET_WAHL else schritt.typ == "seite")
        if (not treiber.gilt(ablauf, echt) or not passt):
            await basis.abbrechen(session, v, echt, entities, aufrufer)
    except Exception as fehler:  # noqa: BLE001 — ohne Lesen geht der Zug den gewöhnlichen Weg
        logger.warning("Ablauf: Vorgang nicht lesbar (%s)", type(fehler).__name__)


async def waehlen(session: Any, req: ChatRequest, session_state: dict, *,
                  blocked_tools: Iterable[str] = ()) -> ChatResponse:
    """Die Direktaktion ``ablauf_wahl``. Ein alter Chip (der Lauf steht inzwischen woanders)
    bekommt „gilt nicht mehr“ und die Chips, die jetzt gelten (Review AS-3a, Befund 4)."""
    params = req.action_params or {}
    wahl = params.get("wahl")
    from boerdi.services.ablauf import wendung_zug  # zyklenfrei erst zur Laufzeit

    if wahl == wendung_zug.HIER:
        # Drittes Review Paket K: „Hier weitermachen“ zeigt die offene Frage wieder
        antwort = await wendung_zug.hier_weiter(session, req, session_state)
    else:
        antwort = await _fortsetzen(
            session, req, session_state, blocked_tools, ablauf_id=params.get("ablauf"),
            schritt_id=params.get("schritt"), wahl=wahl if isinstance(wahl, str) else None,
            text=None)
    if antwort is not None:
        return antwort
    entities = session_state.setdefault("entities", {})
    antwort = await basis.nur_text(session, req, "action.ablauf.wahlVeraltet", entities)
    antwort.quick_replies = aktuelle_knoepfe(req.session_id, session_state,
                                             resolve_locale(req.environment.locale))
    return antwort


async def getippt(session: Any, req: ChatRequest, session_state: dict, *,
                  blocked_tools: Iterable[str] = ()) -> ChatResponse | None:
    """Getippter Text am wartenden Schritt: gleich einem Label → diese Wahl, sonst Freitext.
    ``None``: der Zug geht den gewöhnlichen Weg (der Lauf wartet inzwischen nicht mehr)."""
    if (treffer := _wartend(req.session_id, session_state)) is None:
        return None
    _lauf, ablauf, schritt = treffer
    lang = resolve_locale(req.environment.locale)
    wahl = wahl_aus_text(schritt, req.message, lang)
    # Plan 2026-11-16, Nachprüfung TG-4–6 (MINOR 3): ein Satz, der an einer Frage mit
    # ``synonyme_im_satz`` mehrere Optionen trifft, ist weder Wahl noch Freitext — jedes Mal der
    # Hinweis, der Schritt wartet weiter
    mehrdeutig = (wahl is None and schritt.kein_treffer is not None
                  and treiber.mehrdeutig(schritt, req.message, lang))
    marke = None if wahl is not None or mehrdeutig else _hinweis_marke(
        req.session_id, session_state, schritt)
    if mehrdeutig or marke:
        # WF-2: kein Treffer — einmal der Hinweis des Schritts mit denselben Chips, ohne die KI
        entities = session_state.setdefault("entities", {})
        if marke:
            entities[KEIN_TREFFER_KEY] = marke
        text =((schritt.kein_treffer or {}).get(lang) or (schritt.kein_treffer or {}).get("de")
                or "").strip()
        # MS-Fix BE, Befund 2: an einer Mehrfachauswahl darunter ein neues Auswahlfeld
        from boerdi.services.ablauf import frage_erneut, wendung_zug  # zyklenfrei zur Laufzeit

        frage = (await wendung_zug.frage_text(session, req, entities, ablauf, schritt)
                 if frage_erneut.als_feld(req, schritt) else "")
        return await frage_erneut.zeigen(session, req, session_state, ablauf, schritt,
                                         vorspann=text, frage=frage, frage_im_text=False)
    return await _fortsetzen(session, req, session_state, blocked_tools, ablauf_id=ablauf.id,
                             schritt_id=schritt.id, wahl=wahl,
                             text=None if wahl else (req.message or ""))


async def _fortsetzen(session: Any, req: ChatRequest, session_state: dict,
                      blocked_tools: Iterable[str], *, ablauf_id: Any, schritt_id: Any,
                      wahl: str | list[str] | None, text: str | None) -> ChatResponse | None:
    """Wie ``zug.weiter_nach_ki``: den Lauf aus dem Vorgang lesen (nicht aus dem Verweis), prüfen,
    rechnen, festhalten. ``None``, wenn der Lauf nicht an diesem Schritt wartet oder die Eingabe
    nicht passt — dann ist noch nichts gespeichert."""
    entities = session_state.setdefault("entities", {})
    aufrufer = arbeitsstand.aufrufer_fuer(req.session_id)
    vw = arbeitsstand.verweis(entities, aufrufer)
    v = await vorgaenge.lesen(session, vw["id"], aufrufer) if vw else None
    lauf = (v.akte or {}).get("lauf") if v is not None else None
    if (not isinstance(lauf, dict)
            or lauf.get("status") not in (treiber.WARTET_WAHL, treiber.WARTET)
            or lauf.get("ablauf") != ablauf_id or lauf.get("schritt") != schritt_id):
        # Querschnitts-Review M5: der Verweis folgt dem Vorgang (zweite Sitzung, verdrängt).
        basis.verweis_auffrischen(entities, v, aufrufer)
        return None
    if not basis.gehoert_hierher(v, req.session_id):
        # Plan 2026-11-20, Entscheid E-F: die Frage gilt nur dem Gespräch, in dem der Lauf zu warten
        # begann (``zug_basis.festhalten`` setzt es) — eine Nachricht eines anderen ist nie ihre
        # Antwort, und sie räumt dort auch nichts ab. Zurück führt „Fortsetzen“.
        logger.info("Ablauf: Antwort aus einem anderen Gespräch nicht angenommen")
        return None
    ablauf = laden(ablauf_id)
    if not treiber.gilt(ablauf, lauf):
        # wie Review A2b, Befund 7: ein Lauf, der nicht mehr kann, wartet nicht weiter
        await basis.abbrechen(session, v, lauf, entities, aufrufer)
        return await basis.nur_text(session, req, "action.ablauf.unbekannt", entities)
    if not treiber.wahl_gilt(ablauf, lauf, wahl, text):
        return None
    aus = await basis.rechne(session, ablauf, treiber.weiter_wahl(
        ablauf, dict(lauf), wahl, text, basis.umgebung(session, req, entities, blocked_tools)))
    if aus is None:
        # Review AS-3a, Befund 4: ein Fehler beim Rechnen ist kein veralteter Chip
        return await basis.nur_text(session, req, "action.ablauf.fehler", entities)
    try:
        v = await basis.festhalten(session, v, aus, session_id=req.session_id)
        await session.commit()
    except vorgaenge.FESTHALTEN_KONFLIKTE:
        await session.rollback()
        await basis.nicht_festgehalten(aus)
        return await basis.nur_text(session, req, "action.ablauf.konflikt", entities)
    entities[arbeitsstand.VERWEIS] = arbeitsstand.verweis_fuer(v, aufrufer)
    return await basis.antwort(session, req, session_state, aus, ablauf)
