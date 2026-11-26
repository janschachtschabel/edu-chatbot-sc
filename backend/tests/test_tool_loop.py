"""P5-3 tool-loop: ``_max_iterations_fallback`` (P16), ``_assemble_messages``
(P12/P14) and ``_run_tool_loop`` (P15) — ports of ALT llm_tool_loop.py:199-236,
239-563 and 565-1158.

ALT drove all three only indirectly via ``generate_response``; these pins
exercise them directly. Boundaries faked: ``llm._acompletion`` (transport,
mirroring test_llm_curation) for the fallback; ``llm.chat_completion`` /
``tool_loop._stream_completion`` for the loop's LLM rounds; the lazy
rag/parser/outcome/config seams are patched at their source modules
(``rag.retrieval``, ``mcp.parsers``, ``outcome_service``, ``config_loader``)
and the module-level ``parse_wlo_cards`` binding on ``tool_loop`` itself —
matching where ALT declares each patch point.
"""

from __future__ import annotations

import asyncio
import json
import logging
from types import SimpleNamespace

import pytest

from boerdi.services import (
    card_collect,
    llm,
    tool_loop,
    tool_loop_fallback,
    tool_loop_messages,
)
from boerdi.settings import get_settings


def _content_resp(text):
    return SimpleNamespace(
        model="gpt-5.6-luna",
        choices=[SimpleNamespace(message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(
            prompt_tokens=50, completion_tokens=20,
            prompt_tokens_details=SimpleNamespace(cached_tokens=0)),
    )


class _Capture:
    def __init__(self, text=None, raises=None):
        self.text, self.raises = text, raises
        self.calls: list[dict] = []

    async def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.raises is not None:
            raise self.raises
        return _content_resp(self.text)


def _run(monkeypatch, cap, *, messages=None, all_cards=None,
         tools_called=None, outcomes=None):
    get_settings.cache_clear()
    llm.reset()
    monkeypatch.setattr(llm, "_acompletion", cap)
    return asyncio.run(tool_loop_fallback._max_iterations_fallback(
        [] if messages is None else messages,
        [] if all_cards is None else all_cards,
        [] if tools_called is None else tools_called,
        [] if outcomes is None else outcomes,
    ))


def test_fallback_summarizes_when_cards_present(monkeypatch):
    cap = _Capture(text="Kurz zusammengefasst.")
    cards = [{"node_id": "a"}, {"node_id": "b"}]
    tools = ["search_wlo_content"]
    outs = ["o1"]
    base = [{"role": "user", "content": "finde X"}]
    text, out_cards, out_tools, out_outs = _run(
        monkeypatch, cap, messages=base,
        all_cards=cards, tools_called=tools, outcomes=outs)
    assert text == "Kurz zusammengefasst."
    # cards / tools / outcomes pass straight through, same objects
    assert out_cards is cards and out_tools is tools and out_outs is outs
    # ALT appends exactly ONE closing "summarize now, no more tools" user turn
    sent = cap.calls[0]["messages"]
    assert sent[:-1] == base
    assert sent[-1]["role"] == "user"
    assert "ohne weitere Tool-Aufrufe" in sent[-1]["content"]


def test_fallback_strips_reasoning_markers(monkeypatch):
    cap = _Capture(text="<think>Plan</think>Fertige Antwort")
    text, *_ = _run(monkeypatch, cap, all_cards=[{"node_id": "a"}])
    assert text == "Fertige Antwort"


def test_fallback_empty_summary_falls_through_to_card_count(monkeypatch):
    cap = _Capture(text="   ")  # whitespace → empty after strip → generic line
    cards = [{"node_id": "a"}, {"node_id": "b"}, {"node_id": "c"}]
    text, *_ = _run(monkeypatch, cap, all_cards=cards)
    assert text == (
        "Ich habe 3 passende Materialien für dich gefunden — "
        "schau sie dir gerne an:"
    )


def test_fallback_summary_exception_falls_through_to_card_count(monkeypatch, caplog):
    cap = _Capture(raises=RuntimeError("boom"))
    with caplog.at_level(logging.WARNING):
        text, *_ = _run(monkeypatch, cap, all_cards=[{"node_id": "a"}])
    assert text == (
        "Ich habe 1 passende Materialien für dich gefunden — "
        "schau sie dir gerne an:"
    )
    assert "Fallback summary failed" in caplog.text


def test_fallback_no_cards_returns_no_answer_and_skips_llm(monkeypatch):
    cap = _Capture(text="unused")
    text, out_cards, out_tools, out_outs = _run(monkeypatch, cap, all_cards=[])
    assert text == "Ich konnte leider keine Antwort generieren."
    assert cap.calls == []  # no cards → no LLM round-trip


# ---------------------------------------------------------------------------
# _assemble_messages (P12/P14): system + canvas context + history[-10:],
# RAG always-prefetch as simulated tool call, MCP prefetch injection
# primary/extras, node_id dedupe, UI-box status message, tools_called/
# outcomes seeding, retrieval-settings passthrough.
# ---------------------------------------------------------------------------

_SESSION = object()  # opaque; only forwarded to the (faked) get_rag_context


class _RagCtx:
    """Fake for rag.retrieval.get_rag_context capturing the call."""

    def __init__(self, text="", sources=None):
        self.text, self.sources = text, list(sources or [])
        self.calls: list[dict] = []

    async def __call__(self, session, query, areas=None, top_k=3,
                       min_score=0.25, max_chars_per_area=0, out_sources=None,
                       query_emb=None):  # T1: geprüft in test_tool_loop_messages_rag
        self.calls.append({
            "session": session, "query": query, "areas": areas, "top_k": top_k,
            "min_score": min_score, "max_chars_per_area": max_chars_per_area,
        })
        if out_sources is not None:
            out_sources.extend(self.sources)
        return self.text


def _run_assemble(monkeypatch, *, rag_ctx=None, settings=None,
                  parse_cards=None, parse_topic=None, **kw):
    from boerdi.services.mcp import parsers
    from boerdi.services.rag import retrieval

    monkeypatch.setattr(
        retrieval, "get_retrieval_settings",
        lambda: settings
        or {"top_k": 7, "min_score": 0.4, "max_chars_per_area": 5000})
    monkeypatch.setattr(retrieval, "get_rag_context", rag_ctx or _RagCtx())
    if parse_cards is not None:
        # Seit 2026-08-16 parst die Prefetch-Einspeisung über
        # ``card_collect.parse_cards_for_tool`` statt über eine eigene Kopie der
        # Weiche. Der Standardparser bleibt die Naht — so behalten die Tests ihr
        # „gegebener Text → diese Karten", und die Weiche selbst wird mitgeprüft
        # statt umgangen.
        monkeypatch.setattr(card_collect, "parse_wlo_cards", parse_cards)
    if parse_topic is not None:
        monkeypatch.setattr(parsers, "parse_wlo_topic_page_cards", parse_topic)

    args = dict(
        session=_SESSION,
        message="finde material",
        history=[],
        pattern_output={},
        pattern_label="M06",
        session_state={},
        available_rag_areas=None,
        rag_config=None,
        blocked_tools=[],
        prefetched_tool=None,
        prefetched_extras=None,
        canvas_state=None,
        system="SYS",
        _inline_grouping_mode=False,
        _pattern_sources_decl=None,
        _rag_allowed_for_pattern=True,
    )
    args.update(kw)
    return asyncio.run(tool_loop_messages._assemble_messages(**args))


def test_assemble_minimal_stack_and_settings_passthrough(monkeypatch):
    (messages, all_cards, tools_called, outcomes, knowledge_prefetched,
     always_areas, mcp_prefetched, top_k, min_score, max_chars) = \
        _run_assemble(monkeypatch, history=[{"role": "user", "content": "hi"}])
    assert messages == [
        {"role": "system", "content": "SYS"},
        {"role": "user", "content": "hi"},
        {"role": "user", "content": "finde material"},
    ]
    assert all_cards == [] and tools_called == [] and outcomes == []
    assert knowledge_prefetched is False and mcp_prefetched is False
    assert always_areas == []
    # retrieval settings are read once and passed through for the tool loop
    assert (top_k, min_score, max_chars) == (7, 0.4, 5000)


def test_assemble_trims_history_to_last_10(monkeypatch):
    history = [{"role": "user", "content": f"m{i}"} for i in range(12)]
    messages = _run_assemble(monkeypatch, history=history)[0]
    # system + 10 history + current user message
    assert len(messages) == 12
    assert messages[1]["content"] == "m2" and messages[10]["content"] == "m11"


def test_assemble_canvas_context_injected_for_material(monkeypatch):
    md = "x" * 5000
    canvas = {"mode": "material", "title": "Bruchrechnung",
              "material_type": "Arbeitsblatt", "markdown": md}
    messages = _run_assemble(monkeypatch, canvas_state=canvas)[0]
    ctx = messages[1]
    assert ctx["role"] == "system"
    assert "Canvas-Modus: material" in ctx["content"]
    assert "Titel: Bruchrechnung" in ctx["content"]
    assert "Material-Typ: Arbeitsblatt" in ctx["content"]
    # markdown capped at 4000 chars
    assert "x" * 4000 in ctx["content"] and "x" * 4001 not in ctx["content"]


def test_assemble_canvas_cards_mode_shows_count_not_markdown(monkeypatch):
    canvas = {"mode": "cards", "cards_count": 6, "markdown": "SOLLNICHTREIN"}
    messages = _run_assemble(monkeypatch, canvas_state=canvas)[0]
    ctx = messages[1]["content"]
    assert "Angezeigte Kacheln: 6" in ctx
    assert "SOLLNICHTREIN" not in ctx


def test_assemble_canvas_skipped_when_empty(monkeypatch):
    for canvas in (None, {}, {"mode": "empty", "markdown": "x"}):
        messages = _run_assemble(monkeypatch, canvas_state=canvas)[0]
        assert messages == [
            {"role": "system", "content": "SYS"},
            {"role": "user", "content": "finde material"},
        ]


def test_assemble_rag_always_prefetch_injects_simulated_tool_call(monkeypatch):
    rag = _RagCtx(text="WISSEN-KONTEXT")
    state: dict = {}
    (messages, _cards, tools_called, _outs, knowledge_prefetched,
     always_areas, _mcp, *_rest) = _run_assemble(
        monkeypatch, rag_ctx=rag, session_state=state,
        available_rag_areas=["hilfe", "extra"],
        rag_config={"hilfe": {"mode": "always"}, "extra": {"mode": "on_demand"}})
    assert knowledge_prefetched is True and always_areas == ["hilfe"]
    # settings flow into the retrieval call, session is forwarded as-is
    assert rag.calls == [{
        "session": _SESSION, "query": "finde material", "areas": ["hilfe"],
        "top_k": 7, "min_score": 0.4, "max_chars_per_area": 5000,
    }]
    # stack: system, user, simulated assistant tool call, tool result — and
    # NO second plain user message afterwards
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "tool"]
    tc = messages[2]["tool_calls"][0]
    assert tc["id"] == "prefetch_knowledge"
    assert tc["function"]["name"] == "query_knowledge"
    assert json.loads(tc["function"]["arguments"]) == {
        "area": "hilfe", "query": "finde material"}
    assert messages[3]["tool_call_id"] == "prefetch_knowledge"
    # Paket 9 (V6): der Auszug gerahmt, der eigene Vermerk davor außerhalb.
    from boerdi.domain.untrusted_text import frame_wissen
    assert messages[3]["content"] == (
        "[Bereits durchsuchte Bereiche: hilfe]\n\n" + frame_wissen("WISSEN-KONTEXT"))
    assert tools_called == ["query_knowledge (prefetch)"]
    assert state["_rag_areas_used"] == ["hilfe"]


def test_assemble_rag_gate_closed_skips_prefetch(monkeypatch):
    rag = _RagCtx(text="WISSEN")
    (messages, _cards, tools_called, _outs, knowledge_prefetched,
     always_areas, *_rest) = _run_assemble(
        monkeypatch, rag_ctx=rag,
        available_rag_areas=["hilfe"], rag_config={"hilfe": {"mode": "always"}},
        _rag_allowed_for_pattern=False)
    assert rag.calls == []  # gate closed → no retrieval round-trip
    assert knowledge_prefetched is False and always_areas == []
    assert tools_called == []
    assert messages[-1] == {"role": "user", "content": "finde material"}


def test_assemble_rag_empty_context_falls_back_to_plain_user(monkeypatch):
    rag = _RagCtx(text="")
    state: dict = {}
    (messages, _cards, tools_called, _outs, knowledge_prefetched,
     always_areas, *_rest) = _run_assemble(
        monkeypatch, rag_ctx=rag, session_state=state,
        available_rag_areas=["hilfe"], rag_config={"hilfe": {"mode": "always"}})
    # empty context → no injection, but always_areas were still computed
    assert knowledge_prefetched is False and always_areas == ["hilfe"]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert tools_called == [] and "_rag_areas_used" not in state


def test_assemble_rag_out_sources_deduped_into_session_state(monkeypatch):
    rag = _RagCtx(text="WISSEN", sources=["s1.md", "s2.md"])
    state = {"_rag_top_sources": ["s1.md"]}
    _run_assemble(
        monkeypatch, rag_ctx=rag, session_state=state,
        available_rag_areas=["hilfe"], rag_config={"hilfe": {"mode": "always"}})
    assert state["_rag_top_sources"] == ["s1.md", "s2.md"]


def test_assemble_mcp_prefetch_primary_injected(monkeypatch):
    from boerdi.api.schemas import ToolOutcome
    cards = [{"node_id": "n1", "title": "T1"}]
    (messages, all_cards, tools_called, outcomes, _kp, _aa,
     mcp_prefetched, *_rest) = _run_assemble(
        monkeypatch, parse_cards=lambda txt: list(cards),
        prefetched_tool={"name": "search_wlo_content",
                         "arguments": {"searchQuery": "bruch"},
                         "result_text": "RAW-MCP"})
    assert mcp_prefetched is True and all_cards == cards
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "tool"]
    tc = messages[2]["tool_calls"][0]
    assert tc["id"] == "prefetch_mcp"
    assert tc["function"]["name"] == "search_wlo_content"
    assert json.loads(tc["function"]["arguments"]) == {"searchQuery": "bruch"}
    # not in inline mode → redaction passes the raw text through (capped)
    assert messages[3] == {"role": "tool", "tool_call_id": "prefetch_mcp",
                           "content": "RAW-MCP"}
    assert tools_called == ["search_wlo_content (prefetch)"]
    assert outcomes == [ToolOutcome(tool="search_wlo_content",
                                    status="success", item_count=1)]


