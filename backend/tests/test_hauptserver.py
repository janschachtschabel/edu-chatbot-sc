"""Plan 2026-12-09, S10/S11 (Nutzer 10.12.): der Hauptserver (Eintrag ``wlo-mcp``) ist im Studio
unter „Wissen → MCP-Server“ pflegbar — Adresse und Linie; leer heißt: Vorgabe aus der Umgebung
(``MCP_SERVER_URL``, ``MCP_CONTRACT``). Ein Wechsel wirkt ohne Neustart."""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
import pytest

from boerdi.services.config_loader import _store
from boerdi.services.config_loader import mcp as registry
from boerdi.services.mcp import faehigkeiten, transport
from boerdi.settings import get_settings

_VORGABE = "http://wlo-mcp.intern:8000/mcp"
_NEU = "https://mcp.example.org/mcp"


class _Speicher:
    """Nur, was die Lader brauchen: der Prozess-Zwischenspeicher und ``put``."""

    def __init__(self, servers: list[dict[str, Any]]) -> None:
        self.daten = {"05-knowledge/mcp-servers": {"servers": servers}}
        self.geschrieben: list[dict[str, Any]] = []

    def get_cached(self, key: str) -> dict[str, Any] | None:
        return self.daten.get(key)

    async def put(self, key: str, data: dict[str, Any], **_kw: Any) -> int:
        self.geschrieben.append(data)
        self.daten[key] = data
        return 2


@pytest.fixture(autouse=True)
def _umgebung(monkeypatch):
    monkeypatch.setenv("MCP_SERVER_URL", _VORGABE)
    monkeypatch.delenv("MCP_CONTRACT", raising=False)
    get_settings.cache_clear()
    faehigkeiten.vergessen()
    yield
    _store.bind_store(None)
    faehigkeiten.vergessen()
    get_settings.cache_clear()


def _binde(**primaer: Any) -> _Speicher:
    speicher = _Speicher([{"id": "wlo-mcp", "name": "WLO", "enabled": True, **primaer}])
    _store.bind_store(speicher)  # type: ignore[arg-type]
    return speicher


def test_ohne_eintrag_gilt_die_umgebung():
    _binde()
    assert transport.resolve_mcp_url() == _VORGABE
    assert registry.hauptserver_vertrag() == "auto"


def test_die_adresse_aus_dem_studio_gewinnt():
    _binde(url=_NEU + "/", vertrag="core")
    assert transport.resolve_mcp_url() == _NEU
    assert registry.hauptserver_vertrag() == "core"
    assert faehigkeiten.linie() == "core"


def test_ein_unbekannter_vertrag_faellt_auf_die_umgebung_zurueck():
    _binde(vertrag="gibts-nicht")
    assert registry.hauptserver_vertrag() == "auto"


def test_die_liste_zeigt_die_wirksame_adresse_und_die_vorgabe():
    _binde(url=_NEU)
    [primaer] = registry.load_mcp_servers()
    assert primaer["url"] == _NEU and primaer["url_source"] == "studio"
    assert primaer["url_readonly"] is False and primaer["url_vorgabe"] == _VORGABE
    # Review 10.12. (2): leere Linie = Vorgabe aus MCP_CONTRACT, das Studio nennt sie
    assert primaer["vertrag_vorgabe"] == "auto"
    _binde()
    [primaer] = registry.load_mcp_servers()
    assert primaer["url"] == _VORGABE and primaer["url_source"] == "env"


def test_speichern_haelt_nur_eine_abweichende_adresse_fest():
    speicher = _binde()
    asyncio.run(registry.save_mcp_servers([{"id": "wlo-mcp", "url": _VORGABE, "vertrag": ""}]))
    assert "url" not in speicher.geschrieben[-1]["servers"][0]
    asyncio.run(registry.save_mcp_servers([{"id": "wlo-mcp", "url": _NEU, "vertrag": "core"}]))
    gespeichert = speicher.geschrieben[-1]["servers"][0]
    assert gespeichert["url"] == _NEU and gespeichert["vertrag"] == "core"


