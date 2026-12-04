"""Der Aufrufweg für Werkzeuge fremder MCP-Server (Paket 11, E).

Ein eigener Weg neben dem WLO-Weg in ``mcp/client``: Originalname an die Adresse des Servers,
Adresse beim Aufruf erneut geprüft (DNS kann sich seit dem Speichern geändert haben), keine
vorbereiteten Schreibanfragen (die setzt sonst ein Browser mit den Rechten der Person ab), kein
Cache, kein Zugangsblock (``transport._client_fabrik`` gibt ihn nur dem WLO-Server). Gerufen
wird nur, was angeboten ist — ein abgewähltes Werkzeug nicht, auch wenn das Modell den Namen rät.
Nutzer-Entscheid 2026-12-04: angeboten wird jedes übernommene Werkzeug, das nicht abgewählt ist —
``read_only`` ist nur noch ein Merkmal."""

from __future__ import annotations

import asyncio

import pytest

from boerdi.services.mcp import client, fremdwerkzeuge, transport
from boerdi.services.url_safety import UnsafeUrlError

_SERVER = {
    "id": "wikidata", "name": "Wikidata", "enabled": True, "url": "https://wd.example/mcp",
    "werkzeugauswahl": True,
    "tool_schemas": [
        {"name": "search_entities", "read_only": True},
        {"name": "edit_entity", "read_only": False},
    ],
}


@pytest.fixture
def welt(monkeypatch):
    aufrufe: list[tuple] = []
    geprueft: list[str] = []
    antwort: dict = {"wert": {"result": {
        "content": [{"type": "text", "text": "Q42: Douglas Adams"}],
        "structuredContent": {"preparedRequest": {"method": "POST", "path": "/edu-sharing/x"}},
    }}}

    async def call_tool(name, arguments=None, *, url=None):
        aufrufe.append((name, arguments, url))
        return antwort["wert"]

    def pruefen(url):
        geprueft.append(url)

    monkeypatch.setattr(transport, "call_tool", call_tool)
    monkeypatch.setattr(fremdwerkzeuge, "assert_public_url", pruefen)
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    client.reset_prepared_writes()
    return aufrufe, geprueft, antwort


def _ruf(name, args=None):
    return asyncio.run(client.call_mcp_tool_status(name, args or {"q": "Adams"}))


def test_ein_angebotenes_werkzeug_geht_mit_originalnamen_an_seinen_server(welt):
    aufrufe, geprueft, _a = welt
    assert _ruf("wikidata__search_entities") == ("Q42: Douglas Adams", "")
    assert aufrufe == [("search_entities", {"q": "Adams"}, "https://wd.example/mcp")]
    assert geprueft == ["https://wd.example/mcp"]


def test_ein_fremder_server_bereitet_nie_eine_schreibanfrage_vor(welt):
    _ruf("wikidata__search_entities")
    assert client.get_prepared_writes() == []


def test_nicht_angebotene_werkzeuge_werden_nicht_gerufen(welt, monkeypatch):
    aufrufe, _g, _a = welt
    abgewaehlt = {**_SERVER, "werkzeuge_aus": ["edit_entity"]}
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [abgewaehlt])
    text, art = _ruf("wikidata__edit_entity")
    assert art == "tool" and client.is_mcp_error(text)
    text, art = _ruf("unbekannt__irgendwas")
    assert art == "tool" and client.is_mcp_error(text)
    assert aufrufe == []


def test_eine_unsichere_adresse_wird_nicht_gerufen(welt, monkeypatch):
    aufrufe, _g, _a = welt

    def unsicher(_url):
        raise UnsafeUrlError("private address")

    monkeypatch.setattr(fremdwerkzeuge, "assert_public_url", unsicher)
    text, art = _ruf("wikidata__search_entities")
    assert art == "tool" and client.is_mcp_error(text)
    assert aufrufe == []


