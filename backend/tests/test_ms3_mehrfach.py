"""Plan 2026-12-16 (Vokabular mit Mehrfachauswahl), MS-3 / MS-E4: Mehrfachauswahl im Ablauf.

Ein Schritt ``nachricht`` mit ``mehrfach: true`` fragt mit dem vorhandenen Auswahlfeld
``ui_entscheidung`` (Kästchen, „Eigene Antwort“, Knopf „Antworten“) statt mit Chips; die Antwort
kommt wie die eines abfragenden Moduls zurück (``zug.fortsetzen`` → ``treiber.weiter``). Geschrieben
wird eine Liste der deutschen Labels (wie sonst ein Label). Alle Optionen haben dasselbe Ziel
(Prüfung). Getippter Text bleibt eine Antwort; nennt er mehrere Optionen, wählt er alle. Ist das
Modul im Studio aus, bleibt es bei Chips (Einfachwahl). Die Vorbelegung macht aus mehreren Stufen
eine Liste für ``bildungsstufe``.
"""

from __future__ import annotations

import asyncio
import pathlib

import pytest
import yaml

from boerdi.domain.config_models.ablauf import AblaufArea, AblaufTest, Schritt
from boerdi.services.ablauf import (
    datensicht,
    ki_schritt,
    platzhalter,
    simulation,
    treiber,
    wahl_zug,
)
from boerdi.services.ablauf import vorbelegung as vb
from boerdi.services.ablauf.pruefung import pruefe
from boerdi.ui_module import schalter

_OPTIONEN = [{"id": "grundschule", "label": {"de": "Grundschule", "en": "Primary school"},
              "ziel": "weiter"},
             {"id": "sek1", "label": {"de": "Sekundarstufe I", "en": "Lower secondary"},
              "ziel": "weiter"},
             {"id": "sek2", "label": {"de": "Sekundarstufe II", "en": "Upper secondary"},
              "ziel": "weiter"}]
_FRAGE = {"id": "stufe", "typ": "nachricht", "schreibt": "stufe", "mehrfach": True,
          "text": {"de": "Welche Stufen?", "en": "Which levels?"}, "optionen": _OPTIONEN,
          "freitext": {"ziel": "weiter", "schreibt": "stufe"}}


def _ablauf(frage=None, **mehr) -> AblaufArea:
    return AblaufArea.model_validate({"id": "mehr", "titel": {"de": "Mehr"}, "schritte": [
        frage or _FRAGE,
        {"id": "weiter", "typ": "nachricht", "text": {"de": "Stufen: {teil.stufe}"}},
        {"id": "ende", "typ": "ende", "text": {"de": "Fertig."}},
    ], **mehr})


def _umgebung(teile=None, sprache="de"):
    teile = dict(teile or {})

    async def lader(name):
        return teile.get(name)

    return treiber.Umgebung(teile=lader, sprache=sprache)


def _lauf(ablauf=None):
    return asyncio.run(treiber.starten(ablauf or _ablauf(), _umgebung())).lauf


# ── Modell und Prüfung ─────────────────────────────────────────────────────

def test_mehrfach_ist_gueltig_und_abgewaehlt_nicht_gesetzt():
    assert pruefe(_ablauf()) == []
    aus = AblaufArea.model_validate({"id": "a", "titel": {"de": "A"}, "schritte": [
        {**_FRAGE, "mehrfach": False}, {"id": "weiter", "typ": "ende"}]})
    assert aus.schritte[0].mehrfach is None
    ohne = AblaufArea.model_validate({"id": "a", "titel": {"de": "A"}, "schritte": [
        {k: v for k, v in _FRAGE.items() if k != "mehrfach"}, {"id": "weiter", "typ": "ende"}]})
    assert treiber.fassung(aus) == treiber.fassung(ohne)


def test_mehrfach_braucht_ein_gemeinsames_ziel():
    frage = {**_FRAGE, "optionen": [*_OPTIONEN[:2], {**_OPTIONEN[2], "ziel": "ende"}]}
    befunde = pruefe(_ablauf(frage))
    assert any("Mehrfachauswahl" in b and "Ziel" in b for b in befunde), befunde


@pytest.mark.parametrize("aenderung", [
    {"optionen": _OPTIONEN[:1]},                                      # eine Option ist keine Wahl
    {"optionen": None, "freitext": {"ziel": "weiter", "schreibt": "stufe"}},
    {"optionen": [{**_OPTIONEN[0], "verwirft": ["draft"]}, *_OPTIONEN[1:]]},
])
def test_befunde_an_der_mehrfachauswahl(aenderung):
    befunde = pruefe(_ablauf({**_FRAGE, **aenderung}))
    assert any("Mehrfachauswahl" in b for b in befunde), befunde


