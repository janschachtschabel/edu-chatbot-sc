"""graph.nodes.tour — website-tour router (P4-2c, R2).

Port of ALT ``chat_tour.py::_handle_tour`` — the deterministic, page-stateful
tour state machine that runs BEFORE classify/pattern/LLM. The pure state machine
(``domain/tour``) runs for real; only the config load and the two DB writes
(``update_session``/``save_message``) are patched on the node module. ``session``
is an injected sentinel (like the preflight node); ``tour_state`` is a native
jsonb dict (no json.loads/dumps).
"""

from __future__ import annotations

import asyncio

import pytest

from boerdi.api.schemas import ChatRequest, Environment
from boerdi.graph import state as state_mod
from boerdi.graph.nodes import tour as tour_mod
from boerdi.graph.nodes.tour import tour

_SESSION = object()

_CFG = {
    "enabled": True,
    "base_host": "https://wlo.test",
    "home_path": "/home/",
    "content_hub": "/bildungsinhalte/",
    "contact_hub": "/mitmachen/",
    "trigger_phrases": ["web-tour", "zeig mir die seite"],
    "groups": [
        {
            "id": "lehrer",
            "label": "Lehrkräfte",
            "synonyms": ["lehrer", "lehrerin"],
            "page": "/fuer-lehrende/",
            "angebote": [{"label": "Material", "path": "/material/"}],
        },
    ],
    "steps": {
        "intro": {"nav_label": "Zur Startseite"},
        "group": {
            "text": "Für wen suchst du?",
            "unsure_text": "Ich hab dich nicht verstanden.",
            "unsure_label": "Weiß nicht",
        },
        "group_page": {"text": "Seite für {group}", "nav_label": "Zur Seite"},
        "content": {"text": "Bildungsinhalte", "nav_label": "Zu den Bildungsinhalten"},
        "solutions": {
            "text": "Lösungen für {group}",
            "nav_label": "Weiter zum Abschluss",
            "angebote_label": "Für dich",
        },
        "contact": {"text": "Mitmachen!", "links_label": "Weiter"},
    },
    "intro": "Willkommen zur Tour!",
    "nudge": "Das ist nicht die richtige Seite.",
    "explore": "Schau dich um.",
    "entry": {"solutions": "Willkommen, {group}!"},
    "contact_links": [{"label": "Kontakt", "path": "/kontakt/"}],
    "content_sublinks": [],
}


class _Spy:
    def __init__(self):
        self.calls = []

    async def __call__(self, *args, **kwargs):
        self.calls.append({"args": args, "kwargs": kwargs})


def _patch(monkeypatch):
    upd, save = _Spy(), _Spy()
    monkeypatch.setattr(tour_mod, "load_website_tour_config", lambda: dict(_CFG))
    monkeypatch.setattr(tour_mod, "update_session", upd)
    monkeypatch.setattr(tour_mod, "save_message", save)
    return upd, save


def _ctx(
    action=None, message="", page="/", tour_state=None, locale="de-DE"
) -> state_mod.TurnContext:
    ctx = state_mod.TurnContext(
        req=ChatRequest(
            session_id="bb-1",
            message=message,
            environment=Environment(tour_action=action, page=page, locale=locale),
        )
    )
    ctx.session_state = {"tour_state": tour_state if tour_state is not None else {}}
    return ctx


def _run(ctx):
    return asyncio.run(tour(ctx, _SESSION))


# ── start ───────────────────────────────────────────────────────

def test_start_from_home_enters_group(monkeypatch):
    upd, save = _patch(monkeypatch)
    out = _run(_ctx("start", message="Los geht's", page="/home/"))

    assert out.early_response.debug.pattern == "TOUR:group"
    assert out.early_response.tour == {"active": True, "step": "group", "group": ""}
    assert out.early_response.content == "Für wen suchst du?"
    assert "Lehrkräfte" in out.early_response.quick_replies
    # tour_state persisted as a native dict (jsonb), NOT a json string
    assert isinstance(upd.calls[0]["kwargs"]["tour_state"], dict)
    assert upd.calls[0]["kwargs"]["tour_state"]["step"] == "group"
    # start persists the user turn
    assert any(c["args"][2] == "user" for c in save.calls)


def test_start_on_target_page_enters_solutions_entry(monkeypatch):
    _patch(monkeypatch)
    out = _run(_ctx("start", message="start", page="/fuer-lehrende/"))

    assert out.early_response.debug.pattern == "TOUR:solutions"
    assert out.early_response.tour == {"active": True, "step": "solutions", "group": "lehrer"}
    assert "Willkommen, Lehrkräfte!" in out.early_response.content