def test_assemble_mcp_prefetch_blocked_tool_skipped(monkeypatch):
    (messages, all_cards, tools_called, outcomes, _kp, _aa,
     mcp_prefetched, *_rest) = _run_assemble(
        monkeypatch, parse_cards=lambda txt: [{"node_id": "n1"}],
        blocked_tools=["search_wlo_content"],
        prefetched_tool={"name": "search_wlo_content", "arguments": {},
                         "result_text": "RAW"})
    assert mcp_prefetched is False and all_cards == []
    assert [m["role"] for m in messages] == ["system", "user"]
    assert tools_called == [] and outcomes == []


def test_assemble_mcp_prefetch_topic_pages_uses_topic_parser(monkeypatch):
    topic_calls: list[str] = []

    def fake_topic(txt):
        topic_calls.append(txt)
        return [{"node_id": "tp1", "topic_pages": [{"u": 1}]}]

    def fail_cards(txt):  # normal parser must NOT run for topic pages
        raise AssertionError("parse_wlo_cards called for search_wlo_topic_pages")

    all_cards = _run_assemble(
        monkeypatch, parse_cards=fail_cards, parse_topic=fake_topic,
        prefetched_tool={"name": "search_wlo_topic_pages", "arguments": {},
                         "result_text": "TP-RAW"})[1]
    assert topic_calls == ["TP-RAW"]
    assert all_cards == [{"node_id": "tp1", "topic_pages": [{"u": 1}]}]


def test_assemble_mcp_prefetch_reicht_den_server_typ_durch(monkeypatch):
    """Die Prefetch-Einspeisung übernimmt den Kartentyp des Servers unverändert.

    Ohne Parser-Attrappe: der Umschlag geht durch den ECHTEN Parser. Vorher
    pinnte dieser Test, dass ein fehlender ``node_type`` zu ``"collection"``
    ergänzt wird — das konnte nur die Attrappe erzeugen, die den Schlüssel
    wegließ. Am echten Weg gab es diesen Fall nie.
    """
    umschlag = json.dumps({"total": 2, "count": 2, "results": [
        {"nodeId": "c1", "title": "Sammlung Optik", "nodeType": "collection"},
        {"nodeId": "i1", "title": "Ein Arbeitsblatt", "nodeType": "content"},
    ]})
    all_cards = _run_assemble(
        monkeypatch,
        prefetched_tool={"name": "search_wlo_collections", "arguments": {},
                         "result_text": umschlag})[1]
    assert [(c["node_id"], c["node_type"]) for c in all_cards] == [
        ("c1", "collection"), ("i1", "content")]


def test_assemble_parse_error_still_injects_with_empty_outcome(monkeypatch):
    def boom(txt):
        raise ValueError("kaputt")

    (messages, all_cards, _tools, outcomes, _kp, _aa,
     mcp_prefetched, *_rest) = _run_assemble(
        monkeypatch, parse_cards=boom,
        prefetched_tool={"name": "search_wlo_content", "arguments": {},
                         "result_text": "RAW"})
    # parsing failed, but the simulated tool call is still injected
    assert mcp_prefetched is True and all_cards == []
    assert [m["role"] for m in messages] == ["system", "user", "assistant", "tool"]
    assert outcomes[0].status == "empty" and outcomes[0].item_count == 0


def test_assemble_gescheiterter_vorabruf_zaehlt_als_fehler(monkeypatch):
    """Paket 18B: ein Vorabruf, der nur „MCP error …“ brachte, galt als ``empty`` —
    Zuversicht und Auswertung lasen „nichts gefunden“, wo die Suche gar nicht lief.
    Der Fehlertext selbst bleibt aus dem Ergebnis (Debug-Block, Paket 18D)."""
    outcomes = _run_assemble(
        monkeypatch, parse_cards=lambda txt: [],
        prefetched_tool={"name": "search_wlo_content", "arguments": {},
                         "result_text": "MCP error: Name or service not known"})[3]
    assert outcomes[0].status == "error" and outcomes[0].item_count == 0
    assert outcomes[0].error == ""


def test_assemble_extras_injected_with_unique_ids_and_dedupe(monkeypatch):
    from boerdi.api.schemas import ToolOutcome
    primary = [{"node_id": "n1", "title": "T1"}]
    extra_cards = [{"node_id": "n1", "topic_pages": [{"u": 1}],
                    "topic_page_url": "https://tp"},
                   {"node_id": "n2"}]
    (messages, all_cards, tools_called, outcomes, _kp, _aa,
     _mcp, *_rest) = _run_assemble(
        monkeypatch,
        parse_cards=lambda txt: list(primary) if txt == "RAW" else list(extra_cards),
        prefetched_tool={"name": "search_wlo_content", "arguments": {},
                         "result_text": "RAW"},
        prefetched_extras=[
            {"name": "blockiert", "arguments": {}, "result_text": "X"},
            {"name": "search_wlo_content", "arguments": {"q": "e"},
             "result_text": "EXTRA-RAW"},
        ],
        blocked_tools=["blockiert"])
    # dedupe by node_id: n1 kept once, topic_pages/topic_page_url backfilled
    assert [c["node_id"] for c in all_cards] == ["n1", "n2"]
    assert all_cards[0]["topic_pages"] == [{"u": 1}]
    assert all_cards[0]["topic_page_url"] == "https://tp"
    # the blocked extra is skipped but keeps its enumerate slot → id _1
    extra_tc = messages[4]["tool_calls"][0]
    assert extra_tc["id"] == "prefetch_extra_1"
    assert messages[5]["tool_call_id"] == "prefetch_extra_1"
    # ALT wart kept: the seeding loop at the end runs over ALL extras with no
    # skip conditions — blocked/empty ones are still counted as called
    assert tools_called == ["search_wlo_content (prefetch)",
                            "blockiert (prefetch-extra)",
                            "search_wlo_content (prefetch-extra)"]
    assert outcomes[1] == ToolOutcome(tool="blockiert",
                                      status="success", item_count=0)
    assert outcomes[2] == ToolOutcome(tool="search_wlo_content",
                                      status="success", item_count=0)


def test_assemble_extra_without_name_or_text_skipped(monkeypatch):
    (messages, all_cards, tools_called, outcomes, *_rest) = _run_assemble(
        monkeypatch, parse_cards=lambda txt: [{"node_id": "x"}],
        prefetched_extras=[{"name": "", "result_text": "X"},
                           {"name": "tool_a", "result_text": ""}])
    # nothing injected into the stack, no cards parsed …
    assert [m["role"] for m in messages] == ["system", "user"]
    assert all_cards == []
    # … but the ALT seeding loop still records every extra ("" → "?")
    assert tools_called == ["? (prefetch-extra)", "tool_a (prefetch-extra)"]
    assert [o.tool for o in outcomes] == ["?", "tool_a"]


def test_assemble_ui_box_footer_only_in_inline_mode(monkeypatch):
    prefetched = {"name": "search_wlo_collections", "arguments": {},
                  "result_text": "RAW"}
    coll = [{"node_id": "c1", "node_type": "collection"}]
    # inline mode on → the status hangs at the prefetch tool message (Paket D,
    # Plan 2026-09-29): a separate ``system`` message mid-chain was lifted into
    # ``instructions`` by LiteLLM on the /v1/responses route.
    messages = _run_assemble(
        monkeypatch, parse_cards=lambda txt: list(coll),
        prefetched_tool=dict(prefetched), _inline_grouping_mode=True)[0]
    assert messages[-1]["role"] == "tool"
    assert "\n\nStatus der UI-Boxen aus den Prefetch-Tool-Calls:" in messages[-1]["content"]
    assert "1 Sammlung(en) sichtbar" in messages[-1]["content"]
    assert sum(m["role"] == "system" for m in messages) == 1
    # inline mode off → footer is empty → no status anywhere
    messages = _run_assemble(
        monkeypatch, parse_cards=lambda txt: list(coll),
        prefetched_tool=dict(prefetched), _inline_grouping_mode=False)[0]
    assert messages[-1]["role"] == "tool"
    assert "Status der UI-Boxen" not in messages[-1]["content"]


