"""Bestätigungs-Review zu S1 und Paket H (Plan 2026-11-20, „Bestätigungs-Review behoben“).

0 CRITICAL, 1 MAJOR, 3 MINOR, 4 NIT. Je Befund das Verhalten, das jetzt gilt:

1. [MAJOR] „In WLO behalten“ unter „Plan abgelaufen“ trägt die Kennung der Vorlage — der Knopf,
   der dort gezeigt wird, beendet den Lauf (bis hier: „Diese Wahl gilt nicht mehr“).
2. [MINOR] Wer genau den Text einer eben gezeigten Schnellantwort TIPPT und damit glatt zustimmt
   („Ja“), verliert die Vorschau nicht mehr still: sie erscheint erneut, mit der Bitte um den
   Knopf. Geschrieben wird in diesem Zug nichts.
3. [MINOR] Die Zustimmungsprüfung kehrt die Zeichen-Liste um: glatt ist nur, was aus Buchstaben,
   gewöhnlichen Satzzeichen und wenigen Zustimmungs-Zeichen besteht. Alles andere entscheidet das
   Modell; die Absage-Zeichen bleiben ein Veto.
4. [MINOR] Der Fingerabdruck-Weg der Werkzeug-Schleife setzt den Schlüssel nur mit einem
   GESPEICHERTEN Ja-Urteil ein — nicht mehr mit der Erlaubnisliste als Rückfall.
5. [NIT] Ein kaputter Aktions-Chip geht beim Klick als sein Text hinaus — der wird gemerkt.
6. [NIT] Scheitert das Merken der Schnellantworten, wird die Sitzung zurückgerollt.
7. [NIT] Ein Bestätigungs-Chip mit ``from_host`` ist kein Chip-Zug.
(8 steht in ``tests/test_abschluss_review.py``: beide Wege des Endpunkts merken — als Verhalten.)
"""
# ruff: noqa: F811 — die Fixtures (``im_zug``, ``lage``, ``vorlauf``) sind importiert

from __future__ import annotations

import asyncio
import json
import time

import pytest

from boerdi.api.schemas import ChatRequest, ChatResponse, Environment
from boerdi.domain import abnahme_chip
from boerdi.domain.write_anzeige import merke_vorschau
from boerdi.domain.write_confirm import remember_pending
from boerdi.domain.zustimmung import hat_veto, is_affirmation
from boerdi.graph import state as state_mod
from boerdi.i18n.bot_text import bot_text
from boerdi.services import plan_fortsetzen, zustimmung_pruefen
from boerdi.services import schnellantwort_merker as qr_merker
from boerdi.services import write_approval as wa_mod
from boerdi.services.ablauf import freigabe_zug
from tests._boxen import boxen
from tests._chip import chip_teile
from tests.test_ablauf_zug import _S
from tests.test_h_gliederung_loeschen import (  # noqa: F401  (Fixtures ``lage``, ``im_zug``)
    W,
    _status,
    _vorschau,
    im_zug,
    lage,
)
from tests.test_h_review import _chip_anfrage, vorlauf  # noqa: F401  (Fixture ``vorlauf``)
from tests.test_h_review import _req as _h_req
from tests.test_mcp_client import mcp_state  # noqa: F401  (Fixture)
from tests.test_preflight_node import (  # noqa: F401
    _allow_rate,
    _ctx,
    _liegengelassene_abnahme,
    _zug,
)

_LABEL = bot_text("de", "action.write.confirmChip")
_VORSCHAU_TEXT = "Vorschau: legt „Arbeitsblatt Bruchrechnung“ an."


def _aktionen(knoepfe: list[str]) -> list[str]:
    return [k.split("|")[2] for k in knoepfe if k.startswith("__action__|")]


# ── 1 [MAJOR] „In WLO behalten“ nach „Plan abgelaufen“ ────────────────────────────────────────

_PLAN_OFFEN = {"result": {
    "content": [{"type": "text", "text": "Eigene Inhalte löschen: 0 von 1."}],
    "structuredContent": {"complete": False, "continuationToken": "Weiter-0123456789abcdefgh",
                          "items": [{"nodeId": "n-0", "status": "pending"}]}}}
