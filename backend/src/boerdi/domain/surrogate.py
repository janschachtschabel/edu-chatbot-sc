"""Einzelne Surrogate in Daten vom Client ersetzen (Review UE-E, Befund 4).

JSON darf ein halbes Zeichen tragen (``"\\ud83e"``, etwa ein nach UTF-16 gekürztes Emoji). Python
nimmt es an, UTF-8 und JSONB nicht: das Speichern des Zugs scheiterte.
``startdaten.text_bereinigt`` lässt solche Zeichen (Kategorie ``Cs``) weg, zieht aber auch Zeilen
zusammen und löscht den Emoji-Verbinder — für mehrzeiligen Freitext der Person zu viel. Hier wird
nur das halbe Zeichen zu U+FFFD.
"""

from __future__ import annotations

import json
import re
from typing import Any, Final

#: Echte Paare setzt der JSON-Leser zusammen — was übrig bleibt, ist einzeln.
_SURROGAT: Final = re.compile(r"[\ud800-\udfff]")


def ersetzt(daten: dict[str, Any]) -> dict[str, Any]:
    """``daten`` (JSON) ohne einzelne Surrogate, auch in Schlüsseln — ohne Fund dasselbe Objekt."""
    text = json.dumps(daten, ensure_ascii=False)
    return json.loads(_SURROGAT.sub("\ufffd", text)) if _SURROGAT.search(text) else daten
