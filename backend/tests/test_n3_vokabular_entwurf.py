"""Anschluss N2 → Entwurf: Fach und Stufe, die das Modell in einen Entwurf schreibt, gehen durch das
WLO-Vokabular (``mcp/vokabular_labels``). Kein Treffer → leer (wie die Vorbelegung). Ohne Vokabular
(``conftest._kein_netz_fuer_vokabular``) bleibt alles wie bisher."""

from __future__ import annotations

import asyncio
import copy

import pytest

from boerdi.services import strukturentwurf_vokabular
from boerdi.services.mcp import vokabular_labels as vl
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.themenbaum_v2 import vokabular as v2_vokabular
from boerdi.ui_module.aufruf import Umgebung
from boerdi.ui_module.katalog import daten_fehler, katalog
from tests.helfer_baum import gueltig, punkt

_FACH = "http://w3id.org/openeduhub/vocabs/discipline/"
_STUFE = "http://w3id.org/openeduhub/vocabs/educationalContext/"
_VOKABULAR = {
    "discipline": vl.Vokabular(
        schluessel={"geografie": _FACH + "220", "erdkunde": _FACH + "220",
                    "mathematik": _FACH + "380", "mathe": _FACH + "380"},
        labels={_FACH + "220": "Geografie", _FACH + "380": "Mathematik"}),
    "educationalContext": vl.Vokabular(
        schluessel={"sekundarstufe i": _STUFE + "s1", "sek i": _STUFE + "s1",
                    "allgemeinbildende schule": _STUFE + "ab"},
        labels={_STUFE + "s1": "Sekundarstufe I", _STUFE + "ab": "Allgemeinbildende Schule"}),
}


@pytest.fixture
def vokabular(monkeypatch):
    """Überschreibt ``conftest._kein_netz_fuer_vokabular`` gezielt: ein festes Vokabular."""
    async def geladen(vocab: str):
        return _VOKABULAR.get(vocab)

    monkeypatch.setattr(vl, "_vokabular", geladen)


def _kurz() -> dict:
    return {"titel": "Erde", "quelle": "ki", "fach": "Erdkunde", "bildungsstufe": "Sekundarstufe I",
            "knoten": [
                {"id": "k1", "titel": "Vulkane", "fach": "Erdkunde"},
                {"id": "k2", "titel": "Maßstab", "fach": "Mathe",
                 "kinder": [{"id": "k2-1", "titel": "Rechnen", "fach": "Quatschfach 123"}]}]}


def _v2(kurz: dict) -> dict:
    """TV-6: der Entwurf als Baum v2, wie ihn das Verfahren schreibt — was der
    Vokabular-Schnappschuss kennt, als URI (Rahmen bzw. Punkt; Punkte ohne eigenen Wert erben den
    Rahmen), sonst Freitext unter ``boerdi`` (Wurzel) bzw. ``boerdi.knoten.<key>.fach``."""
    rahmen: dict[str, list[str]] = {}
    angaben: dict = {}
    for feld, vfeld in (("fach", "fach"), ("bildungsstufe", "stufe")):
        if wert := kurz.get(feld):
            if uri := v2_vokabular.uri_fuer(vfeld, wert):
                rahmen[vfeld] = [uri]
            else:
                angaben[feld] = wert
    frei: dict[str, str] = {}

    def punkt_aus(k: dict) -> dict:
        uris = dict(rahmen)
        if wert := k.get("fach"):
            if uri := v2_vokabular.uri_fuer("fach", wert):
                uris["fach"] = [uri]
            else:
                frei[k["id"]] = wert
        return baum_bau.punkt(k["id"], k["titel"], uris=uris,
                              kinder=[punkt_aus(c) for c in k.get("kinder") or []])

    baum = baum_bau.neuer_baum(kurz["titel"], [punkt_aus(k) for k in kurz["knoten"]],
                               quelle=kurz["quelle"], rahmen=rahmen, angaben=angaben or None)
    for key, wert in frei.items():
        baum_bau.knoten_extra(baum, key, "fach", wert)
    return gueltig(baum)


def _entwurf(**kopf) -> dict:
    return _v2({**_kurz(), **kopf})


def _angleichen(daten: dict) -> dict:
    """TV-3: ``angleichen`` arbeitet auf dem Baum v2."""
    return gueltig(asyncio.run(strukturentwurf_vokabular.angleichen(daten)).daten)


def _mit_freitext(**angaben) -> dict:
    """Ein Baum v2, dessen Wurzel Freitext unter ``boerdi`` trägt (ein Wert ohne URI im
    Schnappschuss) — nur der geht seit TV-3 an das Vokabular des MCP."""
    baum = _v2({k: v for k, v in _kurz().items() if k not in ("fach", "bildungsstufe")})
    b.boerdi_schreiben(baum).update(angaben)
    return baum


def test_erdkunde_wird_geografie_und_punkte_wie_die_wurzel_entfallen(vokabular):
    daten = _entwurf()
    neu = _angleichen(daten)
    assert b.fach(neu) == "Geografie" and b.bildungsstufe(neu) == "Sekundarstufe I"
    assert punkt(neu, "k1").uris("fach") == b.rahmen(neu)["fach"]     # gleich der Wurzel
    assert punkt(neu, "k2").fach == "Mathematik"
    rechnen = punkt(neu, "k2-1")              # kein Treffer: kein eigenes Fach („wie oben“)
    assert "fach" not in rechnen.extras and rechnen.fach == b.fach(neu)
    assert daten == _entwurf()                           # das Original bleibt


