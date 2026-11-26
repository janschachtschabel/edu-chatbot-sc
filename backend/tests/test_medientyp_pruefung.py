"""Medientyp nur aus dem Vokabular (Audit 2026-11-25).

Der Klassifikator darf ``medientyp`` als Klartext liefern; ohne Prüfung wurde „sexually
suggestive scene“ zum Suchfilter, ging ungefiltert an den MCP und blieb in der Sitzung für den
nächsten Zug stehen. Ein als Ganzes bekannter Wert bleibt; ein Typ in längerem Text gilt nur als
der Typ selbst (Review A2, m3); alles andere fällt weg.
"""

from __future__ import annotations

import pytest

from boerdi.services import medientyp_pruefung as mp
from boerdi.services.mcp import arg_resolvers


@pytest.fixture(autouse=True)
def _lrt_leer(monkeypatch):
    """Ohne geladenes Vokabular — der Normalfall in Tests (kein MCP)."""
    monkeypatch.setitem(arg_resolvers._label_to_uri_cache, "lrt", {})
    monkeypatch.setitem(arg_resolvers._label_cache_loaded, "lrt", False)
    monkeypatch.setattr(mp, "_seed_beispiele",
                        lambda: frozenset({"bild", "karte", "webseite", "video", "arbeitsblatt"}))


def _pruefe(entities):
    return mp.nur_bekannte_medientypen(entities)


@pytest.mark.parametrize("wert", ["Video", "Arbeitsblätter", "Quiz", "Sammlung", "Themenseiten",
                                  "Karte", "Webseite", "Bilder", "Karten"])
def test_als_ganzes_bekannte_typen_bleiben_wie_geschrieben(wert):
    assert _pruefe({"medientyp": wert})["medientyp"] == wert


@pytest.mark.parametrize("wert,typ", [
    ("sexually suggestive video scene", "Video"),
    ("interaktives Material", "Interaktiv"),
])
def test_ein_typ_in_laengerem_text_gilt_nur_als_der_typ(wert, typ):
    assert _pruefe({"medientyp": wert})["medientyp"] == typ


@pytest.mark.parametrize("wert", ["sexually suggestive scene", "humiliating message",
                                  "cruel message", "", "   "])
def test_freitext_faellt_weg(wert):
    assert "medientyp" not in _pruefe({"medientyp": wert, "thema": "Optik"})


def test_andere_entitaeten_bleiben_unberuehrt():
    out = _pruefe({"medientyp": "scene", "thema": "Optik", "fach": "Physik"})
    assert out == {"thema": "Optik", "fach": "Physik"}


def test_die_liste_behaelt_nur_bekannte_typen():
    out = _pruefe({"medientyp": "Video", "medientypen": ["Video", "humiliating message", "Quiz"]})
    assert out["medientyp"] == "Video" and out["medientypen"] == ["Video", "Quiz"]


def test_eine_leere_liste_faellt_weg():
    out = _pruefe({"medientyp": "scene", "medientypen": ["scene", "story"]})
    assert "medientyp" not in out and "medientypen" not in out


def test_rueckt_der_erste_bekannte_typ_nach():
    """Fällt ``medientyp`` weg, die Liste nennt aber einen bekannten Typ, gilt er."""
    out = _pruefe({"medientyp": "scene", "medientypen": ["scene", "Video"]})
    assert out["medientyp"] == "Video" and "medientypen" not in out


def test_ein_altwert_als_liste_wird_eintrag_fuer_eintrag_geprueft():
    out = _pruefe({"medientyp": ["Video", "humiliating message"]})
    assert out["medientyp"] == "Video" and "medientypen" not in out


def test_das_geladene_lrt_vokabular_zaehlt(monkeypatch):
    monkeypatch.setitem(arg_resolvers._label_to_uri_cache, "lrt",
                        {"nachricht": "uri:nachricht", "simulation": "uri:sim"})
    monkeypatch.setitem(arg_resolvers._label_cache_loaded, "lrt", True)
    assert _pruefe({"medientyp": "Nachricht"})["medientyp"] == "Nachricht"
    assert _pruefe({"medientyp": "Simulationen"})["medientyp"] == "simulation"
    # mit bekannter Schreibweise des Servers deren Label
    monkeypatch.setitem(arg_resolvers._uri_to_label, "lrt", {"uri:nachricht": "Nachricht"})
    assert _pruefe({"medientyp": "eine grausame Nachricht"})["medientyp"] == "Nachricht"
    assert "medientyp" not in _pruefe({"medientyp": "sexually suggestive scene"})


def test_ohne_geladenes_vokabular_kein_netzaufruf(monkeypatch):
    """Die Prüfung läuft in jedem Zug — sie lädt das Vokabular nie selbst."""
    async def _verboten(*_a, **_k):
        raise AssertionError("kein MCP-Aufruf in der Prüfung")

    monkeypatch.setattr(arg_resolvers, "call_mcp_tool", _verboten)
    assert "medientyp" not in _pruefe({"medientyp": "Hologramm"})


def test_der_echte_seed_nennt_seine_beispiele(monkeypatch):
    """Die Beispiele kommen aus dem Seed (``examples`` und ``positive_examples[].value``)."""
    from pathlib import Path

    import yaml

    monkeypatch.undo()
    seed = Path(__file__).resolve().parents[1] / "seeds" / "04-entities" / "entities.yaml"
    eintraege = yaml.safe_load(seed.read_text(encoding="utf-8"))["entities"]
    monkeypatch.setattr(mp, "load_entities", lambda: eintraege)
    assert {"bild", "karte", "webseite", "simulation"} <= mp._seed_beispiele()


def test_ein_als_text_gespeichertes_seed_feld_zerfaellt_nicht(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setattr(mp, "load_entities",
                        lambda: [{"id": "medientyp", "examples": "Video"}])
    assert mp._seed_beispiele() == frozenset({"video"})
