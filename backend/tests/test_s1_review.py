"""S1-Review (Plan 2026-11-20, „S1-Review behoben“): 0 CRITICAL, 1 MAJOR, 5 MINOR, 3 NIT.

Die Befunde des zweiten, unabhängigen Reviews zu S1 — je mit dem Verhalten, das jetzt gilt:

1. Nach einem alten Chip gibt es den Chip der offenen Abnahme nur über ihrer GANZEN Vorschau; eine
   gekürzte Kopie trägt überall, wo sie gezeigt wird, eine sichtbare Marke.
2. Ein Chip-Zug trägt genau die Beschriftung des Chips; Buchstaben außerhalb der Wortlisten
   (kyrillisch, chinesisch …) machen aus einem „ok“ keine glatte Zustimmung.
3. Derselbe Klick, noch einmal übertragen, bekommt „schon verarbeitet“ — nicht „nichts ausgeführt“.
4. Eine Kennung mit einem einzelnen Surrogat ist keine Kennung (kein 500).
5. Text, der per Klick auf einen Chip gesendet wurde, ist nie eine Zustimmung.
6. Ein Chip neben einer Modul-Antwort ist an allen Stellen kein Chip-Zug.
Dazu: der Fingerabdruck-Weg der Werkzeug-Schleife setzt den Schlüssel nur nach einem Ja ein.
"""

from __future__ import annotations

import time

import pytest

from boerdi.api.schemas import ChatRequest, Environment
from boerdi.api.schemas_ui import UiAntwort
from boerdi.domain import abnahme_chip
from boerdi.domain.write_anzeige import merke_vorschau, vorschau_gekuerzt
from boerdi.domain.write_confirm import remember_pending
from boerdi.domain.zustimmung import is_affirmation
from boerdi.graph import state as state_mod
from boerdi.i18n.bot_text import bot_text
from boerdi.services import write_approval as wa_mod
from boerdi.services import zustimmung_pruefen
from tests._boxen import boxen
from tests._chip import chip_teile as _chip_teile
from tests.test_ablauf_zug import _S
from tests.test_preflight_node import (  # noqa: F401
    _allow_rate,
    _ctx,
    _liegengelassene_abnahme,
    _zug,
)

_WERKZEUG = "wlo_create_content"
_LABEL = bot_text("de", "action.write.confirmChip")
_LANG = "Zeile der Vorschau. " * 300          # 6000 Zeichen — über dem Deckel der Kopie (4000)


def _klick(chip: str, zustand: dict):
    label, aktion, params = _chip_teile(chip)
    return _zug(_ctx(aktion, message=label, session_state=zustand, **params))


def _vom_chip(nachricht: str, zustand: dict) -> state_mod.TurnContext:
    """Ein Text-Zug, den das Widget als Klick auf einen Chip kennzeichnet."""
    ctx = state_mod.TurnContext(req=ChatRequest(
        session_id="bb-1", message=nachricht, environment=Environment(eingabe="chip")))
    ctx.session_state = zustand
    ctx.client_ip = "1.2.3.4"
    return ctx


def _neue_vorschau(zustand: dict, titel: str, text: str | None = None) -> dict:
    neu = merke_vorschau(remember_pending(
        _WERKZEUG, {"title": titel}, "Bz8-_QmZ2kLpWvRt7NbYcE4s", now=time.time()),
        text if text is not None else f"Legt „{titel}“ an")
    zustand["entities"]["_pending_write"] = neu
    return neu


# ── 1 [MAJOR] Der Chip nur über der ganzen Vorschau ──────────────────────────────────────────

def test_die_kopie_der_vorschau_merkt_ob_sie_gekuerzt_ist():
    lang = merke_vorschau({}, _LANG)
    kurz = merke_vorschau({}, "Legt „A“ an")
    assert len(lang["vorschau"]) == 4000 and vorschau_gekuerzt(lang) is True
    assert vorschau_gekuerzt(kurz) is False


def test_ein_merkposten_von_vor_dem_review_gilt_ab_dem_deckel_als_gekuerzt():
    """Ohne das Merkmal (höchstens zehn Minuten nach dem Deploy) entscheidet die Länge — im
    Zweifel gekürzt."""
    assert vorschau_gekuerzt({"vorschau": "x" * 4000}) is True
    assert vorschau_gekuerzt({"vorschau": "x" * 3999}) is False
    assert vorschau_gekuerzt({}) is False


