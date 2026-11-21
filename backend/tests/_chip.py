"""Testhilfe (S1, Plan 2026-11-20): der Bestätigungs-Chip einer offenen Abnahme."""

from __future__ import annotations

import json
from typing import Any

from boerdi.domain import abnahme_chip
from boerdi.i18n.bot_text import bot_text


def bestaetigungs_chip(abnahme: Any, lang: str = "de") -> str | None:
    """Der Chip „Ja, so ausführen“ mit der Kennung von ``abnahme`` (dem Merkposten
    ``_pending_write``) — so, wie ihn jede Antwort mit Vorschau zeigen muss."""
    return abnahme_chip.knopf(bot_text(lang, "action.write.confirmChip"), abnahme)


def chip_teile(chip: str) -> tuple[str, str, dict]:
    """Label, Aktion und Parameter eines Chips — so, wie das Widget ihn zerlegt
    (``frontend/projects/ui/src/chips/action-qr.ts``: nur die ersten drei ``|``)."""
    vorsatz, label, aktion, roh = chip.split("|", 3)
    assert vorsatz == "__action__"
    return label, aktion, json.loads(roh)