_PLAN_WEG = {"error": {"message": "Der Plan ist abgelaufen.", "kind": "tool",
                       "structured": {"error": {"code": "plan_expired",
                                                "message": "Der Plan ist abgelaufen."}}}}


def _bis_plan_abgelaufen(im_zug, vorlauf) -> ChatResponse:
    """Vorschau → Ja (``complete: false``) → „Plan fortsetzen“ → der Server kennt den Plan nicht
    mehr (``plan_expired``). Zurück kommt die Antwort mit den Knöpfen des wartenden Laufs."""
    _vorschau(im_zug)
    im_zug.skript.append(_PLAN_OFFEN)
    vorlauf(_chip_anfrage(im_zug))
    im_zug.skript.append(_PLAN_WEG)
    return vorlauf(_h_req(message="Plan fortsetzen", action=plan_fortsetzen.AKTION,
                          action_params={})).early_response


def test_f1_der_knopf_unter_plan_abgelaufen_traegt_die_kennung_der_vorlage(im_zug, vorlauf):
    antwort = _bis_plan_abgelaufen(im_zug, vorlauf)

    assert antwort.content.startswith(bot_text("de", "write.planExpired"))
    assert _aktionen(antwort.quick_replies) == [
        freigabe_zug.AKTION_ERNEUT, freigabe_zug.AKTION_BEHALTEN, freigabe_zug.AKTION_ABBRECHEN]
    kennung = im_zug.vorgang.akte["lauf"]["freigabe_id"]
    [behalten] = [k for k in antwort.quick_replies if freigabe_zug.AKTION_BEHALTEN in k]
    assert kennung and chip_teile(behalten)[2] == {"ablauf": "baum", "id": kennung}


def test_f1_in_wlo_behalten_nach_plan_abgelaufen_beendet_den_lauf(im_zug, vorlauf):
    """DER FALL. Bis hier trug der Knopf an dieser einen Stelle nur ``{ablauf}`` — ``behalten``
    wies ihn ab („Diese Wahl gilt nicht mehr“), und der Lauf wartete weiter."""
    antwort = _bis_plan_abgelaufen(im_zug, vorlauf)
    [behalten] = [k for k in antwort.quick_replies if freigabe_zug.AKTION_BEHALTEN in k]
    label, aktion, params = chip_teile(behalten)
    gesendet = len(im_zug.gesendet)

    ende = vorlauf(_h_req(message=label, action=aktion, action_params=params)).early_response

    assert ende.content != bot_text("de", "action.ablauf.wahlVeraltet")
    # der Plan war angelaufen: der Satz sagt, dass schon Gelöschtes gelöscht bleibt
    assert bot_text("de", "action.ablauf.gliederung.behaltenGewaehltPlan") in ende.content
    assert _status(im_zug) == "fertig", "der Lauf endet über ``bei_fehler``"
    assert len(im_zug.gesendet) == gesendet, "„behalten“ ruft nichts"


def test_f1_jede_stelle_gibt_dem_knopf_die_kennung_der_vorlage(im_zug, vorlauf):
    """Alle Stellen, die „In WLO behalten“ zeigen, an einem Lauf nacheinander: unter der Box,
    nach einem getippten Ja (``nur_knopf``), unter einer gewöhnlichen Antwort nach einem Nein —
    überall dieselbe Kennung, die ``behalten`` vergleicht."""
    box = _vorschau(im_zug)
    kennung = im_zug.vorgang.akte["lauf"]["freigabe_id"]

    def kennung_am_knopf(knoepfe: list[str]) -> object:
        [knopf] = [k for k in knoepfe if freigabe_zug.AKTION_BEHALTEN in k]
        return chip_teile(knopf)[2].get("id")

    assert kennung and kennung_am_knopf(box.quick_replies) == kennung
    getippt = vorlauf(_h_req(message="Ja")).early_response
    assert getippt.debug.entities["reason"] == "nur_knopf"
    assert kennung_am_knopf(getippt.quick_replies) == kennung
    im_zug.state["entities"].pop("_pending_write")          # nach einem Nein
    unten = freigabe_zug.behalten_knopf("sitzung-0123456789", im_zug.state, "de")
    assert kennung_am_knopf([unten]) == kennung


