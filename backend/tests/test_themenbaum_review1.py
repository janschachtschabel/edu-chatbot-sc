"""Plan 2026-11-21, Review-Runde 1 der Erweiterung (E6–E10): die Befunde 1–11 und die Beobachtung
zu ``einstieg``, je ein Test, der das gemeldete Verhalten nachstellt."""

from __future__ import annotations

import asyncio
import copy
import json
from typing import Any

from boerdi.domain.config_models.ablauf import AblaufTest
from boerdi.services import strukturentwurf_dienst
from boerdi.services import strukturentwurf_quellen as quellen
from boerdi.services import strukturentwurf_zuordnung as zuordnung
from boerdi.services.ablauf import pruefung, simulation, typen
from boerdi.services.dokumente import stand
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
    _dokument,
    _vorbereiten,
    dokument_item,
    materialien,
    ordner_titel,
)
from tests.test_themenbaum_quellen_frage import _GEPRUEFT

_BLOCK = "blockbsp01"


def _lauf(antwort: dict[str, Any], weiter: list[dict[str, Any]]) -> simulation.TestErgebnis:
    test = AblaufTest.model_validate({
        "name": "Review 1", "angemeldet": False,
        "eingaben": [{"bei": "einstieg", "option": "neu"},
                     {"bei": "grundlage", "option": "ordner"},
                     {"bei": "ordner_laden", "antwort": antwort},
                     {"bei": "ordner_pruefen", "antwort": _GEPRUEFT}, *weiter]})
    return asyncio.run(simulation.testen(_ablauf(), test))


def _rufe(dienst, args: dict, teile: dict, *, vorlage=None, dokument=None):
    async def lese(name):
        return teile.get(name)

    async def lade():
        return dokument if dokument is not None else _dokument()

    return asyncio.run(dienst._strukturentwurf(
        katalog()["ui_strukturentwurf"], {"thema": "Erdkunde", **args},
        Umgebung(teile=lese, dokument=lade, vorlage=vorlage)))


def _teile(**mehr) -> dict:
    return {"struktur": _STRUKTUR, "metadaten": bsp.teil(),
            sd.TEIL: sd.wert([sd.chatbot("11111111-2222-4333-8444-555555555555", "LP.pdf")]),
            **mehr}


# ── 1 (MAJOR): Dokument ohne Text nach E6 — Ordner und Material bleiben ─────────────────────────

def test_1_ohne_text_mit_ordnern_bleiben_ordner_und_material():
    """Scheitert der Entwurf am Dokument (``bei_fehler`` → ``dokument_fehlt``) und liegen Ordner
    dieser Auswahl vor, bleibt die Auswahl: „mit meinen Ordnern“ zeigt den Prüfpunkt wieder (ein
    Ergebnis — sonst endete „übernehmen“ stumm), dann E7 statt E6. Ab ``dokument_fehlt``: in der
    Simulation „gelingt“ ein KI-Schritt, sobald ein ``draft`` liegt."""
    antwort = _antwort("chat", _ORDNER_MIT_LEHRPLAN, ordner=3, kennungen={0: _A, 1: _B, 2: _C})
    from boerdi.services.arbeitsstand_teile import teile_aus_antwort

    teile = {n: w for n, _t, w, _z in teile_aus_antwort(
        {"modul": "ui_upload", "daten": antwort, "block_id": "simulationuiupload"})}
    entwurf = {k: v for k, v in _GEPRUEFT.items() if k not in ("uebernommen", "bearbeitet")}
    teile.update(draft=entwurf, ordnung="Beides zusammen nutzen (empfohlen)")
    test = AblaufTest.model_validate({
        "name": "1", "angemeldet": False, "ab": "dokument_fehlt", "teile": teile,
        "eingaben": [{"bei": "ohne_dokumenttext_ordner", "option": "mit_ordnern"},
                     {"bei": "ordner_pruefen", "antwort": _GEPRUEFT},
                     {"bei": "ordner_weiter", "option": "uebernehmen"}]})
    ergebnis = asyncio.run(simulation.testen(_ablauf(), test))
    assert ergebnis.ok, ergebnis.abweichungen
    assert ergebnis.weg == ["dokument_fehlt", "ohne_dokumenttext_ordner", "ordner_pruefen",
                            "ordner_frage", "ordner_weiter", "gliederung_wlo",
                            "ende"], ergebnis.weg


def test_1_der_chat_ausweg_mit_ordnern_verwirft_nichts_still():
    je = {s.id: s for s in _ablauf().schritte}
    for sid in ("entwurf_beides", "entwurf_dokument"):
        assert je[sid].bei_fehler == "dokument_fehlt", sid
    wahl = {o.id: o for o in je["ohne_dokumenttext_ordner"].optionen}
    chat = je[wahl["chat"].ziel]
    # ein eigenes Feld: der ganze Ordner samt Dokument kommt wieder, nur hier im Chat
    assert chat.modul == "ui_upload" and chat.daten["orte"] == ["chat"]
    assert chat.weiter == "nach_upload" and "Ordner" in chat.text["de"]
    assert wahl["mit_ordnern"].ziel == "ordner_pruefen"
    # „mit meinen Ordnern“: die Auswahl (Ordner, Material) bleibt, nur das Dokument geht
    assert not {"structure", "struktur", "metadaten"} & set(
        typen.mit_aliassen(wahl["mit_ordnern"].verwirft or []))


