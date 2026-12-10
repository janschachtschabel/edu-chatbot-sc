"""Argument-Resolution für MCP-Tool-Calls (Preprocessor-Registry).

1:1-Port aus ALT ``app/services/mcp_arg_resolvers.py``: Request-Hints
(ContextVar), die Selbstheilungs-Resolver für LLM-Fehlgriffe (Fachportal-/
Sammlungs-UUIDs), die Label→URI-Vokabular-Caches inkl. LLM-Fallback sowie die
``TOOL_PREPROCESSORS``-Registry.

Der mutable Zustand (``_request_hints``, ``_label_to_uri_cache``,
``_label_cache_loaded``, ``_llm_vocab_cache``, ``TOOL_PREPROCESSORS``) lebt
GENAU EINMAL hier; ``client`` (5-1c) importiert die Registry per Referenz.

``call_mcp_tool`` wird über den Shim unten LATE-BOUND aus ``client`` aufgelöst —
damit bleibt der etablierte Patch-Ort ``services.mcp.client.call_mcp_tool``
auch für die Resolver-Roundtrips (get_subject_portals / search_wlo_collections /
lookup_wlo_vocabulary) wirksam, und es entsteht kein Import-Zyklus (``client``
importiert ``arg_resolvers`` beim Laden; der Rück-Import hier ist lazy).

Bewusste Abweichungen ggü. ALT (dokumentiert, verhaltensneutral):
* ``_llm_vocab_match`` geht über ``llm.chat_completion`` (Routing/Semaphore/
  Usage) statt ALTs ``get_client()``/``get_chat_model()`` — LiteLLM hat kein
  persistentes Client-Objekt; identische Anpassung wie in ``quick_replies_llm``.
* ``from boerdi.services import llm`` steht auf Modulebene (NEU-Hausstil; kein
  Zyklus, da ``llm.py`` nichts aus ``mcp`` importiert).
"""

from __future__ import annotations

import contextvars as _ctxvars
import json
import logging
import re
from typing import Any

from boerdi.obs.log_inhalt import inhalt
from boerdi.obs.usage import current_turn_usage
from boerdi.services import llm
from boerdi.services.mcp.lizenz_abgleich import lizenz_filter

logger = logging.getLogger(__name__)


async def call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> str:
    """Late-bound Shim auf den Client — NICHT hier patchen; der Patch-Ort
    bleibt ``services.mcp.client.call_mcp_tool`` (Lookup pro Aufruf)."""
    from boerdi.services.mcp.client import call_mcp_tool as _impl
    return await _impl(tool_name, arguments)


# Pattern for canonical UUID (8-4-4-4-12 hex). Used to decide whether
# ``browse_collection_tree``'s ``nodeId`` is already a real UUID or a
# Fachportal name we have to resolve first.
_UUID_RE = re.compile(
    r"^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$",
    re.IGNORECASE,
)


# Per-request classification hints — chat.py sets this once per turn from
# ClassificationResult.entities (fach, thema, stufe, …). Tool preprocessors
# read it to override LLM mistakes (e.g. wrong UUID in browse_collection_tree).
# Per-async-task scoped via ContextVar so concurrent sessions don't bleed.
# B039 is safe here: the mutable default is never mutated in place —
# set_request_hints always rebinds via .set(), and get_request_hint reads
# through ``or {}`` — so the shared-default footgun cannot fire (ALT-Parität).
_request_hints: _ctxvars.ContextVar[dict[str, Any]] = _ctxvars.ContextVar(
    "_request_hints", default={},  # noqa: B039 — read-only default (see note)
)


def set_request_hints(hints: dict[str, Any]) -> None:
    """Set the per-request hint dict (typically the classifier's
    ``entities`` map). Tool preprocessors look up keys like ``fach``,
    ``thema``, ``stufe`` to self-correct LLM-supplied arguments.

    Empty / falsy values are dropped so a missing hint never overrides a
    correct LLM choice.
    """
    cleaned: dict[str, Any] = {}
    for k, v in (hints or {}).items():
        if v is None or v == "" or v == [] or v == {}:
            continue
        cleaned[k] = v
    _request_hints.set(cleaned)


def get_request_hint(key: str, default: Any = "") -> Any:
    """Read one hint from the active request context."""
    return (_request_hints.get() or {}).get(key, default)


# Backwards-compatible thin alias for the old single-purpose API. New code
# should use ``set_request_hints({"fach": ...})`` instead.
def set_active_fach(fach: str) -> None:
    set_request_hints({"fach": (fach or "").strip()})


def _find_portal_by_name(results: list, name: str) -> dict[str, Any] | None:
    """Best-effort title match against a list of subject-portal dicts.
    Strategy (most → least strict): exact, case-insensitive, prefix,
    contains."""
    if not name or not results:
        return None
    needle = name.lower()
    for r in results:
        if isinstance(r, dict) and r.get("title") == name:
            return r
    for r in results:
        if isinstance(r, dict) and (r.get("title") or "").lower() == needle:
            return r
    for r in results:
        if isinstance(r, dict) and (r.get("title") or "").lower().startswith(needle):
            return r
    for r in results:
        if isinstance(r, dict) and needle in (r.get("title") or "").lower():
            return r
    return None


