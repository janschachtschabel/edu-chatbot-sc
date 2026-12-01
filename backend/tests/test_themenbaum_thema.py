"""Plan 2026-12-01 (TK-1 … TK-5): das Thema ausdrücklich und mit jeder Grundlage kombinierbar.

- TK-1: Knopf „Ein Thema“ → eigene Frage ``thema`` (Freitext → Teil ``thema``).
- TK-2: nach Unterlagen fragt ``thema_frage`` nach Thema oder Schwerpunkt („ableiten“ oder Text).
- TK-3: „Mehreres davon“ → ein Upload für Ordner, Gliederung und Dateien (``alles_laden``).
- TK-4: der Teil ``thema`` geht in der Vorbelegung vor getippter Grundlage und Dokumenttitel.
- TK-5: eine neue Grundlage verwirft das Thema, „Nochmal auswählen“ behält es.

Der Seed trägt schon 20 Selbsttests (Obergrenze); die neuen Wege prüft diese Datei mit derselben
Simulation.
"""

from __future__ import annotations

import asyncio
import copy
import pathlib

import pytest
import yaml

from boerdi.domain.config_models.ablauf import AblaufArea, AblaufTest, Schritt
from boerdi.services.ablauf import simulation
from boerdi.services.ablauf import vorbelegung as vb

_SEED = pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "themenbaum.yaml"
_ROH = yaml.safe_load(_SEED.read_text(encoding="utf-8"))
_ABLAUF = AblaufArea.model_validate(_ROH)
_ENTWURF = {"titel": "Optik", "quelle": "ki", "knoten": [{"titel": "Linsen"}, {"titel": "Spiegel"}]}
_FRAGEN = [{"bei": "wofuer", "option": "unterricht"}, {"bei": "stufe", "option": "sek1"},
           {"bei": "umfang", "option": "mittel"}, {"bei": "hinweise", "option": "keine"}]


def _schritt(kennung: str) -> Schritt:
    return next(s for s in _ABLAUF.schritte if s.id == kennung)


def _lauf(test: dict):
    [ergebnis] = asyncio.run(simulation.alle(
        _ABLAUF.model_copy(update={"tests": [AblaufTest.model_validate(test)]})))
    return ergebnis


def _ok(test: dict):
    ergebnis = _lauf(test)
    assert ergebnis.ok, ergebnis.abweichungen
    return ergebnis


# ── TK-1: Knopf „Ein Thema“ ──────────────────────────────────────────────────────────────────

def test_der_erste_knopf_der_grundlage_ist_ein_thema():
    grundlage = _schritt("grundlage")
    assert grundlage.optionen and grundlage.optionen[0].id == "thema"
    assert grundlage.optionen[0].ziel == "thema"
    # direkt tippen bleibt das Thema
    assert grundlage.freitext and grundlage.freitext.schreibt == "grundlage"


def test_ein_thema_fragt_ausdruecklich_und_fuehrt_zum_thema_entwurf():
    _ok({"name": "Thema per Knopf", "eingaben": [
        {"bei": "einstieg", "option": "neu"},
        {"bei": "grundlage", "option": "thema"},
        {"bei": "thema", "text": "Optik in Klasse 8"},
        *_FRAGEN,
        {"bei": "entwurf_thema", "teile": {"draft": _ENTWURF}}],
        "erwartet": {"weg": ["bereit", "vorhanden", "einstieg", "grundlage", "thema", "wofuer",
                             "stufe", "umfang", "hinweise", "zum_entwurf", "entwurf_thema",
                             "gliederung_wlo", "ende"],
                     "status": "fertig", "teile": ["thema", "draft"]}})


def test_doch_etwas_mitbringen_fuehrt_zurueck_zur_grundlage():
    _ok({"name": "Thema, dann doch Ordner", "angemeldet": False, "eingaben": [
        {"bei": "einstieg", "option": "neu"},
        {"bei": "grundlage", "option": "thema"},
        {"bei": "thema", "option": "mitbringen"},
        {"bei": "grundlage", "option": "ordner"}],
        "erwartet": {"weg": ["bereit", "vorhanden", "einstieg", "grundlage", "thema", "grundlage",
                             "ordner_laden"], "status": "wartet_person"}})


