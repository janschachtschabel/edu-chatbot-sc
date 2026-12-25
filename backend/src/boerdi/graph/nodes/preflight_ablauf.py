"""Abläufe im Preflight (aus ``preflight`` gelöst, Querschnitts-Review 2026-11-06, Q4) —
verhaltensgleich: welcher Auslöser ohne Knopf greift (:func:`bestimmen`, vor der
Sicherheitsprüfung) und die Antwort der Ablauf-, Auftrags- und Vorgangs-Aktionen
(:func:`antwort`, danach).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from boerdi.api.schemas import ChatResponse
from boerdi.domain.hintergrund_zug import ist_hintergrund_anfrage
from boerdi.graph.state import TurnContext
from boerdi.i18n import resolve_locale
from boerdi.services import plan_fortsetzen, vorgang_aktion
from boerdi.services.ablauf import (
    abbruch_zug,
    auftrag_freigabe_zug,
    auftrag_spaeter,
    auftrag_zug,
    freigabe_zug,
    gliederung_loeschen,
    ki_schritt,
    seite_zug,
    wahl_zug,
    wendung_zug,
)
from boerdi.services.ablauf import zug as ablauf_zug

#: Was ein gesperrter Lauf (K2b, ``warten: gesperrt``) durchlässt — alles andere bekommt den
#: Hinweis.
_IM_GESPERRTEN_LAUF: frozenset[str] = frozenset({
    auftrag_zug.AKTION, auftrag_zug.AKTION_ABBRECHEN, auftrag_zug.AKTION_SPAETER,
    vorgang_aktion.AKTION_NEU, vorgang_aktion.AKTION_LOESCHEN,
    abbruch_zug.AKTION,
    # Review UE-E, Gegenprüfung: ein zweiter Klick auf die Freigabe-Box sagt auch hier, was aus der
    # ersten Entscheidung wurde — er startet und stoppt nichts (die Freigabe ist verbraucht)
    *auftrag_freigabe_zug.AKTIONEN,
})


@dataclass(frozen=True)
class Ausloeser:
    im_lauf: bool
    per_modul: Any
    per_text: Any
    #: K2b: die Kennung des Ablaufs, dessen wartender Auftragsschritt die Eingabe sperrt.
    gesperrt: str | None = None
    #: AS-3a: getippter Text ist die Antwort am wartenden Schritt (gleich einem Label oder
    #: ``freitext``).
    freitext: bool = False
    #: Review 16.11. (Führung wie Tour, M1): eine Wendung des Ablaufs, der an einem
    #: ``seite``-Schritt wartet — der Schritt wird erneut gezeigt.
    wiederholen: bool = False
    #: Plan 2026-11-16, Durchtest TG-7 (M1b): die Person übernimmt den Entwurf eines wartenden
    #: KI-Schritts (seine ``ausgabe``) — der Lauf geht ohne weiteren KI-Zug weiter.
    uebernahme: bool = False
    #: Durchtest Paket K (19.11.): eine Wendung (dieser Ablauf) an einer wartenden Frage — nie
    #: still die Antwort (``wendung_zug.wendung_trifft``).
    wendung: Any = None
    #: Plan 2026-11-20, G2c; seit Plan 2026-12-11 jeder Startchip (Begrüßung, Seiten-Pill): startet
    #: diesen Ablauf wie sein Knopf (``zug.startchip``).
    startchip: Any = None

    @property
    def irgendeiner(self) -> bool:
        return bool(self.im_lauf or self.per_modul or self.per_text
                    or self.gesperrt or self.freitext or self.wiederholen or self.uebernahme
                    or self.wendung is not None or self.startchip is not None)


def abgewiesen(aktion: str | None, gesperrt: str | None) -> bool:
    """Bekommt dieser Zug im gesperrten Lauf nur den Hinweis? (getippt, Modul-Antwort, andere
    Knöpfe — nicht die Auftrags- und Vorgangs-Aktionen)."""
    return gesperrt is not None and aktion not in _IM_GESPERRTEN_LAUF


@dataclass(frozen=True)
class Antwort:
    """Eine Aktion dieses Moduls hat geantwortet (``antwort`` kann ``None`` sein: ``fortsetzen``
    ohne offenen Block)."""
    antwort: ChatResponse | None


def text_chip_als_text(ctx: TurnContext) -> None:
    """G2a (Review G2, MAJOR 1): ein Chip, der wie getippt zählt, wird erst im Vorlauf Text — nur
    an der wartenden Frage dieser Sitzung, zu der er gehört; ``ctx.req`` gilt danach für den Rest
    des Zugs. Sonst bleibt er eine Wahl und bekommt „gilt nicht mehr“ (``wahl_zug.waehlen``).
    Ein eigener Schritt vor ``bestimmen`` (Review G2, NIT 6), damit niemand die alte Anfrage
    weiterreicht."""
    if wahl_zug.text_chip_gilt(ctx.req, ctx.session_state):
        ctx.req = ctx.req.model_copy(update={"action": None, "action_params": {}})


async def bestimmen(ctx: TurnContext, session: AsyncSession) -> Ausloeser:
    req = ctx.req
    # Plan 2026-11-16, TG-2: die Ordner-Aktion aus ``ui_upload`` (Entwurf ohne LLM, U3-1b) ist
    # entfallen; eine alte Antwort ``ordner_als_entwurf`` ist nach der Prüfung schon ``erfasst``.
    # Paket A1: eine Antwort auf den offenen Block eines Laufs setzt den Ablauf fort (ohne KI) —
    # zuerst geprüft, auch für den Ordner-Knopf von ui_upload (Review A1, Befund 1).
    im_lauf = (not req.action and ctx.ui_antwort is not None
               and await ablauf_zug.wartet_auf(session, req.session_id, ctx.session_state,
                                               ctx.ui_antwort))
    # Plan 2026-11-16, Durchtest TG-7 (M1b): „Übernehmen“ am Entwurf eines wartenden KI-Schritts
    uebernahme = (not req.action and ctx.ui_antwort is not None and not im_lauf
                  and ki_schritt.uebernimmt(ctx.session_state, req.session_id,
                                            ctx.ui_antwort) is not None)
    # Paket A2a: Auslöser ohne Knopf — eine Modul-Antwort oder eine Wendung in einer getippten
    # Nachricht.
    # Nicht, solange ein Lauf wartet (Review A2b, Befund 2): eine Modul-Antwort im agent-Schritt
    # ersetzte ihn sonst still.
    # Review TW-4, Befund 2: der eben abgelehnte Ablauf startet nicht wieder von selbst
    abgelehnt = ablauf_zug.abgelehnt(req.session_id, ctx.session_state)
    # G2c: ein Druck auf einen Startchip ist kein getippter Text — er startet wie ein Knopf
    startchip = ablauf_zug.startchip(req)
    per_modul = (ablauf_zug.modul_ausloeser(ctx.ui_antwort, ohne=abgelehnt)
                 if not req.action and not im_lauf and ctx.ui_antwort is not None
                 and not ablauf_zug.lauf_wartet(req.session_id, ctx.session_state) else None)
    # Review A2a, Befund 1: getippter Text während eines wartenden Laufs ist ein gewöhnlicher Zug
    # (F1) — eine Wendung ersetzte sonst still den Lauf.
    per_text = (ablauf_zug.text_ausloeser(req.message, ohne=abgelehnt)
                if not req.action and ctx.ui_antwort is None and startchip is None
                and not ablauf_zug.lauf_wartet(req.session_id, ctx.session_state) else None)
    # Paket K2b: ein Zug der Person (kein Kontext-Ping, kein Tour-Tick) im gesperrten Lauf.
    gesperrt = None
    if not ist_hintergrund_anfrage(req.environment):
        auftrag_zug.sperre_aufraeumen(req.session_id, ctx.session_state)
        gesperrt = auftrag_zug.gesperrt(req.session_id, ctx.session_state)
    # Paket AS-3a: getippter Text (kein Knopf, keine Modul-Antwort, kein Hintergrund-Zug) an einem
    # wartenden Schritt — gleich einem Label oder als Freitext — ist die Antwort, durch dieselbe
    # Sicherheitsprüfung. Vorher ein Lauf aufräumen, der nicht mehr kann (Review, Befund 3).
    getippt = (not req.action and ctx.ui_antwort is None and bool((req.message or "").strip())
               and not ist_hintergrund_anfrage(req.environment) and startchip is None)
    if getippt:
        await wahl_zug.aufraeumen(session, req.session_id, ctx.session_state)
    lang = resolve_locale(req.environment.locale)
    # Durchtest Paket K (19.11.): eine Wendung an einer wartenden Frage ist nicht deren Antwort —
    # auch nicht als Freitext (damals übernahm eine neue Sitzung still den offenen Lauf, die Wendung
    # wurde ``zweck``; seit Entscheid E-F, Plan 2026-11-20, übernimmt sie keinen mehr)
    wendung = (wendung_zug.wendung_trifft(req.session_id, ctx.session_state, req.message, lang,
                                       ohne=abgelehnt) if getippt else None)
    freitext = (getippt and wendung is None
                and wahl_zug.nimmt_getippt(req.session_id, ctx.session_state, req.message, lang))
    wiederholen = (getippt and not freitext and wendung is None
                   and seite_zug.wiederholt(req.session_id, ctx.session_state, req.message))
    # Zweites Review WF, Befund M1: nimmt der wartende Schritt den Text nicht, endet ein Ablauf mit
    # ``endet_bei_text`` still — der Zug geht den gewöhnlichen Weg (wie die eingebaute Tour)
    if getippt and not freitext and not wiederholen and wendung is None:
        await wahl_zug.still_beenden(session, req.session_id, ctx.session_state)
    return Ausloeser(bool(im_lauf), per_modul, per_text, gesperrt, freitext,
                     bool(wiederholen), uebernahme, wendung, startchip)


async def antwort(ctx: TurnContext, session: AsyncSession, a: Ausloeser,
                  gesperrt: Iterable[str]) -> Antwort | None:
    """Die Antwort einer Ablauf-, Auftrags- oder Vorgangs-Aktion — ``None``, wenn keine gemeint
    ist. Die Sperren der Sicherheitsprüfung gelten auch für die Schritte (Review A1, Befund 2)."""
    req, state = ctx.req, ctx.session_state
    gesperrt = list(gesperrt)
    if abgewiesen(req.action, a.gesperrt):
        return Antwort(await auftrag_zug.gesperrt_antwort(session, req, a.gesperrt or ""))
    if req.action == auftrag_zug.AKTION_ABBRECHEN:
        return Antwort(await auftrag_zug.abbrechen(session, req, state))
    if req.action == auftrag_zug.AKTION_SPAETER:
        return Antwort(await auftrag_spaeter.spaeter(session, req, state))
    if req.action == abbruch_zug.AKTION:
        return Antwort(await abbruch_zug.abbrechen(session, req, state))
    if a.startchip is not None:
        # G2c: wie der Knopf des Ablaufs; wartet ein anderer, erst die Rückfrage (Review G2, M2).
        # Vor ``AKTION``: der Startchip IST diese Direktaktion, nur mit ``chip: true``.
        return Antwort(await ablauf_zug.per_startchip(session, req, state, a.startchip,
                                                      blocked_tools=gesperrt))
    if req.action == ablauf_zug.AKTION:
        return Antwort(await ablauf_zug.starten(session, req, state, blocked_tools=gesperrt))
    if req.action == auftrag_zug.AKTION:
        return Antwort(await auftrag_zug.pruefen(session, req, state, blocked_tools=gesperrt))
    if req.action == vorgang_aktion.AKTION_NEU:
        return Antwort(await vorgang_aktion.neu(session, req, state))
    if req.action == vorgang_aktion.AKTION_LOESCHEN:
        return Antwort(await vorgang_aktion.loeschen(session, req, state))
    if req.action == freigabe_zug.AKTION_ERNEUT:
        return Antwort(await freigabe_zug.erneut(session, req, state, blocked_tools=gesperrt))
    if req.action == freigabe_zug.AKTION_ABBRECHEN:
        return Antwort(await freigabe_zug.abbrechen(session, req, state))
    if req.action == freigabe_zug.AKTION_BEHALTEN:
        # H-Review (Plan 2026-11-20, Befund 6): „In WLO behalten“ am wartenden Löschschritt
        return Antwort(await freigabe_zug.behalten(session, req, state, blocked_tools=gesperrt))
    if req.action == auftrag_freigabe_zug.AKTION_FREIGEBEN:
        return Antwort(await auftrag_freigabe_zug.freigeben(session, req, state,
                                                           blocked_tools=gesperrt))
    if req.action == auftrag_freigabe_zug.AKTION_VERWERFEN:
        return Antwort(await auftrag_freigabe_zug.verwerfen(session, req, state,
                                                           blocked_tools=gesperrt))
    if req.action == plan_fortsetzen.AKTION:
        # Paket S4: gehörte der Plan zu einem Lauf, geht der weiter, wenn der Plan fertig ist
        vorher = (state.get("entities") or {}).get(plan_fortsetzen.KEY)
        # Plan 2026-11-20, Paket H: auch die Fortsetzung löscht — nur mit der Bindung an den Lauf
        # (H-Review, Befund 2: ohne sie wird nicht fortgesetzt, der Plan bleibt)
        antwort_plan = await gliederung_loeschen.mit_erlaubnis(
            session, req, state, vorher,
            lambda: plan_fortsetzen.weiter(session, req, state, blocked_tools=gesperrt),
            plan=True)
        return Antwort(await freigabe_zug.nach_plan(session, req, state, vorher, antwort_plan,
                                                    blocked_tools=gesperrt))
    if req.action == wahl_zug.AKTION:
        return Antwort(await wahl_zug.waehlen(session, req, state, blocked_tools=gesperrt))
    if a.wendung is not None:
        # Durchtest Paket K: ``None`` — der Lauf wartet nicht mehr an der Frage
        return Antwort(await wendung_zug.wendung_beantworten(session, req, state,
                                                             a.wendung))
    if a.freitext:
        # ``None``: der Lauf wartet nicht mehr auf Text — der Zug geht den gewöhnlichen Weg
        return Antwort(await wahl_zug.getippt(session, req, state, blocked_tools=gesperrt))
    if a.wiederholen:
        return Antwort(await seite_zug.wiederholen(session, req, state))
    if req.action == ablauf_zug.AKTION_WEITER:
        return Antwort(await ablauf_zug.weiter_nach_ki(session, req, state,
                                                       blocked_tools=gesperrt))
    if a.uebernahme and ctx.ui_antwort is not None and (
            uebernommen := await ablauf_zug.nach_uebernahme(session, req, state, ctx.ui_antwort,
                                                            blocked_tools=gesperrt)) is not None:
        # Durchtest TG-7, M1b: ``None`` — der Lauf wartet nicht mehr dort, der Zug geht weiter
        return Antwort(uebernommen)
    if a.per_modul is not None and ctx.ui_antwort is not None:
        return Antwort(await ablauf_zug.per_modul_starten(
            session, req, state, ctx.ui_antwort, a.per_modul, blocked_tools=gesperrt))
    if a.per_text is not None:
        return Antwort(await ablauf_zug.starten_mit(session, req, state, a.per_text,
                                                    blocked_tools=gesperrt))
    if a.im_lauf and ctx.ui_antwort is not None:
        return Antwort(await ablauf_zug.fortsetzen(session, req, state, ctx.ui_antwort,
                                                   blocked_tools=gesperrt))
    return None
