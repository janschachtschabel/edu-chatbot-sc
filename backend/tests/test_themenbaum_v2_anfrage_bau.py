"""Plan 2026-12-15, TV-2 (NV-5…NV-8): eine Anfrage v2 aus allen Quellen von ``ui_strukturentwurf``.

Je Anwendungsfall und Kombination: welcher ``use_case`` führt, welche ``items``/``folders`` es
gibt, Grenzen mit Hinweis, Fundstellen. Durchläufe mit dem Verfahren nur über die Attrappe.
"""

from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from boerdi.services.ablauf.vorbelegung import umfang
from boerdi.themenbaum_v2 import anfrage_bau as ab
from boerdi.themenbaum_v2 import anfrage_quellen as aq
from boerdi.themenbaum_v2 import anfrage_vorlage as avl
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.themenbaum_v2 import fundstellen as fs
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2
from boerdi.themenbaum_v2.verfahren import erzeuge
from boerdi.themenbaum_v2.verfahren.lauf import MAX_KNOTEN
from boerdi.ui_module import strukturentwurf as se
from tests.helfer_themenbaum_verfahren import Attrappe, je_titel, plan, titel

N1 = "0b3c1d2e-1111-2222-3333-444455556666"
N2 = "0b3c1d2e-1111-2222-3333-777788889999"
N3 = "0b3c1d2e-1111-2222-3333-aaaabbbbcccc"
PHYSIK_URI = "http://w3id.org/openeduhub/vocabs/discipline/460"
LEHRPLAN = "# Lehrplan Physik\n\n## Optik\nLicht.\n\n## Mechanik\nKräfte.\n\n## Elektrik\nStrom.\n"


def _metadaten(*eintraege: dict) -> dict:
    return {"format": "wlo.metadaten@1", "titel": "x", "inhalte": list(eintraege), "fehlend": []}


def _m(i, node, titel, **mehr) -> dict:
    return {"node_id": node, "i": i, "rolle": "inhalt", "titel": titel, "beschreibung": "",
            "schlagworte": [], "faecher": [], "stufen": [], "arten": [], "lizenz": "", **mehr}


METADATEN = _metadaten(
    _m(0, N1, "Linsen im Alltag", beschreibung="Wie  Linsen\nbrechen.",
       schlagworte=["Linse", "Brechung"], faecher=["Physik"]),
    _m(1, N2, "Kraftpfeile"),
    {**_m(5, N3, "Lehrplan.pdf"), "rolle": "struktur"},          # reine Gliederung: kein Material
)
STRUKTUR = {"block_id": "b1", "struktur": {"name": "Auswahl", "kinder": [
    {"name": "01_Optik", "dateiliste": [{"i": 0, "name": "linsen.pdf", "rolle": "inhalt"}],
     "kinder": [{"name": "1.2 Linsen_und_Spiegel",
                 "dateiliste": [{"i": 2, "name": "spiegel.pdf", "rolle": "beides"},
                                {"i": 3, "name": "notiz.txt", "rolle": "ignoriert"}]}]},
    {"name": "02_Mechanik", "dateiliste": [{"i": 1, "name": "kraft.pdf", "rolle": "inhalt"}]},
]}}
ABLAGE = {"inhalte": [{"stand": "stored", "i": 2, "node_id": N3}]}
DOKUMENT = SimpleNamespace(markdown=LEHRPLAN, name="Lehrplan  Physik", abschnitte=[])
_PHYSIK = {"fach": [PHYSIK_URI]}
#: TV-6: die Vorlage ist ein Baum v2 (Rahmen Physik, ein Material an „Licht“).
VORLAGE = baum_bau.neuer_baum("Optik", [
    baum_bau.punkt("k1", "Licht", uris=_PHYSIK,
                   contents=[{"id": "0", "nodeId": N1, "confidence": 1.0}],
                   kinder=[baum_bau.punkt("k1-1", "Quellen", uris=_PHYSIK)]),
    baum_bau.punkt("k2", "Farben", uris=_PHYSIK)],
    quelle="ki", rahmen=_PHYSIK, angaben={"thema": "Optik", "inhalte": {"0": "a.pdf"}})


def _vorlage(quelle: str = "ki") -> dict:
    neu = copy.deepcopy(VORLAGE)
    b.boerdi_schreiben(neu)["quelle"] = quelle
    return neu


