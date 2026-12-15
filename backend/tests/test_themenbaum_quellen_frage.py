"""Plan 2026-11-21, Erweiterung (Nutzer-Freigabe 21.11. abends): E6, E7, E9, E10 im Ablauf.

- E6: Ordnerstruktur UND Gliederung derselben Auswahl → nach dem Ordner-Prüfpunkt die Frage
  ``ordnung_frage`` (beides, Ordner, Dokument); nur dann.
- E7: Ordner mit Material ohne Gliederung → ``ordner_weiter`` (übernehmen, verbessern, neu).
- E9: ``beides`` zählt als Material, auch nur mit Namen gesendet.
- E10: die Entwurfsregeln behalten dünne Punkte als Lücke.

Die Fälle laufen durch die Simulation wie die Selbsttests des Seeds (dort höchstens 20).
"""

from __future__ import annotations

import asyncio
from typing import Any

from boerdi.domain.config_models.ablauf import AblaufTest
from boerdi.services.ablauf import simulation
from boerdi.services.ablauf.pruefung import MAX_SCHRITTE, pruefe, warnungen
from tests.helfer_baum import kurzform
from tests.test_themenbaum_alle_angaben import (
    _A,
    _B,
    _C,
    _FELD,
    _FRAGEN,
    _ORDNER_MIT_LEHRPLAN,
    _ablauf,
    _antwort,
    _datei,
    _flach,
)

#: Ein Ordner mit zwei Unterordnern, nur Material.
_ORDNER = {"name": "Physik", "dateien": 0, "alle_dateien": 2, "dateiliste": [], "kinder": [
    {"name": "Optik", "dateien": 1, "alle_dateien": 1, "kinder": [],
     "dateiliste": [_datei(0, "Linsen.pdf", "inhalt")]},
    {"name": "Mechanik", "dateien": 1, "alle_dateien": 1, "kinder": [],
     "dateiliste": [_datei(1, "Hebel.pdf", "inhalt")]}]}
_GEPRUEFT = kurzform({"titel": "Physik", "quelle": "ordner", "uebernommen": True,
                     "bearbeitet": False, "knoten": [{"id": "k1", "titel": "Optik"},
                                                     {"id": "k2", "titel": "Mechanik"}]})
_ENTWURF = {"draft": kurzform({"titel": "Physik", "quelle": "dokument",
                              "knoten": [{"titel": "Optik"}]})}


def _lauf(antwort: dict[str, Any], weiter: list[dict[str, Any]], **fall: Any
          ) -> simulation.TestErgebnis:
    test = AblaufTest.model_validate({
        "name": "Quellen", "angemeldet": False, **fall,
        "eingaben": [{"bei": "einstieg", "option": "neu"},
                     {"bei": "grundlage", "option": "ordner"},
                     {"bei": "ordner_laden", "antwort": antwort},
                     {"bei": "ordner_pruefen", "antwort": _GEPRUEFT}, *weiter]})
    return asyncio.run(simulation.testen(_ablauf(), test))


def _mit_lehrplan_im_chat() -> dict[str, Any]:
    return _antwort("chat", _ORDNER_MIT_LEHRPLAN, ordner=3, kennungen={0: _A, 1: _B, 2: _C})


# ── Gestalt ─────────────────────────────────────────────────────────────────────────────────────

def test_gestalt_der_erweiterung():
    ablauf = _ablauf()
    je = {s.id: s for s in ablauf.schritte}
    assert len(ablauf.schritte) <= MAX_SCHRITTE
    assert pruefe(ablauf) == [] and warnungen(ablauf) == []
    assert [o.id for o in je["ordnung_frage"].optionen] == ["beides", "ordner", "dokument"]
    assert [o.id for o in je["ordner_weiter"].optionen] == ["uebernehmen", "verbessern", "neu"]
    assert "(empfohlen)" in je["ordnung_frage"].optionen[0].label["de"]
    assert "(empfohlen)" in je["ordner_weiter"].optionen[0].label["de"]
    assert je["ordner_pruefen"].weiter == "ordner_frage"
    feste = {sid: je[sid].agent.feste_argumente for sid in ("entwurf_beides", "entwurf_ordner")}
    assert feste["entwurf_beides"] == {"ui_strukturentwurf": {"aus_dokument": True,
                                                              "ordnung": "beides"}}
    # Review-Runde 3 (vorbestehend): ``vorlage: true`` fest
    assert feste["entwurf_ordner"] == {"ui_strukturentwurf": {"vorlage": True,
                                                              "ordnung": "ordner"}}


