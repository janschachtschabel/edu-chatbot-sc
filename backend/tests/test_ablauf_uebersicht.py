"""Paket F (Plan 2026-11-20): die Übersicht der Abläufe sagt, wodurch ein Ablauf startet und was
er verwendet — gerechnet am Server aus dem geprüften Ablauf (``services/ablauf/uebersicht``), die
Liste trägt Zahlen, ein Beispiel und Namen, nie die Dokumente.
"""

from __future__ import annotations

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.domain.config_models.kestra_flows import METADATEN_FLOW, SCHREIBENDE_FLOWS
from boerdi.services.ablauf import uebersicht

_ENDE = {"id": "ende", "typ": "ende", "text": {"de": "Fertig."}}


def _ablauf(kennung: str = "probe", **mehr) -> AblaufArea:
    return AblaufArea.model_validate({
        "id": kennung, "titel": {"de": kennung.title()}, "aktiv": True,
        "schritte": [_ENDE], **mehr})


def _sicht(ablauf: AblaufArea, *, tour: uebersicht.TourLage | None = None,
           schreibende: frozenset[str] = SCHREIBENDE_FLOWS) -> uebersicht.Uebersicht:
    return uebersicht.uebersicht(ablauf, tour=tour or uebersicht.TourLage(),
                                 schreibende=schreibende)


# ── Startet durch ───────────────────────────────────────────────────────────────────────────

def test_wendungen_zahl_und_erste_als_beispiel():
    sicht = _sicht(_ablauf(ausloeser=[
        {"art": "text", "wendungen": ["zeig mir die seite", " rundgang "]},
        {"art": "knopf"},
        {"art": "text", "wendungen": ["rundgang", "führung starten"]}]))
    assert sicht.wendungen == 3                              # ohne die doppelte
    assert sicht.wendung_beispiel == "zeig mir die seite"


def test_ein_langes_beispiel_wird_gekuerzt():
    lang = "bitte zeig mir einmal die ganze webseite von vorn bis hinten"
    sicht = _sicht(_ablauf(ausloeser=[{"art": "text", "wendungen": [lang]}]))
    assert sicht.wendung_beispiel == lang[:uebersicht.BEISPIEL_ZEICHEN - 1] + "…"
    assert len(sicht.wendung_beispiel) == uebersicht.BEISPIEL_ZEICHEN


def test_ohne_text_ausloeser_keine_wendungen():
    sicht = _sicht(_ablauf(ausloeser=[{"art": "knopf"}]))
    assert sicht.wendungen == 0 and sicht.wendung_beispiel == ""


def test_seitenmuster_und_module_der_ausloeser():
    sicht = _sicht(_ablauf(ausloeser=[
        {"art": "seite", "muster": ["/home/", "/fach/*"]},
        {"art": "seite", "muster": ["/home/"]},
        {"art": "modul", "modul": "ui_upload", "wenn_teil": "datei"},
        {"art": "modul", "modul": "ui_upload"}]))
    assert sicht.seiten_muster == 2
    assert sicht.start_module == ["ui_upload"]


def test_f9_wendungen_zaehlen_in_ihrer_vergleichsform():
    """Review F/G (F9): gezählt wird, wie der Zug vergleicht (``pruefung.wendung``: klein,
    Leerraum zusammengezogen) — das Beispiel behält die erste Schreibweise."""
    sicht = _sicht(_ablauf(ausloeser=[
        {"art": "text", "wendungen": ["Zeig mir  die Seite", "zeig mir die seite", "RUNDGANG"]},
        {"art": "text", "wendungen": ["rundgang ", "führung"]}]))
    assert sicht.wendungen == 3
    assert sicht.wendung_beispiel == "Zeig mir  die Seite"


def _lage(chip: str | None = None, stand: str = "", *, tour_an: bool = True):
    return uebersicht.TourLage(chip=chip, stand=stand, tour_an=tour_an)