def _bau(**mehr) -> ab.Gebaut:
    gebaut = ab.anfrage_v2(ab.Eingaben(**{"thema": "Physik", **mehr}))
    if gebaut.anfrage is not None:
        AnfrageV2.model_validate(gebaut.anfrage)               # das Format hält
    return gebaut


def _items(anfrage: dict) -> dict[str, dict]:
    return {i["id"]: i for i in anfrage.get("items") or []}


# ── Thema ─────────────────────────────────────────────────────────────────────────────────────

def test_nur_thema():
    g = _bau(fach="Physik", bildungsstufe="Sekundarstufe I", anzahl_oben=8, tiefe=3,
             hinweise="  nur   Grundlagen ")
    a = g.anfrage
    assert a["mode"] == "create" and a["use_case"] == "topic" and a["topic"] == "Physik"
    assert a["frame"]["discipline_uri"] == [PHYSIK_URI]
    assert a["frame"]["educational_context_uri"]
    assert a["shape"] == {"depth": 3, "main_topics": {"max": 8}}
    assert a["hints"] == {"description_length": 40, "context": "nur Grundlagen"}
    assert a["options"] == {"assign_contents": False} and "items" not in a
    assert g.hinweise == [] and g.inhalte == {}


def test_ohne_angaben_keine_form_und_leerer_rahmen():
    a = _bau().anfrage
    assert "shape" not in a and not any(a["frame"].values())


def test_rahmen_nur_aus_vokabularwerten():
    """TV-6: Fach/Stufe gehen über ihre Normalform als URI in den Rahmen (früher über
    ``umwandlung.rahmen``); ein Wert ohne URI im Vokabular geht nicht hinaus."""
    a = _bau(fach="Physik", bildungsstufe="Sek I").anfrage
    assert a["frame"]["discipline_uri"] == [PHYSIK_URI]
    assert a["frame"]["educational_context_uri"] == [
        "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"]
    frei = _bau(fach="Quantenkochen", bildungsstufe="Klasse 7 bis Mond").anfrage
    assert frei["frame"]["discipline_uri"] == [] and frei["frame"]["educational_context_uri"] == []


def test_form_wird_in_die_grenzen_gelegt():
    a = _bau(tiefe=9, anzahl_oben=50).anfrage
    assert a["shape"] == {"depth": 4, "main_topics": {"max": 20},
                          "children": {"min": 2, "max": 3}}   # vier Ebenen: schmaler je Knoten
    assert _bau(tiefe=0, anzahl_oben=0).anfrage["shape"] == {"depth": 1, "main_topics": {"max": 1}}


def test_sehr_ausfuehrlich_bleibt_unter_dem_deckel():
    """Vier Ebenen aus dem Ablauf (``vorbelegung``): auch die volle Breite passt unter 250."""
    tiefe, oben = umfang("Sehr ausführlich")
    form = _bau(tiefe=tiefe, anzahl_oben=oben).anfrage["shape"]
    breit = form["children"]["max"]
    assert sum(form["main_topics"]["max"] * breit ** e for e in range(form["depth"])) <= MAX_KNOTEN


def test_ohne_thema_kein_thema_baum():
    assert _bau(thema="   ").grund == "argumente"


def test_langes_thema_und_lange_hinweise_gekuerzt():
    g = _bau(thema="x " * 1500, hinweise="h" * 2500)
    assert len(g.anfrage["topic"]) <= avl.THEMA_ZEICHEN
    assert len(g.anfrage["hints"]["context"]) == ab.KONTEXT_ZEICHEN
    assert any("gekürzt" in h for h in g.hinweise)


async def test_thema_durchlauf_mit_dem_verfahren():
    p = plan(*[(t, [f"{t} {i}" for i in range(3)]) for t in ("Optik", "Mechanik", "Wärme",
                                                               "Elektrik", "Akustik")])
    r = await erzeuge(_bau(tiefe=2, anzahl_oben=5).anfrage, llm=Attrappe(plan_structure=p))
    assert titel(r)[0] == "Optik"


# ── Dokument ──────────────────────────────────────────────────────────────────────────────────

def test_dokument_fuehrt_und_geht_als_volltext():
    g = _bau(dokument=DOKUMENT, anzahl_oben=8, tiefe=2)
    a = g.anfrage
    assert a["use_case"] == "document" and a["mode"] == "create"
    doc = _items(a)[aq.ITEM_ID]
    assert doc == {"id": "dokument", "use": ["structure"],
                   "properties": {"cm:title": ["Lehrplan Physik"]},
                   "fulltext": {"format": "markdown", "text": LEHRPLAN}}
    assert a["shape"] == {"depth": 2}                    # je Ordnungselement ein Punkt
    assert a["options"] == {"assign_contents": False}


