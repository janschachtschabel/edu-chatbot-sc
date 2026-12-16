"""Plan 2026-12-15, TV-3: die Blockdaten des Strukturentwurfs sind ein Baum v2.

- Was v2 nicht trägt, steht unter ``generation.boerdi`` (NV-2); das Widget bekommt den Baum v2.
- ``wlo_create_collection_tree`` bekommt für denselben Baum dieselben Argumente wie vor TV-3
  (NV-10).
- Ein Vorgang mit gespeichertem Entwurf: öffnen, ändern, speichern → v2.
- TV-6 (Nutzer 15.12.): ein alter Entwurf ``wlo.sammlungsstruktur@1`` wird nicht verarbeitet —
  er gilt als kein Entwurf, nichts stürzt daran ab.
"""

from __future__ import annotations

import asyncio
import copy
from typing import Any

import pytest

from boerdi.api import publikum
from boerdi.api.schemas import ChatResponse
from boerdi.api.schemas_ui import UiInfo
from boerdi.domain.ui_bloecke import neuer_block
from boerdi.services import arbeitsstand
from boerdi.services import strukturentwurf_redaktion as redaktion
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, treiber
from boerdi.ui_module import aufruf, katalog
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.namen import STRUKTURENTWURF
from boerdi.ui_module.strukturentwurf_bestand import (
    baum_aus_entwurf,
    faecher_im_entwurf,
    stufen_im_entwurf,
)

NODE = "0b3c1d2e-1111-2222-3333-444455556666"
WLO = "aaaa1111-0000-4000-8000-000000000001"
MATHE = "http://w3id.org/openeduhub/vocabs/discipline/380"
PRIMAR = "http://w3id.org/openeduhub/vocabs/educationalContext/grundschule"
SEK1 = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"


def _voll() -> dict[str, Any]:
    """Ein Baum v2 mit jedem Feld, das ein Entwurf trägt — v2 selbst und ``boerdi`` (NV-2)."""
    rahmen = {"fach": [MATHE], "stufe": [PRIMAR]}
    k1 = baum_bau.punkt(
        "k1", "Grundlagen der Bruchrechnung", beschreibung="Was ein Bruch ist.",
        schlagworte=["Bruch", "Nenner"], node_id=NODE, uris=rahmen,
        contents=[{"id": "0", "nodeId": NODE, "confidence": 0.5}],
        kinder=[baum_bau.punkt("k1-1", "Zähler", uris={"fach": [MATHE], "stufe": [SEK1]})])
    k1.update({"shorttitle": "Grundlagen", "status": "changed", "confidence": 0.7,
               "origin": {"type": "document", "id": "dokument", "section": "Kap. 1"}})
    k1["properties"]["ccm:collectionshorttitle"] = ["Grundlagen"]
    baum = baum_bau.neuer_baum(
        "Bruchrechnung", [k1, baum_bau.punkt("k2", "Rechnen", uris=rahmen)], quelle="ordner",
        beschreibung="Ein Entwurf zur Bruchrechnung.", rahmen=rahmen,
        unassigned=[{"id": "1", "reason": "no_matching_node"}],
        angaben={"quelle_block": "abcdef1234", "thema": "Brüche", "gekuerzt": True,
                 "wurzel_wlo_id": WLO,
                 "gelesen": [{"name": "Plan.pdf", "zeichen": 10, "weg": "ganz", "anfang": "x",
                              "abschnitte": ["A"]}],
                 "uebernahme": {"quelle": "redaktion", "zaehler": 2, "hinweise": ["h"]},
                 "inhalte": {"0": "a.pdf", "1": "b.pdf"},
                 "knoten": {"k1": {"fundstelle": "Kap. 1", "abschnitte": ["a1"]},
                            "k2": {"fach": "Wirtschaftslehre XY"}}})
    baum["metadata"]["version"] = "v3"
    return baum


