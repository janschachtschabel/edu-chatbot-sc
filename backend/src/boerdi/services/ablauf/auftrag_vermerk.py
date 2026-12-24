"""Was aus einer Freigabe-Box wurde (Review UE-E, Gegenprüfung): Vermerk in der Sitzung und der Satz
für einen zweiten Klick.

Nach einem unklaren Netzfehler öffnet das Widget die Box wieder. War die Entscheidung doch da, sagt
der zweite Klick, was daraus wurde. Er startet und stoppt nichts. Gesagt wird nur, was belegt ist;
sonst der neutrale Satz (``vorbei``, ``unklar``, ``unbekannt``).

Der Vermerk (:data:`KEY`) liegt in ``entities`` der Sitzung (``_``: nie in Debug, Verlauf oder
Kennzeile), je Kennung der Vorlage. Er trägt nie den Schlüssel und nie die Job-ID, nur deren Kürzel.
Läuft ein Auftrag, zählt sein Stand in der Datenbank bzw. beim Träger.

„Nichts überschrieben“ hängt nicht an der Kennung, sondern an Lauf und Schritt
(:func:`kann_geschrieben_haben`): eine neue Vorschau hat eine neue Kennung, der frühere Start zählt
weiter.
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
#: So viele Entscheidungen bleiben gemerkt — ältere Boxen bekommen den neutralen Satz. Einträge aus
#: :data:`_START_MOEGLICH` zählen nicht mit und bleiben.
_HOECHSTENS: Final = 5

#: Die Person hat freigegeben; ob der Start ankam, ist (noch) nicht festgehalten.
FREIGEGEBEN: Final = "freigegeben"
#: Der Auftrag ging hinaus und steht am Vorgang. Als Satz: gestartet, der Stand ist nicht abrufbar.
GESTARTET: Final = "gestartet"
#: Der Start ließ sich nicht festhalten: der Auftrag läuft nicht mehr (abgebrochen oder schon
#: fertig) bzw. es ist offen, ob er läuft oder je startete.
BEENDET: Final = "beendet"
UNKLAR: Final = "unklar"
#: Es lief nichts an: abgelehnt, abgebrochen, durch eine neue Vorschau ersetzt.
NICHT_GESTARTET: Final = "nicht_gestartet"
VERWORFEN: Final = "verworfen"
NEU: Final = "neu"
#: Neutral: die Freigabe war da; was daraus wurde, ist nicht (mehr) zuzuordnen.
_VORBEI: Final = "vorbei"
#: Ein Start ging hinaus (oder kann es sein), steht aber nicht am Lauf — nur dieser Vermerk weiß es.
_START_MOEGLICH: Final = frozenset({FREIGEGEBEN, BEENDET, UNKLAR})

_SATZ: Final = "action.ablauf.auftragEntschieden."


def _liste(entities: dict[str, Any]) -> list[dict[str, Any]]:
    roh = entities.get(KEY)
    return [e for e in roh if isinstance(e, dict)] if isinstance(roh, list) else []


def merken(entities: dict[str, Any], kennung: str, stand: str, *, flow: str = "",
           vorgang: str = "", lauf: str = "", schritt: str = "", kuerzel: str = "",
           stapel: bool = False) -> None:
    """Die Entscheidung zur Vorlage ``kennung``; leere Angaben behalten den früheren Wert.
    ``lauf``: die Marke des Laufs (``lauf["start"]``). ``stapel``: der Auftrag läuft in Teilen —
    jeder Teil hat eine eigene Job-ID."""
    alt = eintrag(entities, kennung) or {}
    neu = {"id": kennung, "caller": aufrufer_kennung(), "stand": stand}
    for name, wert in (("flow", flow), ("vorgang", vorgang), ("lauf", lauf), ("schritt", schritt),
                       ("kuerzel", kuerzel), ("stapel", stapel)):
        neu[name] = wert or alt.get(name) or ""
    alle = [*(e for e in _liste(entities) if e.get("id") != kennung), neu]
    weg = [e["id"] for e in alle if e.get("stand") not in _START_MOEGLICH][:-_HOECHSTENS]
    entities[KEY] = [e for e in alle if e.get("id") not in weg]


def eintrag(entities: dict[str, Any], kennung: Any) -> dict[str, Any] | None:
    """Der Vermerk zu dieser Vorlage — nur für denselben Aufrufer."""
    if not kennung:
        return None
    return next((e for e in _liste(entities) if e.get("id") == kennung
                 and e.get("caller") == aufrufer_kennung()), None)


def start_nicht_festgehalten(entities: dict[str, Any], kennung: Any) -> bool:
    """Ging mit genau dieser Vorlage schon ein Start hinaus (oder kann es sein), obwohl der Lauf
    noch an ihr wartet? Dann ist sie verbraucht."""
    return (eintrag(entities, kennung) or {}).get("stand") in _START_MOEGLICH


def _des_schritts(entities: dict[str, Any], vorgang: Any, lauf: dict[str, Any]
                  ) -> list[dict[str, Any]]:
    """Die Vermerke dieses Laufs an seinem jetzigen Schritt, der jüngste zuletzt. Ohne den Aufrufer:
    den Lauf bewegt ohnehin nur seine Besitzerin."""
    ziel = (str(vorgang), str(lauf.get("start") or ""), str(lauf.get("schritt") or ""))
    return [e for e in _liste(entities)
            if (e.get("vorgang"), e.get("lauf"), e.get("schritt")) == ziel]


def kann_geschrieben_haben(entities: dict[str, Any], vorgang: Any, lauf: dict[str, Any]) -> bool:
    """Ging für diesen Lauf an diesem Schritt je ein Start hinaus — festgehalten
    (``treiber.GESTARTETE``) oder nicht (Vermerk)? Nur bei ``False`` ist „nichts überschrieben“
    belegt."""
    return (lauf.get("schritt") in (lauf.get(treiber.GESTARTETE) or [])
            or any(e.get("stand") in _START_MOEGLICH
                   for e in _des_schritts(entities, vorgang, lauf)))


def warnung(entities: dict[str, Any], vorgang: Any, lauf: dict[str, Any], lang: str) -> str | None:
    """Der Satz vor einer neuen Vorschau, wenn ein früherer Start noch laufen kann — die Person soll
    es wissen, bevor sie noch einmal freigibt."""
    offen = any(e.get("stand") in (FREIGEGEBEN, UNKLAR)
                for e in _des_schritts(entities, vorgang, lauf))
    return bot_text(lang, "action.ablauf.auftragErneutWarnung") if offen else None


def ausgang_unbekannt(entities: dict[str, Any], vorgang: Any, lauf: dict[str, Any]) -> None:
    """„Stand prüfen“ ging weiter, ohne den Ausgang zu kennen (offener Start, unbekannter Job) — in
    der Datenbank steht dann trotzdem ein Endstand, den der zweite Klick nicht behaupten darf."""
    letzter = next(reversed(_des_schritts(entities, vorgang, lauf)), None)
    if letzter is not None and letzter.get("stand") in (GESTARTET, FREIGEGEBEN):
        merken(entities, letzter["id"], UNKLAR)


def was(flow: Any, lang: str) -> str:
    return bot_text(lang, _SATZ + ("wasMetadaten" if flow == METADATEN_FLOW else "wasAuftrag"))


async def _stand_des_auftrags(session: Any, e: dict[str, Any], *, wartet: bool) -> str:
    """``laeuft``, ``fertig``, ``fehler``, ``abgebrochen``, :data:`GESTARTET` (nicht abfragbar),
    :data:`UNKLAR` oder :data:`_VORBEI`. ``wartet``: der Lauf wartet gerade auf diesen Auftrag."""
    from boerdi.services.ablauf import auftrag_zug
    from boerdi.services.ablauf import zug_basis as basis
    from boerdi.services.auftraege import ablage, client, mcp_starter

    a = await ablage.letzter(session, e["vorgang"], e["schritt"])
    if a is None:
        return _VORBEI
    if e["kuerzel"] and client.kuerzel(a.job_id) != e["kuerzel"] and not e["stapel"]:
        return _VORBEI                      # ein späterer Auftrag desselben Schritts
    if e["stapel"] and not wartet:
        return _VORBEI                      # der letzte Teil sagt nichts über die übrigen
    if mcp_starter.ist_offen(a.job_id):
        return UNKLAR                       # der Start blieb ohne klare Antwort
    if a.status != ablage.LAEUFT:
        # ohne Kürzel (der Vermerk kam nicht mehr zustande) kann es ein früherer Auftrag sein
        return a.status if e["kuerzel"] else _VORBEI
    if not auftrag_zug.abrufbar(a.job_id):
        return GESTARTET
    await basis.frei(session)               # M7: keine Transaktion über den Netzaufruf
    try:
        stand = (await auftrag_zug.stand_von(a.job_id)).status
    except client.AuftragFehler as fehler:
        logger.info("Freigabe: Stand des Auftrags nicht abrufbar (%s)", fehler.grund)
        return UNKLAR if fehler.grund in ("job_unbekannt", "unbekannt") else GESTARTET
    return _VORBEI if e["stapel"] and stand != ablage.LAEUFT else stand


async def satz(session: Any, entities: dict[str, Any], kennung: Any, vorgang: Any, lauf: Any,
               lang: str, *, freigeben: bool) -> str:
    """Der Satz zu einem Klick auf eine Box, die nicht mehr offen ist."""
    e = eintrag(entities, kennung)
    lauf = lauf if isinstance(lauf, dict) else {}
    if e is None:
        return bot_text(lang, _SATZ + "unbekannt")
    stand = e["stand"]
    if stand == VERWORFEN:
        return bot_text(lang, _SATZ + ("verworfenFreigeben" if freigeben else "verworfen"))
    if stand == NEU:
        return bot_text(lang, _SATZ + NEU)
    name = was(e["flow"], lang)
    if stand == NICHT_GESTARTET:
        return bot_text(lang, _SATZ + "nichtGestartet", was=name)
    # Wartet der Lauf auf den Auftrag DIESER Freigabe (nicht einer späteren am selben Schritt)?
    wartet = (lauf.get("status") == treiber.WARTET_AUFTRAG
              and _des_schritts(entities, vorgang, lauf)[-1:] == [e])
    if stand == GESTARTET or (stand == FREIGEGEBEN and wartet):
        stand = await _stand_des_auftrags(session, e, wartet=wartet)
    elif stand == FREIGEGEBEN:
        an_der_box = (lauf.get("status") == treiber.WARTET_FREIGABE
                      and lauf.get("freigabe_id") == kennung)
        stand = UNKLAR if an_der_box else _VORBEI
    text = bot_text(lang, _SATZ + stand, was=name)
    if freigeben:
        return text
    text = bot_text(lang, _SATZ + "nichtAbgebrochen", satz=text)
    if stand == "laeuft" and wartet:        # nur dann steht der Chip darunter
        text += " " + bot_text(lang, _SATZ + "stoppen",
                               knopf=bot_text(lang, "action.ablauf.auftragAbbrechenKnopf"))
    return text
