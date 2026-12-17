"""Die Werkzeugliste des Agenten mit ihren Sperren — für das Studio (ST-8b).

Bis hier stand nirgends, welche Werkzeuge der Agent in einem Chat-Zug bekommt
und was ihm eines davon nehmen kann. Einzelne Werkzeuge nehmen ihm drei Stellen:
das Regex-Gate bei persönlichen Daten in der Nachricht, die Policy-Regeln
(``block_tools``) und der ``tool-mode`` der Einbettung. Diese Liste setzt sie
nebeneinander, gebaut aus denselben Quellen wie der Zug: dem Katalog von
``build_agent_tools``, der Sperrliste des Gates und den gepflegten Bereichen. Sie
ändert nichts und hat keine eigene Einstellung — jede Sperre wird weiter dort
gepflegt, wo sie wirkt.

**Krise, Drohung und die harte Sperre der Moderation stehen nicht darin**
(Review-Befund 2026-09-27). Sie erzwingen ein Schutzmuster, und dann antwortet
nicht die Schleife (SF-1, ``engine_choice.zug_laeuft_ueber_die_schleife``) — der
Zug hat gar kein Agent-Werkzeug. Ihre Sperrlisten (``SPERRE_KRISE``,
``crisis_blocked_tools``) daneben zu nennen hieße, die Schleife liefe mit dem
Rest weiter. Das Studio sagt es über der Tabelle.

**„Angeboten" meint einen gewöhnlichen Chat-Zug:** ohne Sicherheitsbefund, ohne
Policy-Treffer, ohne Einschränkung der Einbettung. Die Sperren sagen, was
davon abweichen kann; ob eine davon in einem bestimmten Zug griff, steht in
dessen Spur (``safety.blocked_tools`` im Debug-Block).

Nicht dabei: ``submit_result``. Es gehört dem Auftrags-Endpunkt ``/api/agent``;
ein Chat-Zug bekommt es nie.

**UI-Module als Werkzeuge** (U1-d2): eingebaut wie das Dokument, aber nur, wenn das Widget das
Modul meldet (``environment.ui_module``). „Angeboten" meint hier das heutige Widget, das alle
seine Module meldet; die Sperre ``widget_module`` sagt, wer sie nicht bekommt (ältere Widgets,
Gastanwendungen mit eigenem Client, der Studio-Probelauf). Ein Modul mit Datenquelle (U1-e) trägt
dazu ``data_source`` mit dem Werkzeug: fehlt dieses im Angebot, fehlt das Modul mit. Ist ein Modul
auf der Studio-Seite „UI-Module“ abgeschaltet (U1-f) — ganz oder nur für den Agenten —, trägt es
``studio_off``; ein Code für beide Fälle, der Studio-Text sagt deshalb nur „abgeschaltet“.
"""

from __future__ import annotations

from typing import Any

from boerdi.domain.eingebaute_werkzeuge import MIT_WARNUNG, SCHALTBAR
from boerdi.domain.host_capabilities import KURATIEREND, LESEND, erlaubt
from boerdi.domain.inline_documents import dokument_werkzeug
from boerdi.domain.mcp_herkunft import anzeige_adresse
from boerdi.domain.result_delivery import ergebnis_werkzeug
from boerdi.domain.unbekanntes_werkzeug import (
    PRIMAER_ID,
    UEBER_BUDGET,
    WERKZEUGE_HOECHSTENS_IM_ANGEBOT,
    Unbekannt,
)
from boerdi.domain.write_confirm import NUR_IM_ABLAUF
from boerdi.services import betriebsschalter, dokument_lesen, material_vorlage
from boerdi.services.ablauf import ausloeser, server_luecken
from boerdi.services.ablauf.vorschlag import PRAEFIX as ABLAUF_PRAEFIX
from boerdi.services.agent_knowledge import WISSEN_SUCHEN, wissen_werkzeug
from boerdi.services.agent_tools import build_agent_tools, verborgene_werkzeuge
from boerdi.services.config_loader import load_policy_config, load_rag_config
from boerdi.services.config_loader.mcp import hauptserver_vertrag
from boerdi.services.mcp import (
    angebot,
    faehigkeiten,
    fremdwerkzeuge,
    transport,
    unbekannte_werkzeuge,
)
from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS
from boerdi.services.safety.regex_gate import SPERRE_PERSOENLICH
from boerdi.services.schreibrecht import schreiben_erlaubt
from boerdi.ui_module import datenquelle, schalter
from boerdi.ui_module import katalog as modul_katalog
from boerdi.ui_module.werkzeuge import modul_werkzeug_titel, werkzeug_aus_manifest


