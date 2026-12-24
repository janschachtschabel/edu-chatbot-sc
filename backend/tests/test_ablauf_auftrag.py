"""Paket K1a: der Schritt ``auftrag`` — ein b-api-Auftrag (Kestra-Flow) im Ablauf.

Der Treiber startet den Flow über die Umgebung (nur mit Anmeldung, nur freigeschaltete Flows) und
hält an (``wartet_auftrag``); die Job-ID liegt in ``vorgang_auftraege``. „Stand prüfen“
(``ablauf_auftrag_pruefen``) fragt im Zug der Person ab: läuft noch → Hinweis; fertig → die Ausgaben
werden Teil ``schreibt``, der Treiber setzt fort; Fehler → ``bei_fehler`` oder Ende mit Hinweis.
"""

from __future__ import annotations

import asyncio
import copy
import json
from types import SimpleNamespace

import pytest

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.i18n import bot_text
from boerdi.services import arbeitsstand, vorgaenge, vorgang_aktion
from boerdi.services.ablauf import auftrag_zug, ausloeser, treiber, zug, zug_basis
from boerdi.services.ablauf.pruefung import pruefe
from boerdi.services.auftraege import ablage, client
from boerdi.settings import get_settings
from tests.test_ablauf_zug import _S, _req, _Speicher

_SCHRITTE = [
    {"id": "lesen", "typ": "auftrag", "flow": "wlo/volltext",
     "argumente": {"dokument": {"$teil": "document"}}, "schreibt": "volltext",
     "bei_fehler": "schade", "text": {"de": "Ich lasse das Dokument lesen."}},
    {"id": "fertig", "typ": "ende", "text": {"de": "Gelesen."}},
    {"id": "schade", "typ": "ende", "text": {"de": "Das Lesen hat nicht geklappt."}},
]


def _roh(**mehr):
    return {"id": "lesen", "titel": {"de": "Lesen"}, "aktiv": True, "ausloeser": [{"art": "knopf"}],
            "voraussetzungen": ["anmeldung"], "schritte": copy.deepcopy(_SCHRITTE), **mehr}


@pytest.fixture
def freigeschaltet(monkeypatch):
    monkeypatch.setenv("B_API_JOBS_START_PATH", "/api/v1/flows/{flow}/jobs")
    monkeypatch.setenv("B_API_JOBS_FLOWS", "wlo/volltext")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


# ── Prüfung ─────────────────────────────────────────────────────────────────────────────────

def test_ein_gueltiger_auftrag_schritt(freigeschaltet):
    assert pruefe(AblaufArea.model_validate(_roh())) == []


@pytest.mark.parametrize(("aenderung", "erwartet"), [
    ({"flow": None}, "Flow"),
    # Rückmeldung 16.11.: ein Befund nur ohne Ersatzweg — mit ``bei_fehler`` ist es ein Hinweis
    ({"flow": "wlo/nicht-frei", "bei_fehler": None}, "nicht freigegeben"),
    ({"schreibt": None}, "Ergebnis"),
])
def test_befunde_am_auftrag_schritt(freigeschaltet, aenderung, erwartet):
    roh = _roh()
    roh["schritte"][0].update(aenderung)
    befunde = pruefe(AblaufArea.model_validate(roh))
    assert any(erwartet in b for b in befunde), befunde


def test_ein_auftrag_braucht_die_anmeldung(freigeschaltet):
    """Plan 2026-11-16, TG-6: ohne die Voraussetzung genügt ein Ersatzweg (``bei_fehler``) —
    ohne Anmeldung startet der Auftrag nicht, der Schritt nimmt den Ersatzweg."""
    roh = _roh(voraussetzungen=[])
    roh["schritte"][0]["bei_fehler"] = None
    befunde = pruefe(AblaufArea.model_validate(roh))
    assert any("Anmeldung" in b for b in befunde), befunde
    mit_ersatz = _roh(voraussetzungen=[])
    mit_ersatz["schritte"][0]["bei_fehler"] = mit_ersatz["schritte"][-1]["id"]
    assert not any("Voraussetzung Anmeldung" in b
                   for b in pruefe(AblaufArea.model_validate(mit_ersatz)))


def test_ohne_einrichtung_ist_jeder_flow_ohne_ersatzweg_ein_befund(monkeypatch):
    monkeypatch.delenv("B_API_JOBS_START_PATH", raising=False)
    get_settings.cache_clear()
    roh = _roh()
    roh["schritte"][0]["bei_fehler"] = None   # Rückmeldung 16.11.: mit Ersatzweg nur ein Hinweis
    assert any("nicht freigegeben" in b for b in pruefe(AblaufArea.model_validate(roh)))
    assert not any("nicht freigegeben" in b for b in pruefe(AblaufArea.model_validate(_roh())))


# ── Treiber ────────────────────────────────────────────────────────────────────────────────

def _umgebung(teile=None, job="job-1"):
    teile = teile or {}
    gestartet: list = []

    async def lader(name):
        return teile.get(name)

    async def starte(flow, args):
        gestartet.append((flow, args))
        return job

    return treiber.Umgebung(teile=lader, auftrag_starten=starte), gestartet


