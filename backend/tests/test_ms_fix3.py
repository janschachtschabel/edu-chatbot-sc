"""Drittes Review der Mehrfachauswahl (Plan 2026-12-16, MS-Fix3): Befunde 1 und 3."""

from __future__ import annotations

import asyncio

import pytest

from boerdi.services.ablauf import treiber, wahl_zug
from tests.test_ablauf_zug import (
    _S,
    _katalog,
    _start,
    umgebung,  # noqa: F401 — Fixture
)
from tests.test_ms_review_fix import (
    _SID,
    _lauf_von,
    _mehr_ablauf,
    mehr_lauf,  # noqa: F401 — Fixture
)

# ── Befund 1: ein toter Lauf im Auswahlfeld wird aufgeräumt ───────────────────


def _aus(roh: dict) -> dict:
    return {**roh, "aktiv": False}


def _anders(roh: dict) -> dict:
    roh["schritte"][0] = {**roh["schritte"][0], "text": {"de": "Welche Stufen genau?"}}
    return roh


@pytest.mark.parametrize("aendern", [_aus, _anders])
def test_befund1_toter_lauf_am_feld_wird_abgebrochen(mehr_lauf, aendern):  # noqa: F811
    assert _lauf_von(mehr_lauf)["status"] == treiber.WARTET
    mehr_lauf.katalog["wert"] = {"ablaeufe": [aendern(_mehr_ablauf())]}
    asyncio.run(wahl_zug.aufraeumen(_S(), _SID, mehr_lauf.state))
    assert _lauf_von(mehr_lauf)["status"] == "abgebrochen"


def test_befund1_lebender_lauf_am_feld_bleibt(mehr_lauf):  # noqa: F811
    asyncio.run(wahl_zug.aufraeumen(_S(), _SID, mehr_lauf.state))
    assert _lauf_von(mehr_lauf)["status"] == treiber.WARTET


def test_befund1_wartender_upload_lauf_bleibt_unangetastet(umgebung):  # noqa: F811
    state: dict = {"entities": {}}
    _start(state)
    [v] = umgebung.speicher.v.values()
    assert v.akte["lauf"]["status"] == treiber.WARTET
    umgebung.katalog["wert"] = _katalog(aktiv=False)
    asyncio.run(wahl_zug.aufraeumen(_S(), _SID, state))
    [v] = umgebung.speicher.v.values()
    assert v.akte["lauf"]["status"] == treiber.WARTET


# ── Befund 3: nur gekürzte URIs melden eine Kürzung ───────────────────────────

def _viel_freitext() -> list[str]:
    from boerdi.themenbaum_v2 import vokabular as vok

    fach = vok.optionen("fach")[0]["label"]
    return [fach, *(f"Eigenes Fach {i}" for i in range(25))]


def test_befund3_viel_freitext_ist_keine_kuerzung_der_uris():
    from boerdi.ui_module import strukturentwurf as se

    uris, frei, gekuerzt = se.abbildung("fach", _viel_freitext())
    assert len(uris) == 1 and len(frei) == se.RAHMEN_WERTE
    assert gekuerzt is False


def test_befund3_anfrage_meldet_bei_freitext_keine_kuerzung():
    from boerdi.themenbaum_v2 import anfrage_bau

    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(thema="Optik", fach=_viel_freitext()))
    assert len(gebaut.anfrage["frame"]["discipline_uri"]) == 1
    assert not any("Fach" in h and "20" in h for h in gebaut.hinweise), gebaut.hinweise
