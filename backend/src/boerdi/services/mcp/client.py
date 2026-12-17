"""MCP-Client-Kern: ``call_mcp_tool`` verdrahtet die 5-1-Bausteine.

Port aus ALT ``app/services/mcp_client.py`` — dort war das Modul zusätzlich eine
Re-Export-Fassade über tool_defs/transport/tool_cache/arg_resolvers/parsers. Im
NEU-Baum importieren Konsumenten direkt aus den Leaf-Modulen (spec §4), sodass
hier nur der EIGEN-Code des Clients verbleibt:

* ``call_mcp_tool`` — die Orchestrierung: Server-URL-Lookup → ``validate_tool_args``
  → ``TOOL_PREPROCESSORS``-Pipeline → outputFormat-json-Injektion → Cache-Lookup
  (Blocklist/Meta-Re-Emit) → ``transport.call_tool`` → Fehler→Retry-once (nur
  ohne Antwort, nie nach einer Ablehnung) → ``_queryMeta``-Extraktion →
  ``get_subject_portals``-Kompaktierung → cache_set.
* ``_query_metas`` (ContextVar) + ``reset_query_metas`` + ``get_query_metas`` —
  Per-Request-Akkumulator der ``_queryMeta``-Blöcke (die Route/SSE-Schicht liest
  + leert ihn pro Turn). Wie ``_request_hints`` in arg_resolvers per-Task-scoped.
* ``_compact_subject_portals`` — schlankt das bulkige get_subject_portals-Envelope.
* ``_get_server_url_for_tool`` — Tool→Server-URL über die Studio-MCP-Registry.

Bewusste Abweichungen ggü. ALT (dokumentiert, funktional äquivalent):
* **Transport-Seam.** ALTs ``_ensure_initialized_with_session`` + ``_json_rpc(
  "tools/call", {"name","arguments"}, url=)`` werden durch ``transport.call_tool(
  tool_name, arguments, url=)`` ersetzt (5-1b). Das Result-Dict hat exakt die
  ALT-``_json_rpc``-Form (``{"result": {"content": […]}}`` / ``{"error": …}``),
  daher portiert der Extraktions-/Cache-Rumpf nahezu verbatim.
* **Retry ohne Session-Reset.** ALT nullte vor dem Retry den Per-URL-Session-Slot;
  der SDK-Transport öffnet ohnehin pro Call eine frische Session, sodass der Retry
  ein simpler Zweit-Call ist (kein modul-globaler Session-State — Regel 3).
* **Weggelassen:** der PEP-562-``__getattr__``-Shim (``_session_id``/``_initialized``)
  und der ``resolve_discipline_labels``-No-op — beides ALT-Altlasten für Legacy-
  Importer ohne NEU-Konsument (MCP-v2 liefert saubere Labels; kein Session-State).
"""

from __future__ import annotations

import asyncio
import contextvars as _ctxvars
import json
import logging
import re
import time as _time
from dataclasses import dataclass
from typing import Any, Final

from boerdi.domain.fremdwerkzeug import ist_fremd
from boerdi.domain.mcp_herkunft import anzeige_adresse
from boerdi.domain.mcp_unvollstaendig import ist_unvollstaendig
from boerdi.domain.prepared_write import PreparedWrite, read_prepared_write
from boerdi.domain.unbekanntes_werkzeug import (
    EIGENE_VORSCHAU_KOPF,
    ist_schluesselname,
    ist_unbekannt,
)
from boerdi.domain.werkzeug_freigabe import uebernommen
from boerdi.domain.write_anzeige import ziel_zeile
from boerdi.domain.write_confirm import (
    CONFIRM_TOKEN_FIELD,
    SCHLUESSEL_FELDER,
    change_fingerprint,
    is_confirmable,
    ohne_schluessel_tief,
)
from boerdi.obs.drossel import gedrosselt
from boerdi.obs.log_inhalt import ereignis, filterwerte
from boerdi.services import probe
from boerdi.services.mcp import (
    angebot,
    anmeldung,
    auth,
    eigene_loeschung,
    fremdwerkzeuge,
    suche_mehrfach,
    transport,
    unbekannte_werkzeuge,
    wiederholung,
)
from boerdi.services.mcp.arg_resolvers import TOOL_PREPROCESSORS
from boerdi.services.mcp.listen_argumente import braucht_umformung, mit_listen
from boerdi.services.mcp.tool_args import (
    _JSON_CAPABLE_TOOLS,
    validate_tool_args,
)
from boerdi.services.mcp.tool_cache import (
    _TOOL_CACHE,
    _TOOL_META_CACHE,
    _cache_get,
    _cache_key,
    _cache_set,
    cache_gesperrt,
    darf_cachen,
)
from boerdi.services.zugakte import aktuelle_zugakte
from boerdi.settings import get_settings

logger = logging.getLogger(__name__)

#: Paket 19 (N-15): eine Zeile „Wiederholung gescheitert“ je Server und Minute.
_WIEDERHOLUNG_ABSTAND_S = 60.0


# Wie ein Fehlschlag aussieht — und warum das eine Zeichenkette ist.
#
# ``call_mcp_tool`` gibt IMMER einen String zurück, auch im Fehlerfall: das
# Modell sieht ihn als gewöhnliches Werkzeug-Ergebnis und kann ihn einordnen.
# ``transport.call_tool`` fängt dafür jede Ausnahme ab (auch Zeitüberschreitung
# und „Server weg") und macht ein Fehler-Dict daraus — geworfen wird hier also
# praktisch nie.
#
# Für jeden Aufrufer, der KEIN Modell dahinter hat, ist das eine Falle: ein
# Fehlschlag sieht aus wie ein Ergebnis. Vier Stellen prüften den Präfix bis
# 2026-08-15 mit einer eigenen Kopie des Literals, eine fünfte (die
# Schreib-Abnahme) vergass es und meldete Fehlschläge als Vollzug. Deshalb
# steht die Frage jetzt beim Erzeuger, nicht bei den Lesern.
_MCP_ERROR_PREFIX = "MCP error"


@dataclass(frozen=True)
class McpAntwort:
    """Ein Werkzeugaufruf mit allem, was ein deterministischer Aufrufer braucht (Paket M1, Plan
    2026-11-07): der Text wie bei :func:`call_mcp_tool`, die Art wie bei
    :func:`call_mcp_tool_status`, dazu aus dem Antwortvertrag des Servers der Fehlercode
    (``structuredContent.error.code``) samt Zusatzfeldern (``outcomeOpen``, ``reasons``,
    ``existing`` …) und der strukturierte Teil eines Erfolgs. Aus dem Cache: ohne
    strukturierten Teil (der Cache hält nur Text)."""

    text: str
    art: str = ""
    code: str | None = None
    fehler: dict[str, Any] | None = None
    strukturiert: dict[str, Any] | None = None
    #: Nur ``art == "busy"``: die Wartezeit, die der Server nennt (Sekunden) — aus
    #: ``upstream_busy.retryAfter`` oder dem ``Retry-After`` eines 429/503 (Review kleine Punkte
    #: nach K2d, Befund 3).
    warte_s: int | None = None


