"""Preflight node — rate-limit guard + direct-action safety-dispatch (P4-2b, R2).

Port of ALT ``chat_pipeline_phases._run_preflight_guards``, in ALT's order.

**First the config-driven throttle (C6).** Every turn — action or not — is
counted against the ``rate_limits`` windows from the safety config; over the
limit the node answers with the editor's text and records the one safety event
that can move the ``rate_limited`` counter. Sitting in the graph rather than in
the endpoint gives both ``/api/chat`` and ``/api/chat/stream`` the same brake
from one place. The counter itself lives in ``services/rate_limits``.

**Then the direct actions.** When ``req.action`` is one of them
(browse_collection / generate_learning_path / curate_collection), the node
screens the concatenated user text through the same safety gate the regular flow
uses, blocks a high-risk request (persisted + logged), and otherwise dispatches
to the R5 handler — the result becomes ``ctx.early_response`` and the graph skips
assess/route/respond. Any other action (or none) leaves ``early_response`` None
so the turn continues.

**Neu über ALT hinaus: die Schreib-Abnahme (S5).** Steht aus einem früheren Zug
eine bestätigungspflichtige Änderung offen und stimmt der Mensch ihr glatt zu,
wird sie hier ausgeführt — mit Werkzeug, Argumenten und Schlüssel aus dem
Merkposten, ohne Klassifikator und ohne Modell. Sie steht hier und nicht bei den
Aktionen oben, weil sie über eine gewöhnliche Nachricht kommt („ja") und nicht
über ``req.action``. Warum sie den normalen Weg nicht überleben konnte, steht in
``services/write_approval``.

**Neu über ALT hinaus: ``show_content_text`` (M17).** Die Volltext-Aktion des
neuen MCP-Servers gehört hierher und nicht in ein Antwort-Muster — sie muss den
Text unverändert ausliefern (``services/content_text_action``, Begründung dort).
Damit sie das Sicherheits-Gate nicht umgeht, steht sie in derselben Menge wie
die drei ALT-Aktionen.

**Two brakes, on purpose.** The slowapi decorator on the endpoints
(``api/ratelimit.py``, P1-4) is the outer, deployment-tuned guard: one per-IP
limit, answered with HTTP 429 before the graph even starts. The one here is the
inner, editorially-tuned courtesy brake with per-session windows and a friendly
bubble. Neither replaces the other — the outer one protects the process, the
inner one is what the editorial team can shape.

DI (Regel 3): ``session`` is injected — the graph-build (P4-6) binds the request
session, mirroring how ``assess`` injects ``memory_fetch``. Deviation over ALT:
the high-risk log passes the ``SafetyDecision`` object (not ``model_dump()``);
``log_safety_event`` reads it via ``_field`` (R3b), which fixes ALT's silent
getattr-on-dict default. Tests patch the boundaries on THIS module — except the Ablauf,
Auftrag and Vorgang dispatch, which lives in ``preflight_ablauf`` (Q4): patch those on the
service modules (``ablauf_zug``, ``auftrag_zug``, ``vorgang_aktion``) instead.
"""

from __future__ import annotations

import logging

from sqlalchemy.ext.asyncio import AsyncSession

from boerdi.api.schemas import ChatResponse, DebugInfo
from boerdi.graph.nodes import preflight_ablauf
from boerdi.graph.state import TurnContext
from boerdi.i18n import bot_text, resolve_locale
from boerdi.obs.quality_events import log_safety_event
from boerdi.services import (
    abnahme_chip_zug,
    abnahme_hinweis,
    arbeitsstand,
    plan_fortsetzen,
    vorgang_aktion,
)
from boerdi.services.ablauf import (
    abbruch_zug,
    auftrag_freigabe_zug,
    auftrag_zug,
    freigabe_zug,
    gliederung_loeschen,
    wahl_zug,
)
from boerdi.services.ablauf import zug as ablauf_zug
from boerdi.services.content_text_action import _handle_show_content_text
from boerdi.services.db_sessions import save_message
from boerdi.services.direct_actions import (
    _direct_action_safety_text,
    _handle_browse_collection,
    _handle_curate_collection,
    _handle_generate_learning_path,
)
from boerdi.services.rate_limits import check_rate_limit
from boerdi.services.safety import assess_safety
from boerdi.services.safety.service import (
    NAMEN_KRISE,
    namen_pruefung,
    regex_rueckfall,
    sperrt_ohne_moderation,
)
from boerdi.services.strukturentwurf_aktion import handle_edit_collection_as_draft
from boerdi.services.strukturentwurf_redaktion import AKTION as REDAKTION_AKTION
from boerdi.services.strukturentwurf_redaktion import handle_apply_collection_tree
from boerdi.services.themenbaum_aktion import handle_show_collection_tree
from boerdi.services.turn_quality import log_turn_quality
from boerdi.services.ui_antwort import frage_wieder_oeffnen
from boerdi.services.write_approval import chip_kennung, redeem_write_approval
from boerdi.ui_module.antwort import protokoll_text, sicherheits_teile

