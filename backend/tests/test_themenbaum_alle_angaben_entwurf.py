"""Plan 2026-11-21, E3: der Entwurf aus dem Dokument nimmt die Materialien derselben Auswahl mit.

Nach einem Entwurf ``aus_dokument`` ordnet der Dienst ``ui_strukturentwurf`` die Materialien des
Teils ``metadaten`` derselben Auswahl (``block_id`` wie Teil ``struktur``) den Punkten zu — wie
beim Entwurf ``aus_inhalten`` (Paket N3), aber nur über Einbettungen: die ``abschnitte`` eines
Dokument-Entwurfs nennen Abschnitte des Dokuments (``a1`` …), keine Materialien. Die Quelle bleibt
``dokument``. Ohne solche Materialien bleibt der Entwurf, wie er war.
"""

from __future__ import annotations

import asyncio
import copy

from boerdi.domain.dokument_gliederung import gliederung
from boerdi.services import strukturentwurf_dienst
from boerdi.services import strukturentwurf_zuordnung as zuordnung
from boerdi.services.dokumente import stand
from boerdi.ui_module.aufruf import Umgebung
from boerdi.ui_module.katalog import daten_fehler, katalog
from tests import zuordnung_beispiel as bsp

_MD = "# Vulkane\nMagma.\n# Plattentektonik\nPlatten.\n# Erdbeben\nWellen.\n# Klima\nZonen.\n"
_NODE = "22222222-2222-4222-8222-222222222222"


def _roh() -> dict:
    """Ein Dokument-Entwurf: ``abschnitte`` nennen Abschnitte des DOKUMENTS — dieselbe Form
    ``aN`` wie die Kennungen der Materialien."""
    knoten = copy.deepcopy(bsp.PUNKTE)
    for n, k in enumerate(knoten, 1):
        k["abschnitte"] = [f"a{n}"]
    return {"titel": "Erdkunde", "quelle": "dokument", "thema": "Erdkunde", "knoten": knoten}


def _vorbereiten(monkeypatch, einbetten=None):
    from boerdi.ui_module import dienst

    async def erzeugen(auftrag, **_k):
        return strukturentwurf_dienst.Erzeugt(_roh())

    async def ohne_befund(*_a, **_k):
        return None

    async def nie(_texte):
        raise RuntimeError("keine Einbettung im Test")

    monkeypatch.setattr(strukturentwurf_dienst, "erzeugen", erzeugen)
    monkeypatch.setattr(dienst, "_ebene_eins_pruefen", ohne_befund)
    monkeypatch.setattr(dienst, "_einbetten", lambda *_a: einbetten or nie)
    return dienst


def _rufe(dienst, teile: dict):
    abschnitte, _ = gliederung(_MD)
    dokument = stand.DokumentStand(upload_id="k1", name="Lehrplan.pdf", format="pdf", befund={},
                                   abschnitte=abschnitte, markdown=_MD)

    async def lese(name):
        return teile.get(name)

    async def lade():
        return dokument

    return asyncio.run(dienst._strukturentwurf(
        katalog()["ui_strukturentwurf"], {"thema": "Erdkunde", "aus_dokument": True},
        Umgebung(teile=lese, dokument=lade)))


def _gebunden(**mehr) -> dict:
    return {"metadaten": bsp.teil(**mehr), "struktur": {"block_id": "blockbsp01"}}


def test_die_materialien_der_auswahl_stehen_an_den_punkten(monkeypatch):
    async def einbetten(texte):          # alles gleich nah: alles an den ersten Punkt
        return [[1.0, 0.0]] * len(texte)

    dienst = _vorbereiten(monkeypatch, einbetten)
    erg = _rufe(dienst, _gebunden())
    daten = erg.block.daten
    assert len(daten["knoten"][0]["inhalte"]) == 16 and "nicht_zugeordnet" not in daten
    assert daten["quelle"] == "dokument" and daten["quelle_block"] == "blockbsp01"
    assert daten_fehler(katalog()["ui_strukturentwurf"], daten) == []


def test_die_abschnitte_des_dokuments_sind_keine_materialien(monkeypatch):
    """Ohne Einbettung steht nichts an einem Punkt — ``a1`` am ersten Punkt ist ein Abschnitt
    des Dokuments, nicht das erste Material. Kein Material geht verloren (``nicht_zugeordnet``)."""
    dienst = _vorbereiten(monkeypatch)
    daten = _rufe(dienst, _gebunden()).block.daten
    assert not any("inhalte" in k for k in daten["knoten"])
    assert len(daten["nicht_zugeordnet"]) == 16


