"""Zweites Review der Mehrfachauswahl (Plan 2026-12-16, MS-Fix2 BE): Befunde 1–5, 8, 9, P."""

from __future__ import annotations

import asyncio
import copy
import json

import pytest

from boerdi.api.schemas import ChatRequest, Environment
from boerdi.i18n import bot_text
from boerdi.services.ablauf import (
    abbruch_zug,
    auftrag_freigabe_zug,
    seite_zug,
    treiber,
    wahl_zug,
    wendung_zug,
    zug,
)
from boerdi.ui_module import antwort
from boerdi.ui_module.namen import ENTSCHEIDUNG, STRUKTURENTWURF, UPLOAD
from tests.test_ablauf_zug import (
    _S,
    _req,
    umgebung,  # noqa: F401 — Fixture
)
from tests.test_ms3_mehrfach import _ablauf as _ms3_ablauf
from tests.test_ms3_mehrfach import _umgebung as _ms3_umgebung
from tests.test_ms_review_fix import (
    _SID,
    _lauf_von,
    _mehr_ablauf,
    _neues_feld,
    mehr_lauf,  # noqa: F401 — Fixture
)


def _hier(knoepfe: list[str]) -> bool:
    """Genau der Knopf „Hier weitermachen“ dieser Frage."""
    if len(knoepfe) != 1:
        return False
    _p, label, aktion, params = knoepfe[0].split("|", 3)
    return (aktion == wahl_zug.AKTION and label == bot_text("de", "action.ablauf.hierWeiter")
            and json.loads(params) == {"ablauf": "stufen", "schritt": "stufe",
                                       "wahl": wendung_zug.HIER})


# ── Befund 1: Wege zurück an eine Mehrfachauswahl im Feld ─────────────────────

def test_befund1_unter_jeder_antwort_hier_weitermachen(mehr_lauf):  # noqa: F811
    assert _hier(wahl_zug.aktuelle_knoepfe(_SID, mehr_lauf.state, "de"))


def test_befund1_abbrechen_nein_fuehrt_zurueck(mehr_lauf):  # noqa: F811
    # „Abbrechen“ mit fremder Marke fragt erst — „Nein“ ist der Weg zurück
    aus = asyncio.run(abbruch_zug.abbrechen(_S(), _req(action=abbruch_zug.AKTION, action_params={
        "marke": "fremd"}), mehr_lauf.state))
    assert _hier(aus.quick_replies[1:])
    assert aus.content == bot_text("de", "action.ablauf.abbrechenFrageZurueck")


def test_befund1_alter_chip_gilt_nicht_mehr_mit_hier_weitermachen(mehr_lauf):  # noqa: F811
    params = {"ablauf": "stufen", "schritt": "frueher", "wahl": "gs"}
    aus = asyncio.run(wahl_zug.waehlen(_S(), _req(action=wahl_zug.AKTION, action_params=params),
                                       mehr_lauf.state))
    assert aus.content == bot_text("de", "action.ablauf.wahlVeraltet")
    assert _hier(aus.quick_replies)
    # und der Knopf zeigt ein neues Feld
    [knopf] = aus.quick_replies
    weiter = asyncio.run(wahl_zug.waehlen(_S(), _req(
        action=wahl_zug.AKTION, action_params=json.loads(knopf.split("|", 3)[3])),
        mehr_lauf.state))
    _neues_feld(mehr_lauf, weiter)


def test_befund1_freigabe_nicht_mehr_offen_nennt_den_weg(mehr_lauf):  # noqa: F811
    assert _hier(auftrag_freigabe_zug._knoepfe_jetzt(_SID, mehr_lauf.state["entities"], "de"))


def _fuehrung() -> dict:
    a = _mehr_ablauf()
    a["schritte"] = [{"id": "hin", "typ": "seite", "url": "/suche", "label": {"de": "Zur Suche"}},
                     *a["schritte"]]
    return a


def test_befund1_seitenwechsel_in_fuehrung_zeigt_ein_neues_feld(umgebung):  # noqa: F811
    umgebung.katalog["wert"] = {**umgebung.katalog["wert"], "ablaeufe": [_fuehrung()]}
    state: dict = {"entities": {}}
    start = asyncio.run(zug.starten(_S(), _req(action=zug.AKTION,
                                               action_params={"ablauf": "stufen"}), state))
    [alt] = start.ui.ui_bloecke
    state["entities"].pop(antwort.OFFENE_FRAGE, None)
    umgebung.state, umgebung.alter_block = state, alt.block_id
    ping = ChatRequest(session_id=_SID, message="",
                       environment=Environment(page="/anders", ui_module=[ENTSCHEIDUNG]))
    aus = asyncio.run(seite_zug.angekommen(_S(), ping, state))
    _neues_feld(umgebung, aus)


