"""Review TW-4, Befunde 1 und 11: die echten Themenbaum-Seeds lösen richtig aus.

Alle Abläufe aus ``seeds/06-ablaeufe`` sind hier eingeschaltet. Die vier, die seit Plan 2026-11-16
(TG-6) „Themenbaum erstellen“ ablöst, sind seit Plan 2026-11-20 (G1) nicht mehr im Werk; die
Prüfungen, die an ihnen hingen, laufen am generischen Seed. Geprüft werden:

- **Wendungen:** Neuanlagen landen im passenden Ablauf, auch in natürlicher Satzstellung.
  „Überarbeiten“, „zusammenfassen“ und Wissensfragen starten nichts.
- **Modul-Auslöser:** Seit Plan 2026-11-16 (TG-2, G-E6) startet ein gelesenes Dokument nichts
  von selbst — das Upload-Feld ist zielneutral, die KI fragt und schlägt vor. Ebenso „Senden“.
- **Direktstart:** Nur der Ablauf ohne Schreiben startet über die KI direkt.
"""

from __future__ import annotations

import pathlib

import pytest
import yaml

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services.ablauf import ausloeser, vorschlag
from tests.helfer_baum import kurzform

SEEDS = pathlib.Path(__file__).resolve().parents[1] / "seeds" / "06-ablaeufe"



@pytest.fixture
def alle_an(monkeypatch):
    ablaeufe = []
    for datei in sorted(SEEDS.glob("*.yaml")):
        roh = yaml.safe_load(datei.read_text(encoding="utf-8"))
        roh.pop("tests", None)
        ablaeufe.append(AblaufArea.model_validate({**roh, "aktiv": True}))
    monkeypatch.setattr(ausloeser, "katalog", lambda: ablaeufe)
    monkeypatch.setattr(ausloeser, "laden",
                        lambda k: next((a for a in ablaeufe if a.id == k), None))
    return {a.id: a for a in ablaeufe}


@pytest.mark.parametrize(("satz", "erwartet"), [
    # TG-6: alle Wendungen der vier abgelösten Abläufe führen zu „Themenbaum erstellen“
    ("Bitte einen Themenbaum aus einem Thema", "themenbaum"),
    ("ich will einen themenbaum zu einem thema erstellen", "themenbaum"),
    # Zweites Review TW, Befund 2: allgemeine Neuanlagen entscheidet die KI (sie sieht
    # ``nicht_wann``), die Quelle in der Bitte führt zum passenden Ablauf
    ("Erstelle einen Themenbaum zu Karate", None),
    ("Kannst du einen neuen Themenbaum für Physik anlegen?", None),
    ("Wie kann ich einen Themenbaum erstellen?", None),
    ("Erstelle einen Themenbaum aus diesem PDF", "themenbaum"),
    ("Erstelle einen Themenbaum aus dem Bildungsplan Biologie", "themenbaum"),
    ("Erstelle einen Themenbaum aus meinen Materialien", "themenbaum"),
    ("Mach mir einen Themenbaum aus meinen Unterlagen", "themenbaum"),
    ("Kannst du aus meinen Dateien einen Themenbaum erstellen?", "themenbaum"),
    ("Bitte einen Themenbaum aus meinen Inhalten", "themenbaum"),
    # Rückmeldung 11.11.: „mit“ statt „aus“
    ("Themenbaum mit Dateien erstellen", "themenbaum"),
    ("Ich möchte einen Themenbaum mit meinen Dateien bauen", "themenbaum"),
    # zusammenhängend — „Aus meinem Lehrplan bitte einen …“ trennt die Wendung, das übernimmt
    # der KI-Weg (``nicht_wann``)
    ("Aus meinem Lehrplan einen Themenbaum erstellen", "themenbaum"),
    ("Mach einen Themenbaum aus dem Dokument", "themenbaum"),
    # Nach-Review: „zu meinem Lehrplan“ traf auch „Ich habe schon einen Themenbaum zu meinem
    # Lehrplan, kannst du ihn prüfen?“ — das entscheidet jetzt die KI
    ("Ich habe schon einen Themenbaum zu meinem Lehrplan, kannst du ihn prüfen?", None),
    ("Themenbaum aus dem Rahmenlehrplan", "themenbaum"),
    # Querschnitts-Review TW, Befund 1: Bestand, Überarbeiten und Wissen starten nichts — und
    # „einen Themenbaum zu X erstellen“ entscheidet die KI (direkt)
    ("Gibt es in WLO einen Themenbaum für Chemie?", None),
    ("Zeig mir einen Themenbaum für das Fachportal Physik", None),
    ("Hat WLO schon einen Themenbaum zu Optik?", None),
    ("ich würde gern einen themenbaum zu Karate erstellen", None),
    ("Bitte den Themenbaum überarbeiten", None),
    ("Kannst du den Themenbaum zusammenfassen?", None),
    ("Was ist ein Themenbaum für Lehrkräfte?", None),
])
def test_wendungen_der_seeds(alle_an, satz, erwartet):
    treffer = ausloeser.per_text(satz)
    assert (treffer.id if treffer else None) == erwartet