#: Ausgang offen: es KANN geschrieben sein (Review M1, Befund 4) — für jeden Aufrufer wie
#: „keine Antwort“, nie wie „abgelehnt, nichts geändert“.
_CODE_IM_TEXT: Final = re.compile(r"MCP error \[([a-z_]+)\]:")
#: ``write_unverified`` (Linie core, Plan 2026-12-17): geschrieben, das Rücklesen widerspricht —
#: auch mit ``outcomeOpen: false`` (der Server setzt es dort ab Werk).
_AUSGANG_OFFEN: Final = frozenset({"not_visible", "unverified", "write_unverified"})
#: Die Arten eines Fehlers (Docstring von :func:`call_mcp_tool_antwort`).
_ARTEN: Final = frozenset({"tool", "transport", "timeout", "auth", "busy"})
#: Plan 2026-11-07 (CB-2/CB-3): der Text für das Modell bei „ausgelastet“ — je Grund.
_AUSGELASTET_TEXT: Final = {
    "breaker": "WLO ist gerade nicht erreichbar. Es wurde nichts ausgeführt. Rufe in diesem Zug "
               "kein WLO-Werkzeug mehr auf; sag der Person, sie möge es gleich noch einmal "
               "versuchen.",
}
_AUSGELASTET_STANDARD: Final = ("WLO ist gerade ausgelastet. Es wurde nichts ausgeführt. Rufe "
                                "das Werkzeug in diesem Zug nicht noch einmal auf; sag der Person, "
                                "sie möge es gleich noch einmal versuchen.")


def ausgelastet_ohne_aufruf(text: str | None) -> bool:
    """Eine „ausgelastet“-Antwort OHNE Code: nichts wurde ausgeführt (eigener Wächter,
    Ausfall-Schalter, 429/503 des Servers) — ein mitgeschickter Schlüssel gilt weiter. Mit Code
    (``upstream_busy``) nicht: ob er eingelöst ist, sagt erst ``requiresNewPreview``, und das steht
    nicht im Text (``agent_write``, Review der kleinen Punkte nach K2d)."""
    if not is_mcp_error(text) or fehlercode(text):
        return False
    rest = str(text).split(": ", 1)[-1]
    return any(rest.startswith(t) for t in (*_AUSGELASTET_TEXT.values(), _AUSGELASTET_STANDARD))


def fehlercode(text: str | None) -> str | None:
    """Der Code einer Fehler-Antwort von :func:`call_mcp_tool` (``MCP error [code]: …``) — für
    Aufrufer, die nur den Text haben. ``None`` ohne Code oder ohne Fehler."""
    if not is_mcp_error(text):
        return None
    m = _CODE_IM_TEXT.match(str(text))
    return m.group(1) if m else None


def _cachebar(tool_name: str, response: str, strukturiert: dict[str, Any] | None) -> bool:
    """Gehört diese Antwort in den Cache? Nein für eine Teilantwort (``missing``, Paket M4) und
    einen Fehltreffer (``darf_cachen``)."""
    if strukturiert and strukturiert.get("missing"):
        return False
    return darf_cachen(tool_name, response)


def is_mcp_error(text: str | None) -> bool:
    """Ist ``text`` die Fehler-Antwort von :func:`call_mcp_tool` statt eines Ergebnisses?

    Am Präfix erkannt, nicht am Vorkommen: ein Servertext, der die Worte
    irgendwo in der Mitte führt, ist ein Ergebnis.
    """
    return bool(text) and str(text).startswith(_MCP_ERROR_PREFIX)


# Die Argument-Zeile in ``call_mcp_tool`` ist für die Fehlersuche an Filtern da,
# und Filter sind kurz. Zwei Dinge gehören trotzdem nicht ins INFO-Protokoll
# (offener Befund 1.3, 2026-09-29): der ``confirmToken`` — er löst eine
# bestätigte Änderung aus — und lange Nutzlasten wie ``content``/``fileBase64``
# (bis 256 KB, also ein hochgeladenes Dokument). Beide werden ersetzt; die
# Schlüssel bleiben stehen, damit sichtbar ist, WAS mitgeschickt wurde.
_LOG_VALUE_MAX_CHARS = 500


def _args_for_log(arguments: Any) -> Any:
    """``arguments`` mit Werten fürs Protokoll — nur mit ``LOG_CONTENT`` und auf DEBUG:
    Schlüssel geschwärzt, lange Werte gekürzt."""
    if isinstance(arguments, list):
        # Paket K2d-3 (Review, Befund 4): auch in Einträgen (``items`` von W2 tragen Volltexte)
        return [_args_for_log(a) for a in arguments]
    if isinstance(arguments, str) and len(arguments) > _LOG_VALUE_MAX_CHARS:
        return f"‹{len(arguments)} Zeichen›"
    if not isinstance(arguments, dict):
        return arguments
    zeile: dict[str, Any] = {}
    for key, value in arguments.items():
        zeile[key] = "‹geschwärzt›" if key in SCHLUESSEL_FELDER else _args_for_log(value)
    return zeile


#: Die Argumentzeile fürs Log (``log_inhalt.filterwerte``). H-Review, Befund 11: für
#: ``wlo_delete_own_content`` ohne die Kennungen — nur ihre Anzahl; welche Dateien eine Person
#: löscht, steht in der Zugakte des Zugs, nicht im Log.
_NUR_ANZAHL_IM_LOG: dict[str, tuple[str, ...]] = {eigene_loeschung.WERKZEUG: ("nodeIds",)}


# Per-request accumulator for MCP query metadata (_queryMeta blocks).
# Each MCP tool call that returns a _queryMeta content block gets appended
# here. The route/SSE layer reads + clears it to forward as SSE events / debug
# info. Per-async-task scoped via ContextVar so concurrent sessions don't bleed.
# B039 is safe here: the mutable default is never mutated in place —
# reset_query_metas always rebinds via .set([]), get_query_metas reads through
# ``.get([])`` and copies, and call_mcp_tool appends to the ``.get([])`` result
# (a fresh list when unset) then rebinds — so the shared default cannot leak.
_query_metas: _ctxvars.ContextVar[list[dict[str, Any]]] = _ctxvars.ContextVar(
    "_query_metas", default=[],  # noqa: B039 — read-only default (see note)
)


def reset_query_metas() -> None:
    """Clear the per-request query-meta accumulator (call at turn start)."""
    _query_metas.set([])


def get_query_metas() -> list[dict[str, Any]]:
    """Return accumulated query metas for the current request."""
    return list(_query_metas.get([]))


# Zweiter Sammler gleicher Bauart, für die vorbereiteten Schreibzugriffe (E3).
# Im eingebetteten Betrieb führt der MCP-Server eine bestätigte Änderung nicht
# aus, sondern beschreibt sie; abgesetzt wird sie später in der
# Repository-Seite. Getrennt von ``_query_metas``, weil es eine andere Sache
# ist: Metas beschreiben eine gelaufene Suche, dies eine Änderung, die noch
# aussteht. Zur B039-Sicherheit gilt die Notiz oben unverändert.
_prepared_writes: _ctxvars.ContextVar[list[PreparedWrite]] = _ctxvars.ContextVar(
    "_prepared_writes", default=[],  # noqa: B039 — read-only default (siehe oben)
)


