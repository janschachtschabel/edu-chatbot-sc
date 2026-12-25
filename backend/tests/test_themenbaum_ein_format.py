"""EF-B (Plan 2026-12-25): Anzeigebaum und Entwurf nutzen ein Datenformat, den Baum v2.

``ui_themenbaum`` (``themenbaum.daten_aus``, ``gesperrt_daten``) liefert ``wlo.themenbaum@2``; was
nur der Chatbot braucht (Anzahl, Adresse, „es gibt mehr“, nicht lesbar), steht je Schlüssel unter
``metadata.generation.boerdi.knoten``. Die Anzahl gilt nur, solange der Punkt dieselbe Sammlung
meint (EF-7).
"""

from __future__ import annotations

import copy
import json
from typing import Any

import pytest

from boerdi.services import strukturentwurf_redaktion as redaktion
from boerdi.services.strukturentwurf_v2_ergebnis import aus_verfahren
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, pruefung
from boerdi.ui_module import katalog, themenbaum
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.namen import STRUKTURENTWURF, THEMENBAUM
from boerdi.ui_module.strukturentwurf_bestand import aus_bestand, mit_kennungen
from tests.helfer_baum import gueltig, kurzform, punkt

_URL = "https://wirlernenonline.de/sammlung/x"


def _uuid(n: int) -> str:
    return f"bbbb2222-0000-4000-8000-{n:012d}"


WURZEL = _uuid(0)


def _roh(n: int, titel: str, **mehr: Any) -> dict[str, Any]:
    return {"nodeId": _uuid(n), "title": titel, "url": _URL, **mehr}


def _payload(oben: int, kinder: int, **mehr: Any) -> dict[str, Any]:
    return {"parent": WURZEL, "results": [
        _roh(1 + i * 100, f"T{i}", contentsCount=i, hasMoreChildren=i % 2 == 0,
             **({"childrenUnread": True} if i == 3 else {}),
             children=[_roh(2 + i * 100 + j, f"T{i}.{j}", contentsCount=j,
                            **({"childrenRefused": True} if j == 1 else {}))
                       for j in range(kinder)])
        for i in range(oben)], **mehr}


def _fehler(modul: str, daten: Any) -> list[str]:
    return katalog.daten_fehler(katalog.katalog()[modul], daten)


# ── Nachweis 1: der Anzeigebaum ist auch ein gültiger Entwurf ─────────────────────────────────

@pytest.mark.parametrize(("oben", "kinder"), [(1, 0), (3, 2), (22, 10), (31, 7), (25, 9)])
def test_jeder_anzeigebaum_besteht_auch_den_vertrag_des_entwurfs(oben, kinder):
    daten = themenbaum.daten_aus(_payload(oben, kinder), "Physik")
    assert b.anzahl(daten) == min(oben, 30) * (kinder + 1) <= se.HOECHSTENS_KNOTEN
    assert _fehler(THEMENBAUM, daten) == []
    assert _fehler(STRUKTURENTWURF, daten) == []
    assert baum_bau.fehler(daten) == []


def test_der_groesste_anzeigebaum_scheitert_am_entwurf_nur_an_der_zahl_der_punkte():
    """EF-8: 30 × 10 = 330 Punkte zeigt der Baum; die 250 des Entwurfs gelten beim Umwandeln."""
    daten = themenbaum.daten_aus(_payload(30, 10), "Physik")
    assert b.anzahl(daten) == 330 and _fehler(THEMENBAUM, daten) == []
    assert baum_bau.fehler(daten) == ["330 Knoten, höchstens 250"]
    [abweichung] = _fehler(STRUKTURENTWURF, daten)
    assert "knoten" in abweichung


def test_die_schluessel_sind_die_des_entwurfs():
    payload = _payload(3, 2)
    baum, entwurf = themenbaum.daten_aus(payload, "Physik"), aus_bestand(payload, "Physik")
    assert [(p.key, p.titel, p.node_id) for p in b.punkte(baum)] == [
        (p.key, p.titel, p.node_id) for p in b.punkte(entwurf)]


