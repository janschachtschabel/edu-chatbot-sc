"""Der letzte Strukturentwurf der Sitzung (Paket U2, drittes Review, Befund 2).

Ein Entwurf ist abfragend: nach „Übernehmen“ oder einer getippten Nachricht ist sein Block nur
lesend, und Blöcke stehen nicht im Verlauf, den die KI liest. Damit „ja, vertiefe X“ im nächsten
Zug noch einen Gegenstand hat, merkt sich die Sitzung den letzten Entwurf in
``entities[KEY]`` — nur, was schon durch die Sicherheitsprüfung ging:

- **Woher:** die geprüfte Antwort der Person (:func:`aus_antwort`) oder ein Block, den der Dienst
  in diesem Zug erzeugt hat (:func:`aus_bloecken`). Beides rufen die Antwort-Knoten, also nach
  ``assess``. (Die Brücke aus den Ordnern, ``services/ordner_aktion``, ist seit Plan 2026-11-16,
  TG-2, entfallen.) Die Brücke aus dem Bestand
  (``services/strukturentwurf_aktion``) schreibt nichts (Bestandsknoten erreichen die KI erst, wenn
  die Person den Entwurf zurückschickt) und vergisst einen älteren gemerkten Entwurf.
- **Wie groß:** höchstens :data:`HOECHSTENS_ZEICHEN` als JSON; sonst ohne Beschreibungen und
  Schlagworte (die gehen ohnehin an kein Modell) und mit der Marke :data:`OHNE_TEXTE` — so
  gemerkt taugt er zum Vertiefen, aber nicht zum unveränderten Wiederzeigen (``erneut_zeigen``
  lehnt ab, statt die Texte der Person still zu verlieren).
- **Wie lange:** die :data:`ZUEGE` Züge nach dem, der ihn merkt (:func:`rahmen_fuer_zug` zählt
  herunter; der Zug mit der Antwort selbst zählt nicht, dort steht [ENTWURF DER PERSON]); ein
  neuer Entwurf ersetzt ihn. Die Sitzung unterliegt der Aufbewahrung wie jeder Gesprächsstand.

TV-3 (Plan 2026-12-15): gemerkt wird ein Baum v2 (ohne die Merker einer Antwort); ein früher
gemerkter Entwurf im alten Format wird beim Lesen gewandelt (``themenbaum_v2.baum.lesen``).

Rein und ohne I/O; gespeichert wird ``entities`` mit dem übrigen Stand des Zugs.
"""

from __future__ import annotations

import copy
import json
from typing import Any, Final

from boerdi.api.schemas_ui import UiBlock
from boerdi.domain.endmarken import entschaerfe_endmarken
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.namen import STRUKTURENTWURF

KEY: Final = "_letzter_entwurf"
ZUEGE: Final = 5
HOECHSTENS_ZEICHEN: Final = 60_000
OHNE_TEXTE: Final = "_ohne_texte"
#: TV-3: was neben dem Baum nicht mitgemerkt wird — die Merker einer Antwort und die
#: Rückkontrolle ``gelesen`` (nur Anzeige) bzw. die Übernahme der Redaktion (nur Systemfeld).
_NICHT_GEMERKT: Final = ("uebernommen", "bearbeitet")
_NICHT_IN_BOERDI: Final = ("gelesen", "uebernahme")
RAHMEN_START: Final = (
    "[DEIN LETZTER ENTWURF — so stand die Gliederung zuletzt (Titel und Einrückung). Mit "
    "vorlage: true nimmst du ihn als Grundlage (vertiefen), mit vorlage und erneut_zeigen: true "
    "zeigst du ihn unverändert wieder zum Bearbeiten.]")
RAHMEN_ENDE: Final = "[ENDE ENTWURF]"


def _merken(entities: dict[str, Any], daten: dict[str, Any]) -> None:
    baum = b.lesen(daten)
    if baum is None:
        return
    gemerkt = {f: copy.deepcopy(w) for f, w in baum.items() if f not in _NICHT_GEMERKT}
    angaben = b.boerdi_schreiben(gemerkt)
    for f in _NICHT_IN_BOERDI:
        angaben.pop(f, None)
    if len(json.dumps(gemerkt, ensure_ascii=False)) > HOECHSTENS_ZEICHEN:
        # Plan 2026-11-16, TG-3f / Paket N3: auch ohne Inhalte (bis zu 500 Namen) — sie gehen an
        # kein Modell und stehen im Teil ``draft`` des Vorgangs
        gemerkt = baum_bau.ohne_texte(gemerkt)
    entities[KEY] = {"daten": gemerkt, "zuege": ZUEGE}


def aus_antwort(entities: dict[str, Any], geprueft: dict[str, Any] | None) -> None:
    """Die geprüfte Antwort auf einen Entwurf merken (sonst nichts)."""
    if geprueft and geprueft.get("modul") == STRUKTURENTWURF and isinstance(
            geprueft.get("daten"), dict):
        _merken(entities, geprueft["daten"])


def aus_bloecken(entities: dict[str, Any], bloecke: list[UiBlock]) -> None:
    """Einen in diesem Zug erzeugten Entwurf merken — den letzten, falls es mehrere gäbe."""
    for block in reversed(bloecke):
        if block.modul == STRUKTURENTWURF and isinstance(block.daten, dict):
            _merken(entities, block.daten)
            return


def vorlage(entities: dict[str, Any]) -> dict[str, Any] | None:
    """Der gemerkte Entwurf als Baum v2 (ein alter gemerkter Stand wird gewandelt)."""
    gemerkt = entities.get(KEY)
    return b.lesen(gemerkt.get("daten") if isinstance(gemerkt, dict) else None)


def rahmen(entities: dict[str, Any]) -> str:
    """Der Rahmen mit dem letzten Entwurf für diesen Zug — und ein Zug weniger. Leer, wenn keiner
    gemerkt ist oder seine Züge um sind (dann wird er vergessen)."""
    daten = vorlage(entities)
    if daten is None:
        entities.pop(KEY, None)
        return ""
    gemerkt = entities[KEY]
    zuege = gemerkt.get("zuege") if isinstance(gemerkt.get("zuege"), int) else 0
    if zuege <= 0:
        entities.pop(KEY, None)
        return ""
    gemerkt["zuege"] = zuege - 1
    inhalt = entschaerfe_endmarken(st.kompakt(baum_bau.normalisiert(daten)))
    return "\n".join([RAHMEN_START, inhalt, RAHMEN_ENDE])


def ohne_texte(daten: dict[str, Any] | None) -> bool:
    """Ob ``daten`` ein gekürzt gemerkter Entwurf ist (ohne Beschreibungen und Schlagworte) —
    alt mit der Marke :data:`OHNE_TEXTE`, v2 mit ``boerdi.ohne_texte``."""
    if not isinstance(daten, dict):
        return False
    return daten.get(OHNE_TEXTE) is True or b.boerdi(daten).get("ohne_texte") is True


def rahmen_fuer_zug(entities: dict[str, Any], geprueft: dict[str, Any] | None) -> str:
    """Für die Antwort-Knoten: eine geprüfte Antwort merken; der Rahmen des letzten Entwurfs nur
    in den Folgezügen. Im Zug mit der Antwort steht der Entwurf schon als [ENTWURF DER PERSON]
    da — kein zweiter Rahmen, und der Zug zählt nicht zu den :data:`ZUEGE`."""
    if geprueft and geprueft.get("modul") == STRUKTURENTWURF and isinstance(
            geprueft.get("daten"), dict):
        aus_antwort(entities, geprueft)
        return ""
    return rahmen(entities)