def test_nach_einem_alten_chip_gibt_es_ueber_einer_gekuerzten_kopie_keinen_chip(monkeypatch):
    """DER FALL. Vorschau B ist lang; die Person hat sie nie gesehen (alter Chip von A). Aus der
    gekürzten Kopie darf kein Chip entstehen — sie stimmte sonst einem Plan zu, von dem sie nur
    die ersten 4000 Zeichen kennt."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip_a = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    _neue_vorschau(zustand, "Langer Plan", _LANG)

    out = _klick(chip_a, zustand)

    antwort = out.early_response
    assert schreiben.calls == []
    assert antwort.content == bot_text("de", "write.chipStale")
    assert antwort.quick_replies == [] and boxen(antwort) == []
    assert "_pending_write" not in zustand["entities"], "die Abnahme fällt — wie ohne Kopie"


def test_nach_einem_alten_chip_bleibt_der_chip_ueber_einer_ganzen_vorschau(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip_a = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    b = _neue_vorschau(zustand, "Plan", "Zeile. " * 500)       # 3500 Zeichen, ganz gemerkt

    antwort = _klick(chip_a, zustand).early_response

    assert schreiben.calls == []
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, b)]
    [box] = boxen(antwort)
    assert bot_text("de", "inline.writePreview.gekuerzt") not in box.content


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.asyncio
async def test_unklare_zustimmung_zeigt_eine_gekuerzte_kopie_mit_marke(monkeypatch, lang):
    """Hier hat die Person die ganze Box direkt davor gesehen — der Chip bleibt, die erneut
    gezeigte Kopie sagt aber, dass sie gekürzt ist."""
    async def nichts(*_a, **_k):
        return None

    monkeypatch.setattr(wa_mod, "update_session", nichts)
    monkeypatch.setattr(wa_mod, "save_message", nichts)
    monkeypatch.setattr(wa_mod, "schreiben_erlaubt", lambda: True)
    zustand = {"entities": {}, zustimmung_pruefen.UNKLAR_MERKER: True,
               zustimmung_pruefen.MERKER: False}
    offen = _neue_vorschau(zustand, "Langer Plan", _LANG)
    req = ChatRequest(session_id="bb-1", message="ja, rein damit",
                      environment=Environment(locale=lang))

    antwort = await wa_mod.redeem_write_approval(_S(), req, zustand)

    [box] = boxen(antwort)
    marke = bot_text(lang, "inline.writePreview.gekuerzt")
    assert marke in box.content and box.content.index(marke) > 3900
    assert antwort.quick_replies == [
        abnahme_chip.knopf(bot_text(lang, "action.write.confirmChip"), offen)]
    assert bot_text("de", "inline.writePreview.gekuerzt") != bot_text(
        "en", "inline.writePreview.gekuerzt")


# ── 2 [MINOR] Was ein Chip-Zug ist; was eine glatte Zustimmung ist ───────────────────────────

@pytest.mark.parametrize("nachricht", [
    "ok " + "д" * 3000,                       # beliebiger nichtlateinischer Text hinter „ok“
    "ja",                                     # eine Zustimmung, aber nicht die Beschriftung
    "Ja, so ausführen bitte",
    "",
], ids=["ok-und-kyrillisch", "ja", "beschriftung-und-mehr", "leer"])
def test_ein_chip_zug_traegt_genau_die_beschriftung(nachricht):
    req = ChatRequest(session_id="bb-1", message=nachricht, action=abnahme_chip.AKTION,
                      action_params={"id": "abc"})
    assert wa_mod.chip_kennung(req) is None


@pytest.mark.parametrize("lang", ["de", "en"])
def test_die_beschriftung_jeder_sprache_ist_ein_chip_zug(lang):
    """Ein Sprachwechsel übersetzt den Verlauf nicht nach: der alte Chip trägt die andere
    Beschriftung und bleibt ein Chip."""
    req = ChatRequest(session_id="bb-1", message=bot_text(lang, "action.write.confirmChip"),
                      action=abnahme_chip.AKTION, action_params={"id": "abc"},
                      environment=Environment(locale="de"))
    assert wa_mod.chip_kennung(req) == "abc"


def test_fremder_text_am_chip_zug_laeuft_als_gewoehnliche_nachricht(monkeypatch):
    """„ok“ + 3000 kyrillische Zeichen war eine glatte Zustimmung und damit ein Chip-Zug: der
    Text stand ungeprüft im Verlauf. Jetzt kein Chip — nichts eingelöst, die Abnahme fällt."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]

    out = _zug(_ctx(abnahme_chip.AKTION, message="ok " + "д" * 3000, session_state=zustand,
                    id=offen["id"]))

    assert schreiben.calls == []
    assert out.early_response is None, "kein früher Ausgang — der gewöhnliche Weg prüft den Text"
    assert "_pending_write" not in zustand["entities"]


