"""S1 (Plan 2026-11-20, „S1 umgesetzt“): die Schreib-Freigabe ist an die gezeigte Vorschau gebunden.

Bis hier löste JEDER kurze Zustimmungstext im Folgezug die offene Abnahme ein — auch der Chip
„Ja, so ausführen“, der gewöhnlicher Text war. Ein alter, vorgemerkter, verspäteter oder in einem
zweiten Fenster gedrückter Chip bestätigte so eine NEUERE Vorschau, die die Person nie sah
(dreimal als Schaden hinter Client-Rennen gefunden).

Jetzt trägt jede offene Abnahme eine zufällige Kennung, und der Chip ist eine Direkt-Aktion mit
genau dieser Kennung. Diese Tests klemmen fest:

- der Chip mit passender Kennung löst ein — ohne Modell;
- der Chip einer älteren Vorschau, keiner oder einer fremden Kennung schreibt nichts: ein fester
  Satz, darunter die Vorschau, die jetzt gilt, mit IHREM Chip;
- anderer Aufrufer, abgelaufen, schon eingelöst (Doppelklick): nichts;
- die getippte Zustimmung gilt weiter wie bisher (der bewusste Tastaturweg);
- derselbe Vertrag am ``werkzeug``-Schritt eines Ablaufs mit ``freigabe``;
- nie der Chip einer offenen Abnahme ohne ihre Vorschau, wenn die Person ihn nicht selbst wählte;
- der Chip-Zug trägt keinen freien Text an der Sicherheitsprüfung vorbei.
"""

from __future__ import annotations

import asyncio
import time

import pytest

from boerdi.domain import abnahme_chip
from boerdi.domain.wahl_knopf import ist_steuer_knopf
from boerdi.domain.write_anzeige import merke_vorschau
from boerdi.domain.write_confirm import TOKEN_TTL_SECONDS, remember_pending
from boerdi.domain.zustimmung import is_affirmation
from boerdi.i18n.bot_text import bot_text
from boerdi.services import write_approval as wa_mod
from boerdi.services.ablauf import freigabe_zug, treiber
from boerdi.services.mcp.client import McpAntwort
from tests._boxen import boxen
from tests._chip import chip_teile as _chip_teile
from tests.test_ablauf_zug import _S
from tests.test_paket_s_zug import _lauf, _req, _starte, _teile, im_zug  # noqa: F401
from tests.test_preflight_node import (  # noqa: F401
    _allow_rate,
    _ctx,
    _liegengelassene_abnahme,
    _zug,
)

_WERKZEUG = "wlo_create_content"
_LABEL = bot_text("de", "action.write.confirmChip")


def _klick(chip: str, zustand: dict):
    """Der Zug, den das Widget nach dem Klick schickt: Label als Nachricht, Aktion, Parameter."""
    label, aktion, params = _chip_teile(chip)
    return _zug(_ctx(aktion, message=label, session_state=zustand, **params))


def _neue_vorschau(zustand: dict, titel: str) -> dict:
    """Eine neuere Vorschau ersetzt die offene (wie eine Nachbesserung der Person)."""
    neu = merke_vorschau(remember_pending(
        _WERKZEUG, {"title": titel}, "Bz8-_QmZ2kLpWvRt7NbYcE4s", now=time.time()),
        f"Legt „{titel}“ an")
    zustand["entities"]["_pending_write"] = neu
    return neu


# ── Die Kennung und der Chip ─────────────────────────────────────────────────────────────────

def test_jede_offene_abnahme_bekommt_eine_eigene_zufaellige_kennung():
    eins = remember_pending(_WERKZEUG, {"title": "A"}, "t" * 24, now=1.0)
    zwei = remember_pending(_WERKZEUG, {"title": "A"}, "t" * 24, now=1.0)
    assert len(eins["id"]) >= 12 and eins["id"] != zwei["id"], (
        "dieselben Angaben, zwei Vorschauen — zwei Kennungen")


def test_der_chip_ist_eine_aktion_mit_der_kennung_und_demselben_label():
    offen = remember_pending(_WERKZEUG, {"title": "A"}, "t" * 24, now=1.0)
    chip = abnahme_chip.knopf(_LABEL, offen)
    assert _chip_teile(chip) == (_LABEL, abnahme_chip.AKTION, {"id": offen["id"]})
    # weder Schlüssel noch Angaben reisen im Chip
    assert offen["token"] not in chip and "title" not in chip


