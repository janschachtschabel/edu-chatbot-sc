"""TV-8, drittes Review (Abläufe/Schreibweg/Redaktion): Regressionstests der Backend-Befunde A–F.

Jeder Test war vor der Behebung rot.
"""

from __future__ import annotations

import copy
import json

from boerdi.services import strukturentwurf_redaktion as redaktion
from boerdi.themenbaum_v2 import baum_bau

MATHE = "http://w3id.org/openeduhub/vocabs/discipline/380"
FREMD = "http://x.org/fach/unbekannt"


def _entwurf_mit_fremden_uris() -> dict:
    """Blockdaten wie von der Shell: am Punkt und im Rahmen eine URI außerhalb des Vokabulars,
    und ``vocab_labels`` mit einem Eintrag, der im Baum nicht vorkommt."""
    k1 = baum_bau.punkt("k1", "Grundlagen", uris={"fach": [MATHE]})
    daten = baum_bau.neuer_baum("Bruchrechnung", [k1], quelle="ki", rahmen={"fach": [MATHE]})
    daten = copy.deepcopy(daten)
    daten["collection"][0]["properties"]["ccm:taxonid"] = [MATHE, FREMD]
    daten["metadata"]["generation"]["frame"]["discipline_uri"] = [MATHE, FREMD]
    daten["metadata"]["vocab_labels"] = {MATHE: "Mathematik", FREMD: "Fremd",
                                        "http://x.org/nirgends": "Nirgends"}
    return daten


# --- A (MAJOR): der Vorschlag an die Redaktion ist normalisiert ---------------------------------

def test_a_vorschlag_nur_mit_uris_des_vokabulars_und_passenden_labels():
    tree = redaktion.vorschlag(_entwurf_mit_fremden_uris())
    assert tree is not None
    assert tree["collection"][0]["properties"]["ccm:taxonid"] == [MATHE]
    assert tree["metadata"]["generation"]["frame"]["discipline_uri"] == [MATHE]
    assert set(tree["metadata"]["vocab_labels"]) == {MATHE}
    assert tree["metadata"]["vocab_labels"][MATHE] != MATHE              # ein echtes Label


def test_a_vorschlag_text_als_eine_zeile():
    daten = _entwurf_mit_fremden_uris()
    daten["collection"][0]["title"] = "Grund\nlagen"
    tree = redaktion.vorschlag(daten)
    assert tree is not None and tree["collection"][0]["title"] == "Grund lagen"


# --- B (MINOR): Zusammenfassung und Platzhalter erkennen einen Entwurf v2 ------------------------

def test_b_platzhalter_zeigt_den_titel_eines_entwurfs_v2():
    from boerdi.services.ablauf import platzhalter

    daten = baum_bau.neuer_baum("Bruchrechnung", [baum_bau.punkt("k1", "Grundlagen")],
                                quelle="ki")
    assert platzhalter.entschaerft(daten) == "Bruchrechnung"


def test_b_zusammenfassung_eines_entwurfs_v2_ist_sein_titel():
    from boerdi.services.ablauf import treiber

    daten = baum_bau.neuer_baum("B" * 100, [baum_bau.punkt("k1", "Grundlagen")], quelle="ki")
    assert treiber._zusammenfassung(daten) == "B" * 80
    assert treiber._zusammenfassung({"titel": "Alt"}) == "Alt"          # andere Teile wie bisher
    assert treiber._zusammenfassung([1]) == "list"


# --- C (MINOR): baum_aus_entwurf passt zu wlo_create_collection_tree ---------------------------

PHYSIK = "http://w3id.org/openeduhub/vocabs/discipline/460"
CHEMIE = "http://w3id.org/openeduhub/vocabs/discipline/100"
SEK1_URI = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"
SEK2_URI = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_2"


def _dienst(entwurf, monkeypatch, bekannt=None):
    import asyncio

    from boerdi.services.ablauf import werkzeuge
    from boerdi.services.mcp import arg_resolvers

    gefragt: list[tuple[str, str]] = []

    async def _bekannt(vocab: str, wert: str) -> bool:
        gefragt.append((vocab, wert))
        return bekannt is None or wert in bekannt

    monkeypatch.setattr(arg_resolvers, "bezeichnung_bekannt", _bekannt)
    return asyncio.run(werkzeuge.DIENSTE["baum_aus_entwurf"]({"entwurf": entwurf})), gefragt