async def _resolve_browse_node_id(arguments: dict[str, Any]) -> dict[str, Any]:
    """Self-heal ``browse_collection_tree`` calls.

    Two fix paths, both rooted in the same problem: the LLM is bad at
    picking the right UUID for a Fach name from ``get_subject_portals``.

    1. **Non-UUID input** (``"Mathematik"``, ``"?"``, ``"dummmy"``,
       empty): treat as a Fach name and resolve to UUID via cached
       ``get_subject_portals``. Seit N3 (2026-11-14), wenn der Server
       ``collection`` kennt: ein Name, der kein Fachportal ist und wie ein
       Titel aussieht, geht als ``collection`` an den Server (auch
       ``"dummmy"`` — der Server lehnt dann ab, statt dass hier das Fach
       geraten wird); nur Leeres und Platzhalter wie ``"?"`` behalten den
       Rückfall auf das Fach der Klassifikation.

    2. **UUID input but wrong Fach** (e.g. picked Geographie's UUID
       while user asked about Mathematik): if the per-request
       ``_active_fach`` context-var is set AND the chosen UUID's title
       doesn't match it, override with the correct UUID.

    Both paths are no-ops when the LLM picked correctly.

    Review U1 gesamt (Befund 2): nur die Wahl eines *anderen Fachportals* ist ein Fehlgriff. Eine
    Kennung, die kein Portal ist (Unterthema, Sammlung), bleibt stehen — der Themenbaum zeigte
    sonst das Portal statt des geöffneten Zweigs. Und nennt der Aufruf ``subject`` ohne
    ``nodeId``, löst der Server das Fach selbst auf: eine ergänzte ``nodeId`` aus dem Hinweis
    ginge dort vor (``browse.ts``) und zeigte das Fach der Klassifikation statt des genannten.

    N3 (2026-11-14): dasselbe gilt für ``collection`` ohne ``nodeId`` — der Server löst den Titel
    auf, und eine ergänzte ``nodeId`` zeigte das Fachportal statt der genannten Sammlung. Ein Name
    im Feld ``nodeId``, der kein Fachportal ist, geht als ``collection`` weiter, wenn der Server
    das kennt (das Fach der Klassifikation als ``discipline``): bisher nahm der Client das Portal
    des Hinweises oder ließ den Namen durch, und er scheiterte am Server. Und: mit ``collection``
    reist nie ein ``subject`` (:func:`_fach_zum_titel`).
    """
    nid = _text(arguments.get("nodeId"))
    fach_hint = (get_request_hint("fach", "") or "").strip()

    if not nid and _text(arguments.get("collection")):
        return _fach_zum_titel(arguments)
    if not nid and _text(arguments.get("subject")):
        return arguments

    # Fast-path: not a UUID — must be a name (or junk). Resolve.
    if not nid or not _UUID_RE.match(nid):
        try:
            portals_raw = await call_mcp_tool(
                "get_subject_portals", {"includeContentCounts": False},
            )
            results = (json.loads(portals_raw).get("results")
                       or json.loads(portals_raw).get("items") or [])
        except Exception as e:
            logger.warning("browse_collection_tree nodeId resolution failed: %s", e)
            return arguments
        match = _find_portal_by_name(results, nid)
        # Review N3, Befund 4: ein Name, der kein Fachportal ist, geht als Titel an den Server
        # (mit dem Fach der Klassifikation), bevor das Portal des Hinweises geraten wird.
        # Nur was wie ein Titel aussieht: ein Platzhalter („?“, „1“) behält den Rückfall auf das
        # Fach der Klassifikation (Gegenreview N3, Befund 5).
        if match is None and _wie_ein_titel(nid) and (
                als_titel := _als_sammlungstitel("browse_collection_tree", arguments, nid,
                                                 fach=fach_hint)):
            return als_titel
        match = match or (_find_portal_by_name(results, fach_hint) if fach_hint else None)
        if match and match.get("nodeId"):
            resolved = match["nodeId"]
            logger.info(  # log-ok: öffentlicher Portaltitel; die Eingabe nur als Länge
                "browse_collection_tree nodeId resolved: %s → %s (%s)",
                inhalt(nid), resolved, match.get("title", ""),
            )
            return {**arguments, "nodeId": resolved}
        # Paket 19 (N-3): kein UUID heißt Freitext aus der Anfrage — nur als Länge.
        logger.info(
            "browse_collection_tree nodeId %s not resolvable to a Fachportal — passing through",
            inhalt(nid),
        )
        return arguments

    # UUID input — verify against fach_hint if we have one.
    if not fach_hint:
        return arguments
    try:
        portals_raw = await call_mcp_tool(
            "get_subject_portals", {"includeContentCounts": False},
        )
        results = (json.loads(portals_raw).get("results")
                   or json.loads(portals_raw).get("items") or [])
    except (ValueError, TypeError, AttributeError) as e:
        # Paket 18E: ``call_mcp_tool`` wirft vertragsgemäß nie — unlesbar ist die Antwort.
        logger.debug("browse_collection_tree: Portalliste unlesbar (%s) — nodeId unverändert",
                     type(e).__name__)
        return arguments
    chosen = next(
        (r for r in results if isinstance(r, dict) and r.get("nodeId") == nid),
        None,
    )
    if chosen is None:
        return arguments  # kein Fachportal (Unterthema, Sammlung) — kein Fehlgriff
    chosen_title = chosen.get("title") or ""
    fach_lower = fach_hint.lower()
    if chosen_title and fach_lower in chosen_title.lower():
        return arguments  # LLM picked correctly
    correct = _find_portal_by_name(results, fach_hint)
    if correct and correct.get("nodeId") and correct["nodeId"] != nid:
        logger.info(  # log-ok: Fachname (Filterwert) und öffentliche Portaltitel
            "browse_collection_tree nodeId override: %s (%s) → %s (%s) — entities.fach=%r",
            nid, chosen_title, correct["nodeId"], correct.get("title"), fach_hint,
        )
        return {**arguments, "nodeId": correct["nodeId"]}
    return arguments


