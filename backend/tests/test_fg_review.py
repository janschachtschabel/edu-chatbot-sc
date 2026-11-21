"""Review der Pakete F und G (Plan 2026-11-20, §9): die Befunde G1, G2, G4 und G5.

- **G1** — Rückhalt zur Freigabe-Invariante: ob ein Auftrag über den MCP mit Freigabe-Box oder den
  Direktweg geht, hing zur Laufzeit allein an ``repo_schreibt`` am Schritt. Die wirksame Menge der
  schreibenden Flows (``client.schreibende_flows``) prüfte nur das Speichern — und Wege, die viele
  Bereiche auf einmal schreiben (Wiederherstellen, Werksabgleich, Import), laufen daran vorbei.
  Jetzt startet ein schreibender Flow ohne den Vermerk gar nicht.
- **G2** — eine Anlage, die nur über ``B_API_JOBS_FLOWS`` freigibt (Studio-Liste leer), konnte
  keinen Flow kennzeichnen. Die Regel liegt jetzt beim Speichern: gegen die Studio-Liste, ohne sie
  gegen die Freigabe der Umgebung; das Modell prüft nur die Form.
- **G4** — die Abweisung steht am Feld ``schreibende_flows`` und in der Sprache des Studios.
- **G5** — die Meldung ``kestra.ohne_vermerk`` nennt das Feld mit seiner Beschriftung.
"""

from __future__ import annotations

import asyncio
import copy
import logging

import pytest
from fastapi import HTTPException

from boerdi.api.config_guards import _assert_area_document_safe, pruefe_bereiche
from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.domain.config_models.kestra_flows import METADATEN_FLOW, KestraFlowsArea
from boerdi.i18n import bot_text, msg
from boerdi.services.ablauf import treiber
from boerdi.services.auftraege import client
from boerdi.settings import get_settings

BEREICH = "01-base/kestra-flows"
ANDERER = "wlo/sammlung-anlegen"
FELD = ["kestra", "schreibende_flows"]

_SCHRITTE = [
    {"id": "lauf", "typ": "auftrag", "flow": ANDERER, "argumente": {}, "schreibt": "ergebnis",
     "bei_fehler": "schade", "text": {"de": "Ich lege die Sammlung an."}},
    {"id": "fertig", "typ": "ende", "text": {"de": "Angelegt."}},
    {"id": "schade", "typ": "ende", "text": {"de": "Das hat nicht geklappt."}},
]


def _ablauf(**schritt) -> AblaufArea:
    schritte = copy.deepcopy(_SCHRITTE)
    schritte[0].update(schritt)
    return AblaufArea.model_validate({
        "id": "probe", "titel": {"de": "Probe"}, "aktiv": True, "ausloeser": [{"art": "knopf"}],
        "voraussetzungen": ["anmeldung"], "schritte": schritte})


def _umgebung(teile=None):
    gestartet: list = []

    async def lader(name):
        return (teile or {}).get(name)

    async def starte(flow, args):
        gestartet.append((flow, args))
        return f"job-{len(gestartet)}"

    return treiber.Umgebung(teile=lader, auftrag_starten=starte), gestartet


@pytest.fixture
def gekennzeichnet(monkeypatch):
    """Das Studio kennzeichnet ``ANDERER`` als schreibend — änderbar über die Liste."""
    lage = [ANDERER]
    monkeypatch.setattr(client, "load_schreibende_flows", lambda: frozenset(lage))
    return lage


@pytest.fixture
def umgebung_flows(monkeypatch):
    """``B_API_JOBS_FLOWS`` setzen (leer: nicht gesetzt) — das Studio gibt selbst nichts frei."""
    def setzen(wert: str) -> None:
        if wert:
            monkeypatch.setenv("B_API_JOBS_FLOWS", wert)
        else:
            monkeypatch.delenv("B_API_JOBS_FLOWS", raising=False)
        get_settings.cache_clear()

    setzen("")
    yield setzen
    get_settings.cache_clear()


# ── G1: der Start erzwingt den Vermerk ──────────────────────────────────────────────────────