def test_der_treiber_startet_den_auftrag_und_haelt_an():
    ablauf = AblaufArea.model_validate(_roh())
    umgebung, gestartet = _umgebung({"document": {"upload_id": "u1"}})
    aus = asyncio.run(treiber.starten(ablauf, umgebung))
    assert gestartet == [("wlo/volltext", {"dokument": {"upload_id": "u1"}})]
    assert aus.lauf["status"] == treiber.WARTET_AUFTRAG and aus.lauf["schritt"] == "lesen"
    assert aus.auftrag == {"flow": "wlo/volltext", "job_id": "job-1", "schritt": "lesen"}
    assert aus.texte == ["Ich lasse das Dokument lesen."]


def test_ohne_start_oder_ohne_teil_geht_es_zu_bei_fehler():
    ablauf = AblaufArea.model_validate(_roh())
    ohne_teil, gestartet = _umgebung()
    aus = asyncio.run(treiber.starten(ablauf, ohne_teil))
    assert gestartet == [] and aus.texte[-1] == "Das Lesen hat nicht geklappt."
    abgelehnt, _ = _umgebung({"document": {"upload_id": "u1"}}, job=None)
    assert asyncio.run(treiber.starten(ablauf, abgelehnt)).texte[-1] == \
        "Das Lesen hat nicht geklappt."
    keiner = treiber.Umgebung(teile=ohne_teil.teile)
    assert asyncio.run(treiber.starten(ablauf, keiner)).texte[-1] == \
        "Das Lesen hat nicht geklappt."


def test_ein_fertiger_auftrag_wird_teil_und_der_lauf_geht_weiter():
    ablauf = AblaufArea.model_validate(_roh())
    umgebung, _ = _umgebung({"document": {"upload_id": "u1"}})
    lauf = asyncio.run(treiber.starten(ablauf, umgebung)).lauf
    ergebnis = {"outputs": {"markdown": "# T"}, "dateien": []}
    aus = asyncio.run(treiber.weiter_auftrag(ablauf, lauf, ergebnis, umgebung))
    assert aus.texte == ["Gelesen."] and aus.lauf["status"] == "fertig"
    [(name, typ, wert, _z)] = aus.neue_teile
    assert (name, typ, wert) == ("volltext", "wlo.auftrag@1", ergebnis)


def test_ein_gescheiterter_auftrag_geht_zu_bei_fehler():
    ablauf = AblaufArea.model_validate(_roh())
    umgebung, _ = _umgebung({"document": {"upload_id": "u1"}})
    lauf = asyncio.run(treiber.starten(ablauf, umgebung)).lauf
    aus = asyncio.run(treiber.weiter_auftrag(ablauf, lauf, None, umgebung))
    assert aus.texte == ["Das Lesen hat nicht geklappt."] and aus.neue_teile == []
    assert asyncio.run(treiber.weiter_auftrag(ablauf, {**lauf, "status": "fertig"}, None,
                                              umgebung)) is None


# ── Im Zug: Start mit Anmeldung, Stand prüfen ──────────────────────────────────────────────

class _Ablage:
    def __init__(self):
        self.auftraege: list[SimpleNamespace] = []

    async def anlegen(self, s, vorgang_id, *, job_id, flow, schritt):
        for a in self.auftraege:
            if a.vorgang_id == vorgang_id and a.status == "laeuft":
                a.status = "abgebrochen"
        a = SimpleNamespace(vorgang_id=vorgang_id, job_id=job_id, flow=flow, schritt=schritt,
                            status="laeuft")
        self.auftraege.append(a)
        return a

    async def offen(self, s, vorgang_id):
        return next((a for a in reversed(self.auftraege)
                     if a.vorgang_id == vorgang_id and a.status == "laeuft"), None)

    async def letzter(self, s, vorgang_id, schritt):
        return next((a for a in reversed(self.auftraege)
                     if a.vorgang_id == vorgang_id and a.schritt == schritt), None)

    async def abschliessen(self, s, a, status):
        a.status = status

    async def offene_job_ids(self, s, aufrufer):
        return [a.job_id for a in self.auftraege if a.status == "laeuft"
                and getattr(self.speicher.v.get(a.vorgang_id), "aufrufer", None) in aufrufer]