def test_der_werkzeugstand_gilt_nur_fuer_seine_adresse():
    """S11: ein anderer Prozess hat die Adresse gewechselt — der alte Stand ist dann unbekannt,
    der nächste Takt holt neu."""
    _binde()
    assert faehigkeiten.uebernehmen(
        [{"name": "search_all", "input_schema": {"properties": {"query": {}}}}],
        software="edu-sharing-mcp")
    assert faehigkeiten.bekannt()
    _binde(url=_NEU)
    assert not faehigkeiten.bekannt()
    assert not faehigkeiten.kennt_werkzeug("search_wlo_all")


def test_die_anmeldeadresse_des_widgets_folgt_dem_eintrag():
    from boerdi.api import config as api_config
    _binde(url="https://mcp.example.org:8443/mcp")
    assert api_config._mcp_auth_base() == "https://mcp.example.org:8443"


def test_die_csp_des_studios_folgt_dem_eintrag_je_antwort(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from boerdi.api.studio_static import SpaFiles, studio_csp_jetzt
    (tmp_path / "index.html").write_text("<html></html>", encoding="utf-8")
    app = FastAPI()
    app.mount("/studio", SpaFiles(directory=str(tmp_path), html=True,
                                  csp_kopf="Content-Security-Policy",
                                  csp_regel=studio_csp_jetzt), name="studio")
    client = TestClient(app)
    _binde(url="https://alt.example.org/mcp")
    assert "https://alt.example.org" in client.get("/studio/").headers["content-security-policy"]
    _binde(url="https://neu.example.org/mcp")
    regel = client.get("/studio/").headers["content-security-policy"]
    assert "https://neu.example.org" in regel and "alt.example.org" not in regel


def test_die_uebersicht_nennt_die_eingetragene_linie():
    from boerdi.services import agent_tool_overview as ov
    _binde(url=_NEU, vertrag="core")
    server = ov._server([])
    assert server["contract"] == "core" and server["url"] == _NEU


_WERKZEUG = [{"name": "search_all", "input_schema": {"properties": {"query": {}}}}]


def test_ein_wechsel_der_linie_verwirft_den_stand():
    """Review 10.12. (2): die Namen wurden mit der alten Linie übersetzt."""
    _binde(vertrag="core")
    assert faehigkeiten.uebernehmen(_WERKZEUG, software="edu-sharing-mcp")
    _binde(vertrag="wlo-1.8")
    assert not faehigkeiten.bekannt()


def test_ein_abruf_an_der_alten_adresse_wird_nicht_uebernommen():
    """Review 10.12. (2): ein Takt holte noch beim alten Server und kommt nach dem Wechsel an."""
    _binde()
    alt = faehigkeiten.hauptserver_jetzt()
    _binde(url=_NEU)
    assert not faehigkeiten.uebernehmen(_WERKZEUG, software="edu-sharing-mcp", quelle=alt)
    assert not faehigkeiten.bekannt()


def test_speichern_ohne_hauptserver_behaelt_seine_adresse():
    speicher = _binde(url=_NEU, vertrag="core")
    asyncio.run(registry.save_mcp_servers([{"id": "extra", "url": "https://x.example/mcp"}]))
    primaer = speicher.geschrieben[-1]["servers"][0]
    assert primaer["id"] == "wlo-mcp" and primaer["url"] == _NEU and primaer["vertrag"] == "core"



def test_eine_studio_adresse_wird_beim_aufruf_erneut_geprueft(monkeypatch):
    """Review 10.12. (3): seit dem Speichern kann der Name intern auflösen (wie bei weiteren
    Servern); die Vorgabe aus der Umgebung darf intern sein und wird nicht geprüft."""
    from boerdi.services.url_safety import UnsafeUrlError
    geprueft: list[str] = []

    def _pruefe(url: str) -> None:
        geprueft.append(url)
        raise UnsafeUrlError("intern")

    monkeypatch.setattr(transport, "assert_public_url", _pruefe)
    transport._GEPRUEFT.clear()
    _binde()
    asyncio.run(transport.pruefe_hauptserver(_VORGABE))
    assert geprueft == []
    _binde(url=_NEU)
    with pytest.raises(UnsafeUrlError):
        asyncio.run(transport.pruefe_hauptserver(_NEU))
    assert geprueft == [_NEU]



@pytest.mark.parametrize("alt", ["http://93.184.216.34/mcp", "https://u:p@mcp.example.org/mcp"])
def test_ein_ungueltiger_altbestand_gilt_nicht(alt):
    """Review 10.12. (4): früher ungeprüft abgelegt (rohe Wege waren ausgenommen) — gewönne
    sonst gegen die Umgebung und bekäme Anmeldungen im Klartext."""
    _binde(url=alt)
    assert registry.hauptserver_adresse() == _VORGABE


def test_ein_verworfener_stand_wird_gleich_neu_geholt(monkeypatch):
    """Review 10.12. (4): ein anderer Prozess hat gewechselt — nicht bis zum nächsten Takt mit
    der alten Linie rufen."""
    abrufe: list[str] = []

    async def _nachfragen() -> bool:
        abrufe.append("ja")
        return True

    monkeypatch.setattr(faehigkeiten, "nachfragen", _nachfragen)

    async def _lauf() -> None:
        _binde()
        assert faehigkeiten.uebernehmen(_WERKZEUG, software="edu-sharing-mcp")
        _binde(url=_NEU)
        assert not faehigkeiten.bekannt()
        assert not faehigkeiten.bekannt()  # nur ein Abruf
        await asyncio.sleep(0)

    asyncio.run(_lauf())
    assert abrufe == ["ja"]


# ── Durchtest 10.12.: vor dem ersten Handschlag nicht mit den Namen von wlo-1.8 rufen ──

def _rufe_auf(monkeypatch, handschlag) -> tuple[list[str], list[str]]:
    """``transport.call_tool`` mit gestelltem Senden und gestelltem Handschlag."""
    gesendet: list[str] = []
    handschlaege: list[str] = []

    async def _senden(name: str, *_a: Any, **_k: Any) -> dict[str, Any]:
        gesendet.append(name)
        return {"result": {"content": []}}

    async def _abfragen() -> bool:
        handschlaege.append("ja")
        await asyncio.sleep(0)
        return handschlag()

    monkeypatch.setattr(transport, "_call_tool", _senden)
    monkeypatch.setattr(faehigkeiten, "_abfragen", _abfragen)
    return gesendet, handschlaege


def test_der_erste_aufruf_wartet_auf_die_linie(monkeypatch):
    """Beim Start lud das Vokabular mit ``lookup_wlo_vocabulary`` — der core-Server kennt nur
    ``lookup_vocabulary`` und lehnte ab. Ein Handschlag für alle gleichzeitigen Aufrufe."""
    _binde()
    gesendet, handschlaege = _rufe_auf(
        monkeypatch, lambda: faehigkeiten.uebernehmen(_WERKZEUG, software="edu-sharing-mcp"))

    async def _lauf() -> None:
        await asyncio.gather(transport.call_tool("search_wlo_all", {"query": "x"}),
                             transport.call_tool("search_wlo_all", {"query": "y"}))

    asyncio.run(_lauf())
    assert gesendet == ["search_all", "search_all"]
    assert handschlaege == ["ja"]


def test_ohne_antwort_des_servers_gilt_wlo_18_und_er_wird_nicht_bei_jedem_aufruf_gefragt(
        monkeypatch):
    _binde()
    gesendet, handschlaege = _rufe_auf(monkeypatch, lambda: False)

    async def _lauf() -> None:
        await transport.call_tool("search_wlo_all", {"query": "x"})
        await transport.call_tool("search_wlo_all", {"query": "y"})

    asyncio.run(_lauf())
    assert gesendet == ["search_wlo_all", "search_wlo_all"]
    assert handschlaege == ["ja"]


def test_eine_eingestellte_linie_braucht_keinen_handschlag(monkeypatch):
    _binde(vertrag="core")
    gesendet, handschlaege = _rufe_auf(monkeypatch, lambda: False)
    asyncio.run(transport.call_tool("search_wlo_all", {"query": "x"}))
    assert gesendet == ["search_all"] and handschlaege == []


# ── Nutzer 10.12.: Vokabular beim Einbinden einmal prüfen — sonst löst der MCP live auf ──

_VOKABULAR = "- **Mathematik**\n  URI: http://w3id.org/discipline/380\n"


@pytest.fixture()
def vokabular(monkeypatch):
    from boerdi.services.mcp import arg_resolvers as ar
    aufrufe: list[str] = []

    async def _rufe(name: str, args: dict[str, Any]) -> str:
        aufrufe.append(args["vocabulary"])
        return _VOKABULAR

    monkeypatch.setattr(ar, "call_mcp_tool", _rufe)
    ar.vokabular_vergessen()
    yield ar, aufrufe
    ar.vokabular_vergessen()


def _mit_werkzeugen(*namen: str) -> None:
    werkzeuge = [{"name": n, "input_schema": {"properties": {}}} for n in namen]
    assert faehigkeiten.uebernehmen(werkzeuge, software="edu-sharing-mcp")


def test_ein_server_ohne_vokabular_wird_nicht_danach_gefragt(vokabular):
    ar, aufrufe = vokabular
    _binde()
    _mit_werkzeugen("search_all")
    asyncio.run(ar.vokabular_einbinden())
    aus = asyncio.run(ar._resolve_filter_uris({"query": "x", "discipline": "Mathematik"}))
    assert aufrufe == []
    assert aus["discipline"] == "Mathematik"  # geht unverändert, der MCP löst live auf


def test_ein_server_mit_vokabular_wird_einmal_vorgeladen(vokabular):
    ar, aufrufe = vokabular
    _binde()
    _mit_werkzeugen("search_all", "lookup_vocabulary")
    asyncio.run(ar.vokabular_einbinden())
    assert sorted(aufrufe) == sorted(["lrt", "discipline", "educationalContext", "userRole",
                                      "license"])
    aus = asyncio.run(ar._resolve_filter_uris({"query": "x", "discipline": "Mathematik"}))
    assert aus["discipline"] == "http://w3id.org/discipline/380"
    assert len(aufrufe) == 5  # aus dem Speicher


def test_nach_einem_wechsel_gilt_das_vokabular_des_neuen_servers(vokabular):
    ar, aufrufe = vokabular
    _binde()
    _mit_werkzeugen("lookup_vocabulary")
    asyncio.run(ar._resolve_filter_uris({"query": "x", "discipline": "Mathematik"}))
    assert aufrufe == ["discipline"]
    _binde(url=_NEU)  # Wechsel, auch aus einem anderen Prozess
    _mit_werkzeugen("lookup_vocabulary")
    asyncio.run(ar._resolve_filter_uris({"query": "x", "discipline": "Mathematik"}))
    assert aufrufe == ["discipline", "discipline"]


def test_ein_haengender_handschlag_am_alten_server_haelt_den_neuen_nicht_auf(monkeypatch):
    """Review 10.12. (Befund 4): hing der Handschlag am alten Server noch, wartete jeder Aufruf
    nach dem Wechsel auf ihn und ging danach mit den Namen von wlo-1.8 an den neuen."""
    monkeypatch.setattr(faehigkeiten, "_LINIE_WARTEN_S", 1.0)
    gesendet: list[str] = []
    handschlaege: list[str] = []

    async def _senden(name: str, *_a: Any, **_k: Any) -> dict[str, Any]:
        gesendet.append(name)
        return {"result": {"content": []}}

    async def _abfragen() -> bool:
        quelle = faehigkeiten.hauptserver_jetzt()
        handschlaege.append(quelle[0])
        if quelle[0] == _VORGABE:
            await asyncio.Event().wait()  # der alte Server hängt
        return faehigkeiten.uebernehmen(_WERKZEUG, software="edu-sharing-mcp", quelle=quelle)

    monkeypatch.setattr(transport, "_call_tool", _senden)
    monkeypatch.setattr(faehigkeiten, "_abfragen", _abfragen)

    async def _lauf() -> None:
        _binde()
        alt = asyncio.create_task(transport.call_tool("search_wlo_all", {"query": "x"}))
        await asyncio.sleep(0.05)
        _binde(url=_NEU)
        await transport.call_tool("search_wlo_all", {"query": "y"})
        assert gesendet == ["search_all"]  # sofort, mit den Namen des neuen Servers
        alt.cancel()

    asyncio.run(_lauf())
    assert handschlaege == [_VORGABE, _NEU]


def test_ein_vokabular_vom_alten_server_wird_nach_dem_wechsel_nicht_abgelegt(monkeypatch):
    """Review 10.12. (Befund 5): eine Abfrage, die vor dem Wechsel begann, legte die URIs des
    alten Servers als „geladen“ für den neuen ab."""
    from boerdi.services.mcp import arg_resolvers as ar

    async def _rufe_und_wechsle(name: str, args: dict[str, Any]) -> str:
        _binde(url=_NEU)  # Wechsel, während der alte Server antwortet
        return _VOKABULAR

    monkeypatch.setattr(ar, "call_mcp_tool", _rufe_und_wechsle)
    ar.vokabular_vergessen()
    _binde()
    _mit_werkzeugen("lookup_vocabulary")
    asyncio.run(ar._ensure_label_cache("discipline"))
    assert ar._label_cache_loaded["discipline"] is False
    assert ar._label_to_uri_cache["discipline"] == {}
    ar.vokabular_vergessen()


def test_ein_llm_abgleich_vom_alten_server_wird_nicht_gemerkt(monkeypatch):
    from boerdi.services.mcp import arg_resolvers as ar

    class _Antwort:
        choices = [type("C", (), {"message": type("M", (), {"content": "http://alt/380"})()})()]

    async def _llm(**_kw: Any) -> Any:
        _binde(url=_NEU)
        return _Antwort()

    monkeypatch.setattr(ar.llm, "chat_completion", _llm)
    ar.vokabular_vergessen()
    _binde()
    _mit_werkzeugen("lookup_vocabulary")
    ar._vokabular_des_servers()
    ar._label_to_uri_cache["discipline"]["mathematik"] = "http://alt/380"
    assert asyncio.run(ar._llm_vocab_match("discipline", "Mathe")) is None
    assert ar._llm_vocab_cache == {}
    ar.vokabular_vergessen()


def test_das_studio_sieht_die_betriebsadresse_nur_bereinigt(monkeypatch):
    """Review 10.12. (Befund 7): ``MCP_SERVER_URL`` kann Zugangsdaten oder einen Token tragen —
    sie standen im Hilfetext des Studios. Die Laufzeit behält die echte Adresse."""
    from boerdi.services.mcp import tool_descriptions

    geheim = "https://nutzer:geheim@wlo-mcp.intern:8443/mcp?token=abc#x"
    monkeypatch.setenv("MCP_SERVER_URL", geheim)
    get_settings.cache_clear()
    _binde()
    assert registry.load_mcp_servers()[0]["url"] == geheim  # Laufzeit unverändert
    [primaer] = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert primaer["url"] == ""  # leer = Vorgabe; zurückgespeichert bleibt es die Vorgabe
    assert primaer["url_vorgabe"] == "https://wlo-mcp.intern:8443/mcp"
    assert "geheim" not in str(primaer) and "token" not in str(primaer)


def test_eine_studio_adresse_bleibt_im_feld_stehen():
    from boerdi.services.mcp import tool_descriptions

    _binde(url=_NEU)
    [primaer] = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert primaer["url"] == _NEU and primaer["url_vorgabe"] == _VORGABE


def test_eine_wegen_des_wechsels_verworfene_liste_ist_kein_fehlversuch(monkeypatch):
    """Review 10.12. (NIT 8): sie warnte „keine Werkzeuge genannt“ und zählte zu den drei
    Fehlversuchen, nach denen der Stand verworfen wird."""
    async def _entdecken(url: str) -> dict[str, Any]:
        _binde(url=_NEU)  # Wechsel, während der alte Server antwortet
        return {"server": {"software": "edu-sharing-mcp"},
                "tools": [{"name": "search_all", "input_schema": {}}]}

    monkeypatch.setattr(transport, "discover_server", _entdecken)
    monkeypatch.setattr(faehigkeiten, "_gleich_neu_holen", lambda: None)
    _binde()
    assert asyncio.run(faehigkeiten.erkunden()) is False
    assert faehigkeiten._fehlversuche == 0


def test_ein_untauglicher_altbestand_zeigt_die_vorgabe_nur_bereinigt(monkeypatch):
    """Zweites Review 10.12.: mit einer ungültigen gespeicherten Adresse galt ``url_source``
    „studio“, die Vorgabe (womöglich mit Zugangsdaten) ging ungefiltert ins Studio."""
    from boerdi.services.mcp import tool_descriptions

    monkeypatch.setenv("MCP_SERVER_URL", "https://nutzer:geheim@wlo-mcp.intern/mcp")
    get_settings.cache_clear()
    _binde(url="http://alt.example/mcp")
    [primaer] = registry.load_mcp_servers()
    assert primaer["url_source"] == "env"
    [primaer] = asyncio.run(tool_descriptions.load_mcp_servers_with_descriptions())
    assert "geheim" not in str(primaer)


def test_das_geladene_vokabular_gilt_nach_einem_wechsel_nicht_mehr(vokabular):
    """Zweites Review 10.12.: die Prüfung in jedem Zug las die Speicher des alten Servers."""
    ar, _aufrufe = vokabular
    _binde()
    _mit_werkzeugen("lookup_vocabulary")
    asyncio.run(ar._ensure_label_cache("discipline"))
    assert ar.bezeichnung_im_geladenen_vokabular("discipline", "Mathematik") == "Mathematik"
    _binde(url=_NEU)  # Wechsel in einem anderen Prozess
    assert ar.bezeichnung_im_geladenen_vokabular("discipline", "Mathematik") is None


def test_anmeldewege_pruefen_die_studio_adresse_vor_dem_senden(monkeypatch):
    """Zweites Review 10.12.: ``/auth/status``, ``/auth/revoke`` und der Sitzungstausch schickten
    den Block der Person ohne erneute Adressprüfung an die Studio-Adresse."""
    import httpx

    from boerdi.services.mcp import anmelde_endpunkte, sitzung_tausch
    from boerdi.services.url_safety import UnsafeUrlError

    async def _intern(url: str) -> None:
        raise UnsafeUrlError("intern")

    gesendet: list[str] = []

    class _Client:
        def __init__(self, *_a: Any, **_k: Any) -> None: ...
        async def __aenter__(self): return self
        async def __aexit__(self, *_a: Any) -> None: ...
        async def get(self, url: str, **_k: Any):
            gesendet.append(url)
            raise httpx.ConnectError("x")

        async def post(self, url: str, **_k: Any):
            gesendet.append(url)
            raise httpx.ConnectError("x")

    monkeypatch.setattr(transport, "pruefe_hauptserver", _intern)
    monkeypatch.setattr(httpx, "AsyncClient", _Client)
    _binde(url=_NEU)
    assert asyncio.run(anmelde_endpunkte.status_abfragen("wlo2.x", 1.0))[0] == "unklar"
    assert asyncio.run(anmelde_endpunkte.widerrufen("wlo2.x", 1.0)) is None
    assert asyncio.run(sitzung_tausch.weiterreichen("c=1", "https://seite.example", "1.2.3.4")
                       ).status == 503
    assert gesendet == []


def test_auch_ein_weiterer_server_wird_beim_aufruf_erneut_geprueft(monkeypatch):
    """MCP-Review 2026-12-11, Befund 4: weitere Server der Liste wurden nur beim Speichern
    geprüft. Löst ihr Name später intern auf, ginge der Aufruf ins interne Netz."""
    from boerdi.services.url_safety import UnsafeUrlError
    zweit = "https://zweit.example.org/mcp"
    geprueft: list[str] = []
    verbunden: list[str] = []

    def _pruefe(url: str) -> None:
        geprueft.append(url)
        raise UnsafeUrlError("intern")

    def _verbinde(url: str, **_k: Any):
        verbunden.append(url)
        raise AssertionError("ohne Prüfung verbunden")

    monkeypatch.setattr(transport, "assert_public_url", _pruefe)
    monkeypatch.setattr(transport, "streamablehttp_client", _verbinde)
    transport._GEPRUEFT.clear()
    _binde()

    async def oeffne() -> None:
        async with transport._open_session(zweit):
            pass

    with pytest.raises(UnsafeUrlError):
        asyncio.run(oeffne())
    assert geprueft == [zweit] and verbunden == []


def test_die_bereitschaftsprobe_eines_weiteren_servers_wird_auch_geprueft(monkeypatch):
    """Befund 4: die Probe des Ausfall-Schalters (``GET /ready``) läuft vor dem Aufruf."""
    from boerdi.services.mcp import schutz
    from boerdi.services.url_safety import UnsafeUrlError
    gesendet: list[str] = []

    def _pruefe(url: str) -> None:
        raise UnsafeUrlError("intern")

    class _Client:
        def __init__(self, *_a: Any, **_k: Any) -> None: ...
        async def __aenter__(self): return self
        async def __aexit__(self, *_a: Any) -> None: ...
        async def get(self, url: str, **_k: Any):
            gesendet.append(url)
            raise AssertionError("ungeprüft gesendet")

    monkeypatch.setattr(transport, "assert_public_url", _pruefe)
    monkeypatch.setattr(httpx, "AsyncClient", _Client)
    transport._GEPRUEFT.clear()
    _binde()
    assert asyncio.run(schutz._bereit("https://zweit.example.org/mcp")) is False
    assert gesendet == []


def test_eine_abgewiesene_adresse_ist_ein_werkzeugfehler_ohne_wiederholung(monkeypatch):
    """2. Review 2026-12-11: ``UnsafeUrlError`` aus ``_open_session`` ist kein Programmfehler —
    Art ``tool`` (keine Wiederholung), nicht ``transport`` mit ERROR je Aufruf."""
    from boerdi.services.url_safety import UnsafeUrlError

    def _pruefe(_url: str) -> None:
        raise UnsafeUrlError("intern")

    monkeypatch.setattr(transport, "assert_public_url", _pruefe)
    transport._GEPRUEFT.clear()
    _binde()
    out = asyncio.run(transport._call_tool_gesendet("t", {}, "https://zweit.example.org/mcp"))
    assert out["error"]["kind"] == "tool"


def test_der_pruefspeicher_vergisst_abgelaufene_adressen(monkeypatch):
    """2. Review 2026-12-11: jede gesuchte Adresse blieb sonst für immer im Speicher."""
    monkeypatch.setattr(transport, "assert_public_url", lambda _url: None)
    transport._GEPRUEFT.clear()
    transport._GEPRUEFT["https://alt.example.org/mcp"] = -1_000_000.0
    asyncio.run(transport.pruefe_hauptserver("https://neu.example.org/mcp"))
    assert list(transport._GEPRUEFT) == ["https://neu.example.org/mcp"]


def test_ein_leerer_hauptserver_eintrag_zaehlt_als_hauptserver(monkeypatch):
    """2. Review 2026-12-11: ``""`` heißt die Vorgabe — eine Ablehnung dort verwirft die
    Anmeldung wie bisher."""
    from boerdi.services.mcp import client
    assert client._ist_hauptserver("") is True
    assert client._ist_hauptserver(transport.resolve_mcp_url() + "/") is True
    assert client._ist_hauptserver("https://zweit.example.org/mcp") is False
