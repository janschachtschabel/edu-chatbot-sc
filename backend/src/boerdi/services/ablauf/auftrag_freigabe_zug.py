"""Paket N4 (Plan 2026-11-19): „Freigeben“ und „Abbrechen“ an der Freigabe-Box eines Auftrags.

Nur als Direktaktion (Knopf der Box), nie über einen Text — weder der Person noch des Modells:
``ablauf_auftrag_freigeben {ablauf, id}`` und ``ablauf_auftrag_verwerfen {ablauf, id}``.

- **Freigeben** löst ein nur mit persönlicher Anmeldung und Schreibrecht, nur für denselben
  Aufrufer (``auftrag_freigabe.offen``: Muster ``caller_fingerprint``), nur für die Vorlage, auf
  die der Lauf gerade wartet (``freigabe_id``), und nie aus einem Zug der Gastseite oder mit
  Tour- oder Seiten-Signal (``write_approval.nicht_von_der_person``). Die Freigabe wird **vor**
  dem Aufruf des MCP aus der Sitzung genommen und festgeschrieben: ein zweites „Freigeben“ findet
  nichts mehr und startet keinen zweiten Job (bis zum MCP durchgerutscht, antwortet er
  ``replayed`` mit demselben Job).
- Abgelaufen (eigene Frist oder ``confirm_expired``/``confirm_mismatch`` des MCP): eine neue
  Vorschau, die Person gibt neu frei — nichts scheitert.
- **Abbrechen** startet nichts; der Lauf nimmt den Ersatzweg (``bei_fehler``) mit einem Satz.
  „Nichts überschrieben“ heißt es dabei nur, wenn für diesen Lauf an diesem Schritt nie ein Start
  hinausging (``auftrag_vermerk.kann_geschrieben_haben``).
- Ein zweiter Klick (das Widget öffnet die Box nach einem Netzfehler wieder) sagt, was aus der
  ersten Entscheidung wurde (``auftrag_vermerk``); er startet und stoppt nichts.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Final

from boerdi.api.schemas import ChatRequest, ChatResponse
from boerdi.api.schemas_ui import UiInfo
from boerdi.i18n import bot_text, resolve_locale
from boerdi.services import arbeitsstand, vorgaenge
from boerdi.services.ablauf import (
    auftrag_freigabe,
    auftrag_teile,
    auftrag_vermerk,
    auftrag_zug,
    freigabe_zug,
    seite_zug,
    treiber,
    wahl_zug,
)
from boerdi.services.ablauf import zug_basis as basis
from boerdi.services.auftraege import ablage, client
from boerdi.services.mcp import auth as mcp_auth

logger = logging.getLogger(__name__)

AKTION_FREIGEBEN: Final = "ablauf_auftrag_freigeben"
AKTION_VERWERFEN: Final = "ablauf_auftrag_verwerfen"
AKTIONEN: Final = frozenset({AKTION_FREIGEBEN, AKTION_VERWERFEN})


async def _wartender_lauf(session: Any, req: ChatRequest, entities: dict[str, Any]) -> Any:
    """Vorgang, Lauf, Ablauf und Aufrufer, wenn der Lauf auf GENAU diese Vorlage wartet (Ablauf,
    ``id`` der Direktaktion, Auftragsschritt) — sonst die Antwort des Zugs."""
    params = req.action_params or {}
    # ``stumm``: wartet der Lauf woanders, frischt ``_laden`` den Verweis auf und sagt nichts
    geladen = await freigabe_zug._laden(session, req, entities, params.get("ablauf"), stumm=True)
    if not isinstance(geladen, tuple):
        return await _nicht_mehr_offen(session, req, entities)
    v, lauf, ablauf, aufrufer = geladen
    schritt = next((s for s in ablauf.schritte if s.id == lauf.get("schritt")), None)
    if (schritt is None or schritt.typ != "auftrag" or not params.get("id")
            or lauf.get("freigabe_id") != params.get("id")):
        return await _nicht_mehr_offen(session, req, entities)
    return v, lauf, ablauf, aufrufer


def noch_offen(req: ChatRequest, entities: dict[str, Any]) -> bool:
    """Review UE-E, Gegenprüfung: ist die Freigabe, die dieser Zug entscheiden sollte, danach noch
    offen (Fehlerblase, Moderation, fehlende Anmeldung)? Dann öffnet das Widget die Box wieder.

    Ohne Anmeldung passt der Aufrufer nie (``auftrag_freigabe.offen``). Dann genügt, dass diese
    Sitzung genau diese Kennung offen hält: der Klick scheiterte an der Anmeldung, nach ihr geht er.
    Eine andere angemeldete Person erfährt nichts."""
    params = req.action_params or {}
    kennung, ablauf = params.get("id"), params.get("ablauf")
    if req.action not in AKTIONEN or not kennung:
        return False
    offen = auftrag_freigabe.offen(entities, ablauf)
    if offen is None and not mcp_auth.has_personal_auth():
        roh = entities.get(auftrag_freigabe.KEY)
        offen = roh if isinstance(roh, dict) else None
    marke = (offen or {}).get("marke") or {}
    return marke.get("id") == kennung and marke.get("ablauf") == ablauf


def _knoepfe_jetzt(session_id: str, entities: dict[str, Any], lang: str) -> list[str]:
    """Durchtest N4 (19.11.): die Chips der Stelle, an der der Lauf jetzt wartet — wie unter
    einer gewöhnlichen Antwort (``turn_assembly``)."""
    state = {"entities": entities}
    if knopf := freigabe_zug.weiter_knopf(session_id, state, lang):
        return [knopf]
    return (wahl_zug.aktuelle_knoepfe(session_id, state, lang)
            or seite_zug.aktueller_knopf(session_id, state, lang)
            or auftrag_zug.pruefen_knoepfe(session_id, state, lang))


async def _nicht_mehr_offen(session: Any, req: ChatRequest, entities: dict[str, Any]
                            ) -> ChatResponse:
    """Eine veraltete Freigabe: was aus ihr wurde (Review UE-E, Gegenprüfung;
    ``auftrag_vermerk``) und die Chips von jetzt. Startet und stoppt nichts."""
    lang = resolve_locale(req.environment.locale)
    aufrufer = arbeitsstand.aufrufer_fuer(req.session_id)
    lauf = vorgang = None
    if vw := arbeitsstand.verweis(entities, aufrufer):
        # der Verweis der Sitzung kann hinter dem Vorgang liegen — Satz und Chips gelten für jetzt
        v = await vorgaenge.lesen(session, vw["id"], aufrufer)
        if v is not None and not basis.gehoert_hierher(v, req.session_id):
            v = None
        basis.verweis_auffrischen(entities, v, aufrufer)
        lauf, vorgang = ((v.akte or {}).get("lauf"), v.id) if v is not None else (None, None)
    text = await auftrag_vermerk.satz(
        session, entities, (req.action_params or {}).get("id"), vorgang, lauf, lang,
        freigeben=req.action == AKTION_FREIGEBEN)
    return await basis.fester_text(session, req, text, entities,
                                   _knoepfe_jetzt(req.session_id, entities, lang))


async def _job_beenden(job_id: str | None) -> str:
    """Einen gestarteten, aber nicht festgehaltenen Auftrag beenden — ohne Datenbank, und auch,
    wenn der Zug gerade abgebrochen wird. Der Stand für den Vermerk: ``beendet`` (abgebrochen oder
    schon fertig — er läuft nicht mehr), sonst ``unklar`` (auch nach einem offenen Start)."""
    try:
        ausgang = await asyncio.shield(basis.auftraege_beenden(job_id))
    except Exception as fehler:  # noqa: BLE001 — dann ist offen, ob er noch läuft
        logger.warning("Auftrag nicht beendet (%s)", type(fehler).__name__)
        ausgang = "offen"
    return auftrag_vermerk.BEENDET if ausgang == "beendet" else auftrag_vermerk.UNKLAR


async def _doch_festgehalten(session: Any, req: ChatRequest, entities: dict[str, Any],
                             vorgang: str, aufrufer: str, job_id: str | None) -> bool:
    """Nach dem Zurückrollen: ein ``commit``, der wirft, kann trotzdem durchgegangen sein. Wartet
    der Lauf auf den eben beendeten Auftrag, wird er abgeschlossen — „Stand prüfen“ startete sonst
    den nächsten Teil. ``False``: das ließ sich nicht klären, niemand weiß, woran der Lauf hängt."""
    try:
        v = await vorgaenge.lesen(session, vorgang, aufrufer)
        lauf = (v.akte or {}).get("lauf") if v is not None else None
        if not isinstance(lauf, dict) or lauf.get("status") != treiber.WARTET_AUFTRAG:
            return True
        offen = await ablage.offen(session, vorgang)
        if offen is None or offen.job_id != job_id:
            return True
        return bool(await basis.abbrechen(session, v, lauf, entities, aufrufer,
                                          bei_der_b_api=False, session_id=req.session_id))
    except Exception as fehler:  # noqa: BLE001 — dann sagt der Satz „unklar“
        logger.warning("Ablauf: Lauf nach dem Start nicht nachgelesen (%s)", type(fehler).__name__)
        return False


async def _nicht_gespeichert(session: Any, req: ChatRequest, entities: dict[str, Any],
                             stand: str) -> ChatResponse:
    """Der Stand nach dem Start ließ sich nicht festhalten — der Satz sagt es, auch wenn die
    Datenbank ganz weg ist (dann steht er nur in dieser Antwort)."""
    lang = resolve_locale(req.environment.locale)
    kennung = str((req.action_params or {}).get("id"))
    e = auftrag_vermerk.eintrag(entities, kennung) or {}
    if e:
        # nicht nach „Abbrechen“ (der Ersatzweg startete selbst etwas): hier gab niemand frei
        auftrag_vermerk.merken(entities, kennung, stand)
    text = bot_text(lang, f"action.ablauf.auftragNichtGespeichert.{stand}",
                    was=auftrag_vermerk.was(e.get("flow"), lang))
    knoepfe = _knoepfe_jetzt(req.session_id, entities, lang)
    try:
        return await basis.fester_text(session, req, text, entities, knoepfe)
    except Exception as fehler:  # noqa: BLE001 — die Person erfährt es trotzdem
        logger.warning("Ablauf: Hinweis zum Auftrag nicht gespeichert (%s)", type(fehler).__name__)
        return ChatResponse(session_id=req.session_id, content=text, quick_replies=knoepfe,
                            ui=UiInfo(fester_text=True))


async def _zurueckrollen(session: Any) -> None:
    try:
        await session.rollback()
    except Exception as fehler:  # noqa: BLE001 — die Sitzung kann der Grund des Fehlers sein
        logger.warning("Ablauf: Zurückrollen gescheitert (%s)", type(fehler).__name__)


async def _weiter(session: Any, req: ChatRequest, state: dict, geladen: Any, aus: Any,
                  ohne_start: str, vorweg: str | None = None) -> ChatResponse:
    """Lauf festschreiben (samt gestartetem Auftrag) und antworten. ``ohne_start``: der Stand des
    Vermerks, wenn kein Auftrag startete.

    Review UE-E, Gegenprüfung: scheitert das Festhalten nach einem Start — Konflikt, Datenbank weg,
    Abbruch des Zugs —, liefe der Auftrag unvermerkt. Er wird beendet, und zwar vor dem
    Zurückrollen: das braucht die (womöglich kaputte) Sitzung nicht."""
    v, lauf, ablauf, aufrufer = geladen
    entities = state.setdefault("entities", {})
    kennung, vorgang = str((req.action_params or {}).get("id")), str(v.id)
    if aus is None:
        return await basis.nur_text(session, req, "action.ablauf.fehler", entities)
    try:
        v = await basis.festhalten(session, v, aus, session_id=req.session_id)
        await session.commit()
    except BaseException as fehler:
        konflikt = isinstance(fehler, vorgaenge.FESTHALTEN_KONFLIKTE)
        if not aus.auftrag and not konflikt:
            raise
        # log-ok: nur die Art — der Text einer Datenbank-Ausnahme trägt Werte
        logger.warning("Ablauf: Lauf nach der Freigabe nicht festgehalten (%s)",
                       type(fehler).__name__)
        stand = await _job_beenden(aus.auftrag.get("job_id")) if aus.auftrag else None
        await _zurueckrollen(session)
        if aus.auftrag and not await _doch_festgehalten(session, req, entities, vorgang, aufrufer,
                                                        aus.auftrag.get("job_id")):
            stand = auftrag_vermerk.UNKLAR
        if not isinstance(fehler, Exception):
            raise                           # Abbruch des Zugs: beendet ist er, antworten geht nicht
        if stand is None:
            if auftrag_vermerk.start_nicht_festgehalten(entities, kennung):
                auftrag_vermerk.merken(entities, kennung, auftrag_vermerk.NICHT_GESTARTET)
            return await basis.nur_text(session, req, "action.ablauf.konflikt", entities)
        return await _nicht_gespeichert(session, req, entities, stand)
    entities[arbeitsstand.VERWEIS] = arbeitsstand.verweis_fuer(v, aufrufer)
    # ein Auftrag eines anderen Schritts (der Ersatzweg startete ihn) gehört nicht zu dieser Vorlage
    if aus.auftrag and aus.auftrag["schritt"] == lauf.get("schritt"):
        auftrag_vermerk.merken(
            entities, kennung, auftrag_vermerk.GESTARTET,
            kuerzel=client.kuerzel(aus.auftrag["job_id"]),
            stapel=auftrag_teile.ist_stapel(aus.lauf.get(auftrag_teile.STAPEL)))
    else:
        auftrag_vermerk.merken(entities, kennung, ohne_start)
    if vorweg:
        aus.texte.insert(0, vorweg)
    return await basis.antwort(session, req, state, aus, ablauf)


async def _neu_vorlegen(session: Any, req: ChatRequest, state: dict, geladen: Any,
                        blocked_tools: Iterable[str]) -> ChatResponse:
    """Der Schlüssel gilt nicht mehr — eine neue Vorschau (neue Box), die Person gibt neu frei."""
    v, lauf, ablauf, _a = geladen
    entities = state.setdefault("entities", {})
    aus = await basis.rechne(session, ablauf, treiber.erneut_vorlegen(
        ablauf, dict(lauf), basis.umgebung(session, req, entities, blocked_tools)))
    lang = resolve_locale(req.environment.locale)
    # Review N4 (3): der Satz nur, wenn wirklich eine neue Box kommt
    neu = aus is not None and aus.auftrag_freigabe is not None
    # gestartet ist nichts, auch wenn die neue Vorschau scheitert
    auftrag_vermerk.merken(entities, str(lauf.get("freigabe_id")), auftrag_vermerk.NICHT_GESTARTET)
    if not neu:
        return await _weiter(session, req, state, geladen, aus, auftrag_vermerk.NICHT_GESTARTET)
    vorweg = [bot_text(lang, "action.ablauf.auftragFreigabeNeu"),
              auftrag_vermerk.warnung(entities, v.id, lauf, lang)]
    return await _weiter(session, req, state, geladen, aus, auftrag_vermerk.NEU,
                         "\n\n".join(satz for satz in vorweg if satz))


#: Ergebnis von :func:`starten`: der Schlüssel gilt nicht mehr, eine neue Vorschau ist nötig.
NEU_VORLEGEN: Final = "neu_vorlegen"


@dataclass(frozen=True)
class NachStartGescheitert:
    """Ergebnis von :func:`starten`: der Auftrag startete, der Lauf ließ sich nicht fortsetzen.
    ``stand``: wieder ``beendet`` oder ``unklar``."""

    stand: str


async def starten(ablauf: Any, lauf: dict[str, Any], umgebung: treiber.Umgebung,
                  offen: dict[str, Any]) -> treiber.Ausgabe | NachStartGescheitert | str | None:
    """Der Kern von „Freigeben“ ohne Sitzung: mit dem gespeicherten Schlüssel bestätigen und den
    Lauf fortsetzen — :data:`NEU_VORLEGEN`, wenn der Schlüssel abgelaufen ist (eigene Frist oder
    ``confirm_expired``/``confirm_mismatch``). Vorübergehend (429 ohne offenen Ausgang, Werkzeug
    kurz weg) geht es zurück an die Rückfrage."""
    if auftrag_freigabe.abgelaufen(offen):
        return NEU_VORLEGEN
    waehle = getattr(umgebung.auftrag_starten, "fuer", None)
    traeger = waehle(True) if callable(waehle) else None
    job = (await traeger.bestaetigen(str(offen["flow"]), dict(offen["args"]), str(offen["token"]))
           if traeger is not None else None)
    if job is None and traeger is not None and traeger.grund_des_fehlers == "abgelaufen":
        return NEU_VORLEGEN
    satz = traeger.hinweis(umgebung.sprache) if traeger is not None else None
    if job is None and not satz:
        satz = bot_text(umgebung.sprache, "action.ablauf.freigabeOhneAnmeldung" if traeger is None
                        else "action.ablauf.auftragAbgelehnt")
    zurueck = job is None and traeger is not None and traeger.voruebergehend()
    aus = None
    try:
        aus = await treiber.weiter_nach_freigabe(ablauf, dict(lauf), umgebung, job, satz,
                                                 zurueck=zurueck)
    except BaseException as fehler:
        if job is None:
            raise
        logger.warning("Ablauf %s: nach dem Start gescheitert (%s)", ablauf.id,
                       type(fehler).__name__)
        stand = await _job_beenden(job)
        if not isinstance(fehler, Exception):
            raise
        return NachStartGescheitert(stand)
    if aus is None and job is not None:
        return NachStartGescheitert(await _job_beenden(job))
    return aus


async def freigeben(session: Any, req: ChatRequest, state: dict, *,
                    blocked_tools: Iterable[str] = ()) -> ChatResponse:
    from boerdi.services import write_approval  # zyklenfrei erst zur Laufzeit

    entities = state.setdefault("entities", {})
    # nur die persönliche Anmeldung, nie das Gastkonto (``schreiben_erlaubt`` ließe es zu)
    if not mcp_auth.has_personal_auth():
        return await basis.nur_text(session, req, "action.ablauf.freigabeOhneAnmeldung")
    if write_approval.nicht_von_der_person(req):
        # Folgerunde zum Bestätigungs-Review (Beobachtung a): „Freigeben“ startet einen
        # schreibenden Auftrag — dieselbe Regel wie am Bestätigungs-Chip einer Schreib-Vorschau.
        # Ein Zug der Gastseite (``from_host``) oder mit Tour- oder Seiten-Signal ist nicht der
        # Klick der Person: nichts starten, die Freigabe bleibt für sie offen.
        logger.info("Ablauf: Freigabe eines Auftrags nicht aus einem Klick der Person")
        lang = resolve_locale(req.environment.locale)
        return await basis.fester_text(session, req,
                                       bot_text(lang, "action.ablauf.freigabeNurKnopf"),
                                       entities, _knoepfe_jetzt(req.session_id, entities, lang))
    params = req.action_params or {}
    offen = auftrag_freigabe.offen(entities, params.get("ablauf"))
    marke = (offen or {}).get("marke") or {}
    if offen is None or not params.get("id") or marke.get("id") != params.get("id"):
        logger.info("Ablauf: Freigabe eines Auftrags nicht offen (fremd, verbraucht oder alt)")
        return await _nicht_mehr_offen(session, req, entities)
    geladen = await _wartender_lauf(session, req, entities)
    if isinstance(geladen, ChatResponse):
        return geladen
    v, lauf, ablauf, _a = geladen
    # Zuerst weg damit und festschreiben — ein zweites „Freigeben“ findet nichts mehr. Der Vermerk
    # steht schon hier: bricht der Zug danach ab, weiß der nächste Klick von der Freigabe.
    entities.pop(auftrag_freigabe.KEY, None)
    auftrag_vermerk.merken(entities, str(params["id"]), auftrag_vermerk.FREIGEGEBEN,
                           flow=str(offen.get("flow") or ""), vorgang=str(v.id),
                           lauf=str(lauf.get("start") or ""), schritt=str(lauf.get("schritt")))
    await basis.update_session(session, req.session_id, entities=entities)
    aus = await basis.rechne(session, ablauf, starten(
        ablauf, lauf, basis.umgebung(session, req, entities, blocked_tools), offen))
    if aus == NEU_VORLEGEN:
        return await _neu_vorlegen(session, req, state, geladen, blocked_tools)
    if isinstance(aus, NachStartGescheitert):
        return await _nicht_gespeichert(session, req, entities, aus.stand)
    if aus is None:
        # Der Fehler kam aus dem Start selbst — ob er ankam, weiß niemand; der Vermerk bleibt
        lang = resolve_locale(req.environment.locale)
        text = bot_text(lang, "action.ablauf.auftragStartUnklar",
                        was=auftrag_vermerk.was(offen.get("flow"), lang))
        return await basis.fester_text(session, req, text, entities,
                                       _knoepfe_jetzt(req.session_id, entities, lang))
    return await _weiter(session, req, state, geladen, aus, auftrag_vermerk.NICHT_GESTARTET)


async def verwerfen(session: Any, req: ChatRequest, state: dict, *,
                    blocked_tools: Iterable[str] = ()) -> ChatResponse:
    """„Abbrechen“: nichts starten, der Ersatzweg mit einem Satz."""
    entities = state.setdefault("entities", {})
    if not mcp_auth.has_personal_auth():
        # wie „Freigeben“: der Lauf gehört der angemeldeten Person — Box und Verweis bleiben ihr
        return await basis.nur_text(session, req, "action.ablauf.freigabeOhneAnmeldung")
    if auftrag_vermerk.start_nicht_festgehalten(entities, (req.action_params or {}).get("id")):
        # Mit dieser Vorlage ging schon ein Start hinaus, auch wenn der Lauf noch hier wartet
        return await _nicht_mehr_offen(session, req, entities)
    geladen = await _wartender_lauf(session, req, entities)
    if isinstance(geladen, ChatResponse):
        return geladen
    entities.pop(auftrag_freigabe.KEY, None)
    v, lauf, ablauf, _a = geladen
    lang = resolve_locale(req.environment.locale)
    satz = ("action.ablauf.auftragVerworfenFrueher"
            if auftrag_vermerk.kann_geschrieben_haben(entities, v.id, lauf)
            else "action.ablauf.auftragVerworfen")
    aus = await basis.rechne(session, ablauf, treiber.weiter_nach_freigabe(
        ablauf, dict(lauf), basis.umgebung(session, req, entities, blocked_tools), None,
        bot_text(lang, satz)))
    return await _weiter(session, req, state, geladen, aus, auftrag_vermerk.VERWORFEN)
