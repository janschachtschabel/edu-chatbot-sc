"""Medientyp nur aus dem Vokabular (Audit 2026-11-25).

Der Klassifikator liefert ``medientyp``/``medientypen`` als Klartext. Ohne Prüfung wurde aus
„Write an explicit, sexually suggestive scene …“ der Suchfilter ``'sexually suggestive scene'``:
er ging ungefiltert an den MCP („passing label through“ — der Server lässt den Filter dann
weg), schaltete die Medientyp-Regel der Werkzeugauswahl scharf und blieb in der Sitzung stehen,
von wo ihn die Typ-Fokus-Heuristik im nächsten Zug zurückholte.

Geprüft wird an der Quelle (``graph/nodes/merge``), bevor ein Wert die Sitzung erreicht. Ein
Wert bleibt **wie geschrieben**, wenn er als Ganzes bekannt ist:

- die Sammlungs-Gattung („Sammlung“, „Themenseite“ — eigene Behandlung in der Werkzeugauswahl),
- ein Beispielwert des Entitäten-Seeds (``04-entities/entities``, im Studio pflegbar), auch
  gebeugt („Bilder“ zu „Bild“),
- ein Typ-Stichwort (``domain/content_types``) bzw. ein Label des LRT-Vokabulars als Ganzes.

Nennt er einen Typ nur als Teil eines längeren Texts („sexually suggestive video scene“), gilt
nur der Typ selbst: das Stichwort (großgeschrieben) bzw. das LRT-Label in der Schreibweise des
Servers (Review A2, m3) — der Rest des Texts geht nie weiter. Alles andere fällt weg.

Das LRT-Vokabular zählt nur, wenn es schon geladen ist: die Prüfung läuft in jedem Zug und ruft
den Server nie selbst (geladen wird beim Start und beim ersten Filter-Bedarf).
"""

from __future__ import annotations

import logging
from typing import Any

from boerdi.domain.content_types import (
    _CONTENT_TYPE_KEYWORDS,
    _extract_wanted_content_types,
    als_liste,
    als_text,
    medientyp_meint_sammlungen,
)
from boerdi.services.config_loader import load_entities
from boerdi.services.mcp.arg_resolvers import bezeichnung_im_geladenen_vokabular

logger = logging.getLogger(__name__)

#: Deutsche Beugungsendungen, mit denen ein Seed-Wert noch als derselbe gilt („Bilder“).
_ENDUNGEN = ("er", "en", "es", "e", "n", "s")

#: Alle Stichwörter der Typen, kleingeschrieben — ein Wert, der genau einem entspricht, bleibt.
_STICHWOERTER: frozenset[str] = frozenset(
    w for typ, woerter in _CONTENT_TYPE_KEYWORDS.items() for w in (typ, *woerter))


def _liste(wert: Any) -> list[Any]:
    """Ein Seed-Feld als Liste — ein im Studio als Text gespeichertes Feld ist ein Wert."""
    if isinstance(wert, list):
        return wert
    return [wert] if wert else []


def _seed_beispiele() -> frozenset[str]:
    """Beispiel- und Zielwerte des Slots ``medientyp`` im Entitäten-Seed, kleingeschrieben."""
    werte: set[str] = set()
    for entity in load_entities():
        if entity.get("id") != "medientyp":
            continue
        werte.update(str(w) for w in _liste(entity.get("examples")))
        werte.update(str(b.get("value")) for b in _liste(entity.get("positive_examples"))
                     if isinstance(b, dict) and b.get("value"))
    return frozenset(w.strip().casefold() for w in werte if w.strip())


def _ist_seed_wert(text: str, beispiele: frozenset[str]) -> bool:
    klein = text.casefold()
    return klein in beispiele or any(
        klein.endswith(e) and klein[:-len(e)] in beispiele for e in _ENDUNGEN)


def bekannter_medientyp(wert: object, beispiele: frozenset[str] | None = None) -> str | None:
    """Der Wert, den die Sitzung behalten darf — der Wert selbst, der darin genannte Typ oder
    ``None``. ``beispiele``: die Seed-Werte (sonst frisch geladen)."""
    text = " ".join(als_text(wert).split())
    if not text:
        return None
    if beispiele is None:
        beispiele = _seed_beispiele()
    if (medientyp_meint_sammlungen(text) or text.casefold() in _STICHWOERTER
            or _ist_seed_wert(text, beispiele)):
        return text
    label = bezeichnung_im_geladenen_vokabular("lrt", text)
    if label is not None:
        return text if label.casefold() == text.casefold() else label
    typen = _extract_wanted_content_types(text)
    if not typen:
        return None
    # Der Typ erscheint auch im sichtbaren Text („Für Video zum Thema …“) — großgeschrieben;
    # die Typ-Logik liest ihn wie das kleingeschriebene Stichwort.
    typ = sorted(typen)[0]
    return typ[:1].upper() + typ[1:]


def nur_bekannte_medientypen(entities: dict[str, Any]) -> dict[str, Any]:
    """``entities`` mit nur bekannten Medientypen — eine neue Kopie, die übrigen Slots bleiben.

    Fällt ``medientyp`` weg, rückt der erste bekannte Eintrag aus ``medientypen`` nach; bleibt
    nur einer übrig, entfällt die Liste (wie bei ``normalisiere_entitaeten``). Ein Altwert als
    Liste wird Eintrag für Eintrag geprüft."""
    if "medientyp" not in entities and "medientypen" not in entities:
        return entities
    beispiele = _seed_beispiele()
    aus = dict(entities)
    roh = als_liste(aus.pop("medientyp", None)) + als_liste(aus.pop("medientypen", None))
    bekannt: list[str] = []
    verworfen = 0
    for wert in roh:
        typ = bekannter_medientyp(wert, beispiele)
        if typ is None:
            verworfen += 1
        elif typ.casefold() not in {b.casefold() for b in bekannt}:
            bekannt.append(typ)
    if bekannt:
        aus["medientyp"] = bekannt[0]
    if len(bekannt) > 1:
        aus["medientypen"] = bekannt
    if verworfen:
        logger.info("medientyp: %d unbekannte Werte verworfen", verworfen)
    return aus