@pytest.fixture
def im_zug(monkeypatch, freigeschaltet):
    sp, ab = _Speicher(), _Ablage()
    ab.speicher = sp
    for name in ("lesen", "anlegen", "teil_setzen", "lauf_setzen", "teil_wert",
                 "beruehren", "alle_loeschen", "alle_sperren", "anonyme_der_sitzung_loeschen",
                 "sitzung_setzen"):
        monkeypatch.setattr(vorgaenge, name, getattr(sp, name))
    for name in ("anlegen", "offen", "letzter", "abschliessen", "offene_job_ids"):
        monkeypatch.setattr(ablage, name, getattr(ab, name))
    for modul in (arbeitsstand, ausloeser, auftrag_zug):
        monkeypatch.setattr(modul, "has_personal_auth", lambda: True)
    monkeypatch.setattr(auftrag_zug, "darf_jobs", lambda: True)
    monkeypatch.setattr(arbeitsstand, "aufrufer_kennung", lambda: "person-a")

    async def nichts(*_a, **_k):
        return None

    monkeypatch.setattr(zug_basis, "save_message", nichts)
    monkeypatch.setattr(zug_basis, "update_session", nichts)
    katalog = {"ablaeufe": [_roh(schritte=[{**_SCHRITTE[0], "argumente": {"text": "fest"}},
                                           *_SCHRITTE[1:]])]}
    monkeypatch.setattr(ausloeser, "_roh_liste",
                        lambda: (katalog).get("ablaeufe") or [])
    gestartet: list = []
    staende: list = []

    async def starten(flow, eingaben):
        gestartet.append((flow, eingaben))
        return "job-1"

    async def stand(job_id):
        return staende.pop(0)

    monkeypatch.setattr(client, "starten", starten)
    monkeypatch.setattr(client, "stand", stand)
    return SimpleNamespace(speicher=sp, ablage=ab, gestartet=gestartet, staende=staende)


def _starte(state, *, freigeben: bool = True):
    """Den Ablauf starten. Paket N4: zeigt der Start die Freigabe-Box (ein Schritt mit
    ``repo_schreibt`` über den MCP), gibt ``freigeben`` sie gleich frei — die Tests vor N4 starteten
    im selben Zug; die Reihenfolge der MCP-Aufrufe (Vorschau, dann Bestätigung) bleibt gleich."""
    anfrage = _req(action=zug.AKTION, action_params={"ablauf": "lesen"})
    antwort = asyncio.run(zug.starten(_S(), anfrage, state))
    return _freigeben(state, antwort) if freigeben else antwort


def _freigeben(state, antwort):
    """Paket N4: „Freigeben“ der Box in ``antwort`` — ohne Box die Antwort selbst."""
    from boerdi.services.ablauf import auftrag_freigabe_zug

    boxen = [b.daten["freigabe"] for b in (antwort.ui.ui_bloecke if antwort.ui else [])
             if b.modul == "ui_inhaltsrahmen" and "freigabe" in b.daten]
    if not boxen:
        return antwort
    anfrage = _req(action=auftrag_freigabe_zug.AKTION_FREIGEBEN,
                   action_params={"ablauf": boxen[0]["ablauf"], "id": boxen[0]["id"]})
    return asyncio.run(auftrag_freigabe_zug.freigeben(_S(), anfrage, state))


def _neu_starten(state, ablauf="lesen"):
    """Paket K, Review B1: ein zweiter Start fragt bei einem wartenden Auftrag erst nach — dann
    „Neu starten“ (gebunden an diesen Lauf) ersetzt ihn."""
    frage = asyncio.run(zug.starten(_S(), _req(action=zug.AKTION,
                                               action_params={"ablauf": ablauf}), state))
    assert frage.content == bot_text("de", "action.ablauf.ersetzen"), frage.content
    [neu] = [json.loads(teile[3]) for teile in (c.split("|", 3) for c in frage.quick_replies)
             if teile[2] == zug.AKTION]
    return asyncio.run(zug.starten(_S(), _req(action=zug.AKTION, action_params=neu), state))


def _pruefe(state):
    anfrage = _req(action=auftrag_zug.AKTION, action_params={"ablauf": "lesen"})
    return asyncio.run(auftrag_zug.pruefen(_S(), anfrage, state))


def test_der_start_haelt_die_job_id_und_zeigt_stand_pruefen(im_zug):
    state: dict = {"entities": {}}
    antwort = _starte(state)
    assert im_zug.gestartet == [("wlo/volltext", {"text": "fest"})]
    [a] = im_zug.ablage.auftraege
    assert a.job_id == "job-1" and a.schritt == "lesen"
    assert antwort.quick_replies[0].split("|")[2] == auftrag_zug.AKTION
    assert state["entities"][arbeitsstand.VERWEIS]["lauf"]["status"] == "wartet_auftrag"


def test_stand_pruefen_laeuft_noch(im_zug):
    state: dict = {"entities": {}}
    _starte(state)
    im_zug.staende.append(client.Stand("laeuft"))
    antwort = _pruefe(state)
    assert antwort.content == bot_text("de", "action.ablauf.auftragLaeuft")
    assert antwort.quick_replies and im_zug.ablage.auftraege[0].status == "laeuft"


def test_stand_pruefen_fertig_setzt_fort(im_zug):
    state: dict = {"entities": {}}
    _starte(state)
    im_zug.staende.append(client.Stand("fertig", {"markdown": "# T"}, [{"name": "a.md",
                                                                       "groesse": 3}]))
    antwort = _pruefe(state)
    # Kein „Stand prüfen“ mehr — unter einem fertigen Lauf stehen die Vorgangs-Knöpfe (Q3).
    assert antwort.content == "Gelesen." and antwort.quick_replies == vorgang_aktion.knoepfe("de")
    [v] = im_zug.speicher.v.values()
    assert v.akte["teile"]["volltext"]["wert"] == {"outputs": {"markdown": "# T"},
                                                   "dateien": [{"name": "a.md", "groesse": 3}]}
    assert im_zug.ablage.auftraege[0].status == "fertig"


