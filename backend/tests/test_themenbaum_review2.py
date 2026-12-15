"""Plan 2026-11-21, Review-Runde 2: je MAJOR ein Fall (zuerst rot), dazu die MINOR/NIT-Fälle.

Strukturentscheid (Plan, „Review-Runde 2“): die Gliederung gilt nur über den Teil
``strukturdokument``, Material über ``metadaten`` dieser Auswahl, Ordner über ``structure``.
"""

from __future__ import annotations

import asyncio
from typing import Any

from boerdi.domain.config_models.ablauf import AblaufTest
from boerdi.services import strukturentwurf_prompt as prompt
from boerdi.services.ablauf import simulation, typen
from boerdi.services.arbeitsstand_teile import teile_aus_antwort
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.ui_module.aufruf import Umgebung
from boerdi.ui_module.katalog import katalog
from tests import zuordnung_beispiel as bsp
from tests.test_themenbaum_alle_angaben import (
    _A,
    _B,
    _C,
    _ORDNER_MIT_LEHRPLAN,
    _ablauf,
    _antwort,
    _datei,
    _flach,
)
from tests.test_themenbaum_kombiniert import (
    _STRUKTUR,
    _VORLAGE,
    _vorbereiten,
    materialien,
    ordner_titel,
)
from tests.test_themenbaum_quellen_frage import _GEPRUEFT
from tests.test_themenbaum_review1 import _rufe, _teile

_FELD = "simulationuiupload"
_ENTWURF = {k: v for k, v in _GEPRUEFT.items() if k not in ("uebernommen", "bearbeitet")}
#: die Fragen sind schon beantwortet (ein Ausweg nach dem gescheiterten Entwurf)
_GEFRAGT = {"zweck": "Unterricht planen", "stufe": "Sekundarstufe I",
            "umfang": "Mittel (2 Ebenen, etwa 10 oben)"}


def _vorgang(antwort: dict[str, Any], **mehr: Any) -> dict[str, Any]:
    teile = {n: w for n, _t, w, _z in teile_aus_antwort(
        {"modul": "ui_upload", "daten": antwort, "block_id": _FELD})}
    return {**teile, **mehr}


def _ab(schritt: str, teile: dict[str, Any], eingaben: list[dict[str, Any]],
        angemeldet: bool = False) -> simulation.TestErgebnis:
    test = AblaufTest.model_validate({"name": "R2", "angemeldet": angemeldet, "ab": schritt,
                                      "teile": teile, "eingaben": eingaben})
    return asyncio.run(simulation.testen(_ablauf(), test))


def _folge(weg: list[str], teil: list[str]) -> bool:
    """Steht ``teil`` zusammenhängend in ``weg``?"""
    return any(weg[i:i + len(teil)] == teil for i in range(len(weg)))


def _von_vorn(teile: dict[str, Any], eingaben: list[dict[str, Any]]) -> simulation.TestErgebnis:
    test = AblaufTest.model_validate({"name": "R2", "angemeldet": False, "teile": teile,
                                      "eingaben": eingaben})
    return asyncio.run(simulation.testen(_ablauf(), test))


def _ordner_lehrplan() -> dict[str, Any]:
    return _antwort("chat", _ORDNER_MIT_LEHRPLAN, ordner=3, kennungen={0: _A, 1: _B, 2: _C})


# ── MAJOR 1: eine abgewählte Gliederung gilt nirgends mehr ──────────────────────────────────────

def test_m1_nach_ohne_gliederung_und_neu_kein_dokument_entwurf():
    teile = _vorgang(_ordner_lehrplan(), draft=_ENTWURF, **_GEFRAGT,
                     ordnung="Beides zusammen nutzen (empfohlen)")
    ergebnis = _ab("dokument_fehlt", teile, [
        {"bei": "ohne_dokumenttext_ordner", "option": "mit_ordnern"},
        {"bei": "ordner_pruefen", "antwort": _GEPRUEFT},
        {"bei": "ordner_weiter", "option": "neu"}])
    assert "entwurf_dokument" not in ergebnis.weg, ergebnis.weg
    assert _folge(ergebnis.weg, ["angaben_da", "fragen_da", "zum_entwurf",
                                 "inhalte_menge"]), ergebnis.weg