#: Paket M2: die Schlüssel aus ``structuredContent.confirm`` dieses Zugs — (Werkzeug,
#: Fingerabdruck der Angaben, Schlüssel). Zu Zugbeginn gebunden (:func:`reset_prepared_writes`),
#: in place ergänzt — wie ``_query_metas``. Der Fingerabdruck bindet einen Schlüssel an SEINEN
#: Aufruf, auch wenn einmal zwei Vorschauen desselben Werkzeugs nebeneinander laufen (Review M2,
#: Befund 4).
_bestaetigungen: _ctxvars.ContextVar[list[tuple[str, str, str]]] = _ctxvars.ContextVar(
    "_bestaetigungen", default=[],  # noqa: B039 — wie ``_query_metas``: nie in place am Default
)


def reset_prepared_writes() -> None:
    """Sammler der vorbereiteten Schreibzugriffe (und der geprägten Schlüssel) leeren — zu
    Zugbeginn."""
    _prepared_writes.set([])
    _bestaetigungen.set([])


def nimm_bestaetigung(tool_name: str, args: dict[str, Any]) -> str | None:
    """Der in ``structuredContent.confirm`` geprägte Schlüssel des Aufrufs ``tool_name`` mit
    ``args`` (wie sie hineingingen) — und weg damit (Paket M2: der strukturierte Teil ist
    verbindlich, der Vorschautext Rückfall).

    Dreiwertig (Review 2026-11-07): ``""`` heißt „der Server schickte einen strukturierten Teil
    OHNE Schlüssel“ (etwa ``unchanged``) — dann kein Rückfall auf den Text, der fremde Titel trägt;
    ``None`` heißt „kein strukturierter Teil“ — dann der Text."""
    abdruck = change_fingerprint(tool_name, args)
    liste = _bestaetigungen.get([])
    for i in range(len(liste) - 1, -1, -1):
        if liste[i][0] == tool_name and liste[i][1] == abdruck:
            return liste.pop(i)[2]
    return None


def get_prepared_writes() -> list[PreparedWrite]:
    """Die in diesem Zug vorbereiteten Schreibzugriffe."""
    return list(_prepared_writes.get([]))


# Registry-Lookup Tool-Name → Server-URL (config-gekoppelt). ALTs Modul-Konstante
# ``MCP_URL`` (Import-Zeit) wird durch ``transport.resolve_mcp_url()`` ersetzt:
# gleiche Semantik (konfigurierte oder Default-MCP-URL, Trailing-Slash-frei),
# aber pro Aufruf ausgewertet → kein modul-globaler URL-State.
_PRIMAER = "wlo-mcp"


def _ist_hauptserver(url: str) -> bool:
    """Ist ``url`` der Hauptserver — der einzige, der den Block der Person bekommt?"""
    # ``resolve_mcp_url(url)``: ein leerer Eintrag des Hauptservers heißt die Vorgabe
    return transport.resolve_mcp_url(url) == transport.resolve_mcp_url()


def _get_server_url_for_tool(tool_name: str) -> str:
    """Look up which MCP server provides a given tool.

    Falls back to the configured default MCP URL if no registry match is found.
    """
    from boerdi.services.config_loader import get_enabled_mcp_servers

    default_url = transport.resolve_mcp_url()
    for server in get_enabled_mcp_servers():
        server_tools = server.get("tools", [])
        # Review Paket 11, #1: übernommene Werkzeuge eines weiteren Servers laufen über
        # ``fremdwerkzeuge`` — ihr Name leitet keinen gleichnamigen WLO-Aufruf um.
        if server.get("id") != _PRIMAER and tool_name in uebernommen(server):
            continue
        if tool_name in server_tools:
            return server.get("url", default_url)

    return default_url


def _compact_subject_portals(raw_response: str) -> str:
    """Slim the bulky marketing fields from a ``get_subject_portals``
    response. Each Fachportal's ``description`` is multi-paragraph
    marketing copy (~1-2 KB per item, ~50 KB total) that buries the
    crucial ``nodeId`` so deeply that the LLM emits placeholder UUIDs
    when asked to drill down. We keep:
      * ``nodeId``, ``title``, ``contentCount`` — for the Fach→UUID lookup
      * ``description`` truncated to 220 chars — for downstream
        ``parse_wlo_cards`` which renders subject-portal cards in the UI
      * ``disciplines`` / ``educationalContexts`` (top 4 each) — same
        reason; the cards display them as chips
    Drops keywords, userRoles, learningResourceTypes and any unknown
    extra fields. ~50 KB → ~6 KB for 30 portals: small enough that the
    LLM can scan it for Mathematik in one read.
    """
    parsed = json.loads(raw_response)
    items = parsed.get("results") or parsed.get("items") or []
    compact_items = []
    for it in items:
        if not isinstance(it, dict):
            continue
        slim: dict[str, Any] = {}
        for key in ("nodeId", "title", "contentCount"):
            if key in it:
                slim[key] = it[key]
        # Fachportale SIND Sammlungen (ccm:map) → nodeType erhalten/setzen, sonst
        # defaultet parse_wlo_cards auf "content" → falsche Box (Materialien
        # statt Sammlungen) + Render- statt Collections-Browse-Link.
        slim["nodeType"] = it.get("nodeType") or "collection"
        # Truncate description so cards still render but the LLM doesn't
        # have to wade through a paragraph each.
        desc = it.get("description") or ""
        if isinstance(desc, str) and desc:
            slim["description"] = desc if len(desc) <= 220 else desc[:217] + "…"
        for key in ("disciplines", "educationalContexts"):
            v = it.get(key)
            if isinstance(v, list) and v:
                slim[key] = v[:4]
        if slim:
            compact_items.append(slim)
    out = {
        "total": parsed.get("total", len(compact_items)),
        "results": compact_items,
        "_compacted": True,
    }
    return json.dumps(out, ensure_ascii=False)


async def call_mcp_tool(
    tool_name: str, arguments: dict[str, Any], *, use_cache: bool = True,
) -> str:
    """Call a WLO MCP tool via the SDK transport, with parity-preserving wiring.

    Der Vertrag für die 25 Aufrufstellen und für das Modell: **immer** eine
    Zeichenkette, auch im Fehlerfall (:func:`is_mcp_error`). Wer zusätzlich
    wissen muss, WIE es schiefging, nimmt :func:`call_mcp_tool_status`.

    ``use_cache=False`` liest den Werkzeug-Cache nicht, legt das frische
    Ergebnis aber wieder ab — für „jetzt neu holen" (Master-Skill im Studio).
    """
    text, _art = await call_mcp_tool_status(tool_name, arguments, use_cache=use_cache)
    return text


async def call_mcp_tool_status(
    tool_name: str, arguments: dict[str, Any], *, use_cache: bool = True,
) -> tuple[str, str]:
    """``(text, art)`` — siehe :func:`call_mcp_tool_antwort`, das zusätzlich Code und
    strukturierten Teil trägt. Seit Paket M1 heißt ``timeout`` auch „Ausgang offen“ (``timeout``
    mit ``outcomeOpen``, ``not_visible``, ``unverified``)."""
    antwort = await call_mcp_tool_antwort(tool_name, arguments, use_cache=use_cache)
    return antwort.text, antwort.art


