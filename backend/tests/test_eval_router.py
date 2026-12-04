"""P7: eval router (generative + golden + read/analytics) — offline.

Two layers, both without Postgres:

* **Router wiring** — TestClient WITHOUT ``with`` (no lifespan → no DB),
  ``get_session`` overridden with a sentinel, every service fn faked at the
  router boundary (``boerdi.api.eval.<name>``). Pins the HTTP contract: DI session
  reaches the service, response passes through, auth is enforced, request/query
  models validate.
* **Service logic** — the pure + orchestration bits (estimate math, start-run
  validation/warnings, the golden runner wiring, the generative "not ported"
  fail) exercised directly with config/runner/finalize faked and a fake session.
  DB semantics themselves are pinned in the pg-gated test_eval_pg.py.

The eval runner is NEVER executed for real (no LLM keys): the golden runner and
``_finalize_run`` are always faked.
"""

from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import boerdi.api.eval as eval_api
import boerdi.services.eval.cost as eval_cost
import boerdi.services.eval.generative_run as generative_run
import boerdi.services.eval.golden as eval_golden
import boerdi.services.eval.golden_run as golden_run
import boerdi.services.eval_service as svc
from boerdi.api.deps import get_session
from boerdi.api.eval import GoldenRunRequest, StartRequest
from boerdi.main import create_app
from boerdi.settings import get_settings

_AUTH = {"X-Studio-Key": "k-studio-testkey"}
_SESSION = object()  # sentinel: whatever get_session yields must reach the service


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-testkey")
    get_settings.cache_clear()
    app = create_app()
    app.dependency_overrides[get_session] = lambda: _SESSION
    return TestClient(app)


def _fake_async(monkeypatch, name, result=None):
    calls: list[tuple] = []

    async def fake(*args, **kwargs):
        calls.append(args)
        return result

    monkeypatch.setattr(eval_api, name, fake)
    return calls


def _fake_sync(monkeypatch, name, result=None):
    calls: list[tuple] = []

    def fake(*args, **kwargs):
        calls.append(args)
        return result

    monkeypatch.setattr(eval_api, name, fake)
    return calls


# ── router wiring ────────────────────────────────────────────────────────


def test_config_returns_service_snapshot(client, monkeypatch):
    _fake_sync(monkeypatch, "list_personas_and_intents",
               {"personas": [{"id": "P-AND"}], "intents": [{"id": "I01"}]})
    r = client.get("/api/eval/config", headers=_AUTH)
    assert r.status_code == 200
    assert r.json() == {"personas": [{"id": "P-AND"}], "intents": [{"id": "I01"}]}


def test_estimate_passes_parsed_fields_to_service(client, monkeypatch):
    calls = _fake_sync(monkeypatch, "estimate", {"est_usd": 1.23})
    r = client.post("/api/eval/estimate",
                    json={"mode": "scenarios", "persona_ids": ["P-AND"],
                          "scenarios_per_combo": 4},
                    headers=_AUTH)
    assert r.status_code == 200
    assert r.json() == {"est_usd": 1.23}
    # (mode, persona_ids, intent_ids, scenarios_per_combo, turns_per_conv)
    assert calls == [("scenarios", ["P-AND"], [], 4, 3)]


def test_list_runs_passes_di_session_and_default_limit(client, monkeypatch):
    calls = _fake_async(monkeypatch, "list_runs", {"runs": []})
    r = client.get("/api/eval/runs", headers=_AUTH)
    assert r.status_code == 200 and r.json() == {"runs": []}
    assert calls == [(_SESSION, 50, None)]  # ST-7a: ohne Maschinen-Filter


def test_start_run_passes_session_factory_and_body(client, monkeypatch):
    calls = _fake_async(monkeypatch, "start_generative_run",
                        {"run_id": "eval-1", "status": "running"})
    r = client.post("/api/eval/runs", json={"mode": "both"}, headers=_AUTH)
    assert r.status_code == 200 and r.json()["run_id"] == "eval-1"
    (session, factory, req), = calls
    assert session is _SESSION
    assert factory is None  # no lifespan → app.state has no session_factory
    assert isinstance(req, StartRequest) and req.mode == "both"


def test_delete_runs_passes_status_mode_confirm(client, monkeypatch):
    calls = _fake_async(monkeypatch, "delete_runs",
                        {"deleted": 2, "filter": {"status": "failed", "mode": "golden"}})
    r = client.request("DELETE", "/api/eval/runs",
                       params={"status": "failed", "mode": "golden", "confirm": "true"},
                       headers=_AUTH)
    assert r.status_code == 200
    assert calls == [(_SESSION, "failed", "golden", True)]


def test_start_golden_run_passes_session_factory_and_body(client, monkeypatch):
    calls = _fake_async(monkeypatch, "start_golden_eval_run",
                        {"run_id": "eval-g", "status": "running", "mode": "golden"})
    r = client.post("/api/eval/runs/golden",
                    json={"flow_ids": ["GS-1"], "judge": False}, headers=_AUTH)
    assert r.status_code == 200 and r.json()["mode"] == "golden"
    (session, factory, req), = calls
    assert session is _SESSION and factory is None
    assert isinstance(req, GoldenRunRequest)
    assert req.flow_ids == ["GS-1"] and req.judge is False


def test_get_run_passes_run_id(client, monkeypatch):
    # ST-7b: das Detail kommt mit seinem Profil (Judge-Achsen, Dauer, Kosten).
    calls = _fake_async(monkeypatch, "get_run_with_profile",
                        {"id": "eval-1", "status": "done"})
    r = client.get("/api/eval/runs/eval-1", headers=_AUTH)
    assert r.status_code == 200 and r.json()["status"] == "done"
    assert calls == [(_SESSION, "eval-1")]