def test_tg2_ein_gelesenes_dokument_startet_keinen_ablauf(alle_an):
    """Plan 2026-11-16, TG-2 (G-E6): der Modul-Auslöser ``wenn_teil: document`` ist entfallen —
    ein gelesenes Dokument startet nichts von selbst, die KI fragt und schlägt vor (G-E5)."""
    grund = {"struktur": {"name": "RLP", "dateien": 1, "alle_dateien": 1, "kinder": []},
             "zahlen": {"ordner": 1, "inhalte": 1}}
    dokument = {"modul": "ui_upload", "block_id": "b", "daten": {
        **grund, "aktion": "dokument", "dokument": {
            "upload_id": "11111111-1111-4111-8111-111111111111", "name": "RLP.pdf",
            "format": "pdf", "befund": {}, "vorschau": []}}}
    assert ausloeser.per_modul(dokument) is None
    erfasst = {"modul": "ui_upload", "block_id": "b", "daten": {**grund, "aktion": "erfasst"}}
    assert ausloeser.per_modul(erfasst) is None
    assert not any(a.art == "modul" for ablauf in alle_an.values() for a in ablauf.ausloeser)


def test_tg2_kein_seed_nennt_die_alten_knoepfe_des_upload_felds():
    """G-E4: die Knöpfe „Themenbaum aus dem Strukturdokument erstellen“ und „Als
    Themenbaum-Entwurf übernehmen“ gibt es nicht mehr. Plan 2026-11-17, U6 (altes Soll: „Lesen
    lassen“): der Dokument-Weg nennt die Orte des Felds — seit Plan 2026-11-20 (Upload-Ort, P2/P4)
    gibt es keinen Knopf „Hochladen“ mehr."""
    alt = ("Strukturdokument erstellen", "Themenbaum-Entwurf übernehmen", "jetzt erstellen",
           "from the structure document", "as topic tree draft")
    for datei in SEEDS.glob("*.yaml"):
        text = datei.read_text(encoding="utf-8")
        assert not [a for a in alt if a in text], datei.name
    dokument = yaml.safe_load((SEEDS / "themenbaum.yaml").read_text(encoding="utf-8"))
    texte = {s["id"]: s["text"] for s in dokument["schritte"] if "text" in s}
    assert "„In WLO ablegen und erschließen“" in texte["dokument_laden"]["de"]
    assert "“Store and index in WLO”" in texte["dokument_laden"]["en"]
    assert "„Hochladen“" not in texte["dokument_laden"]["de"]
    assert not [s for s, t in texte.items() if "Lesen lassen" in t["de"]]


def test_nur_der_ablauf_ohne_schreiben_startet_direkt(alle_an):
    """TW-6 (Durchtest 12.11.): auch Dokument und Ordner starten direkt — sie beginnen mit einer
    Frage, und ein Upload-Feld allein schreibt nichts. „Aus eigenen Inhalten“ startet einen
    schreibenden Auftrag und bleibt ein Vorschlag."""
    # Plan 2026-11-16, TG-6: „Themenbaum erstellen“ startet direkt — sein Auftrag hat die
    # Rückfrage direkt davor (``werkzeuge.ablauf_schreibt_ungefragt``). Plan 2026-11-20, G1: die
    # vier alten Abläufe sind nicht mehr im Werk.
    assert vorschlag._direkt(alle_an["themenbaum"])
    for ablauf in alle_an.values():                 # jeder Themenbaum-Ablauf fragt zuerst
        if ablauf.id.startswith("themenbaum"):
            # Zweites Review TG-2: vor der Frage darf nur stehen, was nichts zeigt — die Prüfung,
            # was bereitliegt (``bereitgestellt``), und eine Verzweigung
            erste = next(s for s in ablauf.schritte if not (
                s.typ == "verzweigung" or (s.typ == "werkzeug" and s.werkzeug == "bereitgestellt")))
            assert erste.optionen, ablauf.id


def test_review_qtw_2_keine_beschreibung_wird_gekuerzt(alle_an, monkeypatch):
    """Querschnitts-Review TW, Befund 2: ``wann``/``nicht_wann`` aller Seeds kommen ganz an."""
    monkeypatch.setattr(ausloeser, "erfuellt", lambda _a: True)
    for werkzeug in vorschlag.werkzeuge("de"):
        assert "…" not in werkzeug["function"]["description"], werkzeug["function"]["name"]


