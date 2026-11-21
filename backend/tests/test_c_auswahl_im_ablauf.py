"""Paket C (Plan 2026-11-20, FS-4/FS-6): Auswahl statt Freitext im Editor eines Ablaufs.

- ``Catalog("name", fest=True)`` zeichnet einen Katalog als GESCHLOSSEN aus (``x-catalog-fest``):
  das Studio zeigt eine echte Auswahl statt eines Textfelds mit Vorschlägen. Wie jede Auszeichnung
  ändert sie keinen Typ — ein gespeicherter Wert außerhalb des Katalogs lädt und speichert weiter
  (das Studio zeigt ihn markiert); was nicht geht, sagt die Prüfung (``services/ablauf/pruefung``).
- Geschlossen: ``modul`` (Schritt und Auslöser), ``werkzeug``, ``flow``, die Werkzeuge eines
  KI-Schritts. Offen (neue Teilnamen entstehen hier): ``schreibt``, ``agent.ausgabe``,
  ``freitext.schreibt``, ``verwirft``, ``wenn_teil``.
- Schritt-Kennungen als Auswahl der Schritte (``SchrittZiel``): ``bei_fehler``, ``TestEingabe.bei``,
  ``AblaufTest.ab``.
- Die Kataloge dazu liefert ``GET /api/config/choices`` (``api/config_choices``).
"""

from __future__ import annotations

from typing import Annotated, Any

import pytest
from pydantic import BaseModel

from boerdi.api import config_choices
from boerdi.domain.config_models import ablauf as modell
from boerdi.domain.config_models._shared import Catalog
from boerdi.domain.config_models.ablauf import (
    AblaufArea,
    AblaufTest,
    AgentSchritt,
    Ausloeser,
    Freitext,
    Schnellantwort,
    Schritt,
)
from boerdi.services.ablauf import pruefung, werkzeuge
from boerdi.services.auftraege import client
from boerdi.settings import get_settings
from boerdi.ui_module import katalog


def _zweig(prop: dict[str, Any]) -> dict[str, Any]:
    """Der Nicht-null-Zweig eines ``X | None`` — dort legt pydantic die Auszeichnung des Typs ab."""
    return next((z for z in prop.get("anyOf", ()) if z.get("type") != "null"), prop)


def _props(modell: type[BaseModel]) -> dict[str, Any]:
    return modell.model_json_schema()["properties"]


# ── die Auszeichnung ────────────────────────────────────────────────────────────────────────

def test_fest_steht_als_eigener_schluessel_im_schema():
    class M(BaseModel):
        offen: Annotated[str, Catalog("tools")] = ""
        fest: Annotated[str, Catalog("tools", fest=True)] = ""

    props = M.model_json_schema()["properties"]
    assert props["fest"]["x-catalog"] == "tools" and props["fest"]["x-catalog-fest"] is True
    assert props["offen"]["x-catalog"] == "tools" and "x-catalog-fest" not in props["offen"]


@pytest.mark.parametrize(("modell", "feld", "name"), [
    (Schritt, "modul", "ablauf_module"),
    (Schritt, "werkzeug", "ablauf_werkzeuge"),
    (Schritt, "flow", "ablauf_flows"),
    (Ausloeser, "modul", "ablauf_module"),
])
def test_geschlossene_auswahl_am_schritt_und_am_ausloeser(modell, feld, name):
    zweig = _zweig(_props(modell)[feld])
    assert zweig.get("x-catalog") == name, feld
    assert zweig.get("x-catalog-fest") is True, feld


def test_die_werkzeuge_eines_ki_schritts_sind_chips_aus_einem_geschlossenen_katalog():
    eintrag = _props(AgentSchritt)["werkzeuge"]["items"]
    assert eintrag.get("x-catalog") == "agent_werkzeuge"
    assert eintrag.get("x-catalog-fest") is True


@pytest.mark.parametrize(("modell", "feld"), [
    (Schritt, "schreibt"), (AgentSchritt, "ausgabe"), (Freitext, "schreibt"),
    (Ausloeser, "wenn_teil"),
])
def test_teilnamen_bekommen_offene_vorschlaege(modell, feld):
    """Offen: ein neuer Teil entsteht genau hier — sein Name steht noch in keinem Katalog."""
    zweig = _zweig(_props(modell)[feld])
    assert zweig.get("x-catalog") == "vorgang_teile", feld
    assert "x-catalog-fest" not in zweig, feld


def test_verwirft_schlaegt_die_teile_am_eintrag_vor():
    liste = _zweig(_props(Schnellantwort)["verwirft"])
    assert liste["items"].get("x-catalog") == "vorgang_teile"
    assert "x-catalog-fest" not in liste["items"]
    assert liste["items"].get("pattern")            # die Form der Kennung bleibt geprüft


@pytest.mark.parametrize(("modell", "feld"), [
    (Schritt, "bei_fehler"), (modell.TestEingabe, "bei"), (AblaufTest, "ab"),
])
def test_schritt_kennungen_sind_eine_auswahl_der_schritte(modell, feld):
    prop = _props(modell)[feld]
    assert (prop.get("x-widget") or _zweig(prop).get("x-widget")) == "schritt-ziel", feld


