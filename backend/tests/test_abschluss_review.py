"""Abschluss-Review zu S1 und Paket H (Plan 2026-11-20, „Abschluss-Review behoben“).

S1: 0 CRITICAL, 1 MAJOR, 3 MINOR, 2 NIT — H: 0 / 0 / 1 MINOR / 3 NIT. Je Befund das Verhalten, das
jetzt gilt:

- B-1 Text der Gastseite (``from_host``) ist nie eine Zustimmung zu einer offenen Schreib-Vorschau.
- B-2 „Schon verarbeitet“ nur, wenn der Aufruf wirklich hinausging — nicht nach „ausgelastet“.
- B-3 Die Zustimmungsprüfung normalisiert Unicode (NFKC); Absage-Emoji sind ein Veto.
- B-4 Ohne das Merkmal ``environment.eingabe`` erkennt der Server den Text einer Schnellantwort
  der letzten Antworten selbst.
- B-5 Ein Zug mit Tour-Signal oder Seiten-Ereignis ist nie eine Zustimmung — ohne Modell.
- B-6 „Schon verarbeitet“ über einer noch offenen Ablauf-Freigabe: keine widersprüchlichen Knöpfe.
- A-1 Nach dem Löschen nennt auch der Teil ``strukturdokument`` die gelöschte Datei nicht mehr.
- A-2 „In WLO behalten“ gilt der Vorlage, zu der der Knopf gezeigt wurde.
- A-3 Der Satz „bitte den Knopf“ lädt am Löschschritt nicht zum Ändern ein und behauptet nach
  einem angelaufenen Plan nicht „nichts gelöscht“.
- A-4 ``chip_kennung`` bekommt überall den Zustand des Zugs.
"""
# ruff: noqa: F811 — die Fixtures (``lage``, ``im_zug``, ``vorlauf``, ``s_zug``) sind importiert

from __future__ import annotations

import asyncio
import time
import unicodedata

import pytest

from boerdi.api.schemas import ChatRequest, ChatResponse, Environment
from boerdi.domain import abnahme_chip
from boerdi.domain.write_confirm import remember_pending
from boerdi.domain.zustimmung import hat_veto, is_affirmation
from boerdi.graph import state as state_mod
from boerdi.i18n.bot_text import bot_text
from boerdi.services import arbeitsstand, zustimmung_pruefen
from boerdi.services import schnellantwort_merker as qr_merker
from boerdi.services import write_approval as wa_mod
from boerdi.services.ablauf import freigabe_zug, treiber
from boerdi.services.mcp.client import McpAntwort
from tests._chip import chip_teile
from tests.test_ablauf_zug import _S
from tests.test_chat_endpoint import client  # noqa: F401  (Fixture)
from tests.test_h_gliederung_loeschen import (  # noqa: F401  (Fixtures ``lage``, ``im_zug``)
    SITZUNG,
    W,
    _ablage,
    _ablauf,
    _bis_zur_box,
    _gl,
    _status,
    _vorschau,
    _Welt,
    im_zug,
    lage,
)
from tests.test_h_review import _chip_anfrage, vorlauf  # noqa: F401  (Fixture ``vorlauf``)
from tests.test_h_review import _req as _h_req
from tests.test_mcp_client import mcp_state  # noqa: F401  (Fixture)
from tests.test_paket_s_zug import _starte as _s_starte
from tests.test_paket_s_zug import im_zug as s_zug  # noqa: F401  (Fixture, anderer Ablauf)
from tests.test_preflight_node import (  # noqa: F401
    _allow_rate,
    _ctx,
    _liegengelassene_abnahme,
    _zug,
)
from tests.test_s1_freigabe_an_vorschau import _chip_zug

_LABEL = bot_text("de", "action.write.confirmChip")


# ── B-3 [MINOR] Unicode-Normalisierung in der Zustimmungsprüfung ─────────────────────────────

@pytest.mark.parametrize("text", [
    "ja ⓝⓔⓘⓝ",                    # eingekreiste Buchstaben → „ja nein“
    "ja ｎｅｉｎ",                    # volle Breite → „ja nein“
    "ok ₙₒ",                        # tiefgestellt → „ok no“
    "ja №",                         # Numero-Zeichen → „ja No“
    "ok 👎", "ja ❌", "ja 🚫", "ok ⛔", "ja 🛑", "ok 🙅",
    "ja 👎🏽", "ok 🙅‍♀️", "ok ✖️", "ja ❎",   # Varianten: Hautton, Geschlecht, Darstellung
], ids=["eingekreist", "volle-breite", "tiefgestellt", "numero", "daumen-runter", "kreuz",
        "verbot", "kein-zutritt", "stopp", "geste-nein", "daumen-hautton", "geste-frau",
        "kreuz-vs16", "kreuz-im-quadrat"])
def test_b3_eine_absage_in_anderer_schreibung_ist_ein_veto(text):
    """Bis hier blieben diese Sätze als „ja“ / „ok“ übrig und führten die offene Änderung aus:
    die Wortliste warf alles außerhalb ``a``–``z`` als Trenner weg."""
    assert is_affirmation(text) is False
    assert hat_veto(text) is True


