"""Plan 2026-12-11 (Tour-Rückbau), Reviews R5a/R5b/R5c: Befunde an den Startchips.

Jeder Test hält einen Befund fest; die Nummern stehen im Plan (Abschnitt R5) und in der
Änderungsnotiz ``docs/aenderungen/2026-12-11-tour-rueckbau.md``.
"""

from __future__ import annotations

from boerdi.domain import startchips as sc
from tests.test_startchips import _ablauf, _katalog

# ── R5a-1: alte Listen mit dem Tour-Chip an verschiedenen Stellen ───────────────────────────────


def test_tour_chip_an_verschiedenen_stellen_der_sprachlisten_paart_nichts_falsch():
    """Der alte Seed verglich den Tour-Chip per Text, nicht per Position — die beiden Listen durften
    ihn an verschiedenen Stellen tragen. Kein Text-Chip darf dadurch die Führung starten."""
    alt = {"quick_replies": ["A", "B", "Tour", "C"], "tour_reply": "Tour",
           "quick_replies_en": ["A_en", "Tour_en", "C_en"], "tour_reply_en": "Tour_en"}
    chips = sc.chips(alt)
    ablauf_chips = [c for c in chips if c["kind"] == "ablauf"]
    assert ablauf_chips == [{"label": "Tour", "label_en": "Tour_en", "kind": "ablauf",
                             "ablauf": sc.FUEHRUNG}]
    texte = [(c["label"], c["label_en"]) for c in chips if c["kind"] == "text"]
    # Die übrigen Einträge bleiben, jeder genau einmal, in ihrer Reihenfolge.
    assert [d for d, _ in texte if d] == ["A", "B", "C"]
    assert [e for _, e in texte if e] == ["A_en", "C_en"]
    # Der Ablauf-Chip steht an der Stelle des deutschen Tour-Eintrags.
    assert chips.index(ablauf_chips[0]) == 2


def test_tour_chip_nur_in_einer_sprache():
    alt = {"quick_replies": ["A", "Tour"], "tour_reply": "Tour", "quick_replies_en": ["A_en"]}
    assert sc.chips(alt) == [
        {"label": "A", "label_en": "A_en", "kind": "text", "ablauf": None},
        {"label": "Tour", "label_en": "", "kind": "ablauf", "ablauf": sc.FUEHRUNG},
    ]


# ── R5c-1 (Backend-Seite): ein altes Bündel drückt den Tour-Chip ────────────────────────────────


def test_altes_tour_action_start_zielt_auf_die_fuehrung_nicht_auf_den_ersten_ablauf_chip(
        monkeypatch):
    from types import SimpleNamespace

    from boerdi.services.ablauf import zug
    liste = [{"label": "Themenbaum", "label_en": "", "kind": "ablauf", "ablauf": "themenbaum"},
             {"label": "Führung", "label_en": "", "kind": "ablauf", "ablauf": sc.FUEHRUNG}]
    monkeypatch.setattr(zug, "load_welcome_config", lambda: {"start_chips": liste})
    _katalog(monkeypatch, _ablauf(), _ablauf(id="themenbaum"))
    req = SimpleNamespace(action=None, action_params=None,
                          environment=SimpleNamespace(tour_action="start"))
    assert zug.startchip(req).id == sc.FUEHRUNG
    # Ohne Führungs-Chip ebenso — die Eule des neuen Widgets macht es genauso.
    monkeypatch.setattr(zug, "load_welcome_config", lambda: {"start_chips": liste[:1]})
    assert zug.startchip(req).id == sc.FUEHRUNG


# ── R5b-1/R5b-4: Speichern prüft den Startchip ──────────────────────────────────────────────────


def _fehler(chip: dict) -> list:
    from boerdi.api.config_guards import modell_fehler
    return modell_fehler(sc.BEREICH, {"welcome": {"greeting": "Hallo", "start_chips": [chip]}})