logger = logging.getLogger(__name__)

_DIRECT_ACTIONS = {
    "browse_collection",
    "generate_learning_path",
    "curate_collection",
    "show_content_text",
    # Paket U1-e: „Unterthemen öffnen“ im Themenbaum — ohne KI, durch dieselbe Prüfung.
    "show_collection_tree",
    # Paket U2: „Als Entwurf bearbeiten“ im Themenbaum — ohne KI, durch dieselbe Prüfung.
    "edit_collection_as_draft",
    # Plan 2026-12-15 (TE-3): Themenbaum aus der Bearbeitungsansicht der Redaktion — ohne KI.
    REDAKTION_AKTION,
    # Paket A1: einen Ablauf aus dem Katalog starten (Knopf, Seite) — ohne KI, gleiche Prüfung.
    ablauf_zug.AKTION,
    # Paket A2b: „Weiter im Ablauf“ am agent-Schritt.
    ablauf_zug.AKTION_WEITER,
    # Paket K1a: „Stand prüfen“ am auftrag-Schritt (b-api-Auftrag).
    auftrag_zug.AKTION,
    # Paket AS-3a: eine Schnellantwort am wartenden Schritt eines Laufs.
    wahl_zug.AKTION,
    # Paket K2b: „Auftrag abbrechen“ (mit Rückfrage).
    auftrag_zug.AKTION_ABBRECHEN,
    # Paket K7: „Später weitermachen“ am gesperrten Auftragsschritt.
    auftrag_zug.AKTION_SPAETER,
    # Querschnitts-Review 2026-11-06 (M6, Datenschutz): neues Vorhaben, Arbeitsstand löschen.
    vorgang_aktion.AKTION_NEU,
    vorgang_aktion.AKTION_LOESCHEN,
    # Paket M5: einen bestätigten Plan (Sammlungsbaum, Massen-Aufnahme) fortsetzen.
    plan_fortsetzen.AKTION,
    # Paket S: am Freigabe-Schritt „Vorschau erneut zeigen“ und „Ablauf abbrechen“.
    freigabe_zug.AKTION_ERNEUT,
    freigabe_zug.AKTION_ABBRECHEN,
    # H-Review (Plan 2026-11-20, Befund 6): „In WLO behalten“ am wartenden Löschschritt.
    freigabe_zug.AKTION_BEHALTEN,
    # Paket N4: „Freigeben“ und „Abbrechen“ in der Freigabe-Box eines schreibenden Auftrags.
    *auftrag_freigabe_zug.AKTIONEN,
    # Paket AS-Ua: „Abbrechen“ in der Ablauf-Leiste (mit Rückfrage).
    abbruch_zug.AKTION,
}


#: Paket R2-g (Entscheid R-E3): Steuer-Aktionen, deren Parameter nur Kennungen und Wahrheitswerte
#: tragen — kein Text der Person. Ohne Moderation (``MODERATION_FAILURE_MODE=closed``) laufen sie
#: trotzdem; sonst säße die Person fest. „Weiter“, eine Wahl oder ein Start führen zur KI bzw.
#: tragen Freitext und bleiben gesperrt.
_STEUER_OHNE_TEXT = frozenset({
    auftrag_zug.AKTION, auftrag_zug.AKTION_ABBRECHEN, auftrag_zug.AKTION_SPAETER,
    abbruch_zug.AKTION, freigabe_zug.AKTION_ABBRECHEN, freigabe_zug.AKTION_ERNEUT,
    freigabe_zug.AKTION_BEHALTEN,
    vorgang_aktion.AKTION_NEU, vorgang_aktion.AKTION_LOESCHEN, *auftrag_freigabe_zug.AKTIONEN,
})


