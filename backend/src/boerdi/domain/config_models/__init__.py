"""Area model registry (P2-1, spec §5.3 — 35 logical areas).

DB rows are per FILE (55 keys, path sans extension); the logical areas
group 03-patterns/*, 04-personas/* and (AS-0) 06-ablaeufe/* under one model each. ``model_for``
resolves a file key to its model (prefix rule for the grouped areas).
"""

from pydantic import BaseModel

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.domain.config_models.base_governance import (
    CardPipelineArea,
    ClassifyOverridesArea,
    GuideModeArea,
    PolicyArea,
    PrivacyConfigArea,
    QualityLogConfigArea,
    SafetyConfigArea,
    ToneModifiersArea,
)
from boerdi.domain.config_models.base_widget import (
    ContextActionsArea,
    DeviceConfigArea,
    DisplayRulesArea,
    HeaderNavArea,
    PlaceholderTopicsArea,
    WelcomeArea,
    WidgetModesArea,
)
from boerdi.domain.config_models.canvas import (
    CanvasMaterialTypesArea,
    CanvasPersonaPrioritiesArea,
    CanvasTypeAliasesArea,
)
from boerdi.domain.config_models.dimensions import (
    EntitiesArea,
    IntentsArea,
    PersonaArea,
    SignalModulationsArea,
    StatesArea,
)
from boerdi.domain.config_models.engine import EngineArea
from boerdi.domain.config_models.kestra_flows import KestraFlowsArea
from boerdi.domain.config_models.knowledge import (
    GoldFlowsArea,
    GuideRulesArea,
    McpServersArea,
    RagConfigArea,
    RagRetrievalArea,
)
from boerdi.domain.config_models.md import LayerDocArea
from boerdi.domain.config_models.patterns import PatternArea
from boerdi.domain.config_models.pricing import PricingArea
from boerdi.domain.config_models.upload import UploadConfigArea

AREA_MODELS: dict[str, type[BaseModel]] = {
    # 01-base (19)
    "01-base/base-persona": LayerDocArea,
    "01-base/guardrails": LayerDocArea,
    "01-base/card-pipeline": CardPipelineArea,
    # Paket KF (Plan 2026-11-12): Freigabe der Kestra-Flows für Abläufe, im Studio statt nur Env.
    "01-base/kestra-flows": KestraFlowsArea,
    "01-base/classify-overrides": ClassifyOverridesArea,
    "01-base/context-actions": ContextActionsArea,
    "01-base/device-config": DeviceConfigArea,
    "01-base/display-rules": DisplayRulesArea,
    # Kein ALT-Gegenstück: ALT kannte nur die Muster-Engine. Der Wächter in
    # ``tests/test_config_models.py`` führt diesen Zusatz getrennt mit Grund.
    "01-base/engine": EngineArea,
    "01-base/guide-mode": GuideModeArea,
    "01-base/header-nav": HeaderNavArea,
    "01-base/placeholder-topics": PlaceholderTopicsArea,
    "01-base/policy": PolicyArea,
    # Kein ALT-Gegenstück: ALT rechnete nicht ab (K3). Der Wächter in
    # ``tests/test_config_models.py`` führt diesen Zusatz getrennt mit Grund.
    "01-base/pricing": PricingArea,
    "01-base/privacy-config": PrivacyConfigArea,
    "01-base/quality-log-config": QualityLogConfigArea,
    # Paket 7 (P4): gelesen schon immer (``rag/retrieval``), pflegbar erst jetzt.
    "01-base/rag-retrieval": RagRetrievalArea,
    "01-base/safety-config": SafetyConfigArea,
    "01-base/tone-modifiers": ToneModifiersArea,
    # Kein ALT-Gegenstück: ALT kannte kein Hochladen in den Chat (Paket U3-2a).
    "01-base/upload-config": UploadConfigArea,
    "01-base/welcome-config": WelcomeArea,
    "01-base/widget-modes": WidgetModesArea,
    # 02-domain (3)
    "02-domain/domain-rules": LayerDocArea,
    "02-domain/guide-rules": GuideRulesArea,
    "02-domain/wlo-plattform-wissen": LayerDocArea,
    # grouped MD areas (2)
    "03-patterns": PatternArea,
    "04-personas": PersonaArea,
    # 04 dimensions (4)
    "04-entities/entities": EntitiesArea,
    "04-intents/intents": IntentsArea,
    "04-signals/signal-modulations": SignalModulationsArea,
    "04-states/states": StatesArea,
    # 05-canvas (3; create-/edit-triggers ohne Leser gestrichen, Paket 7 K4)
    "05-canvas/material-types": CanvasMaterialTypesArea,
    "05-canvas/persona-priorities": CanvasPersonaPrioritiesArea,
    "05-canvas/type-aliases": CanvasTypeAliasesArea,
    # 05-knowledge (2) + eval (1)
    "05-knowledge/mcp-servers": McpServersArea,
    "05-knowledge/rag-config": RagConfigArea,
    # Kein ALT-Gegenstück: ALT kannte nur die Webseiten-Tour als Ablauf (Paket A1). Seit AS-0 ein
    # Ordner: ein Dokument je Ablauf (``06-ablaeufe/<id>``).
    "06-ablaeufe": AblaufArea,
    "eval/gold-flows": GoldFlowsArea,
}

#: Gestrichene Bereiche (Paket 7, K4: ohne Leser; Migration 0007 räumt sie ab).
#: Kein Schreibweg legt sie wieder an — auch keine alte Sicherung (Paket 9).
GESTRICHENE_BEREICHE: frozenset[str] = frozenset({
    "05-canvas/create-triggers", "05-canvas/edit-triggers",
    # AS-0: der Katalog aller Abläufe — Migration 0021 teilt ihn in ein Dokument je Ablauf.
    "06-ablaeufe/katalog",
    # Plan 2026-12-11 (Tour-Rückbau): die eingebaute Web-Tour — die Führung ist der Ablauf
    # ``fuehrung``. Keine Migration: eine vorhandene Zeile bleibt liegen und wird nicht gelesen.
    "01-base/website-tour",
})


def model_for(file_key: str) -> type[BaseModel] | None:
    """Resolve a DB file key to its area model (grouped prefixes first)."""
    if file_key.startswith("03-patterns/"):
        return AREA_MODELS["03-patterns"]
    if file_key.startswith("04-personas/"):
        return AREA_MODELS["04-personas"]
    if file_key.startswith("06-ablaeufe/"):
        return AREA_MODELS["06-ablaeufe"]
    return AREA_MODELS.get(file_key)