@pytest.mark.parametrize("text", [
    "ok ⒩⒪",                        # geklammert → „(n)(o)“: einzelne Buchstaben, kein Wort
    "ja 🇳🇴",                        # Regionalzeichen N, O
    "ok 🅽🅾",                        # Buchstaben im Quadrat (keine Zerlegung in NFKC)
    "já",                     # „já“ zerlegt: a + Akzent ist ein fremder Buchstabe
    "ok 🆖",                         # „NG“ im Quadrat
    "ok ℹ️", "ok ⓘ",                # die Normalform macht daraus „ok i“ — roh bleibt es fremd
    "ｊａ", "ＯＫ",                    # volle Breite: wie bisher nicht glatt (das Modell urteilt)
], ids=["geklammert", "regionalzeichen", "quadrat", "akzent-zerlegt", "ng", "info-zeichen",
        "i-im-kreis", "volle-breite-ja", "volle-breite-ok"])
def test_b3_buchstaben_in_zeichenform_sind_keine_glatte_zustimmung(text):
    """Kein Veto (was gemeint ist, weiß die Liste nicht) — aber auch kein glattes Ja: darüber
    urteilt wie über jeden freien Text das Modell. Die Normalisierung macht nichts neu zu einer
    glatten Zustimmung."""
    assert is_affirmation(text) is False
    assert hat_veto(text) is False


@pytest.mark.parametrize("text", [
    "Ja, so ausführen",       # zerlegter Umlaut (macOS-Tastatur, Kopie aus einem PDF)
    "Bestätigt.", "ja, hinzufügen",
    "Ja, so ausführen", "Yes, go ahead", "ok 👍", "ja!!! ✅", "Ja ✔️", "passt 🙂", "Okay!",
    "Freigabe erteilt", "„Ja“", "ja…",
    # „ja“ mit einem Zeichen der Breite null stand bis zum Bestätigungs-Review (Befund 3) hier:
    # unsichtbare Zeichen sind seither „nicht glatt“ (``tests/test_bestaetigungs_review.py``)
])
def test_b3_zustimmungen_bleiben_es_auch_in_anderer_schreibung(text):
    assert is_affirmation(text) is True
    assert hat_veto(text) is False


def test_b3_der_chip_zug_nimmt_die_beschriftung_auch_zerlegt():
    """Die Beschriftung mit zerlegtem Umlaut ist dieselbe Beschriftung — sonst fiele die offene
    Abnahme, obwohl die Person den richtigen Knopf gedrückt hat."""
    zerlegt = unicodedata.normalize("NFD", _LABEL)
    assert zerlegt != _LABEL, "sonst prüfte der Test nichts"
    req = ChatRequest(session_id="bb-1", message=zerlegt, action=abnahme_chip.AKTION,
                      action_params={"id": "abc"})
    assert wa_mod.chip_kennung(req) == "abc"


# ── Gemeinsame Hilfen: ein ganzer Zug (``setup`` + Vorlauf) mit offener Abnahme ──────────────

def _text_zug(nachricht: str, zustand: dict, *, environment: Environment | None = None,
              **mehr) -> state_mod.TurnContext:
    ctx = state_mod.TurnContext(req=ChatRequest(
        session_id="bb-1", message=nachricht, environment=environment or Environment(), **mehr))
    ctx.session_state, ctx.client_ip = zustand, "1.2.3.4"
    return ctx


def _kein_modell(monkeypatch) -> None:
    async def modell(*_a, **_k):
        raise AssertionError("über diesen Zug urteilt kein Modell")

    monkeypatch.setattr(zustimmung_pruefen, "_llm_urteil", modell)


def _offen() -> dict:
    return {"entities": {"_pending_write": remember_pending(
        "wlo_create_content", {"title": "A"}, "Ax9-_QmZ2kLpWvRt7NbYcE4s", now=time.time())}}


@pytest.fixture
def _kanten(monkeypatch):
    """Nur die Außenkanten des Einlösens — für Aufrufe ohne ``setup`` davor."""
    gerufen: list = []

    async def mcp(tool, args, **_k):
        gerufen.append(tool)
        return McpAntwort("Der Datensatz wurde angelegt.", "")

    async def nichts(*_a, **_k):
        return None

    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", mcp)
    monkeypatch.setattr(wa_mod, "update_session", nichts)
    monkeypatch.setattr(wa_mod, "save_message", nichts)
    monkeypatch.setattr(wa_mod, "schreiben_erlaubt", lambda: True)
    return gerufen


# ── B-1 [MAJOR] Text der Gastseite ist nie eine Zustimmung ───────────────────────────────────

