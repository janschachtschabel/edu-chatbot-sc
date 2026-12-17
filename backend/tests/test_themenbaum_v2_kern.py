"""Plan 2026-12-15, TE-1: Format v2, Vokabular, Prüfung, Bau. TV-6: die Umwandlung Entwurf ↔ v2
entfällt; der Baum wird direkt über ``baum_bau`` gebaut."""

from __future__ import annotations

import copy

from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, pruefung, vokabular
from boerdi.themenbaum_v2 import schema as v2

MATHE = "http://w3id.org/openeduhub/vocabs/discipline/380"
PRIMAR = "http://w3id.org/openeduhub/vocabs/educationalContext/grundschule"
SEK1 = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"
LEHRER = "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"
NODE = "0b3c1d2e-1111-2222-3333-444455556666"


def _baum() -> dict:
    """Ein Baum v2 mit Rahmen (Mathematik, Primarstufe); jeder Punkt trägt die wirksamen Werte."""
    rahmen = {"fach": [MATHE], "stufe": [PRIMAR]}
    kind = baum_bau.punkt("k1-1", "Zähler", uris={"fach": [MATHE], "stufe": [SEK1]})
    k1 = baum_bau.punkt("k1", "Grundlagen der Bruchrechnung", beschreibung="Was ein Bruch ist.",
                        schlagworte=["Bruch", "Nenner"], uris=rahmen, kinder=[kind],
                        contents=[{"id": "0", "nodeId": NODE, "confidence": 1.0}])
    k2 = baum_bau.punkt("k2", "Rechnen", uris=rahmen)
    return baum_bau.neuer_baum(
        "Bruchrechnung", [k1, k2], quelle="ordner", rahmen=rahmen,
        unassigned=[{"id": "1", "reason": "no_matching_node"}],
        angaben={"quelle_block": "abcdef1234", "inhalte": {"0": "a.pdf", "1": "b.pdf"}})


# --- Vokabular -------------------------------------------------------------------------------

def test_vokabular_kennt_uris_und_labels():
    assert vokabular.kennt("fach", MATHE)
    assert vokabular.kennt("stufe", "https://w3id.org/openeduhub/vocabs/educationalContext/grundschule/")
    assert not vokabular.kennt("stufe", "http://example.org/x")
    assert vokabular.uri_fuer("stufe", "primarstufe") == PRIMAR
    assert vokabular.uri_fuer("fach", "Mathematik") == MATHE
    assert vokabular.label("rolle", LEHRER) == "Lehrer/in"
    assert {"uri": PRIMAR, "label": "Primarstufe"} in vokabular.optionen("stufe")


# --- Bau ------------------------------------------------------------------------------------

def test_neuer_baum_traegt_rahmen_labels_und_schemaversion():
    baum = _baum()
    assert baum_bau.fehler(baum) == []
    oben = baum["collection"][0]
    assert oben["key"] == "k1" and oben["shorttitle"] == "Grundlagen der"
    assert b.rahmen(baum)["fach"] == [MATHE] and b.rahmen(baum)["stufe"] == [PRIMAR]
    assert baum["metadata"]["generation"]["frame"]["discipline_uri"] == [MATHE]
    assert baum["metadata"]["vocab_labels"][SEK1] == "Sekundarstufe I"
    assert baum["metadata"]["vocab_labels"][MATHE] == "Mathematik"
    assert baum["metadata"]["schema_version"] == "2.0"
    assert b.reste(baum) == [{"i": 1, "name": "b.pdf"}]


def test_kurztitel():
    assert baum_bau.kurztitel("Kurz") == "Kurz"
    assert baum_bau.kurztitel("Grundlagen der Bruchrechnung") == "Grundlagen der"
    assert baum_bau.kurztitel("Donaudampfschifffahrtsgesellschaft") == "Donaudampfschifffahr"


# --- Prüfung ---------------------------------------------------------------------------------

def _knoten(key: str, kinder: list | None = None, **mehr) -> dict:
    return {"key": key, "title": f"Punkt {key}", "subcollections": kinder or [], **mehr}


def test_form_fehler_weisen_ab():
    tief = _knoten("a", [_knoten("b", [_knoten("c", [_knoten("d", [_knoten("e")])])])])
    assert any("Ebene 5" in f for f in pruefung.pruefe({"collection": [tief]}).fehler)
    doppelt = {"collection": [_knoten("a"), _knoten("a")]}
    assert pruefung.pruefe(doppelt).fehler == ["Schlüssel „a“ kommt doppelt vor."]
    assert pruefung.pruefe({"collection": [_knoten("a b")]}).fehler
    zu_viele = {"collection": [_knoten("a", [_knoten(f"b{i}") for i in range(16)])]}
    assert any("16 Unterknoten" in f for f in pruefung.pruefe(zu_viele).fehler)
    assert pruefung.pruefe({"collection": []}).fehler == ["Der Baum hat keinen Knoten."]
    assert pruefung.pruefe([]).fehler
    assert pruefung.pruefe({"collection": [{"key": "a"}]}).fehler   # ohne Titel