def test_stand_pruefen_fehler_geht_zu_bei_fehler(im_zug):
    state: dict = {"entities": {}}
    _starte(state)
    im_zug.staende.append(client.Stand("fehler"))
    antwort = _pruefe(state)
    # Durchtest Paket K (19.11.): ein gescheiterter Auftrag sagt es vor dem Ersatzweg
    assert antwort.content == (bot_text("de", "action.ablauf.auftragFehlgeschlagen", code="")
                               + "\n\nDas Lesen hat nicht geklappt.")
    assert im_zug.ablage.auftraege[0].status == "fehler"


def test_stand_nicht_abrufbar(im_zug, monkeypatch):
    state: dict = {"entities": {}}
    _starte(state)

    async def kaputt(job_id):
        raise client.AuftragFehler("fehler")

    monkeypatch.setattr(client, "stand", kaputt)
    antwort = _pruefe(state)
    assert antwort.content == bot_text("de", "action.ablauf.auftragNichtAbrufbar")
    assert antwort.quick_replies


def test_ohne_anmeldung_startet_kein_auftrag(im_zug, monkeypatch):
    monkeypatch.setattr(auftrag_zug, "has_personal_auth", lambda: False)
    monkeypatch.setattr(ausloeser, "has_personal_auth", lambda: True)   # Voraussetzung täuschen
    state: dict = {"entities": {}}
    antwort = _starte(state)
    assert im_zug.gestartet == [] and antwort.content == "Das Lesen hat nicht geklappt."


def test_stand_pruefen_ohne_wartenden_auftrag(im_zug):
    antwort = _pruefe({"entities": {}})
    assert antwort.content == bot_text("de", "action.ablauf.unbekannt")


# ── Review K1a ───────────────────────────────────────────────────────────────────────────────

def test_ohne_durchgereichten_schluessel_startet_kein_auftrag(im_zug, monkeypatch):
    """Befund 1: nicht auf dem Schlüssel aller (``B_API_KEY``)."""
    monkeypatch.setattr(auftrag_zug, "darf_jobs", lambda: False)
    antwort = _starte({"entities": {}})
    assert im_zug.gestartet == [] and antwort.content == "Das Lesen hat nicht geklappt."


def test_ohne_durchgereichten_schluessel_wird_nicht_abgefragt(im_zug, monkeypatch):
    state: dict = {"entities": {}}
    _starte(state)
    monkeypatch.setattr(auftrag_zug, "darf_jobs", lambda: False)
    antwort = _pruefe(state)
    assert antwort.content == bot_text("de", "action.ablauf.auftragNichtAbrufbar")
    assert im_zug.staende == [] and im_zug.ablage.auftraege[0].status == "laeuft"


def test_ein_konflikt_beim_abholen_laesst_den_auftrag_offen(im_zug, monkeypatch):
    state: dict = {"entities": {}}
    _starte(state)
    im_zug.staende.append(client.Stand("fertig", {"markdown": "# T"}, []))
    zurueck = {"n": 0}

    async def konflikt(*_a, **_k):
        raise vorgaenge.VorgangKonflikt("v-1")

    class _Rueck(_S):
        async def rollback(self):
            zurueck["n"] += 1
            # die Attrappe kennt keine Transaktion: ein Rollback setzt den Stand zurück
            for a in im_zug.ablage.auftraege:
                a.status = "laeuft"

    monkeypatch.setattr(vorgaenge, "lauf_setzen", konflikt)
    anfrage = _req(action=auftrag_zug.AKTION, action_params={"ablauf": "lesen"})
    antwort = asyncio.run(auftrag_zug.pruefen(_Rueck(), anfrage, state))
    assert antwort.content == bot_text("de", "action.ablauf.konflikt") and zurueck["n"] == 1
    assert im_zug.ablage.auftraege[0].status == "laeuft"


def test_ein_ausgeschalteter_ablauf_bricht_lauf_und_auftrag_ab(im_zug, monkeypatch):
    """Befund 9: der Auftrag gilt danach nicht mehr als offen, kein Knopf mehr (Befund 11)."""
    state: dict = {"entities": {}}
    _starte(state)
    katalog = {"ablaeufe": [_roh(aktiv=False)]}
    monkeypatch.setattr(ausloeser, "_roh_liste",
                        lambda: (katalog).get("ablaeufe") or [])
    assert auftrag_zug.pruefen_knoepfe("sitzung-0123456789", state, "de") == []
    antwort = _pruefe(state)
    assert antwort.content == bot_text("de", "action.ablauf.unbekannt")
    assert im_zug.ablage.auftraege[0].status == "abgebrochen"
    [v] = im_zug.speicher.v.values()
    assert v.akte["lauf"]["status"] == "abgebrochen"


