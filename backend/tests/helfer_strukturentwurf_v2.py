"""TV-4 (Plan 2026-12-15): Attrappe für ``services/strukturentwurf_v2.erzeugen`` — die Naht, über
die ``ui_module/dienst`` jeden Entwurf erzeugt. Sie merkt sich Anfrage v2, Basis, Vorlage, Frist
und Vorgaben und gibt feste Daten oder einen Grund zurück. TV-3: wie der echte Dienst als Baum v2
— Daten in Kurzform (``titel``/``knoten``, lesbarer für Tests) baut die Attrappe über
``helfer_baum.kurzform`` (TV-6).

Für Tests, die nur den Dienst drumherum prüfen; das Verfahren selbst prüft
``test_ui_strukturentwurf_tv4`` mit der LLM-Attrappe (``helfer_themenbaum_verfahren``).
"""

from __future__ import annotations

import asyncio
import copy
from types import SimpleNamespace
from typing import Any

from boerdi.services import strukturentwurf_v2
from boerdi.themenbaum_v2 import baum
from tests.helfer_baum import kurzform

STANDARD: dict[str, Any] = {
    "titel": "Optik", "quelle": "ki", "thema": "Optik",
    "knoten": [{"id": "k1", "titel": "Licht", "kinder": [{"id": "k1-1", "titel": "Quellen"}]},
               {"id": "k2", "titel": "Farben"}]}


class V2Attrappe:
    def __init__(self, daten: dict[str, Any] | None = None, grund: str | None = None) -> None:
        self.daten = copy.deepcopy(STANDARD) if daten is None and grund is None else daten
        self.grund = grund
        self.aufrufe: list[dict[str, Any]] = []

    async def __call__(self, anfrage: dict[str, Any], *, basis: dict[str, Any],
                       vorlage: dict[str, Any] | None = None,
                       usage_acc: dict[str, Any] | None = None, frist_s: float,
                       vorgaben: str = "", **_k: Any) -> strukturentwurf_v2.Ergebnis:
        self.aufrufe.append({
            "anfrage": copy.deepcopy(anfrage), "basis": copy.deepcopy(basis), "vorlage": vorlage,
            "usage_acc": usage_acc, "frist_s": frist_s, "vorgaben": vorgaben,
            "frist_ende": asyncio.get_running_loop().time() + frist_s})
        if self.daten is None:
            return strukturentwurf_v2.Ergebnis(grund=self.grund)
        daten = self.daten if baum.ist_v2(self.daten) else kurzform(self.daten)
        return strukturentwurf_v2.Ergebnis(daten=copy.deepcopy(daten))

    @property
    def letzter(self) -> dict[str, Any]:
        return self.aufrufe[-1]

    @property
    def anfrage(self) -> dict[str, Any]:
        return self.letzter["anfrage"]

    @property
    def auftrag(self) -> SimpleNamespace | None:
        """Die Anfrage v2 in den Namen des alten Auftrags (für Tests, die nur den Weg der
        Argumente prüfen): ``thema``, ``tiefe``, ``anzahl_oben``, ``hinweise``, ``fach_uri``,
        ``stufe_uri``."""
        if not self.aufrufe:
            return None
        a = self.anfrage
        form = a.get("shape") or {}
        rahmen = a.get("frame") or {}
        return SimpleNamespace(
            thema=a.get("topic", ""), tiefe=form.get("depth"),
            anzahl_oben=(form.get("main_topics") or {}).get("max"),
            hinweise=(a.get("hints") or {}).get("context", ""),
            fach_uri=rahmen.get("discipline_uri") or [],
            stufe_uri=rahmen.get("educational_context_uri") or [])

    def items(self) -> dict[str, dict[str, Any]]:
        return {i["id"]: i for i in self.anfrage.get("items") or []}


def einsetzen(monkeypatch, daten: dict[str, Any] | None = None,
              grund: str | None = None) -> V2Attrappe:
    attrappe = V2Attrappe(daten, grund)
    monkeypatch.setattr(strukturentwurf_v2, "erzeugen", attrappe)
    return attrappe
