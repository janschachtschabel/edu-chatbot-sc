"""Active-tools assembly (P3-3b) — byte-parity port of ALT
``llm_prompt_builder.py:883-1219`` (``_select_active_tools``, phases P10-P11).

Assembles the function-calling ``tools=[...]`` list handed to the LLM in the tool
loop, from the routed pattern + classification + RAG availability + two ENV
feature-gates. Sibling of the 3-3a ``response_prompt_builder`` (both derive from
ALT ``llm_prompt_builder.py``); kept in its own module because tool-LIST selection
is a distinct responsibility from prompt-TEXT composition (contract §8.4).

Single function, ~340 lines: deliberately one unit and above the ~300-line
smoke-detector threshold, because it is a verbatim byte-parity port whose three
inline tool-schema literals (``query_knowledge`` / ``select_top_cards`` /
``respond_to_user``) must stay AST-identical to ALT for the fidelity gate —
extracting them into helper builders would break that parity. Same rationale as
the sibling ``response_prompt_display_blocks``.

Deviations from ALT (documented): the function body is byte-identical to ALT; the
only change is the import root — ``app.services.mcp_client`` →
``boerdi.services.mcp.tool_defs`` (NEU has no ``mcp_client`` re-export facade;
``TOOL_DEFINITIONS`` comes from its leaf module directly). E501 is per-file-ignored
(pyproject) as for the sibling verbatim-prompt-byte modules — the tool-description
strings are load-bearing bytes and must not be reflowed.

Behobener ALT-Defekt (E2, 2026-08-10): der ``has_mcp_source``-Zweig wies ALT-treu
``active_tools = TOOL_DEFINITIONS`` zu — eine *Referenz*, keine Kopie —, und das
spätere ``active_tools.append(...)`` schrieb damit in die Modul-Globale. Der
Katalog wuchs bei jedem Aufruf um einen Eintrag (gemessen 22 → 27 über fünf
Aufrufe); das Modell bekam ``select_top_cards`` mehrfach angeboten. Bis dahin war
das als ``simplify:``-Vermerk notiert und latent, weil kein Test den Zweig traf.
Ein E2-Test tat es und kippte zwei fremde Tests über die Reihenfolge. Jetzt
``list(TOOL_DEFINITIONS)``; Rückgabewert unverändert, gepinnt von
``test_mcp_source_waechst_den_katalog_nicht``.

Zweite dokumentierte Abweichung (Review zu #193, 2026-08-14): das
``select_top_cards``-Schema deckelte ``card_ids`` bei fünf — als ``maxItems``,
also nicht nur als Bitte. Der Auswahl-Deckel im Backend folgt seit #193 den
Studio-Gruppen und liegt darüber; wo der Anbieter das Schema durchsetzt, war er
damit unerreichbar, und die gesuchte Sammlung fiel weiter aus der Auswahl. Jetzt
trägt das Schema die Obergrenze ``MAX_SELECTABLE_CARDS``, und die Beschreibung
nennt keine Zielzahl mehr, sondern die Sorten. Das *Budget* bleibt allein im
Backend: zwei Zahlen für dieselbe Sache wären die nächste Gelegenheit zum
Auseinanderlaufen. Gepinnt von ``test_die_auswahl_ist_dem_modell_nicht_mehr_bei_
fuenf_verboten`` und ``test_die_beschreibung_nennt_kein_ziel_von_fuenf``.

Dritte dokumentierte Abweichung (D3, 2026-08-17): das Dokument-Werkzeug (seit U1-b2
``ui_inhaltsrahmen``, vorher ``zeige_dokument``) steht neben
``select_top_cards`` im Angebot. Die Agent-Schleife bekam das Werkzeug mit D2;
solange der Musterweg — die **Vorgabe-Maschine** — es nicht hat, rät er die
Ergebnis-Box weiter aus dem Antworttext, und der gemeldete Befund („die
Stundenplanung wird erzeugt, landet aber nicht in der Box") besteht für jede
Anlage fort, die die Maschine nicht umstellt. Das Schema stammt aus
``domain/inline_documents`` und nicht aus einem vierten Inline-Literal hier:
zwei Maschinen bieten dasselbe Werkzeug an, und zwei Kopien seiner Beschreibung
liefen beim nächsten Studio-Feld auseinander. Gepinnt von
``test_das_ergebnis_werkzeug_steht_jedem_muster_zur_verfuegung`` und
``test_bei_degradation_gibt_es_nichts_zu_liefern``.
"""

from __future__ import annotations

import logging
import os
from collections.abc import Collection
from typing import Any

