"""Volltext-Regel des Nutzers (22.11.) — je Zeile ein Test.

- Inhalt, in WLO verarbeitet → nur Metadaten (Titel, Beschreibung, Schlagworte), nie der Volltext.
- Inhalt, hier im Chat (lokal) verarbeitet → der lokal gewandelte Volltext, gebunden an die Auswahl
  und gedeckelt, dazu die Kurzangaben (TV-4: als ``fulltext`` des Materials in der Anfrage v2).
- Gliederung / beides → Volltext und die Metadaten der Datei, falls gebildet (auch in WLO).
"""

from __future__ import annotations

from boerdi.services.ablauf import metadaten
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.ui_module import dienst_quellen
from tests import zuordnung_beispiel as bsp
from tests.test_themenbaum_kombiniert import _STRUKTUR, _vorbereiten, dokument_item
from tests.test_themenbaum_review1 import _rufe

_KNOTEN = "33333333-3333-4333-8333-333333333333"


def _mit_texten(monkeypatch, texte: dict[str, str]):
    """Der Dienst mit einem Lader für die lokal gewandelten Texte, der sich die Kennungen merkt."""
    from boerdi.ui_module import aufruf

    gefragt: list[list[str]] = []

    async def lade(kennungen):
        gefragt.append(list(kennungen))
        return {k: texte[k] for k in kennungen if k in texte}

    original = aufruf.Umgebung

    def umgebung(**kw):
        return original(**kw, inhalt_texte=lade)

    monkeypatch.setattr("tests.test_themenbaum_review1.Umgebung", umgebung)
    return gefragt


# ── Inhalt in WLO: nur Metadaten ────────────────────────────────────────────────────────────────