@pytest.mark.parametrize("text", ["Ja, so ausführen", "ok", "Passt", "Yes, go ahead"])
def test_b1_text_der_gastseite_loest_die_offene_abnahme_nicht_ein(monkeypatch, text):
    """DER FALL. ``startTask('ok')`` oder ein Hinweis der Gastseite mit sofortigem Auslöser kommt
    als gewöhnlicher Text mit ``from_host`` an. Bis hier zählte er wie getippt — die Seite
    bestätigte die Schreib-Vorschau anstelle der Person."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    assert is_affirmation(text), "sonst prüfte der Test nichts"

    out = _zug(_text_zug(text, zustand, from_host=True))

    assert schreiben.calls == []
    assert "_pending_write" not in zustand["entities"], "verworfen wie nach jedem Knopf"
    assert out.early_response is None
    assert out.session_state[zustimmung_pruefen.MERKER] is False


def test_b1_freier_text_der_gastseite_fragt_kein_modell(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)

    _zug(_text_zug("ja, rein damit", zustand, from_host=True))

    assert schreiben.calls == [] and "_pending_write" not in zustand["entities"]


@pytest.mark.asyncio
async def test_b1_einloesen_prueft_die_herkunft_selbst(_kanten):
    """Ohne ``setup`` davor (kein Urteil im Zustand): die Erlaubnisliste läse „ok“ als Ja."""
    zustand = _offen()
    req = ChatRequest(session_id="bb-1", message="ok", from_host=True)

    assert await wa_mod.redeem_write_approval(_S(), req, zustand) is None
    assert _kanten == []


def test_b1_derselbe_text_getippt_loest_weiter_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)

    _zug(_text_zug("Passt", zustand))

    assert len(schreiben.calls) == 1


# ── B-5 [NIT] Tour-Signal und Seiten-Ereignis sind nie eine Zustimmung ───────────────────────

@pytest.mark.parametrize(("nachricht", "umgebung"), [
    ("Web-Tour starten", {"tour_action": "start"}),          # der Tour-Chip
    ("ja", {"tour_action": "start"}),
    ("[context-open]", {"page_event": "context_open"}),      # Ping während einer Tour
    ("ok", {"page_event": "irgendein_ereignis"}),
], ids=["tour-chip", "ja-mit-tour-signal", "kontext-ping", "ja-mit-seiten-ereignis"])
@pytest.mark.asyncio
async def test_b5_ein_zug_mit_tour_oder_seiten_signal_stimmt_nie_zu(
        _kanten, monkeypatch, nachricht, umgebung):
    """Der Tour-Chip trägt kein Merkmal ``eingabe`` — bis hier fragte ``setup`` das Modell, ob
    „Web-Tour starten“ der offenen Vorschau zustimmt."""
    _kein_modell(monkeypatch)
    zustand = _offen()
    req = ChatRequest(session_id="bb-1", message=nachricht, environment=Environment(**umgebung))

    verworfen = await wa_mod.discard_stale_approval(_S(), req, zustand)

    assert verworfen is True and "_pending_write" not in zustand["entities"]
    assert zustand[zustimmung_pruefen.MERKER] is False


@pytest.mark.asyncio
async def test_b5_einloesen_prueft_das_signal_selbst(_kanten):
    zustand = _offen()
    req = ChatRequest(session_id="bb-1", message="ja",
                      environment=Environment(tour_action="start"))

    assert await wa_mod.redeem_write_approval(_S(), req, zustand) is None
    assert _kanten == []


# ── B-4 [MINOR] Der Server erkennt den Text einer Schnellantwort selbst ──────────────────────

_AKTIONS_CHIP = '__action__|Ja, so ausführen|abnahme_bestaetigen|{"id": "abc"}'
#: Öffentliche Kennungen brauchen mindestens 16 Zeichen (wie in ``tests/test_chat_endpoint.py``).
_ENDPUNKT_SID = "bb-0123456789abcdef"


def test_b4_gemerkt_werden_nur_text_chips_als_abdruck():
    entities: dict = {}

    assert qr_merker.merken(entities, ["Ja, bitte", "  Mehr Videos ", _AKTIONS_CHIP,
                                       "__guide__|Zur Suche|https://example.org"]) is True

    [antwort] = entities[qr_merker.SCHLUESSEL]
    assert len(antwort) == 2, "Aktions- und Lotsen-Chips senden keinen Text"
    assert "Ja, bitte" not in str(entities) and "Videos" not in str(entities), "nur Abdrücke"
    assert qr_merker.war_schnellantwort(entities, "Ja, bitte") is True
    assert qr_merker.war_schnellantwort(entities, " Mehr Videos") is True       # ohne Rand
    assert qr_merker.war_schnellantwort(entities, "Ja, so ausführen") is False  # Aktions-Chip
    assert qr_merker.war_schnellantwort(entities, "ja, bitte") is False         # genau
    assert qr_merker.war_schnellantwort(entities, "") is False
    assert qr_merker.SCHLUESSEL.startswith("_"), "Unterstrich-Schlüssel gehen nie in einen Prompt"


def test_b4_der_abdruck_vergleicht_in_normalform():
    entities: dict = {}
    qr_merker.merken(entities, ["Ja, ausführen"])
    assert qr_merker.war_schnellantwort(entities, unicodedata.normalize("NFD", "Ja, ausführen"))


def test_b4_nur_die_letzten_drei_antworten_und_hoechstens_vierzig():
    entities: dict = {}
    for nr in range(5):
        qr_merker.merken(entities, [f"Chip {nr}"])
    assert len(entities[qr_merker.SCHLUESSEL]) == 3
    assert qr_merker.war_schnellantwort(entities, "Chip 1") is False
    assert qr_merker.war_schnellantwort(entities, "Chip 2") is True

    qr_merker.merken(entities, [f"viel {i}" for i in range(100)])
    alle = [a for antwort in entities[qr_merker.SCHLUESSEL] for a in antwort]
    assert len(alle) <= 40
    assert qr_merker.war_schnellantwort(entities, "viel 0") is True


def test_b4_eine_antwort_ohne_text_chips_laesst_aeltere_altern():
    entities: dict = {}
    qr_merker.merken(entities, ["Ja, bitte"])
    for _ in range(3):
        qr_merker.merken(entities, [_AKTIONS_CHIP])
    assert qr_merker.war_schnellantwort(entities, "Ja, bitte") is False
    assert qr_merker.merken(entities, []) is False, "nichts mehr zu altern: kein Schreiben"
    assert qr_merker.merken({}, []) is False


@pytest.mark.parametrize("text", ["Ja, bitte", "Okay"])
def test_b4_text_einer_schnellantwort_ohne_merkmal_loest_nicht_ein(monkeypatch, text):
    """DER FALL. Ein Widget-Bündel von vor dem S1-Review (auch ein im Browser
    zwischengespeichertes) oder ein fremder Client sendet den Text-Chip ohne
    ``environment.eingabe``."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    qr_merker.merken(zustand["entities"], ["Ja, bitte", "Okay", "Nein, danke"])

    out = _zug(_text_zug(text, zustand))

    assert schreiben.calls == []
    assert out.session_state[zustimmung_pruefen.MERKER] is False
    # Bestätigungs-Review (Befund 2): der Text stimmt glatt zu und kann auch getippt sein — der
    # Zug läuft nicht mehr still weiter (``early_response is None``), er endet mit „bitte den
    # Knopf“. Diese Abnahme trägt keine gemerkte Vorschau: ohne sie gibt es keinen Knopf, sie
    # fällt (mit Vorschau bleibt sie — ``tests/test_bestaetigungs_review.py``).
    assert "_pending_write" not in zustand["entities"]
    assert out.early_response.debug.entities["reason"] == "nur_knopf"
    assert out.early_response.quick_replies == []


