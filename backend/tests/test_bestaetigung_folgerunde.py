"""Folgerunde zum Bestätigungs-Review (Plan 2026-11-20, §24): 0 CRITICAL, 1 MAJOR, 1 MINOR, 5 NIT.

1. [MAJOR] Der Schutz vor altem Schnellantwort-Text alterte weg, solange die Abnahme offen
   blieb. Jetzt hängt die Menge der Abdrücke an der offenen Abnahme und wächst nur.
2. [MINOR] Tests mit getrenntem Datenbank-Stand; das Urteil aus ``setup`` bis in die
   Werkzeug-Schleife; ``NUR_KNOPF`` nach der Frist und bei fremdem Aufrufer; ``_als_text`` gegen
   die Fälle des Widgets.
3.–7. [NIT] Smiley und griechisches Fragezeichen; Ziffern außerhalb von ASCII; eigener Satz ohne
   gemerkte Vorschau; ein Chip-Zug mit Tour- oder Seiten-Signal; Sperrfrist nie 0, tiefe
   Verschachtelung im Chip.
a) Die Freigabe eines Auftrags (Start eines schreibenden Flows) gilt nicht mit ``from_host``,
   Tour- oder Seiten-Signal. b) Die Fehlerblase merkt ihren Text-Chip.
"""
# ruff: noqa: F811 — importierte Fixtures

from __future__ import annotations

import asyncio
import copy
import json
import time

import pytest

from boerdi.api.schemas import ChatRequest, ChatResponse, Environment
from boerdi.domain import abnahme_chip
from boerdi.domain.write_anzeige import merke_vorschau
from boerdi.domain.write_confirm import remember_pending
from boerdi.domain.zustimmung import hat_veto, is_affirmation
from boerdi.graph import state as state_mod
from boerdi.graph.nodes import preflight as pf_mod
from boerdi.graph.nodes import setup as setup_mod
from boerdi.graph.nodes.preflight import preflight
from boerdi.graph.nodes.setup import setup
from boerdi.i18n.bot_text import bot_text
from boerdi.services import db_sessions, zustimmung_pruefen
from boerdi.services import schnellantwort_merker as qr_merker
from boerdi.services import write_approval as wa_mod
from boerdi.services.ablauf import auftrag_freigabe, auftrag_freigabe_zug
from boerdi.services.rate_limits import RateVerdict
from tests._chip import chip_teile
from tests.test_ablauf_auftrag import (  # noqa: F401  (Fixtures)
    _starte,
    freigeschaltet,
    im_zug,
)
from tests.test_ablauf_zug import _S
from tests.test_chat_endpoint import client  # noqa: F401  (Fixture)
from tests.test_paket_k_mcp_starter import GESTARTET, TOKEN
from tests.test_paket_k_zug import ueber_mcp  # noqa: F401  (Fixture)
from tests.test_paket_n4_freigabe import (  # noqa: F401  (Fixture ``n4``)
    FREI,
    _antworten,
    _bestaetigungen,
    _box,
    n4,
)
from tests.test_paket_n4_vorschau import _vorschau
from tests.test_preflight_node import (  # noqa: F401
    _SESSION,
    _allow_rate,
    _liegengelassene_abnahme,
    _Spy,
)

_SID = "bb-1"
_LABEL = bot_text("de", "action.write.confirmChip")
_VORSCHAU_TEXT = "Vorschau: legt „Arbeitsblatt Bruchrechnung“ an."


# ── Ein Zug mit GETRENNTEM Datenbank-Stand ────────────────────────────────────────────────────