def test_review_qtw_5_im_muster_weg_kommen_die_module_des_schritts_dazu(alle_an):
    from boerdi.services.ablauf import ki_schritt
    from boerdi.ui_module.namen import UI_WERKZEUGE_KEY

    # Plan 2026-11-20, G1: der KI-Schritt des Themen-Wegs im generischen Seed
    schritt = next(s for s in alle_an["themenbaum"].schritte if s.id == "entwurf_thema")
    neu = ki_schritt.mit_schrittmodulen({UI_WERKZEUGE_KEY: ["ui_upload"], "id": "M01"}, schritt)
    assert neu[UI_WERKZEUGE_KEY] == ["ui_upload", "ui_strukturentwurf"] and neu["id"] == "M01"
    ohne = next(s for s in alle_an["themenbaum"].schritte if s.id == "wofuer")
    assert ki_schritt.mit_schrittmodulen({"id": "M01"}, ohne) == {"id": "M01"}
    # Zweites Review TW, Befund 3: ein fehlender Slot des Musters leerte sonst die Werkzeuge
    # (``response_prompt_builder``: degradation und missing_slots → keine Werkzeuge)
    roh = {"id": "M01", "degradation": True, "missing_slots": ["thema"]}
    neu = ki_schritt.mit_schrittmodulen(roh, schritt)
    assert not (neu.get("degradation") and neu.get("missing_slots"))
    assert neu["tools"] == [] and neu[UI_WERKZEUGE_KEY] == ["ui_strukturentwurf"]  # keine Suche
    assert roh["degradation"] is True                   # das Muster selbst bleibt unberührt


def test_review_qtw_9_der_muster_weg_laesst_den_abgelehnten_aus(alle_an, monkeypatch):
    from boerdi.services import generate

    monkeypatch.setattr(ausloeser, "erfuellt", lambda _a: True)
    state = {"entities": {}, "turn_count": 1}
    from boerdi.services.ablauf import zug_basis

    # Plan 2026-11-20, G1: das Werk hat nur noch einen Ablauf, den die KI vorschlägt — ein zweiter
    # (eingefrorenes Beispiel) zeigt, dass nur der abgelehnte fehlt
    roh = yaml.safe_load((pathlib.Path(__file__).parent / "ablauf_beispiele"
                          / "themenbaum_aus_thema.yaml").read_text(encoding="utf-8"))
    roh.pop("tests", None)
    zweiter = AblaufArea.model_validate({**roh, "aktiv": True})
    katalog = [*alle_an.values(), zweiter]
    monkeypatch.setattr(ausloeser, "katalog", lambda: katalog)
    zug_basis.ausstieg_merken(state, "themenbaum_aus_thema")
    assert generate._abgelehnt(state) == "themenbaum_aus_thema"
    namen = [w["function"]["name"] for w in vorschlag.werkzeuge(
        "de", ohne=generate._abgelehnt(state))]
    assert "ablauf-themenbaum_aus_thema" not in namen and "ablauf-themenbaum" in namen



def test_rueckmeldung_ohne_anmeldung_sagt_die_ki_es_statt_still(alle_an, monkeypatch):
    """Nutzer-Entscheid 11.11. „Hinweis + weiterhelfen“: passt die Wendung zu einem Ablauf mit
    fehlender Anmeldung, startet er nicht — die KI bekommt eine Zeile und sagt es in einem Satz."""
    from boerdi.services.ablauf import zug

    satz = "Themenbaum mit meinen Dateien erstellen"
    monkeypatch.setattr(ausloeser, "fehlt", lambda _a: "anmeldung")  # R2-b
    assert zug.text_ausloeser(satz) is None
    zeile = zug.anmelde_zeile(satz, "de")
    # TG-6: die Wendung gehört jetzt zu „Themenbaum erstellen“
    assert zeile and zeile.startswith("[ABLAUF OHNE ANMELDUNG") and "Themenbaum erstellen" in zeile
    assert zug.anmelde_zeile(satz, "de", ohne="themenbaum") is None
    assert zug.anmelde_zeile("Was ist Photosynthese?", "de") is None
    monkeypatch.setattr(ausloeser, "fehlt", lambda _a: None)
    assert zug.anmelde_zeile(satz, "de") is None          # angemeldet: der Ablauf startet selbst


def test_tw6_ein_upload_feld_allein_schreibt_nicht(alle_an):
    from boerdi.services.ablauf import werkzeuge

    # Plan 2026-11-20, G1: vorher „aus einem Dokument“ und „aus eigenen Inhalten“
    assert werkzeuge.ablauf_schreibt(alle_an["sammlung_pruefen"])                 # Einbettung
    assert not werkzeuge.ablauf_schreibt_selbst(alle_an["sammlung_pruefen"])
    assert werkzeuge.ablauf_schreibt_selbst(alle_an["themenbaum"])                # Auftrag