def test_b4_die_beschriftung_des_bestaetigungs_chips_getippt_loest_weiter_ein(monkeypatch):
    """Der Bestätigungs-Chip ist ein Aktions-Chip und steht nicht in der Liste — wer seine
    Beschriftung abtippt, stimmt wie bisher zu."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    qr_merker.merken(zustand["entities"], [abnahme_chip.knopf(_LABEL, offen), "Mehr dazu"])

    _zug(_text_zug(_LABEL, zustand))

    assert len(schreiben.calls) == 1


def test_b4_anderer_getippter_text_loest_weiter_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    qr_merker.merken(zustand["entities"], ["Ja, bitte"])

    _zug(_text_zug("ja, mach das", zustand))

    assert len(schreiben.calls) == 1


@pytest.mark.asyncio
async def test_b4_einloesen_prueft_die_liste_selbst(_kanten):
    zustand = _offen()
    qr_merker.merken(zustand["entities"], ["Ja, bitte"])

    assert await wa_mod.redeem_write_approval(
        _S(), ChatRequest(session_id="bb-1", message="Ja, bitte"), zustand) is None
    assert _kanten == []


@pytest.mark.parametrize("wert", ["chip", "Chip", " chip ", "CHIP"])
def test_b4_das_merkmal_wird_ohne_rand_und_gross_klein_gelesen(wert):
    req = ChatRequest(session_id="bb-1", message="ok", environment=Environment(eingabe=wert))
    assert wa_mod.text_per_chip(req) is True
    assert wa_mod.nicht_getippt(req, {}) is True


@pytest.mark.parametrize("wert", [None, "", "klick", "getippt"])
def test_b4_ein_anderes_merkmal_zaehlt_wie_getippt(wert):
    req = ChatRequest(session_id="bb-1", message="ok", environment=Environment(eingabe=wert))
    assert wa_mod.nicht_getippt(req, {}) is False


class _Db:
    """Die zwei Datenbank-Kanten des Merkens am Ende eines Zugs."""

    def __init__(self, monkeypatch, entities: dict | None):
        self.entities, self.geschrieben = entities, []
        monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", self._lesen)
        monkeypatch.setattr(qr_merker, "update_session", self._schreiben)

    async def _lesen(self, _session, _sid, **_k):
        return None if self.entities is None else dict(self.entities)

    async def _schreiben(self, _session, _sid, *, entities):
        self.geschrieben.append(entities)
        self.entities = entities


def _antwort(text: str, chips: list[str]) -> ChatResponse:
    return ChatResponse(session_id="bb-1", content=text, quick_replies=chips)


@pytest.mark.parametrize("feld", ["response", "early_response"])
def test_b4_jede_antwort_merkt_ihre_schnellantworten(monkeypatch, feld):
    """Eine Stelle für jeden Weg: der gewöhnliche Zug und jeder frühe Ausgang (Direkt-Aktion,
    Tour, Begrüßung) gehen am Ende durch ``api/chat``."""
    db = _Db(monkeypatch, {"thema": "Optik"})
    zustand = {feld: _antwort("Soll ich suchen?", ["Ja, bitte", _AKTIONS_CHIP]),
               "session_state": {"entities": {"thema": "Optik"}}}

    asyncio.run(qr_merker.festhalten(_S(), "bb-1", zustand))

    [geschrieben] = db.geschrieben
    assert geschrieben["thema"] == "Optik"
    assert qr_merker.war_schnellantwort(geschrieben, "Ja, bitte") is True


def test_b4_die_pillen_einer_begruessung_im_hintergrund_zaehlen(monkeypatch):
    """Der Kontext-Gruß ist ein Hintergrund-Zug; zeigt er etwas, sind seine Pillen klickbar. Und:
    geschrieben wird der Stand der Datenbank mit dem einen Schlüssel — eine Abnahme, die der
    Hintergrund-Zug nur im Speicher verwarf, bleibt dort stehen."""
    db = _Db(monkeypatch, {"_pending_write": {"tool": "wlo_create_content"}})
    zustand = {"early_response": _antwort("Hallo! Du bist auf der Sammlung Optik.", ["Okay"]),
               "session_state": {"entities": {}}}       # im Speicher verworfen

    asyncio.run(qr_merker.festhalten(_S(), "bb-1", zustand))

    [geschrieben] = db.geschrieben
    abnahme = geschrieben["_pending_write"]
    assert abnahme["tool"] == "wlo_create_content", "die Abnahme bleibt stehen"
    # Folgerunde zum Bestätigungs-Review (Befund 1): die offene Abnahme trägt jetzt selbst, was
    # seit ihrer Vorschau als Text-Chip gezeigt wurde — sonst nichts Neues an ihr
    assert set(abnahme) == {"tool", qr_merker.AN_ABNAHME}
    assert len(abnahme[qr_merker.AN_ABNAHME]) == 1
    assert qr_merker.war_schnellantwort(geschrieben, "Okay") is True


@pytest.mark.parametrize("zustand", [
    {"early_response": _antwort("", []), "session_state": {"entities": {}}},   # stummer Ping
    {"response": _antwort("Hier ist der Text.", []), "session_state": {"entities": {}}},
    {"session_state": {"entities": {}}},                                       # keine Antwort
], ids=["stummer-hintergrund-zug", "antwort-ohne-chips-und-nichts-gemerkt", "ohne-antwort"])
def test_b4_ohne_text_chips_und_ohne_gemerktes_kein_datenbankzugriff(monkeypatch, zustand):
    db = _Db(monkeypatch, {})

    async def nie(*_a, **_k):
        raise AssertionError("kein Lesen nötig")

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", nie)
    asyncio.run(qr_merker.festhalten(_S(), "bb-1", zustand))
    assert db.geschrieben == []


def test_b4_ein_stummer_hintergrund_zug_laesst_nichts_altern(monkeypatch):
    entities: dict = {}
    qr_merker.merken(entities, ["Ja, bitte"])
    db = _Db(monkeypatch, entities)
    stumm = {"early_response": _antwort("", []), "session_state": {"entities": dict(entities)}}

    for _ in range(4):
        asyncio.run(qr_merker.festhalten(_S(), "bb-1", stumm))

    assert db.geschrieben == []
    assert qr_merker.war_schnellantwort(db.entities, "Ja, bitte") is True


def test_b4_ein_fehler_beim_merken_haelt_die_antwort_nicht_auf(monkeypatch):
    async def kaputt(*_a, **_k):
        raise RuntimeError("Datenbank weg")

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", kaputt)
    zustand = {"response": _antwort("x", ["Ja, bitte"]), "session_state": {"entities": {}}}
    asyncio.run(qr_merker.festhalten(_S(), "bb-1", zustand))        # wirft nicht


def _zug_mit_chips() -> dict:
    """Das Ergebnis eines (gestellten) Zugs: eine Antwort mit einem Text-Chip."""
    return {"response": ChatResponse(session_id=_ENDPUNKT_SID, content="Soll ich suchen?",
                                     quick_replies=["Ja, bitte", _AKTIONS_CHIP]),
            "session_state": {"entities": {"thema": "Optik"}}}


def test_b4_der_endpunkt_ohne_strom_merkt_die_schnellantworten(monkeypatch, client):
    """Bestätigungs-Review (Befund 8): bis hier zählte ein Test Zeilen im Quelltext. Jetzt ein
    gestellter Zug durch ``POST /api/chat`` — geschrieben wird der Abdruck des Text-Chips."""
    from tests.test_chat_endpoint import _patch, _post

    db = _Db(monkeypatch, {"thema": "Optik"})
    _patch(monkeypatch, result=_zug_mit_chips())

    antwort = _post(client)

    assert antwort.status_code == 200 and antwort.json()["content"] == "Soll ich suchen?"
    [geschrieben] = db.geschrieben
    assert geschrieben["thema"] == "Optik"
    assert qr_merker.war_schnellantwort(geschrieben, "Ja, bitte") is True


@pytest.mark.asyncio
async def test_b4_der_strom_merkt_die_schnellantworten(monkeypatch):
    """Derselbe Zug durch den Strom (``POST /api/chat/stream``), mit der Sitzung, die der Zug
    selbst öffnet."""
    from boerdi.api import chat as chat_api
    from tests.test_chat_stream import _SESSION, _drain, _fabrik, _fake_locks, _patch, _Req
    from tests.test_chat_stream import _req as _strom_anfrage

    async def handschlag(*_a, **_k):
        return {"history": True, "after_id": 7}

    gelesen_mit: list = []
    db = _Db(monkeypatch, {"thema": "Optik"})
    lesen = db._lesen

    async def lesen_mit_sitzung(session, sid, **mehr):
        gelesen_mit.append(session)
        return await lesen(session, sid, **mehr)

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", lesen_mit_sitzung)
    monkeypatch.setattr(chat_api, "handschlag", handschlag)
    _patch(monkeypatch, result=_zug_mit_chips())
    _fake_locks(monkeypatch)

    rahmen = await _drain(chat_api._stream_turn(_strom_anfrage(), _Req(), _fabrik()))

    assert any(r.startswith("event: result") for r in rahmen)
    [geschrieben] = db.geschrieben
    assert qr_merker.war_schnellantwort(geschrieben, "Ja, bitte") is True
    assert gelesen_mit == [_SESSION], "mit der eigenen Sitzung des Zugs"


# ── B-2 [MINOR] „Schon verarbeitet“ nur, wenn der Aufruf hinausging ──────────────────────────

def test_b2_nach_ausgelastet_heisst_der_alte_chip_nicht_schon_verarbeitet(monkeypatch):
    """Ausgelastet → die Person sagt Nein → der alte Chip: kein Aufruf lief je, also „gilt nicht
    mehr“. Bis hier stand die Kennung schon als „zuletzt verbraucht“ da: „Das ist schon
    verarbeitet – das Ergebnis steht oben“."""
    _schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    label, aktion, params = chip_teile(chip)

    async def ausgelastet(*_a, **_k):
        return McpAntwort(text="MCP-Fehler: ausgelastet", art="busy")

    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", ausgelastet)

    def klick():
        return _zug(_ctx(aktion, message=label, session_state=zustand, **params)).early_response

    erste = klick()
    assert erste.debug.entities["reason"] == "busy"
    assert "_pending_write" in zustand["entities"], "die Abnahme liegt wieder bereit"
    assert wa_mod.ZULETZT not in zustand["entities"], "nichts wurde verbraucht"

    _zug(_text_zug("nein, lieber nicht", zustand))
    assert "_pending_write" not in zustand["entities"]

    antwort = klick()
    assert antwort.content == bot_text("de", "write.chipStale")
    assert antwort.debug.entities["reason"] == "chip_veraltet"


def test_b2_nach_einem_echten_aufruf_bleibt_schon_verarbeitet(monkeypatch):
    """Gegenprobe: ging der Aufruf hinaus, heißt die zweite Übertragung weiter „schon
    verarbeitet“."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    label, aktion, params = chip_teile(chip)

    for _ in range(2):
        antwort = _zug(_ctx(aktion, message=label, session_state=zustand,
                            **params)).early_response

    assert len(schreiben.calls) == 1
    assert antwort.content == bot_text("de", "write.chipDone")