class _Welt:
    """``setup`` → Vorlauf → Zugende (``festhalten``), wie ``api/chat`` es fährt.

    Anders als die Attrappe in ``tests/test_preflight_node.py`` (dort bekommt ``setup`` immer
    dasselbe ``entities``-Objekt) hat diese Welt einen eigenen Datenbank-Stand: geladen wird eine
    Kopie, geschrieben nur über ``update_session``. „Nur im Speicher“ und „in der Datenbank“ sind
    damit zwei verschiedene Dinge."""

    def __init__(self, monkeypatch, *, chips_davor: list[str] | None = None):
        self.schreiben, zustand = _liegengelassene_abnahme(monkeypatch)
        self.db: dict = copy.deepcopy(zustand["entities"])
        self.db["_pending_write"] = merke_vorschau(self.db["_pending_write"], _VORSCHAU_TEXT)
        self.kennung = self.db["_pending_write"]["id"]
        self.schreibzugriffe = 0

        async def laden(*_a, **_k):
            return {"persona_id": "P-AND", "entities": copy.deepcopy(self.db)}

        async def frisch(*_a, **_k):
            return copy.deepcopy(self.db)

        async def speichern(_session, _sid, **felder):
            self.schreibzugriffe += 1
            if "entities" in felder:
                self.db = copy.deepcopy(felder["entities"])

        monkeypatch.setattr(setup_mod, "get_or_create_session", laden)
        for modul in (setup_mod, wa_mod, qr_merker):
            monkeypatch.setattr(modul, "update_session", speichern)
        monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", frisch)
        if chips_davor is not None:
            # eine Antwort VOR der Vorschau bot diese Text-Chips an …
            vorschau = self.db.pop("_pending_write")
            qr_merker.merken(self.db, chips_davor)
            # … dann kam die Antwort mit der Vorschau (nur ihr Knopf darunter)
            self.db["_pending_write"] = vorschau
            self.zugende(ChatResponse(session_id=_SID, content="Bitte prüfen.",
                                      quick_replies=[abnahme_chip.knopf(_LABEL, vorschau)]))

    def zugende(self, antwort: ChatResponse, zustand: dict | None = None) -> None:
        """Was ``api/chat`` nach jedem Zug tut: die Schnellantworten der Antwort merken."""
        im_zug = zustand if zustand is not None else {"entities": copy.deepcopy(self.db)}
        asyncio.run(qr_merker.festhalten(_S(), _SID, {"response": antwort,
                                                      "session_state": im_zug}))

    def zug(self, nachricht: str, *, endet_nach_setup: bool = False,
            **mehr) -> state_mod.TurnContext:
        """``endet_nach_setup``: ein Knoten zwischen ``setup`` und Vorlauf beantwortet den Zug
        selbst (Tour, Kontext-Gruß) — der Vorlauf läuft dann nicht."""
        ctx = state_mod.TurnContext(req=ChatRequest(
            session_id=_SID, message=nachricht, **{"environment": Environment(), **mehr}))
        ctx.client_ip = "1.2.3.4"
        ctx = asyncio.run(setup(ctx, _SESSION, peer_ip="1.2.3.4"))
        if endet_nach_setup:
            ctx.early_response = ChatResponse(session_id=_SID, content="Schritt der Tour")
        else:
            ctx = asyncio.run(preflight(ctx, _SESSION))
        if ctx.early_response is not None:
            self.zugende(ctx.early_response, ctx.session_state)
        return ctx

    def klick(self, chip: str) -> state_mod.TurnContext:
        label, aktion, params = chip_teile(chip)
        return self.zug(label, action=aktion, action_params=params)

    @property
    def offen(self) -> dict | None:
        return self.db.get("_pending_write")


def _grund(ctx: state_mod.TurnContext) -> str | None:
    antwort = ctx.early_response
    return antwort.debug.entities.get("reason") if antwort is not None and antwort.debug else None


def _kein_modell(monkeypatch) -> None:
    async def modell(*_a, **_k):
        raise AssertionError("über diesen Zug urteilt kein Modell")

    monkeypatch.setattr(zustimmung_pruefen, "_llm_urteil", modell)


# ── 1 [MAJOR] Die Abdrücke hängen an der offenen Abnahme und wachsen nur ──────────────────────

def test_m1_ja_ja_okay_loest_nie_ein(monkeypatch):
    """DER FALL des Prüfers. Eine Antwort vor der Vorschau bot „Ja“ und „Okay“ an. Ohne Merkmal
    gesendet: „Ja“ → Knopf bitte, „Ja“ → Knopf bitte, „Okay“ → EINGELÖST. Das Auffrischen hielt
    nur den einen Abdruck; jeder überdauerte Zug schob die anderen aus dem Fenster."""
    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])
    _kein_modell(monkeypatch)

    gruende = [_grund(welt.zug(text)) for text in ("Ja", "Ja", "Okay", "Okay", "Ja")]

    assert gruende == ["nur_knopf"] * 5
    assert welt.schreiben.calls == []
    assert welt.offen["id"] == welt.kennung, "die Abnahme ist noch offen"


def test_m1_zweimal_unklar_dann_ein_alter_chip_loest_nie_ein(monkeypatch):
    """Dasselbe nach zwei Zügen, in denen das Modell kein Urteil geben konnte (Last): die Abnahme
    bleibt, das Fenster altert — der alte Chip zählte danach als getippt."""
    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])

    async def ohne_urteil(*_a, **_k):
        return None

    monkeypatch.setattr(zustimmung_pruefen, "_llm_urteil", ohne_urteil)
    for _ in range(2):
        assert _grund(welt.zug("ja, rein damit")) == "zustimmung_unklar"

    assert _grund(welt.zug("Okay")) == "nur_knopf"
    assert _grund(welt.zug("Ja")) == "nur_knopf"
    assert welt.schreiben.calls == []


