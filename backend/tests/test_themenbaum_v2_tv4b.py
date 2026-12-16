"""TV-4b (Plan 2026-12-15, Nutzer 15.12.) — bewusste Abweichung vom Themenbaumgenerator:

A) Gliederungsdokumente (``use: structure`` mit Volltext) gehen KOMPLETT in die Planung (bis
   300 000 Zeichen je Dokument, höchstens drei Dokumente), mit den Abschnittskennungen.
B) Jeder Text, der so an das Modell geht, ist vorher VOLLSTÄNDIG (in Stücken) moderiert.
C) Normale Materialien gehen NUR mit Metadaten ein, nie mit Volltext oder Auszug.

Das Sprachmodell ist die Attrappe aus ``helfer_themenbaum_verfahren`` (zeichnet jeden Prompt auf).
"""

from __future__ import annotations

import asyncio
import re
from types import SimpleNamespace

from boerdi.themenbaum_v2 import anfrage_bau as ab
from boerdi.themenbaum_v2.verfahren import erzeuge
from boerdi.themenbaum_v2.verfahren.eingabe import (
    GLIEDERUNG_MAX_ZEICHEN,
    MAX_GLIEDERUNGSDOKUMENTE,
)
from boerdi.ui_module import dienst_ganztext, dienst_quellen
from tests.helfer_themenbaum_verfahren import Attrappe, codes, je_titel, titel

PHYSIK = "http://w3id.org/openeduhub/vocabs/discipline/460"
SEK1 = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"
_EBENE1 = re.compile(r"^(dokument[\w-]*:s\d+) \| Ebene 1 \| (.+)$", re.M)