def _text(wert: Any) -> str:
    """Ein Argument als Text; alles andere ist leer (eine Zahl im Feld der Kennung warf sonst)."""
    return wert.strip() if isinstance(wert, str) else ""


def _wie_ein_titel(name: str) -> bool:
    """Mindestens drei Zeichen und ein Buchstabe — sonst ist es ein Platzhalter, kein Titel."""
    return len(name) >= 3 and any(z.isalpha() for z in name)


def _fach_zum_titel(arguments: dict[str, Any]) -> dict[str, Any]:
    """``browse_collection_tree`` mit ``collection``: das Fach reist als ``discipline``, nie als
    ``subject`` (Review N3, Befund 2). Der neue Server liest ``subject`` dort ohnehin als Fach der
    Sammlung; ein Server OHNE ``collection`` zeigte mit ``subject`` still das Fachportal — ohne
    ``subject`` lehnt er ab, und der Fehler ist sichtbar."""
    if "subject" not in arguments:
        return arguments
    rest = {k: v for k, v in arguments.items() if k != "subject"}
    fach = _text(arguments.get("subject"))
    if fach and not _text(rest.get("discipline")):
        rest["discipline"] = fach
    return rest


def _als_sammlungstitel(
    werkzeug: str, arguments: dict[str, Any], name: str, *, fach: str = "",
) -> dict[str, Any] | None:
    """Ein Name im Feld der Kennung → ``collection`` (N3, 2026-11-14), wenn der Server das kennt.

    Der Server löst den Titel streng auf: genau eine Sammlung mit diesem Titel, sonst Kandidaten.
    Das ersetzt das Raten hier (erster Treffer der Sammlungssuche) — „Mechanik“ traf damit
    irgendeine der gleichnamigen Sammlungen, ohne dass es jemand merkte.
    """
    from boerdi.services.mcp import sammlung_per_name

    if not sammlung_per_name.angeboten(werkzeug):
        return None
    kennung, _fach = sammlung_per_name.WERKZEUGE[werkzeug]
    logger.info("%s: Name im Feld %s (%s) geht als collection an den Server", werkzeug, kennung,
                inhalt(name))
    rest = {k: v for k, v in arguments.items() if k != kennung}
    # Ein ausdrücklich genannter Titel geht vor dem Namen im Feld der Kennung.
    neu = rest if _text(rest.get(sammlung_per_name.PARAMETER)) else {
        **rest, sammlung_per_name.PARAMETER: name}
    if werkzeug == "browse_collection_tree":
        neu = _fach_zum_titel(neu)
    fach_arg = sammlung_per_name.WERKZEUGE[werkzeug][1]
    if fach and not _text(neu.get(fach_arg)):
        neu[fach_arg] = fach
    return neu


async def _resolve_collection_node_id(arguments: dict[str, Any]) -> dict[str, Any]:
    """Self-heal ``get_collection_contents`` calls when the LLM passed a
    collection name instead of a UUID.

    Same failure pattern as M08 / browse_collection_tree, but for
    arbitrary collections (not just Fachportale). When ``nodeId`` is a
    plain title like ``"Eiszeit"`` or ``"Klimawandel-Materialien"``, run
    a one-shot ``search_wlo_collections(query=<name>, maxResults=1)`` and
    substitute the top hit's UUID. Falls back to passing through if no
    match.

    Less aggressive than the browse_collection_tree resolver — we do NOT
    override an LLM-supplied UUID even on hint mismatch, because the
    universe of collections is huge and a UUID-mismatch is more often
    semantically valid (e.g. user clicks a sub-collection card and the
    UUID legitimately differs from the parent topic).
    """
    nid = _text(arguments.get("nodeId"))
    if not nid or _UUID_RE.match(nid):
        return arguments
    # N3: kennt der Server ``collection``, löst er den Titel selbst und streng auf.
    if als_titel := _als_sammlungstitel("get_collection_contents", arguments, nid):
        return als_titel
    # Treat as collection name — resolve via search.
    try:
        raw = await call_mcp_tool(
            "search_wlo_collections",
            {"query": nid, "maxResults": 3},
        )
        # search_wlo_collections returns a JSON envelope or markdown depending
        # on the MCP server. Try JSON first, fall back to looking for the
        # first ``"nodeId"`` field via regex if not parseable.
        try:
            parsed = json.loads(raw)
            results = parsed.get("results") or parsed.get("items") or []
            top = next(
                (r for r in results if isinstance(r, dict) and r.get("nodeId")),
                None,
            )
            top_uuid = top.get("nodeId") if top else None
            top_title = (top.get("title") if top else "") or ""
        except Exception:
            m = re.search(r'"nodeId"\s*:\s*"([^"]+)"', raw or "")
            top_uuid = m.group(1) if m else None
            top_title = ""
    except Exception as e:
        logger.warning("get_collection_contents nodeId resolution failed: %s", e)
        return arguments
    if top_uuid and _UUID_RE.match(top_uuid):
        logger.info(  # log-ok: öffentlicher Sammlungstitel; die Eingabe nur als Länge
            "get_collection_contents nodeId resolved: %s → %s (%s)",
            inhalt(nid), top_uuid, top_title,
        )
        return {**arguments, "nodeId": top_uuid}
    logger.info(
        "get_collection_contents nodeId %s not resolvable to a collection — passing through",
        inhalt(nid),
    )
    return arguments