async def preflight(ctx: TurnContext, session: AsyncSession) -> TurnContext:
    """Throttle, then screen + dispatch direct actions; set ``ctx.early_response``.

    The rate-limit check runs for EVERY turn (ALT's order), so a caller cannot
    walk around the brake by sending a direct action. Direct actions skip the
    pattern engine but MUST still pass the same safety gate as the standard flow.
    Turns that are neither throttled nor a direct action fall straight through
    (``early_response`` stays None).
    """
    req = ctx.req
    # Einmal je Zug aufgelöst: beide Texte dieses Knotens (Drosselung und
    # Sicherheits-Block) brauchen dieselbe Sprache.
    lang = resolve_locale(getattr(req.environment, "locale", None))

    verdict = await check_rate_limit(req.session_id, ctx.client_ip, lang)
    if not verdict.allowed:
        # The reason travels as a decision-shaped dict (``_field`` reads dicts):
        # without it every throttled row looks identical, and an operator cannot
        # tell whether to widen the session window or the IP one.
        await log_safety_event(
            session, req.session_id, req.message,
            decision={"reasons": [f"rate_limit:{verdict.reason}"]},
            ip=ctx.client_ip, rate_limited=True,
        )
        ctx.early_response = ChatResponse(
            session_id=req.session_id,
            content=verdict.blocked_message,
            quick_replies=[],
            ui=await frage_wieder_oeffnen(session, req, ctx.session_state,
                                          ctx.geschlossene_frage),
        )
        return ctx

    # Querschnitts-Review 2026-11-06 (Review Q3, Befund 10): der Verweis folgt einmal je Zug dem
    # Vorgang — vor den Ablauf-Prüfungen unten, die nur ihn lesen (``lauf_wartet``, Auslöser).
    await arbeitsstand.auffrischen(session, req.session_id,
                                   ctx.session_state.setdefault("entities", {}))

    # ── S5 (2026-08-15): eine offene Schreib-Abnahme einlösen ─────────────
    # Vor dem Klassifikator, und genau darin liegt der Fix: eine Abnahme ist
    # ein bestimmter Zustand (Werkzeug, Argumente und Schlüssel liegen fertig
    # im Merkposten), keine Deutungsfrage. Ging sie in den normalen Weg, musste
    # der Klassifikator auf ein „ja" hin M18 treffen UND das Modell die
    # Argumente rekonstruieren, die es nie gesehen hat — die Schleife, die der
    # Nutzer meldete. Begründung und Grenzen: ``services/write_approval``.
    #
    # Nur ohne ``action``: ein Zug mit Direkt-Aktion beauftragt etwas anderes,
    # und ein „ja" im Textfeld daneben ist dann keine Abnahme.
    #
    # Einen Vorgang, den dieser Zug nicht bestätigen kann (Direkt-Aktion oder
    # keine glatte Zustimmung), hat schon ``setup`` verworfen — vor Tour und
    # Kontext-Gruß, die den Zug vor diesem Knoten beenden (Audit 2026-09-29,
    # Review Paket 2).
    #
    # S1 (Plan 2026-11-20): die eine Ausnahme ist der Bestätigungs-Chip — eine Direkt-Aktion mit
    # der Kennung der Vorschau, zu der er gezeigt wurde. Er geht denselben Weg wie das getippte
    # Ja; eingelöst wird nur bei passender Kennung (``write_approval``, ``domain/abnahme_chip``).
    # S1-Review (Befund 6): mit dem Zustand des Zugs — neben einer Modul-Antwort (auch einer in
    # ``setup`` verworfenen) ist es hier wie dort kein Chip-Zug
    chip_zug = chip_kennung(req, ctx.session_state) is not None
    if not req.action or chip_zug:
        # Paket 10: ein „ja“ zu einer Vorschau unter einer anderen Anmeldung —
        # erklären statt die Frage ohne Zusammenhang ans Modell zu geben.
        hinweis = await abnahme_hinweis.antwort(session, req, ctx.session_state, lang)
        if hinweis is not None:
            ctx.early_response = hinweis
            await _log_early_quality(ctx, session)
            return ctx
        # Paket S: die Abnahme eines Laufs, abgelaufen oder ohne wartenden Lauf
        nicht_mehr = await freigabe_zug.vor_einloesen(session, req, ctx.session_state)
        if nicht_mehr is not None:
            ctx.early_response = nicht_mehr
            await _log_early_quality(ctx, session)
            return ctx
        vorher = (ctx.session_state.get("entities") or {}).get("_pending_write")
        # Plan 2026-11-20, Paket H: ``wlo_delete_own_content`` geht nur hinaus, wenn die Abnahme
        # an einen wartenden Lauf gebunden ist und dessen eigene Gliederungsdateien nennt.
        # H-Review (Befund 2): steht die Bindung nicht mehr, wird gar nicht erst eingelöst — die
        # Antwort ist dann der Satz dazu, und der Lauf wartet weiter
        eingeloest = await gliederung_loeschen.mit_erlaubnis(
            session, req, ctx.session_state, vorher,
            lambda: redeem_write_approval(session, req, ctx.session_state))
        if eingeloest is not None:
            # Paket S: gehörte die Abnahme zu einem Lauf, geht er weiter (oder wartet).
            eingeloest = await freigabe_zug.nach_einloesen(session, req, ctx.session_state,
                                                           vorher, eingeloest)
        else:
            ctx.session_state.pop(freigabe_zug.ERGEBNIS, None)
        if eingeloest is not None:
            ctx.early_response = eingeloest
            await _log_early_quality(ctx, session)
            return ctx
        if chip_zug and abnahme_chip_zug.als_text(req, ctx.session_state):
            # Angaben zu groß zum Merken: einlösen kann nur die Werkzeug-Schleife — der Chip
            # zählt ab hier wie das getippte Ja (das Urteil fiel in ``setup`` an der Kennung).
            ctx.req = req.model_copy(update={"action": None, "action_params": {}})
        elif chip_zug:
            # Nichts eingelöst, nichts neu gezeigt: ein fester Satz, nie das Modell.
            ctx.early_response = await abnahme_chip_zug.gilt_nicht_mehr(
                session, req, ctx.session_state)
            await _log_early_quality(ctx, session)
            return ctx

    # Auslöser ohne Knopf: offener Block eines Laufs, Modul-Antwort, Wendung
    # (``preflight_ablauf.bestimmen``). Plan 2026-11-16, TG-2: die Ordner-Aktion („Als
    # Themenbaum-Entwurf übernehmen“, Entwurf ohne LLM) ist entfallen — eine Ordner-Antwort geht
    # den gewöhnlichen Weg, und ``persist`` übernimmt die Teile in den Vorgang.
    preflight_ablauf.text_chip_als_text(ctx)
    req = ctx.req     # G2a: ein Chip, der wie getippt zählt, ist jetzt Text
    a = await preflight_ablauf.bestimmen(ctx, session)
    if req.action not in _DIRECT_ACTIONS and not a.irgendeiner:
        return ctx

    # Querschnitts-Review 2026-11-06, M4: eine Wendung beantwortet die Nachricht — die ganze, nicht
    # nur 500 Zeichen wie bei einer Direktaktion (eine Krise dahinter bliebe sonst ungesehen).
    # K2b: im gesperrten Lauf gilt das auch für die erlaubten Knöpfe — ihre Parameter sind nur
    # Kennungen und Wahrheitswerte, die Nachricht ist die Beschriftung.
    # Review TG-3a–c, R3-1: Namen einer Auswahl nur an die Moderation — nicht an die Krisenmuster
    # und nicht ins Protokoll (``log_safety_event`` bekommt nur den freien Text).
    teile = sicherheits_teile(req.message, ctx.ui_antwort) if a.irgendeiner else None
    safety_text = teile.frei if teile is not None else _direct_action_safety_text(req)
    namen = {"nur_moderation": teile.namen} if teile is not None and teile.namen else {}
    signals = ctx.session_state.get("signal_history", [])
    # ``assess_safety`` runs the regex gate first internally and short-circuits
    # on a hard hit, so one call gives the full multi-stage gate; on failure we
    # fall back to the pure regex gate.
    try:
        decision = await assess_safety(safety_text, signals, usage_acc=ctx.usage, **namen)
    except Exception as err:
        # Nur die Art (Review Q4, älter): der Ausnahmetext kann Inhalt der Nachricht tragen.
        logger.warning("direct-action safety assess failed: %s", type(err).__name__)
        decision = regex_rueckfall(safety_text, signals)

    # Review TG-3d–f, MINOR 1: Krisen- und Drohungsmuster in den Namen einer Auswahl — Hinweis,
    # keine Sperre (Grund im Protokoll ohne Namen, Hilfsnummern an der Antwort)
    namen_grund = namen_pruefung(teile.namen) if teile is not None else None
    if namen_grund:
        decision.reasons.append(namen_grund)
        ctx.krisenhilfe = namen_grund == NAMEN_KRISE and decision.risk_level != "high"

    # Paket 18A: mit ``MODERATION_FAILURE_MODE=closed`` gilt eine Direkt-Aktion
    # ohne Moderation wie ein freier Zug (``pruefung_fehlt``) — keine Antwort.
    ohne_pruefung = (decision.risk_level != "high" and sperrt_ohne_moderation(decision)
                     and req.action not in _STEUER_OHNE_TEXT)
    # Review A2a, Befund 2: eine getippte Nachricht, die nur zufällig eine Wendung trägt, geht bei
    # hohem Risiko (Krise) oder ohne Prüfung den gewöhnlichen Weg — samt Krisenantwort M01 — statt
    # die Abweisung einer Direktaktion zu bekommen.
    # Ebenso eine getippte Nachricht im gesperrten Lauf (K2b) und ein Freitext an einem wartenden
    # Schritt (Review AS-3a, Befund 1): eine Krise bekommt ihre Antwort.
    if ((a.per_text is not None or a.gesperrt or a.freitext or a.wiederholen
         or a.wendung is not None or a.startchip is not None) and not req.action
            and (decision.risk_level == "high" or ohne_pruefung)):
        wartet = a.freitext or a.wiederholen or a.wendung is not None
        if wartet and decision.risk_level == "high":
            # Review 16.11. (Führung wie Tour, m4): wie die Tour (SF-1c) endet eine Führung bei
            # einer Krise — sonst bekäme die nächste Nachricht den festen Hilfetext der Wahl.
            await wahl_zug.still_beenden(session, req.session_id, ctx.session_state)
        if a.gesperrt and decision.risk_level == "high":
            # Zweites Review K2b, Befund 2: danach ruht die Sperre dieses Wartens — sonst bekäme
            # die Antwort auf die Krisenantwort nur den Auftrags-Hinweis.
            auftrag_zug.sperre_aussetzen(req.session_id, ctx.session_state)
        return ctx
    if decision.risk_level == "high" or ohne_pruefung:
        # Nachprüfung TG-3d–f, NIT 7: auch ohne Moderation, wenn Namen ein Muster tragen — der
        # Grund steht sonst nirgends (der Zug endet hier)
        if not ohne_pruefung or namen_grund:
            # R3-1: keine Namen einer Auswahl ins Protokoll
            await log_safety_event(
                session, req.session_id,
                protokoll_text(teile) if teile is not None else safety_text,
                decision=decision, ip=ctx.client_ip,
            )
        err_debug = DebugInfo(
            pattern=("SAFETY: moderation_unavailable" if ohne_pruefung
                     else "SAFETY: blocked_direct_action"),
            tools_called=[],
            safety=decision,
            entities={"action": str(req.action or "")},
        )
        # C1-f2b6b: die Abweisung folgt der Widget-Sprache. Sie steht direkt
        # hinter dem Sicherheits-Gate, das seit C1-f2c-a auch englische Krisen-
        # und Drohungsformulierungen erkennt — eine deutsche Abweisung darauf
        # wäre der Rest einer halben Übersetzung.
        _block_message = bot_text(
            lang, "error.moderationUnavailable" if ohne_pruefung else "error.safetyBlocked")
        try:
            await save_message(
                session, req.session_id, "assistant", _block_message,
                debug=err_debug.model_dump(),
            )
        except Exception:
            logger.warning("persisting blocked-action message failed", exc_info=True)
        ctx.early_response = ChatResponse(
            session_id=req.session_id,
            content=_block_message,
            quick_replies=[],
            debug=err_debug,
        )
        if ohne_pruefung:
            # „Versuch es noch einmal“ — dann muss die Frage noch offen sein (nie bei hohem Risiko)
            ctx.early_response.ui = await frage_wieder_oeffnen(
                session, req, ctx.session_state, ctx.geschlossene_frage)
            # Kein Sicherheitsereignis (geprüft hat niemand) — also die Auswertung.
            await _log_early_quality(ctx, session)
        return ctx

    if preflight_ablauf.abgewiesen(req.action, a.gesperrt):
        # Paket K2b: im gesperrten Lauf auch kein anderer Knopf (``preflight_ablauf.antwort``).
        gesperrt_antwort = await preflight_ablauf.antwort(ctx, session, a, decision.blocked_tools)
        ctx.early_response = gesperrt_antwort.antwort if gesperrt_antwort else None
    elif req.action == "browse_collection":
        ctx.early_response = await _handle_browse_collection(
            session, req, ctx.session_state, usage_acc=ctx.usage,
            blocked_tools=decision.blocked_tools)
    elif req.action == "generate_learning_path":
        # Der Zug-Merkposten muss mit: die Direkt-Aktion ruft dieselben
        # LLM-Generatoren wie der Hauptweg, und weil sie den Zug hier beendet,
        # gibt es danach keine Stelle mehr, die noch buchen könnte (K1b).
        ctx.early_response = await _handle_generate_learning_path(
            session, req, ctx.session_state, usage_acc=ctx.usage)
    elif req.action == "curate_collection":
        ctx.early_response = await _handle_curate_collection(
            session, req, ctx.session_state, usage_acc=ctx.usage)
    elif req.action == "show_content_text":
        ctx.early_response = await _handle_show_content_text(session, req, ctx.session_state)
    elif req.action == "show_collection_tree":
        # Review U1-e, Befund 3: die Sperren dieser Prüfung gelten auch für die Datenquelle.
        ctx.early_response = await handle_show_collection_tree(
            session, req, ctx.session_state, blocked_tools=decision.blocked_tools)
    elif req.action == "edit_collection_as_draft":
        ctx.early_response = await handle_edit_collection_as_draft(
            session, req, ctx.session_state, blocked_tools=decision.blocked_tools)
    elif req.action == REDAKTION_AKTION:
        ctx.early_response = await handle_apply_collection_tree(session, req, ctx.session_state)
    elif (ablauf := await preflight_ablauf.antwort(ctx, session, a,
                                                   decision.blocked_tools)) is not None:
        # Abläufe, Aufträge und Vorgangs-Aktionen (``preflight_ablauf.antwort``).
        ctx.early_response = ablauf.antwort
    if namen_grund and ctx.early_response is not None and teile is not None:
        # MINOR 1: endet der Zug hier, erreicht er ``safety_log`` nicht — der Grund, ohne Namen
        await log_safety_event(session, req.session_id, protokoll_text(teile),
                               decision=decision, ip=ctx.client_ip)
    await _log_early_quality(ctx, session)
    return ctx


