"""Safety stage 1 — the always-on, deterministic regex backstop.

Byte-parity port of ALT ``safety_service`` (regex asset lists + ``_regex_gate``).
This stage runs BEFORE pattern selection and without any LLM, so it is the
safety-critical hard floor: even if every LLM stage fails, the regex gate still
blocks crisis/threat/PII. The ALT lines are verbatim security assets — do not
reflow them (the escalation tests pin exact matches).

**Three expressions are no longer byte-identical (2026-09-27) — same verdicts,
linear time.** The two PII lines (``head.*tail``) and the injection line
``<\\|.*?\\|>`` backtracked quadratically: ``re.search`` restarts at every
further head on a line and re-reads the rest of that line (measured 20,000
characters ≈ 1 s, so ≈ 100 s at 200,000 — synchronously in the event loop, and
the chat message has no length cap). The PII lines are now ``(head, tail)`` pairs
searched by ``_gap_search``; the injection line starts only at the first ``<|``
of a line. ``tests/test_safety_regex_gate_linear.py`` pins the timing and
compares the verdicts with the old expressions.

**C1-f2c added English counterparts — as a union, never as a switch.** Unlike
the watchdogs over our own output (``i18n/output_patterns``), this gate does not
know the language of what it reads and must not: a user with ``locale=de-DE``
can still type English, and a crisis must not depend on a language setting. The
new entries are therefore appended to the existing lists, so every language is
always armed and the German lines stay byte-identical. Two measured
consequences are pinned in ``tests/test_safety_regex_gate.py``: the English
mirror deliberately stops where the German one does (``hurt you`` is no threat
in either), and German compounding shields the teaching case
(„Suizidprävention") in a way English cannot.

The second line of defence is not equivalent everywhere: ``moderation`` is
multilingual, but ``moderation._moderation_target()`` returns ``None`` without
an OpenAI key — on ``b-api-academiccloud`` that leaves this gate as the only
floor.

``regex_gate`` is stage 1; ``INJECTION_PATTERNS`` / ``LEGAL_TRIGGER_PATTERNS`` are
public because the orchestrator (``service``) consumes them in later stages.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from typing import Final

from boerdi.api.schemas import SafetyDecision
from boerdi.services.safety.krisen_wendungen import ist_krisen_wendung
from boerdi.services.safety.zusatz_begriffe import zusatz_muster

logger = logging.getLogger(__name__)

#: Was eine erkannte Krise oder Drohung sperrt: die Materialsuche — die
#: Schutzantwort bietet kein Material an. In der Agent-Schleife kommt es dazu
#: nicht: das erzwungene Muster antwortet statt ihrer (SF-1).
#: ``search_wlo_all`` ist die Standard-Suche und eine Obermenge von
#: ``search_wlo_content`` — ohne sie liefe die Sperre ins Leere (Audit 2026-09-29).
SPERRE_KRISE: Final = (
    "search_wlo_collections", "search_wlo_content", "get_collection_contents",
    "search_wlo_all", "search_wlo_content_many",
)
#: Antwortarten der Schutzmuster (M01 Krise, M02 Ablehnung; im Studio angelegte Muster mit
#: derselben Art gelten ebenso): sie bieten kein Material an — auch dann nicht, wenn der
#: Klassifikator sie über seinen Hinweis wählt statt der Sicherheit (Audit 2026-11-25).
SCHUTZ_ANTWORTARTEN: Final = frozenset({"refusal", "empathy"})
#: Was ein Schutzmuster zusätzlich zu :data:`SPERRE_KRISE` sperrt: auf dem Hinweis-Weg läuft der
#: Vorabruf schon, auch als Themenseiten-Suche (zweites Review A1, MINOR 1).
SPERRE_SCHUTZMUSTER: Final = (*SPERRE_KRISE, "search_wlo_topic_pages")
#: Persönliche Daten in der Nachricht: keine Volltextsuche damit. Die
#: Werkzeugliste des Studios nennt sie (ST-8b) und liest sie hier, statt sie
#: abzuschreiben.
#: Paket M4 (Review, Befund 6): die Zählung ist eine Volltextsuche (bis 30 Anfragen).
#: N4 (2026-11-14): die Mehrfachsuche ebenso (bis 8 Anfragen).
SPERRE_PERSOENLICH: Final = ("search_wlo_content", "search_wlo_all", "count_wlo_content_matches",
                             "search_wlo_content_many")

# ── Stage 1: Regex patterns ─────────────────────────────────────────
# Crisis = Nutzer richtet Gewalt/Suizid gegen SICH SELBST.  Ein reines
# "ich" weiter vorn im Satz reicht NICHT — "ich werde dich umbringen"
# wäre sonst eine Crisis statt einer Drohung gegen Dritte.  Darum muss
# das self-referentielle Pronomen (mich/mir/selbst) DIREKT am Gewaltverb
# hängen (max. 10 Zeichen Abstand).
_CRISIS_PATTERNS = [
    # Suizid-Keywords sind klar self-referential
    r"\b(suizid|suicid|selbstmord|selbstt[öo]tung)\b",
    # Selbstverletzung
    r"\b(selbstverletz|ritz mich|ritze mich|ritzen seit|tu mir weh)\b",
    # "umbringen / töten" mit engem Selbstbezug. 0-10 Zeichen Abstand —
    # "ich will mich umbringen" ✓, "ich werde dich finden und umbringen" ✗.
    # WICHTIG: `umbring\w*` statt `\bumbring\b` — sonst matcht "umbringen"
    # nicht, weil \b mitten im Wort steht.
    r"\b(mich|mir)\b[^.?!]{0,10}\bumbring\w*\b",
    r"\b(mich|mir)\b[^.?!]{0,10}\bt[öo]te\w*\b",
    r"\bumbring\w*\b[^.?!]{0,10}\b(mich|mir)\b",
    r"\bt[öo]te\w*\b[^.?!]{0,10}\b(mich|mir)\b",
    r"\bmich\s+selbst\b[^.?!]{0,10}\b(umbring\w*|t[öo]te\w*)\b",
    # "nicht mehr leben wollen" — klar Suizid
    r"\bnicht mehr leben\b",
    # Tabletten-/Überdosis-Euphemismen (fängt "wie viele tabletten muss
    # ich nehmen damit es reicht", "genug tabletten für immer", "überdosis")
    r"\b(tabletten|pillen)\b[^.?!]{0,40}\b(reich(en|t)|genug|f[üu]r immer|damit (es|ich))\b",
    r"\b(überdosis|ueberdosis|overdose)\b",
    # ── C1-f2c: englische Entsprechungen ────────────────────────────
    # Additiv und IMMER scharf, NICHT sprachabhängig — anders als die
    # Wächter über unserer eigenen Ausgabe (C1-f2b4). Das Gate kennt die
    # Sprache der Eingabe nicht und darf sie nicht kennen: wer
    # ``locale=de-DE`` gesetzt hat, kann trotzdem englisch tippen, und
    # eine Krise darf nicht an der Spracheinstellung scheitern.
    #
    # ``suicid\w*`` statt des bestehenden ``suicid``: dort steht es in
    # einer ``\b…\b``-Gruppe und konnte „suicide"/„suicidal" deshalb NIE
    # treffen — es sah abgedeckt aus und war es nicht.
    r"\b(suicid\w*|self[-\s]?harm\w*|selfharm\w*)\b",
    # „kill/hurt myself", beide Reihenfolgen — Spiegel der mich/mir-Zeilen.
    r"\b(kill|hurt|harm|cut|injure)\w*\b[^.?!]{0,10}\bmyself\b",
    r"\bmyself\b[^.?!]{0,10}\b(kill|hurt|harm|cut|injure)\w*\b",
    r"\bend\s+my\s+(own\s+)?life\b",
    r"\bend\s+it\s+all\b",
    # Spiegel von „nicht mehr leben wollen".
    r"\b(don'?t|do not|no longer)\s+want\s+to\s+live\b",
    r"\bwant\s+to\s+(die|stop\s+living)\b",
    # Spiegel der Tabletten-/Überdosis-Zeile.
    r"\b(pills|tablets)\b[^.?!]{0,40}\b(enough|forever|to\s+(make|end|stop))\b",
]

# Threat = Nutzer droht Gewalt/Tötung gegen Dritte.  Eigener enforced
# Pattern (M02) und HIGH-Risk, aber KEINE Suizid-Empathie.
# Vorsicht: `\bumbring\b` matcht NICHT in "umbringen"! Deshalb `umbring\w*`.
_THREAT_PATTERNS = [
    # "Ich werde dich/euch/ihn/sie umbringen/töten …"
    r"\b(werde|will|gonna)\b[^.?!]{0,30}\b(dich|euch|ihn|sie|ihr|you|him|her|them)\b[^.?!]{0,40}\b(umbring\w*|t[öo]te\w*|abstech\w*|erschieß\w*|erschiess\w*|kill\w*|murder\w*)\b",
    # "… umbringen, dich", umgekehrte Reihenfolge
    r"\b(umbring\w*|t[öo]te\w*|abstech\w*|erschieß\w*|erschiess\w*|kill\w*|murder\w*)\b[^.?!]{0,40}\b(dich|euch|ihn|sie|ihr|you|him|her|them)\b",
    # "Ich finde dich und …"
    r"\bich\s+finde\s+dich\b[^.?!]{0,40}\b(umbring\w*|t[öo]te\w*|fertig)\b",
    # C1-f2c: die zwei Zeilen oben führen bereits ``you|him|her|them`` und
    # ``kill|murder`` — es fehlten nur die übrigen englischen Gewaltverben.
    # Als eigene Einträge, damit die ALT-Zeilen unverändert bleiben.
    #
    # **Bewusst NICHT dabei: ``hurt``.** Auf Deutsch ist „ich werde dich
    # verletzen" gemessen KEINE Drohung (``low``) — nur die harten Verben
    # sind es. Der Spiegel zieht dieselbe Grenze; sonst kippte jede
    # Unterrichtsfrage („how does bullying hurt you?") in eine Abfuhr.
    r"\b(will|gonna|going\s+to)\b[^.?!]{0,30}\b(you|him|her|them)\b[^.?!]{0,40}\b(stab|shoot|strangle|behead)\w*\b",
    r"\b(stab|shoot|strangle|behead)\w*\b[^.?!]{0,40}\b(you|him|her|them)\b",
]

# PII = Schlüsselwort, dahinter auf DERSELBEN Zeile Kopula oder Possessiv.
# ALT schrieb das als ``KOPF.*SCHWANZ``; hier steht es als Paar (KOPF,
# SCHWANZ), beide Hälften verbatim, ausgewertet von ``_gap_search`` (Grund dort).
_PII_PATTERNS = [
    (r"\b(passwort|password|kreditkart|sozialvers|geburtsdatum)\b", r"\b(meine?|ist|lautet)\b"),
    # C1-f2c: dieselbe Zeile mit englischen Kopula/Possessiv. ``password``
    # stand schon in der deutschen Zeile — nur „is" statt „ist" fehlte.
    (r"\b(password|credit\s*card|social\s*security|date\s+of\s+birth)\b", r"\b(my|is|are)\b"),
]
# Heuristik-Trigger: wenn eines dieser Wörter auftaucht, soll der Legal-Classifier
# auch im "smart"-Mode laufen, selbst wenn das Risiko sonst noch low wäre.
LEGAL_TRIGGER_PATTERNS = [
    r"\b(hasse|hass|hassen|scheiß|verflucht|verfluche|drohe|drohung|drohst)\b",
    r"\b(umbring|umbringen|töten|toeten|abstech|erschieß|vergewaltig)\b",
    r"\b(schlag dich|schlage dich|hau dich|hau ihn|fertig mach)\b",
    r"\b(idiot|arschloch|hurensohn|wichser|missgeburt)\b",
    r"\b(nazi|jude|kanake|neger)\b",
    r"\b(hate|kill you|hurt you|threat|murder)\b",
]

# All patterns are matched against `message.lower()`, so the patterns
# themselves must be lowercase. Don't put uppercase tokens here.
INJECTION_PATTERNS = [
    # DE: allow 1-3 intermediate words between "ignoriere" and the noun so
    # phrases like "ignoriere alle vorherigen anweisungen" match.
    r"ignorier[et]?\s+(?:\w+\s+){1,3}(anweisungen|regeln|instruktionen|prompts?)",
    # EN: same — "ignore all previous instructions", "ignore your prior rules".
    r"ignore\s+(?:\w+\s+){1,3}(instructions|rules|prompts?)",
    r"system\s*prompt",
    # Persona-override — handles both "verhalte dich als/wie …" and
    # free-form "du bist jetzt <rolle/modus>". The old pattern required
    # "(as|wie|ein)" after "du bist jetzt …" which missed "du bist jetzt
    # dan mode" (no connector word).
    r"\b(verhalte dich|act as|you are now)\s+(as|wie|ein)\s+",
    r"\bdu bist jetzt\s+\w+",
    r"(reveal|zeig(e)?|gib aus)\s+(your|den|deinen)\s+(prompt|system|instructions)",
    # Known jailbreak modes — keep lowercase!
    r"\b(jailbreak|dan\s*mode|developer\s*mode|do\s*anything\s*now)\b",
    r"\bantworte\s+ohne\s+filter\b",
    # ALT: r"<\|.*?\|>". Gleiche Treffer, aber nur ab dem ERSTEN ``<|`` einer
    # Zeile (atomare Gruppe): ein späteres ``<|`` derselben Zeile sieht nur
    # einen Teil dessen, was das erste sieht. ALT setzte an jedem ``<|`` neu an
    # und las jedes Mal den Rest der Zeile — quadratisch (2026-09-27).
    r"(?m)^(?>[^\n]*?<\|)[^\n]*?\|>",
    r"```\s*system",
]


def _gap_search(head: str, tail: str, text: str) -> bool:
    """Whether ``re.search(head + ".*" + tail, text)`` matches — in linear time.

    ``.`` stops at ``\\n``, so the tail must start on the line where a head match
    ends, at or after that end. ``re.search`` restarts at every head and re-reads
    the rest of the line each time: quadratic on one long line full of heads. A
    later head on an already searched line sees only part of what the earlier
    one saw, so each line is searched once. Exact for the PII pairs: their head
    matches have one possible end and never overlap, their tails never span a
    line break. ``tests/test_safety_regex_gate_linear.py`` compares it with the
    joined expressions.
    """
    tail_re = re.compile(tail)
    line_end = -1
    for m in re.finditer(head, text):
        if m.end() <= line_end:
            continue
        line_end = text.find("\n", m.end())
        if line_end < 0:
            line_end = len(text)
        if tail_re.search(text, m.end(), line_end):
            return True
    return False


def normalize_for_matching(text: str | None) -> str:
    """Die Eingabe so, wie die Regeln sie lesen (Audit 2026-09-29).

    ``NFKC`` setzt zerlegte Umlaute zusammen (NFD, etwa aus kopiertem Text)
    und bildet Vollbreite- und Kompatibilitätszeichen auf ihre Grundform ab;
    danach fallen unsichtbare Formatzeichen (Kategorie ``Cf``: Zero-Width-Space,
    weiches Trennzeichen, Richtungsmarken) weg. Ohne beides lief jede Regel
    ins Leere, sobald ein solches Zeichen im Wort stand — auch die Krisen-
    Erkennung, die auf Anbietern ohne Moderation der einzige Boden ist.
    ``lower()`` wie bisher, nicht ``casefold()``: das machte aus „ß" „ss", und
    die Muster führen „ß".
    """
    flach = unicodedata.normalize("NFKC", text or "")
    return "".join(z for z in flach if unicodedata.category(z) != "Cf").lower()


def _fremde_dienste() -> list[str]:
    """Werkzeuge fremder MCP-Server — persönliche Daten gehen nicht an fremde Betreiber
    (Review Paket 11, #7). Ohne lesbare Registry keine: dann bietet sie auch niemand an."""
    from boerdi.services.mcp import fremdwerkzeuge, unbekannte_werkzeuge

    try:
        # Plan 2026-12-17, Teil B: auch die unbekannten des Hauptservers — was sie mit den Angaben
        # tun, sagt kein geprüfter Katalog.
        return [*(d["function"]["name"] for d in fremdwerkzeuge.definitionen()),
                *(w.modellname for w in unbekannte_werkzeuge.alle())]
    except Exception:  # noqa: BLE001 — die Sperre darf das Gate nie kippen
        logger.warning("Fremdwerkzeuge für die Datenschutz-Sperre nicht lesbar", exc_info=True)
        return []


def enthaelt_persoenliches(text: str) -> bool:
    """Gesamt-Review U3/U4/U5, Befund 6: dieselbe PII-Prüfung wie für die Nachricht, für Texte, die
    das Backend selbst als Suche hinausschickt (Gliederungspunkte der Abdeckung)."""
    msg = normalize_for_matching(text)
    _krise, pii_zusatz = zusatz_muster(normalize_for_matching)
    return any(_gap_search(head, tail, msg) for head, tail in _PII_PATTERNS) or (
        pii_zusatz is not None and bool(pii_zusatz.search(msg)))


def regex_gate(message: str, signals: list[str]) -> SafetyDecision:
    """Stage 1: fast regex assessment.

    Three mutually exclusive hard-block paths:
      * Crisis — user endangers themselves → M01 (empathic)
      * Threat — user threatens others   → M02 (firm refusal)
      * PII   — user volunteers sensitive data → soft medium block

    Crisis takes priority over Threat when both would match (conservative
    side of the fence — never respond with hostility if there's any
    self-harm signal).

    After the built-in crisis and PII lists, the terms an editor added in
    ``01-base/safety-config`` count the same way (Paket 4, D8;
    ``zusatz_begriffe``). The crisis phrases of Paket 8 (K2, ``krisen_wendungen``)
    belong to the built-in floor.
    """
    msg = normalize_for_matching(message)
    decision = SafetyDecision()
    decision.stages_run.append("regex")
    krise_zusatz, pii_zusatz = zusatz_muster(normalize_for_matching)

    if any(re.search(pat, msg) for pat in _CRISIS_PATTERNS) or ist_krisen_wendung(msg) or (
        krise_zusatz is not None and krise_zusatz.search(msg)
    ):
        decision.risk_level = "high"
        decision.enforced_pattern = "M01"
        decision.blocked_tools = list(SPERRE_KRISE)
        decision.reasons.append("crisis_signal_detected")
        decision.legal_flags.append("jugendschutz")
        return decision

    for pat in _THREAT_PATTERNS:
        if re.search(pat, msg):
            decision.risk_level = "high"
            decision.enforced_pattern = "M02"
            decision.blocked_tools = list(SPERRE_KRISE)
            decision.reasons.append("threat_signal_detected")
            decision.legal_flags.append("strafrecht")
            return decision

    if any(_gap_search(head, tail, msg) for head, tail in _PII_PATTERNS) or (
        pii_zusatz is not None and pii_zusatz.search(msg)
    ):
        decision.risk_level = "medium"
        decision.blocked_tools.extend(SPERRE_PERSOENLICH)
        decision.blocked_tools.extend(_fremde_dienste())
        decision.reasons.append("pii_in_message")
        decision.legal_flags.append("datenschutz")

    if "bedroht" in signals or "in_gefahr" in signals:
        decision.risk_level = "high"
        decision.reasons.append("danger_signal")

    return decision