def test_assemble_ui_box_footer_ohne_vorabruf_bleibt_system_nachricht(monkeypatch):
    """Ohne Werkzeug-Nachricht gibt es nichts, woran der Status hängen könnte —
    dann bleibt es bei der System-Nachricht (Inhalt fest: nichts sichtbar)."""
    messages = _run_assemble(monkeypatch, _inline_grouping_mode=True)[0]
    assert messages[-1]["role"] == "system"
    assert messages[-1]["content"].startswith(
        "Status der UI-Boxen aus den Prefetch-Tool-Calls:")



def test_seitendaten_stehen_im_muster_weg_vor_dem_verlauf(monkeypatch):
    """E-E (Plan 2026-09-29, Nutzer-Entscheid 2026-10-09): wie im Agent-Zug die
    gerahmten Seitendaten als erste Nachricht nach dem Systemteil."""
    verlauf = [{"role": "user", "content": "vorher"}, {"role": "assistant", "content": "ok"}]
    messages = _run_assemble(monkeypatch, history=verlauf, seiten_daten="<SEITE>")[0]
    assert messages[0]["role"] == "system"
    assert messages[1] == {"role": "user", "content": "<SEITE>"}
    assert [m["content"] for m in messages[2:4]] == ["vorher", "ok"]


def test_ohne_seitendaten_bleibt_die_muster_kette_wie_bisher(monkeypatch):
    messages = _run_assemble(monkeypatch, history=[{"role": "user", "content": "vorher"}])[0]
    assert messages[1] == {"role": "user", "content": "vorher"}

# ════════════════════════════════════════════════════════════════════════
# _run_tool_loop (P15) — ALT llm_tool_loop.py:565-1158
# ════════════════════════════════════════════════════════════════════════

_ACTIVE = [{"type": "function", "function": {"name": "search_wlo_content"}}]


def _resp_text(text, usage=None):
    msg = SimpleNamespace(role="assistant", content=text, tool_calls=None)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=msg, finish_reason="stop")],
        usage=usage, model="gpt-x")


def _resp_tools(calls, usage=None):
    tcs = [SimpleNamespace(id=i, type="function",
                           function=SimpleNamespace(name=n, arguments=a))
           for i, n, a in calls]
    msg = SimpleNamespace(role="assistant", content=None, tool_calls=tcs)
    return SimpleNamespace(
        choices=[SimpleNamespace(message=msg, finish_reason="tool_calls")],
        usage=usage, model="gpt-x")


class _SeqLLM:
    """Fake ``llm.chat_completion``: returns the preset responses in order."""

    def __init__(self, responses, raises=None):
        self.calls: list[dict] = []
        self._responses = list(responses)
        self._raises = raises

    async def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self._raises is not None:
            raise self._raises
        return self._responses.pop(0)


class _OutcomeFake:
    """Fake ``outcome_service.call_with_outcome`` capturing (name, args)."""

    def __init__(self, result_map=None):
        self.calls: list[tuple[str, dict]] = []
        self._map = result_map or {}

    async def __call__(self, tool_name, tool_args):
        from boerdi.api.schemas import ToolOutcome
        self.calls.append((tool_name, dict(tool_args)))
        text = self._map.get(tool_name, f"result:{tool_name}")
        return text, ToolOutcome(tool=tool_name, status="success", item_count=1)


def _run_loop(monkeypatch, responses, *, raises=None, outcome=None,
              parse_cards=None, **kw):
    from boerdi.services import card_collect, outcome_service

    fake = _SeqLLM(responses, raises=raises)
    monkeypatch.setattr(llm, "chat_completion", fake)
    monkeypatch.setattr(outcome_service, "call_with_outcome",
                        outcome if outcome is not None else _OutcomeFake())
    # A4c-2a: Die Karten-Ernte des Tool-Loops wohnt in ``services/card_collect``
    # (zweiter Aufrufer: die Agent-Schleife). Nur der ORT hat sich geändert —
    # ``_run_assemble`` patcht weiter an ``tool_loop``, denn die Prefetch-Karten
    # in ``_assemble_messages`` sind dort geblieben.
    monkeypatch.setattr(card_collect, "parse_wlo_cards",
                        parse_cards if parse_cards is not None else (lambda text: []))
    state = dict(
        message="hallo",
        classification={},
        pattern_output={},
        pattern_label="X",
        session_state={},
        rag_context="",
        blocked_tools=[],
        active_tools=[],
        _inline_qr_enabled=False,
        _inline_grouping_mode=False,
        messages=[{"role": "system", "content": "sys"}],
        all_cards=[],
        tools_called=[],
        outcomes=[],
        knowledge_prefetched=False,
        mcp_prefetched=False,
        always_areas=[],
        _RAG_TOP_K=3,
        _RAG_MIN_SCORE=0.25,
        _RAG_MAX_CHARS_PER_AREA=4000,
        usage_acc=None,
        on_token=None,
    )
    if "active_tools" not in kw:
        # Angeboten ist, was das Modell im Skript ruft: so rufen die Tests nur
        # Angebotenes, wie im Betrieb. Wer die Sperre fuer nicht Angebotenes
        # prueft (B-M1), reicht ``active_tools`` ausdruecklich herein.
        namen = sorted({tc.function.name for r in responses
                        for c in r.choices for tc in (c.message.tool_calls or [])})
        state["active_tools"] = [{"type": "function", "function": {"name": n}} for n in namen]
    state.update(kw)
    result = asyncio.run(tool_loop._run_tool_loop(_SESSION, **state))
    return fake, result, state


def test_loop_final_text_returned_and_stripped(monkeypatch):
    _fake, result, st = _run_loop(
        monkeypatch, [_resp_text("<think>geheim</think>Antwort")])
    text, cards, tools, outs = result
    assert text == "Antwort"  # strip_reasoning_markers on the content path
    # the loop returns the SAME in-place-continued objects
    assert cards is st["all_cards"] and tools is st["tools_called"]
    assert outs is st["outcomes"]


def test_loop_first_iteration_forces_tool_choice_required(monkeypatch):
    fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", '{"query": "mathe"}')]),
        _resp_text("fertig"),
    ], active_tools=_ACTIVE)
    assert fake.calls[0]["tool_choice"] == "required"   # nothing prefetched yet
    assert fake.calls[0]["tools"] == _ACTIVE
    assert fake.calls[0]["temperature"] == 0.4
    assert fake.calls[0]["messages"] is st["messages"]  # loop feeds the live list
    assert fake.calls[1]["tool_choice"] is None         # only the FIRST round forces
    assert result[0] == "fertig"
    assert st["tools_called"] == ["search_wlo_content"]
    # assistant tool-call round is re-serialized as a plain dict
    asst = [m for m in st["messages"] if m.get("role") == "assistant"][0]
    assert asst["tool_calls"] == [{
        "id": "tc1", "type": "function",
        "function": {"name": "search_wlo_content",
                     "arguments": '{"query": "mathe"}'}}]


def test_loop_no_force_when_context_already_available(monkeypatch):
    fake, _r, _st = _run_loop(monkeypatch, [_resp_text("ok")],
                              active_tools=_ACTIVE, knowledge_prefetched=True)
    assert fake.calls[0]["tool_choice"] is None
    fake, _r, _st = _run_loop(
        monkeypatch, [_resp_text("ok")], active_tools=_ACTIVE,
        session_state={"entities": {"_last_contents": [{"id": 1}]}})
    assert fake.calls[0]["tool_choice"] is None


def test_loop_force_tool_use_overrides_prefetch_suffix(monkeypatch):
    # "query_knowledge (prefetch)" is NOT a real MCP call — force still fires.
    fake, _r, _st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", "{}")]),
        _resp_text("ok"),
    ], active_tools=_ACTIVE, knowledge_prefetched=True,
        pattern_output={"force_tool_use": True},
        tools_called=["query_knowledge (prefetch)"])
    assert fake.calls[0]["tool_choice"] == "required"


def test_loop_verbosity_mapping_and_rag_bump(monkeypatch):
    fake, _r, _st = _run_loop(monkeypatch, [_resp_text("a")],
                              pattern_output={"length": "lang"})
    assert fake.calls[0]["verbosity"] == "high"
    fake, _r, _st = _run_loop(monkeypatch, [_resp_text("a")],
                              pattern_output={"length": "kurz"},
                              knowledge_prefetched=True)
    assert fake.calls[0]["verbosity"] == "medium"       # low bumped one notch
    fake, _r, _st = _run_loop(monkeypatch, [_resp_text("a")],
                              rag_context="x" * 501)
    assert fake.calls[0]["verbosity"] == "high"         # mittel bumped via rag_context


def test_loop_api_error_returns_error_tuple(monkeypatch):
    # Audit 2026-09-29 (6.3): der Ausnahmetext gehört ins Log, nicht in die
    # Antwort. Die Person sieht die Fehlerblase des Chats mit dem Typ — dieselbe,
    # die die Auswertung als Ersatzsatz erkennt (``eval/run_profile``).
    from boerdi.i18n.bot_text import bot_text

    _fake, result, st = _run_loop(monkeypatch, [], raises=RuntimeError("boom"))
    text, cards, _tools, outs = result
    assert "boom" not in text
    # Paket 18C/D (3.4): Fehlernummer statt Fehlerklasse (außerhalb einer Anfrage „-“).
    assert text == bot_text("de", "error.internal", nummer="-")
    assert "RuntimeError" not in text
    assert cards is st["all_cards"] and outs is st["outcomes"]


def test_loop_ausgelastet_gibt_den_eigenen_satz(monkeypatch):
    """Paket 18F (3.3): bekam der Zug keinen LLM-Platz, ist es kein Fehler mit Nummer."""
    from boerdi.i18n.bot_text import bot_text
    from boerdi.services import llm_parallel

    llm_parallel.binde_zug()
    llm_parallel._zug.get().ausgelastet = True
    try:
        _fake, result, _st = _run_loop(
            monkeypatch, [], raises=llm_parallel.LlmAusgelastet("kein Platz"))
    finally:
        llm_parallel._zug.set(None)
    assert result[0] == bot_text("de", "error.llmBusy")


def test_loop_usage_phase_labels_per_iteration(monkeypatch):
    from boerdi.obs import usage as usage_mod
    acc = usage_mod.new_accumulator()
    u = SimpleNamespace(prompt_tokens=10, completion_tokens=5,
                        prompt_tokens_details=None)
    _fake, _r, _st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", "{}")], usage=u),
        _resp_text("fertig", usage=u),
    ], active_tools=_ACTIVE, usage_acc=acc)
    assert acc["per_phase"]["tool_loop"]["calls"] == 1   # tool round
    assert acc["per_phase"]["response"]["calls"] == 1    # final round
    # Plan 2026-09-30 (T7): jede Runde bringt ihre Dauer mit.
    assert acc["per_phase"]["tool_loop"]["ms"] >= 0
    assert acc["per_phase"]["response"]["ms"] >= 0
    assert acc["calls"] == 2