async def call_mcp_tool_antwort(
    tool_name: str, arguments: dict[str, Any], *, use_cache: bool = True,
) -> McpAntwort:
    """Wie :func:`call_mcp_tool`, sagt aber zusätzlich die **Art** des Fehlers — und als
    :class:`McpAntwort` Code, Zusatzfelder und strukturierten Teil.

    Die Art: ``text``/``art`` mit ``art`` aus ``""`` (kein Fehler) · ``"tool"``
    (der Server hat geantwortet und abgelehnt) · ``"transport"`` (es kam keine
    Antwort) · ``"timeout"`` (keine Antwort binnen ``MCP_CALL_TIMEOUT_S``; für
    die Frage „wurde geschrieben?" dasselbe wie ``transport``) · ``"auth"`` (der
    Zugangsblock wurde abgewiesen, Paket 10 — nichts ausgeführt). Die
    Unterscheidung stammt aus ``transport.call_tool``, wo sie als Einzige noch
    vorliegt.

    **Wofür.** Ein Aufrufer mit einem Modell dahinter braucht sie nicht — das
    Modell liest den Text und ordnet ihn ein. Ein *deterministischer* Aufrufer
    schon: die Schreib-Abnahme darf nur dann „es wurde nichts geändert" sagen,
    wenn der Server geantwortet hat. Bei ausgebliebener Antwort ist derselbe
    Satz eine Behauptung, die im ungünstigen Fall eine Dublette im kuratierten
    Bestand erzeugt (``services/write_approval``).

    **Unbekannt zählt wie „keine Antwort".** Ein Fehler-Dict ohne ``kind``
    (ältere Attrappe, fremder Transport) ergibt ``"transport"`` — die
    vorsichtige Richtung, denn „abgelehnt" ist die stärkere Behauptung.

    Resolved den Tool-Namen über die Studio-Registry (mcp-servers.yaml,
    Env-Override durch ``MCP_SERVER_URL``) auf die passende Server-URL.
    Wenn kein Server den Tool deklariert, fällt es auf die Default-MCP-URL
    zurück — Backward-Compat für Tools, die im Code registriert sind aber
    (noch) nicht in der YAML.
    """
    # Paket AS-8a: in der Probe der Studio-Vorschau läuft kein schreibendes Werkzeug — hier, weil
    # Einlösen, Werkzeug-Schleifen, Agent-Schreiben und Plan-Fortsetzen alle hier durchgehen. Ohne
    # Aufruf entsteht auch kein ``preparedRequest`` (eingebetteter Modus). ``complete``: ein Plan
    # gilt als fertig, sonst böte ``plan_fortsetzen`` das Fortsetzen an.
    # Review 6, MAJOR-1: ebenso nicht lesende fremde Werkzeuge in Evaluation und Lasttest.
    if probe.trocken_fuer_zug(tool_name, arguments):
        logger.info("Trockenlauf: %s nicht ausgeführt", tool_name)
        return McpAntwort(text=probe.trocken_text(tool_name),
                          strukturiert={"trockenlauf": True, "werkzeug": tool_name,
                                        "complete": True})
    # Plan 2026-12-17, Teil B: ein unbekanntes Werkzeug des Hauptservers (``wlo-mcp__…``) — VOR
    # den fremden, es trägt denselben Trenner. Nie über ``fremdwerkzeuge``: der Hauptserver ist
    # dort ausgenommen.
    if ist_unbekannt(tool_name):
        t0 = _time.perf_counter()
        gesendet: list[dict[str, Any]] = []
        try:
            antwort = await _unbekannter_aufruf(tool_name, arguments, gesendet)
        except BaseException as e:
            _abbruch_in_die_akte(tool_name, arguments, gesendet[0] if gesendet else arguments,
                                 e, t0)
            raise
        _in_die_akte(tool_name, arguments, gesendet[0] if gesendet else arguments, antwort.text,
                     antwort.art, aus_cache=False, t0=t0)
        return antwort

    # Paket 11 (E): ein Werkzeug eines fremden Servers geht seinen eigenen Weg —
    # nichts von dem, was unten an WLO-Namen hängt, gilt für ihn.
    if ist_fremd(tool_name):
        t0 = _time.perf_counter()
        try:
            text, art = await fremdwerkzeuge.rufen(tool_name, arguments)
        except BaseException as e:
            _abbruch_in_die_akte(tool_name, arguments, arguments, e, t0)
            raise
        text = f"{_MCP_ERROR_PREFIX}: {text}" if art else text
        _in_die_akte(tool_name, arguments, arguments, text, art, aus_cache=False, t0=t0)
        return McpAntwort(text, art)

    # Paket 18B: ein Suchfilter als Liste („Arbeitsblatt oder interaktives Material“)
    # wird ausgepackt oder in Einzelaufrufe aufgefächert — der Server kennt je Filter
    # nur einen Wert (``listen_argumente``).
    if braucht_umformung(tool_name, arguments):
        # Jeder Teilaufruf läuft wieder hier durch und trägt sich selbst in die Zugakte ein.
        text, art = await mit_listen(tool_name, arguments, call_mcp_tool_status,
                                     use_cache=use_cache)
        return McpAntwort(text, art)

    t0 = _time.perf_counter()
    # Eine Liste statt eines Dicts (Review 2026-10-30): auch LEERE gesendete Argumente
    # sind eine Angabe — ``gesendet or arguments`` zeigte dann die Rohargumente.
    gesendet = []
    try:
        antwort, aus_cache = await _einzelaufruf(
            tool_name, arguments, use_cache=use_cache, gesendet=gesendet)
    except BaseException as e:
        _abbruch_in_die_akte(tool_name, arguments, gesendet[0] if gesendet else arguments, e, t0)
        raise
    _in_die_akte(tool_name, arguments, gesendet[0] if gesendet else arguments, antwort.text,
                 antwort.art, aus_cache=aus_cache, t0=t0)
    return antwort


