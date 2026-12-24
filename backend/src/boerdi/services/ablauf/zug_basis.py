"""Gemeinsame Bausteine der Ablauf-Züge (aus ``zug`` gelöst, Paket K1a): die Umgebung des Treibers,
Lauf und neue Teile festhalten, die Antwort bauen, den Treiber ohne 500 rufen, einen Lauf abbrechen.

Genutzt von ``zug`` (Start, Fortsetzen, Weiter) und ``auftrag_zug`` (Stand eines Auftrags).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Iterable
from typing import Any, Final

from boerdi.api.schemas import ChatRequest, ChatResponse, DebugInfo
from boerdi.api.schemas_ui import UiInfo
from boerdi.db.verbindung import verbindung_freigeben
from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.domain.config_models.kestra_flows import METADATEN_FLOW
from boerdi.domain.ui_bloecke import DEBUG_KEY, fuer_den_debug_block
from boerdi.i18n import bot_text, resolve_locale
from boerdi.services import arbeitsstand, probe, vorgaenge
from boerdi.services.ablauf import ki_schritt, treiber
from boerdi.services.db_sessions import (
    FESTER_TEXT_KEY,
    an_letzte_antwort_anhaengen,
    save_message,
    update_session,
)
from boerdi.ui_module.antwort import merke_frage

logger = logging.getLogger(__name__)

STATUS: Final = {treiber.WARTET: "wartet_person", treiber.WARTET_KI: "wartet_person",
                 treiber.WARTET_AUFTRAG: vorgaenge.WARTET_AUFTRAG,
                 treiber.WARTET_FREIGABE: "wartet_person", treiber.WARTET_WAHL: "wartet_person",
                 treiber.WARTET_SEITE: "wartet_person",
                  "laeuft": "aktiv", "fertig": "aktiv", "fehler": "aktiv", "abgebrochen": "aktiv"}
_WARTEND: Final = (*treiber.WARTEND, "laeuft")


async def mcp(name: str, args: dict[str, Any]) -> Any:
    from boerdi.services.outcome_service import call_with_outcome

    text, outcome = await call_with_outcome(name, args)
    return text if outcome.status == "success" else None


def umgebung(session: Any, req: ChatRequest, entities: dict[str, Any],
              gesperrt: Iterable[str]) -> treiber.Umgebung:
    from boerdi.services.ablauf import auftrag_zug, freigabe_zug  # zyklenfrei erst zur Laufzeit

    return treiber.Umgebung(teile=arbeitsstand.teil_lader(session, req.session_id, entities),
                            sprache=resolve_locale(req.environment.locale), mcp=mcp,
                            gesperrt=frozenset(gesperrt), auftrag_starten=auftrag_zug.starter(),
                            vorlegen=freigabe_zug.vorleger(req),
                            # H-Review (Befund 1): gefragt wird nur, was sich auch vorlegen ließe
                            vorlegbar=freigabe_zug.vorlegbar(req),
                            # AS-7a (F-6): die Seite dieses Zugs — für ``wenn_seite`` und Ankunft
                            seite=req.environment.page or "/",
                            # AS-8a (P-6): Probe der Studio-Vorschau — der Lauf merkt es sich
                            probe=probe.recht(),
                            # Zweites Review TG-2 (MINOR 5): nur ein lesbares Dokument liegt bereit
                            dokument_id=lambda: arbeitsstand.lesbares_dokument(
                                session, req.session_id),
                            # Plan 2026-11-16, TG-3e: bis zu fünf lesbare Dokumente
                            dokument_ids=lambda: arbeitsstand.lesbare_dokument_ids(
                                session, req.session_id),
                            # Plan 2026-11-16, TG-6: die Systemfelder des Upload-Dienstes —
                            # „gründlich über WLO“ fragt der Ablauf nur, wenn das Feld ablegen kann
                            wlo_ablage=_wlo_ablage,
                            # Review TG-4–6, MINOR 8: „gründlich“ braucht auch den Metadaten-Flow
                            wlo_erschliessen=wlo_erschliessen,
                            # Durchtest Paket K (19.11.): warum es „gründlich“ nicht gibt
                            nach_anmeldung=gruendlich_nach_anmeldung,
                            # Review Paket U, MAJOR 3: „Hier im Chat“ kennt die volle Sitzung
                            belegung=_belegung(session, req.session_id),
                            # MS-Fix2 BE, Befund 4: ein Auswahlfeld nur, wenn der Client es kennt
                            ui_module=gemeldete_module(req))


def gemeldete_module(req: ChatRequest) -> frozenset[str]:
    """Die UI-Module, die der Client meldet — ``None`` (älteres Widget, API, Eval) heißt keins."""
    return frozenset(req.environment.ui_module or ())


def _belegung(session: Any, session_id: str) -> Any:
    from boerdi.services.dokumente import ablage

    return ablage.belegung_lader(session, session_id)


def _wlo_ablage() -> bool:
    """TG-6: bietet das Upload-Feld die Ablage in WLO an (Studio-Schalter, MCP, Anmeldung)?"""
    from boerdi.ui_module.dienst_upload import schalter

    return bool(schalter().get("ablage_in_wlo"))


def wlo_erschliessen() -> bool:
    """Review TG-4–6, MINOR 8: geht der ganze gründliche Weg — Ablage im Feld, ein Auftrag lässt
    sich starten und der Metadaten-Flow ist freigegeben? Sonst nähme der Ablauf Dateien gründlich an
    und könnte keine Metadaten erzeugen. Paket K3: der Flow schreibt ins Repository — er geht nur
    über einen Träger, der das darf (MCP; der Direktweg nicht, ``auftrag_zug.kann_starten``)."""
    from boerdi.services.ablauf import auftrag_zug

    return _wlo_ablage() and auftrag_zug.kann_starten(METADATEN_FLOW, repo_schreibt=True)


def gruendlich_nach_anmeldung() -> bool:
    """Drittes Review Paket K (19.11.): öffnete eine Anmeldung den gründlichen Weg? Das Upload-Feld
    böte die Ablage nach der Anmeldung an (``ablage_nach_anmeldung``, nur ohne Anmeldung gesetzt),
    der MCP führt die Flow-Werkzeuge, und der Metadaten-Flow ist freigegeben — so gälte
    :func:`wlo_erschliessen` nach der Anmeldung. Sonst hilft sie nicht (``gruendlichNichtDa``)."""
    from boerdi.services.auftraege import mcp_starter
    from boerdi.ui_module.dienst_upload import schalter

    return (bool(schalter().get("ablage_nach_anmeldung")) and mcp_starter.verfuegbar()
            and mcp_starter.flow_erlaubt(METADATEN_FLOW))


def gehoert_hierher(v: Any, session_id: str) -> bool:
    """Plan 2026-11-20, Entscheid E-F: darf dieses Gespräch den Lauf von ``v`` bewegen? Nicht,
    wenn er in einem anderen wartet (``vorgaenge.wartet_woanders``). Den Verweis darauf nimmt schon
    ``arbeitsstand.auffrischen`` (Preflight) bzw. der Seiten-Ping (``seite_zug.angekommen``, läuft
    vor dem Preflight); hier die Verteidigung in der Tiefe: :func:`festhalten`, :func:`schliessen`,
    :func:`abbrechen` (mit ``session_id``), ``freigabe_zug._laden``, ``zug.fortsetzen`` und
    ``zug.nach_uebernahme``.

    Bewusst **ohne** Prüfung bleiben die Aufräum-Wege, die einen Lauf beenden, weil sein Ablauf aus
    ist oder sich seine Schritte änderten (``abbrechen`` ohne ``session_id`` in ``wahl_zug``,
    ``seite_zug``, ``zug.wartet_auf``, ``auftrag_zug.pruefen``, ``freigabe_zug._laden``), sowie
    ``freigabe_zug._lauf_merken``/``_konflikt_nach_schreiben``: Erstere gelten für jedes Gespräch
    gleich (ein Lauf, der nicht mehr kann, wartet nirgends weiter), Letztere setzen nur fort, was
    die eigene, sitzungsgebundene Abnahme (``_pending_write``) dieses Gesprächs eben ausgelöst hat
    — und alle erreicht ein fremder Verweis erst gar nicht, weil ``auffrischen`` ihn vorher
    nimmt."""
    return not vorgaenge.wartet_woanders(v, session_id)


async def festhalten(session: Any, v: Any, aus: treiber.Ausgabe, *,
                     session_id: str | None = None) -> Any:
    """Die Ausgabe des Treibers am Vorgang festhalten. Wirft ``VorgangKonflikt`` — auch, wenn der
    Lauf in einem anderen Gespräch wartet (E-F, :func:`gehoert_hierher`); der Aufrufer rollt dann
    zurück wie bei jedem Konflikt."""
    if session_id and not gehoert_hierher(v, session_id):
        logger.warning("Ablauf: Lauf wartet in einem anderen Gespräch — nicht festgehalten")
        raise vorgaenge.VorgangKonflikt(v.id)
    if aus.auftrag:
        # Paket K1a: die Job-ID (nie der Schlüssel); ein neuer Auftrag ersetzt den offenen.
        from boerdi.services.auftraege import ablage

        await ablage.anlegen(session, v.id, **aus.auftrag)
    status = STATUS.get(aus.lauf.get("status"), "aktiv")
    if session_id and status in vorgaenge.WARTEND:
        # Paket K2a: „fortsetzen“ führt in das Gespräch, in dem der Lauf zuletzt zu warten begann —
        # auf einen Auftrag oder auf die Person. Seit E-F (Plan 2026-11-20) ist das immer dieses
        # Gespräch: ein anderes bewegt den wartenden Lauf nicht (Prüfung oben), es wechselt über
        # „Fortsetzen“ hierher.
        await vorgaenge.sitzung_setzen(session, v.id, session_id)
    # Zweites Review TG-2 (MAJOR 1): verworfene Teile zuerst — ein Schritt danach kann denselben
    # Teil neu schreiben (dann steht er in ``neue_teile``)
    for name in aus.verworfen:
        v = await vorgaenge.teil_entfernen(session, v, name, tage=arbeitsstand.tage())
    for name, typ, wert, zusammenfassung in aus.neue_teile:
        v = await vorgaenge.teil_setzen(session, v, name, typ=typ, wert=wert,
                                        zusammenfassung=zusammenfassung, tage=arbeitsstand.tage())
    return await vorgaenge.lauf_setzen(session, v, aus.lauf, status=status,
                                       tage=arbeitsstand.tage())


async def schliessen(session: Any, v: Any, *, session_id: str | None = None) -> str | None:
    """Den Vorgang abschließen (``fertig``) — „neues Vorhaben“ oder der Start eines Ablaufs auf
    einem Vorgang mit beendetem oder fremdem Lauf (Querschnitts-Review 2026-11-06, M6). Ein
    wartender Lauf wird ``abgebrochen``, sein offener Auftrag ebenso. Wirft ``VorgangKonflikt`` —
    mit ``session_id`` auch, wenn der Lauf in einem anderen Gespräch wartet (E-F, wie
    :func:`festhalten`); der Aufrufer schreibt fest — und gibt die zurückgegebene Job-ID erst danach
    an :func:`bei_der_b_api_abbrechen` (Review Job-Vertrag, Befund 1)."""
    if session_id and not gehoert_hierher(v, session_id):
        logger.warning("Ablauf: Lauf wartet in einem anderen Gespräch — nicht geschlossen")
        raise vorgaenge.VorgangKonflikt(v.id)
    lauf = (v.akte or {}).get("lauf")
    job_id = None
    if isinstance(lauf, dict) and lauf.get("status") in _WARTEND:
        if lauf.get("status") == treiber.WARTET_AUFTRAG:
            from boerdi.services.auftraege import ablage

            if (offen := await ablage.offen(session, v.id)) is not None:
                await ablage.abschliessen(session, offen, "abgebrochen")
                job_id = offen.job_id
        lauf = {**lauf, "status": "abgebrochen", "offener_block": None}
    await vorgaenge.lauf_setzen(session, v, lauf if isinstance(lauf, dict) else None,
                                status="fertig", tage=arbeitsstand.tage())
    return job_id


async def nicht_festgehalten(aus: treiber.Ausgabe) -> None:
    """Review K1a, Befund 3: ein Konflikt nach dem Start eines Auftrags — der Auftrag läuft bei der
    b-api, ist aber nirgends festgehalten. Seit dem Job-Vertrag (K21 geklärt) endet er dort auch;
    der Aufrufer hat schon zurückgerollt. Paket K4: über den MCP im Zug."""
    if aus.auftrag:
        logger.warning("Auftrag gestartet, aber nicht festgehalten (Konflikt) — Flow %s",
                       aus.auftrag.get("flow"))  # log-ok: Flow-Name aus der Konfiguration
        await auftraege_beenden(aus.auftrag.get("job_id"))


def antwort_text(lang: str, aus: treiber.Ausgabe) -> str:
    texte = list(aus.texte)
    if aus.auftrag_freigabe is not None:
        # Durchtest N4 (19.11.): über der Freigabe-Box ihr Kopf statt „Weiter geht's.“
        from boerdi.services.ablauf import auftrag_freigabe

        f = aus.auftrag_freigabe
        flow = str(f.get("flow") or "")
        texte.append(auftrag_freigabe.kopf(
            {"metadaten": flow == METADATEN_FLOW, "flow": flow,
             "anzahl": len(f.get("eintraege") or [])}, lang)
            + bot_text(lang, "action.ablauf.auftragFreigabeBitte"))
    if aus.fehler:
        texte.append(bot_text(lang, "action.ablauf.fehler"))
    elif not texte:
        texte.append(bot_text(lang, "action.ablauf.fertig" if aus.lauf.get("status") == "fertig"
                              else "action.ablauf.weiter"))
    return "\n\n".join(texte)


#: Querschnitts-Review TW, Befunde 3/4 (N16): der Ablauf, aus dem die Person eben ausgestiegen
#: ist („Ohne Ablauf“ oder „Abbrechen“), und bis zu welchem Zug er nicht von selbst startet.
AUSSTIEG_KEY: Final = "_ablauf_ausstieg"
#: So viele Züge gilt die Marke — kurz genug, dass niemand ausgesperrt bleibt.
AUSSTIEG_ZUEGE: Final = 3
#: Die Direktaktion, die einen Ablauf per Knopf startet (``zug.AKTION``; hier ohne Import-Zirkel).
_START_AKTION: Final = "ablauf_starten"
#: WF-2 (Plan 2026-11-15): wo der Hinweis ``kein_treffer`` schon stand — Vorgang und Schritt,
#: keine Inhalte (``wahl_zug``). Einmal je Besuch: :func:`antwort` nimmt die Marke bei jedem neu
#: gerechneten Schritt.
KEIN_TREFFER_KEY: Final = "_ablauf_kein_treffer"


#: Schrittarten, die einen Arbeitsstand erzeugen (WF-1, L8): ohne sie gibt es am Ende nichts, was
#: „Neues Vorhaben“ hinter sich ließe oder „Arbeitsstand löschen“ löschte.
_ARBEITSSTAND_ARTEN: Final = frozenset({"modul", "werkzeug", "agent", "auftrag"})


def hat_arbeitsstand(ablauf: Any) -> bool:
    """Erzeugt der Ablauf einen Arbeitsstand? (WF-1: eine Führung aus Nachrichten, Wahlen und
    Seiten nicht.) Getippter Text (``freitext``) und Startdaten zählen: was die Person eingibt,
    steht im Vorgang, und dann braucht sie den Weg, ihn zu löschen (Review WF-1, Befund 1). Eine
    Wahl schreibt nur die Beschriftung der Redaktion."""
    return bool(ablauf.start) or any(s.typ in _ARBEITSSTAND_ARTEN or s.freitext is not None
                                     for s in ablauf.schritte)


def ausstieg_merken(session_state: dict, ablauf_id: Any) -> None:
    """Den Ausstieg aus ``ablauf_id`` für die nächsten :data:`AUSSTIEG_ZUEGE` Züge merken."""
    if isinstance(ablauf_id, str) and ablauf_id:
        zug_nr = int(session_state.get("turn_count") or 0)
        session_state.setdefault("entities", {})[AUSSTIEG_KEY] = {
            "ablauf": ablauf_id, "bis": zug_nr + AUSSTIEG_ZUEGE}


def abgelehnt(_session_id: str, session_state: dict) -> str | None:
    """Der Ablauf, aus dem die Person in den letzten Zügen ausgestiegen ist — er startet nicht von
    selbst (Wendung, Modul-Antwort, Werkzeug der KI); ``None`` sonst."""
    marke = (session_state.get("entities") or {}).get(AUSSTIEG_KEY)
    if not isinstance(marke, dict) or not isinstance(marke.get("ablauf"), str):
        return None
    if int(session_state.get("turn_count") or 0) >= int(marke.get("bis") or 0):
        return None
    return marke["ablauf"]


def _ist_ausstieg(ablauf: AblaufArea, aus: treiber.Ausgabe) -> bool:
    """Endete der Lauf an einem ``ende`` mit ``ausstieg``?"""
    if aus.lauf.get("status") != "fertig":
        return False
    schritt = next((s for s in ablauf.schritte if s.id == aus.lauf.get("schritt")), None)
    return schritt is not None and bool(schritt.ausstieg)


def doch_knopf(ablauf_id: str, lang: str) -> str:
    """„Doch mit Ablauf“ — startet ihn per Knopf (der Ausstieg sperrt nur die Selbststarts)."""
    label = bot_text(lang, "action.ablauf.dochMitAblauf").replace("|", "/")
    return f"__action__|{label}|{_START_AKTION}|" + json.dumps({"ablauf": ablauf_id},
                                                              ensure_ascii=False)


async def antwort(session: Any, req: ChatRequest, session_state: dict, aus: treiber.Ausgabe,
                   ablauf: AblaufArea, *, anhaengen: bool = False) -> ChatResponse:
    """Die Antwort des Laufs — gespeichert als eigene Nachricht, mit ``anhaengen`` (Paket R2-f)
    an die eben gespeicherte Antwort desselben Zuges (das Einlösen einer Freigabe)."""
    entities = session_state.setdefault("entities", {})
    if aus.auftrag_freigabe is not None:
        # Review UE-E, Nachprüfung: vor JEDER neuen Box, gleich über welchen Weg (erneut zeigen,
        # abgelaufen, Rückfrage) — ein früherer Start mit unklarem Ausgang kann noch laufen
        from boerdi.services.ablauf import auftrag_vermerk

        vw = arbeitsstand.verweis(entities, arbeitsstand.aufrufer_fuer(req.session_id))
        if vw and (warnung := auftrag_vermerk.warnung(
                entities, vw["id"], aus.lauf, resolve_locale(req.environment.locale))):
            aus.texte.insert(0, warnung)
    text = antwort_text(resolve_locale(req.environment.locale), aus)
    for block in aus.bloecke:
        if block.art == "abfragen":
            merke_frage(entities, block)
    if aus.freigabe is not None:
        # Paket S: die vorgelegte Änderung als offene Abnahme (wie im Chat) — mit Vorschau-Box.
        from boerdi.services.ablauf import freigabe_zug

        aus.bloecke.append(freigabe_zug.merken(entities, aus.freigabe, ablauf.id,
                                               resolve_locale(req.environment.locale)))
    if aus.auftrag_freigabe is not None:
        # Paket N4: der Schlüssel nur in der Sitzung, die Box mit der Liste (Ordner aus der Ablage)
        from boerdi.services.ablauf import auftrag_freigabe, auftrag_teile

        ablage = await arbeitsstand.teil_lader(session, req.session_id, entities)(
            auftrag_teile.ABLAGE_TEIL)
        aus.bloecke.append(auftrag_freigabe.merken(entities, aus.auftrag_freigabe, ablauf.id,
                                                   resolve_locale(req.environment.locale), ablage))
    elif aus.lauf.get("status") != treiber.WARTET_FREIGABE:
        entities.pop("_auftrag_freigabe", None)         # N4: keine Freigabe mehr offen
    # Zweites Review TW, Befund 1: der Ausstieg wird gemerkt, BEVOR die Sitzung gespeichert wird —
    # sonst lädt der nächste Zug die Entities ohne Marke, und die Schleife bliebe
    ausgestiegen = _ist_ausstieg(ablauf, aus)
    if ausgestiegen:
        ausstieg_merken(session_state, ablauf.id)
    # Review WF-2, Befund 1: ein neu gerechneter Schritt ist ein neuer Besuch — der Hinweis
    # ``kein_treffer`` darf dort wieder kommen (auch nach einem Rückweg auf denselben Schritt)
    entities.pop(KEIN_TREFFER_KEY, None)
    await update_session(session, req.session_id, entities=entities)
    # Review S2/S3, Befund 1: ohne ``_``-Schlüssel wie ``turn_persist`` — die offene Abnahme trägt
    # den Schlüssel, ein offener Plan den seinen. Zweite Sicherung neben dem Validator von
    # ``DebugInfo`` (``schemas_debug._ohne_interne_schluessel``).
    debug = DebugInfo(persona=session_state.get("persona_id", ""), intent="I03", state="S3",
                      pattern=f"ABLAUF: {ablauf.id}/{aus.lauf.get('schritt')}", tools_called=[],
                      entities={k: v for k, v in entities.items() if not k.startswith("_")})
    # AS-Ua (U-7, Review Befund 2): fest nur ohne eingesetzten KI-Inhalt und ohne Modul-Blöcke —
    # ein Block kann einen Entwurf der KI zeigen. Ein Etikett zu viel ist hinnehmbar.
    fest = not aus.ki_inhalt and not aus.bloecke
    gespeichert = {**debug.model_dump(), DEBUG_KEY: fuer_den_debug_block(aus.bloecke),
                   **({FESTER_TEXT_KEY: True} if fest else {})}
    if not (anhaengen and await an_letzte_antwort_anhaengen(session, req.session_id, text,
                                                            gespeichert)):
        await save_message(session, req.session_id, "assistant", text, debug=gespeichert)
    # Paket A2b: hält der Lauf am ``agent``-Schritt, steht „Weiter im Ablauf“ darunter.
    knoepfe = ([ki_schritt.knopf(ablauf.id, resolve_locale(req.environment.locale))]
               if aus.lauf.get("status") == treiber.WARTET_KI else [])
    if knoepfe and (start := ki_schritt.start_knopf(
            ablauf, str(aus.lauf.get("schritt")), resolve_locale(req.environment.locale))):
        # TW-3: beim Eintritt in den KI-Schritt zuerst der Startknopf (sein Text geht an die KI)
        knoepfe.insert(0, start)
    if aus.lauf.get("status") == treiber.WARTET_AUFTRAG:
        from boerdi.services.ablauf import auftrag_zug

        # Paket K7: an einem gesperrten Schritt dazu „Später weitermachen“
        knoepfe = auftrag_zug.knoepfe(ablauf.id, resolve_locale(req.environment.locale),
                                      spaeter=auftrag_zug.sperrt(ablauf, aus.lauf))
    if aus.lauf.get("status") == treiber.WARTET_FREIGABE:
        from boerdi.services.ablauf import freigabe_zug

        # H-Review (Befund 6): am Schritt eines Werkzeugs nur im Ablauf dazu „In WLO behalten“
        wartend = next((s for s in ablauf.schritte if s.id == aus.lauf.get("schritt")), None)
        knoepfe = freigabe_zug.knoepfe(ablauf.id, resolve_locale(req.environment.locale),
                                       vorgelegt=aus.freigabe is not None,
                                       abnahme=entities.get("_pending_write"),
                                       werkzeug=wartend.werkzeug if wartend else None,
                                       freigabe_id=aus.lauf.get("freigabe_id"))
        if aus.auftrag_freigabe is not None:
            knoepfe = []        # Paket N4: „Freigeben“ und „Abbrechen“ stehen in der Box
    if aus.lauf.get("status") == treiber.WARTET_WAHL:
        # AS-3a: die Schnellantworten des Schritts als Chips
        from boerdi.services.ablauf import wahl_zug

        knoepfe = wahl_zug.knoepfe(ablauf.id, aus.wahl)
    if aus.lauf.get("status") in ("fertig", "fehler", "abgebrochen"):
        # Querschnitts-Review 2026-11-06 (Review Q3, Befund 4): der Einstieg zu „neues Vorhaben“
        # und „Arbeitsstand löschen“ — ``__action__``-Knöpfe schreibt das Modell nicht. WF-1 (L8):
        # nur, wenn der Ablauf einen Arbeitsstand erzeugt — eine Führung hat keinen.
        from boerdi.services import vorgang_aktion

        knoepfe = (vorgang_aktion.knoepfe(resolve_locale(req.environment.locale))
                   if hat_arbeitsstand(ablauf) else [])
        if ausgestiegen:
            # Querschnitts-Review TW, Befund 14: nach „Ohne Ablauf“ der Weg zurück, nicht
            # „Neues Vorhaben“ (die Marke steht schon, oben vor dem Speichern)
            knoepfe = [doch_knopf(ablauf.id, resolve_locale(req.environment.locale))]
    if aus.navigation:
        # AS-7a (F-2): die Wege der ``seite``-Schritte — vorn, auch wenn es danach weiterging
        from boerdi.services.ablauf import seite_zug

        knoepfe = [*dict.fromkeys(seite_zug.knopf(n) for n in aus.navigation), *knoepfe]
    # Ohne Block kein ``ui`` (``None`` nähme ``ChatResponse`` nicht an — ein Lauf aus Nachricht und
    # Ende scheiterte daran seit A1).
    return ChatResponse(session_id=req.session_id, content=text, debug=debug,
                        quick_replies=knoepfe,
                        ui=UiInfo(ui_bloecke=list(aus.bloecke), fester_text=fest))


async def nur_text(session: Any, req: ChatRequest, schluessel: str,
                   entities: dict[str, Any] | None = None) -> ChatResponse:
    """Ein Hinweis als Antwort. Mit ``entities`` werden sie festgeschrieben (Querschnitts-Review
    2026-11-06, M5): frühe Antworten laufen nicht durch ``persist`` — ein hier aufgefrischter oder
    abgebrochener Verweis ginge sonst verloren, und ein veralteter Lauf hinge in der Sitzung."""
    return await fester_text(session, req, bot_text(resolve_locale(req.environment.locale),
                                                    schluessel), entities)


async def fester_text(session: Any, req: ChatRequest, text: str,
                      entities: dict[str, Any] | None = None,
                      knoepfe: list[str] | None = None) -> ChatResponse:
    """Wie :func:`nur_text`, mit einem Text der Redaktion (etwa ``kein_treffer``, WF-2) und
    Chips."""
    if entities is not None:
        await update_session(session, req.session_id, entities=entities)
    await save_message(session, req.session_id, "assistant", text, debug={FESTER_TEXT_KEY: True})
    return ChatResponse(session_id=req.session_id, content=text, quick_replies=knoepfe or [],
                        ui=UiInfo(fester_text=True))


def verweis_auffrischen(entities: dict[str, Any], v: Any, aufrufer: str) -> None:
    """Der Verweis nach dem Stand des Vorgangs — eine zweite Sitzung derselben Person kann den Lauf
    weitergeschoben haben (M5); ohne Vorgang fällt der eigene Verweis weg. Der einer anderen Person
    (abgemeldet) bleibt verborgen stehen, wie im Preflight (``arbeitsstand.auffrischen``)."""
    if v is not None:
        entities[arbeitsstand.VERWEIS] = arbeitsstand.verweis_fuer(v, aufrufer)
    else:
        arbeitsstand.verweis_weg(entities, aufrufer)


async def frei(session: Any) -> None:
    """Querschnitts-Review M7 (Audit H-5): keine offene Lese-Transaktion über Netzaufrufe."""
    await verbindung_freigeben(session)


async def rechne(session: Any, ablauf: AblaufArea,
                 aufruf: Awaitable[treiber.Ausgabe | None]) -> treiber.Ausgabe | None:
    """Den Treiber rufen — ein unerwarteter Fehler endet als Hinweis statt als 500. Vorher geht die
    Verbindung frei: der Treiber ruft MCP-Werkzeuge, Dienste und die b-api (M7)."""
    await frei(session)
    try:
        return await aufruf
    except Exception as fehler:  # noqa: BLE001 — der Zug endet mit Hinweis, der Lauf bleibt stehen
        logger.warning("Ablauf %s: Treiber fehlgeschlagen (%s)", ablauf.id, type(fehler).__name__)
        return None


def bei_der_b_api_abbrechen(*job_ids: str | None) -> None:
    """Der Auftrag gilt hier nicht mehr — die B-API soll ihn auch beenden (Kosten, Grenze von 20
    offenen Jobs je Schlüssel). Nur mit dem Schlüssel der Person: mit ``B_API_KEY`` wäre der Job
    fremd (404). Im Hintergrund, ohne zu warten oder zu werfen.

    Erst NACH dem Festschreiben aufrufen (Review Job-Vertrag, Befund 1): ein Abbruch vor einem
    Konflikt-Rollback beendete einen Auftrag, auf den der Lauf eines anderen Zuges noch wartet.

    Paket D (E4): mit Delegations-Token keine Task nach der Anfrage — das Token endet mit ihr. Der
    Auftrag läuft im Repository zu Ende. Einen Auftrag des MCP beendet :func:`auftraege_beenden`
    im Zug (Paket K4) — hier wird er übergangen."""
    from boerdi.services.auftraege import client, mcp_starter
    from boerdi.services.llm_auth import hat_zug_schluessel, zug_art

    # Paket K4: einen Auftrag des MCP beendet :func:`auftraege_beenden` im Zug
    job_ids = tuple(j for j in job_ids if not mcp_starter.ist_mcp(j))
    if not hat_zug_schluessel():
        return
    if zug_art() == "delegation":
        logger.info("Auftrag läuft im Repository zu Ende (Delegation: kein Abbruch im Hintergrund)")
        return
    for job_id in job_ids:
        if job_id:
            client.abbrechen_im_hintergrund(job_id)


#: Paket K4: Ausgang eines Abbruchs über den MCP, schlimmster zuerst.
_AUSGAENGE: Final = ("weiter", "offen", "beendet")
#: Paket K4, Review A5: der Satz hinter einer Antwort, die nebenbei einen Auftrag beendete.
_AUSGANG_SATZ: Final = {"offen": "action.vorgang.auftragUnklar",
                        "weiter": "action.vorgang.auftragLaeuftWeiter"}


def auftrag_satz(ausgang: str, lang: str) -> str | None:
    """Review A5: blieb offen, ob der Auftrag endete (``offen``), oder läuft er weiter
    (``weiter``), der Satz dazu — sonst ``None``."""
    schluessel = _AUSGANG_SATZ.get(ausgang)
    return bot_text(lang, schluessel) if schluessel else None


async def auftraege_beenden(*job_ids: str | None) -> str:
    """Paket K4 (Plan 2026-11-17, E2/E4): Aufträge, die hier nicht mehr gelten, auch beim Träger
    beenden — nach dem Festschreiben aufrufen (wie :func:`bei_der_b_api_abbrechen`).

    Einen Auftrag des MCP bricht ``wlo_cancel_flow`` **im Zug** ab (kein Hintergrund: Anmeldung und
    Token gelten nur während der Anfrage); die übrigen gehen den alten Weg der b-api. Zurück kommt
    der Ausgang der MCP-Aufträge: ``""`` (keiner), ``beendet`` (abgebrochen oder schon fertig),
    ``offen`` (keine Antwort, ``outcomeOpen``, unbekannt — „Stand unklar“) oder ``weiter`` (konnte
    nicht abbrechen: ohne Anmeldung, Werkzeug gerade nicht da, abgewiesen)."""
    from boerdi.services.auftraege import mcp_starter
    from boerdi.services.auftraege.client import AuftragFehler
    from boerdi.services.mcp.auth import has_personal_auth

    ueber_mcp = [j for j in job_ids if j and mcp_starter.ist_mcp(j)]
    if andere := [j for j in job_ids if j and not mcp_starter.ist_mcp(j)]:
        bei_der_b_api_abbrechen(*andere)
    ausgaenge: set[str] = set()
    for job_id in ueber_mcp:
        if mcp_starter.ist_offen(job_id):
            ausgaenge.add("offen")              # Start ohne Antwort: es gibt keine jobId
            continue
        if not has_personal_auth():
            ausgaenge.add("weiter")
            continue
        try:
            await mcp_starter.abbrechen(job_id)
            ausgaenge.add("beendet")
        except AuftragFehler as fehler:
            logger.info("Auftrag beim MCP nicht abgebrochen (%s)", fehler.grund)
            ausgaenge.add("offen" if fehler.grund in ("offen", "job_unbekannt") else "weiter")
    return next((a for a in _AUSGAENGE if a in ausgaenge), "")


async def abbrechen(session: Any, v: Any, lauf: dict[str, Any], entities: dict[str, Any],
                    aufrufer: str, *, bei_der_b_api: bool = True,
                    session_id: str | None = None) -> str | None:
    """Ein wartender Lauf, dessen Ablauf aus ist oder dessen Schritte sich änderten (Befund 5) —
    oder den die Person abbricht (K2b). Ohne ``bei_der_b_api`` (der Schlüssel wurde gerade
    abgewiesen) kein DELETE hinterher. ``None`` bei einem Konflikt (nichts geändert), sonst der
    Ausgang beim Träger (Paket K4, :func:`auftraege_beenden`; ``"ok"`` ohne Auftrag über den MCP)
    — nie leer, ``if not await abbrechen(…)`` prüft auf den Konflikt. Mit ``session_id`` (ein
    Abbruch der Person) gilt E-F wie bei :func:`festhalten`: ein Lauf, der in einem anderen
    Gespräch wartet, ist ein Konflikt."""
    if session_id and not gehoert_hierher(v, session_id):
        logger.warning("Ablauf: Lauf wartet in einem anderen Gespräch — nicht abgebrochen")
        return None
    job_id = None
    try:
        if lauf.get("status") == treiber.WARTET_AUFTRAG:
            # Review K1a, Befund 9: sein Auftrag gilt nicht mehr als offen.
            from boerdi.services.auftraege import ablage

            if (offen := await ablage.offen(session, v.id)) is not None:
                await ablage.abschliessen(session, offen, "abgebrochen")
                job_id = offen.job_id
        v = await vorgaenge.lauf_setzen(session, v, {**lauf, "status": "abgebrochen",
                                                     "offener_block": None},
                                        status="aktiv", tage=arbeitsstand.tage())
        await session.commit()
    except vorgaenge.VorgangKonflikt:
        await session.rollback()
        return None
    ausgang = await auftraege_beenden(job_id) if bei_der_b_api else ""
    logger.info("Ablauf %s: wartender Lauf abgebrochen", lauf.get("ablauf"))
    entities[arbeitsstand.VERWEIS] = arbeitsstand.verweis_fuer(v, aufrufer)
    # Review N4 (NIT): eine offene Freigabe-Box gehört zum abgebrochenen Lauf — weg damit
    entities.pop("_auftrag_freigabe", None)
    return ausgang or "ok"