def test_ohne_offene_abnahme_oder_ohne_kennung_gibt_es_keinen_chip():
    assert abnahme_chip.knopf(_LABEL, None) is None
    assert abnahme_chip.knopf(_LABEL, {"tool": _WERKZEUG}) is None, (
        "ein Chip ohne Kennung löste nie ein — und ein Text-Chip gälte jeder Vorschau")


def test_die_kennung_wird_nur_aus_dem_bestaetigungs_chip_gelesen():
    assert abnahme_chip.kennung(abnahme_chip.AKTION, {"id": "abc"}) == "abc"
    assert abnahme_chip.kennung(abnahme_chip.AKTION, {}) == ""
    assert abnahme_chip.kennung(abnahme_chip.AKTION, {"id": 7}) == ""
    assert abnahme_chip.kennung("browse_collection", {"id": "abc"}) is None
    assert abnahme_chip.kennung(None, {}) is None


@pytest.mark.parametrize(("chip", "offen", "erwartet"), [
    ("abc", {"id": "abc"}, True),
    ("abc", {"id": "abd"}, False),
    ("", {"id": ""}, False),          # zwei leere Kennungen sind keine Übereinstimmung
    ("", {}, False),
    ("abc", {}, False),               # alte Sitzung ohne Kennung
    ("abc", None, False),
    (None, {"id": "abc"}, False),
])
def test_passt_nur_bei_gleicher_nichtleerer_kennung(chip, offen, erwartet):
    assert abnahme_chip.passt(chip, offen) is erwartet


def test_der_chip_ist_ein_steuer_knopf_und_das_label_bleibt_eine_zustimmung():
    """Kein Deckel streicht den Chip (drittes Bestätigungs-Review, Plan §25): am Löschschritt und
    nach „bitte den Knopf“ bestätigt nur er — ``max_count: 0`` nahm sonst den einzigen Weg. Und:
    das Label zählt als Zustimmung — fällt ein Chip-Zug als Text weiter (Angaben zu groß zum
    Merken), gilt die alte Regel."""
    offen = remember_pending(_WERKZEUG, {"title": "A"}, "t" * 24, now=1.0)
    assert ist_steuer_knopf(abnahme_chip.knopf(_LABEL, offen))
    assert is_affirmation(_LABEL) and is_affirmation(bot_text("en", "action.write.confirmChip"))


# ── Der Chip im ganzen Zug (setup + Vorlauf, echte Einlösung) ────────────────────────────────

def test_der_chip_mit_passender_kennung_loest_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]

    out = _klick(abnahme_chip.knopf(_LABEL, offen), zustand)

    assert len(schreiben.calls) == 1
    (_tool, args), _kw = schreiben.calls[0]["args"], schreiben.calls[0]["kwargs"]
    assert args["title"] == "Arbeitsblatt Bruchrechnung" and args["confirmToken"]
    assert out.early_response is not None and "_pending_write" not in zustand["entities"]


def test_der_chip_einer_aelteren_vorschau_schreibt_nichts_und_zeigt_die_aktuelle(monkeypatch):
    """DER FALL. Vorschau A zeigt ihren Chip; die Person bessert nach, Vorschau B entsteht — der
    alte Chip (vorgemerkt, verspätet, zweites Fenster) kommt danach an."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip_a = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    b = _neue_vorschau(zustand, "Arbeitsblatt Optik")

    out = _klick(chip_a, zustand)

    assert schreiben.calls == [], "Vorschau B wurde ohne Zustimmung ausgeführt"
    antwort = out.early_response
    assert antwort.content == bot_text("de", "write.chipStaleCurrent")
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, b)], "der Chip der AKTUELLEN"
    [box] = boxen(antwort)
    assert "Arbeitsblatt Optik" in box.content
    assert antwort.debug.entities["reason"] == "chip_veraltet"
    # B bleibt offen — und ihr eigener Chip löst genau sie ein
    assert zustand["entities"]["_pending_write"]["id"] == b["id"]
    _klick(antwort.quick_replies[0], zustand)
    assert len(schreiben.calls) == 1
    assert schreiben.calls[0]["args"][1]["title"] == "Arbeitsblatt Optik"


def test_ein_chip_ohne_kennung_schreibt_nichts(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    merke_vorschau(zustand["entities"]["_pending_write"], "Legt „Arbeitsblatt“ an")

    out = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand))

    assert schreiben.calls == []
    assert out.early_response.content == bot_text("de", "write.chipStaleCurrent")
    assert "_pending_write" in zustand["entities"]


def test_eine_alte_abnahme_ohne_kennung_nimmt_keinen_chip_aber_das_getippte_ja(monkeypatch):
    """Eine Sitzung von vor S1: der Merkposten trägt keine Kennung. Kein Chip passt je — die
    Person bekommt Satz und Vorschau neu (jetzt mit Kennung); getippt gilt wie bisher."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    alt = zustand["entities"]["_pending_write"]
    merke_vorschau(alt, "Legt „Arbeitsblatt“ an")
    del alt["id"]

    out = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand, id=""))
    assert schreiben.calls == []
    [neu_chip] = out.early_response.quick_replies
    assert _chip_teile(neu_chip)[2]["id"] == zustand["entities"]["_pending_write"]["id"]

    _zug(_ctx(None, message="ja", session_state=zustand))
    assert len(schreiben.calls) == 1