async def _log_early_quality(ctx: TurnContext, session: AsyncSession) -> None:
    """Die Auswertungs-Zeile für einen Zug, der HIER endet (2026-08-15).

    Diese Züge erreichen den ``persist``-Knoten nie, und dort steht der einzige
    andere Aufruf — sie fehlten deshalb vollständig in der Auswertung. Gerade
    die Knopfdruck-Züge (Sammlung ansehen, Lernpfad, Volltext, Schreib-Abnahme)
    waren also unsichtbar.

    **Eine Stelle statt zehn.** Die drei Handler haben zusammen zehn
    Rückgabepunkte; den Aufruf dort einzeln zu verteilen hiesse, ihn beim
    elften zu vergessen. Der Verteiler sieht jede fertige Antwort — hier kann
    er nicht übersehen werden.

    Nur wo tatsächlich geantwortet wurde: Drosselung und Sicherheits-Block
    kehren weiter oben zurück und führen ihr eigenes *Sicherheits*-Ereignis;
    ein zweiter Datensatz daneben machte die Zählung mehrdeutig.
    """
    antwort = ctx.early_response
    if antwort is None:
        return
    await log_turn_quality(
        session, ctx.req, antwort.debug, ui_antwort=ctx.ui_antwort,
        turn_count=int(ctx.session_state.get("turn_count") or 0),
        response_length=len(antwort.content or ""),
        cards_count=len(antwort.cards or []),
        page=ctx.req.environment.page,
        device=ctx.req.environment.device,
    )
