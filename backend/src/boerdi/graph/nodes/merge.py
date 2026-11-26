"""Merge node — P5-9 entity-side merge (R4d), runs ``assess → MERGE → route``.

Port of the entity half of ALT ``chat_turn_setup._classify_and_merge`` that neither
``assess`` nor ``route`` covers. ``assess`` produced safety/classify/memory; this
node applies the placeholder-topic filter, folds the classifier's entities into
``session_state`` per turn_type (topic_switch carry-over v3 / correction /
default), runs the material_typ + type-focus heuristics, launches the speculative
MCP prefetch, and enriches the I05 material slot — THEN ``route`` selects the
pattern against the MERGED entities (``route.select_pattern`` reads
``session_state['entities']``, so the merge must run first).

What ALT ``_classify_and_merge`` also did but this node deliberately does NOT:

* the config-gated safety-log → the ``persist`` node (R4a), where all turn logging
  lands (the plan: logging call+gate = R4);
* persona/signal/state merge, ``validate_transition``, ``build_context`` and
  ``assess_policy`` → already in the ``route`` node.

NEU deviations over ALT: ``session_state``/``classification`` come off ``ctx`` and
are mutated in place (ALT parity — no rebinding is observed downstream); the
prefetch launcher returns a ``SpeculativePrefetch`` NamedTuple (ALT's bare 7-tuple)
whose fields land on ``ctx``. Under the agent loop (``engine``, which ALT did not
have) the two type slots live for one turn only — no classifier, no
``topic_switch`` to clear them. Tests patch the four boundaries (prefetch launch, the
two material-type helpers, the placeholder-config load) on THIS module; the pure
merge logic runs for real.
"""

from __future__ import annotations

import logging

from boerdi.domain.canvas.intent import extract_material_type_from_message
from boerdi.domain.content_types import (
    _extract_wanted_content_types,
    _resolve_wanted_content_types,
    normalisiere_entitaeten,
)
from boerdi.graph.state import TurnContext
from boerdi.obs.log_inhalt import inhalt
from boerdi.obs.tasks import merke_zug_aufgabe
from boerdi.services.config_loader import load_placeholder_topics_config
from boerdi.services.engine_choice import laeuft_ueber_die_schleife
from boerdi.services.medientyp_pruefung import nur_bekannte_medientypen
from boerdi.services.prefetch import run_speculative_prefetch

logger = logging.getLogger(__name__)