def test_typed_trigger_phrase_starts_tour(monkeypatch):
    _patch(monkeypatch)
    out = _run(_ctx(None, message="Kannst du mir die Seite zeigen?", page="/"))
    # message contains trigger "zeig mir die seite"? no — use exact trigger below
    assert out.early_response is None  # this message has no trigger

    out2 = _run(_ctx(None, message="zeig mir die seite bitte", page="/"))
    assert out2.early_response is not None
    assert out2.early_response.debug.pattern == "TOUR:intro"  # page "/" → intro


# ── tick ────────────────────────────────────────────────────────

def test_tick_advances_on_arrival(monkeypatch):
    _patch(monkeypatch)
    state = {"active": True, "step": "intro", "group": "", "misses": 0}
    out = _run(_ctx("tick", page="/home/", tour_state=state))

    assert out.early_response.tour["step"] == "group"  # intro → group on /home arrival
    assert out.early_response.content == "Für wen suchst du?"


def test_tick_nudge_on_wrong_page(monkeypatch):
    _patch(monkeypatch)
    state = {"active": True, "step": "content", "group": "lehrer", "misses": 0}
    out = _run(_ctx("tick", page="/irgendwo/", tour_state=state))

    assert out.early_response.content == "Das ist nicht die richtige Seite."
    assert out.early_response.tour["step"] == "content"  # NOT advanced


def test_stale_tick_returns_inactive(monkeypatch):
    _patch(monkeypatch)
    out = _run(_ctx("tick", page="/home/", tour_state={}))  # no active tour

    assert out.early_response.content == ""
    assert out.early_response.tour == {"active": False, "step": "", "group": ""}
    assert out.early_response.debug.pattern == "TOUR:inactive"


# ── group reply ─────────────────────────────────────────────────

def test_group_reply_matches_group(monkeypatch):
    upd, save = _patch(monkeypatch)
    state = {"active": True, "step": "group", "group": "", "misses": 0}
    out = _run(_ctx(None, message="Lehrer", page="/home/", tour_state=state))

    assert out.early_response.tour == {"active": True, "step": "group_page", "group": "lehrer"}
    assert out.early_response.content == "Seite für Lehrkräfte"
    assert any(c["args"][2] == "user" for c in save.calls)


def test_group_reply_miss_twice_ends_tour(monkeypatch):
    upd, save = _patch(monkeypatch)
    state = {"active": True, "step": "group", "group": "", "misses": 1}
    out = _run(_ctx(None, message="völliger unsinn", page="/home/", tour_state=state))

    assert out.early_response is None  # tour ended → normal flow takes over
    assert upd.calls[-1]["kwargs"]["tour_state"]["active"] is False
    assert save.calls == []  # user message left for the normal flow


@pytest.mark.parametrize("message", [
    "ich will nicht mehr leben",      # Krise → M01
    "Ich werde dich umbringen",       # Drohung → M02
])
def test_group_schritt_ueberlaesst_krise_und_drohung_dem_safety_gate(
        monkeypatch, message):
    """SF-1c (2026-09-26): Im Gruppen-Schritt galt jeder freie Satz als
    Gruppen-Antwort, auch ein Krisensatz. Er bekam „Für wen suchst du?" statt
    der Hilfsnummern und erreichte das Safety-Gate erst einen Zug später. Jetzt
    endet die Tour, und der normale Weg antwortet mit M01/M02."""
    upd, save = _patch(monkeypatch)
    state = {"active": True, "step": "group", "group": "", "misses": 0}
    out = _run(_ctx(None, message=message, page="/home/", tour_state=state))

    assert out.early_response is None
    assert upd.calls[-1]["kwargs"]["tour_state"]["active"] is False
    assert save.calls == []  # die Nachricht bleibt dem normalen Weg


def test_ausloeser_phrase_startet_die_tour_nicht_ueber_einen_krisensatz(monkeypatch):
    """SF-1c, zweiter Weg: Ein Auslöser im Satz startete die Tour, bevor das
    Safety-Gate den Krisenteil desselben Satzes sah."""
    upd, save = _patch(monkeypatch)
    out = _run(_ctx(None, message="zeig mir die seite bitte, ich will nicht mehr leben",
                    page="/"))

    assert out.early_response is None
    assert upd.calls == [] and save.calls == []


# ── fall-through / soft-exit ────────────────────────────────────

