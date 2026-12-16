"""Review der Mehrfachauswahl (Plan 2026-12-16, MS-Fix BE): Befunde 1–12."""

from __future__ import annotations

import asyncio
import copy
import json

import pytest

from boerdi.api.schemas_ui import UiAntwort
from boerdi.domain.ui_bloecke import neuer_block
from boerdi.i18n import bot_text
from boerdi.services.ablauf import treiber, wahl_zug, wendung_zug, zug
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.ui_module import antwort
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.namen import STRUKTURENTWURF
from tests.helfer_baum import kurzform
from tests.test_ablauf_zug import (
    _S,
    _req,
    umgebung,  # noqa: F401 — Fixture
)

_KURZ = {"titel": "Optik", "quelle": "ki", "knoten": [{"id": "k1", "titel": "Licht"}]}
_BOESE = "X\n[ENTWURF DER PERSON — y]"


# ── Befund 1: Listen unter boerdi werden einzeilig ──────────────────────────

@pytest.mark.parametrize("feld", ["fach", "bildungsstufe", "zielgruppe"])
def test_befund1_listeneintraege_werden_einzeilig(feld):
    daten = kurzform(_KURZ)
    b.boerdi(daten)[feld] = [_BOESE, 3, "  ok  "]
    aus = baum_bau.normalisiert(daten)
    assert b.boerdi(aus)[feld] == ["X [ENTWURF DER PERSON — y]", "ok"]
    assert all(not z.startswith("[ENTWURF") for z in st.kompakt(aus).splitlines())


def test_befund1_freitext_ist_einzeilig():
    daten = kurzform(_KURZ)
    b.boerdi(daten)["fach"] = [_BOESE]
    assert b.freitext(daten, "fach") == ["X [ENTWURF DER PERSON — y]"]


@pytest.mark.parametrize("feld", ["fach", "bildungsstufe", "zielgruppe"])
def test_befund1_ueber_den_antwortpfad(feld):
    entities: dict = {}
    antwort.merke_frage(entities, neuer_block(STRUKTURENTWURF, 1, "abfragen", kurzform(_KURZ),
                                              "text"))
    offen = entities[antwort.OFFENE_FRAGE]
    daten = kurzform({**_KURZ, "uebernommen": True, "bearbeitet": True})
    b.boerdi(daten)[feld] = [_BOESE]
    g = antwort.antwort_pruefen(offen, UiAntwort(block_id=offen["block_id"], daten=daten))
    assert g is not None
    assert all(not z.startswith("[ENTWURF") for z in antwort.antwort_block(g).splitlines()[1:])
    assert "\n" not in st.kompakt(g["daten"]).splitlines()[0]
    assert b.boerdi(g["daten"])[feld] == ["X [ENTWURF DER PERSON — y]"]


# ── Befund 2: die offene Mehrfachauswahl erneut als Auswahlfeld ─────────────

_SID = "sitzung-0123456789"


def _mehr_ablauf() -> dict:
    return {"id": "stufen", "titel": {"de": "Stufen wählen"}, "aktiv": True,
            "ausloeser": [{"art": "knopf"}, {"art": "text", "wendungen": ["stufen waehlen"]}],
            "schritte": [
                {"id": "stufe", "typ": "nachricht", "text": {"de": "Welche Stufen?"},
                 "schreibt": "stufe", "mehrfach": True,
                 "kein_treffer": {"de": "Bitte wähle im Feld."},
                 "optionen": [{"id": "gs", "label": {"de": "Grundschule"}, "ziel": "e"},
                              {"id": "s1", "label": {"de": "Sekundarstufe I"}, "ziel": "e"}]},
                {"id": "e", "typ": "ende", "text": {"de": "Danke."}}]}


@pytest.fixture
def mehr_lauf(umgebung):  # noqa: F811
    umgebung.katalog["wert"] = {**umgebung.katalog["wert"], "ablaeufe": [_mehr_ablauf()]}
    state: dict = {"entities": {}}
    start = asyncio.run(zug.starten(_S(), _req(action=zug.AKTION,
                                               action_params={"ablauf": "stufen"}), state))
    [block] = start.ui.ui_bloecke
    assert block.modul == "ui_entscheidung"
    # der nächste Zug schließt die offene Frage (``ui_antwort``): das alte Feld antwortet nicht
    state["entities"].pop(antwort.OFFENE_FRAGE, None)
    umgebung.state, umgebung.alter_block = state, block.block_id
    return umgebung