async def _unbekannter_aufruf(name: str, arguments: dict[str, Any],
                             gesendet: list[dict[str, Any]]) -> McpAntwort:
    """Teil B (Plan 2026-12-17): ein unbekanntes Werkzeug des Hauptservers.

    Gerufen wird nur ein eingeschaltetes, nicht verworfenes (``unbekannte_werkzeuge.angeboten``).
    Ein schreibendes nur mit persönlicher Anmeldung — und:

    * mit ``confirmToken`` im Schema: wie ein Katalog-Werkzeug (Vorschau des Servers; den
      Schlüssel setzt nur der Vorlauf nach dem Chip, ``write_confirm`` entfernt jeden anderen);
    * ohne: der Aufruf ohne Schlüssel geht NICHT hinaus — er liefert die eigene Rückfrage und
      einen an Werkzeug und Angaben gebundenen Schlüssel; erst mit ihm geht der Aufruf hinaus,
      genau einmal, ohne Wiederholung (es kann geschrieben sein).
    """
    werkzeug = unbekannte_werkzeuge.angeboten(name)
    if werkzeug is None:
        logger.warning("Unbekanntes Werkzeug %s nicht angeboten — nicht gerufen", name)
        return McpAntwort(f"{_MCP_ERROR_PREFIX}: Werkzeug {name} ist nicht verfügbar", "tool")
    einmalig = vorschau = False
    if werkzeug.lesend:
        # 2. Review, NIT-2: ein lesendes nimmt keinen Schlüssel — keiner geht hinaus
        arguments = {k: v for k, v in arguments.items() if not ist_schluesselname(k)}
    else:
        if not auth.has_personal_auth():
            logger.warning("Unbekanntes Werkzeug %s ohne persönliche Anmeldung — nicht gerufen",
                           name)
            return McpAntwort(f"{_MCP_ERROR_PREFIX}: Werkzeug {name} schreibt und braucht eine "
                              "persönliche Anmeldung — nichts gesendet", "tool")
        schluessel = arguments.get(CONFIRM_TOKEN_FIELD)
        vorschau = not schluessel
        if not werkzeug.zweistufig:
            sauber = {k: v for k, v in arguments.items() if not ist_schluesselname(k)}
            if not schluessel:
                rueckfrage = unbekannte_werkzeuge.vorschau(werkzeug, sauber)
                if rueckfrage is None:
                    # Review Teil B, MAJOR-2: was die Person nicht vollständig sehen kann, bekommt
                    # keinen Schlüssel
                    gesendet.append({})
                    return McpAntwort(f"{_MCP_ERROR_PREFIX}: {unbekannte_werkzeuge.ZU_GROSS}",
                                      "tool")
                gepraegt = unbekannte_werkzeuge.schluessel(name, sauber,
                                                           beim_server=werkzeug.name)
                merker = _bestaetigungen.get([])
                merker.append((name, change_fingerprint(name, arguments), gepraegt))
                _bestaetigungen.set(merker)
                gesendet.append({})
                return McpAntwort(rueckfrage)
            if not unbekannte_werkzeuge.schluessel_gilt(schluessel, name, sauber,
                                                        beim_server=werkzeug.name):
                # wie ein abgelaufener Schlüssel des Servers: der Vorlauf legt neu vor
                gesendet.append({})
                return McpAntwort(
                    f"{_MCP_ERROR_PREFIX} [confirm_expired]: Die Bestätigung gilt nicht (mehr) "
                    "— nichts gesendet.", "tool", "confirm_expired", {"code": "confirm_expired"})
            arguments, einmalig = sauber, True
    antwort, _aus_cache = await _einzelaufruf(name, arguments, use_cache=False,
                                              gesendet=gesendet, beim_server=werkzeug.name,
                                              einmalig=einmalig)
    return unbekannte_werkzeuge.aufbereitet(antwort, werkzeug, vorschau=vorschau)


def _abbruch_in_die_akte(name: str, eingang: dict[str, Any], gesendet: dict[str, Any],
                         fehler: BaseException, t0: float) -> None:
    """Ein Aufruf, der nicht zurückkam (Review 2026-10-30): von außen abgebrochen (Frist des
    Agenten, ``wait_for`` um den Seitenkontext) oder mit einer unerwarteten Ausnahme — bis dahin
    fehlte er in der Zugakte, obwohl er lief. Nur die Art der Ausnahme, nie ihr Text."""
    art = ("abgebrochen" if isinstance(fehler, asyncio.CancelledError | TimeoutError)
           else "ausnahme")
    _in_die_akte(name, eingang, gesendet, type(fehler).__name__, art, aus_cache=False, t0=t0)


def _in_die_akte(name: str, eingang: dict[str, Any], gesendet: dict[str, Any], text: str,
                 art: str, *, aus_cache: bool, t0: float) -> None:
    """Den Aufruf protokollieren und in die Zugakte des laufenden Zugs schreiben (Paket 18C/D)
    — die Akte nur innerhalb eines Zugs.

    Hier und nicht beim Aufrufer: alle Wege (Werkzeugschleife, Agent, Vorabruf, Direktaktion)
    laufen durch diese eine Stelle, auch die gescheiterten Aufrufe."""
    dauer_ms = round((_time.perf_counter() - t0) * 1000)
    zeichen = None if art else len(text)
    # Eine Zeile je Aufruf, auch für Fehler und Cache-Treffer — ohne Inhalt (Paket 18C/D).
    ereignis(logger, "mcp_aufruf", werkzeug=name, status=art or "ok", aus_cache=aus_cache,
             dauer_ms=dauer_ms, zeichen=zeichen)
    akte = aktuelle_zugakte()
    if akte is None:
        return
    akte.werkzeug(name, argumente_eingang=eingang, argumente_gesendet=gesendet,
                  status=art or "ok", aus_cache=aus_cache, dauer_ms=dauer_ms,
                  zeichen=zeichen, fehler=text if art else None)