# ── 2 [MINOR] Getippter Text, der einer Schnellantwort gleicht ────────────────────────────────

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


def _mit_vorschau(zustand: dict, text: str = _VORSCHAU_TEXT) -> dict:
    """Die offene Abnahme mit der gemerkten Kopie ihrer Vorschau — wie nach jedem Werkzeug-Zug."""
    offen = merke_vorschau(zustand["entities"]["_pending_write"], text)
    zustand["entities"]["_pending_write"] = offen
    return offen


@pytest.mark.parametrize(("sprache", "nachricht"), [("de", "Ja"), ("en", "Yes")])
def test_f2_getipptes_ja_nach_einer_schnellantwort_ja_zeigt_die_vorschau_erneut(
        monkeypatch, sprache, nachricht):
    """DER FALL. Eine frühere Antwort bot den Text-Chip „Ja“ an; die Person TIPPT „Ja“ zur
    Vorschau. Bis hier galt das als Klick: Urteil NEIN, die Vorschau fiel still, der Zug lief
    weiter — und zeigte eine neue Vorschau, auf die das nächste „Ja“ wieder so traf."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    offen = _mit_vorschau(zustand)
    qr_merker.merken(zustand["entities"], ["Ja", "Yes", "Nein"])

    out = _zug(_text_zug(nachricht, zustand, environment=Environment(locale=sprache)))

    antwort = out.early_response
    assert schreiben.calls == [], "in diesem Zug wird nichts geschrieben"
    assert zustand["entities"]["_pending_write"]["id"] == offen["id"], "die Abnahme bleibt offen"
    assert antwort.content == bot_text(sprache, "write.confirmByButton")
    assert antwort.quick_replies == [abnahme_chip.knopf(
        bot_text(sprache, "action.write.confirmChip"), offen)]
    [box] = boxen(antwort)
    assert _VORSCHAU_TEXT in box.content
    assert antwort.debug.entities["reason"] == "nur_knopf"
    assert out.session_state[zustimmung_pruefen.MERKER] is False


def test_f2_der_knopf_darunter_loest_danach_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _mit_vorschau(zustand)
    qr_merker.merken(zustand["entities"], ["Ja"])
    antwort = _zug(_text_zug("Ja", zustand)).early_response
    label, aktion, params = chip_teile(antwort.quick_replies[0])

    _zug(_ctx(aktion, message=label, session_state=zustand, **params))

    assert len(schreiben.calls) == 1
    assert "_pending_write" not in zustand["entities"]


def test_f2_derselbe_text_immer_wieder_loest_nie_ein(monkeypatch):
    """Die Abnahme bleibt jetzt über mehrere Züge offen — dabei darf der Abdruck nicht aus der
    Liste altern (drei Antworten): sonst zählte der dritte Klick eines Widgets ohne Merkmal auf
    denselben alten Text-Chip „Ja“ als getippt und löste ein. Seit der Folgerunde (§24) hängt
    die Menge der Abdrücke an der offenen Abnahme und wächst nur (das Auffrischen des einen
    Treffers ist entfallen — ``tests/test_bestaetigung_folgerunde.py``)."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    offen = _mit_vorschau(zustand)
    entities = zustand["entities"]
    qr_merker.merken(entities, ["Ja"])                               # eine ältere Antwort
    qr_merker.merken(entities, [abnahme_chip.knopf(_LABEL, offen)])  # die Antwort mit Vorschau

    for _ in range(6):
        antwort = _zug(_text_zug("Ja", zustand)).early_response
        assert antwort is not None and antwort.debug.entities["reason"] == "nur_knopf"
        # Zugende (``api/chat`` → ``festhalten``): die Chips dieser Antwort werden gemerkt
        qr_merker.merken(entities, antwort.quick_replies)

    assert schreiben.calls == []
    assert entities["_pending_write"]["id"] == offen["id"]


def test_f2_die_saetze_gibt_es_in_beiden_sprachen():
    de, en = (bot_text(s, "write.confirmByButton") for s in ("de", "en"))
    assert de == "Bitte bestätige mit dem Knopf unter der Vorschau."
    assert en and en != de and "button" in en