# ── 2 (MAJOR): „verbessern“ und E6 „Ordner“ nutzen die Materialien ──────────────────────────────

def test_2_ordner_gibt_die_materialien_an_die_vertiefung(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, _teile(), vorlage=_VORLAGE)
    # TV-4: die Materialien als Inhalte der Anfrage (refine sortiert sie ein)
    assert "Aufbau eines Schichtvulkans" in materialien(gesehen["anfrage"])
    assert gesehen["anfrage"]["options"]["assign_contents"] is True
    assert any("Schichtvulkans" in t for t in gesehen["geprueft"])   # moderiert
    # gebunden: Materialien einer anderen Auswahl nicht
    _rufe(dienst, {"vorlage": True, "ordnung": "ordner"},
          _teile(metadaten=bsp.teil(block_id="anderes01")), vorlage=_VORLAGE)
    assert materialien(gesehen["anfrage"]) == {}


def test_2_die_vertiefung_sieht_die_materialien_als_daten():
    gesehen: list[str] = []

    async def llm(nachrichten, *_a):
        gesehen.append(nachrichten[-1]["content"])
        return {"knoten": [{"titel": "A"}, {"titel": "B"}]}

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(strukturentwurf_dienst.erzeugen(
            strukturentwurf_dienst.Auftrag(thema="Physik", tiefe=2,
                                           zusatz={"materialien": "- Linsen im Alltag"}),
            llm=llm, frist_ende=loop.time() + 600, vorlage=_VORLAGE))
    finally:
        loop.close()
    assert gesehen and all("Linsen im Alltag" in t for t in gesehen)


def test_2_der_text_von_e7_passt_zum_label():
    text = next(s for s in _ablauf().schritte if s.id == "ordner_weiter").text["de"]
    assert "„Ordner übernehmen, mit Materialien verbessern“" in text
    assert "Materialien" in text.split("verbessern“", 1)[1].split("„", 1)[0]


# ── 3 und 4 (MINOR): Ergänzen ohne Text bzw. abgewiesen ─────────────────────────────────────────

def test_3_ordner_ohne_volltext_sagt_es(monkeypatch):
    from boerdi.ui_module.dienst_fehler import ohne_volltext

    dienst, gesehen = _vorbereiten(monkeypatch)
    ohne = stand.OhneVolltext((("LP.pdf", "not_extracted"),))
    erg = _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, _teile(), vorlage=_VORLAGE,
                dokument=ohne)
    assert erg.block is not None and dokument_item(gesehen["anfrage"]) is None
    assert ohne_volltext(ohne.fehlend) in erg.text


def test_4_abgewiesene_gliederung_ergaenzt_nicht_und_der_entwurf_bleibt(monkeypatch):
    from boerdi.ui_module import dienst as modul

    dienst, gesehen = _vorbereiten(monkeypatch)

    async def nur_die_gliederung_abweisen(text, *_a, **_k):
        gesehen["geprueft"].append(text)
        return "abgewiesen" if "Mechanik" in text else None

    monkeypatch.setattr(modul, "_ebene_eins_pruefen", nur_die_gliederung_abweisen)
    erg = _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, _teile(), vorlage=_VORLAGE)
    assert erg.block is not None and dokument_item(gesehen["anfrage"]) is None
    assert "Ergänze" not in gesehen["anfrage"]["feedback"]["text"]
    assert "Gliederung" in erg.text


# ── 5 (MINOR): „beides“ nimmt die geprüften Ordner ──────────────────────────────────────────────

def test_5_beides_nimmt_den_bearbeiteten_ordner_entwurf(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    draft = {"titel": "Erdkunde", "quelle": "ordner", "quelle_block": _BLOCK,
             "knoten": [{"id": "k1", "titel": "Naturgefahren",
                         "kinder": [{"id": "k1-1", "titel": "Vulkane"}]}]}
    _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"}, _teile(draft=draft))
    # TV-4: als ``folders`` der Anfrage — und so moderiert
    assert ordner_titel(gesehen["anfrage"]) == ["Naturgefahren", "Vulkane"]
    assert any("- Naturgefahren\n  - Vulkane" in t for t in gesehen["geprueft"])
    # ein Entwurf einer anderen Auswahl zählt nicht (dann der rohe Ordnerbaum)
    _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"},
          _teile(draft={**draft, "quelle_block": "anderes01"}))
    assert "Vulkane und Beben" in ordner_titel(gesehen["anfrage"])


# ── 6 (MINOR): beim Einsortieren zählen die Ordner ──────────────────────────────────────────────

