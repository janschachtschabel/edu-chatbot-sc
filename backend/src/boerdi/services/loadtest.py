"""Loadtest service — Studio scalability self-test (P7, improvement V9).

pg-**REWRITE** of ALT ``app/services/loadtest_service.py``. The query mix, the
hard safety caps, the profile validation and the per-stage measurement are ported
verbatim; **persistence moves from per-run JSON files** (``data/loadtests/<id>``)
**to the ``loadtest_runs`` table** (improvement V9), so runs survive an
ephemeral-filesystem deploy and the Studio polls them through the normal DB. The
dict shapes callers/consumers see stay ALT-identical; the single ALT run dict is
split across the model's two JSONB columns:

* ``config`` = the normalised profile (ALT ``run["profile"]``).
* ``result`` = ``{finished_at, stages, resource_samples, summary, error}`` —
  everything ALT accumulated while the run progressed.

Deviations, each flagged in the progress log:

* ``session: AsyncSession`` is injected into every persistence function (spec
  rule 3/4: no module-global engine; DB access stays in the service layer). The
  background runner has no request scope, so it opens its own session from
  ``app.state.session_factory``.
* ~~Resource sampling is dropped.~~ **Restored 2026-07-31 (C5, on the user's
  decision to take the dependency).** ``psutil`` is a boerdi-chat dependency now
  (BSD-3-Clause, license gate §0 rule 1), and ALT's 0.5 s CPU/RAM sampling plus
  ``peak_rss_mb``/``peak_proc_cpu_pct`` are ported. Until then the Studio
  advertised a feature it could never fill: ``resource_samples`` was always
  ``[]``, and B5 had to word the view around permanently missing peaks.
* The background runner fires the REAL ``/api/chat`` pipeline (LLM + MCP) via
  ``httpx.ASGITransport`` exactly as ALT did — real cost + staging load, so it
  is mocked in the router tests and never exercised offline.
* ``sweep_orphaned_loadtests`` is the startup deadlock-fix (ALT Audit
  2026-07-03) and **is** wired into ``main.py``'s lifespan (``main.py:92-98``),
  which runs it once per process start on its own session — best-effort, so a
  failed sweep never blocks boot.
"""

from __future__ import annotations

import asyncio
import logging
import statistics
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import psutil
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from boerdi.db.models import LoadtestRun
from boerdi.obs.log_format import ausnahme_text
from boerdi.obs.tasks import cancel_run_task
from boerdi.services.eval.run_profile import fallback_kind
from boerdi.services.probe import AUTOMATISCH_HEADER
from boerdi.services.session_origin import LOADTEST_PREFIX
from boerdi.settings import studio_schluessel

#: Paket 17 (C1): ohne Herzschlag so lange gilt ein laufender Lasttest als verwaist — sechs
#: ausgefallene Schläge (``obs/herzschlag.TAKT_S`` = 15 s).
VERWAIST_NACH = timedelta(seconds=90)

logger = logging.getLogger(__name__)

# ── Query mix (verbatim ALT) ─────────────────────────────────────────
# Each category exercises a different pipeline path (pattern in brackets).
# Topics rotate so tool-/prompt-caches do not serve every request identically.
_TOPICS = [
    "Photosynthese", "Bruchrechnung", "Klimawandel", "Elektrizität",
    "Mittelalter", "Prozentrechnung", "Zellbiologie", "Französische Revolution",
]

MIX_TEMPLATES: dict[str, dict[str, Any]] = {
    "wissen": {
        "label": "Wissensfrage (M04 — RAG, keine Tools)",
        "prompt": "Was ist {topic}? Erkläre kurz.",
    },
    "suche": {
        "label": "Material-Suche (M05/M06 — MCP-Suche + Reranker)",
        "prompt": "Suche Arbeitsblätter zu {topic}",
    },
    "orientierung": {
        "label": "Orientierung (M15 — leichtester Pfad)",
        "prompt": "Was kannst du eigentlich?",
    },
    "lernpfad": {
        "label": "Lernpfad (M09 — teuerster Pfad: Suche + Generator)",
        "prompt": "Erstelle einen Lernpfad zu {topic}",
    },
}

# Hard safety caps (verbatim ALT — independent of the Studio input).
MAX_STAGES = 6
MAX_CONCURRENCY = 32
MAX_REQUESTS_PER_STAGE = 60
MAX_TOTAL_REQUESTS = 200
REQUEST_TIMEOUT_S = 120