def test_bei_fehler_behaelt_seine_schrittarten():
    """Zwei Auszeichnungen an einer Eigenschaft — keine verdrängt die andere."""
    prop = _props(Schritt)["bei_fehler"]
    assert prop["x-nur-bei"] == {"feld": "typ",
                                 "werte": ["agent", "auftrag", "modul", "werkzeug"]}
    assert _props(Schritt)["schreibt"]["x-nur-bei"]["werte"] == ["auftrag", "nachricht", "werkzeug"]


# ── nur Bedienhilfe: der Bestand lädt und speichert ─────────────────────────────────────────

def test_werte_ausserhalb_der_kataloge_laden_und_bleiben_wie_sie_sind():
    roh = {
        "id": "alt", "titel": {"de": "Alt"},
        "ausloeser": [{"art": "modul", "modul": "ui_gibt_es_nicht", "wenn_teil": "fremd"}],
        "schritte": [
            {"id": "a", "typ": "modul", "modul": "ui_abgeschafft", "bei_fehler": "nirgends"},
            {"id": "b", "typ": "werkzeug", "werkzeug": "altes_werkzeug", "schreibt": "neu_hier"},
            {"id": "c", "typ": "auftrag", "flow": "wlo/nicht-mehr-frei"},
            {"id": "d", "typ": "agent",
             "agent": {"werkzeuge": ["wlo_update_node", "x"], "ausgabe": "nie_gesehen"}},
            {"id": "e", "typ": "nachricht", "text": {"de": "?"},
             "optionen": [{"id": "o", "label": {"de": "O"}, "ziel": "a", "verwirft": ["weg"]}],
             "freitext": {"ziel": "a", "schreibt": "freier_teil"}},
            {"id": "z", "typ": "ende"},
        ],
        "tests": [{"name": "t", "ab": "fehlt", "eingaben": [{"bei": "auch_nicht"}]}],
    }
    ablauf = AblaufArea.model_validate(roh)
    aus = ablauf.model_dump(mode="json", exclude_none=True)
    assert aus["ausloeser"][0]["modul"] == "ui_gibt_es_nicht"
    assert [s.get("modul") or s.get("werkzeug") or s.get("flow") for s in aus["schritte"][:3]] == [
        "ui_abgeschafft", "altes_werkzeug", "wlo/nicht-mehr-frei"]
    assert aus["schritte"][0]["bei_fehler"] == "nirgends"
    assert aus["schritte"][3]["agent"]["werkzeuge"] == ["wlo_update_node", "x"]
    assert aus["schritte"][4]["optionen"][0]["verwirft"] == ["weg"]
    assert aus["tests"][0]["ab"] == "fehlt"
    assert aus["tests"][0]["eingaben"][0]["bei"] == "auch_nicht"
    # … und die Prüfung bleibt die Instanz: sie meldet, was es nicht gibt (hier nicht verdoppelt)
    befunde = " ".join(pruefung.pruefe(ablauf))
    for wort in ("ui_abgeschafft", "altes_werkzeug", "wlo_update_node"):
        assert wort in befunde, wort


# ── die Kataloge ────────────────────────────────────────────────────────────────────────────

def test_die_neuen_kataloge_werden_geliefert():
    for name in ("ablauf_module", "agent_werkzeuge"):
        assert name in config_choices.CATALOG_NAMES, name


def test_der_modul_katalog_nennt_jedes_ui_modul_mit_titel():
    eintraege = config_choices._SOURCES["ablauf_module"]()
    module = katalog.katalog()
    assert [e["value"] for e in eintraege] == sorted(module)
    je = {e["value"]: e["label"] for e in eintraege}
    assert je["ui_upload"] == f"ui_upload: {module['ui_upload']['titel']['de']}"
    assert all(e["area"] == "" for e in eintraege)        # kein eigenes Formular je Modul


def test_der_agent_katalog_ist_genau_was_die_pruefung_erlaubt():
    """Eine Quelle: ``pruefung.agent_werkzeug`` — lesende WLO-Werkzeuge und UI-Module mit
    Agent-Freigabe, nie ein schreibendes."""
    werte = [e["value"] for e in config_choices._SOURCES["agent_werkzeuge"]()]
    module = katalog.katalog()
    kandidaten = set(werkzeuge.LESENDE_MCP) | set(module) | set(werkzeuge.DIENSTE)
    assert werte == sorted(n for n in kandidaten if pruefung.agent_werkzeug(n, module))
    assert set(werkzeuge.LESENDE_MCP) <= set(werte)
    assert "ui_strukturentwurf" in werte and "ui_fortschritt" not in werte
    assert not any(werkzeuge.schreibend(n) for n in werte)
    assert not set(werte) & set(werkzeuge.DIENSTE)        # Dienste ruft nur ein werkzeug-Schritt
    je = {e["value"]: e["label"] for e in config_choices._SOURCES["agent_werkzeuge"]()}
    assert je["search_wlo_all"] == "search_wlo_all (lesend)"
    assert je["ui_strukturentwurf"].startswith("ui_strukturentwurf: ")