def test_dokument_ohne_text():
    assert _bau(dokument=SimpleNamespace(markdown="  \n", name="x")).grund == "kein_dokument"


def test_dokument_mit_materialien_derselben_auswahl():
    g = _bau(dokument=DOKUMENT, metadaten=METADATEN)
    items = _items(g.anfrage)
    assert set(items) == {"dokument", "0", "1"}          # die reine Gliederung (5) nicht
    linsen = items["0"]
    assert linsen["use"] == ["content"] and linsen["nodeId"] == N1
    assert linsen["properties"]["cm:title"] == ["Linsen im Alltag"]
    assert linsen["properties"]["cm:description"] == ["Wie Linsen brechen."]
    assert linsen["properties"]["cclom:general_keyword"] == ["Linse", "Brechung"]
    assert linsen["properties"]["ccm:taxonid"] == [PHYSIK_URI]
    assert g.anfrage["options"] == {"assign_contents": True}
    assert g.inhalte == {"0": {"i": 0, "name": "Linsen im Alltag", "node_id": N1},
                         "1": {"i": 1, "name": "Kraftpfeile", "node_id": N2}}


def test_einsortieren_aus():
    a = _bau(dokument=DOKUMENT, metadaten=METADATEN, einsortieren=False).anfrage
    assert a["options"] == {"assign_contents": False}


def test_dokument_und_ordner_beides():
    g = _bau(dokument=DOKUMENT, metadaten=METADATEN, struktur=STRUKTUR, ablage=ABLAGE)
    a = g.anfrage
    assert a["use_case"] == "document"
    assert a["folders"] == [
        {"title": "Optik", "items": ["0"], "subcollections": [
            {"title": "Linsen und Spiegel", "items": ["2"], "subcollections": []}]},
        {"title": "Mechanik", "items": ["1"], "subcollections": []}]
    spiegel = _items(a)["2"]           # nur aus dem Ordner: Dateiname, nodeId aus der Ablage
    assert spiegel["properties"]["cm:title"] == ["spiegel.pdf"] and spiegel["nodeId"] == N3
    assert "3" not in _items(a)                          # ignorierte Datei
    assert g.inhalte["2"] == {"i": 2, "name": "spiegel.pdf", "node_id": N3}


async def test_dokument_durchlauf_und_ids_kommen_als_nummern_zurueck():
    g = _bau(dokument=DOKUMENT, metadaten=METADATEN)
    mapping = {"order": "Themenfelder", "levels": ["Feld"], "description": "Aus dem Lehrplan.",
               "nodes": [{"title": t, "shorttitle": t, "section_ids": [s]}
                         for t, s in (("Optik", "dokument:s2"), ("Mechanik", "dokument:s3"),
                                      ("Elektrik", "dokument:s4"))]}
    r = await erzeuge(g.anfrage, llm=Attrappe(map_outline=mapping))
    assert [k["title"] for k in r["collection"]] == ["Optik", "Mechanik", "Elektrik"]
    stellen = fs.fundstellen(r)
    assert stellen["k-optik"] == "Optik" and stellen["k-mechanik"] == "Mechanik"
    eingeordnet = {r["id"] for p in b.punkte(r) for r in p.verweise}
    assert eingeordnet == {"0", "1"}
    assert {g.inhalte[i]["name"] for i in eingeordnet} == {"Linsen im Alltag", "Kraftpfeile"}


def test_ueberlanges_dokument_gekuerzt(monkeypatch):
    # TV-4b (Nutzer 15.12.): die Grenze je Gliederungsdokument (300 000) statt 2 000 000
    monkeypatch.setattr(aq, "GLIEDERUNG_MAX_ZEICHEN", 30)
    g = _bau(dokument=SimpleNamespace(markdown=LEHRPLAN, name="x"))
    assert len(_items(g.anfrage)["dokument"]["fulltext"]["text"]) == 30
    assert any("gekürzt" in h for h in g.hinweise)


# ── Ordner und Inhalte ────────────────────────────────────────────────────────────────────────

def test_nur_ordner_fuehren():
    a = _bau(struktur=STRUKTUR, ablage=ABLAGE).anfrage
    assert a["use_case"] == "folders" and a["folders"][0]["title"] == "Optik"
    assert "use" not in _items(a)["0"]                     # Inhalt (Ordnerzuordnung zählt)


