"""05-canvas/* areas. Shapes verified against the ALT tree inventory."""

from typing import Annotated

from boerdi.domain.config_models._shared import AreaModel, Textarea


class CanvasPersonaPrioritiesArea(AreaModel):
    analytical_personas: list[str] = []


class MaterialType(AreaModel):
    id: str
    label: str = ""
    # Die Beschriftung ist zugleich der Chip-Text, der beim Klick zurückkommt:
    # zu jeder gepflegten Fassung muss ein Alias in `type-aliases.yaml` stehen
    # (C1-g2e). `structure` bleibt einsprachig — sie ist Prompt (Klasse B), die
    # Ausgabesprache regelt `i18n/prompt_language` seit C1-f2a.
    label_en: str = ""
    emoji: str = ""
    category: str = ""
    structure: Annotated[str, Textarea()] = ""


class CanvasMaterialTypesArea(AreaModel):
    # Materialvorlagen 2026-12-07: das Agent-Werkzeug ``material_vorlage`` an/aus und die
    # gemeinsamen Regeln aller didaktischen Typen (Muster-Weg: vor den Vorgaben des Typs;
    # Agent: in jeder Vorlage). Gepflegt im Panel „Materialtypen“, nicht als eigenes Formular:
    # ein zweiter Abschnitt auf denselben Bereich gäbe 409 beim Speichern.
    agent_werkzeug: bool = True
    global_rules: Annotated[str, Textarea()] = ""
    material_types: list[MaterialType] = []


class CanvasTypeAliasesArea(AreaModel):
    aliases: dict[str, str] = {}
    short_whitelist: list[str] = []
    lrt_to_type: dict[str, str] = {}
