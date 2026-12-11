"""Die Vorschau des Prompt-Anfangs der Agent-Schleife — für das Studio (ST-8d).

Was das Modell in einem Chat-Zug zuerst liest, stand bis hier nur im Code von
``respond_agent``: der Kopf aus Rolle, Anrede, Grenzen und Sprache (AG-3), dazu
die Wissens-Regel, dahinter der Master-Skill. Die Vorschau baut diesen stabilen
Anfang aus denselben Funktionen wie der Zug — ``agent_kopf.kopf``,
``WISSENS_REGEL``, ``master_skill.prompt_block`` — und ein Test hält fest, dass
er Wort für Wort gleich bleibt.

Was je Zug dazukommt (Einbettung, Seite, Verlauf, Nachricht), hängt an Dingen,
die es im Studio nicht gibt. Die Vorschau nennt diese Blöcke deshalb nur, in der
Reihenfolge des Zugs; das Studio sagt, wann sie erscheinen.
"""

from __future__ import annotations

import json
from typing import Any, Final

from boerdi.domain.eingebaute_werkzeuge import BOX_AUS_REGEL
from boerdi.i18n.locale import Locale
from boerdi.services import betriebsschalter, master_skill, material_vorlage
from boerdi.services.ablauf import vorschlag as ablauf_vorschlag
from boerdi.services.agent_knowledge import WISSENS_REGEL, wissen_werkzeug
from boerdi.services.agent_kopf import kopf
from boerdi.services.agent_tools import build_agent_tools
from boerdi.services.config_loader import load_engine, load_rag_config
from boerdi.services.schreibrecht import schreiben_erlaubt
from boerdi.ui_module.werkzeuge import modul_werkzeug_titel, modul_werkzeuge

#: Was ``respond_agent`` je Zug hinter den stabilen Anfang setzt, in dessen
#: Reihenfolge. ``result_schema`` ist kein eigener Block: der Satz dazu wird an
#: den Kopf gehängt, wenn die Einbettung ein Ergebnis-Schema erklärt.
#: ``last_shown`` (Paket C): was die Person zuletzt gesehen hat — nur, wenn es
#: etwas gibt (``agent_zugblock``). ``page_rules``/``page_data`` (Plan 2026-09-29,
#: Paket B): die festen Regeln zum Seitenkontext im Systemteil, die Daten der
#: Seite gerahmt vor dem Verlauf (``seitenkontext_prompt``). ``prefetch`` steht
#: seit E-C (Paket 7) direkt dahinter, vor dem Verlauf — dort bleibt er im
#: Folgezug gecacht.
JE_ZUG: Final = (
    "result_schema", "host_capabilities", "page_rules", "host_instruction",
    "skill_hints", "page_data", "prefetch", "history", "last_shown", "message",
)


def _master_skill_zustand(block: str | None, zustand: dict[str, Any]) -> str:
    if block:
        return "on"
    if not zustand.get("enabled"):
        return "off"
    return "failed" if zustand.get("node_id") else "no_node"


async def prompt_vorschau(sprache: Locale) -> dict[str, Any]:
    """Kopf und Master-Skill im Wortlaut, danach die Blöcke je Zug als Kennungen."""
    einstellung = load_engine()
    # Plan 2026-12-11 (W1): dieselben Schalter und dieselbe Reihenfolge wie ``respond_agent``
    aus = betriebsschalter.eingebaute_aus()
    box = "ui_inhaltsrahmen" not in aus
    wissen = None if "wissen_suchen" in aus else wissen_werkzeug(load_rag_config())
    vorlage = material_vorlage.definition(box=box)
    kopf_text = (kopf(einstellung.agent_rolle, sprache) + ("" if box else BOX_AUS_REGEL)
                 + (WISSENS_REGEL if wissen else "")
                 + (material_vorlage.REGEL if vorlage else ""))
    block = await master_skill.prompt_block(None)
    zustand = master_skill.zustand()
    # Die Werkzeuge einer Person ohne Anmeldung (Paket 9): die kuratierenden nur,
    # wenn das Studio das Gastkonto erlaubt — wie im Zug (``respond_agent``).
    # Review AS-5a, Befund 6: die Ablauf-Werkzeuge reisen in jedem Agent-Zug mit — sie zählen.
    werkzeuge = build_agent_tools(allow_curation=schreiben_erlaubt(), include_submit=False,
                                  include_dokument=box, wissen_tool=wissen,
                                  ablauf_tools=ablauf_vorschlag.werkzeuge(sprache),
                                  vorlage_tool=vorlage)
    # U1-d2: Die Modul-Werkzeuge kommen nur dazu, wenn das Widget sie meldet — getrennt genannt.
    # U1-f: nur die, die das Studio dem Agenten lässt; mit Datenquelle (U1-e) nur bei
    # verfügbarem Werkzeug — wie im Zug. Namen und Umfang zählen dieselben (Review U1-f, #11).
    module = modul_werkzeuge(list(modul_werkzeug_titel()),
                             verfuegbar={t["function"]["name"] for t in werkzeuge}, fuer="agent")
    return {
        "locale": sprache,
        "chain": [
            {"id": "head", "text": kopf_text, "chars": len(kopf_text)},
            {
                "id": "master_skill",
                "state": _master_skill_zustand(block, zustand),
                "text": block,
                "chars": len(block) if block else 0,
                "node_id": zustand.get("node_id") or "",
                "sha256": zustand.get("sha256"),
                "error": zustand.get("last_error"),
            },
            *({"id": kennung} for kennung in JE_ZUG),
        ],
        # Die Beschreibungen gehen als Werkzeug-Liste mit, nicht als Text — aber
        # sie kosten Token wie Text, jede Runde.
        "tools": {
            "count": len(werkzeuge),
            "chars": len(json.dumps(werkzeuge, ensure_ascii=False)),
            "ui_module": {
                "names": [m["function"]["name"] for m in module],
                "chars": len(json.dumps(module, ensure_ascii=False)),
            },
        },
    }