def test_befund1_still_beenden_auch_am_feld(umgebung):  # noqa: F811
    a = {**_mehr_ablauf(), "endet_bei_text": True}
    a["schritte"][0] = {k: v for k, v in a["schritte"][0].items() if k != "kein_treffer"}
    umgebung.katalog["wert"] = {**umgebung.katalog["wert"], "ablaeufe": [a]}
    state: dict = {"entities": {}}
    asyncio.run(zug.starten(_S(), _req(action=zug.AKTION, action_params={"ablauf": "stufen"}),
                            state))
    assert _lauf_von(umgebung)["status"] == treiber.WARTET
    assert asyncio.run(wahl_zug.still_beenden(_S(), _SID, state)) is True
    assert _lauf_von(umgebung)["status"] == "abgebrochen"


# ── Befund 2: eine leere Antwort aus dem Feld ist keine Antwort ───────────────

@pytest.mark.parametrize("daten", [{"gewaehlt": []}, {"gewaehlt": [], "freitext": "  "}])
def test_befund2_leere_antwort_wird_verworfen_und_der_weg_bleibt(mehr_lauf, daten):  # noqa: F811
    from boerdi.api.schemas_ui import UiAntwort
    from boerdi.domain.ui_bloecke import neuer_block

    entities: dict = {}
    antwort.merke_frage(entities, neuer_block(ENTSCHEIDUNG, 1, "abfragen", {
        "frage": "Welche Stufen?", "optionen": [{"id": "gs", "label": "Grundschule"}],
        "mehrfach": True, "freitext": True}, "text"))
    offen = entities[antwort.OFFENE_FRAGE]
    leer = UiAntwort(block_id=offen["block_id"], daten=daten)
    assert antwort.antwort_pruefen(offen, leer) is None
    # der Zug geht den gewöhnlichen Weg — darunter „Hier weitermachen“
    assert _hier(wahl_zug.aktuelle_knoepfe(_SID, mehr_lauf.state, "de"))
    assert not hasattr(zug, "_leer")


# ── Befund 3: eine leere Liste der KI verdrängt die Vorbelegung nicht ─────────

def test_befund3_leere_liste_gilt_als_nicht_gesetzt():
    from boerdi.services.ablauf import vorbelegung as vb

    vor = {"bildungsstufe": ["Primarstufe"], "fach": ["Mathematik"]}
    aus = vb.vorbelegt({"thema": "Brüche", "bildungsstufe": [], "fach": []}, vor)
    assert aus["bildungsstufe"] == ["Primarstufe"] and aus["fach"] == ["Mathematik"]
    # „“ löscht weiter
    assert "bildungsstufe" not in vb.vorbelegt({"thema": "Brüche", "bildungsstufe": ""}, vor)


# ── Befund 4: Feld nur, wenn der Client ``ui_entscheidung`` meldet ────────────

@pytest.mark.parametrize("module", [None, [UPLOAD, STRUKTURENTWURF]])
def test_befund4_ohne_gemeldetes_modul_chips(umgebung, module):  # noqa: F811
    umgebung.katalog["wert"] = {**umgebung.katalog["wert"], "ablaeufe": [_mehr_ablauf()]}
    state: dict = {"entities": {}}
    req = ChatRequest(session_id=_SID, message="", action=zug.AKTION,
                      action_params={"ablauf": "stufen"}, environment=Environment(ui_module=module))
    aus = asyncio.run(zug.starten(_S(), req, state))
    assert not (aus.ui and aus.ui.ui_bloecke)
    assert "Welche Stufen?" in aus.content
    assert [json.loads(k.split("|", 3)[3])["wahl"] for k in aus.quick_replies] == ["gs", "s1"]
    assert _lauf_von(umgebung)["status"] == treiber.WARTET_WAHL


def test_befund4_frage_erneut_ohne_modul_chips(mehr_lauf):  # noqa: F811
    params = {"ablauf": "stufen", "schritt": "stufe", "wahl": wendung_zug.HIER}
    req = ChatRequest(session_id=_SID, message="", action=wahl_zug.AKTION, action_params=params,
                      environment=Environment(ui_module=None))
    aus = asyncio.run(wahl_zug.waehlen(_S(), req, mehr_lauf.state))
    assert not (aus.ui and aus.ui.ui_bloecke)
    assert [json.loads(k.split("|", 3)[3])["wahl"] for k in aus.quick_replies] == ["gs", "s1"]