# Endstand eines gestoppten Laufs (Prod-Befund 3, 2026-08-22). Steht als
# ``error`` in der Zeile, weil das Lauf-Panel dieses Feld ohnehin anzeigt —
# ein gestoppter Lauf soll seinen Grund nennen, nicht bloß fehlen.
CANCELLED_STATUS = "cancelled"
_CANCELLED_NOTE = "Vom Studio gestoppt — der Lauf endete vor der letzten Stufe."


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


# ── Profile validation + mix expansion (verbatim ALT) ────────────────

def validate_profile(profile: dict[str, Any]) -> dict[str, Any]:
    """Normalise + hard-cap a profile. Raises ``ValueError`` on nonsense."""
    stages = [int(s) for s in (profile.get("stages") or [1, 2, 4])]
    stages = [max(1, min(MAX_CONCURRENCY, s)) for s in stages][:MAX_STAGES]
    if not stages:
        raise ValueError("Mindestens eine Stufe nötig.")

    rps = int(profile.get("requests_per_stage") or 6)
    rps = max(1, min(MAX_REQUESTS_PER_STAGE, rps))

    total = rps * len(stages)
    if total > MAX_TOTAL_REQUESTS:
        raise ValueError(
            f"Profil zu groß: {total} Requests gesamt (Limit {MAX_TOTAL_REQUESTS}). "
            "Stufenzahl oder Requests/Stufe reduzieren."
        )

    raw_mix = profile.get("mix") or {"wissen": 1, "suche": 1, "orientierung": 1}
    mix: dict[str, int] = {}
    for k, v in raw_mix.items():
        if k not in MIX_TEMPLATES:
            raise ValueError(f"Unbekannte Mix-Kategorie: {k!r}")
        w = max(0, min(10, int(v)))
        if w:
            mix[k] = w
    if not mix:
        raise ValueError("Mix darf nicht leer sein (alle Gewichte 0).")

    p95_threshold = float(profile.get("p95_threshold_s") or 20.0)
    p95_threshold = max(1.0, min(120.0, p95_threshold))

    # Review-Befund 7 (2026-08-22): Engine je Lauf. Der Router validiert per
    # Literal; hier noch einmal, weil validate_profile auch die Cap-Schicht
    # für direkte Aufrufer ist.
    engine = str(profile.get("engine") or "default")
    if engine not in ("default", "pattern", "agent"):
        raise ValueError(f"Unbekannte Engine: {engine!r}")

    return {
        "stages": stages,
        "requests_per_stage": rps,
        "mix": mix,
        "p95_threshold_s": p95_threshold,
        "engine": engine,
        # Paket 15 (E1): eine Anfrage vorab, die nicht zählt — Master-Skill-Abruf und
        # Prompt-Cache sind dann warm, die erste Stufe misst den Betrieb, nicht den Start.
        "warmup": bool(profile.get("warmup", True)),
        "total_requests": total,
    }


def _mix_sequence(mix: dict[str, int], n: int) -> list[str]:
    """Deterministic round-robin expansion of the weights onto n requests."""
    base: list[str] = []
    for key, weight in mix.items():
        base.extend([key] * weight)
    return [base[i % len(base)] for i in range(n)]


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    vs = sorted(values)
    idx = min(len(vs) - 1, max(0, round((pct / 100.0) * (len(vs) - 1))))
    return vs[idx]


# ── loadtest_runs persistence (V9: DB instead of JSON files) ─────────

def _row_to_run(row: LoadtestRun) -> dict[str, Any]:
    """Reconstruct ALT's full run dict from the two JSONB columns."""
    result = row.result or {}
    return {
        "id": row.id,
        "status": row.status,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "finished_at": result.get("finished_at"),
        "profile": row.config,
        "stages": result.get("stages", []),
        "resource_samples": result.get("resource_samples", []),
        "summary": result.get("summary"),
        "error": result.get("error"),
        # Paket 15 (E1): die Aufwärm-Anfrage — gemessen, aber in keiner Stufe gezählt.
        "warmup": result.get("warmup"),
    }


class LastTestLaeuftSchon(Exception):
    """Ein anderer Lasttest läuft schon — der Unique-Teilindex aus 0014 hat entschieden."""

    def __init__(self, laufend: str | None) -> None:
        super().__init__(laufend or "")
        self.laufend = laufend