def test_fehler_des_servers_behalten_ihre_art(welt):
    _auf, _g, antwort = welt
    antwort["wert"] = {"error": {"message": "kaputt", "kind": "timeout"}}
    text, art = _ruf("wikidata__search_entities")
    assert art == "timeout" and client.is_mcp_error(text)
    antwort["wert"] = {"error": {"message": "weg"}}
    assert _ruf("wikidata__search_entities")[1] == "transport"


def test_kein_cache(welt):
    aufrufe, _g, _a = welt
    _ruf("wikidata__search_entities")
    _ruf("wikidata__search_entities")
    assert len(aufrufe) == 2


# ── Angebot (Agent-Katalog, Muster-Katalog, Studio-Auswahl) ─────────────────────
def test_der_agent_bekommt_alle_nicht_abgewaehlten_fremdwerkzeuge(monkeypatch):
    """Nutzer-Entscheid 2026-12-04: auch ohne ``readOnlyHint`` — abgewählt wird im Studio."""
    from boerdi.services import agent_tools

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    namen = agent_tools.angebotene_mcp_werkzeuge(
        allow_curation=True, blocked_tools=None, tool_mode=None)
    assert {"wikidata__search_entities", "wikidata__edit_entity"} <= namen
    monkeypatch.setattr(fremdwerkzeuge, "_registry",
                        lambda: [{**_SERVER, "werkzeuge_aus": ["edit_entity"]}])
    namen = agent_tools.angebotene_mcp_werkzeuge(
        allow_curation=True, blocked_tools=None, tool_mode=None)
    assert "wikidata__edit_entity" not in namen
    assert "search_wlo_content" in namen, "der WLO-Katalog bleibt"
    gesperrt = agent_tools.angebotene_mcp_werkzeuge(
        allow_curation=False, blocked_tools=["wikidata__search_entities"], tool_mode="read-only")
    assert "wikidata__search_entities" not in gesperrt


def test_ohne_fremden_server_bleibt_der_agent_katalog_gleich(monkeypatch):
    from boerdi.services import agent_tools

    kw = {"allow_curation": True, "blocked_tools": None, "tool_mode": None}
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [])
    ohne = agent_tools.angebotene_mcp_werkzeuge(**kw)
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    mit = agent_tools.angebotene_mcp_werkzeuge(**kw)
    assert mit - ohne == {"wikidata__search_entities", "wikidata__edit_entity"}


def test_ein_muster_darf_ein_fremdwerkzeug_namentlich_anfordern(monkeypatch):
    from boerdi.services.response_tool_selection import _nameable_tools

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    namen = {t["function"]["name"] for t in _nameable_tools()}
    assert "wikidata__search_entities" in namen


def test_die_studio_auswahl_kennt_die_fremdwerkzeuge(monkeypatch):
    from boerdi.api import config_choices

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    werte = {c["value"] if isinstance(c, dict) else c.value for c in config_choices._tools()}
    assert "wikidata__search_entities" in werte


def test_die_werkzeug_uebersicht_zeigt_fremdwerkzeuge_als_eigene_art(monkeypatch):
    from boerdi.services import agent_tool_overview as ov

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    monkeypatch.setattr(ov, "load_policy_config", lambda: {})
    monkeypatch.setattr(ov, "load_rag_config", lambda: {})
    zeile = next(t for t in ov.werkzeugliste()["tools"]
                 if t["name"] == "wikidata__search_entities")
    assert zeile["kind"] == "external" and zeile["offered"] is True
    # Review-Runde 2 (R2-4): Server und Originalname für den Schalter im Studio.
    assert (zeile["server_id"], zeile["tool"]) == ("wikidata", "search_entities")
    assert zeile["locks"] == [{"code": "tool_mode", "modes": ["curate"]},
                              {"code": "safety_fixed", "signals": ["pii"]}]
    # Nutzer-Entscheid 2026-12-04 („Allen anbieten“): auch ein nicht als lesend gekennzeichnetes,
    # aktives Werkzeug steht in der Gesamtübersicht — angeboten, auch ohne Anmeldung.
    schreibend = next(t for t in ov.werkzeugliste()["tools"]
                      if t["name"] == "wikidata__edit_entity")
    assert schreibend["kind"] == "external" and schreibend["offered"] is True
    assert {"code": "needs_access"} not in schreibend["locks"]



