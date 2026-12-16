"""Plan 2026-12-16 (Vokabular-Mehrfachauswahl), MS-2: Fach, Bildungsstufe und Zielgruppe tragen
vom Werkzeug ``ui_strukturentwurf`` bis in Anfrage und Entwurf Listen (MS-E1, MS-E3).

- Das Werkzeug nimmt je Feld einen Text ODER eine Liste von Texten (Labels oder URIs).
- Jeder Wert wird einzeln abgebildet; Treffer gehen als URI in ``frame`` (ohne Doppel, höchstens
  20), ohne Treffer fällt er mit Hinweis weg.
- Ein einzelner Text verhält sich wie bisher.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from boerdi.services import strukturentwurf_v2 as v2_entwurf
from boerdi.services import strukturentwurf_vokabular
from boerdi.themenbaum_v2 import anfrage_bau, baum_bau, treiber, vokabular
from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.katalog import daten_fehler, katalog
from tests.helfer_baum import gueltig
from tests.helfer_themenbaum_verfahren import Attrappe, plan
from tests.test_ui_strukturentwurf_tv4 import lauf  # noqa: F401 — Fixture

_PHYSIK = vokabular.uri_fuer("fach", "Physik")
_CHEMIE = vokabular.uri_fuer("fach", "Chemie")
_SEK1 = vokabular.uri_fuer("stufe", "Sekundarstufe I")
_SEK2 = vokabular.uri_fuer("stufe", "Sekundarstufe II")
_LEHRER = vokabular.uri_fuer("rolle", "Lehrer/in")
_LERNER = vokabular.uri_fuer("rolle", "Lerner/in")


def test_vokabular_kennt_die_werte_der_tests():
    assert all((_PHYSIK, _CHEMIE, _SEK1, _SEK2, _LEHRER, _LERNER))


# ── Werkzeug-Schema ─────────────────────────────────────────────────────────────────────────────

def _parameter() -> dict[str, Any]:
    return katalog()["ui_strukturentwurf"]["dienst"]["parameter"]


@pytest.mark.parametrize("feld", ["fach", "bildungsstufe", "zielgruppe"])
def test_schema_nimmt_text_oder_liste(feld):
    pruefer = Draft202012Validator(_parameter())
    assert pruefer.is_valid({"thema": "Optik", feld: "Physik"})
    assert pruefer.is_valid({"thema": "Optik", feld: ["Physik", "Chemie"]})
    assert pruefer.is_valid({"thema": "Optik", feld: []})
    assert not pruefer.is_valid({"thema": "Optik", feld: ["x"] * 21})
    # MS-Fix BE, Befund 5: bis 120 Zeichen (Platz für Vokabular-URIs)
    assert not pruefer.is_valid({"thema": "Optik", feld: ["x" * 121]})
    assert not pruefer.is_valid({"thema": "Optik", feld: "x" * 121})
    assert not pruefer.is_valid({"thema": "Optik", feld: [3]})


@pytest.mark.parametrize("feld", ["fach", "bildungsstufe", "zielgruppe"])
def test_schema_sagt_der_ki_liste(feld):
    eigen = _parameter()["properties"][feld]
    assert "Liste" in eigen["description"]
    # nur Formen, die jeder Anbieter kennt: ``anyOf`` aus Text und Liste von Texten
    assert sorted(z["type"] for z in eigen["anyOf"]) == ["array", "string"]


# ── Normalform ──────────────────────────────────────────────────────────────────────────────────

def test_werte_aus_text_oder_liste():
    assert se.werte("  Physik ") == ["Physik"]
    assert se.werte(["Physik", " physik", "", None, "Chemie"]) == ["Physik", "Chemie"]
    assert se.werte(None) == [] and se.werte("") == [] and se.werte(3) == []
    assert len(se.werte([f"F{n}" for n in range(30)])) == se.RAHMEN_WERTE == 20


def test_abbilden_je_wert():
    assert se.abbilden("fach", ["Physik", "Chemie", "Quatschfach"]) == (
        [_PHYSIK, _CHEMIE], ["Quatschfach"])
    # URIs gelten wie Labels (Ablauf: Optionen tragen URIs), auch https und mit „/“ am Ende
    assert se.abbilden("fach", [_PHYSIK.replace("http://", "https://") + "/", "Physik"]) == (
        [_PHYSIK], [])
    assert se.abbilden("bildungsstufe", ["Sek I", "Sekundarstufe II"]) == ([_SEK1, _SEK2], [])
    assert se.abbilden("zielgruppe", ["Lehrer", "Schülerin", "Hausmeister"]) == (
        [_LEHRER, _LERNER], ["Hausmeister"])


# ── Kopf des Entwurfs ───────────────────────────────────────────────────────────────────────────

def test_kopf_einzeln_wie_bisher():
    kopf = v2_entwurf.kopf("Optik", "Physik", "Sekundarstufe I", "ki")
    assert b.rahmen(kopf) == {"fach": [_PHYSIK], "stufe": [_SEK1], "rolle": []}
    assert "fach" not in b.boerdi(kopf) and "bildungsstufe" not in b.boerdi(kopf)
    frei = v2_entwurf.kopf("Optik", "Quatschfach", None, "ki")
    assert b.boerdi(frei)["fach"] == "Quatschfach"      # ein Wert: ein Text (Form wie bisher)


def test_kopf_mit_listen():
    kopf = v2_entwurf.kopf("Optik", ["Physik", "Chemie", "Quatsch A", "Quatsch B"],
                           ["Sekundarstufe I", "Sekundarstufe II", "Sekundarstufe I"], "ki",
                           zielgruppe=["Lehrer/in", "Lerner/in", "Hausmeister"])
    assert b.rahmen(kopf) == {"fach": [_PHYSIK, _CHEMIE], "stufe": [_SEK1, _SEK2],
                              "rolle": [_LEHRER, _LERNER]}
    assert b.boerdi(kopf)["fach"] == ["Quatsch A", "Quatsch B"]
    assert b.boerdi(kopf)["zielgruppe"] == "Hausmeister"
    assert kopf["metadata"]["vocab_labels"][_CHEMIE] == "Chemie"


# ── Anfrage v2 ──────────────────────────────────────────────────────────────────────────────────

def test_anfrage_frame_mit_listen():
    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(
        thema="Optik", fach=["Physik", "Chemie", "Quatsch"], bildungsstufe="Sekundarstufe I",
        zielgruppe=["Lehrer/in", _LERNER]))
    assert gebaut.anfrage is not None
    assert gebaut.anfrage["frame"] == {"discipline_uri": [_PHYSIK, _CHEMIE],
                                       "educational_context_uri": [_SEK1],
                                       "intended_end_user_role_uri": [_LEHRER, _LERNER]}


def test_anfrage_frame_einzeln_wie_bisher():
    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(thema="Optik", fach="Physik"))
    assert gebaut.anfrage["frame"]["discipline_uri"] == [_PHYSIK]
    assert gebaut.anfrage["frame"]["intended_end_user_role_uri"] == []


# ── Angleichen ──────────────────────────────────────────────────────────────────────────────────

def _baum_mit_frei(**frei: Any) -> dict[str, Any]:
    baum = baum_bau.neuer_baum(
        "Optik", [baum_bau.punkt("k1", "Licht", uris={"fach": [_PHYSIK]}),
                  baum_bau.punkt("k2", "Farben", uris={"fach": [_CHEMIE]})],
        quelle="ki", rahmen={"fach": [_PHYSIK]}, angaben=frei)
    return gueltig(baum)


def test_angleichen_freitext_liste_ohne_vokabular_bleibt_liste():
    """Ohne Vokabular (``conftest``) gilt der Prüfer — Freitext bleibt, ein Satz je verworfenem
    Wert gibt es nicht (wie bisher)."""
    erg = asyncio.run(strukturentwurf_vokabular.angleichen(
        _baum_mit_frei(fach=["Quatsch A", "Quatsch B"])))
    assert b.boerdi(erg.daten)["fach"] == ["Quatsch A", "Quatsch B"]
    assert not daten_fehler(katalog()["ui_strukturentwurf"], erg.daten)


def test_angleichen_zielgruppe_ohne_treffer_mit_hinweis():
    erg = asyncio.run(strukturentwurf_vokabular.angleichen(
        _baum_mit_frei(zielgruppe=["Hausmeister", "Lehrer"])))
    assert "zielgruppe" not in b.boerdi(erg.daten)
    assert b.rahmen(erg.daten)["rolle"] == [_LEHRER]
    assert erg.hinweise == ["Zielgruppe „Hausmeister“ ist nicht im WLO-Vokabular – deshalb leer."]
    # Punkte ohne eigenen Wert folgen dem Rahmen
    assert all(p.uris("rolle") == [_LEHRER] for p in b.punkte(erg.daten))


def test_angleichen_haengt_treffer_an_den_rahmen(monkeypatch):
    from boerdi.services.mcp import vokabular_labels as vl

    async def fach_geprueft(wert):
        return vl.Abbildung(label="Chemie" if wert == "Chemistry" else None,
                            verworfen=None if wert == "Chemistry" else wert)

    monkeypatch.setattr(vl, "fach_geprueft", fach_geprueft)
    erg = asyncio.run(strukturentwurf_vokabular.angleichen(
        _baum_mit_frei(fach=["Chemistry", "Quatsch"])))
    assert b.rahmen(erg.daten)["fach"] == [_PHYSIK, _CHEMIE]
    assert "fach" not in b.boerdi(erg.daten)
    assert erg.hinweise == ["Fach „Quatsch“ ist nicht im WLO-Vokabular – deshalb leer."]
    # k1 trug genau den alten Rahmen → folgt; k2 hat einen eigenen Wert → bleibt
    assert [p.uris("fach") for p in b.punkte(erg.daten)] == [[_PHYSIK, _CHEMIE], [_CHEMIE]]


# ── Zusammenfassung für die KI ──────────────────────────────────────────────────────────────────

def test_kompakt_nennt_alle_werte():
    baum = gueltig(baum_bau.neuer_baum(
        "Optik", [baum_bau.punkt("k1", "Licht")], quelle="ki",
        rahmen={"fach": [_PHYSIK, _CHEMIE], "stufe": [_SEK1, _SEK2], "rolle": [_LEHRER]}))
    assert st.kompakt(baum).splitlines()[0] == (
        "Optik (Physik, Chemie, Sekundarstufe I, Sekundarstufe II, Lehrer/in)")


# ── Dienst ──────────────────────────────────────────────────────────────────────────────────────

def test_dienst_traegt_listen_bis_in_anfrage_und_entwurf(lauf, monkeypatch):  # noqa: F811
    rufe, _ = lauf
    anfragen: list[dict[str, Any]] = []
    echt = treiber.erzeuge_baum

    async def merken(anfrage, **k):
        anfragen.append(anfrage)
        return await echt(anfrage, **k)

    monkeypatch.setattr(treiber, "erzeuge_baum", merken)
    a = Attrappe(plan_structure=plan(("Licht", []), ("Farben", [])))
    erg = rufe({"fach": ["Physik", "Chemie", "Quatschfach"],
                "bildungsstufe": ["Sekundarstufe I", "Sekundarstufe II"],
                "zielgruppe": "Lehrer/in", "tiefe": 1}, attrappe=a)
    assert erg.block is not None, erg.text
    assert anfragen[0]["frame"] == {"discipline_uri": [_PHYSIK, _CHEMIE],
                                    "educational_context_uri": [_SEK1, _SEK2],
                                    "intended_end_user_role_uri": [_LEHRER]}
    daten = gueltig(erg.block.daten)
    assert b.rahmen(daten) == {"fach": [_PHYSIK, _CHEMIE], "stufe": [_SEK1, _SEK2],
                               "rolle": [_LEHRER]}
    assert all(p.uris("fach") == [_PHYSIK, _CHEMIE] for p in b.punkte(daten))
    assert all(p.uris("rolle") == [_LEHRER] for p in b.punkte(daten))