@pytest.mark.parametrize("text", [
    "ja", "Ja, bitte ausführen", "ja, mach das", "Ja, so ausführen", "JA, SO AUSFÜHREN",
    "Bestätigt.", "Zum Anlegen bitte bestätigen", "ok", "Okay!", "Freigabe erteilt",
    "yes", "Yes, go ahead", "yes please", "confirmed", "ok 👍", "ja!!! ✅", "Ja — bitte",
    "„Ja“", "ja…",
])
def test_glatte_zustimmungen_bleiben_es(text):
    assert is_affirmation(text) is True


@pytest.mark.parametrize("text", [
    "ok нет не надо",                         # „ok nein, nicht nötig“
    "不 ok",                                   # „nicht ok“
    "ja لا",                                   # „ja nein“
    "ok όχι",
    "yes pas ça",                             # ç gehört zu keinem Wort der Listen
    "ja, génial",
    "ok " + "д" * 3000,
    "да",                                     # auch ein „ja“ in anderer Schrift ist nicht glatt
    "👍", "!!!", "", "ja?",
], ids=["ok-kyrillisch-nein", "chinesisch-nicht-ok", "ja-arabisch-nein", "ok-griechisch-nein",
        "yes-pas-ca", "ja-genial", "ok-und-3000-kyrillisch", "kyrillisch-ja", "daumen",
        "ausrufezeichen", "leer", "frage"])
def test_buchstaben_ausserhalb_der_wortlisten_sind_keine_glatte_zustimmung(text):
    assert is_affirmation(text) is False


def test_ein_getipptes_ok_mit_fremdem_nein_loest_nicht_ohne_urteil_ein(monkeypatch):
    """„ok нет не надо“ zählte als glattes Ja und führte die offene Änderung aus. Jetzt urteilt
    das Modell wie über jeden freien Text — hier sagt es Nein."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    gefragt: list[str] = []

    async def modell(nachricht, _werkzeug):
        gefragt.append(nachricht)
        return False

    monkeypatch.setattr(zustimmung_pruefen, "_llm_urteil", modell)

    _zug(_ctx(None, message="ok нет не надо", session_state=zustand))

    assert schreiben.calls == [] and gefragt == ["ok нет не надо"]
    assert "_pending_write" not in zustand["entities"]


# ── 3 [MINOR] Derselbe Klick, noch einmal übertragen ─────────────────────────────────────────

@pytest.mark.parametrize("lang", ["de", "en"])
def test_derselbe_klick_noch_einmal_heisst_schon_verarbeitet(monkeypatch, lang):
    """Bricht der Strom vor ``connected``, sendet das Widget den Zug noch einmal. Die erste
    Übertragung kann ausgeführt haben — „mit diesem Klick wurde nichts ausgeführt“ wäre falsch."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    label = bot_text(lang, "action.write.confirmChip")
    chip = abnahme_chip.knopf(label, offen)

    def klick():
        _label, aktion, params = _chip_teile(chip)
        return _zug(_ctx(aktion, message=label, session_state=zustand, locale=lang, **params))

    klick()
    antwort = klick().early_response

    assert len(schreiben.calls) == 1, "nichts wird zweimal ausgeführt"
    assert antwort.content == bot_text(lang, "write.chipDone")
    assert antwort.content != bot_text(lang, "write.chipStale")
    assert antwort.quick_replies == []
    assert antwort.debug.entities["reason"] == "chip_verarbeitet"
    assert bot_text("de", "write.chipDone") != bot_text("en", "write.chipDone")


def test_die_gemerkte_kennung_traegt_weder_schluessel_noch_angaben(monkeypatch):
    _schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    kennung, schluessel = offen["id"], offen["token"]

    _klick(abnahme_chip.knopf(_LABEL, offen), zustand)

    zuletzt = zustand["entities"][wa_mod.ZULETZT]
    assert set(zuletzt) == {"id", "at"} and zuletzt["id"] == kennung
    assert schluessel not in str(zuletzt)
    assert wa_mod.ZULETZT.startswith("_"), "Unterstrich-Schlüssel gehen nie in einen Prompt"


def test_ein_anderer_alter_chip_heisst_weiter_gilt_nicht_mehr(monkeypatch):
    _schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    _klick(abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"]), zustand)

    out = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand, id="x" * 16))

    assert out.early_response.content == bot_text("de", "write.chipStale")