# ── Job-Vertrag 2026-11-07: Warnungen und Abbrechen bei der B-API ───────────────────────────

@pytest.fixture
def abbrueche(monkeypatch):
    from boerdi.services import llm_auth

    gesehen: list[str] = []
    monkeypatch.setattr(client, "abbrechen_im_hintergrund", gesehen.append)
    monkeypatch.setattr(llm_auth, "hat_zug_schluessel", lambda: True)
    return gesehen


def test_ein_teilerfolg_reist_im_teil_mit(im_zug):
    state: dict = {"entities": {}}
    _starte(state)
    im_zug.staende.append(client.Stand("fertig", {"n": 3}, [], warnungen=True))
    _pruefe(state)
    [v] = im_zug.speicher.v.values()
    assert v.akte["teile"]["volltext"]["wert"] == {"outputs": {"n": 3}, "dateien": [],
                                                   "warnungen": True}


def test_ein_abgebrochener_lauf_beendet_den_auftrag_auch_bei_der_b_api(im_zug, monkeypatch,
                                                                       abbrueche):
    state: dict = {"entities": {}}
    _starte(state)
    katalog = {"ablaeufe": [_roh(aktiv=False)]}
    monkeypatch.setattr(ausloeser, "_roh_liste",
                        lambda: (katalog).get("ablaeufe") or [])
    _pruefe(state)
    assert abbrueche == ["job-1"]


def test_ohne_schluessel_der_person_kein_abbruch_bei_der_b_api(im_zug, monkeypatch, abbrueche):
    from boerdi.services import llm_auth

    monkeypatch.setattr(llm_auth, "hat_zug_schluessel", lambda: False)
    state: dict = {"entities": {}}
    _starte(state)
    katalog = {"ablaeufe": [_roh(aktiv=False)]}
    monkeypatch.setattr(ausloeser, "_roh_liste",
                        lambda: (katalog).get("ablaeufe") or [])
    _pruefe(state)
    assert abbrueche == []


def test_ein_ersetzter_lauf_beendet_seinen_auftrag_bei_der_b_api(im_zug, abbrueche):
    state: dict = {"entities": {}}
    _starte(state)
    _neu_starten(state)             # derselbe Ablauf neu (B1: nach der Rückfrage) ersetzt ihn
    assert abbrueche == ["job-1"]
    assert [a.status for a in im_zug.ablage.auftraege] == ["abgebrochen", "laeuft"]


def _ersetzbar(im_zug, monkeypatch):
    """Jeder Start bekommt eine eigene Job-ID (job-1, job-2, …)."""
    async def starten(flow, eingaben):
        im_zug.gestartet.append((flow, eingaben))
        return f"job-{len(im_zug.gestartet)}"

    monkeypatch.setattr(client, "starten", starten)


def test_ein_konflikt_beim_ersetzen_bricht_den_alten_auftrag_nicht_ab(im_zug, monkeypatch,
                                                                      abbrueche):
    """Review Job-Vertrag, Befund 1: der Abbruch geht erst nach dem Festschreiben raus — sonst
    endete bei einem Rollback ein Auftrag, auf den der Lauf noch wartet. Seit dem
    Querschnitts-Review F/T (Befund 1) beginnt ein Ablauf mit Auftrag in einem frischen Vorgang:
    scheitert schon das Schließen des alten, startet nichts Neues und nichts endet."""
    _ersetzbar(im_zug, monkeypatch)
    state: dict = {"entities": {}}
    _starte(state)

    async def konflikt(*_a, **_k):
        raise vorgaenge.VorgangKonflikt("v-1")

    monkeypatch.setattr(vorgaenge, "lauf_setzen", konflikt)
    antwort = _neu_starten(state)
    assert antwort.content == bot_text("de", "action.ablauf.konflikt")
    assert abbrueche == [] and len(im_zug.gestartet) == 1


def test_ein_konflikt_beim_festhalten_beendet_den_eben_gestarteten(im_zug, monkeypatch,
                                                                    abbrueche):
    """Review Job-Vertrag, Befund 3: der eben gestartete, nicht festgehaltene Auftrag endet."""
    from boerdi.services.ablauf import zug_basis

    _ersetzbar(im_zug, monkeypatch)
    state: dict = {"entities": {}}
    _starte(state)

    async def konflikt(*_a, **_k):
        raise vorgaenge.VorgangKonflikt("v-2")

    monkeypatch.setattr(zug_basis, "festhalten", konflikt)
    antwort = _neu_starten(state)
    assert antwort.content == bot_text("de", "action.ablauf.konflikt")
    assert "job-2" in abbrueche


def test_neues_vorhaben_beendet_den_wartenden_auftrag_bei_der_b_api(im_zug, abbrueche):
    """Review Job-Vertrag, Befund 2."""
    state: dict = {"entities": {}}
    _starte(state)
    # Zweites Review K2b, Befund 5: bei einem wartenden Auftrag erst die Rückfrage, dann das Ja.
    asyncio.run(vorgang_aktion.neu(_S(), _req(action=vorgang_aktion.AKTION_NEU), state))
    assert abbrueche == []
    ja = {"bestaetigt": True, "kuerzel": client.kuerzel("job-1")}
    asyncio.run(vorgang_aktion.neu(_S(), _req(action=vorgang_aktion.AKTION_NEU,
                                              action_params=ja), state))
    assert abbrueche == ["job-1"]
    assert im_zug.ablage.auftraege[0].status == "abgebrochen"