# ── Label→URI caches for filter auto-resolution ─────────────────
#
# Maps lowercased label OR alias → canonical URI. Populated lazily
# via lookup_wlo_vocabulary. Used by _resolve_filter_uris to translate
# LLM-produced filter values (which may arrive as labels like 'Video'
# or aliases like 'interaktiv') into the URI form the MCP server
# requires for filtering.
_label_to_uri_cache: dict[str, dict[str, str]] = {
    # vocabulary → {normalized_label_or_alias: uri}
    "lrt": {},
    "discipline": {},
    "educationalContext": {},
    "userRole": {},
    # Paket 11 L: Lizenz-Schlüssel (CC_BY …) statt URIs, eigener strenger Abgleich.
    "license": {},
}
#: Plan 2026-11-19 (N2): je Vokabular URI → Label in der Schreibweise des Servers, für die
#: geschlossenen Listen von Fach und Stufe (``vokabular_labels``). Mit dem Cache oben befüllt.
_uri_to_label: dict[str, dict[str, str]] = {vocab: {} for vocab in _label_to_uri_cache}
_label_cache_loaded: dict[str, bool] = {
    "lrt": False,
    "discipline": False,
    "educationalContext": False,
    "userRole": False,
    "license": False,
}


#: Nutzer 10.12. (generische Anbindung): Adresse und Linie des Hauptservers, dessen Vokabular
#: in den Speichern oben liegt. Wechselt der Server (Studio, auch in einem anderen Prozess),
#: gehören die URIs dem alten — sie werden verworfen und beim nächsten Bedarf neu geholt.
_vokabular_quelle: tuple[str, str] | None = None
#: Das Werkzeug, an dem ein Server sein Vokabular anbietet (interner Name).
_VOKABULAR_WERKZEUG = "lookup_wlo_vocabulary"


def vokabular_vergessen() -> None:
    """Alle Vokabular-Speicher leeren (Serverwechsel, Tests)."""
    global _vokabular_quelle
    for vocab in _label_to_uri_cache:
        _label_to_uri_cache[vocab].clear()
        _uri_to_label[vocab].clear()
        _label_cache_loaded[vocab] = False
    _llm_vocab_cache.clear()
    _vokabular_quelle = None


def _vokabular_des_servers() -> bool:
    """Speicher dem jetzigen Hauptserver zuordnen; ``False``, wenn er kein Vokabular führt.

    Führt er keines, geht ein Begriff unverändert an den Server, und der löst ihn selbst auf
    (Nutzer 10.12.: „sonst kommt live über den MCP“). Solange seine Werkzeugliste noch fehlt,
    wird gefragt — ``call_tool`` wartet dann ohnehin auf den Handschlag.
    """
    global _vokabular_quelle
    from boerdi.services.mcp import faehigkeiten

    jetzt = faehigkeiten.hauptserver_jetzt()
    if _vokabular_quelle is not None and _vokabular_quelle != jetzt:
        logger.info("Hauptserver gewechselt — Vokabular wird neu geholt")
        vokabular_vergessen()
    _vokabular_quelle = jetzt
    return not faehigkeiten.bekannt() or faehigkeiten.kennt_werkzeug(_VOKABULAR_WERKZEUG)


def _quelle_gilt_noch(quelle: tuple[str, str] | None) -> bool:
    """Gilt der Hauptserver, bei dem eine Abfrage begann, nach ihrem ``await`` noch? Sonst gehört
    ihre Antwort dem alten Server und wird nicht abgelegt (Review 10.12., Befund 5)."""
    from boerdi.services.mcp import faehigkeiten

    if quelle is None or quelle == faehigkeiten.hauptserver_jetzt():
        return True  # None: der Speicher ist noch keinem Server zugeordnet
    logger.info("Hauptserver während der Vokabular-Abfrage gewechselt — Antwort verworfen")
    return False