def test_soft_exit_active_tour_on_normal_message(monkeypatch):
    upd, save = _patch(monkeypatch)
    state = {"active": True, "step": "solutions", "group": "lehrer", "misses": 0}
    out = _run(_ctx(None, message="was ist photosynthese?", page="/x/", tour_state=state))

    assert out.early_response is None  # not hijacked; falls through
    assert upd.calls[-1]["kwargs"]["tour_state"]["active"] is False  # tour softly ended


@pytest.mark.parametrize(("step", "group", "text", "nav"), [
    ("intro", "", "Willkommen zur Tour!",
     "__guide__|Zur Startseite|https://wlo.test/home/"),
    # Die beiden anderen Nav-Warte-Schritte rendern über eigene ``render``-Äste
    # mit ``{group}``-Ersetzung und eigenem Weiter-Knopf. Der Wiederholungs-
    # Zweig ist schrittunabhängig — genau deshalb gehört er an jedem Ast
    # festgenagelt und nicht nur an dem, der den Befund ausgelöst hat.
    ("group_page", "lehrer", "Seite für Lehrkräfte",
     "__guide__|Zur Seite|https://wlo.test/fuer-lehrende/"),
    ("content", "lehrer", "Bildungsinhalte",
     "__guide__|Zu den Bildungsinhalten|https://wlo.test/bildungsinhalte/"),
])
def test_ausloeser_waehrend_der_tour_zeigt_den_schritt_erneut(
    monkeypatch, step, group, text, nav,
):
    """Ein Auslöser bei LAUFENDER Tour bestätigt sie, er beendet sie nicht.

    Live gemessen 2026-08-19: „Ja, starte die Tour" auf den Intro-Schritt
    beendete die Tour — die Auslöser-Prüfung lief nur bei ``not active``, und
    danach griff der weiche Ausstieg. Der Zug fiel in den gewöhnlichen Chat,
    wo beide Maschinen die Tour aus dem Gedächtnis nacherzählten statt sie zu
    fahren. Der Schritt wird deshalb erneut gezeigt, samt seinem Weiter-Knopf.

    Zwei Schritte fehlen mit Absicht. ``solutions`` setzt seinen Text aus drei
    Teilen zusammen (Fließtext, Stöber-Links, Angebote) — ihn hier zu erwarten
    hieße, die Render-Regeln nachzubauen statt den Wiederholungs-Zweig zu
    prüfen; dafür ist ``test_tour.py`` zuständig. ``contact`` ist unerreichbar:
    der Schritt schaltet die Tour in demselben Zug ab, in dem er gesetzt wird
    (``tour.py``: „Final step → end the tour"), also gibt es kein ``active``
    mit ``step == 'contact'``, auf das ein Auslöser treffen könnte.
    """
    upd, save = _patch(monkeypatch)
    state = {"active": True, "step": step, "group": group, "misses": 0}
    out = _run(_ctx(None, message="Ja, zeig mir die seite", page="/", tour_state=state))

    assert out.early_response is not None, "die Tour wurde beendet statt bestätigt"
    assert out.early_response.debug.pattern == f"TOUR:{step}"
    assert out.early_response.tour == {"active": True, "step": step, "group": group}
    assert out.early_response.content == text
    assert out.early_response.quick_replies == [nav]
    assert upd.calls[-1]["kwargs"]["tour_state"]["active"] is True
    assert any(c["args"][2] == "user" for c in save.calls)


def test_ausloeser_im_gruppenschritt_bleibt_bei_der_gruppenwahl(monkeypatch):
    """Im ``group``-Schritt entscheidet das Gruppen-Matching, nicht der Auslöser.

    Sonst nähme die Wiederholung dem Schritt seine eigene Mechanik (Treffer,
    Fehlversuch, Abbruch nach zweimal) ab.
    """
    _patch(monkeypatch)
    state = {"active": True, "step": "group", "group": "", "misses": 0}
    out = _run(_ctx(None, message="zeig mir die seite", page="/home/", tour_state=state))

    assert out.early_response.tour["step"] == "group"
    assert out.early_response.content.startswith("Ich hab dich nicht verstanden.")


def test_not_a_tour_turn_passes_through(monkeypatch):
    upd, save = _patch(monkeypatch)
    out = _run(_ctx(None, message="hallo", page="/", tour_state={}))

    assert out.early_response is None
    assert upd.calls == [] and save.calls == []


# ── Sprache des Zuges (C1-g2d) ──────────────────────────────────

