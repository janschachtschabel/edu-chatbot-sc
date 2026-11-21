"""Die Chips einer Ablauf-Wahl erkennen (Paket AS-3a, Querschnitts-Review AS-3, Befund 1).

Ein Schritt mit Schnellantworten wartet auf die Wahl; seine Chips (Direktaktion ``ablauf_wahl``)
sind der einzige Weg weiter im Ablauf, wenn der Schritt keinen Freitext nimmt. Kein Deckel der
Schnellantworten darf sie deshalb streichen — weder die Zielzahl der Anzeige-Regeln
(``display-rules.quick_replies.max_count``, im Werk 2) noch das Muster, der Gastgeber oder die
Anmelde-Chips. Andere Vorschläge rücken nach hinten oder fallen weg.

Hier in ``domain`` (rein, ohne Abhängigkeiten), weil auch ``domain/auth_qr`` sie braucht.
"""

from __future__ import annotations

import json
from typing import Any, Final

#: Die Direktaktion eines Wahl-Chips (``services/ablauf/wahl_zug.AKTION``).
AKTION: Final = "ablauf_wahl"
#: Plan 2026-11-20, G2a: die Wahl eines Chips, der wie getippter Text zählt (``text_antworten``).
#: Keine Option kann so heißen (Kennungen beginnen mit a–z). Ein Wahl-Chip, damit ihn kein Deckel
#: streicht; der Vorlauf macht aus ihm Text, wenn seine Frage noch wartet
#: (``services/ablauf/wahl_zug.text_chip_gilt``).
TEXT_WAHL: Final = "_text"


def als_getippt(action: str | None, params: Any) -> bool:
    """G2a: Ist der Zug der Druck auf einen Chip, der wie getippter Text zählt? Gehört er zur
    wartenden Frage, geht er ohne Aktion weiter — mit seiner Beschriftung als Nachricht, wie
    getippt: Hinweis ``kein_treffer``, Ende bei ``endet_bei_text``, Antwort der KI."""
    return action == AKTION and isinstance(params, dict) and params.get("wahl") == TEXT_WAHL


#: Die Knöpfe einer Rückfrage „Neu starten?“ (``ablauf/zug._ersetzen_fragen``) tragen die Marke
#: ``ersetzt`` — auch sie sind der einzige Weg zur Antwort (Nachprüfung Querschnitt AS-4, Befund 3).
_RUECKFRAGE_AKTIONEN: Final = frozenset({"ablauf_starten", "ablauf_auftrag_pruefen"})
#: Der Knopf der Rückfrage „Ablauf abbrechen?“ (``ablauf/abbruch_zug``, mit ``bestaetigt``) — neben
#: den Chips des wartenden Schritts verdrängten diese ihn unter ``max_count: 2`` (Browser-Abnahme
#: AS-U, L-2). Der Leisten-Knopf ohne ``bestaetigt`` gehört nicht dazu.
_ABBRUCH_AKTION: Final = "ablauf_abbrechen"
#: Review TW-3, Befund 5: „Weiter im Ablauf“ (``ki_schritt.AKTION``) — kein Wahl-Chip (er zählt
#: nicht als solcher), aber jeder Deckel muss ihn stehen lassen (:func:`ist_weiter_knopf`).
_WEITER_AKTION: Final = "ablauf_weiter"
#: AS-7a (F-2): der Navigations-Chip eines ``seite``-Schritts (``ablauf/seite_zug``) — der Weg zum
#: Ziel einer Führung; er übersteht jeden Deckel wie die Chips einer Wahl.
FUEHRUNG_PRAEFIX: Final = "__fuehrung__|"


def ist_weiter_knopf(qr: Any) -> bool:
    """Review TW-3, Befund 5: der Knopf „Weiter im Ablauf“ — neben dem Startknopf strich ein Deckel
    von 1 oder 2 sonst gerade ihn."""
    return isinstance(qr, str) and qr.split("|", 3)[2:3] == [_WEITER_AKTION] \
        and qr.startswith("__action__|")


def ist_wahl_knopf(qr: Any) -> bool:
    """Ist ``qr`` ein Chip ``__action__|<Label>|ablauf_wahl|{…}`` — oder ein Knopf der Rückfrage
    „Neu starten?“ (mit ``ersetzt``) bzw. „Ablauf abbrechen?“ (mit ``bestaetigt``)?"""
    if not isinstance(qr, str):
        return False
    if qr.startswith(FUEHRUNG_PRAEFIX):
        return True
    teile = qr.split("|", 3)
    if len(teile) != 4 or teile[0] != "__action__":
        return False
    if teile[2] == AKTION:
        return True
    if teile[2] not in _RUECKFRAGE_AKTIONEN and teile[2] != _ABBRUCH_AKTION:
        return False
    try:
        params = json.loads(teile[3])
    except ValueError:
        return False
    if not isinstance(params, dict):
        return False
    if teile[2] == _ABBRUCH_AKTION:
        return params.get("bestaetigt") is True
    return isinstance(params.get("ersetzt"), str)


#: Paket R2-e: die Steuer-Knöpfe — der Weg weiter in einem Lauf, einem Auftrag, einer Freigabe oder
#: einem Plan. Kein Deckel streicht sie (``widget_postprocess``). Vorschläge wie „Ablauf starten“
#: der KI oder „Arbeitsstand löschen“ gehören nicht dazu.
_STEUER_AKTIONEN: Final = frozenset({
    "ablauf_auftrag_pruefen", "ablauf_auftrag_abbrechen", "ablauf_auftrag_spaeter",
    "ablauf_freigabe_erneut",
    # H-Review (Plan 2026-11-20, Befund 6): „In WLO behalten“ — die Absage am Löschschritt
    "ablauf_freigabe_behalten",
    # Drittes Bestätigungs-Review (Plan 2026-11-20, §25): der an die Vorschau gebundene
    # Bestätigungs-Chip (``abnahme_chip.AKTION``) — am Löschschritt und nach „bitte den Knopf“
    # bestätigt nur er; der Werks-Deckel 2 strich ihn neben zwei Steuer-Knöpfen
    "abnahme_bestaetigen",
    "ablauf_freigabe_abbrechen", "vorgang_neu", "plan_weiter", _WEITER_AKTION})


def ist_steuer_knopf(qr: Any) -> bool:
    """Ist ``qr`` ein Steuer-Knopf (Wahl-Chip, „Weiter im Ablauf“, Auftrag, Freigabe, „Neues
    Vorhaben“, Plan)? Paket R2-e: diese übersteht jeder Deckel der Schnellantworten."""
    if ist_wahl_knopf(qr):
        return True
    if not isinstance(qr, str) or not qr.startswith("__action__|"):
        return False
    teile = qr.split("|", 3)
    return len(teile) == 4 and teile[2] in _STEUER_AKTIONEN


def wahl_zuerst(qrs: list[Any]) -> list[Any]:
    """Die Wahl-Chips vorn, der Rest in seiner Reihenfolge dahinter."""
    return [q for q in qrs if ist_wahl_knopf(q)] + [q for q in qrs if not ist_wahl_knopf(q)]
