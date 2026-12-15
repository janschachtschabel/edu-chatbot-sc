"""Wer einen Themenbaum v2 erzeugt — ein Schalter (Plan 2026-12-15, RE-11/TE-5).

* ``local`` (Vorgabe): der Nachbau des Generator-Verfahrens im Chatbot (:mod:`.verfahren`).
* ``generator``: der Themenbaumgenerator über HTTP,
  ``POST {TOPIC_TREE_GENERATOR_URL}/v2/topic-tree``.
  Liegt die Adresse auf dem Host der b-api (``B_API_BASE_URL``), geht ``B_API_KEY`` als
  ``X-API-KEY`` mit. Seine Antwort läuft durch :func:`.pruefung.pruefe` — dieselben Grenzen wie
  für den Nachbau und die Rückwege der Redaktion.

Beide nehmen und geben dasselbe Format (Anfrage v2 → Antwort v2 als dict).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Final, Literal
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError

from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import pruefung
from boerdi.themenbaum_v2.schema import AntwortV2, ServiceWarning
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2
from boerdi.themenbaum_v2.verfahren import FRIST_S, LlmJson, erzeuge
from boerdi.themenbaum_v2.verfahren.ablauf import als_anfrage

logger = logging.getLogger(__name__)

Treiber = Literal["local", "generator"]
PFAD: Final = "/v2/topic-tree"


class TreiberFehler(RuntimeError):
    """Der Generator lieferte keinen brauchbaren Baum (nicht eingerichtet, HTTP-Fehler, Form)."""

    def __init__(self, code: str, nachricht: str, status: int | None = None) -> None:
        super().__init__(f"{code}: {nachricht}")
        self.code = code
        self.nachricht = nachricht
        self.status = status


def _koepfe(url: str) -> dict[str, str]:
    s = get_settings()
    # Review TE, MINOR 3: derselbe Host UND https — nie im Klartext über http
    b_api, ziel = urlsplit(s.b_api_base_url), urlsplit(url)
    if (b_api.netloc and ziel.scheme == "https" == b_api.scheme
            and ziel.netloc.casefold() == b_api.netloc.casefold()):
        if schluessel := s.b_api_key.get_secret_value().strip():
            return {"X-API-KEY": schluessel}
    return {}


def _rumpf(anfrage: dict[str, Any] | AnfrageV2) -> dict[str, Any]:
    """Was die Anfrage gesendet hat — ``exclude_unset``, damit „nicht gesendet“ so bleibt."""
    if isinstance(anfrage, AnfrageV2):
        return anfrage.model_dump(mode="json", by_alias=True, exclude_unset=True)
    als_anfrage(anfrage)          # früh und gleich abweisen wie lokal (AnfrageFehler)
    return anfrage


def generator_antwort(roh: Any) -> dict[str, Any]:
    """Die Antwort des Generators geprüft: Baum durch ``pruefe``, Hinweise als Warnungen.

    Anders als lokal (``deckeln``) weist dieser Weg einen Baum über den Deckeln des Chats ab, statt
    ihn zu kürzen; der Generator selbst lehnt ``shape.depth`` über seinem ``MAX_TREE_DEPTH`` (dort
    Vorgabe 3) ab. Sein Verbrauch steht in ``metadata.generation.usage`` und geht nicht in die
    Abrechnung des Chats (Review TE, MINOR 4/5: bewusst offen, bis der Generator genutzt wird)."""
    if not isinstance(roh, dict):
        raise TreiberFehler("INVALID_RESPONSE", "Die Antwort des Generators ist kein Objekt.")
    ergebnis = pruefung.pruefe(roh)
    if ergebnis.baum is None:
        raise TreiberFehler("INVALID_RESPONSE", "Der Baum des Generators passt nicht: "
                            + " ".join(ergebnis.fehler[:3]))
    try:
        rest = AntwortV2.model_validate({**roh, "collection": []})
    except ValidationError as exc:
        raise TreiberFehler("INVALID_RESPONSE", "changes/questions/warnings des Generators "
                            "passen nicht zum Format v2.") from exc
    warnungen = [*rest.warnings, *(ServiceWarning(code="CHATBOT_LIMIT", message=h, step="limits")
                                   for h in ergebnis.hinweise)]
    return AntwortV2(metadata=ergebnis.baum.metadata, collection=ergebnis.baum.collection,
                     unassigned=ergebnis.baum.unassigned, changes=rest.changes,
                     questions=rest.questions, warnings=warnungen).dump()


async def _vom_generator(anfrage: dict[str, Any] | AnfrageV2, frist_s: float,
                         transport: httpx.AsyncBaseTransport | None) -> dict[str, Any]:
    basis = get_settings().topic_tree_generator_url.rstrip("/")
    if not basis:
        raise TreiberFehler("GENERATOR_NOT_CONFIGURED",
                            "TOPIC_TREE_GENERATOR_URL ist leer; der Treiber 'generator' braucht "
                            "die Adresse des Themenbaumgenerators.")
    url = basis + PFAD
    rumpf = _rumpf(anfrage)
    try:
        # Review TE, MINOR 2: ``timeout`` gilt je Phase; die Gesamtfrist begrenzt eine
        # tröpfelnde Antwort (TimeoutError → Grund „frist“ bei den Aufrufern)
        async with asyncio.timeout(frist_s), httpx.AsyncClient(
                timeout=frist_s, transport=transport) as client:
            antwort = await client.post(url, json=rumpf, headers=_koepfe(url))
    except httpx.TimeoutException as exc:
        raise TimeoutError from exc
    except httpx.HTTPError as exc:
        logger.warning("Themenbaumgenerator nicht erreichbar (%s)", type(exc).__name__)
        raise TreiberFehler("GENERATOR_UNREACHABLE",
                            f"Der Themenbaumgenerator ist nicht erreichbar ({type(exc).__name__})."
                            ) from exc
    if (status := antwort.status_code) != 200:
        logger.warning("Themenbaumgenerator antwortete mit HTTP %s", status)
        raise TreiberFehler("GENERATOR_ERROR", "Der Themenbaumgenerator antwortete mit HTTP "
                            f"{status}.", status)
    try:
        roh = antwort.json()
    except ValueError as exc:
        raise TreiberFehler("INVALID_RESPONSE", "Die Antwort des Generators ist kein JSON."
                            ) from exc
    return generator_antwort(roh)


async def erzeuge_baum(anfrage: dict[str, Any] | AnfrageV2, *, treiber: Treiber | None = None,
                       llm: LlmJson | None = None, frist_s: float = FRIST_S,
                       transport: httpx.AsyncBaseTransport | None = None) -> dict[str, Any]:
    """Anfrage v2 → Antwort v2. ``treiber`` ohne Angabe aus ``TOPIC_TREE_DRIVER``.

    Wirft ``AnfrageFehler`` (beide), ``VerfahrenFehler`` (lokal) oder :class:`TreiberFehler`
    (Generator). ``transport`` nur für Tests (``httpx.MockTransport``)."""
    wahl = treiber or get_settings().topic_tree_driver
    if wahl == "generator":
        return await _vom_generator(anfrage, frist_s, transport)
    # ``classic`` betrifft nur, wer NEUE Entwürfe baut (TE-6) — v2 selbst läuft dann lokal
    return await erzeuge(anfrage, llm=llm, frist_s=frist_s)