# ── TK-2: Thema auch mit Unterlagen ──────────────────────────────────────────────────────────

_NAMEN = {"aktion": "bereitgestellt", "ort": "namen",
          "struktur": {"name": "Unterlagen", "dateien": 2, "alle_dateien": 2, "kinder": [],
                       "dateiliste": [
                           {"i": 0, "name": "Linsen.pdf", "endung": "pdf", "groesse": 10,
                            "rolle": "inhalt"},
                           {"i": 1, "name": "Spiegel.pdf", "endung": "pdf", "groesse": 10,
                            "rolle": "inhalt"}]},
          "zahlen": {"ordner": 1, "dateien": 2, "inhalte": 2, "ignoriert": 0,
                     "strukturdokumente": 0,
                     "bytes": 20},
          "strukturdokument": None, "warnungen": []}


@pytest.mark.parametrize(("antwort", "teile"), [
    ({"bei": "thema_frage", "text": "Optik in Klasse 8"}, ["thema", "metadaten"]),
    ({"bei": "thema_frage", "option": "ableiten"}, ["metadaten"]),
])
def test_nach_unterlagen_fragt_der_ablauf_nach_einem_thema(antwort, teile):
    ergebnis = _ok({"name": "Dateien mit Thema", "angemeldet": False, "eingaben": [
        {"bei": "einstieg", "option": "neu"},
        {"bei": "grundlage", "option": "dateien"},
        {"bei": "dateien_laden", "antwort": _NAMEN},
        antwort, *_FRAGEN],
        "erwartet": {"weg": ["bereit", "vorhanden", "einstieg", "grundlage", "dateien_laden",
                             "nach_upload", "aus_dateien", "fragen_da", "thema_frage", "wofuer",
                             "stufe", "umfang", "hinweise", "zum_entwurf", "inhalte_menge",
                             "soll_wenig"],
                     "status": "wartet_wahl", "teile": teile}})
    assert "thema_frage" in ergebnis.weg


def test_ein_thema_aus_der_ersten_frage_wird_nicht_noch_einmal_erfragt():
    """Hat der Lauf schon ein Thema (Teil ``thema``), geht ``fragen_da`` gleich zu „wofür“."""
    regeln = _schritt("fragen_da").weiter
    assert isinstance(regeln, list)
    assert [(r.wenn_teil, r.dann) for r in regeln if r.wenn_teil] == [("thema", "wofuer")]
    assert regeln[-1].sonst == "thema_frage"


def test_thema_frage_nimmt_getippten_text_als_thema():
    s = _schritt("thema_frage")
    assert s.freitext and s.freitext.schreibt == "thema" and s.freitext.ziel == "wofuer"
    assert [o.id for o in s.optionen or []] == ["ableiten"]


# ── TK-3: „Mehreres davon“ ───────────────────────────────────────────────────────────────────

def test_mehreres_davon_oeffnet_einen_upload_fuer_alles():
    grundlage = _schritt("grundlage")
    [mehreres] = [o for o in grundlage.optionen or [] if o.id == "mehreres"]
    assert mehreres.ziel == "alles_laden"
    alles = _schritt("alles_laden")
    assert alles.modul == "ui_upload" and alles.weiter == "nach_upload"
    assert alles.daten and alles.daten["rolle_vorgabe"] == "auto"