# ── MAJOR 2: kein Rückgriff auf die Gliederungen der ganzen Sitzung ─────────────────────────────

def test_m2_mit_einer_auswahl_keine_sitzungsdokumente(monkeypatch):
    from boerdi.services.dokumente import stand

    gerufen: list[str] = []

    async def sitzung(*_a, **_k):
        gerufen.append("sitzung")
        return []

    async def frei(_s):
        return None

    monkeypatch.setattr(stand, "_sitzungsdokumente", sitzung)
    monkeypatch.setattr(stand, "verbindung_freigeben", frei)
    monkeypatch.setattr("boerdi.ui_module.dienst_upload.dokument_erlaubt", lambda: True)

    async def mit_auswahl(name):
        return {"struktur": {"block_id": "neu01"}}.get(name)

    assert asyncio.run(stand.laden(object(), "s1", mit_auswahl)) is None and gerufen == []

    async def ohne_auswahl(_name):
        return None

    asyncio.run(stand.laden(object(), "s1", ohne_auswahl))
    assert gerufen == ["sitzung"]            # der Rückgriff bleibt für Vorgänge ohne Auswahl


# ── MAJOR 3: „Ja, verwenden“ mit Ordnern und Gliederung fragt ───────────────────────────────────

def test_m3_verwenden_mit_ordnern_und_gliederung_fragt_nach_der_quelle():
    teile = _vorgang(_ordner_lehrplan())
    teile[sd.TEIL] = sd.wert([sd.chatbot(_A, "Rahmenlehrplan.pdf")])
    ergebnis = _von_vorn(teile, [{"bei": "einstieg_mit", "option": "verwenden"},
                                 {"bei": "ordner_pruefen", "antwort": _GEPRUEFT}])
    assert ergebnis.weg[-5:] == ["daten", "aus_ordnern", "ordner_pruefen", "ordner_frage",
                                 "ordnung_frage"], ergebnis.weg


# ── MAJOR 4: ohne Ordner bleibt das Material, wenn die Gliederung scheitert ─────────────────────

def _gliederung_und_material() -> dict[str, Any]:
    return _antwort("chat", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur"),
                                   _datei(1, "Linsen.pdf", "inhalt")), kennungen={0: _A, 1: _B})


def test_m4_ohne_gliederung_mit_meinen_materialien():
    teile = _vorgang(_gliederung_und_material(), **_GEFRAGT)
    ergebnis = _ab("dokument_fehlt", teile, [
        {"bei": "ohne_dokumenttext_material", "option": "mit_materialien"}])
    assert _folge(ergebnis.weg, ["dokument_fehlt", "ohne_dokumenttext_material", "zum_entwurf",
                                 "inhalte_menge"]), ergebnis.weg


def test_m4_der_chat_ausweg_holt_das_material_wieder():
    je = {s.id: s for s in _ablauf().schritte}
    wahl = {o.id: o for o in je["ohne_dokumenttext_material"].optionen}
    assert set(typen.mit_aliassen(wahl["mit_materialien"].verwirft or [])).isdisjoint(
        {"metadaten", "structure", "struktur"})
    feld = je[wahl["chat"].ziel]
    assert feld.modul == "ui_upload" and feld.daten["orte"] == ["chat"]
    assert "Material" in feld.text["de"]


def test_m4_auch_mit_namen_und_beides():
    """„Nur Namen“ mit Gliederung + Material und eine einzelne ``beides``-Datei nur mit Namen:
    das Material liegt aus den Dateinamen vor — der Ausweg behält es."""
    for antwort in (_antwort("namen", _flach(_datei(0, "LP.pdf", "struktur"),
                                             _datei(1, "Linsen.pdf", "inhalt"))),
                    _antwort("namen", _flach(_datei(0, "Skript.pdf", "beides")))):
        test = AblaufTest.model_validate({
            "name": "M4", "angemeldet": False,
            "eingaben": [{"bei": "einstieg", "option": "neu"},
                         {"bei": "grundlage", "option": "dateien"},
                         {"bei": "dateien_laden", "antwort": antwort},
                         {"bei": "thema_frage", "option": "ableiten"}, {"bei": "wofuer",
                                                                        "option": "unterricht"},
                         {"bei": "stufe", "option": "sek1"},
                         {"bei": "umfang", "option": "mittel"},
                         {"bei": "hinweise", "option": "keine"},
                         {"bei": "entwurf_dokument"},
                         {"bei": "ohne_dokumenttext_material", "option": "mit_materialien"}]})
        weg = asyncio.run(simulation.testen(_ablauf(), test)).weg
        assert _folge(weg, ["ohne_dokumenttext_material", "zum_entwurf", "inhalte_menge"]), weg