# ── B-6 [NIT] „Schon verarbeitet“ über einer offenen Ablauf-Freigabe ─────────────────────────

def _aktionen(knoepfe: list[str]) -> list[str]:
    return [k.split("|")[2] for k in knoepfe]


def _verarbeiteter_chip(entities: dict, kennung: str = "A" * 16) -> str:
    """Ein Chip, dessen Abnahme eben verbraucht wurde (die erste Übertragung des Klicks)."""
    entities[wa_mod.ZULETZT] = {"id": kennung, "at": time.time()}
    return abnahme_chip.knopf(_LABEL, {"id": kennung})


def test_b6_schon_verarbeitet_ueber_einer_offenen_freigabe_ohne_erneut_zeigen(s_zug):
    """Der nächste Schritt des Laufs hat schon vorgelegt, da kommt der Klick der vorigen Freigabe
    noch einmal an. Bis hier standen unter der offenen Vorschau ihr Chip UND „Vorschau erneut
    zeigen“ — der Grund ``chip_verarbeitet`` fehlte in der Liste „liegt bereit“."""
    state: dict = {"entities": {}}
    _s_starte(state)
    offen = state["entities"]["_pending_write"]

    antwort = _chip_zug(state, _verarbeiteter_chip(state["entities"]))

    assert s_zug.gerufen == []
    assert antwort.debug.entities["reason"] == "chip_verarbeitet"
    assert antwort.content.startswith(bot_text("de", "write.chipDone"))
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, offen)]
    assert freigabe_zug.AKTION_ERNEUT not in _aktionen(antwort.quick_replies)