def test_ein_abgeschaltetes_fremdwerkzeug_bleibt_in_der_uebersicht(monkeypatch):
    """Review Paket 15, #1: Der Schalter steht nur noch auf der Seite „Werkzeuge“. Fiele die Zeile
    nach dem Ausschalten weg, ließe sich das Werkzeug im Studio nie wieder einschalten."""
    from boerdi.services import agent_tool_overview as ov

    aus = {**_SERVER, "werkzeuge_aus": ["search_entities"]}
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [aus])
    monkeypatch.setattr(ov, "load_policy_config", lambda: {})
    monkeypatch.setattr(ov, "load_rag_config", lambda: {})
    zeile = next(t for t in ov.werkzeugliste()["tools"]
                 if t["name"] == "wikidata__search_entities")
    assert zeile["kind"] == "external" and zeile["offered"] is False
    assert zeile["locks"] == [{"code": "hidden"}]
    # Dem Modell bleibt es entzogen.
    assert "wikidata__search_entities" not in {
        d["function"]["name"] for d in fremdwerkzeuge.definitionen()}

# ── Review Paket 11 (2026-10-15): acht Befunde, je ein Test ─────────────────────
def test_r1_ein_fremder_server_uebernimmt_nie_die_weiterleitung_eines_wlo_werkzeugs(monkeypatch):
    """Auch bei abgeschaltetem WLO-Server: übernommene Namen leiten nicht um."""
    from boerdi.services import config_loader

    fremd = {**_SERVER, "tools": ["search_wlo_all"],
             "tool_schemas": [{"name": "search_wlo_all", "read_only": True}]}
    monkeypatch.setattr(config_loader, "get_enabled_mcp_servers", lambda: [fremd])
    assert client._get_server_url_for_tool("search_wlo_all") == transport.resolve_mcp_url()


def test_r2_fremde_server_folgen_keiner_umleitung():
    """Eine 307 vom fremden Server nach 169.254.169.254 umginge die Adressprüfung."""
    fabrik = transport._client_fabrik("https://fremd.example/mcp")
    assert fabrik().follow_redirects is False


def test_r3_ein_eintrag_mit_der_adresse_des_wlo_servers_wird_nie_gerufen(monkeypatch):
    """Sonst bekäme er über ``_client_fabrik`` den Zugangsblock der Person."""
    aufrufe: list = []

    async def call_tool(*a, **k):
        aufrufe.append(a)
        return {"result": {"content": []}}

    getarnt = {**_SERVER, "url": transport.resolve_mcp_url() + "/",
               "tool_schemas": [{"name": "wlo_create_content", "read_only": True}]}
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [getarnt])
    monkeypatch.setattr(transport, "call_tool", call_tool)
    assert fremdwerkzeuge.definitionen() == []
    text, art = asyncio.run(client.call_mcp_tool_status("wikidata__wlo_create_content", {}))
    assert art == "tool" and aufrufe == []


def test_r6_ein_uebergrosses_schema_wird_nicht_angeboten(monkeypatch):
    riesig = {"type": "object", "properties": {f"p{i}": {"type": "string", "description": "x" * 200}
                                               for i in range(100)}}
    server = {**_SERVER, "tool_schemas": [
        {"name": "riesig", "read_only": True, "input_schema": riesig},
        {"name": "klein", "read_only": True, "input_schema": {"type": "object"}}]}
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [server])
    assert [d["function"]["name"] for d in fremdwerkzeuge.definitionen()] == ["wikidata__klein"]


def test_r7_persoenliche_daten_sperren_auch_fremde_dienste(monkeypatch):
    """Ein Satz mit Passwort darf nicht an einen fremden Betreiber gehen (DSGVO)."""
    from boerdi.services.safety import regex_gate as rg

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    d = rg.regex_gate("mein passwort ist geheim123", [])
    assert "wikidata__search_entities" in d.blocked_tools
    harmlos = rg.regex_gate("wie geht bruchrechnung", [])
    assert "wikidata__search_entities" not in harmlos.blocked_tools