def test_arbeitsstand_loeschen_beendet_offene_auftraege_bei_der_b_api(im_zug, monkeypatch,
                                                                      abbrueche):
    """Review Job-Vertrag, Befund 2: die Kaskade nimmt die Zeilen mit, der Job lief weiter."""
    from boerdi.services.dokumente import ablage as dokumente

    async def kein_dokument(*_a, **_k):
        return 0

    monkeypatch.setattr(dokumente, "der_sitzung_loeschen", kein_dokument)
    state: dict = {"entities": {}}
    _starte(state)
    asyncio.run(vorgang_aktion.loeschen(
        _S(), _req(action=vorgang_aktion.AKTION_LOESCHEN, action_params={"bestaetigt": True}),
        state))
    assert abbrueche == ["job-1"]


def test_ein_abgewiesener_schluessel_bricht_nicht_bei_der_b_api_ab(im_zug, monkeypatch,
                                                                   abbrueche):
    """Review Job-Vertrag, Befund 5: kein DELETE mit dem Schlüssel, den die b-api eben abwies."""
    state: dict = {"entities": {}}
    _starte(state)

    async def abgewiesen(job_id):
        raise client.AuftragFehler("abgewiesen")

    monkeypatch.setattr(client, "stand", abgewiesen)
    antwort = _pruefe(state)
    assert antwort.content == bot_text("de", "action.ablauf.auftragAbgewiesen")
    assert abbrueche == [] and im_zug.ablage.auftraege[0].status == "abgebrochen"


def test_der_start_eines_anderen_ablaufs_beendet_den_wartenden_auftrag(im_zug, monkeypatch,
                                                                       abbrueche):
    """Review Job-Vertrag (Nachprüfung): ``_ziel_vorbereiten`` schließt den Vorgang mit dem
    wartenden Lauf — sein Auftrag endet nach dem Festschreiben auch bei der b-api."""
    state: dict = {"entities": {}}
    _starte(state)
    gruss = {"id": "gruss", "titel": {"de": "Gruß"}, "aktiv": True,
             "ausloeser": [{"art": "knopf"}],
             "schritte": [{"id": "ende", "typ": "ende", "text": {"de": "Hallo."}}]}
    katalog = {"ablaeufe": [_roh(), gruss]}
    monkeypatch.setattr(ausloeser, "_roh_liste",
                        lambda: (katalog).get("ablaeufe") or [])
    _neu_starten(state, "gruss")         # Review B1: erst die Rückfrage
    assert abbrueche == ["job-1"]
    assert im_zug.ablage.auftraege[0].status == "abgebrochen"


def test_ein_konflikt_beim_abbrechen_sendet_kein_delete(im_zug, monkeypatch, abbrueche):
    """Review Job-Vertrag, Befund 1 für ``zug_basis.abbrechen``: Rollback → kein Abbruch."""
    state: dict = {"entities": {}}
    _starte(state)
    katalog = {"ablaeufe": [_roh(aktiv=False)]}
    monkeypatch.setattr(ausloeser, "_roh_liste",
                        lambda: (katalog).get("ablaeufe") or [])

    async def konflikt(*_a, **_k):
        raise vorgaenge.VorgangKonflikt("v-1")

    monkeypatch.setattr(vorgaenge, "lauf_setzen", konflikt)
    _pruefe(state)
    assert abbrueche == []


def test_ein_wartender_lauf_merkt_sein_gespraech(im_zug):
    """Paket K2a: „fortsetzen“ führt in das Gespräch, in dem der Lauf zuletzt zu warten begann; ein
    beendeter Lauf ändert es nicht. Seit E-F (Review Paket F, MAJOR 1; ersetzt Review K2a, Befund 1)
    bewegt ein anderes Gespräch einen wartenden Lauf nicht — erst wenn er nicht mehr wartet, kann
    ein neues Warten in einem anderen Gespräch beginnen."""
    state: dict = {"entities": {}}
    _starte(state)
    [v] = im_zug.speicher.v.values()
    assert v.session_id == "sitzung-0123456789"
    lauf = {**v.akte["lauf"]}
    fertig = treiber.Ausgabe(lauf={**lauf, "status": "fertig"})
    with pytest.raises(vorgaenge.VorgangKonflikt):
        asyncio.run(zug_basis.festhalten(_S(), v, fertig, session_id="gespraech-b"))
    assert im_zug.speicher.v[v.id].akte["lauf"]["status"] == treiber.WARTET_AUFTRAG
    asyncio.run(zug_basis.festhalten(_S(), v, fertig, session_id="sitzung-0123456789"))
    assert im_zug.speicher.v[v.id].session_id == "sitzung-0123456789"
    wartet = treiber.Ausgabe(lauf={**lauf, "status": treiber.WARTET})
    asyncio.run(zug_basis.festhalten(_S(), im_zug.speicher.v[v.id], wartet,
                                     session_id="gespraech-b"))
    assert im_zug.speicher.v[v.id].session_id == "gespraech-b"