from boerdi.domain.ablauf_werkzeug import MUSTER_KEY as ABLAUF_MUSTER_KEY
from boerdi.domain.antwort_werkzeug import antwort_werkzeug, inline_anzahl
from boerdi.domain.content_types import medientyp_meint_sammlungen
from boerdi.domain.host_capabilities import erlaubt
from boerdi.domain.inline_documents import dokument_werkzeug
from boerdi.domain.inline_grouping import MAX_SELECTABLE_CARDS
from boerdi.domain.quick_reply_policy import _qr_policy
from boerdi.domain.skill_bruecke import ZUSATZ_KEY as SKILL_ZUSATZ_KEY
from boerdi.domain.write_confirm import CURATION_TOOLS, NUR_IM_ABLAUF
from boerdi.services import betriebsschalter
from boerdi.services.ablauf import vorschlag as ablauf_vorschlag
from boerdi.services.agent_tools import angebotene_mcp_werkzeuge, verborgene_werkzeuge
from boerdi.services.mcp import angebot, fremdwerkzeuge, unbekannte_werkzeuge
from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS
from boerdi.services.quick_replies_llm import _max_chars
from boerdi.services.schreibrecht import schreiben_erlaubt
from boerdi.ui_module.namen import UI_WERKZEUGE_KEY
from boerdi.ui_module.werkzeuge import modul_werkzeuge

_logger = logging.getLogger(__name__)


def rag_erlaubt(pattern_output: dict[str, Any]) -> bool:
    """Darf dieses Muster die Wissensbasis nutzen? Ohne ``sources``-Schlüssel ja, sonst nur mit
    ``rag`` darin. EINE Regel für Werkzeugauswahl und Prompt (Befundliste §1.4, Paket 11): der
    Prompt nannte Bereiche auch dann, wenn ``query_knowledge`` gesperrt war."""
    quellen = pattern_output.get("sources")
    return quellen is None or "rag" in quellen


def _nameable_tools() -> list[dict]:
    """Werkzeuge, die ein Muster in ``tools`` NAMENTLICH anfordern darf (E2).

    Der Lesekatalog immer, die kuratierenden nur mit hinterlegtem Zugangsblock
    (C3). Ohne Block verweigert der Server sie ohnehin — sie gar nicht erst
    anzubieten ist trotzdem richtig: sonst kündigt der Bot eine Fähigkeit an,
    die der nächste Schritt zurücknimmt.

    Bewusst NUR für den namentlichen Zweig. Der ``has_mcp_source``-Zweig reicht
    ``TOOL_DEFINITIONS`` als Ganzes weiter; stünden die schreibenden darin,
    bekäme sie jedes Muster mit ``sources: [mcp]`` — also auch die reinen
    Suchmuster. Kuratieren muss ein Muster ausdrücklich nennen.

    **Die verborgenen Werkzeuge fallen hier heraus** (P3, Nutzer-Entscheid
    2026-08-13; seit Paket 7, S5, je MCP-Server im Studio gepflegt —
    ``agent_tools.verborgene_werkzeuge``).
    Die Agent-Schleife filtert dieselbe Menge in ``build_agent_tools``; für den
    Muster-Weg hing die Entscheidung bis dahin allein daran, dass kein Seed das
    Werkzeug mehr nennt. Muster leben aber in der Datenbank: bis zum
    Seed-Import stehen dort die alten, und im Studio lässt sich der Name wieder
    eintragen. „Darf ein Muster namentlich anfordern" ist genau die Frage, die
    diese Funktion beantwortet — also gehört die Antwort hierher und nicht in
    die Daten.
    """
    # N2 (2026-11-14): Werte hinzufügen, Listen und das Nachschlagen der Inhaltstypen bekommt
    # auch ein Muster (M18) — wenn der bereitgestellte Server sie kennt. Die Sammlung per Titel
    # (N3) bleibt an den direkten Werkzeugen dem Agenten vorbehalten.
    # N4: die Mehrfachsuche darf ein Muster (M09) nennen — wenn der Server sie führt.
    lesend = [*TOOL_DEFINITIONS, *angebot.zusaetzliche()]
    # SW-1/SW-2: ebenso die gespeicherte Reihenfolge beim Lesen und Fach, Stufe, Schlagworte im Baum.
    katalog = [angebot.fuer_muster(t) for t in (
        lesend if not schreiben_erlaubt() else [*lesend, *CURATION_TOOL_DEFINITIONS])]
    aus = verborgene_werkzeuge()
    # Paket 11 (E): auch Werkzeuge fremder MCP-Server, wenn ein Muster sie nennt (im Modus
    # ``read-only`` filtert ``erlaubt`` die nicht lesenden heraus, Review M2).
    # SW-3: ohne die Kuratier-Werkzeuge, die der bereitgestellte Server nicht führt.
    # Paket H: nie ein Werkzeug, das nur ein Ablauf-Schritt mit Freigabe rufen darf — auch wenn
    # ein Muster es beim Namen nennt.
    return [*(t for t in katalog if t["function"]["name"] not in aus
              and t["function"]["name"] not in NUR_IM_ABLAUF
              and angebot.gefuehrt(t["function"]["name"])),
            *fremdwerkzeuge.definitionen(),
            # Plan 2026-12-17, Teil B: unbekannte lesende des Hauptservers, wenn ein Muster sie
            # nennt — schreibende nie im Musterweg (dort gibt es keine eigene Rückfrage).
            *unbekannte_werkzeuge.definitionen(schreiben=False)]