def test_mehrfach_nur_an_einer_nachricht():
    frage = {**_FRAGE, "typ": "modul", "modul": "ui_linkbox", "schreibt": None,
             "daten": {"links": [{"url": "https://example.org", "titel": "E"}]},
             "bei_fehler": "ende"}
    assert any("Mehrfachauswahl" in b for b in pruefe(_ablauf(frage)))


def test_der_englische_befund():
    frage = {**_FRAGE, "optionen": [*_OPTIONEN[:2], {**_OPTIONEN[2], "ziel": "ende"}]}
    assert any("multiple choice" in b for b in pruefe(_ablauf(frage), lang="en"))


# ── Treiber ────────────────────────────────────────────────────────────────

def test_der_start_zeigt_das_auswahlfeld():
    aus = asyncio.run(treiber.starten(_ablauf(), _umgebung(sprache="en")))
    [block] = aus.bloecke
    assert block.modul == "ui_entscheidung" and block.art == "abfragen"
    assert block.daten == {"frage": "Which levels?", "mehrfach": True, "freitext": True,
                           "optionen": [{"id": "grundschule", "label": "Primary school"},
                                        {"id": "sek1", "label": "Lower secondary"},
                                        {"id": "sek2", "label": "Upper secondary"}]}
    # der Text ist die Frage des Felds und steht nicht noch einmal darüber
    assert aus.texte == [] and aus.wahl is None
    assert aus.lauf["status"] == treiber.WARTET
    assert aus.lauf["offener_block"] == block.block_id
    einfach = asyncio.run(treiber.starten(_ablauf({**_FRAGE, "mehrfach": None}), _umgebung()))
    assert einfach.bloecke == [] and einfach.lauf["status"] == treiber.WARTET_WAHL


def test_ist_das_modul_aus_bleibt_es_bei_chips(monkeypatch):
    monkeypatch.setattr(schalter, "aktiv", lambda modul: modul != "ui_entscheidung")
    aus = asyncio.run(treiber.starten(_ablauf(), _umgebung()))
    assert aus.bloecke == [] and aus.texte == ["Welche Stufen?"]
    assert aus.lauf["status"] == treiber.WARTET_WAHL
    assert [k for k, _l in aus.wahl["optionen"]] == ["grundschule", "sek1", "sek2"]
    weiter = asyncio.run(treiber.weiter_wahl(_ablauf(), dict(aus.lauf), "sek1", None,
                                             _umgebung()))
    assert weiter.neue_teile[0][2] == ["Sekundarstufe I"]


def test_die_antwort_aus_dem_feld_setzt_fort():
    lauf = _lauf()
    aus = asyncio.run(treiber.weiter(_ablauf(), dict(lauf), {"gewaehlt": ["sek2", "grundschule"]},
                                     _umgebung()))
    assert aus.neue_teile[0][:3] == ("stufe", "text", ["Grundschule", "Sekundarstufe II"])
    assert aus.lauf["gewaehlt"] == ["grundschule", "sek2"] and aus.lauf["status"] == "fertig"


def test_wahl_und_eigene_antwort_zusammen():
    """Schreibt der Freitext denselben Teil, kommt die eigene Antwort hinten in die Liste."""
    aus = asyncio.run(treiber.weiter(_ablauf(), dict(_lauf()),
                                     {"gewaehlt": ["sek1"], "freitext": " Klasse 7 "}, _umgebung()))
    assert aus.neue_teile[0][2] == ["Sekundarstufe I", "Klasse 7"]
    # ein eigener Teil des Freitexts wird er selbst
    frage = {**_FRAGE, "freitext": {"ziel": "weiter", "schreibt": "publikum"}}
    aus = asyncio.run(treiber.weiter(_ablauf(frage), dict(_lauf(_ablauf(frage))),
                                     {"gewaehlt": ["sek1"], "freitext": "Klasse 7"}, _umgebung()))
    assert {t[0]: t[2] for t in aus.neue_teile} == {"stufe": ["Sekundarstufe I"],
                                                    "publikum": "Klasse 7"}


