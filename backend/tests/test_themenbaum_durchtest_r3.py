"""Plan 2026-11-21, Durchtest mit echten Zügen (22.11.): B-1 bis B-6 — zuerst rot."""

from __future__ import annotations

import asyncio
import logging

from boerdi.domain.config_models.ablauf import AblaufTest
from boerdi.services.ablauf import simulation
from boerdi.services.ablauf import vorbelegung as vb
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.services.strukturentwurf_platzhalter import platzhalter_thema
from boerdi.ui_module.aufruf import Umgebung
from boerdi.ui_module.katalog import katalog
from tests import zuordnung_beispiel as bsp
from tests.test_themenbaum_alle_angaben import _A, _B, _C, _ORDNER_MIT_LEHRPLAN, _ablauf, _antwort
from tests.test_themenbaum_kombiniert import _STRUKTUR, _vorbereiten
from tests.test_themenbaum_quellen_frage import _GEPRUEFT
from tests.test_themenbaum_review1 import _rufe
from tests.test_themenbaum_review2 import _folge
from tests.test_themenbaum_volltext import _mit_texten

_SERVER = {"thema": "Erdkunde", "_zweck": "Unterricht planen"}


# ── B-1: das vorbelegte Thema gegen Zweck und Platzhalter ───────────────────────────────────────

def test_b1_zweck_platzhalter_oder_nichts_weichen_dem_server():
    for von_ki in ({"thema": "Unterricht planen"}, {"thema": "unterricht planen."},
                   {"thema": "Stoff-Soll aus den bereitgestellten Materialien"}, {}):
        assert vb.vorbelegt(von_ki, _SERVER)["thema"] == "Erdkunde", von_ki
    assert vb.vorbelegt({"thema": "Vulkane und Erdbeben"}, _SERVER)["thema"] == \
        "Vulkane und Erdbeben"
    assert "_zweck" not in vb.vorbelegt({}, _SERVER)


def test_b1_platzhalter_erkennt_den_stoff_soll():
    assert platzhalter_thema("Stoff-Soll aus den bereitgestellten Materialien")
    assert platzhalter_thema("Gliederung aus dem Dokument")
    assert not platzhalter_thema("Optik")


def test_b1_der_dateiname_wird_sprechend():
    async def teile(name):
        return {sd.TEIL: sd.wert([sd.chatbot(_A, "Aenderungsschneider-2005-03-18.pdf")])}.get(name)

    assert asyncio.run(vb._thema_aus_daten(teile)) == "Aenderungsschneider"


def test_b1_im_dienst_gilt_der_server_wenn_die_ki_den_zweck_schickt(monkeypatch):
    from boerdi.ui_module import dienst

    _attrappe, gesehen = _vorbereiten(monkeypatch)
    asyncio.run(dienst.aufruf(katalog()["ui_strukturentwurf"], {"thema": "Material finden"},
                              Umgebung(vorbelegung={"thema": "Erdkunde",
                                                    "_zweck": "Material finden"})))
    assert gesehen["anfrage"]["topic"] == "Erdkunde"          # TV-4: als Thema der Anfrage v2


def test_b1_die_vorbelegung_traegt_den_zweck():
    ablauf = _ablauf()
    schritt = next(s for s in ablauf.schritte if s.id == "entwurf_dokument")

    async def teile(name):
        return {"zweck": "Unterricht planen",
                sd.TEIL: sd.wert([sd.chatbot(_A, "LP.pdf")])}.get(name)

    belegt = asyncio.run(vb.vorbelegung(schritt, teile, ["zweck"], "de", ablauf=ablauf))
    assert belegt["_zweck"] == "Unterricht planen"


# ── B-2: ein KI-Schritt ohne NEUEN Entwurf nimmt ``bei_fehler`` ─────────────────────────────────

def test_b2_scheitert_beides_bei_ordnern_kommen_die_auswege_mit_ordnern():
    antwort = _antwort("chat", _ORDNER_MIT_LEHRPLAN, ordner=3, kennungen={0: _A, 1: _B, 2: _C})
    test = AblaufTest.model_validate({
        "name": "B-2", "angemeldet": False,
        "eingaben": [{"bei": "einstieg", "option": "neu"},
                     {"bei": "grundlage", "option": "ordner"},
                     {"bei": "ordner_laden", "antwort": antwort},
                     {"bei": "ordner_pruefen", "antwort": _GEPRUEFT},
                     {"bei": "ordnung_frage", "option": "beides"},
                     {"bei": "thema_frage", "option": "ableiten"}, {"bei": "wofuer",
                                                                    "option": "unterricht"},
                                                                        {"bei": "stufe",
                                                                         "option": "sek1"},
                     {"bei": "umfang", "option": "mittel"}, {"bei": "hinweise", "option": "keine"},
                     {"bei": "entwurf_beides"}]})
    weg = asyncio.run(simulation.testen(_ablauf(), test)).weg
    assert _folge(weg, ["entwurf_beides", "dokument_fehlt", "ohne_dokumenttext_ordner"]), weg


# ── B-3: ``kein_dokument`` im Ablauf verweist auf „Weiter im Ablauf“ ────────────────────────────

def test_b3_kein_dokument_im_ablauf(monkeypatch):
    from boerdi.ui_module import dienst

    async def keins():
        return None

    erg = asyncio.run(dienst.aufruf(
        katalog()["ui_strukturentwurf"], {"thema": "Physik"},
        Umgebung(dokument=keins, feste_argumente={"ui_strukturentwurf": {"aus_dokument": True}})))
    assert erg.outcome.error == "kein_dokument" and "Weiter im Ablauf" in erg.text
    assert "Auswahlfeld" not in erg.text


# ── B-5: der Ausweg ohne Text spricht neutral ───────────────────────────────────────────────────

def test_b5_ohne_dokumenttext_neutral():
    je = {s.id: s for s in _ablauf().schritte}
    for sid in ("ohne_dokumenttext", "ohne_dokumenttext_ordner", "ohne_dokumenttext_material"):
        assert "kein Entwurf entstanden" not in je[sid].text["de"], sid


# ── B-6: wie viele lokale Texte an Ebene 1 gingen (nur Zahlen) ──────────────────────────────────

def test_b6_das_log_nennt_zahl_und_zeichen(monkeypatch, caplog):
    dienst, _gesehen = _vorbereiten(monkeypatch)
    _mit_texten(monkeypatch, {"up0000": "Magma " * 10, "up0001": "Vesuv " * 10})
    with caplog.at_level(logging.INFO):
        _rufe(dienst, {"aus_inhalten": True}, {"struktur": _STRUKTUR, "metadaten": bsp.teil()})
    zeilen = [r.getMessage() for r in caplog.records if "lokale Texte" in r.getMessage()]
    assert zeilen and "2 lokale Texte" in zeilen[0] and "Magma" not in zeilen[0]