async def vokabular_einbinden() -> None:
    """Beim Einbinden des Hauptservers (Start, Wechsel im Studio) einmal prüfen, ob er ein
    Vokabular führt, und es dann vorladen. Erst die Linie klären: vorher hieße das Werkzeug
    womöglich anders als beim Server."""
    from boerdi.services.mcp import faehigkeiten

    await faehigkeiten.linie_bestimmt()
    if not _vokabular_des_servers():
        logger.info("Hauptserver führt kein Vokabular — Begriffe gehen unverändert an den MCP")
        return
    await prewarm_vocabularies()


def _norm_label(s: str) -> str:
    """Lowercase and strip for case-insensitive lookup."""
    return (s or "").strip().lower()


async def _ensure_label_cache(vocab: str) -> None:
    """Lazily populate the label→URI cache for a vocabulary."""
    if not _vokabular_des_servers():
        return
    if _label_cache_loaded.get(vocab):
        return
    if vocab not in _label_to_uri_cache:
        return  # unknown vocab, do nothing
    quelle = _vokabular_quelle
    try:
        raw = await call_mcp_tool("lookup_wlo_vocabulary", {"vocabulary": vocab})
    except Exception as e:  # unerwartet — Netzfehler kommen als Text, s. u.
        # B5 (2026-06-10): NICHT als geladen markieren — vorher latchte ein
        # einziger Netzwerkfehler beim Start den Cache permanent leer
        # (Filter-Auflösung degradiert bis zum Neustart). Ohne Latch
        # versucht der nächste Bedarfs-Aufruf es einfach erneut.
        logger.warning("%s vocabulary preload failed (retry on next use): %s",
                       vocab, e)
        return
    # Der Normalfall eines Fehlschlags (Audit 2026-09-29, 6.3): ``call_mcp_tool``
    # wirft nicht, es liefert den Fehler als Text. Ohne diese Prüfung ergab er
    # null Einträge, und der Latch unten griff trotzdem — B5 lief ins Leere.
    from boerdi.services.mcp.client import is_mcp_error

    if is_mcp_error(raw):
        logger.warning("%s vocabulary preload failed (retry on next use): %s",
                       vocab, raw[:200])  # log-ok: Servertext, Eingabe nur Konfiguration
        return
    if not _quelle_gilt_noch(quelle):
        return

    # Output format (from real MCP response):
    #   - **Video**
    #     URI: http://w3id.org/openeduhub/vocabs/new_lrt_aggregated/...
    #   - **Interaktives medium** | Aliases: interactive media, interaktiv, simulation
    #     URI: http://w3id.org/openeduhub/vocabs/new_lrt_aggregated/...
    import re as _re
    current_label: str | None = None
    current_aliases: list[str] = []
    cache = _label_to_uri_cache[vocab]

    for line in (raw or "").split("\n"):
        line = line.strip()
        if not line:
            continue
        # Entry header: "- **Label** | Aliases: a, b, c" or "- **Label**"
        m_label = _re.match(r"-\s*\*\*(.+?)\*\*(?:\s*\|\s*Aliases:\s*(.+))?\s*$", line)
        if m_label:
            current_label = m_label.group(1).strip()
            aliases_str = m_label.group(2) or ""
            current_aliases = [a.strip() for a in aliases_str.split(",") if a.strip()]
            continue
        # URI line: "URI: http://..." — beim Lizenz-Vokabular ein Schlüssel ("URI: CC_BY").
        m_uri = _re.match(r"URI:\s*(\S+)", line)
        if m_uri and current_label:
            uri = m_uri.group(1).strip()
            cache.setdefault(_norm_label(current_label), uri)
            _uri_to_label[vocab].setdefault(uri, current_label)
            for alias in current_aliases:
                cache.setdefault(_norm_label(alias), uri)
            current_label = None
            current_aliases = []

    logger.info("%s label→URI cache loaded: %d entries", vocab, len(cache))
    _label_cache_loaded[vocab] = True


async def bezeichnung_bekannt(vocab: str, wert: str) -> bool:
    """Kennt das Vokabular diese Bezeichnung — als Name oder Alias, nie als Teilwort? Lädt den
    Cache bei Bedarf. Ohne Vokabular (Server nicht erreichbar, unbekanntes Vokabular): nein."""
    await _ensure_label_cache(vocab)
    return bool(wert and wert.strip()) and _norm_label(wert) in _label_to_uri_cache.get(vocab, {})


def bezeichnung_im_geladenen_vokabular(vocab: str, wert: str) -> str | None:
    """Das Label in der Schreibweise des Servers, auf das das SCHON GELADENE Vokabular diese
    Bezeichnung auflöst — wie die Filterauflösung, mit Beugung und als Wort in längerem Text
    (ohne bekannte Schreibweise der getroffene Schlüssel). Lädt nie selbst — für Prüfungen, die
    in jedem Zug laufen (Audit 2026-11-25, ``services/medientyp_pruefung``). Nicht geladen oder
    kein Treffer: ``None``."""
    # Zweites Review 10.12.: nach einem Wechsel gehören die Speicher dem alten Server
    if not _vokabular_des_servers() or not _label_cache_loaded.get(vocab):
        return None
    treffer = _fuzzy_lookup(_label_to_uri_cache.get(vocab, {}), wert or "")
    if not treffer:
        return None
    schluessel, uri = treffer
    return _uri_to_label.get(vocab, {}).get(uri) or schluessel


