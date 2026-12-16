"""TV-8 (Review 1, MINOR 4 „Testqualität“): Invariante NV-8 für JEDEN Anwendungsfall.

Kein Text der Person oder aus WLO geht unmoderiert an das Modell oder an den Generator. Jeder
Eingang (Thema, Hinweise, Wunsch, Dokumentname und -text, Angaben der Gliederung, Titel,
Beschreibungen und Schlagworte der Materialien, Ordner- und Dateinamen) trägt eine Marke
``ZqNN``. Abgefangen werden die Anfrage an den Treiber (dieselbe ginge beim Treiber
``generator`` an den Dienst) und jeder Modell-Prompt des Nachbaus; jede Marke darin muss vorher in
einem moderierten Text gestanden haben. Zusätzlich muss jeder Text der Anfrage, der aus diesen
Daten stammt, wörtlich (bis auf Leerraum) Teil eines moderierten Texts sein — moderiert == gesendet
(Review 1, MAJOR 1).

Ausgenommen sind nur die sichtbaren Titel einer Vorlage (Marke ``VtNN``): die Kompaktfassung sah
die Prüfung beim Zurückschicken des Entwurfs (``strukturentwurf_v2``, Modulkopf). Texte der Person
an einer Vorlage (Marke ``VgNN``) gehen nie hinaus.
"""

from __future__ import annotations

import re
from typing import Any

import pytest

from boerdi.domain.dokument_gliederung import gliederung
from boerdi.services.dokumente import stand
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2 import treiber
from boerdi.themenbaum_v2.verfahren.status import ORDNER_TRENNER
from tests.helfer_baum import kurzform
from tests.helfer_themenbaum_verfahren import Attrappe, plan
from tests.test_ui_strukturentwurf_tv4 import (  # noqa: F401 — Fixture ``lauf``
    _gruppen,
    _mapping,
    _rueckmeldung_ergaenzen,
    _rueckmeldung_vertiefen,
    _unterthemen,
    lauf,
)

_BLOCK = "blockinv01"
_MARKE = re.compile(r"Zq\d\d")
_GEHEIM = re.compile(r"Vg\d\d")
_MD = ("# Lehrplan Zq20\n\n## Vulkane Zq21\nMagma Zq22 steigt auf.\n\n## Erdbeben Zq23\n"
       "Wellen Zq24 laufen.\n\n## Klima Zq25\nZonen Zq26 der Erde.\n")


def _metadaten() -> dict[str, Any]:
    inhalte: list[dict[str, Any]] = [
        {"i": n, "rolle": "inhalt", "titel": f"Material Zq3{n} " + "lang " * 40,
         "beschreibung": f"Beschreibung Zq4{n} " + "mehr " * 80,
         "schlagworte": [f"Wort Zq5{n}", f"Begriff  Zq6{n}"]} for n in range(3)]
    # Review 1, MAJOR 1: Angaben der Gliederung OHNE Titel — ihre Beschreibung ging ungeprüft
    inhalte.append({"i": 9, "rolle": "struktur", "titel": "",
                    "beschreibung": "Gliederungsangabe Zq70", "schlagworte": ["Plan Zq71"]})
    inhalte.append({"i": 8, "rolle": "struktur", "titel": "Lehrplan Zq72",
                    "beschreibung": "Mit Titel Zq73 " + "x " * 200, "schlagworte": []})
    return {"format": "wlo.metadaten@1", "inhalte": inhalte, "fehlend": [], "block_id": _BLOCK}


def _struktur() -> dict[str, Any]:
    return {"block_id": _BLOCK, "zahlen": {"ordner": 2, "dateien": 3, "inhalte": 3,
                                           "strukturdokumente": 1},
            "struktur": {"name": "Wurzel Zq80", "dateiliste": [], "kinder": [
                {"name": "Ordner Zq81", "dateiliste": [
                    {"i": 0, "name": "datei Zq82.pdf", "rolle": "inhalt"}],
                 "kinder": [{"name": "Unter Zq83", "kinder": [], "dateiliste": [
                     {"i": 1, "name": "datei Zq84.pdf", "rolle": "inhalt"}]}]},
                {"name": "Ordner Zq85", "kinder": [], "dateiliste": [
                    {"i": 2, "name": "datei Zq86.pdf", "rolle": "inhalt"}]}]}}


def _dokument() -> stand.DokumentStand:
    abschnitte, _ = gliederung(_MD)
    return stand.DokumentStand(upload_id="k1", name="Datei Zq27.pdf", format="pdf", befund={},
                               abschnitte=abschnitte, markdown=_MD)


def _vorlage(quelle: str = "ki") -> dict[str, Any]:
    return kurzform({
        "titel": "Entwurf Vt01", "quelle": quelle, "thema": "Entwurf Vt01",
        "beschreibung": "Notiz Vg01", **({"quelle_block": _BLOCK} if quelle == "ordner" else {}),
        "knoten": [{"id": "k1", "titel": "Punkt Vt02", "beschreibung": "Geheim Vg02",
                    "keywords": ["privat Vg03"], "inhalte": [{"i": 0, "name": "Name Vg04"}]},
                   {"id": "k2", "titel": "Punkt Vt03", "kinder": [
                       {"id": "k2-1", "titel": "Punkt Vt04"}, {"id": "k2-2", "titel": "Vt05"}]}],
        "nicht_zugeordnet": [{"i": 1, "name": "Rest Vg05"}]})


def _aendern(user: str) -> dict:
    return {"changes": [{"op": "add", "title": "Neu", "parent": None}], "questions": []}


