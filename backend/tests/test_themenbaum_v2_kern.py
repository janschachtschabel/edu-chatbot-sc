"""Plan 2026-12-15, TE-1: Format v2, Vokabular, Prüfung und Umwandlung Entwurf ↔ v2."""

from __future__ import annotations

import copy

from boerdi.themenbaum_v2 import pruefung, umwandlung, vokabular
from boerdi.themenbaum_v2 import schema as v2
from tests import _entwurf as _e

MATHE = "http://w3id.org/openeduhub/vocabs/discipline/380"
PRIMAR = "http://w3id.org/openeduhub/vocabs/educationalContext/grundschule"
SEK1 = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"
LEHRER = "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"
NODE = "0b3c1d2e-1111-2222-3333-444455556666"


def _entwurf() -> dict:
    return {
        "titel": "Bruchrechnung", "quelle": "ordner", "quelle_block": "abcdef1234",
        "fach": "Mathematik", "bildungsstufe": "Primarstufe",
        "knoten": [
            {"id": "k1", "titel": "Grundlagen der Bruchrechnung",
             "beschreibung": "Was ein Bruch ist.", "keywords": ["Bruch", "Nenner"],
             "inhalte": [{"i": 0, "name": "a.pdf", "node_id": NODE}],
             "kinder": [{"id": "k1-1", "titel": "Zähler", "bildungsstufe": "Sekundarstufe I",
                         "kinder": []}]},
            {"id": "k2", "titel": "Rechnen", "kinder": []},
        ],
        "nicht_zugeordnet": [{"i": 1, "name": "b.pdf"}],
    }


# --- Vokabular -------------------------------------------------------------------------------

def test_vokabular_kennt_uris_und_labels():
    assert vokabular.kennt("fach", MATHE)
    assert vokabular.kennt("stufe", "https://w3id.org/openeduhub/vocabs/educationalContext/grundschule/")
    assert not vokabular.kennt("stufe", "http://example.org/x")
    assert vokabular.uri_fuer("stufe", "primarstufe") == PRIMAR
    assert vokabular.uri_fuer("fach", "Mathematik") == MATHE
    assert vokabular.label("rolle", LEHRER) == "Lehrer/in"
    assert {"uri": PRIMAR, "label": "Primarstufe"} in vokabular.optionen("stufe")


# --- Umwandlung ------------------------------------------------------------------------------

def test_alter_entwurf_bekommt_rahmen_und_uris():
    daten = umwandlung.vokabular_angleichen(_entwurf())
    assert daten["rahmen"] == {"fach_uri": [MATHE], "stufe_uri": [PRIMAR]}
    assert daten["fach"] == "Mathematik" and daten["bildungsstufe"] == "Primarstufe"
    kind = daten["knoten"][0]["kinder"][0]
    assert kind["stufe_uri"] == [SEK1] and kind["bildungsstufe"] == "Sekundarstufe I"


def test_punktwert_gleich_rahmen_faellt_weg():
    daten = _entwurf()
    daten["knoten"][1]["fach_uri"] = [MATHE]
    daten["knoten"][1]["fach"] = "Mathematik"
    aus = umwandlung.vokabular_angleichen(daten)
    assert "fach_uri" not in aus["knoten"][1] and "fach" not in aus["knoten"][1]


def test_v2_traegt_wirksame_werte_wie_der_generator():
    baum = umwandlung.v2_aus_entwurf(umwandlung.vokabular_angleichen(_entwurf()))
    oben = baum["collection"][0]
    assert oben["key"] == "k1" and oben["shorttitle"] == "Grundlagen der"
    assert oben["properties"][v2.FACH] == [MATHE]
    assert oben["properties"][v2.STUFE] == [PRIMAR]
    assert oben["subcollections"][0]["properties"][v2.STUFE] == [SEK1]
    assert oben["contents"] == [{"id": "0", "nodeId": NODE, "confidence": 1.0}]
    assert baum["unassigned"] == [{"id": "1", "reason": "no_matching_node"}]
    assert baum["metadata"]["generation"]["frame"]["discipline_uri"] == [MATHE]
    assert baum["metadata"]["vocab_labels"][SEK1] == "Sekundarstufe I"
    assert baum["metadata"]["schema_version"] == "2.0"


