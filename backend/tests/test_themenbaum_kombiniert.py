"""Plan 2026-11-21, Erweiterung E8: der kombinierte Entwurf im Dienst ``ui_strukturentwurf``.

``ordnung`` (nur über ``agent.feste_argumente``): ``beides`` — zum Dokument gehen der Umriss der
Ordner und eine Übersicht der Materialien derselben Auswahl an Ebene 1 (nur Metadaten, nie
Volltexte), vorher moderiert; ``ordner`` — die Vorlage aus den Ordnern wird um Themen der
Gliederung ergänzt, die in keinem Punkt vorkommen. Bei ``aus_inhalten`` geht der Umriss der Ordner
als Hinweis mit (am Inhalt erkannt).
"""

from __future__ import annotations

import asyncio
import json

from boerdi.domain.dokument_gliederung import gliederung
from boerdi.services import strukturentwurf_dienst
from boerdi.services import strukturentwurf_prompt as prompt
from boerdi.services import strukturentwurf_quellen as quellen
from boerdi.services.dokumente import stand
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.ui_module.aufruf import Umgebung
from boerdi.ui_module.katalog import katalog
from tests import zuordnung_beispiel as bsp

_MD = "# Mechanik\nKräfte.\n# Optik\nLicht.\n# Akustik\nSchall.\n"
_BLOCK = "blockbsp01"
#: Die Auswahl: Ordner „Erdkunde“ mit zwei Unterordnern (die Dateien des Beispiels).
_STRUKTUR = {"block_id": _BLOCK, "zahlen": {"ordner": 3, "dateien": 17, "inhalte": 16,
                                            "strukturdokumente": 1},
             "struktur": {"name": "Erdkunde", "dateiliste": [], "kinder": [
                 {"name": "Vulkane und Beben", "kinder": [], "dateiliste": []},
                 {"name": "Klima", "kinder": [{"name": "Zonen", "kinder": [],
                                               "dateiliste": []}], "dateiliste": []}]}}
_LEHRPLAN = sd.wert([sd.chatbot("11111111-2222-4333-8444-555555555555", "Lehrplan.pdf")])


def _dokument() -> stand.DokumentStand:
    abschnitte, _ = gliederung(_MD)
    return stand.DokumentStand(upload_id="k1", name="Lehrplan.pdf", format="pdf", befund={},
                               abschnitte=abschnitte, markdown=_MD)


def _vorbereiten(monkeypatch, *, urteil=None):
    """Dienst mit Attrappen: ``erzeugen`` merkt sich Auftrag und Argumente, die Moderation die
    Texte (``urteil``: ihr Befund, Vorgabe keiner)."""
    from boerdi.ui_module import dienst

    gesehen: dict = {"geprueft": []}

    async def erzeugen(auftrag, **kw):
        gesehen["auftrag"], gesehen["kw"] = auftrag, kw
        return strukturentwurf_dienst.Erzeugt({"titel": "E", "quelle": "dokument", "thema": "E",
                                               "knoten": [{"id": "k1", "titel": "Mechanik"}]})

    async def pruefen(text, *_a, **_k):
        gesehen["geprueft"].append(text)
        return urteil

    monkeypatch.setattr(strukturentwurf_dienst, "erzeugen", erzeugen)
    monkeypatch.setattr(dienst, "_ebene_eins_pruefen", pruefen)
    monkeypatch.setattr(dienst, "_einbetten", lambda *_a: None)
    return dienst, gesehen


def _rufe(dienst, args: dict, teile: dict, vorlage: dict | None = None):
    async def lese(name):
        return teile.get(name)

    async def lade():
        return _dokument()

    return asyncio.run(dienst._strukturentwurf(
        katalog()["ui_strukturentwurf"], {"thema": "Erdkunde", **args},
        Umgebung(teile=lese, dokument=lade, vorlage=vorlage)))


def _alle_teile(**mehr) -> dict:
    return {"struktur": _STRUKTUR, "metadaten": bsp.teil(), sd.TEIL: _LEHRPLAN, **mehr}