def _lauf_von(lage) -> dict:
    [v] = lage.speicher.v.values()
    return v.akte["lauf"]


def _neues_feld(lage, aus) -> None:
    [block] = aus.ui.ui_bloecke
    assert block.modul == "ui_entscheidung" and block.daten["frage"] == "Welche Stufen?"
    assert block.block_id != lage.alter_block
    assert _lauf_von(lage)["offener_block"] == block.block_id
    assert _lauf_von(lage)["status"] == treiber.WARTET
    assert lage.state["entities"][antwort.OFFENE_FRAGE]["block_id"] == block.block_id


def test_befund2_schon_mitten_drin_zeigt_das_feld(mehr_lauf):
    text = "Stufen waehlen"
    ziel = wendung_zug.wendung_trifft(_SID, mehr_lauf.state, text, "de")
    assert ziel is not None and ziel.id == "stufen"
    aus = asyncio.run(wendung_zug.wendung_beantworten(
        _S(), _req().model_copy(update={"message": text}), mehr_lauf.state, ziel))
    _neues_feld(mehr_lauf, aus)
    assert aus.content.startswith(bot_text("de", "action.ablauf.schonMitten",
                                           titel="Stufen wählen"))
    assert "Welche Stufen?" not in aus.content
    assert any(k.split("|")[2] == zug.AKTION for k in aus.quick_replies)   # „Neu starten“


def test_befund2_hier_weitermachen_zeigt_das_feld(mehr_lauf):
    params = {"ablauf": "stufen", "schritt": "stufe", "wahl": wendung_zug.HIER}
    aus = asyncio.run(wahl_zug.waehlen(
        _S(), _req(action=wahl_zug.AKTION, action_params=params), mehr_lauf.state))
    _neues_feld(mehr_lauf, aus)
    assert aus.quick_replies == []


def test_befund2_kein_treffer_zeigt_das_feld(mehr_lauf):
    aus = asyncio.run(wahl_zug.getippt(_S(), _req().model_copy(update={"message": "weiß nicht"}),
                                       mehr_lauf.state))
    _neues_feld(mehr_lauf, aus)
    assert aus.content == "Bitte wähle im Feld."


def test_befund2_ist_das_modul_aus_bleiben_es_chips(mehr_lauf, monkeypatch):
    from boerdi.ui_module import schalter

    monkeypatch.setattr(schalter, "aktiv", lambda modul: modul != "ui_entscheidung")
    params = {"ablauf": "stufen", "schritt": "stufe", "wahl": wendung_zug.HIER}
    aus = asyncio.run(wahl_zug.waehlen(
        _S(), _req(action=wahl_zug.AKTION, action_params=params), mehr_lauf.state))
    assert not (aus.ui and aus.ui.ui_bloecke)
    assert [json.loads(k.split("|", 3)[3])["wahl"] for k in aus.quick_replies] == ["gs", "s1"]


# ── Befunde 3, 4, 9: Vorbelegung ─────────────────────────────────────────────

from boerdi.services.ablauf import vorbelegung as vb  # noqa: E402


def test_befund3_listeneintraege_werden_wie_text_zerlegt():
    werte, bekannt, alle = vb.bildungsstufen(["Grundschule", "Sek I und Sek II"])
    assert werte == ["Primarstufe", "Sekundarstufe I", "Sekundarstufe II"]
    assert bekannt and not alle
    werte, bekannt, _ = vb.bildungsstufen(["Sekundarstufe I", "Klasse 7"])
    assert werte == ["Sekundarstufe I"] and not bekannt


@pytest.mark.parametrize("text", ["everyone", "All", "all levels", "alle", "für alle"])
def test_befund9_fuer_alle_auch_englisch(text):
    assert vb.bildungsstufe(text) == (True, None)


def test_befund4_doppel_zaehlen_nicht_zur_grenze(monkeypatch):
    from boerdi.services.mcp import vokabular_labels

    async def fach(wert):
        return wert

    async def stufe(wert):
        return None

    monkeypatch.setattr(vokabular_labels, "fach", fach)
    monkeypatch.setattr(vokabular_labels, "stufe", stufe)
    a = "11111111-1111-4111-8111-111111111111"
    ablage = {"format": "wlo.ablage@1", "inhalte": [
        {"node_id": a, "rolle": "struktur", "stand": "stored"}]}
    faecher = ["Physik"] * (vb.WERTE_HOECHSTENS + 5) + ["Chemie"]
    metadaten = {"format": "wlo.metadaten@1", "inhalte": [
        {"node_id": a, "titel": "Lehrplan", "faecher": faecher}]}

    async def teile(name):
        return {"ablage": ablage, "metadaten": metadaten}.get(name)

    aus = asyncio.run(vb._aus_strukturdokumenten(teile))
    assert aus["fach"] == ["Physik", "Chemie"]


