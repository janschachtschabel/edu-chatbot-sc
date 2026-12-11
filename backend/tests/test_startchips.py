"""Plan 2026-12-11 (Tour-Rückbau, R1): typisierte Startchips der Begrüßung und der Seiten-Pills.

Ein Startchip sendet entweder Text (``kind: text``) oder startet einen Ablauf (``kind: ablauf``).
Alte Dokumente (``quick_replies``/``quick_replies_en`` + ``tour_reply``/``tour_reply_en``) werden
beim Lesen übersetzt — ohne Migration, ohne dass ein Eintrag verloren geht (Entscheid E1).
"""

from __future__ import annotations

import json

from boerdi.domain import startchips as sc
from boerdi.domain.config_models.base_widget import WelcomeArea, WelcomeBlock
from boerdi.services.ablauf import zug

ALT = {
    "greeting": "Hallo",
    "quick_replies": ["Suchen", "Führe mich durch die Webseite.", "Was ist WLO?"],
    "tour_reply": "Führe mich durch die Webseite.",
    "greeting_en": "Hello",
    "quick_replies_en": ["Search", "Guide me through the website.", "What is WLO?", "Extra"],
    "tour_reply_en": "Guide me through the website.",
}


def test_alte_felder_werden_startchips_ohne_verlust():
    chips = sc.chips(ALT)
    assert chips == [
        {"label": "Suchen", "label_en": "Search", "kind": "text", "ablauf": None},
        {"label": "Führe mich durch die Webseite.", "label_en": "Guide me through the website.",
         "kind": "ablauf", "ablauf": sc.FUEHRUNG},
        {"label": "Was ist WLO?", "label_en": "What is WLO?", "kind": "text", "ablauf": None},
        # ein englischer Eintrag ohne deutsches Gegenstück geht nicht verloren
        {"label": "", "label_en": "Extra", "kind": "text", "ablauf": None},
    ]


def test_neue_form_gilt_auch_leer_und_alte_felder_zaehlen_dann_nicht():
    assert sc.chips({"start_chips": [], "quick_replies": ["x"]}) == []
    assert sc.chips({"start_chips": [{"label": " Hi ", "kind": "text"}]}) == [
        {"label": "Hi", "label_en": "", "kind": "text", "ablauf": None}]


def test_kaputte_eintraege_fallen_still_weg():
    roh = {"start_chips": [None, "Text", {"kind": "text"}, {"label": "A", "kind": "ablauf"},
                           {"label": "B", "kind": "unbekannt"}]}
    # ohne Beschriftung kein Chip; Ablauf ohne Kennung und unbekannte Art: Text
    assert sc.chips(roh) == [
        {"label": "A", "label_en": "", "kind": "text", "ablauf": None},
        {"label": "B", "label_en": "", "kind": "text", "ablauf": None},
    ]


def test_umschreiben_fuer_den_editor_entfernt_die_alten_felder():
    doc = {"welcome": dict(ALT), "display_rules": {"x": 1}}
    neu = sc.umschreiben(doc)
    assert "quick_replies" not in neu["welcome"] and "tour_reply_en" not in neu["welcome"]
    assert neu["welcome"]["start_chips"] == sc.chips(ALT)
    assert neu["welcome"]["greeting"] == "Hallo" and neu["display_rules"] == {"x": 1}
    assert doc["welcome"]["quick_replies"]            # das Original bleibt unberührt
    # schon neu: unverändert
    assert sc.umschreiben(neu) == neu


def test_modell_nimmt_alte_und_neue_form():
    alt = WelcomeArea.model_validate({"welcome": ALT})
    assert [c.kind for c in alt.welcome.start_chips] == ["text", "ablauf", "text", "text"]
    assert not hasattr(alt.welcome, "tour_reply")
    neu = WelcomeBlock.model_validate(
        {"greeting": "x", "start_chips": [{"label": "F", "kind": "ablauf", "ablauf": "fuehrung"}]})
    assert neu.start_chips[0].ablauf == "fuehrung"


def test_quick_reply_text_und_ablauf():
    chips = sc.chips(ALT)
    startbar = {sc.FUEHRUNG}.__contains__
    de = sc.als_quick_replies(chips, "de", startbar)
    assert de[0] == "Suchen" and de[2] == "Was ist WLO?"
    teile = de[1].split("|", 3)
    assert teile[:3] == ["__action__", "Führe mich durch die Webseite.", zug.AKTION]
    assert json.loads(teile[3]) == {"ablauf": "fuehrung", "chip": True}
    # ein Eintrag nur auf Englisch steht wie bisher nicht in der deutschen Liste
    assert len(de) == 3
    en = sc.als_quick_replies(chips, "en", startbar)
    assert en[0] == "Search" and "Guide me through the website." in en[1] and en[3] == "Extra"