def test_ablauf_chip_ohne_ablauf_wird_beim_speichern_abgewiesen():
    fehler = _fehler({"label": "Los", "kind": "ablauf"})
    assert fehler and fehler[0]["loc"][-1] == "ablauf"
    assert not _fehler({"label": "Los", "kind": "ablauf", "ablauf": "fuehrung"})


def test_chip_ohne_beschriftung_wird_beim_speichern_abgewiesen():
    assert _fehler({"label": " ", "label_en": "", "kind": "text"})
    assert not _fehler({"label": "", "label_en": "Only English", "kind": "text"})


def test_ein_ablauf_an_einem_text_chip_bleibt_erlaubt():
    """NurBei: das Feld ist bei Art „Text“ ausgeblendet; ein alter Wert darf das Speichern nicht
    sperren (er wirkt nicht — ``startchips._chip``)."""
    assert not _fehler({"label": "Los", "kind": "text", "ablauf": "fuehrung"})


def test_schema_bietet_den_ablauf_als_feste_auswahl_nur_bei_art_ablauf():
    from boerdi.domain.config_models.base_widget import ContextPill, StartChip
    for modell in (StartChip, ContextPill):
        feld = modell.model_json_schema()["properties"]["ablauf"]
        assert feld.get("x-nur-bei") == {"feld": "kind", "werte": ["ablauf"]}, modell.__name__
        innen = [s for s in feld.get("anyOf", [feld]) if s.get("type") == "string"][0]
        assert innen.get("x-catalog") == "ablaeufe" and innen.get("x-catalog-fest") is True


# ── R5b-2: die Auswahl sagt, dass ein Ablauf aus ist ─────────────────────────────────────────────


def test_katalog_kennzeichnet_ausgeschaltete_ablaeufe(monkeypatch):
    from boerdi.api import config_choices
    _katalog(monkeypatch, _ablauf(), _ablauf(id="aus_mit_knopf", aktiv=False,
                                             titel={"de": "Aus", "en": "Off"}))
    aus, an = config_choices._SOURCES["ablaeufe"]()
    assert aus["value"] == "aus_mit_knopf" and "ausgeschaltet" in aus["label"]
    assert aus["titel"]["de"].endswith("ausgeschaltet") and aus["titel"]["en"].endswith("off")
    assert "ausgeschaltet" not in an["label"]


# ── R5a-4: „Prüfen“ nennt jeden Grund, aus dem ein Startchip fehlt ───────────────────────────────


def test_pruefung_meldet_einen_startchip_der_an_einer_voraussetzung_scheitert(monkeypatch):
    from boerdi.services.ablauf import ausloeser, pruefung
    ablauf = _ablauf()
    monkeypatch.setattr(ausloeser, "fehlt", lambda a, **_: "server")
    hinweise = pruefung.startchip_warnungen(ablauf, ["begruessung"])
    assert len(hinweise) == 1 and "Begrüßung" in hinweise[0]
    monkeypatch.setattr(ausloeser, "fehlt", lambda a, **_: None)
    assert pruefung.startchip_warnungen(ablauf, ["begruessung"]) == []


# ── R5b-3: die Liste der Abläufe sagt, ob der Startchip erscheint ────────────────────────────────


def test_zeile_der_ablaufliste_sagt_ob_der_startchip_erscheint():
    # Der Wert je Ablauf ist in ``test_ablauf_dokumente`` gedeckt; hier die Vorgabe der Zeile:
    # ein Ablauf, der nirgends als Startchip steht, „erscheint“ nicht.
    from boerdi.api.config_ablauf import AblaufZeile
    assert AblaufZeile.model_fields["startchip_startbar"].default is False


# ── R5a-5: der gestrichene Bereich kommt aus keiner Sicherung zurück ─────────────────────────────