def test_f2_ueber_einer_gekuerzten_kopie_bleibt_der_knopf_mit_marke(monkeypatch):
    """Dieselbe Regel wie bei „unklar“: die ganze Box stand direkt davor im Chat."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    offen = _mit_vorschau(zustand, "Zeile der Vorschau. " * 300)
    qr_merker.merken(zustand["entities"], ["Ja"])

    antwort = _zug(_text_zug("Ja", zustand)).early_response

    assert schreiben.calls == []
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, offen)]
    [box] = boxen(antwort)
    assert bot_text("de", "inline.writePreview.gekuerzt") in box.content


@pytest.mark.parametrize(("nachricht", "mehr"), [
    ("Ja", {"environment": Environment(eingabe="chip")}),       # wirklich geklickt
    ("Ja", {"from_host": True}),                                 # die Gastseite
    ("Ja", {"environment": Environment(tour_action="start")}),   # Tour-Signal
    ("Ja", {"environment": Environment(page_event="irgendein_ereignis")}),
    ("Mehr Videos", {}),                                         # gleicht einem Chip, kein Ja
], ids=["merkmal-chip", "gastseite", "tour-signal", "seiten-ereignis", "keine-zustimmung"])
def test_f2_nur_der_getippte_glatte_text_behaelt_die_vorschau(monkeypatch, nachricht, mehr):
    """Die Ausnahme gilt nur, wenn der Abdruck der EINZIGE Grund für „nicht getippt“ ist und der
    Text glatt zustimmt — sonst fällt die Vorschau wie bisher, ohne Modell."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    _mit_vorschau(zustand)
    qr_merker.merken(zustand["entities"], ["Ja", "Mehr Videos"])

    out = _zug(_text_zug(nachricht, zustand, **mehr))

    assert schreiben.calls == []
    assert "_pending_write" not in zustand["entities"]
    assert out.session_state[zustimmung_pruefen.MERKER] is False


@pytest.mark.asyncio
async def test_f2_am_loeschschritt_nennt_der_satz_weiter_das_loeschen(monkeypatch):
    """Ein Werkzeug nur im Ablauf: dort galt für ein getipptes Ja schon „bitte den Knopf“ — der
    Text einer Schnellantwort bekommt denselben Satz statt einer still verworfenen Vorschau."""
    async def nichts(*_a, **_k):
        return None

    _kein_modell(monkeypatch)
    monkeypatch.setattr(wa_mod, "update_session", nichts)
    monkeypatch.setattr(wa_mod, "save_message", nichts)
    monkeypatch.setattr(wa_mod, "schreiben_erlaubt", lambda: True)
    monkeypatch.setattr(wa_mod, "verborgene_werkzeuge", lambda: frozenset())
    zustand = {"entities": {"_pending_write": merke_vorschau(remember_pending(
        W, {"nodeIds": ["n-0"]}, "Ax9-_QmZ2kLpWvRt7NbYcE4s", now=time.time()), "Löscht 1.")}}
    qr_merker.merken(zustand["entities"], ["Ja"])
    req = ChatRequest(session_id="bb-1", message="Ja")

    assert await wa_mod.discard_stale_approval(_S(), req, zustand) is False
    antwort = await wa_mod.redeem_write_approval(_S(), req, zustand)

    assert antwort.content == bot_text("de", "write.confirmOnlyByButton")
    assert _aktionen(antwort.quick_replies) == [abnahme_chip.AKTION]


# ── 3 [MINOR] Glatt ist nur, was auf der Erlaubnisliste der Zeichen steht ─────────────────────

_TAG_NEIN = "".join(chr(0xE0000 + ord(z)) for z in "nein")       # unsichtbare „Tag“-Zeichen


