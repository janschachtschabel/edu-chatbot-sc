"""Ein Agent-Lauf, von der Anweisung bis zur Antwort (A3a).

Alles, was der Endpunkt (A3b) danach nur noch durchreicht: welche Limits gelten,
was vorab aufgelöst wird, welchen Systemprompt der Agent bekommt. Bewusst ohne
HTTP — dadurch ist der ganze Weg ohne Router prüfbar, und die Vertragsänderung
in A3b steht allein und sichtbar.

**Was hier NICHT ist:** Begrüßung, Muster, Klassifikator, Karten, Quick-Replies,
Sitzungsgedächtnis. Das ist der Chat-Rahmen, und der Gastgeber hat ihn nicht —
er hat eine Maschine, die eine Aufgabe stellt und ein Ergebnis auswertet.

**Vorab aufgelöst wird, was der Aufrufer ausdrücklich mitgegeben hat**, und nur
das: Knoten über ``get_nodes_details``, die Sammlung über ``get_skill_registry``.
Alles andere sucht sich der Agent selbst; das ist der Sinn der Sache.

*Wie* daraus ein erledigter Werkzeugaufruf in der Kette wird, steht seit P4 in
``services/agent_prefetch`` — der Agent-Modus im Chat braucht dieselbe Mechanik
(Seitenkontext statt Aufrufer-Angabe). Hier bleibt allein die Entscheidung, WAS
vorab geholt wird.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from boerdi.api.schemas_agent import AgentRequest, AgentResponse
from boerdi.domain.config_models.engine import AgentLimits
from boerdi.i18n.locale import resolve_locale
from boerdi.i18n.prompt_language import language_name
from boerdi.obs.progress import NO_PROGRESS, TurnProgress
from boerdi.services import agent_gate
from boerdi.services.agent_loop import run_agent_loop
from boerdi.services.agent_prefetch import resolve_prefetch
from boerdi.services.agent_tools import build_agent_tools
from boerdi.services.agent_write import enforce_write_mode
from boerdi.services.config_loader import load_engine

logger = logging.getLogger(__name__)

_SYSTEM = (
    "Du bist ein Werkzeug-Agent auf dem Bestand von WirLernenOnline (WLO). Du "
    "arbeitest einen Auftrag ab, der von einem anderen Programm gestellt wurde — "
    "nicht von einem Menschen im Gespraech. Es gibt keine Begruessung und keinen "
    "Smalltalk.\n\n"
    "Arbeitsweise: nutze die Werkzeuge, um dir die Tatsachen zu holen, statt sie "
    "aus dem Gedaechtnis zu behaupten. Steht in einer Sammlung ein Skill zu "
    "deiner Aufgabe, halte dich daran. Rufe ``submit_result`` genau einmal, wenn "
    "du fertig bist — vorher endet der Lauf nicht.\n\n"
    "Ehrlichkeit geht vor Vollstaendigkeit: nenne im Text ausdruecklich, was du "
    "NICHT pruefen konntest, statt es zu ueberspielen.\n\n"
    "SPRACHE DER AUSGABE: {sprache}."
)

def _limits(vorgabe: AgentLimits, req: AgentRequest) -> AgentLimits:
    """Die Deckel dieses Laufs — Konfiguration, wahlweise vom Aufrufer verschoben.

    Die Schreib-Regel selbst wohnt seit A4c-2b in ``agent_write``, weil der
    Agent-Modus im Chat sie als zweiter Aufrufer braucht; hier bleibt allein die
    Übersetzung „Übersteuerung dieses Endpunkts" → „Wunsch".
    """
    return enforce_write_mode(vorgabe, req.write_mode)


def _vorab_aufrufe(req: AgentRequest) -> list[tuple[str, dict[str, Any]]]:
    """Die Abrufe, die der Aufrufer mit seinen Angaben bestellt hat.

    Anleitungen vor Gegenstand: was der Agent tun soll, bevor er sieht, woran.
    """
    aufrufe: list[tuple[str, dict[str, Any]]] = []
    if req.collection_id:
        aufrufe.append(("get_skill_registry", {"collectionId": req.collection_id}))
    if req.node_ids:
        aufrufe.append(("get_nodes_details", {"nodeIds": list(req.node_ids)}))
    return aufrufe


async def run_agent(
    req: AgentRequest,
    *,
    progress: TurnProgress = NO_PROGRESS,
    usage_acc: dict[str, Any] | None = None,
) -> AgentResponse:
    """Führe einen Agent-Lauf aus und gib sein Ergebnis zurück."""
    # Die Frist der Schleife zählt ab hier, mit Gate und Vorabruf (Paket 4, B1).
    beginn = time.monotonic()
    sprache = resolve_locale(req.locale)
    # AG-4 Teil B: das Gate VOR allem anderen — kein Vorabruf, kein LLM-Aufruf
    # für einen Auftrag, der gar nicht bearbeitet wird.
    entscheid = await agent_gate.pruefe(req.instruction, usage_acc)
    stopp = agent_gate.stopp_text(entscheid, sprache)
    if stopp is not None:
        return AgentResponse(text=stopp, result=None, stop_reason="safety",
                             iterations=0, tools_called=[])

    engine = load_engine()
    limits = _limits(engine.agent, req)

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": _SYSTEM.format(sprache=language_name(sprache))},
    ]
    await resolve_prefetch(messages, _vorab_aufrufe(req), progress=progress)
    messages.append({"role": "user", "content": req.instruction})

    lauf = await run_agent_loop(
        messages=messages,
        tools=build_agent_tools(
            result_schema=req.result_schema, allow_curation=req.allow_curation,
            blocked_tools=entscheid.blocked_tools,
            # Nutzer-Entscheid 2026-12-04: ohne Kuratierrecht von fremden Servern nur lesende.
            fremd_nur_lesend=not req.allow_curation),
        limits=limits,
        usage_acc=usage_acc,
        progress=progress,
        start=beginn,
    )
    return AgentResponse(
        text=lauf.text, result=lauf.result, stop_reason=lauf.stop_reason,
        iterations=lauf.iterations, tools_called=lauf.tools_called,
    )
