"""Plan 2026-11-16, TG-3f: die Ordnerstruktur mit ihren Inhalten — „gemerkt“ (Dateinamen je Ordner,
auch anonym) und „erschlossen“ (node_id nach der Ablage). Der Entwurf aus Ordnern trägt je Punkt
``inhalte: [{i, name, node_id?}]``; an die KI geht nur ihre Zahl."""

from __future__ import annotations

import asyncio
import copy

from boerdi.services.ablauf import werkzeuge
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.ui_module import katalog
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module import strukturentwurf_merken as merken
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.namen import STRUKTURENTWURF
from boerdi.ui_module.strukturentwurf_ordner import aus_ordnern
from boerdi.ui_module.upload_antwort import ohne_dateien
from tests.helfer_baum import gueltig, inhalte_an, kurzform

_NODE = "11111111-2222-3333-4444-555555555555"


def _d(i: int, name: str, rolle: str = "inhalt") -> dict:
    return {"i": i, "name": name, "endung": "pdf", "groesse": 10, "rolle": rolle}


def _o(name: str, *kinder: dict, dateien: list[dict] | None = None) -> dict:
    liste = dateien or []
    return {"name": name, "dateien": len(liste), "alle_dateien": len(liste),
            "kinder": list(kinder), "dateiliste": liste}


_BAUM = _o("Physik 7",
           _o("01_Mechanik", _o("Hebel", dateien=[_d(2, "hebel.pdf")]),
              dateien=[_d(0, "kraft.pdf"), _d(1, "alt.tmp", "ignorieren")]),
           _o("02_Optik", dateien=[_d(3, "linsen.pdf"), _d(4, "Lehrplan.pdf", "struktur")]),
           dateien=[_d(5, "wurzel.pdf")])


def test_jeder_punkt_merkt_die_inhalte_seines_ordners():
    daten = gueltig(aus_ordnern(_BAUM))
    mechanik, optik = b.oben(daten)
    assert b.inhalte(daten, mechanik.verweise) == [{"i": 0, "name": "kraft.pdf"}]
    assert b.inhalte(daten, mechanik.kinder[0]["contents"]) == [{"i": 2, "name": "hebel.pdf"}]
    assert b.inhalte(daten, optik.verweise) == [{"i": 3, "name": "linsen.pdf"}]
    assert "wurzel.pdf" not in str(daten)          # die Wurzel hat keinen Punkt
    assert b.reste(daten) == []
    assert not katalog.daten_fehler(katalog.katalog()[STRUKTURENTWURF], daten)


def test_nach_der_ablage_sind_die_inhalte_erschlossen():
    ablage = {"inhalte": [
        {"index": 0, "i": 3, "stand": "stored", "node_id": _NODE},
        {"index": 1, "i": 0, "stand": "failed"},
        {"index": 2, "stand": "stored", "node_id": _NODE}]}            # ohne ``i``: keine Zuordnung
    daten = gueltig(aus_ordnern(_BAUM, ablage=ablage))
    mechanik, optik = b.oben(daten)
    assert b.inhalte(daten, optik.verweise) == [{"i": 3, "name": "linsen.pdf", "node_id": _NODE}]
    assert b.inhalte(daten, mechanik.verweise) == [{"i": 0, "name": "kraft.pdf"}]
    assert not katalog.daten_fehler(katalog.katalog()[STRUKTURENTWURF], daten)


def test_ohne_dateiliste_wie_vorher_ohne_inhalte():
    daten = gueltig(aus_ordnern(ohne_dateien(_BAUM)))
    assert b.alle_verweise(daten) == [] and b.namen(daten) == {}


def test_dateien_tieferer_ordner_gehoeren_zum_tiefsten_punkt():
    tief = _o("W", _o("a", _o("b", _o("c", _o("d", dateien=[_d(9, "tief.pdf")]),
                                       dateien=[_d(8, "c.pdf")]))))
    daten = gueltig(aus_ordnern(tief))
    [ebene3] = [p for p in b.punkte(daten) if p.ebene == 3]
    assert ebene3.titel == "c" and ebene3.kinder == []
    assert [i["name"] for i in b.inhalte(daten, ebene3.verweise)] == ["c.pdf", "tief.pdf"]
    assert b.boerdi(daten).get("gekuerzt") is True


def test_hoechstens_500_inhalte_im_entwurf():
    viele = _o("W", *[_o(f"o{n}", dateien=[_d(n * 100 + k, f"f{n}-{k}.pdf") for k in range(100)])
                      for n in range(6)])
    daten = gueltig(aus_ordnern(viele))
    assert sum(len(p.verweise) for p in b.punkte(daten)) == se.HOECHSTENS_INHALTE
    assert b.boerdi(daten).get("gekuerzt") is True
    zu_viel = copy.deepcopy(daten)
    zu_viel["collection"] = [zu_viel["collection"][0]]
    zu_viel["collection"][0]["contents"] = zu_viel["collection"][0]["contents"] * 6
    assert any("Inhalte" in f for f in baum_bau.fehler(zu_viel))