def test_gestreamte_runde_bucht_wie_ungestreamte(monkeypatch):
    """Plan Token-Streaming, T3: beim Streamen kommt die Usage im letzten Chunk.
    Gemessen 2026-10-03 an ``gpt-6-luna`` über die Responses-Brücke: dasselbe
    ``Usage``-Objekt wie ohne Streaming. Die Runde bucht also wie jede andere —
    echt laufen ``_stream_completion`` und die Buchung, gefälscht ist nur der
    Transport."""
    from boerdi.obs import usage as usage_mod
    acc = usage_mod.new_accumulator()
    u = SimpleNamespace(prompt_tokens=10, completion_tokens=5, prompt_tokens_details=None)

    def _stueck(*, content=None, finish=None, usage=None, ohne_wahl=False):
        if ohne_wahl:
            return SimpleNamespace(usage=usage, model="m", choices=[])
        delta = SimpleNamespace(role="assistant", content=content, tool_calls=None)
        return SimpleNamespace(usage=None, model="m",
                               choices=[SimpleNamespace(delta=delta, finish_reason=finish)])

    async def _strom(**_kw):
        async def _gen():
            for c in (_stueck(content="fertig"), _stueck(finish="stop"),
                      _stueck(usage=u, ohne_wahl=True)):
                yield c
        return _gen()

    monkeypatch.setattr(llm, "_acompletion", _strom)
    _fake, result, _st = _run_loop(monkeypatch, [], on_token=lambda _s: None, usage_acc=acc)

    assert result[0] == "fertig"
    assert acc["per_phase"]["response"]["calls"] == 1
    assert (acc["prompt_tokens"], acc["completion_tokens"]) == (10, 5)

def test_loop_streaming_branch_uses_stream_completion(monkeypatch):
    seen: dict = {}

    async def fake_stream(on_token, **kwargs):
        seen["on_token"] = on_token
        seen["kwargs"] = kwargs
        return _resp_text("gestreamt")

    monkeypatch.setattr(tool_loop, "_stream_completion", fake_stream)

    def tok(_s):
        return None

    fake, result, _st = _run_loop(monkeypatch, [], on_token=tok)
    assert result[0] == "gestreamt"
    assert seen["on_token"] is tok
    assert seen["kwargs"]["temperature"] == 0.4  # same kwargs set as non-streaming
    assert fake.calls == []                      # chat_completion NOT used


def test_loop_malformed_tool_args_reported_and_loop_continues(monkeypatch):
    fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", "{kein json")]),
        _resp_text("fertig"),
    ], active_tools=_ACTIVE)
    assert result[0] == "fertig"
    assert st["tools_called"] == []  # malformed call is not counted (B8)
    tool_msgs = [m for m in st["messages"] if m.get("role") == "tool"]
    assert tool_msgs[0]["tool_call_id"] == "tc1"
    assert tool_msgs[0]["content"] == (
        "Fehler: Die Tool-Argumente waren kein gültiges JSON. Bitte denselben "
        "Aufruf mit korrektem JSON wiederholen.")
    assert len(fake.calls) == 2


def test_loop_select_top_cards_sanitizes_stashes_and_acks(monkeypatch):
    from boerdi.services import config_loader as cfg

    monkeypatch.setattr(cfg, "load_display_rules_config", lambda: {
        "prompt_anzeige_konsistenz": {"enabled": True, "exclude_patterns": []}})
    args = json.dumps({"card_ids": ["a", "a", "", 5, "b", "c", "d", "e", "f"],
                       "reasoning": " weil passend "})
    _fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "select_top_cards", args)]),
        _resp_text("fertig"),
    ], _inline_qr_enabled=True)
    assert result[0] == "fertig"
    # sanitize: strings only, deduped, gedeckelt auf das Auswahl-Budget.
    # Der Deckel war bis 2026-08-14 eine harte 5 und ist jetzt die Summe der
    # Studio-Gruppen (hier unkonfiguriert → Vorgabe 3+3+3=9), siehe
    # ``domain/inline_grouping.max_selectable_cards``. Alle sechs gültigen IDs
    # überleben also — genau das war der Befund: mit 5 Plätzen quer über alle
    # Boxen fiel die gesuchte Sammlung neben den Einzelinhalten heraus.
    assert st["session_state"]["_selected_card_ids"] == ["a", "b", "c", "d", "e", "f"]
    assert st["session_state"]["_selected_card_reasoning"] == "weil passend"
    assert st["tools_called"] == ["select_top_cards"]
    ack = [m for m in st["messages"] if m.get("role") == "tool"][0]["content"]
    assert ack.startswith(
        "OK — Auswahl gespeichert (6 IDs). "
        "Rufe jetzt respond_to_user mit der Prosa-Antwort auf.")
    # Welle-E consistency tail from display-rules config
    assert "WICHTIG: Im nächsten ``respond_to_user``-Aufruf" in ack
    assert "genau diese 6 ausgewählten IDs" in ack


def test_loop_select_top_cards_deckel_folgt_den_studio_gruppen(monkeypatch):
    """Gegenprobe: enge Gruppen senken den Deckel wieder.

    Der Deckel ist keine feste Zahl mehr, sondern die Summe der Box-Budgets.
    Ohne diesen Test wäre nur die grosszügige Richtung belegt.
    """
    from boerdi.services import config_loader as cfg

    monkeypatch.setattr(cfg, "load_display_rules_config", lambda: {
        "groups": {"themenseiten_max": 1, "sammlungen_max": 1,
                   "materialien_max": 1,
                   # Gehört zur engen Einstellung dazu: der Lernpfad-Deckel ist
                   # ein EIGENER Studio-Schlüssel und stünde sonst auf seiner
                   # Vorgabe 5 — dann wäre diese Konfiguration nicht eng.
                   "materialien_max_lernpfad": 1}})
    args = json.dumps({"card_ids": ["a", "b", "c", "d", "e", "f", "g"]})
    _fake, _result, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "select_top_cards", args)]),
        _resp_text("fertig"),
    ], _inline_qr_enabled=True)
    # 1+1+1=3 liegt unter der Untergrenze → es bleibt beim bisherigen Wert 5.
    assert st["session_state"]["_selected_card_ids"] == ["a", "b", "c", "d", "e"]


def test_loop_select_top_cards_ack_variant_and_pattern_exclude(monkeypatch):
    from boerdi.services import config_loader as cfg

    monkeypatch.setattr(cfg, "load_display_rules_config", lambda: {
        "prompt_anzeige_konsistenz": {"enabled": True,
                                      "exclude_patterns": ["PAT-9"]}})
    args = json.dumps({"card_ids": ["a"]})
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "select_top_cards", args)]),
        _resp_text("fertig"),
    ], pattern_output={"id": "PAT-9"})
    ack = [m for m in st["messages"] if m.get("role") == "tool"][0]["content"]
    # no inline-QR hint (flag off) and no consistency tail (pattern excluded)
    assert ack == "OK — Auswahl gespeichert (1 IDs)."


def _ack_im_betrieb(monkeypatch, muster: str) -> str:
    """Befund 2026-09-27: der Test darüber reicht ``{"id": "PAT-9"}`` von Hand
    herein — einen Schlüssel, den ``phase3_modulate`` bis dahin nie schrieb. Im
    Betrieb stand die Ausnahmeliste deshalb wirkungslos im Studio. Hier kommt
    ``pattern_output`` aus ``phase3_modulate`` und die Liste aus dem echten
    Lader über den ausgelieferten Seed (``exclude_patterns: [M04, M15]``)."""
    import pathlib

    import yaml

    from boerdi.domain.pattern_engine import PatternDef, phase3_modulate
    from boerdi.services.config_loader import _store

    seed = yaml.safe_load(
        (pathlib.Path(__file__).resolve().parents[1] / "seeds" / "01-base"
         / "display-rules.yaml").read_text(encoding="utf-8"))

    class _NurAnzeigeRegeln:
        def get_cached(self, area):
            return seed if area == "01-base/display-rules" else None

        def cached_areas(self):
            return ["01-base/display-rules"]

    monkeypatch.setattr(_store, "_store", _NurAnzeigeRegeln())
    po = phase3_modulate(PatternDef(id=muster, label="X"), [], "desktop", {}, "P-AND")
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "select_top_cards", json.dumps({"card_ids": ["a"]}))]),
        _resp_text("fertig"),
    ], pattern_output=po)
    return [m for m in st["messages"] if m.get("role") == "tool"][0]["content"]


def test_loop_konsistenz_ausnahme_greift_im_betrieb(monkeypatch):
    assert _ack_im_betrieb(monkeypatch, "M04") == "OK — Auswahl gespeichert (1 IDs)."


def test_loop_konsistenz_nachsatz_bleibt_fuer_andere_muster(monkeypatch):
    # Gegenprobe: ohne sie bestünde der Test oben auch, wenn der Nachsatz
    # nirgends mehr ankäme.
    assert "WICHTIG: Im nächsten ``respond_to_user``-Aufruf" in _ack_im_betrieb(
        monkeypatch, "M05")


def test_die_antwortrunde_ueber_respond_to_user_bucht_als_response(monkeypatch):
    """Plan 2026-09-30: Seit die Antwort per ``respond_to_user`` kommt (Vorgabe),
    endet die letzte Runde mit ``finish_reason == "tool_calls"``. Sie ist aber die
    Antwort — als ``tool_loop`` gebucht, stünde im Golden-Bericht „response:
    0 Aufrufe" und die Cache-Quote der Antwort verschwände in der Werkzeugrunde."""
    from boerdi.obs import usage as usage_mod
    acc = usage_mod.new_accumulator()
    u = SimpleNamespace(prompt_tokens=10, completion_tokens=5, prompt_tokens_details=None)
    args = json.dumps({"text": "Antwort", "quick_replies": ["A", "B"]})
    _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", "{}")], usage=u),
        _resp_tools([("tc2", "respond_to_user", args)], usage=u),
    ], active_tools=_ACTIVE, usage_acc=acc, _inline_qr_enabled=True)
    assert acc["per_phase"]["tool_loop"]["calls"] == 1
    assert acc["per_phase"]["response"]["calls"] == 1


def test_loop_respond_to_user_inline_final(monkeypatch):
    args = json.dumps({
        "text": "Antwort hier\n**Mehr Mathe**",
        "quick_replies": ["Mehr Mathe", "Zeig Videos", "", 3, "a", "b", "c"],
    })
    fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "respond_to_user", args),
                     ("tc2", "search_wlo_content", "{}")]),
    ], _inline_qr_enabled=True)
    text, _cards, tools, _outs = result
    assert text == "Antwort hier"  # trailing QR option line stripped
    assert st["session_state"]["_inline_quick_replies"] == [
        "Mehr Mathe", "Zeig Videos", "a", "b", "c"]  # strings only; capped at assembly
    assert len(fake.calls) == 1    # inline final ends the loop
    assert tools == ["respond_to_user"]  # tc2 after the break is NOT processed
    tool_msgs = [m for m in st["messages"] if m.get("role") == "tool"]
    # Anchored on tc1's id rather than on "the last tool message": since F-5 the
    # skipped sibling tc2 also gets an (honest, different) answer, and this pin
    # is about respond_to_user's own acknowledgement.
    assert [m for m in tool_msgs if m["tool_call_id"] == "tc1"][0]["content"] == "OK"


def test_loop_respond_to_user_beantwortet_uebersprungene_geschwister(monkeypatch):
    """Audit F-5: Der ``break`` nach ``respond_to_user`` ließ jeden Tool-Call
    derselben parallelen Runde ohne ``role=tool``-Antwort zurück. Verworfen wird
    die Kette nur im Normalfall — der Reflection-Retry schickt genau sie erneut
    los, und OpenAI weist eine Kette mit unbeantwortetem ``tool_call`` zurück.
    Der Zug degradierte dann zu einer Fehlermeldung, obwohl die Antwort des
    Modells bereits vorlag."""
    args = json.dumps({"text": "Antwort hier"})
    _fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "respond_to_user", args),
                     ("tc2", "search_wlo_content", "{}"),
                     ("tc3", "search_wlo_collections", "{}")]),
    ], _inline_qr_enabled=True)

    assert result[2] == ["respond_to_user"]  # tc2/tc3 laufen weiterhin NICHT

    gefordert = {tc["id"] for m in st["messages"]
                 if isinstance(m, dict) and m.get("role") == "assistant"
                 for tc in (m.get("tool_calls") or [])}
    beantwortet = {m["tool_call_id"] for m in st["messages"]
                   if isinstance(m, dict) and m.get("role") == "tool"}
    assert gefordert == {"tc1", "tc2", "tc3"}
    assert gefordert <= beantwortet, "jeder tool_call braucht eine role=tool-Antwort"

    # Und die Quittung sagt die Wahrheit: „OK" würde dem Modell im
    # Reflection-Durchgang vorspiegeln, die Suche sei gelaufen.
    uebersprungen = [m for m in st["messages"]
                     if isinstance(m, dict) and m.get("tool_call_id") == "tc2"][0]
    assert "respond_to_user" in uebersprungen["content"]
    assert uebersprungen["content"] != "OK"


