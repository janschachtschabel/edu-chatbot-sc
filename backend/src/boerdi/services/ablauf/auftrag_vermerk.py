"""Was aus einer Freigabe-Box wurde (Review UE-E, Gegenprüfung): Vermerk in der Sitzung und der Satz
für einen zweiten Klick.

Nach einem unklaren Netzfehler öffnet das Widget die Box wieder. War die Entscheidung doch da, sagt
der zweite Klick, was daraus wurde — nie „geändert wurde nichts“, wenn die Erschließung lief. Er
startet und stoppt nichts.

Der Vermerk (:data:`KEY`) liegt in ``entities`` der Sitzung (``_``: nie in Debug, Verlauf oder
Kennzeile), gebunden an Aufrufer und Kennung der Vorlage. Er trägt nie den Schlüssel und nie die
Job-ID, nur deren Kürzel. Läuft ein Auftrag, zählt sein Stand in der Datenbank bzw. beim Träger.
"""

from __future__ import annotations

import logging
from typing import Any, Final

from boerdi.domain.config_models.kestra_flows import METADATEN_FLOW
from boerdi.i18n import bot_text
from boerdi.services.ablauf import treiber
from boerdi.services.mcp.auth import aufrufer_kennung

logger = logging.getLogger(__name__)

KEY: Final = "_auftrag_entschieden"
#: So viele Entscheidungen bleiben gemerkt — ältere Boxen bekommen den neutralen Satz.
_HOECHSTENS: Final = 5

#: Die Person hat freigegeben; ob der Start ankam, ist (noch) nicht festgehalten.
FREIGEGEBEN: Final = "freigegeben"
#: Der Auftrag läuft und steht am Vorgang.
GESTARTET: Final = "gestartet"
#: Gestartet, aber nicht festzuhalten: wieder beendet bzw. offen, ob er noch läuft.
BEENDET: Final = "beendet"
UNKLAR: Final = "unklar"
#: Es lief nichts an: abgelehnt, abgebrochen, durch eine neue Vorschau ersetzt.
NICHT_GESTARTET: Final = "nicht_gestartet"
VERWORFEN: Final = "verworfen"
NEU: Final = "neu"

_SATZ: Final = "action.ablauf.auftragEntschieden."


def _liste(entities: dict[str, Any]) -> list[dict[str, Any]]:
    roh = entities.get(KEY)
    return [e for e in roh if isinstance(e, dict)] if isinstance(roh, list) else []


def merken(entities: dict[str, Any], kennung: str, stand: str, *, flow: str = "",
           vorgang: str = "", schritt: str = "", kuerzel: str = "",
           stapel: bool = False) -> None:
    """Die Entscheidung zur Vorlage ``kennung``; leere Angaben behalten den früheren Wert.
    ``stapel``: der Auftrag läuft in Teilen — jeder Teil hat eine eigene Job-ID."""
    alt = eintrag(entities, kennung) or {}
    neu = {"id": kennung, "caller": aufrufer_kennung(), "stand": stand}
    for name, wert in (("flow", flow), ("vorgang", vorgang), ("schritt", schritt),
                       ("kuerzel", kuerzel), ("stapel", stapel)):
        neu[name] = wert or alt.get(name) or ""
    entities[KEY] = [*(e for e in _liste(entities) if e.get("id") != kennung), neu][-_HOECHSTENS:]


def eintrag(entities: dict[str, Any], kennung: Any) -> dict[str, Any] | None:
    """Der Vermerk zu dieser Vorlage — nur für denselben Aufrufer."""
    if not kennung:
        return None
    return next((e for e in _liste(entities) if e.get("id") == kennung
                 and e.get("caller") == aufrufer_kennung()), None)