@pytest.mark.parametrize("text", [
    "ja ✕", "ok ✗", "ja ✘", "ja ☓", "ja 🗙", "ja ×", "ja ⊘", "ja ∅",      # Kreuze, „leer“
    "ja ✋", "ja 🤚", "ok 🤦", "ja 😡", "ja ⏸", "ja 🤔",                    # Gesten, Gesichter
    "ja ¿", "ja ‽", "¬ja",                                                # Frage, Verneinung
    "ja" + _TAG_NEIN, "ja\U000E0001",                                     # Tag-Zeichen
    "ja\u200b", "ja\u200d", "ja\u2060", "\ufeffja", "ja\u00ad",           # unsichtbar (Cf)
    "\u202eja", "ja\u200f", "\u2066ja\u2069",                             # Schreibrichtung
    "j\u0336a\u0336",                                                     # durchgestrichen
    "ja 👍\u200d", "ja\ufe0f",                 # Verbinder/Wähler ohne erlaubtes Zeichen davor
    "ja 🎉", "ok ❤️", "ja 🙈", "ja →", "ja #", "ja*", "ja =",
], ids=lambda t: ascii(t)[1:-1])
def test_f3_zeichen_ausserhalb_der_erlaubnisliste_sind_keine_glatte_zustimmung(text):
    """Die Liste der Absage-Zeichen ließ sich nicht abschließen. Umgekehrt: was nicht Buchstabe,
    Ziffer, Leerraum, gewöhnliches Satzzeichen oder ein Zustimmungs-Zeichen ist, macht den Satz
    „nicht glatt“ — über ihn urteilt das Modell. Ein Veto ist es nicht (was gemeint ist, weiß die
    Liste nicht)."""
    assert is_affirmation(text) is False
    assert hat_veto(text) is False


@pytest.mark.parametrize("text", ["ja 👎", "ok ❌", "ja ✖", "ok ❎", "ja 🚫", "ok ⛔", "ja 🛑",
                                  "ok 🙅", "ja?", "ok？"])
def test_f3_die_absage_zeichen_bleiben_ein_veto_ohne_modell(text):
    assert is_affirmation(text) is False
    assert hat_veto(text) is True


@pytest.mark.parametrize("text", [
    "Ja", "ja", "JA", "Ja, bitte!", "Ja, bitte", "ok", "Okay!", "Passt.", "Passt ✅",
    "ok 👍", "ok 👍🏽", "ok 👍👍", "Ja ✔️", "Ja ✔", "Ja ☑️", "passt 🙂", "ja 😊", "ok 👌",
    "ok 👌🏿", "ok 🆗", "Okay 🙏", "Okay 🙏🏻", "ja!!! ✅",
    "ja – mach das.", "ja — mach das", "ja - ok", "Ja; bitte", "Ja: bitte speichern",
    "Ja (bitte)", "„Ja“", "“yes”", "\"ja\"", "'ok'", "‚ja‘", "«Ja»", "ja…", "ja...",
    "Ja,\u00a0bitte", " Ja \n", "Ja,\tbitte",
    "Ja, so ausfu\u0308hren", "Besta\u0308tigt.", "ja, hinzufu\u0308gen",     # zerlegte Umlaute
    "Ja, so ausführen", "Bestätigt.", "Freigabe erteilt", "Ich gebe die Freigabe",
    "Yes, go ahead", "Yes, please go ahead.", "ok, do it", "Sure, go ahead!", "Confirmed.",
], ids=lambda t: ascii(t)[1:-1])
def test_f3_gewoehnliche_bestaetigungen_bleiben_glatt(text):
    assert is_affirmation(text) is True
    assert hat_veto(text) is False


def test_f3_ein_zeichen_allein_ist_keine_zustimmung():
    """Ohne Wort keine glatte Zustimmung — auch nicht mit einem erlaubten Zeichen."""
    assert is_affirmation("👍") is False and is_affirmation("🆗") is False


# ── 4 [MINOR] Der Fingerabdruck-Weg braucht ein gespeichertes Ja ──────────────────────────────

