"""Teil B (Plan 2026-12-17): unbekannte Werkzeuge des Hauptservers (core) anbieten — B1–B3, B5, B6.

Gegen die echte Drahtform (``fixtures/mcp_core/tools_list.json``, b360678) plus konstruierte
Werkzeuge: ein lesendes QA-Werkzeug, ein schreibendes mit und eines ohne ``confirmToken``, ein
zerstörendes und eines ohne ``annotations`` (gilt als schreibend).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from boerdi.domain import unbekanntes_werkzeug as uw
from boerdi.domain.fremdwerkzeug import ist_fremd
from boerdi.services.mcp import auth, faehigkeiten, fremdwerkzeuge, transport
from boerdi.services.mcp import unbekannte_werkzeuge as uk

_CORE = json.loads((Path(__file__).parent / "fixtures" / "mcp_core" / "tools_list.json")
                   .read_text(encoding="utf-8"))

_LESEND = {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False}
_SCHREIBEND = {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False}


def _drahtform(t: dict) -> dict:
    """Ein Eintrag der verkleinerten Fixture, wie ``transport.discover_server`` ihn liefert."""
    return {"name": t["name"], "description": f"Beschreibung von {t['name']}",
            "input_schema": {"type": "object",
                             "properties": {p: {"type": "string"} for p in t["parameter"]},
                             "required": list(t.get("pflicht") or [])},
            "annotations": t["annotations"]}


def _qa(name: str, annotations: dict | None, *, schluessel: bool = False,
        beschreibung: str = "QA-Paare") -> dict:
    eigenschaften = {"question": {"type": "string"}, "answer": {"type": "string"}}
    if schluessel:
        eigenschaften["confirmToken"] = {"type": "string"}
    eintrag = {"name": name, "description": beschreibung,
               "input_schema": {"type": "object", "properties": eigenschaften,
                                "required": ["question"]}}
    if annotations is not None:
        eintrag["annotations"] = annotations
    return eintrag


KONSTRUIERT = [
    _qa("list_qa_pairs", _LESEND),
    _qa("create_qa_pair", _SCHREIBEND, schluessel=True),
    _qa("create_qa_pair_direct", _SCHREIBEND),
    _qa("delete_qa_pair", {"readOnlyHint": False, "destructiveHint": True}),
    _qa("ohne_annotations", None),
]


def _core(*extra: dict) -> list[dict]:
    return [*(_drahtform(t) for t in _CORE["tools"]), *extra]


@pytest.fixture(autouse=True)
def _frisch(monkeypatch):
    faehigkeiten.vergessen()
    monkeypatch.setattr(uk, "_registry", lambda: [{"id": "wlo-mcp", "name": "WLO MCP"}])
    monkeypatch.setattr(auth, "has_personal_auth", lambda: False)
    yield
    faehigkeiten.vergessen()


def _registry(monkeypatch, **primaer):
    monkeypatch.setattr(uk, "_registry", lambda: [{"id": "wlo-mcp", "name": "WLO MCP",
                                                   **primaer}])


def _namen(werkzeuge) -> list[str]:
    return [w.name for w in werkzeuge]


# ── B1: Fähigkeiten merken Beschreibung, Schema, annotations ───────────────────────────────

def test_faehigkeiten_merken_beschreibung_schema_und_annotations():
    assert faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    angaben = {a["name"]: a for a in faehigkeiten.angaben()}
    qa = angaben["list_qa_pairs"]
    assert qa["description"] == "QA-Paare"
    assert qa["input_schema"]["properties"]["question"] == {"type": "string"}
    assert qa["annotations"]["readOnlyHint"] is True
    # die internen Namen bleiben die Schlüssel der Wachen; die Angaben tragen den Servernamen
    assert angaben["search_all"]["intern"] == "search_wlo_all"
    assert "annotations" not in angaben["ohne_annotations"] or not angaben[
        "ohne_annotations"]["annotations"]


def test_eine_lange_beschreibung_wird_gekuerzt_gemerkt():
    lang = _qa("list_qa_pairs", _LESEND, beschreibung="x" * 5000)
    faehigkeiten.uebernehmen(_core(lang), software="edu-sharing-mcp")
    angaben = {a["name"]: a for a in faehigkeiten.angaben()}
    assert len(angaben["list_qa_pairs"]["description"]) <= 900


def test_discover_server_liefert_die_annotations(monkeypatch):
    class _Ann:
        readOnlyHint = True
        destructiveHint = False
        idempotentHint = None
        openWorldHint = False

    class _Tool:
        name = "list_qa_pairs"
        description = "d"
        inputSchema = {"type": "object"}
        annotations = _Ann()

    class _Liste:
        tools = [_Tool()]

    class _Sitzung:
        async def list_tools(self):
            return _Liste()

    class _Kontext:
        async def __aenter__(self):
            return _Sitzung()

        async def __aexit__(self, *a):
            return False

    monkeypatch.setattr(transport, "_open_session", lambda url, ablage: _Kontext())
    gefunden = asyncio.run(transport.discover_server("https://mcp.example/mcp"))
    assert gefunden["tools"][0]["annotations"] == {"readOnlyHint": True,
                                                   "destructiveHint": False,
                                                   "openWorldHint": False}


# ── Einordnung ─────────────────────────────────────────────────────────────────────────────

def test_lesend_nur_mit_ausdruecklichem_readonly_und_ohne_destructive():
    assert uw.lesend(_LESEND)
    assert not uw.lesend(_SCHREIBEND)
    assert not uw.lesend({})
    assert not uw.lesend(None)
    assert not uw.lesend({"readOnlyHint": True, "destructiveHint": True})
    assert not uw.lesend({"readOnlyHint": "true"})


def test_zerstoerend_folgt_der_mcp_vorgabe():
    # destructiveHint gilt laut MCP ohne Angabe als true — nur ein ausdrückliches false nimmt es
    assert uw.zerstoerend({"readOnlyHint": False, "destructiveHint": True})
    assert uw.zerstoerend({})
    assert uw.zerstoerend(None)
    assert not uw.zerstoerend(_SCHREIBEND)
    assert not uw.zerstoerend(_LESEND)


# ── B2: unbekannte lesende ─────────────────────────────────────────────────────────────────

def test_heute_ist_am_core_kein_werkzeug_unbekannt():
    """``search``/``fetch`` sind Dubletten der Katalogsuche (OpenAI-Connector-Form) — bewusst
    nicht angeboten; alles andere der Fixture kennt der Katalog."""
    faehigkeiten.uebernehmen(_core(), software="edu-sharing-mcp")
    assert uk.alle() == []


def test_ein_unbekanntes_lesendes_wird_unter_dem_servernamen_angeboten():
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    angebot = uk.definitionen(schreiben=False)
    namen = [d["function"]["name"] for d in angebot]
    assert namen == ["wlo-mcp__list_qa_pairs"]
    # kollisionsfrei: eigener Namensraum, kein Katalogname trägt den Trenner
    assert all(ist_fremd(n) for n in namen)
    d = angebot[0]["function"]
    assert "QA-Paare" in d["description"]
    assert d["parameters"]["properties"]["question"] == {"type": "string"}
    assert uk.lesende_namen() == frozenset({"wlo-mcp__list_qa_pairs"})
    # Einbettungsmodus „read-only“ und Probe lesen dieselbe Menge
    assert "wlo-mcp__list_qa_pairs" in fremdwerkzeuge.lesende_namen()


def test_bei_wlo_18_bleibt_alles_wie_es_ist():
    faehigkeiten.uebernehmen(KONSTRUIERT + [{"name": "search_wlo_all"}], software="wlo-mcp")
    assert uk.alle() == []


def test_ohne_werkzeugliste_gibt_es_keine_unbekannten():
    assert uk.alle() == []


def test_ein_lesendes_ist_im_studio_abwaehlbar(monkeypatch):
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_aus=["list_qa_pairs"])
    assert uk.definitionen(schreiben=True) == []
    zeile = next(w for w in uk.alle() if w.name == "list_qa_pairs")
    assert zeile.an is False
    # abgewählt bleibt es lesend (Modus, Probe)
    assert "wlo-mcp__list_qa_pairs" in uk.lesende_namen()


def test_ein_kaputtes_schema_wird_verworfen():
    kaputt = _qa("list_qa_pairs", _LESEND)
    kaputt["input_schema"]["properties"]["question"]["enum"] = ["a​b"]
    faehigkeiten.uebernehmen(_core(kaputt), software="edu-sharing-mcp")
    zeile = next(w for w in uk.alle() if w.name == "list_qa_pairs")
    assert zeile.grund == "schema_ungueltig"
    assert uk.definitionen(schreiben=False) == []


# ── B3: Budget ─────────────────────────────────────────────────────────────────────────────

def test_mehr_als_das_budget_nur_im_studio_sichtbar():
    viele = [_qa(f"list_extra_{i:02d}", _LESEND) for i in range(12)]
    faehigkeiten.uebernehmen(_core(*viele), software="edu-sharing-mcp")
    angebot = uk.definitionen(schreiben=False)
    assert len(angebot) == uw.WERKZEUGE_HOECHSTENS_IM_ANGEBOT == 8
    ueber = [w for w in uk.alle() if w.grund == uw.UEBER_BUDGET]
    assert _namen(ueber) == [f"list_extra_{i:02d}" for i in range(8, 12)]


def test_das_budget_zaehlt_auch_zeichen():
    gross = [_qa(f"list_gross_{i}", _LESEND, beschreibung="y" * 880) for i in range(8)]
    for eintrag in gross:
        eintrag["input_schema"]["properties"].update(
            {f"p{j}": {"type": "string", "description": "z" * 400} for j in range(4)})
    faehigkeiten.uebernehmen(_core(*gross), software="edu-sharing-mcp")
    angebot = uk.definitionen(schreiben=False)
    assert 0 < len(angebot) < 8
    assert sum(len(json.dumps(d, ensure_ascii=False)) for d in angebot) <= (
        uw.ZEICHEN_HOECHSTENS_IM_ANGEBOT)


def test_abwaehlen_macht_platz_im_budget(monkeypatch):
    viele = [_qa(f"list_extra_{i:02d}", _LESEND) for i in range(9)]
    faehigkeiten.uebernehmen(_core(*viele), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_aus=["list_extra_00"])
    namen = [d["function"]["name"] for d in uk.definitionen(schreiben=False)]
    assert "wlo-mcp__list_extra_08" in namen and "wlo-mcp__list_extra_00" not in namen


# ── B4 (Angebot): schreibende ab Werk aus, nur mit Anmeldung ────────────────────────────────

def test_schreibende_sind_ab_werk_aus():
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    schreibende = {w.name: w for w in uk.alle() if not w.lesend}
    assert set(schreibende) == {"create_qa_pair", "create_qa_pair_direct", "delete_qa_pair",
                                "ohne_annotations"}
    assert not any(w.an for w in schreibende.values())
    assert [d["function"]["name"] for d in uk.definitionen(schreiben=True)] == [
        "wlo-mcp__list_qa_pairs"]
    assert schreibende["create_qa_pair"].zweistufig
    assert not schreibende["create_qa_pair_direct"].zweistufig
    assert schreibende["delete_qa_pair"].zerstoerend
    assert schreibende["ohne_annotations"].zerstoerend


def test_eingeschaltet_nur_mit_schreibrecht(monkeypatch):
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_an=["create_qa_pair", "create_qa_pair_direct"])
    assert [d["function"]["name"] for d in uk.definitionen(schreiben=False)] == [
        "wlo-mcp__list_qa_pairs"]
    namen = [d["function"]["name"] for d in uk.definitionen(schreiben=True)]
    assert namen == ["wlo-mcp__list_qa_pairs", "wlo-mcp__create_qa_pair",
                     "wlo-mcp__create_qa_pair_direct"]


def test_der_schluessel_steht_nie_im_angebot(monkeypatch):
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_an=["create_qa_pair"])
    d = next(d for d in uk.definitionen(schreiben=True)
             if d["function"]["name"] == "wlo-mcp__create_qa_pair")["function"]
    assert "confirmToken" not in d["parameters"]["properties"]
    assert "Bestätigung" in d["description"]


def test_eine_falsche_form_von_werkzeuge_an_schaltet_nichts_ein(monkeypatch):
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_an="create_qa_pair")
    assert not any(w.an for w in uk.alle() if not w.lesend)


def test_werkzeuge_an_schaltet_kein_lesendes_und_kein_katalogwerkzeug_frei(monkeypatch):
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_an=["delete_content", "search"])
    assert [d["function"]["name"] for d in uk.definitionen(schreiben=True)] == [
        "wlo-mcp__list_qa_pairs"]


def test_bestaetigbar_sind_alle_nicht_lesenden_des_namensraums():
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    from boerdi.domain.write_confirm import is_confirmable

    assert is_confirmable("wlo-mcp__create_qa_pair")
    assert is_confirmable("wlo-mcp__create_qa_pair_direct")
    assert not is_confirmable("wlo-mcp__list_qa_pairs")
    # auch ein Name, den der Server (nicht mehr) nennt: ein mitgeschickter Schlüssel fällt weg
    assert is_confirmable("wlo-mcp__gibt_es_nicht")
    assert not is_confirmable("anderer__create_qa_pair")


# ── Studio: Werkzeugübersicht ──────────────────────────────────────────────────────────────

def _uebersicht(monkeypatch) -> dict[str, dict]:
    from boerdi.services import agent_tool_overview as ov

    monkeypatch.setattr(ov, "load_policy_config", lambda: {})
    monkeypatch.setattr(ov, "load_rag_config", lambda: {})
    return {t["name"]: t for t in ov.werkzeugliste()["tools"] if t["kind"] == "server_extra"}


def test_die_uebersicht_zeigt_jedes_unbekannte_mit_schalter_und_grund(monkeypatch):
    viele = [_qa(f"list_extra_{i:02d}", _LESEND) for i in range(8)]
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT, *viele), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_an=["create_qa_pair"])
    zeilen = _uebersicht(monkeypatch)
    lesen = zeilen["wlo-mcp__list_qa_pairs"]
    assert lesen["offered"] and lesen["tool"] == "list_qa_pairs" and not lesen["writes"]
    assert lesen["server_id"] == "wlo-mcp"
    codes = {s["code"] for s in lesen["locks"]}
    assert "safety_fixed" in codes and "tool_mode" in codes
    # schreibend und eingeschaltet: im Studio-Blick (ohne Anmeldung) nicht angeboten
    schreiben = zeilen["wlo-mcp__create_qa_pair"]
    assert schreiben["writes"] and schreiben["two_step"] and not schreiben["offered"]
    assert {"code": "needs_access"} in schreiben["locks"]
    # schreibend, ab Werk aus
    aus = zeilen["wlo-mcp__delete_qa_pair"]
    assert aus["destructive"] and {"code": "off_by_default"} in aus["locks"]
    # über dem Budget: sichtbar, mit Grund
    ueber = [z for z in zeilen.values() if {"code": "over_budget", "limit": 8} in z["locks"]]
    assert ueber and not any(z["offered"] for z in ueber)


def test_ein_abgewaehltes_lesendes_bleibt_in_der_uebersicht(monkeypatch):
    faehigkeiten.uebernehmen(_core(*KONSTRUIERT), software="edu-sharing-mcp")
    _registry(monkeypatch, werkzeuge_aus=["list_qa_pairs"])
    zeile = _uebersicht(monkeypatch)["wlo-mcp__list_qa_pairs"]
    assert not zeile["offered"] and zeile["locks"][0] == {"code": "hidden"}