def kann_geschrieben_haben(entities: dict[str, Any], kennung: Any) -> str | None:
    """Der Stand, wenn zur wartenden Vorlage ``kennung`` schon einmal ein Start hinausging (oder
    hinausgegangen sein kann) — sonst ``None``. Der Lauf wartet dann noch, weil sich der Start
    nicht festhalten ließ."""
    stand = (eintrag(entities, kennung) or {}).get("stand")
    return stand if stand in (FREIGEGEBEN, BEENDET, UNKLAR) else None


def was(flow: Any, lang: str) -> str:
    return bot_text(lang, _SATZ + ("wasMetadaten" if flow == METADATEN_FLOW else "wasAuftrag"))


async def _stand_des_auftrags(session: Any, e: dict[str, Any]) -> str:
    """``laeuft``, ``fertig``, ``fehler``, ``abgebrochen``, ``unklar`` oder ``vorbei`` (nicht mehr
    zuzuordnen)."""
    from boerdi.services.ablauf import auftrag_zug
    from boerdi.services.ablauf import zug_basis as basis
    from boerdi.services.auftraege import ablage, client, mcp_starter

    a = await ablage.letzter(session, e["vorgang"], e["schritt"])
    if a is None:
        return "vorbei"
    if e["kuerzel"] and client.kuerzel(a.job_id) != e["kuerzel"] and not e["stapel"]:
        return "vorbei"                     # ein späterer Auftrag desselben Schritts
    if a.status != ablage.LAEUFT:
        # ohne Kürzel (der Vermerk kam nicht mehr zustande) kann es ein früherer Auftrag sein
        return a.status if e["kuerzel"] else "vorbei"
    if mcp_starter.ist_offen(a.job_id):
        return UNKLAR                       # der Start blieb ohne klare Antwort
    if e["stapel"] or not auftrag_zug.abrufbar(a.job_id):
        return "laeuft"                     # weitere Teile folgen bzw. hier nicht abzufragen
    await basis.frei(session)               # M7: keine Transaktion über den Netzaufruf
    try:
        return (await auftrag_zug.stand_von(a.job_id)).status
    except client.AuftragFehler as fehler:
        logger.info("Freigabe: Stand des Auftrags nicht abrufbar (%s)", fehler.grund)
        return UNKLAR if fehler.grund in ("job_unbekannt", "unbekannt") else "laeuft"


async def satz(session: Any, entities: dict[str, Any], kennung: Any, lauf: Any, lang: str, *,
               freigeben: bool) -> str:
    """Der Satz zu einem Klick auf eine Box, die nicht mehr offen ist."""
    e = eintrag(entities, kennung)
    lauf = lauf if isinstance(lauf, dict) else {}
    if e is None:
        return bot_text(lang, _SATZ + "unbekannt")
    stand = e["stand"]
    wartet_auftrag = lauf.get("status") == treiber.WARTET_AUFTRAG
    if stand == VERWORFEN:
        return bot_text(lang, _SATZ + ("verworfenFreigeben" if freigeben else "verworfen"))
    if stand == NEU:
        return bot_text(lang, _SATZ + NEU)
    name = was(e["flow"], lang)
    if stand == NICHT_GESTARTET:
        return bot_text(lang, _SATZ + "nichtGestartet", was=name)
    if stand == GESTARTET or (stand == FREIGEGEBEN and wartet_auftrag):
        stand = await _stand_des_auftrags(session, e)
    elif stand == FREIGEGEBEN:
        wartet = (lauf.get("status") == treiber.WARTET_FREIGABE
                  and lauf.get("freigabe_id") == kennung)
        stand = UNKLAR if wartet else "vorbei"
    text = bot_text(lang, _SATZ + stand, was=name)
    if freigeben:
        return text
    text = bot_text(lang, _SATZ + "nichtAbgebrochen", satz=text)
    if stand == "laeuft" and wartet_auftrag:        # nur dann steht der Chip darunter
        text += " " + bot_text(lang, _SATZ + "stoppen",
                               knopf=bot_text(lang, "action.ablauf.auftragAbbrechenKnopf"))
    return text