def test_bericht_md_ist_ein_markdown_download(client, monkeypatch):
    # Paket 13 (D3): derselbe Lauf wie GET /runs/{id}, als Markdown zum Weitergeben.
    calls = _fake_async(monkeypatch, "get_run_with_profile",
                        {"id": "eval-1", "status": "done", "summary": {}})
    r = client.get("/api/eval/runs/eval-1/bericht.md", headers=_AUTH)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/markdown")
    assert r.headers["content-disposition"] == 'attachment; filename="bericht-eval-1.md"'
    assert r.text.startswith("# Evaluationsbericht eval-1")
    assert calls == [(_SESSION, "eval-1")]


def test_bericht_md_dateiname_traegt_nur_kennungszeichen(client, monkeypatch):
    _fake_async(monkeypatch, "get_run_with_profile", {"id": 'a"b', "summary": {}})
    r = client.get("/api/eval/runs/a%22b/bericht.md", headers=_AUTH)
    assert r.headers["content-disposition"] == 'attachment; filename="bericht-a_b.md"'


def test_delete_run_passes_run_id(client, monkeypatch):
    calls = _fake_async(monkeypatch, "delete_run", {"deleted": "eval-1"})
    r = client.delete("/api/eval/runs/eval-1", headers=_AUTH)
    assert r.status_code == 200 and r.json() == {"deleted": "eval-1"}
    assert calls == [(_SESSION, "eval-1")]


def test_cancel_run_passes_run_id(client, monkeypatch):
    calls = _fake_async(monkeypatch, "cancel_run",
                        {"cancelled": "eval-1", "task_stopped": True})
    r = client.post("/api/eval/runs/eval-1/cancel", headers=_AUTH)
    assert r.status_code == 200
    assert r.json() == {"cancelled": "eval-1", "task_stopped": True}
    assert calls == [(_SESSION, "eval-1")]


def test_trends_passes_di_session_and_default_limit(client, monkeypatch):
    calls = _fake_async(monkeypatch, "get_trends", {"runs": []})
    r = client.get("/api/eval/trends", headers=_AUTH)
    assert r.status_code == 200 and r.json() == {"runs": []}
    assert calls == [(_SESSION, 10, None)]  # ST-7a: ohne Maschinen-Filter


def test_gold_flows_returns_service_payload(client, monkeypatch):
    _fake_sync(monkeypatch, "list_gold_flows", {"flows": [{"id": "GS-1"}], "count": 1})
    r = client.get("/api/eval/gold-flows", headers=_AUTH)
    assert r.status_code == 200 and r.json() == {"flows": [{"id": "GS-1"}], "count": 1}


def test_quality_logs_delete_passes_di_session(client, monkeypatch):
    calls = _fake_async(monkeypatch, "clear_eval_quality_logs",
                        {"deleted_eval_log_rows": 7})
    r = client.delete("/api/eval/quality-logs", headers=_AUTH)
    assert r.status_code == 200 and r.json() == {"deleted_eval_log_rows": 7}
    assert calls == [(_SESSION,)]


def test_pattern_usage_passes_since_and_scope(client, monkeypatch):
    calls = _fake_async(monkeypatch, "pattern_usage_stats", {"triples": [], "total": 0})
    r = client.get("/api/eval/analytics/pattern-usage",
                   params={"since": "2026-07-01T00:00:00+00:00", "scope": "eval"},
                   headers=_AUTH)
    assert r.status_code == 200
    assert calls == [(_SESSION, "2026-07-01T00:00:00+00:00", "eval")]


def test_pattern_usage_scope_defaults_to_all(client, monkeypatch):
    calls = _fake_async(monkeypatch, "pattern_usage_stats", {"triples": []})
    client.get("/api/eval/analytics/pattern-usage", headers=_AUTH)
    assert calls == [(_SESSION, None, "all")]


# ── request/query validation ─────────────────────────────────────────────


def test_estimate_rejects_bad_mode(client):
    r = client.post("/api/eval/estimate", json={"mode": "bogus"}, headers=_AUTH)
    assert r.status_code == 422


def test_estimate_rejects_out_of_range_scenarios(client):
    r = client.post("/api/eval/estimate",
                    json={"scenarios_per_combo": 99}, headers=_AUTH)
    assert r.status_code == 422


def test_list_runs_limit_bounds(client, monkeypatch):
    _fake_async(monkeypatch, "list_runs", {"runs": []})
    assert client.get("/api/eval/runs", params={"limit": 0}, headers=_AUTH).status_code == 422
    assert client.get("/api/eval/runs", params={"limit": 999}, headers=_AUTH).status_code == 422


def test_trends_limit_lower_bound(client, monkeypatch):
    _fake_async(monkeypatch, "get_trends", {"runs": []})
    assert client.get("/api/eval/trends", params={"limit": 1}, headers=_AUTH).status_code == 422


# ── auth ──────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/api/eval/config", None),
        ("POST", "/api/eval/estimate", {}),
        ("GET", "/api/eval/runs", None),
        ("POST", "/api/eval/runs", {}),
        ("DELETE", "/api/eval/runs", None),
        ("POST", "/api/eval/runs/golden", {}),
        ("GET", "/api/eval/runs/eval-1", None),
        ("GET", "/api/eval/runs/eval-1/bericht.md", None),
        ("DELETE", "/api/eval/runs/eval-1", None),
        ("GET", "/api/eval/trends", None),
        ("GET", "/api/eval/gold-flows", None),
        ("DELETE", "/api/eval/quality-logs", None),
        ("GET", "/api/eval/analytics/pattern-usage", None),
    ],
)
def test_endpoints_require_studio_key(client, method, path, body):
    # STUDIO_API_KEY is configured (fixture) → a request without the header is 401.
    r = client.request(method, path, json=body)
    assert r.status_code == 401


