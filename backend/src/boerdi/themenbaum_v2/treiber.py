"""Wer einen Themenbaum v2 erzeugt — ein Schalter (Plan 2026-12-15, RE-11/TE-5).

* ``local`` (Vorgabe): der Nachbau des Generator-Verfahrens im Chatbot (:mod:`.verfahren`).
* ``generator``: der Themenbaumgenerator über HTTP,
  ``POST {TOPIC_TREE_GENERATOR_URL}/v2/topic-tree``.
  Liegt die Adresse auf dem Host der b-api (``B_API_BASE_URL``), geht ``B_API_KEY`` als
  ``X-API-KEY`` mit. Seine Antwort läuft durch :func:`.pruefung.pruefe` — dieselben Grenzen wie
  für den Nachbau und die Rückwege der Redaktion.

Beide nehmen und geben dasselbe Format (Anfrage v2 → Antwort v2 als dict).

TV-1 (Plan 2026-12-15, NV-9): die Vorgaben des Ablaufs gehen lokal als eigener Systemteil in den
Lauf, an den Generator (der keinen Systemteil von außen kennt) in ``hints.context``. Der Verbrauch
des Generators (``metadata.generation.usage``) wird im Zähler des Zugs gebucht.
"""

from __future__ import annotations

import asyncio
import copy
import logging
from typing import Any, Final, Literal
from urllib.parse import urlsplit

import httpx
from pydantic import ValidationError

from boerdi.obs import usage as _usage
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import pruefung
from boerdi.themenbaum_v2.schema import AntwortV2, ServiceWarning
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2
from boerdi.themenbaum_v2.verfahren import FRIST_S, LlmJson, erzeuge
from boerdi.themenbaum_v2.verfahren.ablauf import als_anfrage
from boerdi.themenbaum_v2.verfahren.llm import PHASE

logger = logging.getLogger(__name__)

Treiber = Literal["local", "generator"]
PFAD: Final = "/v2/topic-tree"
#: ``hints.context`` hat im Format höchstens so viele Zeichen (``schema_anfrage.Hints``).
KONTEXT_ZEICHEN: Final = 2000
#: Modellname einer Buchung, wenn der Generator keinen nennt.
GENERATOR_MODELL: Final = "themenbaumgenerator"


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
    Vorgabe 3) ab. Seinen Verbrauch (``metadata.generation.usage``) bucht :func:`_vom_generator`
    (TV-1; vorher Review TE, MINOR 4/5 offen)."""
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


def mit_vorgaben(rumpf: dict[str, Any], vorgaben: str) -> dict[str, Any]:
    """TV-1: die Vorgaben des Ablaufs an den Generator — hinter ``hints.context`` (die Hinweise der
    Person zuerst, wie im alten Weg ``erzeugen_thema``), gekürzt auf :data:`KONTEXT_ZEICHEN`.
    ``rumpf`` bleibt unverändert."""
    if not (vorgaben := vorgaben.strip()):
        return rumpf
    aus = copy.deepcopy(rumpf)
    hints = aus.get("hints") if isinstance(aus.get("hints"), dict) else {}
    alt = str(hints.get("context") or "").strip()
    aus["hints"] = {**hints, "context": "\n\n".join(t for t in (alt, vorgaben) if t)[
        :KONTEXT_ZEICHEN]}
    return aus


def _zahl(wert: Any) -> int:
    return wert if isinstance(wert, int) and not isinstance(wert, bool) and wert > 0 else 0


def verbrauch_buchen(roh: Any, usage_acc: dict[str, Any] | None, phase: str) -> None:
    """TV-1: ``metadata.generation.usage`` des Generators in den Zähler des Zugs (wie
    ``services.llm.chat_completion`` je Aufruf). Eine Buchung je Lauf: die Zahl der Aufrufe zählt
    darum eins, die Token stimmen. Ohne lesbare Angabe bucht nichts — die Antwort zählt trotzdem."""
    if usage_acc is None or not isinstance(roh, dict):
        return
    meta = roh.get("metadata") if isinstance(roh.get("metadata"), dict) else {}
    gen = meta.get("generation") if isinstance(meta.get("generation"), dict) else {}
    usage = gen.get("usage") if isinstance(gen.get("usage"), dict) else None
    if usage is None:
        return
    modell = gen.get("model") if isinstance(gen.get("model"), str) and gen["model"].strip() else (
        GENERATOR_MODELL)
    _usage.add_usage(usage_acc, {
        "prompt": _zahl(usage.get("prompt_tokens")), "cached": _zahl(usage.get("cached_tokens")),
        "completion": _zahl(usage.get("completion_tokens")), "reasoning": 0,
        "model": modell.strip()[:100]}, phase, ms=_zahl(usage.get("duration_ms")) or None)


async def _vom_generator(anfrage: dict[str, Any] | AnfrageV2, frist_s: float,
                         transport: httpx.AsyncBaseTransport | None, *, vorgaben: str = "",
                         usage_acc: dict[str, Any] | None = None, phase: str = PHASE
                         ) -> dict[str, Any]:
    basis = get_settings().topic_tree_generator_url.rstrip("/")
    if not basis:
        raise TreiberFehler("GENERATOR_NOT_CONFIGURED",
                            "TOPIC_TREE_GENERATOR_URL ist leer; der Treiber 'generator' braucht "
                            "die Adresse des Themenbaumgenerators.")
    url = basis + PFAD
    rumpf = mit_vorgaben(_rumpf(anfrage), vorgaben)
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
    verbrauch_buchen(roh, usage_acc, phase)       # vor der Prüfung: verbraucht ist verbraucht
    return generator_antwort(roh)


async def erzeuge_baum(anfrage: dict[str, Any] | AnfrageV2, *, treiber: Treiber | None = None,
                       llm: LlmJson | None = None, frist_s: float = FRIST_S,
                       transport: httpx.AsyncBaseTransport | None = None, vorgaben: str = "",
                       usage_acc: dict[str, Any] | None = None, phase: str = PHASE
                       ) -> dict[str, Any]:
    """Anfrage v2 → Antwort v2. ``treiber`` ohne Angabe aus ``TOPIC_TREE_DRIVER``.

    ``vorgaben`` (TV-1): Text der Redaktion aus dem Ablauf — lokal Systemteil, beim Generator in
    ``hints.context``. ``usage_acc``/``phase``: lokal bucht die Naht ``llm`` selbst, beim
    Generator wird hier gebucht.

    Wirft ``AnfrageFehler`` (beide), ``VerfahrenFehler`` (lokal) oder :class:`TreiberFehler`
    (Generator). ``transport`` nur für Tests (``httpx.MockTransport``)."""
    wahl = treiber or get_settings().topic_tree_driver
    if wahl == "generator":
        return await _vom_generator(anfrage, frist_s, transport, vorgaben=vorgaben,
                                    usage_acc=usage_acc, phase=phase)
    # ``classic`` betrifft nur, wer NEUE Entwürfe baut (TE-6) — v2 selbst läuft dann lokal
    return await erzeuge(anfrage, llm=llm, frist_s=frist_s, vorgaben=vorgaben)