async def test_ordner_durchlauf():
    a = _bau(struktur=STRUKTUR, ablage=ABLAGE).anfrage
    r = await erzeuge(a, llm=Attrappe())
    assert titel(r) == ["Optik", "Linsen und Spiegel", "Mechanik"]
    assert je_titel(r)["Linsen und Spiegel"]["contents"][0]["id"] == "2"


def test_ordner_ohne_unterordner_sind_nur_ein_behaelter():
    leer = {"struktur": {"name": "Auswahl", "kinder": []}}
    assert _bau(struktur=leer).anfrage["use_case"] == "topic"


def test_ordner_ueber_der_grenze(monkeypatch):
    monkeypatch.setattr(aq, "MAX_EINGABE_KNOTEN", 2)
    g = _bau(struktur=STRUKTUR)
    assert len(g.anfrage["folders"]) == 1                  # Optik + Linsen, Mechanik fällt weg
    assert g.anfrage["folders"][0]["subcollections"][0]["title"] == "Linsen und Spiegel"
    assert any("1 Ordner" in h for h in g.hinweise)
    assert "1" in _items(g.anfrage)                        # die Datei bleibt (nur ohne Ordner)


def test_aus_inhalten_fuehrt_und_ordner_sind_nur_pfad():
    g = _bau(aus_inhalten=True, metadaten=METADATEN, struktur=STRUKTUR)
    a = g.anfrage
    assert a["use_case"] == "contents" and "folders" not in a
    items = _items(a)
    assert "use" not in items["0"] and items["0"]["path"] == "Optik"
    assert items["2"]["path"] == "Optik/Linsen und Spiegel"
    assert a["options"] == {"assign_contents": True}


def test_aus_inhalten_ohne_materialien():
    assert _bau(aus_inhalten=True).grund == "keine_inhalte"
    nur_gliederung = _metadaten({**_m(5, N3, "Lehrplan.pdf"), "rolle": "struktur"})
    assert _bau(aus_inhalten=True, metadaten=nur_gliederung).grund == "keine_inhalte"
    assert _bau(aus_inhalten=True, metadaten={"format": "anderes"}).grund == "keine_inhalte"


def test_materialien_ohne_flag_ergeben_contents():
    assert _bau(metadaten=METADATEN).anfrage["use_case"] == "contents"


def test_materialien_ohne_nummer_bekommen_eine_hinter_der_hoechsten():
    teil = _metadaten(_m(4, N1, "A"), {**_m(None, N2, "B")}, {**_m(None, N3, "C")})
    g = _bau(aus_inhalten=True, metadaten=teil)
    assert list(g.inhalte) == ["4", "5", "6"] and g.inhalte["6"]["name"] == "C"


def test_mehr_als_500_materialien_gekuerzt():
    teil = _metadaten(*[_m(i, None, f"M{i}") for i in range(520)])
    g = _bau(dokument=DOKUMENT, metadaten=teil)
    assert len(g.anfrage["items"]) == 500 and len(g.inhalte) == 499
    assert any("nur 499" in h for h in g.hinweise)


def test_ohne_titel_ein_ersatzname():
    g = _bau(metadaten=_metadaten(_m(3, N1, "  ")))
    assert g.inhalte["3"]["name"] == "Material 3"


# ── Vorlage: vertiefen, ändern, ergänzen ──────────────────────────────────────────────────────

def test_vertiefen_mit_titeln():
    g = _bau(vorlage=VORLAGE, vertiefen=("farben", "Gibt es nicht"))
    a = g.anfrage
    assert a["mode"] == "refine" and a["use_case"] == "topic"
    assert [k["key"] for k in a["current_tree"]["collection"]] == ["k1", "k2"]
    assert a["current_tree"]["title"] == "Optik"
    assert a["feedback"] == {"text": f"{avl.VERTIEFEN}k2: Farben"}
    assert any("1 der genannten" in h for h in g.hinweise)
    assert a["frame"]["discipline_uri"] == [PHYSIK_URI]   # Rahmen der Vorlage


def test_vertiefen_ohne_titel_nimmt_die_blaetter_oberhalb_der_tiefe():
    assert _bau(vorlage=VORLAGE).anfrage["feedback"]["text"].endswith("k2: Farben")
    tief = _bau(vorlage=VORLAGE, tiefe=3).anfrage["feedback"]["text"]
    assert "k1-1: Quellen" in tief and "k2: Farben" in tief and "k1:" not in tief


