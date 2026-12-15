"""TE-5: LLM-Naht (ein Reparaturversuch, json_object) und Treiber local/generator."""

from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest
from pydantic import BaseModel

from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import treiber
from boerdi.themenbaum_v2.verfahren import LlmSchrittFehler, llm_json_dienst
from boerdi.themenbaum_v2.verfahren.llm import json_mit_reparatur, strict_schema
from tests.helfer_themenbaum_verfahren import Attrappe, plan, titel


class Antwort(BaseModel):
    titel: str
    zahl: int


def _roh(*antworten: tuple[str | None, str | None]):
    aufrufe: list[tuple[list[dict], int]] = []
    rest = list(antworten)

    async def roh(nachrichten, budget):
        aufrufe.append((nachrichten, budget))
        return rest.pop(0)

    return roh, aufrufe


async def test_gueltiges_json_ein_aufruf_schema_am_ende():
    roh, aufrufe = _roh(('```json\n{"titel": "A", "zahl": 1}\n```', "stop"))
    r = await json_mit_reparatur(roh, "s", "SYS", "Frage", Antwort, 100)
    assert r == Antwort(titel="A", zahl=1) and len(aufrufe) == 1
    nachrichten = aufrufe[0][0]
    assert nachrichten[0] == {"role": "system", "content": "SYS"}
    assert nachrichten[1]["content"].startswith("Frage\n\nAntworte ausschließlich mit JSON")
    assert '"additionalProperties": false' in nachrichten[1]["content"]


async def test_kaputtes_json_genau_ein_reparaturversuch():
    roh, aufrufe = _roh(('{"titel": "A", "zahl": ', "stop"), ('{"titel": "A", "zahl": 2}', "stop"))
    r = await json_mit_reparatur(roh, "s", "SYS", "Frage", Antwort, 100)
    assert r.zahl == 2 and len(aufrufe) == 2
    zweite = aufrufe[1][0]
    assert zweite[2] == {"role": "assistant", "content": '{"titel": "A", "zahl": '}
    assert "kein gültiges JSON" in zweite[3]["content"]


async def test_zweimal_kaputt_wird_schrittfehler():
    roh, aufrufe = _roh(("nein", "stop"), ('{"titel": 3}', "stop"))
    with pytest.raises(LlmSchrittFehler) as e:
        await json_mit_reparatur(roh, "plan_structure", "SYS", "Frage", Antwort, 100)
    assert e.value.schritt == "plan_structure" and e.value.grund == "invalid_output"
    assert len(aufrufe) == 2


async def test_abbruch_an_der_grenze_mehr_budget_statt_reparatur():
    roh, aufrufe = _roh(('{"titel": "A"', "length"), ('{"titel": "A", "zahl": 3}', "stop"))
    await json_mit_reparatur(roh, "s", "SYS", "Frage", Antwort, 1000)
    assert [b for _, b in aufrufe] == [1000, 2000]
    assert len(aufrufe[1][0]) == 2                  # keine Reparaturnachricht


def test_strenges_schema():
    schema = strict_schema(Antwort)
    assert schema["required"] == ["titel", "zahl"] and schema["additionalProperties"] is False
    assert "title" not in schema


async def test_dienst_nutzt_chat_completion_mit_json_object(monkeypatch):
    from boerdi.services import llm

    gesehen: dict = {}

    async def falsch(**kw):
        gesehen.update(kw)
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content='{"titel": "B", "zahl": 4}'), finish_reason="stop")])

    monkeypatch.setattr(llm, "chat_completion", falsch)
    zaehler: dict = {}
    r = await llm_json_dienst(usage_acc=zaehler)("s", "SYS", "U", Antwort, 500)
    assert r == Antwort(titel="B", zahl=4)
    assert gesehen["response_format"] == {"type": "json_object"}
    assert gesehen["phase"] == "themenbaum_v2" and gesehen["usage_acc"] is zaehler
    assert gesehen["max_tokens"] == 500