def test_g1_ein_schreibender_flow_ohne_vermerk_startet_nicht(gekennzeichnet, caplog):
    """So käme er an: ein Satz Bereiche (Wiederherstellen, Werksabgleich) bringt den Ablauf ohne
    den Vermerk, während die Freigabe den Flow als schreibend führt."""
    umgebung, gestartet = _umgebung()
    with caplog.at_level(logging.WARNING):
        aus = asyncio.run(treiber.starten(_ablauf(), umgebung))
    assert gestartet == []                                   # weder Direktweg noch MCP
    assert aus.texte == [bot_text("de", "action.ablauf.auftragOhneVermerk"),
                         "Das hat nicht geklappt."]          # Ersatzweg ``bei_fehler``
    assert aus.auftrag is None and aus.lauf["status"] == "fertig"
    assert any("repo_schreibt" in r.getMessage() for r in caplog.records)


def test_g1_ohne_ersatzweg_endet_der_lauf_mit_fehler(gekennzeichnet):
    umgebung, gestartet = _umgebung()
    aus = asyncio.run(treiber.starten(_ablauf(bei_fehler=None, weiter="fertig"), umgebung))
    assert gestartet == [] and aus.fehler == "lauf" and aus.lauf["status"] == "fehler"
    assert aus.texte == [bot_text("de", "action.ablauf.auftragOhneVermerk")]


def test_g1_gilt_auch_fuer_die_liste_im_code(gekennzeichnet):
    gekennzeichnet.clear()                                   # nur ``SCHREIBENDE_FLOWS``
    umgebung, gestartet = _umgebung()
    aus = asyncio.run(treiber.starten(_ablauf(flow=METADATEN_FLOW), umgebung))
    assert gestartet == []
    assert aus.texte[0] == bot_text("de", "action.ablauf.auftragOhneVermerk")


def test_g1_mit_vermerk_und_ohne_kennzeichnung_bleibt_alles_wie_bisher(gekennzeichnet):
    umgebung, gestartet = _umgebung()
    aus = asyncio.run(treiber.starten(_ablauf(repo_schreibt=True), umgebung))
    assert [f for f, _ in gestartet] == [ANDERER] and aus.lauf["status"] == treiber.WARTET_AUFTRAG
    gekennzeichnet.clear()                                   # ein lesender Flow: der Direktweg
    umgebung, gestartet = _umgebung()
    aus = asyncio.run(treiber.starten(_ablauf(), umgebung))
    assert [f for f, _ in gestartet] == [ANDERER] and aus.lauf["status"] == treiber.WARTET_AUFTRAG


def test_g1_der_naechste_teilauftrag_startet_nach_der_kennzeichnung_nicht_mehr(gekennzeichnet):
    """Die Kennzeichnung kommt, während ein Auftrag in Teilen läuft: der nächste Teil startet
    nicht — der Rückhalt gilt an jeder Stelle, die startet."""
    gekennzeichnet.clear()
    ablage = {"inhalte": [{"node_id": f"n{i}"} for i in range(4)]}
    ablauf = _ablauf(
        argumente={"node_ids": {"$teil": "ablage", "liste": "inhalte", "feld": "node_id"}},
        aufteilen={"argument": "node_ids", "hoechstens": 2})
    umgebung, gestartet = _umgebung({"ablage": ablage})
    lauf = asyncio.run(treiber.starten(ablauf, umgebung)).lauf
    assert len(gestartet) == 1 and lauf["auftrag_teile"]["n"] == 2
    gekennzeichnet.append(ANDERER)
    aus = asyncio.run(treiber.weiter_auftrag(ablauf, lauf, {"outputs": {"a": 1}}, umgebung))
    assert len(gestartet) == 1 and aus.auftrag is None
    [(_name, _typ, wert, _kurz)] = aus.neue_teile
    assert wert["gescheitert"] == 1


def test_g1_der_satz_steht_in_beiden_sprachen():
    de, en = (bot_text(s, "action.ablauf.auftragOhneVermerk") for s in ("de", "en"))
    assert de and en and de != en


# ── G2: kennzeichnen ohne Studio-Liste ──────────────────────────────────────────────────────

def test_g2_das_modell_prueft_nur_die_form():
    """Ob ein gekennzeichneter Flow freigegeben ist, hängt an der Umgebung — das weiß das Modell
    nicht. Es prüft die Form; die Regel liegt beim Speichern."""
    kestra = KestraFlowsArea.model_validate(
        {"kestra": {"flows": [], "schreibende_flows": [ANDERER]}}).kestra
    assert kestra.schreibende_flows == [ANDERER]