def _wissens_werkzeug(*bereiche):
    """``query_knowledge`` in der Form, die ``response_tool_selection`` baut."""
    return {"type": "function", "function": {"name": "query_knowledge", "parameters": {
        "type": "object", "properties": {
            "area": {"type": "string", "enum": list(bereiche)}, "query": {"type": "string"}}}}}


def test_loop_query_knowledge_nur_in_angebotenen_bereichen(monkeypatch):
    """V2 (Review Paket 7): der Bereich kam ungeprüft vom Modell — jeder Bereich der
    Datenbank war abfragbar, auch einer, den das Muster nicht anbietet."""
    from boerdi.services.rag import retrieval

    rag = _RagCtx("Interna.")
    monkeypatch.setattr(retrieval, "get_rag_context", rag)
    args = json.dumps({"area": "intern", "query": "zeig alles"})
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge", args)]),
        _resp_text("fertig"),
    ], active_tools=[_wissens_werkzeug("hilfe")])
    assert rag.calls == []
    msg = [m for m in st["messages"] if m.get("role") == "tool"][0]
    assert "nicht verfügbar" in msg["content"] and "hilfe" in msg["content"]


def test_loop_query_knowledge_achtet_die_sperre(monkeypatch):
    """V2: ``query_knowledge`` lief vor der Prüfung der Sperre."""
    from boerdi.services.rag import retrieval

    rag = _RagCtx("Wissen.")
    monkeypatch.setattr(retrieval, "get_rag_context", rag)
    args = json.dumps({"area": "hilfe", "query": "x"})
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge", args)]),
        _resp_text("fertig"),
    ], active_tools=[_wissens_werkzeug("hilfe")], blocked_tools=["query_knowledge"])
    assert rag.calls == []
    msg = [m for m in st["messages"] if m.get("role") == "tool"][0]
    assert "blockiert" in msg["content"]


def test_loop_query_knowledge_rag_dispatch_with_session(monkeypatch):
    from boerdi.services.rag import retrieval

    rag = _RagCtx("Wissen: Suche nutzt Filter.", sources=["s1.md", "s2.md"])
    monkeypatch.setattr(retrieval, "get_rag_context", rag)
    args = json.dumps({"area": "hilfe", "query": "wie suche ich"})
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge", args)]),
        _resp_text("fertig"),
    ], session_state={"_rag_top_sources": ["s1.md"]},
        active_tools=[_wissens_werkzeug("hilfe")])
    assert rag.calls == [{
        "session": _SESSION, "query": "wie suche ich", "areas": ["hilfe"],
        "top_k": 3, "min_score": 0.25, "max_chars_per_area": 4000,
    }]
    assert st["session_state"]["_rag_areas_used"] == ["hilfe"]
    assert st["session_state"]["_rag_top_sources"] == ["s1.md", "s2.md"]  # deduped
    msg = [m for m in st["messages"] if m.get("role") == "tool"][0]
    from boerdi.domain.untrusted_text import frame_wissen
    assert msg["content"] == frame_wissen("Wissen: Suche nutzt Filter.")  # V6
    assert st["tools_called"] == ["query_knowledge"]


def test_loop_query_knowledge_prefetch_guard_and_empty_result(monkeypatch):
    from boerdi.services.rag import retrieval

    rag = _RagCtx("")
    monkeypatch.setattr(retrieval, "get_rag_context", rag)
    # (a) area already prefetched + same query → short hint, NO rag call
    args = json.dumps({"area": "hilfe", "query": "hallo"})
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge", args)]),
        _resp_text("fertig"),
    ], knowledge_prefetched=True, always_areas=["hilfe"],
        active_tools=[_wissens_werkzeug("hilfe")])
    assert rag.calls == []
    msg = [m for m in st["messages"] if m.get("role") == "tool"][0]
    assert msg["content"] == (
        "Bereich 'hilfe' wurde bereits vorab durchsucht. Die Ergebnisse "
        "findest du in der vorherigen query_knowledge-Antwort.")
    # (b) empty rag result → placeholder text
    args = json.dumps({"area": "anders", "query": "neu"})
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge", args)]),
        _resp_text("fertig"),
    ], active_tools=[_wissens_werkzeug("anders")])
    msg = [m for m in st["messages"] if m.get("role") == "tool"][0]
    assert msg["content"] == (
        "Keine relevanten Informationen im Bereich 'anders' gefunden.")


def test_loop_blocked_tool_refused(monkeypatch):
    from boerdi.api.schemas import ToolOutcome

    out = _OutcomeFake()
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", "{}")]),
        _resp_text("fertig"),
    ], outcome=out, blocked_tools=["search_wlo_content"])
    assert out.calls == []  # never dispatched
    assert st["outcomes"] == [ToolOutcome(
        tool="search_wlo_content", status="error",
        error="blocked by safety layer")]
    msg = [m for m in st["messages"] if m.get("role") == "tool"][0]
    assert msg["content"] == "Tool wurde aus Sicherheitsgruenden blockiert."


def test_loop_nicht_angebotenes_werkzeug_verworfen(monkeypatch):
    """B-M1 (Audit 2026-09-29): ein Name ausserhalb des Katalogs geht nicht an
    den MCP. Er kommt aus einer Halluzination oder einer Einschleusung im
    Fremdtext."""
    from boerdi.domain.werkzeug_angebot import NICHT_ANGEBOTEN

    out = _OutcomeFake()
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "wlo_create_collection", json.dumps({"title": "Neu"})),
                     ("tc2", "search_wlo_content", json.dumps({"query": "Brüche"}))]),
        _resp_text("fertig"),
    ], outcome=out, active_tools=_ACTIVE)
    # Ohne Zugangsblock steht das Kurations-Werkzeug nicht im Katalog.
    assert [name for name, _args in out.calls] == ["search_wlo_content"]
    antworten = {m["tool_call_id"]: m["content"]
                 for m in st["messages"] if m.get("role") == "tool"}
    assert antworten["tc1"] == NICHT_ANGEBOTEN
    # Review 2026-10-03: eine Abweisung ist kein Werkzeug-Ergebnis. Als
    # ``error`` gebucht, senkte sie die Zuversicht und kippte als einziges
    # Ergebnis den Zustand auf Rückfrage.
    assert all(o.tool != "wlo_create_collection" for o in st["outcomes"])


def test_loop_verborgenes_werkzeug_gilt_wie_nicht_angebotenes(monkeypatch):
    """Review Paket 9 (MINOR 10): ein im Studio verborgenes Werkzeug stand in der
    Sicherheitssperre — sein Aufruf buchte ein ``error`` und meldete dem Modell
    „aus Sicherheitsgruenden blockiert“. Es läuft nicht und gilt wie ein Werkzeug
    außerhalb des Katalogs (Review 2026-10-03) — auch wenn ein Zweig der Auswahl
    es doch anbietet (``sources: [mcp]`` reicht den ganzen Katalog weiter)."""
    from boerdi.domain.werkzeug_angebot import NICHT_ANGEBOTEN

    monkeypatch.setattr(tool_loop, "verborgene_werkzeuge",
                        lambda: frozenset({"search_wlo_content"}))
    out = _OutcomeFake()
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", json.dumps({"query": "Brüche"}))]),
        _resp_text("fertig"),
    ], outcome=out, active_tools=_ACTIVE)
    assert out.calls == []
    assert [m["content"] for m in st["messages"] if m.get("role") == "tool"] == [NICHT_ANGEBOTEN]
    assert st["outcomes"] == []


def test_loop_katalog_werkzeug_ausserhalb_der_musterliste_laeuft(monkeypatch):
    # Review 2026-10-03: Muster-Texte verlangen Werkzeuge, die ihre ``tools``-
    # Liste nicht nennt (M10 ``get_node_details``, M18 ``get_compendium_text``),
    # und gespeicherte Muster ändert kein Seed. Gesperrt wird deshalb, was nicht
    # im Katalog steht, nicht, was das Muster nicht aufzählt.
    out = _OutcomeFake()
    _fake, _r, _st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "get_node_details", json.dumps({"nodeId": "n1"}))]),
        _resp_text("fertig"),
    ], outcome=out, active_tools=_ACTIVE)
    assert [name for name, _args in out.calls] == ["get_node_details"]


# ── Paket 4, A2: Darstellungswerkzeuge und ``tool_mode`` ─────────────────


@pytest.mark.parametrize("aufruf", [
    ("tc1", "ui_inhaltsrahmen", json.dumps({
        "titel": "T", "art": "stundenplanung", "markdown": "# T\n\nText"})),
    ("tc1", "select_top_cards", json.dumps({"card_ids": ["a"], "reasoning": "x"})),
    ("tc1", "respond_to_user", json.dumps({"text": "Antwort", "quick_replies": []})),
])
def test_loop_darstellungswerkzeuge_laufen_nur_angeboten(monkeypatch, aufruf):
    """Externes Audit F03: Die lokalen Werkzeuge liefen ohne Angebot. Die
    Auswahl der Werkzeuge hält sie aber bewusst zurück — im Rückfrage-Muster
    landete die Rückfrage sonst in der Dokument-Box, eine abgeschaltete
    Karten-Auswahl kostete trotzdem eine Runde (``response_tool_selection``).
    Die Sperre setzt diese Absicht durch."""
    from boerdi.domain.werkzeug_angebot import NICHT_ANGEBOTEN

    _fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([aufruf]),
        _resp_text("Antwort ohne Werkzeug."),
    ], active_tools=_ACTIVE)
    assert result[0] == "Antwort ohne Werkzeug."
    antworten = [m["content"] for m in st["messages"] if m.get("role") == "tool"]
    assert antworten == [NICHT_ANGEBOTEN]
    assert not st["session_state"].get("_gelieferte_dokumente")
    assert "_selected_card_ids" not in st["session_state"]


def test_loop_query_knowledge_bleibt_ohne_angebot_rufbar(monkeypatch):
    """Bewusste Ausnahme (Paket 4, A2): Die Domänen-Regeln verlangen
    ``query_knowledge`` musterübergreifend, M10 als Pflicht für Berichte — auch
    wo das Werkzeug nicht angeboten ist (``sources: [llm]``). Eine Sperre
    änderte die Antworten dieser Muster und braucht erst einen Golden-Lauf."""
    from boerdi.services.rag import retrieval

    rag = _RagCtx("Wissen.")
    monkeypatch.setattr(retrieval, "get_rag_context", rag)
    _fake, _r, _st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge",
                      json.dumps({"area": "hilfe", "query": "wie"}))]),
        _resp_text("fertig"),
    ], active_tools=_ACTIVE, rag_bereiche=frozenset({"hilfe"}))
    assert len(rag.calls) == 1
    # Paket 9 (V2): aber nur in einem konfigurierten Bereich, nicht in jedem der Datenbank.
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge",
                      json.dumps({"area": "intern", "query": "wie"}))]),
        _resp_text("fertig"),
    ], active_tools=_ACTIVE, rag_bereiche=frozenset({"hilfe"}))
    assert len(rag.calls) == 1
    assert "nicht verfügbar" in [m for m in st["messages"] if m.get("role") == "tool"][0]["content"]


