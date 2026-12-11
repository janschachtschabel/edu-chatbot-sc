"""Paket F (Plan 2026-11-20): was die Liste der Abläufe im Studio je Ablauf sagt.

„Startet durch“ (Wendungen mit Beispiel, Seitenmuster, Module der Auslöser, welche Führung gilt)
und „Verwendet“ (Werkzeuge, UI-Module, Kestra-Flows, ob einer ins Repository schreibt) — am Server
aus dem geprüften Ablauf gerechnet: die Liste trägt Zahlen, ein Beispiel und Namen, nie die
Dokumente. Ohne Zugriff auf Konfiguration oder Anfrage: was davon abhängt (welche Flows als
schreibend gelten), bringt der Aufrufer einmal je Liste mit.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services.ablauf.pruefung import wendung
from boerdi.ui_module import katalog

#: So lang darf das Beispiel einer Wendung in der Liste sein (mit Auslassungspunkt).
BEISPIEL_ZEICHEN: Final = 40


@dataclass(frozen=True)
class Uebersicht:
    #: Die Wendungen aller Text-Auslöser, ohne Doppelte (in der Vergleichsform des Zuges,
    #: ``pruefung.wendung``) — und die erste als Beispiel (erste Schreibweise, gekürzt).
    wendungen: int
    wendung_beispiel: str
    #: Die Seitenmuster aller Auslöser ``seite``, ohne Doppelte.
    seiten_muster: int
    #: Die Module, auf deren Antwort der Ablauf startet (Auslöser ``modul``).
    start_module: list[str]
    #: Was die Schritte verwenden, je einmal in der Reihenfolge des Ablaufs.
    werkzeuge: list[str]
    ui_module: list[str]
    flows: list[str]
    #: Ein Auftragsschritt schreibt ins Repository (Vermerk am Schritt oder ein schreibender Flow).
    flow_schreibt: bool


def _einmal(namen: list[str]) -> list[str]:
    return list(dict.fromkeys(namen))


def _beispiel(wendung: str) -> str:
    if len(wendung) <= BEISPIEL_ZEICHEN:
        return wendung
    return wendung[:BEISPIEL_ZEICHEN - 1] + "…"


def _wendungen(ablauf: AblaufArea) -> list[str]:
    """Die Wendungen der Text-Auslöser, je Vergleichsform (``pruefung.wendung``: wie der Zug
    vergleicht) einmal — in der ersten Schreibweise (Review F/G, F9)."""
    erste: dict[str, str] = {}
    for a in ablauf.ausloeser:
        if a.art == "text":
            for roh in a.wendungen:
                if form := wendung(roh):
                    erste.setdefault(form, roh.strip())
    return list(erste.values())


def uebersicht(ablauf: AblaufArea, *, schreibende: frozenset[str]) -> Uebersicht:
    """``schreibende``: die Flows, die ins Repository schreiben (``client.schreibende_flows``)."""
    wendungen = _wendungen(ablauf)
    bekannt = katalog.katalog()
    werkzeuge: list[str] = []
    module: list[str] = []
    for s in ablauf.schritte:
        if s.typ == "werkzeug" and s.werkzeug:
            werkzeuge.append(s.werkzeug)
        if s.typ == "modul" and s.modul:
            module.append(s.modul)
        if s.typ == "agent" and s.agent:
            # ein UI-Modul unter den Werkzeugen der KI ist ein UI-Modul (Review AS-2) — nach dem
            # Katalog der Module, nicht nach dem Vorsatz ``ui_`` (Review F/G, F10)
            module += [w for w in s.agent.werkzeuge if w in bekannt]
            werkzeuge += [w for w in s.agent.werkzeuge if w not in bekannt]
    auftraege = [s for s in ablauf.schritte if s.typ == "auftrag" and s.flow]
    return Uebersicht(
        wendungen=len(wendungen),
        wendung_beispiel=_beispiel(wendungen[0]) if wendungen else "",
        seiten_muster=len(_einmal([m for a in ablauf.ausloeser if a.art == "seite"
                                   for m in a.muster])),
        start_module=_einmal([a.modul for a in ablauf.ausloeser
                              if a.art == "modul" and a.modul]),
        werkzeuge=_einmal(werkzeuge), ui_module=_einmal(module),
        flows=_einmal([s.flow for s in auftraege if s.flow]),
        flow_schreibt=any(s.repo_schreibt or s.flow in schreibende for s in auftraege))
