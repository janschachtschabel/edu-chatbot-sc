"""TE-5: das Verfahren v2 erzeugt Bäume je Use Case (Attrappe statt Sprachmodell)."""

from __future__ import annotations

import pytest

from boerdi.themenbaum_v2 import pruefung
from boerdi.themenbaum_v2.verfahren import AnfrageFehler, VerfahrenFehler, erzeuge
from boerdi.themenbaum_v2.verfahren.schritte.gliederung import parse_outline
from tests.helfer_themenbaum_verfahren import (
    Attrappe,
    alle_knoten,
    baum_keys,
    codes,
    ids_im_paket,
    je_titel,
    plan,
    titel,
)

PHYSIK = plan(("Optik", ["Licht", "Linsen", "Spiegel"]),
              ("Mechanik", ["Kraft", "Arbeit", "Energie"]),
              ("Wärmelehre", ["Temperatur", "Wärmeleitung", "Strahlung"]),
              ("Elektrizität", ["Strom", "Spannung", "Widerstand"]),
              ("Akustik", ["Schall", "Tonhöhe", "Lärm"]))
MATHE = "http://w3id.org/openeduhub/vocabs/discipline/380"
SEK1 = "http://w3id.org/openeduhub/vocabs/educationalContext/sekundarstufe_1"
LEHRER = "http://w3id.org/openeduhub/vocabs/intendedEndUserRole/teacher"

LEHRPLAN = """# Lehrplan Physik

## Optik
Licht breitet sich aus.
### Reflexion
Spiegel und Winkel.
### Brechung
Linsen und Prismen.

## Mechanik
Kräfte wirken.
### Kraft
Newton.
### Energie
Erhaltung.

## Elektrik
Strom fließt.
"""


def _thema(**mehr) -> dict:
    return {"mode": "create", "use_case": "topic", "topic": "Physik", **mehr}


async def test_topic_geruest_dann_beschreibungen_in_paketen():
    a = Attrappe(plan_structure=PHYSIK)
    r = await erzeuge(_thema(), llm=a)
    assert titel(r)[:4] == ["Optik", "Licht", "Linsen", "Spiegel"]
    assert len(alle_knoten(r)) == 20
    assert a.zahl("plan_structure") == 1
    assert a.zahl("describe_nodes") == 2          # 20 Knoten → 2 Pakete zu 10
    optik = r["collection"][0]
    assert optik["key"] == "k-optik" and optik["status"] == "new"
    assert optik["origin"] == {"type": "topic"}
    assert optik["properties"]["cm:description"][0].startswith("k-optik erklärt")
    assert optik["properties"]["ccm:collectionshorttitle"] == ["Optik"]
    gen = r["metadata"]["generation"]
    assert gen["mode"] == "create" and gen["use_case"] == "topic"
    assert gen["usage"]["llm_calls"] == 3
    assert gen["hints"]["description_length"] == 40      # Abweichung: Chatbot-Vorgabe
    assert r["metadata"]["version"] == "v1"
    assert r["metadata"]["schema_version"] == "2.0"
    assert pruefung.pruefe(r).fehler == []


async def test_systemteil_ist_stabil_und_kontext_steht_vorn():
    a = Attrappe(plan_structure=PHYSIK)
    await erzeuge(_thema(), llm=a)
    systeme = {s for s, _, _ in [(x[1], 0, 0) for x in a.aufrufe]}
    assert len(systeme) == 1                       # ein Systemteil für alle Schritte (Cache)
    assert all(u.startswith("## Anfragekontext\nThema: Physik") for _, _, u in a.aufrufe)


async def test_ohne_geruest_kein_baum():
    with pytest.raises(VerfahrenFehler) as e:
        await erzeuge(_thema(), llm=Attrappe())
    assert e.value.code == "LLM_UNAVAILABLE" and e.value.schritt == "plan_structure"


async def test_beschreiben_scheitert_baum_bleibt_mit_warnung():
    a = Attrappe(plan_structure=PHYSIK, describe_nodes=RuntimeError("weg"))
    r = await erzeuge(_thema(), llm=a)
    assert len(alle_knoten(r)) == 20
    assert "DESCRIBE_FAILED" in codes(r) and "DESCRIPTION_MISSING" in codes(r)


async def test_zusatzthemen_vorn_und_hinten():
    a = Attrappe(plan_structure=PHYSIK)
    r = await erzeuge(_thema(shape={"extra_topics": ["general", "methodology"]}), llm=a)
    oben = [k["title"] for k in r["collection"]]
    assert oben[0] == "Allgemeines" and oben[-1] == "Methodik und Didaktik"