# ── Manifest ────────────────────────────────────────────────────────────────────────────────────

def test_das_manifest_kennt_ordnung():
    parameter = katalog()["ui_strukturentwurf"]["dienst"]["parameter"]
    assert parameter["properties"]["ordnung"]["enum"] == ["beides", "ordner"]
    assert "ordnung" not in parameter.get("required", [])


# ── beides: Dokument + Ordner + Materialien an Ebene 1 ──────────────────────────────────────────

def test_beides_gibt_ordner_und_materialien_an_ebene_eins(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    erg = _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"}, _alle_teile())
    assert erg.block is not None
    zusatz = gesehen["auftrag"].zusatz
    assert "Vulkane und Beben" in zusatz["ordner"] and "Zonen" in zusatz["ordner"]
    assert "Aufbau eines Schichtvulkans" in zusatz["materialien"]
    assert "Schlagworte" in zusatz["materialien"]
    # Material (Inhalt) geht nur mit Metadaten ein — Titel, Beschreibung, Schlagworte, kein Volltext
    assert "upload_id" not in zusatz["materialien"] and "up0000" not in zusatz["materialien"]
    # vorher moderiert — derselbe Text, der an das Modell geht (Review-Runde 2, MINOR 6: jeder
    # Zusatz für sich, ein abgewiesener fällt allein weg)
    assert zusatz["ordner"] in gesehen["geprueft"] and zusatz["materialien"] in gesehen["geprueft"]


def test_beides_abgewiesen_gibt_keinen_entwurf(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch, urteil="abgewiesen")
    erg = _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"}, _alle_teile())
    assert erg.block is None and erg.outcome.error == "abgewiesen"
    assert "auftrag" not in gesehen


def test_ohne_ordnung_bleibt_der_dokument_entwurf_wie_er_war(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"aus_dokument": True}, _alle_teile())
    assert gesehen["auftrag"].zusatz == {}


def test_beides_nimmt_nur_materialien_derselben_auswahl(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"},
          _alle_teile(metadaten=bsp.teil(block_id="anderes01")))
    assert "materialien" not in gesehen["auftrag"].zusatz
    assert "ordner" in gesehen["auftrag"].zusatz


def test_die_aufforderung_traegt_die_zusaetze():
    nachrichten = prompt.oben_aus_dokument(
        thema="E", fach=None, bildungsstufe=None, anzahl_oben=10, hinweise="", gliederung="- A",
        anfang="x", zusatz={"ordner": "- Klima", "materialien": "- Treibhauseffekt"})
    text = json.dumps(nachrichten, ensure_ascii=False)
    assert "- Klima" in text and "- Treibhauseffekt" in text
    assert "Ordner" in nachrichten[0]["content"] or "Ordner" in text
    ohne = prompt.oben_aus_dokument(thema="E", fach=None, bildungsstufe=None, anzahl_oben=10,
                                    hinweise="", gliederung="- A", anfang="x")
    daten = json.loads(ohne[-1]["content"].split("\n", 1)[1])
    assert "materialien" not in daten and "ordner" not in daten
    assert "Angaben der Person derselben Auswahl" not in ohne[0]["content"]


# ── inhalte: der Umriss der Ordner als Hinweis ──────────────────────────────────────────────────

def test_aus_inhalten_bekommt_den_umriss_der_ordner(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"aus_inhalten": True}, {"struktur": _STRUKTUR, "metadaten": bsp.teil()})
    assert "Vulkane und Beben" in gesehen["auftrag"].zusatz["ordner"]
    flach = {**_STRUKTUR, "struktur": {"name": "Erdkunde", "kinder": [], "dateiliste": []}}
    _rufe(dienst, {"aus_inhalten": True}, {"struktur": flach, "metadaten": bsp.teil()})
    assert gesehen["auftrag"].zusatz == {}


# ── ordner: die Vorlage um fehlende Themen der Gliederung ergänzen ──────────────────────────────