# --- Treiber ----------------------------------------------------------------------------------

PHYSIK = plan(*[(t, [f"{t} {i}" for i in range(3)]) for t in ("Optik", "Mechanik", "Wärme",
                                                                "Elektrik", "Akustik")])
ANFRAGE = {"mode": "create", "use_case": "topic", "topic": "Physik"}


def _antwort_v2() -> dict:
    return {"metadata": {"title": "Physik", "description": "", "target_audience": "",
                         "created_at": "2026-12-15T10:00:00Z", "version": "v1",
                         "generation": {"mode": "create"}},
            "collection": [{"key": "k-optik", "title": "Optik", "shorttitle": "Optik",
                            "status": "new", "properties": {"cm:title": ["Optik"]},
                            "contents": [], "subcollections": []}],
            "unassigned": [], "changes": [], "questions": [{"text": "Mehr Tiefe?"}],
            "warnings": [{"code": "X", "message": "y"}]}


@pytest.fixture
def einstellungen(monkeypatch):
    def setze(**werte: str) -> None:
        for name, wert in werte.items():
            monkeypatch.setenv(name, wert)
        get_settings.cache_clear()

    yield setze
    get_settings.cache_clear()


def test_einstellungen_vorgaben():
    s = get_settings()
    # TV-4 (NV-4): ``classic`` entfällt, ``local`` ist die Vorgabe
    assert s.topic_tree_driver == "local" and s.topic_tree_generator_url == ""


@pytest.mark.parametrize("wert", ["classic", "CLASSIC", "unbekannt"])
def test_altes_classic_gilt_als_local_mit_warnung(einstellungen, caplog, wert):
    """TV-4: ein noch gesetzter alter Wert bricht den Start nicht."""
    import logging

    with caplog.at_level(logging.WARNING):
        einstellungen(TOPIC_TREE_DRIVER=wert)
        assert get_settings().topic_tree_driver == "local"
    assert "TOPIC_TREE_DRIVER" in caplog.text and "local" in caplog.text


@pytest.mark.parametrize("wert", ["local", " Generator ", ""])
def test_gueltige_werte_ohne_warnung(einstellungen, caplog, wert):
    import logging

    with caplog.at_level(logging.WARNING):
        einstellungen(TOPIC_TREE_DRIVER=wert)
        assert get_settings().topic_tree_driver == (wert.strip().lower() or "local")
    assert "TOPIC_TREE_DRIVER" not in caplog.text


async def test_treiber_local_ist_vorgabe(einstellungen):
    einstellungen()
    r = await treiber.erzeuge_baum(ANFRAGE, llm=Attrappe(plan_structure=PHYSIK))
    assert titel(r)[0] == "Optik"
    assert r["metadata"]["generation"]["generator_version"] == "boerdi-lokal-1"


async def test_treiber_generator_mit_b_api_schluessel(einstellungen):
    einstellungen(TOPIC_TREE_DRIVER="generator", B_API_BASE_URL="https://b-api.example.org/api",
                  TOPIC_TREE_GENERATOR_URL="https://b-api.example.org/ttg/",
                  B_API_KEY="test-schluessel")
    gesehen: list[httpx.Request] = []

    def antworte(req: httpx.Request) -> httpx.Response:
        gesehen.append(req)
        return httpx.Response(200, json=_antwort_v2())

    r = await treiber.erzeuge_baum(ANFRAGE, transport=httpx.MockTransport(antworte))
    assert str(gesehen[0].url) == "https://b-api.example.org/ttg/v2/topic-tree"
    assert gesehen[0].headers["X-API-KEY"] == "test-schluessel"
    assert json.loads(gesehen[0].content) == ANFRAGE
    assert titel(r) == ["Optik"]
    assert r["questions"] == [{"text": "Mehr Tiefe?"}]
    assert r["warnings"][0]["code"] == "X"