def test_6_der_ordnerpfad_geht_in_den_text_der_materialien():
    struktur = {"block_id": _BLOCK, "struktur": {"name": "Erdkunde", "dateiliste": [], "kinder": [
        {"name": "Vulkane", "kinder": [], "dateiliste": [
            {"i": 0, "name": "a.pdf", "rolle": "inhalt"}]}]}}
    mats = zuordnung.materialien(bsp.teil(), pfade=zuordnung.ordnerpfade(struktur))
    assert "Ordner: Erdkunde / Vulkane" in mats[0].text
    assert "Ordner" not in mats[1].text                  # nicht in der Auswahl gefunden


# ── 7 (MINOR): eine Gliederung nur mit Namen ────────────────────────────────────────────────────

def test_7_gliederung_nur_mit_namen_bietet_das_lesen_an():
    antwort = _antwort("namen", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur")))
    test = AblaufTest.model_validate({
        "name": "7", "angemeldet": False,
        "eingaben": [{"bei": "einstieg", "option": "neu"},
                     {"bei": "grundlage", "option": "dateien"},
                     {"bei": "dateien_laden", "antwort": antwort}]})
    weg = asyncio.run(simulation.testen(_ablauf(), test)).weg
    assert weg[-2:] == ["nach_upload", "ohne_dokumenttext"], weg


# ── 8 (MINOR): Platz im Ablauf ──────────────────────────────────────────────────────────────────

def test_8_die_grenze_ist_60_schritte_und_der_seed_hat_luft():
    assert pruefung.MAX_SCHRITTE == 60
    assert len(_ablauf().schritte) < pruefung.MAX_SCHRITTE


# ── 11 (vorbestehend): ``frueher`` nur ohne Auswahl ─────────────────────────────────────────────

_ALT = "aaaaaaaa-1111-4111-8111-111111111111"
_NEU = "bbbbbbbb-2222-4222-8222-222222222222"


def _ablage_mit_frueher() -> dict:
    return {"format": "wlo.ablage@1", "block_id": _BLOCK, "inhalte": [
        {"index": 0, "i": 0, "titel": "B.pdf", "stand": "stored", "node_id": _NEU,
         "rolle": "struktur"}],
        "frueher": [{"titel": "A.pdf", "node_id": _ALT, "rolle": "struktur"}]}


def test_11_nach_neuer_ablage_kein_dokument_eines_ersetzten_stapels():
    from boerdi.services.ablage import vorgang_teil

    async def lader(name):
        return {"struktur": {"block_id": _BLOCK}}.get(name)

    teile = asyncio.run(vorgang_teil.mit_folgeteil(_ablage_mit_frueher(), lader))
    [(_n, _t, wert, _z)] = [t for t in teile if t[0] == sd.TEIL]
    assert [e["ref"] for e in sd.eintraege(wert)] == [_NEU]


def test_11_ohne_auswahl_bleibt_frueher():
    from boerdi.services.ablage import vorgang_teil

    async def lader(_name):
        return None

    teile = asyncio.run(vorgang_teil.mit_folgeteil(_ablage_mit_frueher(), lader))
    [(_n, _t, wert, _z)] = [t for t in teile if t[0] == sd.TEIL]
    assert [e["ref"] for e in sd.eintraege(wert)] == [_NEU, _ALT]


# ── Beobachtung: ein neuer Einstieg verwirft die Antworten eines früheren Durchgangs ────────────

def test_einstieg_verwirft_die_antworten_eines_frueheren_laufs():
    je = {s.id: s for s in _ablauf().schritte}
    for sid, oid in (("einstieg", "neu"), ("einstieg_mit", "andere")):
        option = next(o for o in je[sid].optionen if o.id == oid)
        assert {"ordnerweg", "ordnung", "soll_ist"} <= set(option.verwirft), (sid, oid)


# ── Deckel; Inhalte nur mit Metadaten (kein Volltext) ───────────────────────────────────────────

def test_deckel_des_umrisses_nach_laenge_und_tiefe():
    def tief(n: int) -> dict:
        return {"name": f"Ebene {n}", "dateiliste": [], "kinder": [tief(n + 1)] if n < 9 else []}

    umriss = quellen.ordner_umriss({"struktur": {"name": "W", "dateiliste": [],
                                                 "kinder": [tief(1)]}})
    assert "Ebene 4" in umriss and "Ebene 5" not in umriss
    breit = {"struktur": {"name": "W", "dateiliste": [], "kinder": [
        {"name": f"Ordner {i:04d} " + "x" * 80, "kinder": [], "dateiliste": []}
        for i in range(200)]}}
    assert len(quellen.ordner_umriss(breit)) <= quellen.UMRISS_ZEICHEN


def test_deckel_der_uebersicht_und_nie_volltext():
    teil = copy.deepcopy(bsp.teil())
    for e in teil["inhalte"]:
        e["text"] = "GEHEIMER VOLLTEXT " * 50
        e["volltext"] = "NOCH EIN VOLLTEXT"
        e["beschreibung"] = "b" * 900
    teil["inhalte"] *= 20
    uebersicht = quellen.material_uebersicht(teil)
    assert "VOLLTEXT" not in uebersicht and len(uebersicht) <= quellen.UEBERSICHT_ZEICHEN
    assert max(len(z) for z in uebersicht.splitlines()) < 600   # Beschreibung gekürzt
    assert json.dumps(uebersicht)                                 # reiner Text