def test_nicht_startbarer_ablauf_fehlt_statt_ins_leere_zu_fuehren():
    assert sc.als_quick_replies(sc.chips(ALT), "de", lambda _id: False) == [
        "Suchen", "Was ist WLO?"]


def test_trennzeichen_in_der_beschriftung_bricht_den_chip_nicht():
    chip = {"label": "A|B", "label_en": "", "kind": "ablauf", "ablauf": "fuehrung"}
    s = sc.als_quick_replies([chip], "de", lambda _id: True)[0]
    assert s.split("|", 3)[1] == "A/B"


def test_englische_liste_leer_wenn_nichts_englisch_gepflegt():
    chips = sc.chips({"start_chips": [{"label": "Nur deutsch", "kind": "text"}]})
    assert sc.hat_englisch(chips) is False
    assert sc.hat_englisch(sc.chips(ALT)) is True


def test_aktion_entspricht_dem_ablauf_zug():
    assert sc.AKTION == zug.AKTION


# ── Dienst: startbar und Ausgabe ans Widget ─────────────────────────────────────────────────────

def _ablauf(**mehr):
    from boerdi.domain.config_models.ablauf import AblaufArea
    return AblaufArea.model_validate({
        "id": "fuehrung", "titel": {"de": "Führung"}, "aktiv": True,
        "ausloeser": [{"art": "knopf"}],
        "schritte": [{"id": "ende", "typ": "ende", "text": {"de": "Fertig."}}], **mehr})


def _katalog(monkeypatch, *abl):
    from boerdi.services.ablauf import ausloeser
    monkeypatch.setattr(ausloeser, "katalog", lambda: list(abl))
    monkeypatch.setattr(ausloeser, "has_personal_auth", lambda: False)


def test_startbar_nur_aktiv_mit_knopf_ohne_pflichtdaten(monkeypatch):
    from boerdi.services.ablauf import startchip
    _katalog(monkeypatch, _ablauf())
    assert startchip.startbar("fuehrung") is True
    assert startchip.startbar("gibtsnicht") is False
    _katalog(monkeypatch, _ablauf(aktiv=False))
    assert startchip.startbar("fuehrung") is False
    _katalog(monkeypatch, _ablauf(ausloeser=[{"art": "text", "wendungen": ["x"]}]))
    assert startchip.startbar("fuehrung") is False
    _katalog(monkeypatch, _ablauf(start=[{"name": "thema", "typ": "text", "pflicht": True}]))
    assert startchip.startbar("fuehrung") is False


def test_eine_fehlende_anmeldung_versteckt_den_chip_nicht(monkeypatch):
    # Der Start sagt dann, dass die Anmeldung fehlt — der Chip führt nicht ins Leere.
    from boerdi.services.ablauf import startchip
    _katalog(monkeypatch, _ablauf(voraussetzungen=["anmeldung"]))
    assert startchip.startbar("fuehrung") is True


def test_begruessung_fuers_widget(monkeypatch):
    from boerdi.services.ablauf import startchip
    _katalog(monkeypatch, _ablauf())
    aus = startchip.begruessung_fuers_widget({"greeting": "Hallo", "greeting_en": "Hello",
                                              "start_chips": sc.chips(ALT)})
    assert aus["greeting"] == "Hallo" and aus["greeting_en"] == "Hello"
    assert aus["quick_replies"][0] == "Suchen" and aus["quick_replies"][1].startswith("__action__|")
    assert aus["quick_replies_en"][3] == "Extra"
    # alte Bundles vergleichen hiergegen — leer: kein Text startet mehr eine eingebaute Tour
    assert aus["tour_reply"] == "" and aus["tour_reply_en"] == ""
    _katalog(monkeypatch)
    nur_text = startchip.begruessung_fuers_widget({"greeting": "x", "start_chips": [
        {"label": "Nur", "label_en": "", "kind": "text", "ablauf": None}]})
    assert nur_text["quick_replies_en"] == []


def test_katalog_ablaeufe_nennt_nur_abläufe_mit_knopf(monkeypatch):
    """Die Auswahl am Startchip: jeder Ablauf mit Knopf-Auslöser, auch ein gerade ausgeschalteter
    (sonst verschwände die gewählte Kennung aus der Auswahl, sobald jemand ihn ausschaltet)."""
    from boerdi.api import config_choices
    _katalog(monkeypatch, _ablauf(), _ablauf(id="ohne_knopf", ausloeser=[]),
             _ablauf(id="aus_mit_knopf", aktiv=False, titel={"de": "Aus", "en": "Off"}))
    eintraege = config_choices._SOURCES["ablaeufe"]()
    assert [e["value"] for e in eintraege] == ["aus_mit_knopf", "fuehrung"]
    aus = eintraege[0]
    # Review R5b-2: der ausgeschaltete trägt den Zusatz in Beschriftung und Titel
    assert aus["titel"] == {"de": "Aus – ausgeschaltet", "en": "Off – switched off"}
    assert "aus_mit_knopf" in aus["label"]
