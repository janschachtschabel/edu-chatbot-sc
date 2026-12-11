"""Das virtuelle Agent-Werkzeug ``material_vorlage`` (Materialvorlagen 2026-12-07).

Der Muster-Weg gibt dem Erzeuger je Materialtyp eine Schablone mit (``05-canvas/material-types``,
Feld ``structure``). Der Agent schrieb Material bis hier ohne sie. Statt jede Schablone in den
Prompt zu legen (36 Typen, über 60 KB, jede Runde bezahlt), holt er die eine, die er braucht:
ein Werkzeug, ``typ`` als Liste der Kennungen, Rückgabe Aufbau und Regeln des Typs plus die
gemeinsamen Regeln.

Virtuell wie ``wissen_suchen``: die Vorlagen liegen in der eigenen Datenbank, nicht am MCP, und
sind redaktionell gepflegt — deshalb ohne Fremdtext-Rahmen. Angeboten nur, wenn das Studio es
erlaubt (Panel „Materialtypen“, ``agent_werkzeug``). Werkzeug im Katalog ⇔ :data:`REGEL` im
Prompt, wie bei der Wissens-Regel.
"""

from __future__ import annotations

from typing import Any, Final

from boerdi.domain.canvas.intent import extract_material_type_from_message, resolve_material_type
from boerdi.domain.canvas.types import (
    get_global_rules,
    get_material_types,
    material_vorlage_aktiv,
)

#: Der Name, an dem die Schleife das Werkzeug erkennt.
WERKZEUG: Final = "material_vorlage"

#: Der Rückfall, wenn kein Typ passt.
AUTO: Final = "auto"

#: Die Regel im Systemteil — nur, wenn das Werkzeug angeboten ist. Kurz: sie sitzt im gecachten
#: Präfix und wird jede Runde bezahlt.
REGEL: Final = (
    "\n\nMATERIALVORLAGE: Bevor du neues Material schreibst (Arbeitsblatt, Quiz, Lernkarten, "
    "Stundenverlauf …), rufe ``material_vorlage`` mit dem passenden Typ und halte dich an "
    "Aufbau und Regeln der Vorlage. Nennt die Person einen Typ oder kam er über einen Chip, "
    "gilt dieser; sonst wähle den passenden oder ``auto``. Einmal je Material — für eine "
    "Überarbeitung desselben Materials nicht erneut."
)

_BESCHREIBUNG: Final = (
    "Liefert die verbindliche Vorlage (Aufbau und Regeln) für einen Materialtyp, dazu die "
    "gemeinsamen Regeln für Unterrichtsmaterial. Vor dem Schreiben neuen Materials aufrufen; "
    "das fertige Material danach mit ``ui_inhaltsrahmen`` übergeben."
)
#: Review m4: Regeln und Vorlagen sind für den Erzeuger im Muster-Weg geschrieben („Gib
#: ausschließlich das fertige Material aus …“). Im Agenten gelten sie dem Material im Rahmen,
#: nicht der Chat-Antwort — sonst schriebe er das Material in den Chat oder ließe den Begleitsatz.
_GELTUNG: Final = (
    "Diese Ausgaberegeln gelten für das Material, das du mit ``ui_inhaltsrahmen`` übergibst; "
    "deine Chat-Antwort dazu schreibst du wie gewohnt."
)
#: Plan 2026-12-11 (W1, Review MAJOR 1): Box im Studio abgeschaltet — kein Verweis auf ein
#: Werkzeug, das nicht angeboten ist; das Material steht in der Antwort.
_BESCHREIBUNG_OHNE_BOX: Final = (
    "Liefert die verbindliche Vorlage (Aufbau und Regeln) für einen Materialtyp, dazu die "
    "gemeinsamen Regeln für Unterrichtsmaterial. Vor dem Schreiben neuen Materials aufrufen; "
    "das fertige Material danach vollständig als Markdown in die Antwort schreiben."
)
_GELTUNG_OHNE_BOX: Final = (
    "Diese Ausgaberegeln gelten für das Material, das du vollständig als Markdown in deine "
    "Antwort schreibst; ein kurzer Begleitsatz davor ist erlaubt."
)

_TYP: Final = (
    "Kennung des Materialtyps. Passt keiner, ``auto``. Ein freier Name (z. B. „Mindmap“) "
    "wird über die gepflegten Aliase zugeordnet."
)


def definition(*, trotz_schalter: bool = False, box: bool = True) -> dict[str, Any] | None:
    """Die Werkzeug-Erklärung — oder ``None``, wenn das Studio es abgeschaltet hat.

    ``trotz_schalter`` nur für die Werkzeugübersicht des Studios: sie zeigt die Beschreibung
    auch dann, wenn das Werkzeug gerade aus ist. ``box=False``: die Ergebnis-Box ist im Studio
    abgeschaltet — die Beschreibung verweist dann nicht auf sie.
    """
    if not trotz_schalter and not material_vorlage_aktiv():
        return None
    kennungen = list(get_material_types())
    if not kennungen:
        return None
    return {
        "type": "function",
        "function": {
            "name": WERKZEUG,
            "description": _BESCHREIBUNG if box else _BESCHREIBUNG_OHNE_BOX,
            "parameters": {
                "type": "object",
                "properties": {"typ": {"type": "string", "enum": kennungen, "description": _TYP}},
                "required": ["typ"],
            },
        },
    }


def _aufloesen(roh: str, typen: dict[str, dict[str, str]]) -> str | None:
    """Kennung → sie selbst; sonst Alias oder Teilwort (wie die Chips); sonst ``None``."""
    kennung = roh.strip().lower()
    if kennung in typen:
        return kennung
    for gefunden in (resolve_material_type(roh), extract_material_type_from_message(roh)):
        if gefunden in typen:
            return gefunden
    return None


def antwort(args: dict[str, Any], *, box: bool = True) -> str:
    """Die Vorlage als Werkzeug-Ergebnis. Ein unbekannter Typ fällt auf ``auto`` zurück.
    ``box=False`` wie bei :func:`definition`."""
    typen = get_material_types()
    roh = str(args.get("typ") or "").strip()
    kennung = _aufloesen(roh, typen) if roh else None
    hinweis = ""
    if kennung is None:
        kennung = AUTO if AUTO in typen else None
        if roh:
            hinweis = f" — „{roh}“ ist kein gepflegter Typ, deshalb die allgemeine Vorlage"
    if kennung is None:
        return ("Keine Vorlage gepflegt. Schreibe das Material gut gegliedert "
                "(H1-Titel, H2-Abschnitte, Lösungen getrennt am Ende).")
    typ = typen[kennung]
    teile = [f"Vorlage: {typ.get('emoji', '')} {typ.get('label', kennung)} "
             f"(Typ ``{kennung}``){hinweis}.".replace("  ", " ")]
    regeln = get_global_rules() if typ.get("category") != "analytisch" else ""
    if regeln:
        teile.append(f"GEMEINSAME REGELN\n{regeln}")
    aufbau = (typ.get("structure") or "").strip()
    if aufbau:
        teile.append(f"AUFBAU UND REGELN DIESES TYPS\n{aufbau}")
    else:
        teile.append("Für diesen Typ ist kein Aufbau gepflegt — gliedere ihn so, wie es für "
                     "ihn üblich ist.")
    teile.append(_GELTUNG if box else _GELTUNG_OHNE_BOX)
    return "\n\n".join(teile)