def test_website_tour_ist_gestrichen_und_wird_nicht_wiederhergestellt():
    from boerdi.api.config_guards import is_restorable_area_key
    from boerdi.domain.config_models import GESTRICHENE_BEREICHE
    assert "01-base/website-tour" in GESTRICHENE_BEREICHE
    assert not is_restorable_area_key("01-base/website-tour")


# ── R5a-6: ohne deutsche Beschriftung gelten die eingebauten Chips ───────────────────────────────


def test_ohne_deutsche_beschriftung_greifen_die_eingebauten_chips_nur_im_deutschen(monkeypatch):
    """Früher bekam die deutsche Oberfläche bei leerem ``quick_replies`` die eingebauten Chips;
    eine Liste nur mit englischen Beschriftungen zeigte im Deutschen sonst gar keinen.

    Zweites Review, Befund 2: die englischen bleiben dabei erhalten — im Widget und im Lader (ein
    GET→PUT über ``/config/welcome`` überschrieb sie sonst mit den eingebauten)."""
    from boerdi.services.ablauf import startchip
    from boerdi.services.config_loader import widget as w
    monkeypatch.setattr(w, "area", lambda _k: {"welcome": {
        "greeting": "Hallo", "quick_replies": [], "quick_replies_en": ["Search"]}})
    monkeypatch.setattr(startchip, "startbar", lambda _id: True)
    cfg = w.load_welcome_config()
    assert cfg["start_chips"] == [
        {"label": "", "label_en": "Search", "kind": "text", "ablauf": None}]
    fuers_widget = startchip.begruessung_fuers_widget(cfg)
    assert fuers_widget["quick_replies_en"] == ["Search"]
    assert fuers_widget["quick_replies"][0] == w.WELCOME_DEFAULT_CHIPS[0]["label"]
    assert len(fuers_widget["quick_replies"]) == len(w.WELCOME_DEFAULT_CHIPS)


def test_ganz_ohne_chips_gelten_die_eingebauten(monkeypatch):
    from boerdi.services.config_loader import widget as w
    monkeypatch.setattr(w, "area", lambda _k: {"welcome": {"greeting": "Hallo"}})
    assert w.load_welcome_config()["start_chips"] == w.WELCOME_DEFAULT_CHIPS


# ── Zweites Review: alte Felder neben ``start_chips``, Tour nur deutsch in gleich langen Listen ──


def test_alte_felder_neben_start_chips_umgehen_die_speicherpruefung_nicht():
    """Befund 1: ein ``tour_reply: ""`` neben ``start_chips`` ließ den Validator die bereinigte
    Liste einsetzen — Art „Ablauf“ ohne Ablauf und leere Beschriftungen gingen dann durch."""
    from boerdi.api.config_guards import modell_fehler
    fehler = modell_fehler("01-base/welcome-config", {"welcome": {
        "greeting": "x", "tour_reply": "",
        "start_chips": [{"label": "Los", "kind": "ablauf"}, {"label": " "}]}})
    assert {tuple(f["loc"][:3]) for f in fehler} == {
        ("welcome", "start_chips", 0), ("welcome", "start_chips", 1)}


def test_tour_nur_deutsch_bei_gleich_langen_listen_nimmt_den_englischen_eintrag_mit():
    """Befund 3: ohne ``tour_reply_en`` blieb der englische Tour-Eintrag stehen und verschob die
    Paare. Gleich lange Listen sind nach Stelle gepaart — der englische an der Stelle des deutschen
    Tour-Eintrags gehört zur Tour."""
    chips = sc.chips({"quick_replies": ["A", "Tour", "B"], "tour_reply": "Tour",
                      "quick_replies_en": ["Aen", "Touren", "Ben"]})
    assert chips == [
        {"label": "A", "label_en": "Aen", "kind": "text", "ablauf": None},
        {"label": "Tour", "label_en": "Touren", "kind": "ablauf", "ablauf": sc.FUEHRUNG},
        {"label": "B", "label_en": "Ben", "kind": "text", "ablauf": None},
    ]
