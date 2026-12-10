"""Was das Modell von einem MCP-Werkzeug angeboten bekommt, wenn der Server mehr kann.

Chatbot und MCP-Server werden getrennt bereitgestellt. Die Kataloge (``tool_defs``,
``tool_defs_curation``) beschreiben, was jeder Stand des Servers kann; dieses Modul legt darauf,
was nur der neuere kennt — je Paket ein Modul, das selbst prüft, ob der bereitgestellte Server es
führt (:mod:`faehigkeiten`):

- :mod:`sammlung_per_name` (N3): eine Sammlung über ihren Titel, an fünf Lesewerkzeugen.
- :mod:`werte_hinzufuegen` (N2): Werte ergänzen statt ersetzen, Listen, Inhaltstypen nachschlagen.
- :mod:`suche_mehrfach` (N4): mehrere Inhaltssuchen in einem Aufruf — ein ganzes Werkzeug, das
  nur der neuere Server führt (:func:`zusaetzliche`).
- :mod:`baum_lesen` (SW-1): ein Sammlungsbaum als flache Liste (ein ganzes Werkzeug) und die
  gespeicherte Reihenfolge an zwei Lesewerkzeugen.
- :mod:`baum_metadaten` (SW-2): Fach, Bildungsstufe und Schlagworte gleich beim Anlegen eines
  Sammlungsbaums.
- :mod:`sammlungspflege` (SW-3): sieben Kuratier-Werkzeuge, die im Katalog stehen und nur
  angeboten werden, wenn der Server sie führt (:func:`gefuehrt`); Umsortieren und Vorschlagen an
  den Einsortier-Werkzeugen.
- :mod:`eigene_loeschung` (Paket H): ``wlo_delete_own_content`` — im Katalog, aber in keinem
  Angebot an die KI; jeder Aufruf ohne Erlaubnis des Ablaufs wird hier abgelehnt
  (:func:`lokale_ablehnung`).
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from boerdi.services.mcp import (
    baum_lesen,
    baum_metadaten,
    eigene_loeschung,
    faehigkeiten,
    sammlung_per_name,
    sammlungspflege,
    suche_mehrfach,
    werte_hinzufuegen,
)

#: Lesewerkzeuge, die in keinem Katalog stehen und nur angeboten werden, wenn der Server sie
#: führt. Jedes Modul trägt ``WERKZEUG``, ``DEFINITION``, ``angeboten()`` und ``definitionen()``.
#: Die Werkzeugübersicht des Studios und der Schalter am MCP-Server lesen diese Liste.
BEDINGT_LESEND = (suche_mehrfach, baum_lesen)


def nach_faehigkeit(definition: dict[str, Any]) -> dict[str, Any]:
    """Die Definition, wie der bereitgestellte Server sie versteht (eine Kopie, wenn sich etwas
    ändert; sonst die Definition selbst)."""
    return fuer_muster(sammlung_per_name.erweitert(definition))


def fuer_muster(definition: dict[str, Any]) -> dict[str, Any]:
    """Wie :func:`nach_faehigkeit`, ohne die Sammlung per Titel: Die bleibt an den direkten
    Werkzeugen dem Agenten vorbehalten (N3). Für Werkzeuge, die ein Muster beim Namen nennt."""
    return zugeschnitten(sammlungspflege.erweitert(
        baum_metadaten.erweitert(baum_lesen.erweitert(werte_hinzufuegen.erweitert(definition)))))


def zugeschnitten(definition: dict[str, Any]) -> dict[str, Any]:
    """Nur die Parameter, die der Server an diesem Werkzeug nennt (Plan 2026-12-09).

    Ein Profil ohne eine Dimension (etwa kein Fach-Filter) oder ein älterer Stand führt den
    Parameter nicht; der Server verwürfe ihn still, das Modell erwartete eine Wirkung. Ohne
    Werkzeugliste bleibt die Definition unberührt (dieselbe, keine Kopie)."""
    fn = definition.get("function") or {}
    name = fn.get("name") or ""
    schema = fn.get("parameters") or {}
    eigenschaften = schema.get("properties") or {}
    if not (faehigkeiten.bekannt() and faehigkeiten.kennt_werkzeug(name)):
        return definition
    bleiben = {p: s for p, s in eigenschaften.items() if faehigkeiten.kennt(name, p)}
    if len(bleiben) == len(eigenschaften):
        return definition
    neu_schema = {**schema, "properties": bleiben}
    if "required" in schema:
        neu_schema["required"] = [p for p in schema["required"] if p in bleiben]
    return {**definition, "function": {**fn, "parameters": neu_schema}}


def gefuehrt(werkzeug: str) -> bool:
    """Darf dieses Katalog-Werkzeug angeboten werden? Nein nur für die Kuratier-Werkzeuge, die
    der bereitgestellte Server (noch) nicht führt — ein Aufruf endete dort im Fehler.

    Plan 2026-12-09 (generische Anbindung): liegt die Werkzeugliste des Servers vor, wird nur
    angeboten, was sie nennt — so passt sich der Chatbot jedem Server und jeder Linie an."""
    if faehigkeiten.bekannt() and not faehigkeiten.kennt_werkzeug(werkzeug):
        return False
    if werkzeug == eigene_loeschung.WERKZEUG:           # Paket H: ab MCP 1.6.0
        return eigene_loeschung.gefuehrt()
    return sammlungspflege.gefuehrt(werkzeug)


def fuer_den_server(werkzeug: str, argumente: dict[str, Any]) -> dict[str, Any]:
    """Die Argumente, wie der bereitgestellte Server sie versteht — ohne Felder, die nur der
    neuere kennt und an denen ein älterer den ganzen Aufruf scheitern ließe."""
    return baum_metadaten.fuer_den_server(werkzeug, argumente)


def zusaetzliche() -> list[dict[str, Any]]:
    """Lesende Werkzeuge, die nur der neuere Server führt — leer, solange er sie nicht nennt."""
    return [d for modul in BEDINGT_LESEND for d in modul.definitionen()]


def lokale_ablehnung(werkzeug: str, argumente: dict[str, Any]) -> str | None:
    """Ein Satz für die KI, wenn ein Aufruf so nicht hinausgehen soll (der Server verwürfe eine
    Angabe still oder wiese den Aufruf mit einer Schemameldung ab) — sonst ``None``."""
    # Paket H zuerst: ohne Erlaubnis des Ablaufs geht das Löschen eigener Inhalte nie hinaus
    return (eigene_loeschung.nicht_moeglich(werkzeug, argumente)
            or werte_hinzufuegen.nicht_moeglich(werkzeug, argumente)
            or suche_mehrfach.nicht_moeglich(werkzeug, argumente)
            or baum_lesen.nicht_moeglich(werkzeug, argumente)
            or sammlungspflege.nicht_moeglich(werkzeug, argumente))


def hinweis_zum_senden(werkzeug: str, eingang: dict[str, Any],
                       gesendet: dict[str, Any]) -> str | None:
    """Ein Satz für KI und Person, wenn :func:`fuer_den_server` etwas herausgenommen hat."""
    return baum_metadaten.hinweis(werkzeug, eingang, gesendet)


def ohne_unbekannte(werkzeug: str, argumente: dict[str, Any],
                    vorher: Collection[str]) -> dict[str, Any]:
    """Plan 2026-12-09: Parameter, die der Chatbot selbst nachgesetzt hat (alles außer ``vorher``),
    nur behalten, wenn der Server sie an ``werkzeug`` nennt — ein Profil ohne die Dimension soll
    keinen Filter bekommen, den :func:`zugeschnitten` dem Modell gerade nicht angeboten hat.
    Unbekannte Liste oder nicht gelistetes Werkzeug: unverändert."""
    if not faehigkeiten.bekannt() or not faehigkeiten.kennt_werkzeug(werkzeug):
        return argumente
    return {k: v for k, v in argumente.items()
            if k in vorher or faehigkeiten.kennt(werkzeug, k)}
