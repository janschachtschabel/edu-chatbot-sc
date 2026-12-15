"""ÜBERGANG BIS TV-5 (Plan 2026-12-15, TV-3): Blockdaten v2 → altes Format für das Widget.

Seit TV-3 sind die Daten eines ``ui_strukturentwurf``-Blocks ein Baum v2 (``themenbaum_v2.baum``).
Das Widget-Modul (``frontend/projects/ui-module/src/ui-strukturentwurf``) und sein Manifest
(``eingabe``/``antwort``) lesen bis TV-5 noch ``wlo.sammlungsstruktur@1``. Darum wandelt dieses
Modul an GENAU diesen Stellen zurück (``umwandlung.entwurf_aus_baum``):

* ``api/publikum`` — jede Antwort, jedes Strom-``result`` und jede Nachricht im Verlauf
  (:func:`bloecke_fuer_widget`);
* ``ui_module/katalog.daten_fehler`` — die Prüfung gegen ``eingabe`` des Manifests
  (:func:`fuer_widget`; dazu prüft ``themenbaum_v2.baum_bau.fehler`` die Grenzen v2);
* ``api/ui_strukturentwurf`` (``…/redaktion``) — die Blockdaten, die die Shell in den offenen Block
  einsetzt.

TV-5 stellt das Modul und das Manifest auf v2 um und entfernt dieses Modul samt seinen Aufrufen.
"""

from __future__ import annotations

import logging
from typing import Any

from boerdi.api.schemas_ui import UiBlock
from boerdi.ui_module.namen import STRUKTURENTWURF

logger = logging.getLogger(__name__)


def fuer_widget(modul: Any, daten: Any) -> Any:
    """Die Daten eines Blocks so, wie das Widget sie bis TV-5 liest — unverändert für andere
    Module und für Daten, die schon im alten Format sind."""
    from boerdi.themenbaum_v2 import baum as b
    from boerdi.themenbaum_v2.umwandlung import entwurf_aus_baum

    if modul != STRUKTURENTWURF or not b.ist_v2(daten):
        return daten
    try:
        return entwurf_aus_baum(daten)
    except (ValueError, KeyError, TypeError):
        logger.warning("Strukturentwurf: Baum v2 nicht in das Widget-Format wandelbar")
        return daten


def bloecke_fuer_widget(bloecke: list[UiBlock]) -> list[UiBlock]:
    """Die Blöcke einer Antwort für das Widget (nur ``ui_strukturentwurf`` ändert sich)."""
    return [b.model_copy(update={"daten": fuer_widget(b.modul, b.daten)})
            if b.modul == STRUKTURENTWURF else b for b in bloecke]