# ── service: estimate math ────────────────────────────────────────────────


def _preise(monkeypatch, models: dict, currency: str = "EUR") -> None:
    """Preistafel und Modelle der Schätzung (Paket 7, K7): Chat ``m-chat``,
    Simulator und Bewerter ``m-klein``."""
    from boerdi.domain.config_models.pricing import PricingArea
    monkeypatch.setattr(eval_cost, "load_pricing",
                        lambda: PricingArea(currency=currency, models=models))
    monkeypatch.setattr(eval_cost, "get_chat_model", lambda: "m-chat")
    monkeypatch.setattr(eval_cost, "simulator_model", lambda: "m-klein")
    monkeypatch.setattr(eval_cost, "judge_model", lambda: "m-klein")


def test_service_estimate_both_mode_counts(monkeypatch):
    monkeypatch.setattr(eval_cost, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "a"}, {"id": "b"}],
                                 "intents": [{"id": "x"}]})
    _preise(monkeypatch, {"m-chat": {"input": 1.0, "output": 4.0},
                          "m-klein": {"input": 0.5, "output": 2.0}})
    out = svc.estimate("both", [], [], 2, 3)
    # combos=2; scenarios=2*2=4; convs=2; conv_turns=6; total=10
    assert out["scenarios"] == 4
    assert out["conversations"] == 2
    assert out["total_turns"] == 10
    assert out["chat_calls"] == 10
    assert out["judge_calls"] == 10
    assert out["simulator_calls"] == 8  # sim_gen=2 + sim_turn=6
    # Paket 7 (K7): bepreist nach der Preistafel, in ihrer Währung, ohne Umrechnung.
    # Chat-Zug 12 000 + 900 Token → 0,0156; kleiner Aufruf 2 500 + 300 → 0,00185.
    # 10 · 0,0156 + 18 · 0,00185 = 0,1893.
    assert out["currency"] == "EUR"
    assert out["est"] == "0.189300"
    assert out["est_min"] == "0.113580"
    assert out["est_max"] == "0.378600"
    assert out["price_missing"] == []
    assert not any(k.startswith("est_usd") for k in out)


def test_service_estimate_ohne_gepflegten_preis_keine_zahl(monkeypatch):
    """Ein erfundener Preis wäre schlimmer als keiner (Seed-Kopf der Preistafel)."""
    monkeypatch.setattr(eval_cost, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "a"}], "intents": [{"id": "x"}]})
    _preise(monkeypatch, {"m-chat": {"input": 1.0, "output": 4.0}})
    out = svc.estimate("both", [], [], 1, 1)
    assert out["est"] is None and out["est_min"] is None and out["est_max"] is None
    assert out["price_missing"] == ["m-klein"]
    assert out["chat_calls"] == 2  # die Anzahlen bleiben


def test_service_estimate_nennt_jedes_modell_ohne_preis_einmal(monkeypatch):
    monkeypatch.setattr(eval_cost, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "a"}], "intents": [{"id": "x"}]})
    _preise(monkeypatch, {"m-chat": {"input": 1.0, "output": 4.0}})
    monkeypatch.setattr(eval_cost, "simulator_model", lambda: "m-sim")
    out = svc.estimate("both", [], [], 1, 1)
    assert out["price_missing"] == ["m-klein", "m-sim"]


def test_service_estimate_ohne_preistafel(monkeypatch):
    monkeypatch.setattr(eval_cost, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "a"}], "intents": [{"id": "x"}]})
    _preise(monkeypatch, {})
    monkeypatch.setattr(eval_cost, "load_pricing", lambda: None)
    out = svc.estimate("both", [], [], 1, 1)
    assert out["currency"] is None and out["est"] is None
    assert out["price_missing"] == ["m-chat", "m-klein"]


def test_service_estimate_explicit_ids_override_config(monkeypatch):
    monkeypatch.setattr(eval_cost, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "a"}], "intents": [{"id": "x"}]})
    out = svc.estimate("scenarios", ["p1", "p2", "p3"], ["i1", "i2"], 1, 3)
    # n_p=3, n_i=2 → combos=6; scenarios=6; convs=0 (scenarios mode)
    assert out["scenarios"] == 6
    assert out["conversations"] == 0
    assert out["total_turns"] == 6


# ── service: fake session + no-op guard/spawn helpers ─────────────────────


class _FakeSession:
    def __init__(self):
        self.added: list = []
        self.commits = 0

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.commits += 1


class _FakeCtx:
    async def __aenter__(self):
        return "S"

    async def __aexit__(self, *exc):
        return False


def _patch_guard_and_spawn(monkeypatch, mod):
    """Patch guard + spawn in ``mod`` — the module owning the start function under
    test (``generative_run`` or ``golden_run``). Both resolve these names in their
    own globals, so the patch has to land where the caller lives, not on the
    ``eval_service`` facade that merely re-exports them."""
    spawned: list = []

    async def no_running(_session):
        return None

    def spawn(coro):
        spawned.append(coro)
        coro.close()  # we never run it; close to avoid "never awaited" warnings
        # Der echte _spawn_background gibt den Task zurück (Abbruch-Registry
        # 2026-08-22) — der Fake erfüllt den Vertrag mit einem No-op-Task.
        return asyncio.create_task(asyncio.sleep(0))

    async def reachable():
        return None

    monkeypatch.setattr(mod, "_ensure_no_running_run", no_running)
    # Preflight (Review-Nachlauf 2026-08-22): offline gibt es keinen Chat —
    # der echte Erreichbarkeits-Check bräche jeden Start-Test mit 502 ab.
    monkeypatch.setattr(mod, "_ensure_chat_reachable", reachable)
    monkeypatch.setattr(mod, "_spawn_background", spawn)
    return spawned


