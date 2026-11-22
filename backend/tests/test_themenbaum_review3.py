"""Plan 2026-11-21, Review-Runde 3: je Befund ein Fall (zuerst rot)."""

from __future__ import annotations

import asyncio
import inspect
import pathlib
from typing import Any

import pytest

from boerdi.domain.config_models.ablauf import AblaufTest
from boerdi.services import strukturentwurf_dienst
from boerdi.services import strukturentwurf_quellen as quellen
from boerdi.services.ablauf import pruefung, simulation
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.ui_module import dienst_quellen
from tests import pg_utils
from tests import zuordnung_beispiel as bsp
from tests.test_themenbaum_alle_angaben import _ablauf, _antwort, _datei, _flach
from tests.test_themenbaum_kombiniert import _STRUKTUR, _VORLAGE, _dokument, _vorbereiten
from tests.test_themenbaum_review1 import _rufe
from tests.test_themenbaum_review2 import _GEFRAGT, _ab, _folge, _vorgang
from tests.test_themenbaum_volltext import _mit_texten

_FELD = "simulationuiupload"
_KNOTEN = "33333333-3333-4333-8333-333333333333"
_SRC = pathlib.Path(__file__).parents[1] / "src" / "boerdi"


def _lehrplan_wlo() -> dict[str, Any]:
    return _antwort("wlo", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur")))


def _metadaten(*eintraege: dict[str, Any]) -> dict[str, Any]:
    return {"format": "wlo.metadaten@1", "block_id": _FELD, "fehlend": [],
            "inhalte": list(eintraege)}


# ── MAJOR 1: eine Gliederung in WLO ist kein Material ───────────────────────────────────────────

def test_m1_wlo_gliederung_allein_ohne_text_bleibt_beim_dokument_ausweg():
    teile = _vorgang(_lehrplan_wlo(), **_GEFRAGT, metadaten=_metadaten(
        {"node_id": _KNOTEN, "i": 0, "rolle": "struktur", "titel": "Rahmenlehrplan"}))
    weg = _ab("dokument_fehlt", teile, [], angemeldet=True).weg
    assert weg[:2] == ["dokument_fehlt", "ohne_dokumenttext"], weg


def test_m1_inhalte_menge_zaehlt_keine_gliederungen():
    eintraege = [{"node_id": f"0000000{n}-0000-4000-8000-000000000000", "i": n,
                  "rolle": "struktur", "titel": f"LP {n}"} for n in range(5)]
    antwort = _antwort("wlo", _flach(*[_datei(n, f"LP{n}.pdf", "struktur") for n in range(5)],
                                     _datei(5, "Linsen.pdf", "inhalt")))
    teile = _vorgang(antwort, metadaten=_metadaten(
        *eintraege, {"node_id": _KNOTEN, "i": 5, "rolle": "inhalt", "titel": "Linsen"}))
    weg = _ab("inhalte_menge", teile, []).weg
    assert weg[:2] == ["inhalte_menge", "soll_wenig"], weg


# ── MAJOR 2: die Metadaten einer ``beides``-Datei gehen mit der Gliederung ein ──────────────────

def test_m2_beides_aus_wlo_bringt_seine_metadaten_an_ebene_eins(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    teil = bsp.teil(mit_node_ids=True)
    teil["inhalte"].append({"node_id": _KNOTEN, "i": 16, "rolle": "beides",
                            "titel": "Skript Erdkunde", "beschreibung": "Lehrplan und Material"})
    _rufe(dienst, {"aus_dokument": True}, {"struktur": _STRUKTUR, "metadaten": teil})
    assert "Skript Erdkunde" in gesehen["auftrag"].zusatz["angaben"]
    # mit ``ordnung: beides`` steht sie schon in der Übersicht der Materialien — nicht doppelt
    _rufe(dienst, {"aus_dokument": True, "ordnung": "beides"},
          {"struktur": _STRUKTUR, "metadaten": teil})
    assert "Skript Erdkunde" in gesehen["auftrag"].zusatz["materialien"]
    assert "Skript Erdkunde" not in gesehen["auftrag"].zusatz.get("angaben", "")


def test_m2_beides_lokal_bringt_seine_kurzangaben():
    teil = bsp.teil()
    teil["inhalte"][0]["rolle"] = "beides"
    assert "Aufbau eines Schichtvulkans" in quellen.gliederung_angaben(teil)


# ── MINOR 3: Gliederung + Material ohne Angaben aus WLO ─────────────────────────────────────────

def _wlo_gliederung_und_material(material: bool) -> dict[str, Any]:
    dateien = [_datei(0, "Rahmenlehrplan.pdf", "struktur")]
    if material:
        dateien.append(_datei(1, "Linsen.pdf", "inhalt"))
    teile = _vorgang(_antwort("wlo", _flach(*dateien)))
    teile[sd.TEIL] = sd.wert([sd.wlo(_KNOTEN, "Rahmenlehrplan.pdf")])
    return teile


def test_3_ohne_angaben_aus_wlo_kommen_die_dateinamen():
    weg = _ab("nach_lesen", _wlo_gliederung_und_material(True), []).weg
    assert weg[:4] == ["nach_lesen", "angaben_da", "aus_dateien", "fragen_da"], weg


def test_3_gliederung_allein_ohne_angaben_geht_zu_den_fragen():
    """Ohne Material keine Dateinamen (P4, UO-6) — gleich zu den Fragen."""
    weg = _ab("nach_lesen", _wlo_gliederung_und_material(False), []).weg
    assert weg[:2] == ["nach_lesen", "fragen_da"], weg


# ── MINOR 4: beim Ergänzen gehen die Angaben der Gliederung mit ─────────────────────────────────

def test_4_ergaenzen_sieht_die_angaben_der_gliederung():
    nachrichten = quellen._aufforderung(
        dict(_VORLAGE), _dokument(),
        strukturentwurf_dienst.Auftrag(thema="Physik", zusatz={"angaben": "- LP Physik Sek I"}))
    assert "LP Physik Sek I" in nachrichten[-1]["content"]


# ── MINOR 5 und Beobachtung: lokale Texte im Dokument-Weg, ohne die Gliederung doppelt ──────────

def test_5_im_dokument_weg_gehen_lokale_texte_ohne_die_gliederungsdatei(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    teil = bsp.teil()
    teil["inhalte"][0]["rolle"] = "beides"
    _mit_texten(monkeypatch, {"up0000": "GLIEDERUNGSTEXT", "up0001": "Vesuv-Text"})
    _rufe(dienst, {"aus_dokument": True}, {"struktur": _STRUKTUR, "metadaten": teil})
    texte = gesehen["auftrag"].zusatz["texte"]
    assert "Vesuv-Text" in texte and "GLIEDERUNGSTEXT" not in texte


def test_beobachtung_das_gemeinsame_budget_weicht_einer_grossen_gliederung():
    async def lade(kennungen):
        return {k: "x" * 9000 for k in kennungen}

    async def pruefen(_t):
        return None

    from boerdi.ui_module.aufruf import Umgebung

    umgebung = Umgebung(inhalt_texte=lade)
    voll, _ = asyncio.run(dienst_quellen._lokale_texte(umgebung, bsp.teil(), pruefen))
    knapp, satz = asyncio.run(dienst_quellen._lokale_texte(umgebung, bsp.teil(), pruefen,
                                                           platz=5000))
    assert len(knapp) <= 5000 < len(voll) and "Material" in satz


# ── NIT 9, 11 ───────────────────────────────────────────────────────────────────────────────────

def test_9_der_deckel_rechnet_die_ueberschriften_mit():
    async def lade(kennungen):
        return {k: "x" * 30_000 for k in kennungen}

    async def pruefen(_t):
        return None

    from boerdi.ui_module.aufruf import Umgebung

    text, _ = asyncio.run(dienst_quellen._lokale_texte(Umgebung(inhalt_texte=lade), bsp.teil(),
                                                       pruefen))
    assert len(text) <= dienst_quellen.INHALTE_TEXT_ZEICHEN


def test_11_saetze_nach_grund_und_zahl():
    from boerdi.ui_module.dienst_ganztext import OHNE_URTEIL

    assert "ließ" in dienst_quellen.texte_weg("abgewiesen")
    assert "ließ" not in dienst_quellen.texte_weg(OHNE_URTEIL)
    assert "Von 1 Material ging" in dienst_quellen.kuerzungssatz(1)
    assert "Von 3 Materialien gingen" in dienst_quellen.kuerzungssatz(3)


# ── MINOR 7: die Simulation leitet ``strukturdokument`` aus der Ablage ab ───────────────────────

def test_7_die_simulation_nimmt_an_modul_schritten_nur_was_der_server_schreibt():
    ablage = {"format": "wlo.ablage@1", "block_id": _FELD, "abgelegt_block": _FELD,
              "erschliessen": False, "inhalte": [{"index": 0, "i": 0, "titel": "LP.pdf",
                                                  "stand": "stored", "node_id": _KNOTEN,
                                                  "rolle": "struktur"}]}
    fall = {"name": "7", "eingaben": [{"bei": "einstieg", "option": "neu"},
                                      {"bei": "grundlage", "option": "dokument"},
                                      {"bei": "dokument_laden", "antwort": _lehrplan_wlo(),
                                       "teile": {"ablage": ablage}}]}
    erg = asyncio.run(simulation.testen(_ablauf(), AblaufTest.model_validate(fall)))
    assert _folge(erg.weg, ["nach_upload", "erschliessen_weg", "lesen"]), erg.weg
    fall["eingaben"][-1]["teile"] = {"strukturdokument": sd.wert([sd.wlo(_KNOTEN, "X")])}
    erg = asyncio.run(simulation.testen(_ablauf(), AblaufTest.model_validate(fall)))
    assert not erg.ok and any("strukturdokument" in a for a in erg.abweichungen)


def test_7_aus_der_ablage_entsteht_das_strukturdokument():
    stand = simulation._Stand(AblaufTest.model_validate({"name": "x"}), 10**9)
    ablage = {"block_id": _FELD, "inhalte": [{"i": 0, "titel": "LP.pdf", "stand": "stored",
                                              "node_id": _KNOTEN, "rolle": "struktur"}]}
    simulation._server_teile(stand, {"ablage": ablage})
    assert [e["ref"] for e in sd.eintraege(stand.teile[sd.TEIL])] == [_KNOTEN]


# ── MINOR 8: die Nähte geben ``inhalt_texte`` weiter ────────────────────────────────────────────

@pytest.mark.parametrize(("datei", "zeichen"), [
    ("graph/nodes/respond.py", "session_state[TEXTE_LADER_KEY] = texte_lader("),
    ("graph/nodes/respond_agent.py", "modul_texte=texte_lader("),
    ("services/tool_loop_module.py", "inhalt_texte=session_state.get(TEXTE_LADER_KEY)"),
    ("services/agent_loop.py", "inhalt_texte=modul_texte"),
])
def test_8_jede_naht_reicht_den_lader_weiter(datei, zeichen):
    assert zeichen in (_SRC / datei).read_text(encoding="utf-8")


def test_8_die_agent_schleife_kennt_den_lader():
    from boerdi.services import agent_loop

    assert "modul_texte" in inspect.signature(agent_loop.run_agent_loop).parameters


# ── NIT 12 und vorbestehend: Auswege, feste Vorlage ─────────────────────────────────────────────

def test_12_die_auswege_bieten_eine_andere_grundlage():
    je = {s.id: s for s in _ablauf().schritte}
    for sid in ("ohne_dokumenttext_ordner", "ohne_dokumenttext_material"):
        andere = next(o for o in je[sid].optionen if o.id == "andere")
        assert andere.ziel == "grundlage" and "umfang" in andere.verwirft, sid


def test_vorbestehend_entwurf_ordner_setzt_die_vorlage_fest():
    ablauf = _ablauf()
    s = next(x for x in ablauf.schritte if x.id == "entwurf_ordner")
    assert s.agent.feste_argumente == {"ui_strukturentwurf": {"vorlage": True,
                                                              "ordnung": "ordner"}}
    assert pruefung.pruefe(ablauf) == []


def test_vorbestehend_ohne_vorlage_der_ki_gilt_die_feste(monkeypatch):
    from boerdi.ui_module import dienst
    from boerdi.ui_module.aufruf import Umgebung
    from boerdi.ui_module.katalog import katalog

    gerufen: list[dict] = []

    async def merke(_m, args, _u):
        gerufen.append(args)

    monkeypatch.setitem(dienst._DIENSTE, "strukturentwurf", merke)
    asyncio.run(dienst.aufruf(katalog()["ui_strukturentwurf"], {"thema": "Physik"},
                              Umgebung(feste_argumente={"ui_strukturentwurf": {
                                  "vorlage": True, "ordnung": "ordner"}})))
    assert gerufen[-1]["vorlage"] is True and gerufen[-1]["ordnung"] == "ordner"


# ── MINOR 6/8: ``texte_lader`` gegen Postgres ───────────────────────────────────────────────────

_DB = "boerdi_r3_texte_lader"


@pytest.mark.pg
@pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON)
def test_texte_lader_liest_nur_diese_sitzung_und_die_genannten_kennungen(monkeypatch):
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from boerdi.services.dokumente import ablage, stand

    pg_utils.create_migrated_db(_DB)
    url = pg_utils.sqlalchemy_url(_DB)

    async def ablauf():
        engine = create_async_engine(url)
        sitzungen = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with sitzungen() as s:
                for sid in ("sitzung-r3-eins", "sitzung-r3-zwei"):
                    await s.execute(text("INSERT INTO sessions (session_id) VALUES (:s) "
                                         "ON CONFLICT DO NOTHING"), {"s": sid})
                ids = []
                for sid, name in (("sitzung-r3-eins", "A"), ("sitzung-r3-eins", "B"),
                                  ("sitzung-r3-zwei", "C")):
                    z = await ablage.speichern(
                        s, session_id=sid, block_id="b0000001", aufrufer=None, name=name,
                        format="md", groesse=1, befund={}, gliederung=[],
                        markdown=f"# {name}\nText {name}", ttl_h=24, rolle="inhalt")
                    ids.append(z)
                await s.commit()
            async with sitzungen() as s:
                lese = stand.texte_lader(s, "sitzung-r3-eins")
                gelesen = await lese([ids[0], ids[2], "unbekannt"])
            assert set(gelesen) == {ids[0]} and "Text A" in gelesen[ids[0]]

            async def kaputt(*_a, **_k):
                from sqlalchemy.exc import SQLAlchemyError
                raise SQLAlchemyError("weg")

            monkeypatch.setattr(ablage, "nach_kennungen", kaputt)
            async with sitzungen() as s:
                assert await stand.texte_lader(s, "sitzung-r3-eins")([ids[0]]) == {}
        finally:
            await engine.dispose()

    try:
        asyncio.run(ablauf())
    finally:
        pg_utils.drop_db(_DB)