def test_nur_die_eigene_antwort_ist_freitext():
    aus = asyncio.run(treiber.weiter(_ablauf(), dict(_lauf()), {"gewaehlt": [], "freitext": "Kita"},
                                     _umgebung()))
    assert aus.neue_teile[0][:3] == ("stufe", "text", "Kita")


@pytest.mark.parametrize("antwort", [{"gewaehlt": ["gibtsnicht"]}, {"gewaehlt": []}, {}])
def test_eine_antwort_ohne_angebotene_wahl_setzt_nicht_fort(antwort):
    assert asyncio.run(treiber.weiter(_ablauf(), dict(_lauf()), antwort, _umgebung())) is None


def test_eine_liste_schreibt_die_deutschen_labels_in_der_reihenfolge_der_optionen():
    aus = asyncio.run(treiber.weiter_wahl(_ablauf(), dict(_lauf()), ["sek2", "grundschule"], None,
                                          _umgebung(sprache="en")))
    assert aus.neue_teile[0][:3] == ("stufe", "text", ["Grundschule", "Sekundarstufe II"])
    assert aus.lauf["gewaehlt"] == ["grundschule", "sek2"]
    assert aus.lauf["antworten"] == ["stufe"]
    # der Teil gilt schon im selben Zug, als Text verbunden
    assert aus.texte == ["Stufen: Grundschule\\, Sekundarstufe II", "Fertig."]


def test_eine_einzelne_kennung_ist_eine_liste_aus_einem():
    """Ein alter Chip (oder ein Testfall mit ``option``) wählt eine Option."""
    aus = asyncio.run(treiber.weiter_wahl(_ablauf(), dict(_lauf()), "sek1", None, _umgebung()))
    assert aus.neue_teile[0][2] == ["Sekundarstufe I"]


@pytest.mark.parametrize("wahl", [[], ["sek1", "gibtsnicht"], ["sek1"] * 13, [1, 2],
                                  ["sek1", None]])
def test_was_der_schritt_nicht_anbietet_setzt_nicht_fort(wahl):
    assert asyncio.run(treiber.weiter_wahl(_ablauf(), dict(_lauf()), wahl, None,
                                           _umgebung())) is None


def test_doppelte_kennungen_zaehlen_einmal():
    aus = asyncio.run(treiber.weiter_wahl(_ablauf(), dict(_lauf()), ["sek1", "sek1"], None,
                                          _umgebung()))
    assert aus.neue_teile[0][2] == ["Sekundarstufe I"]


def test_eine_liste_an_einer_einfachen_wahl_gilt_nicht():
    ablauf = _ablauf({**_FRAGE, "mehrfach": None})
    lauf = _lauf(ablauf)
    assert asyncio.run(treiber.weiter_wahl(ablauf, dict(lauf), ["sek1"], None, _umgebung())) is None
    assert asyncio.run(treiber.weiter_wahl(ablauf, dict(lauf), ["sek1", "sek2"], None,
                                           _umgebung())) is None


def test_freitext_bleibt_eine_antwort():
    aus = asyncio.run(treiber.weiter_wahl(_ablauf(), dict(_lauf()), None, "Sek I und Sek II",
                                          _umgebung()))
    assert aus.neue_teile[0][:3] == ("stufe", "text", "Sek I und Sek II")


@pytest.mark.parametrize(("text", "erwartet"), [
    ("Grundschule", ["grundschule"]),
    ("Grundschule, Sekundarstufe I", ["grundschule", "sek1"]),
    ("grundschule und sekundarstufe ii", ["grundschule", "sek2"]),
    ("Lower secondary and upper secondary", ["sek1", "sek2"]),
    ("Sekundarstufe I; Sekundarstufe I", ["sek1"]),
    ("Grundschule und Klasse 7", None),         # ein Stück trifft nicht: Freitext
    ("Klasse 7", None),
])
def test_getippter_text_mit_mehreren_labels_waehlt_alle(text, erwartet):
    assert treiber.wahl_aus_text(_ablauf().schritte[0], text) == erwartet


def test_synonyme_im_satz_treffen_mehrere_ohne_mehrdeutig():
    frage = {**_FRAGE, "synonyme_im_satz": True,
             "kein_treffer": {"de": "Bitte wählen."},
             "optionen": [{**_OPTIONEN[0], "synonyme": ["primar"]},
                          {**_OPTIONEN[1], "synonyme": ["mittelstufe"]}, _OPTIONEN[2]]}
    s = _ablauf(frage).schritte[0]
    satz = "Für die Primar und die Mittelstufe"
    assert treiber.wahl_aus_text(s, satz) == ["grundschule", "sek1"]
    assert treiber.mehrdeutig(s, satz) is False


