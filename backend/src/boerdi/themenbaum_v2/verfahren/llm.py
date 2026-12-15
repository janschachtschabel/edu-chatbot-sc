"""Die Naht zum Sprachmodell: ``LlmJson`` und ihre echte Umsetzung über ``services.llm``.

Nach ``app/llm/client.py`` und ``app/llm/json_schema.py`` des Themenbaumgenerators (``854ec1d``,
Apache-2.0): strukturierte Antwort, gegen ein pydantic-Modell geprüft, genau ein
Reparaturversuch (bei Abbruch an der Token-Grenze stattdessen ein Versuch mit größerem Budget).

Entscheid TE-5: ``response_format`` ist ``json_object``, das Schema steht am ENDE der
Nutzernachricht (wie der Modus ``json_object`` des Generators). ``json_schema`` mit
``strict: true`` ginge über LiteLLM zu OpenAI durch, aber nicht verlässlich zur AcademicCloud
der b-api, und der Responses-Weg (``llm_responses``) sichert nur ``json_object`` ab. Der
Systemteil bleibt so für alle Schritte gleich (Prompt-Cache).

Keine Prompt- oder Antwortinhalte im Log.
"""

from __future__ import annotations

import copy
import json
import logging
import re
from collections.abc import Awaitable, Callable
from typing import Any, Final

from pydantic import BaseModel, ValidationError

from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler

logger = logging.getLogger(__name__)


#: ``(schritt, system, user, modell, max_tokens) -> Instanz des Modells``. Wirft bei
#: unbrauchbarer Antwort :class:`LlmSchrittFehler`; andere Ausnahmen behandelt der Lauf gleich.
LlmJson = Callable[[str, str, str, type[BaseModel], int], Awaitable[BaseModel]]

PHASE: Final = "themenbaum_v2"
_ZAUN = re.compile(r"^\s*```(?:json)?\s*\n?(.*?)\n?\s*```\s*$", re.DOTALL)
_HOECHSTENS_TOKENS: Final = 32000
_REPARATUR: Final = (
    "Deine letzte Antwort war kein gültiges JSON nach dem geforderten Schema ({fehler}). "
    "Antworte jetzt ausschließlich mit dem korrigierten JSON.")
_SCHEMA_HINWEIS: Final = "\n\nAntworte ausschließlich mit JSON nach diesem Schema:\n"

_WEG = ("title", "default", "examples")
_SCHEMA_KARTEN = ("properties", "$defs", "definitions", "patternProperties")


def _streng(knoten: Any) -> None:
    if isinstance(knoten, list):
        for k in knoten:
            _streng(k)
        return
    if not isinstance(knoten, dict):
        return
    for schluessel in _WEG:
        knoten.pop(schluessel, None)
    if knoten.get("type") == "object" or "properties" in knoten:
        knoten["additionalProperties"] = False
        knoten["required"] = list(knoten.get("properties", {}).keys())
    for schluessel, wert in knoten.items():
        if schluessel in _SCHEMA_KARTEN and isinstance(wert, dict):
            for sub in wert.values():
                _streng(sub)
        elif isinstance(wert, dict | list):
            _streng(wert)


def strict_schema(modell: type[BaseModel]) -> dict[str, Any]:
    """JSON-Schema eines Modells in der strengen Form (alle Felder ``required``)."""
    schema = copy.deepcopy(modell.model_json_schema())
    _streng(schema)
    return schema


def parse_json[M: BaseModel](inhalt: str | None, modell: type[M]) -> M:
    if not inhalt or not inhalt.strip():
        raise ValueError("leere Antwort")
    zaun = _ZAUN.match(inhalt)
    return modell.model_validate(json.loads(zaun.group(1) if zaun else inhalt))


Roh = Callable[[list[dict[str, Any]], int], Awaitable[tuple[str | None, str | None]]]


async def json_mit_reparatur[M: BaseModel](roh: Roh, schritt: str, system: str, user: str,
                                           modell: type[M], max_tokens: int) -> M:
    """Ein Aufruf, bei ungültiger Antwort genau ein zweiter (Reparatur oder mehr Budget)."""
    schema = json.dumps(strict_schema(modell), ensure_ascii=False)
    nachrichten = [{"role": "system", "content": system},
                   {"role": "user", "content": f"{user}{_SCHEMA_HINWEIS}{schema}"}]
    inhalt, ende = await roh(nachrichten, max_tokens)
    try:
        return parse_json(inhalt, modell)
    except (ValueError, ValidationError) as erster:
        fehler = type(erster).__name__
    if ende == "length":
        budget = max(max_tokens, min(2 * max_tokens, _HOECHSTENS_TOKENS))
        logger.warning("Themenbaum v2: %s an der Token-Grenze abgeschnitten, neuer Versuch",
                       schritt)
        inhalt, _ = await roh(nachrichten, budget)
    else:
        logger.warning("Themenbaum v2: %s lieferte kein gültiges JSON, ein Reparaturversuch",
                       schritt)
        reparatur = [*nachrichten, {"role": "assistant", "content": inhalt or ""},
                     {"role": "user", "content": _REPARATUR.format(fehler=fehler)}]
        inhalt, _ = await roh(reparatur, max_tokens)
    try:
        return parse_json(inhalt, modell)
    except (ValueError, ValidationError) as exc:
        raise LlmSchrittFehler(schritt, "invalid_output") from exc


def llm_json_dienst(*, usage_acc: dict[str, Any] | None = None, phase: str = PHASE,
                    aufruf_frist_s: float = 120.0, platz_frist_s: float | None = 30.0
                    ) -> LlmJson:
    """Die echte Naht über :func:`boerdi.services.llm.chat_completion` (Grenzen je Anbieter,
    Verbrauch im Zähler ``usage_acc`` unter ``phase``)."""

    async def rufe(schritt: str, system: str, user: str, modell: type[BaseModel],
                   max_tokens: int) -> BaseModel:
        from boerdi.services import llm

        async def roh(nachrichten: list[dict[str, Any]], budget: int
                      ) -> tuple[str | None, str | None]:
            resp = await llm.chat_completion(
                messages=nachrichten, max_tokens=budget, response_format={"type": "json_object"},
                usage_acc=usage_acc, phase=phase, frist_s=aufruf_frist_s,
                platz_frist_s=platz_frist_s)
            if not getattr(resp, "choices", None):
                return None, None
            wahl = resp.choices[0]
            return wahl.message.content, getattr(wahl, "finish_reason", None)

        return await json_mit_reparatur(roh, schritt, system, user, modell, max_tokens)

    return rufe
