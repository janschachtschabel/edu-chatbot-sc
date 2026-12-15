"""Plan 2026-12-15, TV-3: die Blockdaten des Strukturentwurfs sind ein Baum v2.

- Der EINE Lese-Adapter (``themenbaum_v2.baum.lesen``) liest gespeicherte Entwürfe
  ``wlo.sammlungsstruktur@1`` verlustfrei für alles, was v2 und ``generation.boerdi`` tragen (NV-3).
- Der Übergang bis TV-5 (``strukturentwurf_uebergang``) gibt dem Widget das alte Format.
- ``wlo_create_collection_tree`` bekommt für denselben Baum dieselben Argumente wie vor TV-3
  (NV-10).
- Ein Vorgang mit gespeichertem altem Entwurf: öffnen, ändern, speichern → v2.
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
from boerdi.themenbaum_v2 import baum_bau, treiber, umwandlung
from boerdi.ui_module import aufruf, katalog
from boerdi.ui_module.namen import STRUKTURENTWURF
from boerdi.ui_module.strukturentwurf_bestand import baum_aus_entwurf, faecher_im_entwurf
from tests import _entwurf as _e
from tests._entwurf import alt

NODE = "0b3c1d2e-1111-2222-3333-444455556666"
WLO = "aaaa1111-0000-4000-8000-000000000001"


def _alt_voll() -> dict[str, Any]:
    """Ein gespeicherter Entwurf ``@1`` mit jedem Feld, das das alte Format kannte."""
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


def _ohne_leere_kinder(daten: dict[str, Any]) -> dict[str, Any]:
    aus = copy.deepcopy(daten)

    def gehe(knoten: list[dict[str, Any]]) -> None:
        for k in knoten:
            if k.get("kinder") == []:
                k.pop("kinder")
            gehe(k.get("kinder") or [])

    gehe(aus["knoten"])
    return aus


# ── Lese-Adapter (NV-3) ────────────────────────────────────────────────────────────────────────

def test_der_lese_adapter_ist_verlustfrei():
    gespeichert = _alt_voll()
    baum = b.lesen(gespeichert)
    assert b.ist_v2(baum) and baum_bau.fehler(baum) == []
    assert gespeichert == _alt_voll()                                   # Eingabe unverändert
    # zurück ins alte Format: alles wie im (vokabular-angeglichenen) Original
    assert _ohne_leere_kinder(_e.entwurf_aus_baum(baum)) == _ohne_leere_kinder(
        umwandlung.vokabular_angleichen(gespeichert))


def test_was_v2_nicht_traegt_steht_unter_boerdi():
    baum = b.lesen(_alt_voll())
    angaben = b.boerdi(baum)
    assert {f: angaben[f] for f in ("quelle", "quelle_block", "thema", "gekuerzt",
                                    "wurzel_wlo_id")} == {
        "quelle": "ordner", "quelle_block": "abcdef1234", "thema": "Brüche", "gekuerzt": True,
        "wurzel_wlo_id": WLO}
    assert angaben["inhalte"] == {"0": "a.pdf", "1": "b.pdf"}
    assert angaben["knoten"]["k1"] == {"fundstelle": "Kap. 1", "abschnitte": ["a1"]}
    # ein Fach ohne Vokabular bleibt Freitext; ``ausstehend`` am Punkt
    assert angaben["knoten"]["k2"] == {"ausstehend": True, "fach": "Wirtschaftslehre XY"}
    assert angaben["gelesen"][0]["name"] == "Plan.pdf" and angaben["uebernahme"]["zaehler"] == 2
    # v2 selbst: Kennungen, Kurztitel, Status, Vertrauen, Verweise mit nodeId
    k1 = baum["collection"][0]
    assert (k1["key"], k1["shorttitle"], k1["nodeId"], k1["status"], k1["confidence"]) == (
        "k1", "Grundlagen", NODE, "changed", 0.7)
    assert k1["contents"] == [{"id": "0", "nodeId": NODE, "confidence": 0.5}]
    assert baum["unassigned"][0]["id"] == "1"
    assert baum["metadata"]["version"] == "v3" and b.beschreibung(baum).startswith("Ein Entwurf")


def test_ein_baum_v2_kommt_unveraendert_und_kaputtes_wird_none():
    baum = b.lesen(_alt_voll())
    assert b.lesen(baum) is baum
    for kaputt in (None, "x", {}, {"knoten": "x"}, {"titel": "T", "knoten": [{"titel": "o"}]}):
        assert b.lesen(kaputt) is None
    tief: dict[str, Any] = {"id": "t", "titel": "T"}
    for i in range(3000):
        tief = {"id": f"t{i}", "titel": "T", "kinder": [tief]}
    assert b.lesen({"titel": "T", "knoten": [tief]}) is None              # wirft nicht


# ── TV-5: das Widget bekommt den Baum v2 ────────────────────────────────────────────────────────

def test_das_widget_bekommt_den_baum_v2():
    baum = b.lesen(_alt_voll())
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
    baum = redaktion.vorschlag(b.lesen(_alt_voll()))
    assert redaktion.vorschlag(_alt_voll()) is None          # TV-5: das alte Format nicht
    assert baum is not None and b.BOERDI not in baum["metadata"]["generation"]
    assert "a.pdf" not in str(baum) and "Plan.pdf" not in str(baum)
    assert baum["collection"][0]["contents"] == [{"id": "0", "nodeId": NODE, "confidence": 0.5}]


def test_der_rueckweg_der_redaktion_nimmt_den_baum_direkt():
    basis = b.lesen(_alt_voll())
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
    assert alt(daten)["knoten"][1]["titel"] == "Rechnen mit Brüchen"
    assert b.boerdi(daten)["knoten"]["k1"]["fundstelle"] == "Kap. 1"


# ── NV-10: wlo_create_collection_tree bekommt dieselben Argumente wie vor TV-3 ────────────────

#: Die Ausgabe von ``baum_aus_entwurf`` VOR TV-3 für ``_alt_voll()`` (Fach „Mathematik“ bekannt).
_VOR_TV3: list[dict[str, Any]] = [
    {"title": "Grundlagen der Bruchrechnung", "description": "Was ein Bruch ist.",
     "discipline": "Mathematik", "educationalContext": "Primarstufe",
     "keywords": ["Bruch", "Nenner"],
     "children": [{"title": "Zähler", "discipline": "Mathematik",
                   "educationalContext": "Sekundarstufe I"}]},
    # das Freitext-Fach „Wirtschaftslehre XY“ kennt das Vokabular nicht — es reist nicht mit
    {"title": "Rechnen", "educationalContext": "Primarstufe"}]


def test_baum_aus_entwurf_wie_vor_tv3():
    gespeichert = _alt_voll()
    faecher = faecher_im_entwurf(gespeichert) & {"Mathematik"}
    assert faecher == {"Mathematik"}
    aus_alt = baum_aus_entwurf(gespeichert, faecher=faecher)
    aus_v2 = baum_aus_entwurf(b.lesen(gespeichert), faecher=faecher)
    assert aus_alt == aus_v2 == _VOR_TV3


# ── Ein Vorgang mit gespeichertem altem Entwurf: öffnen, ändern, speichern → v2 ────────────────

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


async def test_vorgang_mit_altem_entwurf_oeffnen_aendern_speichern(verfahren):
    gespeichert = _alt_voll()

    async def teile(name):
        return copy.deepcopy(gespeichert) if name == "draft" else None

    # öffnen + ändern: die Vorlage kommt aus dem Teil ``draft`` (altes Format)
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
    # speichern: die Antwort des Widgets (bis TV-5 im alten Format) wird als v2 gespeichert
    widget = {**alt(daten), "uebernommen": True, "bearbeitet": False}
    from boerdi.ui_module import strukturentwurf_antwort as sa

    assert sa.grund(widget) is None
    geprueft = {"modul": STRUKTURENTWURF, "block_id": "b1", "daten": sa.normalisiert(widget)}
    [(name, typ, wert, zusammenfassung)] = arbeitsstand.teile_aus_antwort(geprueft)
    assert (name, typ) == ("draft", b.TYP) and b.ist_v2(wert) and "uebernommen" not in wert
    assert zusammenfassung.startswith("„Bruchrechnung“")


def test_node_ids_aus_einem_alten_gespeicherten_entwurf(monkeypatch):
    """Der zuletzt gespeicherte Entwurf derselben Auswahl ist noch im alten Format — seine
    node_ids gelten weiter (über den Lese-Adapter), die des Clients nie."""
    gespeichert = _alt_voll()

    async def teil_wert(_s, _v, name):
        return copy.deepcopy(gespeichert) if name == "draft" else None

    monkeypatch.setattr(arbeitsstand.vorgaenge, "teil_wert", teil_wert)
    neu = b.lesen(_alt_voll())
    neu["collection"][0]["contents"][0]["nodeId"] = "55555555-5555-5555-5555-555555555555"
    wert = asyncio.run(arbeitsstand._entwurf_mit_knoten(None, None, neu))
    assert b.ist_v2(wert) and wert["collection"][0]["contents"][0]["nodeId"] == NODE