def test_mehreres_davon_mit_gliederung_und_material_fuehrt_zum_dokument_entwurf():
    # wie „Dokument hier im Chat lesen, mit Inhalt“ im Seed: eine Gliederung und ein Material
    gemischt = {"aktion": "bereitgestellt", "ort": "chat",
                "struktur": {"name": "Auswahl", "dateien": 2, "alle_dateien": 2, "kinder": [],
                             "dateiliste": [
                                 {"i": 0, "name": "Rahmenlehrplan.pdf", "endung": "pdf",
                                  "groesse": 1000,
                                  "rolle": "struktur"},
                                 {"i": 1, "name": "Linsen.pdf", "endung": "pdf", "groesse": 10,
                                  "rolle": "inhalt"}]},
                "zahlen": {"ordner": 1, "dateien": 2, "inhalte": 1, "ignoriert": 0,
                           "strukturdokumente": 1, "bytes": 1010},
                "strukturdokument": {"name": "Rahmenlehrplan.pdf", "groesse": 1000,
                                     "endung": "pdf"},
                "warnungen": [],
                "dateien": [{"i": 0, "rolle": "struktur",
                             "upload_id": "11111111-1111-4111-8111-111111111111"},
                            {"i": 1, "rolle": "inhalt",
                             "upload_id": "22222222-2222-4222-8222-222222222222"}]}
    _ok({"name": "Mehreres: Gliederung und Material", "angemeldet": False, "eingaben": [
        {"bei": "einstieg", "option": "neu"},
        {"bei": "grundlage", "option": "mehreres"},
        {"bei": "alles_laden", "antwort": gemischt},
        {"bei": "thema_frage", "text": "Optik"},
        *_FRAGEN,
        {"bei": "entwurf_dokument", "teile": {"draft": _ENTWURF}}],
        "erwartet": {"weg": ["bereit", "vorhanden", "einstieg", "grundlage", "alles_laden",
                             "nach_upload", "fragen_da", "thema_frage", "wofuer", "stufe", "umfang",
                             "hinweise", "zum_entwurf", "entwurf_dokument", "gliederung_wlo",
                                 "ende"],
                     "status": "fertig", "teile": ["thema", "strukturdokument", "draft"]}})


# ── TK-4: Vorbelegung ────────────────────────────────────────────────────────────────────────

def _belegt(antworten: dict) -> dict:
    async def teile(name):
        return antworten.get(name)

    return asyncio.run(vb.vorbelegung(_schritt("entwurf_dokument"), teile, antworten,
                                      ablauf=_ABLAUF))


def test_der_teil_thema_geht_vor_getippter_grundlage():
    assert _belegt({"thema": "Optik in Klasse 8", "grundlage": "Licht"})["thema"] == \
        "Optik in Klasse 8"


def test_der_teil_thema_gilt_auch_mit_einem_knopf_als_grundlage():
    assert _belegt({"thema": "Fahrzeugaufbereitung",
                    "grundlage": "Ein Dokument mit Gliederung, etwa ein Lehrplan"})["thema"] == \
        "Fahrzeugaufbereitung"


def test_ein_thema_aus_einem_frueheren_lauf_zaehlt_nicht():
    async def teile(name):
        return {"thema": "Altes Thema"}.get(name)

    belegt = asyncio.run(vb.vorbelegung(_schritt("entwurf_thema"), teile, set(), ablauf=_ABLAUF))
    assert "thema" not in belegt


# ── TK-5: eine neue Grundlage verwirft das Thema ─────────────────────────────────────────────

def test_neue_grundlage_verwirft_das_thema_nochmal_behaelt_es():
    verwirft = {(s.id, o.id): set(o.verwirft or []) for s in _ABLAUF.schritte
                for o in s.optionen or []}
    assert "thema" in verwirft[("einstieg", "neu")]
    assert "thema" in verwirft[("einstieg_mit", "andere")]
    andere = [k for k in verwirft if k[1] == "andere" and k[0] != "einstieg_mit"]
    assert andere and all("thema" in verwirft[k] for k in andere)
    nochmal = [k for k in verwirft if k[1] == "nochmal"]
    assert nochmal and all("thema" not in verwirft[k] for k in nochmal)


def test_der_seed_bleibt_unter_der_grenze_und_besteht_die_pruefung():
    from boerdi.services.ablauf.pruefung import MAX_SCHRITTE, pruefe

    assert len(_ABLAUF.schritte) <= MAX_SCHRITTE
    assert pruefe(AblaufArea.model_validate(copy.deepcopy(_ROH))) == []