def _policy_sperren(cfg: dict[str, Any]) -> dict[str, list[str]]:
    """Werkzeug → Kennungen der Regeln, die es sperren (Reihenfolge der Datei).

    Ohne ``id`` heißt eine Regel wie in ``domain/policy.assess_policy``.
    """
    sperren: dict[str, list[str]] = {}
    for regel in cfg.get("rules") or []:
        wirkung = (regel or {}).get("effect") or {}
        for name in wirkung.get("block_tools") or []:
            sperren.setdefault(name, []).append(str(regel.get("id") or "policy-rule"))
    return sperren


def _sperren(name: str, art: str, policy: dict[str, list[str]],
             verborgen: frozenset[str], lesende_fremde: frozenset[str] = frozenset()) -> list[dict]:
    if name in NUR_IM_ABLAUF:
        # Paket H: nie im Angebot der KI — nur ein Ablauf-Schritt mit Freigabe ruft es
        return [{"code": "workflow_only"}]
    if name in verborgen:
        # Paket 7 (S5): im Studio je MCP-Server abgeschaltet — von Haus aus
        # ``search_skill``. Dort ist es auch wieder einzuschalten.
        return [{"code": "hidden"}]
    sperren: list[dict[str, Any]] = []
    if art == "curation":
        sperren.append({"code": "needs_access"})
    modi = [modus for modus in (LESEND, KURATIEREND)
            if not erlaubt(name, modus, lesende_fremde=lesende_fremde)]
    if modi:
        sperren.append({"code": "tool_mode", "modes": modi})
    if name in SPERRE_PERSOENLICH or art == "external":
        sperren.append({"code": "safety_fixed", "signals": ["pii"]})
    if name in policy:
        sperren.append({"code": "policy", "rules": policy[name]})
    return sperren


def _unbekannt_zeile(w: Unbekannt, angeboten: set[str],
                     policy: dict[str, list[str]]) -> dict[str, Any]:
    """Teil B: ein unbekanntes Werkzeug des Hauptservers. Lesende sind ab Werk an
    (``werkzeuge_aus``), schreibende ab Werk aus (``werkzeuge_an``); was über dem Budget liegt
    oder verworfen wird, steht mit Grund da."""
    eigene: list[dict[str, Any]] = []
    if not w.an:
        eigene.append({"code": "hidden" if w.lesend else "off_by_default"})
    elif w.grund == UEBER_BUDGET:
        eigene.append({"code": "over_budget", "limit": WERKZEUGE_HOECHSTENS_IM_ANGEBOT})
    elif w.grund:
        eigene.append({"code": "discarded", "reason": w.grund})
    if not w.lesend:
        eigene.append({"code": "needs_access"})
    fn = (w.definition or {}).get("function") or {}
    return {
        "name": w.modellname, "kind": "server_extra",
        "description": fn.get("description") or "",
        "parameters": fn.get("parameters"),
        "offered": w.modellname in angeboten,
        "locks": [*eigene, *_sperren(w.modellname, "external", policy, frozenset(),
                                     frozenset({w.modellname}) if w.lesend else frozenset())],
        "server_id": PRIMAER_ID, "tool": w.name, "writes": not w.lesend,
        "destructive": w.zerstoerend, "two_step": w.zweistufig,
    }


