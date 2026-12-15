"""Die Prompts des Verfahrens (``*.md`` neben diesem Modul). Platzhalter ``{{name}}``.

Herkunft: die Dateien ``*.md`` sind unverändert aus ``app/prompts/`` des Themenbaumgenerators
``janschachtschabel/topic-tree-generator-11-2026`` (Stand ``854ec1d``, Apache-2.0) übernommen;
dieses Modul folgt ``app/prompts/__init__.py``. ``system.md`` ist der stabile Systemteil jedes
Aufrufs (Prompt-Cache) — nicht je Anfrage verändern.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

_ORT = Path(__file__).parent
_PLATZHALTER = re.compile(r"\{\{(\w+)\}\}")


@cache
def load(name: str) -> str:
    return (_ORT / f"{name}.md").read_text(encoding="utf-8")


def system() -> str:
    return load("system")


def render(name: str, **felder: str) -> str:
    vorlage = load(name)
    unbekannt = set(felder) - set(_PLATZHALTER.findall(vorlage))
    if unbekannt:
        raise ValueError(f"unbekannte Prompt-Felder für {name!r}: {sorted(unbekannt)}")
    return _PLATZHALTER.sub(lambda m: str(felder[m.group(1)]), vorlage)