# ── service: generative start (validation faithful, execution not ported) ──


def test_start_generative_run_happy_path(monkeypatch):
    monkeypatch.setattr(generative_run, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "P-AND"}, {"id": "P-LEH"}],
                                 "intents": [{"id": "I01"}, {"id": "I03"}]})
    spawned = _patch_guard_and_spawn(monkeypatch, generative_run)
    session = _FakeSession()
    req = StartRequest(mode="both", persona_ids=["P-AND"], intent_ids=["I03"])
    out = asyncio.run(svc.start_generative_run(session, None, req))
    assert out["status"] == "running"
    assert out["run_id"].startswith("eval-")
    assert out["personas_used"] == ["P-AND"]
    assert out["intents_used"] == ["I03"]
    assert out["warnings"] == []
    # a running generative row was persisted + a background job spawned
    assert len(session.added) == 1 and session.commits == 1
    row = session.added[0]
    assert row.mode == "generative" and row.status == "running"
    assert row.config["personas"] == ["P-AND"] and row.config["intents"] == ["I03"]
    assert len(spawned) == 1


def test_start_generative_run_warns_on_unknown_ids(monkeypatch):
    monkeypatch.setattr(generative_run, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "P-AND"}], "intents": [{"id": "I01"}]})
    _patch_guard_and_spawn(monkeypatch, generative_run)
    req = StartRequest(persona_ids=["P-AND", "P-XXX"], intent_ids=["I01"])
    out = asyncio.run(svc.start_generative_run(_FakeSession(), None, req))
    assert out["personas_used"] == ["P-AND"]
    assert out["warnings"] == ["Unknown persona IDs ignored: ['P-XXX']"]


def test_start_generative_run_400_when_filter_matches_nothing(monkeypatch):
    monkeypatch.setattr(generative_run, "list_personas_and_intents",
                        lambda: {"personas": [{"id": "P-AND"}], "intents": [{"id": "I01"}]})
    _patch_guard_and_spawn(monkeypatch, generative_run)
    req = StartRequest(persona_ids=["P-NONE"])
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.start_generative_run(_FakeSession(), None, req))
    assert ei.value.status_code == 400


def _run_generative(monkeypatch, factory, **over):
    """Drive the background job with the engine faked at the service boundary."""
    captured: dict = {}

    async def fake_finalize(session, run_id, **kw):
        captured["run_id"] = run_id
        captured.update(kw)

    monkeypatch.setattr(generative_run, "_finalize_run", fake_finalize)
    kwargs = dict(
        mode="scenarios", personas=[{"id": "P-AND"}], intents=[{"id": "I01"}],
        scenarios_per_combo=1, turns_per_conv=3, target_turns=1,
    )
    kwargs.update(over)
    asyncio.run(svc._execute_generative_run(factory, "eval-9", **kwargs))
    return captured


def test_execute_generative_run_persists_the_engine_result(monkeypatch):
    async def fake_execute(*, conversations, **kw):
        conversations.append({"kind": "scenario", "turns": []})
        return {"total_judged_turns": 4, "avg_score": 0.75,
                "classification_metrics": {"persona_correct_rate": 0.5}}

    monkeypatch.setattr(generative_run.runner, "execute_run", fake_execute)
    captured = _run_generative(monkeypatch, lambda: _FakeCtx())
    assert captured["status"] == "done"
    assert captured["total_turns"] == 4
    assert captured["avg_score"] == 0.75
    # The key GET /eval/trends reads must reach the row.
    assert "classification_metrics" in captured["summary"]
    assert len(captured["conversations"]) == 1


def test_execute_generative_run_keeps_partial_conversations_on_failure(monkeypatch):
    """A run that dies after 100 of 144 combos is still worth reading."""
    async def fake_execute(*, conversations, **kw):
        conversations.append({"kind": "scenario", "persona_id": "P-AND",
                              "intent_id": "I01", "turns": []})
        raise RuntimeError("provider weg")

    monkeypatch.setattr(generative_run.runner, "execute_run", fake_execute)
    captured = _run_generative(monkeypatch, lambda: _FakeCtx())
    assert captured["status"] == "failed"
    assert captured["error_message"] == "provider weg"
    assert len(captured["conversations"]) == 1
    assert "provider weg" in captured["summary"]["current_activity"]


def test_execute_generative_run_without_factory_is_noop(monkeypatch):
    called: list = []

    async def fake_execute(**kw):
        called.append(1)

    monkeypatch.setattr(generative_run.runner, "execute_run", fake_execute)
    captured = _run_generative(monkeypatch, None)
    assert called == [] and captured == {}