def test_ein_gerade_geloeschter_vorgang_ist_ein_konflikt_kein_absturz(im_zug, monkeypatch):
    """Review AS-Ud, Befund 2c: „Meine Vorgänge“ löscht einen Vorgang, während ein Zug darauf einen
    Auftrag anlegt — der Fremdschlüssel schlägt fehl (``IntegrityError``). Wie ein Konflikt:
    zurückrollen, der gestartete Auftrag endet bei der b-api, die Person liest den Konflikt-Satz."""
    from sqlalchemy.exc import IntegrityError

    state: dict = {"entities": {}}
    beendet: list = []

    async def fk_fehler(*_a, **_k):
        raise IntegrityError("INSERT INTO vorgang_auftraege", {}, Exception("fk"))

    monkeypatch.setattr(ablage, "anlegen", fk_fehler)
    monkeypatch.setattr(zug_basis, "bei_der_b_api_abbrechen", lambda *ids: beendet.extend(ids))
    antwort = _starte(state)
    assert antwort.content == bot_text("de", "action.ablauf.konflikt")
    assert beendet == ["job-1"]


def test_q5_arbeitsstand_loeschen_sperrt_vor_dem_lesen_der_auftraege(im_zug, monkeypatch,
                                                                     abbrueche):
    """Querschnitts-Review AS-U/BU, Q-5: wie ``/loeschen`` — ein Zug, der gerade einen Auftrag
    einträgt (noch nicht festgeschrieben), wäre beim Lesen unsichtbar und ginge per Kaskade ohne
    b-api-Abbruch mit. Erst sperren (FOR UPDATE: der Eintrag wartet), dann lesen."""
    from boerdi.services.dokumente import ablage as dokumente

    folge: list = []

    async def kein_dokument(*_a, **_k):
        return 0

    async def sperren(s, aufrufer):
        folge.append(("sperren", tuple(aufrufer)))

    lesen = ablage.offene_job_ids

    async def offene(s, aufrufer):
        folge.append(("lesen", tuple(aufrufer)))
        return await lesen(s, aufrufer)

    monkeypatch.setattr(dokumente, "der_sitzung_loeschen", kein_dokument)
    monkeypatch.setattr(vorgaenge, "alle_sperren", sperren)
    monkeypatch.setattr(ablage, "offene_job_ids", offene)
    state: dict = {"entities": {}}
    _starte(state)
    asyncio.run(vorgang_aktion.loeschen(
        _S(), _req(action=vorgang_aktion.AKTION_LOESCHEN, action_params={"bestaetigt": True}),
        state))
    assert [f[0] for f in folge] == ["sperren", "lesen"] and folge[0][1] == folge[1][1]
    assert abbrueche == ["job-1"]


def test_z4_ein_deadlock_beim_arbeitsstand_loeschen_ist_ein_konflikt(im_zug, monkeypatch,
                                                                     abbrueche):
    """Zweites Review, Z-4: bricht PostgreSQL eine Seite mit 40P01 ab, antwortet „Arbeitsstand
    löschen“ wie bei einem Konflikt — zurückgerollt, nichts beendet, kein Fehler im Zug."""
    from sqlalchemy.exc import DBAPIError

    from boerdi.services.dokumente import ablage as dokumente

    class _Deadlock(Exception):
        sqlstate = "40P01"

    async def kein_dokument(*_a, **_k):
        return 0

    async def deadlock(*_a, **_k):
        raise DBAPIError("DELETE FROM vorgaenge", {}, _Deadlock("deadlock detected"))

    zurueck: list = []

    class _Rueck(_S):
        async def rollback(self):
            zurueck.append(True)

    monkeypatch.setattr(dokumente, "der_sitzung_loeschen", kein_dokument)
    monkeypatch.setattr(vorgaenge, "alle_loeschen", deadlock)
    state: dict = {"entities": {}}
    _starte(state)
    antwort = asyncio.run(vorgang_aktion.loeschen(
        _Rueck(), _req(action=vorgang_aktion.AKTION_LOESCHEN, action_params={"bestaetigt": True}),
        state))
    assert antwort.content == bot_text("de", "action.ablauf.konflikt")
    assert zurueck == [True] and abbrueche == []


# ── Review AS-8a: Trocken-Aufträge der Probe (Befunde 2, 5, 6) ─────────────────────────────────

_ECHTER_STAND = client.stand


@pytest.fixture
def probe_an():
    from boerdi.services import probe

    marke = probe._merker.set(None)
    probe.binde(True)
    yield
    probe._merker.reset(marke)


