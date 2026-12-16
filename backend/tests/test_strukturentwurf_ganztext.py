"""Plan 2026-11-19, A4 (E2, Befund S4), TV-4/TV-4b: der ganze Text eines Dokuments geht an das
Verfahren v2 — vorher moderiert.

Was ganz an das Modell geht (``items[].fulltext``, bis ``GLIEDERUNG_MAX_ZEICHEN``), ist vorher
geprüft: in Stücken zu ``STUECK_ZEICHEN`` mit Überlappung, nacheinander, unter eigener Stufe und
an die Frist gebunden. Läuft die Moderation im Modus ``open`` ab oder fehlt ein Urteil, geht nur
die (geprüfte) Gliederung (Weg „gliederung“, drittes Review A, MAJOR 4).

TV-6: die Tests der Aufforderung des alten Verfahrens (Ebene 1 mit ganzem Text unter 100 000
Zeichen, Zusage ``ganz_moderiert``, Vorwärmen) sind mit ihm entfallen.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from boerdi.domain.dokument_gliederung import gliederung
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import dienst as modul_dienst
from boerdi.ui_module import dienst_ganztext, katalog
from boerdi.ui_module.aufruf import Umgebung
from tests.test_strukturentwurf_dokument import _MD


def _dokument(md: str = _MD, **mehr: Any):
    abschnitte, _ = gliederung(md)
    return SimpleNamespace(markdown=md, abschnitte=abschnitte, **mehr)


def _lang(zeichen: int) -> str:
    absatz = "Lernfeld Kunden beraten und Brillen anpassen. " * 20
    teile = [f"## Lernfeld {i}\n{absatz}\n" for i in range(1, zeichen // len(absatz) + 2)]
    return ("# Rahmenlehrplan\n" + "".join(teile))[:zeichen]


# ── Moderation (E2) ──────────────────────────────────────────────────────────────────────────────

class Moderation:
    """TV-8: das Thema (``Optik``) prüft der Dienst zuletzt eigens — es zählt hier nicht mit."""

    def __init__(self, urteil=lambda n, text: {"flagged": False}, pause: float = 0.0) -> None:
        self.urteil, self.pause = urteil, pause
        self.texte: list[str] = []
        self.thema: list[str] = []
        self.zugleich = self.hoechstens = 0

    async def __call__(self, text: str) -> dict:
        if text == "Optik":
            self.thema.append(text)
            return {"flagged": False}
        self.texte.append(text)
        self.zugleich += 1
        self.hoechstens = max(self.hoechstens, self.zugleich)
        try:
            await asyncio.sleep(self.pause)
            return self.urteil(len(self.texte), text)
        finally:
            self.zugleich -= 1


@pytest.fixture
def gerufen(monkeypatch):
    """TV-4: die Aufrufe des Verfahrens v2 (Attrappe, Grund ``test``)."""
    from tests.helfer_strukturentwurf_v2 import einsetzen

    return einsetzen(monkeypatch, grund="test").aufrufe


def _text(aufruf: dict) -> str:
    """Was vom Dokument an das Verfahren ging (``items[].fulltext`` des Dokuments)."""
    [dok] = [i for i in aufruf["anfrage"]["items"] if i["id"] == "dokument"]
    return dok["fulltext"]["text"]


def _nur_ueberschriften(text: str) -> bool:
    return bool(text) and all(z.lstrip().startswith("#") for z in text.splitlines() if z.strip())


def _rufe(monkeypatch, dokument, moderation: Moderation):
    monkeypatch.setattr(modul_dienst, "_moderation", lambda *_: moderation)

    async def lader():
        return dokument

    return asyncio.run(modul_dienst.aufruf(katalog.katalog()["ui_strukturentwurf"],
                                           {"thema": "Optik", "aus_dokument": True},
                                           Umgebung(dokument=lader)))


def test_der_ganze_text_wird_in_stuecken_moderiert(monkeypatch, gerufen):
    md = _lang(2 * dienst_ganztext.STUECK_ZEICHEN + 500)
    moderation = Moderation()
    erg = _rufe(monkeypatch, _dokument(md), moderation)
    assert erg.outcome.error == "test" and len(gerufen) == 1      # geprüft, dann erzeugt
    assert _text(gerufen[0]) == md                                # der Weg „ganz“
    assert len(moderation.texte) == 3
    assert all(len(t) <= dienst_ganztext.STUECK_ZEICHEN for t in moderation.texte)
    # Review A, NIT 12: benachbarte Stücke überlappen — ein Wort auf der Grenze steht ganz in einem
    ueber = dienst_ganztext.UEBERLAPPUNG
    assert moderation.texte[0][-ueber:] == moderation.texte[1][:ueber]
    assert moderation.texte[0] + "".join(t[ueber:] for t in moderation.texte[1:]) == md


def test_ein_stueck_ist_nie_nur_teilweise_geprueft():
    """Review A, MAJOR 2: ein Stück passt in EINEN Aufruf der Moderation ohne ``teilweise``
    (``safety/moderation``: 8 Abschnitte zu 4 000 mit 200 Überlappung)."""
    from boerdi.services.safety import moderation

    teile, ganz = moderation._abschnitte("x" * dienst_ganztext.STUECK_ZEICHEN)
    assert ganz and len(teile) <= moderation._MAX_ABSCHNITTE


def test_100_000_zeichen_in_vier_aufrufen(monkeypatch, gerufen):
    moderation = Moderation()
    _rufe(monkeypatch, _dokument(_lang(100_000)), moderation)
    assert len(moderation.texte) == 4


def test_teilweise_gilt_als_kein_urteil(monkeypatch, gerufen):
    monkeypatch.setenv("MODERATION_FAILURE_MODE", "closed")
    get_settings.cache_clear()
    try:
        erg = _rufe(monkeypatch, _dokument(),
                    Moderation(lambda n, text: {"flagged": False, "teilweise": True}))
    finally:
        get_settings.cache_clear()
    assert erg.outcome.error == "pruefung_fehlt" and gerufen == []


def test_ein_abgewiesenes_stueck_verhindert_den_entwurf(monkeypatch, gerufen):
    md = _lang(2 * dienst_ganztext.STUECK_ZEICHEN + 500)
    moderation = Moderation(lambda n, text: {"flagged": "Lernfeld 30" in text})
    erg = _rufe(monkeypatch, _dokument(md), moderation)
    assert erg.block is None and erg.outcome.error == "abgewiesen" and gerufen == []


@pytest.mark.parametrize(("modus", "fehler", "erzeugt"), [
    ("closed", "pruefung_fehlt", False), ("open", "test", True)])
def test_ausfall_der_moderation_nach_dem_modus(monkeypatch, gerufen, modus, fehler, erzeugt):
    monkeypatch.setenv("MODERATION_FAILURE_MODE", modus)
    get_settings.cache_clear()
    try:
        erg = _rufe(monkeypatch, _dokument(), Moderation(lambda n, text: {}))
    finally:
        get_settings.cache_clear()
    assert erg.outcome.error == fehler and bool(gerufen) is erzeugt
    if erzeugt:   # Viertes Review A, MINOR 7: ohne Urteil nie „ganz“ ungeprüft — Weg „gliederung“
        assert _nur_ueberschriften(_text(gerufen[0])) and _text(gerufen[0]) != _MD


def test_ein_platz_je_entwurf(monkeypatch, gerufen):
    """Review A, MAJOR 2: die Moderation teilt ihre Plätze mit den Chat-Zügen aller Personen — ein
    Entwurf prüft nacheinander (wie die Auszüge, Review Q4, Befund 1)."""
    moderation = Moderation(pause=0.01)
    _rufe(monkeypatch, _dokument(_lang(3 * dienst_ganztext.STUECK_ZEICHEN)), moderation)
    assert len(moderation.texte) >= 3 and moderation.hoechstens == 1


def test_ueber_der_grenze_bis_zur_grenze_ganz_moderiert(monkeypatch, gerufen):
    """TV-4b (Nutzer 15.12.): früher gingen über 100 000 Zeichen nur die Überschriften; jetzt
    geht ein Gliederungsdokument bis zur Grenze ganz — und genau dieser Text ist ganz geprüft."""
    from boerdi.themenbaum_v2 import anfrage_quellen

    monkeypatch.setattr(anfrage_quellen, "GLIEDERUNG_MAX_ZEICHEN", 50_000)
    moderation = Moderation()
    md = _lang(80_000)
    _rufe(monkeypatch, _dokument(md), moderation)
    assert len(gerufen) == 1
    gesendet = _text(gerufen[0])
    assert gesendet == md[:50_000]
    ueber = dienst_ganztext.UEBERLAPPUNG
    assert moderation.texte[0] + "".join(t[ueber:] for t in moderation.texte[1:]) == gesendet


def test_ein_ungepruefter_text_wird_ebenfalls_ganz_moderiert(monkeypatch, gerufen):
    moderation = Moderation()
    _rufe(monkeypatch, _dokument(ungeprueft=True), moderation)
    # erst Übersicht und Anfang (wie bisher), dann das Ganze
    assert len(moderation.texte) == 2 and moderation.texte[1] == _MD


@pytest.mark.parametrize(("urteil", "grund"), [
    (lambda n, text: {"flagged": True}, "abgewiesen"), (lambda n, text: {}, "pruefung_fehlt")])
def test_die_saetze_nennen_das_dokument_nicht_materialien(monkeypatch, gerufen, urteil, grund):
    """Review A (vorbestehend): ``abgewiesen``/``pruefung_fehlt`` sprachen von „Materialien“ — beim
    Dokument eigene Sätze."""
    monkeypatch.setenv("MODERATION_FAILURE_MODE", "closed")
    get_settings.cache_clear()
    try:
        erg = _rufe(monkeypatch, _dokument(), Moderation(urteil))
    finally:
        get_settings.cache_clear()
    assert erg.outcome.error == grund
    assert "Dokument" in erg.text and "Materialien" not in erg.text


@pytest.mark.parametrize(("modus", "fehler", "erzeugt"), [
    ("closed", "pruefung_fehlt", False), ("open", "test", True)])
def test_eine_langsame_moderation_haelt_die_frist(monkeypatch, gerufen, modus, fehler, erzeugt):
    """Zweites Review A, MINOR 4: die Ganztext-Moderation (bis 4 Aufrufe) endet vor der Frist des
    Dienstes; läuft sie ab, entscheidet ``MODERATION_FAILURE_MODE``. TV-4: auch die Prüfung der
    Überschriften danach hält die Frist (``dienst_quellen.UEBERSCHRIFTEN_REST_S``)."""
    import time

    from boerdi.ui_module import dienst_quellen

    monkeypatch.setenv("MODERATION_FAILURE_MODE", modus)
    get_settings.cache_clear()
    monkeypatch.setattr(modul_dienst, "_moderation", lambda *_: Moderation(pause=3.0))

    async def lader():
        return _dokument()

    async def los():
        ende = (asyncio.get_running_loop().time() + modul_dienst.RESERVE_S
                + dienst_quellen.UEBERSCHRIFTEN_REST_S + 0.3)
        return await modul_dienst.aufruf(katalog.katalog()["ui_strukturentwurf"],
                                         {"thema": "Optik", "aus_dokument": True},
                                         Umgebung(dokument=lader, frist_ende=ende))
    t0 = time.monotonic()
    try:
        erg = asyncio.run(los())
    finally:
        get_settings.cache_clear()
    assert time.monotonic() - t0 < 2.0
    assert erg.outcome.error == fehler and bool(gerufen) is erzeugt
    if erzeugt:   # MINOR 7 / MAJOR 4: nach Ablauf der Frist der Weg „gliederung“
        assert _nur_ueberschriften(_text(gerufen[0]))


def test_der_ganze_text_hat_eine_eigene_moderationsstufe(monkeypatch, gerufen):
    """Zweites Review A, NIT 11: gezählt unter ``strukturentwurf_ganztext`` (nicht im Alarm der Züge
    und getrennt von den Auszügen)."""
    from boerdi.services.safety import moderation

    stufen: list[str] = []

    async def moderate(text, *, stufe="openai_moderation"):
        stufen.append(stufe)
        return {"flagged": False}

    monkeypatch.setattr(moderation, "moderate", moderate)

    async def lader():
        return _dokument()

    asyncio.run(modul_dienst.aufruf(katalog.katalog()["ui_strukturentwurf"],
                                    {"thema": "Optik", "aus_dokument": True},
                                    Umgebung(dokument=lader)))
    # TV-8: das Thema unter der Stufe der kurzen Texte — seit Backend-Review 2 (B9) zuerst
    assert stufen == ["strukturentwurf_auszug", "strukturentwurf_ganztext"] and len(gerufen) == 1


@pytest.mark.parametrize(("modus", "block"), [("open", True), ("closed", False)])
def test_im_modus_open_nach_ablauf_ein_entwurf_auf_dem_weg_gliederung(monkeypatch, modus, block):
    """Drittes Review A, MAJOR 4: mit dem ECHTEN Verfahren (Attrappe nur als LLM, TV-4) — läuft
    die Moderation des ganzen Texts im Modus ``open`` ab, entsteht der Entwurf über den Weg
    „gliederung“ (nur die Überschriften), und dafür bleibt genug Zeit."""
    from boerdi.themenbaum_v2 import verfahren
    from boerdi.ui_module import dienst_quellen
    from tests.helfer_themenbaum_verfahren import Attrappe

    def mapping(user: str) -> dict:
        zeilen = [z.split(" | ") for z in user.splitlines() if " | Ebene " in z]
        return {"order": "Themenfelder", "levels": ["Feld"], "description": "Aus dem Text.",
                "nodes": [{"title": z[-1], "shorttitle": z[-1][:20], "section_ids": [z[0]]}
                          for z in zeilen[:3]]}

    monkeypatch.setenv("MODERATION_FAILURE_MODE", modus)
    monkeypatch.delenv("TOPIC_TREE_DRIVER", raising=False)
    get_settings.cache_clear()
    langsam = Moderation(pause=3.0)
    monkeypatch.setattr(modul_dienst, "_moderation", lambda *_: langsam)
    llm = Attrappe(map_outline=mapping)
    monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: llm)

    async def lader():
        return _dokument()

    async def los():
        jetzt = asyncio.get_running_loop().time()
        ende = jetzt + modul_dienst.RESERVE_S + dienst_quellen.UEBERSCHRIFTEN_REST_S + 0.3
        return await modul_dienst.aufruf(katalog.katalog()["ui_strukturentwurf"],
                                         {"thema": "Optik", "aus_dokument": True, "tiefe": 1},
                                         Umgebung(dokument=lader, frist_ende=ende))
    try:
        erg = asyncio.run(los())
    finally:
        get_settings.cache_clear()
    assert (erg.block is not None) is block, erg.text
    if block:
        gesendet = "\n".join(u for _, _, u in llm.aufrufe)
        assert "Mechanik" in gesendet and "Kräfte wirken" not in gesendet   # nie der ganze Text
        assert b.boerdi(erg.block.daten)["gelesen"][0]["weg"] == "gliederung"
    else:
        assert erg.outcome.error == "pruefung_fehlt" and llm.aufrufe == []
