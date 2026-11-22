"""Plan 2026-11-21, Nachtest/Review 4: „gescheitert“ am KI-Schritt, Zweck, Budget, NIT —
zuerst rot."""

from __future__ import annotations

import asyncio
from typing import Any

from boerdi.domain.config_models.ablauf import AblaufArea, AblaufTest
from boerdi.services.ablauf import simulation, treiber
from boerdi.services.ablauf import vorbelegung as vb
from boerdi.services.strukturentwurf_platzhalter import sprechend
from tests.test_themenbaum_alle_angaben import _ablauf

_ENTWURF = {"titel": "Physik", "quelle": "ordner", "knoten": [{"id": "k1", "titel": "Optik"}]}


def _ki_ablauf(**agent: Any) -> AblaufArea:
    return AblaufArea.model_validate({
        "id": "ki", "titel": {"de": "KI"}, "ausloeser": [{"art": "knopf"}],
        "schritte": [
            {"id": "ki", "typ": "agent", "text": {"de": "Los."}, "bei_fehler": "fehl",
             "agent": {"werkzeuge": ["ui_strukturentwurf"], "ausgabe": "draft", **agent}},
            {"id": "ok", "typ": "ende", "text": {"de": "Fertig."}},
            {"id": "fehl", "typ": "ende", "ausstieg": True, "text": {"de": "Nichts."}}]})


def _weiter(ablauf: AblaufArea, teile: dict[str, Any], *, vorher: dict | None,
            nachher: dict | None, uebernommen: bool = False) -> list[str]:
    stand = simulation._Stand(AblaufTest.model_validate({"name": "x", "teile": teile}), 10**9)
    umgebung = stand.umgebung("de", False)
    lauf = {"ablauf": "ki", "fassung": treiber.fassung(ablauf), "schritt": "ki",
            "status": treiber.WARTET_KI, "ausgabe_vorher": treiber._abdruck(vorher)}
    if nachher is None:
        stand.teile.pop("draft", None)
    else:
        stand.teile["draft"] = nachher
    aus = asyncio.run(treiber.weiter_ki(ablauf, lauf, umgebung, uebernommen=uebernommen))
    assert "ausgabe_vorher" not in aus.lauf          # NIT 12: entfällt nach dem Schritt
    return [aus.lauf["schritt"]]


def test_uebernommen_unveraendert_geht_weiter():
    assert _weiter(_ki_ablauf(), {}, vorher=_ENTWURF, nachher=_ENTWURF, uebernommen=True) == ["ok"]


def test_veraendert_geht_weiter():
    anders = {**_ENTWURF, "titel": "Physik neu"}
    assert _weiter(_ki_ablauf(), {}, vorher=_ENTWURF, nachher=anders) == ["ok"]


def test_ohne_ergebnis_nimmt_bei_fehler():
    assert _weiter(_ki_ablauf(), {}, vorher=_ENTWURF, nachher=_ENTWURF) == ["fehl"]


def test_ohne_teil_beim_eintritt_der_alte_weg():
    assert _weiter(_ki_ablauf(), {}, vorher=None, nachher=_ENTWURF) == ["ok"]
    assert _weiter(_ki_ablauf(), {}, vorher=None, nachher=None) == ["fehl"]


def test_feste_vorlage_ist_ein_ergebnis_auch_ohne_vertiefen():
    ablauf = _ki_ablauf(feste_argumente={"ui_strukturentwurf": {"vorlage": True}})
    assert _weiter(ablauf, {}, vorher=_ENTWURF, nachher=_ENTWURF) == ["ok"]


def test_ohne_bei_fehler_geht_es_weiter():
    roh = _ki_ablauf().model_dump(exclude_none=True)
    roh["schritte"][0].pop("bei_fehler")
    roh["schritte"][2]["ausstieg"] = True
    assert _weiter(AblaufArea.model_validate(roh), {}, vorher=_ENTWURF, nachher=_ENTWURF) == ["ok"]


def test_die_uebernahme_reicht_uebernommen_weiter():
    import inspect

    from boerdi.services.ablauf import zug

    quelle = inspect.getsource(zug.nach_uebernahme)
    assert "uebernommen=True" in quelle


# ── MINOR 3: ``_zweck`` nur als Label ───────────────────────────────────────────────────────────

def _belegt(zweck: str) -> dict:
    ablauf = _ablauf()
    schritt = next(s for s in ablauf.schritte if s.id == "entwurf_dokument")

    async def teile(name):
        from boerdi.services.dokumente import strukturdokument_teil as sd
        return {"zweck": zweck, sd.TEIL: sd.wert([sd.chatbot(
            "11111111-1111-4111-8111-111111111111", "LP.pdf")])}.get(name)

    return asyncio.run(vb.vorbelegung(schritt, teile, ["zweck"], "de", ablauf=ablauf))


def test_3_getippter_zweck_ist_kein_label():
    assert _belegt("Unterricht planen")["_zweck"] == "Unterricht planen"
    assert "_zweck" not in _belegt("Fotosynthese für meine 7. Klasse")


# ── MINOR 5, NIT ────────────────────────────────────────────────────────────────────────────────

def test_5_an_modul_schritten_nur_die_ablage():
    assert frozenset({"ablage"}) == simulation.SERVER_TEILE


def test_nit_sprechend_mit_unterstrichen():
    assert sprechend("Lehrplan_2005_03_18.pdf") == "Lehrplan"
    assert sprechend("Aenderungsschneider-2005-03-18.pdf") == "Aenderungsschneider"


def test_nit_inhalte_menge_ohne_material_kein_rueckfall():
    regeln = next(s for s in _ablauf().schritte if s.id == "inhalte_menge").weiter
    i = next(n for n, r in enumerate(regeln) if r.wenn_wert and r.wenn_wert.vergleich == "vorhanden"
             and r.wenn_wert.quelle == "teil.struktur.material")
    assert regeln[i].dann == "entwurf_thema"


# ── MINOR 4: der Platz rechnet die Zusätze mit ──────────────────────────────────────────────────

def test_4_platz_zieht_die_zusaetze_ab(monkeypatch):
    from boerdi.ui_module import dienst_quellen

    gesehen: dict = {}

    async def texte(umgebung, teil, ganz_pruefen, *, platz, **_k):
        gesehen["platz"] = platz
        return "", ""

    monkeypatch.setattr(dienst_quellen, "_lokale_texte", texte)
    from tests import zuordnung_beispiel as bsp
    from tests.test_themenbaum_kombiniert import _STRUKTUR, _vorbereiten
    from tests.test_themenbaum_review1 import _rufe

    dienst, _g = _vorbereiten(monkeypatch)
    _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"},
          {"struktur": _STRUKTUR, "metadaten": bsp.teil()})
    assert gesehen["platz"] < dienst_quellen.EBENE1_ZEICHEN - 1000   # Umriss und Übersicht ab