def test_nach_der_frist_ist_die_gemerkte_kennung_vergessen(monkeypatch):
    _schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    _klick(chip, zustand)
    zustand["entities"][wa_mod.ZULETZT]["at"] -= 3600

    assert _klick(chip, zustand).early_response.content == bot_text("de", "write.chipStale")


def test_derselbe_klick_noch_einmal_waehrend_eine_neue_vorschau_offen_ist(monkeypatch):
    """Die erste Übertragung hat A ausgeführt, danach entstand B (etwa der nächste Schritt eines
    Ablaufs). Die zweite Übertragung von A's Chip: „schon verarbeitet“, B steht mit Chip darunter
    — und nichts von „nichts ausgeführt“."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    chip_a = abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"])
    _klick(chip_a, zustand)
    b = _neue_vorschau(zustand, "Arbeitsblatt Optik")

    antwort = _klick(chip_a, zustand).early_response

    assert len(schreiben.calls) == 1
    assert antwort.content == (bot_text("de", "write.chipDone") + " "
                               + bot_text("de", "write.chipDoneOpen"))
    assert antwort.quick_replies == [abnahme_chip.knopf(_LABEL, b)]
    assert "Arbeitsblatt Optik" in boxen(antwort)[0].content


# ── 4 [MINOR] Eine Kennung ist kurzer ASCII-Text ─────────────────────────────────────────────

@pytest.mark.parametrize("wert", ["\ud800", "abc\udfff", "kennüng", "", "x" * 65, 7, None, ["a"]])
def test_nur_kurzer_ascii_text_ist_eine_kennung(wert):
    assert abnahme_chip.kennung(abnahme_chip.AKTION, {"id": wert}) == ""


def test_ein_einzelnes_surrogat_in_der_kennung_ist_kein_fehler(monkeypatch):
    """``"\\ud800".encode()`` wirft — bisher in ``setup``, also HTTP 500."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    merke_vorschau(zustand["entities"]["_pending_write"], "Legt „Arbeitsblatt“ an")

    out = _zug(_ctx(abnahme_chip.AKTION, message=_LABEL, session_state=zustand, id="\ud800"))

    assert schreiben.calls == []
    assert out.early_response.content == bot_text("de", "write.chipStaleCurrent")
    assert abnahme_chip.passt("\ud800", {"id": "abc"}) is False


# ── 5 [MINOR] Per Chip gesendeter Text ist nie eine Zustimmung ───────────────────────────────

@pytest.mark.parametrize("text", ["Ja, bitte", "Okay", "Ja, so ausführen", "Yes, go ahead"])
def test_text_per_chip_loest_die_offene_abnahme_nicht_ein(monkeypatch, text):
    """Ein Text-Chip einer ÄLTEREN Blase („Ja, bitte“, „Okay“) ging als gewöhnlicher Text und
    löste ein, was gerade offen war. Entscheid: nur der gebundene Chip und getippter Text
    bestätigen."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    assert is_affirmation(text), "sonst prüfte der Test nichts"

    out = _zug(_vom_chip(text, zustand))

    assert schreiben.calls == []
    assert "_pending_write" not in zustand["entities"], "verworfen wie nach jedem Knopf"
    assert out.early_response is None
    assert out.session_state[zustimmung_pruefen.MERKER] is False


def test_derselbe_text_getippt_loest_weiter_ein(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)

    _zug(_ctx(None, message="Ja, bitte", session_state=zustand))

    assert len(schreiben.calls) == 1


def test_text_per_chip_fragt_kein_modell(monkeypatch):
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)

    async def modell(*_a, **_k):
        raise AssertionError("ein Chip-Text wird nicht beurteilt")

    monkeypatch.setattr(zustimmung_pruefen, "_llm_urteil", modell)

    _zug(_vom_chip("Ja, rein damit", zustand))

    assert schreiben.calls == []


@pytest.mark.asyncio
async def test_einloesen_prueft_die_herkunft_selbst(monkeypatch):
    """Ohne ``setup`` davor (kein Urteil im Zustand): die Erlaubnisliste läse den Chip-Text als
    Ja."""
    gerufen: list = []

    async def mcp(tool, args, **_k):
        gerufen.append(tool)
        raise AssertionError("nicht einlösen")

    async def nichts(*_a, **_k):
        return None

    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", mcp)
    monkeypatch.setattr(wa_mod, "update_session", nichts)
    monkeypatch.setattr(wa_mod, "save_message", nichts)
    monkeypatch.setattr(wa_mod, "schreiben_erlaubt", lambda: True)
    zustand = {"entities": {"_pending_write": remember_pending(
        _WERKZEUG, {"title": "A"}, "Ax9-_QmZ2kLpWvRt7NbYcE4s", now=time.time())}}

    assert await wa_mod.redeem_write_approval(_S(), _vom_chip("Ja, bitte", zustand).req,
                                              zustand) is None
    assert gerufen == []


def test_der_gebundene_chip_loest_auch_mit_dem_merkmal_ein(monkeypatch):
    """Das Widget kennzeichnet JEDEN Chip-Klick — der Bestätigungs-Chip bleibt der eine, der
    bestätigt."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    label, aktion, params = _chip_teile(
        abnahme_chip.knopf(_LABEL, zustand["entities"]["_pending_write"]))
    ctx = state_mod.TurnContext(req=ChatRequest(
        session_id="bb-1", message=label, action=aktion, action_params=params,
        environment=Environment(eingabe="chip")))
    ctx.session_state, ctx.client_ip = zustand, "1.2.3.4"

    _zug(ctx)

    assert len(schreiben.calls) == 1