def test_ohne_freitext_treffen_synonyme_als_teilwort_alle():
    frage = {**_FRAGE, "freitext": None,
             "optionen": [{**_OPTIONEN[0], "synonyme": ["primar"]},
                          {**_OPTIONEN[1], "synonyme": ["mittelstufe"]}, _OPTIONEN[2]]}
    s = _ablauf(frage).schritte[0]
    assert treiber.wahl_aus_text(s, "primarstufe und mittelstufe") == ["grundschule", "sek1"]


def test_wahl_platzhalter_nennt_alle_labels_in_der_sprache():
    ablauf = _ablauf()
    text, fremd = asyncio.run(treiber.wahl_einsetzen(
        "Du wählst {wahl.stufe}.", ablauf, "en",
        _umgebung({"stufe": ["Grundschule", "Sekundarstufe I"]}).teile))
    assert text == "Du wählst Primary school, Lower secondary." and fremd is False


def test_ein_teil_mit_liste_steht_als_text_im_platzhalter():
    assert platzhalter.entschaerft(["A", "B"]) == "A\\, B"     # Komma entschärft wie sonst


# ── Chips und getippter Text ────────────────────────────────────────────────

def test_im_auswahlfeld_gibt_es_keine_chips():
    # MS-Fix2 BE: das Feld ist die Wahl — der Treiber bietet keine Chips an (unter späteren
    # Antworten steht „Hier weitermachen“, ``test_ms_fix2``); die Einfachwahl hat ihre drei
    aus = asyncio.run(treiber.starten(_ablauf(), _umgebung()))
    assert aus.wahl is None and len(aus.bloecke) == 1
    einfach = asyncio.run(treiber.starten(_ablauf({**_FRAGE, "mehrfach": None}), _umgebung()))
    assert len(wahl_zug.knoepfe("mehr", einfach.wahl)) == 3


def test_getippter_text_am_auswahlfeld_ist_eine_antwort():
    """Wie an einer Frage mit Chips: getippte Labels wählen, anderer Text ist Freitext."""
    lauf = _lauf()
    s = _ablauf().schritte[0]
    assert treiber.wartet_auf_wahl(lauf, s)
    assert treiber.wahl_gilt(_ablauf(), lauf, None, "Kita")
    wahl = treiber.wahl_aus_text(s, "Grundschule und Sekundarstufe I")
    aus = asyncio.run(treiber.weiter_wahl(_ablauf(), dict(lauf), wahl, None, _umgebung()))
    assert aus.neue_teile[0][2] == ["Grundschule", "Sekundarstufe I"]
    assert aus.lauf["offener_block"] is None


# ── Simulation und Datensicht ───────────────────────────────────────────────

def _test(**roh) -> AblaufTest:
    return AblaufTest.model_validate({"name": "t", **roh})


def test_die_simulation_waehlt_mehrere():
    e = asyncio.run(simulation.testen(_ablauf(), _test(
        eingaben=[{"bei": "stufe", "optionen": ["grundschule", "sek1"]}],
        erwartet={"ende": "ende", "status": "fertig", "teile": ["stufe"]})))
    assert e.ok, e.abweichungen
    falsch = asyncio.run(simulation.testen(_ablauf(), _test(
        eingaben=[{"bei": "stufe", "optionen": ["grundschule", "gibtsnicht"]}])))
    assert not falsch.ok


def test_die_datensicht_nennt_die_liste():
    ablauf = _ablauf(tests=[{"name": "t", "eingaben": [
        {"bei": "stufe", "optionen": ["grundschule", "sek1"]}]}])
    zeile = next(z for z in datensicht.tabelle(ablauf) if z.name == "stufe")
    assert zeile.beispiel == '["Grundschule", "Sekundarstufe I"]'


# ── [ABLAUFDATEN] ──────────────────────────────────────────────────────────

def test_die_daten_zeile_nennt_alle_gewaehlten():
    ablauf = _ablauf()
    zeile = asyncio.run(ki_schritt.daten_zeile(
        ablauf, _umgebung({"stufe": ["Grundschule", "Sekundarstufe I"]}).teile, ["stufe"]))
    assert "stufe: „Grundschule, Sekundarstufe I“" in zeile


# ── Vorbelegung ────────────────────────────────────────────────────────────