def test_ohne_gemerkte_vorschau_gibt_es_nach_einem_alten_chip_keinen_neuen(monkeypatch):
    """Ohne Kopie der Vorschau wüsste die Person nicht, was der neue Chip ausführt — dann fällt
    der Vorgang (wie bei unklarer Zustimmung, Review 19-5)."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)

    out = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand, id="falsch"))

    assert schreiben.calls == []
    assert out.early_response.content == bot_text("de", "write.chipStale")
    assert out.early_response.quick_replies == []
    assert "_pending_write" not in zustand["entities"]


def test_ein_anderer_aufrufer_loest_mit_dem_richtigen_chip_nichts_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    monkeypatch.setattr(wa_mod, "aufrufer_kennung", lambda: "p:jemand-anderes")

    out = _klick(chip, zustand)

    assert schreiben.calls == []
    assert "_pending_write" not in zustand["entities"], "fremd → verworfen wie bisher"
    assert out.early_response.content == bot_text("de", "write.callerChanged")


def test_ein_abgelaufener_vorgang_wird_auch_per_chip_nicht_ausgefuehrt(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    offen["minted_at"] = time.time() - TOKEN_TTL_SECONDS - 5

    out = _klick(abnahme_chip.knopf(_LABEL, offen), zustand)

    assert schreiben.calls == []
    assert out.early_response.content == bot_text("de", "write.chipStale")
    assert "_pending_write" not in zustand["entities"]


def test_die_getippte_zustimmung_loest_weiter_die_aktuelle_vorschau_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _neue_vorschau(zustand, "Arbeitsblatt Optik")

    out = _zug(_ctx(None, message="ja, mach das", session_state=zustand))

    assert len(schreiben.calls) == 1
    assert schreiben.calls[0]["args"][1]["title"] == "Arbeitsblatt Optik"
    assert out.early_response is not None


def test_ein_doppelklick_fuehrt_nichts_zweimal_aus(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])

    _klick(chip, zustand)
    out = _klick(chip, zustand)

    assert len(schreiben.calls) == 1
    antwort = out.early_response
    # S1-Review (Befund 3): der zweite Klick trägt die Kennung der eben verbrauchten Abnahme —
    # „schon verarbeitet“ statt „mit diesem Klick wurde nichts ausgeführt“ (derselbe Satz wie für
    # eine zweite Übertragung desselben Klicks, die der Server davon nicht unterscheiden kann)
    assert antwort.content == bot_text("de", "write.chipDone") and antwort.quick_replies == []
    # der Satz behauptet nicht, es sei nie etwas geändert worden — der erste Klick hat geschrieben
    assert "nichts geändert" not in antwort.content
    assert antwort.debug.entities["reason"] == "chip_verarbeitet"


def test_ein_alter_chip_erreicht_nie_das_modell(monkeypatch):
    """Ohne offene Abnahme endet der Zug im Vorlauf — sonst läse das Modell „Ja, so ausführen“
    ohne Zusammenhang und legte womöglich etwas Neues vor."""
    _schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    zustand["entities"].pop("_pending_write")

    out = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand, id="x" * 12))

    assert out.early_response is not None and out.req.action == abnahme_chip.AKTION


def test_der_satz_folgt_der_sprache_des_widgets(monkeypatch):
    _schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    zustand["entities"].pop("_pending_write")

    out = _zug(_ctx(abnahme_chip.AKTION, message="Yes, go ahead", session_state=zustand,
                    locale="en", id="x" * 12))

    assert out.early_response.content == bot_text("en", "write.chipStale")
    assert bot_text("en", "write.chipStale") != bot_text("de", "write.chipStale")
    assert bot_text("en", "write.chipStaleCurrent") != bot_text("de", "write.chipStaleCurrent")


def test_angaben_zu_gross_zum_merken_der_passende_chip_geht_als_text_weiter(monkeypatch):
    """Ohne gemerkte Angaben löst nur der Fingerabdruck-Weg der Werkzeug-Schleife ein
    (``tool_loop``) — den erreicht der Chip wie das getippte Ja, aber nur mit passender Kennung."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    del offen["args"]

    out = _klick(abnahme_chip.knopf(_LABEL, offen), zustand)
    assert schreiben.calls == [] and out.early_response is None
    assert out.req.action is None and out.req.message == _LABEL
    assert zustand["entities"]["_pending_write"]["id"] == offen["id"]

    falsch = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand, id="falsch"))
    assert falsch.early_response is not None, "die falsche Kennung geht nie als Text weiter"