def _absatz(marke: str, zeichen: int) -> str:
    satz = f"Im Abschnitt {marke} lernen die Schülerinnen und Schüler Neues. "
    return (satz * (zeichen // len(satz) + 1))[:zeichen].rstrip() + f" ENDE-{marke}."


def _lehrplan(abschnitte: int = 12, je: int = 5000) -> str:
    teile = ["# Rahmenlehrplan Physik", "Vorwort des Ministeriums VORSPANN-MARKE."]
    teile += [f"## Themenfeld {n}\n{_absatz(f'TF{n}', je)}" for n in range(1, abschnitte + 1)]
    return "\n\n".join(teile) + "\n"


def _zuordnung(user: str) -> dict:
    """``map_outline``: je Abschnitt der Ebene 1 der Gliederungsliste ein Knoten."""
    return {"order": "Themenfelder", "levels": ["Themenfeld"], "description": "Aus dem Plan.",
            "nodes": [{"title": t, "shorttitle": t[:20], "section_ids": [ref]}
                      for ref, t in _EBENE1.findall(user)]}


def _dokument_anfrage(*texte: str, **mehr) -> dict:
    items = [{"id": "dokument" if n == 0 else f"dokument-{'bcdefg'[n - 1]}", "use": ["structure"],
              "properties": {"cm:title": [f"Plan {n + 1}"]},
              "fulltext": {"format": "markdown", "text": t}} for n, t in enumerate(texte)]
    return {"mode": "create", "use_case": "document", "topic": "Physik", "items": items,
            "options": {"assign_contents": False}, **mehr}


# ── A: Gliederungsdokumente ganz in der Planung ─────────────────────────────────────────────────

async def test_lehrplan_mit_ueberschriften_geht_ganz_in_die_planung():
    md = _lehrplan()
    assert 55_000 < len(md) < 70_000
    a = Attrappe(map_outline=_zuordnung)
    r = await erzeuge(_dokument_anfrage(md), llm=a)
    prompt = a.users("map_outline")[0]
    # jeder Abschnittstext ganz — auch der letzte — und mit seiner Kennung
    for n in range(1, 13):
        assert _absatz(f"TF{n}", 5000) in prompt, n
    assert "ENDE-TF12." in prompt and "VORSPANN-MARKE" in prompt
    assert "[dokument:s13] Themenfeld 12" in prompt
    # die Zuordnung über section_ids bleibt erhalten (Fundstelle am Knoten)
    assert titel(r)[:12] == [f"Themenfeld {n}" for n in range(1, 13)]
    assert je_titel(r)["Themenfeld 12"]["origin"]["section"] == "Themenfeld 12"
    assert "OUTLINE_TRUNCATED" not in codes(r)


async def test_dokument_ohne_ueberschriften_geht_ganz_ein():
    text = "\n\n".join(_absatz(f"P{n}", 1000) for n in range(50))
    assert len(text) >= 50_000
    a = Attrappe(map_outline={"order": "Themen", "levels": ["Thema"], "description": "x",
                              "nodes": [{"title": t, "shorttitle": t} for t in ("A", "B", "C")]})
    await erzeuge(_dokument_anfrage(text), llm=a)
    prompt = a.users("map_outline")[0]
    assert text in prompt and "ENDE-P49." in prompt


async def test_ueberlanger_lehrplan_wird_auf_die_grenze_gekuerzt_mit_warnung():
    kopf = "# Plan\n\n## Teil A\n"
    md = kopf + "x" * (GLIEDERUNG_MAX_ZEICHEN - len(kopf) - 10) + "BIS-HIER" + "y" * 49_998
    md += "\n## Teil B\nJENSEITS-DER-GRENZE\n"
    assert len(md) > 350_000
    a = Attrappe(map_outline=_zuordnung)
    r = await erzeuge(_dokument_anfrage(md), llm=a)
    prompt = a.users("map_outline")[0]
    assert "BIS-HIER" in prompt and "JENSEITS-DER-GRENZE" not in prompt
    assert "OUTLINE_TRUNCATED" in codes(r)
    # … und im Chatbot: gekürzt auf die Grenze, mit Satz an die Person
    g = ab.anfrage_v2(ab.Eingaben(thema="Physik", dokument=SimpleNamespace(markdown=md, name="LP")))
    item = g.anfrage["items"][0]
    assert len(item["fulltext"]["text"]) == GLIEDERUNG_MAX_ZEICHEN
    assert any("300.000 Zeichen" in h for h in g.hinweise)


async def test_hoechstens_drei_gliederungsdokumente():
    docs = [f"# Plan {n}\n\n## Feld {n}\nINHALT-{n}.\n" for n in range(1, 5)]
    # im Chatbot: vier vereinte Dokumente → drei Strukturdokumente, Satz an die Person
    stand = SimpleNamespace(markdown="\n\n".join(docs), name="vier",
                            einzeln=tuple((f"LP{n}.pdf", d) for n, d in enumerate(docs, 1)))
    g = ab.anfrage_v2(ab.Eingaben(thema="Physik", dokument=stand))
    struktur = [i for i in g.anfrage["items"] if i.get("use") == ["structure"]]
    assert [i["id"] for i in struktur] == ["dokument", "dokument-b", "dokument-c"]
    assert len(struktur) == MAX_GLIEDERUNGSDOKUMENTE
    assert any("LP4.pdf" in h and "nicht berücksichtigt" in h for h in g.hinweise)
    # im Verfahren abgesichert: das vierte prägt den Baum nicht, nur sein Titel geht ein
    a = Attrappe(map_outline=_zuordnung)
    r = await erzeuge(_dokument_anfrage(*docs), llm=a)
    prompt = a.users("map_outline")[0]
    assert all(f"INHALT-{n}." in prompt for n in (1, 2, 3))
    assert "INHALT-4." not in prompt and "Plan 4" in prompt
    assert "INPUTS_TRUNCATED" in codes(r)


async def test_refine_ergaenzen_mit_lehrplan_bekommt_den_volltext():
    md = _lehrplan(abschnitte=4, je=3000)

    def rueckmeldung(user: str) -> dict:
        return {"changes": [{"op": "add", "title": "Themenfeld 4", "parent": None}],
                "questions": []}

    anfrage = {
        "mode": "refine", "use_case": "folders", "topic": "Physik",
        "current_tree": {"title": "Physik", "collection": [
            {"key": "k-a", "title": "Themenfeld 1", "shorttitle": "TF1",
             "properties": {"cm:description": ["Erstes Feld."]}}]},
        "items": [{"id": "dokument", "use": ["structure"], "properties": {"cm:title": ["LP"]},
                   "fulltext": {"format": "markdown", "text": md}}],
        "options": {"assign_contents": False}}
    a = Attrappe(interpret_feedback=rueckmeldung)
    await erzeuge(anfrage, llm=a)
    prompt = a.users("interpret_feedback")[0]
    assert all(_absatz(f"TF{n}", 3000) in prompt for n in range(1, 5))
    assert "[dokument:s5] Themenfeld 4" in prompt


# ── C: Materialien nur mit Metadaten ────────────────────────────────────────────────────────────

def _material(n: int) -> dict:
    return {"id": str(n), "properties": {
        "cm:title": [f"Material {n}"], "cm:description": [f"Beschreibung {n}."],
        "cclom:general_keyword": [f"Wort{n}a", f"Wort{n}b"],
        "ccm:taxonid": [PHYSIK], "ccm:educationalcontext": [SEK1]},
        "fulltext": {"format": "text", "text": f"GEHEIMER-VOLLTEXT-SATZ {n} über Linsen."}}


async def test_300_materialien_nur_mit_metadaten():
    gruppen = {"order": "Themen", "levels": ["Gruppe"], "description": "x", "groups": [
        {"title": t, "shorttitle": t, "description": f"{t} kurz."}
        for t in ("Optik", "Mechanik", "Elektrik")]}
    a = Attrappe(group_contents=gruppen)
    anfrage = {"mode": "create", "use_case": "contents", "topic": "Physik",
               "items": [_material(n) for n in range(300)],
               "options": {"assign_contents": False}}
    r = await erzeuge(anfrage, llm=a)
    prompt = a.users("group_contents")[0]
    for n in range(300):
        assert f"Material {n} | Fach: Physik | Bildungsstufe: Sekundarstufe I | " \
               f"Beschreibung {n}." in prompt, n
        assert f"Wort{n}a, Wort{n}b" in prompt
    gesendet = "\n".join(u for _, _, u in a.aufrufe)
    assert "GEHEIMER-VOLLTEXT-SATZ" not in gesendet
    assert "INPUT_IGNORED" in codes(r)          # die Volltexte sind ausdrücklich nicht gelesen


async def test_ergaenzende_eingaben_ohne_grenze_von_50_und_ohne_auszug():
    from tests.helfer_themenbaum_verfahren import plan

    items = [{**_material(n), "use": ["structure"]} for n in range(120)]
    for i in items:
        del i["fulltext"]
    items[0]["fulltext"] = {"format": "markdown", "text": "# LP\n\n## Linsen\nGANZER-LP-TEXT."}
    a = Attrappe(plan_structure=plan(("Optik", ["Linsen", "Spiegel"]),
                                     ("Mechanik", ["Kraft", "Hebel"])))
    r = await erzeuge({"mode": "create", "use_case": "topic", "topic": "Physik", "items": items,
                       "options": {"assign_contents": False}}, llm=a)
    prompt = a.users("plan_structure")[0]
    assert all(f"Material {n} | " in prompt for n in range(120))
    assert "GANZER-LP-TEXT." in prompt            # Gliederungsdokument ganz
    assert "Auszug:" not in prompt and "INPUTS_TRUNCATED" not in codes(r)


def test_anfrage_bau_haengt_an_materialien_keinen_volltext():
    metadaten = {"format": "wlo.metadaten@1", "titel": "x", "fehlend": [], "inhalte": [
        {"i": n, "rolle": "inhalt", "titel": f"M{n}", "beschreibung": "kurz", "schlagworte": [],
         "faecher": ["Physik"], "stufen": [], "arten": [], "lizenz": ""} for n in range(300)]}
    g = ab.anfrage_v2(ab.Eingaben(thema="Physik", metadaten=metadaten, aus_inhalten=True))
    assert len(g.anfrage["items"]) == 300
    assert all("fulltext" not in i for i in g.anfrage["items"])
    assert not hasattr(ab.Eingaben(), "texte")


# ── B: Moderation vollständig ───────────────────────────────────────────────────────────────────

class _Pruefe:
    def __init__(self, verboten: str | None = None) -> None:
        self.stuecke: list[str] = []
        self.verboten = verboten

    async def __call__(self, text: str) -> str | None:
        self.stuecke.append(text)
        return "abgewiesen" if self.verboten and self.verboten in text else None


def _dokument_text(dokument, pruefe: _Pruefe):
    async def kurz(_t):
        return None

    async def ganz(text):
        return await dienst_ganztext.pruefen(text, pruefe)

    return asyncio.run(dienst_quellen.dokument_text(dokument, kurz, ganz))


def test_moderation_prueft_150000_zeichen_ganz_in_stuecken():
    md = "# LP\n\n" + _absatz("M", 150_000)
    pruefe = _Pruefe()
    erg = _dokument_text(SimpleNamespace(markdown=md, name="LP", abschnitte=[]), pruefe)
    assert erg.grund is None and erg.weg == "ganz"
    # TV-8: mit dem Namen davor (er geht als Titel des Dokuments hinaus)
    assert len(pruefe.stuecke) == len(dienst_ganztext.stuecke(f"LP\n{md}")) >= 5
    ueber = dienst_ganztext.UEBERLAPPUNG
    assert pruefe.stuecke[0] + "".join(s[ueber:] for s in pruefe.stuecke[1:]) == f"LP\n{md}"


def test_moderation_treffer_im_letzten_stueck_weist_ab():
    md = "# LP\n\n" + _absatz("M", 150_000) + " VERBOTEN"
    pruefe = _Pruefe(verboten="VERBOTEN")
    erg = _dokument_text(SimpleNamespace(markdown=md, name="LP", abschnitte=[]), pruefe)
    assert erg.grund == "abgewiesen"
    assert len(pruefe.stuecke) == len(dienst_ganztext.stuecke(md))      # bis zum Ende geprüft


def test_moderation_prueft_genau_was_hinausgeht():
    """Bis zu drei Dokumente, je bis zur Grenze — der Rest geht weder hinaus noch in die Prüfung."""
    lang = "a" * GLIEDERUNG_MAX_ZEICHEN + "HINTER-DER-GRENZE"
    einzeln = (("A", lang), ("B", "Text B"), ("C", "Text C"), ("D", "VIERTES-DOKUMENT"))
    pruefe = _Pruefe()
    stand = SimpleNamespace(markdown="egal", name="A, B, C, D", abschnitte=[], einzeln=einzeln)
    erg = _dokument_text(stand, pruefe)
    geprueft = "".join(pruefe.stuecke)
    assert erg.grund is None and "Text C" in geprueft
    assert "HINTER-DER-GRENZE" not in geprueft and "VIERTES-DOKUMENT" not in geprueft
    gebaut = ab.anfrage_v2(ab.Eingaben(thema="Physik", dokument=erg.als_eingabe()))
    gesendet = "".join(i["fulltext"]["text"] for i in gebaut.anfrage["items"])
    assert "HINTER-DER-GRENZE" not in gesendet and "VIERTES-DOKUMENT" not in gesendet
    assert all(i["fulltext"]["text"] in geprueft for i in gebaut.anfrage["items"])