def test_tw6_der_satz_zur_anmeldung_kommt_vom_system(alle_an, monkeypatch):
    from boerdi.services.ablauf import zug

    monkeypatch.setattr(ausloeser, "fehlt", lambda _a: "anmeldung")
    satz = zug.anmelde_satz("Themenbaum mit meinen Dateien erstellen", "de")
    assert satz and "Themenbaum erstellen" in satz and "melde dich" in satz   # TG-6
    assert zug.anmelde_satz("Wie geht es dir?", "de") is None
    monkeypatch.setattr(ausloeser, "fehlt", lambda _a: None)
    assert zug.anmelde_satz("Themenbaum mit meinen Dateien erstellen", "de") is None


def test_tw6_ohne_arbeitsgrundlage_lenkt_ein_modul_auf_den_ablauf_um(alle_an, monkeypatch):
    """Durchtest 12.11.: die KI griff trotz Regel meist direkt zum Modul. Ohne Arbeitsgrundlage
    läuft ``ui_strukturentwurf``/``ui_upload`` nicht, die Antwort nennt den passenden Ablauf
    (Review TW-6, Befunde 1–3: kein pauschales Verdecken)."""
    monkeypatch.setattr(ausloeser, "erfuellt", lambda _a: True)
    angeboten = {w["function"]["name"] for w in vorschlag.werkzeuge("de")}
    zustand: dict = {"entities": {}, "turn_count": 1}
    entwurf = vorschlag.umlenkung("ui_strukturentwurf", {"thema": "Optik"}, angeboten, zustand)
    # Plan 2026-11-16, TG-6: ohne Ablauf ohne Upload (die alten sind aus) „Themenbaum erstellen“
    assert entwurf and "ablauf-themenbaum (" in entwurf
    assert "aus_dokument" not in entwurf and "sammlungsstruktur" not in entwurf
    upload = vorschlag.umlenkung("ui_upload", {"zweck": "sammlungsstruktur"}, angeboten, zustand)
    assert upload and "ablauf-themenbaum (" in upload
    # der zweite Versuch im selben Zug läuft durch (die Person will es ausdrücklich ohne)
    assert vorschlag.umlenkung("ui_strukturentwurf", {"thema": "Optik"}, angeboten, zustand) is None
    # nie mit Arbeitsgrundlage: Argumente, gemerkte Grundlage, Ausstieg, kein Ablauf angeboten
    for args in ({"thema": "x", "vorlage": {"knoten": []}}, {"thema": "x", "erneut_zeigen": True},
                 {"thema": "x", "aus_dokument": True}):
        assert vorschlag.umlenkung("ui_strukturentwurf", args, angeboten, {"entities": {}}) is None
    assert vorschlag.umlenkung("ui_strukturentwurf", {"thema": "x"}, angeboten,
                               {"entities": {}, vorschlag.GRUNDLAGE_KEY: True}) is None
    ausgestiegen: dict = {"entities": {}, "turn_count": 1}
    zug_basis = __import__("boerdi.services.ablauf.zug_basis", fromlist=["x"])
    zug_basis.ausstieg_merken(ausgestiegen, "themenbaum")      # Plan 2026-11-20, G1
    assert vorschlag.umlenkung("ui_upload", {"zweck": "sammlungsstruktur"}, angeboten,
                               ausgestiegen) is None
    ohne_ablauf: set[str] = set()
    assert vorschlag.umlenkung("ui_strukturentwurf", {"thema": "x"}, ohne_ablauf,
                               {"entities": {}}) is None
    assert vorschlag.umlenkung("ui_entscheidung", {}, angeboten, {"entities": {}}) is None


def test_tw6_arbeitsgrundlage(monkeypatch):
    from boerdi.services import arbeitsstand_verweis

    assert not vorschlag.arbeitsgrundlage({}, "a")
    from boerdi.ui_module import strukturentwurf_merken

    assert vorschlag.arbeitsgrundlage(
        {strukturentwurf_merken.KEY: {"daten": kurzform({"titel": "T", "knoten": []}),
                                      "zuege": 3}}, "a") is True
    monkeypatch.setattr(arbeitsstand_verweis, "verweis",
                        lambda _e, _a: {"teile": {"draft": {"v": 1}}})
    assert vorschlag.arbeitsgrundlage({}, "a")
    monkeypatch.setattr(arbeitsstand_verweis, "verweis",
                        lambda _e, _a: {"teile": {"zweck": {"v": 1}}})
    assert not vorschlag.arbeitsgrundlage({}, "a")