# ── Die Einlösung selbst (ohne ``setup`` davor: die Wache steht auch hier) ───────────────────

@pytest.fixture
def _kanten(monkeypatch):
    gerufen: list = []

    async def mcp(tool, args, **_k):
        gerufen.append((tool, dict(args)))
        return McpAntwort("Der Datensatz wurde angelegt.", "")

    async def nichts(*_a, **_k):
        return None

    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", mcp)
    monkeypatch.setattr(wa_mod, "update_session", nichts)
    monkeypatch.setattr(wa_mod, "save_message", nichts)
    monkeypatch.setattr(wa_mod, "schreiben_erlaubt", lambda: True)
    return gerufen


def _anfrage(action=None, message=_LABEL, **params):
    from boerdi.api.schemas import ChatRequest, Environment

    return ChatRequest(session_id="bb-1", message=message, action=action, action_params=params,
                       environment=Environment(locale="de"))


def _offen() -> dict:
    return {"entities": {"_pending_write": remember_pending(
        _WERKZEUG, {"title": "A"}, "Ax9-_QmZ2kLpWvRt7NbYcE4s", now=time.time())}}


@pytest.mark.asyncio
async def test_einloesen_prueft_die_kennung_selbst(_kanten):
    """Kein Urteil aus ``setup`` im Zustand: die Beschriftung des Chips ist eine glatte
    Zustimmung — ohne eigene Prüfung löste hier jeder Chip ein."""
    zustand = _offen()
    assert await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION, id="falsch"), zustand) is None
    assert await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION), zustand) is None
    assert _kanten == []

    richtig = zustand["entities"]["_pending_write"]["id"]
    assert await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION, id=richtig), zustand) is not None
    assert len(_kanten) == 1


@pytest.mark.asyncio
async def test_eine_andere_direktaktion_loest_nie_ein(_kanten):
    zustand = _offen()
    assert await wa_mod.redeem_write_approval(
        _S(), _anfrage("browse_collection", message="ja"), zustand) is None
    assert _kanten == []


@pytest.mark.asyncio
async def test_ein_falscher_chip_ist_auch_mit_einem_ja_urteil_keine_zustimmung(_kanten):
    """Selbst wenn ein früherer Schritt des Zugs „zugestimmt“ gemerkt hätte: beim Chip zählt
    allein die Kennung."""
    from boerdi.services import zustimmung_pruefen

    zustand = {**_offen(), zustimmung_pruefen.MERKER: True}
    assert await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION, id="falsch"), zustand) is None
    assert _kanten == []