def test_das_merkmal_ist_kurz_und_fehlt_ab_werk():
    assert Environment().eingabe is None
    with pytest.raises(ValueError):
        Environment(eingabe="x" * 17)


# ── 6 [NIT] Ein Chip neben einer Modul-Antwort ───────────────────────────────────────────────

def test_ein_chip_neben_einer_modul_antwort_ist_nirgends_ein_chip_zug():
    req = ChatRequest(session_id="bb-1", message=_LABEL, action=abnahme_chip.AKTION,
                      action_params={"id": "abc"},
                      ui_antwort=UiAntwort(block_id="block0001", daten={"wahl": "ja"}))
    assert wa_mod.chip_kennung(req) is None


def test_ein_chip_neben_einer_modul_antwort_endet_nicht_als_chip_zug(monkeypatch):
    """``setup`` überging den Chip neben einer Modul-Antwort, der Vorlauf beendete den Zug
    trotzdem als Chip-Zug („gilt nicht mehr“)."""
    schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
    offen = zustand["entities"]["_pending_write"]
    ctx = state_mod.TurnContext(req=ChatRequest(
        session_id="bb-1", message=_LABEL, action=abnahme_chip.AKTION,
        action_params={"id": offen["id"]},
        ui_antwort=UiAntwort(block_id="block0001", daten={"wahl": "ja"})))
    ctx.session_state, ctx.client_ip = zustand, "1.2.3.4"

    out = _zug(ctx)

    assert schreiben.calls == []
    assert out.early_response is None
    assert "_pending_write" not in zustand["entities"]


# ── Dazu: der Fingerabdruck-Weg der Werkzeug-Schleife ────────────────────────────────────────

@pytest.mark.parametrize(("nachricht", "eingesetzt"), [
    ("Benenne die Sammlung bitte um", False),
    ("Ja, so ausführen", True),                # Gegenprobe: nach einem Ja wie bisher
])
def test_der_fingerabdruck_weg_setzt_den_schluessel_nur_nach_einem_ja_ein(
        monkeypatch, nachricht, eingesetzt):
    """Vorbestehend, dieselbe Klasse: stimmten Werkzeug und Angaben mit dem offenen Vorgang
    überein, setzte die Werkzeug-Schleife den Schlüssel ein — ohne nach der Zustimmung zu fragen.
    Im Graphen verwirft ``setup`` den Vorgang vorher; diese Wache gilt jedem anderen Weg."""
    import json

    from tests.test_tool_loop import _OutcomeFake, _resp_text, _resp_tools, _run_loop

    tool, angaben = "wlo_rename_collection", {"nodeId": "c-1", "title": "Optik"}
    merk = remember_pending(tool, angaben, "Schluessel-0123456789abcd", now=time.time(),
                            caller="")
    del merk["args"]                           # nur der Fingerabdruck-Weg kann einlösen
    mcp = _OutcomeFake()
    # Bestätigungs-Review (Befund 4): die Schleife liest das gespeicherte Urteil des Zugs —
    # hier gesetzt wie in ``setup`` (``discard_stale_approval``), ohne Modell: die Erlaubnisliste
    zustand = {"turn_count": 3, "entities": {"_pending_write": merk},
               zustimmung_pruefen.MERKER: is_affirmation(nachricht)}
    _run_loop(monkeypatch, [_resp_tools([("c1", tool, json.dumps(angaben))]), _resp_text("ok")],
              outcome=mcp, session_state=zustand,
              message=nachricht, messages=[{"role": "system", "content": "sys"},
                                           {"role": "user", "content": nachricht}])

    [(name, args)] = mcp.calls
    assert name == tool and ("confirmToken" in args) is eingesetzt