async def merge(ctx: TurnContext, engine: str = "pattern") -> TurnContext:
    """Fold the classifier's entities into ``session_state`` (per turn_type), run
    the material heuristics, launch the speculative prefetch, and enrich the I05
    slot. Mutates ``ctx`` in place and returns it."""
    req = ctx.req
    classification = ctx.classification
    session_state = ctx.session_state

    # ── Listen in Einzelwert-Entitäten (Paket 18B) ──────────────────
    # Der Klassifikator liefert ``entities`` untypisiert. Eine Liste („Arbeitsblatt
    # oder interaktives Material“) lief bis in die MCP-Argumente (-32602) und den
    # Wächter (``list.strip``); ``medientypen`` hält mehrere Typen für die Suche fest.
    if classification.entities:
        classification.entities = normalisiere_entitaeten(classification.entities)

    # ── Medientyp nur aus dem Vokabular (Audit 2026-11-25) ──────────
    # An der Quelle, bevor ein Wert die Sitzung erreicht — und für die Sitzung selbst: ein
    # früher gespeicherter Freitext („sexually suggestive scene“) holte sonst die Typ-Fokus-
    # Heuristik unten in den nächsten Zug zurück.
    if classification.entities:
        classification.entities = nur_bekannte_medientypen(classification.entities)
    if session_state.get("entities"):
        session_state["entities"] = nur_bekannte_medientypen(session_state["entities"])

    # ── Placeholder-Topic-Filter ────────────────────────────────────
    # "Thema"/"etwas"/"Material" u.ä. sind Meta-Wörter aus der Frage, kein echtes
    # Thema — sie dürfen keine MCP-Suche auslösen (die Engine soll dann nach dem
    # konkreten Thema fragen). Wortliste + min_length aus placeholder-topics.yaml.
    try:
        _ph_cfg = load_placeholder_topics_config()
        _PLACEHOLDER_TOPICS = _ph_cfg["topics"]
        _PLACEHOLDER_MIN_LEN = _ph_cfg["min_length"]
    except Exception as _ph_err:
        logger.debug("placeholder-topics config load failed: %s", _ph_err)
        _PLACEHOLDER_TOPICS = {
            "thema", "themen", "ein thema", "einem thema", "irgendwas",
            "etwas", "was", "irgendetwas", "irgendein thema", "sonstiges",
            "material", "materialien", "ein material", "ein paar materialien",
            "sachen", "dinge", "stuff", "topic", "etwas thema",
            "inhalt", "inhalte", "content",
        }
        _PLACEHOLDER_MIN_LEN = 3

    def _is_placeholder_topic(value: str | None) -> bool:
        s = (value or "").strip().lower()
        if not s:
            return False
        # Zu kurze Themen sind quasi immer Rest/Tippfehler; "OER"/"DSGVO" (3-4)
        # bleiben gültig.
        if _PLACEHOLDER_MIN_LEN > 0 and len(s) < _PLACEHOLDER_MIN_LEN:
            return True
        return s in _PLACEHOLDER_TOPICS

    if classification.entities and _is_placeholder_topic(
        classification.entities.get("thema")
    ):
        logger.info(
            "thema (%s) ist Platzhalter — auf leer gesetzt, damit Engine nachfragt",
            inhalt(classification.entities.get("thema")),
        )
        classification.entities["thema"] = ""

    # Auch stale Platzhalter aus vorherigem Turn aus session_state entfernen.
    _ss_ents = session_state.get("entities") or {}
    if _is_placeholder_topic(_ss_ents.get("thema")):
        logger.info("stale session_state.thema (Platzhalter) entfernt")
        _ss_ents["thema"] = ""

    # Review AS-8a, Befund 4: ``_``-Schlüssel sind Merkposten des Servers (Probe, Vorgang, Abnahme,
    # Plan …) — die Ausgabe des Klassifikators ist Modelltext und setzt sie nie.
    _intern = [k for k in classification.entities if str(k).startswith("_")]
    for k in _intern:
        classification.entities.pop(k)
    if _intern:
        logger.warning("Klassifikator lieferte %d interne Schlüssel — verworfen", len(_intern))

    # ── turn_type entity merge ──────────────────────────────────────
    turn_type = classification.turn_type
    new_entities = classification.entities

    if turn_type == "topic_switch":
        # Carry-over-Filter v3: Slots, die der Classifier UNVERÄNDERT aus dem
        # Vorturn zurückgibt, sind höchstwahrscheinlich Carry-over (kein echter
        # neuer Wert) → verwerfen. Private ``_``-Marker (Canvas/LP-State) bleiben.
        _prev_slots_pre = {
            k: v for k, v in (session_state.get("entities") or {}).items()
            if not str(k).startswith("_") and v
        }
        if classification.entities:
            _dropped_carry = []
            for k in list(classification.entities.keys()):
                if str(k).startswith("_"):
                    continue
                v = classification.entities.get(k)
                if v and _prev_slots_pre.get(k) == v:
                    classification.entities.pop(k)
                    _dropped_carry.append(k)
            if _dropped_carry:
                # Nur die Namen der Slots — ihre Werte (Thema, Fach …) stehen im Zug.
                _vorher_belegt = sorted(k for k, v in _prev_slots_pre.items() if v)
                logger.info(
                    "topic_switch carry-over filter: popped %s (prev belegt: %s)",
                    _dropped_carry, _vorher_belegt,
                )
            new_entities = classification.entities
        _prev_slots = {
            k: v for k, v in (session_state.get("entities") or {}).items()
            if not str(k).startswith("_") and v
        }
        _preserved = {
            k: v for k, v in (session_state.get("entities") or {}).items()
            if str(k).startswith("_")
        }
        session_state["entities"] = _preserved
        for k, v in (new_entities or {}).items():
            if not v:
                continue
            # Carry-over: Classifier liefert exakt den alten Wert bei einem
            # topic_switch — verwerfen.
            if _prev_slots.get(k) == v:
                continue
            session_state["entities"][k] = v
    elif turn_type == "correction":
        for k, v in new_entities.items():
            if v:
                session_state["entities"][k] = v
    else:  # initial, follow_up, clarification
        for k, v in new_entities.items():
            if v:
                session_state["entities"][k] = v

    # ── Typ-Slots unter der Agent-Schleife: nur für diesen Zug ──────
    # Die Muster-Maschine leert sie über den Zugtyp des Klassifikators
    # (``topic_switch``); ein ``follow_up`` behält sie absichtlich. Unter der
    # Schleife klassifiziert niemand — sie blieben die ganze Sitzung stehen und
    # filterten über ``debug.entities`` die Karten jedes späteren Zugs
    # (ST-5-Lesart, Befund 3, 2026-09-27). Die Heuristik unten setzt sie aus
    # DIESER Nachricht neu.
    if laeuft_ueber_die_schleife(engine):
        for _typ_slot in ("material_typ", "medientyp", "medientypen"):
            (session_state.get("entities") or {}).pop(_typ_slot, None)
    # Ein neuer einzelner Medientyp ersetzt eine alte Typ-Liste (Paket 18B).
    if (classification.entities or {}).get("medientyp") and not (
            classification.entities or {}).get("medientypen"):
        (session_state.get("entities") or {}).pop("medientypen", None)

    # ── Heuristik-Anreicherung (material_typ + type-focus medientyp) ──
    # Der Classifier extrahiert ``material_typ`` nicht immer; die Alias-Heuristik
    # fängt mehr Fälle (Plurale, Synonyme). In classification.entities heben,
    # damit R-5 (soft-create) matcht.
    _heuristic_mt = extract_material_type_from_message(req.message)
    if _heuristic_mt and not (classification.entities or {}).get("material_typ"):
        if classification.entities is None:
            classification.entities = {}
        classification.entities["material_typ"] = _heuristic_mt
        session_state.setdefault("entities", {})["material_typ"] = _heuristic_mt

    # Type-Focus: "nur videos" / "hast du Arbeitsblätter?" → medientyp aus der
    # ``_resolve_wanted_content_types``-Regex, damit LLM-Tool-Strip + Typ-Filter
    # + Search-CTA greifen.
    if not (classification.entities or {}).get("medientyp"):
        # Nennt DIESE Nachricht Typen, gelten nur sie (Review 18): mit der Sitzung
        # vereinigt wuchs die Liste Zug um Zug („Videos“ → „und Arbeitsblätter?“ →
        # „lieber ein Quiz“), und der Deckel des Auffächerns ließ den neuesten aus.
        _wanted_for_inject = _extract_wanted_content_types(req.message or "") or (
            _resolve_wanted_content_types(
                "",
                session_entities=session_state.get("entities") or {},
                classification_entities=classification.entities or {},
            ))
        if _wanted_for_inject:
            # Paket 18B: alle gewünschten Typen, nicht nur ``sorted(...)[0]`` —
            # „Arbeitsblatt oder interaktives Material“ verlor sonst den zweiten.
            _alle_typen = sorted(_wanted_for_inject)
            _injected_mt = _alle_typen[0]
            if classification.entities is None:
                classification.entities = {}
            _ss_e = session_state.setdefault("entities", {})
            classification.entities["medientyp"] = _injected_mt
            _ss_e["medientyp"] = _injected_mt
            if len(_alle_typen) > 1:
                classification.entities["medientypen"] = _alle_typen
                _ss_e["medientypen"] = _alle_typen
            else:
                _ss_e.pop("medientypen", None)
            logger.info("type-focus heuristic injected medientyp=%r (%d type(s))",
                        _injected_mt, len(_alle_typen))

    # ── Speculative MCP prefetch (post-Classification) ──────────────
    # Für Such-Style-Intents die MCP-Suche im Hintergrund starten, während
    # Pattern/Policy/Context laufen; der ``respond``-Node konsumiert das Ergebnis.
    sp = await run_speculative_prefetch(req, classification, ctx.safety)
    # Paket 19 (Review 19-5, 7): scheitert der Zug, bevor ``respond`` sie verbraucht, räumt
    # ``run_turn`` die Vorabrufe ab — wie den spekulativen Schnellantwort-Aufruf (N-30).
    for _aufgabe in (sp.spec_task, *(t for _n, t in sp.extra_spec_tasks)):
        if _aufgabe is not None:
            merke_zug_aufgabe(_aufgabe)
    ctx.spec_task = sp.spec_task
    ctx.spec_tool_name = sp.spec_tool_name
    ctx.spec_tool_args = sp.spec_tool_args
    ctx.spec_query = sp.spec_query
    ctx.extra_spec_tasks = sp.extra_spec_tasks
    ctx.spec_is_search_all = sp.spec_is_search_all
    ctx.search_all_extras = sp.search_all_extras

    # ── I05: Material-Typ-Slot-Anreicherung ─────────────────────────
    # Priorität: (1) Typ AUS DIESEM Turn, (2) Classifier-Entity, (3) sticky
    # Session-Wert. Nennt der User JETZT einen Typ, gewinnt er über den Vorturn.
    _detected_mt = extract_material_type_from_message(req.message)
    if classification.intent_id == "I05":
        _mt_session = session_state.get("entities", {}).get("material_typ")
        _mt_class = (classification.entities or {}).get("material_typ")
        _chosen = _detected_mt or _mt_class or _mt_session
        if _chosen and session_state["entities"].get("material_typ") != _chosen:
            session_state["entities"]["material_typ"] = _chosen
        # Auch in classification.entities heben, damit der Canvas-Flow den
        # frischen Wert liest, ohne Session neu abzufragen.
        if _chosen:
            if classification.entities is None:
                classification.entities = {}
            classification.entities["material_typ"] = _chosen

    return ctx