_SEED = AblaufArea.model_validate(yaml.safe_load(
    (pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "themenbaum.yaml")
    .read_text(encoding="utf-8")))


def _belegt(antworten: dict, lauf=None) -> dict:
    schritt = Schritt.model_validate({"id": "entwurf", "typ": "agent", "agent": {
        "werkzeuge": ["ui_strukturentwurf"], "ausgabe": "draft", "vorbelegen": True}})

    async def teile(name):
        return antworten.get(name)

    return asyncio.run(vb.vorbelegung(schritt, teile, antworten if lauf is None else lauf,
                                      ablauf=_SEED))


def test_mehrere_stufen_werden_eine_liste():
    belegt = _belegt({"stufe": ["Grundschule", "Sekundarstufe I"]})
    assert belegt["bildungsstufe"] == ["Primarstufe", "Sekundarstufe I"]
    assert "hinweise" not in belegt


def test_eine_gewaehlte_stufe_bleibt_ein_text():
    assert _belegt({"stufe": ["Sekundarstufe II"]})["bildungsstufe"] == "Sekundarstufe II"


@pytest.mark.parametrize(("text", "erwartet"), [
    ("Sek I und Sek II", ["Sekundarstufe I", "Sekundarstufe II"]),
    ("Grundschule, Sekundarstufe I", ["Primarstufe", "Sekundarstufe I"]),
    ("Grundschule", "Primarstufe"),
])
def test_getippte_stufen_werden_mehrere_werte(text, erwartet):
    assert _belegt({"stufe": text})["bildungsstufe"] == erwartet


def test_ein_unbekanntes_stueck_geht_als_zeile_in_die_hinweise():
    belegt = _belegt({"stufe": "Grundschule und Klasse 7"})
    assert belegt["bildungsstufe"] == "Primarstufe"
    assert belegt["hinweise"] == "Für wen/Stufe: Grundschule und Klasse 7"


def test_fuer_alle_in_einer_liste_setzt_keine_stufe():
    """„Für alle“ (getippt oder aus einem alten Lauf) heißt: keine Einschränkung."""
    assert "bildungsstufe" not in _belegt({"stufe": ["Für alle"]})
    assert "bildungsstufe" not in _belegt({"stufe": "Grundschule, für alle"})


def test_der_seed_fragt_die_stufe_mit_mehrfachauswahl():
    stufe = next(s for s in _SEED.schritte if s.id == "stufe")
    assert stufe.mehrfach is True and stufe.schreibt == "stufe"
    assert len({o.ziel for o in stufe.optionen}) == 1
    assert "alle" not in {o.id for o in stufe.optionen}
    # jedes Label der Frage ist eine bekannte Stufe (die Vorbelegung bildet es ab)
    for o in stufe.optionen:
        assert vb.bildungsstufe(o.label["de"])[0], o.label["de"]
    assert pruefe(_SEED) == []


def test_mehrere_faecher_und_stufen_aus_den_strukturdokumenten(monkeypatch):
    """WLO-Metadaten tragen oft mehrere Fächer: alle bekannten gehen als Liste weiter (bis 20)."""
    from boerdi.services.mcp import vokabular_labels

    async def fach(wert):
        return wert if wert in ("Physik", "Mathematik", "Chemie") else None

    async def stufe(wert):
        return wert if wert.startswith("Sekundarstufe") else None

    monkeypatch.setattr(vokabular_labels, "fach", fach)
    monkeypatch.setattr(vokabular_labels, "stufe", stufe)
    a, b = "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"
    ablage = {"format": "wlo.ablage@1", "inhalte": [
        {"node_id": a, "rolle": "struktur", "stand": "stored"},
        {"node_id": b, "rolle": "struktur", "stand": "stored"}]}
    metadaten = {"format": "wlo.metadaten@1", "inhalte": [
        {"node_id": a, "titel": "Lehrplan", "faecher": ["Physik", "Mathematik", "Kunstflug"],
         "stufen": ["Sekundarstufe I"]},
        {"node_id": b, "titel": "Zweiter", "faecher": ["Mathematik", "Chemie"],
         "stufen": ["Sekundarstufe II", "Mondschule"]}]}
    belegt = _belegt({"ablage": ablage, "metadaten": metadaten}, lauf=())
    assert belegt["fach"] == ["Physik", "Mathematik", "Chemie"]
    assert belegt["bildungsstufe"] == ["Sekundarstufe I", "Sekundarstufe II"]
    assert belegt["thema"] == "Lehrplan"