def _virtuell(werkzeug: dict[str, Any] | None, name: str, angeboten: set[str],
              bedingung: str | None) -> dict[str, Any]:
    """Nicht sperrbar: ``build_agent_tools`` hängt sie nach dem Sperrfilter an."""
    return {
        "name": name, "kind": "virtual",
        "description": werkzeug["function"]["description"] if werkzeug else "",
        "parameters": werkzeug["function"].get("parameters") if werkzeug else None,
        "offered": name in angeboten,
        "locks": [{"code": bedingung}] if bedingung else [],
    }


def _schalter(zeile: dict[str, Any], aus: frozenset[str]) -> dict[str, Any]:
    """Plan 2026-12-11 (W1): ``switch`` sagt dem Studio, wo der Schalter der Zeile steht —
    ``engine`` für die eingebauten aus :data:`SCHALTBAR`; sonst ``None`` (Schalter anderswo bzw.
    der der MCP-Server)."""
    name = zeile["name"]
    if name not in SCHALTBAR:
        return {**zeile, "switch": None, "switch_on": None, "switch_warn": False}
    an = name not in aus
    if not an:
        zeile = {**zeile, "offered": False,
                 "locks": [*zeile["locks"], {"code": "switched_off"}]}
    return {**zeile, "switch": "engine", "switch_on": an, "switch_warn": name in MIT_WARNUNG}


def _modul_zeile(manifest: dict[str, Any], angeboten: set[str]) -> dict[str, Any]:
    """Ein UI-Modul: nur, wenn das Widget es meldet — mit Datenquelle zusätzlich nur, wenn deren
    Werkzeug angeboten ist (Review U1-e, Befund 8: sonst hieße der Grund fälschlich „Widget“)."""
    zeile = _virtuell(werkzeug_aus_manifest(manifest), manifest["name"], angeboten,
                      "widget_module")
    if quelle := datenquelle.werkzeug(manifest):
        zeile["locks"].append({"code": "data_source", "tool": quelle})
    # U1-f: nur wenn es im Studio gerade abgeschaltet ist (wie ``hidden`` bei Server-Werkzeugen).
    if not schalter.fuer_agent(manifest["name"]):
        zeile["locks"].append({"code": "studio_off"})
    return zeile


def _parameter_luecke(definition: dict[str, Any]) -> list[dict[str, Any]]:
    """Plan 2026-12-09: Parameter unserer Definition, die der Server an diesem Werkzeug nicht nennt
    — sie bietet der Chatbot dem Modell nicht an (``angebot.zugeschnitten``)."""
    def _namen(d: dict[str, Any]) -> set[str]:
        return set((d["function"].get("parameters") or {}).get("properties") or {})

    fehlt = sorted(_namen(definition) - _namen(angebot.zugeschnitten(definition)))
    return [{"code": "server_params", "params": fehlt}] if fehlt else []


def server_angaben() -> dict[str, Any]:
    """Der angebundene Hauptserver mit den Katalog-Werkzeugen, die er nicht führt (S12)."""
    return _server([d["function"]["name"]
                    for d in (*TOOL_DEFINITIONS, *CURATION_TOOL_DEFINITIONS)])


def _server(katalog: list[str]) -> dict[str, Any]:
    """Der angebundene Hauptserver, wie der Chatbot ihn sieht (Werkzeugverwaltung)."""
    bekannt = faehigkeiten.bekannt()
    return {
        "url": anzeige_adresse(transport.resolve_mcp_url(None)),
        "software": faehigkeiten.software(),
        "line": faehigkeiten.linie(),
        "contract": hauptserver_vertrag(),
        "detected_line": faehigkeiten.erkannte_linie() if bekannt else None,
        "known": bekannt,
        "tool_count": len(faehigkeiten.stand()),
        "fetched_at": faehigkeiten.abgerufen_um(),
        "catalog_missing": sorted(n for n in katalog if not faehigkeiten.kennt_werkzeug(n))
        if bekannt else [],
    }