async def prewarm_vocabularies() -> None:
    """O3: Vokabular-Caches beim Backend-Start vorladen, damit schon der ERSTE
    Such-Turn warm ist (sonst mehrere MCP-Round-Trips beim ersten Nutzer).

    Lädt die fünf genutzten Vokabulare (seit Paket 11 L auch die Lizenz) parallel
    und best-effort: Fehler (z.B.
    MCP gerade kalt/nicht erreichbar) werden geschluckt — der bestehende
    Lazy-Fallback (``_ensure_label_cache`` beim ersten echten Bedarf) greift
    dann weiterhin. Die Result-TTL für ``lookup_wlo_vocabulary`` liegt bei 24h.
    """
    import asyncio as _asyncio
    vocabs = ["lrt", "discipline", "educationalContext", "userRole", "license"]
    results = await _asyncio.gather(
        *[_ensure_label_cache(v) for v in vocabs], return_exceptions=True,
    )
    loaded = sum(1 for v in vocabs if _label_cache_loaded.get(v))
    # zip parity: vocabs/results are equal-length by gather-construction, so
    # strict= is moot; keeping bare zip preserves the exact ALT bytes.
    failed = [v for v, r in zip(vocabs, results) if isinstance(r, Exception)]  # noqa: B905
    logger.info("vocabulary prewarm: %d/%d geladen%s", loaded, len(vocabs),
                f", fehlgeschlagen={failed}" if failed else "")  # log-ok: Vokabularnamen


def _fuzzy_lookup(cache: dict[str, str], needle: str) -> tuple[str, str] | None:
    """Best-effort label→URI lookup that tolerates LLM paraphrasing.

    Strategy:
    1. Exact match on normalized form ("Video" → cache["video"]).
    2. A cache key contained in the needle as a WHOLE word or word sequence, optionally with a
       German inflection ending ("interaktiv" in "interaktives material", "bild" in "bilder") —
       the longest such key wins (specific over generic), if the longest ones agree on one URI.
    3. The needle at a word start inside cache keys — only if all those keys point to ONE URI
       ("info" → "informatik"/"informationstechnologie"; not "sicherheit" → "arbeitssicherheit").
    Keys and needles shorter than :data:`_MIN_TEILWORT` never match partially.

    Review 2026-10-16 (#1), measured against the real vocabularies: without word boundaries short
    aliases hit inside other words — "Literatur"/"Sicherheit" → Informatik ("it"), "Realschule"
    → Schule, "Hörspiel" → Lernspiel, "Bildungsplan" → Bild; in Paket 11 J "Wirtschaft" became
    "Ernährung und Hauswirtschaft" (longest key containing the needle). Ambiguous values return
    ``None`` so the LLM fallback chooses from the full list.

    Returns (matched_key, uri) on hit, None otherwise.
    """
    if not needle:
        return None
    nn = _norm_label(needle)
    if not nn:
        return None
    if nn in cache:
        return nn, cache[nn]
    enthalten = [key for key in cache if len(key) >= _MIN_TEILWORT and _als_wort_in(key, nn)]
    if enthalten:
        laengste = max(len(key) for key in enthalten)
        kandidaten = [key for key in enthalten if len(key) == laengste]
        if len({cache[key] for key in kandidaten}) == 1:
            return kandidaten[0], cache[kandidaten[0]]
        return None
    if len(nn) < _MIN_TEILWORT:
        return None
    umfassend = [key for key in cache if key and re.search(rf"(?<!\w){re.escape(nn)}", key)]
    if umfassend and len({cache[key] for key in umfassend}) == 1:
        best = min(umfassend, key=len)
        return best, cache[best]
    return None


#: Wie beim MCP-Server (``vocabs.ts``): kürzere Teile treffen nie über ein Teilwort.
_MIN_TEILWORT = 4
_BEUGUNG = r"(?:e|em|en|er|es|n|s)?"


def _als_wort_in(key: str, text: str) -> bool:
    """``key`` steht in ``text`` als ganzes Wort (bzw. Wortfolge), höchstens mit Beugungsendung."""
    return re.search(rf"(?<!\w){re.escape(key)}{_BEUGUNG}(?!\w)", text) is not None


# ── LLM-gestütztes Vocab-Mapping (Fallback wenn fuzzy_lookup leer ausgeht) ──
#
# User-Eingaben sind nicht immer in unserer Vokabular-Form ("biology" statt
# "Biologie", "Mathe Klasse 11 Gym", "Naturwiss"). _fuzzy_lookup deckt
# Substring-Paraphrasen ab; für komplexere Mappings (Sprache, paraphrasierte
# Konzepte) holen wir den LLM dazu — pro (vocab, value)-Kombination einmal,
# dann gecacht.
_llm_vocab_cache: dict[tuple[str, str], str | None] = {}

