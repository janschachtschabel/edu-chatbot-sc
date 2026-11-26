"""Respond node — Standard-Antwortpfad P16-19 (R4c).

Port of ALT ``chat_turn_answer._produce_answer``: consume the speculative MCP
prefetch (block-cascade / ``search_wlo_all`` envelope-split / extras), pre-fill
the M16-skip variables, then on the standard path run the CE relevance-gate,
hint the MCP client, start the speculative quick-reply task, call
``generate_response`` (with inline error-degrade + card-salvage), and finally
post-process the text (policy disclaimers, medium-risk safety note,
outcome-based confidence + state hint). Reads merge's ``spec_*`` and route's
pattern/policy/fast-path outputs off ``ctx``; writes ``response_text`` /
``wlo_cards_raw`` (raw handoff to the ``turn_assembly`` slice) / ``tools_called``
/ ``debug.outcomes`` / ``debug.confidence`` / ``state_id`` / ``qr_spec_task``.

Deviations over ALT (each documented at its site):

* ``session`` + ``on_token`` are injected params (pg-DI seam; setup precedent).
  ``generate_response`` takes ``session`` as its first positional argument.
* the Studio tracer instrumentation (``tracer.start`` / ``tracer.end``) is
  dropped — telemetry, deferred with the tracer subsystem (assess precedent).
* ``run_in_rerank_pool`` is dropped (V13 — no CPU-bound rerank backend): the
  CE-gate calls ``rerank_gate_envelope`` directly (sync, per-target isolated).
* ``resolve_discipline_labels`` is dropped (No-op stub in NEU; precedent
  direct_actions / lp_fast_path / tool_loop) — the error-salvage path omits it.

Boundary convention (mirrors ALT): ``generate_response`` /
``generate_quick_replies`` / ``parse_wlo_cards`` / ``_qr_default_count`` /
``_spec_qr_response_block`` are top-level imports (tests patch them on THIS
module); ``rerank_gate_envelope`` / ``set_request_hints`` / ``_first_json_object``
/ ``adjust_confidence`` / ``derive_state_hint`` stay lazy function-local (tests
patch them at their source module).
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING, Any

from boerdi.domain.answer_notes import append_answer_notes
from boerdi.domain.antwort_werkzeug import inline_anzahl
from boerdi.domain.quick_reply_policy import _qr_default_count, _spec_qr_response_block
from boerdi.domain.skill_precedence import mit_ladehinweis
from boerdi.domain.ui_bloecke import regeln_anwenden
from boerdi.graph.nodes.respond_agent import respond_agent
from boerdi.graph.nodes.respond_strom import strom_fuer_muster_zug
from boerdi.graph.state import TurnContext
from boerdi.i18n import resolve_locale
from boerdi.i18n.bot_text import bot_text
from boerdi.obs.progress import NO_PROGRESS, TurnProgress
from boerdi.obs.tasks import _retrieve_task_exception, cancel_and_drain, merke_zug_aufgabe
from boerdi.obs.zeiten import schritt
from boerdi.services import arbeitsstand
from boerdi.services.ablauf import ki_schritt, vorbelegung, wahl_zug
from boerdi.services.ablauf import vorschlag as ablauf_vorschlag
from boerdi.services.ablauf import zug as ablauf_zug
from boerdi.services.agent_tools import verborgene_werkzeuge
from boerdi.services.dokumente.ablage import belegung_lader as ablage_belegung
from boerdi.services.dokumente.stand import lader as dokument_lader
from boerdi.services.dokumente.stand import texte_lader
from boerdi.services.engine_choice import (
    laeuft_ueber_die_schleife,
    zug_laeuft_ueber_die_schleife,
)
from boerdi.services.fehlertext import antwort_fehlertext
from boerdi.services.generate import generate_response
from boerdi.services.llm_auth import KeinDelegationsToken
from boerdi.services.llm_ereignisse import ist_voruebergehend, melde_voruebergehend
from boerdi.services.llm_parallel import LlmAusgelastet
from boerdi.services.mcp.parsers import parse_wlo_cards
from boerdi.services.quick_replies_llm import generate_quick_replies
from boerdi.services.safety.regex_gate import SCHUTZ_ANTWORTARTEN
from boerdi.services.tool_loop import GELIEFERTE_DOKUMENTE_KEY
from boerdi.services.tool_loop_module import (
    BELEGUNG_KEY,
    DOKUMENT_LADER_KEY,
    FESTE_KEY,
    MODUL_BLOECKE_KEY,
    TEIL_LADER_KEY,
    TEXTE_LADER_KEY,
    VORBELEGUNG_KEY,
    VORGABEN_KEY,
)
from boerdi.ui_module import strukturentwurf_merken as entwurf_merken
from boerdi.ui_module.antwort import frage_satz, merke_frage
from boerdi.ui_module.antwort import vorsatz as frage_vorsatz

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def respond(
    ctx: TurnContext,
    session: AsyncSession,
    on_token: Any = None,
    progress: TurnProgress = NO_PROGRESS,
    engine: str = "pattern",
) -> TurnContext:
    """Erzeuge die Antwort (Standard-Pfad P16-19). Mutiert ``ctx`` in-place und
    gibt ihn zurück. ``session`` (pg-DI) reicht nur ``generate_response`` an die
    DB durch; ``on_token`` ist der Streaming-Hook (POST /api/chat/stream).

    ``engine`` (A4c-2b) ist die Maschine dieses Zuges. Im Agent-Modus antwortet
    ``respond_agent``, und zwar **vor** allem anderen: der Rumpf unten ist der
    Bestandsweg und bleibt unangetastet. Der Vorabruf aus ``merge`` wird dort
    verworfen, nicht hier — sonst stünde Agent-Wissen im Bestandspfad.

    Ausnahme (SF-1): Hat das Sicherheits-Gate ein Muster erzwungen, antwortet
    der Rumpf mit M01/M02, gleich welche Maschine gewählt ist — ``route`` hat
    das Schutzmuster dafür schon gewählt."""
    if not laeuft_ueber_die_schleife(engine) and ctx.req.environment.result_schema:
        # Ein Ergebnis-Schema wirkt NUR in der Agent-Schleife, und die Vorgabe
        # der Anlage ist ``pattern``. Ohne diese Zeile bekäme ein Gastgeber, der
        # das Attribut setzt und die Maschine vergisst, stumm nie ein Ergebnis
        # — und suchte den Fehler bei sich. Warnen statt abweisen: der Zug ist
        # in Ordnung, nur die Erwartung nicht.
        logger.warning(
            "result_schema wurde erklärt, aber diese Anfrage läuft mit der "
            "Maschine %r — es bleibt wirkungslos. Kopfzeile X-Boerdi-Engine auf "
            "'agent' setzen oder 01-base/engine umstellen.",
            engine)
    if zug_laeuft_ueber_die_schleife(engine, ctx.safety.enforced_pattern):
        # ``session`` reicht nur die Wissensdatenbank durch (P) — dieselbe
        # pg-DI-Naht, die der Bestandsweg an ``generate_response`` gibt. Den
        # Strom öffnet oder sperrt ``respond_agent`` selbst (Token-Streaming).
        return await respond_agent(ctx, progress=progress, session=session,
                                   on_token=on_token)

    req = ctx.req
    history = ctx.history
    session_state = ctx.session_state
    env = ctx.env
    usage_acc = ctx.usage
    safety = ctx.safety
    # Paket 9 (Review Paket 7, MAJOR 11): im Studio verborgene Werkzeuge gelten für
    # den spekulativen Vorabruf und seine Extras wie gesperrte. Die Werkzeugschleife
    # bekommt nur die Sperren der Sicherheit: Verborgenes fehlt ihrem Katalog, und ein
    # Aufruf gilt dort als nicht angeboten, ohne ``error`` (Review Paket 9).
    gesperrt = [*(safety.blocked_tools or []), *sorted(verborgene_werkzeuge())]
    classification = ctx.classification
    classification_dict = classification.model_dump()
    policy = ctx.policy
    pattern_output = ctx.pattern_output
    available_rag_areas = ctx.available_rag_areas
    rag_config = ctx.rag_config
    memory_context = ctx.memory_context
    spec_task = ctx.spec_task
    spec_tool_name = ctx.spec_tool_name
    spec_tool_args = ctx.spec_tool_args
    spec_query = ctx.spec_query
    extra_spec_tasks = ctx.extra_spec_tasks
    spec_is_search_all = ctx.spec_is_search_all
    _search_all_extras = list(ctx.search_all_extras)
    _qr_mode = ctx.qr_mode
    _qr_max = ctx.qr_max
    _qr_spec_task = ctx.qr_spec_task
    _lp_routed = ctx.lp_routed
    _canvas_routed = ctx.canvas_routed
    _effective_pattern_id = ctx.effective_pattern_id
    tools_called = ctx.tools_called
    new_state = ctx.state_id
    # Fast-Path-Werte kommen als Eingang herein (None, wenn keine LP-/Canvas-
    # Route lief); auf Standard-/M16-Pfad hier garantiert rebound.
    response_text = ctx.fp_response_text
    wlo_cards_raw = ctx.fp_wlo_cards_raw

    response_outcomes: list = []

    # ── Resolve speculative tool task (if any) ──────────────────────
    # Hat Safety/Policy das spekulierte Tool blockiert → canceln + verwerfen.
    # Sonst awaiten + an generate_response durchreichen (LLM spart den eigenen
    # Tool-Round-Trip). Pattern.sources ist autoritativ: ein Pattern, das MCP
    # nicht explizit erlaubt (oder ein leeres tools-Set hat), unterdrückt die
    # Speculative-Suche; ebenso ein fehlender Pflicht-Slot (Degradation).
    prefetched_tool_payload: dict | None = None
    _schutzantwort = pattern_output.get("response_type") in SCHUTZ_ANTWORTARTEN
    # C9 (ALT ``chat_turn_answer.py:114``): "Durchsuche WLO-Inhalte" steht,
    # solange die spekulative Suche awaitet und die Karten gewählt werden.
    if spec_task is not None and not _lp_routed and not _canvas_routed:
        progress.start("wlo_search", "Durchsuche WLO-Inhalte")
    if spec_task is not None:
        _pat_sources = pattern_output.get("sources")
        _pat_forbids_mcp = _pat_sources is not None and "mcp" not in _pat_sources
        _pat_wants_no_tools = (
            "tools" in pattern_output and not pattern_output["tools"]
        ) and not (_pat_sources and "mcp" in _pat_sources)
        _degradation_blocks = bool(
            pattern_output.get("degradation") and pattern_output.get("missing_slots")
        )
        spec_blocked = (
            spec_tool_name in gesperrt
            or _pat_forbids_mcp
            or _pat_wants_no_tools
            or _lp_routed
            or _canvas_routed
            or _degradation_blocks
            # M16 verwirft das Ergebnis ohnehin (unten) — abbrechen statt abwarten
            # (Paket 10, Audit L-12).
            or ctx.winner_id == "M16"
            # Audit 2026-11-25 (zweites Review A1): eine Schutzantwort zeigt kein Material —
            # auch keinen Vorabruf, der vor der Musterwahl schon lief.
            or _schutzantwort
        )
        if spec_blocked:
            await cancel_and_drain([spec_task])
            logger.info(
                "speculative %s discarded (blocked by safety/pattern)", spec_tool_name
            )
        else:
            try:
                # Paket 16 (D4): nur das Warten — die Suche selbst lief neben der Einordnung.
                with schritt("respond.vorabsuche", ctx.usage):
                    spec_result_text = await spec_task
                if spec_result_text and spec_is_search_all:
                    # O1: search_wlo_all-Envelope in drei Per-Tool-Payloads splitten
                    # (content/collections/topicPages), damit der bestehende
                    # generate_response/parse_wlo_cards-Pfad sie wie einzelne
                    # Tool-Ergebnisse verarbeitet — kein Downstream-Umbau.
                    from boerdi.services.mcp.parsers import _first_json_object as _fjo
                    _envobj = None
                    try:
                        _envobj = json.loads(spec_result_text)
                    except (ValueError, TypeError):
                        _frag = _fjo(spec_result_text)
                        if _frag:
                            try:
                                _envobj = json.loads(_frag)
                            except (ValueError, TypeError):
                                _envobj = None
                    if isinstance(_envobj, dict) and (
                        "content" in _envobj or "collections" in _envobj
                        or "topicPages" in _envobj
                    ):
                        _cpot = _envobj.get("content")
                        _colpot = _envobj.get("collections")
                        _tpot = _envobj.get("topicPages")
                        if isinstance(_cpot, dict) and _cpot.get("results"):
                            prefetched_tool_payload = {
                                "name": "search_wlo_content",
                                "arguments": {"query": spec_query},
                                "result_text": json.dumps(_cpot, ensure_ascii=False),
                            }
                        if isinstance(_colpot, dict) and _colpot.get("results"):
                            _search_all_extras.append({
                                "name": "search_wlo_collections",
                                "arguments": {"query": spec_query},
                                "result_text": json.dumps(_colpot, ensure_ascii=False),
                            })
                        if isinstance(_tpot, dict) and _tpot.get("results"):
                            _search_all_extras.append({
                                "name": "search_wlo_topic_pages",
                                "arguments": {"query": spec_query},
                                "result_text": json.dumps(_tpot, ensure_ascii=False),
                            })
                        logger.info(
                            "speculative search_wlo_all split → "
                            "content=%s collections=%s topicPages=%s",
                            len((_cpot or {}).get("results") or [])
                            if isinstance(_cpot, dict) else 0,
                            len((_colpot or {}).get("results") or [])
                            if isinstance(_colpot, dict) else 0,
                            len((_tpot or {}).get("results") or [])
                            if isinstance(_tpot, dict) else 0,
                        )
                    else:
                        # Kein erkennbares Envelope → als content durchreichen.
                        prefetched_tool_payload = {
                            "name": "search_wlo_content",
                            "arguments": spec_tool_args,
                            "result_text": spec_result_text,
                        }
                elif spec_result_text:
                    prefetched_tool_payload = {
                        "name": spec_tool_name,
                        "arguments": spec_tool_args,
                        "result_text": spec_result_text,
                    }
            except Exception as _e:
                logger.warning("speculative %s failed: %s", spec_tool_name, _e)

    # Extras: auf LP-/Canvas-Routen nie konsumiert → explizit canceln
    # (symmetrisch zu spec_task), sonst laufen sie unbeobachtet weiter.
    if extra_spec_tasks and (_lp_routed or _canvas_routed):
        await cancel_and_drain(t for _n, t in extra_spec_tasks)
        logger.info(
            "speculative extras discarded (lp/canvas route): %d", len(extra_spec_tasks)
        )
        extra_spec_tasks = []

    # Extras (Themenseiten/Inhalte) awaiten + durchreichen: der LLM sieht den
    # Gesamt-Treffer-Pool und wählt IDs, ohne selbst ein zweites Such-Tool zu
    # rufen. Bei search_wlo_all sind sie bereits aus dem Envelope gesplittet.
    prefetched_extras_payload: list[dict] = list(_search_all_extras)
    if extra_spec_tasks and not _lp_routed and not _canvas_routed:
        for _ex_name, _ex_task in extra_spec_tasks:
            if _ex_name in gesperrt:
                await cancel_and_drain([_ex_task])
                continue
            try:
                with schritt("respond.vorabsuche", ctx.usage):
                    _ex_text = await _ex_task
                if _ex_text:
                    prefetched_extras_payload.append({
                        "name": _ex_name,
                        "arguments": {"query": spec_query, "maxResults": 5},
                        "result_text": _ex_text,
                    })
            except Exception as _ex_err:
                logger.warning("speculative extra %s failed: %s", _ex_name, _ex_err)
        extra_spec_tasks = []
        if prefetched_extras_payload:
            logger.info(
                "speculative extras pre-injected: %s",
                [p["name"] for p in prefetched_extras_payload],
            )

    # Vorab Geholtes nur von Werkzeugen, die dieser Zug rufen darf — auch die
    # Aufteilung von ``search_wlo_all`` trägt eigene Namen (Review Paket 9). Hier und
    # nicht erst in ``_assemble_messages``: die Schleife sieht nur die Sperren der
    # Sicherheit, nicht das im Studio Verborgene.
    if prefetched_tool_payload and prefetched_tool_payload["name"] in gesperrt:
        prefetched_tool_payload = None
    prefetched_extras_payload = [
        p for p in prefetched_extras_payload if p["name"] not in gesperrt and not _schutzantwort]

    # Bedarfssteuerung M16: die generische Antwort-LLM-Runde wäre verworfene
    # Arbeit — M16 baut Text + Schwimmlinien-Boxen im Assembly-Slice selbst.
    if ctx.winner_id == "M16":
        response_text = ""
        wlo_cards_raw = []
        tools_called = ["search_wlo_collections", "get_topic_page_content"]
        response_outcomes = []

    if not _lp_routed and not _canvas_routed and ctx.winner_id != "M16":
        # ── CE-Auswahl + Relevanz-Gate (ersetzt select_top_cards) ──────
        # Prefetch-Payloads per Cross-Encoder auf die angezeigten Top-N kürzen +
        # off-topic gaten, BEVOR sie ans Antwort-LLM gehen. Sequenziell und pro
        # Target isoliert (ein fehlgeschlagener Rerank lässt nur DIESES Target
        # ungegatet).
        #
        # **W7 (2026-08-09): wieder im gedeckelten Rerank-Pool.** Hier stand
        # „V13: kein CPU-Rerank-Pool mehr — das Gate ist synchron und
        # deterministisch". Das stimmte, solange hinter dem Seam nichts hing.
        # Mit echtem ONNX kostet ein Gate 0,2–0,5 s CPU (gemessen: 25
        # Kartenzeilen = 507 ms bei intra_op=1) — direkt im Event-Loop steht
        # in dieser Zeit der ganze Worker, samt der SSE-Ströme aller anderen
        # Nutzer. „Synchron" sagt etwas über Determinismus, nichts über den
        # Ausführungsort.
        try:
            from functools import partial as _partial

            from boerdi.services.card_reranker import rerank_gate_envelope as _ce_gate
            from boerdi.services.rag.rerank import run_in_rerank_pool as _rerank_pool
            _ce_targets: list[dict] = []
            if prefetched_tool_payload and prefetched_tool_payload.get("result_text"):
                _ce_targets.append(prefetched_tool_payload)
            _ce_targets.extend(
                p for p in prefetched_extras_payload if p.get("result_text")
            )
            # Soft-Fallback (Themenseiten nicht hart auf 0 gaten) NUR wenn der
            # User explizit Themenseiten browsen will.
            _wants_tp = "themenseite" in (
                (req.message or "") + " " + (spec_query or "")
            ).lower()
            for _p in _ce_targets:
                try:
                    # `partial`, weil der Executor nur positionale Argumente
                    # durchreicht (ALT-Muster, dort mit derselben Begründung).
                    # Paket 16 (D4): CPU im Rerank-Pool — auf 2 Kernen die Engstelle unter Last.
                    with schritt("respond.rerank", ctx.usage):
                        _nt, _ = await _rerank_pool(_partial(
                            _ce_gate,
                            spec_query, _p["result_text"],
                            tool_name=_p.get("name", ""), allow_soft_fallback=_wants_tp,
                        ))
                    _p["result_text"] = _nt
                except Exception as _ge:
                    logger.warning(
                        "CE card-gate failed for %s: %s", _p.get("name", ""), _ge
                    )
        except Exception as _ce_err:
            logger.warning("CE card-gate failed: %s", _ce_err)

        # MCP-Client die Classifier-Entities dieses Turns mitgeben (fach, thema,
        # …); Tool-Preprocessors self-korrigieren damit LLM-Argumente.
        # Underscore-Keys (Page-Metadaten-Cache) fallen raus.
        try:
            from boerdi.services.mcp.arg_resolvers import (
                set_request_hints as _set_request_hints,
            )
            _entities = classification_dict.get("entities", {}) or {}
            _set_request_hints({
                k: v for k, v in _entities.items() if not str(k).startswith("_")
            })
        except Exception:
            logger.debug("set_request_hints failed", exc_info=True)

        # QR-Policy speculative: QR-Generator PARALLEL zum Antwort-LLM starten.
        # Er kennt Pattern/Entities/CE-gegatete Treffer — nicht den Antworttext.
        # Der Konsistenz-/Fallback-Check folgt im Assembly-Slice. Nicht, wenn
        # der Antwort-Aufruf die Vorschläge selbst liefert (``respond_to_user``):
        # die Zusammenstellung nähme ihn ohnehin nie (Plan 2026-09-30, T4).
        _qr_count_eff = _qr_max if _qr_max is not None else _qr_default_count()
        if (_qr_mode == "speculative" and _qr_spec_task is None and _qr_count_eff > 0
                and not inline_anzahl(pattern_output)):
            try:
                _spec_titles: list[str] = []
                _spec_payloads = (
                    [prefetched_tool_payload] if prefetched_tool_payload else []
                ) + list(prefetched_extras_payload or [])
                for _p in _spec_payloads:
                    if len(_spec_titles) >= 5:
                        break
                    if _p and _p.get("result_text"):
                        for _c in parse_wlo_cards(_p["result_text"]):
                            _t = (_c.get("title") or "").strip()
                            if _t and _t not in _spec_titles:
                                _spec_titles.append(_t)
                            if len(_spec_titles) >= 5:
                                break
                _qr_spec_task = asyncio.create_task(generate_quick_replies(
                    message=req.message,
                    response_text=_spec_qr_response_block(
                        _effective_pattern_id,
                        pattern_output.get("short_purpose") or "",
                        _spec_titles,
                    ),
                    classification={
                        **classification_dict,
                        "entities": dict(classification_dict.get("entities") or {}),
                    },
                    session_state={
                        **session_state,
                        "entities": dict(session_state.get("entities") or {}),
                    },
                    usage_acc=usage_acc,
                    count=_qr_count_eff,
                    lang=resolve_locale(req.environment.locale),
                ))
                # Same guard every other fire-and-forget task carries (see
                # ``services/prefetch.py``): if the turn errors before
                # ``assemble`` consumes this task, its exception is retrieved
                # here instead of surfacing as a stray "Task exception was never
                # retrieved" (audit 2026-08-12).
                _qr_spec_task.add_done_callback(_retrieve_task_exception)
                # Paket 19 (N-30): scheitert der Zug vor ``assemble``, räumt ``run_turn`` ab.
                merke_zug_aufgabe(_qr_spec_task)
            except Exception as _sqr_err:
                logger.warning("speculative QR start failed: %s", _sqr_err)
                _qr_spec_task = None

        # Token-Streaming (Plan 2026-10-01, T11): offen → der Strom geht an die
        # Antwortrunde; gesperrt oder ohne Strom → ``None`` wie bisher.
        _antwort_strom = strom_fuer_muster_zug(on_token, ctx, pattern_output)
        # Drittes Review U2, Befund 2: wie im Agent-Zug — nach der Sicherheitsprüfung merken,
        # sonst den gemerkten Entwurf kurz rahmen; die Vorrunde der Schleife nimmt ihn als Vorlage.
        _entities = session_state.setdefault("entities", {})
        # Gegenreview 2026-11-05: der Antwort-Zug zählt nicht zu den Folgezügen.
        _letzter = entwurf_merken.rahmen_fuer_zug(_entities, ctx.ui_antwort)
        # U3-2b: ein Dienst (Strukturentwurf ``aus_dokument``) liest das Dokument erst bei Bedarf.
        session_state[TEIL_LADER_KEY] = arbeitsstand.teil_lader(session, req.session_id, _entities)
        # Plan 2026-11-16, TG-3d: welche Strukturdokumente gelten, sagt der Vorgang (Teil
        # ``strukturdokument``), sonst alle lesbaren der Sitzung
        session_state[DOKUMENT_LADER_KEY] = dokument_lader(session, req.session_id,
                                                           session_state[TEIL_LADER_KEY])
        session_state[TEXTE_LADER_KEY] = texte_lader(session, req.session_id)
        # Review Paket U, MAJOR 3: das Upload-Feld zählt, was die Sitzung schon hält
        session_state[BELEGUNG_KEY] = ablage_belegung(session, req.session_id)
        # Den Verweis hat der Preflight aufgefrischt (``arbeitsstand.auffrischen``).
        _kennzeile = arbeitsstand.kennzeile(_entities, arbeitsstand.aufrufer_fuer(req.session_id))
        # TW-6: ohne Arbeitsgrundlage lenkt ein Modul-Aufruf auf einen passenden Ablauf um; ein
        # zielneutrales Upload-Feld nur bei einem Themenbaum-Wunsch (Review TG-2, M3 c)
        ablauf_vorschlag.zug_merken(session_state, _entities,
                                    arbeitsstand.aufrufer_fuer(req.session_id), req.message)
        # Paket A2b: am agent-Schritt eines Laufs die Zeile dazu (Werkzeuge engt nur der Agent ein).
        # Nicht unter einem von der Sicherheitsprüfung vorgegebenen Muster (Review A2b, Befund 1).
        _ki = ki_schritt.fuer_zug(session_state, req.session_id, safety)
        if _ki:
            # Plan 2026-11-11, TW-2: die Vorgaben des Schritts für die Module dieses Zugs
            # (Review TW-2, Befund 4: nur für die Werkzeuge des Schritts — wie im Agent-Weg)
            session_state[VORGABEN_KEY] = (
                ki_schritt.vorgaben(_ki[1], resolve_locale(req.environment.locale)),
                frozenset(_ki[1].agent.werkzeuge if _ki[1].agent else ()))
            # Plan 2026-11-16, TG-5 (G-E8): die Antworten des Laufs belegen den Auftrag vor
            _vorbelegt = await vorbelegung.vorbelegung(
                _ki[1], arbeitsstand.teil_lader(session, req.session_id, _entities),
                ki_schritt.beantwortet(session_state, req.session_id),
                resolve_locale(req.environment.locale), ablauf=_ki[0])
            session_state[VORBELEGUNG_KEY] = (
                _vorbelegt, frozenset(_ki[1].agent.werkzeuge if _ki[1].agent else ()))
            # Plan 2026-11-19, A2 (E4): feste Argumente des Schritts (je Werkzeug, der Ablauf vor)
            session_state[FESTE_KEY] = _ki[1].agent.feste_argumente if _ki[1].agent else None
            _kennzeile = "\n\n".join(t for t in (_kennzeile, ki_schritt.zeile(
                *_ki, resolve_locale(req.environment.locale),
                zuege=ki_schritt.zaehlen(_entities, *_ki), eingeengt=False,
                nachricht=req.message),
                # Rückmeldung 13.11.: die Antworten des Laufs aus dem Vorgang (wie im Agent-Weg).
                # Ein eigener Lader (Review 13.11.): der geteilte merkt sich den Vorgang — vor
                # der Werkzeug-Schleife gelesen, sähe ein späteres ``$teil`` neue Teile nicht.
                await ki_schritt.daten_zeile(
                    _ki[0], arbeitsstand.teil_lader(session, req.session_id, _entities),
                    ki_schritt.beantwortet(session_state, req.session_id)),
                vorbelegung.zeile(_vorbelegt, resolve_locale(req.environment.locale))) if t)
        elif not req.action and not ablauf_zug.lauf_wartet(req.session_id, session_state) \
                and (_anmelde := ablauf_zug.anmelde_zeile(
                    req.message, resolve_locale(req.environment.locale),
                    ohne=ablauf_zug.abgelehnt(req.session_id, session_state))):
            # Rückmeldung 11.11.: der Ablauf der Wendung braucht eine Anmeldung (wie im Agent-Weg)
            _kennzeile = "\n\n".join(t for t in (_kennzeile, _anmelde) if t)
        progress.start("response", "LLM response generation")
        try:
            (
                response_text, wlo_cards_raw, tools_called, response_outcomes
            ) = await generate_response(
                session,
                message=req.message,
                history=history,
                classification=classification_dict,
                # Querschnitts-Review TW, Befund 5: am KI-Schritt auch dessen Module
                pattern_output=(ki_schritt.mit_schrittmodulen(pattern_output, _ki[1]) if _ki
                                else pattern_output),
                pattern_label=ctx.winner_label,
                session_state=session_state,
                environment=env,
                rag_context=memory_context,  # Only memory, no blind RAG injection
                available_rag_areas=available_rag_areas,
                rag_config=rag_config,
                blocked_tools=list(safety.blocked_tools or []),
                prefetched_tool=prefetched_tool_payload,
                prefetched_extras=prefetched_extras_payload,
                canvas_state=req.canvas_state,
                usage_acc=usage_acc,
                on_token=_antwort_strom,
                # T1 (Paket 7): neben der Klassifikation gerechnet (``assess``).
                rag_einbettung=ctx.rag_einbettung,
                # Paket U1-d2: die Antwort auf die Auswahl-Frage des vorigen Zugs (oder die
                # Frage selbst) gerahmt vor der Nachricht — wie im Agent-Zug.
                vorsatz="\n\n".join(t for t in (
                    _kennzeile,
                    frage_vorsatz(ctx.ui_antwort, ctx.geschlossene_frage, _letzter)) if t),
                # Querschnitts-Review AS-5, Befund 2: am KI-Schritt eines Laufs schlägt die KI
                # keinen anderen Ablauf vor — wie im Agent-Modus; ebenso nicht, wo die Chips einer
                # wartenden Wahl den Platz füllen (offen seit AS-5b).
                ohne_ablaeufe=bool(_ki) or not wahl_zug.platz_fuer_vorschlag(
                    req.session_id, session_state, resolve_locale(req.environment.locale),
                    req.environment.quick_replies_max),
            )
            if _antwort_strom is not None:
                _antwort_strom.schliessen()  # den zurückgehaltenen Rest senden
        except Exception as _gen_err:
            # Der Antwort-LLM-Call ist die größte Quelle intermittierender Fehler
            # (Rate-Limit, Netz, JSON). Ohne Guard wird jeder Blip ein 500 →
            # Frontend schluckt es als generisches "etwas ist schiefgelaufen".
            # Stattdessen freundlich degradieren + spekulativ-geholte Karten
            # behalten, damit der User noch etwas Nützliches sieht.
            if isinstance(_gen_err, LlmAusgelastet):
                # Review 2026-10-30: Last, kein Fehler — etwa die RAG-Einbettung eines
                # ausgelasteten Zugs; ``llm_platz_frist`` meldet sie gedrosselt.
                logger.info("generate_response: kein LLM-Platz frei — Zug ausgelastet")
            elif ist_voruebergehend(_gen_err):
                # Paket 19 (N-16): Frist, 429, Verbindung — ohne Traceback, gedrosselt.
                melde_voruebergehend(logger, "generate_response", _gen_err)
            elif isinstance(_gen_err, KeinDelegationsToken):
                # Paket D (E4): aufgelegt bzw. unbrauchbares Token — erwartet, kein b-api-Aufruf
                logger.info("generate_response: ohne Delegations-Token (%s)", _gen_err.grund)
            else:
                logger.exception("generate_response failed (%s)", type(_gen_err).__name__)
            # Kam der Fehler aus der Datenbank (etwa der RAG-Abfrage), steht die
            # geteilte Zug-Sitzung jetzt in einer abgebrochenen Transaktion —
            # ohne Rollback scheiterte danach ``persist``, und die freundliche
            # Antwort ginge mit dem Zustand verloren (F-1-Klasse, Audit
            # 2026-09-29). Offen sind hier nur Lesevorgänge.
            try:
                await session.rollback()
            except Exception:
                logger.debug("rollback after generate_response failure failed",
                             exc_info=True)
            # Paket 18C/D: in der Sprache der Person, mit Fehlernummer statt Fehlerklasse;
            # Paket 18F: ohne LLM-Platz die „ausgelastet“-Blase.
            response_text = antwort_fehlertext(resolve_locale(req.environment.locale),
                                               "error.answerFailed", fehler=_gen_err)
            # Eine Frage zur Fehlerblase zeigte ein Auswahlfeld zu einem gescheiterten Zug — ebenso
            # ein Ablauf-Knopf (Review AS-5b, Befund 3).
            session_state.pop(MODUL_BLOECKE_KEY, None)
            session_state.pop(ablauf_vorschlag.SITZUNG_KEY, None)
            wlo_cards_raw = []
            tools_called = ["error"]
            response_outcomes = []
            if prefetched_tool_payload and prefetched_tool_payload.get("result_text"):
                try:
                    wlo_cards_raw = parse_wlo_cards(
                        prefetched_tool_payload["result_text"]
                    )
                    # NEU-Deviation: resolve_discipline_labels ist in NEU ein
                    # No-op-Stub (Präzedenz direct_actions/lp_fast_path/tool_loop)
                    # — ALT rief hier ``await resolve_discipline_labels(...)``.
                except Exception as _spec_parse_err:
                    logger.warning(
                        "could not salvage spec cards in error path: %s",
                        _spec_parse_err,
                    )

        # Paket U1-d2: Blöcke der Modul-Werkzeuge (``turn_persist`` speichert und liefert sie);
        # eine Frage merkt sich die Sitzung, darunter keine Schnellantworten — wie im Agent-Zug.
        # Gemerkt wird nur eine Frage, die die Regeln je Antwort übersteht (Review U1 gesamt).
        session_state.pop(DOKUMENT_LADER_KEY, None)
        session_state.pop(TEXTE_LADER_KEY, None)
        session_state.pop(TEIL_LADER_KEY, None)
        session_state.pop(BELEGUNG_KEY, None)
        session_state.pop(VORGABEN_KEY, None)
        session_state.pop(VORBELEGUNG_KEY, None)
        session_state.pop(FESTE_KEY, None)
        ctx.ui_bloecke = regeln_anwenden(list(session_state.pop(MODUL_BLOECKE_KEY, None) or []))
        entwurf_merken.aus_bloecken(session_state.setdefault("entities", {}), ctx.ui_bloecke)
        if offen := next((b for b in ctx.ui_bloecke if b.art == "abfragen"), None):
            merke_frage(session_state.setdefault("entities", {}), offen)
            ctx.qr_mode = "none"
            if not (response_text or "").strip():
                response_text = bot_text(resolve_locale(req.environment.locale),
                                         frage_satz(ctx.ui_bloecke))

        # Aussetzer des Anbieters, der auch die Wiederholungen im Tool-Loop
        # überlebt hat (``llm.LEERLAUF_VERSUCHE``): kein Fehler, nur eine
        # leere Antwort. Der Guard oben fängt ausschließlich **Exceptions** —
        # ein leerer Text lief bis hier unbemerkt durch bis in die leere
        # Blase, und ein stiller Ausfall ist der schlechtere von beiden.
        #
        # Absichtlich INNERHALB dieses Zweigs: M16 setzt ``response_text``
        # weiter oben mit voller Absicht auf "" (den Text baut das Assembly),
        # und ein gerouteter Schnellweg bringt seinen eigenen mit. Beide
        # dürfen diesen Satz nie sehen.
        #
        # Derselbe Satz wie im Agent-Modus (``agent.failed``) — es ist
        # derselbe Ausfall, und zwei Formulierungen dafür wären zwei Wahrheiten
        # (``error.answerFailed`` ist derselbe Satz mit Fehlernummer).
        #
        # Audit 2026-11-25: Lieferte der Zug schon etwas — eine Box (``zeige_dokument``), Karten
        # oder Modul-Blöcke —, ist er kein Ausfall: dann der kurze Begleitsatz wie im Agent-Weg
        # (``agent_abschluss``), nicht der Fehlersatz über einer gültigen Box.
        if not (response_text or "").strip():
            geliefert = bool(session_state.get(GELIEFERTE_DOKUMENTE_KEY) or wlo_cards_raw
                             or ctx.ui_bloecke)
            logger.warning(
                "Muster-Weg: Antwort ohne Text (Muster %s, %s) — %s",
                ctx.winner_id, "mit Ergebnis" if geliefert else "ohne Ergebnis",
                "Begleitsatz" if geliefert else "ehrlicher Ersatzsatz")
            response_text = bot_text(resolve_locale(req.environment.locale),
                                     "agent.delivered" if geliefert else "agent.failed")

    # Policy-Disclaimer + Medium-Risk-Notiz (seit A4c-2b in ``domain/answer_notes``,
    # weil der Agent-Modus denselben Text zu verantworten hat).
    response_text = append_answer_notes(response_text, policy=policy, safety=safety)
    # Hartcodierte Ansage, wenn dieser Zug eine Anleitung geladen hat
    # (Nutzer-Vorgabe 2026-08-16). Sie steht VOR den Hinweisen oben, weil
    # sie ansagt, was gleich kommt — und nach ihnen berechnet, weil sie
    # dem fertigen Text vorangestellt wird.
    response_text = mit_ladehinweis(
        response_text,
        (session_state or {}).get("entities"),
        (session_state or {}).get("turn_count"),
    )

    # Triple-Schema T-25/27: Confidence + State-Hint aus den Tool-Outcomes.
    from boerdi.services.outcome_service import adjust_confidence, derive_state_hint
    final_confidence = adjust_confidence(
        classification.intent_confidence, response_outcomes
    )
    state_hint = derive_state_hint(response_outcomes)
    if state_hint and state_hint != new_state:
        logger.info("Outcome-based state hint: %s -> %s", new_state, state_hint)
        new_state = state_hint

    # ── Ergebnisse zurück in den TurnContext ───────────────────────
    ctx.response_text = response_text
    ctx.wlo_cards_raw = wlo_cards_raw
    ctx.tools_called = tools_called
    ctx.debug.outcomes = response_outcomes
    ctx.state_id = new_state
    ctx.debug.confidence = final_confidence
    ctx.qr_spec_task = _qr_spec_task
    return ctx
