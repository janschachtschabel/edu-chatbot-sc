"""Themenbaum ↔ Bearbeitungsansicht der Redaktion (Plan 2026-12-15, TE-2/TE-3, RE-6…RE-9).

Drei Wege, alle ohne KI:

* :func:`vorschlag` — ein Entwurf (Block-Daten oder Vormerkung) als Baum v2 für
  ``collectionTreeProposed``. Die Shell feuert das Event; der Server merkt sich nichts.
* :func:`aus_redaktion` — der Baum aus ``collectionTreeConfirmed``, geprüft (``pruefung``) und
  als Entwurf auf Basis des Blocks, auf den er sich bezieht. Ist der Block noch offen, setzt
  die Shell ihn dort ein (live, beliebig oft); die Antwort der Person geht danach den normalen
  Weg (``ui_antwort``) samt allen Prüfungen dort.
* :func:`handle_apply_collection_tree` — Direktaktion, wenn der Block nicht mehr offen ist: ein
  neuer, offener Entwurfsblock (wie „Als Entwurf bearbeiten“ im Themenbaum).

Daten von der Gastseite sind fremd (Befund N-6, Paket 19): Sie gehen nur durch Schema, Deckel
und Vokabular; ``node_id`` der Inhalte kommt nie von außen; Text erreicht die KI nur in der
Kompaktfassung einer Antwort der Person. Kein Weg hier schreibt nach WLO.

TV-3 (Plan 2026-12-15, NV-1): die Blockdaten SIND ein Baum v2. Der Vorschlag ist derselbe Baum
ohne Umrechnung — nur die Chatbot-Angaben (``metadata.generation.boerdi``: Namen der Materialien,
Rückkontrolle, interne Herkunft) bleiben im Chat; ``generation`` trägt nur den Rahmen. Der Rückweg
übernimmt den geprüften Baum direkt und ergänzt nur, was der Chatbot weiß
(``strukturentwurf_v2_ergebnis.aus_verfahren``). Der Vertrag der Events
(``docs/schemas/collection-tree-*.schema.json``) bleibt unverändert.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from boerdi.domain import ui_bloecke
from boerdi.i18n.locale import Locale
from boerdi.services.strukturentwurf_v2_ergebnis import aus_verfahren
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, pruefung
from boerdi.ui_module import katalog
from boerdi.ui_module.namen import STRUKTURENTWURF

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from boerdi.api.schemas import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)

AKTION: Final = "apply_collection_tree"
#: Felder einer Antwort, die nicht zu den Eingabe-Daten eines Blocks gehören.
_NICHT_EINGABE: Final = ("uebernommen", "bearbeitet")
#: Systemangaben unter ``boerdi``, die nicht zu den Eingabe-Daten gehören.
_NICHT_EINGABE_BOERDI: Final = ("uebernahme", "gelesen")
#: So viele Hinweise zeigt das Modul höchstens (Manifest, ``uebernahme.hinweise``).
HOECHSTENS_HINWEISE: Final = 10


@dataclass
class Ergebnis:
    daten: dict[str, Any] | None = None
    fehler: list[str] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)


def eingabe(roh: Any) -> dict[str, Any] | None:
    """Block-Daten oder eine Vormerkung der Shell als Baum v2 — ``None``, wenn sie nicht zum
    Vertrag passen (Grenzen v2 und Vertrag des Moduls). TV-5: die Shell schickt nur noch v2 (das
    Widget-Modul liest und schreibt v2); ein Stand im alten Format ist ungültig."""
    if not b.ist_v2(roh):
        return None
    manifest = katalog.katalog()[STRUKTURENTWURF]
    daten = copy.deepcopy({f: w for f, w in roh.items() if f not in _NICHT_EINGABE})
    angaben = b.boerdi_schreiben(daten)
    for f in _NICHT_EINGABE_BOERDI:
        angaben.pop(f, None)
    if baum_bau.fehler(daten) or katalog.daten_fehler(manifest, daten):
        return None
    return daten


def vorschlag(roh: Any) -> dict[str, Any] | None:
    """Der Entwurf als Baum v2 für ``collectionTreeProposed`` — ``None``, wenn er nicht zum
    Vertrag passt. TV-3: derselbe Baum, nur ohne die Chatbot-Angaben, normalisiert."""
    daten = eingabe(roh)
    if daten is None:
        return None
    # TV-8 (Review 3, A): wie der Rückweg (:func:`aus_redaktion`) normalisiert — jeder Text eine
    # Zeile, in Fach/Stufe/Rolle nur URIs des Vokabulars (Punkt und Rahmen), und ``vocab_labels``
    # neu aus dem Baum (sonst gingen fremde URIs und Labels der Shell an die Redaktion)
    daten = baum_bau.normalisiert(daten)
    gen = b.generation(daten)
    daten["metadata"]["generation"] = {"frame": copy.deepcopy(gen.get("frame") or {})}
    daten["metadata"]["vocab_labels"] = baum_bau.vocab_labels(daten)
    return daten


def aus_redaktion(baum: Any, basis: Any, lang: Locale = "de") -> Ergebnis:
    """Der Baum der Redaktion als Blockdaten (Baum v2) auf ``basis`` (Daten seines Blocks); die
    Hinweise in ``lang`` (die Fehler gehen an die Gastseite und bleiben deutsch)."""
    grund = eingabe(basis)
    if grund is None:
        return Ergebnis(fehler=["Der Entwurf, auf den sich der Baum bezieht, ist ungültig."])
    geprueft = pruefung.pruefe(baum, lang)
    if geprueft.baum is None:
        return Ergebnis(fehler=geprueft.fehler)
    hinweise = list(geprueft.hinweise)
    # node_id der Inhalte nur aus dem Block (wie ``baum_bau.mit_knoten_ids``); von außen nie.
    # B1 (Backend-Review 2): was die Redaktion aus ``unassigned`` nahm, bleibt draußen
    daten = aus_verfahren(geprueft.baum, grund, hinweise, lang, rest_aus_basis=False,
                          rahmen_wie_geliefert=True)
    manifest = katalog.katalog()[STRUKTURENTWURF]
    if fehler := baum_bau.fehler(daten) + katalog.daten_fehler(manifest, daten):
        logger.info("Baum der Redaktion passt nach der Übernahme nicht: %d Abweichungen",
                    len(fehler))
        return Ergebnis(fehler=["Der Baum passt nicht zum Entwurf."])
    daten = baum_bau.normalisiert(daten)
    hinweise = hinweise[:HOECHSTENS_HINWEISE]
    # B2 (Backend-Review 2): der Block trägt dazu die Übernahme — über dem Deckel verwürfe ihn
    # ``ui_bloecke.regeln_anwenden`` still
    if ui_bloecke.zu_gross(STRUKTURENTWURF, mit_uebernahme(daten, 1, hinweise)):
        return Ergebnis(fehler=["Der Baum ist zu groß für den Entwurf."])
    return Ergebnis(daten=daten, hinweise=hinweise)


def mit_uebernahme(daten: dict[str, Any], zaehler: int, hinweise: list[str]) -> dict[str, Any]:
    """Block-Daten mit dem Systemfeld ``uebernahme`` (TV-3: unter ``boerdi``) — das Modul nimmt
    den Stand dann an."""
    eintrag: dict[str, Any] = {"quelle": "redaktion", "zaehler": max(1, zaehler)}
    if hinweise:
        eintrag["hinweise"] = [h[:300] for h in hinweise[:HOECHSTENS_HINWEISE]]
    aus = copy.deepcopy(daten)
    b.boerdi_schreiben(aus)["uebernahme"] = eintrag
    return aus


async def handle_apply_collection_tree(session: AsyncSession, req: ChatRequest,
                                       session_state: dict) -> ChatResponse:
    """Direktaktion: ``action_params.daten`` (der schon geprüfte Entwurf aus :func:`aus_redaktion`,
    von der Shell zurückgereicht) als neuer, offener Entwurfsblock. Er wird hier erneut geprüft —
    die Shell ist so fremd wie die Gastseite."""
    from boerdi.api.schemas import ChatResponse, DebugInfo
    from boerdi.api.schemas_ui import UiInfo
    from boerdi.domain.ui_bloecke import DEBUG_KEY, fuer_den_debug_block, neuer_block
    from boerdi.i18n import bot_text, resolve_locale
    from boerdi.services.db_sessions import save_message, update_session
    from boerdi.ui_module import schalter
    from boerdi.ui_module import strukturentwurf_merken as entwurf_merken
    from boerdi.ui_module import strukturentwurf_text as st
    from boerdi.ui_module.antwort import merke_frage

    lang = resolve_locale(req.environment.locale)
    params = req.action_params or {}
    debug = DebugInfo(persona=session_state.get("persona_id", ""), intent="I03", state="S3",
                      pattern=f"ACTION: {AKTION}", tools_called=[],
                      entities=session_state.get("entities", {}))
    gemeldet = STRUKTURENTWURF in (req.environment.ui_module or [])
    daten = eingabe(params.get("daten"))
    if not (gemeldet and schalter.aktiv(STRUKTURENTWURF)):
        text = bot_text(lang, "action.redaktion.inactive")
    elif daten is None:
        text = bot_text(lang, "action.redaktion.invalid")
    else:
        text = ""
    if text:
        await save_message(session, req.session_id, "assistant", text, debug=debug.model_dump())
        return ChatResponse(session_id=req.session_id, content=text, debug=debug)

    assert daten is not None
    # Review TE, MINOR 6: Hinweise nie vom Client (sie stünden ungeprüft im Modul), jeder Text eine
    # Zeile; der Titel steht nicht im Kopf — die gespeicherte Nachricht geht in den Verlauf
    daten = baum_bau.normalisiert(baum_bau.mit_knoten_ids(daten, {}))
    block_daten = mit_uebernahme(daten, 1, [])
    if ui_bloecke.zu_gross(STRUKTURENTWURF, block_daten):
        # B2 (Backend-Review 2): sonst verwürfe ``ui_bloecke.regeln_anwenden`` den Block still
        text = bot_text(lang, "action.redaktion.tooLarge")
        await save_message(session, req.session_id, "assistant", text, debug=debug.model_dump())
        return ChatResponse(session_id=req.session_id, content=text, debug=debug)
    manifest = katalog.katalog()[STRUKTURENTWURF]
    block = neuer_block(STRUKTURENTWURF, manifest["version"], manifest["art"],
                        block_daten, st.textfassung(daten))
    entities = session_state.setdefault("entities", {})
    merke_frage(entities, block)
    entities.pop(entwurf_merken.KEY, None)      # wie edit_collection_as_draft: dieser gilt jetzt
    await update_session(session, req.session_id, entities=entities)
    debug.tools_called = [STRUKTURENTWURF]
    text = bot_text(lang, "action.redaktion.header")
    await save_message(session, req.session_id, "assistant", text,
                       debug={**debug.model_dump(), DEBUG_KEY: fuer_den_debug_block([block])})
    return ChatResponse(session_id=req.session_id, content=text, debug=debug, quick_replies=[],
                        ui=UiInfo(ui_bloecke=[block]))