def test_review_as8a_2_ein_trockener_auftrag_ist_ohne_schluessel_fertig(im_zug, monkeypatch,
                                                                        probe_an):
    monkeypatch.setattr(auftrag_zug, "darf_jobs", lambda: False)
    monkeypatch.setattr(client, "stand", _ECHTER_STAND)
    state: dict = {"entities": {}}
    _starte(state)
    assert im_zug.gestartet == []                       # kein echter Start
    assert client.ist_trocken(im_zug.ablage.auftraege[0].job_id)
    antwort = _pruefe(state)
    assert antwort.content != bot_text("de", "action.ablauf.auftragNichtAbrufbar")
    [v] = im_zug.speicher.v.values()
    assert v.akte["lauf"]["status"] == "fertig"


def test_review_as8a_5_ein_nicht_freigeschalteter_flow_scheitert_auch_trocken(im_zug, monkeypatch,
                                                                            probe_an):
    monkeypatch.setattr(client, "erlaubt", lambda flow: False)
    starte = auftrag_zug.starter()
    assert starte is not None and asyncio.run(starte("wlo/anderer", {})) is None


def test_review_as8a_6_ein_trockener_auftrag_endet_ohne_hinweis_auf_die_b_api(im_zug, monkeypatch,
                                                                            probe_an):
    monkeypatch.setattr(auftrag_zug, "darf_jobs", lambda: False)
    state: dict = {"entities": {}}
    _starte(state)
    kuerzel = client.kuerzel(im_zug.ablage.auftraege[0].job_id)
    anfrage = _req(action=auftrag_zug.AKTION_ABBRECHEN,
                   action_params={"ablauf": "lesen", "bestaetigt": True, "kuerzel": kuerzel})
    antwort = asyncio.run(auftrag_zug.abbrechen(_S(), anfrage, state))
    assert antwort.content == bot_text("de", "action.ablauf.auftragAbgebrochen")


# ── Review R1, Befund 6: Teilaufträge über den Zug (Stand prüfen, Abbruch, Konflikt) ───────────

@pytest.fixture
def in_teilen(im_zug, monkeypatch):
    schritt = {**_SCHRITTE[0], "argumente": {"text": ["a", "b", "c"]},
               "aufteilen": {"argument": "text", "hoechstens": 1}}
    katalog = {"ablaeufe": [_roh(schritte=[schritt, *_SCHRITTE[1:]])]}
    monkeypatch.setattr(ausloeser, "_roh_liste", lambda: katalog["ablaeufe"])

    async def starten(flow, eingaben):
        im_zug.gestartet.append((flow, eingaben))
        return f"job-{len(im_zug.gestartet)}"

    monkeypatch.setattr(client, "starten", starten)
    return im_zug


def test_r1_teile_im_zug_bis_zum_ende(in_teilen):
    state: dict = {"entities": {}}
    _starte(state)
    for out in ({"n": 1}, {"n": 2}):
        in_teilen.staende.append(client.Stand("fertig", out, []))
        antwort = _pruefe(state)
        assert "läuft" in antwort.content
    assert [e["text"] for _f, e in in_teilen.gestartet] == [["a"], ["b"], ["c"]]
    assert [(a.job_id, a.status) for a in in_teilen.ablage.auftraege] == [
        ("job-1", "fertig"), ("job-2", "fertig"), ("job-3", "laeuft")]
    in_teilen.staende.append(client.Stand("fertig", {"n": 3}, []))
    assert _pruefe(state).content == "Gelesen."
    [v] = in_teilen.speicher.v.values()
    assert v.akte["teile"]["volltext"]["wert"]["outputs"] == {"n": 3}
    assert v.akte["teile"]["volltext"]["wert"]["teile"] == 3
    assert "auftrag_teile" not in v.akte["lauf"]


def test_r1_abbruch_in_teil_2_startet_keinen_weiteren(in_teilen, abbrueche):
    state: dict = {"entities": {}}
    _starte(state)
    in_teilen.staende.append(client.Stand("fertig", {"n": 1}, []))
    _pruefe(state)
    anfrage = _req(action=auftrag_zug.AKTION_ABBRECHEN, action_params={
        "ablauf": "lesen", "bestaetigt": True, "kuerzel": client.kuerzel("job-2")})
    asyncio.run(auftrag_zug.abbrechen(_S(), anfrage, state))
    assert abbrueche == ["job-2"] and len(in_teilen.gestartet) == 2
    assert in_teilen.ablage.auftraege[-1].status == "abgebrochen"


def test_r1_konflikt_beim_festhalten_beendet_den_naechsten_teil(in_teilen, monkeypatch,
                                                                abbrueche):
    state: dict = {"entities": {}}
    _starte(state)

    async def konflikt(*_a, **_k):
        raise vorgaenge.VorgangKonflikt("v-1")

    monkeypatch.setattr(zug_basis, "festhalten", konflikt)
    in_teilen.staende.append(client.Stand("fertig", {"n": 1}, []))
    assert _pruefe(state).content == bot_text("de", "action.ablauf.konflikt")
    # das Abschließen von Teil 1 rollt die echte Datenbank mit zurück (die Attrappe kann das nicht)
    assert "job-2" in abbrueche
