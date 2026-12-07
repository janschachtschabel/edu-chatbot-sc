"""Materialvorlagen im Agent-Modus (2026-12-07): das virtuelle Werkzeug ``material_vorlage``.

Geprüft wird gegen den ECHTEN Seed (``backend/seeds/05-canvas``), wo es um Inhalte geht — Vorlagen,
gemeinsame Regeln, Aliase sind Daten, die auseinanderlaufen können — und gegen Attrappen des
Konfig-Speichers, wo es um Schalter und Rückfälle geht.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
import yaml

from boerdi.domain.canvas import types as canvas_types
from boerdi.domain.config_models.canvas import CanvasMaterialTypesArea
from boerdi.services import agent_tool_overview as ov
from boerdi.services import agent_tools, llm, material_vorlage
from boerdi.services import canvas_service as cs
from tests.test_agent_loop import _lauf, _resp_text, _resp_tools, _tool_call

_SEEDS = Path(__file__).resolve().parents[1] / "seeds" / "05-canvas"
_SEED = yaml.safe_load((_SEEDS / "material-types.yaml").read_text(encoding="utf-8"))
_ALIASE = yaml.safe_load((_SEEDS / "type-aliases.yaml").read_text(encoding="utf-8"))


@pytest.fixture
def seed(monkeypatch):
    """Der Konfig-Speicher liefert den Seed — veränderbar über das zurückgegebene Dict."""
    daten = {"agent_werkzeug": _SEED["agent_werkzeug"], "global_rules": _SEED["global_rules"],
             "material_types": _SEED["material_types"]}
    loader = canvas_types.config_loader
    monkeypatch.setattr(loader, "load_canvas_material_types", lambda: daten["material_types"])
    monkeypatch.setattr(loader, "load_canvas_material_settings", lambda: {
        "agent_werkzeug": daten["agent_werkzeug"], "global_rules": daten["global_rules"]})
    monkeypatch.setattr(loader, "load_canvas_type_aliases", lambda: _ALIASES_BUNDLE)
    return daten


_ALIASES_BUNDLE = {"aliases": _ALIASE["aliases"], "short_whitelist": _ALIASE["short_whitelist"],
                   "lrt_to_type": _ALIASE["lrt_to_type"]}


# ── Seed ──────────────────────────────────────────────────────────────


def test_seed_hat_alle_dreissig_didaktischen_typen_und_gemeinsame_regeln():
    CanvasMaterialTypesArea.model_validate(_SEED)
    didaktisch = [m for m in _SEED["material_types"]
                  if m["category"] == "didaktisch" and m["id"] != "auto"]
    assert len(didaktisch) == 30
    assert all(m["structure"].strip() for m in _SEED["material_types"])
    assert _SEED["agent_werkzeug"] is True
    regeln = _SEED["global_rules"]
    # Nutzerwunsch 2026-12-07: am kompendialen Text der Sammlung ausrichten (Lehrplanvorgaben).
    assert "kompendiale Text der Sammlung" in regeln and "Lehrplanvorgaben" in regeln
    assert "Erfinde keine Quellen, Zitate oder Lehrplanbezüge" in regeln
    # Die Schreibweise, die das Widget als Formel zeigt (Master-Skill, ``formel.ts``).
    assert "\\( … \\)" in regeln


# ── Werkzeug-Erklärung und Schalter ───────────────────────────────────


def test_angeboten_mit_allen_kennungen_als_auswahl(seed):
    definition = material_vorlage.definition()
    assert definition["function"]["name"] == "material_vorlage"
    auswahl = definition["function"]["parameters"]["properties"]["typ"]["enum"]
    assert auswahl == [m["id"] for m in seed["material_types"]]


def test_abgeschaltet_im_studio_kein_werkzeug(seed):
    seed["agent_werkzeug"] = False
    assert material_vorlage.definition() is None
    # Die Übersicht des Studios zeigt die Beschreibung trotzdem.
    assert material_vorlage.definition(trotz_schalter=True) is not None


def test_ohne_speicher_vorgabe_an(monkeypatch):
    """Ein fehlender Schlüssel heißt „an“ — wie die Vorgabe im Modell."""
    monkeypatch.setattr(canvas_types.config_loader, "load_canvas_material_settings",
                        lambda: {"agent_werkzeug": True, "global_rules": ""})
    assert canvas_types.material_vorlage_aktiv() is True


def test_unlesbare_einstellungen_fallen_auf_die_vorgabe(monkeypatch):
    def _kaputt():
        raise RuntimeError("kaputt (test)")
    monkeypatch.setattr(canvas_types.config_loader, "load_canvas_material_settings", _kaputt)
    assert canvas_types.material_vorlage_aktiv() is True
    assert canvas_types.get_global_rules() == ""


# ── Antwort ───────────────────────────────────────────────────────────


def test_vorlage_mit_gemeinsamen_regeln(seed):
    text = material_vorlage.antwort({"typ": "lernkarten"})
    assert "Lernkarten" in text and "``lernkarten``" in text
    assert "GEMEINSAME REGELN" in text and "kompendiale Text der Sammlung" in text
    assert "**Vorderseite – Frage:**" in text  # die Vorlage des Nutzers, wörtlich
    # Review m4: die Ausgaberegeln gelten dem Material im Rahmen, nicht der Chat-Antwort.
    assert text.endswith("deine Chat-Antwort dazu schreibst du wie gewohnt.")


def test_ohne_gepflegten_aufbau_keine_leere_ueberschrift(seed):
    seed["material_types"] = [{"id": "x", "label": "X", "category": "didaktisch"}]
    text = material_vorlage.antwort({"typ": "x"})
    assert "AUFBAU UND REGELN" not in text and "kein Aufbau gepflegt" in text


def test_analytischer_typ_ohne_unterrichtsregeln(seed):
    text = material_vorlage.antwort({"typ": "bericht"})
    assert "GEMEINSAME REGELN" not in text
    assert "Management-Bericht" in text


def test_freier_name_ueber_die_aliase(seed):
    assert "``struktur``" in material_vorlage.antwort({"typ": "Mindmap"})
    assert "``exit_ticket``" in material_vorlage.antwort({"typ": "Exit-Ticket"})


def test_unbekannter_typ_faellt_auf_auto(seed):
    text = material_vorlage.antwort({"typ": "Kreuzworträtsel"})
    assert "``auto``" in text and "„Kreuzworträtsel“ ist kein gepflegter Typ" in text
    assert "``auto``" in material_vorlage.antwort({})


def test_geaenderte_vorlage_wirkt_sofort(seed):
    """Studio-Pflege ohne Neustart: das Werkzeug liest bei jedem Aufruf."""
    seed["material_types"] = [*seed["material_types"][:1], {
        "id": "arbeitsblatt", "label": "Arbeitsblatt", "category": "didaktisch",
        "structure": "NEUE VORLAGE AUS DEM STUDIO"}]
    seed["global_rules"] = "NEUE REGEL"
    text = material_vorlage.antwort({"typ": "arbeitsblatt"})
    assert "NEUE VORLAGE AUS DEM STUDIO" in text and "NEUE REGEL" in text


# ── Katalog und Schleife ──────────────────────────────────────────────


def test_im_katalog_und_nicht_sperrbar(seed):
    werkzeug = material_vorlage.definition()
    namen = [t["function"]["name"] for t in agent_tools.build_agent_tools(
        include_submit=False, blocked_tools=["material_vorlage"], vorlage_tool=werkzeug)]
    assert "material_vorlage" in namen
    ohne = [t["function"]["name"] for t in agent_tools.build_agent_tools(include_submit=False)]
    assert "material_vorlage" not in ohne


def test_die_schleife_beantwortet_den_aufruf_selbst(monkeypatch, seed):
    class _NieAufrufen:
        async def __call__(self, name, args):  # pragma: no cover - darf nicht laufen
            raise AssertionError(f"{name} haette nie an den MCP gehen duerfen")

    _fake, run, msgs = _lauf(monkeypatch, [
        _resp_tools([_tool_call("material_vorlage", {"typ": "quiz"})]),
        _resp_text("fertig"),
    ], outcome=_NieAufrufen(), material_vorlage=material_vorlage.antwort)
    assert "material_vorlage" in run.tools_called
    antwort = [m for m in msgs if m.get("role") == "tool"][-1]["content"]
    assert "Quiz" in antwort and "GEMEINSAME REGELN" in antwort



def test_dieselbe_vorlage_zweimal_ist_kein_stillstand(monkeypatch, seed):
    """Review m1: zwei Quizze holen zweimal die Quiz-Vorlage — der Lauf geht weiter."""
    _fake, run, msgs = _lauf(monkeypatch, [
        _resp_tools([_tool_call("material_vorlage", {"typ": "quiz"}, "a"),
                     _tool_call("material_vorlage", {"typ": "quiz"}, "b")]),
        _resp_text("fertig"),
    ], material_vorlage=material_vorlage.antwort)
    assert run.stop_reason == "text"
    assert run.tools_called == ["material_vorlage", "material_vorlage"]


def test_uebersicht_zeigt_den_schalter(monkeypatch, seed):
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: False)
    monkeypatch.setattr(ov, "load_policy_config", lambda: {})
    monkeypatch.setattr(ov, "load_rag_config", lambda: {})
    an = next(t for t in ov.werkzeugliste()["tools"] if t["name"] == "material_vorlage")
    assert (an["kind"], an["offered"], an["locks"]) == ("virtual", True, [])
    seed["agent_werkzeug"] = False
    aus = next(t for t in ov.werkzeugliste()["tools"] if t["name"] == "material_vorlage")
    assert (aus["offered"], aus["locks"]) == (False, [{"code": "material_templates_off"}])
    assert aus["description"]


# ── Muster-Weg ────────────────────────────────────────────────────────


class _Antwort:
    def __init__(self, text):
        self.choices = [type("C", (), {"message": type("M", (), {"content": text})()})()]


def _prompt(monkeypatch, typ: str) -> str:
    gesehen: dict = {}

    async def _llm(**kw):
        gesehen.update(kw)
        return _Antwort("# Titel\n\nText")

    async def _wiki(*_a, **_k):
        return None

    monkeypatch.setattr(llm, "chat_completion", _llm)
    monkeypatch.setattr(cs, "fetch_wikipedia_summary", _wiki)
    asyncio.run(cs.generate_canvas_content("Brüche", typ))
    return gesehen["messages"][1]["content"]


def test_muster_weg_stellt_die_regeln_vor_die_vorgaben(monkeypatch, seed):
    prompt = _prompt(monkeypatch, "arbeitsblatt")
    assert prompt.index("Gemeinsame Regeln:") < prompt.index("Vorgaben:")
    assert "kompendiale Text der Sammlung" in prompt


def test_muster_weg_analytisch_ohne_regeln(monkeypatch, seed):
    assert "Gemeinsame Regeln:" not in _prompt(monkeypatch, "bericht")


def test_muster_weg_ohne_regeln_wie_bisher(monkeypatch, seed):
    seed["global_rules"] = ""
    prompt = _prompt(monkeypatch, "arbeitsblatt")
    assert "Gemeinsame Regeln" not in prompt
    assert "Typ: **📝 Arbeitsblatt**\n\nVorgaben:\n" in prompt
