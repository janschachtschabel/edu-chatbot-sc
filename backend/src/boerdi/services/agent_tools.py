"""Die Werkzeugliste der Agent-Schleife (A1).

Die Muster-Engine lässt ein Muster auswählen, welche Werkzeuge das Modell sieht
(``response_tool_selection._select_active_tools``). Die Agent-Schleife tut das
ausdrücklich nicht: sie gibt den GANZEN Katalog und überlässt die Wahl dem
Modell — das ist der Unterschied, um den es geht.

**Eine Regel wird trotzdem übernommen**, und zwar aus ``_nameable_tools``:
kuratierende Werkzeuge nur mit hinterlegtem Zugangsblock. Ohne ihn verweigert der
MCP-Server sie ohnehin; sie gar nicht erst anzubieten ist trotzdem richtig, weil
sonst ein Können angekündigt wird, das der nächste Schritt zurücknimmt.

``submit_result`` löst zwei Aufgaben mit einem Mittel: es ist das **saubere
Abbruchsignal** (der Agent sagt selbst, dass er fertig ist) und der Träger der
**strukturierten Ausgabe**. Gibt der Aufrufer ein ``result_schema`` mit, wird es
wörtlich zu den ``parameters`` des Feldes ``result``, und wir müssen über die
Struktur nichts wissen. „Bewerte die Sachrichtigkeit von 0–5" ist damit
ausdrückbar, ohne dass dieser Code je von Sachrichtigkeit gehört hat. Der
Anbieter erzwingt die Form NICHT (kein ``strict``): Die Schleife prüft das
Ergebnis gegen genau diese Parameter (``domain/ergebnis_schema``, Paket 4 A3).
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any

from boerdi.domain.host_capabilities import erlaubt
from boerdi.domain.inline_documents import dokument_werkzeug
from boerdi.domain.result_delivery import ergebnis_werkzeug
from boerdi.domain.werkzeug_freigabe import VORGABE_AUS, verborgen
from boerdi.domain.write_confirm import NUR_IM_ABLAUF
from boerdi.services.config_loader import load_mcp_servers
from boerdi.services.config_loader.mcp import _PRIMARY_ID
from boerdi.services.mcp import angebot, auth, fremdwerkzeuge, unbekannte_werkzeuge
from boerdi.services.mcp.auth import has_auth_token
from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS
from boerdi.ui_module.werkzeuge import modul_werkzeuge

#: Der Name, an dem die Schleife das Ende erkennt. Konstante statt Literal, weil
#: ihn zwei Module vergleichen (hier gebaut, in ``agent_loop`` erkannt).
SUBMIT_RESULT = "submit_result"

#: Werkzeuge, die ohne Pflege KEINEM Lauf angeboten werden — die Vorgabe der
#: Schalter je MCP-Server (:func:`verborgene_werkzeuge`); Begründung an
#: ``domain/werkzeug_freigabe.VORGABE_AUS``.
AUS_DEM_KATALOG = VORGABE_AUS


def verborgene_werkzeuge() -> frozenset[str]:
    """Was kein Pfad dem Modell reicht — je MCP-Server im Studio gepflegt
    (``werkzeuge_aus``), ohne Pflege :data:`AUS_DEM_KATALOG`. Dieselbe Menge für
    Agent-Schleife, Muster-Weg und die Werkzeugübersicht."""
    return verborgen(load_mcp_servers(), primaer_id=_PRIMARY_ID, vorgabe=AUS_DEM_KATALOG)

_SUBMIT_DESCRIPTION = (
    "Schliesse die Arbeit ab. Rufe dieses Werkzeug GENAU EINMAL, wenn du fertig "
    "bist — es beendet den Lauf. Solange du es nicht rufst, arbeitest du weiter. "
    "``text`` ist die Antwort in Prosa fuer einen Menschen. ``result`` traegt "
    "das maschinenlesbare Ergebnis; wer diesen Lauf gestartet hat, wertet es aus."
)

_TEXT_DESCRIPTION = (
    "Die Antwort in Prosa. Nenne, worauf du dich stuetzt, und sage ausdruecklich, "
    "was du NICHT pruefen konntest."
)

_FREE_RESULT_DESCRIPTION = (
    "Frei geformtes Ergebnis als Objekt. Ohne vorgegebenes Schema waehlst du die "
    "Schluessel selbst — nimm sprechende, und halte Werte, die verglichen werden "
    "sollen (Noten, Zaehlungen, Ja/Nein), aus dem Prosatext heraus."
)


def submit_result_tool(result_schema: dict[str, Any] | None = None) -> dict[str, Any]:
    """Das Abschluss-Werkzeug, wahlweise auf das Schema des Aufrufers geformt.

    Ohne Schema ist ``result`` ein freies Objekt und **freiwillig** — nicht jeder
    Auftrag hat ein strukturiertes Ergebnis. Mit Schema ist es **Pflicht**: wer
    eine Form verlangt hat, kann mit einer Antwort ohne sie nichts anfangen.
    """
    pflicht = ["text", "result"] if result_schema else ["text"]
    ergebnis = result_schema or {
        "type": "object",
        "description": _FREE_RESULT_DESCRIPTION,
    }
    return {
        "type": "function",
        "function": {
            "name": SUBMIT_RESULT,
            "description": _SUBMIT_DESCRIPTION,
            "parameters": {
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": _TEXT_DESCRIPTION},
                    "result": ergebnis,
                },
                "required": pflicht,
            },
        },
    }


def _mcp_werkzeuge(
    *, allow_curation: bool, blocked_tools: list[str] | None, tool_mode: str | None,
    fremd_nur_lesend: bool = False,
) -> list[dict[str, Any]]:
    """Die MCP-Werkzeuge eines Laufs: ohne verborgene, ohne kuratierende ohne
    Schreibrecht, ohne gesperrte, nur was der Modus der Einbettung erlaubt."""
    aus = verborgene_werkzeuge()
    # N3/N2: was nur der neuere Server kann (Sammlung per Titel, Werte hinzufügen) — angeboten
    # nur, wenn der bereitgestellte es führt.
    # Plan 2026-12-09: und nur, was der Server in seiner Werkzeugliste nennt (``gefuehrt``).
    tools = [angebot.nach_faehigkeit(t) for t in (*TOOL_DEFINITIONS, *angebot.zusaetzliche())
             if t["function"]["name"] not in aus and angebot.gefuehrt(t["function"]["name"])]
    if allow_curation and has_auth_token():
        # SW-3: ohne die Kuratier-Werkzeuge, die der bereitgestellte Server nicht führt.
        # Paket H: und nie eines, das nur ein Ablauf-Schritt mit Freigabe rufen darf.
        tools.extend(angebot.nach_faehigkeit(t) for t in CURATION_TOOL_DEFINITIONS
                     if t["function"]["name"] not in aus
                     and t["function"]["name"] not in NUR_IM_ABLAUF
                     and angebot.gefuehrt(t["function"]["name"]))
    # Paket 11 (E): Werkzeuge fremder MCP-Server, im eigenen Namensraum. Nutzer-Entscheid
    # 2026-12-04 („Allen anbieten“): alle angehakten, auch ohne Anmeldung — unabhängig von
    # ``allow_curation``/Schreibrecht (die gelten den WLO-Werkzeugen). Bremsen nur der Modus
    # ``read-only`` (unten) und ``fremd_nur_lesend`` (``/api/agent`` mit ``allow_curation=false``).
    fremd = fremdwerkzeuge.definitionen()
    if fremd_nur_lesend:
        lesend = fremdwerkzeuge.lesende_namen()
        fremd = [t for t in fremd if t["function"]["name"] in lesend]
    tools.extend(fremd)
    # Plan 2026-12-17, Teil B: unbekannte Werkzeuge des Hauptservers — lesende wie fremde,
    # schreibende (im Studio eingeschaltet) nur in einem Lauf, der schreiben darf, mit persönlicher
    # Anmeldung; nie, wenn nur Lesendes verlangt ist. Modus und Sperre gelten unten wie für alle.
    tools.extend(unbekannte_werkzeuge.definitionen(
        schreiben=allow_curation and not fremd_nur_lesend and auth.has_personal_auth()))
    if blocked_tools:
        gesperrt = set(blocked_tools)
        tools = [t for t in tools if t["function"]["name"] not in gesperrt]
    if tool_mode:
        lesend = fremdwerkzeuge.lesende_namen()
        tools = [t for t in tools
                 if erlaubt(t["function"]["name"], tool_mode, lesende_fremde=lesend)]
    return tools


def angebotene_mcp_werkzeuge(
    *, allow_curation: bool, blocked_tools: list[str] | None, tool_mode: str | None,
    fremd_nur_lesend: bool = False,
) -> frozenset[str]:
    """Die Namen der MCP-Werkzeuge, die ein Lauf mit diesen Angaben angeboten bekommt.

    Für den Vorabruf des Chat-Zugs (Paket 9, Review Paket 7 MAJOR 11): er holte
    ``get_skill_registry`` auch, wenn das Studio es verborgen oder die Sicherheit es
    gesperrt hatte — vorgeholt wird nur, was der Lauf selbst rufen dürfte.
    """
    return frozenset(t["function"]["name"] for t in _mcp_werkzeuge(
        allow_curation=allow_curation, blocked_tools=blocked_tools, tool_mode=tool_mode,
        fremd_nur_lesend=fremd_nur_lesend))


def build_agent_tools(
    *,
    result_schema: dict[str, Any] | None = None,
    allow_curation: bool = True,
    blocked_tools: list[str] | None = None,
    include_submit: bool = True,
    include_ergebnis: bool = False,
    include_dokument: bool = False,
    ui_module: Collection[str] | None = None,
    tool_mode: str | None = None,
    wissen_tool: dict[str, Any] | None = None,
    antwort_tool: dict[str, Any] | None = None,
    ablauf_tools: list[dict[str, Any]] | None = None,
    lese_tool: dict[str, Any] | None = None,
    vorlage_tool: dict[str, Any] | None = None,
    fremd_nur_lesend: bool = False,
) -> list[dict[str, Any]]:
    """Der volle Katalog plus ``submit_result``.

    ``fremd_nur_lesend`` (Nutzer-Entscheid 2026-12-04) nimmt von fremden Servern nur die als
    lesend ausgezeichneten — gesetzt nur von ``/api/agent`` mit ``allow_curation=false``; der
    Chat bietet allen alle angehakten an, getrennt von ``allow_curation``.

    ``antwort_tool`` (Plan 2026-09-30) legt ``respond_to_user`` dazu — die
    Antwort samt Schnellantworten in einem Aufruf, gebaut von
    ``domain/antwort_werkzeug``. Eine Ziellinie wie ``submit_result`` und
    deshalb wie die anderen virtuellen Werkzeuge nach Sperre und Modus.

    ``allow_curation=False`` nimmt die kuratierenden Werkzeuge auch dann heraus,
    wenn eine Anmeldung vorliegt — ein Gastgeber darf einen rein lesenden Lauf
    verlangen, und eine Qualitaetspruefung aendert nichts.

    ``blocked_tools`` (A4c-2b) ist die Werkzeug-Sperre aus Safety/Policy. Der
    Chat-Zug bringt sie mit, der Agent-Endpunkt seit AG-4 Teil B aus seinem
    eigenen Gate (``agent_gate``). Sie greift VOR ``submit_result``, denn das Abschluss-Werkzeug ist
    virtuell — es geht nie an den MCP und darf nicht sperrbar sein, sonst nimmt
    eine Sperre dem Lauf seine Ziellinie.

    ``include_submit=False`` (A4c-2b) laesst es ganz weg: im Chat liest niemand
    das strukturierte ``result``, und seine Beschreibung verlangt einen
    zusaetzlichen Modellzug, nur um zu sagen, was die Prosa-Antwort schon sagt.
    ``run_agent_loop`` endet dort ueber ``stop_reason='text'``.

    ``include_ergebnis`` (J1) legt ``liefere_ergebnis`` dazu — den Kanal des
    **Chat-Zuges** fuer das maschinenlesbare Ergebnis. Er schliesst sich mit
    ``include_submit`` aus, und das ist Absicht: ``submit_result`` beendet den
    Lauf, ``liefere_ergebnis`` nicht. Beide zugleich hiessen zwei Ziellinien —
    und die schnellere naehme der Prosa ihren Zug, also genau das, wogegen J1
    gebaut ist. Der Chat-Zug nimmt den zweiten, ``/api/agent`` den ersten.

    ``tool_mode`` (O-A) ist die Erlaubnis der EINBETTUNG: ``read-only`` nimmt die
    schreibenden Werkzeuge heraus, ``curate`` zusaetzlich den Blick nach draussen
    (Wikipedia, fremde Adressen), ``full`` und ``None`` lassen alles. Er steht
    neben ``allow_curation`` und nicht an seiner Stelle, weil die beiden
    verschiedene Fragen beantworten: jener „darf in diesem LAUF geschrieben
    werden", dieser „was hat der GASTGEBER erlaubt". Ein Browser-Plugin, das den
    Chatbot als Kuratierungswerkzeug fahren will, sagt es hier — und dasselbe
    Wort erreicht ueber ``domain/host_capabilities.prompt_block`` das Modell,
    damit es nicht verspricht, was ihm gleich fehlt. Der Filter greift VOR den
    virtuellen Werkzeugen: eine Anzeige-Entscheidung darf dem Lauf nicht seine
    Ziellinie nehmen.

    ``wissen_tool`` (P) legt die interne Wissensdatenbank dazu — gebaut von
    ``agent_knowledge.wissen_werkzeug`` aus der gepflegten Bereichsliste. Als
    fertige Erklaerung und nicht als Bereichsliste, damit dieses Modul nichts
    ueber RAG wissen muss. Virtuell wie die anderen: nicht sperrbar, denn ein
    Bestand in der eigenen Datenbank ist keine Gefahr, die eine Sperre abwendet.

    ``include_dokument`` (D2) legt ``ui_inhaltsrahmen`` dazu — das Werkzeug, mit
    dem das Modell ein fertiges Arbeitsergebnis als eigene Box LIEFERT, statt
    dass ``turn_persist`` es aus dem Antworttext rät. Der Chat-Zug setzt es,
    ``/api/agent`` nicht: dort liest niemand eine Box, und die Beschreibung
    kostete nur Prompt. Es steht **nach** dem Sperrfilter und ist damit nicht
    sperrbar — dieselbe Begründung wie bei den beiden anderen virtuellen: eine
    Sperre darauf verhinderte keine Gefahr, sie nähme dem Lauf nur die
    Möglichkeit, sein Ergebnis auszuliefern.

    ``ui_module`` (U1-d1) legt die allgemeinen UI-Modul-Werkzeuge dazu — jedes Katalog-Modul mit
    ``agent: true`` außer dem Inhaltsrahmen (oben) und den abgeleiteten
    (``ui_module/werkzeuge.modul_werkzeuge``), aber nur die genannten: die Module, die das Widget
    meldet (``Environment.ui_module``, Review U1-d1) und die das Studio dem Agenten lässt (U1-f,
    Seite „UI-Module“). Virtuell und nicht sperrbar wie das Dokument;
    der Chat-Zug reicht die Meldung durch, ``/api/agent`` nicht (dort zeigt niemand einen Block).

    ``ablauf_tools`` (Paket A2a, AS-5a) legt je vorschlagbarem Ablauf ein Werkzeug
    ``ablauf-<id>`` dazu — gebaut von ``services/ablauf/vorschlag.werkzeuge`` aus den aktiven
    Abläufen mit Auslöser ``agent``. Virtuell und nicht sperrbar: sie rufen nichts, sie setzen nur
    einen Knopf.

    ``vorlage_tool`` (Materialvorlagen 2026-12-07) legt ``material_vorlage`` dazu — gebaut von
    ``services/material_vorlage.definition``, ``None``, wenn das Studio es abgeschaltet hat.
    Virtuell und nicht sperrbar wie ``wissen_suchen``: es liest nur gepflegte Vorlagen.

    ``list(TOOL_DEFINITIONS)`` und nicht die Modul-Globale selbst: unten wird
    angehaengt, und eine Referenz schriebe in den Katalog. Genau so wuchs er im
    E2-Fund bei jedem Zug um einen Eintrag.

    **``search_skill`` faellt von Haus aus heraus** (Nutzer-Entscheid 2026-08-13).
    Der Weg zu einer Anleitung fuehrt ueber die Sammlung, die sie freigegeben
    hat, nicht ueber eine freie Suche. Gemessen am selben Tag: mit der nodeId
    einer Fachsammlung liefert das Werkzeug ohnehin nichts (die Anleitungen
    liegen im Arbeitsbereich, die Sammlung fuehrt nur die Freigabeliste) — und
    es sagt dem Modell dann, das Nichts sei normal. Seit Paket 7 (S5) schaltet
    das Studio je MCP-Server ein und aus, auch schreibende Werkzeuge.
    """
    tools = _mcp_werkzeuge(allow_curation=allow_curation, blocked_tools=blocked_tools,
                           tool_mode=tool_mode, fremd_nur_lesend=fremd_nur_lesend)
    # Plan 2026-11-11, TW-3: Abläufe vor den Modulen — ein passender Ablauf geht vor
    tools.extend(ablauf_tools or [])
    if wissen_tool:
        tools.append(wissen_tool)
    # Plan 2026-11-16, Durchtest TG-7 (M2): ``dokument_lesen`` — nur mit einem lesbaren Dokument der
    # Sitzung (``services/dokument_lesen``). Virtuell und nicht sperrbar wie ``wissen_suchen``: es
    # liest nur, was die Person selbst hochgeladen hat, geprüft und gerahmt.
    if lese_tool:
        tools.append(lese_tool)
    if vorlage_tool:
        tools.append(vorlage_tool)
    if include_dokument:
        tools.append(dokument_werkzeug())
    if ui_module:
        # Module mit Datenquelle (U1-e) nur, wenn ihr Werkzeug in diesem Lauf angeboten ist:
        # eine Sperre auf ``browse_collection_tree`` gilt auch für den Themenbaum.
        tools.extend(modul_werkzeuge(ui_module, verfuegbar={t["function"]["name"] for t in tools},
                                     fuer="agent"))
    if include_submit:
        tools.append(submit_result_tool(result_schema))
    if include_ergebnis:
        tools.append(ergebnis_werkzeug(result_schema))
    if antwort_tool:
        tools.append(antwort_tool)
    return tools