def test_der_tour_chip_sagt_welche_fuehrung_gilt():
    fuehrung = _ablauf("fuehrung", tour_chip=True, ausloeser=[{"art": "knopf"}])
    assert _sicht(_ablauf(), tour=_lage("fuehrung", "ersetzt")).tour_stand == ""   # ohne Tour-Chip
    assert _sicht(fuehrung, tour=_lage("fuehrung", "ersetzt")).tour_stand == "ersetzt"
    # am Chip, aber nicht startbar (kein Knopf, Voraussetzung fehlt auch mit Anmeldung)
    assert _sicht(fuehrung, tour=_lage("fuehrung")).tour_stand == "eingebaut"
    assert _sicht(fuehrung, tour=_lage("andere", "ersetzt")).tour_stand == "anderer"


def test_f6_eine_fuehrung_nur_fuer_angemeldete_sagt_es():
    """Review F/G (F6): mit ``voraussetzungen: [anmeldung]`` ersetzt der Ablauf die Tour nur für
    Angemeldete — „nicht startbar“ widerspräche „Prüfen“."""
    fuehrung = _ablauf("fuehrung", tour_chip=True, ausloeser=[{"art": "knopf"}],
                       voraussetzungen=["anmeldung"])
    assert _sicht(fuehrung, tour=_lage("fuehrung", "nur_angemeldet")).tour_stand == "nur_angemeldet"


def test_f7_ohne_eingebaute_tour_ist_keine_fuehrung_aktiv():
    """Review F/G (F7): ist die Web-Tour aus, gilt sie nicht — auch, wenn der Ablauf nicht
    startet."""
    fuehrung = _ablauf("fuehrung", tour_chip=True, ausloeser=[{"art": "knopf"}])
    aus = _ablauf("fuehrung", tour_chip=True, aktiv=False, ausloeser=[{"art": "knopf"}])
    assert _sicht(fuehrung, tour=_lage("fuehrung", tour_an=False)).tour_stand == "keine"
    assert _sicht(aus, tour=_lage(tour_an=False)).tour_stand == "keine"
    assert _sicht(aus, tour=_lage()).tour_stand == "eingebaut"
    # ersetzt der Ablauf die Tour, ist es gleich, ob sie an wäre
    ersetzt = _lage("fuehrung", "ersetzt", tour_an=False)
    assert _sicht(fuehrung, tour=ersetzt).tour_stand == "ersetzt"


def test_f8_aus_steht_vor_anderer_und_ein_frueherer_geht_vor_auch_wenn_er_nicht_startet():
    """Review F/G (F8): ein ausgeschalteter Ablauf bekam ``anderer``, obwohl er eingeschaltet
    selbst vorginge; und ein zweiter Ablauf mit Tour-Chip las sich „nicht startbar“, wenn der
    erste nicht startbar war — der Chip gehört aber weiter dem ersten
    (``ausloeser.per_tour_chip``)."""
    aus = _ablauf("fuehrung", tour_chip=True, aktiv=False, ausloeser=[{"art": "knopf"}])
    zweiter = _ablauf("spaeter", tour_chip=True, ausloeser=[{"art": "knopf"}])
    # aus, ein anderer hält den Chip: was gilt, steht an dessen Zeile
    assert _sicht(aus, tour=_lage("spaeter", "ersetzt")).tour_stand == "aus"
    assert _sicht(aus, tour=_lage("spaeter")).tour_stand == "aus"
    # der erste hält den Chip und startet nicht: der zweite steht trotzdem dahinter
    assert _sicht(zweiter, tour=_lage("fuehrung")).tour_stand == "anderer"
    assert _sicht(zweiter, tour=_lage("fuehrung", "nur_angemeldet")).tour_stand == "anderer"


