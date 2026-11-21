"""S1 (Plan 2026-11-20): der Bestätigungs-Chip gehört zu GENAU EINER offenen Abnahme.

Bis hier war „Ja, so ausführen“ gewöhnlicher Text. Im Folgezug löste ihn jede glatte Zustimmung
ein (``domain/zustimmung.is_affirmation``) — er trug nichts, was ihn an die Vorschau band, unter
der er stand. Ein alter Chip (vorgemerkt, verspätet, aus einem zweiten Fenster) bestätigte so eine
neuere Vorschau, die die Person nie gesehen hat.

Jetzt trägt jede offene Abnahme eine zufällige Kennung (``write_confirm.remember_pending`` ruft
:func:`neue_kennung`), und der Chip ist eine Direkt-Aktion :data:`AKTION` mit dieser Kennung.
Eingelöst wird per Chip nur, wenn sie zur offenen Abnahme passt (:func:`passt`); geprüft wird in
``services/write_approval`` — an beiden Stellen, die über die Zustimmung urteilen.

Die Kennung ist **kein Geheimnis und kein Recht**: sie steht im Chip beim Client. Wer einlösen
darf, entscheiden weiter Aufrufer, Schreibrecht und Frist; der Schlüssel des Servers verlässt die
Sitzung nie. Sie sagt nur, WELCHE Vorschau gemeint ist.

Rein (ohne Abhängigkeiten), wie ``domain/wahl_knopf``.
"""

from __future__ import annotations

import hmac
import json
import secrets
from typing import Any, Final

#: Die Direkt-Aktion des Bestätigungs-Chips (``graph/nodes/preflight``).
AKTION: Final = "abnahme_bestaetigen"
#: Das Feld der Kennung — im Merkposten der Abnahme und in den Parametern des Chips.
FELD: Final = "id"
#: So lang darf eine Kennung aus der Anfrage sein (unsere hat 16 Zeichen).
_HOECHSTENS: Final = 64


def neue_kennung() -> str:
    """Eine frische, nicht erratbare Kennung für eine offene Abnahme (16 Zeichen, 96 Bit)."""
    return secrets.token_urlsafe(12)


def knopf(label: str, abnahme: Any) -> str | None:
    """Der Chip ``__action__|<Label>|abnahme_bestaetigen|{"id": …}`` zur offenen ``abnahme`` —
    ``None`` ohne Abnahme oder ohne Kennung: ein Chip, der nichts einlösen kann, wird nicht
    gezeigt, und als gewöhnlicher Text gälte er wieder jeder Vorschau."""
    kennung = abnahme.get(FELD) if isinstance(abnahme, dict) else None
    if not isinstance(kennung, str) or not kennung:
        return None
    return (f"__action__|{label.replace('|', '/')}|{AKTION}|"
            + json.dumps({FELD: kennung}, ensure_ascii=False))


def kennung(action: str | None, params: Any) -> str | None:
    """Die Kennung, die dieser Zug als Bestätigungs-Chip mitbringt — ``None``, wenn er keiner ist;
    ``""`` für einen Chip ohne brauchbare Kennung (er passt nie).

    Brauchbar ist nur kurzer ASCII-Text, wie :func:`neue_kennung` ihn prägt (S1-Review, Befund
    4): JSON darf ein einzelnes Surrogat tragen (U+D800), und das warf beim Vergleich in
    :func:`passt` (``encode``) — im ersten Knoten des Zugs, also als HTTP 500."""
    if action != AKTION:
        return None
    wert = params.get(FELD) if isinstance(params, dict) else None
    brauchbar = isinstance(wert, str) and wert.isascii() and len(wert) <= _HOECHSTENS
    return wert if brauchbar else ""


def passt(chip: str | None, abnahme: Any) -> bool:
    """Gehört der Chip zu dieser offenen Abnahme? Nur bei gleicher, nicht leerer Kennung — eine
    Abnahme ohne Kennung (Sitzung von vor S1) nimmt keinen Chip."""
    gemerkt = abnahme.get(FELD) if isinstance(abnahme, dict) else None
    if not chip or not isinstance(gemerkt, str) or not gemerkt:
        return False
    # ``compare_digest`` nimmt Text nur als ASCII — und nichts anderes ist eine Kennung
    return chip.isascii() and gemerkt.isascii() and hmac.compare_digest(chip, gemerkt)
