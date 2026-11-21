"""Lader für ``01-base/kestra-flows`` (Paket KF).

``None``: im Studio nichts freigegeben — dann gilt die Umgebung (``B_API_JOBS_FLOWS``, Regel K-E2).
Ein Bestand am Validator vorbei darf keinen Zug mit einem 500 beenden; er **schließt** aber
(Review KF, Befund 3): übernommen werden nur seine gültigen Kennungen, sonst keine — sonst
erweiterte ein defekter Bestand die Freigabe still auf die ganze Obergrenze.
"""

from __future__ import annotations

import logging

from boerdi.domain.config_models.kestra_flows import KestraFlowsArea, ist_flow
from boerdi.services.config_loader._store import area

logger = logging.getLogger(__name__)

BEREICH = "01-base/kestra-flows"


def load_kestra_flows() -> list[str] | None:
    """Die im Studio freigegebenen Flows — ``None``, wenn dort nichts freigegeben ist."""
    roh = area(BEREICH)
    try:
        kestra = KestraFlowsArea.model_validate(roh).kestra
        if not kestra.an:
            return []                      # Review 12.11., Befund 7: ausdrücklich keine
        return list(kestra.flows) or None
    except Exception:
        logger.warning("kestra-flows: %s ist unlesbar — nur gültige Einträge gelten", BEREICH,
                       exc_info=True)
    kestra = roh.get("kestra") if isinstance(roh, dict) else None
    liste = kestra.get("flows") if isinstance(kestra, dict) else None
    if not isinstance(liste, list):
        return []
    gueltig = (f.strip() for f in liste if isinstance(f, str) and ist_flow(f.strip()))
    return list(dict.fromkeys(gueltig))


def load_schreibende_flows() -> frozenset[str]:
    """Paket G (Plan 2026-11-20): die im Studio als „schreibt ins Repository“ gekennzeichneten
    Flows (``kestra.schreibende_flows``). Ein Bestand am Validator vorbei behält seine gültigen
    Kennzeichnungen: sie schützen — ohne sie ginge ein schreibender Flow den Direktweg ohne
    Rückfrage (``pruefung``, Befund ``auftrag_repo_schreibt``)."""
    roh = area(BEREICH)
    try:
        return frozenset(KestraFlowsArea.model_validate(roh).kestra.schreibende_flows)
    except Exception:
        logger.warning("kestra-flows: %s ist unlesbar — nur gültige Kennzeichnungen gelten",
                       BEREICH, exc_info=True)
    kestra = roh.get("kestra") if isinstance(roh, dict) else None
    liste = kestra.get("schreibende_flows") if isinstance(kestra, dict) else None
    if not isinstance(liste, list):
        return frozenset()
    return frozenset(f.strip() for f in liste if isinstance(f, str) and ist_flow(f.strip()))