def test_nichts_zu_vertiefen():
    assert _bau(vorlage=VORLAGE, vertiefen=("Unbekannt",)).grund == "nichts_zu_vertiefen"
    flach = _vorlage()
    flach["collection"] = [baum_bau.punkt("k1", "Licht", uris=_PHYSIK)]
    assert _bau(vorlage=flach, tiefe=1).grund == "nichts_zu_vertiefen"


def test_vorlage_behaelt_die_inhalte_als_nummern():
    a = _bau(vorlage=VORLAGE).anfrage
    assert a["current_tree"]["collection"][0]["contents"] == [
        {"id": "0", "nodeId": N1, "confidence": 1.0}]


def test_aendern():
    a = _bau(vorlage=VORLAGE, aendern="  lege  A und B zusammen ").anfrage
    assert a["feedback"] == {"text": "lege A und B zusammen"}
    assert a["options"] == {"assign_contents": False}


def test_ergaenzen_aus_dem_dokument():
    ordner = _vorlage("ordner")
    a = _bau(vorlage=ordner, dokument=DOKUMENT, vertiefen=("Farben",)).anfrage
    assert a["mode"] == "refine" and a["use_case"] == "document"
    assert a["feedback"]["text"].startswith(avl.ERGAENZEN) and "k2: Farben" in a["feedback"]["text"]
    assert _items(a)["dokument"]["use"] == ["structure"]


def test_vorlage_aus_ordnern_bleibt_folders():
    assert _bau(vorlage=_vorlage("ordner")).anfrage["use_case"] == "folders"


def test_vorlage_mit_materialien_sortiert_ein():
    a = _bau(vorlage=VORLAGE, metadaten=METADATEN).anfrage
    assert _items(a)["1"]["use"] == ["content"] and a["options"] == {"assign_contents": True}


def test_vorlage_als_baum_v2():
    a = _bau(vorlage=_vorlage(), vertiefen=("Farben",)).anfrage
    assert [k["key"] for k in a["current_tree"]["collection"]] == ["k1", "k2"]
    assert a["current_tree"]["generation"]["frame"]["discipline_uri"] == [PHYSIK_URI]


def test_unpassende_generation_faellt_mit_hinweis_weg():
    baum = _vorlage()
    baum["metadata"]["generation"] = {"mode": "quatsch"}
    g = _bau(vorlage=baum, vertiefen=("Farben",))
    assert "generation" not in g.anfrage["current_tree"] and g.hinweise


async def test_vertiefen_durchlauf():
    deutung = {"changes": [{"op": "add", "title": "Spektrum", "parent": "k2"}], "questions": []}
    r = await erzeuge(_bau(vorlage=VORLAGE, vertiefen=("Farben",)).anfrage,
                      llm=Attrappe(interpret_feedback=deutung))
    assert "Spektrum" in titel(r)


# ── Fundstellen ───────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(("origin", "stelle"), [
    ({"type": "document", "section": "Optik", "page": 3}, "Optik (S. 3)"),
    ({"type": "document", "section": " Optik\n "}, "Optik"),
    ({"type": "document", "page": 0}, "S. 0"),
    ({"type": "document"}, None),
    ({"type": "folder", "section": "x"}, None),
    ({"type": "document", "page": True}, None),
    (None, None), ("kaputt", None),
])
def test_fundstelle(origin, stelle):
    assert fs.fundstelle(origin) == stelle


def test_fundstelle_gekuerzt():
    assert len(fs.fundstelle({"type": "document", "section": "x" * 500, "page": 2})) == (
        se.TITEL_ZEICHEN)


def test_fundstellen_im_ganzen_baum_und_ohne_gleiche_oben():
    doc = {"type": "document"}
    r = {"collection": [
        {"key": "a", "origin": {**doc, "section": "Teil 1"}, "subcollections": [
            {"key": "a1", "origin": {**doc, "section": "1.1", "page": 4}}]},
        {"key": "b", "origin": {**doc, "section": "Teil 1"}}, "kein knoten"]}
    assert fs.fundstellen(r) == {"a1": "1.1 (S. 4)"}
    r["collection"][1]["origin"]["section"] = "Teil 2"
    assert fs.fundstellen(r) == {"a": "Teil 1", "a1": "1.1 (S. 4)", "b": "Teil 2"}


@pytest.mark.parametrize("antwort", [{}, {"collection": "x"}, [], None])
def test_fundstellen_ohne_baum(antwort):
    assert fs.fundstellen(antwort) == {}