def test_c_mehr_als_15_oben_sagt_es_der_person_vor_dem_aufruf(monkeypatch):
    from boerdi.services.ablauf import werkzeuge

    punkte = [baum_bau.punkt(f"k{n}", f"Punkt {n}") for n in range(16)]
    entwurf = baum_bau.neuer_baum("Breit", punkte, quelle="ki")
    wert, _ = _dienst(entwurf, monkeypatch)
    assert isinstance(wert, werkzeuge.Absage)
    assert "16" in wert.text and "15" in wert.text
    # 15 gehen wie bisher
    wert, _ = _dienst(baum_bau.neuer_baum("Breit", punkte[:15], quelle="ki"), monkeypatch)
    assert isinstance(wert, list) and len(wert) == 15


def test_c_alle_faecher_und_stufen_eines_punkts_reisen_mit(monkeypatch):
    from boerdi.themenbaum_v2 import vokabular

    k = baum_bau.punkt("k1", "Optik", uris={"fach": [PHYSIK, CHEMIE], "stufe": [SEK1_URI,
                                                                              SEK2_URI]})
    entwurf = baum_bau.neuer_baum("Physik", [k], quelle="ki")
    wert, _ = _dienst(entwurf, monkeypatch)
    assert wert[0]["discipline"] == [vokabular.label("fach", PHYSIK),
                                     vokabular.label("fach", CHEMIE)]
    assert wert[0]["educationalContext"] == [vokabular.label("stufe", SEK1_URI),
                                             vokabular.label("stufe", SEK2_URI)]


def test_c_unbekannte_stufe_reist_nicht_mit(monkeypatch):
    from boerdi.themenbaum_v2 import vokabular

    k = baum_bau.punkt("k1", "Optik", uris={"stufe": [SEK1_URI, SEK2_URI]})
    entwurf = baum_bau.neuer_baum("Physik", [k], quelle="ki")
    sek1 = vokabular.label("stufe", SEK1_URI)
    wert, gefragt = _dienst(entwurf, monkeypatch, bekannt={sek1})
    assert wert[0]["educationalContext"] == sek1
    assert ("educationalContext", vokabular.label("stufe", SEK2_URI)) in gefragt


def test_c_der_ablauf_zeigt_den_satz_und_nimmt_bei_fehler():
    import asyncio

    from boerdi.domain.config_models.ablauf import AblaufArea, AblaufTest
    from boerdi.services.ablauf import simulation

    ablauf = AblaufArea.model_validate({
        "id": "kette", "titel": {"de": "Kette"}, "voraussetzungen": ["anmeldung"],
        "schritte": [
            {"id": "baum", "typ": "werkzeug", "werkzeug": "baum_aus_entwurf",
             "argumente": {"entwurf": {"$teil": "draft"}}, "schreibt": "baum",
             "bei_fehler": "fehler", "weiter": "e"},
            {"id": "fehler", "typ": "ende"}, {"id": "e", "typ": "ende"}]})
    punkte = [baum_bau.punkt(f"k{n}", f"Punkt {n}") for n in range(16)]
    test = AblaufTest.model_validate({
        "name": "breit", "teile": {"draft": baum_bau.neuer_baum("Breit", punkte, quelle="ki")},
        "erwartet": {"weg": ["baum", "fehler"]}})
    ergebnis = asyncio.run(simulation.testen(ablauf, test))
    assert ergebnis.ok, ergebnis.abweichungen
    assert any("höchstens 15" in t for t in ergebnis.texte), ergebnis.texte


# --- D (MINOR): 250 volle Punkte passen in Block, Verlauf und Rundreise -------------------------