def test_progress_writer_throttles_the_transcript(monkeypatch):
    """Summary on every write, transcript only every 5th — ALT's ratio.

    ALT tracked this counter in a module-global dict keyed by run id; here it is
    closure state, so two runs in one process cannot share a counter.
    """
    rows: list[dict] = []

    class Row:
        def __init__(self):
            self.totals, self.summary, self.conversations = {}, {}, None
            # Seit dem Abbruch-Fix (2026-08-22) liest der Schreiber den Status
            # mit: er ist der Prüfpunkt, an dem ein Lauf einen Stopp aus einem
            # ANDEREN Prozess bemerkt. Hier der ungestörte Fall.
            self.status = "running"

    row = Row()

    class Ctx:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def execute(self, *a):
            class R:
                def scalar_one_or_none(self_inner):
                    return row
            return R()

        async def commit(self):
            rows.append({"conversations": row.conversations,
                         "activity": row.summary.get("current_activity")})

    monkeypatch.setattr(
        generative_run.runner, "build_summary",
        lambda conv, target, activity: {
            "total_judged_turns": len(conv), "avg_score": 0.5,
            "current_activity": activity, "target_turns": target,
        },
    )
    progress = svc._progress_writer(lambda: Ctx(), "eval-9", 10)
    for i in range(5):
        asyncio.run(progress([{"turns": []}], f"Schritt {i}"))

    assert [r["activity"] for r in rows] == [f"Schritt {i}" for i in range(5)]
    # Writes 1-4 leave the transcript untouched; the 5th stores it.
    assert [r["conversations"] is None for r in rows] == [
        True, True, True, True, False,
    ]


def test_progress_write_failure_does_not_kill_the_run(monkeypatch):
    class Boom:
        async def __aenter__(self):
            raise RuntimeError("db weg")

        async def __aexit__(self, *a):
            return False

    monkeypatch.setattr(
        generative_run.runner, "build_summary",
        lambda conv, target, activity: {"total_judged_turns": 0, "avg_score": 0.0},
    )
    progress = svc._progress_writer(lambda: Boom(), "eval-9", 10)
    asyncio.run(progress([], "Schritt"))  # must not raise


# ── service: golden start + LIVE runner wiring ────────────────────────────


def _golden_flows():
    # GS-1 in v2-Form (zielgruppe, keine intents), GS-2 in Alt-Form — der
    # Start-Weg liest beide, solange ein gespeicherter Config-Stand noch v1
    # sein kann (Seed-Import ist Nutzer-Domäne).
    return [
        {"id": "GS-1", "zielgruppe": "P-LEH", "erwartung": "e",
         "turns": [{"message": "hallo", "anwendungsfall": "suchen"},
                   {"message": "mehr", "anwendungsfall": "suchen"}]},
        {"id": "GS-2", "persona": "P-AND", "intents": ["I01"], "erwartung": "e",
         "turns": [{"message": "hi", "anwendungsfall": "orientieren"}]},
    ]


def test_start_golden_run_happy_path(monkeypatch):
    monkeypatch.setattr(golden_run, "load_gold_flows", _golden_flows)
    spawned = _patch_guard_and_spawn(monkeypatch, golden_run)
    session = _FakeSession()
    out = asyncio.run(svc.start_golden_eval_run(session, None,
                                                GoldenRunRequest(judge=True)))
    assert out["status"] == "running" and out["mode"] == "golden"
    assert out["flows_used"] == ["GS-1", "GS-2"]
    assert out["turns_total"] == 3  # 2 + 1 turns
    assert out["judge"] is True and out["warnings"] == []
    row = session.added[0]
    assert row.mode == "golden" and row.status == "running"
    assert row.config["flows"] == ["GS-1", "GS-2"]
    assert row.config["personas"] == ["P-AND", "P-LEH"]  # sorted
    assert len(spawned) == 1


def test_start_golden_run_filters_and_warns(monkeypatch):
    monkeypatch.setattr(golden_run, "load_gold_flows", _golden_flows)
    _patch_guard_and_spawn(monkeypatch, golden_run)
    out = asyncio.run(svc.start_golden_eval_run(
        _FakeSession(), None, GoldenRunRequest(flow_ids=["GS-2", "GS-99"])))
    assert out["flows_used"] == ["GS-2"]
    assert out["warnings"] == ["Unbekannte Flow-IDs ignoriert: ['GS-99']"]
    assert out["turns_total"] == 1


def test_start_golden_run_400_when_no_flows_configured(monkeypatch):
    monkeypatch.setattr(golden_run, "load_gold_flows", lambda: [])
    _patch_guard_and_spawn(monkeypatch, golden_run)
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.start_golden_eval_run(_FakeSession(), None, GoldenRunRequest()))
    assert ei.value.status_code == 400


def test_start_golden_run_400_when_filter_matches_nothing(monkeypatch):
    monkeypatch.setattr(golden_run, "load_gold_flows", _golden_flows)
    _patch_guard_and_spawn(monkeypatch, golden_run)
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.start_golden_eval_run(
            _FakeSession(), None, GoldenRunRequest(flow_ids=["GS-nope"])))
    assert ei.value.status_code == 400


def _golden_convs():
    return [{"kind": "golden", "flow_id": "GS-1", "persona_id": "P-SYN",
             "intent_id": "I-SYN", "turns": [
                 {"user": "hallo", "bot": "antwort", "debug": {"pattern": "M-SYN (z)"},
                  "expected_persona": "P-SYN", "expected_intent": "I-SYN",
                  "golden": {"checks": {}}},
             ]}]