async def test_treiber_generator_fremder_host_ohne_schluessel(einstellungen):
    einstellungen(B_API_BASE_URL="https://b-api.example.org", B_API_KEY="test-schluessel",
                  TOPIC_TREE_GENERATOR_URL="http://ttg.intern:8000")
    gesehen: list[httpx.Request] = []

    def antworte(req: httpx.Request) -> httpx.Response:
        gesehen.append(req)
        return httpx.Response(200, json=_antwort_v2())

    await treiber.erzeuge_baum(ANFRAGE, treiber="generator",
                               transport=httpx.MockTransport(antworte))
    assert "X-API-KEY" not in gesehen[0].headers


async def test_review_kein_schluessel_ueber_http_auf_dem_b_api_host(einstellungen):
    einstellungen(B_API_BASE_URL="https://b-api.example.org/api", B_API_KEY="test-schluessel",
                  TOPIC_TREE_GENERATOR_URL="http://b-api.example.org/ttg")
    gesehen: list[httpx.Request] = []

    def antworte(req: httpx.Request) -> httpx.Response:
        gesehen.append(req)
        return httpx.Response(200, json=_antwort_v2())

    await treiber.erzeuge_baum(ANFRAGE, treiber="generator",
                               transport=httpx.MockTransport(antworte))
    assert "X-API-KEY" not in gesehen[0].headers


async def test_review_zeitueberschreitung_ist_eine_frist(einstellungen):
    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")

    def langsam(req: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("zu langsam", request=req)

    with pytest.raises(TimeoutError):
        await treiber.erzeuge_baum(ANFRAGE, treiber="generator", frist_s=1,
                                   transport=httpx.MockTransport(langsam))


async def test_generator_antwort_geht_durch_pruefe(einstellungen):
    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")
    roh = _antwort_v2()
    roh["collection"][0]["title"] = "x" * 300
    roh["collection"][0]["properties"]["ccm:taxonid"] = ["http://example.org/unbekannt"]
    r = await treiber.erzeuge_baum(ANFRAGE, treiber="generator", transport=httpx.MockTransport(
        lambda _r: httpx.Response(200, json=roh)))
    assert len(r["collection"][0]["title"]) <= 120
    assert "CHATBOT_LIMIT" in [w["code"] for w in r["warnings"]]


@pytest.mark.parametrize(("antwort", "code"), [
    (httpx.Response(502, text="Bad Gateway"), "GENERATOR_ERROR"),
    (httpx.Response(200, text="kein json"), "INVALID_RESPONSE"),
    (httpx.Response(200, json=[1, 2]), "INVALID_RESPONSE"),
    (httpx.Response(200, json={"collection": "kaputt"}), "INVALID_RESPONSE"),
])
async def test_generator_fehler_sind_klar(einstellungen, antwort, code):
    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")
    with pytest.raises(treiber.TreiberFehler) as e:
        await treiber.erzeuge_baum(ANFRAGE, treiber="generator",
                                   transport=httpx.MockTransport(lambda _r: antwort))
    assert e.value.code == code


async def test_generator_nicht_erreichbar(einstellungen):
    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")

    def kaputt(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("weg", request=req)

    with pytest.raises(treiber.TreiberFehler) as e:
        await treiber.erzeuge_baum(ANFRAGE, treiber="generator",
                                   transport=httpx.MockTransport(kaputt))
    assert e.value.code == "GENERATOR_UNREACHABLE"


async def test_generator_ohne_adresse(einstellungen):
    einstellungen()
    with pytest.raises(treiber.TreiberFehler) as e:
        await treiber.erzeuge_baum(ANFRAGE, treiber="generator")
    assert e.value.code == "GENERATOR_NOT_CONFIGURED"


async def test_generator_weist_kaputte_anfrage_vorher_ab(einstellungen):
    from boerdi.themenbaum_v2.verfahren import AnfrageFehler

    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")
    with pytest.raises(AnfrageFehler):
        await treiber.erzeuge_baum({"mode": "kaputt"}, treiber="generator",
                                   transport=httpx.MockTransport(lambda _r: pytest.fail()))
