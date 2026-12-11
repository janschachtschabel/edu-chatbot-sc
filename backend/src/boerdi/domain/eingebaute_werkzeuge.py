"""Eingebaute Werkzeuge, die das Studio abschalten kann (Plan 2026-12-11, W1).

Gespeichert als ``werkzeuge_aus`` im Bereich ``01-base/engine``. Die übrigen eingebauten
Werkzeuge haben ihren Schalter schon anderswo (Materialtypen, UI-Module, Abläufe) und
werden dort geschaltet, damit es je Werkzeug nur eine Wahrheit gibt.
"""

from __future__ import annotations

import logging
from typing import Final

logger = logging.getLogger(__name__)

SCHALTBAR: Final = ("wissen_suchen", "dokument_lesen", "ui_inhaltsrahmen", "liefere_ergebnis")

#: Abschalten ändert, was die Person sieht: keine Box (Ergebnis als Text) bzw. kein
#: maschinenlesbares Ergebnis für den Gastgeber. Das Studio fragt vorher nach.
MIT_WARNUNG: Final = frozenset({"ui_inhaltsrahmen", "liefere_ergebnis"})

#: Steht im Systemteil, wenn die Box aus ist — sonst verlangten Rolle und Vorlagen ein
#: Werkzeug, das nicht im Katalog ist.
BOX_AUS_REGEL: Final = (
    "\n\nDie Box für Arbeitsergebnisse (``ui_inhaltsrahmen``) ist abgeschaltet. Schreibe "
    "Arbeitsergebnisse (Verlaufsplan, Arbeitsblatt, Fachtext usw.) vollständig als Markdown "
    "direkt in deine Antwort, mit Überschriften — auch wenn eine Anleitung die Box nennt."
)


def bereinigen(werte: object) -> list[str]:
    """Nur bekannte Namen, ohne Doppelte, in fester Reihenfolge. Unbekanntes fällt still weg
    (mit Log): ein Tippfehler darf den Bereich ``engine`` nie ungültig machen."""
    if not isinstance(werte, list | tuple | set | frozenset):
        return []
    fremd = [w for w in werte if w not in SCHALTBAR]
    if fremd:
        logger.warning("engine.werkzeuge_aus: unbekannte Namen verworfen: %s", fremd)
    return [n for n in SCHALTBAR if n in werte]