def _wire_golden(monkeypatch, *, judge=None):
    """Patch the golden run's four seams and return (runner, captured summary)."""
    convs = _golden_convs()
    metrics = {"overall_pass_rate": 0.9, "turns": 3, "flows": 2}

    class FakeRunner:
        def __init__(self):
            self.url = None
            self.headers = None
            # Feedback 2026-08-22: der Job ruft run_flows jetzt JE Flow auf
            # (Zwischenstände) — die Attrappe zeichnet jeden Aufruf auf und
            # liefert wie der echte Runner nur Konversationen der übergebenen
            # Flows (Lehre A4b: Attrappen folgen dem echten Verhalten).
            self.calls: list[list[dict]] = []

        async def run_flows(self, url, f, *, headers=None, ui_module=None):
            self.url, self.headers = url, headers
            self.calls.append(list(f))
            ids = {str(x.get("id")) for x in f}
            return [c for c in convs if c["flow_id"] in ids]

        def aggregate_golden(self, c):
            assert [x["flow_id"] for x in c] == [x["flow_id"] for x in convs]
            return metrics

    fake_runner = FakeRunner()
    monkeypatch.setattr(golden_run, "_load_golden_runner", lambda: fake_runner)

    progress: list[dict] = []

    async def fake_progress(session_factory, run_id, **kw):
        progress.append({"run_id": run_id, **kw})
        # Der Zwischenstand-Schreiber meldet seit dem Abbruch-Fix (2026-08-22)
        # zurück, ob der Lauf NOCH LÄUFT; ``False`` beendet ihn. Diese
        # Attrappe steht für den ungestörten Lauf. Dass ein ``False`` den Lauf
        # wirklich anhält, prüft test_eval_pg gegen die echte Datenbank.
        return True

    monkeypatch.setattr(golden_run, "_write_golden_progress", fake_progress)
    monkeypatch.setattr(eval_golden, "load_persona_definitions",
                        lambda: [{"id": "P-SYN", "label": "Synth", "description": ""}])
    monkeypatch.setattr(eval_golden, "_persona_erwartungen", lambda pid: "")
    # Paket 13 (C5): ``judge`` ist der Zug-Judge v2; das Ablauf-Urteil antwortet fest.
    if judge is not None:
        monkeypatch.setattr(eval_golden, "judge_zug", judge)

        async def ablauf(gespraech, zielgruppe, *, usage_acc=None):
            return {"gesamt": 4, "statement": "ok"}

        monkeypatch.setattr(eval_golden, "judge_ablauf", ablauf)

    captured: dict = {"progress": progress}

    async def fake_finalize(session, run_id, **kw):
        captured["run_id"] = run_id
        captured.update(kw)

    monkeypatch.setattr(golden_run, "_finalize_run", fake_finalize)
    monkeypatch.setattr(golden_run, "run_conditions", _offline_conditions)
    return fake_runner, convs, metrics, captured


async def _offline_conditions(*, judge_enabled, engine="default", flows=None,
                              ui_module=None):
    """K0-2: die echten Messbedingungen holen den Master-Skill per MCP — offline
    eine feste Antwort (was sie enthalten, prüft test_golden_messdaten.py)."""
    return {"chat_model": "fake", "judge_model": ""}


def test_execute_golden_run_uses_ported_runner_and_persists_done(monkeypatch):
    flows = _golden_flows()
    judge_calls: list[tuple] = []

    async def fake_judge(gespraech, index, zielgruppe, *, usage_acc=None):
        judge_calls.append((zielgruppe["id"], index, gespraech["turns"][index]["user"]))
        return {"total": 0.5, "notes": ""}

    fake_runner, convs, metrics, captured = _wire_golden(monkeypatch, judge=fake_judge)
    monkeypatch.setenv("EVAL_CHAT_URL", "http://backend:8100/api/chat")

    asyncio.run(svc._execute_golden_run(lambda: _FakeCtx(), "eval-g", flows, True))

    assert fake_runner.url == "http://backend:8100/api/chat"
    # Feedback 2026-08-22: je Flow EIN Runner-Aufruf (Zwischenstände) — in
    # Reihenfolge und mit genau diesem einen Flow.
    assert [[x["id"] for x in call] for call in fake_runner.calls] == [
        [f["id"]] for f in flows
    ]
    # Ohne Engine-Wahl KEINE Engine-Kopfzeile — der Lauf misst die
    # Server-Vorgabe. Die Marke „automatisiert“ geht an jede Adresse (R8),
    # der Studio-Schlüssel nicht an den fremden Host.
    assert fake_runner.headers == {"X-Boerdi-Automatisch": "1"}
    assert captured["summary"]["engine"] == "default"
    assert captured["status"] == "done"
    assert captured["total_turns"] == 3
    assert captured["conversations"] == [convs[0]]
    # The judge ran for real (C3) — it used to be a "not ported" note.
    assert judge_calls == [("P-SYN", 0, "hallo")]
    assert convs[0]["urteil"] == {"gesamt": 4, "statement": "ok"}
    assert convs[0]["turns"][0]["judge"]["total"] == 0.5
    assert captured["summary"]["judge_avg"] == 0.5
    # …and the headline stayed the deterministic hard pass rate.
    assert captured["avg_score"] == 0.9
    assert captured["summary"]["avg_score"] == 0.9
    assert captured["summary"]["golden_metrics"] is metrics
    assert metrics["judge_avg"] == 0.5 and metrics["judged_turns"] == 1
    # Gold runs feed the trend series too — the source is written here.
    assert "classification_metrics" in captured["summary"]


def test_execute_golden_run_schreibt_zwischenstand_je_flow(monkeypatch):
    """Feedback 2026-08-22: run_flows lief als EIN Block — die Lauf-Liste
    stand bis zum Finale auf „0 von N Turns" und das Detail zeigte keinerlei
    Teil-Transkripte. Jetzt gibt es je Flow einen Zwischenstand (und mit
    Judge einen weiteren vor der Bewertungsphase)."""
    fake_runner, convs, _, captured = _wire_golden(monkeypatch)
    flows = _golden_flows()

    asyncio.run(svc._execute_golden_run(lambda: _FakeCtx(), "eval-g", flows, False))

    writes = captured["progress"]
    assert len(writes) == len(flows)
    assert writes[0]["activity"].startswith("Flow 1/2: GS-1")
    assert writes[1]["activity"].startswith("Flow 2/2: GS-2")
    # Der Zwischenstand trägt die bis dahin gesammelten Transkripte + Zähler.
    assert writes[0]["turns_done"] == 1  # convs enthält nur den GS-1-Turn
    assert writes[0]["conversations"] == [convs[0]]
    assert writes[0]["target_turns"] == 3

    # Mit Judge kommt VOR der Bewertung ein weiterer Zwischenstand dazu.
    async def fake_judge(gespraech, index, zielgruppe, *, usage_acc=None):
        return {"total": 1.0, "notes": ""}

    fake_runner2, _, _, captured2 = _wire_golden(monkeypatch, judge=fake_judge)
    asyncio.run(svc._execute_golden_run(lambda: _FakeCtx(), "eval-g2", flows, True))
    judge_writes = [w for w in captured2["progress"] if "Judge" in w["activity"]]
    assert len(judge_writes) == 1