def test_b6_am_loeschschritt_stehen_dann_die_knoepfe_der_offenen_vorlage(im_zug, vorlauf):
    _vorschau(im_zug)
    offen = im_zug.state["entities"]["_pending_write"]
    label, aktion, params = chip_teile(_verarbeiteter_chip(im_zug.state["entities"]))

    antwort = vorlauf(_h_req(message=label, action=aktion, action_params=params)).early_response

    assert antwort.debug.entities["reason"] == "chip_verarbeitet"
    assert antwort.quick_replies[0] == abnahme_chip.knopf(_LABEL, offen)
    assert _aktionen(antwort.quick_replies) == [
        abnahme_chip.AKTION, freigabe_zug.AKTION_BEHALTEN, freigabe_zug.AKTION_ABBRECHEN]


# ── A-1 [MINOR] Nach dem Löschen folgt der Teil ``strukturdokument`` der Ablage ──────────────

_KNOTEN = "00000000-0000-4000-8000-000000000000"
_BLEIBT = "11111111-1111-4111-8111-111111111111"


def _ablage_mit_knoten() -> dict:
    ablage = _ablage(("struktur", "struktur", "inhalt"))
    ablage["inhalte"][0]["node_id"] = _KNOTEN
    ablage["inhalte"][1]["node_id"] = _BLEIBT
    return ablage