@pytest.mark.parametrize(("urteil", "eingesetzt"), [
    (None, False),          # kein Urteil gespeichert (ein Weg ohne ``setup``)
    (False, False),         # ``setup`` sagte Nein
    (True, True),           # Gegenprobe: ``setup`` sagte Ja
], ids=["ohne-urteil", "urteil-nein", "urteil-ja"])
def test_f4_der_fingerabdruck_weg_setzt_den_schluessel_nur_mit_gespeichertem_ja_ein(
        monkeypatch, urteil, eingesetzt):
    """Bis hier nahm dieser AUSFÜHRENDE Leser ohne gespeichertes Urteil die Erlaubnisliste über
    die Nachricht — ein Weg an ``setup`` vorbei hätte mit „Ja, so ausführen“ eingelöst, ohne dass
    je geprüft wurde, woher der Text kam (Chip, Gastseite, Tour)."""
    from tests.test_tool_loop import _OutcomeFake, _resp_text, _resp_tools, _run_loop

    tool, angaben = "wlo_rename_collection", {"nodeId": "c-1", "title": "Optik"}
    merk = remember_pending(tool, angaben, "Schluessel-0123456789abcd", now=time.time(),
                            caller="")
    del merk["args"]                           # nur der Fingerabdruck-Weg kann einlösen
    zustand: dict = {"turn_count": 3, "entities": {"_pending_write": merk}}
    if urteil is not None:
        zustand[zustimmung_pruefen.MERKER] = urteil
    nachricht = "Ja, so ausführen"
    assert is_affirmation(nachricht), "sonst prüfte der Test nichts"
    mcp = _OutcomeFake()

    _run_loop(monkeypatch, [_resp_tools([("c1", tool, json.dumps(angaben))]), _resp_text("ok")],
              outcome=mcp, session_state=zustand, message=nachricht,
              messages=[{"role": "system", "content": "sys"},
                        {"role": "user", "content": nachricht}])

    [(name, args)] = mcp.calls
    assert name == tool and ("confirmToken" in args) is eingesetzt


# ── 5 [NIT] Ein kaputter Aktions-Chip sendet seinen Text ──────────────────────────────────────

@pytest.mark.parametrize(("chip", "text"), [
    ("__action__|Ja, bitte|foo|{kaputt", "Ja, bitte"),      # JSON lässt sich nicht lesen
    ("__action__|Ja, bitte|foo|[1, 2]", "Ja, bitte"),        # JSON, aber kein Objekt
    ("__action__|Ja, bitte|foo|null", "Ja, bitte"),
    ("__action__|Ja, bitte|foo", "Ja, bitte"),               # ohne Parameter-Teil
    ("__action__| Ja, bitte ||{}", "Ja, bitte"),             # ohne Aktion
    ("__action__|Ja, bitte", "Ja, bitte"),                   # nur die Beschriftung
], ids=["json-kaputt", "liste", "null", "ohne-parameter", "ohne-aktion", "nur-beschriftung"])
def test_f5_ein_kaputter_aktions_chip_wird_mit_seinem_text_gemerkt(chip, text):
    """Das Widget sendet so einen Chip beim Klick als gewöhnlichen Text — seine Beschriftung
    (``frontend/projects/ui/src/shell/input-routing.ts``). Bis hier übersprang das Merken jeden
    Chip mit ``__`` am Anfang."""
    entities: dict = {}

    assert qr_merker.merken(entities, [chip]) is True

    assert qr_merker.war_schnellantwort(entities, text) is True
    assert text not in str(entities), "nur Abdrücke"


def test_f5_ein_heiler_aktions_chip_und_andere_marken_senden_keinen_text():
    entities: dict = {}

    geaendert = qr_merker.merken(entities, [
        '__action__|Ja, so ausführen|abnahme_bestaetigen|{"id": "abc"}',
        '__action__|Plan fortsetzen|plan_weiter|{}',
        "__guide__|Zur Suche|https://example.org", "__auth__|Anmelden"])

    assert geaendert is False and qr_merker.SCHLUESSEL not in entities
    assert qr_merker.war_schnellantwort(entities, "Ja, so ausführen") is False


