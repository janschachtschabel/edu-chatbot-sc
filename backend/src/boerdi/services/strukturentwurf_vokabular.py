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
  ``metadata.generation.boerdi`` (``fach``/``bildungsstufe``/``zielgruppe`` der Wurzel — je ein
  Text oder eine Liste, Plan 2026-12-16 MS-E1 —, ``knoten.<key>.fach``): jeder Wert einzeln; ein
  Treffer kommt als URI zum Rahmen bzw. an den Punkt (Punkte ohne eigenen Wert erben ihn, „wie
  oben“), sonst fällt der Wert mit Hinweis weg. Zielgruppen prüft nur der Schnappschuss
  (``intendedEndUserRole``), kein MCP.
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

_FELDER: Final = ("fach", "bildungsstufe", "zielgruppe")
_NAME: Final = se.NAME
#: Feld des Entwurfs → Feld des Vokabulars (``themenbaum_v2.vokabular``).
_VOKABULAR: Final = se.RAHMEN_FELDER
_HINWEIS: Final = "{name} „{wert}“ ist nicht im WLO-Vokabular – deshalb leer."
#: MS-Fix BE, Befund 11: mehr Werte, als der Rahmen trägt.


@dataclass(frozen=True, slots=True)
class Angeglichen:
    daten: dict[str, Any]
    #: Je verworfenem Wert ein Satz für die Person (über die KI), ohne Doppel.
    hinweise: list[str] = field(default_factory=list)


async def angleichen(daten: dict[str, Any]) -> Angeglichen:
    """Eine Kopie von ``daten`` mit Fach und Stufe aus dem Vokabular (oder ohne sie) und die
    Hinweise zu verworfenen Werten."""
    neu = copy.deepcopy(daten)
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
        if feld == "zielgruppe":
            # MS-E3: für Zielgruppen gibt es kein Vokabular über den MCP — der Schnappschuss
            # (``themenbaum_v2/daten/intendedEndUserRole.json``) entscheidet
            uris, _ = se.abbilden(feld, wert)
            rolle = vokabular.label("rolle", uris[0]) if uris else None
            if rolle is None:
                verworfen(feld, wert)
            gemerkt[(feld, wert)] = rolle
            return rolle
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
        # MS-E3: ein Text oder eine Liste — jeder Wert einzeln
        treffer: list[str] = []
        bleibt: list[str] = []
        for text in se.werte(angaben[feld]):
            wert = await label(feld, text)
            if wert and (uri := vokabular.uri_fuer(_VOKABULAR[feld], wert)):  # type: ignore[arg-type]
                treffer.append(uri)
            elif wert:                   # ohne Vokabular (oder ohne URI): Freitext bleibt
                bleibt.append(wert)
        # MS-Fix BE, Befund 11: nie still gekürzt — weder die Werte (``se.werte``) noch der Rahmen
        roh = angaben[feld] if isinstance(angaben[feld], list) else []
        gekuerzt = len({w.casefold() for w in roh if isinstance(w, str)}) > se.RAHMEN_WERTE
        b.boerdi_schreiben(neu).pop(feld, None)
        if treffer:
            gekuerzt = _in_rahmen(neu, _VOKABULAR[feld], treffer) or gekuerzt
        if gekuerzt:
            hinweise.append(se.gekuerzt_satz(feld))
        if (frei := se.als_angabe(list(dict.fromkeys(bleibt)))) is not None:
            b.boerdi_schreiben(neu)[feld] = frei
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


def _in_rahmen(baum: dict[str, Any], feld: str, uris: list[str]) -> bool:
    """Die URIs zum Rahmen dazu (ohne Doppel, MS-E1); Punkte ohne eigenen Wert oder mit genau dem
    alten Rahmen folgen ihm (wie „wie oben“ im alten Format). ``True``, wenn Werte über die Grenze
    wegfielen. MS-E7: von der KI kommen höchstens :data:`se.RAHMEN_WERTE` dazu; der vorhandene
    Rahmen (von Hand, aus der Redaktion) bleibt ganz — bis :data:`se.GESPEICHERT_WERTE`."""
    alter = b.rahmen(baum)[feld]
    meta = baum.setdefault("metadata", {})
    if not isinstance(meta.get("generation"), dict):
        meta["generation"] = {}
    frame = meta["generation"].setdefault("frame", {})
    neu = list(dict.fromkeys(uris))
    alle = list(dict.fromkeys([*alter, *neu[:se.RAHMEN_WERTE]]))
    liste = alle[:se.GESPEICHERT_WERTE]
    frame[b.FRAME[feld]] = liste
    for p in b.punkte(baum):
        props = p.knoten.setdefault("properties", {})
        if not p.uris(feld) or sorted(p.uris(feld)) == sorted(alter):
            props[b.PROPERTY[feld]] = list(liste)
    # Review-Befund 4: nur die Kürzung der KI-Werte auf 20 meldet sich (der Satz nennt 20); die
    # Kürzung auf GESPEICHERT_WERTE ist unerreichbar — die Vokabulare haben weniger Werte.
    return len(neu) > se.RAHMEN_WERTE