def test_m1_viele_zuege_mit_neuen_chips_dann_ein_chip_von_vor_der_vorschau(monkeypatch):
    """Die Menge wächst nur: auch nach vielen sichtbaren Antworten mit je neuen Chips (die Abnahme
    blieb offen) zählt ein Chip der Antwort VOR der Vorschau als Klick — und jeder seither."""
    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])
    _kein_modell(monkeypatch)
    for nr in range(8):
        welt.zugende(ChatResponse(session_id=_SID, content=f"Antwort {nr}",
                                  quick_replies=[f"Passt {nr}", f"Mehr zu {nr}"]))

    for text in ("Okay", "Ja"):
        assert _grund(welt.zug(text)) == "nur_knopf"
    assert welt.schreiben.calls == []
    assert qr_merker.war_schnellantwort(welt.db, "Mehr zu 0") is True, "seit der Vorschau gezeigt"
    assert qr_merker.war_schnellantwort(welt.db, "Mehr zu 9") is False


def test_m1_der_gebundene_knopf_loest_danach_weiter_ein(monkeypatch):
    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])
    _kein_modell(monkeypatch)
    antwort = welt.zug("Okay").early_response

    ende = welt.klick(antwort.quick_replies[0])

    assert _grund(ende) == "eingeloest" and len(welt.schreiben.calls) == 1
    assert welt.offen is None, "mit der Abnahme ist auch ihre Menge weg"


def test_m1_getipptes_ok_das_nie_angeboten_wurde_loest_weiter_ein(monkeypatch):
    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])
    welt.zug("Ja")

    ende = welt.zug("ok")

    assert _grund(ende) == "eingeloest" and len(welt.schreiben.calls) == 1


def test_m1_die_menge_steht_in_der_datenbank_an_der_abnahme(monkeypatch):
    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])

    gemerkt = welt.offen[qr_merker.AN_ABNAHME]

    assert len(gemerkt) == 2 and all(len(a) == 16 for a in gemerkt), "Abdrücke, kein Text"
    assert "Okay" not in json.dumps(welt.db)
    # das Fenster darf danach altern — die Menge bleibt
    for _ in range(4):
        welt.zugende(ChatResponse(session_id=_SID, content="x", quick_replies=["Neu"]))
    assert set(gemerkt) <= set(welt.offen[qr_merker.AN_ABNAHME])


def test_m1_ohne_offene_abnahme_bleibt_es_beim_fenster():
    """Keine Abnahme, keine Menge: das Fenster der letzten drei Antworten wie bisher."""
    entities: dict = {}
    for nr in range(5):
        qr_merker.merken(entities, [f"Chip {nr}"])
    assert set(entities) == {qr_merker.SCHLUESSEL}
    assert qr_merker.war_schnellantwort(entities, "Chip 1") is False


def test_m1_der_erste_schnappschuss_entsteht_auch_ohne_text_chips_an_der_vorschau(monkeypatch):
    """Die Antwort mit der Vorschau trägt meist nur ihren Knopf (einen Aktions-Chip). Das Merken
    läuft trotzdem (im Zug steht noch Gemerktes) — und nimmt das Fenster an die Abnahme, bevor
    es altert."""
    welt = _Welt(monkeypatch)
    vorschau = welt.db.pop("_pending_write")
    qr_merker.merken(welt.db, ["Ja, bitte"])
    welt.db["_pending_write"] = vorschau
    vorher = welt.schreibzugriffe

    welt.zugende(ChatResponse(session_id=_SID, content="Bitte prüfen.",
                              quick_replies=[abnahme_chip.knopf(_LABEL, vorschau)]))

    assert welt.schreibzugriffe == vorher + 1
    assert len(welt.offen[qr_merker.AN_ABNAHME]) == 1
    assert len(welt.db[qr_merker.SCHLUESSEL]) == 2, "das Fenster ist um eine Antwort gealtert"