def test_inhalt_aus_wlo_bekommt_nie_einen_volltext(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    gefragt = _mit_texten(monkeypatch, {})
    _rufe(dienst, {"aus_inhalten": True}, {"struktur": _STRUKTUR,
                                           "metadaten": bsp.teil(mit_node_ids=True)})
    assert gefragt == [] and all("fulltext" not in i for i in gesehen["anfrage"]["items"])
    # kein Volltext-Weg: ein Inhalt in WLO ist nie ein Strukturdokument
    ablage = {"inhalte": [{"i": 0, "rolle": "inhalt", "stand": "stored", "node_id": _KNOTEN,
                           "titel": "Linsen.pdf"}]}
    assert sd.aus_ablage(ablage) == []


# ── Inhalt hier im Chat: der lokale Volltext, gebunden und gedeckelt ────────────────────────────

def test_inhalt_lokal_bekommt_seinen_text_gebunden(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    gefragt = _mit_texten(monkeypatch, {"up0000": "Schichtvulkan: Magma steigt auf.",
                                        "fremd": "GEHÖRT NICHT ZUR AUSWAHL"})
    _rufe(dienst, {"aus_inhalten": True}, {"struktur": _STRUKTUR, "metadaten": bsp.teil()})
    assert gefragt and set(gefragt[0]) == {f"up{n:04d}" for n in range(16)}
    texte = {i["id"]: i["fulltext"]["text"] for i in gesehen["anfrage"]["items"]
             if "fulltext" in i}
    assert texte == {"0": "Schichtvulkan: Magma steigt auf."}     # an seinem Material
    assert any("Magma steigt auf" in t for t in gesehen["geprueft"])
    # eine andere Auswahl: kein Text
    gefragt.clear()
    _rufe(dienst, {"aus_inhalten": True},
          {"struktur": _STRUKTUR, "metadaten": bsp.teil(block_id="anderes01")})
    assert gefragt == []


def test_inhalt_lokal_ist_gedeckelt_und_sagt_es(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    _mit_texten(monkeypatch, {f"up{n:04d}": "x" * 30_000 for n in range(16)})
    erg = _rufe(dienst, {"aus_inhalten": True}, {"struktur": _STRUKTUR, "metadaten": bsp.teil()})
    texte = [i["fulltext"]["text"] for i in gesehen["anfrage"]["items"] if "fulltext" in i]
    # TV-4: höchstens TEXTE_HOECHSTENS Texte, je höchstens TEXT_ZEICHEN
    assert len(texte) == dienst_quellen.TEXTE_HOECHSTENS
    assert all(len(t) == dienst_quellen.TEXT_ZEICHEN for t in texte)
    assert "Kurzangaben" in erg.text


def test_inhalt_lokal_abgewiesen_bleibt_bei_den_kurzangaben(monkeypatch):
    from boerdi.ui_module import dienst as modul

    dienst, gesehen = _vorbereiten(monkeypatch)
    _mit_texten(monkeypatch, {"up0000": "VERBOTEN"})

    async def text_abweisen(text, *_a, **_k):
        return "abgewiesen" if "VERBOTEN" in text else None

    monkeypatch.setattr(modul, "_ganztext_pruefen", text_abweisen)
    erg = _rufe(dienst, {"aus_inhalten": True}, {"struktur": _STRUKTUR, "metadaten": bsp.teil()})
    assert erg.block is not None
    assert all("fulltext" not in i for i in gesehen["anfrage"]["items"])
    assert dienst_quellen.texte_weg("abgewiesen") in erg.text


# ── Gliederung / beides: Volltext und Metadaten ─────────────────────────────────────────────────

def test_gliederung_aus_wlo_bringt_ihre_metadaten_mit(monkeypatch):
    dienst, gesehen = _vorbereiten(monkeypatch)
    teil = bsp.teil(mit_node_ids=True)
    teil["inhalte"].append({"node_id": _KNOTEN, "i": 16, "rolle": "struktur",
                            "titel": "Rahmenlehrplan Erdkunde", "beschreibung": "Sek I, Hessen",
                            "schlagworte": ["Lehrplan"]})
    _rufe(dienst, {"aus_dokument": True}, {"struktur": _STRUKTUR, "metadaten": teil})
    # TV-4: als Angaben am Strukturdokument der Anfrage — vorher moderiert
    props = dokument_item(gesehen["anfrage"])["properties"]
    angaben = props["cm:description"][0]
    assert "Rahmenlehrplan Erdkunde" in angaben and "Sek I, Hessen" in angaben
    assert props["cclom:general_keyword"] == ["Lehrplan"]
    assert "Schichtvulkans" not in angaben          # nur die der Gliederung
    assert any("Sek I, Hessen" in t and "Schichtvulkans" not in t for t in gesehen["geprueft"])


def test_abgewiesene_angaben_der_gliederung_fallen_allein_weg(monkeypatch):
    """TV-4 (NV-8, Review-Runde 2, MINOR 6): die Angaben der Gliederung sind ein eigener Zusatz —
    abgewiesen fallen nur sie weg, die Materialien bleiben."""
    from boerdi.ui_module import dienst as modul
    from tests.test_themenbaum_kombiniert import materialien

    dienst, gesehen = _vorbereiten(monkeypatch)

    async def angaben_abweisen(text, *_a, **_k):
        return "abgewiesen" if "Sek I, Hessen" in text else None

    monkeypatch.setattr(modul, "_ebene_eins_pruefen", angaben_abweisen)
    teil = bsp.teil(mit_node_ids=True)
    teil["inhalte"].append({"node_id": _KNOTEN, "i": 16, "rolle": "struktur",
                            "titel": "Rahmenlehrplan Erdkunde", "beschreibung": "Sek I, Hessen"})
    erg = _rufe(dienst, {"aus_dokument": True}, {"struktur": _STRUKTUR, "metadaten": teil})
    assert erg.block is not None
    assert "cm:description" not in dokument_item(gesehen["anfrage"])["properties"]
    assert len(materialien(gesehen["anfrage"])) == 16
    assert "Die Angaben zur Gliederung" in erg.text


def test_beides_ist_volltext_und_material():
    ablage = {"inhalte": [{"i": 0, "rolle": "beides", "stand": "stored", "node_id": _KNOTEN,
                           "titel": "Skript.pdf"}]}
    assert [e["ref"] for e in sd.aus_ablage(ablage)] == [_KNOTEN]        # Volltext (Gliederung)
    teil = {"format": "wlo.metadaten@1", "inhalte": [
        {"node_id": _KNOTEN, "i": 0, "rolle": "beides", "titel": "Skript"}]}
    assert [e["titel"] for e in metadaten.materialien(teil)] == ["Skript"]   # Material (E9)