def test_execute_golden_run_passes_the_engine_header(monkeypatch):
    """GV5 — der Kernbefund des Plans: bis dahin rief der Studio-Gold-Lauf den
    Runner OHNE Kopfzeilen und maß still die Vorgabe aus engine.yaml, egal
    was man messen wollte."""
    fake_runner, _, _, captured = _wire_golden(monkeypatch)

    asyncio.run(svc._execute_golden_run(
        lambda: _FakeCtx(), "eval-g", _golden_flows(), False, engine="agent"))

    # Review 7, MAJOR-1: dazu die Marke „automatisiert“ (eigene Anlage; Schlüssel, falls gesetzt)
    assert fake_runner.headers["X-Boerdi-Engine"] == "agent"
    assert fake_runner.headers["X-Boerdi-Automatisch"] == "1"
    assert captured["summary"]["engine"] == "agent"


def test_start_golden_run_stores_and_reports_the_engine(monkeypatch):
    monkeypatch.setattr(golden_run, "load_gold_flows", _golden_flows)
    _patch_guard_and_spawn(monkeypatch, golden_run)
    session = _FakeSession()

    out = asyncio.run(svc.start_golden_eval_run(
        session, None, GoldenRunRequest(engine="agent")))

    assert out["engine"] == "agent"
    assert session.added[0].config["engine"] == "agent"


def test_hybrid_ist_keine_engine_fuer_den_goldlauf_mehr():
    """K1-1 (2026-09-27): ein Goldlauf misst die Maschine, die er nennt. Still
    als ``agent`` gemessen, stünde im Bericht ein Hybrid, den es nicht gibt —
    anders als im Chat, wo die Kopfzeile ``hybrid`` weiter als ``agent`` gilt."""
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        GoldenRunRequest(engine="hybrid")


def test_start_golden_run_nennt_das_judge_modell(monkeypatch):
    """K0-2: ``judge_model`` stand hart auf "" — die Lauf-Details verschwiegen,
    wer bewertet hat."""
    monkeypatch.setattr(golden_run, "load_gold_flows", _golden_flows)
    monkeypatch.setattr(golden_run, "judge_model", lambda: "gpt-4o-mini")
    _patch_guard_and_spawn(monkeypatch, golden_run)
    mit, ohne = _FakeSession(), _FakeSession()

    asyncio.run(svc.start_golden_eval_run(mit, None, GoldenRunRequest(judge=True)))
    asyncio.run(svc.start_golden_eval_run(ohne, None, GoldenRunRequest(judge=False)))

    assert mit.added[0].config["judge_model"] == "gpt-4o-mini"
    assert ohne.added[0].config["judge_model"] == ""


def test_golden_run_request_rejects_unknown_engine(client, monkeypatch):
    _fake_async(monkeypatch, "start_golden_eval_run", {"run_id": "x"})
    r = client.post("/api/eval/runs/golden", json={"engine": "warp"},
                    headers=_AUTH)
    assert r.status_code == 422


def test_execute_golden_run_keeps_the_transcript_when_judging_fails(monkeypatch):
    """The flows have already cost ~40 real chat turns by the time the judge
    runs. A judge outage must not throw that away."""
    _, convs, _, captured = _wire_golden(monkeypatch)

    async def boom(_conversations, *, usage_acc=None):
        raise RuntimeError("judge model not deployed")

    monkeypatch.setattr(eval_golden, "bewerte_gespraeche", boom)
    asyncio.run(svc._execute_golden_run(
        lambda: _FakeCtx(), "eval-g", _golden_flows(), True))

    assert captured["status"] == "failed"
    assert "judge model not deployed" in captured["error_message"]
    assert captured["conversations"] == [convs[0]]


def test_execute_golden_run_without_judge_calls_no_llm(monkeypatch):
    async def forbidden_judge(*a, **k):  # pragma: no cover - must not run
        raise AssertionError("judge must not be called when judge=False")

    _, convs, metrics, captured = _wire_golden(monkeypatch, judge=forbidden_judge)

    asyncio.run(svc._execute_golden_run(
        lambda: _FakeCtx(), "eval-g", _golden_flows(), False))

    assert captured["status"] == "done"
    assert "judge" not in convs[0]["turns"][0]
    assert "judge_avg" not in captured["summary"] and "judge_avg" not in metrics
    assert captured["summary"]["avg_score"] == 0.9  # unchanged headline


def test_execute_golden_run_persists_failure_on_runner_error(monkeypatch):
    def boom():
        raise RuntimeError("chat backend down")

    class FakeRunner:
        async def run_flows(self, url, f, *, headers=None, ui_module=None):
            boom()

        def aggregate_golden(self, c):  # pragma: no cover - not reached
            return {}

    monkeypatch.setattr(golden_run, "_load_golden_runner", lambda: FakeRunner())
    captured: dict = {}

    async def fake_finalize(session, run_id, **kw):
        captured.update(kw)

    monkeypatch.setattr(golden_run, "_finalize_run", fake_finalize)
    monkeypatch.setattr(golden_run, "run_conditions", _offline_conditions)
    asyncio.run(svc._execute_golden_run(lambda: _FakeCtx(), "eval-g",
                                        _golden_flows(), False))
    assert captured["status"] == "failed"
    assert "chat backend down" in captured["error_message"]