#: ``ausloeser.fehlt`` → Sperre der Zeile.
_VORAUSSETZUNG: dict[str, str] = {
    "anmeldung": "needs_sign_in",
    "dokument_lesen": "document_reading_off",
    "unbekannt": "unknown_precondition",
}


def _ablauf_zeilen(lang: str) -> list[dict[str, Any]]:
    """Plan 2026-12-09: aktive Abläufe als Werkzeuge (``ablauf-<id>``) — angeboten nur mit Auslöser
    ``agent`` und erfüllten Voraussetzungen; ``server_lacks`` nennt die fehlenden Werkzeuge."""
    vorgeschlagen = {a.id for a in ausloeser.vorschlaege()}
    zeilen = []
    for ablauf in ausloeser.katalog():
        if not ablauf.aktiv:
            continue
        sperren: list[dict[str, Any]] = []
        if not any(a.art == "agent" for a in ablauf.ausloeser):
            sperren.append({"code": "no_agent_trigger"})
        if fehlt := server_luecken.fehlende_werkzeuge(ablauf):
            sperren.append({"code": "server_lacks", "tools": fehlt})
        # Review 10.12., Befund 6: die übrigen Voraussetzungen — so, wie sie für eine Person ohne
        # Anmeldung stehen (das Studio trägt keine)
        if code := _VORAUSSETZUNG.get(ausloeser.fehlt(ablauf, person=False, server=False) or ""):
            sperren.append({"code": code})
        zeilen.append({
            "name": ABLAUF_PRAEFIX + ablauf.id, "kind": "workflow",
            "description": ablauf.titel.get(lang) or next(iter(ablauf.titel.values()), ablauf.id),
            "offered": ablauf.id in vorgeschlagen, "locks": sperren})
    return zeilen