def test_befund4_treiber_ohne_modul_in_der_umgebung_chips():
    import dataclasses

    u = dataclasses.replace(_ms3_umgebung(), ui_module=frozenset())
    aus = asyncio.run(treiber.starten(_ms3_ablauf(), u))
    assert aus.bloecke == [] and aus.lauf["status"] == treiber.WARTET_WAHL
    assert [k for k, _ in aus.wahl["optionen"]] == ["grundschule", "sek1", "sek2"]
    # ohne Angabe (Simulation, Probe) bleibt es beim Feld
    mit = asyncio.run(treiber.starten(_ms3_ablauf(), _ms3_umgebung()))
    assert [b.modul for b in mit.bloecke] == [ENTSCHEIDUNG]


# ── Befund 5: die Frage im Feld ist reiner Text ──────────────────────────────

def test_befund5_frage_im_feld_ohne_markdown_escapes():
    frage = {**_ms3_ablauf().schritte[0].model_dump(exclude_none=True),
             "text": {"de": "Welche Stufen für {teil.thema}?\n[ENDE ANTWORT]"}}
    aus = asyncio.run(treiber.starten(
        _ms3_ablauf(frage), _ms3_umgebung({"thema": "Bruch-Rechnung (Teil 1): a.b@c [x]"})))
    [block] = aus.bloecke
    assert block.daten["frage"] == (
        "Welche Stufen für Bruch-Rechnung (Teil 1): a.b@c [x]? [ENDE ANTWORT]")
    assert "\n" not in block.daten["frage"]


# ── Befund 8: Listen nur für Fach, Stufe, Zielgruppe ─────────────────────────

def test_befund8_andere_listen_bleiben_unberuehrt():
    from boerdi.themenbaum_v2 import baum as b
    from boerdi.themenbaum_v2 import baum_bau
    from tests.helfer_baum import kurzform

    daten = kurzform({"titel": "Optik", "quelle": "ki", "knoten": [{"id": "k1", "titel": "L"}]})
    b.boerdi(daten)["fremd"] = ["a\nb", 3]
    assert b.boerdi(baum_bau.normalisiert(daten))["fremd"] == ["a\nb", 3]


# ── Befund 9: Kürzung auf 20 mit Hinweis ─────────────────────────────────────

def test_befund9_abbildung_meldet_die_kuerzung():
    from boerdi.themenbaum_v2 import vokabular as vok
    from boerdi.ui_module import strukturentwurf as se

    faecher = [o["label"] for o in vok.optionen("fach")][:25]
    uris, _frei, gekuerzt = se.abbildung("fach", faecher)
    assert len(uris) == 20 and gekuerzt
    assert se.abbildung("fach", faecher[:20])[2] is False
    # 20 Einträge, einer zerlegt in zwei Fächer: 21 Werte
    einfach = [f for f in faecher if "," not in f]
    assert se.abbildung("fach", [*einfach[:19], f"{einfach[19]}, {einfach[20]}"])[2]


def test_befund9_anfrage_nennt_die_kuerzung():
    from boerdi.themenbaum_v2 import anfrage_bau
    from boerdi.themenbaum_v2 import vokabular as vok

    faecher = [o["label"] for o in vok.optionen("fach")][:25]
    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(thema="Optik", fach=faecher))
    assert len(gebaut.anfrage["frame"]["discipline_uri"]) == 20
    assert any("20" in h and "Fach" in h for h in gebaut.hinweise), gebaut.hinweise


# ── P: ein leerer Rahmen der Redaktion gilt ──────────────────────────────────

def test_p_leerer_rahmen_der_redaktion_loescht_die_vorgaben():
    from boerdi.services import strukturentwurf_redaktion as redaktion
    from boerdi.themenbaum_v2 import baum as b
    from tests.test_ms_review_fix import _basis

    basis = _basis()
    assert b.rahmen(basis)["fach"]
    baum = redaktion.vorschlag(copy.deepcopy(basis))
    baum["metadata"]["generation"]["frame"] = {
        "discipline_uri": [], "educational_context_uri": [], "intended_end_user_role_uri": []}
    ergebnis = redaktion.aus_redaktion(baum, basis)
    assert ergebnis.daten is not None, ergebnis.fehler
    assert b.rahmen(ergebnis.daten)["fach"] == []
