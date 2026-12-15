"""Einsatzkontexte (``preset``): Rahmen, Hinweise und empfohlene Form unter einem Namen.

Herkunft: die ``*.json`` sind unverändert aus ``app/presets/data/`` des Themenbaumgenerators
(``854ec1d``, Apache-2.0), dieses Modul folgt ``app/presets/__init__.py``. Abweichung: nur die
mitgelieferten Kontexte (kein ``PRESETS_DIR``).
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from boerdi.themenbaum_v2.schema_anfrage import Frame, Shape

_ORT = Path(__file__).parent


class PresetHints(BaseModel):
    model_config = ConfigDict(extra="forbid")
    context: str | None = Field(None, max_length=2000)
    order: str | None = Field(None, max_length=200)


class Preset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    description: str = Field("", max_length=2000)
    frame: Frame = Field(default_factory=Frame)
    hints: PresetHints = Field(default_factory=PresetHints)
    shape: Shape | None = None


@cache
def presets() -> dict[str, Preset]:
    """Alle mitgelieferten Kontexte nach Name; eine kaputte Datei wirft (kein stilles Fehlen)."""
    return {p.stem: Preset.model_validate(json.loads(p.read_text(encoding="utf-8")))
            for p in sorted(_ORT.glob("*.json"))}


def preset(name: str | None) -> Preset | None:
    return presets().get(name) if name else None