def test_die_ki_sieht_nur_die_zahl_nie_einen_dateinamen():
    daten = gueltig(aus_ordnern(_BAUM))
    kompakt = st.kompakt(daten)
    assert "- Mechanik (1 Datei)" in kompakt and "  - Hebel (1 Datei)" in kompakt
    assert "kraft.pdf" not in kompakt and "linsen.pdf" not in kompakt
    assert "kraft.pdf" not in st.textfassung(daten) and "kraft.pdf" not in st.quittung(daten)


def test_ein_entwurf_ohne_inhalte_gilt_weiter():
    ohne = gueltig(kurzform({"titel": "Optik", "quelle": "ki",
                             "knoten": [{"id": "k1", "titel": "Licht"}]}))
    assert not katalog.daten_fehler(katalog.katalog()[STRUKTURENTWURF], ohne)
    assert b.alle_verweise(ohne) == [] and st.kompakt(ohne) == "Optik\n- Licht"


def test_namen_der_inhalte_werden_eine_zeile():
    daten = baum_bau.neuer_baum("T", [baum_bau.punkt("k1", "A", contents=[{"id": "0"}])],
                                quelle="ordner", angaben={"inhalte": {"0": "a\nb.pdf"}})
    assert inhalte_an(baum_bau.normalisiert(daten), "k1") == [{"i": 0, "name": "a b.pdf"}]


def test_ein_zu_grosser_gemerkter_entwurf_verliert_auch_die_inhalte():
    """Der gemerkte Entwurf (``entities``) bleibt klein — die Namen stehen im Teil ``draft``."""
    daten = aus_ordnern(_o("W", *[_o(f"o{n}" + "x" * 100, dateien=[
        _d(n * 100 + k, f"{'n' * 110}{k}.pdf") for k in range(100)]) for n in range(5)]))
    entities: dict = {}
    merken._merken(entities, daten)
    gemerkt = entities[merken.KEY]["daten"]
    # TV-3: Merker unter ``boerdi``, ohne Verweise und Namen der Inhalte
    assert merken.ohne_texte(gemerkt) and "inhalte" not in str(gemerkt)
    assert ".pdf" not in str(gemerkt) and "'id'" not in str(gemerkt)


# ── Der Dienst liest den Teil ``struktur``, sonst ``structure`` ───────────────────────────────────

def _dienst(teile: dict, struktur_arg: dict):
    async def lader(name):
        return teile.get(name)

    k = werkzeuge.DienstKontext(teile=lader)
    return gueltig(asyncio.run(werkzeuge.DIENSTE["strukturentwurf_aus_ordnern"](
        {"struktur": struktur_arg}, k)))


def test_der_dienst_nimmt_die_auswahl_mit_dateien_und_die_ablage():
    structure = {"struktur": ohne_dateien(_BAUM), "zahlen": {}}
    ablage = {"block_id": "b0000001",
              "inhalte": [{"index": 0, "i": 0, "stand": "stored", "node_id": _NODE}]}
    auswahl = {"struktur": _BAUM, "block_id": "b0000001"}
    daten = _dienst({"struktur": auswahl, "ablage": ablage}, structure)
    assert inhalte_an(daten, "k1") == [{"i": 0, "name": "kraft.pdf", "node_id": _NODE}]
    # Review TG-3a–c, R3-2: eine Ablage aus einem anderen Upload-Feld verknüpft nichts
    fremd = _dienst({"struktur": auswahl, "ablage": {**ablage, "block_id": "b0000002"}},
                    structure)
    assert inhalte_an(fremd, "k1") == [{"i": 0, "name": "kraft.pdf"}]
    ohne = _dienst({"struktur": {"struktur": _BAUM}, "ablage": ablage}, structure)
    assert inhalte_an(ohne, "k1") == [{"i": 0, "name": "kraft.pdf"}]


def test_eine_andere_auswahl_im_teil_struktur_zaehlt_nicht():
    structure = {"struktur": ohne_dateien(_BAUM), "zahlen": {}}
    andere = _o("Chemie", _o("Säuren", dateien=[_d(0, "s.pdf")]))
    daten = _dienst({"struktur": {"struktur": andere}}, structure)
    assert b.titel(daten) == "Physik 7"
    assert b.alle_verweise(daten) == [] and b.namen(daten) == {}


def test_ohne_kontext_wie_vorher():
    daten = gueltig(asyncio.run(werkzeuge.DIENSTE["strukturentwurf_aus_ordnern"](
        {"struktur": {"struktur": _BAUM}})))
    assert inhalte_an(daten, "k1") == [{"i": 0, "name": "kraft.pdf"}]