@pytest.mark.asyncio
async def test_liegen_gelassen_und_neu_vorgelegt_tragen_den_chip_ihrer_abnahme(
        _kanten, monkeypatch):
    """Ausgelastet: die Abnahme bleibt, ihr Chip trägt dieselbe Kennung. Schlüssel ungültig: die
    neu vorgelegte Abnahme ist eine NEUE — neue Kennung, der alte Chip passt nicht mehr."""
    zustand = _offen()
    alt = zustand["entities"]["_pending_write"]["id"]

    async def ausgelastet(tool, args, **_k):
        return McpAntwort("MCP error: WLO ist gerade ausgelastet.", "busy")

    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", ausgelastet)
    antwort = await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION, id=alt), zustand)
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, {"id": alt})]

    antworten = [McpAntwort("MCP error: abgelaufen", "tool", "confirm_expired",
                            {"code": "confirm_expired", "message": "abgelaufen"}),
                 McpAntwort("Bitte prüfen — bisher wurde nichts geändert. Dazu denselben "
                            "Aufruf mit confirmToken: Cz7-_QmZ2kLpWvRt7NbYcE4s wiederholen.")]

    async def erneuert(tool, args, **_k):
        return antworten.pop(0)

    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", erneuert)
    antwort = await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION, id=alt), zustand)
    neu = zustand["entities"]["_pending_write"]["id"]
    assert neu != alt
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, {"id": neu})]
    assert await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION, id=alt), zustand) is None


# ── Der ``werkzeug``-Schritt eines Ablaufs mit ``freigabe`` ──────────────────────────────────

def _chip_zug(state: dict, chip: str):
    """Wie der Vorlauf: ``setup`` urteilt, dann ``vor_einloesen``, Einlösen, ``nach_einloesen``.
    Der Zustand des Zugs ist frisch wie in ``setup`` — nur ``entities`` überdauern."""
    label, aktion, params = _chip_teile(chip)
    state = {"entities": state["entities"]}

    async def lauf():
        anfrage = _req(message=label, action=aktion, action_params=params)
        await wa_mod.discard_stale_approval(_S(), anfrage, state)
        vorher = state["entities"].get("_pending_write")
        frueh = await freigabe_zug.vor_einloesen(_S(), anfrage, state)
        if frueh is not None:
            return frueh
        antwort = await wa_mod.redeem_write_approval(_S(), anfrage, state)
        if antwort is None:
            return None
        return await freigabe_zug.nach_einloesen(_S(), anfrage, state, vorher, antwort)

    return asyncio.run(lauf())


def test_ablauf_der_freigabe_schritt_zeigt_den_chip_seiner_abnahme(im_zug):  # noqa: F811
    state: dict = {"entities": {}}
    antwort = _starte(state)

    offen = state["entities"]["_pending_write"]
    assert _chip_teile(antwort.quick_replies[0]) == (
        _LABEL, abnahme_chip.AKTION, {"id": offen["id"]})
    assert antwort.quick_replies[1].split("|")[2] == freigabe_zug.AKTION_ABBRECHEN


def test_ablauf_der_chip_loest_ein_und_der_lauf_geht_weiter(im_zug):  # noqa: F811
    state: dict = {"entities": {}}
    chip = _starte(state).quick_replies[0]
    im_zug.antworten.append(McpAntwort("Angehängt an n-1.", "", strukturiert={"ok": True}))

    antwort = _chip_zug(state, chip)

    assert len(im_zug.gerufen) == 1
    assert "Angehängt." in antwort.content
    assert _lauf(state)["status"] == "fertig" and "angehaengt" in _teile(im_zug)


def test_ablauf_der_chip_einer_frueheren_vorlage_schreibt_nichts(im_zug):  # noqa: F811
    """„Vorschau erneut zeigen“ legt neu vor (neue Abnahme, neue Kennung) — der Chip der ersten
    Vorlage gilt nicht mehr; angeboten wird der Chip der Vorlage, die jetzt offen ist."""
    state: dict = {"entities": {}}
    chip_alt = _starte(state).quick_replies[0]
    im_zug.vorlagen.append(treiber.Vorlage("Vorschau: Volltext NEU an n-1",
                                           "Schluessel-NEU-0123456789ab"))
    asyncio.run(freigabe_zug.erneut(_S(), _req(action=freigabe_zug.AKTION_ERNEUT,
                                               action_params={"ablauf": "anhaengen"}), state))
    neu = state["entities"]["_pending_write"]

    antwort = _chip_zug(state, chip_alt)

    assert im_zug.gerufen == [], "die neue Vorlage wurde mit dem alten Chip ausgeführt"
    assert antwort.content == bot_text("de", "write.chipStaleCurrent")
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, neu)]
    assert "Volltext NEU" in boxen(antwort)[0].content
    assert _lauf(state)["status"] == treiber.WARTET_FREIGABE

    im_zug.antworten.append(McpAntwort("Angehängt an n-1.", "", strukturiert={"ok": True}))
    _chip_zug(state, antwort.quick_replies[0])
    assert len(im_zug.gerufen) == 1 and _lauf(state)["status"] == "fertig"