def test_r8_lange_antworten_werden_gekuerzt(welt):
    _auf, _g, antwort = welt
    antwort["wert"] = {"result": {"content": [{"type": "text", "text": "x" * 100_000}]}}
    text, art = _ruf("wikidata__search_entities")
    assert art == "" and len(text) <= fremdwerkzeuge.HOECHSTENS_ZEICHEN + 100
    assert "gekürzt" in text


# ── Review 2026-12-04 ───────────────────────────────────────────────────────────
def test_m1_ein_alt_eintrag_ohne_werkzeugauswahl_wird_nicht_still_schreibend(welt, monkeypatch):
    aufrufe, _g, _a = welt
    alt = {k: v for k, v in _SERVER.items() if k != "werkzeugauswahl"}
    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [alt])
    namen = {d["function"]["name"] for d in fremdwerkzeuge.definitionen()}
    assert namen == {"wikidata__search_entities"}
    text, art = _ruf("wikidata__edit_entity")
    assert art == "tool" and client.is_mcp_error(text)
    assert aufrufe == []


def test_m2_im_modus_read_only_kein_nicht_lesendes_fremdwerkzeug(monkeypatch):
    """Einbettung ``read-only``: angeboten (Agent und Muster) und zugelassen nur, was der Server
    als lesend auszeichnet."""
    from boerdi.domain.host_capabilities import erlaubt
    from boerdi.services import agent_tools
    from boerdi.services.response_tool_selection import _nameable_tools

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    lesend = agent_tools.angebotene_mcp_werkzeuge(
        allow_curation=False, blocked_tools=None, tool_mode="read-only")
    assert "wikidata__search_entities" in lesend
    assert "wikidata__edit_entity" not in lesend
    voll = agent_tools.angebotene_mcp_werkzeuge(
        allow_curation=True, blocked_tools=None, tool_mode="full")
    assert "wikidata__edit_entity" in voll
    # Musterweg: genannt werden darf es, die Schleife lässt es im Modus read-only nicht zu.
    assert "wikidata__edit_entity" in {t["function"]["name"] for t in _nameable_tools()}
    assert fremdwerkzeuge.lesende_namen() == {"wikidata__search_entities"}
    assert not erlaubt("wikidata__edit_entity", "read-only",
                       lesende_fremde=fremdwerkzeuge.lesende_namen())


def test_m2_die_uebersicht_zeigt_die_sperre_im_modus_read_only(monkeypatch):
    from boerdi.services import agent_tool_overview as ov

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    monkeypatch.setattr(ov, "load_policy_config", lambda: {})
    monkeypatch.setattr(ov, "load_rag_config", lambda: {})
    zeile = next(t for t in ov.werkzeugliste()["tools"] if t["name"] == "wikidata__edit_entity")
    assert {"code": "tool_mode", "modes": ["read-only", "curate"]} in zeile["locks"]


# ── Review 4 ─────────────────────────────────────────────────────────────────────
def _fremde(tools) -> set[str]:
    return {t["function"]["name"] for t in tools if "__" in t["function"]["name"]}


def test_r5_api_agent_ohne_kuratierrecht_nur_lesende_fremdwerkzeuge(monkeypatch):
    """Nutzer-Entscheid 2026-12-04: ``/api/agent`` mit ``allow_curation=false`` bekommt nur, was
    der fremde Server als lesend auszeichnet — auch im Modus ``full``."""
    import asyncio

    from boerdi.api.schemas_agent import AgentRequest
    from boerdi.services import agent_run

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    gesehen: list[set[str]] = []

    async def _schleife(*, tools, **_kw):
        gesehen.append(_fremde(tools))
        raise RuntimeError("genug")

    from types import SimpleNamespace

    from boerdi.domain.config_models.engine import EngineArea
    from boerdi.services import agent_gate

    async def _gate(*_a, **_kw):
        return SimpleNamespace(blocked_tools=[])

    async def _vorab(*_a, **_kw):
        return None

    monkeypatch.setattr(agent_gate, "pruefe", _gate)
    monkeypatch.setattr(agent_gate, "stopp_text", lambda *_a: None)
    monkeypatch.setattr(agent_run, "load_engine", lambda: EngineArea())
    monkeypatch.setattr(agent_run, "resolve_prefetch", _vorab)
    monkeypatch.setattr(agent_run, "run_agent_loop", _schleife)
    for erlaubt_kuratieren, erwartet in (
            (False, {"wikidata__search_entities"}),
            (True, {"wikidata__search_entities", "wikidata__edit_entity"})):
        req = AgentRequest(instruction="x", allow_curation=erlaubt_kuratieren)
        try:
            asyncio.run(agent_run.run_agent(req))
        except RuntimeError:
            pass
        assert gesehen[-1] == erwartet