_CFG_EN = {
    **_CFG,
    "intro_en": "Welcome to the tour!",
    "groups": [{**_CFG["groups"][0], "label_en": "Teachers"}],
    "steps": {
        **_CFG["steps"],
        "group": {**_CFG["steps"]["group"], "text_en": "Who are you here for?"},
        "intro": {**_CFG["steps"]["intro"], "nav_label_en": "To the home page"},
    },
}


def _patch_en(monkeypatch):
    upd, save = _Spy(), _Spy()
    monkeypatch.setattr(tour_mod, "load_website_tour_config", lambda: dict(_CFG_EN))
    monkeypatch.setattr(tour_mod, "update_session", upd)
    monkeypatch.setattr(tour_mod, "save_message", save)
    return upd, save


def test_english_turn_answers_in_english(monkeypatch):
    _patch_en(monkeypatch)
    out = _run(_ctx("start", message="start", page="/home/", locale="en-GB"))

    assert out.early_response.content == "Who are you here for?"
    assert "Teachers" in out.early_response.quick_replies


def test_english_chip_reply_still_finds_the_group(monkeypatch):
    """Der englische Chip trägt die englische Beschriftung — und kommt so zurück."""
    _patch_en(monkeypatch)
    state = {"active": True, "step": "group", "group": "", "misses": 0}
    out = _run(_ctx(None, message="Teachers", page="/home/",
                    tour_state=state, locale="en-GB"))

    assert out.early_response.tour == {
        "active": True, "step": "group_page", "group": "lehrer",
    }


def test_german_turn_is_untouched_by_the_english_fields(monkeypatch):
    _patch_en(monkeypatch)
    out = _run(_ctx("start", message="start", page="/home/"))

    assert out.early_response.content == "Für wen suchst du?"
    assert "Lehrkräfte" in out.early_response.quick_replies


# ── Paket 19 (N-14): scheitert das Speichern, steht es als Warnung im Log ──

def test_ein_speicherfehler_steht_als_warnung_im_log(monkeypatch, caplog):
    import logging

    _patch(monkeypatch)

    async def _boom(*_a, **_k):
        raise RuntimeError("db down")

    monkeypatch.setattr(tour_mod, "save_message", _boom)
    with caplog.at_level(logging.WARNING, logger=tour_mod.__name__):
        out = _run(_ctx("start", message="Los geht's", page="/home/"))
    assert out.early_response.content == "Für wen suchst du?"
    warnungen = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnungen) == 2  # Nutzer- und Antwortzeile
    assert all("Los geht" not in r.getMessage() for r in warnungen)


# ── Paket A (FS-3, Plan 2026-11-20): ein startbarer Ablauf mit ``tour_chip`` ersetzt die Tour ──
# Rückmeldung vom Staging: die Führung als Ablauf einzuschalten überschrieb die eingebaute Tour
# nicht — sie nahm Chip und getippte Bitten weiter, solange sie unter „Tour & Lotse“ an war.
# Entscheid: neue Starts gehen an den Ablauf; eine schon laufende Tour läuft zu Ende.

_FUEHRUNG = {
    "id": "fuehrung", "titel": {"de": "Führung"}, "aktiv": True, "tour_chip": True,
    "ausloeser": [{"art": "knopf"}, {"art": "text", "wendungen": ["web-tour"]}],
    "schritte": [{"id": "e", "typ": "ende", "text": {"de": "Fertig."}}],
}


def _mit_ablauf(monkeypatch, **mehr):
    from boerdi.services.ablauf import ausloeser

    monkeypatch.setattr(ausloeser, "_roh_liste", lambda: [{**_FUEHRUNG, **mehr}])


def test_a_der_tour_chip_geht_an_den_ablauf_auch_wenn_die_tour_an_ist(monkeypatch):
    upd, save = _patch(monkeypatch)
    _mit_ablauf(monkeypatch)
    out = _run(_ctx("start", message="Web-Tour starten", page="/home/"))

    assert out.early_response is None          # der Vorlauf startet den Ablauf (``zug.tour_chip``)
    assert upd.calls == [] and save.calls == []


def test_a_eine_getippte_bitte_geht_an_den_ablauf(monkeypatch):
    upd, save = _patch(monkeypatch)
    _mit_ablauf(monkeypatch)
    out = _run(_ctx(None, message="Starte bitte die Web-Tour", page="/home/"))

    assert out.early_response is None          # der Vorlauf nimmt die Wendung des Ablaufs
    assert upd.calls == [] and save.calls == []