def test_ohne_angaben_keine_leeren_felder():
    """EF-1: der Baum läuft mit jeder Antwort und im Verlauf mit."""
    daten = themenbaum.daten_aus({"results": [{"nodeId": _uuid(1), "title": "Optik"}]}, "")
    boerdi = daten["metadata"]["generation"]["boerdi"]
    boerdi.pop("entwurf_moeglich", None)
    assert daten == {"metadata": {"title": "", "generation": {"boerdi": {"quelle": "wlo"}}},
                     "collection": [{"key": "k1", "title": "Optik", "nodeId": _uuid(1)}]}


def test_der_gesperrte_zweig_ist_ein_leerer_baum_v2():
    daten = themenbaum.gesperrt_daten()
    assert daten == {"metadata": {"title": "", "generation": {
        "boerdi": {"quelle": "wlo", "nicht_lesbar": "gesperrt"}}}, "collection": []}
    assert _fehler(THEMENBAUM, daten) == []


# ── Nachweis 2: bisherige Bäume v2 bleiben gültig ─────────────────────────────────────────────

def test_bisherige_entwuerfe_bestehen_unveraendert():
    manifest = katalog.katalog()[STRUKTURENTWURF]
    assert manifest["version"] == 2
    alte = [bsp["daten"] for bsp in manifest["beispiele"]]
    alte.append(kurzform({"titel": "Optik", "quelle": "dokument", "knoten": [
        {"id": "k1", "titel": "Licht", "fundstelle": "Kap. 1", "abschnitte": ["a1"],
         "fach": "Wirtschaftslehre XY", "wlo_id": _uuid(1)}]}))
    for daten in alte:
        assert _fehler(STRUKTURENTWURF, daten) == [] and baum_bau.fehler(daten) == []


# ── Nachweise 3 und 4: die Anzahl ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("bauen", [themenbaum.daten_aus, aus_bestand])
@pytest.mark.parametrize(("felder", "erwartet"), [
    ({"contentsCount": 70}, 70), ({"contentsCount": 0}, 0),
    ({}, None), ({"contentsCount": None}, None), ({"contentsCount": True}, None),
    ({"contentsCount": -1}, None), ({"contentsCount": 7.0}, None), ({"contentsCount": "7"}, None),
    # EF-5: ``fileCount`` zählt nur direkt Liegendes — zwei Bedeutungen in einem Feld wären falsch
    ({"fileCount": 8}, None), ({"fileCount": 8, "contentsCount": 70}, 70),
])
def test_die_anzahl_kommt_nur_aus_contents_count(bauen, felder, erwartet):
    daten = bauen({"results": [_roh(1, "Akustik", children=[_roh(2, "Schall", **felder)],
                                    **felder)]}, "Physik")
    for key in ("k1", "k1-1"):
        angaben = punkt(daten, key).extras
        assert angaben.get("inhalte_anzahl") == erwartet
        assert ("inhalte_anzahl" in angaben) is (erwartet is not None)
    assert _fehler(STRUKTURENTWURF, daten) == []


def test_ohne_eine_anzahl_traegt_der_entwurf_keine_leere_tabelle():
    assert "knoten" not in b.boerdi(aus_bestand({"results": [_roh(1, "Akustik")]}, "Physik"))


def test_die_ki_sieht_die_anzahl_nicht_und_die_kompaktfassung_waechst_nicht():
    mit, ohne = _payload(5, 3), _payload(5, 3)
    for k in ohne["results"]:
        for x in (k, *k["children"]):
            del x["contentsCount"]
    a, o = aus_bestand(mit, "Physik"), aus_bestand(ohne, "Physik")
    # ohne Zahlen bleibt nur ``nicht_lesbar`` (Review 25.12.2026) — auch das sieht die KI nicht
    assert b.boerdi(a)["knoten"]["k1"] == {"inhalte_anzahl": 0}
    assert all(set(x) == {"nicht_lesbar"} for x in b.boerdi(o)["knoten"].values())
    for fassung in (st.kompakt, st.textfassung, st.quittung):
        assert fassung(a) == fassung(o)