# Eingaben, die offensichtlich keine Vokabular-Werte sind, sollten gar nicht
# erst beim LLM landen (verschwendet Tokens und Latenz). Sehr lange Strings,
# offensichtliche Sätze oder Whitespace-only werden hier abgewiesen.
_LLM_VOCAB_MIN_LEN = 2
_LLM_VOCAB_MAX_LEN = 80
_LLM_VOCAB_CACHE_MAX = 5000  # FIFO-Deckel gegen unbegrenztes Cache-Wachstum (Audit)


def _cache_vocab(cache_key: tuple[str, str], value: str | None) -> str | None:
    """LLM-Vocab-Ergebnis cachen mit FIFO-Größendeckel.

    ``_llm_vocab_cache`` wuchs sonst über die Prozesslaufzeit unbegrenzt (ein
    Eintrag je einzigartigem normalisiertem Wert). Bei Überschreitung wird der
    ÄLTESTE Eintrag verworfen (dict bewahrt Insertion-Order ab Py 3.7).
    """
    if cache_key not in _llm_vocab_cache and len(_llm_vocab_cache) >= _LLM_VOCAB_CACHE_MAX:
        _llm_vocab_cache.pop(next(iter(_llm_vocab_cache)), None)
    _llm_vocab_cache[cache_key] = value
    return value


async def _llm_vocab_match(vocab: str, value: str) -> str | None:
    """Use the chat LLM to map a free-form value to a vocabulary URI.

    Returns the URI on a confident match, ``None`` when the LLM declines.
    Cached per (vocab, normalized_value) — repeats only consume one LLM call
    across the whole process lifetime.
    """
    nv = _norm_label(value)
    if not nv:
        return None
    if len(nv) < _LLM_VOCAB_MIN_LEN or len(nv) > _LLM_VOCAB_MAX_LEN:
        return None
    cache_key = (vocab, nv)
    if cache_key in _llm_vocab_cache:
        return _llm_vocab_cache[cache_key]

    cache = _label_to_uri_cache.get(vocab) or {}
    if not cache:
        return None

    # Build a compact list of "<label or alias>: <uri>" — the LLM picks one.
    # We dedupe URIs since multiple aliases share the same URI.
    by_uri: dict[str, list[str]] = {}
    for key, uri in cache.items():
        by_uri.setdefault(uri, []).append(key)
    options_lines: list[str] = []
    for uri, aliases in by_uri.items():
        prim = aliases[0]
        rest = aliases[1:6]  # cap aliases to keep prompt small
        suffix = f" (also: {', '.join(rest)})" if rest else ""
        options_lines.append(f"- {prim}{suffix} → {uri}")
    options_text = "\n".join(options_lines)

    vocab_label = {
        "lrt": "learning resource type",
        "discipline": "school subject / discipline",
        "educationalContext": "educational level / Bildungsstufe",
        "userRole": "target user role",
    }.get(vocab, vocab)

    system = (
        "You are a strict vocabulary mapper for the WirLernenOnline (WLO) "
        f"taxonomy. Map a free-form user term to ONE entry from the list of "
        f"valid {vocab_label}s, or reply 'NONE' if no entry matches with "
        "reasonable confidence. Reply ONLY with the URI of the chosen entry "
        "(verbatim from the list) or the literal string 'NONE'. No prose, no "
        "punctuation."
    )
    user = (
        f"User term: {value!r}\n\n"
        f"Valid {vocab_label}s:\n{options_text}\n\n"
        "Pick the URI of the best matching entry, or reply 'NONE'."
    )

    quelle = _vokabular_quelle
    try:
        # Transport über die NEU-LLM-Fassade (Routing/Semaphore/Usage) statt
        # ALTs get_client()/get_chat_model() — LiteLLM hat kein persistentes
        # Client-Objekt; identische Anpassung wie in quick_replies_llm. Das
        # Modell löst chat_completion selbst über get_chat_model() auf.
        resp = await llm.chat_completion(
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=80,
            temperature=0,
            # K1e: Der Merkposten kommt aus dem ContextVar des Zuges, nicht als
            # Parameter — hierher führt keine Kette, die ihn tragen könnte
            # (Begründung in obs/usage.py). Ausserhalb eines Zuges ist er
            # ``None``, dann bucht niemand.
            usage_acc=current_turn_usage(),
            phase="vocab_match",
        )
        content = (resp.choices[0].message.content or "").strip()
    except Exception as e:
        # Nicht merken (Paket 10, Audit L-1): ein vorübergehender Fehler sperrte den
        # Wert sonst für die ganze Prozesslaufzeit als „kein Treffer“.
        logger.warning("LLM vocab-match for %s=%r failed: %s", vocab, value, e)
        return None
    if not _quelle_gilt_noch(quelle):
        return None  # die Liste gehörte dem alten Server

    if not content or content.upper() == "NONE":
        _cache_vocab(cache_key, None)
        logger.info("LLM declined vocab match: %s=%r", vocab, value)
        return None

    # Validate: must be one of the URIs we offered.
    valid_uris = set(by_uri.keys())
    # The model sometimes wraps the URI in quotes/backticks — strip light
    # decoration before comparing.
    candidate = content.strip().strip("`'\"<>")
    if candidate not in valid_uris:
        # Last resort: see if the response *contains* one of the URIs.
        for uri in valid_uris:
            if uri in candidate:
                candidate = uri
                break
        else:
            logger.warning(
                "LLM vocab-match returned non-URI for %s=%r: %s",
                vocab, value, inhalt(content),
            )
            _cache_vocab(cache_key, None)
            return None

    _cache_vocab(cache_key, candidate)
    logger.info("LLM resolved vocab %s=%r → %s", vocab, value, candidate)
    return candidate