_FAELLE: dict[str, dict[str, Any]] = {
    "thema": {"args": {"thema": "Vulkane Zq01", "hinweise": "Hinweis Zq02", "tiefe": 1},
              "llm": {"plan_structure": plan(("Eins", []), ("Zwei", []))}},
    "dokument": {"args": {"aus_dokument": True, "thema": "Thema Zq03"}, "dokument": True,
                 "teile": ("metadaten", "struktur"), "llm": {"map_outline": _mapping}},
    "inhalte": {"args": {"aus_inhalten": True, "thema": "Thema Zq04"},
                "teile": ("metadaten", "struktur"), "llm": {"group_contents": _gruppen}},
    "ordner": {"args": {"vorlage": True, "ordnung": "ordner"}, "vorlage": "ordner",
               "teile": ("metadaten", "struktur"),
               "llm": {"interpret_feedback": _rueckmeldung_vertiefen}},
    "beides": {"args": {"aus_dokument": True, "ordnung": "beides", "thema": "Thema Zq05"},
               "dokument": True, "teile": ("metadaten", "struktur"),
               "llm": {"map_outline": _mapping}},
    "ergaenzen": {"args": {"vorlage": True, "ordnung": "ordner"}, "vorlage": "ordner",
                  "dokument": True, "teile": ("metadaten", "struktur", sd.TEIL),
                  "llm": {"interpret_feedback": _rueckmeldung_ergaenzen,
                          "expand_nodes": _unterthemen}},
    "vertiefen": {"args": {"vorlage": True, "vertiefen": ["Punkt Vt02"],
                           "hinweise": "Hinweis Zq07"}, "vorlage": "ki",
                  "llm": {"interpret_feedback": _rueckmeldung_vertiefen}},
    "aendern": {"args": {"vorlage": True, "aendern": "Wunsch Zq06"}, "vorlage": "ki",
                "llm": {"interpret_feedback": _aendern}},
}


def _norm(text: str) -> str:
    return " ".join(str(text).split())


def _texte_der_anfrage(anfrage: dict[str, Any]) -> list[str]:
    """Alle Texte der Anfrage, die aus Daten der Person oder aus WLO stammen können."""
    aus: list[str] = [anfrage.get("topic") or "", (anfrage.get("hints") or {}).get("context") or "",
                      (anfrage.get("feedback") or {}).get("text") or ""]
    for item in anfrage.get("items") or []:
        props = item.get("properties") or {}
        aus += [*props.get(v2.TITEL, []), *props.get(v2.BESCHREIBUNG, []),
                *props.get(v2.SCHLAGWORTE, [])]
        aus.append((item.get("fulltext") or {}).get("text") or "")
        aus += str(item.get("path") or "").split(ORDNER_TRENNER)

    def ordner(liste: list[dict[str, Any]]) -> None:
        for f in liste:
            aus.append(f["title"])
            ordner(f.get("subcollections") or [])

    ordner(anfrage.get("folders") or [])
    return [t for t in (_norm(t) for t in aus) if t]


#: Ersatztitel des Chatbots, keine Texte der Person.
_ERSATZ = re.compile(r"^(Material \d+|Dokument)$")


@pytest.mark.parametrize("fall", sorted(_FAELLE))
def test_kein_ungeprueftes_wort_erreicht_modell_oder_generator(lauf, monkeypatch, fall):  # noqa: F811
    rufe, z = lauf
    f = _FAELLE[fall]
    anfragen: list[dict[str, Any]] = []
    echt = treiber.erzeuge_baum

    async def merken(anfrage, **k):
        anfragen.append(anfrage)
        return await echt(anfrage, **k)

    monkeypatch.setattr(treiber, "erzeuge_baum", merken)
    alle = {"metadaten": _metadaten(), "struktur": _struktur(),
            sd.TEIL: sd.wert([sd.chatbot("11111111-2222-4333-8444-555555555555", "LP.pdf")])}
    teile = {n: alle[n] for n in f.get("teile", ())}
    a = Attrappe(**f["llm"])
    erg = rufe(f["args"], teile=teile, attrappe=a,
               dokument=_dokument() if f.get("dokument") else None,
               vorlage=_vorlage(f["vorlage"]) if f.get("vorlage") else None)
    assert erg.block is not None, erg.text
    assert anfragen and a.aufrufe
    moderiert = [_norm(t) for t in z["moderation"].texte]
    gesendet = "\n".join([*(f"{s}\n{u}" for _, s, u in a.aufrufe), repr(anfragen)])
    # 1) jede Marke, die hinausging, stand vorher in einem moderierten Text
    marken = set(_MARKE.findall(gesendet))
    assert marken, "der Fall trägt keine Daten der Person"
    ungeprueft = marken - set(_MARKE.findall("\n".join(moderiert)))
    assert not ungeprueft, f"{fall}: ungeprüft gesendet: {sorted(ungeprueft)}"
    # 2) Texte der Person an der Vorlage gehen nie hinaus
    assert not _GEHEIM.findall(gesendet), f"{fall}: {sorted(set(_GEHEIM.findall(gesendet)))}"
    # 3) moderiert == gesendet: jeder Text der Anfrage steht so in einem moderierten Text
    for anfrage in anfragen:
        for text in _texte_der_anfrage(anfrage):
            if _ERSATZ.match(text) or not _MARKE.search(text):
                continue
            assert any(text in m for m in moderiert), f"{fall}: nicht so geprüft: {text[:80]!r}"