# ── EF-7: die Angaben gelten nur für dieselbe Sammlung ────────────────────────────────────────

_ALLES = {"inhalte_anzahl": 70, "url": _URL, "mehr": True, "nicht_lesbar": "ausfall"}


def _entwurf() -> dict[str, Any]:
    daten = kurzform({"titel": "Physik", "quelle": "wlo", "wurzel_wlo_id": WURZEL,
                      "wurzel_url": _URL, "wurzel_mehr": True, "knoten": [
                          {"id": "k1", "titel": "Akustik", "wlo_id": _uuid(1),
                           "fundstelle": "S. 1"},
                          {"id": "k2", "titel": "Optik", "wlo_id": _uuid(2)},
                          {"id": "k3", "titel": "Wärme", "wlo_id": _uuid(3)}]})
    for key in ("k1", "k2", "k3"):
        for feld, wert in _ALLES.items():
            baum_bau.knoten_extra(daten, key, feld, wert)
    assert _fehler(STRUKTURENTWURF, daten) == []
    return gueltig(daten)


def test_nach_dem_anlegen_fallen_die_angaben_der_quelle_weg():
    entwurf = _entwurf()
    vorher = copy.deepcopy(entwurf)
    neu = mit_kennungen(entwurf, {"nodes": [
        {"path": "Akustik", "nodeId": _uuid(9), "status": "created"}]})
    assert punkt(neu, "k1").node_id == _uuid(9)
    assert b.boerdi(neu) == {"quelle": "wlo", "knoten": {"k1": {"fundstelle": "S. 1"}}}
    assert entwurf == vorher                                       # Eingabe unverändert


def _geaendert(basis: dict[str, Any]) -> dict[str, Any]:
    """Was zurückkommt: k1 umbenannt (dieselbe Sammlung), k2 eine andere, k3 keine Sammlung; dazu
    ein Punkt unter neuem Schlüssel, der die Sammlung von k3 meint."""
    baum = redaktion.vorschlag(basis)
    k1, k2, k3 = baum["collection"]
    k1["title"], k2["nodeId"] = "Schall", _uuid(8)
    k3.pop("nodeId")
    baum["collection"].append({**copy.deepcopy(k3), "key": "neu", "nodeId": _uuid(3)})
    return baum


def _pruefe_angaben(daten: dict[str, Any]) -> None:
    assert _fehler(STRUKTURENTWURF, daten) == []
    assert punkt(daten, "k1").extras == {**_ALLES, "fundstelle": "S. 1"}
    assert punkt(daten, "k2").extras == {} and punkt(daten, "k3").extras == {}
    assert punkt(daten, "neu").extras == _ALLES


def test_rueckweg_der_redaktion_behaelt_die_anzahl_nur_an_derselben_sammlung():
    basis = _entwurf()
    ergebnis = redaktion.aus_redaktion(_geaendert(basis), basis)
    assert ergebnis.daten is not None, ergebnis.fehler
    _pruefe_angaben(ergebnis.daten)


def test_verfeinern_behaelt_die_anzahl_nur_an_derselben_sammlung():
    basis = _entwurf()
    geprueft = pruefung.pruefe(_geaendert(basis), "de")
    _pruefe_angaben(aus_verfahren(geprueft.baum, basis, []))


def test_an_die_redaktion_geht_keine_anzahl():
    assert "inhalte_anzahl" not in json.dumps(redaktion.vorschlag(_entwurf()))


def test_ohne_kennung_der_sammlung_keine_anzahl():
    """EF-7: die Zahl gehört zur Sammlung — ein Punkt ohne ``nodeId`` trägt keine."""
    entwurf = aus_bestand({"results": [
        {"nodeId": "kein-uuid", "title": "Licht", "contentsCount": 5},
        {"nodeId": _uuid(1), "title": "Farben", "contentsCount": 3}]}, "Optik")
    assert [p.extras.get("inhalte_anzahl") for p in b.punkte(entwurf)] == [None, 3]