def test_die_tour_lage_kommt_einmal_je_liste_aus_dem_katalog(monkeypatch):
    """``ausloeser.tour_lage``: wer den Tour-Chip hält (der erste aktive Ablauf mit Tour-Chip) und
    was er für die eingebaute Tour heißt — aus Sicht einer nicht angemeldeten Person (das Studio
    hat keine), mit dem Blick auf die Anmeldung (Review F/G, F6)."""
    from boerdi.services.ablauf import ausloeser

    def lage(*ablaeufe: AblaufArea) -> tuple[str | None, str]:
        monkeypatch.setattr(ausloeser, "katalog", lambda: list(ablaeufe))
        return ausloeser.tour_lage()

    knopf = [{"art": "knopf"}]
    assert lage(_ablauf()) == (None, "")
    assert lage(_ablauf("f", tour_chip=True, ausloeser=knopf)) == ("f", "ersetzt")
    assert ausloeser.ersetzt_tour() is not None                   # dieselbe Regel wie im Zug
    assert lage(_ablauf("f", tour_chip=True, ausloeser=knopf,
                        voraussetzungen=["anmeldung"])) == ("f", "nur_angemeldet")
    assert ausloeser.ersetzt_tour() is None                       # ohne Anmeldung gilt die Tour
    assert lage(_ablauf("f", tour_chip=True)) == ("f", "")        # ohne Knopf nicht startbar
    # ein ausgeschalteter zählt nicht; der erste aktive hält den Chip, auch wenn er nicht startet
    assert lage(_ablauf("a", tour_chip=True, aktiv=False, ausloeser=knopf),
                _ablauf("b", tour_chip=True),
                _ablauf("c", tour_chip=True, ausloeser=knopf)) == ("b", "")


# ── Verwendet ───────────────────────────────────────────────────────────────────────────────

def test_werkzeuge_module_und_flows_je_einmal_in_der_reihenfolge_des_ablaufs():
    sicht = _sicht(_ablauf(schritte=[
        {"id": "suchen", "typ": "werkzeug", "werkzeug": "search_wlo_all", "schreibt": "treffer"},
        {"id": "frei", "typ": "agent",
         "agent": {"werkzeuge": ["ui_entscheidung", "search_wlo_all", "get_collection_overview"]}},
        {"id": "hoch", "typ": "modul", "modul": "ui_upload"},
        {"id": "nochmal", "typ": "modul", "modul": "ui_upload"},
        {"id": "job", "typ": "auftrag", "flow": "wlo/volltext", "schreibt": "text"},
        {"id": "job2", "typ": "auftrag", "flow": "wlo/volltext", "schreibt": "text2"},
        _ENDE]))
    assert sicht.werkzeuge == ["search_wlo_all", "get_collection_overview"]
    # ein UI-Modul unter den Werkzeugen der KI ist ein UI-Modul, kein Werkzeug
    assert sicht.ui_module == ["ui_entscheidung", "ui_upload"]
    assert sicht.flows == ["wlo/volltext"]
    assert sicht.flow_schreibt is False


def test_f10_ein_ui_modul_zaehlt_nach_dem_katalog_nicht_nach_dem_vorsatz():
    """Review F/G (F10): Liste und Editor zählen gleich — ein UI-Modul ist, was im Katalog der
    Module steht; ein Name, der nur mit ``ui_`` beginnt, bleibt ein Werkzeug."""
    sicht = _sicht(_ablauf(schritte=[
        {"id": "frei", "typ": "agent",
         "agent": {"werkzeuge": ["ui_entscheidung", "ui_gibt_es_nicht"]}}, _ENDE]))
    assert sicht.ui_module == ["ui_entscheidung"] and sicht.werkzeuge == ["ui_gibt_es_nicht"]


def test_ein_flow_schreibt_mit_vermerk_am_schritt_oder_als_bekannt_schreibender_flow():
    mit_vermerk = _ablauf(schritte=[
        {"id": "job", "typ": "auftrag", "flow": "wlo/sammlung", "schreibt": "t",
         "repo_schreibt": True}, _ENDE])
    assert _sicht(mit_vermerk).flow_schreibt is True
    bekannt = _ablauf(schritte=[
        {"id": "job", "typ": "auftrag", "flow": METADATEN_FLOW, "schreibt": "t"}, _ENDE])
    assert _sicht(bekannt).flow_schreibt is True
    im_studio = _ablauf(schritte=[
        {"id": "job", "typ": "auftrag", "flow": "wlo/sammlung", "schreibt": "t"}, _ENDE])
    assert _sicht(im_studio).flow_schreibt is False
    assert _sicht(im_studio, schreibende=frozenset({"wlo/sammlung"})).flow_schreibt is True


def test_ein_ablauf_ohne_alles():
    sicht = _sicht(_ablauf())
    assert (sicht.werkzeuge, sicht.ui_module, sicht.flows, sicht.start_module) == ([], [], [], [])
    assert sicht.flow_schreibt is False and sicht.seiten_muster == 0