def test_a1_nach_dem_loeschen_nennt_das_strukturdokument_die_datei_nicht_mehr(lage):
    """Bis hier schrieb der Lauf nur ``ablage`` neu; der abhängige Teil ``strukturdokument``
    behielt ``{quelle: wlo, ref: <gelöschter Knoten>}`` — der nächste Lauf bot eine gelöschte
    Datei als lesbares Strukturdokument an."""
    from boerdi.services.dokumente import strukturdokument_teil as sd

    ablage = _ablage_mit_knoten()
    welt = _Welt(ablage)
    welt.teile[sd.TEIL] = sd.mit_ablage(None, ablage)
    assert {e["ref"] for e in sd.eintraege(welt.teile[sd.TEIL])} == {_KNOTEN, _BLEIBT}
    lauf = _bis_zur_box(welt).lauf
    ergebnis = {"complete": True, "items": [{"nodeId": _KNOTEN, "status": "deleted"},
                                            {"nodeId": _BLEIBT, "status": "kept",
                                             "code": "in_use"}]}

    aus = welt.nimm(asyncio.run(treiber.weiter_freigabe(_ablauf(), lauf, ergebnis,
                                                        welt.umgebung)))

    assert [e["ref"] for e in sd.eintraege(welt.teile[sd.TEIL])] == [_BLEIBT]
    [teil] = [t for t in aus.neue_teile if t[0] == sd.TEIL]
    assert teil[1] == sd.TYP and _KNOTEN not in str(teil)
    assert welt.teile["ablage"]["inhalte"][0]["stand"] == "geloescht"


def test_a1_ein_gelesenes_dokument_aus_dem_chat_bleibt_im_strukturdokument(lage):
    from boerdi.services.dokumente import strukturdokument_teil as sd

    ablage = _ablage(("struktur", "inhalt"))
    ablage["inhalte"][0]["node_id"] = _KNOTEN
    welt = _Welt(ablage)
    gelesen = sd.chatbot("abcdef0123456789", "gliederung.pdf")
    welt.teile[sd.TEIL] = sd.mit_ablage(sd.wert([gelesen]), ablage)
    lauf = _bis_zur_box(welt).lauf

    welt.nimm(asyncio.run(treiber.weiter_freigabe(
        _ablauf(), lauf, {"complete": True, "items": [{"nodeId": _KNOTEN, "status": "deleted"}]},
        welt.umgebung)))

    assert sd.eintraege(welt.teile[sd.TEIL]) == [gelesen]


def test_a1_ohne_geloeschten_knoten_wird_kein_strukturdokument_geschrieben(lage):
    from boerdi.services.dokumente import strukturdokument_teil as sd

    ablage = _ablage_mit_knoten()
    welt = _Welt(ablage)
    welt.teile[sd.TEIL] = sd.mit_ablage(None, ablage)
    lauf = _bis_zur_box(welt).lauf

    aus = asyncio.run(treiber.weiter_freigabe(_ablauf(), lauf, {"complete": True, "items": [
        {"nodeId": _KNOTEN, "status": "kept", "code": "in_use"}]}, welt.umgebung))

    assert sd.TEIL not in [t[0] for t in aus.neue_teile]


# ── A-2 [NIT] „In WLO behalten“ gilt der Vorlage, zu der der Knopf gezeigt wurde ─────────────

def _behalten_anfrage(knopf: str) -> ChatRequest:
    label, aktion, params = chip_teile(knopf)
    assert aktion == freigabe_zug.AKTION_BEHALTEN
    return _h_req(message=label, action=aktion, action_params=params)


def test_a2_der_knopf_traegt_die_kennung_seiner_vorlage(im_zug):
    antwort = _vorschau(im_zug)

    _label, _aktion, params = chip_teile(antwort.quick_replies[1])

    kennung = im_zug.vorgang.akte["lauf"]["freigabe_id"]
    assert kennung and params == {"ablauf": "baum", "id": kennung}
    # … auch unter einer gewöhnlichen Antwort (nach einem Nein)
    im_zug.state["entities"].pop("_pending_write")
    unten = freigabe_zug.behalten_knopf(SITZUNG, im_zug.state, "de")
    assert chip_teile(unten)[2] == {"ablauf": "baum", "id": kennung}


def test_a2_der_knopf_einer_frueheren_vorlage_beendet_den_lauf_nicht(im_zug, vorlauf):
    alt = _vorschau(im_zug).quick_replies[1]
    _vorschau(im_zug)                              # neu vorgelegt: neue Kennung

    antwort = vorlauf(_behalten_anfrage(alt)).early_response

    assert _status(im_zug) == treiber.WARTET_FREIGABE, "der Lauf wartet weiter"
    assert antwort.content == bot_text("de", "action.ablauf.wahlVeraltet")