async def test_frame_wirkt_auf_knoten_ohne_eigenen_wert():
    p = plan(("Brüche", ["Zähler", "Nenner"]), ("Dezimalzahlen", ["Runden", "Stellen"]))
    a = Attrappe(plan_structure=p)
    r = await erzeuge(_thema(topic="Bruchrechnung", frame={
        "discipline_uri": [MATHE], "educational_context_uri": [SEK1],
        "intended_end_user_role_uri": [LEHRER]}), llm=a)
    for k in alle_knoten(r):
        assert k["properties"]["ccm:taxonid"] == [MATHE]
        assert k["properties"]["ccm:educationalcontext"] == [SEK1]
    assert r["metadata"]["target_audience"] == "Lehrkräfte"
    assert r["metadata"]["vocab_labels"][MATHE] == "Mathematik"
    assert "Fach: Mathematik" in a.users("plan_structure")[0]


async def test_unbekannte_vokabel_wird_gemeldet_und_entfernt():
    a = Attrappe(plan_structure=PHYSIK)
    r = await erzeuge(_thema(frame={"discipline_uri": ["http://example.org/fach/x"]}), llm=a)
    assert "VOCAB_UNKNOWN" in codes(r)
    assert "CHATBOT_LIMIT" in codes(r)          # die Prüfung des Chatbots entfernt den Wert
    assert "ccm:taxonid" not in r["collection"][0]["properties"] or \
        r["collection"][0]["properties"]["ccm:taxonid"] == []


async def test_keys_stabil_ueber_zwei_laeufe():
    eins = await erzeuge(_thema(), llm=Attrappe(plan_structure=PHYSIK))
    zwei = await erzeuge(_thema(), llm=Attrappe(plan_structure=PHYSIK))
    assert [k["key"] for k in alle_knoten(eins)] == [k["key"] for k in alle_knoten(zwei)]
    assert len({k["key"] for k in alle_knoten(eins)}) == 20


async def test_doppelte_titel_bekommen_eigene_keys():
    p = plan(("Licht", ["Farben", "Quellen"]), ("Optik", ["Licht", "Linsen", "Spiegel"]))
    r = await erzeuge(_thema(), llm=Attrappe(plan_structure=p))
    keys = [k["key"] for k in alle_knoten(r)]
    assert len(keys) == len(set(keys))


async def test_deckel_tiefe_breite_und_texte():
    viele = plan(*[(f"Thema {i} mit einem sehr langen Titel " + "x" * 120, ["A", "B"])
                   for i in range(25)])
    a = Attrappe(plan_structure=viele,
                 describe_nodes=lambda u: {"nodes": [
                     {"key": k, "description": "Satz eins ist lang. " * 30, "keywords":
                      [f"Wort{i}" for i in range(12)]} for k in __import__(
                         "tests.helfer_themenbaum_verfahren", fromlist=["x"]).keys_im_paket(u)]})
    r = await erzeuge(_thema(shape={"main_topics": {"min": 5, "max": 20}}), llm=a)
    assert len(r["collection"]) == 20                    # Generator-Deckel je Ebene
    for k in alle_knoten(r):
        assert len(k["title"]) <= 120
        assert len(k["shorttitle"]) <= 20
        assert len(k["properties"]["cm:description"][0]) <= 300
        assert len(k["properties"]["cclom:general_keyword"]) <= 8
    assert pruefung.pruefe(r).fehler == []


async def test_zu_breite_form_wird_abgewiesen():
    with pytest.raises(AnfrageFehler) as e:
        await erzeuge(_thema(shape={"children": {"max": 18}}), llm=Attrappe())
    assert e.value.code == "SHAPE_LIMIT_EXCEEDED"


@pytest.mark.parametrize(("anfrage", "code"), [
    ({"mode": "create", "use_case": "topic"}, "MISSING_INPUT"),
    ({"mode": "create", "use_case": "folders"}, "MISSING_INPUT"),
    ({"mode": "create", "use_case": "document", "items": [{"id": "d"}]}, "MISSING_INPUT"),
    ({"mode": "refine", "use_case": "topic"}, "MISSING_INPUT"),
    ({"mode": "create", "use_case": "topic", "topic": "x", "items_ref": "https://a.b/c"},
     "INVALID_INPUT"),
    ({"mode": "create", "use_case": "kaputt"}, "INVALID_INPUT"),
    ({"mode": "create", "use_case": "topic", "topic": "x", "preset": "gibtsnicht"},
     "PRESET_UNKNOWN"),
])
async def test_eingabefehler(anfrage, code):
    with pytest.raises(AnfrageFehler) as e:
        await erzeuge(anfrage, llm=Attrappe())
    assert e.value.code == code


