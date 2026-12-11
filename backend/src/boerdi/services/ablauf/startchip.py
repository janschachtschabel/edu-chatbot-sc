"""Startchips, die einen Ablauf starten (Plan 2026-12-11, Tour-Rückbau R1) — die Seite, die den
Ablauf-Katalog kennt (``domain/startchips`` kennt ihn nicht).

- :func:`startbar`: ob ein Ablauf-Chip gerade angezeigt wird — aktiv, mit Knopf-Auslöser, ohne
  Pflichtfelder in den Startdaten (ein Chip bringt keine Daten) und mit allen Voraussetzungen außer
  der Anmeldung (der Start sagt dann selbst, dass sie fehlt; ein Chip, der nie startet, wäre eine
  Sackgasse).
- :func:`begruessung_fuers_widget`: der ``welcome``-Block für das Widget (``GET /guide-mode``) —
  die Chips als Zeichenketten wie bisher, damit jedes Widget-Bundle sie zeigt.
- :func:`angeboten_in`: wo ein Ablauf als Startchip steht — für die Liste im Studio und die
  Hinweise der Prüfung.
"""

from __future__ import annotations

from typing import Any

from boerdi.domain import startchips
from boerdi.services.ablauf import ausloeser, startdaten
from boerdi.services.config_loader import load_context_actions, load_welcome_config
from boerdi.services.config_loader.widget import WELCOME_DEFAULT_CHIPS

#: Der Ort „Begrüßung“; die übrigen Orte sind Seitenarten (``home``, ``collection`` …).
BEGRUESSUNG = "begruessung"


def startbar(ablauf_id: str | None) -> bool:
    ablauf = ausloeser.laden(ablauf_id)
    return (ablauf is not None and ausloeser.per_knopf(ablauf)
            and not startdaten.pflichtfelder(ablauf)
            and ausloeser.fehlt(ablauf, person=True) is None)


def begruessung_fuers_widget(cfg: dict[str, Any]) -> dict[str, Any]:
    """``cfg`` ist ``config_loader.load_welcome_config()``. ``tour_reply``/``tour_reply_en`` bleiben
    leer im Vertrag: ein Bundle aus der Zeit der eingebauten Tour vergleicht dagegen — leer startet
    kein Text mehr die Tour, der Ablauf-Chip läuft über die Direktaktion."""
    chips = startchips.chips(cfg)
    # Review R5a-6 / zweites Review, Befund 2: ohne deutsche Beschriftung bekäme die deutsche
    # Oberfläche keinen Chip — dann die eingebauten, nur hier (die englische bleibt die gepflegte).
    deutsch = chips if any(c["label"] for c in chips) else WELCOME_DEFAULT_CHIPS
    return {
        "greeting": cfg.get("greeting", ""),
        "greeting_en": cfg.get("greeting_en", ""),
        "quick_replies": startchips.als_quick_replies(deutsch, "de", startbar),
        "quick_replies_en": (startchips.als_quick_replies(chips, "en", startbar)
                             if startchips.hat_englisch(chips) else []),
        "tour_reply": "",
        "tour_reply_en": "",
    }


def angeboten_in() -> dict[str, list[str]]:
    """Ablauf-Kennung → wo er als Startchip steht: :data:`BEGRUESSUNG` und die Seitenarten, deren
    Knopf (Pill ``kind: ablauf``) ihn startet — je einmal, in dieser Reihenfolge."""
    orte: dict[str, list[str]] = {}
    for chip in startchips.chips(load_welcome_config()):
        if chip["kind"] == "ablauf":
            orte.setdefault(chip["ablauf"], []).append(BEGRUESSUNG)
    for art, pills in load_context_actions()["pills"].items():
        for pill in pills:
            if pill["kind"] == "ablauf":
                orte.setdefault(pill["ablauf"], []).append(art)
    return {k: list(dict.fromkeys(v)) for k, v in orte.items()}