def test_a2_ohne_kennung_gilt_der_knopf_nur_solange_keine_vorlage_offen_ist(im_zug, vorlauf):
    """Ein Knopf von vor diesem Stand trägt nur den Ablauf. Solange der Lauf ohne Vorlage wartet
    (``freigabe_id`` leer), gilt er; über einer Vorlage mit Kennung nicht."""
    _vorschau(im_zug)
    ohne = _h_req(message="In WLO behalten", action=freigabe_zug.AKTION_BEHALTEN,
                  action_params={"ablauf": "baum"})

    vorlauf(ohne)
    assert _status(im_zug) == treiber.WARTET_FREIGABE

    im_zug.vorgang.akte["lauf"]["freigabe_id"] = None
    im_zug.state["entities"][arbeitsstand.VERWEIS]["lauf"]["freigabe_id"] = None
    vorlauf(ohne)
    assert _status(im_zug) == "fertig"


def test_a2_der_knopf_der_offenen_vorlage_beendet_den_lauf(im_zug, vorlauf):
    knopf = _vorschau(im_zug).quick_replies[1]

    antwort = vorlauf(_behalten_anfrage(knopf)).early_response

    assert _status(im_zug) == "fertig"
    assert bot_text("de", "action.ablauf.gliederung.behaltenGewaehlt") in antwort.content


# ── A-3 [NIT] Die Sätze am Löschschritt ──────────────────────────────────────────────────────

_AENDERN = {"de": "schreib es mir", "en": "just tell me"}


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_a3_nach_einem_alten_chip_laedt_der_satz_am_loeschschritt_nicht_zum_aendern_ein(
        im_zug, vorlauf, sprache):
    """Am Löschschritt lässt sich nichts ändern, und getippter Text führt nichts aus — der Satz
    „Wolltest du etwas ändern, schreib es mir“ passt dort nicht."""
    _vorschau(im_zug)
    alt = _chip_anfrage(im_zug, sprache)
    _vorschau(im_zug)

    antwort = vorlauf(alt).early_response

    assert antwort.debug.entities["reason"] == "chip_veraltet"
    assert antwort.content == bot_text(sprache, "write.chipStaleCurrentOnlyButton")
    assert _AENDERN[sprache] not in antwort.content
    assert _AENDERN[sprache] in bot_text(sprache, "write.chipStaleCurrent"), "sonst wie bisher"


@pytest.mark.parametrize("sprache", ["de", "en"])
def test_a3_schon_verarbeitet_am_loeschschritt_laedt_nicht_zum_aendern_ein(
        im_zug, vorlauf, sprache):
    _vorschau(im_zug)
    label, aktion, params = chip_teile(abnahme_chip.knopf(
        bot_text(sprache, "action.write.confirmChip"), {"id": "A" * 16}))
    im_zug.state["entities"][wa_mod.ZULETZT] = {"id": "A" * 16, "at": time.time()}

    antwort = vorlauf(_h_req(sprache, message=label, action=aktion,
                             action_params=params)).early_response

    assert antwort.content == (bot_text(sprache, "write.chipDone") + " "
                               + bot_text(sprache, "write.chipDoneOpenOnlyButton"))
    assert _AENDERN[sprache] not in antwort.content


@pytest.mark.parametrize(("sprache", "behauptung"), [("de", "bisher wurde nichts gelöscht"),
                                                     ("en", "nothing has been deleted so far")])
def test_a3_bitte_den_knopf_behauptet_nicht_dass_noch_nichts_geloescht_wurde(sprache, behauptung):
    """Nach einem angelaufenen Plan (ein Abschnitt hat schon gelöscht) und einer neuen Vorlage
    stimmte „bisher wurde nichts gelöscht“ nicht. Der Satz sagt nur noch, was feststeht."""
    text = bot_text(sprache, "write.confirmOnlyByButton")
    assert behauptung not in text
    assert {"de": "mit dieser Nachricht", "en": "this message"}[sprache] in text


# ── A-4 [NIT] ``chip_kennung`` bekommt überall den Zustand des Zugs ──────────────────────────

def _chip_req(kennung: str = "abc") -> ChatRequest:
    return ChatRequest(session_id="bb-1", message=_LABEL, action=abnahme_chip.AKTION,
                       action_params={"id": kennung})


def test_a4_neben_einer_modul_antwort_will_der_loeschschritt_nicht_einloesen():
    merkposten = {"id": "abc", "tool": W}
    assert _gl()._will_einloesen(_chip_req(), {}, merkposten) is True
    assert _gl()._will_einloesen(_chip_req(), {wa_mod.MIT_MODUL_ANTWORT: True},
                                 merkposten) is False


def test_a4_neben_einer_modul_antwort_ist_nichts_schon_verarbeitet():
    zustand = {"entities": {wa_mod.ZULETZT: {"id": "abc", "at": time.time()}}}
    assert wa_mod.schon_verarbeitet(_chip_req(), zustand) is True
    assert wa_mod.schon_verarbeitet(_chip_req(), {**zustand,
                                                  wa_mod.MIT_MODUL_ANTWORT: True}) is False
