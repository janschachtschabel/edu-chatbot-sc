"""Fach und Bildungsstufe eines Entwurfs auf das WLO-Vokabular abbilden (Anschluss N2 → N3, Plan
2026-11-19).

Die Prüfer des Entwurfs (``ui_module/strukturentwurf.fach``/``bildungsstufe``) sind rein und
synchron; das Vokabular (``mcp/vokabular_labels``) ist async. Darum gleicht der Dienst den fertigen
Entwurf hier an — Wurzel und jeden Punkt:

- **Treffer** (nur genau oder über einen Alias, ``fach_geprueft``/``stufe_geprueft``; unscharfe
  Treffer zählen fürs Schreiben nicht) → das Label des Vokabulars („Erdkunde“ → „Geografie“). Eine
  Stufe nur, wenn das Label eine der Bildungsstufen des Entwurfs ist (das Schema kennt nur diese).
- **Kein Treffer → leer, mit Hinweis** („Fach „Wirtschaft“ ist nicht im WLO-Vokabular – deshalb
  leer.“; N1/N2-Review, Befund 3). Das Schema des Entwurfs hat kein Hinweisfeld; der Dienst hängt
  die Hinweise an den Text an die KI, die sie der Person nennt. So hält es auch die Vorbelegung
  (N2: nur ein Treffer belegt vor), und ein unbekanntes Fach reiste ohnehin nicht zum MCP mit
  (``werkzeuge._baum_aus_entwurf``, SW-2).
- TV-3 (Plan 2026-12-15): der Entwurf ist ein Baum v2 — Rahmen und Punkte tragen URIs, die das
  Verfahren schon gegen das Vokabular prüft. Anzugleichen bleibt nur Freitext unter
  ``metadata.generation.boerdi`` (``fach``/``bildungsstufe`` der Wurzel, ``knoten.<key>.fach``):
  ein Treffer wird URI im Rahmen bzw. am Punkt (Punkte ohne eigenen Wert erben ihn, „wie oben“),
  sonst fällt der Freitext mit Hinweis weg.
- **Ohne Vokabular** gelten die Prüfer des Entwurfs — es ändert sich nichts, kein Hinweis.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.services.mcp import vokabular_labels
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, vokabular
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module.rahmen import name_fuer_ki

logger = logging.getLogger(__name__)

_FELDER: Final = ("fach", "bildungsstufe")
_NAME: Final = {"fach": "Fach", "bildungsstufe": "Bildungsstufe"}
#: Feld des Entwurfs → Feld des Vokabulars (``themenbaum_v2.vokabular``).
_VOKABULAR: Final = {"fach": "fach", "bildungsstufe": "stufe"}
_HINWEIS: Final = "{name} „{wert}“ ist nicht im WLO-Vokabular – deshalb leer."


@dataclass(frozen=True, slots=True)
class Angeglichen:
    daten: dict[str, Any]
    #: Je verworfenem Wert ein Satz für die Person (über die KI), ohne Doppel.
    hinweise: list[str] = field(default_factory=list)


async def angleichen(daten: dict[str, Any]) -> Angeglichen:
    """Eine Kopie von ``daten`` mit Fach und Stufe aus dem Vokabular (oder ohne sie) und die
    Hinweise zu verworfenen Werten."""
    neu = copy.deepcopy(b.lesen(daten) or daten)   # TV-3: ein alter Entwurf über den Lese-Adapter
    gemerkt: dict[tuple[str, str], str | None] = {}
    hinweise: list[str] = []

    def verworfen(feld: str, wert: str) -> None:
        satz = _HINWEIS.format(name=_NAME[feld], wert=name_fuer_ki(wert, 60))
        if satz not in hinweise:
            hinweise.append(satz)

    async def label(feld: str, wert: Any) -> str | None:
        if not isinstance(wert, str):
            return None
        if (feld, wert) in gemerkt:
            return gemerkt[(feld, wert)]
        pruefen = (vokabular_labels.fach_geprueft if feld == "fach"
                   else vokabular_labels.stufe_geprueft)
        abbildung = await pruefen(wert)
        ergebnis = se.fach(abbildung.label) if feld == "fach" else abbildung.label
        if feld == "bildungsstufe" and ergebnis is not None and ergebnis not in se.BILDUNGSSTUFEN:
            # Review N3, MINOR 7: nie still — ein Label, das der Entwurf nicht kennt
            logger.info("Entwurf: Stufe %r aus dem Vokabular unbekannt, verworfen", ergebnis[:60])
            verworfen(feld, ergebnis)
            ergebnis = None
        elif abbildung.verworfen:
            verworfen(feld, abbildung.verworfen)
        gemerkt[(feld, wert)] = ergebnis
        return ergebnis

    angaben = b.boerdi(neu)
    for feld in _FELDER:
        if feld not in angaben:
            continue
        wert = await label(feld, angaben[feld])
        b.boerdi_schreiben(neu).pop(feld, None)
        if wert and (uri := vokabular.uri_fuer(_VOKABULAR[feld], wert)):
            _in_rahmen(neu, _VOKABULAR[feld], uri)
        elif wert:                       # ohne Vokabular (oder ohne URI): Freitext bleibt
            b.boerdi_schreiben(neu)[feld] = wert
    for p in list(b.punkte(neu)):
        if "fach" not in p.extras:
            continue
        wert = await label("fach", p.extras["fach"])
        if wert and (uri := vokabular.uri_fuer("fach", wert)):
            baum_bau.knoten_extra(neu, p.key, "fach", None)
            p.knoten.setdefault("properties", {})[b.PROPERTY["fach"]] = [uri]
        else:
            baum_bau.knoten_extra(neu, p.key, "fach", wert or None)
    if neu.get("metadata"):
        neu["metadata"]["vocab_labels"] = baum_bau.vocab_labels(neu)
    return Angeglichen(neu, hinweise)


def _in_rahmen(baum: dict[str, Any], feld: str, uri: str) -> None:
    """Die URI in den Rahmen; Punkte ohne eigenen Wert erben sie (wie „wie oben“ im alten
    Format)."""
    meta = baum.setdefault("metadata", {})
    if not isinstance(meta.get("generation"), dict):
        meta["generation"] = {}
    frame = meta["generation"].setdefault("frame", {})
    frame[b.FRAME[feld]] = [uri]
    for p in b.punkte(baum):
        props = p.knoten.setdefault("properties", {})
        if not p.uris(feld):
            props[b.PROPERTY[feld]] = [uri]