def _alt_voll() -> dict[str, Any]:
    """Ein gespeicherter Entwurf ``@1`` (altes Format) — seit TV-6 nicht mehr verarbeitet."""
    return {
        "titel": "Bruchrechnung", "quelle": "ordner", "quelle_block": "abcdef1234",
        "thema": "Brüche", "gekuerzt": True, "wurzel_wlo_id": WLO, "version": "v3",
        "beschreibung": "Ein Entwurf zur Bruchrechnung.",
        "fach": "Mathematik", "bildungsstufe": "Primarstufe",
        "gelesen": [{"name": "Plan.pdf", "zeichen": 10, "weg": "ganz", "anfang": "x",
                     "abschnitte": ["A"]}],
        "uebernahme": {"quelle": "redaktion", "zaehler": 2, "hinweise": ["h"]},
        "knoten": [
            {"id": "k1", "titel": "Grundlagen der Bruchrechnung", "kurztitel": "Grundlagen",
             "beschreibung": "Was ein Bruch ist.", "keywords": ["Bruch", "Nenner"],
             "wlo_id": NODE, "status": "changed", "konfidenz": 0.7,
             "herkunft": {"typ": "document", "id": "dokument", "section": "Kap. 1"},
             "fundstelle": "Kap. 1", "abschnitte": ["a1"],
             "inhalte": [{"i": 0, "name": "a.pdf", "node_id": NODE, "konfidenz": 0.5}],
             "kinder": [{"id": "k1-1", "titel": "Zähler", "bildungsstufe": "Sekundarstufe I"}]},
            {"id": "k2", "titel": "Rechnen", "ausstehend": True, "fach": "Wirtschaftslehre XY"},
        ],
        "nicht_zugeordnet": [{"i": 1, "name": "b.pdf"}],
    }


# ── Ein alter Entwurf @1 wird nicht verarbeitet (TV-6) ─────────────────────────────────────────

def test_ein_alter_entwurf_ist_kein_entwurf_und_nichts_stuerzt_ab():
    alt_entwurf = _alt_voll()
    assert b.lesen(alt_entwurf) is None and not b.ist_entwurf(alt_entwurf)
    assert b.anzahl(alt_entwurf) == 0 and b.punkte(alt_entwurf) is not None
    assert st.textfassung(alt_entwurf).startswith("**Entwurf (KI): **")
    assert st.kompakt(alt_entwurf) == "" or "Grundlagen" not in st.kompakt(alt_entwurf)
    assert st.sichtbare_ids(alt_entwurf) == set()
    assert redaktion.eingabe(alt_entwurf) is None and redaktion.vorschlag(alt_entwurf) is None
    assert alt_entwurf == _alt_voll()                                   # Eingabe unverändert


async def test_eine_alte_vorlage_im_vorgang_gilt_als_keine():
    async def teile(name):
        return _alt_voll() if name == "draft" else None

    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Brüche", "vorlage": True,
                                                   "aendern": "ergänze Kürzen"},
                                 aufruf.Umgebung(teile=teile))
    assert erg.block is None and erg.outcome.error == "vorlage"
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Brüche", "vorlage": True},
                                 aufruf.Umgebung(vorlage=_alt_voll()))
    # mitgeschickt: ebenso keine Vorlage
    assert erg.block is None and erg.outcome.error == "vorlage"


def test_ein_baum_v2_kommt_unveraendert_und_kaputtes_wird_none():
    baum = _voll()
    assert b.lesen(baum) is baum and baum_bau.fehler(baum) == []
    for kaputt in (None, "x", {}, {"knoten": "x"}, {"titel": "T", "knoten": [{"titel": "o"}]},
                   _alt_voll()):
        assert b.lesen(kaputt) is None
    tief: dict[str, Any] = {"key": "t", "title": "T"}
    for i in range(3000):
        tief = {"key": f"t{i}", "title": "T", "subcollections": [tief]}
    assert b.anzahl({"collection": [tief]}) == 3001                       # wirft nicht


# ── TV-5: das Widget bekommt den Baum v2 ────────────────────────────────────────────────────────