async def _einzelaufruf(
    tool_name: str, arguments: dict[str, Any], *, use_cache: bool,
    gesendet: list[dict[str, Any]], beim_server: str | None = None, einmalig: bool = False,
) -> tuple[McpAntwort, bool]:
    """Ein Aufruf am WLO-Server: Prüfung, Auflösung, Cache, Transport, Auswertung.

    Rückgabe wie :func:`call_mcp_tool_antwort`, dazu ``aus_cache``. In ``gesendet`` stehen danach
    die Argumente, wie sie nach Prüfung und Auflösung hinausgingen (für die Zugakte).

    ``beim_server`` (Teil B): der Name beim Hauptserver für ein unbekanntes Werkzeug —
    ``tool_name`` bleibt der Modellname (Schlüssel, Zugakte); immer an den Hauptserver, nie aus
    dem Cache. ``einmalig``: keine Wiederholung, auch nicht nach ausgebliebener Antwort."""
    # Die Angaben, wie sie hereinkamen — an ihnen hängt ein geprägter Schlüssel (Paket M2).
    eingang = arguments
    # Per-Call-Server-URL: zuerst aus der Studio-Registry, sonst Default.
    target_url = (transport.resolve_mcp_url() if beim_server
                  else _get_server_url_for_tool(tool_name))
    name_beim_server = beim_server or tool_name

    # Die Argumente beim Eingang, VOR Prüfung und Auflösung — unentbehrlich für Filterfehler.
    # Paket 18C/D: Filter und Kennungen mit Wert, Freitext (Suchtext, Adresse, Titel, bei
    # Schreibvorgängen die Inhalte unveröffentlichter Materialien) nur als Länge; die Werte
    # stehen in der Zugakte des Zugs, mit ``LOG_CONTENT`` zusätzlich auf DEBUG.
    logger.info("MCP tool %s args: %s", tool_name,
                filterwerte(arguments, nur_anzahl=_NUR_ANZAHL_IM_LOG.get(tool_name, ())))
    if get_settings().log_content:
        logger.debug("MCP tool %s args (Werte): %s", tool_name, _args_for_log(arguments))

    # Validate arguments before sending to MCP server
    arguments = validate_tool_args(tool_name, arguments)
    # SW-2: Fach, Stufe und Schlagworte im Baum nur an einen Server, der sie führt — der ältere
    # prüft jede Ebene streng und wiese den ganzen Baum ab.
    _vor_dem_anpassen = arguments
    arguments = angebot.fuer_den_server(tool_name, arguments)
    _sendehinweis = angebot.hinweis_zum_senden(tool_name, _vor_dem_anpassen, arguments)
    # N2 (Review, M4): ``add…`` an einem Server, der es nachweislich nicht kennt — er liesse die
    # Angabe still weg. Lieber hier ein klarer Satz als eine Vorschau, in der das Fach fehlt.
    # N4: mehr als acht Anfragen an die Mehrfachsuche.
    if grund := angebot.lokale_ablehnung(tool_name, arguments):
        gesendet.append(arguments)
        return McpAntwort(text=f"{_MCP_ERROR_PREFIX} [invalid_input]: {grund}", art="tool",
                          code="invalid_input"), False

    # Preprocessor pipeline — zentral registriert in TOOL_PREPROCESSORS.
    # Jeder Preprocessor bekommt das ``arguments``-Dict und gibt ein neues
    # Dict zurück. Aktuell registriert:
    #   * search_wlo_content / search_wlo_collections → label→URI für Filter
    #   * browse_collection_tree                      → Fach-Name → UUID
    #   * get_collection_contents                     → Sammlungs-Name → UUID
    # Neue Auto-Korrekturen kommen einfach als Eintrag in TOOL_PREPROCESSORS
    # dazu, ohne diese Funktion anzufassen.
    pp = TOOL_PREPROCESSORS.get(tool_name)
    if pp is not None:
        try:
            arguments = await pp(arguments)
        except Exception as _ppe:  # noqa: BLE001 — best-effort, Original-Args weiter
            logger.warning(
                "preprocessor for %s failed: %s — passing original args through",
                tool_name, _ppe,
            )

    # Default to JSON output for tools that support it. Cleaner parsing in
    # parse_wlo_cards / parse_wlo_topic_page_cards, label-resolved values,
    # no regex mosaic. v1 servers ignore the unknown param and return
    # Markdown — our parsers accept both, so this is safe to roll out.
    if (
        tool_name in _JSON_CAPABLE_TOOLS
        and "outputFormat" not in arguments
    ):
        arguments = {**arguments, "outputFormat": "json"}
    gesendet.append(arguments)

    # Kein ``maxChars`` mehr von uns (2026-08-21): der Server liefert ohne
    # Angabe den ganzen Text (Vorgabe 200000 seit dem MCP-Deploy 20.08., live
    # gemessen an einer 59 398-Zeichen-Seite). Begründung an der gestrichenen
    # Konstante in ``tool_args``.

    # Cache-Lookup BEVOR der Transport bemüht wird (Hits sparen den kompletten
    # SDK-Handshake+Call). Blocklist-Tools (Health-Checks) umgehen den Cache.
    cache_key = None
    if beim_server is None and not cache_gesperrt(tool_name, arguments):
        cache_key = _cache_key(tool_name, arguments, url=target_url)
        cached = _cache_get(cache_key) if use_cache else None
        if cached is not None:
            logger.info("MCP tool %s cache HIT (%d entries)", tool_name, len(_TOOL_CACHE))
            # Cached queryMetas auch wieder in den Per-Request-Akkumulator
            # zurückspielen — sonst hätten Cache-Hit-Turns keine URI-resolved
            # Filter-Daten für die Such-CTA-URL.
            _cached_metas = _TOOL_META_CACHE.get(cache_key) or []
            if _cached_metas:
                _cur = _query_metas.get([])
                for _cm in _cached_metas:
                    _cur.append(_cm)
                _query_metas.set(_cur)
                logger.debug(
                    "re-emitted %d cached queryMetas for %s",
                    len(_cached_metas), tool_name,
                )
            return McpAntwort(cached), True

    # SDK-Transport (5-1b): Handshake + Call + Result-Normalisierung liegen im
    # Transport, ein Call = frische Session. Result-Dict trägt die ALT-
    # ``_json_rpc``-Form (``{"result": {"content": …}}`` / ``{"error": …}``).
    result = await transport.call_tool(name_beim_server, arguments, url=target_url)

    # Einmal wiederholen — aber nur, wenn KEINE Antwort kam (Review 2026-09-29).
    # Hat der Server geantwortet und abgelehnt (``kind == "tool"``: unbekanntes
    # Werkzeug, zod-Validierung, abgelaufener Schlüssel), sagt ein zweiter
    # Aufruf dasselbe noch einmal: eine zweite Sitzung und doppelte
    # ERROR-Zeilen für nichts. Bei einem bestätigten Schreibzugriff schadet er
    # sogar — der Server löscht den ``confirmToken`` beim ersten
    # Einlöseversuch, die Wiederholung meldete „unbekannt oder bereits
    # benutzt" und verdeckte den Grund. Die Ablehnung protokolliert der
    # Transport; eine Zeile hier wäre dieselbe noch einmal. Ohne ``kind`` wird
    # wiederholt: unbekannt zählt wie „keine Antwort" (Docstring).
    #
    # **Ein bestätigter Schreibaufruf wird nicht blind wiederholt** (offener Befund 1.2,
    # 2026-09-29). „Keine Antwort" heisst nicht „nicht angekommen": der erste
    # Aufruf kann geschrieben haben, nur die Antwort ging verloren. Vor S3 verbrauchte
    # die Wiederholung den schon eingelösten Schlüssel, bekam „unbekannt“, und die
    # Abnahme meldete „nichts geändert“ — eine Dublette drohte. Darum holt er seit S3
    # nur die ANTWORT nach (unten); ein ``confirm_*`` dabei lässt den Ausgang offen, und
    # ``write_approval`` bittet darum, in WLO nachzusehen.
    #
    # **Eine abgelaufene Frist wird ebenfalls nicht wiederholt** (Paket 4, B2):
    # der zweite Versuch hinge genauso lange — die doppelte Wartezeit, die das
    # externe Audit (F04) beschreibt. **Ein abgewiesener Zugang auch nicht**
    # (Paket 10, Kurzaudit A-3): derselbe Block würde wieder abgewiesen.
    #
    # **Ausgelastet** (``busy``, Plan 2026-11-07) auch nicht sofort — ``wiederholung`` wartet
    # höchstens eine kurze Wartezeit des Servers ab.
    #
    # **Seit S3 (MCP-Stand 2026-11-07) holt ein bestätigter Schreibaufruf ohne Antwort seine
    # Antwort nach** (CB-6): derselbe Schlüssel bringt die erste Antwort zurück, ohne erneut zu
    # schreiben (``wiederholung.bestaetigten_aufruf_nachholen``). Kennt der Server den Schlüssel
    # nicht mehr, bleibt der Ausgang offen wie zuvor.
    def rufe() -> Any:
        return transport.call_tool(name_beim_server, arguments, url=target_url)

    def nachholen() -> Any:
        return transport.call_tool(name_beim_server, arguments, url=target_url, nachholen=True)

    if einmalig:
        pass  # Teil B: ein einstufiger Schreibaufruf — ohne Antwort kann geschrieben sein
    elif "error" in result and CONFIRM_TOKEN_FIELD in arguments:
        result = await wiederholung.bestaetigten_aufruf_nachholen(tool_name, result, nachholen)
    elif "error" in result and result["error"].get("kind") not in (
            "tool", "timeout", "auth", "busy"):
        # Nur Transportfehler: ``tool``-Fehler mit Serverantwort laufen nicht hier durch. Den
        # Grund hat ``transport`` eben ohne Fremdtexte gemeldet — hier nicht noch einmal roh
        # (Review 2026-10-30: der Text eines ``-32603`` stand so bis zu viermal im Log).
        # Paket 19 (N-15): DEBUG — die Zeile des Transports steht schon da.
        logger.debug("MCP tool %s error @ %s (%s)", tool_name, anzeige_adresse(target_url),
                     result["error"].get("kind") or "transport")
        logger.debug("Retrying MCP tool %s with fresh session @ %s...",
                     tool_name, anzeige_adresse(target_url))
        result = await transport.call_tool(name_beim_server, arguments, url=target_url)
        if "error" in result:
            # Paket 19 (N-15): eine Zeile je Server und Minute, dass auch die Wiederholung
            # scheiterte — den Grund meldet der Transport, den Alarm ``mcp_aufruf``.
            gedrosselt(logger, logging.WARNING, f"mcp:{target_url}:wiederholung",
                       _WIEDERHOLUNG_ABSTAND_S, "MCP tool %s retry failed @ %s (%s)",
                       tool_name, anzeige_adresse(target_url),
                       result["error"].get("kind") or "transport")
    if not einmalig:
        result = await wiederholung.nach_kurzer_wartezeit(result, rufe)

    if "error" in result:
        # Ohne ``kind`` gilt „keine Antwort" — siehe Docstring: „abgelehnt"
        # ist die stärkere Behauptung und braucht einen Beleg.
        _art = result["error"].get("kind")
        # Paket M1: der Antwortvertrag trägt den Code im strukturierten Teil.
        _sc = result["error"].get("structured")
        fehler = _sc.get("error") if isinstance(_sc, dict) else None
        fehler = dict(fehler) if isinstance(fehler, dict) else None
        if (fehler and fehler.get("recordExists") is True and "nodeId" not in fehler
                and isinstance(_sc.get("nodeId"), str)):
            # Review C2 (2026-11-13): „angelegt, aber unvollständig“ — die Kennung des Datensatzes
            # steht nur in einem der drei Fälle in ``error``; sonst daneben (``markWritten`` des
            # Servers). Ohne sie könnte niemand nachtragen.
            fehler["nodeId"] = _sc["nodeId"]
        code = str(fehler.get("code")) if fehler and fehler.get("code") else None
        if code == "login_rejected" or (code == "login_required"
                                        and auth.zug_block_wirkt_persoenlich()):
            # Das Repository lehnt die Anmeldung ab — bzw. kennt den persönlichen Block nicht
            # (für eine gültige Person sendet der Server ``login_required`` nie). Wie ein
            # abgewiesener Zugang. Ohne persönlichen Block (anonym, Anlage) bleibt
            # ``login_required`` eine Ablehnung: nichts wegwerfen, kein Alarm über die Anlage
            # (Review M1, Befund 3).
            _art = "auth"
        elif code in _AUSGANG_OFFEN or (code == "timeout"
                                        and fehler.get("outcomeOpen") is not False):
            _art = "timeout"
        elif fehler and fehler.get("outcomeOpen") is True:
            # S3 (MCP-Stand 2026-11-07): ein Abbruch NACH der Einlösung (``upstream_error`` mit
            # ``outcomeOpen``) — es KANN geschrieben sein. Nie wie „abgelehnt, nichts geändert“.
            _art = "timeout"
        elif code == "upstream_busy" and not fehler.get("requiresNewPreview"):
            # S2: das Repository ist ausgelastet, das Werkzeug lief nicht — wie ein 429.
            _art = "busy"
        elif code == "upstream_busy" and fehler.get("outcomeOpen") is not False:
            # Review 2026-11-07 (Befund 1): ausgelastet NACH der Einlösung — bei einem Vorgang aus
            # mehreren Schritten kann ein Teil geschrieben sein. Seit der zweiten Antwort des
            # MCP-Teams sagt ``outcomeOpen: false``, dass nichts geschrieben wurde: dann ``tool``.
            _art = "timeout"
        if _art == "auth" and not _ist_hauptserver(target_url):
            # MCP-Review 2026-12-11 (Befund 3): ein weiterer Server der Liste bekommt den Block
            # der Person nie (``transport._client_fabrik``) — sein 401/403 gilt seinem eigenen
            # Zugang. Die Anmeldung der Person bleibt; das Werkzeug ist gescheitert.
            _art = "tool"
        if _art == "auth":
            # Der Rest des Zuges läuft ohne den Block, das Widget erfährt es.
            anmeldung.markiere_abgelehnt()
        # Plan M1.1: der Code steht im Text, den das Modell liest — der Präfix bleibt.
        _vorsatz = f"{_MCP_ERROR_PREFIX} [{code}]" if code else _MCP_ERROR_PREFIX
        _meldung = result["error"].get("message", "Unknown error")
        if _art == "busy" and not code:
            _meldung = _AUSGELASTET_TEXT.get(result["error"].get("grund"), _AUSGELASTET_STANDARD)
        _warte = None
        if _art == "busy":
            _warte = wiederholung.genannte_wartezeit(
                fehler if fehler is not None
                else {"retryAfter": result["error"].get("retry_after")})
            if _warte is not None:
                # Befund 4: auch das Modell (Werkzeug- und Agent-Schleife) erfährt sie
                _meldung = f"{_meldung} (WLO bittet, etwa {_warte} Sekunden zu warten.)"
        return McpAntwort(
            f"{_vorsatz}: {_meldung}",
            _art if _art in _ARTEN else "transport",
            code, fehler, warte_s=_warte,
        ), False

    # Extract text content from result, separating _queryMeta blocks.
    result_data = result.get("result", {})
    content_parts = result_data.get("content", [])

    texts = []
    _extracted_metas_this_call: list[dict[str, Any]] = []
    for part in content_parts:
        if isinstance(part, dict) and part.get("type") == "text":
            raw_text = part.get("text", "")
            # Detect _queryMeta JSON block and accumulate it instead of
            # mixing it into the LLM-visible response text.
            if raw_text.startswith('{"_queryMeta"'):
                try:
                    meta = json.loads(raw_text).get("_queryMeta")
                    if meta:
                        metas = _query_metas.get([])
                        metas.append(meta)
                        _query_metas.set(metas)
                        _extracted_metas_this_call.append(meta)
                        logger.debug(
                            "extracted _queryMeta from %s: %s",
                            tool_name, meta.get("queryType"),
                        )
                except (json.JSONDecodeError, AttributeError):
                    texts.append(raw_text)
            else:
                texts.append(raw_text)
        elif isinstance(part, str):
            texts.append(part)

    # Vorbereiteter Schreibzugriff (E3): der Server hat die bestätigte Änderung
    # beschrieben, statt sie auszuführen. Der Text bleibt unangetastet — er sagt
    # dem Modell, dass hier nichts geschrieben wurde. Unbrauchbares wird still
    # verworfen (``read_prepared_write``): abgesetzt wird das später von einem
    # Browser mit fremden Rechten, da ist nichts besser als etwas Halbes.
    strukturiert = result_data.get("structuredContent")
    strukturiert = strukturiert if isinstance(strukturiert, dict) else None
    # Paket M1: ``unresolvedFilters``/``facets`` stehen seit 2026-11-07 auch im strukturierten
    # Teil — ohne Meta-Textblock (ein Server ohne ihn) gilt der strukturierte Teil.
    if not _extracted_metas_this_call and strukturiert and (
            strukturiert.get("unresolvedFilters") or strukturiert.get("facets")):
        meta = {"toolName": tool_name,
                **{k: strukturiert[k] for k in ("unresolvedFilters", "facets")
                   if strukturiert.get(k)}}
        # An die gebundene Liste anhängen (wie oben): Knoten und Vorabruf laufen in kopierten
        # Kontexten, nur so erreicht der Eintrag ``persist`` (Review M1, Befund 1).
        metas = _query_metas.get([])
        metas.append(meta)
        _query_metas.set(metas)
        _extracted_metas_this_call.append(meta)
    bestaetigung = strukturiert.get("confirm") if strukturiert else None
    if strukturiert is not None and is_confirmable(tool_name):
        gepraegt = (bestaetigung["token"] if isinstance(bestaetigung, dict)
                    and isinstance(bestaetigung.get("token"), str) else "")
        # Plan 2026-12-17 (core): ``update_contents``/``attach_fulltexts``/``add_to_collections``
        # tragen den Schlüssel auf oberster Ebene (``previewWithKey``), nicht in ``confirm``.
        # Ohne diese zweite Quelle hieße ``""`` „kein Schlüssel“ — und der Text, der ihn auch
        # nennt, wäre als Rückfall gesperrt: keine Abnahme.
        oben = strukturiert.get(CONFIRM_TOKEN_FIELD)
        if not gepraegt and isinstance(oben, str):
            gepraegt = oben
        if CONFIRM_TOKEN_FIELD in strukturiert:
            # Der strukturierte Teil reist weiter (Ablauf-Ergebnis, Zugakte) — ohne Schlüssel.
            strukturiert = {k: v for k, v in strukturiert.items() if k != CONFIRM_TOKEN_FIELD}
        schluessel = _bestaetigungen.get([])
        schluessel.append((tool_name, change_fingerprint(tool_name, eingang), gepraegt))
        _bestaetigungen.set(schluessel)
    vorbereitet = read_prepared_write(result_data.get("structuredContent"))
    if vorbereitet is not None:
        offene = _prepared_writes.get([])
        offene.append(vorbereitet)
        _prepared_writes.set(offene)
        logger.info("MCP tool %s hat einen Schreibzugriff vorbereitet: %s",
                    tool_name, vorbereitet.method)
    elif result_data.get("structuredContent") is not None:
        # DEBUG, nicht WARNING (2026-08-21): der Server hängt
        # ``structuredContent`` an JEDE Antwort — im Markdown-Zweig genauso wie
        # im JSON-Zweig (sein eigener Kommentar in ``url-text.ts`` sagt es).
        # Ein Schreibzugriff ist nur der Ausnahmefall; auf WARNING lief die
        # Meldung bei jedem Leseaufruf auf und machte das Warn-Level wertlos.
        # „Still verworfen" ist ohnehin, was der Kommentar oben zusagt.
        logger.debug(
            "MCP tool %s schickte einen strukturierten Teil ohne "
            "Schreibzugriff — verworfen", tool_name)

    # ohne Text der ganze Inhalt — der strukturierte Teil darin ohne Schlüssel (s. o.); bei einem
    # bestätigbaren (und jedem unbekannten) Werkzeug ohne jedes Schlüsselfeld, in jeder Tiefe
    # (Review Teil B, MINOR-1: ``confirm.token`` ging sonst als Text an das Modell)
    sichtbar = (ohne_schluessel_tief(strukturiert)
                if strukturiert is not None and (beim_server or is_confirmable(tool_name))
                else strukturiert)
    if not texts and beim_server and sichtbar:
        # Teil B (B5): die Antwortform ist unbekannt — der strukturierte Teil flach
        response = unbekannte_werkzeuge.flach_strukturiert(sichtbar)
    elif texts:
        response = "\n".join(texts)
    elif "structuredContent" in result_data:
        rest = (ohne_schluessel_tief(result_data) if beim_server or is_confirmable(tool_name)
                else result_data)
        response = json.dumps({**rest, "structuredContent": sichtbar})
    else:
        response = json.dumps(result_data)
    # N4 (Review, M1): die Mehrfachsuche antwortet in Markdown; ihre Treffer für die Karten stehen
    # nur im strukturierten Teil. Er reist als Umschlag vor dem Text mit — auch durch den Cache.
    if tool_name == suche_mehrfach.WERKZEUG:
        response = suche_mehrfach.mit_umschlag(strukturiert, response)
    # Review 2026-11-13 (M1): der Vorschautext einer Metadaten-Änderung nennt den Datensatz
    # nicht — Titel und Kennung stehen nur im strukturierten Teil. Die Zeile gilt der Person
    # (Abnahme-Box) wie der KI (ihr einordnender Satz).
    if is_confirmable(tool_name) and (ziel := ziel_zeile(bestaetigung, response)):
        response = f"{ziel}\n{response}"
    # Teil B (3. Review, NIT-1): ein Servertext, der wie die eigene Rückfrage des Chatbots beginnt,
    # bekommt seine Herkunft davor — die Anzeige schneidet ihn dann wie jeden Servertext.
    if response.startswith(EIGENE_VORSCHAU_KOPF):
        response = f"Antwort des Servers:\n{response}"
    # SW-2 (Review, Befund 4): was vor dem Senden herausgenommen wurde, steht vor der Antwort.
    if _sendehinweis:
        response = f"{_sendehinweis}\n{response}"

    # Slim ``get_subject_portals``: the raw API ships rich marketing
    # descriptions for every Fachportal (~50 KB total). The LLM only
    # needs nodeId + title to resolve a Fach name → UUID, and the
    # over-long descriptions actively confuse the model into emitting a
    # placeholder UUID like ``"dummmy"`` instead of extracting the right
    # one. Compact the response to nodeId / title / contentCount while
    # keeping the JSON-envelope shape callers expect.
    if tool_name == "get_subject_portals":
        try:
            response = _compact_subject_portals(response)
            logger.info("get_subject_portals compacted to %d chars", len(response))
        except Exception as _ce:  # noqa: BLE001 — Kompaktierung best-effort
            logger.warning("get_subject_portals compaction failed: %s", _ce)

    # Successful response into cache (only if we have a key, i.e. the tool
    # isn't in the blocklist).
    # Paket M4 (Review, Befund 5): eine Teilantwort (``missing`` — Zeitüberschreitung,
    # vorübergehender Fehler) nicht fünf Minuten lang wieder ausspielen.
    if cache_key is not None and _cachebar(tool_name, response, strukturiert):
        # Plan 2026-11-13, C1: hat eine Quelle nicht (ganz) geantwortet, nur für Sekunden — sonst
        # stünde ein Ausfall bis zu 30 Minuten als Befund da.
        _cache_set(cache_key, response,
                   unvollstaendig=ist_unvollstaendig(tool_name, strukturiert, response))
        # Auch die extrahierten queryMetas mit-cachen, damit Cache-Hits die
        # strukturierten Filter-Daten (URI-resolved discipline /
        # educationalContext / learningResourceType) wieder re-emitten können —
        # siehe Re-Emit-Logik im Cache-Hit-Zweig oben. Nur zu einem gespeicherten Wert
        # (Paket 19, M-11: ein zu großer bleibt draußen — seine Metas sonst für immer).
        if _extracted_metas_this_call and cache_key in _TOOL_CACHE:
            _TOOL_META_CACHE[cache_key] = _extracted_metas_this_call
    return McpAntwort(response, strukturiert=strukturiert), False