async def create_run(session: AsyncSession, run_id: str, profile: dict[str, Any]) -> None:
    """Persist a fresh ``running`` row (the request session; server-set stamp).

    Paket 17 (C1): zwei gleichzeitige Starts sahen beide keinen laufenden Lauf; der
    Unique-Teilindex lässt nur einen zu, der andere bekommt :class:`LastTestLaeuftSchon`.
    """
    # Herzschlag mit der Uhr der Datenbank, wie jeder weitere (Review Phase C, Befund 5).
    session.add(LoadtestRun(id=run_id, status="running", config=profile, result={},
                            heartbeat_at=func.now()))
    try:
        await session.commit()
    except IntegrityError as fehler:
        await session.rollback()
        raise LastTestLaeuftSchon(await any_run_running(session)) from fehler


async def load_run(session: AsyncSession, run_id: str) -> dict[str, Any] | None:
    """The full ALT-shaped run dict, or ``None`` if unknown."""
    row = await session.get(LoadtestRun, run_id)
    return _row_to_run(row) if row else None


async def list_runs(session: AsyncSession) -> list[dict[str, Any]]:
    """Compact overview (no stage detail), newest first — ALT ``list_runs`` shape."""
    rows = (
        await session.execute(
            select(LoadtestRun).order_by(LoadtestRun.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": r.id,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "finished_at": (r.result or {}).get("finished_at"),
            "profile": r.config,
            "summary": (r.result or {}).get("summary"),
            "error": (r.result or {}).get("error"),
        }
        for r in rows
    ]


async def delete_run(session: AsyncSession, run_id: str) -> bool:
    """Delete a run row. Returns ``True`` iff a row was removed.

    Erst den Task beenden, dann die Zeile: bis 2026-08-22 lief der
    Hintergrund-Job nach dem Löschen einfach weiter und feuerte echte
    Chat-Anfragen ins Leere (Prod-Befund 3, zuerst am Eval-Weg gefunden).
    Der Router lässt zwar keine LAUFENDE Zeile löschen — ein gestoppter Lauf
    kann seinen Task aber noch tragen, wenn der die Abbruch-Frist überzogen
    hat.
    """
    await cancel_run_task(run_id, label="loadtest")
    res = await session.execute(delete(LoadtestRun).where(LoadtestRun.id == run_id))
    await session.commit()
    return bool(res.rowcount)


async def cancel_run(session: AsyncSession, run_id: str) -> bool:
    """Stoppt einen laufenden Lasttest. Gibt zurück, ob ein Task lebte.

    Reihenfolge mit Absicht: erst die ZEILE auf ``cancelled``, dann der Task.
    Der Läufer schreibt in seinem ``finally`` immer einen Endstand — stünde
    die Zeile da noch auf ``running``, käme sein „completed" durch und der
    gerade gestoppte Lauf wäre Sekunden später als abgeschlossen ausgewiesen.
    Umgekehrt weist die bereits gestoppte Zeile ihn ab (``_persist``).

    ``False`` heißt: in DIESEM Prozess lebte kein Task (Neustart, oder eine
    andere Replika führt ihn). Die Zeile wird trotzdem geschlossen — sonst
    bliebe der Ein-Lauf-Wächter bis zum nächsten Start-Sweep zu, und löschen
    ließe sich der Lauf auch nicht (der Router weist laufende Zeilen ab).
    Der Prüfpunkt in ``execute_load_test`` holt die andere Replika ein.

    Den Status prüft der Router (404/409), bevor er hier landet.
    """
    row = await session.get(LoadtestRun, run_id)
    if row is not None:
        result = dict(row.result or {})
        result["error"] = result.get("error") or _CANCELLED_NOTE
        result.setdefault("finished_at", _now_iso())
        row.status = CANCELLED_STATUS
        row.result = result
        await session.commit()
    return await cancel_run_task(run_id, label="loadtest")


async def any_run_running(session: AsyncSession) -> str | None:
    """Id of a currently-``running`` run (one-run-at-a-time guard), or ``None``.

    Paket 17 (C1): räumt vorher Läufe ohne Herzschlag ab — ein toter Pod gibt den Weg frei,
    ohne dass irgendein Prozess neu startet.
    """
    await sweep_orphaned_loadtests(session)
    return (
        await session.execute(
            select(LoadtestRun.id).where(LoadtestRun.status == "running").limit(1)
        )
    ).scalars().first()


_ABRAEUMEN = text(
    "UPDATE loadtest_runs SET status = 'failed', "
    "result = COALESCE(result, '{}'::jsonb) || jsonb_build_object('error', CAST(:fehler AS text), "
    "'finished_at', COALESCE(result->>'finished_at', CAST(:ende AS text))) "
    "WHERE status = 'running' "
    "AND COALESCE(heartbeat_at, created_at) < now() - make_interval(secs => :s)"
)


async def sweep_orphaned_loadtests(session: AsyncSession) -> int:
    """Mark orphaned ``running`` rows ``failed`` (ALT deadlock fix).

    Paket 17 (C1): orphaned means *no heartbeat for* :data:`VERWAIST_NACH` — not "running
    at process start". With several replicas that old rule let a new pod (rollout, scale-up)
    kill the live run of another pod. Rows without any heartbeat (older than 0014) count by
    their ``created_at``. Without this it blocks every
    new run (``any_run_running`` → 409) and cannot be deleted (delete refuses a
    live run) → permanent deadlock (Audit 2026-07-03). Wired into the app
    lifespan (``main.py``), once per process start, best-effort.

    Seit dem Stoppen-Knopf gibt es einen zweiten Ausgang (``cancel_run``
    schließt die Zeile auch ohne lebenden Task); dieser hier bleibt der
    automatische — niemand muss erst merken, dass eine Leiche im Weg liegt.
    """
    # Eine bedingte Anweisung, die Grenze nach der Uhr der Datenbank (Review Phase C, Befunde
    # 2 und 5): kein Fenster zwischen Lesen und Schreiben, in dem ein Endstand des Läufers
    # verloren ginge, und keine vorgehende Pod-Uhr, die lebende Läufe abräumt.
    ergebnis = await session.execute(_ABRAEUMEN, {
        "fehler": "verwaister running-Run abgeräumt (kein Herzschlag mehr — der Pod des "
                  "Laufs ist beendet oder neu gestartet)",
        "ende": _now_iso(),
        "s": VERWAIST_NACH.total_seconds(),
    })
    await session.commit()
    # Die Anweisung geht an den ORM-Objekten vorbei; wer die Sitzung weiter nutzt, soll den
    # neuen Stand lesen, nicht den geladenen.
    session.expire_all()
    return ergebnis.rowcount


async def _persist(
    factory: async_sessionmaker[AsyncSession],
    run_id: str,
    *,
    status: str | None = None,
    result: dict[str, Any] | None = None,
) -> bool:
    """Background-runner write: its own short-lived session from the factory.

    Gibt zurück, OB geschrieben wurde — der Prüfpunkt des Läufers. ``False``
    heißt: die Zeile ist gelöscht oder läuft nicht mehr, und dann darf dieser Job
    weder Zwischenstand noch Endstand hinterlassen. Ohne die zweite Sperre
    drehte sein ``finally`` einen gerade gestoppten Lauf auf „abgeschlossen"
    zurück (Prod-Befund 3; auf dem Eval-Weg tut dasselbe ``_finalize_run``) —
    ebenso einen als verwaist abgeräumten, dessen Läufer nur den Herzschlag
    verlor (Paket 17, Review Phase C): dann liefen zwei Lasttests.
    """
    async with factory() as session:
        # Gesperrt gelesen (Gesamt-Review Paket 17, C4): ein Abräumen zwischen Lesen und
        # Schreiben wartet, prüft danach ``status='running'`` neu und lässt die Zeile stehen.
        row = await session.get(LoadtestRun, run_id, with_for_update=True)
        if row is None:
            return False
        if row.status != "running":
            logger.info("loadtest %s: Endstand '%s' bleibt — '%s' verworfen",
                        run_id, row.status, status or "Zwischenstand")
            return False
        if status is not None:
            row.status = status
        if result is not None:
            row.result = dict(result)
        await session.commit()
        return True


# ── Live runner (fires the real /api/chat pipeline) ──────────────────

async def _fire_request(
    client: httpx.AsyncClient, kind: str, topic: str, session_id: str,
    *, engine: str = "default",
) -> dict[str, Any]:
    """One real chat request; measures latency and success (verbatim ALT logic).

    ``engine`` (Review-Befund 7): alles außer "default" reist als
    ``X-Boerdi-Engine`` mit — sonst misst der Lasttest immer die
    Server-Vorgabe, und die Kapazitätszahlen sagen nichts über agent.
    """
    prompt = MIX_TEMPLATES[kind]["prompt"].format(topic=topic)
    payload = {
        "session_id": session_id,
        "message": prompt,
        # ALT sent ``environment.page_url``; NEU ``Environment`` field is ``page``.
        "environment": {"page": "https://staging.openeduhub.net/"},
    }
    headers: dict[str, str] = {"X-Boerdi-Engine": engine} if engine != "default" else {}
    # Review-Runde 3 (Befund 1): ein Zug der Anlage — mit B_API_KEY_MODE=forward fehlte ihm
    # sonst der Proxy-Schlüssel (401). Bleibt im Prozess (ASGITransport), geht nie ins Netz.
    if schluessel := studio_schluessel():
        headers["X-Studio-Key"] = schluessel
    # Review 6, MAJOR-1: ein automatisierter Lauf — nicht lesende fremde Werkzeuge nur trocken
    # (Review 8: wirkt bei jedem Zug, auch ohne Schlüssel).
    headers[AUTOMATISCH_HEADER] = "1"
    t0 = time.perf_counter()
    try:
        r = await client.post("/api/chat", json=payload,
                              timeout=REQUEST_TIMEOUT_S, headers=headers or None)
        dt = time.perf_counter() - t0
        ergebnis = {"kind": kind, "ok": r.status_code == 200, "status": r.status_code,
                    "latency_s": round(dt, 2), **_werkzeug_angaben(r, round(dt * 1000))}
        # Review 2026-10-30: die „ausgelastet“-Blase (Paket 18F) und jede andere Fehlerblase
        # kommen mit 200 — als Antwort gezählt, stiege ``stable_concurrency`` gerade unter Last.
        if ergebnis["ok"] and (art := fallback_kind(_antwort_text(r))):
            ergebnis.update(ok=False, error=art)
        return ergebnis
    except Exception as e:  # network/timeout → count as a failed request, keep going
        dt = time.perf_counter() - t0
        return {"kind": kind, "ok": False, "status": 0,
                "latency_s": round(dt, 2), "error": type(e).__name__}


def _antwort_text(r: httpx.Response) -> str:
    """``content`` der Antwort; eine unlesbare Antwort ergibt ``""``."""
    try:
        body = r.json()
    except ValueError:
        return ""
    inhalt = body.get("content") if isinstance(body, dict) else None
    return inhalt if isinstance(inhalt, str) else ""


def _werkzeug_angaben(r: httpx.Response, gesamt_ms: int = 0) -> dict[str, Any]:
    """Paket 15 (E1): Werkzeuge und Werkzeugzeit eines Zugs aus seinem Debug-Block — damit
    sich ein langsamer Zug ohne Nachrichten-Tabelle einordnen lässt (MCP-Ausreißer oder
    Ausweich-Kette). Seit Paket 16 (D4) dazu die ganze Aufteilung (``zeiten``). Eine unlesbare
    Antwort liefert nichts, statt die Messung zu stören."""
    try:
        body = r.json()
    except ValueError:
        return {}
    # Review PR #18: ein Body, der kein Objekt ist, stört die Messung nicht.
    debug = (body.get("debug") if isinstance(body, dict) else None) or {}
    if not isinstance(debug, dict):
        return {}
    zeiten = ((debug.get("token_usage") or {}).get("zeiten_ms") or {})
    angaben: dict[str, Any] = {"werkzeuge": len(debug.get("tools_called") or [])}
    if isinstance(zeiten.get("respond.werkzeuge"), int | float):
        angaben["werkzeuge_ms"] = zeiten["respond.werkzeuge"]
    if (aufteilung := _zeit_angaben(debug, gesamt_ms)) is not None:
        angaben["zeiten"] = aufteilung
    return angaben


#: Paket 16 (D4): die Teile eines Zugs und die Schritte (``obs/zeiten.schritt``), aus denen sie
#: sich zusammensetzen. ``llm`` kommt aus ``per_phase``, ``rest`` ist, was übrig bleibt.
ZEIT_TEILE: dict[str, tuple[str, ...]] = {
    "werkzeuge": ("respond.werkzeuge",),
    # Nur das blockierende Warten — die Vorab-Suche selbst läuft neben der Einordnung
    # und steckt schon in ``werkzeuge``.
    "vorabsuche": ("respond.vorabsuche",),
    "rerank": ("respond.rerank",),
    "rag": ("respond.rag", "assess.rag_einbettung"),
    "safety": ("assess.safety",),
}
ZEIT_KATEGORIEN = ("llm", *ZEIT_TEILE, "rest")


def _zeit_angaben(debug: dict[str, Any], gesamt_ms: int) -> dict[str, int] | None:
    """Die Dauer eines Zugs nach :data:`ZEIT_KATEGORIEN`; ``None`` ohne Zeiten im Debug.

    Teile können sich überlappen: die Vorab-Suche läuft neben der Einordnung und steckt mit
    ihrer ganzen Dauer in ``werkzeuge``, ``vorabsuche`` ist nur das Warten darauf. ``rest`` wird
    darum nie negativ; die Anteile (``_engstelle``) beziehen sich auf die Summe der Mediane —
    das Studio sagt, dass sich Teile überlappen können."""
    nutzung = debug.get("token_usage") or {}
    zeiten = nutzung.get("zeiten_ms") or {}
    phasen = nutzung.get("per_phase") or {}
    if not zeiten and not phasen:
        return None

    def ms(wert: Any) -> int:
        return int(wert) if isinstance(wert, int | float) else 0

    teile = {"llm": sum(ms((p or {}).get("ms")) for p in phasen.values())}
    for teil, schritte in ZEIT_TEILE.items():
        teile[teil] = sum(ms(zeiten.get(s)) for s in schritte)
    teile["rest"] = max(0, gesamt_ms - sum(teile.values()))
    return teile


def _engstelle(ergebnisse: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Je Kategorie der Median der erfolgreichen Anfragen und sein Anteil an deren Summe."""
    mit_zeiten = [r["zeiten"] for r in ergebnisse if r.get("ok") and r.get("zeiten")]
    if not mit_zeiten:
        return {"zeiten_ms": {}, "anteile": {}}
    mediane = {k: round(statistics.median(z.get(k, 0) for z in mit_zeiten))
               for k in ZEIT_KATEGORIEN}
    summe = sum(mediane.values())
    return {"zeiten_ms": mediane,
            "anteile": {k: round(v / summe, 3) if summe else 0.0 for k, v in mediane.items()}}


def lasttest_kennung(run_id: str, stage_idx: int) -> str:
    """Eine Sitzungskennung je virtuellem Nutzer: Lauf und Stufe zum Wiederfinden, dahinter
    ``uuid4().hex`` — die Kennung ist am offenen Lese-Endpunkt der einzige Schlüssel des
    Verlaufs (Paket 19, Audit N-9; vorher ``…-s<Stufe>-<Nummer>``, etwa 20 Bit)."""
    return f"{LOADTEST_PREFIX}{run_id[:8]}-s{stage_idx}-{uuid.uuid4().hex}"


async def _run_stage(
    app: Any, run_id: str, stage_idx: int, concurrency: int, kinds: list[str],
    *, engine: str = "default",
) -> list[dict[str, Any]]:
    """Fire one stage at the given concurrency. Extracted from the stages loop so
    ``_worker`` closes over parameters, not loop variables (verbatim firing)."""
    sem = asyncio.Semaphore(concurrency)

    async def _worker(i: int, kind: str) -> dict[str, Any]:
        # Own doc-IP (TEST-NET-2) + session per virtual user, so the per-IP rate
        # limit spreads like real visitors and does not skew the measurement.
        ip = f"198.51.100.{(i % 50) + 1}"
        transport = httpx.ASGITransport(app=app, client=(ip, 50000 + i))
        topic = _TOPICS[(stage_idx * 7 + i) % len(_TOPICS)]
        sid = lasttest_kennung(run_id, stage_idx)
        async with sem, httpx.AsyncClient(
            transport=transport, base_url="http://loadtest.local",
        ) as client:
            return await _fire_request(client, kind, topic, sid, engine=engine)

    return await asyncio.gather(*[_worker(i, k) for i, k in enumerate(kinds)])


def _stage_stats(
    concurrency: int, requests: int, kinds: list[str],
    results: list[dict[str, Any]], stage_dt: float,
) -> dict[str, Any]:
    """Per-stage latency/error aggregation (verbatim ALT)."""
    lat_ok = [r["latency_s"] for r in results if r["ok"]]
    errors = [r for r in results if not r["ok"]]
    by_kind: dict[str, dict[str, Any]] = {}
    for k in set(kinds):
        ks = [r["latency_s"] for r in results if r["kind"] == k and r["ok"]]
        by_kind[k] = {
            "n": kinds.count(k),
            "ok": len(ks),
            "p50_s": round(_percentile(ks, 50), 2),
            "p95_s": round(_percentile(ks, 95), 2),
            # Paket 15 (Review #6): bei wenigen Messungen zeigt das Studio das echte Maximum.
            "max_s": round(max(ks), 2) if ks else 0.0,
            # Paket 16 (D4): wo die Zeit dieser Art bleibt.
            **_engstelle([r for r in results if r["kind"] == k]),
        }
    return {
        "concurrency": concurrency,
        "requests": requests,
        "ok": len(lat_ok),
        "errors": len(errors),
        # Review 2026-10-30: Last für sich gezählt — sie ist kein Absturz, aber auch keine Antwort.
        "ausgelastet": sum(1 for r in errors if r.get("error") == "ausgelastet"),
        "error_kinds": sorted({r.get("error") or f"HTTP {r['status']}" for r in errors}),
        "p50_s": round(_percentile(lat_ok, 50), 2),
        "p95_s": round(_percentile(lat_ok, 95), 2),
        "max_s": round(max(lat_ok), 2) if lat_ok else 0.0,
        "mean_s": round(statistics.fmean(lat_ok), 2) if lat_ok else 0.0,
        "duration_s": round(stage_dt, 1),
        "rps": round(requests / stage_dt, 2) if stage_dt > 0 else 0.0,
        "by_kind": by_kind,
        # Paket 15 (E1): jede Anfrage einzeln, in Startreihenfolge.
        "anfragen": [{"nr": i + 1, **r} for i, r in enumerate(results)],
    }


async def _sample_resources(samples: list[dict[str, Any]], stop: asyncio.Event) -> None:
    """CPU/RAM alle 0,5 s sampeln, bis ``stop`` gesetzt ist (ALT-Port).

    Die erste Iteration misst OHNE Wartezeit — deshalb hat auch ein sehr kurzer
    Lauf mindestens einen Messpunkt. ``cpu_percent(None)`` wird vorher einmal
    „geprimt": der allererste Aufruf liefert sonst 0.0, weil er kein
    Vergleichsintervall hat.

    Messfehler beenden die Abtastung NICHT: ein Lasttest darf nicht daran
    scheitern, dass ein Prozess-Zähler einmal nicht lesbar war.
    """
    proc = psutil.Process()
    proc.cpu_percent(None)
    psutil.cpu_percent(None)
    t0 = time.perf_counter()
    while not stop.is_set():
        try:
            samples.append({
                "t": round(time.perf_counter() - t0, 2),
                "proc_cpu": proc.cpu_percent(None),
                "sys_cpu": psutil.cpu_percent(None),
                "rss_mb": round(proc.memory_info().rss / (1024 * 1024), 1),
            })
        except Exception:
            logger.debug("resource sampling failed", exc_info=True)
        try:
            await asyncio.wait_for(stop.wait(), timeout=0.5)
        except TimeoutError:
            continue


def _summary(
    stages: list[dict[str, Any]], threshold: float, samples: list[dict[str, Any]],
) -> dict[str, Any]:
    """Highest stage that stayed error-free AND under the p95 threshold, plus
    ALT's two resource peaks.

    ``samples`` ist ein Pflicht-Parameter, kein Default: ein Aufrufer, der die
    Messpunkte vergisst, soll auffallen, statt still ``0.0``-Spitzen zu melden.
    Bei einer leeren Liste sind ``0.0``-Spitzen dagegen richtig und ALT-treu
    (``max(…, default=0.0)``) — der Schlüssel FEHLT nicht, damit die Anzeige
    nicht zwischen „nichts gemessen" und „nicht erhoben" raten muss.
    """
    stable = None
    for st in stages:
        if st["errors"] == 0 and st["p95_s"] <= threshold:
            stable = st["concurrency"]
        else:
            break
    return {
        "stable_concurrency": stable,
        "p95_threshold_s": threshold,
        "peak_rss_mb": max((s["rss_mb"] for s in samples), default=0.0),
        "peak_proc_cpu_pct": max((s["proc_cpu"] for s in samples), default=0.0),
        "total_requests": sum(st["requests"] for st in stages),
        "total_errors": sum(st["errors"] for st in stages),
    }


async def execute_load_test(app: Any, run_id: str, profile: dict[str, Any]) -> None:
    """Background runner — writes progress to ``loadtest_runs`` after each stage.

    Untested offline (fires the real LLM/MCP pipeline); mocked at the router.
    """
    factory: async_sessionmaker[AsyncSession] = app.state.session_factory
    result: dict[str, Any] = {
        "finished_at": None, "stages": [], "resource_samples": [],
        "summary": None, "error": None,
    }
    status = "completed"
    # C5: die Abtastung schreibt DIREKT in ``result["resource_samples"]``, damit
    # jedes ``_persist`` nach einer Stufe den bis dahin gemessenen Verlauf
    # mitnimmt — das Studio pollt während des Laufs und soll die Kurve wachsen
    # sehen, nicht erst am Ende bekommen.
    samples: list[dict[str, Any]] = result["resource_samples"]
    stop_sampling = asyncio.Event()
    sampler: asyncio.Task[None] | None = None
    try:
        # ``.get``: vor Befund 7 gespeicherte Profile tragen kein engine-Feld.
        engine = str(profile.get("engine") or "default")
        if profile.get("warmup"):
            kind = next(iter(profile["mix"]))
            result["warmup"] = (await _run_stage(app, f"{run_id}w", 99, 1, [kind],
                                                 engine=engine))[0]
        # Erst nach dem Aufwärmen: es zählt nicht — auch nicht in Spitzen-RAM/-CPU
        # (Review-Runde 2).
        sampler = asyncio.create_task(_sample_resources(samples, stop_sampling))
        for stage_idx, concurrency in enumerate(profile["stages"]):
            n = profile["requests_per_stage"]
            kinds = _mix_sequence(profile["mix"], n)
            stage_t0 = time.perf_counter()
            results = await _run_stage(app, run_id, stage_idx, concurrency, kinds,
                                       engine=engine)
            stage_dt = time.perf_counter() - stage_t0
            result["stages"].append(_stage_stats(concurrency, n, kinds, results, stage_dt))
            if not await _persist(factory, run_id, result=result):
                # Prüfpunkt (Prod-Befund 3): die Zeile ist gestoppt oder
                # gelöscht. Jede weitere Stufe wären echte, verbrannte
                # Chat-Anfragen — und niemand liest ihr Ergebnis mehr. Der
                # ``finally``-Block räumt trotzdem ab; sein Schreibversuch
                # prallt an derselben Sperre ab.
                logger.info("loadtest %s am Prüfpunkt angehalten (Stufe %d)",
                            run_id, stage_idx + 1)
                return
        result["summary"] = _summary(result["stages"], profile["p95_threshold_s"], samples)
    except Exception as e:  # runner records the failure instead of crashing the task
        logger.exception("loadtest %s failed", run_id)
        # Paket 19 (wie N-12): der Text geht in die DB und ins Studio — geschwärzt wie im Log.
        result["error"] = f"{type(e).__name__}: {ausnahme_text(e)}"
        status = "failed"
    finally:
        # Vor dem letzten _persist stoppen und abwarten: sonst könnte der Sampler
        # noch während der Serialisierung an die Liste anhängen (RuntimeError
        # „list changed size during iteration"), und ein verwaister Task liefe
        # nach einem Fehlschlag endlos weiter.
        stop_sampling.set()
        if sampler is not None:
            # Hier bewusst verschluckt (Paket 18E, Fall a): das ``finally`` muss den Endstatus
            # speichern — ein zweiter Abbruch während der 2 s für den Sampler wartet darauf.
            try:
                await asyncio.wait_for(sampler, timeout=2)
            except (TimeoutError, asyncio.CancelledError):
                sampler.cancel()
                logger.debug("resource sampler did not stop in time; cancelled")
        result["finished_at"] = _now_iso()
        await _endstand_sichern(factory, run_id, status, result)


async def _endstand_sichern(factory: async_sessionmaker[AsyncSession], run_id: str,
                            status: str, result: dict[str, Any]) -> None:
    """Der letzte Schreibversuch eines Laufs (Paket 19, N-13). Scheiterte er ungeschützt, blieb
    die Zeile auf ``running`` — 409 für jeden neuen Lauf bis zum Herzschlag-Verfall, und im Log
    stand nur ein DEBUG des Hintergrund-Callbacks. Deshalb ein zweiter Versuch ohne Messwerte
    (die Serialisierung ist die wahrscheinlichste Ursache), danach eine Warnung."""
    try:
        await _persist(factory, run_id, status=status, result=result)
        return
    except Exception as e:  # noqa: BLE001 — der Lauf ist vorbei, nur die Zeile zählt
        art = type(e).__name__
        logger.warning("loadtest %s: Endstand '%s' nicht gespeichert (%s) — zweiter Versuch "
                       "ohne Messwerte", run_id, status, art, exc_info=True)
    try:
        await _persist(factory, run_id, status="failed", result={
            "finished_at": result.get("finished_at"), "stages": [], "resource_samples": [],
            "summary": None, "error": f"Endstand nicht gespeichert ({art})",
        })
    except Exception as e:  # noqa: BLE001
        logger.warning("loadtest %s: Zeile bleibt bis zum Herzschlag-Verfall auf 'running' (%s)",
                       run_id, type(e).__name__)