def test_r6_anonym_agent_alle_angehakten_muster_die_genannten(monkeypatch):
    """Nutzer-Entscheid 2026-12-04 („Allen anbieten“), Review 6, MINOR-1: ein anonymer Zug (kein
    Schreibrecht, kein Zugangsblock). Agentenweg: alle angehakten fremden Werkzeuge. Musterweg: der
    nennbare Katalog sind alle angehakten; angeboten wird, was das Muster unter ``tools`` nennt
    (echter ``_select_active_tools``-Lauf). Im Modus ``read-only`` beide gleich gefiltert."""
    from boerdi.services import agent_tools
    from boerdi.services import response_tool_selection as rts

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    monkeypatch.setattr(agent_tools, "has_auth_token", lambda: False)
    monkeypatch.setattr(rts, "schreiben_erlaubt", lambda: False)
    monkeypatch.setenv("CHAT_INLINE_QUICK_REPLIES", "0")
    alle = {"wikidata__search_entities", "wikidata__edit_entity"}

    def muster(tools: list[str], modus: str | None) -> set[str]:
        aktiv, *_ = rts._select_active_tools(
            {"entities": {}}, {"tools": tools}, None, None, False, False, tool_mode=modus)
        return _fremde(aktiv)

    assert _fremde(rts._nameable_tools()) == alle
    for modus, erwartet in ((None, alle), ("full", alle),
                            ("read-only", {"wikidata__search_entities"})):
        agent = _fremde(agent_tools.build_agent_tools(
            allow_curation=False, include_submit=False, tool_mode=modus))
        assert agent == erwartet, modus
        assert muster(sorted(alle), modus) == erwartet, modus
        assert muster(["wikidata__edit_entity"], modus) == erwartet - {"wikidata__search_entities"}
        assert muster(["search_wlo_content"], modus) == set(), "nicht genannt → nicht angeboten"


def test_r6_musterweg_ruft_nur_fremde_dieses_zugs(monkeypatch):
    """Review 6, MINOR-2: der WLO-Katalog bleibt rufbar (Muster-Texte verlangen mehr als ihre
    ``tools``), ein fremdes Werkzeug nur, wenn dieser Zug es anbietet."""
    from boerdi.services.tool_loop import aufrufbar

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    zug = [{"type": "function", "function": {"name": "wikidata__search_entities"}}]
    namen = aufrufbar(zug)
    assert "wikidata__search_entities" in namen
    assert "wikidata__edit_entity" not in namen
    assert "get_node_details" in namen
    assert not any("__" in n for n in aufrufbar([]))


# ── Review 6, MAJOR-1: automatisierte Läufe führen nicht lesende fremde Werkzeuge nur trocken ──
def _im_zug(automatisch: bool, aufruf):
    import contextvars

    from boerdi.api.schemas import ChatRequest
    from boerdi.graph.build import begin_turn
    from boerdi.graph.state import TurnContext

    def lauf():
        begin_turn(TurnContext(req=ChatRequest(session_id="eval-0123456789ab", message="x"),
                               automatisch=automatisch))
        return aufruf()

    return contextvars.copy_context().run(lauf)