def _voller_baum(uris_je_feld: int = 1) -> dict:
    """250 Punkte (25 oben × 9 Kinder), jedes Textfeld am Deckel (mit Umlauten), Kurztitel,
    Kennung, Fach/Stufe/Rolle, 500 Inhalte mit Namen, je Punkt eine Fundstelle."""
    from boerdi.themenbaum_v2 import baum as b
    from boerdi.themenbaum_v2 import vokabular
    from boerdi.ui_module import strukturentwurf as se

    uris = {f: [o["uri"] for o in vokabular.optionen(f)][:uris_je_feld]
            for f in ("fach", "stufe", "rolle")}
    nummern = iter(range(se.HOECHSTENS_INHALTE))

    def punkt(key: str) -> dict:
        inhalte = [{"id": str(i), "nodeId": f"0b3c1d2e-1111-2222-3333-{i:012d}"}
                   for i in (next(nummern, None), next(nummern, None)) if i is not None]
        k = baum_bau.punkt(key, "Ä" + "T" * (se.TITEL_ZEICHEN - 1),
                           beschreibung="ü" + "B" * (se.BESCHREIBUNG_ZEICHEN - 1),
                           schlagworte=["ß" + "W" * (se.KEYWORD_ZEICHEN - 2) + str(j)
                                        for j in range(se.KEYWORDS)],
                           uris=uris, contents=inhalte,
                           node_id="0b3c1d2e-1111-2222-3333-444455556666")
        k["shorttitle"] = "K" * 20
        k["properties"]["ccm:collectionshorttitle"] = ["K" * 20]
        return k

    oben = []
    for a in range(25):
        k = punkt(f"k{a}")
        k["subcollections"] = [punkt(f"k{a}-{c}") for c in range(9)]
        oben.append(k)
    daten = baum_bau.neuer_baum("Ä" * 120, oben, quelle="ki", beschreibung="D" * 300,
                                rahmen=uris, angaben={"inhalte": {
                                    str(i): "Ö" + "N" * 119
                                    for i in range(se.HOECHSTENS_INHALTE)}})
    knoten = b.boerdi_schreiben(daten).setdefault("knoten", {})
    for p in b.punkte(daten):
        knoten[p.key] = {"fundstelle": "F" * 120}
    assert b.anzahl(daten) == se.HOECHSTENS_KNOTEN
    return daten


def test_d_250_volle_punkte_passen_in_block_und_rundreise():
    from boerdi.api import body_limit
    from boerdi.api import ui_strukturentwurf as api
    from boerdi.domain import ui_bloecke
    from boerdi.ui_module import dienst, katalog
    from boerdi.ui_module.namen import STRUKTURENTWURF

    daten = _voller_baum()
    manifest = katalog.katalog()[STRUKTURENTWURF]
    assert not baum_bau.fehler(daten) and not katalog.daten_fehler(manifest, daten)
    ergebnis = dienst._block(manifest, daten, 0)
    assert ergebnis.block is not None, ergebnis.text
    assert ui_bloecke._nicht_speicherbar(ergebnis.block) is None
    assert ui_bloecke.regeln_anwenden([ergebnis.block]) == [ergebnis.block]
    api._groesse(daten, daten)                                    # /vorschlag und /redaktion
    gross = len(json.dumps({"session_id": "x" * 40, "basis": daten, "tree": daten},
                           ensure_ascii=False).encode())
    assert gross < body_limit._STRUKTURENTWURF_BYTES


def test_d_zu_grosser_entwurf_sagt_es_der_person():
    from boerdi.ui_module import dienst, katalog
    from boerdi.ui_module.namen import STRUKTURENTWURF

    daten = _voller_baum(uris_je_feld=20)                          # weit über jedem Deckel
    ergebnis = dienst._block(katalog.katalog()[STRUKTURENTWURF], daten, 0)
    assert ergebnis.block is None
    assert ergebnis.outcome.error == "zu_gross"
    assert "zu groß" in ergebnis.text


# --- E (MINOR): ein Entwurf @1 geht an kein kuratierendes Werkzeug ------------------------------

def test_e_entwurf_im_alten_format_geht_nicht_an_kuratierende_werkzeuge():
    import asyncio

    from boerdi.domain.write_confirm import CURATION_TOOLS
    from boerdi.services import teil_verweise

    alt = {"titel": "T", "quelle": "ordner", "knoten": [
        {"id": "k1", "titel": "A", "inhalte": [{"i": 0, "name": "Zeugnis_Müller.pdf"}]}]}

    async def teile(name):
        return alt if name == "draft" else None

    schreibend = sorted(CURATION_TOOLS)[0]
    args, fehlt = asyncio.run(teil_verweise.einsetzen({"e": {"$teil": "draft"}}, teile,
                                                      schreibend))
    assert fehlt == ["draft"] and "Zeugnis" not in str(args)