def test_m1_scheitert_ein_merken_holt_das_naechste_das_fenster_noch_ganz(monkeypatch):
    """Altern und Binden sind EIN Schreiben. Fällt das Merken an der Vorschau aus (Sperre, Fehler),
    ist auch nichts gealtert — das nächste nimmt das ganze Fenster an die Abnahme."""
    welt = _Welt(monkeypatch)
    vorschau = welt.db.pop("_pending_write")
    qr_merker.merken(welt.db, ["Ja, bitte"])
    welt.db["_pending_write"] = vorschau
    knopf = ChatResponse(session_id=_SID, content="Bitte prüfen.",
                         quick_replies=[abnahme_chip.knopf(_LABEL, vorschau)])
    heil = qr_merker.sitzung_entities_frisch

    async def kaputt(*_a, **_k):
        raise RuntimeError("Sperre nicht bekommen")

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", kaputt)
    welt.zugende(knopf)
    assert qr_merker.AN_ABNAHME not in welt.offen and len(welt.db[qr_merker.SCHLUESSEL]) == 1

    monkeypatch.setattr(qr_merker, "sitzung_entities_frisch", heil)
    welt.zugende(knopf)
    assert qr_merker.war_schnellantwort({"_pending_write": welt.offen}, "Ja, bitte") is True