def test_werte_werden_bereinigt_mit_hinweis():
    roh = {"collection": [_knoten("a", properties={
        "cm:description": ["x" * 400], "ccm:taxonid": [MATHE, "http://example.org/fach"],
        "ccm:educationalcontext": "https://w3id.org/openeduhub/vocabs/educationalContext/grundschule/",
        "ccm:fremd": ["1"]}, shorttitle="ein viel zu langer Kurztitel")]}
    ergebnis = pruefung.pruefe(roh)
    assert ergebnis.fehler == []
    k = ergebnis.baum.collection[0]
    assert k.properties.werte(v2.FACH) == [MATHE]
    assert k.properties.werte(v2.STUFE) == [PRIMAR]
    assert len(k.properties.erster(v2.BESCHREIBUNG)) == 300
    assert "ccm:fremd" not in k.properties.root
    assert len(k.shorttitle) <= 20
    assert len(ergebnis.hinweise) == 4


def test_pruefung_veraendert_die_eingabe_nicht():
    roh = {"collection": [_knoten("a", properties={"ccm:fremd": ["1"]})]}
    kopie = copy.deepcopy(roh)
    pruefung.pruefe(roh)
    assert roh == kopie


# --- Schema des Moduls -----------------------------------------------------------------------

def test_der_gepruefte_baum_passt_zum_modulschema():
    """TV-5: das Modul nimmt den Baum v2 direkt (keine Rückwandlung mehr)."""
    from boerdi.ui_module import katalog

    manifest = katalog.katalog()["ui_strukturentwurf"]
    baum = _baum()
    baum["collection"][0]["key"] = "k-grundlagen-der-bruchrechnung-und-weitere-wichtige-themen"
    baum["collection"][0]["origin"] = {"type": "document", "section": "1.2", "page": 3}
    baum["collection"][0]["confidence"] = 0.8
    baum["collection"][0]["status"] = "suggested"
    baum["collection"][0]["contents"][0]["confidence"] = 0.7
    aus = pruefung.pruefe(baum).baum.dump()
    assert katalog.daten_fehler(manifest, aus) == []
    antwort = {**aus, "uebernommen": True, "bearbeitet": True}
    assert katalog.antwort_fehler(manifest, antwort) == []


# --- Schreibform createCollectionTree --------------------------------------------------------

def test_collection_tree_body():
    from boerdi.themenbaum_v2.schreibform import collection_tree_body

    roh = _baum()
    roh["collection"][1]["nodeId"] = NODE                     # bestehende Sammlung
    baum = pruefung.pruefe(roh).baum
    rumpf = collection_tree_body(baum)
    assert rumpf["title"] == "Bruchrechnung"
    assert [c["title"] for c in rumpf["children"]] == ["Grundlagen der Bruchrechnung"]
    oben = rumpf["children"][0]
    assert oben["description"] == "Was ein Bruch ist."
    assert "cm:title" not in oben["properties"] and "cm:description" not in oben["properties"]
    assert oben["properties"]["ccm:taxonid"] == [MATHE]
    assert oben["properties"]["ccm:collectionshorttitle"] == ["Grundlagen der"]
    assert oben["children"][0]["properties"]["ccm:educationalcontext"] == [SEK1]


# ── Rahmen beim Rückweg (Doku Redaktion, 15.12.) ──────────────────────────────────────────────

_PHYSIK = "http://w3id.org/openeduhub/vocabs/discipline/460"
_CHEMIE = "http://w3id.org/openeduhub/vocabs/discipline/100"


def _mit_rahmen() -> dict:
    rahmen = {"fach": [_PHYSIK]}
    return baum_bau.neuer_baum("Optik", [
        baum_bau.punkt("a", "Licht", uris=rahmen),
        baum_bau.punkt("b", "Farben", uris={"fach": [_CHEMIE]})], quelle="ki", rahmen=rahmen)


def test_ein_neuer_rahmen_nimmt_die_punkte_mit_dem_alten_rahmenwert_mit():
    baum = _mit_rahmen()
    alter = b.rahmen(baum)
    neu = "http://w3id.org/openeduhub/vocabs/discipline/080"
    baum["metadata"]["generation"]["frame"]["discipline_uri"] = [neu]
    baum_bau.rahmen_folgen(baum, alter)
    a, f = b.oben(baum)
    assert b.rahmen(baum)["fach"] == [neu]
    assert a.uris("fach") == [neu]               # folgt dem neuen Rahmen
    assert f.uris("fach") == [_CHEMIE]           # ein eigener Wert bleibt


def test_ein_punkt_den_die_seite_selbst_aendert_behaelt_seinen_wert():
    baum = _mit_rahmen()
    alter = b.rahmen(baum)
    baum["collection"][0]["properties"]["ccm:taxonid"] = [_CHEMIE]
    baum_bau.rahmen_folgen(baum, alter)
    assert b.oben(baum)[0].uris("fach") == [_CHEMIE]
    assert b.rahmen(baum)["fach"] == [_PHYSIK]