@pytest.fixture
def freigabe(monkeypatch):
    """Die Freigabe im Studio: freigegebene Flows und die als schreibend gekennzeichneten."""
    for name in ("B_API_JOBS_START_PATH", "B_API_JOBS_FLOWS"):
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    lage = {"flows": ["wlo/volltext", "wlo/sammlung-anlegen"],
            "schreibend": ["wlo/sammlung-anlegen"]}
    monkeypatch.setattr(client, "load_kestra_flows", lambda: list(lage["flows"]) or None)
    monkeypatch.setattr(client, "load_schreibende_flows", lambda: frozenset(lage["schreibend"]))
    yield lage
    get_settings.cache_clear()


def test_ein_flow_steht_mit_kurzem_namen_und_dem_schreib_vermerk_da(freigabe):
    eintraege = config_choices._SOURCES["ablauf_flows"]()
    assert [e["value"] for e in eintraege] == ["wlo/sammlung-anlegen", "wlo/volltext"]
    je = {e["value"]: e["label"] for e in eintraege}
    assert je["wlo/volltext"] == "volltext"
    assert je["wlo/sammlung-anlegen"] == "sammlung-anlegen – schreibt ins Repository"


def test_gleiche_kurznamen_stehen_mit_vollem_namen_da(freigabe):
    """Zwei Flows mit demselben letzten Glied wären in der Auswahl nicht zu unterscheiden."""
    freigabe["flows"] = ["wlo/volltext", "test/volltext", "wlo/anderes"]
    je = {e["value"]: e["label"] for e in config_choices._SOURCES["ablauf_flows"]()}
    assert je == {"wlo/volltext": "wlo/volltext", "test/volltext": "test/volltext",
                  "wlo/anderes": "anderes"}


# ── Review Studio, Befund 9: die Angaben eines Eintrags einzeln ─────────────────────────────

def test_werkzeug_eintraege_tragen_ihre_art_einzeln():
    """Das Studio setzt die Beschriftung je Sprache zusammen und gruppiert die Auswahl (Dienste,
    lesende WLO-Werkzeuge, schreibende mit Freigabe) — dafür stehen Art und „schreibt“ als eigene
    Angaben da, nicht nur im deutschen Label."""
    je = {e["value"]: e for e in config_choices._SOURCES["ablauf_werkzeuge"]()}
    assert {e["art"] for e in je.values()} == {"dienst", "lesend", "schreibend"}
    for name in werkzeuge.DIENSTE:
        assert (je[name]["art"], je[name]["schreibt"]) == ("dienst", False), name
    for name in werkzeuge.LESENDE_MCP:
        assert (je[name]["art"], je[name]["schreibt"]) == ("lesend", False), name
    schreibende = [e for e in je.values() if e["art"] == "schreibend"]
    assert schreibende and all(e["schreibt"] is True for e in schreibende)
    assert all(werkzeuge.freigebbar(e["value"]) for e in schreibende)


def test_modul_eintraege_tragen_den_titel_je_sprache():
    module = katalog.katalog()
    for quelle in ("ablauf_module", "agent_werkzeuge"):
        je = {e["value"]: e for e in config_choices._SOURCES[quelle]()}
        eintrag = je["ui_strukturentwurf"]
        assert eintrag["art"] == "modul"
        assert eintrag["titel"] == {"de": module["ui_strukturentwurf"]["titel"]["de"],
                                    "en": module["ui_strukturentwurf"]["titel"]["en"]}
    agent = {e["value"]: e for e in config_choices._SOURCES["agent_werkzeuge"]()}
    suche = agent["search_wlo_all"]
    assert (suche["art"], suche["schreibt"]) == ("lesend", False)


def test_flow_eintraege_sagen_einzeln_ob_sie_schreiben(freigabe):
    je = {e["value"]: e for e in config_choices._SOURCES["ablauf_flows"]()}
    assert (je["wlo/volltext"]["art"], je["wlo/volltext"]["schreibt"]) == ("flow", False)
    assert je["wlo/sammlung-anlegen"]["schreibt"] is True


def test_die_bisherigen_angaben_bleiben_fuer_andere_nutzer_des_endpunkts():
    """Rückwärts verträglich: Wert, (deutsche) Beschriftung und Bereich stehen an JEDEM Eintrag
    jedes Katalogs — die neuen Angaben kommen dazu, wo es sie gibt."""
    for name, quelle in config_choices._SOURCES.items():
        if name in ("patterns", "personas", "intents", "states", "entities", "rag_areas",
                    "guardrails", "tools", "mcp_tools"):
            continue                                      # brauchen die Konfiguration (Speicher)
        for eintrag in quelle():
            assert {"value", "label", "area"} <= set(eintrag), (name, eintrag)
            assert all(isinstance(eintrag[k], str) for k in ("value", "label", "area"))
