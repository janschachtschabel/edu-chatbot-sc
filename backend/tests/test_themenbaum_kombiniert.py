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
from tests._entwurf import alt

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
    """Dienst mit Attrappen: das Verfahren v2 (``strukturentwurf_v2.erzeugen``, TV-4) merkt sich
    Anfrage, Vorlage und Basis, die Moderation die Texte (``urteil``: ihr Befund, Vorgabe
    keiner). ``gesehen["anfrage"]`` usw. gelten für den letzten Aufruf."""
    from boerdi.ui_module import dienst
    from tests.helfer_strukturentwurf_v2 import einsetzen

    attrappe = einsetzen(monkeypatch, {"titel": "E", "quelle": "dokument", "thema": "E",
                                       "knoten": [{"id": "k1", "titel": "Mechanik"}]})

    class Gesehen(dict):
        def __getitem__(self, name):
            if name in ("anfrage", "vorlage", "basis", "frist_s", "vorgaben"):
                if not attrappe.aufrufe:
                    raise KeyError(name)
                return attrappe.letzter[name]
            return super().__getitem__(name)

        def __contains__(self, name):
            if name in ("anfrage", "vorlage", "basis"):
                return bool(attrappe.aufrufe)
            return super().__contains__(name)

    gesehen = Gesehen(geprueft=[], attrappe=attrappe)

    async def pruefen(text, *_a, **_k):
        gesehen["geprueft"].append(text)
        return urteil

    monkeypatch.setattr(dienst, "_ebene_eins_pruefen", pruefen)
    return dienst, gesehen


def ordner_titel(anfrage: dict) -> list[str]:
    """Alle Titel der ``folders`` (TV-4: die Ordner der Auswahl als Baum der Anfrage)."""
    aus: list[str] = []

    def gehe(liste: list) -> None:
        for f in liste or []:
            aus.append(f["title"])
            gehe(f.get("subcollections"))

    gehe(anfrage.get("folders") or [])
    return aus


def materialien(anfrage: dict) -> dict[str, dict]:
    """Die Materialien der Anfrage (``use: content`` bzw. ohne ``use``) nach Titel."""
    return {i["properties"]["cm:title"][0]: i for i in anfrage.get("items") or []
            if i["id"] != "dokument" and "content" in (i.get("use") or ["content"])}


def dokument_item(anfrage: dict) -> dict | None:
    return next((i for i in anfrage.get("items") or [] if i["id"] == "dokument"), None)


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
    anfrage = gesehen["anfrage"]
    # TV-4 (NV-5): das Dokument als Struktur, die Ordner als ``folders``, die Materialien als
    # Inhalte — einsortiert
    assert dokument_item(anfrage)["use"] == ["structure"]
    assert ordner_titel(anfrage) == ["Vulkane und Beben", "Klima", "Zonen"]
    mats = materialien(anfrage)
    vulkan = mats["Aufbau eines Schichtvulkans"]
    assert vulkan["use"] == ["content"] and vulkan["properties"]["cclom:general_keyword"]
    assert anfrage["options"]["assign_contents"] is True
    # Material (Inhalt) geht nur mit Metadaten ein — Titel, Beschreibung, Schlagworte, kein Volltext
    assert "fulltext" not in vulkan and "up0000" not in json.dumps(mats)
    # vorher moderiert — dieselben Namen und Angaben, die an das Modell gehen (Review-Runde 2,
    # MINOR 6: jeder Zusatz für sich, ein abgewiesener fällt allein weg)
    geprueft = "\n".join(gesehen["geprueft"])
    assert all(t in geprueft for t in ordner_titel(anfrage))
    assert all(t in geprueft for t in mats)
    assert gesehen["geprueft"][0] == _MD                 # das Dokument ganz


def test_beides_abgewiesen_gibt_keinen_entwurf(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch, urteil="abgewiesen")
    erg = _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"}, _alle_teile())
    assert erg.block is None and erg.outcome.error == "abgewiesen"
    assert "anfrage" not in gesehen


def test_ohne_ordnung_bleibt_der_dokument_entwurf_wie_er_war(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"aus_dokument": True}, _alle_teile())
    anfrage = gesehen["anfrage"]
    assert "folders" not in anfrage
    # die Materialien derselben Auswahl gehen als Inhalte mit (Volltext-Regel, 22.11.)
    assert dokument_item(anfrage) is not None and materialien(anfrage)


def test_beides_nimmt_nur_materialien_derselben_auswahl(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"},
          _alle_teile(metadaten=bsp.teil(block_id="anderes01")))
    assert materialien(gesehen["anfrage"]) == {}
    assert ordner_titel(gesehen["anfrage"])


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

def test_aus_inhalten_bekommt_die_ordnerpfade(monkeypatch):
    """TV-4: bei ``aus_inhalten`` stehen die Ordner als Pfad an den Materialien (``Item.path``),
    nicht als eigener Baum — nur aus derselben Auswahl."""
    dienst, gesehen = _vorbereiten(monkeypatch)
    struktur = {**_STRUKTUR, "struktur": {"name": "Erdkunde", "dateiliste": [], "kinder": [
        {"name": "Vulkane und Beben", "kinder": [], "dateiliste": [
            {"i": 0, "name": "a.pdf", "rolle": "inhalt"}]}]}}
    _rufe(dienst, {"aus_inhalten": True}, {"struktur": struktur, "metadaten": bsp.teil()})
    mats = materialien(gesehen["anfrage"])
    assert mats["Aufbau eines Schichtvulkans"]["path"] == "Vulkane und Beben"
    assert "folders" not in gesehen["anfrage"]
    assert any("Vulkane und Beben" in t for t in gesehen["geprueft"])
    _rufe(dienst, {"aus_inhalten": True},
          {"struktur": {**struktur, "block_id": "anderes01"}, "metadaten": bsp.teil()})
    assert all("path" not in i for i in materialien(gesehen["anfrage"]).values())


# ── ordner: die Vorlage um fehlende Themen der Gliederung ergänzen ──────────────────────────────

_VORLAGE = {"titel": "Physik", "quelle": "ordner", "thema": "Physik",
            "knoten": [{"id": "k1", "titel": "Mechanik"}, {"id": "k2", "titel": "Optik"}]}


def test_ordner_mit_gliederung_ergaenzt_die_vorlage(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, _alle_teile(), vorlage=_VORLAGE)
    anfrage = gesehen["anfrage"]
    # TV-4: refine mit der Vorlage, das Strukturdokument ergänzt (``verfeinern`` gibt seine
    # Gliederung an das Modell)
    assert anfrage["mode"] == "refine" and dokument_item(anfrage)["use"] == ["structure"]
    assert anfrage["feedback"]["text"].startswith("Ergänze aus dem Strukturdokument")
    assert alt(gesehen["vorlage"])["knoten"] == _VORLAGE["knoten"]        # TV-3: als Baum v2
    assert _MD in gesehen["geprueft"], "die Gliederung geht moderiert an das Modell"


def test_ordner_ohne_gliederung_vertieft_nur(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    teile = _alle_teile(struktur={**_STRUKTUR, "zahlen": {"strukturdokumente": 0}})
    del teile[sd.TEIL]
    _rufe(dienst, {"vorlage": True, "ordnung": "ordner"}, teile, vorlage=_VORLAGE)
    anfrage = gesehen["anfrage"]
    assert dokument_item(anfrage) is None
    assert "Ergänze" not in anfrage["feedback"]["text"]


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
