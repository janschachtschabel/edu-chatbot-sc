"""Paket U2-c (Plan 2026-11-04, T-4/T-9): ``ui_strukturentwurf`` als Werkzeug und sein Aufruf.

Die KI sieht nur den Auftrag (``dienst.parameter``); der Aufruf läuft wie eine Datenquelle
asynchron (``werkzeuge.ist_asynchron`` → ``ui_module/aufruf``) und liefert Block, Quittung und
``ToolOutcome``. Ein Fehler geht als Text an die KI, ohne Block. Keine echten LLM-Aufrufe.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import aufruf, katalog, werkzeuge
from boerdi.ui_module import dienst as modul_dienst
from boerdi.ui_module.namen import STRUKTURENTWURF, THEMENBAUM
from tests.helfer_baum import kurzform
from tests.helfer_strukturentwurf_v2 import einsetzen


def _umgebung(**mehr: Any) -> aufruf.Umgebung:
    return aufruf.Umgebung(**mehr)


class _Stand:
    """Ein gelesenes Dokument (gelesen werden ``markdown``, ``name``, ``abschnitte``)."""

    name = "Lehrplan.pdf"
    markdown = "# Optik\nLicht."
    abschnitte: list = []


@pytest.fixture
def erzeugt(monkeypatch):
    """TV-4: der Dienst erzeugt über ``strukturentwurf_v2.erzeugen`` — als Attrappe (feste
    Daten, merkt sich Anfrage v2, Vorlage und Frist); die Moderation merkt sich ihre Texte."""
    attrappe = einsetzen(monkeypatch, {
        "titel": "Optik", "quelle": "ki", "thema": "Optik",
        "knoten": [{"id": "k1", "titel": "Licht", "kinder": [{"id": "k1-1", "titel": "Quellen"}]},
                   {"id": "k2", "titel": "Farben"}]})
    geprueft: list[tuple[str, str]] = []

    def moderation(stufe="strukturentwurf_auszug"):
        async def pruefe(text, **_k):
            geprueft.append((stufe, text))
            return {"flagged": False}
        return pruefe

    monkeypatch.setattr(modul_dienst, "_moderation", moderation)
    return attrappe, geprueft


def test_das_werkzeug_nennt_nur_den_auftrag():
    w = werkzeuge.werkzeug_aus_manifest(katalog.katalog()[STRUKTURENTWURF])["function"]
    assert w["name"] == STRUKTURENTWURF
    assert w["parameters"]["required"] == ["thema"]
    assert "knoten" not in w["parameters"]["properties"]
    assert "NEUE Gliederung" in w["description"] and "ui_themenbaum" in w["description"]


def test_angeboten_ohne_mcp_werkzeug_und_asynchron():
    namen = [w["function"]["name"] for w in werkzeuge.modul_werkzeuge(
        [STRUKTURENTWURF, THEMENBAUM], verfuegbar=[], fuer="agent")]
    assert namen == [STRUKTURENTWURF]           # der Baum braucht sein MCP-Werkzeug
    assert werkzeuge.ist_asynchron(STRUKTURENTWURF) and werkzeuge.ist_asynchron(THEMENBAUM)
    assert not werkzeuge.ist_asynchron("ui_entscheidung")
    assert werkzeuge.ist_abfragendes_modul(STRUKTURENTWURF)


async def test_ein_aufruf_ergibt_einen_offenen_block_und_eine_kurze_quittung(erzeugt):
    attrappe, _ = erzeugt
    zaehler: dict[str, Any] = {}
    ende = asyncio.get_running_loop().time() + 60
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "tiefe": 3, "fach": "Physik"},
                                 _umgebung(usage_acc=zaehler, frist_ende=ende))
    b = erg.block
    assert b is not None and b.modul == STRUKTURENTWURF and b.art == "abfragen"
    assert b.status == "offen" and b.text.startswith("**Entwurf (KI): Optik**")
    assert "Licht; Farben" in erg.text and "Quellen" not in erg.text
    assert erg.outcome.status == "success" and erg.outcome.item_count == 3
    a = attrappe.anfrage
    assert (a["topic"], a["shape"]["depth"], a["shape"]["main_topics"]["max"]) == ("Optik", 3, 10)
    assert a["use_case"] == "topic" and a["frame"]["discipline_uri"]
    assert attrappe.letzter["usage_acc"] is zaehler
    # Reserve für den Begleitsatz: der Dienst endet vor dem Lauf.
    assert attrappe.letzter["frist_ende"] == pytest.approx(ende - aufruf.RESERVE_S, abs=1)


async def test_ohne_lauffrist_gilt_die_gesamtfrist_des_dienstes(erzeugt):
    attrappe, _ = erzeugt
    jetzt = asyncio.get_running_loop().time()
    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"}, _umgebung())
    assert attrappe.letzter["frist_ende"] == pytest.approx(jetzt + modul_dienst.GESAMT_FRIST_S,
                                                           abs=1)


@pytest.mark.parametrize("args", [{}, {"thema": "x"}, {"thema": "Optik", "tiefe": 4},
                                  {"thema": "Optik", "anzahl_oben": 30}, "kaputt"])
async def test_ein_falscher_auftrag_geht_als_fehler_an_die_ki(erzeugt, args):
    erg = await aufruf.asynchron(STRUKTURENTWURF, args, _umgebung())
    assert erg.block is None and erg.text.startswith("Fehler:")
    assert erg.outcome.status == "error" and erg.outcome.error == "argumente"
    assert not erzeugt[0].aufrufe


async def test_vorlage_ohne_mitgeschickten_entwurf_ist_ein_fehler(erzeugt):
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True}, _umgebung())
    assert erg.block is None and "mitgeschickt" in erg.text


def _gelesen(gegeben: dict, entwurf: dict) -> bool:
    """TV-3: die Vorlage kommt als Baum v2 an — derselbe Baum, den die Person schickte."""
    return (b.ist_v2(gegeben) and gegeben["collection"] == entwurf["collection"]
            and b.titel(gegeben) == b.titel(entwurf))


async def test_vorlage_und_vertiefen_gehen_an_den_dienst(erzeugt):
    attrappe, _ = erzeugt
    vorlage = kurzform({"titel": "Optik", "quelle": "ki",
                        "knoten": [{"id": "k1", "titel": "Licht"}],
                        "uebernommen": False, "bearbeitet": True})
    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                             "vertiefen": ["Licht"]}, _umgebung(vorlage=vorlage))
    # TV-4 (NV-6): refine mit current_tree, Vertiefen als Feedback mit den Schlüsseln
    assert _gelesen(attrappe.letzter["vorlage"], vorlage)
    assert attrappe.anfrage["mode"] == "refine"
    assert attrappe.anfrage["feedback"]["text"].endswith("k1: Licht")


@pytest.mark.parametrize("grund,wort", [("ausgelastet", "ausgelastet"), ("frist", "Zeit"),
                                        ("fehler", "nicht erzeugen"), ("leer", "nicht erzeugen")])
async def test_scheitert_der_dienst_bekommt_die_ki_einen_ehrlichen_satz(erzeugt, grund, wort):
    erzeugt[0].daten, erzeugt[0].grund = None, grund
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"}, _umgebung())
    assert erg.block is None and wort in erg.text
    assert erg.outcome.error == grund


async def test_daten_ausserhalb_des_vertrags_ergeben_keinen_block(erzeugt):
    erzeugt[0].daten = {"titel": "Optik", "quelle": "ki", "knoten": [
        {"id": "k1", "titel": "A"}, {"id": "k1", "titel": "B"}]}        # Kennung doppelt
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"}, _umgebung())
    assert erg.block is None and erg.outcome.error == "abweichung"


async def test_der_baum_laeuft_weiter_ueber_die_datenquelle(monkeypatch):
    from boerdi.ui_module import datenquelle

    gerufen: list[Any] = []

    async def attrappe(name, args, *, titel=None):
        gerufen.append((name, args))
        return datenquelle.Ergebnis(None, "x", None)

    monkeypatch.setattr(datenquelle, "aufruf", attrappe)
    await aufruf.asynchron(THEMENBAUM, {"subject": "Physik"}, _umgebung())
    assert gerufen == [(THEMENBAUM, {"subject": "Physik"})]



# ── Review U2 (Backend) ───────────────────────────────────────────────────


async def test_review_5_vertiefen_ohne_vorlage_und_nichts_zu_vertiefen(erzeugt):
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vertiefen": ["Licht"]},
                                 _umgebung())
    assert erg.block is None and "vorlage" in erg.text and not erzeugt[0].aufrufe
    # TV-4: „nichts zu vertiefen“ stellt schon der Anfrage-Bau fest — vor dem Verfahren
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "vertiefen": ["Gibt es nicht"]},
                                 _umgebung(vorlage=kurzform({
                                     "titel": "O", "quelle": "ki",
                                     "knoten": [{"id": "k1", "titel": "Licht"}]})))
    assert erg.block is None and "Titel" in erg.text and erg.outcome.error == "nichts_zu_vertiefen"
    assert not erzeugt[0].aufrufe


# ── Drittes Review U2 ─────────────────────────────────────────────────────


async def test_drittes_review_7_ein_thema_nur_aus_leerzeichen_ist_kein_auftrag(erzeugt):
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "    "}, _umgebung())
    assert erg.block is None and erg.outcome.error == "argumente" and not erzeugt[0].aufrufe


def test_drittes_review_5_alle_bildungsstufen_stehen_in_der_beschreibung():
    from boerdi.ui_module import strukturentwurf as se

    beschreibung = katalog.katalog()[STRUKTURENTWURF]["dienst"]["parameter"]["properties"][
        "bildungsstufe"]["description"]
    assert all(stufe in beschreibung for stufe in se.BILDUNGSSTUFEN)


# ── Paket U3-2b: aus_dokument — das Dokument der Sitzung, serverseitig gelesen ──

async def test_aus_dokument_laedt_das_dokument_und_gibt_es_dem_dienst(erzeugt):
    attrappe, geprueft = erzeugt
    gerufen: list[int] = []

    async def lader():
        gerufen.append(1)
        return _Stand()

    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Lehrplan Physik", "aus_dokument": True},
                           _umgebung(dokument=lader))
    assert gerufen == [1]
    dok = attrappe.items()["dokument"]
    assert dok["use"] == ["structure"] and dok["fulltext"]["text"] == _Stand.markdown
    assert attrappe.anfrage["use_case"] == "document"
    assert b.quelle(attrappe.letzter["basis"]) == "dokument"


async def test_ohne_aus_dokument_wird_nichts_geladen(erzeugt):
    attrappe, _ = erzeugt

    async def lader():
        raise AssertionError("nur mit aus_dokument")

    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"}, _umgebung(dokument=lader))
    assert "items" not in attrappe.anfrage


@pytest.mark.parametrize("lader", [None, "leer"])
async def test_ohne_dokument_ein_ehrlicher_satz_statt_eines_entwurfs(erzeugt, lader):
    async def leer():
        return None

    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Lehrplan", "aus_dokument": True},
                                 _umgebung(dokument=leer if lader else None))
    assert erg.block is None and "kein Dokument" in erg.text
    assert erg.outcome.error == "kein_dokument" and not erzeugt[0].aufrufe


async def test_aus_dokument_und_vorlage_schliessen_sich_aus(erzeugt):
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "aus_dokument": True,
                                                   "vorlage": True},
                                 _umgebung(vorlage=kurzform({"titel": "x", "knoten": [
                                     {"id": "k1", "titel": "A"}]})))
    assert erg.block is None and erg.outcome.error == "argumente" and not erzeugt[0].aufrufe


# ── Paket V1: Vorlage aus dem Vorgang ──

async def test_vorlage_ohne_mitgeschickten_entwurf_kommt_aus_dem_vorgang(erzeugt):
    attrappe, _ = erzeugt
    entwurf = kurzform({"titel": "Optik", "quelle": "ki",
                        "knoten": [{"id": "k1", "titel": "Licht"}]})
    gefragt: list[str] = []

    async def teile(name):
        gefragt.append(name)
        return entwurf

    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True},
                           _umgebung(teile=teile))
    assert _gelesen(attrappe.letzter["vorlage"], entwurf) and gefragt == ["draft"]


async def test_ein_mitgeschickter_entwurf_geht_dem_vorgang_vor(erzeugt):
    attrappe, _ = erzeugt
    mitgeschickt = kurzform({"titel": "Neu", "quelle": "ki",
                             "knoten": [{"id": "k1", "titel": "A"}]})

    async def teile(name):
        raise AssertionError("nicht nötig")

    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True},
                           _umgebung(vorlage=mitgeschickt, teile=teile))
    assert _gelesen(attrappe.letzter["vorlage"], mitgeschickt)


async def test_querschnitt_mit_dokument_geht_die_moderation_vorher(erzeugt):
    """Querschnitts-Review 2026-11-06, TV-4 (NV-8): das ganze Dokument geht erst geprüft hin —
    unter eigener Stufe (Review Q4, Befund 1), mit seinem Namen; ohne Dokument prüft der Dienst
    nur das Thema (TV-8)."""
    attrappe, geprueft = erzeugt

    async def lader():
        return _Stand()

    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Lehrplan Physik", "aus_dokument": True},
                           _umgebung(dokument=lader))
    assert ("strukturentwurf_ganztext", f"{_Stand.name}\n{_Stand.markdown}") in geprueft
    geprueft.clear()
    await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik"}, _umgebung(dokument=lader))
    assert geprueft == [("strukturentwurf_auszug", "Optik")]