def test_das_widget_bekommt_den_baum_v2():
    baum = _voll()
    block = neuer_block(STRUKTURENTWURF, katalog.katalog()[STRUKTURENTWURF]["version"],
                        "abfragen", baum, "t")
    resp = ChatResponse(session_id="s", content="x", ui=UiInfo(ui_bloecke=[block]))
    [entwurf] = publikum.antwort_fuer(resp, intern=False).ui.ui_bloecke
    assert entwurf.daten == baum and b.ist_v2(entwurf.daten)
    [nachricht] = publikum.verlauf_fuer([{"role": "assistant", "content": "x", "debug": {
        "_ui_bloecke": [block.model_dump()]}}], intern=False)
    [gespeichert] = nachricht["ui"]["ui_bloecke"]
    assert gespeichert["daten"] == baum
    manifest = katalog.katalog()[STRUKTURENTWURF]
    assert manifest["version"] == 2
    assert katalog.daten_fehler(manifest, baum) == []             # gegen den Vertrag des Widgets


def test_ein_alter_block_im_verlauf_bleibt_wie_er_ist():
    """Nutzer 15.12. (TV-5): alte Entwürfe @1 werden nicht verarbeitet. Ein gespeicherter Block
    von vor TV-5 geht unverändert mit seiner alten Version 1 hinaus — das Widget kennt das Modul
    nur in Version 2 und zeigt dafür die Textfassung (``modul-darstellbar``), es stürzt nicht ab."""
    alt_block = {"block_id": "abcdef12", "modul": STRUKTURENTWURF, "version": 1, "art": "abfragen",
                 "daten": _alt_voll(), "text": "Entwurf als Text", "status": "offen"}
    [nachricht] = publikum.verlauf_fuer([{"role": "assistant", "content": "x", "debug": {
        "_ui_bloecke": [copy.deepcopy(alt_block)]}}], intern=False)
    [gespeichert] = nachricht["ui"]["ui_bloecke"]
    assert gespeichert["version"] == 1 and gespeichert["text"] == "Entwurf als Text"
    assert gespeichert["daten"] == alt_block["daten"]


def test_der_vorschlag_an_die_redaktion_ohne_chatbot_angaben():
    baum = redaktion.vorschlag(_voll())
    assert redaktion.vorschlag(_alt_voll()) is None          # TV-5: das alte Format nicht
    assert baum is not None and b.BOERDI not in baum["metadata"]["generation"]
    assert "a.pdf" not in str(baum) and "Plan.pdf" not in str(baum)
    assert baum["collection"][0]["contents"] == [{"id": "0", "nodeId": NODE, "confidence": 0.5}]


def test_der_rueckweg_der_redaktion_nimmt_den_baum_direkt():
    basis = _voll()
    vorschlag = redaktion.vorschlag(basis)
    vorschlag["collection"][1]["title"] = "Rechnen mit Brüchen"
    vorschlag["collection"][0]["contents"].append({"id": "99"})            # unbekannt
    ergebnis = redaktion.aus_redaktion(vorschlag, basis)
    assert ergebnis.daten is not None, ergebnis.fehler
    daten = ergebnis.daten
    assert b.ist_v2(daten) and baum_bau.fehler(daten) == []
    assert b.namen(daten) == {"0": "a.pdf", "1": "b.pdf"}                  # Namen aus dem Chat
    assert [r["id"] for r in daten["collection"][0]["contents"]] == ["0"]
    assert any("nicht bekannt" in h for h in ergebnis.hinweise)
    assert b.oben(daten)[1].titel == "Rechnen mit Brüchen"
    assert b.boerdi(daten)["knoten"]["k1"]["fundstelle"] == "Kap. 1"


# ── NV-10: wlo_create_collection_tree bekommt dieselben Argumente wie vor TV-3 ────────────────

#: Die Ausgabe von ``baum_aus_entwurf`` VOR TV-3 für denselben Entwurf (Fach „Mathematik“ bekannt).
_VOR_TV3: list[dict[str, Any]] = [
    {"title": "Grundlagen der Bruchrechnung", "description": "Was ein Bruch ist.",
     "discipline": "Mathematik", "educationalContext": "Primarstufe",
     "keywords": ["Bruch", "Nenner"],
     "children": [{"title": "Zähler", "discipline": "Mathematik",
                   "educationalContext": "Sekundarstufe I"}]},
    # das Freitext-Fach „Wirtschaftslehre XY“ kennt das Vokabular nicht — es reist nicht mit
    {"title": "Rechnen", "educationalContext": "Primarstufe"}]