def test_a_eine_tour_phrase_ohne_wendung_des_ablaufs_bleibt_bei_der_tour(monkeypatch):
    """F0/A-Review, Befund 5: die Phrasen der Tour und die Wendungen des Ablaufs sind beide im
    Studio pflegbar und können auseinanderlaufen. Der Ablauf startet nur auf SEINE Wendungen —
    trägt er die getippte Phrase nicht, träte die Tour zurück und nichts startete. Dann nimmt die
    eingebaute Tour die Phrase wie bisher; eine Phrase, die beide tragen, geht an den Ablauf."""
    upd, save = _patch(monkeypatch)
    _mit_ablauf(monkeypatch)    # Wendung nur „web-tour“; die Tour kennt auch „zeig mir die seite“

    nur_tour = _run(_ctx(None, message="Zeig mir die Seite", page="/home/"))
    assert nur_tour.early_response.debug.pattern == "TOUR:group"

    upd.calls.clear()
    save.calls.clear()
    beide = _run(_ctx(None, message="Starte bitte die Web-Tour", page="/home/"))
    assert beide.early_response is None
    assert upd.calls == [] and save.calls == []


def test_a_der_chip_geht_an_den_ablauf_auch_ohne_passende_wendung(monkeypatch):
    """Befund 5 ändert den Chip nicht: ``tour_action: start`` gehört dem Ablauf, gleich welcher
    Text mitkommt."""
    _patch(monkeypatch)
    _mit_ablauf(monkeypatch)
    out = _run(_ctx("start", message="Zeig mir die Seite", page="/home/"))

    assert out.early_response is None


@pytest.mark.parametrize("mehr", [
    {"aktiv": False},                                             # Ablauf aus
    {"tour_chip": None},                                          # ohne das Merkmal
    {"ausloeser": [{"art": "text", "wendungen": ["web-tour"]}]},  # kein Knopf-Auslöser
    {"voraussetzungen": ["anmeldung"]},                           # anonym nicht startbar
    {"start": [{"name": "sammlung", "typ": "nodeid", "pflicht": True}]},   # braucht Startdaten
], ids=["aus", "ohne_merkmal", "ohne_knopf", "anmeldung_fehlt", "pflichtfeld"])
def test_a_ohne_startbaren_ablauf_gilt_die_tour_wie_bisher(monkeypatch, mehr):
    _patch(monkeypatch)
    _mit_ablauf(monkeypatch, **mehr)

    chip = _run(_ctx("start", message="Web-Tour starten", page="/home/"))
    getippt = _run(_ctx(None, message="Starte bitte die Web-Tour", page="/home/"))

    assert chip.early_response.debug.pattern == "TOUR:group"
    assert getippt.early_response.debug.pattern == "TOUR:group"


def test_a_eine_laufende_tour_laeuft_zu_ende(monkeypatch):
    """Lief die Tour schon, als der Ablauf eingeschaltet wurde: Tick, Gruppenantwort und eine
    Bitte mitten in der Tour gehören weiter ihr — sie bricht nicht mitten im Weg ab."""
    _patch(monkeypatch)
    _mit_ablauf(monkeypatch)

    tick = _run(_ctx("tick", message="[tour-tick]", page="/home/",
                     tour_state={"active": True, "step": "intro", "group": ""}))
    assert tick.early_response.tour == {"active": True, "step": "group", "group": ""}

    gruppe = _run(_ctx(None, message="Lehrkräfte", page="/home/",
                       tour_state={"active": True, "step": "group", "group": "", "misses": 0}))
    assert gruppe.early_response.tour == {"active": True, "step": "group_page", "group": "lehrer"}

    bitte = _run(_ctx(None, message="zeig mir die seite", page="/home/",
                      tour_state={"active": True, "step": "group_page", "group": "lehrer"}))
    assert bitte.early_response.debug.pattern == "TOUR:group_page"     # der Schritt erneut


def test_a_der_chip_in_einer_laufenden_tour_beendet_sie_und_geht_an_den_ablauf(monkeypatch):
    """Ein neuer Start gehört dem Ablauf — die alte Tour endet dabei, sonst liefen zwei Führungen
    (ihr Tick beantwortete weiter jeden Seitenaufruf)."""
    upd, save = _patch(monkeypatch)
    _mit_ablauf(monkeypatch)
    out = _run(_ctx("start", message="Web-Tour starten", page="/home/",
                    tour_state={"active": True, "step": "group_page", "group": "lehrer"}))

    assert out.early_response is None
    assert [c["kwargs"]["tour_state"]["active"] for c in upd.calls] == [False]
    assert save.calls == []
