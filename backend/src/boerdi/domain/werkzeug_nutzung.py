"""Welche Werkzeuge ein Zug genutzt hat (Plan 2026-12-11, W4) — fürs Qualitätsprotokoll.

**Agent-Weg:** die Spur der Schleife (``agent_trace.spur``, je Runde ``agent_round``) nennt jeden
Aufruf des Modells, auch die virtuellen (Box, Ergebnis, Abläufe, UI-Module, ``respond_to_user``)
— ohne die abgewiesenen (nicht angeboten). ``tools_called`` nennt dort nur die echten Werkzeuge.

**Muster-Weg:** ``tools_called`` — ohne die Zusätze in Klammern („ (prefetch)“, „ (Titel)“) und
ohne Pseudo-Namen, die keine Werkzeuge sind (Fehler, Begrüßung, Führung, Kuratierung …).
Dieselbe Bereinigung rechnet ``services/werkzeug_nutzung`` in SQL für Zeilen von vor W4.
"""

from __future__ import annotations

import re
from typing import Any, Final

#: Pseudo-Einträge in ``tools_called`` des Muster-Wegs — Schritte, keine Werkzeuge.
PSEUDO_NAMEN: Final = frozenset({
    "error", "context_greeting", "website_tour", "llm_curation", "generate_learning_path",
    "canvas_service.generate_canvas_content",
})

#: Die Antwort samt Schnellantworten: zählt in der Liste, macht aber keinen „Zug mit Werkzeug“ —
#: sonst wäre das im Agent-Modus fast jeder Zug.
ANTWORT_WERKZEUG: Final = "respond_to_user"

#: Zusatz in Klammern am Ende eines Namens (Postgres-Regex wie Python).
NAMENS_MUSTER: Final = r" \(.*\)$"
_ZUSATZ = re.compile(NAMENS_MUSTER)


def _bereinigt(namen: Any) -> list[str]:
    if not isinstance(namen, list):
        return []
    aus = []
    for name in namen:
        if not isinstance(name, str):
            continue
        name = _ZUSATZ.sub("", name).strip()
        if name and name not in PSEUDO_NAMEN:
            aus.append(name)
    return aus


def werkzeuge_des_zugs(debug: dict[str, Any]) -> list[str]:
    """Die Werkzeuge des Zugs in Aufrufreihenfolge, je Aufruf ein Eintrag."""
    spur = debug.get("trace")
    if isinstance(spur, list):
        runden = [e for e in spur if isinstance(e, dict) and e.get("step") == "agent_round"]
        if runden:
            return _bereinigt([w.get("name") for r in runden
                               for w in ((r.get("data") or {}).get("werkzeuge") or [])
                               if isinstance(w, dict) and not w.get("abgewiesen")])
    return _bereinigt(debug.get("tools_called"))