async def test_preset_fuellt_rahmen():
    a = Attrappe(plan_structure=PHYSIK)
    r = await erzeuge(_thema(preset="schule"), llm=a)
    gen = r["metadata"]["generation"]
    assert gen["preset"] == "schule"
    assert gen["frame"]["educational_context_uri"] == [
        "http://w3id.org/openeduhub/vocabs/educationalContext/schule"]


# --- document ---------------------------------------------------------------------------------

def _dokument(**mehr) -> dict:
    return {"mode": "create", "use_case": "document",
            "items": [{"id": "lp", "use": ["structure"], "properties": {"cm:title": ["Lehrplan"]},
                       "fulltext": {"format": "markdown", "text": LEHRPLAN}}], **mehr}


def test_gliederung_liest_ueberschriften():
    abschnitte = parse_outline(LEHRPLAN)
    assert [(s.level, s.title) for s in abschnitte][:3] == [
        (1, "Lehrplan Physik"), (2, "Optik"), (3, "Reflexion")]


async def test_document_folgt_der_zuordnung_des_modells():
    mapping = {"order": "Themenfelder", "levels": ["Feld"], "description": "Aus dem Lehrplan.",
               "nodes": [{"title": t, "shorttitle": t, "section_ids": [s]}
                         for t, s in (("Optik", "lp:s2"), ("Mechanik", "lp:s5"),
                                      ("Elektrik", "lp:s8"))]}
    a = Attrappe(map_outline=mapping)
    r = await erzeuge(_dokument(shape={"main_topics": {"min": 3, "max": 10}}), llm=a)
    assert [k["title"] for k in r["collection"]] == ["Optik", "Mechanik", "Elektrik"]
    optik = r["collection"][0]
    assert optik["origin"] == {"type": "document", "id": "lp", "section": "Optik"}
    assert "Textauszug: Licht breitet sich aus." in a.users("describe_nodes")[0]
    assert "lp:s2 | Ebene 1 | Optik" in a.users("map_outline")[0]
    assert r["metadata"]["generation"]["structure"]["source"] == "input"


async def test_document_ohne_sprachmodell_folgt_den_ueberschriften():
    a = Attrappe(describe_nodes=RuntimeError("aus"))     # kein map_outline, kein Beschreiben
    r = await erzeuge(_dokument(), llm=a)
    assert [k["title"] for k in r["collection"]] == ["Optik", "Mechanik", "Elektrik"]
    assert titel(r)[1:3] == ["Reflexion", "Brechung"]
    assert "LLM_DEGRADED" in codes(r)


async def test_kombination_thema_und_dokument():
    p = plan(("Optik", ["Licht", "Linsen"]), ("Mechanik", ["Kraft", "Energie"]),
             ("Elektrik", ["Strom", "Spannung"]), ("Wärme", ["Temperatur", "Leitung"]),
             ("Akustik", ["Schall", "Ton"]))
    p["main_topics"][2]["from_inputs"] = True
    a = Attrappe(plan_structure=p)
    anfrage = _thema(items=_dokument()["items"])
    r = await erzeuge(anfrage, llm=a)
    prompt = a.users("plan_structure")[0]
    # TV-4b (Nutzer 15.12.): das Gliederungsdokument ganz, nicht als Auszug
    assert "## Ergänzende Eingaben" in prompt and LEHRPLAN.strip() in prompt
    assert "Auszug:" not in prompt
    assert je_titel(r)["Elektrik"]["status"] == "suggested"
    assert je_titel(r)["Optik"]["status"] == "new"


# --- folders ----------------------------------------------------------------------------------

ORDNER = [{"title": "Optik", "items": ["a"], "subcollections": [
              {"title": "Linsen", "items": ["b"]}, {"title": "Spiegel", "items": ["c"]}]},
          {"title": "Mechanik", "items": ["d"]}]
ITEMS = [{"id": x, "nodeId": f"node-{x}", "properties": {"cm:title": [f"Material {x}"]}}
         for x in "abcd"]


async def test_folders_uebernimmt_ordner_und_zuordnung():
    a = Attrappe()
    r = await erzeuge({"mode": "create", "use_case": "folders", "folders": ORDNER, "items": ITEMS},
                      llm=a)
    assert titel(r) == ["Optik", "Linsen", "Spiegel", "Mechanik"]
    linsen = je_titel(r)["Linsen"]
    assert linsen["contents"] == [{"id": "b", "nodeId": "node-b", "confidence": 1.0}]
    assert linsen["origin"] == {"type": "folder", "path": "Optik/Linsen"}
    assert linsen["status"] == "unchanged"
    assert a.zahl("assign_contents") == 0          # die Ordner tragen die Zuordnung schon
    assert r["metadata"]["title"] == "Sammlung aus Ordnern"