def im_modus(tools: list[dict[str, Any]], tool_mode: str | None) -> list[dict[str, Any]]:
    """Nur, was der Modus der Einbettung erlaubt — im Modus ``read-only`` fremde Werkzeuge nur,
    wenn ihr Server sie als lesend auszeichnet (Review M2)."""
    if not tool_mode:
        return tools
    lesend = fremdwerkzeuge.lesende_namen()
    return [t for t in tools
            if erlaubt(t["function"]["name"], tool_mode, lesende_fremde=lesend)]


def wissensbereiche(tools: list[dict[str, Any]]) -> frozenset[str]:
    """Die Bereiche, die ``query_knowledge`` in diesem Zug anbietet (sein ``enum``).

    Paket 9 (V2, Review Paket 7): die Werkzeugschleife prüfte den Bereich nicht, den
    das Modell nannte — jeder Bereich der Datenbank war abfragbar. Ohne das Werkzeug
    im Angebot: keiner.
    """
    for t in tools:
        fn = t.get("function") or {}
        if fn.get("name") == "query_knowledge":
            bereich = ((fn.get("parameters") or {}).get("properties") or {}).get("area") or {}
            return frozenset(bereich.get("enum") or ())
    return frozenset()


def _pattern_curates(pattern_output: dict[str, Any]) -> bool:
    """Will dieses Muster den Bestand ÄNDERN — unabhängig davon, ob es darf?

    Absichtlich ohne Blick auf den Zugangsblock: gefragt ist die Absicht des
    Musters, nicht seine Erlaubnis. Beide Aufrufer brauchen sie so — der eine,
    um den Verlust zu melden, der andere, um den Medientyp-Strip zu übergehen.
    """
    return bool(set(pattern_output.get("tools") or ()) & CURATION_TOOLS)


def curation_blocked_by_mode(pattern_output: dict[str, Any]) -> bool:
    """Wollte das Muster kuratieren, ohne dass ein Zugangsblock hinterlegt ist? (E3)

    Genau dieser Fall geht sonst spurlos verloren: der Namensfilter oben lässt
    das Werkzeug einfach weg. Das Muster verspricht dann etwas, wovon der Rest
    des Zuges nichts weiß — der Prompt-Bauer fragt hier nach, um dem Modell die
    Wahrheit über seine Fähigkeiten mitzugeben.

    Nur der namentliche Zweig kann betroffen sein: die anderen bieten
    kuratierende Werkzeuge ohnehin nie an.
    """
    return _pattern_curates(pattern_output) and not schreiben_erlaubt()