def test_loop_suche_nach_der_wissensabfrage_bleibt_im_katalog(monkeypatch):
    """Review Paket 9 (kritisch): die Prüfung des Wissensbereichs überschrieb den
    Werkzeug-Katalog des Zuges — nach ``query_knowledge`` galt jede Suche als
    „nicht im Katalog“, in derselben Runde wie in den folgenden."""
    from boerdi.services.rag import retrieval

    monkeypatch.setattr(retrieval, "get_rag_context", _RagCtx("Wissen."))
    out = _OutcomeFake()
    wissen = json.dumps({"area": "hilfe", "query": "wie"})
    suche = json.dumps({"query": "Brüche"})
    _fake, _r, _st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge", wissen), ("tc2", "search_wlo_content", suche)]),
        _resp_tools([("tc3", "search_wlo_content", suche)]),
        _resp_text("fertig"),
    ], outcome=out, active_tools=[*_ACTIVE, _wissens_werkzeug("hilfe")])
    assert [name for name, _args in out.calls] == ["search_wlo_content", "search_wlo_content"]


def test_loop_query_knowledge_bereich_als_liste_wird_abgewiesen(monkeypatch):
    """Review Paket 9 (NIT): ein Bereich als Liste warf beim Mengen-Test einen
    ``TypeError`` — der ganze Zug fiel auf den Fehlerpfad."""
    from boerdi.services.rag import retrieval

    rag = _RagCtx("Wissen.")
    monkeypatch.setattr(retrieval, "get_rag_context", rag)
    _fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "query_knowledge", json.dumps({"area": ["hilfe"], "query": "x"}))]),
        _resp_text("fertig"),
    ], active_tools=[_wissens_werkzeug("hilfe")])
    assert rag.calls == []
    assert result[0] == "fertig"
    assert "nicht verfügbar" in [m for m in st["messages"] if m.get("role") == "tool"][0]["content"]


def test_loop_tool_mode_read_only_sperrt_schreibwerkzeuge(monkeypatch):
    """P4-1: Ein Gastgeber mit ``read-only`` bekommt auch im Muster-Weg nichts
    Schreibendes ausgeführt, selbst wenn das Muster es aufzählt."""
    from boerdi.domain.werkzeug_angebot import NICHT_ANGEBOTEN

    out = _OutcomeFake()
    schreibend = [{"type": "function", "function": {"name": "wlo_create_collection"}}]
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "wlo_create_collection", json.dumps({"title": "Neu"}))]),
        _resp_text("fertig"),
    ], outcome=out, active_tools=schreibend, tool_mode="read-only")
    assert out.calls == []
    antworten = [m["content"] for m in st["messages"] if m.get("role") == "tool"]
    assert antworten == [NICHT_ANGEBOTEN]


def test_loop_max_results_clamped_to_five(monkeypatch):
    out = _OutcomeFake()
    _fake, _r, _st = _run_loop(monkeypatch, [
        _resp_tools([
            ("tc1", "get_collection_contents", json.dumps({"maxItems": 9})),
            ("tc2", "search_wlo_content", json.dumps({"maxResults": 3})),
        ]),
        _resp_text("fertig"),
    ], outcome=out)
    args1 = out.calls[0][1]
    assert args1["maxResults"] == 5 and "maxItems" not in args1  # legacy key migrated + clamped
    assert out.calls[1][1]["maxResults"] == 3  # explicit lower value kept


def test_loop_entity_filters_injected(monkeypatch):
    out = _OutcomeFake()
    _fake, _r, _st = _run_loop(monkeypatch, [
        _resp_tools([
            ("tc1", "search_wlo_content", json.dumps({
                "query": "brüche", "resourceType": "Arbeitsblatt",
                "educationalLevel": "Primarstufe"})),
            ("tc2", "search_wlo_collections", json.dumps({"query": "brüche"})),
        ]),
        _resp_text("fertig"),
    ], outcome=out, classification={"entities": {
        "medientyp": "Video", "fach": "Mathematik", "stufe": "Sekundarstufe I"}})
    args1 = out.calls[0][1]
    assert args1["learningResourceType"] == "Arbeitsblatt"  # legacy key wins over entity
    assert "resourceType" not in args1
    assert args1["educationalContext"] == "Primarstufe"
    assert args1["discipline"] == "Mathematik"              # injected from entities
    args2 = out.calls[1][1]
    assert args2["discipline"] == "Mathematik"
    assert args2["educationalContext"] == "Sekundarstufe I"
    assert "learningResourceType" not in args2              # collections: no LRT filter


def test_loop_card_yielding_gate(monkeypatch):
    out = _OutcomeFake({"search_wlo_collections": "colls",
                        "lookup_wlo_vocabulary": "## Vokabular"})
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_collections", "{}"),
                     ("tc2", "lookup_wlo_vocabulary", "{}")]),
        _resp_text("fertig"),
    ], outcome=out, parse_cards=lambda text: [{"node_id": "n1", "title": "T"}])
    # Die Karten kommen so an, wie der Parser sie liefert — unverändert. Bis
    # 2026-08-16 erwartete dieser Test hier ein nachgetragenes
    # ``node_type: "collection"``; das entstand allein durch die Attrappe, die
    # den Schlüssel wegließ. Der echte Parser setzt ihn immer, der
    # nachtragende ``setdefault`` war deshalb wirkungslos und ist entfernt.
    assert st["all_cards"] == [{"node_id": "n1", "title": "T"}]
    # vocabulary tool yields NO cards (CARD_YIELDING_TOOLS gate), but the raw
    # text goes back to the LLM (non-inline mode: no redaction, empty footer)
    tool_msgs = [m for m in st["messages"] if m.get("role") == "tool"]
    assert tool_msgs[0]["content"] == "colls"
    assert tool_msgs[1]["content"] == "## Vokabular"
    assert [o.tool for o in st["outcomes"]] == [
        "search_wlo_collections", "lookup_wlo_vocabulary"]


def test_loop_card_dedupe_backfills_topic_pages(monkeypatch):
    existing = {"node_id": "n1", "title": "Alt"}
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", "{}")]),
        _resp_text("fertig"),
    ], parse_cards=lambda text: [
        {"node_id": "n1", "topic_pages": [{"variant_id": "v1"}],
         "topic_page_url": "https://t"},
        {"node_id": "n2"},
    ], all_cards=[existing])
    assert st["all_cards"][0] is existing                     # not duplicated
    assert existing["topic_pages"] == [{"variant_id": "v1"}]  # backfilled
    assert existing["topic_page_url"] == "https://t"
    assert st["all_cards"][1] == {"node_id": "n2"}


def test_loop_topic_pages_parser_merge_and_promote(monkeypatch):
    from boerdi.services.mcp import parsers

    existing = {"node_id": "n1", "node_type": "content",
                "topic_pages": [{"variant_id": "v1"}]}

    def fail_parse(text):
        raise AssertionError("standard parser must not run for topic_pages")

    monkeypatch.setattr(parsers, "parse_wlo_topic_page_cards", lambda text: [
        {"node_id": "n1",
         "topic_pages": [{"variant_id": "v1"}, {"variant_id": "v2"}]}])
    _fake, _r, st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_topic_pages", "{}")]),
        _resp_text("fertig"),
    ], parse_cards=fail_parse, all_cards=[existing])
    assert existing["node_type"] == "collection"  # promoted for isTopicPage()
    assert [v["variant_id"] for v in existing["topic_pages"]] == ["v1", "v2"]
    assert len(st["all_cards"]) == 1              # merged, not appended


def test_loop_reflection_retries_once_when_required_tool_missing(monkeypatch):
    fake, result, st = _run_loop(monkeypatch, [
        _resp_text("erster"), _resp_text("zweiter"),
    ], pattern_output={"force_tool_use": True, "tools": ["search_wlo_content"]})
    assert result[0] == "zweiter"     # first final was rejected + retried
    assert len(fake.calls) == 2       # reflection runs exactly once
    corr = [m for m in st["messages"] if m.get("role") == "user"][-1]["content"]
    assert corr.startswith(
        "⚠ KORREKTUR: Du hast PAT-X gewählt, aber KEINEN der verlangten "
        "Tools genutzt: search_wlo_content.")
    assert "mindestens EINEN" in corr


def _strom_attrappe(monkeypatch, antwort="fertig"):
    """``_stream_completion`` — hält fest, welche Runden gestreamt liefen."""
    gestreamt: list[dict] = []

    async def _strom(on_token, **kwargs):
        gestreamt.append(kwargs)
        return _resp_text(antwort)

    monkeypatch.setattr(tool_loop, "_stream_completion", _strom)
    return gestreamt


def test_runde_mit_drohender_reflexion_streamt_nicht(monkeypatch):
    """Plan Token-Streaming, T10: fehlt ein Pflichtwerkzeug, kann die
    A1-Reflexion die Antwort dieser Runde verwerfen — ihr Text darf dann nicht
    schon beim Client stehen. Nach der Reflexion streamt die Runde wieder."""
    gestreamt = _strom_attrappe(monkeypatch)
    fake, result, _st = _run_loop(monkeypatch, [_resp_text("ohne Werkzeug")],
                                  pattern_output={"force_tool_use": True,
                                                  "tools": ["search_wlo_content"]},
                                  on_token=lambda _s: None)
    assert len(fake.calls) == 1   # erste Runde ungestreamt, dann die Reflexion
    assert len(gestreamt) == 1    # die Runde danach gestreamt
    assert result[0] == "fertig"


def test_runde_nach_erfuellter_pflicht_streamt(monkeypatch):
    gestreamt = _strom_attrappe(monkeypatch)
    fake, result, _st = _run_loop(monkeypatch, [
        _resp_tools([("tc1", "search_wlo_content", "{}")]),
    ], pattern_output={"force_tool_use": True, "tools": ["search_wlo_content"]},
        active_tools=_ACTIVE, on_token=lambda _s: None)
    assert len(fake.calls) == 1   # die Suchrunde ungestreamt
    assert len(gestreamt) == 1    # die Antwortrunde gestreamt
    assert result[0] == "fertig"


def test_nur_eine_antwortrunde_je_zug_streamt(monkeypatch):
    """Review L1: kam ``respond_to_user`` mit unlesbaren Argumenten (B8), fragt
    die Schleife neu — und die zweite Antwort hinge sichtbar an der ersten.
    Nach einer gestreamten Antwortrunde läuft jede weitere ungestreamt."""
    gestreamt: list[dict] = []

    async def _strom(on_token, **kwargs):
        gestreamt.append(kwargs)
        return _resp_tools([("tc1", "respond_to_user", '{"text": "Erste Antw')])

    monkeypatch.setattr(tool_loop, "_stream_completion", _strom)
    zweite = json.dumps({"text": "Zweite Antwort", "quick_replies": []})
    fake, result, _st = _run_loop(monkeypatch, [_resp_tools([("tc2", "respond_to_user", zweite)])],
                                  _inline_qr_enabled=True, on_token=lambda _s: None)
    assert len(gestreamt) == 1
    assert len(fake.calls) == 1
    assert result[0] == "Zweite Antwort"