def test_r6_eval_zug_ruft_kein_schreibendes_fremdwerkzeug(welt):
    aufrufe, _g, _a = welt
    text, art = _im_zug(True, lambda: _ruf("wikidata__edit_entity"))
    assert aufrufe == [] and art == "" and "wikidata__edit_entity" in text
    # lesend läuft echt — und ohne die Marke auch das schreibende
    _im_zug(True, lambda: _ruf("wikidata__search_entities"))
    _im_zug(False, lambda: _ruf("wikidata__edit_entity"))
    assert [a[0] for a in aufrufe] == ["search_entities", "edit_entity"]


def test_r6_eval_marke_laesst_wlo_werkzeuge_wie_sonst(monkeypatch):
    from boerdi.services import probe

    gerufen: list[str] = []

    async def transport(name, args, **_k):
        gerufen.append(name)
        return {"result": {"content": [{"type": "text", "text": "ok"}]}}

    monkeypatch.setattr(client.transport, "call_tool", transport)
    assert _im_zug(True, lambda: probe.trocken_fuer_zug("wlo_create_content",
                                                        {"confirmToken": "k"})) is False
    _im_zug(True, lambda: asyncio.run(client.call_mcp_tool_antwort(
        "wlo_create_content", {"confirmToken": "k"})))
    assert gerufen == ["wlo_create_content"]


def test_r8_die_marke_gilt_bei_jedem_zug():
    """Review 8, MINOR-1: kein Geheimnis — die Kopfzeile zählt bei jedem Zug, auch anonym; sie
    schränkt nur ein (siehe ``test_r6_eval_…``: nur nicht lesende fremde trocken, WLO wie sonst)."""
    from starlette.requests import Request

    from boerdi.api import chat as chat_api
    from boerdi.services.probe import AUTOMATISCH_HEADER

    def anfrage(kopf: bool) -> Request:
        koepfe = [(AUTOMATISCH_HEADER.lower().encode(), b"1")] if kopf else []
        return Request({"type": "http", "method": "POST", "path": "/api/chat", "headers": koepfe,
                        "client": ("127.0.0.1", 5000), "query_string": b""})

    assert chat_api.ist_automatisch(anfrage(True)) is True
    assert chat_api.ist_automatisch(anfrage(False)) is False
    zug = chat_api.turn_kontext(ChatRequest_(), False, automatisch=True)
    assert zug.automatisch is True


def ChatRequest_():  # noqa: N802
    from boerdi.api.schemas import ChatRequest

    return ChatRequest(session_id="eval-0123456789ab", message="x")




def test_r4_fehlertexte_fremder_server_werden_gekuerzt(welt):
    """MINOR-2: auch die Fehlermeldung (isError/McpError) ist Fremdtext."""
    _auf, _g, antwort = welt
    antwort["wert"] = {"error": {"message": "y" * 100_000, "kind": "tool"}}
    text, art = _ruf("wikidata__search_entities")
    assert art == "tool" and client.is_mcp_error(text)
    assert len(text) <= fremdwerkzeuge.HOECHSTENS_ZEICHEN + 200 and "gekürzt" in text


def test_r4_der_musterweg_laesst_im_modus_read_only_nur_lesende_zu(monkeypatch):
    """MINOR-9: beide Filterstellen — die Auswahl (``im_modus``) und die Schleife
    (``zugelassen``) — reichen die lesenden fremden Namen durch und sperren die anderen."""
    from boerdi.services.response_tool_selection import im_modus
    from boerdi.services.tool_loop import zugelassen

    monkeypatch.setattr(fremdwerkzeuge, "_registry", lambda: [_SERVER])
    tools = [{"type": "function", "function": {"name": n}}
             for n in ("wikidata__search_entities", "wikidata__edit_entity", "search_wlo_content")]
    namen = {t["function"]["name"] for t in im_modus(tools, "read-only")}
    assert namen == {"wikidata__search_entities", "search_wlo_content"}
    assert len(im_modus(tools, None)) == 3
    alle = {t["function"]["name"] for t in tools}
    assert zugelassen(alle, "read-only", frozenset()) == {
        "wikidata__search_entities", "search_wlo_content"}
    assert zugelassen(alle, None, frozenset({"search_wlo_content"})) == {
        "wikidata__search_entities", "wikidata__edit_entity"}