# ── MINOR 5: die Fragen nur einmal ──────────────────────────────────────────────────────────────

def test_5_nach_mit_meinen_ordnern_keine_zweiten_fragen():
    teile = _vorgang(_ordner_lehrplan(), draft=_ENTWURF, **_GEFRAGT,
                     ordnung="Beides zusammen nutzen (empfohlen)")
    ergebnis = _ab("dokument_fehlt", teile, [
        {"bei": "ohne_dokumenttext_ordner", "option": "mit_ordnern"},
        {"bei": "ordner_pruefen", "antwort": _GEPRUEFT},
        {"bei": "ordner_weiter", "option": "verbessern"}])
    assert "wofuer" not in ergebnis.weg and ergebnis.weg[-2:] == ["zum_entwurf",
                                                                  "entwurf_ordner"], ergebnis.weg


def test_5_neuer_einstieg_und_andere_grundlage_verwerfen_die_antworten():
    for s in _ablauf().schritte:
        for o in s.optionen or []:
            if o.ziel == "grundlage" and o.verwirft:
                assert "umfang" in o.verwirft, (s.id, o.id)


# ── MINOR 6, 7, 9, 12; NIT 16, 18: im Dienst ────────────────────────────────────────────────────

def test_6_abgewiesene_materialien_lassen_den_entwurf_stehen(monkeypatch):
    from boerdi.ui_module import dienst as modul

    dienst, gesehen = _vorbereiten(monkeypatch)

    async def material_abweisen(text, *_a, **_k):
        return "abgewiesen" if "Schichtvulkans" in text else None

    monkeypatch.setattr(modul, "_ebene_eins_pruefen", material_abweisen)
    erg = _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"}, _teile())
    assert erg.block is not None
    assert materialien(gesehen["anfrage"]) == {} and ordner_titel(gesehen["anfrage"])
    assert "Materialien" in erg.text


def test_7_ein_dokument_schritt_vertieft_nie_den_ordner_entwurf(monkeypatch):
    """Mit festem ``aus_dokument`` und ``vorlage: true`` auf den Ordner-Entwurf fiele die
    Gliederung still weg — abgewiesen. Den eigenen Entwurf (``quelle: dokument``) vertiefen bleibt
    (Review A, MAJOR 1; ``test_ablauf_feste_argumente``)."""
    from boerdi.ui_module import dienst

    dienst_attrappe, gesehen = _vorbereiten(monkeypatch)
    feste = {"ui_strukturentwurf": {"aus_dokument": True, "ordnung": "beides"}}
    ordner = {**_VORLAGE, "quelle": "ordner"}
    erg = asyncio.run(dienst.aufruf(katalog()["ui_strukturentwurf"],
                                    {"thema": "Physik", "vorlage": True},
                                    Umgebung(feste_argumente=feste, vorlage=ordner)))
    assert erg.block is None and erg.outcome.error == "argumente" and "anfrage" not in gesehen
    erg = asyncio.run(dienst.aufruf(katalog()["ui_strukturentwurf"],
                                    {"thema": "Physik", "vorlage": True, "vertiefen": ["Optik"]},
                                    Umgebung(feste_argumente=feste,
                                             vorlage={**_VORLAGE, "quelle": "dokument"})))
    assert "anfrage" in gesehen