def test_e10_alle_entwurfsschritte_behalten_luecken():
    for s in _ablauf().schritte:
        if s.typ == "agent":
            assert "Lücke" in s.agent.vorgaben["de"], s.id
            assert "gap" in s.agent.vorgaben["en"], s.id


# ── E6: Ordner + Gliederung ─────────────────────────────────────────────────────────────────────

def test_e6_ordner_und_gliederung_im_chat_fragen_nach_der_quelle():
    ergebnis = _lauf(_mit_lehrplan_im_chat(), [])
    assert ergebnis.weg[4:] == ["ordner_laden", "nach_upload", "aus_ordnern", "ordner_pruefen",
                                "ordner_frage", "ordnung_frage"], ergebnis.weg


def _nach_e6(option: str, ki: str) -> simulation.TestErgebnis:
    ergebnis = _lauf(_mit_lehrplan_im_chat(), [{"bei": "ordnung_frage", "option": option},
                                               *_FRAGEN, {"bei": ki, "teile": _ENTWURF}])
    assert ergebnis.ok, ergebnis.abweichungen
    assert ergebnis.weg[8:] == ["ordner_frage", "ordnung_frage", "fragen_da", "thema_frage",
                                "wofuer",
                                "stufe", "umfang",
                                "hinweise", "zum_entwurf", ki, "gliederung_wlo",
                                "ende"], ergebnis.weg
    return ergebnis


def test_e6_beides_fuehrt_zum_kombinierten_entwurf():
    _nach_e6("beides", "entwurf_beides")


def test_e6_ordner_fuehrt_zur_vorlage_der_ordner():
    _nach_e6("ordner", "entwurf_ordner")


def test_e6_dokument_fuehrt_zum_dokument_entwurf():
    _nach_e6("dokument", "entwurf_dokument")


def test_e6_auch_in_wlo_abgelegt():
    ablage = {"format": "wlo.ablage@1", "block_id": _FELD, "abgelegt_block": _FELD,
              "erschliessen": False, "inhalte": [
                  {"index": 0, "i": 0, "titel": "Rahmenlehrplan.pdf", "stand": "stored",
                   "neu": True, "node_id": _A, "rolle": "inhalt"}]}
    gelesen = {"format": "wlo.metadaten@1", "block_id": _FELD, "titel": "Metadaten",
               "fehlend": [], "inhalte": [{"node_id": _A, "i": 0, "rolle": "struktur",
                                           "titel": "Rahmenlehrplan"}]}
    test = AblaufTest.model_validate({
        "name": "E6 WLO", "teile": {"ablage": ablage}, "werkzeuge": {"lesen": gelesen},
        "eingaben": [{"bei": "einstieg", "option": "neu"},
                     {"bei": "grundlage", "option": "ordner"},
                     {"bei": "ordner_laden", "antwort": _antwort("wlo", _ORDNER_MIT_LEHRPLAN,
                                                                 ordner=3)},
                     {"bei": "ordner_pruefen", "antwort": _GEPRUEFT}]})
    ergebnis = asyncio.run(simulation.testen(_ablauf(), test))
    assert ergebnis.weg[4:] == ["ordner_laden", "nach_upload", "erschliessen_weg", "lesen",
                                "nach_lesen", "aus_ordnern", "ordner_pruefen", "ordner_frage",
                                "ordnung_frage"], ergebnis.weg


# ── E7: Ordner ohne Gliederung ──────────────────────────────────────────────────────────────────

def _ordner_im_chat() -> dict[str, Any]:
    return _antwort("chat", _ORDNER, ordner=3, kennungen={0: _B, 1: _C})