def test_kein_treffer_macht_leer_auch_an_der_wurzel(vokabular):
    neu = _angleichen(_entwurf(fach="Quatschfach 123", bildungsstufe="Hochschule"))
    # TV-3: „Hochschule“ kennt der Schnappschuss (URI im Rahmen) — es bleibt
    assert b.fach(neu) is None and b.bildungsstufe(neu) == "Hochschule"
    # der Punkt „Erdkunde“ unterscheidet sich jetzt von der (leeren) Wurzel und bleibt
    assert punkt(neu, "k1").fach == "Geografie"


def test_eine_stufe_ausserhalb_der_labels_des_entwurfs_entfaellt(vokabular):
    neu = _angleichen(_entwurf(bildungsstufe="Allgemeinbildende Schule"))
    assert b.bildungsstufe(neu) is None
    assert daten_fehler(katalog()["ui_strukturentwurf"], neu) == []             # TV-5: v2


def test_ohne_vokabular_bleibt_alles_wie_bisher():
    # wie ``knoten_aus`` ihn baut: ein Punkt trägt kein Fach, das gleich dem der Wurzel ist
    kurz = _kurz()
    del kurz["knoten"][0]["fach"]
    entwurf = _v2(kurz)

    assert _angleichen(entwurf) == entwurf


def test_der_dienst_gleicht_den_entwurf_an(monkeypatch, vokabular):
    from boerdi.ui_module import dienst
    from tests.helfer_strukturentwurf_v2 import einsetzen

    einsetzen(monkeypatch, copy.deepcopy(_mit_freitext(fach="Erdkunde")))   # TV-4: Verfahren v2

    async def lese(_name):
        return None

    erg = asyncio.run(dienst._strukturentwurf(
        katalog()["ui_strukturentwurf"], {"thema": "Erde"}, Umgebung(teile=lese)))
    daten = gueltig(erg.block.daten)
    assert b.fach(daten) == "Geografie"
    assert punkt(daten, "k2").fach == "Mathematik"
    # N1/N2-Review, Befund 3: das verworfene Fach des Punkts steht als Hinweis im Text an die KI
    assert "„Quatschfach 123“ ist nicht im WLO-Vokabular" in erg.text


# ── Review N3, MINOR 7: Stufen fallen nicht still weg ───────────────────────────────────────────

def test_eine_verworfene_stufe_steht_im_log(vokabular, caplog):
    import logging

    with caplog.at_level(logging.INFO, logger=strukturentwurf_vokabular.__name__):
        _angleichen(_mit_freitext(bildungsstufe="Allgemeinbildende Schule"))
    assert any("Allgemeinbildende Schule" in r.getMessage() for r in caplog.records)


def test_jedes_label_des_echten_vokabulars_kennt_der_entwurf():
    """Schnappschuss von ``educationalContext`` (Staging-MCP, 19.11.): jedes Label muss eine
    Bildungsstufe des Entwurfs sein — sonst verwürfe ``angleichen`` einen echten Treffer."""
    import json
    from pathlib import Path

    from boerdi.ui_module import strukturentwurf as se

    schnappschuss = json.loads((Path(__file__).parent / "schnappschuss_bildungsstufen.json")
                               .read_text(encoding="utf-8"))
    assert set(schnappschuss["labels"].values()) <= set(se.BILDUNGSSTUFEN)
    # TV-5: das Modul trägt die Stufe als URI des Vokabulars (``ccm:educationalcontext``), keine
    # Label-Liste mehr im Manifest


# ── N1/N2-Review, Befund 3: ein verworfenes Fach ist sichtbar ────────────────────────────────────

def test_wirtschaft_wird_leer_mit_hinweis(vokabular):
    erg = asyncio.run(strukturentwurf_vokabular.angleichen(
        _mit_freitext(fach="Wirtschaft", bildungsstufe="Allgemeinbildende Schule")))
    sicht = gueltig(erg.daten)
    assert b.fach(sicht) is None and b.bildungsstufe(sicht) is None
    assert "Fach „Wirtschaft“ ist nicht im WLO-Vokabular – deshalb leer." in erg.hinweise
    assert any(h.startswith("Bildungsstufe „Allgemeinbildende Schule“") for h in erg.hinweise)
    # je Wert ein Hinweis, auch wenn er an mehreren Stellen steht
    assert len(erg.hinweise) == len(set(erg.hinweise))


def test_nur_genau_oder_alias_unscharfes_zaehlt_nicht(vokabular):
    erg = asyncio.run(strukturentwurf_vokabular.angleichen(
        _entwurf(fach="Erdkundeunterricht")))
    assert b.fach(erg.daten) is None and erg.hinweise


def test_ohne_vokabular_keine_hinweise():
    erg = asyncio.run(strukturentwurf_vokabular.angleichen(_entwurf(fach="Wirtschaft")))
    assert b.fach(erg.daten) == "Wirtschaft" and erg.hinweise == []