def test_ablauf_nach_dem_abbruch_schreibt_der_alte_chip_nichts(im_zug):  # noqa: F811
    state: dict = {"entities": {}}
    chip = _starte(state).quick_replies[0]

    async def abbrechen():
        anfrage = _req(action=freigabe_zug.AKTION_ABBRECHEN, action_params={"ablauf": "anhaengen"})
        await wa_mod.discard_stale_approval(_S(), anfrage, state)
        return await freigabe_zug.abbrechen(_S(), anfrage, state)

    asyncio.run(abbrechen())
    assert "_pending_write" not in state["entities"]

    assert _chip_zug(state, chip) is None
    assert im_zug.gerufen == []


# ── Nie der Chip der offenen Abnahme OHNE ihre Vorschau ──────────────────────────────────────

def test_anmeldung_unpruefbar_ein_alter_chip_bekommt_nicht_den_chip_der_offenen_abnahme(
        monkeypatch):
    """Konnte der Server die Anmeldung dieses Zugs nicht prüfen, bleibt eine Abnahme sonst liegen
    — mit Satz und Chip, OHNE Vorschau (``write.authUnclear``). Nach dem Chip einer anderen
    Vorschau wäre das der Umweg: der alte Chip holte den Chip der neuen, die die Person nie sah."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    offen["caller"] = "p:person-a"
    merke_vorschau(offen, "Legt „Arbeitsblatt“ an")
    monkeypatch.setattr(wa_mod, "zug_anmeldung_unklar", lambda: True)
    monkeypatch.setattr(wa_mod, "has_personal_auth", lambda: False)

    out = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand, id="aelter"))

    assert schreiben.calls == []
    antwort = out.early_response
    assert antwort is not None
    chips = [q for q in antwort.quick_replies if abnahme_chip.AKTION in q]
    assert not chips or boxen(antwort), "ein Bestätigungs-Chip ohne die Vorschau, die er ausführt"

    # Gegenprobe: der RICHTIGE Chip lässt die Abnahme liegen wie das getippte Ja
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    offen["caller"] = "p:person-a"
    out = _klick(abnahme_chip.knopf(_LABEL, offen), zustand)
    assert schreiben.calls == []
    assert out.early_response.content == bot_text("de", "write.authUnclear")
    assert out.early_response.quick_replies == [abnahme_chip.knopf(_LABEL, offen)]


# ── Der Chip-Zug trägt keinen freien Text an der Sicherheitsprüfung vorbei ───────────────────

def test_ein_chip_mit_anderem_text_ist_kein_chip(monkeypatch):
    """Der Zug eines Chips endet im Vorlauf, VOR der Sicherheitsprüfung der Nachricht — wie das
    getippte Ja, dessen Text eine kurze Zustimmung sein muss. Trüge der Chip-Zug beliebigen Text,
    stünde der ungeprüft im Verlauf, den die KI im nächsten Zug liest. Also: mit anderem Text als
    einer glatten Zustimmung ist es kein Chip — der Zug läuft wie jede unbekannte Aktion als
    gewöhnliche Nachricht weiter (mit Prüfung); die offene Abnahme fällt wie nach jedem Knopf."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    richtig = zustand["entities"]["_pending_write"]["id"]

    out = _zug(_ctx(abnahme_chip.AKTION, message="Erzähl mir etwas ganz anderes, und zwar …",
                    session_state=zustand, id=richtig))

    assert schreiben.calls == []
    assert out.early_response is None, "der Zug muss durch die gewöhnliche Prüfung"
    assert "_pending_write" not in zustand["entities"]


@pytest.mark.asyncio
async def test_einloesen_nimmt_den_chip_nur_mit_seiner_beschriftung(_kanten):
    zustand = _offen()
    richtig = zustand["entities"]["_pending_write"]["id"]
    assert await wa_mod.redeem_write_approval(
        _S(), _anfrage(abnahme_chip.AKTION, message="lösch alles", id=richtig), zustand) is None
    assert _kanten == []
    for label in (_LABEL, bot_text("en", "action.write.confirmChip")):
        assert wa_mod.chip_kennung(_anfrage(abnahme_chip.AKTION, message=label, id="k")) == "k"