# ── service: Runner-Pfad-Auflösung (Prod-Befund 2026-08-22) ───────────────


def test_runner_path_bevorzugt_die_umgebung(monkeypatch):
    """Im Prod-Image ist das Paket in die venv INSTALLIERT — die Quellbaum-
    Arithmetik (parents[5]) ergab dort '/app/.venv/lib/evals/run_golden.py'
    und jeder Gold-Lauf starb sofort mit Errno 2. Die Umgebung muss gewinnen;
    das Dockerfile setzt sie auf die mitkopierte Datei."""
    monkeypatch.setenv("EVAL_RUNNER_PATH", "/app/evals/run_golden.py")
    assert golden_run._runner_path().as_posix().endswith("/app/evals/run_golden.py")


def test_runner_path_faellt_auf_den_quellbaum(monkeypatch):
    monkeypatch.delenv("EVAL_RUNNER_PATH", raising=False)
    pfad = golden_run._runner_path()
    assert pfad.name == "run_golden.py" and pfad.parent.name == "evals"
    assert pfad.exists()  # im Quellbaum liegt die Datei wirklich dort


def test_load_golden_runner_nennt_die_stellschraube(monkeypatch):
    """Fehlt die Datei, nennt der Fehler EVAL_RUNNER_PATH — der rohe Errno 2
    aus exec_module verriet einem Betreiber nicht, woran er drehen kann."""
    monkeypatch.setenv("EVAL_RUNNER_PATH", "/gibt/es/nicht/run_golden.py")
    monkeypatch.setattr(golden_run, "_runner_mod", None)
    with pytest.raises(RuntimeError) as ei:
        golden_run._load_golden_runner()
    assert "EVAL_RUNNER_PATH" in str(ei.value)


# ── service: bulk delete confirm guard (pre-DB) ───────────────────────────


def test_delete_runs_requires_confirm_without_filter():
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.delete_runs(_FakeSession(), None, None, False))
    assert ei.value.status_code == 400


def test_start_golden_run_400_bei_falschem_tools_max(monkeypatch):
    """Review 2026-09-26: ein vertippter Deckel faellt VOR dem Lauf auf und
    nicht mitten in bezahlten Zuegen."""
    kaputt = [{"id": "GS-1", "erwartung": "e",
               "turns": [{"message": "a", "anwendungsfall": "suchen",
                          "expect": {"tools_max": "3"}}]}]
    monkeypatch.setattr(golden_run, "load_gold_flows", lambda: kaputt)
    spawned = _patch_guard_and_spawn(monkeypatch, golden_run)
    with pytest.raises(HTTPException) as ei:
        asyncio.run(svc.start_golden_eval_run(_FakeSession(), None, GoldenRunRequest()))
    assert ei.value.status_code == 400
    assert "tools_max" in str(ei.value.detail)
    assert spawned == []


def test_execute_generative_run_bucht_simulator_judge_und_szenarien(monkeypatch):
    """Paket 15 (A6): auch ein abgebrochener Lauf hat gekostet — gebucht wird in beiden Fällen,
    mit der Maschine, die der Lauf maß."""
    gebucht: list = []

    async def buche(session, verbrauch, *, engine):
        gebucht.append((verbrauch, engine))

    monkeypatch.setattr(generative_run, "buche_verbrauch", buche)
    for fehler in (None, RuntimeError("provider weg")):
        gesehen: dict = {}

        async def fake_execute(*, conversations, verbrauch, gesehen=gesehen, fehler=fehler,
                               **kw):
            gesehen["v"] = verbrauch
            if fehler:
                raise fehler
            return {"total_judged_turns": 0, "avg_score": 0.0}

        monkeypatch.setattr(generative_run.runner, "execute_run", fake_execute)
        _run_generative(monkeypatch, lambda: _FakeCtx(), engine="agent")
        assert gebucht[-1] == (gesehen["v"], "agent")
    assert len(gebucht) == 2


def test_ein_abgebrochener_generativer_lauf_bucht_trotzdem(monkeypatch):
    """Review-Runde 2 (R2-2): „Abbrechen“ im Studio ist ``task.cancel()`` — der
    ``CancelledError`` ist keine ``Exception``. Bezahlte Aufrufe werden trotzdem gebucht."""
    gebucht: list = []

    async def buche(session, verbrauch, *, engine):
        gebucht.append((verbrauch, engine))

    monkeypatch.setattr(generative_run, "buche_verbrauch", buche)
    monkeypatch.setattr(generative_run, "_finalize_run", _async_noop)
    gesehen: dict = {}

    async def haengt(*, conversations, verbrauch, **kw):
        gesehen["v"] = verbrauch
        await asyncio.sleep(30)

    monkeypatch.setattr(generative_run.runner, "execute_run", haengt)

    async def lauf():
        task = asyncio.create_task(svc._execute_generative_run(
            lambda: _FakeCtx(), "eval-r2", mode="scenarios", personas=[{"id": "P-AND"}],
            intents=[{"id": "I01"}], scenarios_per_combo=1, turns_per_conv=1, target_turns=1,
            engine="agent"))
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(lauf())
    assert gebucht == [(gesehen["v"], "agent")]


async def _async_noop(*args, **kwargs):
    return None