def _select_active_tools(
    classification: dict[str, Any],
    pattern_output: dict[str, Any],
    available_rag_areas: list[str] | None,
    rag_config: dict[str, Any] | None,
    _cards_inline_mode: bool,
    _degradation_no_tools: bool,
    *,
    pattern_label: str = "",
    tool_mode: str | None = None,
    gesperrt: Collection[str] = (),
    ui_module: Collection[str] | None = None,
    sprache: str = "de",
    ohne_ablaeufe: bool = False,
    ablauf_ohne: str | None = None,
) -> tuple[list[dict], Any, bool, bool]:
    """Stellt die aktive Tool-Liste fuer ``generate_response`` zusammen
    (Phasen P10-P11: pattern.tools / tools=[] / mcp-Source / Fallback,
    medientyp-Strip, RAG-Gate + query_knowledge-Tool, select_top_cards
    (ENV-Gate), Degradation-Tool-Wipe, respond_to_user (Vorgabe, abschaltbar)).

    Parameter-Reihenfolge: classification, pattern_output,
    available_rag_areas, rag_config, _cards_inline_mode,
    _degradation_no_tools.

    ``pattern_label`` ist NEU (F-neu, 2026-08-10) und rein diagnostisch: die
    E3-Protokollwarnung wollte das Muster benennen und griff dafür auf
    ``pattern_output["id"]`` zu — den Schlüssel schreibt ``phase3_modulate``
    nicht, im Betrieb stand dort also immer „?". Schlüsselwort mit Vorgabe,
    damit kein Aufrufer angefasst werden muss; ohne ihn bleibt der Eintrag,
    was er war.

    ``tool_mode`` ist die Erlaubnis der Einbettung (``environment.tool_mode``,
    Paket 4 P4-1), dieselbe wie im Agent-Weg (``agent_tools``): ``read-only``
    nimmt dem Angebot alles Schreibende.

    ``gesperrt`` sind die Sperren der Sicherheit dieses Zugs: der Nachschub der
    Inhaltssuche beim Medientyp bringt kein gesperrtes Werkzeug zurück (Review
    Paket 9). Was ein Muster selbst nennt, bleibt im Angebot (ALT, T-19); den
    Aufruf weist die Schleife ab.

    ``ui_module`` sind die Module, die das Widget meldet (``environment.ui_module``, Paket
    U1-d2): ein Modul-Werkzeug, das das Muster nennt, kommt nur dann ins Angebot.

    Returns ``(active_tools, _pattern_sources_decl,
    _rag_allowed_for_pattern, _inline_qr_enabled)`` — die Tool-Liste plus
    die vom RAG-Prefetch-Gate bzw. Tool-Loop weitergelesenen Werte.
    """
    # Determine which tools to offer

    # In MCP-v2 there are no more Web-Crawler "info tools" — Plattform-/
    # Projekt-Themen werden ausschliesslich vom RAG-Kontext (query_knowledge)
    # abgedeckt. Daher leeres Set, das wir aber als Variable behalten,
    # damit die Set-Vereinigungen unten weiterhin funktionieren ohne
    # Sonderfaelle.
    INFO_TOOLS: set[str] = set()
    active_tools = []
    has_explicit_tools = "tools" in pattern_output
    has_mcp_source = pattern_output.get("sources") and "mcp" in pattern_output["sources"]

    if pattern_output.get("tools"):
        # Pattern defines specific tools → use those. Dazu die Skill-Brücke
        # (E-6): sie steht neben ``tools``, weil die Reflexions-Schleife jene
        # Liste als Pflicht liest — siehe ``domain/skill_bruecke``.
        tool_names = (set(pattern_output["tools"]) | INFO_TOOLS
                      | set(pattern_output.get(SKILL_ZUSATZ_KEY) or ()))
        active_tools = [t for t in _nameable_tools() if t["function"]["name"] in tool_names]
        # E3: der Verlust bekommt eine Stimme — für den, der ihn beheben kann.
        #
        # Seit Paket 7 (S4, P5-9) schreibt nur, wer persönlich angemeldet ist;
        # der Block der Anlage (MCP_AUTH_TOKEN) nur mit der Gastkonto-Erlaubnis
        # im Studio. Ohne Anmeldung hier zu landen ist damit der Normalfall und
        # keine Störung — INFO statt WARNING. Die Person bekommt die Anmelde-Chips
        # (``domain/auth_qr``); der Betreiber liest hier beide Stellschrauben.
        if not schreiben_erlaubt():
            _verloren = sorted(tool_names & CURATION_TOOLS)
            if _verloren:
                _logger.info(
                    "Muster %s verlangt kuratierende Werkzeuge %s, aber in diesem "
                    "Zug ist niemand persönlich angemeldet. Ohne Anmeldung schreibt "
                    "der Bot nur mit dem Block der Anlage (MCP_AUTH_TOKEN) und der "
                    "Studio-Erlaubnis „Gastkonto darf schreiben“ — sie werden dem "
                    "Modell nicht angeboten.",
                    pattern_label or "?",
                    _verloren,
                )
    elif has_explicit_tools and not pattern_output["tools"]:
        # Leere Werkzeugliste → KEINE Werkzeuge. Für 8 der 17 Muster (M01–M04,
        # M11, M13–M15) ist das richtig: sie verbieten Tool-Calls in ihren
        # eigenen Regeln.
        #
        # F-neu (2026-08-10): der ALT-Kommentar sprach hier von „Pattern
        # explicitly set tools=[]" — das tut kein einziges Muster. Sie kommen
        # durch WEGLASSEN hierher, weil ``phase3_modulate`` den Schlüssel
        # bedingungslos schreibt (``PatternDef.tools`` hat
        # ``default_factory=list``). Damit ist dieser Zweig der lebende und die
        # beiden darunter sind unerreichbar — siehe ``test_pattern_tool_naht``.
        active_tools = []
    elif has_mcp_source:
        # UNERREICHBAR über ``phase3_modulate`` (F-neu, 2026-08-10): der Zweig
        # darüber fängt jedes Muster ab, weil ``tools`` immer im Dict steht.
        # Gemessen an derselben Muster-Definition (``sources: [mcp]``, kein
        # ``tools``): über den Betriebspfad 0 Werkzeuge, als handgebautes Dict
        # 23. Bewusst NICHT gelöscht — er ist ALT-Verbatim und hält fest, was
        # gemeint war; ihn zu beleben wäre eine Produktentscheidung (jedes
        # Suchmuster bekäme schlagartig den ganzen Katalog).
        #
        # ``list(...)`` und NICHT die Modul-Globale selbst: weiter unten hängt
        # ``active_tools.append(...)`` Werkzeuge an, und eine Referenz hätte
        # damit in den Katalog geschrieben. Gemessen 2026-08-10 (E2): über fünf
        # Aufrufe wuchs er 22 → 27, das Modell bekam ``select_top_cards``
        # fünfmal angeboten — im Betrieb ein Eintrag pro Zug, unbegrenzt. Der
        # Rückgabewert ist unverändert; nur die Aliasierung entfällt. Damit ist
        # der ``simplify:``-Vermerk im Modulkopf eingelöst.
        active_tools = list(TOOL_DEFINITIONS)
    else:
        # Fallback: search + topic pages — ebenfalls UNERREICHBAR über
        # ``phase3_modulate`` (F-neu, 2026-08-10), aus demselben Grund wie der
        # Zweig darüber. Der Plan vermutete hier den Gegenteil-Fehler („neun
        # Muster bekommen still Such-Werkzeuge, darunter M15, das sie sich
        # selbst verbietet"); die Messung zeigt, dass kein Muster je hier
        # ankommt und M15 seine eigene Regel gar nicht verletzen kann.
        fallback_tools = {"search_wlo_collections", "search_wlo_topic_pages"} | INFO_TOOLS
        active_tools = [t for t in TOOL_DEFINITIONS if t["function"]["name"] in fallback_tools]

    # ── Route medientyp queries away from search_wlo_collections ──────
    # Sammlungen (collections) cannot be filtered by resourceType, so if the
    # classifier extracted a medientyp the only correct path is
    # search_wlo_content. Removing the collection tool here prevents the
    # LLM from "falling back" to collections when content search could
    # satisfy the filter — a pattern we saw it enter after empty
    # collection results.
    #
    # R2 (2026-08-11): NICHT bei einem Schreibauftrag. Die Begründung oben trägt
    # nur, solange der Medientyp ein SUCHFILTER ist. In „Pack das Arbeitsblatt in
    # meine Sammlung Optik" — der eigenen Trigger-Phrase von I09 — ist er der
    # Gegenstand, und ``search_wlo_collections`` sucht nicht Material, sondern
    # das Ziel der Änderung. Gemessen: M18 verlor es und konnte die Sammlung
    # nicht mehr über ihren Titel finden; es blieb ``browse_collection_tree``,
    # das eine nodeId oder einen Fachportal-Namen verlangt. Suchmuster (M06,
    # M09, M12) sind unberührt — sie nennen keine kuratierenden Werkzeuge.
    #
    # 2026-08-16: NICHT, wenn der Medientyp die Sammlung SELBST benennt. Die
    # Begründung oben („Sammlungen lassen sich nicht nach resourceType filtern,
    # also ist die Inhaltssuche der einzig richtige Weg") dreht sich dann um.
    # Live gemessen: „Suche mir Sammlungen zum Thema Optik" → medientyp
    # ='Sammlung' → alle drei Werkzeuge weg → Inhaltssuche mit
    # learningResourceType='Sammlung' → keine Sammlungskarte → keine Skill-Notiz
    # → kein Vorrang der freigegebenen Anleitungen.
    #
    # Paket 7 (2026-10-09): NICHT bei einem Erzeugungs-Muster (M10). „Erstelle ein
    # Arbeitsblatt" legt den Typ als ``medientyp`` ab; er ist dort das Format des
    # Ergebnisses, kein Suchfilter — und der Nachschub unten gab M10 eine Suche,
    # die es sich selbst verbietet (``TestKiErzeugungSuchtNicht``).
    _classif_entities_top = classification.get("entities", {}) or {}
    _medientyp = _classif_entities_top.get("medientyp")
    if (
        _medientyp
        and not medientyp_meint_sammlungen(_medientyp)
        and not _pattern_curates(pattern_output)
        and pattern_output.get("output_mode") != "generate"
    ):
        before = {t["function"]["name"] for t in active_tools}
        # Welle C.5+ (2026-05-22): zusätzlich ``search_wlo_topic_pages``
        # entfernen. Bei medientyp-Fokus will der User Einzelinhalte mit
        # konkretem Filter — Themenseiten-Vorschläge sind ähnlich
        # irreführend wie Sammlungs-Vorschläge (siehe User-Feedback:
        # „auf 'nur videos bitte' sollte der Bot KEINE Sammlungen oder
        # Themenseiten anzeigen oder im Prompt berücksichtigen").
        _strip_in_type_focus = {
            "search_wlo_collections",
            "search_wlo_topic_pages",
            # search_wlo_all ist ein Superset (content + collections +
            # topicPages) — bei Medientyp-Fokus würde es die eben entfernten
            # Sammlungen/Themenseiten wieder hereinholen. Deshalb ebenfalls
            # strippen; der gefilterte search_wlo_content bleibt der Pfad.
            "search_wlo_all",
        }
        active_tools = [
            t for t in active_tools
            if t["function"]["name"] not in _strip_in_type_focus
        ]
        removed = before - {t["function"]["name"] for t in active_tools}
        if removed:
            _logger.info(  # log-ok: Medientyp (Aufzählung) und Werkzeugnamen
                "medientyp=%r → removed %s from active_tools to force content search",
                _classif_entities_top.get("medientyp"), sorted(removed),
            )
        # Die gefilterte Inhaltssuche ersetzt, was gestrichen wurde — nur dann
        # (Paket 9, Review Paket 7 MINOR 34: M01, M03, M04, M11 und M15 haben keine
        # Werkzeuge und bekamen trotzdem eine Suche), und nur aus dem Katalog, den
        # ein Muster nennen darf (MAJOR 11: ein im Studio verborgenes Werkzeug kam
        # hier direkt aus ``TOOL_DEFINITIONS`` zurück).
        if removed and "search_wlo_content" not in gesperrt and not any(
                t["function"]["name"] == "search_wlo_content" for t in active_tools):
            ersatz = [t for t in _nameable_tools()
                      if t["function"]["name"] == "search_wlo_content"]
            if ersatz:
                active_tools.append(ersatz[0])
                _logger.info("medientyp set — added search_wlo_content to active_tools")

    # ── Pattern-Sources-Gate (Welle C.5+, 2026-05-22) ─────────────
    # Steht "rag" NICHT in den ``sources`` des Musters, ist die RAG-Pipeline
    # aus — weder Prefetch noch ``query_knowledge``-Tool. Ein Muster ohne
    # ``sources``-Angabe hat die Vorgabe ``["mcp"]`` (``PatternDef``), also
    # KEIN RAG; ``None`` kommt nur aus einer Muster-Ausgabe ohne den Schlüssel.
    # (Bis Paket 4 stand hier, solche Muster bekämen alles.)
    _pattern_sources_decl = pattern_output.get("sources")
    _rag_allowed_for_pattern = rag_erlaubt(pattern_output)
    # ── Add RAG knowledge areas as virtual tools ──────────────────
    if available_rag_areas and rag_config and _rag_allowed_for_pattern:
        area_descriptions = []
        for area in available_rag_areas:
            desc = rag_config.get(area, {}).get("description", f"Wissensbereich: {area}")
            area_descriptions.append(f"{area}: {desc}")

        knowledge_tool = {
            "type": "function",
            "function": {
                "name": "query_knowledge",
                "description": (
                    "PRIMAERE WISSENSQUELLE: Durchsuche die interne Wissensdatenbank. "
                    "Rufe dieses Tool ZUERST auf bevor du externe Such-Tools nutzt! "
                    "Nutze es bei Fragen zu: internem Wissen, Prozessen, Richtlinien, "
                    "Konzepten, Dokumenten, rechtlichen Themen, Qualitaetssicherung. "
                    "Verfuegbare Bereiche: "
                    + "; ".join(area_descriptions)
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "area": {
                            "type": "string",
                            "description": "Wissensbereich. Verfuegbar: " + ", ".join(available_rag_areas),
                            "enum": available_rag_areas,
                        },
                        "query": {
                            "type": "string",
                            "description": "Suchanfrage an die Wissensdatenbank",
                        },
                    },
                    "required": ["area", "query"],
                },
            },
        }
        active_tools = [knowledge_tool] + active_tools  # Knowledge first!

    # ── Curation-Tool: select_top_cards (immer verfügbar) ─────────────
    # Im Inline-Mode ist der Tool-Call obligatorisch — sonst weiß das
    # Backend nicht, welche IDs als Inline-Links gerendert werden sollen.
    # Im Kachel-Mode ist der Call optional, dient aber als Re-Rank-Hint
    # für Card-Pipeline v2: wenn das LLM eine thematisch sinnvolle
    # Reihenfolge der 5 besten Treffer angibt, übernimmt v2 die.
    # Wird das Tool nicht aufgerufen, wählt v2 deterministisch nach
    # Relevance-Score (Title/Keywords/Disciplines/Description-Match).
    if _cards_inline_mode:
        _select_description_lead = (
            "FINAL-SELECTION für Inline-Modus. RUFE DIESES TOOL NACH "
            "DEN SEARCH-TOOLS AUF. Wähle aus den eben gefundenen "
            "Treffern die passenden IDs aus, in der Reihenfolge in der sie dem "
            "User gezeigt werden sollen. Wenn du gar nichts gefunden "
            "hast, RUFE DIESES TOOL NICHT — antworte stattdessen mit "
            "einer Klärungsfrage.\n\n"
            "**Wenn etwas gefunden wurde, ist dieser Tool-Call "
            "obligatorisch.** Ohne diesen Call sieht der User keinen "
            "Link — nur deinen Text."
        )
    else:
        _select_description_lead = (
            "RE-RANK-HINT für Kachel-Modus. Optional aufrufbar, NACHDEM "
            "die Search-Tools Treffer geliefert haben. Wenn du eine "
            "thematisch sinnvolle Reihenfolge der passendsten Treffer "
            "hast (z.B. Sammlung zum Thema zuerst, dann passende Einzel-"
            "inhalte), übergib sie hier — das Backend ordnet die Kacheln "
            "dann genau in dieser Reihenfolge an. Wenn du keine Präferenz "
            "hast oder die Treffer ohnehin schon thematisch matchen, "
            "kannst du den Call weglassen — das Backend wählt dann "
            "deterministisch nach Relevance-Score (Title/Keywords/"
            "Disciplines-Match).\n\n"
            "**Nur sinnvoll, wenn echte Treffer da sind.** Bei "
            "Klärungs-Turn / leeren Tool-Results: nicht aufrufen."
        )
    select_cards_tool = {
        "type": "function",
        "function": {
            "name": "select_top_cards",
            "description": (
                _select_description_lead + "\n\n"
                "AUSWAHL-REGELN:\n"
                "1. **Nimm aus JEDER gefundenen Sorte die besten mit** "
                "(Themenseiten, Sammlungen, Einzelmaterialien) — das Backend "
                "kürzt danach pro Box selbst. Wurde eine Sammlung gefunden, "
                "die zur Frage passt, gehört sie in die Auswahl, sonst sieht "
                "der User sie nie. Auch 1, 2 oder 3 IDs sind OK, wenn wirklich "
                "nicht mehr Passendes da ist: lieber wenige gute als gar "
                "keine.\n"
                "2. **Typ-Priorität (DEFAULT)**: Themenseiten zuerst "
                "(geben Überblick), dann Sammlungen, dann Einzelinhalte. "
                "Themenseiten erkennst du an Tool-Result-Einträgen mit "
                "node_type='collection' UND nicht-leerem topic_pages-Array.\n"
                "3. **MIX**: Wenn nur 1 Themenseite oder 1 Sammlung "
                "perfekt passt, ergänze sie mit passenden Einzelinhalten "
                "(z.B. 1 Sammlung + 3 Einzelinhalte). 1 Sammlung + Mix von "
                "Einzelinhalten ist meist besser als nur 1 Sammlung alleine — "
                "aber immer ZUSÄTZLICH zur Sammlung, nie an ihrer Stelle.\n"
                "4. AUSNAHME (Typ-Fokus): Wenn der User explizit nach "
                "Material-Typ fragt (Video, Arbeitsblatt, Übung, Quiz, "
                "Audio, Präsentation, Interaktiv, Kurs) → bis zu 5 "
                "Einzelinhalte dieses Typs, KEINE Themenseiten/Sammlungen "
                "dazwischen.\n"
                "5. Klar Unpassendes (falsches Fach, falsche Klassenstufe) "
                "weglassen. Thematisch verwandte Treffer sind erlaubt.\n\n"
                "Die IDs sind die ``node_id``-Werte aus den search-Tool-"
                "Ergebnissen — exakt im UUID-Format wie geliefert."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "card_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "node_ids in Anzeige-Reihenfolge. Erste ID "
                            "wird oben angezeigt."
                        ),
                        "minItems": 1,
                        # Harte Obergrenze, NICHT das Budget: wie viele Karten
                        # am Ende stehen, entscheiden die Studio-Gruppen im
                        # Backend (``max_selectable_cards``). Hier stand bis
                        # 2026-08-14 eine 5 — sie machte den neuen, groesseren
                        # Deckel unerreichbar, wo der Anbieter das Schema
                        # durchsetzt.
                        "maxItems": MAX_SELECTABLE_CARDS,
                    },
                    "reasoning": {
                        "type": "string",
                        "description": (
                            "1 Satz: warum diese Auswahl in dieser "
                            "Reihenfolge — landet im Debug-Log."
                        ),
                    },
                },
                "required": ["card_ids"],
            },
        },
    }
    # Perf-Schalter: select_top_cards ist im Kachel-Modus nur ein OPTIONALER
    # Re-Rank-Hint (sonst wählt das Backend deterministisch nach MCP-Ranking).
    # Mit CHAT_DISABLE_SELECT_TOP_CARDS=1 lässt sich dieser zusätzliche
    # LLM-Tool-Turn abschalten → ~1 Round-Trip/Such-Turn schneller (zum
    # Messen/Tunen). Default: an (Verhalten unverändert). Nie im Rückfrage-
    # Muster (``output_mode: clarify``, M03): dort gibt es keine Treffer
    # auszuwählen — das Modell nahm sonst die Seitenkontext-Sammlung als Karte
    # und zahlte eine ganze Runde dafür (~5 s, Plan 2026-09-30, T6).
    if pattern_output.get("output_mode") == "clarify":
        _logger.debug("select_top_cards: Rückfrage-Muster — keine Treffer auszuwählen")
    elif (os.getenv("CHAT_DISABLE_SELECT_TOP_CARDS") or "").strip() not in ("1", "true", "True"):
        active_tools.append(select_cards_tool)
    else:
        _logger.info(
            "select_top_cards via CHAT_DISABLE_SELECT_TOP_CARDS deaktiviert — "
            "Backend nutzt deterministische Karten-Auswahl (MCP-Ranking)."
        )

    # ── Ergebnis-Dokument: ui_inhaltsrahmen (immer verfügbar, D3) ───────
    # Neben ``select_top_cards`` und aus demselben Grund unbedingt: ein
    # Arbeitsergebnis kann in JEDEM Muster entstehen — auch in einem mit
    # ``tools: []``, denn gerade die (M04, M11) erzeugen ihren Inhalt aus dem
    # Modell. Die Box hing bis 2026-08-17 an einer Vermutung über den
    # Antworttext (Muster ∈ {M09,M10,M11}, ≥200 Zeichen, ein H1); live
    # gemessen fiel ein fertiger Verlaufsplan weg, weil das Modell ihn als
    # Zusammenfassung ohne Überschrift formuliert hatte.
    #
    # VOR dem Degradations-Wipe und damit von ihm erfasst — anders als
    # ``respond_to_user`` unten: fehlt ein Pflicht-Slot, stellt der Zug die
    # Rückfrage, und ein Ergebnis, das zu liefern wäre, gibt es dann nicht.
    # Aus demselben Grund nicht im Rückfrage-Muster (``output_mode: clarify``,
    # M03): der Zug fragt nach, was fehlt. Stand das Werkzeug im Angebot, legte
    # das Modell die Rückfrage selbst in die Box (live 2026-09-30).
    # Plan 2026-12-11 (W1): im Studio abgeschaltet — dann kommt das Ergebnis als Text.
    if (pattern_output.get("output_mode") != "clarify"
            and "ui_inhaltsrahmen" not in betriebsschalter.eingebaute_aus()):
        active_tools.append(dokument_werkzeug())

    # ── Abläufe als Werkzeuge (Paket AS-5b, A5-6) ───────────────────────────
    # Vor den UI-Modulen (Plan 2026-11-11, TW-3; Review TW-3, Befund 6): ein passender Ablauf
    # geht vor.
    # Nur, was das Muster in ``tools:`` nennt UND vorschlagbar ist (aktiv, Auslöser ``agent``,
    # Voraussetzungen erfüllt) — dieselben Werkzeuge wie im Agent-Modus. Vor dem
    # Degradations-Wipe: fehlt ein Pflicht-Slot, verlangt der Prompt reinen Text.
    # Nicht, wo kein Knopf erscheinen kann: ``ohne_ablaeufe`` (Chips des Gastgebers, ein
    # laufender KI-Schritt — Review AS-5b, Befund 4; Querschnitt AS-5, Befund 2) oder ein Muster
    # ohne Schnellantworten (``quick_replies_mode: none``).
    genannt = set(pattern_output.get(ABLAUF_MUSTER_KEY) or ())
    if (genannt and not ohne_ablaeufe
            and _qr_policy(pattern_output.get("id") or "")[0] != "none"):
        active_tools.extend(ablauf_vorschlag.werkzeuge(sprache, nur=genannt, tool_mode=tool_mode,
                                                       ohne=ablauf_ohne))

    # ── UI-Module als Werkzeuge (Paket U1-d2, U-F4) ─────────────────────
    # Nur, was das Muster in ``tools:`` nennt (``phase3_modulate`` legt es unter
    # ``ui_werkzeuge`` ab) UND das Widget meldet (``environment.ui_module``) — dieselbe Regel
    # wie im Agent-Modus. Auch im Rückfrage-Muster: eine Auswahl ist dort die Rückfrage selbst.
    # Vor dem Degradations-Wipe: fehlt ein Pflicht-Slot, verlangt der Prompt reinen Text.
    # Module mit Datenquelle (U1-e) nur, wenn ihr Werkzeug in diesem Zug verfügbar ist —
    # Studio-Schalter, Sperren der Sicherheit, Modus der Einbettung; das Muster muss das
    # Werkzeug selbst nicht nennen (es ruft nur das Backend).
    if ui_module:
        active_tools.extend(modul_werkzeuge(
            set(pattern_output.get(UI_WERKZEUGE_KEY) or ()) & set(ui_module),
            verfuegbar=angebotene_mcp_werkzeuge(allow_curation=False,
                                                blocked_tools=list(gesperrt),
                                                tool_mode=tool_mode),
            # U1-f: nur aktive Module; „für den Agenten“ gilt hier nicht (U-F4, Muster-Wahl).
            fuer="muster"))

    # Degradation (Pflicht-Slot fehlt): Tool-Liste wirklich leeren statt nur
    # per Prompt-Regel zu bitten — gegen einen Pattern-Body mit
    # "Pflicht-Pipeline: rufe search_*" verliert die Regel sonst, und
    # force_tool_use koennte die Suche sogar erzwingen. Nur respond_to_user
    # (unten) bleibt als Antwortkanal erlaubt.
    if _degradation_no_tools and active_tools:
        _logger.info(
            "degradation: %d aktive Tools entfernt (fehlende Slots: %s) — "
            "Bot stellt zuerst die Rueckfrage",
            len(active_tools),
            pattern_output.get("missing_slots"),
        )
        active_tools = []

    # Schnellantworten im Antwort-Aufruf (``respond_to_user``) — Vorgabe seit
    # 2026-09-30, abschaltbar (``CHAT_INLINE_QUICK_REPLIES=0``). Muster ohne
    # Schnellantworten (Krise, Bedrohung) bekommen das Werkzeug nicht; Anzahl
    # und Zeichengrenze kommen aus der Konfiguration (``domain/antwort_werkzeug``).
    # Nach der Degradation-Leerung angehängt: es bleibt der Antwortkanal.
    _inline_anzahl = inline_anzahl(pattern_output)
    _inline_qr_enabled = _inline_anzahl > 0
    if _inline_qr_enabled:
        active_tools = active_tools + [antwort_werkzeug(_inline_anzahl, _max_chars())]
    if tool_mode:
        active_tools = im_modus(active_tools, tool_mode)
    return active_tools, _pattern_sources_decl, _rag_allowed_for_pattern, _inline_qr_enabled