def test_9_die_vertiefung_bekommt_wenige_materialien_vorn():
    lang = "\n".join(f"- Material {i} — " + "x" * 150 for i in range(60))
    nachrichten = prompt.unterthemen(entwurf="E", thema="T", fach=None, bildungsstufe=None,
                                     hinweise="", pfad=["A"], knoten={"titel": "K"},
                                     geschwister=[], anzahl=3, letzte_ebene=True,
                                     materialien=lang)
    nutzer = nachrichten[-1]["content"]
    assert nutzer.index("materialien") < nutzer.index("pfad")      # stabile Daten vorn
    assert len(nutzer) < len(lang)


def test_12_aus_inhalten_nimmt_den_gepruefen_ordner_entwurf(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    draft = {"titel": "Erdkunde", "quelle": "ordner", "quelle_block": "blockbsp01",
             "knoten": [{"id": "k1", "titel": "Naturgefahren",
                         "inhalte": [{"i": 0, "name": "schichtvulkan.pdf"}]}]}
    _rufe(dienst, {"aus_inhalten": True}, {"struktur": _STRUKTUR, "metadaten": bsp.teil(),
                                           "draft": draft})
    # TV-4: der Ordner-Entwurf gibt die Pfade an den Materialien (``Item.path``)
    assert materialien(gesehen["anfrage"])["Aufbau eines Schichtvulkans"]["path"] == \
        "Naturgefahren"
    geprueft = "\n".join(gesehen["geprueft"])
    assert "Naturgefahren" in geprueft and "Vulkane und Beben" not in geprueft


def test_16_ordner_mit_gliederung_nur_mit_namen_sagt_es(monkeypatch):
    dienst, _gesehen = _vorbereiten(monkeypatch)
    teile = _teile()
    del teile[sd.TEIL]                     # die Gliederung kam nur mit Namen
    erg = _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, teile, vorlage=_VORLAGE)
    assert erg.block is not None and "nur mit" in erg.text and "Namen" in erg.text


def test_18_die_regeln_legen_kleine_abschnitte_nicht_zusammen():
    text = prompt.oben_aus_dokument(thema="E", fach=None, bildungsstufe=None, anzahl_oben=10,
                                    hinweise="", gliederung="- A", anfang="x")[0]["content"]
    assert "Fasse sehr kleine Abschnitte zusammen" not in text


# ── MINOR 8, 10, 11: im Seed ────────────────────────────────────────────────────────────────────

def test_8_verbessern_holt_erst_die_angaben():
    je = {s.id: s for s in _ablauf().schritte}
    assert next(o for o in je["ordner_weiter"].optionen if o.id == "verbessern").ziel == \
        "angaben_da"


def test_10_e6_benennt_den_unterschied():
    text = next(s for s in _ablauf().schritte if s.id == "ordnung_frage").text["de"]
    assert "eigene Punkte" in text and "nur die Punkte der Gliederung" in text


def test_11_nochmal_auswaehlen_verwirft_auch_die_antworten():
    o = next(o for s in _ablauf().schritte if s.id == "ohne_daten" for o in s.optionen
             if o.id == "nochmal")
    assert {"ohne_gliederung", "ordnerweg", "ordnung", "soll_ist", "umfang"} <= set(o.verwirft)


# ── Beobachtung: Gliederung und Material aus zwei Uploads gehen beide ein ───────────────────────

def test_beobachtung_verwenden_nimmt_gliederung_und_material():
    """Im freien Chat Lehrplan A gelesen, dann ein zweites Feld nur mit Material: „Ja, verwenden“
    bietet A an — der Entwurf kommt aus A, das Material wird einsortiert (E3), statt A still
    zu übergehen."""
    teile = _vorgang(_antwort("chat", _flach(_datei(0, "Linsen.pdf", "inhalt")),
                              kennungen={0: _B}))
    teile[sd.TEIL] = sd.wert([sd.chatbot(_A, "Lehrplan A.pdf")])
    ergebnis = _von_vorn(teile, [{"bei": "einstieg_mit", "option": "verwenden"},
                                 {"bei": "thema_frage", "option": "ableiten"},
                                 {"bei": "wofuer", "option": "unterricht"},
                                 {"bei": "stufe", "option": "sek1"},
                                 {"bei": "umfang", "option": "mittel"},
                                 {"bei": "hinweise", "option": "keine"}])
    assert ergebnis.weg[-2:] == ["zum_entwurf", "entwurf_dokument"], ergebnis.weg