_KLASSENANGABE = re.compile(r"^(?:klasse|kl\.?)\s*\d{1,2}$|^\d{1,2}\.?\s*klasse$")


async def _resolve_filter_uris(arguments: dict[str, Any]) -> dict[str, Any]:
    """Rewrite label-style filter values into URIs using vocabulary caches.

    The WLO MCP server accepts BOTH plain labels and full URIs for its
    filter params (learningResourceType, discipline, educationalContext,
    userRole). We still run a label→URI translation because:
      * it normalises paraphrased values ("Interaktives Material" → the
        canonical alias "interaktiv" → URI for Interaktives medium), and
      * URIs are unambiguous and less brittle to server-side label parsing.

    Leaves URIs untouched. Unresolvable labels are passed through — the
    server may still accept them (exact label match) or at worst return
    unfiltered results.
    """
    # Map the server's actual parameter names → vocabulary name used with
    # lookup_wlo_vocabulary. These are the REAL MCP param names (matched
    # against the server's tools/list schema), NOT our historical aliases.
    key_to_vocab = {
        "learningResourceType": "lrt",
        "discipline": "discipline",
        "educationalContext": "educationalContext",
        "userRole": "userRole",
    }
    out = dict(arguments)
    for key, vocab in key_to_vocab.items():
        val = out.get(key)
        if not isinstance(val, str) or not val:
            continue
        if val.startswith(("http://", "https://")):
            continue  # already a URI
        if vocab == "educationalContext" and _KLASSENANGABE.match(_norm_label(val)):
            # Review #4: der Server kennt „Klasse 7“ exakt; in der gekürzten Alias-Liste von
            # lookup_wlo_vocabulary (4 je Eintrag) fehlt sie — sonst kostete jede einen LLM-Aufruf.
            continue
        await _ensure_label_cache(vocab)
        cache = _label_to_uri_cache.get(vocab) or {}
        match = _fuzzy_lookup(cache, val)
        if match:
            matched_key, uri = match
            if matched_key == _norm_label(val):
                logger.info("resolved %s=%r → %s", key, val, uri)
            else:
                logger.info("resolved %s=%r via fuzzy %r → %s", key, val, matched_key, uri)
            out[key] = uri
            continue
        # Heuristik leer → LLM-Fallback. Greift bei paraphrasierten /
        # fremdsprachigen / nicht-canonical Eingaben ("sciences",
        # "Mathe Klasse 11 Gym", "Naturwiss"). Pro (vocab, value) genau
        # ein LLM-Call dank _llm_vocab_cache.
        llm_uri = await _llm_vocab_match(vocab, val)
        if llm_uri:
            out[key] = llm_uri
            continue
        logger.info("no URI for %s=%r (vocab=%s); passing label through", key, val, vocab)
    lizenz = out.get("license")
    if isinstance(lizenz, str) and lizenz.strip():
        await _ensure_label_cache("license")
        wert = lizenz_filter(_label_to_uri_cache.get("license") or {}, lizenz)
        if wert is None:
            # Paket M1 (MCP-Stand 2026-11-07): unverändert an den Server. Er löst Lizenzen nur
            # noch exakt auf und antwortet auf eine unbekannte ehrlich mit keinen Materialien und
            # Vorschlägen (``unresolvedFilters``). Weggelassen hätte die Suche UNGEFILTERT
            # geliefert, auch NC-/ND-Material, ohne Hinweis.
            logger.info("license=%r passt zu keinem Lizenzwert — geht unverändert an den Server",
                        lizenz)
        else:
            out["license"] = wert
    return out


# ── Tool-Preprocessor-Registry ─────────────────────────────────────────
# Map of MCP tool name → async preprocessor that mutates the call args
# BEFORE they reach the WLO server. Used to self-correct LLM mistakes
# (wrong UUIDs, label-as-URI mix-ups, etc.) without round-tripping back
# to the LLM via the Reflection-Loop. Each preprocessor takes a dict
# and returns a (possibly modified) dict; raising = pass through original.
#
# Defined at module-bottom so the resolver functions above are bound by
# the time this dict is built. ``call_mcp_tool`` looks up by tool name at
# every call.
TOOL_PREPROCESSORS: dict[str, Any] = {
    "search_wlo_content":      _resolve_filter_uris,
    "search_wlo_collections":  _resolve_filter_uris,
    "search_wlo_all":          _resolve_filter_uris,
    "search_wlo_within_collection": _resolve_filter_uris,
    "browse_collection_tree":  _resolve_browse_node_id,
    "get_collection_contents": _resolve_collection_node_id,
}
