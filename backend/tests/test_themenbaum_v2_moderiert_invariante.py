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
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2 import treiber, vokabular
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
    # Plan 2026-12-16 (MS-2): Fach, Stufe und Zielgruppe als Listen — Freitext ohne Treffer geht
    # nie hinaus, nur Vokabular-URIs im ``frame``
    "listen": {"args": {"thema": "Optik Zq15", "tiefe": 1,
                        "fach": ["Physik", "Fach Zq16"],
                        "bildungsstufe": ["Sekundarstufe I", "Stufe Zq17"],
                        "zielgruppe": ["Lehrer/in", "Rolle Zq18"]},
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


def _pruefen(fall: str, gesendet: str, anfragen: list[dict[str, Any]], moderiert: list[str],
             vorgaben: str = "") -> None:
    # 1) jede Marke, die hinausging, stand vorher in einem moderierten Text
    marken = set(_MARKE.findall(gesendet))
    assert marken, "der Fall trägt keine Daten der Person"
    ungeprueft = marken - set(_MARKE.findall("\n".join(moderiert)))
    assert not ungeprueft, f"{fall}: ungeprüft gesendet: {sorted(ungeprueft)}"
    # 2) Texte der Person an der Vorlage gehen nie hinaus
    assert not _GEHEIM.findall(gesendet), f"{fall}: {sorted(set(_GEHEIM.findall(gesendet)))}"
    # 3) moderiert == gesendet: jeder Text der Anfrage steht so in einem moderierten Text (die
    #    Vorgaben der Redaktion vor den Hinweisen der Person sind kein Text der Person)
    for anfrage in anfragen:
        # 4) MS-2: der Rahmen trägt nur Vokabular-URIs (Listen), nie Freitext
        for schluessel, feld in (("discipline_uri", "fach"), ("educational_context_uri", "stufe"),
                                 ("intended_end_user_role_uri", "rolle")):
            werte = (anfrage.get("frame") or {}).get(schluessel) or []
            assert all(vokabular.kennt(feld, u) for u in werte), f"{fall}: {schluessel}"
        if vorgaben and isinstance(anfrage.get("hints"), dict):
            kontext = str(anfrage["hints"].get("context") or "")
            assert kontext.startswith(vorgaben), f"{fall}: Vorgaben nicht vorn"
            anfrage = {**anfrage, "hints": {**anfrage["hints"],
                                            "context": kontext.removeprefix(vorgaben)}}
        for text in _texte_der_anfrage(anfrage):
            if _ERSATZ.match(text) or not _MARKE.search(text):
                continue
            assert any(text in m for m in moderiert), f"{fall}: nicht so geprüft: {text[:80]!r}"


def _abfangen(monkeypatch, generator: bool, llm: Attrappe | None = None
              ) -> list[dict[str, Any]]:
    """Was an den Treiber geht — beim Treiber ``generator`` der Rumpf, wie er hinausginge
    (``mit_vorgaben``), das Ergebnis rechnet dann das Verfahren lokal (dieselbe Attrappe)."""
    anfragen: list[dict[str, Any]] = []
    if generator:
        monkeypatch.setenv("TOPIC_TREE_DRIVER", "generator")
        get_settings.cache_clear()

        async def vom_generator(anfrage, frist_s, transport, *, vorgaben="", **_k):
            anfragen.append(treiber.mit_vorgaben(treiber._rumpf(anfrage), vorgaben))  # noqa: SLF001
            return await treiber.erzeuge(anfrage, llm=llm, frist_s=frist_s)

        monkeypatch.setattr(treiber, "_vom_generator", vom_generator)
        return anfragen
    echt = treiber.erzeuge_baum

    async def merken(anfrage, **k):
        anfragen.append(anfrage)
        return await echt(anfrage, **k)

    monkeypatch.setattr(treiber, "erzeuge_baum", merken)
    return anfragen


def _alle_teile() -> dict[str, Any]:
    return {"metadaten": _metadaten(), "struktur": _struktur(),
            sd.TEIL: sd.wert([sd.chatbot("11111111-2222-4333-8444-555555555555", "LP.pdf")])}


@pytest.mark.parametrize("treiber_name", ["lokal", "generator"])
@pytest.mark.parametrize("fall", sorted(_FAELLE))
def test_kein_ungeprueftes_wort_erreicht_modell_oder_generator(
        lauf, monkeypatch, fall, treiber_name):  # noqa: F811
    """Backend-Review 2, B6: auch beim Treiber ``generator`` mit Vorgaben der Redaktion."""
    rufe, z = lauf
    f = _FAELLE[fall]
    generator = treiber_name == "generator"
    vorgaben = "Vorgabe der Redaktion: höchstens drei Ebenen." if generator else ""
    a = Attrappe(**f["llm"])
    anfragen = _abfangen(monkeypatch, generator, a)
    teile = {n: _alle_teile()[n] for n in f.get("teile", ())}
    try:
        erg = rufe(f["args"], teile=teile, attrappe=a,
                   dokument=_dokument() if f.get("dokument") else None,
                   vorlage=_vorlage(f["vorlage"]) if f.get("vorlage") else None,
                   vorgaben=vorgaben)
    finally:
        get_settings.cache_clear()
    assert erg.block is not None, erg.text
    assert anfragen and a.aufrufe
    moderiert = [_norm(t) for t in z["moderation"].texte]
    gesendet = "\n".join([*(f"{s}\n{u}" for _, s, u in a.aufrufe), repr(anfragen)])
    _pruefen(fall, gesendet, anfragen, moderiert, vorgaben)


# ── Backend-Review 2, B6: mehrere Gliederungsdokumente, Rückfall, Budget ─────────────────────────

_MD2 = "# Zweiter Plan Zq90\n\n## Wüsten Zq91\nSand Zq92 weht.\n\n## Meere Zq93\nSalz Zq94.\n"
_MD3 = "# Dritter Plan Zq95\n\n## Flüsse Zq96\nWasser Zq97 fließt.\n"
_MD4 = "# Vierter Plan Zq98\n\n## Berge Zq99\nFels Zq19 bricht.\n"


def _mehrere() -> stand.DokumentStand:
    einzeln = (("Erster Zq10.pdf", _MD), ("Zweiter Zq11.pdf", _MD2), ("Dritter Zq12.pdf", _MD3),
               ("Vierter Zq13.pdf", _MD4))
    md = "\n\n".join(t for _, t in einzeln)
    abschnitte, _ = gliederung(md)
    return stand.DokumentStand(upload_id="k1", name="Vier Zq14", format="pdf", befund={},
                               abschnitte=abschnitte, markdown=md, dokumente=4, einzeln=einzeln)


class _OhneUrteilImGanzen:
    """Der ganze Text bekommt kein Urteil (Stufe ``strukturentwurf_ganztext``); er zählt darum
    NICHT als geprüft — es gelten die (geprüften) Überschriften."""

    def __init__(self, geprueft: Any) -> None:
        self.geprueft, self.ohne = geprueft, []

    def __call__(self, stufe: str | None = None, **_k: Any):
        if stufe == "strukturentwurf_ganztext":
            async def leer(text: str, **_kk: Any) -> dict:
                self.ohne.append(text)
                return {}
            return leer
        return self.geprueft


@pytest.mark.parametrize("weg", ["mehrere", "ueberschriften", "budget"])
def test_dokumentwege_bleiben_geprueft(lauf, monkeypatch, weg):  # noqa: F811
    from boerdi.ui_module import dienst, dienst_quellen

    rufe, z = lauf
    anfragen = _abfangen(monkeypatch, False)
    if weg == "ueberschriften":
        monkeypatch.setattr(dienst, "_moderation", _OhneUrteilImGanzen(z["moderation"]))
    if weg == "budget":
        monkeypatch.setattr(dienst_quellen, "dokument_budget", lambda: 120)
    a = Attrappe(map_outline=_mapping)
    erg = rufe({"aus_dokument": True, "thema": "Thema Zq03"}, teile={},
               dokument=_mehrere() if weg != "ueberschriften" else _dokument(), attrappe=a)
    assert erg.block is not None, erg.text
    moderiert = [_norm(t) for t in z["moderation"].texte]
    gesendet = "\n".join([*(f"{s}\n{u}" for _, s, u in a.aufrufe), repr(anfragen)])
    _pruefen(weg, gesendet, anfragen, moderiert)
    if weg == "mehrere":
        assert "Zq98" not in gesendet and "nicht berücksichtigt" in erg.text   # nur drei
        assert {"Zq91", "Zq96"} <= set(_MARKE.findall(gesendet))
    if weg == "ueberschriften":
        assert "Zq22" not in gesendet and "Zq21" in gesendet          # Text weg, Überschrift da
        assert dienst_quellen.NUR_UEBERSCHRIFTEN_OHNE_URTEIL in erg.text
    if weg == "budget":
        assert "zu lang für das KI-Modell" in erg.text
        texte = [i["fulltext"]["text"] for an in anfragen for i in an.get("items") or []
                 if i.get("fulltext")]
        assert texte and sum(len(t) for t in texte) <= 120