async def test_folders_verbessern_als_service_aenderung():
    vorschlag = {"changes": [{"op": "rename", "key": "k-mechanik", "title": "Kräfte"}]}
    r = await erzeuge({"mode": "create", "use_case": "folders", "folders": ORDNER, "items": ITEMS,
                       "options": {"improve": True}}, llm=Attrappe(improve_folders=vorschlag))
    assert "Kräfte" in titel(r)
    assert r["changes"] == [{"op": "rename", "key": "k-mechanik", "title": "Kräfte",
                             "from": "service"}]
    assert je_titel(r)["Kräfte"]["status"] == "changed"


async def test_folders_unbekanntes_item():
    with pytest.raises(AnfrageFehler) as e:
        await erzeuge({"mode": "create", "use_case": "folders", "folders": ORDNER}, llm=Attrappe())
    assert e.value.code == "UNKNOWN_ITEM"


# --- contents ---------------------------------------------------------------------------------

def _gruppen(user: str) -> dict:
    return {"order": "Themen", "levels": ["Gruppe"], "description": "Aus dem Bestand.",
            "groups": [{"title": t, "shorttitle": t, "description": f"{t} kurz.",
                        "keywords": [t]} for t in ("Optik", "Mechanik", "Elektrik")]}


def _sortiere(user: str) -> dict:
    """Gerade ids → Optik (sicher), ungerade → Mechanik (unsicher), id 7 → fachfremd."""
    keys = baum_keys(user)
    aus = []
    for i in ids_im_paket(user):
        n = int(i.removeprefix("m"))
        if n == 7:
            aus.append({"id": i, "off_topic": True})
        else:
            aus.append({"id": i, "nodes": [{"key": keys[0] if n % 2 == 0 else keys[1],
                                            "confidence": 0.95 if n % 2 == 0 else 0.5}]})
    return {"items": aus}


def _inhalte(zahl: int) -> list[dict]:
    return [{"id": f"m{n}", "properties": {"cm:title": [f"Material {n}"]}} for n in range(zahl)]


async def test_contents_gruppiert_und_sortiert_in_paketen_zu_40():
    a = Attrappe(group_contents=_gruppen, assign_contents=_sortiere)
    r = await erzeuge({"mode": "create", "use_case": "contents", "items": _inhalte(85)}, llm=a)
    assert [k["title"] for k in r["collection"]] == ["Optik", "Mechanik", "Elektrik"]
    assert a.zahl("assign_contents") == 3              # 85 → 40 + 40 + 5
    assert all(len(ids_im_paket(u)) <= 40 for u in a.users("assign_contents"))
    optik = je_titel(r)["Optik"]
    assert {c["id"] for c in optik["contents"]} == {f"m{n}" for n in range(0, 85, 2)}
    gruende = {u["id"]: u["reason"] for u in r["unassigned"]}
    assert gruende["m7"] == "off_topic" and gruende["m1"] == "low_confidence"
    assert r["collection"][0]["origin"] == {"type": "cluster"}


async def test_min_confidence_und_multi_assign():
    def zwei(user: str) -> dict:
        keys = baum_keys(user)
        return {"items": [{"id": i, "nodes": [{"key": keys[0], "confidence": 0.9},
                                               {"key": keys[1], "confidence": 0.8}]}
                          for i in ids_im_paket(user)]}

    anfrage = {"mode": "create", "use_case": "contents", "items": _inhalte(3)}
    mehrfach = await erzeuge(anfrage, llm=Attrappe(group_contents=_gruppen, assign_contents=zwei))
    assert len(je_titel(mehrfach)["Mechanik"]["contents"]) == 3
    einfach = await erzeuge({**anfrage, "options": {"multi_assign": False}},
                            llm=Attrappe(group_contents=_gruppen, assign_contents=zwei))
    assert je_titel(einfach)["Mechanik"]["contents"] == []
    streng = await erzeuge({**anfrage, "options": {"min_confidence": 0.95}},
                           llm=Attrappe(group_contents=_gruppen, assign_contents=zwei))
    assert {u["reason"] for u in streng["unassigned"]} == {"low_confidence"}


async def test_assign_contents_aus():
    a = Attrappe(group_contents=_gruppen)
    r = await erzeuge({"mode": "create", "use_case": "contents", "items": _inhalte(4),
                       "options": {"assign_contents": False}}, llm=a)
    assert a.zahl("assign_contents") == 0 and "INPUT_IGNORED" in codes(r)


async def test_topic_mit_inhalten_sortiert_ein():
    a = Attrappe(plan_structure=PHYSIK)
    r = await erzeuge(_thema(items=_inhalte(2)), llm=a)
    assert {c["id"] for c in r["collection"][0]["contents"]} == {"m0", "m1"}