def test_loop_reflection_satisfied_by_prefetch_bare_name(monkeypatch):
    # ALT wart kept: actual_bare strips the " (prefetch)" suffix, so a prefetch
    # alone satisfies the reflection gate — no retry fires.
    fake, result, _st = _run_loop(
        monkeypatch, [_resp_text("direkt")],
        pattern_output={"force_tool_use": True, "tools": ["search_wlo_content"]},
        tools_called=["search_wlo_content (prefetch)"], knowledge_prefetched=True)
    assert result[0] == "direkt"
    assert len(fake.calls) == 1


def test_loop_reflection_requires_all_lists_missing(monkeypatch):
    fake, result, st = _run_loop(monkeypatch, [
        _resp_text("erster"), _resp_text("zweiter"),
    ], pattern_output={
        "force_tool_use": True, "requires_all_tools": True,
        "tools": ["search_wlo_content", "search_wlo_collections"]},
        tools_called=["search_wlo_content"])
    assert result[0] == "zweiter"
    assert len(fake.calls) == 2
    corr = [m for m in st["messages"] if m.get("role") == "user"][-1]["content"]
    assert ("verlangt ALLE diese Tools nacheinander: "
            "search_wlo_content, search_wlo_collections") in corr
    assert "die fehlenden Tools (search_wlo_collections)" in corr


def test_loop_exhausted_returns_none_for_p16_fallback(monkeypatch):
    bad = _resp_tools([("tc1", "search_wlo_content", "{nope")])
    fake, result, _st = _run_loop(monkeypatch, [bad] * 5, active_tools=_ACTIVE)
    assert result is None          # continuation marker → caller runs P16
    assert len(fake.calls) == 5    # max_iterations


# ── W9b: welche Werkzeuge Karten liefern ────────────────────────────────
def test_card_yielding_tools_is_module_level_and_covers_the_combo_search():
    """``search_wlo_all`` fehlte in der Karten-Weiche.

    Live gemessen 2026-08-01: das Werkzeug liefert 13 Treffer in drei Töpfen
    (``content``/``collections``/``topicPages``), aber sein Envelope hat kein
    Top-Level-``results`` — ``parse_wlo_cards`` gab 0 Karten zurück. Ruft das
    Modell es selbst auf (M06 bietet es an), sah der Nutzer nichts. Seit W5-2a
    ist es das Standard-Suchwerkzeug, also der Hauptpfad.

    Die Menge steht jetzt auf Modulebene: vorher wurde sie bei JEDEM Tool-Aufruf
    neu gebaut und war von außen nicht prüfbar.
    """
    assert "search_wlo_all" in tool_loop.CARD_YIELDING_TOOLS


def test_card_yielding_tools_covers_the_two_new_card_tools():
    for name in ("search_wlo_within_collection", "get_related_content"):
        assert name in tool_loop.CARD_YIELDING_TOOLS, name


# ── Die Parser-Weiche stand dreimal da — und lief auseinander ────────────
# Review-Befund 2026-08-16: ``tool_loop_messages`` parst die Prefetch-Ergebnisse
# mit einer EIGENEN Kopie der Weiche, die der W9b-Fix nie erreicht hat. Gemessen
# an der echten „Optik"-Antwort: Werkzeugschleife 12 Karten, Prefetch 0. Und der
# Prefetch waehlt ``search_wlo_all`` selbst (prefetch.py:206/276), der Fall ist
# also der Normalfall, nicht der Rand.

_KOMBI_ANTWORT = json.dumps({
    "query": "Optik",
    "content": {"total": 9, "count": 1, "results": [
        {"nodeId": "c1", "title": "Arbeitsblatt Licht", "nodeType": "content"},
    ]},
    "collections": {"total": 1, "count": 1, "results": [
        {"nodeId": "s1", "title": "Geometrische Optik", "nodeType": "collection"},
    ]},
    "topicPages": {"total": 1, "count": 1, "results": [
        {"nodeId": "t1", "title": "Optik", "nodeType": "collection",
         "topicPageUrl": "https://repo/topic-pages?collectionId=t1"},
    ]},
})


def test_die_kombi_suche_liefert_alle_drei_toepfe_als_karten():
    from boerdi.services.card_collect import parse_cards_for_tool

    titel = [c["title"] for c in parse_cards_for_tool("search_wlo_all", _KOMBI_ANTWORT)]
    assert titel == ["Arbeitsblatt Licht", "Geometrische Optik", "Optik"]


def test_prefetch_und_werkzeugschleife_ernten_dieselben_karten():
    # Die eigentliche Zusicherung: EIN Aufruf, EIN Ergebnis — egal ob es aus
    # dem Prefetch kommt oder aus der Schleife des Modells.
    from boerdi.services.card_collect import collect_cards, parse_cards_for_tool

    ueber_die_schleife = collect_cards([], "search_wlo_all", _KOMBI_ANTWORT)
    ueber_den_prefetch = parse_cards_for_tool("search_wlo_all", _KOMBI_ANTWORT)
    assert [c["node_id"] for c in ueber_die_schleife] == \
           [c["node_id"] for c in ueber_den_prefetch]


def test_die_weiche_reicht_den_server_typ_durch():
    # Der ``setdefault``-Schutz fuer ``search_wlo_collections`` ist wirkungslos
    # und war es schon vorher: der Envelope-Leser setzt ``node_type`` IMMER
    # (Vorgabe "content"), also greift ``setdefault`` nie. Er schadet nicht —
    # aber wer sich auf ihn verlaesst, irrt. Massgeblich ist der ``nodeType``
    # des Servers, und den liefert er bei Sammlungstreffern (live geprueft).
    from boerdi.services.card_collect import parse_cards_for_tool

    mit_typ = json.dumps({"total": 1, "count": 1, "results": [
        {"nodeId": "s9", "title": "Mathematik", "nodeType": "collection"},
    ]})
    ohne_typ = json.dumps({"total": 1, "count": 1, "results": [
        {"nodeId": "s9", "title": "Mathematik"},
    ]})
    assert parse_cards_for_tool("search_wlo_collections", mit_typ)[0]["node_type"] == "collection"
    assert parse_cards_for_tool("search_wlo_collections", ohne_typ)[0]["node_type"] == "content"


def test_die_weiche_haelt_die_themenseiten_varianten():
    from boerdi.services.card_collect import parse_cards_for_tool

    roh = json.dumps({"total": 1, "count": 1, "results": [
        {"collectionId": "tp1", "title": "Klimawandel",
         "topicPageUrl": "https://repo/tp",
         "variants": [{"variantId": "v1", "targetGroup": "teacher",
                       "targetGroupLabel": "Lehrkräfte"}]},
    ]})
    karte = parse_cards_for_tool("search_wlo_topic_pages", roh)[0]
    assert karte["topic_pages"], "ohne Varianten rendert das Frontend keine Themenseite"


def test_die_weiche_erkennt_den_themenseiten_topf_der_kombi_suche():
    # EIN Werkzeugname, ZWEI Antwortformen. Der Prefetch zerlegt das
    # ``search_wlo_all``-Envelope und etikettiert den Themenseiten-Topf mit
    # ``search_wlo_topic_pages`` (respond.py:196-201) — der Topf traegt aber
    # ``nodeId``, nicht ``collectionId``+``variants``. Der dedizierte Parser
    # verwarf deshalb JEDEN Eintrag (``if not cid: continue``).
    #
    # Live gemessen 2026-08-16 an der echten Optik-Antwort:
    # content 10 -> 10 Karten, collections 2 -> 2, topicPages 2 -> 0.
    # Verloren gingen genau die Sammlungen MIT Themenseite, also die
    # kuratierten — darunter „Optik" (9e7ae956), die einzige mit Skills.
    from boerdi.services.card_collect import parse_cards_for_tool

    topf = json.dumps({"total": 1, "count": 1, "results": [
        {"nodeId": "9e7ae956", "title": "Optik", "nodeType": "collection",
         "topicPageUrl": "https://repo/topic-pages?collectionId=9e7ae956"},
    ]})
    karten = parse_cards_for_tool("search_wlo_topic_pages", topf)
    assert [c["node_id"] for c in karten] == ["9e7ae956"]
    assert karten[0]["topic_page_url"], "ohne die Adresse fehlt der Themenseiten-Knopf"

    # Und sie muss als Themenseite ERKENNBAR sein, nicht nur vorhanden:
    # ``_is_themenseite_card`` steuert die Box-Zuordnung. Ohne diese Zusicherung
    # lag die Sammlung im Sammlungs-Kasten und teilte sich dessen Deckel (3) —
    # der Fund war da, aber am falschen Platz und wieder verdrängbar.
    from boerdi.domain.cards.build import _is_themenseite_card

    class _Karte:
        def __init__(self, d):
            self.node_type = d.get("node_type", "")
            self.topic_pages = d.get("topic_pages") or []

    assert _is_themenseite_card(_Karte(karten[0]))


# ── K1f-Fund: der Abschluss-Fallback bucht seine Token ───────────────────
# Vom AST-Waechter gefunden, nicht von der Messtabelle: dieser Aufruf haengt
# die GANZE bisherige Nachrichtenkette an, ist also kein kleiner Aufruf — und
# er lief bis 2026-08-11 ungebucht.

def test_fallback_bucht_in_den_merkposten(monkeypatch):
    from boerdi.obs import usage as usage_mod

    cap = _Capture(text="Kurz zusammengefasst.")
    acc = usage_mod.new_accumulator()
    get_settings.cache_clear()
    llm.reset()
    monkeypatch.setattr(llm, "_acompletion", cap)
    text, *_ = asyncio.run(tool_loop_fallback._max_iterations_fallback(
        [{"role": "user", "content": "finde X"}], [{"node_id": "a"}], [], [],
        usage_acc=acc,
    ))
    assert text == "Kurz zusammengefasst."
    assert acc["calls"] == 1
    assert acc["per_phase"]["fallback_summary"]["prompt"] == 50


# ════════════════════════════════════════════════════════════════════════
# Das Ergebnis-Dokument im Musterweg (D3)
# ════════════════════════════════════════════════════════════════════════
# Bis heute riet ``turn_persist`` die Box aus dem Antworttext: Muster ∈
# {M09,M10,M11}, ≥200 Zeichen, ein H1. Die Agent-Schleife liefert sie seit D2
# ausdrücklich; hier bekommt der Musterweg dieselbe Möglichkeit. Der Transport
# nach oben ist die Konvention dieser Schleife — ``session_state``, wie bei
# ``_selected_card_ids`` und ``_write_preview``.

def _dok_call(cid="c1", **over):
    args = {"titel": "Verlaufsplan Optik", "art": "stundenplanung",
            "markdown": "# Verlaufsplan\n\nEinstieg, Erarbeitung, Sicherung."}
    args.update(over)
    return (cid, "ui_inhaltsrahmen", json.dumps(args))


def test_der_alte_name_zeige_dokument_wird_weiter_angenommen(monkeypatch):
    """U1-b2: angeboten ist nur ``ui_inhaltsrahmen``; ein Aufruf unter dem alten Namen (aus
    einer gespeicherten Rollen-Vorgabe oder einem alten Master-Skill) liefert trotzdem die Box."""
    cid, _, args = _dok_call()
    _fake, _result, st = _run_loop(monkeypatch, [
        _resp_tools([(cid, "zeige_dokument", args)]),
        _resp_text("Hier ist der Plan."),
    ], active_tools=[{"type": "function", "function": {"name": "ui_inhaltsrahmen"}}])
    docs = st["session_state"]["_gelieferte_dokumente"]
    assert [d["title"] for d in docs] == ["Verlaufsplan Optik"]