# ── Review TK: Vorrang, Absagen, Synonyme ────────────────────────────────────────────────────

def test_das_genannte_thema_geht_vor_dem_ordnernamen():
    ordner = {"ordnerweg": "Ordner übernehmen, mit Materialien verbessern",
              "structure": {"struktur": {"name": "Physik", "kinder": []}}}
    assert _belegt(ordner)["thema"] == "Physik"
    assert _belegt({**ordner, "thema": "Optik in Klasse 8"})["thema"] == "Optik in Klasse 8"


@pytest.mark.parametrize("absage", ["Nein danke", "Kein Thema, danke", "Kein Schwerpunkt",
                                    "keine Ahnung", "weiß nicht", "Nichts", "no"])
def test_eine_absage_ist_kein_thema(absage):
    """MAJOR 1: eine Absage, die keinen Knopf trifft, darf das Thema nicht werden — es gilt der
    Ordnername wie ohne Antwort."""
    ordner = {"ordnerweg": "Ordner übernehmen, mit Materialien verbessern",
              "structure": {"struktur": {"name": "Physik", "kinder": []}}}
    assert _belegt({**ordner, "thema": absage})["thema"] == "Physik"


@pytest.mark.parametrize("text", ["Nein danke", "Kein Thema, danke", "Nichts", "keine Ahnung",
                                  "weiß nicht", "ableiten bitte"])
def test_absagen_an_der_themenfrage_treffen_ableiten(text):
    from boerdi.services.ablauf import treiber

    assert treiber.wahl_aus_text(_schritt("thema_frage"), text, "de") == "ableiten"


def test_ein_echtes_thema_an_der_themenfrage_bleibt_text():
    from boerdi.services.ablauf import treiber

    for text in ("Optik", "Kein Lehrplan, aber Mechanik", "Nein-Sager im Unterricht"):
        assert treiber.wahl_aus_text(_schritt("thema_frage"), text, "de") is None, text


@pytest.mark.parametrize("thema", ["Mehrere Sprachen lernen", "Zusammen leben",
                                   "combined heat and power", "Gemischte Zahlen",
                                   "Kombinierte Aufgaben", "several topics"])
def test_themen_mit_mehrere_oder_zusammen_bleiben_themen(thema):
    """MAJOR 2: „Mehreres davon“ trifft nur eindeutige Wendungen."""
    from boerdi.services.ablauf import treiber

    assert treiber.wahl_aus_text(_schritt("grundlage"), thema, "de") is None


@pytest.mark.parametrize("text", ["Mehreres davon", "mehreres", "mehreres davon"])
def test_mehreres_davon_trifft_die_eindeutigen_wendungen(text):
    from boerdi.services.ablauf import treiber

    assert treiber.wahl_aus_text(_schritt("grundlage"), text, "de") == "mehreres"


def test_ja_verwenden_verwirft_ein_altes_thema():
    """MINOR 4: ein Thema eines früheren Laufs im selben Vorgang überspränge die Themenfrage."""
    [verwenden] = [o for o in _schritt("einstieg_mit").optionen or [] if o.id == "verwenden"]
    assert "thema" in (verwenden.verwirft or [])


def test_der_material_entwurf_ueberschreibt_das_genannte_thema_nicht():
    """MAJOR 3: der Hinweis an die KI sagt auf dem Material-Weg, dass das Thema vorbelegt ist."""
    hinweis = _schritt("entwurf_inhalte").agent.hinweis
    assert hinweis and "vorbelegt" in hinweis["de"] and "prefilled" in hinweis["en"]


# ── Zweites Review TK ─────────────────────────────────────────────────────────────────────────

_ORDNER = {"ordnerweg": "Ordner übernehmen, mit Materialien verbessern",
           "structure": {"struktur": {"name": "Physik", "kinder": []}}}


@pytest.mark.parametrize("absage", ["Mir egal", "ist mir egal", "weiter", "Nein, weiter", "nö",
                                    "nee", "passt so", "nein – danke", "egal…", "überspringen",
                                    "ohne", "Keine Angabe", "nein, leite es ab"])