def test_g2_ohne_studio_liste_gilt_die_freigabe_der_umgebung(umgebung_flows):
    umgebung_flows(f"{ANDERER},wlo/volltext")
    _assert_area_document_safe(BEREICH, {"kestra": {"schreibende_flows": [ANDERER]}}, "de")
    with pytest.raises(HTTPException) as fehler:
        _assert_area_document_safe(
            BEREICH, {"kestra": {"flows": [], "schreibende_flows": [ANDERER, "wlo/fremd"]}}, "de")
    assert fehler.value.status_code == 422
    [eintrag] = fehler.value.detail
    assert "Nicht freigegeben: wlo/fremd." in eintrag["msg"]       # der erlaubte steht nicht dabei


def test_g2_ohne_studio_liste_und_ohne_umgebung_gilt_die_werksvorgabe(umgebung_flows):
    _assert_area_document_safe(BEREICH, {"kestra": {"schreibende_flows": [METADATEN_FLOW]}}, "de")
    with pytest.raises(HTTPException) as fehler:
        _assert_area_document_safe(BEREICH, {"kestra": {"schreibende_flows": [ANDERER]}}, "de")
    assert fehler.value.status_code == 422 and ANDERER in fehler.value.detail[0]["msg"]


def test_g2_mit_studio_liste_gilt_sie(umgebung_flows):
    umgebung_flows(f"{ANDERER},wlo/volltext")
    ok = {"kestra": {"flows": [ANDERER], "schreibende_flows": [ANDERER]}}
    _assert_area_document_safe(BEREICH, ok, "de")
    # in der Umgebung erlaubt, im Studio aber nicht freigegeben: keine Kennzeichnung
    fremd = {"kestra": {"flows": [ANDERER], "schreibende_flows": ["wlo/volltext"]}}
    with pytest.raises(HTTPException) as fehler:
        _assert_area_document_safe(BEREICH, fremd, "de")
    assert fehler.value.status_code == 422 and "wlo/volltext" in fehler.value.detail[0]["msg"]


def test_g2_die_regel_gilt_auch_fuer_einen_satz_bereiche(umgebung_flows):
    """Sie hängt nur am Dokument und an der Umgebung, nicht an den Abläufen — anders als die
    beiden Wächter, die nur das einzelne Speichern prüft."""
    with pytest.raises(HTTPException) as fehler:
        pruefe_bereiche({BEREICH: {"kestra": {"flows": ["wlo/volltext"],
                                              "schreibende_flows": [ANDERER]}}}, "de")
    assert fehler.value.status_code == 422


# ── G4: am Feld, in der Sprache des Studios ─────────────────────────────────────────────────

def test_g4_die_abweisung_steht_am_feld_und_folgt_der_sprache(umgebung_flows):
    dokument = {"kestra": {"flows": ["wlo/volltext"], "schreibende_flows": [ANDERER]}}
    saetze = {}
    for sprache in ("de", "en"):
        with pytest.raises(HTTPException) as fehler:
            _assert_area_document_safe(BEREICH, dokument, sprache)
        [eintrag] = fehler.value.detail
        assert eintrag["loc"] == FELD and eintrag["type"] == "value_error"
        assert eintrag["area"] == BEREICH                   # für die Zeile der Kommandozeile
        saetze[sprache] = eintrag["msg"]
    assert "Freigegebene Flows" in saetze["de"] and "Enabled flows" in saetze["en"]


def test_g4_die_vorschlaege_der_kennzeichnung_sind_die_freigegebenen_flows():
    """Vorgeschlagen wird, was sich kennzeichnen lässt (die wirksame Freigabe, Katalog
    ``ablauf_flows``) — nicht jeder Flow, den die b-api meldet."""
    felder = KestraFlowsArea.model_json_schema()["$defs"]["KestraFlowsSettings"]["properties"]
    assert felder["schreibende_flows"]["items"]["x-catalog"] == "ablauf_flows"
    assert felder["flows"]["items"]["x-catalog"] == "kestra_flows"
    assert "x-catalog-fest" not in felder["schreibende_flows"]["items"]   # tippen geht weiter


# ── G5: ein Wort, und die Beschriftung des Feldes ───────────────────────────────────────────

def test_g5_die_meldung_nennt_das_feld_mit_seiner_beschriftung():
    """Die Beschriftungen stehen im Studio (``fields-ablaeufe.ts``, ``feld.Schritt.repo_schreibt``)
    — „Repository“, nicht „Repositorium“."""
    de = msg("de", "kestra.ohne_vermerk", value="x")
    en = msg("en", "kestra.ohne_vermerk", value="x")
    assert "„Flow schreibt ins Repository“" in de and "Repositorium" not in de
    assert "“Flow writes to the repository”" in en