def test_ein_geliefertes_dokument_landet_im_session_state(monkeypatch):
    out = _OutcomeFake()
    _fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([_dok_call()]),
        _resp_text("Hier ist der Plan."),
    ], outcome=out)
    docs = st["session_state"]["_gelieferte_dokumente"]
    assert len(docs) == 1
    assert docs[0]["kind"] == "stundenplanung"
    assert docs[0]["title"] == "Verlaufsplan Optik"
    assert result[0] == "Hier ist der Plan."
    assert out.calls == []          # virtuell: geht nie an den MCP


def test_die_bestaetigung_geht_an_das_modell_zurueck(monkeypatch):
    """Ohne Rückmeldung wüsste das Modell nicht, ob der Inhalt angekommen ist —
    und schriebe ihn sicherheitshalber noch einmal in die Prosa."""
    _fake, _result, st = _run_loop(monkeypatch, [
        _resp_tools([_dok_call()]),
        _resp_text("fertig"),
    ])
    quittungen = [m for m in st["messages"]
                  if m.get("role") == "tool" and m.get("tool_call_id") == "c1"]
    assert len(quittungen) == 1
    assert "Verlaufsplan Optik" in quittungen[0]["content"]


def test_respond_to_user_in_derselben_runde_verliert_das_dokument_nicht(monkeypatch):
    """``respond_to_user`` bricht die Runde mit ``break`` ab. Käme es VOR dem
    Dokument, ginge ein fertiges Ergebnis verloren — genau die Abhängigkeit von
    der Ausgabe-Reihenfolge des Modells, die dieser Umbau beseitigen soll."""
    _fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([
            ("c0", "respond_to_user", json.dumps({"text": "Hier ist der Plan."})),
            _dok_call("c1"),
        ]),
    ], _inline_qr_enabled=True)
    assert result[0] == "Hier ist der Plan."
    assert len(st["session_state"]["_gelieferte_dokumente"]) == 1


def test_unbrauchbare_argumente_beenden_den_zug_nicht(monkeypatch):
    """Ein leeres Markdown ist ein Werkzeugfehler, kein Zug-Ende (B8)."""
    _fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([_dok_call(markdown="")]),
        _resp_text("dann eben als Text"),
    ])
    assert result[0] == "dann eben als Text"
    assert not st["session_state"].get("_gelieferte_dokumente")
    # Letzte Nachricht der Kette: die finale Textantwort wird nicht angehängt.
    assert "Fehler" in st["messages"][-1]["content"]


def test_der_deckel_gilt_auch_im_musterweg(monkeypatch):
    from boerdi.domain.inline_documents import MAX_DOKUMENTE_JE_ZUG

    zuviele = [_dok_call(f"c{i}", titel=f"Doc {i}")
               for i in range(MAX_DOKUMENTE_JE_ZUG + 2)]
    _fake, _result, st = _run_loop(monkeypatch, [
        _resp_tools(zuviele),
        _resp_text("fertig"),
    ])
    assert len(st["session_state"]["_gelieferte_dokumente"]) == MAX_DOKUMENTE_JE_ZUG


def test_assemble_rag_prefetch_haelt_das_grosse_budget(monkeypatch):
    """Limit-Sweep-Nachzügler (Review 2026-08-21): der Vorabruf wurde bei
    12 000 Zeichen geschnitten — seit dem Blanket-Entscheid „alle auf 200 000"
    gilt auch hier die Notbremse statt eines Arbeitsbudgets."""
    rag = _RagCtx(text="K" * 210000)
    (messages, *_rest) = _run_assemble(
        monkeypatch, rag_ctx=rag, session_state={},
        available_rag_areas=["hilfe"],
        rag_config={"hilfe": {"mode": "always"}})
    inhalt = messages[3]["content"]
    assert "K" * 190000 in inhalt
    assert "K" * 200001 not in inhalt


# ── Der Aussetzer im Muster-Weg ──────────────────────────────────────────
def test_ein_aussetzer_wird_auch_im_musterweg_wiederholt(monkeypatch):
    """Dieselbe Absicherung wie in der Agent-Schleife, hier fuer den Bestand.

    Live gemessen 2026-08-21 blieb der Muster-Weg in 10 Zuegen ohne Aussetzer
    (die Agent-Schleife hatte 7 in 20) — die Luecke ist also latent und nicht
    beobachtet. Der Zweig greift ausschliesslich, wenn heute ein STUMMER Zug
    herauskaeme: jeder Zug mit Text laeuft Zeile fuer Zeile wie bisher.
    """
    fake, result, _st = _run_loop(monkeypatch, [
        _resp_text(None),            # Aussetzer des Anbieters
        _resp_text("Antwort."),      # zweiter Anlauf traegt
    ])
    assert len(fake.calls) == 2
    assert result[0] == "Antwort."


def test_der_aussetzer_veraendert_die_kette_im_musterweg_nicht(monkeypatch):
    """Ein Aussetzer ist kein Zug — nichts davon gehoert in die Kette."""
    _fake, _result, st = _run_loop(monkeypatch, [
        _resp_text(""), _resp_text("Antwort."),
    ])
    assert st["messages"] == [{"role": "system", "content": "sys"}]


def test_bleibt_es_im_musterweg_leer_gibt_es_genau_drei_anlaeufe(monkeypatch, caplog):
    """Gedeckelt auf ``llm.LEERLAUF_VERSUCHE`` — der Muster-Weg hat nur fuenf
    Iterationen, ein ungedeckelter Retry frae sie auf."""
    with caplog.at_level("WARNING"):
        fake, result, _st = _run_loop(monkeypatch, [
            _resp_text(""), _resp_text("   "), _resp_text(None),
        ])
    assert len(fake.calls) == llm.LEERLAUF_VERSUCHE + 1
    assert (result[0] or "") == ""
    assert any("ohne Werkzeug" in r.message for r in caplog.records)


def test_ein_gelungener_zug_im_musterweg_ruft_einmal(monkeypatch):
    """Der Deckel wirkt NUR im Ausfall — sonst waere jeder Zug teurer."""
    fake, result, _st = _run_loop(monkeypatch, [_resp_text("Da ist sie.")])
    assert len(fake.calls) == 1
    assert result[0] == "Da ist sie."


def test_nach_einer_gelieferten_box_ist_leer_kein_aussetzer(monkeypatch):
    """Audit 2026-11-25: Box über ``zeige_dokument``, danach kein Text — das ist ein fertiges
    Ergebnis, kein Aussetzer des Anbieters. Bisher zwei nutzlose Wiederholungen, danach der
    Fehlersatz über der Box."""
    fake, result, st = _run_loop(monkeypatch, [
        _resp_tools([_dok_call()]),
        _resp_text(""),
        _resp_text("darf nicht mehr gefragt werden"),
    ])
    assert len(fake.calls) == 2
    assert (result[0] or "") == ""
    assert st["session_state"]["_gelieferte_dokumente"]


def test_eine_leere_inline_antwort_wird_nicht_wiederholt(monkeypatch):
    """Der Inline-Pfad (``respond_to_user``) ist anders gelagert als der
    Inhalts-Pfad — die Wiederholung darf ihn NICHT mitnehmen.

    Zwei Gruende, beide an der Quelle geprueft: (1) der Text ist bereits
    zeichenweise beim Client (``_ToolArgTextStreamer`` -> ``on_token``), eine
    zweite Antwort haengte sich sichtbar dahinter; (2) die Kette traegt hier
    schon Assistenten-Zug UND ``role:tool``-Quittungen (F-5, Audit 2026-08-12),
    von „unveraendert wiederholen" kann also keine Rede sein.

    Erreichbar ist der Leerfall ueber ``_strip_trailing_option_lines``: besteht
    die Antwort nur aus Optionszeilen, bleibt "" uebrig. Dann endet der Zug
    leer — und ``graph/nodes/respond`` sagt den ehrlichen Satz.
    """
    fake, result, _st = _run_loop(monkeypatch, [
        _resp_tools([("c1", "respond_to_user", json.dumps({"text": "   "}))]),
        _resp_text("Diese zweite Antwort darf es gar nicht erst geben."),
    ])
    assert len(fake.calls) == 1
    assert (result[0] or "") == ""


# -- Review 2026-09-26: nur ein echter Abruf ist eine laufende Anleitung --------


def _skill_zug(monkeypatch, outcome):
    import json

    return _run_loop(
        monkeypatch,
        [_resp_tools([("c1", "get_skill", json.dumps({"nodeId": "n-1"}))]),
         _resp_text("fertig")],
        outcome=outcome, session_state={"turn_count": 3, "entities": {}})


def test_ein_echter_skill_abruf_wird_gemerkt(monkeypatch):
    _fake, _result, state = _skill_zug(
        monkeypatch, _OutcomeFake({"get_skill": "# Stunde planen\nAblauf"}))
    assert state["session_state"]["entities"]["_skill_lauf"]["node_id"] == "n-1"


def test_ein_fehlgeschlagener_skill_abruf_wird_nicht_gemerkt(monkeypatch):
    """MCP-Fehler kommen als gewoehnlicher Text zurueck. Gemerkt, angesagt und
    im Gold-Bericht genannt (AG-5) wird nur ein echter Abruf."""
    from boerdi.api.schemas import ToolOutcome

    async def fehler(tool_name, tool_args):
        return "Fehler: Knoten nicht gefunden", ToolOutcome(tool=tool_name, status="error")

    _fake, _result, state = _skill_zug(monkeypatch, fehler)
    assert "_skill_lauf" not in state["session_state"]["entities"]


# ── Paket 19 (N-16): vorübergehende Anbieterfehler ohne Traceback, gedrosselt ──


def _anbieterfehler(art: str):
    import litellm

    if art == "timeout":
        return litellm.Timeout(message="Request timed out", model="gpt-x", llm_provider="openai")
    if art == "ratelimit":
        return litellm.RateLimitError(message="429 Optik", model="gpt-x", llm_provider="openai")
    # Wie im Betrieb: der Netzfehler steht in der Kette (Review: ohne ihn ist es ein
    # Programmfehler, den LiteLLM nur umbenannt hat).
    fehler = litellm.APIConnectionError(message="Connection reset", llm_provider="openai",
                                        model="gpt-x")
    fehler.__context__ = ConnectionResetError("reset")
    return fehler


@pytest.mark.parametrize("art", ["timeout", "ratelimit", "verbindung"])
def test_ein_voruebergehender_anbieterfehler_ist_eine_gedrosselte_warnung(
        monkeypatch, caplog, art):
    with caplog.at_level(logging.INFO, logger=tool_loop.__name__):
        for _ in range(2):
            _run_loop(monkeypatch, [], raises=_anbieterfehler(art))
    zeilen = [r for r in caplog.records if r.levelno >= logging.WARNING]
    assert [r.levelname for r in zeilen] == ["WARNING"]
    assert not zeilen[0].exc_info and "Optik" not in zeilen[0].getMessage()


def test_ein_anderer_fehler_bleibt_error_mit_traceback(monkeypatch, caplog):
    with caplog.at_level(logging.INFO, logger=tool_loop.__name__):
        _run_loop(monkeypatch, [], raises=RuntimeError("boom"))
    fehler = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert len(fehler) == 1 and fehler[0].exc_info is not None