def test_baum_aus_entwurf_wie_vor_tv3():
    gespeichert = _voll()
    faecher = faecher_im_entwurf(gespeichert) & {"Mathematik"}
    assert faecher == {"Mathematik"}
    # TV-8 (Review 3, C): die Stufen prüft der Aufrufer wie die Fächer (hier beide bekannt)
    stufen = stufen_im_entwurf(gespeichert)
    assert stufen == {"Primarstufe", "Sekundarstufe I"}
    assert baum_aus_entwurf(gespeichert, faecher=faecher, stufen=stufen) == _VOR_TV3


# ── Ein Vorgang mit gespeichertem Entwurf: öffnen, ändern, speichern ───────────────────────────

@pytest.fixture
def verfahren(monkeypatch):
    gesehen: dict[str, Any] = {}

    async def attrappe(anfrage, **_k):
        gesehen["anfrage"] = anfrage
        tree = copy.deepcopy(anfrage["current_tree"])
        tree["collection"].append({"key": "k-neu", "title": "Kürzen", "status": "new"})
        return {"metadata": {"title": tree["title"], "generation": {"frame": {}}},
                "collection": tree["collection"], "unassigned": [],
                "changes": [{"op": "add", "title": "Kürzen", "from": "feedback"}]}

    monkeypatch.setattr(treiber, "erzeuge_baum", attrappe)
    return gesehen


async def test_vorgang_mit_entwurf_oeffnen_aendern_speichern(verfahren):
    gespeichert = _voll()

    async def teile(name):
        return copy.deepcopy(gespeichert) if name == "draft" else None

    # öffnen + ändern: die Vorlage kommt aus dem Teil ``draft``
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Brüche", "vorlage": True,
                                                   "aendern": "ergänze Kürzen"},
                                 aufruf.Umgebung(teile=teile))
    assert erg.block is not None, erg.text
    daten = erg.block.daten
    assert b.ist_v2(daten) and baum_bau.fehler(daten) == []
    assert [p.titel for p in b.oben(daten)] == ["Grundlagen der Bruchrechnung", "Rechnen",
                                                 "Kürzen"]
    # Texte der Person gingen an kein Modell und sind wieder da; Chatbot-Angaben bleiben
    assert "Was ein Bruch ist." not in str(verfahren["anfrage"])
    assert b.oben(daten)[0].beschreibung == "Was ein Bruch ist."
    assert b.namen(daten)["0"] == "a.pdf" and b.quelle(daten) == "ordner"
    # speichern: die Antwort des Widgets (ein Baum v2 mit Merkern) wird als v2 gespeichert
    widget = {**daten, "uebernommen": True, "bearbeitet": False}
    from boerdi.ui_module import strukturentwurf_antwort as sa

    assert sa.grund(widget) is None
    geprueft = {"modul": STRUKTURENTWURF, "block_id": "b1", "daten": sa.normalisiert(widget)}
    [(name, typ, wert, zusammenfassung)] = arbeitsstand.teile_aus_antwort(geprueft)
    assert (name, typ) == ("draft", b.TYP) and b.ist_v2(wert) and "uebernommen" not in wert
    assert zusammenfassung.startswith("„Bruchrechnung“")


def test_node_ids_aus_dem_gespeicherten_entwurf(monkeypatch):
    """Die node_ids des zuletzt gespeicherten Entwurfs derselben Auswahl gelten weiter, die des
    Clients nie."""
    gespeichert = _voll()

    async def teil_wert(_s, _v, name):
        return copy.deepcopy(gespeichert) if name == "draft" else None

    monkeypatch.setattr(arbeitsstand.vorgaenge, "teil_wert", teil_wert)
    neu = _voll()
    neu["collection"][0]["contents"][0]["nodeId"] = "55555555-5555-5555-5555-555555555555"
    wert = asyncio.run(arbeitsstand._entwurf_mit_knoten(None, None, neu))
    assert b.ist_v2(wert) and wert["collection"][0]["contents"][0]["nodeId"] == NODE
