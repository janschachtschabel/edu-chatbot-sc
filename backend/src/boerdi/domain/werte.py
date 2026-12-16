"""Kleine, reine Wertehelfer, die mehrere Schichten teilen (TV-8, Review 1, NIT 12 / Review 3, H).

- :func:`zeile` — ein Wert als EINE Zeile (Leerraum zusammengefasst), gekürzt;
- :func:`nummer` — die feste Nummer ``i`` einer Datei (ganze Zahl ≥ 0, kein ``bool``);
- :data:`UUID_MUSTER` / :data:`UUID` — die Form einer Knotenkennung (nodeId) des Repositoriums.
"""

from __future__ import annotations

import re
from typing import Any, Final

#: Eine Knotenkennung des Repositoriums (UUID, Groß- oder Kleinbuchstaben).
UUID_MUSTER: Final = (r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}"
                      r"-[0-9a-fA-F]{12}$")
UUID: Final = re.compile(UUID_MUSTER)


def zeile(wert: Any, zeichen: int) -> str:
    """``wert`` als eine Zeile ohne doppelten Leerraum, höchstens ``zeichen`` Zeichen."""
    return " ".join(str(wert or "").split())[:zeichen]


def nummer(wert: Any) -> int | None:
    """Eine feste Nummer (ganze Zahl ≥ 0) oder ``None``."""
    return wert if isinstance(wert, int) and not isinstance(wert, bool) and wert >= 0 else None