def test_e7_uebernehmen_ist_fertig():
    ergebnis = _lauf(_ordner_im_chat(), [{"bei": "ordner_weiter", "option": "uebernehmen"}])
    assert ergebnis.ok, ergebnis.abweichungen
    assert ergebnis.weg[7:] == ["ordner_pruefen", "ordner_frage", "ordner_weiter",
                                "gliederung_wlo", "ende"], ergebnis.weg


def test_e7_verbessern_vertieft_die_vorlage():
    ergebnis = _lauf(_ordner_im_chat(), [{"bei": "ordner_weiter", "option": "verbessern"},
                                         *_FRAGEN, {"bei": "entwurf_ordner", "teile": _ENTWURF}])
    assert ergebnis.ok, ergebnis.abweichungen
    assert ergebnis.weg[9:] == ["ordner_weiter", "angaben_da", "fragen_da", "thema_frage",
                                "wofuer", "stufe",
                                "umfang", "hinweise",
                                "zum_entwurf", "entwurf_ordner", "gliederung_wlo",
                                "ende"], ergebnis.weg


def test_e7_neu_ordnet_aus_den_materialien():
    ergebnis = _lauf(_ordner_im_chat(), [{"bei": "ordner_weiter", "option": "neu"}, *_FRAGEN,
                                         {"bei": "soll_wenig", "option": "ist"}])
    assert ergebnis.weg[9:] == ["ordner_weiter", "angaben_da", "fragen_da", "thema_frage",
                                "wofuer", "stufe",
                                "umfang",
                                "hinweise", "zum_entwurf", "inhalte_menge", "soll_wenig",
                                "entwurf_inhalte"], ergebnis.weg


def test_e7_neu_nur_mit_namen_nimmt_die_dateinamen():
    ergebnis = _lauf(_antwort("namen", _ORDNER, ordner=3),
                     [{"bei": "ordner_weiter", "option": "neu"}])
    assert ergebnis.weg[9:] == ["ordner_weiter", "angaben_da", "aus_dateien",
                                "fragen_da", "thema_frage"], ergebnis.weg


def test_nur_gliederung_oder_nur_material_ohne_zusatzfrage():
    for antwort in (_antwort("chat", _flach(_datei(0, "LP.pdf", "struktur")), kennungen={0: _A}),
                    _antwort("chat", _flach(_datei(0, "Linsen.pdf", "inhalt")),
                             kennungen={0: _B})):
        test = AblaufTest.model_validate({
            "name": "ohne Frage", "angemeldet": False,
            "eingaben": [{"bei": "einstieg", "option": "neu"},
                         {"bei": "grundlage", "option": "dateien"},
                         {"bei": "dateien_laden", "antwort": antwort}]})
        weg = asyncio.run(simulation.testen(_ablauf(), test)).weg
        assert weg[-3:] == ["nach_upload", "fragen_da", "thema_frage"], weg


# ── E9: „Gliederung und Material“ zählt als Material ────────────────────────────────────────────

def test_e9_beides_nur_mit_namen_wird_material():
    antwort = _antwort("namen", _flach(_datei(0, "Skript.pdf", "beides")))
    assert antwort["zahlen"]["inhalte"] == 0          # wie das Widget zählt
    test = AblaufTest.model_validate({
        "name": "E9", "angemeldet": False,
        "eingaben": [{"bei": "einstieg", "option": "neu"},
                     {"bei": "grundlage", "option": "dateien"},
                     {"bei": "dateien_laden", "antwort": antwort}]})
    weg = asyncio.run(simulation.testen(_ablauf(), test)).weg
    assert weg[-4:] == ["nach_upload", "aus_dateien", "fragen_da", "thema_frage"], weg


def test_e9_der_teil_struktur_zaehlt_material_mit_beides():
    from boerdi.services.arbeitsstand_teile import teile_aus_antwort

    daten = _antwort("namen", _flach(_datei(0, "Skript.pdf", "beides"),
                                     _datei(1, "Linsen.pdf", "inhalt"),
                                     _datei(2, "LP.pdf", "struktur")))
    [struktur] = [w for n, _t, w, _z in teile_aus_antwort(
        {"modul": "ui_upload", "daten": daten, "block_id": _FELD}) if n == "struktur"]
    assert struktur["material"] == 2
