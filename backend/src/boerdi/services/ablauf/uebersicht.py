"""Paket F (Plan 2026-11-20): was die Liste der Abläufe im Studio je Ablauf sagt.

„Startet durch“ (Wendungen mit Beispiel, Seitenmuster, Module der Auslöser, welche Führung gilt)
und „Verwendet“ (Werkzeuge, UI-Module, Kestra-Flows, ob einer ins Repository schreibt) — am Server
aus dem geprüften Ablauf gerechnet: die Liste trägt Zahlen, ein Beispiel und Namen, nie die
Dokumente. Ohne Zugriff auf Konfiguration oder Anfrage: was davon abhängt (wer den Tour-Chip hält
und ob die Web-Tour an ist — :class:`TourLage` —, welche Flows als schreibend gelten), bringt der
Aufrufer einmal je Liste mit.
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
class TourLage:
    """Was die Führung angeht, einmal je Liste (``ausloeser.tour_lage`` und der Schalter der
    Web-Tour) — aus Sicht einer nicht angemeldeten Person: das Studio hat keine."""

    #: Die Kennung des Ablaufs, den der Tour-Chip startet (der erste aktive mit ``tour_chip``).
    chip: str | None = None
    #: Was er für die eingebaute Tour heißt: ``ersetzt``, ``nur_angemeldet`` (erst die Anmeldung
    #: erfüllt seine Voraussetzungen), leer: er startet über den Chip nicht.
    stand: str = ""
    #: Die eingebaute Web-Tour ist eingeschaltet (``website_tour.enabled``).
    tour_an: bool = True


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
    #: Welche Führung gilt, wenn der Ablauf ``tour_chip`` trägt (:func:`_tour_stand`): ``ersetzt``,
    #: ``nur_angemeldet``, ``eingebaut``, ``keine``, ``anderer``, ``aus``. Leer ohne ``tour_chip``.
    tour_stand: str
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


def _tour_stand(ablauf: AblaufArea, tour: TourLage) -> str:
    """Welche Führung gilt, an einem Ablauf mit ``tour_chip`` (Review F/G, F6–F8):

    - ``ersetzt``: er ersetzt die eingebaute Tour; ``nur_angemeldet``: nur für Angemeldete (seine
      Voraussetzungen erfüllt erst die Anmeldung — ohne sie gilt die Tour);
    - ``eingebaut``: die eingebaute Tour gilt, ``keine``: sie ist aus, es ist keine Führung aktiv
      — weil der Ablauf aus ist oder über den Chip nicht startet;
    - ``anderer``: ein früherer Ablauf hält den Tour-Chip (``ausloeser.per_tour_chip``: der erste
      aktive) — auch, wenn der selbst nicht startet;
    - ``aus``: der Ablauf ist aus, und ein anderer hält den Chip — was gilt, steht an dessen Zeile.

    „Aus“ steht vor ``anderer``: eingeschaltet ginge der Ablauf womöglich selbst vor."""
    if not ablauf.tour_chip:
        return ""
    ohne = "eingebaut" if tour.tour_an else "keine"
    if not ablauf.aktiv:
        return ohne if tour.chip is None else "aus"
    if tour.chip is not None and tour.chip != ablauf.id:
        return "anderer"
    # er hält den Chip — oder keiner (dann startet auch dieser über den Chip nicht)
    return (tour.stand if tour.chip == ablauf.id else "") or ohne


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


def uebersicht(ablauf: AblaufArea, *, tour: TourLage, schreibende: frozenset[str]) -> Uebersicht:
    """``tour``: wer den Tour-Chip hält und ob die Web-Tour an ist (:class:`TourLage`);
    ``schreibende``: die Flows, die ins Repository schreiben (``client.schreibende_flows``)."""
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
        tour_stand=_tour_stand(ablauf, tour),
        werkzeuge=_einmal(werkzeuge), ui_module=_einmal(module),
        flows=_einmal([s.flow for s in auftraege if s.flow]),
        flow_schreibt=any(s.repo_schreibt or s.flow in schreibende for s in auftraege))