def test_m1_ueber_dem_deckel_bestaetigt_kein_getippter_text_mehr(monkeypatch):
    """Geschlossen scheiternd: passt nicht mehr alles in die Menge, gilt JEDER Text ohne Merkmal
    als möglicher Klick — die glatte Zustimmung bekommt „bitte den Knopf“."""
    welt = _Welt(monkeypatch, chips_davor=["Ja"])
    _kein_modell(monkeypatch)
    for nr in range(qr_merker.JE_ABNAHME // 40 + 1):
        welt.zugende(ChatResponse(session_id=_SID, content="x",
                                  quick_replies=[f"Chip {nr}-{i}" for i in range(40)]))
    assert welt.offen[qr_merker.ABNAHME_VOLL] is True
    assert len(welt.offen[qr_merker.AN_ABNAHME]) == qr_merker.JE_ABNAHME

    ende = welt.zug("ok")                      # nie angeboten — sonst eine glatte Zustimmung

    assert _grund(ende) == "nur_knopf" and welt.schreiben.calls == []
    welt.klick(ende.early_response.quick_replies[0])
    assert len(welt.schreiben.calls) == 1, "der Knopf bestätigt weiter"


def test_m1_nach_einer_erneuerten_vorschau_gilt_die_menge_weiter(monkeypatch):
    """Der Schlüssel war abgelaufen, dieselben Angaben werden neu vorgelegt: eine neue Abnahme
    für dieselbe Sache — sie erbt die Menge der alten."""
    from boerdi.services.mcp.client import McpAntwort

    welt = _Welt(monkeypatch, chips_davor=["Ja", "Okay"])
    _kein_modell(monkeypatch)
    for _ in range(3):
        welt.zug("Ja")                          # das Fenster ist danach leer gealtert
    antworten = [
        McpAntwort("MCP error [confirm_expired]: abgelaufen", "tool", "confirm_expired",
                   {"code": "confirm_expired"}),
        McpAntwort("Vorschau … mit confirmToken: Bz8-_QmZ2kLpWvRt7NbYcE4s wiederholen.", ""),
    ]

    async def mcp(*_a, **_k):
        return antworten.pop(0)

    monkeypatch.setattr(wa_mod, "call_mcp_tool_antwort", mcp)
    monkeypatch.setattr(wa_mod, "nimm_bestaetigung", lambda *_a: None)
    erneuert = welt.klick(abnahme_chip.knopf(_LABEL, welt.offen))
    assert _grund(erneuert) == "confirm_renewed" and welt.offen["id"] != welt.kennung

    assert _grund(welt.zug("Okay")) == "nur_knopf"


# ── 2 [MINOR] Getrennter Datenbank-Stand: früher Ausgang nach ``NUR_KNOPF`` ───────────────────

def test_m2_nur_knopf_mit_drosselung_verliert_die_abnahme_wirklich(monkeypatch):
    """``NUR_KNOPF`` hält die Abnahme nur im Speicher, bis die Vorschau wirklich wieder gezeigt
    wird. Endet der Zug vorher (Drosselung), steht sie nicht mehr in der Datenbank — ein späteres
    „ok“ zu etwas anderem löst nichts ein."""
    welt = _Welt(monkeypatch, chips_davor=["Ja"])
    _kein_modell(monkeypatch)
    monkeypatch.setattr(pf_mod, "check_rate_limit", _Spy(
        RateVerdict(allowed=False, reason="session", blocked_message="Moment bitte")))

    gebremst = welt.zug("Ja")

    assert gebremst.early_response.content == "Moment bitte"
    assert "_pending_write" in gebremst.session_state["entities"], "im Speicher des Zugs noch da"
    assert welt.offen is None, "in der Datenbank nicht mehr"
    monkeypatch.setattr(pf_mod, "check_rate_limit", _Spy(RateVerdict(allowed=True)))
    assert welt.zug("ok").early_response is None and welt.schreiben.calls == []


def test_m2_nur_knopf_und_die_tour_antwortet_verliert_die_abnahme_wirklich(monkeypatch):
    """Dasselbe, wenn ein Knoten vor dem Vorlauf den Zug beantwortet (die Tour im Gruppen-Schritt,
    der Kontext-Gruß): ``setup`` hat die Abnahme aus der Datenbank genommen, niemand schreibt sie
    zurück."""
    welt = _Welt(monkeypatch, chips_davor=["Ja"])
    _kein_modell(monkeypatch)

    tour = welt.zug("Ja", endet_nach_setup=True)

    assert tour.session_state[zustimmung_pruefen.NUR_KNOPF_MERKER] is True
    assert "_pending_write" in tour.session_state["entities"] and welt.offen is None
    assert welt.zug("ok").early_response is None and welt.schreiben.calls == []


def test_m2_nur_knopf_mit_gezeigter_vorschau_schreibt_die_abnahme_zurueck(monkeypatch):
    """Gegenprobe: wird die Vorschau gezeigt, steht die Abnahme wieder in der Datenbank — samt
    ihrer Menge."""
    welt = _Welt(monkeypatch, chips_davor=["Ja"])
    _kein_modell(monkeypatch)

    welt.zug("Ja")

    assert welt.offen["id"] == welt.kennung and len(welt.offen[qr_merker.AN_ABNAHME]) == 1


def test_m2_nur_knopf_nach_der_frist_zeigt_keinen_knopf(monkeypatch):
    """Die Abnahme ist abgelaufen: kein Knopf, der nichts mehr einlösen könnte — sie fällt, auch
    in der Datenbank, und der Zug läuft gewöhnlich weiter."""
    welt = _Welt(monkeypatch, chips_davor=["Ja"])
    _kein_modell(monkeypatch)
    welt.db["_pending_write"]["minted_at"] = time.time() - 3600

    ende = welt.zug("Ja")

    assert ende.early_response is None and welt.offen is None
    assert ende.session_state[zustimmung_pruefen.MERKER] is False
    assert welt.schreiben.calls == []


def test_m2_nur_knopf_bei_fremdem_aufrufer_bekommt_den_hinweis_zur_anmeldung(monkeypatch):
    """Die Vorschau entstand unter einer anderen Anmeldung: verworfen, und der Zug sagt es — kein
    Knopf für eine Abnahme, die diese Anmeldung nicht einlösen darf."""
    from boerdi.services import abnahme_hinweis

    monkeypatch.setattr(abnahme_hinweis, "save_message", _Spy())
    welt = _Welt(monkeypatch, chips_davor=["Ja"])
    _kein_modell(monkeypatch)
    welt.db["_pending_write"]["caller"] = "p:andere-anmeldung"

    ende = welt.zug("Ja")

    assert ende.early_response.content == bot_text("de", "write.callerChanged")
    assert welt.offen is None and welt.schreiben.calls == []


def test_m2_das_urteil_aus_setup_reicht_bis_in_die_werkzeug_schleife(monkeypatch):
    """Der Fingerabdruck-Weg (Angaben zu groß zum Merken) liest das Urteil, das ``setup`` in den
    Zustand des Zugs schreibt — hier ohne Abkürzung: ``setup``, Vorlauf, dann die Schleife mit
    genau diesem Zustand (``respond`` reicht ``ctx.session_state`` durch)."""
    from tests.test_tool_loop import _OutcomeFake, _resp_text, _resp_tools, _run_loop

    tool, angaben = "wlo_rename_collection", {"nodeId": "c-1", "title": "Optik"}

    def lauf(nachricht: str, chips_davor: list[str], **mehr) -> dict:
        welt = _Welt(monkeypatch, chips_davor=chips_davor)
        merk = remember_pending(tool, angaben, "Schluessel-0123456789abcd", now=time.time())
        del merk["args"]                           # nur der Fingerabdruck-Weg kann einlösen
        welt.db["_pending_write"] = merk
        ctx = welt.zug(nachricht, **mehr)
        assert ctx.early_response is None, "der Vorlauf kann ohne Angaben nicht einlösen"
        mcp = _OutcomeFake()
        _run_loop(monkeypatch,
                  [_resp_tools([("c1", tool, json.dumps(angaben))]), _resp_text("ok")],
                  outcome=mcp, session_state=ctx.session_state, message=nachricht,
                  messages=[{"role": "system", "content": "sys"},
                            {"role": "user", "content": nachricht}])
        [(_name, args)] = mcp.calls
        return args

    assert "confirmToken" in lauf("Ja, so ausführen", [])
    assert "confirmToken" not in lauf("Ja, so ausführen", [], from_host=True)
    assert "confirmToken" not in lauf("Ja, so ausführen", [],
                                      environment=Environment(eingabe="chip"))
    assert "confirmToken" not in lauf("Benenne die Sammlung bitte um", [])


# ── 2 [MINOR] ``_als_text`` gegen die Fälle des Widgets ───────────────────────────────────────

_GUELTIG = '__action__|Sammlung erkunden|browse_collection|{"collection_id":"C1","title":"Optik"}'


@pytest.mark.parametrize(("chip", "text"), [
    # die Fälle aus ``frontend/projects/ui/src/chips/action-qr.spec.ts``: ``None`` heißt, das
    # Widget sendet eine Aktion; sonst sendet es diesen Text
    (_GUELTIG, None),
    ('__action__|L|a|{"title":"A|B"}', None),          # ``|`` im JSON-Teil
    ("__action__|L|a|{kaputt", "L"),
    ("__action__|NurLabel", "NurLabel"),
    ("__action__||browse_collection|{}", "__action__||browse_collection|{}"),
    ("__action__|L||{}", "L"),
    ("__action__|L|a|[1,2]", "L"),
    ("Normale Pille", "Normale Pille"),
    ("__action__|Kaputt|browse_collection|{bad", "Kaputt"),
    # dazu: was Python als JSON nimmt, der Browser nicht
    ('__action__|L|a|{"x": NaN}', "L"),
    ('__action__|L|a|{"x": Infinity}', "L"),
    ('__action__|L|a|{"x": -Infinity}', "L"),
    ('__action__|L|a|{"x": "A|B"', "L"),               # ``|`` im kaputten JSON-Teil
], ids=["gueltig", "pipe-im-json", "json-kaputt", "nur-label", "ohne-label", "ohne-aktion",
        "liste", "text-chip", "kaputt-mit-label", "nan", "infinity", "minus-infinity",
        "pipe-im-kaputten-json"])
def test_m2_als_text_wie_das_widget(chip, text):
    assert qr_merker._als_text(chip) == text


def test_n7_ein_tief_verschachtelter_chip_haelt_das_merken_nicht_auf():
    """``json.loads`` wirft bei tiefer Verschachtelung ``RecursionError`` (kein ``ValueError``) —
    bis hier fiel damit das Merken der GANZEN Antwort aus."""
    tief = "__action__|Ja, bitte|foo|" + "[" * 100_000
    entities: dict = {}

    assert qr_merker.merken(entities, [tief, "Okay"]) is True

    assert qr_merker.war_schnellantwort(entities, "Ja, bitte") is True
    assert qr_merker.war_schnellantwort(entities, "Okay") is True


# ── 3 [NIT] Smiley und griechisches Fragezeichen ──────────────────────────────────────────────

_GRIECHISCH_FRAGE = chr(0x37E)        # sieht aus wie „;“, ist ein Fragezeichen


@pytest.mark.parametrize("text", ["ja :(", "ok ):", "ja ;(", "ja :-(", "ja :)", "ok (:", "ja ;-)"])
def test_n3_ein_smiley_ist_keine_glatte_zustimmung(text):
    """„:“ oder „;“ an einer Klammer ist ein Gesicht — was es sagt, weiß die Liste nicht."""
    assert is_affirmation(text) is False
    assert hat_veto(text) is False


@pytest.mark.parametrize("text", ["ok" + _GRIECHISCH_FRAGE, "ja " + _GRIECHISCH_FRAGE,
                                  "Freigabe" + _GRIECHISCH_FRAGE])
def test_n3_das_griechische_fragezeichen_ist_ein_fragezeichen(text):
    """Die Normalform macht aus U+037E ein „;“ — „ok;“ wäre glatt, „ok?“ ein Veto."""
    assert is_affirmation(text) is False
    assert hat_veto(text) is True


@pytest.mark.parametrize("text", ["Ja: bitte", "Ja; bitte", "Ja (bitte)", "Ja (bitte).",
                                  "Ja, bitte!", "ok;", "ja - ok"])
def test_n3_doppelpunkt_semikolon_und_klammer_bleiben_sonst_glatt(text):
    assert is_affirmation(text) is True


# ── 4 [NIT] Ziffern außerhalb von ASCII ───────────────────────────────────────────────────────

@pytest.mark.parametrize("text", ["ja ٠", "ja ❶", "ja 〇", "ok ५", "ja ½", "ja Ⅳ"],
                         ids=["arabisch-indisch", "dingbat", "han-null", "devanagari", "bruch",
                              "roemisch"])
def test_n4_ziffern_ausserhalb_von_ascii_sind_keine_glatte_zustimmung(text):
    """Sie verschwanden wie fremde Buchstaben als Trenner — übrig blieb das „ja“."""
    assert is_affirmation(text) is False
    assert hat_veto(text) is False


# ── 5 [NIT] ``nur_knopf`` ohne gemerkte Vorschau ──────────────────────────────────────────────

@pytest.mark.parametrize("sprache", ["de", "en"])
def test_n5_ohne_gemerkte_vorschau_sagt_der_satz_nicht_klick(monkeypatch, sprache):
    """Getippt wurde — „mit diesem Klick wurde nichts ausgeführt“ passt nicht."""
    from boerdi.domain.write_anzeige import VORSCHAU_KOPIE

    welt = _Welt(monkeypatch, chips_davor=["Ja", "Yes"])
    _kein_modell(monkeypatch)
    welt.db["_pending_write"].pop(VORSCHAU_KOPIE)

    ende = welt.zug({"de": "Ja", "en": "Yes"}[sprache], environment=Environment(locale=sprache))

    antwort = ende.early_response
    assert _grund(ende) == "nur_knopf" and antwort.quick_replies == []
    assert antwort.content == bot_text(sprache, "write.confirmNotByText")
    assert antwort.content != bot_text(sprache, "write.chipStale")
    assert {"de": "Klick", "en": "click"}[sprache] not in antwort.content
    assert welt.offen is None
    assert bot_text("de", "write.confirmNotByText") != bot_text("en", "write.confirmNotByText")


# ── 6 [NIT] Ein Chip-Zug trägt weder Tour- noch Seiten-Signal ─────────────────────────────────

@pytest.mark.parametrize(("umgebung", "ist_chip"), [
    ({}, True),
    ({"eingabe": "chip"}, True),                       # das Merkmal des Klicks selbst
    ({"tour_action": "start"}, False),
    ({"tour_action": "irgendwas"}, False),
    ({"page_event": "context_open"}, False),
    ({"page_event": "irgendein_ereignis"}, False),
], ids=["gewoehnlich", "merkmal-chip", "tour-start", "tour-unbekannt", "ping", "ereignis"])
def test_n6_ein_chip_mit_tour_oder_seiten_signal_ist_kein_chip_zug(umgebung, ist_chip):
    req = ChatRequest(session_id=_SID, message=_LABEL, action=abnahme_chip.AKTION,
                      action_params={"id": "abc"}, environment=Environment(**umgebung))
    assert (wa_mod.chip_kennung(req) == "abc") is ist_chip


def test_n6_im_zug_loest_so_ein_chip_nichts_ein(monkeypatch):
    welt = _Welt(monkeypatch)
    _kein_modell(monkeypatch)

    welt.zug(_LABEL, action=abnahme_chip.AKTION, action_params={"id": welt.kennung},
             environment=Environment(tour_action="irgendwas"))

    assert welt.schreiben.calls == [] and welt.offen is None


# ── 7 [NIT] Die Sperrfrist ist nie 0 ──────────────────────────────────────────────────────────

@pytest.mark.parametrize(("frist", "gesetzt"), [(0.0004, "1ms"), (0, "1ms"), (2.0, "2000ms")])
def test_n7_die_sperrfrist_ist_mindestens_eine_millisekunde(frist, gesetzt):
    """``lock_timeout = 0`` hieße in Postgres „ohne Frist“ — das Gegenteil des Gewollten."""
    gesehen: list = []

    class _Sitzung:
        async def execute(self, anweisung):
            gesehen.append(anweisung.compile().params)

        async def get(self, *_a, **_k):
            return None

    asyncio.run(db_sessions.sitzung_entities_frisch(_Sitzung(), _SID, sperr_frist_s=frist))

    [werte] = gesehen
    assert gesetzt in werte.values() and "lock_timeout" in werte.values()


# ── a) Die Freigabe eines Auftrags gilt nicht mit Merkmal der Gastseite ───────────────────────

def _freigeben(state: dict, daten: dict, **mehr):
    anfrage = ChatRequest(session_id="sitzung-0123456789", message="Freigeben", action=FREI,
                          action_params={"ablauf": "lesen", "id": daten["freigabe"]["id"]},
                          **mehr)
    return asyncio.run(auftrag_freigabe_zug.freigeben(_S(), anfrage, state))


@pytest.mark.parametrize("mehr", [
    {"from_host": True},
    {"environment": Environment(tour_action="start")},
    {"environment": Environment(page_event="context_open")},
], ids=["gastseite", "tour-signal", "seiten-ereignis"])
def test_a_die_gastseite_gibt_keinen_auftrag_frei(n4, mehr):
    """Der Start eines schreibenden Flows hängt am Knopf „Freigeben“ der Box. Bis hier nahm der
    Server die Aktion auch aus einem Zug der Gastseite (``from_host``) oder mit Tour- oder
    Seiten-Signal — sie gab anstelle der Person frei."""
    _antworten(n4, _vorschau(["n-1 „A“", "n-2 „B“", "n-3 „C“"]), GESTARTET)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))

    antwort = _freigeben(state, daten, **mehr)

    assert _bestaetigungen(n4) == [] and n4.ablage.auftraege == []
    assert auftrag_freigabe.KEY in state["entities"], "die Freigabe bleibt für die Person"
    assert antwort.content == bot_text("de", "action.ablauf.freigabeNurKnopf")
    # … und der Knopf der Person gibt danach frei
    _freigeben(state, daten)
    assert _bestaetigungen(n4) == [TOKEN]