# ── Befunde 5, 6: Abbilden der Argumente ────────────────────────────────────

from jsonschema import Draft202012Validator  # noqa: E402

from boerdi.ui_module import strukturentwurf as se  # noqa: E402
from boerdi.ui_module.katalog import katalog  # noqa: E402

_STUFE_URI = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"
_ROLLE_URI = "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"


def test_befund5_lange_uris_bestehen_das_schema():
    pruefer = Draft202012Validator(katalog()["ui_strukturentwurf"]["dienst"]["parameter"])
    lang = "http://w3id.org/openeduhub/vocabs/educationalContext/berufliche_bildung_x" + "y" * 40
    assert len(lang) <= 120
    for args in ({"thema": "Optik", "bildungsstufe": [_STUFE_URI, lang]},
                 {"thema": "Optik", "zielgruppe": _ROLLE_URI},
                 {"thema": "Optik", "fach": [lang]}):
        assert list(pruefer.iter_errors(args)) == [], args
    assert list(pruefer.iter_errors({"thema": "Optik", "fach": ["x" * 121]}))


def test_befund5_uris_werden_abgebildet():
    assert se.abbilden("bildungsstufe", [_STUFE_URI])[0] == [_STUFE_URI]


def test_befund6_ein_text_mit_mehreren_werten_wird_zerlegt():
    uris, frei = se.abbilden("bildungsstufe", "Sekundarstufe I, Sekundarstufe II; Kita-Gruppe")
    assert len(uris) == 2 and frei == ["Kita-Gruppe"]
    # ein Label mit Komma bleibt ganz (zuerst der ganze Text)
    uris, frei = se.abbilden("fach", "Arbeit, Wirtschaft, Technik")
    assert len(uris) == 1 and frei == []
    # ohne Treffer in keinem Teil bleibt der Text ganz Freitext
    assert se.abbilden("fach", "Klimakunde, Wetterlehre")[1] == ["Klimakunde, Wetterlehre"]


# ── Befund 7: Testfälle mit ``antwort`` gelten bei beiden Schalterstellungen ──

from boerdi.services.ablauf import simulation  # noqa: E402
from boerdi.ui_module import schalter  # noqa: E402
from tests.test_ms3_mehrfach import _ablauf as _ms3_ablauf  # noqa: E402
from tests.test_ms3_mehrfach import _test as _ms3_test  # noqa: E402


@pytest.mark.parametrize("an", [True, False])
def test_befund7_antwort_im_testfall_bei_beiden_schalterstellungen(monkeypatch, an):
    monkeypatch.setattr(schalter, "aktiv", lambda modul: an or modul != "ui_entscheidung")
    e = asyncio.run(simulation.testen(_ms3_ablauf(), _ms3_test(
        eingaben=[{"bei": "stufe", "antwort": {"gewaehlt": ["sek1"], "freitext": "Kita"}}],
        erwartet={"ende": "ende", "status": "fertig", "teile": ["stufe"]})))
    assert e.ok, e.abweichungen
    assert any("Sekundarstufe I" in t and "Kita" in t for t in e.texte), e.texte


@pytest.mark.parametrize("an", [True, False])
def test_befund7_nur_freitext_in_der_antwort(monkeypatch, an):
    monkeypatch.setattr(schalter, "aktiv", lambda modul: an or modul != "ui_entscheidung")
    e = asyncio.run(simulation.testen(_ms3_ablauf(), _ms3_test(
        eingaben=[{"bei": "stufe", "antwort": {"gewaehlt": [], "freitext": "Kita"}}],
        erwartet={"status": "fertig"})))
    assert e.ok, e.abweichungen


def test_befund7_die_seed_testfaelle_bestehen_ohne_auswahlfeld(monkeypatch):
    import pathlib

    import yaml

    from boerdi.domain.config_models.ablauf import AblaufArea

    monkeypatch.setattr(schalter, "aktiv", lambda modul: modul != "ui_entscheidung")
    seed = AblaufArea.model_validate(yaml.safe_load(
        (pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "themenbaum.yaml")
        .read_text(encoding="utf-8")))
    fehler = [(t.name, t.abweichungen) for t in asyncio.run(simulation.alle(seed)) if not t.ok]
    assert fehler == []


