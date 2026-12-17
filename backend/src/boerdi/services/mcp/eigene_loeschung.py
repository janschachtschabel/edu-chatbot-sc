"""``wlo_delete_own_content`` — eigene Datensätze im persönlichen Bereich löschen (Plan 2026-11-20,
Paket H; MCP ab 1.6.0, ``docs/mcp-antwort-2026-11-20-eigene-inhalte-loeschen.md``).

Der Server begrenzt das Löschen auf eigene, unbenutzte, nicht öffentliche Datensätze. Er weiß aber
nicht, **welcher** davon eine Gliederungsdatei dieses Uploads war — das bindet der Chatbot
(``services/ablauf/gliederung_loeschen``). Hier sitzt die letzte Wache dafür, an zwei Stellen:

- ``transport.call_tool`` — der unterste gemeinsame Weg zu JEDEM MCP-Server. H-Review, Befund 4:
  nicht nur der Client ruft ihn; ``ablage/mcp_ablage``, ``auftraege/mcp_starter``,
  ``mcp/anmeldung`` und ``mcp/fremdwerkzeuge`` gehen an ``client._einzelaufruf`` vorbei. Die Wache
  gilt dort für jeden Aufrufer und jede Adresse, auch für künftige;
- ``client._einzelaufruf`` (über ``angebot.lokale_ablehnung``) — davor, damit die Ablehnung als
  gewöhnliche Antwort mit Code zurückkommt und nichts wiederholt wird.

**Ohne ausdrückliche Erlaubnis geht kein Aufruf hinaus** — keine Vorschau, keine Bestätigung,
keine Fortsetzung. Die Erlaubnis (:func:`erlaubnis`) nennt die Knoten und gilt nur für die Dauer
eines ``with``-Blocks im aufrufenden Zug; geöffnet wird sie nur dort, wo die Bindung an den Lauf
geprüft ist. Ein Weg, der das vergisst (eine Werkzeugschleife, ein künftiger Endpunkt), löscht
deshalb nichts: er bekommt eine Ablehnung, ohne dass gesendet wurde.

Eine ContextVar, gesetzt und zurückgesetzt im selben Aufruf (kein Zustand über Knoten des Graphen
hinweg): der Aufruf des Werkzeugs läuft innerhalb des Blocks, im selben Kontext. Sie trägt einen
Schein (:class:`_Schein`), keinen bloßen Wert — H-Review, Befund 10: eine Aufgabe, die IM Block
entsteht, erbt den Kontext; mit dem Ende des Blocks ist der Schein für alle zu, auch für sie.

**Grenze:** innerhalb des Blocks gilt die Erlaubnis für jeden Aufruf mit diesen Knoten, nicht nur
für einen. Einmalig wäre falsch: das Einlösen legt nach einem verfallenen Schlüssel dieselben
Angaben neu vor, und der Client holt die Antwort eines bestätigten Aufrufs nach (``nachholen``) —
eine verbrauchte Erlaubnis machte daraus eine lokale Ablehnung, die wie „nichts gelöscht“ läse.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Final

from boerdi.services.mcp import faehigkeiten

WERKZEUG: Final = "wlo_delete_own_content"
#: Derselbe Name bei der Linie core (``domain/mcp_vertrag``).
_NAME_BEIM_CORE: Final = "delete_own_content"
#: So viele Knoten nimmt der Server je Aufruf (``OWN_DELETE_MAX``).
HOECHSTENS: Final = 10


class _Schein:
    """Die Erlaubnis eines Blocks: die Knoten und ob der Block noch offen ist."""

    __slots__ = ("knoten", "offen")

    def __init__(self, knoten: frozenset[str]) -> None:
        self.knoten, self.offen = knoten, True


_ERLAUBT: ContextVar[_Schein | None] = ContextVar("eigene_loeschung_erlaubt", default=None)

_ABGELEHNT: Final = (
    "Aus WLO gelöscht wird nur, was dieser Ablauf selbst als Gliederungsdatei abgelegt hat, und "
    "nur nach der Freigabe in der Vorschau. Es wurde nichts gelöscht und nichts gesendet.")


def gefuehrt() -> bool:
    """Führt der bereitgestellte MCP-Server das Werkzeug? ``False``, solange das offen ist."""
    return faehigkeiten.kennt_werkzeug(WERKZEUG)


@contextmanager
def erlaubnis(knoten: Iterable[str] | None) -> Iterator[None]:
    """Für die Dauer des Blocks darf das Werkzeug für genau diese Knoten (oder einen Teil davon)
    hinaus. ``None`` oder leer: nichts ist erlaubt — der Block ändert dann nichts."""
    erlaubt = frozenset(k for k in knoten or () if isinstance(k, str) and k)
    if not erlaubt:
        yield
        return
    schein = _Schein(erlaubt)
    marke = _ERLAUBT.set(schein)
    try:
        yield
    finally:
        schein.offen = False            # auch für Aufgaben, die im Block entstanden sind
        _ERLAUBT.reset(marke)


def nicht_moeglich(werkzeug: str, argumente: dict[str, Any]) -> str | None:
    """Ein Satz, wenn der Aufruf nicht hinausgehen darf — sonst ``None``. Jedes andere Werkzeug
    bleibt unberührt. Auch ein Aufruf mit einem Schlüssel des Servers (Bestätigung, Fortsetzung)
    braucht die Erlaubnis: gerade er löscht."""
    # Review 17.12. (MINOR 1): auch unter dem Namen des core — falls ihn ein Weg ohne Übersetzung
    # nennt (etwa vor der ersten Werkzeugliste)
    if werkzeug not in (WERKZEUG, _NAME_BEIM_CORE):
        return None
    schein = _ERLAUBT.get()
    kennungen = argumente.get("nodeIds")
    if (schein is None or not schein.offen or not isinstance(kennungen, list)
            or not 1 <= len(kennungen) <= HOECHSTENS
            or not all(isinstance(k, str) and k for k in kennungen)
            or len(set(kennungen)) != len(kennungen) or not set(kennungen) <= schein.knoten):
        return _ABGELEHNT
    return None