def werkzeugliste(lang: str = "de") -> dict[str, Any]:
    """Alle Werkzeuge eines Chat-Zugs im Agent-Modus, je mit Art und Sperren. ``lang``: Sprache
    der Ablauftitel."""
    aus = betriebsschalter.eingebaute_aus()
    wissen = wissen_werkzeug(load_rag_config())
    # Wie im Chat-Zug (Paket 7, S4): schreibend nur mit Schreibrecht. Eine
    # Studio-Anfrage trägt keine persönliche Anmeldung — die Liste zeigt also,
    # was ein Zug ohne Anmeldung bekommt; mit Anmeldung kämen sie dazu.
    module = list(modul_werkzeug_titel())
    manifeste = modul_katalog.katalog()
    vorlage = material_vorlage.definition()
    angeboten = {t["function"]["name"] for t in build_agent_tools(
        include_submit=False, include_dokument="ui_inhaltsrahmen" not in aus,
        wissen_tool=None if "wissen_suchen" in aus else wissen,
        allow_curation=schreiben_erlaubt(), ui_module=module, vorlage_tool=vorlage)}
    policy = _policy_sperren(load_policy_config())
    fremd = fremdwerkzeuge.fuer_die_uebersicht()
    fremd_an = {d["function"]["name"] for d in fremdwerkzeuge.definitionen()}
    # Abgeschaltete Fremdwerkzeuge bleiben als Zeile stehen (Review Paket 15, #1): der Schalter
    # steht nur auf der Seite „Werkzeuge“ — ohne Zeile ließe es sich nie wieder einschalten.
    verborgen = verborgene_werkzeuge() | {
        w.modellname for w in fremd if w.modellname not in fremd_an}

    zeilen: list[dict[str, Any]] = []
    for art, katalog in (("read", TOOL_DEFINITIONS), ("curation", CURATION_TOOL_DEFINITIONS)):
        for definition in katalog:
            name = definition["function"]["name"]
            zeilen.append({
                "name": name, "kind": art,
                "description": definition["function"]["description"],
                # W2: die Parameter, wie das Modell sie sieht (auf den Server zugeschnitten)
                "parameters": angebot.nach_faehigkeit(definition)["function"].get("parameters"),
                "offered": name in angeboten,
                # SW-3: ein Katalog-Werkzeug, das der bereitgestellte Server nicht führt.
                "locks": [*_sperren(name, art, policy, verborgen),
                          *([] if angebot.gefuehrt(name) else [{"code": "server_lacks"}]),
                          *_parameter_luecke(definition)],
            })
    # N4 (Review, m1), SW-1: Lesewerkzeuge, die in keinem der beiden Kataloge stehen — angeboten
    # werden sie nur, wenn der bereitgestellte Server sie führt (``server_lacks``); sonst eine
    # Zeile wie jedes Lesewerkzeug, mit Schalter und Sperren.
    for modul in angebot.BEDINGT_LESEND:
        bedingt = modul.DEFINITION["function"]
        zeilen.append({
            "name": bedingt["name"], "kind": "read", "description": bedingt["description"],
            "parameters": bedingt.get("parameters"),
            "offered": bedingt["name"] in angeboten,
            "locks": [*_sperren(bedingt["name"], "read", policy, verborgen),
                      *([] if modul.angeboten() else [{"code": "server_lacks"}])],
        })
    # Paket 11 (E): Werkzeuge fremder MCP-Server als eigene Art (seit 2026-12-04 alle nicht
    # abgewählten, auch ohne ``read_only``). Server und Originalname reisen mit (Review-Runde 2):
    # der Modellname ist bereinigt und gekürzt, das Studio fände den Schalter daraus nicht
    # zuverlässig wieder.
    for w in fremd:
        zeilen.append({
            "name": w.modellname, "kind": "external",
            "description": w.definition["function"]["description"],
            "parameters": w.definition["function"].get("parameters"),
            "offered": w.modellname in angeboten,
            # Nutzer-Entscheid 2026-12-04: allen angeboten, auch ohne Anmeldung — kein
            # ``needs_access``; nur der Modus ``read-only`` sperrt nicht lesende.
            "locks": _sperren(w.modellname, "external", policy, verborgen,
                              frozenset({w.modellname}) if w.read_only else frozenset()),
            "server_id": w.server_id, "tool": w.name,
        })
    # Plan 2026-12-17, Teil B: unbekannte Werkzeuge des Hauptservers — alle, auch abgeschaltete
    # und über dem Budget, damit man sie schalten kann.
    zeilen += [_unbekannt_zeile(w, angeboten, policy) for w in unbekannte_werkzeuge.alle()]
    dokument = dokument_werkzeug()
    ergebnis = ergebnis_werkzeug(None)
    zeilen += [
        _virtuell(wissen, WISSEN_SUCHEN, angeboten, "knowledge_areas"),
        # Plan 2026-11-16, Durchtest TG-7 (M2): nur mit einem gelesenen Dokument der Sitzung —
        # die Beschreibung mit einem Platzhalter statt echter Namen
        _virtuell(dokument_lesen.definition([("…", "…")]), dokument_lesen.WERKZEUG, angeboten,
                  "session_document"),
        _virtuell(dokument, dokument["function"]["name"], angeboten, None),
        # Materialvorlagen 2026-12-07: abschaltbar im Panel „Materialtypen“; abgeschaltet bleibt
        # die Zeile stehen (mit Sperre), sonst fände man den Weg zum Schalter nicht.
        _virtuell(material_vorlage.definition(trotz_schalter=True), material_vorlage.WERKZEUG,
                  angeboten, None if vorlage else "material_templates_off"),
        # Nur wenn der Gastgeber ein ``result_schema`` erklärt (J1).
        _virtuell(ergebnis, ergebnis["function"]["name"], angeboten, "host_schema"),
        # U1-d2: nur, wenn das Widget das Modul meldet (Modulkopf).
        *(_modul_zeile(manifeste[name], angeboten) for name in module),
        *_ablauf_zeilen(lang),
    ]
    zeilen = [z if "parameters" in z else {**z, "parameters": None} for z in zeilen]
    return {"tools": [_schalter(z, aus) for z in zeilen], "server": server_angaben()}