_VORLAGE = {"titel": "Physik", "quelle": "ordner", "thema": "Physik",
            "knoten": [{"id": "k1", "titel": "Mechanik"}, {"id": "k2", "titel": "Optik"}]}


def test_ordner_mit_gliederung_ergaenzt_die_vorlage(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, _alle_teile(), vorlage=_VORLAGE)
    assert gesehen["kw"]["ergaenzen"] is not None
    assert gesehen["kw"]["vorlage"] == _VORLAGE
    assert gesehen["geprueft"], "die Gliederung geht moderiert an das Modell"


def test_ordner_ohne_gliederung_vertieft_nur(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    teile = _alle_teile(struktur={**_STRUKTUR, "zahlen": {"strukturdokumente": 0}})
    del teile[sd.TEIL]
    _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, teile, vorlage=_VORLAGE)
    assert gesehen["kw"].get("ergaenzen") is None


def test_ergaenzen_haengt_nur_fehlende_themen_an():
    async def llm(_nachrichten, *_a):
        return {"knoten": [{"titel": "Akustik", "beschreibung": "Schall"},
                           {"titel": "optik"}, {"titel": "Akustik"}]}

    daten = json.loads(json.dumps(_VORLAGE))
    loop = asyncio.new_event_loop()
    try:
        n = loop.run_until_complete(quellen.ergaenzen(
            daten, _dokument(), strukturentwurf_dienst.Auftrag(thema="Physik"), llm=llm,
            frist_ende=loop.time() + 600))
    finally:
        loop.close()
    assert n == 1
    assert [k["titel"] for k in daten["knoten"]] == ["Mechanik", "Optik", "Akustik"]
    assert "inhalte" not in daten["knoten"][2]       # eine sichtbare Lücke (E10)


def test_erzeugen_mit_ergaenzen_auch_ohne_vertiefen():
    aufrufe: list[str] = []

    async def llm(nachrichten, *_a):
        aufrufe.append(nachrichten[-1]["content"][:40])
        return {"knoten": [{"titel": "Akustik"}]}

    loop = asyncio.new_event_loop()
    try:
        erg = loop.run_until_complete(strukturentwurf_dienst.erzeugen(
            strukturentwurf_dienst.Auftrag(thema="Physik", tiefe=1), llm=llm,
            frist_ende=loop.time() + 600, vorlage=_VORLAGE, ergaenzen=_dokument()))
    finally:
        loop.close()
    assert erg.daten is not None and len(aufrufe) == 1
    assert [k["titel"] for k in erg.daten["knoten"]] == ["Mechanik", "Optik", "Akustik"]


# ── feste Argumente: ``ordnung`` gilt auch mit ``vorlage`` ──────────────────────────────────────

def test_feste_ordnung_gilt_auch_mit_vorlage(monkeypatch):
    from boerdi.ui_module import dienst

    gerufen: list[dict] = []

    async def merke(_manifest, args, _umgebung):
        gerufen.append(args)
        return None

    monkeypatch.setitem(dienst._DIENSTE, "strukturentwurf", merke)
    feste = {"ui_strukturentwurf": {"ordnung": "ordner"}}
    asyncio.run(dienst.aufruf(katalog()["ui_strukturentwurf"],
                              {"thema": "Physik", "vorlage": True, "ordnung": "beides"},
                              Umgebung(feste_argumente=feste)))
    assert gerufen[-1]["ordnung"] == "ordner" and gerufen[-1]["vorlage"] is True
    # ``aus_dokument`` bleibt mit ``vorlage`` draußen (Review A, MAJOR 1); den Ordner-Entwurf
    # weist ``_strukturentwurf`` dann ab (Review-Runde 2, MINOR 7, ``test_themenbaum_review2``)
    feste = {"ui_strukturentwurf": {"aus_dokument": True, "ordnung": "beides"}}
    asyncio.run(dienst.aufruf(katalog()["ui_strukturentwurf"],
                              {"thema": "Physik", "vorlage": True},
                              Umgebung(feste_argumente=feste)))
    assert "aus_dokument" not in gerufen[-1] and gerufen[-1]["ordnung"] == "beides"