def test_node_ids_der_gebundenen_ablage(monkeypatch):
    dienst = _vorbereiten(monkeypatch)
    ablage = {"block_id": "blockbsp01", "inhalte": [{"i": 0, "stand": "stored", "node_id": _NODE}]}
    daten = _rufe(dienst, {**_gebunden(), "ablage": ablage}).block.daten
    assert daten["nicht_zugeordnet"][0] == {"i": 0, "name": "Aufbau eines Schichtvulkans",
                                            "node_id": _NODE}


def test_ohne_materialien_bleibt_der_entwurf(monkeypatch):
    dienst = _vorbereiten(monkeypatch)
    daten = _rufe(dienst, {"struktur": {"block_id": "blockbsp01"}}).block.daten
    assert not any("inhalte" in k for k in daten["knoten"])
    assert "nicht_zugeordnet" not in daten and "quelle_block" not in daten


def test_materialien_einer_anderen_auswahl_zaehlen_nicht(monkeypatch):
    dienst = _vorbereiten(monkeypatch)
    for teile in ({"metadaten": bsp.teil(), "struktur": {"block_id": "anderes01"}},
                  {"metadaten": bsp.teil()},                       # keine Auswahl
                  {"metadaten": bsp.teil(block_id=""), "struktur": {"block_id": ""}}):
        daten = _rufe(dienst, teile).block.daten
        assert "nicht_zugeordnet" not in daten, teile
        assert not any("inhalte" in k for k in daten["knoten"]), teile


def test_zuordnen_ohne_modell_kennungen_nimmt_nur_die_einbettung():
    """Die Naht in ``zuordnen``: ``abschnitte_sind_materialien=False`` übergeht ``abschnitte``."""
    daten = _roh()
    ohne = asyncio.run(zuordnung.zuordnen(daten, bsp.teil(), abschnitte_sind_materialien=False))
    assert ohne.modell == 0 and ohne.uebrig == 16
    mit = asyncio.run(zuordnung.zuordnen(daten, bsp.teil()))
    assert mit.modell == 4                 # Gegenprobe: so läse ``aus_inhalten`` die Kennungen


# ── Nachtrag: das vorbelegte Thema bei Gliederung + Material ────────────────────────────────────

_LEHRPLAN = "11111111-2222-4333-8444-555555555555"


def _belegt(teile: dict, sid: str) -> dict:
    """Die Vorbelegung des KI-Schritts ``sid`` des Werksseeds aus diesen Teilen."""
    import pathlib

    import yaml

    from boerdi.domain.config_models.ablauf import AblaufArea
    from boerdi.services.ablauf import vorbelegung as vb

    seed = pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "themenbaum.yaml"
    ablauf = AblaufArea.model_validate(yaml.safe_load(seed.read_text(encoding="utf-8")))
    schritt = next(s for s in ablauf.schritte if s.id == sid)

    async def lader(name):
        return teile.get(name)

    return asyncio.run(vb.vorbelegung(schritt, lader, [k for k, v in teile.items()
                                                       if isinstance(v, str)], "de",
                                      ablauf=ablauf))


def _auswahl_teile(strukturdokumente: int) -> dict:
    from boerdi.services.dokumente import strukturdokument_teil as sd

    teile = {"grundlage": "Meine Ordner", "zweck": "Unterricht planen",
             "struktur": {"block_id": "blockbsp01",
                          "zahlen": {"ordner": 1, "dateien": 17, "inhalte": 16,
                                     "strukturdokumente": strukturdokumente}},
             "metadaten": bsp.teil()}
    if strukturdokumente:
        teile[sd.TEIL] = sd.wert([sd.chatbot(_LEHRPLAN, "Rahmenlehrplan Erdkunde.pdf")])
    return teile


def test_gliederung_und_material_das_thema_kommt_aus_der_gliederung():
    """``entwurf_dokument`` sagt der KI „thema ist vorbelegt“ (``thema`` ist Pflicht) — auch wenn
    neben der Gliederung Material derselben Auswahl gelesen ist (``metadaten``)."""
    assert _belegt(_auswahl_teile(1), "entwurf_dokument")["thema"] == "Rahmenlehrplan Erdkunde"


def test_nur_material_bleibt_ohne_thema():
    """Gegenprobe: der reine Material-Weg leitet das Thema weiter aus den Inhalten ab (KI)."""
    assert "thema" not in _belegt(_auswahl_teile(0), "entwurf_inhalte")


def test_ein_dokument_ohne_gliederung_in_der_auswahl_zaehlt_nicht():
    """Ein ``strukturdokument`` neben einer Auswahl ohne Gliederung (etwa nur Namen gesendet oder
    ein Rest) belegt beim Material kein Thema vor — gebunden an die Auswahl wie E4."""
    from boerdi.services.dokumente import strukturdokument_teil as sd

    teile = {**_auswahl_teile(0),
             sd.TEIL: sd.wert([sd.chatbot(_LEHRPLAN, "Alt.pdf")])}
    assert "thema" not in _belegt(teile, "entwurf_inhalte")