def test_f5_die_abgetippte_beschriftung_eines_kaputten_bestaetigungs_chips(monkeypatch):
    """Im Zug: ein (etwa vom Modell erfundener) kaputter Chip mit einer Zustimmung als Text. Sein
    Klick aus einem Widget ohne Merkmal schreibt nichts — die Vorschau erscheint erneut."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    _mit_vorschau(zustand)
    qr_merker.merken(zustand["entities"], ["__action__|Ja, bitte|foo|{kaputt"])

    antwort = _zug(_text_zug("Ja, bitte", zustand)).early_response

    assert schreiben.calls == []
    assert antwort.content == bot_text("de", "write.confirmByButton")


# ── 6 [NIT] Scheitert das Merken, wird zurückgerollt ──────────────────────────────────────────

class _Sitzung:
    def __init__(self, *, rollback_wirft: bool = False):
        self.zurueckgerollt = 0
        self._wirft = rollback_wirft

    async def commit(self):
        return None

    async def rollback(self):
        self.zurueckgerollt += 1
        if self._wirft:
            raise RuntimeError("Verbindung weg")


def _zustand_mit_chip() -> dict:
    return {"response": ChatResponse(session_id="bb-1", content="x", quick_replies=["Ja, bitte"]),
            "session_state": {"entities": {}}}


@pytest.mark.parametrize("stelle", ["sitzung_entities_frisch", "update_session"])
def test_f6_ein_fehler_beim_merken_rollt_die_sitzung_zurueck(monkeypatch, stelle):
    """Bis hier blieb die geteilte Sitzung nach einem Fehler in einer gescheiterten Transaktion
    stehen — jeder weitere Zugriff desselben Zugs scheiterte daran."""
    async def frisch(*_a, **_k):
        return {}

    async def kaputt(*_a, **_k):
        raise RuntimeError("Sperre nicht bekommen")

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", frisch)
    monkeypatch.setattr(qr_merker, stelle, kaputt)
    sitzung = _Sitzung()

    asyncio.run(qr_merker.festhalten(sitzung, "bb-1", _zustand_mit_chip()))      # wirft nicht

    assert sitzung.zurueckgerollt == 1


def test_f6_auch_ein_gescheiterter_rollback_haelt_die_antwort_nicht_auf(monkeypatch):
    async def kaputt(*_a, **_k):
        raise RuntimeError("Datenbank weg")

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", kaputt)
    sitzung = _Sitzung(rollback_wirft=True)

    asyncio.run(qr_merker.festhalten(sitzung, "bb-1", _zustand_mit_chip()))      # wirft nicht

    assert sitzung.zurueckgerollt == 1


def test_f6_das_lesen_bekommt_eine_kurze_sperrfrist(monkeypatch):
    """Das Merken ist nachrangig: auf eine fremde Zeilensperre wartet es nur kurz — nicht die
    Frist der Verbindung (``DB_LOCK_TIMEOUT_S``, 30 s), solange die Antwort zurückgehalten wird."""
    gesehen: dict = {}

    async def frisch(_session, _sid, **mehr):
        gesehen.update(mehr)
        return None

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", frisch)

    asyncio.run(qr_merker.festhalten(_Sitzung(), "bb-1", _zustand_mit_chip()))

    assert 0 < gesehen["sperr_frist_s"] <= 5


# ── 7 [NIT] Ein Bestätigungs-Chip mit ``from_host`` ist kein Chip-Zug ─────────────────────────

def test_f7_ein_chip_mit_from_host_ist_kein_chip_zug():
    """Das Widget sendet diese Verbindung nie: ein Chip-Klick ist kein Auftrag der Seite."""
    chip = dict(session_id="bb-1", message=_LABEL, action=abnahme_chip.AKTION,
                action_params={"id": "abc"})
    assert wa_mod.chip_kennung(ChatRequest(**chip)) == "abc"
    assert wa_mod.chip_kennung(ChatRequest(**chip, from_host=True)) is None


def test_f7_im_zug_loest_er_nichts_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _kein_modell(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    ctx = _text_zug(_LABEL, zustand, action=abnahme_chip.AKTION,
                    action_params={"id": offen["id"]}, from_host=True)

    _zug(ctx)

    assert schreiben.calls == []
    assert "_pending_write" not in zustand["entities"], "verworfen wie nach jeder anderen Aktion"


@pytest.mark.asyncio
async def test_f7_einloesen_prueft_es_selbst():
    zustand = {"entities": {"_pending_write": remember_pending(
        "wlo_create_content", {"title": "A"}, "Ax9-_QmZ2kLpWvRt7NbYcE4s", now=time.time())}}
    offen = zustand["entities"]["_pending_write"]
    req = ChatRequest(session_id="bb-1", message=_LABEL, action=abnahme_chip.AKTION,
                      action_params={"id": offen["id"]}, from_host=True)

    assert await wa_mod.redeem_write_approval(_S(), req, zustand) is None

