"""TV-4 (Plan 2026-12-15): jede Erzeugung von ``ui_strukturentwurf`` über das Verfahren v2 —
Ende-zu-Ende über ``ui_module/dienst`` mit der LLM-Attrappe des Verfahrens.

Je Anwendungsfall (Thema, Dokument, Materialien, Vorlage vertiefen, Ordner + Dokument ergänzen,
Dokument + Material einsortieren, beides) und die Moderation vorher (NV-8): kein Text geht
unmoderiert an das Modell.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from boerdi.domain.dokument_gliederung import gliederung
from boerdi.services.dokumente import stand
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import verfahren
from boerdi.ui_module import dienst, dienst_ganztext, dienst_quellen
from boerdi.ui_module.aufruf import Umgebung
from boerdi.ui_module.katalog import katalog
from tests import zuordnung_beispiel as bsp
from tests.helfer_baum import gueltig, inhalte_an, kurzform
from tests.helfer_themenbaum_verfahren import Attrappe, plan

_MD = ("# Lehrplan Erdkunde\n\n## Vulkane\nMagma steigt auf.\n\n## Erdbeben\nWellen laufen.\n\n"
       "## Klima\nZonen der Erde.\n")
_BLOCK = "blockbsp01"
_STRUKTUR = {"block_id": _BLOCK, "zahlen": {"ordner": 3, "dateien": 16, "inhalte": 16,
                                            "strukturdokumente": 1},
             "struktur": {"name": "Erdkunde", "dateiliste": [], "kinder": [
                 {"name": "01_Vulkane", "kinder": [], "dateiliste": [
                     {"i": 0, "name": "schichtvulkan.pdf", "rolle": "inhalt"}]},
                 {"name": "Klima", "kinder": [], "dateiliste": [
                     {"i": 12, "name": "klimazonen.pdf", "rolle": "inhalt"}]}]}}
_LEHRPLAN = sd.wert([sd.chatbot("11111111-2222-4333-8444-555555555555", "Lehrplan.pdf")])


def _dokument(md: str = _MD, **mehr: Any) -> stand.DokumentStand:
    abschnitte, _ = gliederung(md)
    return stand.DokumentStand(upload_id="k1", name="Lehrplan.pdf", format="pdf", befund={},
                               abschnitte=abschnitte, markdown=md, **mehr)


def _mapping(user: str) -> dict:
    """``map_outline``: je Abschnitt der Ebene 2 ein Punkt (Kennungen aus der Gliederung)."""
    zeilen = [z.split(" | ") for z in user.splitlines() if " | Ebene 2" in z]
    return {"order": "Themenfelder", "levels": ["Feld"], "description": "Aus dem Lehrplan.",
            "nodes": [{"title": z[-1], "shorttitle": z[-1][:20], "section_ids": [z[0]]}
                      for z in zeilen]}


def _gruppen(_user: str) -> dict:
    return {"order": "Themen", "levels": ["Gruppe"], "description": "Aus den Materialien.",
            "groups": [{"title": t, "shorttitle": t, "description": f"{t} kurz.",
                        "keywords": [t]} for t in ("Vulkane", "Erdbeben", "Klima")]}


class _Moderation:
    """Merkt sich jeden geprüften Text; ``weise_ab``: Wort, das abgewiesen wird."""

    def __init__(self, weise_ab: str | None = None, ohne_urteil: bool = False) -> None:
        self.texte: list[str] = []
        self.weise_ab = weise_ab
        self.ohne_urteil = ohne_urteil

    async def __call__(self, text: str, **_k: Any) -> dict:
        self.texte.append(text)
        if self.weise_ab and self.weise_ab in text:
            return {"flagged": True}
        return {} if self.ohne_urteil else {"flagged": False}

    def sah(self, wort: str) -> bool:
        return any(wort in t for t in self.texte)


@pytest.fixture
def lauf(monkeypatch):
    """Dienst mit Attrappen: das Verfahren (lokal) mit der LLM-Attrappe, die Moderation."""
    monkeypatch.delenv("TOPIC_TREE_DRIVER", raising=False)
    get_settings.cache_clear()
    zustand: dict[str, Any] = {"moderation": _Moderation(), "attrappe": Attrappe()}
    monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: zustand["attrappe"])
    monkeypatch.setattr(dienst, "_moderation", lambda *_a, **_k: zustand["moderation"])

    def rufe(args: dict, *, teile: dict | None = None, dokument: Any = None,
             vorlage: dict | None = None, attrappe: Attrappe | None = None,
             moderation: _Moderation | None = None, **umgebung: Any):
        if attrappe is not None:
            zustand["attrappe"] = attrappe
        if moderation is not None:
            zustand["moderation"] = moderation

        async def lese(name):
            return (teile or {}).get(name)

        async def lade():
            return dokument

        return asyncio.run(dienst._strukturentwurf(
            katalog()["ui_strukturentwurf"], {"thema": "Erdkunde", **args},
            Umgebung(teile=lese if teile is not None else None,
                     dokument=lade if dokument is not None else None, vorlage=vorlage,
                     **umgebung)))

    yield rufe, zustand
    get_settings.cache_clear()


def _titel(daten: dict) -> list[str]:
    return [p.titel for p in b.punkte(daten)]


def _inhalte(daten: dict) -> dict[str, list[int]]:
    return {p.titel: [i["i"] for i in b.inhalte(daten, p.verweise)]
            for p in b.punkte(daten) if p.verweise}


# ── Thema ───────────────────────────────────────────────────────────────────────────────────────

def test_thema_ueber_das_verfahren(lauf):
    rufe, z = lauf
    a = Attrappe(plan_structure=plan(("Vulkane", ["Aufbau", "Ausbruch"]),
                                     ("Klima", ["Zonen", "Wandel"])))
    erg = rufe({"fach": "Geografie", "tiefe": 2}, attrappe=a, vorgaben="Regel der Redaktion")
    assert erg.block is not None, erg.text
    daten = gueltig(erg.block.daten)
    assert b.quelle(daten) == "ki" and b.boerdi(daten)["thema"] == "Erdkunde"
    assert _titel(daten) == ["Vulkane", "Aufbau", "Ausbruch", "Klima", "Zonen", "Wandel"]
    assert a.zahl("plan_structure") == 1
    # TV-1: die Vorgaben des Ablaufs im Systemteil, nicht in der Anfrage
    assert any("Regel der Redaktion" in s for _, s, _ in a.aufrufe)
    assert "gelesen" not in b.boerdi(daten)


def test_ausfall_des_modells_nennt_den_grund(lauf):
    rufe, _ = lauf
    erg = rufe({}, attrappe=Attrappe())          # plan_structure fehlt → Schritt scheitert
    assert erg.block is None and erg.outcome.status == "error"


# ── Dokument ────────────────────────────────────────────────────────────────────────────────────

def test_dokument_ganz_moderiert_mit_fundstellen_und_rueckkontrolle(lauf):
    rufe, z = lauf
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(), attrappe=a)
    assert erg.block is not None, erg.text
    daten = gueltig(erg.block.daten)
    assert b.quelle(daten) == "dokument"
    assert [p.titel for p in b.oben(daten)] == ["Vulkane", "Erdbeben", "Klima"]
    k1 = b.oben(daten)[0].key
    assert b.boerdi(daten)["knoten"][k1]["fundstelle"] == "Vulkane"
    assert b.boerdi(daten)["gelesen"][0]["weg"] == "ganz"
    # NV-8: der ganze Text war vorher in der Moderation; erst dann das Modell
    assert z["moderation"].sah("Magma steigt auf.")
    assert "Magma steigt auf." in a.users("describe_nodes")[0]       # Abschnittstext als Auszug


def test_dokument_abgewiesen_erreicht_kein_modell(lauf):
    rufe, _ = lauf
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(), attrappe=a,
               moderation=_Moderation(weise_ab="Magma"))
    assert erg.block is None and erg.outcome.error == "abgewiesen"
    assert a.aufrufe == []


def test_dokument_ohne_urteil_geht_nur_mit_ueberschriften(lauf, monkeypatch):
    """Modus ``open``: ohne Urteil über den ganzen Text nur die Überschriften (Weg „gliederung“)."""
    rufe, _ = lauf
    monkeypatch.setenv("MODERATION_FAILURE_MODE", "open")
    get_settings.cache_clear()
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(), attrappe=a,
               moderation=_Moderation(ohne_urteil=True))
    assert erg.block is not None, erg.text
    assert b.boerdi(gueltig(erg.block.daten))["gelesen"][0]["weg"] == "gliederung"
    gesendet = "\n".join(u for _, _, u in a.aufrufe)
    assert "Magma steigt auf." not in gesendet and "Vulkane" in gesendet


def test_dokument_ohne_urteil_im_modus_closed_scheitert(lauf, monkeypatch):
    rufe, _ = lauf
    monkeypatch.setenv("MODERATION_FAILURE_MODE", "closed")
    get_settings.cache_clear()
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(), attrappe=a,
               moderation=_Moderation(ohne_urteil=True))
    assert erg.block is None and erg.outcome.error == "pruefung_fehlt"
    assert a.aufrufe == []


def test_langes_dokument_bis_zur_grenze_ganz(lauf, monkeypatch):
    """TV-4b (Nutzer 15.12.): ein langes Dokument geht bis zur Grenze ganz (früher über 100 000
    Zeichen nur die Überschriften) — der Rest weder in die Moderation noch an das Modell."""
    from boerdi.themenbaum_v2 import anfrage_quellen

    rufe, z = lauf
    monkeypatch.setattr(anfrage_quellen, "GLIEDERUNG_MAX_ZEICHEN", _MD.index("## Erdbeben"))
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(), attrappe=a)
    assert erg.block is not None, erg.text
    # Backend-Review 2, B8: die Rückkontrolle sagt „gekürzt“ und zählt nur, was hinausging
    [g] = b.boerdi(gueltig(erg.block.daten))["gelesen"]
    assert (g["weg"], g["zeichen"]) == ("gekuerzt", _MD.index("## Erdbeben"))
    gesendet = "\n".join(u for _, _, u in a.aufrufe)
    assert z["moderation"].sah("Magma steigt auf.") and "Magma steigt auf." in gesendet
    assert not z["moderation"].sah("Wellen laufen.") and "Wellen laufen." not in gesendet
    assert "ging gekürzt ein" in erg.text                       # Satz an die Person


# ── Materialien ─────────────────────────────────────────────────────────────────────────────────

def test_aus_inhalten_gruppiert_und_sortiert_ein(lauf):
    rufe, z = lauf
    a = Attrappe(group_contents=_gruppen)
    erg = rufe({"aus_inhalten": True, "thema": "Themen aus den bereitgestellten Dateien"},
               teile={"metadaten": bsp.teil(mit_node_ids=True)}, attrappe=a)
    assert erg.block is not None, erg.text
    daten = gueltig(erg.block.daten)
    assert b.quelle(daten) == "ki"
    assert [p.titel for p in b.oben(daten)] == ["Vulkane", "Erdbeben", "Klima"]
    # alle 16 Materialien zurück (die Attrappe sortiert alle zum ersten Punkt), mit node_id
    vulkane = inhalte_an(daten, b.oben(daten)[0].key)
    assert sorted(i["i"] for i in vulkane) == list(range(16))
    assert vulkane[0]["node_id"].startswith("00000000-") and vulkane[0]["name"]
    # NV-8: alle Angaben (auch die letzten) sah die Moderation vor dem Modell
    assert z["moderation"].sah("Present Perfect üben") and z["moderation"].sah("Lückentext")
    # Platzhalter-Thema: nicht als topic, das Thema wird der Titel (Durchtest r2-1)
    assert "bereitgestellten Dateien" not in a.users("group_contents")[0]
    assert b.boerdi(daten)["thema"] == b.titel(daten)


def test_aus_inhalten_abgewiesen(lauf):
    rufe, _ = lauf
    a = Attrappe(group_contents=_gruppen)
    erg = rufe({"aus_inhalten": True}, teile={"metadaten": bsp.teil()}, attrappe=a,
               moderation=_Moderation(weise_ab="Present Perfect"))
    assert erg.block is None and erg.outcome.error == "abgewiesen" and a.aufrufe == []


def test_aus_inhalten_mit_ordnern_ohne_volltexte(lauf):
    """TV-4b (Nutzer 15.12.): Materialien gehen nur mit Metadaten ein — ihre lokal gewandelten
    Texte werden gar nicht erst gelesen (also auch nicht moderiert oder gesendet)."""
    rufe, z = lauf
    gefragt: list[list[str]] = []

    async def texte(ids):
        gefragt.append(list(ids))
        return {u: f"Volltext {u} über Vulkane." for u in ids}

    a = Attrappe(group_contents=_gruppen)
    erg = rufe({"aus_inhalten": True}, teile={"metadaten": bsp.teil(), "struktur": _STRUKTUR},
               attrappe=a, inhalt_texte=texte)
    assert erg.block is not None, erg.text
    assert gefragt == []
    user = a.users("group_contents")[0]
    assert "Volltext" not in user and not z["moderation"].sah("Volltext up0000")
    assert "Present Perfect üben" in user                # die Metadaten gehen ein …
    assert z["moderation"].sah("Vulkane") and z["moderation"].sah("schichtvulkan.pdf")  # … geprüft


# ── Vorlage vertiefen ───────────────────────────────────────────────────────────────────────────

_VORLAGE = kurzform({"titel": "Erdkunde", "quelle": "ki", "thema": "Erdkunde", "knoten": [
    {"id": "k1", "titel": "Vulkane", "beschreibung": "Geheimer Text der Person."},
    {"id": "k2", "titel": "Klima", "kinder": [{"id": "k2-1", "titel": "Zonen"},
                                              {"id": "k2-2", "titel": "Wandel"}]}]})


def _rueckmeldung_vertiefen(user: str) -> dict:
    """Legt unter jedem genannten Schlüssel zwei Punkte an."""
    text = user.split("## Rückmeldung", 1)[1]
    keys = [t.split(":")[0].strip() for t in text.split("): ", 1)[1].split(";")]
    return {"changes": [{"op": "add", "title": f"Neu {n} {k}", "parent": k}
                        for k in keys for n in (1, 2)], "questions": []}


def test_vorlage_vertiefen_ueber_refine_ohne_texte_der_person(lauf):
    rufe, _ = lauf
    a = Attrappe(interpret_feedback=_rueckmeldung_vertiefen)
    erg = rufe({"vorlage": True}, vorlage=_VORLAGE, attrappe=a)
    assert erg.block is not None, erg.text
    daten = gueltig(erg.block.daten)
    k1 = b.oben(daten)[0]
    assert k1.key == "k1" and len(k1.kinder) == 2
    assert k1.beschreibung == "Geheimer Text der Person."          # kommt zurück …
    gesendet = "\n".join(u for _, _, u in a.aufrufe)
    assert "Geheimer Text" not in gesendet                         # … ging aber nie hinaus
    assert "k1:" not in gesendet and "k2-1" not in gesendet         # Ersatzkennungen
    # die Punkte der Vorlage bleiben (Kennung); neue tragen den Status ``new``
    assert [k["key"] for k in b.oben(daten)[1].kinder] == ["k2-1", "k2-2"]
    assert all(k["status"] == "new" for k in k1.kinder)
    assert all(p.status != "new" for p in b.oben(daten))


# ── Kombinationen ───────────────────────────────────────────────────────────────────────────────

def test_dokument_und_material_einsortieren(lauf):
    """Dokument + Materialien derselben Auswahl: Gliederung aus dem Dokument, die Materialien
    über ``assign_contents`` (früher Einbettung, NV-7)."""
    rufe, z = lauf
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(),
               teile={"struktur": _STRUKTUR, "metadaten": bsp.teil()}, attrappe=a)
    assert erg.block is not None, erg.text
    daten = gueltig(erg.block.daten)
    assert b.quelle(daten) == "dokument"
    assert sorted(_inhalte(daten)["Vulkane"]) == list(range(16))
    assert a.zahl("assign_contents") == 1
    assert z["moderation"].sah("Schichtvulkans")                    # Angaben vorher geprüft


def test_dokument_und_abgewiesene_materialien_fallen_allein_weg(lauf):
    rufe, _ = lauf
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(),
               teile={"struktur": _STRUKTUR, "metadaten": bsp.teil()}, attrappe=a,
               moderation=_Moderation(weise_ab="Present Perfect"))
    assert erg.block is not None
    assert "Deine Materialien gingen nicht" in erg.text
    assert a.zahl("assign_contents") == 0
    assert "Present Perfect" not in "\n".join(u for _, _, u in a.aufrufe)


def test_beides_mit_ordnern_und_materialien(lauf):
    rufe, z = lauf
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True, "ordnung": "beides"}, dokument=_dokument(),
               teile={"struktur": _STRUKTUR, "metadaten": bsp.teil()}, attrappe=a)
    assert erg.block is not None, erg.text
    assert z["moderation"].sah("Vulkane") and z["moderation"].sah("klimazonen.pdf")
    assert _inhalte(erg.block.daten)


def test_beides_ordner_abgewiesen_gehen_nicht_hinaus(lauf):
    rufe, _ = lauf
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True, "ordnung": "beides"}, dokument=_dokument(),
               teile={"struktur": _STRUKTUR, "metadaten": bsp.teil()}, attrappe=a,
               moderation=_Moderation(weise_ab="klimazonen.pdf"))
    assert erg.block is not None
    assert "Deine Ordner gingen nicht" in erg.text
    assert "klimazonen.pdf" not in "\n".join(u for _, _, u in a.aufrufe)


_ORDNER_KURZ = {"titel": "Erdkunde", "quelle": "ordner", "quelle_block": _BLOCK,
                "knoten": [
                    {"id": "k1", "titel": "Vulkane", "inhalte": [{"i": 0, "name": "a.pdf"}],
                     "kinder": [{"id": "k1-1", "titel": "Aufbau"},
                                {"id": "k1-2", "titel": "Ausbruch"}]},
                    {"id": "k2", "titel": "Klima", "kinder": [
                        {"id": "k2-1", "titel": "Zonen"}, {"id": "k2-2", "titel": "Wandel"}]}]}
_ORDNER_VORLAGE = kurzform(_ORDNER_KURZ)


def _rueckmeldung_ergaenzen(user: str) -> dict:
    """Legt an, was die Gliederung nennt und der Baum nicht hat (hier: Erdbeben)."""
    assert "Gliederung der Strukturdokumente" in user
    return {"changes": [{"op": "add", "title": "Erdbeben", "parent": None}], "questions": []}


def _unterthemen(user: str) -> dict:
    keys = [z.split("|")[0].removeprefix("- key:").strip() for z in user.splitlines()
            if z.startswith("- key:")]
    return {"nodes": [{"key": k, "children": [{"title": "Wellen", "shorttitle": "Wellen"},
                                              {"title": "Messung", "shorttitle": "Messung"}]}
                      for k in keys]}


def test_ordner_und_dokument_ergaenzen(lauf):
    """Vorlage aus den Ordnern + Gliederung: fehlende Themen des Dokuments kommen dazu (refine
    mit Strukturdokument, TV-4 im Nachbau); die Punkte der Ordner bleiben."""
    rufe, z = lauf
    a = Attrappe(interpret_feedback=_rueckmeldung_ergaenzen, expand_nodes=_unterthemen)
    erg = rufe({"vorlage": True, "ordnung": "ordner"}, vorlage=_ORDNER_VORLAGE,
               dokument=_dokument(), attrappe=a,
               teile={"struktur": _STRUKTUR, "metadaten": bsp.teil(), sd.TEIL: _LEHRPLAN})
    assert erg.block is not None, erg.text
    daten = gueltig(erg.block.daten)
    assert b.quelle(daten) == "ordner" and b.boerdi(daten)["quelle_block"] == _BLOCK
    titel = _titel(daten)
    assert titel[:3] == ["Vulkane", "Aufbau", "Ausbruch"] and "Erdbeben" in titel
    erdbeben = next(p for p in b.oben(daten) if p.titel == "Erdbeben")
    assert [k["title"] for k in erdbeben.kinder] == ["Wellen", "Messung"]
    assert 0 in _inhalte(daten)["Vulkane"]                          # Inhalt der Ordner bleibt
    assert z["moderation"].sah("Magma steigt auf.")                 # Dokument ganz geprüft
    # TV-4b (Nutzer 15.12.): mit der Gliederung geht der ganze Text an die Rückmeldung
    assert "Magma steigt auf." in a.users("interpret_feedback")[0]


def test_ordner_und_dokument_abgewiesen_bleibt_bei_den_ordnern(lauf):
    rufe, _ = lauf
    a = Attrappe(interpret_feedback=_rueckmeldung_vertiefen)
    flach = kurzform({**_ORDNER_KURZ, "knoten": [{**k, "kinder": []}
                                                 for k in _ORDNER_KURZ["knoten"]]})
    erg = rufe({"vorlage": True, "ordnung": "ordner"}, vorlage=flach,
               dokument=_dokument(), attrappe=a, moderation=_Moderation(weise_ab="Magma"),
               teile={"struktur": _STRUKTUR, "metadaten": bsp.teil(), sd.TEIL: _LEHRPLAN})
    assert erg.block is not None, erg.text          # es bleibt beim Vertiefen der Ordner
    assert dienst_quellen.OHNE_ERGAENZEN in erg.text
    gesendet = "\n".join(u for _, _, u in a.aufrufe)
    assert "Gliederung der Strukturdokumente" not in gesendet and "Magma" not in gesendet


def test_tv7_ergaenzen_texte_der_person_gehen_an_kein_modell(lauf, monkeypatch):
    """TV-7: beim Ergänzen geht die Vorlage als ``current_tree`` hinaus — ohne Beschreibungen,
    Schlagworte und die Beschreibung des Entwurfs der Person (die keine Moderation sah); sie
    kommen über den Schlüssel zurück. Geprüft an der Anfrage selbst (der Treiber ``generator``
    schickte sie ganz an den Dienst) und an jedem Modellaufruf."""
    from boerdi.themenbaum_v2 import treiber

    rufe, _ = lauf
    anfragen: list[dict] = []
    echt = treiber.erzeuge_baum

    async def merken(anfrage, **k):
        anfragen.append(anfrage)
        return await echt(anfrage, **k)

    monkeypatch.setattr(treiber, "erzeuge_baum", merken)
    a = Attrappe(interpret_feedback=_rueckmeldung_ergaenzen, expand_nodes=_unterthemen)
    vorlage = kurzform({**_ORDNER_KURZ, "beschreibung": "Geheime Entwurfsnotiz",
                        "knoten": [{**_ORDNER_KURZ["knoten"][0],
                                    "beschreibung": "Geheimer Ordnertext",
                                    "keywords": ["privatwort"]},
                                   _ORDNER_KURZ["knoten"][1]]})
    erg = rufe({"vorlage": True, "ordnung": "ordner"}, vorlage=vorlage, dokument=_dokument(),
               attrappe=a,
               teile={"struktur": _STRUKTUR, "metadaten": bsp.teil(), sd.TEIL: _LEHRPLAN})
    assert erg.block is not None, erg.text
    gesendet = "\n".join([*(f"{s}\n{u}" for _, s, u in a.aufrufe), repr(anfragen)])
    assert a.aufrufe and anfragen
    for geheim in ("Geheime Entwurfsnotiz", "Geheimer Ordnertext", "privatwort"):
        assert geheim not in gesendet
    vulkane = b.oben(gueltig(erg.block.daten))[0]
    assert vulkane.beschreibung == "Geheimer Ordnertext" and vulkane.schlagworte == ["privatwort"]


def test_tv7_vertiefen_punkte_jenseits_der_kompaktfassung_ohne_titel(lauf, monkeypatch):
    """TV-7: Punkte, die die Prüfung nicht sah (jenseits der Kompaktfassung), gehen beim Vertiefen
    nur gesperrt und ohne Titel hinaus und kommen unverändert zurück."""
    from boerdi.ui_module import strukturentwurf_text as st

    rufe, _ = lauf
    monkeypatch.setattr(st, "sichtbare_ids", lambda _d, *_a: {"k1"})
    a = Attrappe(interpret_feedback=_rueckmeldung_vertiefen)
    erg = rufe({"vorlage": True}, vorlage=_VORLAGE, attrappe=a)
    assert erg.block is not None, erg.text
    gesendet = "\n".join(f"{s}\n{u}" for _, s, u in a.aufrufe)
    for verborgen in ("Klima", "Zonen", "Wandel"):
        assert verborgen not in gesendet
    titel = [p.titel for p in b.punkte(gueltig(erg.block.daten))]
    assert {"Klima", "Zonen", "Wandel"} <= set(titel)


def test_tv7_current_tree_ohne_vorlage_ist_ein_programmfehler():
    from boerdi.services import strukturentwurf_v2 as v2_entwurf

    anfrage = {"mode": "refine", "use_case": "topic", "topic": "Erdkunde",
               "current_tree": {"title": "Erdkunde", "collection": []}}
    with pytest.raises(ValueError, match="current_tree ohne vorlage"):
        asyncio.run(v2_entwurf.erzeugen(anfrage, basis={}, frist_s=10))


# ── Werte, die die Anfrage nie erreichen ───────────────────────────────────────────────────────

def test_stueckweise_moderation_langer_texte(lauf, monkeypatch):
    """Ein Dokument über einem Stück geht in Stücken durch die Moderation."""
    rufe, z = lauf
    monkeypatch.setattr(dienst_ganztext, "STUECK_ZEICHEN", 40)
    monkeypatch.setattr(dienst_ganztext, "UEBERLAPPUNG", 5)
    erg = rufe({"aus_dokument": True}, dokument=_dokument(), attrappe=Attrappe(
        map_outline=_mapping))
    assert erg.block is not None
    assert len([t for t in z["moderation"].texte if len(t) <= 40]) >= 3
