"""Plan 2026-11-19, A6 (E7, Wunsch Rückkontrolle): der Entwurf aus einem Dokument trägt ``gelesen``.

Das Feld setzt nur das System (``x-nur-system``, unter ``metadata.generation.boerdi``) — die KI
sieht und setzt es nie, und es geht weder in die Quittung noch in den gemerkten Entwurf noch in
eine Vertiefung (nur Anzeige). Den Inhalt (Name, Zeichen, Weg, Anfang, Abschnitte) prüft
``test_dienst_dokument``.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from boerdi.domain.dokument_gliederung import gliederung
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.ui_module import aufruf, katalog
from boerdi.ui_module import dienst as modul_dienst
from boerdi.ui_module import dienst_dokument as dd
from boerdi.ui_module import strukturentwurf_merken as merken
from boerdi.ui_module.namen import STRUKTURENTWURF
from boerdi.ui_module.werkzeuge import _fuer_die_ki
from tests.helfer_baum import kurzform
from tests.helfer_strukturentwurf_v2 import einsetzen
from tests.test_strukturentwurf_dokument import _MD

_GELESEN = [{"name": "A", "zeichen": 1, "weg": "ganz", "anfang": "x", "abschnitte": []}]


def _dokument(md: str = _MD, name: str = "Lehrplan.pdf", **mehr):
    abschnitte, _ = gliederung(md)
    return SimpleNamespace(markdown=md, abschnitte=abschnitte, name=name, **mehr)


async def _unbedenklich(_text, stufe=None, **_):
    return None


def test_das_manifest_kennt_gelesen_nur_fuer_das_system():
    manifest = katalog.katalog()[STRUKTURENTWURF]
    # TV-5: ``gelesen`` steht unter ``metadata.generation.boerdi`` (Baum v2)
    def boerdi(schema: dict) -> dict:
        return schema["$defs"]["metadata"]["properties"]["generation"]["properties"]["boerdi"]

    feld = boerdi(manifest["eingabe"])["properties"]["gelesen"]
    assert feld["x-nur-system"] is True
    assert "gelesen" not in boerdi(_fuer_die_ki(manifest["eingabe"]))["properties"]
    assert "gelesen" not in boerdi(manifest["antwort"])["properties"]
    assert "gelesen" not in manifest["dienst"]["parameter"]["properties"]
    daten = baum_bau.neuer_baum("Physik", [baum_bau.punkt("k1", "Mechanik")], quelle="dokument",
                                angaben={"gelesen": dd.gelesen(_dokument())})
    assert katalog.daten_fehler(manifest, daten) == []


async def test_der_block_traegt_gelesen_die_quittung_nicht(monkeypatch):
    async def lader():
        return _dokument()

    # TV-4: das Verfahren v2 liefert den Baum, ``gelesen`` setzt der Dienst danach
    einsetzen(monkeypatch, {"titel": "Physik", "quelle": "dokument", "thema": "Physik",
                            "knoten": [{"id": "k1", "titel": "Mechanik"}]})
    monkeypatch.setattr(modul_dienst, "_ebene_eins_pruefen", _unbedenklich)
    ende = asyncio.get_running_loop().time() + 60
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Physik", "aus_dokument": True},
                                 aufruf.Umgebung(frist_ende=ende, dokument=lader))
    assert erg.block is not None and b.boerdi(erg.block.daten)["gelesen"][0]["anfang"] == _MD
    assert b.boerdi(erg.block.daten)["gelesen"][0]["name"] == "Lehrplan.pdf"
    assert "Newton" not in erg.text and "Newton" not in erg.block.text


async def test_ohne_dokument_kein_gelesen(monkeypatch):
    einsetzen(monkeypatch)
    ende = asyncio.get_running_loop().time() + 60
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Physik"},
                                 aufruf.Umgebung(frist_ende=ende))
    assert erg.block is not None and "gelesen" not in b.boerdi(erg.block.daten)


def test_merken_behaelt_gelesen_nicht():
    # TV-3: gemerkt wird der Baum v2 — ohne die Rückkontrolle unter ``boerdi``
    entities: dict = {}
    merken._merken(entities, kurzform({"titel": "Physik", "quelle": "dokument", "knoten": [
        {"id": "k1", "titel": "Optik"}], "gelesen": _GELESEN}))
    assert "gelesen" not in b.boerdi(merken.vorlage(entities))


async def test_eine_vertiefung_traegt_gelesen_nicht(monkeypatch):
    attrappe = einsetzen(monkeypatch)
    vorlage = kurzform({"titel": "Physik", "quelle": "dokument",
                        "knoten": [{"id": "k1", "titel": "Optik"}], "gelesen": _GELESEN})
    ende = asyncio.get_running_loop().time() + 60
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Physik", "vorlage": True,
                                                   "vertiefen": ["Optik"]},
                                 aufruf.Umgebung(frist_ende=ende, vorlage=vorlage))
    assert erg.block is not None
    assert "gelesen" not in b.boerdi(attrappe.letzter["basis"])


def test_ueber_dem_deckel_faellt_gelesen_weg_der_entwurf_bleibt(monkeypatch):
    """Review A, NIT 16: ``gelesen`` ist nur Anzeige — es darf einen Entwurf nicht über den
    Deckel der Blockdaten heben (der Block ginge sonst nicht in Antwort und Verlauf)."""
    from boerdi.domain import ui_bloecke

    manifest = katalog.katalog()[STRUKTURENTWURF]
    daten = kurzform({"titel": "Physik", "quelle": "dokument",
                      "knoten": [{"id": "k1", "titel": "Mechanik"}],
                      "gelesen": dd.gelesen(_dokument())})
    # TV-8 (Review 3, D): der Deckel des Moduls in UTF-8-Bytes
    groesse = ui_bloecke.daten_bytes(daten)
    monkeypatch.setitem(ui_bloecke.DATEN_DECKEL_BYTES_JE_MODUL, STRUKTURENTWURF, groesse - 10)
    erg = modul_dienst._block(manifest, daten, 0)
    assert erg.block is not None and "gelesen" not in b.boerdi(erg.block.daten)
    assert b.titel(erg.block.daten) == "Physik"
    monkeypatch.setitem(ui_bloecke.DATEN_DECKEL_BYTES_JE_MODUL, STRUKTURENTWURF, 1_000_000)
    assert "gelesen" in b.boerdi(modul_dienst._block(manifest, daten, 0).block.daten)