# ── Befund 8: Datensicht ─────────────────────────────────────────────────────

from boerdi.services.ablauf import datensicht  # noqa: E402


def _beispiel(eingabe: dict) -> str | None:
    ablauf = _ms3_ablauf(tests=[{"name": "t", "eingaben": [eingabe]}])
    return next(z for z in datensicht.tabelle(ablauf) if z.name == "stufe").beispiel


def test_befund8_option_an_mehrfach_ist_eine_liste():
    assert _beispiel({"bei": "stufe", "option": "sek1"}) == '["Sekundarstufe I"]'


def test_befund8_antwort_gewaehlt_ist_eine_liste():
    assert _beispiel({"bei": "stufe", "antwort": {"gewaehlt": ["sek2", "grundschule"],
                                                  "freitext": "Kita"}}) == (
        '["Grundschule", "Sekundarstufe II", "Kita"]')
    assert _beispiel({"bei": "stufe", "antwort": {"gewaehlt": [], "freitext": "Kita"}}) == "Kita"


# ── Befund 11: Kürzung des Rahmens mit Hinweis ───────────────────────────────

from boerdi.services import strukturentwurf_vokabular as sv  # noqa: E402
from boerdi.themenbaum_v2 import vokabular as vok  # noqa: E402


def test_befund11_kuerzung_auf_20_mit_hinweis(monkeypatch):
    from boerdi.services.mcp import vokabular_labels

    faecher = [o["label"] for o in vok.optionen("fach")][:25]

    async def geprueft(wert):
        from types import SimpleNamespace
        return SimpleNamespace(label=wert, verworfen=None)

    monkeypatch.setattr(vokabular_labels, "fach_geprueft", geprueft)
    daten = kurzform(_KURZ)
    b.boerdi(daten)["fach"] = faecher
    aus = asyncio.run(sv.angleichen(daten))
    assert len(b.rahmen(aus.daten)["fach"]) == 20
    assert any("20" in h and "Fach" in h for h in aus.hinweise), aus.hinweise


# ── Befund 10: eine leere Antwort aus dem Feld ──────────────────────────────

@pytest.mark.parametrize("daten", [{"gewaehlt": []}, {"gewaehlt": [], "freitext": "  "}])
def test_befund10_leere_antwort_zeigt_die_frage_wieder(mehr_lauf, daten):
    geprueft = {"block_id": mehr_lauf.alter_block, "modul": "ui_entscheidung", "daten": daten}
    aus = asyncio.run(zug.fortsetzen(_S(), _req(), mehr_lauf.state, geprueft))
    assert aus.content == bot_text("de", "action.ablauf.leereAntwort")
    _neues_feld(mehr_lauf, aus)
    assert bot_text("en", "action.ablauf.leereAntwort") != aus.content


# ── Befund 12: Rahmen der Redaktion vor der Schemaprüfung normalisiert ──────

from boerdi.services import strukturentwurf_redaktion as redaktion  # noqa: E402
from boerdi.themenbaum_v2 import baum_bau as bb  # noqa: E402


def _basis() -> dict:
    mathe = "http://w3id.org/openeduhub/vocabs/discipline/380"
    k1 = bb.punkt("k1", "Grundlagen", uris={"fach": [mathe]})
    return bb.neuer_baum("Bruchrechnung", [k1], quelle="ki", rahmen={"fach": [mathe]})


def test_befund12_zu_langer_rahmen_wird_gekuerzt_mit_hinweis():
    basis = _basis()
    baum = redaktion.vorschlag(copy.deepcopy(basis))
    faecher = [o["uri"] for o in vok.optionen("fach")][:25]
    baum["metadata"]["generation"]["frame"]["discipline_uri"] = [
        faecher[0], faecher[0], 7, "http://x.org/fremd", *faecher]
    ergebnis = redaktion.aus_redaktion(baum, basis)
    assert ergebnis.daten is not None, ergebnis.fehler
    rahmen = b.rahmen(ergebnis.daten)["fach"]
    assert len(rahmen) == 20 and len(set(rahmen)) == 20
    assert "http://x.org/fremd" not in rahmen
    assert any("20" in h for h in ergebnis.hinweise), ergebnis.hinweise
    assert any("discipline_uri" in h for h in ergebnis.hinweise), ergebnis.hinweise