@pytest.mark.parametrize("mehr", [
    {"from_host": True},
    {"environment": Environment(tour_action="start")},
], ids=["gastseite", "tour-signal"])
def test_a_die_freigabe_mit_merkmal_ueber_den_ganzen_vorlauf(
        n4, monkeypatch, mehr):
    """Drittes Bestätigungs-Review (§25, Befund 5): nicht nur direkt an ``freigeben`` — der
    ganze Vorlauf-Knoten (Drosselung, Verweis, Sicherheitsprüfung, Verteiler). Mit Merkmal der
    Gastseite startet nichts, der Knopf der Person gibt danach frei."""
    async def nichts(*_a, **_k):
        return None

    async def harmlos(*_a, **_k):
        return SafetyDecision(risk_level="low")

    async def erlaubt(*_a, **_k):
        return RateVerdict(allowed=True)

    from boerdi.api.schemas import SafetyDecision

    monkeypatch.setattr(pf_mod, "check_rate_limit", erlaubt)
    for name in ("_log_early_quality", "log_safety_event", "save_message"):
        monkeypatch.setattr(pf_mod, name, nichts)
    monkeypatch.setattr(pf_mod, "assess_safety", harmlos)
    _antworten(n4, _vorschau(["n-1 „A“", "n-2 „B“", "n-3 „C“"]), GESTARTET)
    state: dict = {"entities": {}}
    daten = _box(_starte(state, freigeben=False))

    def vorlauf_zug(**zusatz):
        anfrage = ChatRequest(
            session_id="sitzung-0123456789", message="Freigeben", action=FREI,
            action_params={"ablauf": "lesen", "id": daten["freigabe"]["id"]}, **zusatz)
        ctx = state_mod.TurnContext(req=anfrage)
        ctx.session_state, ctx.client_ip = state, "1.2.3.4"
        return asyncio.run(pf_mod.preflight(ctx, _S())).early_response

    abgewiesen = vorlauf_zug(**mehr)

    assert _bestaetigungen(n4) == [] and n4.ablage.auftraege == []
    assert abgewiesen.content == bot_text("de", "action.ablauf.freigabeNurKnopf")
    assert auftrag_freigabe.KEY in state["entities"]

    vorlauf_zug()
    assert _bestaetigungen(n4) == [TOKEN] and len(n4.ablage.auftraege) == 1


def test_a_der_satz_dazu_steht_in_beiden_sprachen():
    de, en = (bot_text(s, "action.ablauf.freigabeNurKnopf") for s in ("de", "en"))
    assert de and en and de != en


# ── b) Die Fehlerblase merkt ihren Text-Chip ──────────────────────────────────────────────────

def test_b_der_chip_der_fehlerblase_wird_gemerkt(monkeypatch, client):
    """„Nochmal versuchen“ ist ein Text-Chip, die Fehlerblase ging aber am Merken vorbei: aus
    einem Widget ohne Merkmal fragte der Klick bei offener Vorschau das Modell."""
    from tests.test_abschluss_review import _Db
    from tests.test_chat_endpoint import _patch, _post

    db = _Db(monkeypatch, {"thema": "Optik"})
    _patch(monkeypatch, exc=RuntimeError("boom"))

    antwort = _post(client)

    chip = bot_text("de", "error.retryChip")
    assert antwort.json()["quick_replies"] == [chip]
    [geschrieben] = db.geschrieben
    assert qr_merker.war_schnellantwort(geschrieben, chip) is True