def test_weitere_absagen_sind_kein_thema(absage):
    """MAJOR 1: auch diese Antworten werden nie das Thema — es gilt der Ordnername."""
    assert vb.nur_absage(absage)
    assert _belegt({**_ORDNER, "thema": absage})["thema"] == "Physik"


@pytest.mark.parametrize("thema", ["Nichts als die Wahrheit", "Was ist Energie?", "Thema Optik",
                                   "Egal-Prinzip", "Optik", "Kein Lehrplan, aber Mechanik",
                                   "Zurück in die Zukunft"])
def test_echte_themen_sind_keine_absage(thema):
    assert not vb.nur_absage(thema)
    assert _belegt({**_ORDNER, "thema": thema})["thema"] == thema


@pytest.mark.parametrize("text", ["Mir egal", "weiter", "Nein, weiter", "passt so", "überspringen",
                                  "Keine Angabe", "skip"])
def test_haeufige_absagen_treffen_ableiten(text):
    from boerdi.services.ablauf import treiber

    assert treiber.wahl_aus_text(_schritt("thema_frage"), text, "de") == "ableiten"


@pytest.mark.parametrize("text", ["Thema", "ein Thema bitte", "Ich habe ein Thema"])
def test_eine_getippte_grundlage_ohne_inhalt_ist_kein_thema(text):
    """MINOR 2: „Thema“ an der Grundlage nennt kein Thema."""
    assert "thema" not in _belegt({"grundlage": text})


@pytest.mark.parametrize("text", ["Nichts", "keine Ahnung", "kein Thema", "mir egal"])
def test_eine_absage_an_der_themenfrage_fuehrt_zur_grundlage(text):
    """MINOR 3: ohne Thema zurück zur Grundlage — nicht ohne Thema in den Entwurf."""
    from boerdi.services.ablauf import treiber

    assert treiber.wahl_aus_text(_schritt("thema"), text, "de") == "mitbringen"


def test_das_thema_der_person_bleibt_ohne_argument_der_ki():
    belegt = _belegt({**_ORDNER, "thema": "Optik in Klasse 8"})
    assert vb.vorbelegt({"vorlage": True}, belegt)["thema"] == "Optik in Klasse 8"
    # ein Sachthema der KI geht weiter vor (TG-5): die Person kann im Gespräch umentscheiden
    assert vb.vorbelegt({"thema": "Wellenoptik"}, belegt)["thema"] == "Wellenoptik"
    # der Zweck als Thema gilt nicht
    assert vb.vorbelegt({"thema": "Unterricht planen"}, {**belegt, "_zweck": "Unterricht planen"})[
        "thema"] == "Optik in Klasse 8"


def test_der_generator_nimmt_auf_dem_material_weg_das_thema_der_person():
    """MINOR 4: die Vorgaben des Generators widersprechen dem Thema der Person nicht."""
    vorgaben = _schritt("entwurf_inhalte").agent.vorgaben
    assert "Thema der Person" in vorgaben["de"] and "person's topic" in vorgaben["en"]


def test_ohne_dokument_weiter_behaelt_das_thema():
    """MINOR 5: der Ausweg schlägt vor, mit einem Thema weiterzumachen."""
    [ohne] = [o for o in _schritt("ohne_dokumenttext").optionen or [] if o.id == "ohne"]
    assert ohne.ziel == "grundlage" and "thema" not in (ohne.verwirft or [])


def test_eine_verworfene_absage_steht_nicht_in_den_ablaufdaten():
    """NIT 9: [ABLAUFDATEN] zeigt keine Absage als Thema."""
    from boerdi.services.ablauf import ki_schritt

    async def teile(name):
        return {"thema": "Nein danke", "zweck": "Unterricht planen"}.get(name)

    zeile = asyncio.run(ki_schritt.daten_zeile(_ABLAUF, teile, {"thema", "zweck"}))
    assert "Unterricht planen" in zeile and "Nein danke" not in zeile