def test_rundlauf_ist_verlustfrei():
    vorher = umwandlung.vokabular_angleichen(_entwurf())
    vorher["knoten"][0]["kurztitel"] = "Bruch-Basics"
    vorher["knoten"][0]["kinder"][0]["rolle_uri"] = [LEHRER]
    ergebnis = pruefung.pruefe(umwandlung.v2_aus_entwurf(vorher))
    assert ergebnis.fehler == [] and ergebnis.hinweise == []
    nachher = _e.entwurf_aus_v2(ergebnis.baum, basis=vorher)
    vorher.pop("version", None)
    nachher.pop("version", None)
    assert nachher == vorher


def test_inhalte_nur_aus_der_basis():
    basis = umwandlung.vokabular_angleichen(_entwurf())
    baum = umwandlung.v2_aus_entwurf(basis)
    baum["collection"][0]["contents"] = [
        {"id": "0", "nodeId": "ffffffff-ffff-ffff-ffff-ffffffffffff"},   # fremde node_id
        {"id": "7"}, {"id": "x"}]
    hinweise: list[str] = []
    aus = _e.entwurf_aus_v2(pruefung.pruefe(baum).baum, basis=basis, hinweise=hinweise)
    assert aus["knoten"][0]["inhalte"] == [{"i": 0, "name": "a.pdf", "node_id": NODE}]
    assert hinweise == ["2 Inhalte sind dem Chat nicht bekannt und wurden nicht übernommen."]


def test_herkunft_bleibt_aus_der_basis():
    basis = umwandlung.vokabular_angleichen(_entwurf())
    baum = umwandlung.v2_aus_entwurf(basis)
    baum["metadata"]["title"] = ""
    aus = _e.entwurf_aus_v2(pruefung.pruefe(baum).baum, basis=basis)
    assert aus["titel"] == "Bruchrechnung"
    assert aus["quelle"] == "ordner" and aus["quelle_block"] == "abcdef1234"


def test_kurztitel():
    assert umwandlung.kurztitel("Kurz") == "Kurz"
    assert umwandlung.kurztitel("Grundlagen der Bruchrechnung") == "Grundlagen der"
    assert umwandlung.kurztitel("Donaudampfschifffahrtsgesellschaft") == "Donaudampfschifffahr"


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
    assert any("16 Unterpunkte" in f for f in pruefung.pruefe(zu_viele).fehler)
    assert pruefung.pruefe({"collection": []}).fehler == ["Der Baum hat keinen Punkt."]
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
    basis = umwandlung.vokabular_angleichen(_entwurf())
    baum = umwandlung.v2_aus_entwurf(basis)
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

    basis = umwandlung.vokabular_angleichen(_entwurf())
    basis["knoten"][1]["wlo_id"] = NODE                       # bestehende Sammlung
    baum = pruefung.pruefe(umwandlung.v2_aus_entwurf(basis)).baum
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
    return {"titel": "Optik", "rahmen": {"fach_uri": [_PHYSIK]},
            "knoten": [{"id": "a", "titel": "Licht"},
                       {"id": "b", "titel": "Farben", "fach_uri": [_CHEMIE]}]}


def test_ein_neuer_rahmen_nimmt_die_punkte_mit_dem_alten_rahmenwert_mit():
    basis = umwandlung.vokabular_angleichen(_mit_rahmen())
    baum = umwandlung.v2_aus_entwurf(basis)
    assert baum["collection"][0]["properties"]["ccm:taxonid"] == [_PHYSIK]  # Hinweg: überall
    neu = "http://w3id.org/openeduhub/vocabs/discipline/080"
    baum["metadata"]["generation"]["frame"]["discipline_uri"] = [neu]
    aus = _e.entwurf_aus_v2(pruefung.pruefe(baum).baum, basis=basis)
    assert aus["rahmen"]["fach_uri"] == [neu]
    a, b = aus["knoten"]
    assert "fach_uri" not in a                   # folgt dem neuen Rahmen
    assert b["fach_uri"] == [_CHEMIE]            # ein eigener Wert bleibt


def test_ein_punkt_den_die_seite_selbst_aendert_behaelt_seinen_wert():
    basis = umwandlung.vokabular_angleichen(_mit_rahmen())
    baum = umwandlung.v2_aus_entwurf(basis)
    baum["collection"][0]["properties"]["ccm:taxonid"] = [_CHEMIE]
    aus = _e.entwurf_aus_v2(pruefung.pruefe(baum).baum, basis=basis)
    assert aus["knoten"][0]["fach_uri"] == [_CHEMIE]
    assert aus["rahmen"]["fach_uri"] == [_PHYSIK]
