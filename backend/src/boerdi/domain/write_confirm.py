"""Bestätigungs-Wall vor den kuratierenden MCP-Werkzeugen (E1).

Jedes schreibende Werkzeug des WLO-MCP-Servers ist zweistufig: ohne
``confirmToken`` schreibt es nichts, sondern liefert die Vorschau der Änderung
plus einen Schlüssel; erst ein zweiter Aufruf mit diesem Schlüssel führt aus.
Der Schlüssel ist an den Fingerabdruck der Änderung gebunden, gilt zehn Minuten
und genau einmal (``services/write/confirm.ts`` des Servers).

**Was diese Bindung leistet und was nicht.** Sie verhindert, dass eine
genehmigte Änderung gegen eine andere eingetauscht wird — der Server nennt genau
diesen Angriff. Sie verhindert *nicht*, dass derselbe Aufrufer beide Schritte
macht. Der Server nimmt an, zwischen Vorschau und Bestätigung stehe ein Mensch.
Bei einem Chat-Client, dessen Werkzeugschleife fünf Iterationen pro Zug fährt,
steht dort niemand: das Modell könnte die Vorschau holen, den Schlüssel aus der
eigenen Nachrichtenkette lesen und im selben Zug bestätigen.

**Der Wall setzt den Menschen wieder ein, an der einzigen Stelle, an der er im
Chat sicher steht: am Zugwechsel.** Zwei Regeln tragen ihn:

1. *Das Modell sieht den Schlüssel nie und setzt ihn nie.* Ein mitgeschickter
   ``confirmToken`` wird entfernt (:func:`strip_confirm_token`), und der
   Schlüssel wird aus dem Vorschautext geschnitten, bevor dieser in die
   Nachrichtenkette geht (:func:`redact_confirm_token`).
2. *Eingesetzt wird er nur von uns, nur für dasselbe Vorhaben, nur in einem
   späteren Zug.* Die ersten beiden Bedingungen prüft :func:`token_for` bzw.
   :func:`confirmed_args`; die dritte kann dieses Modul nicht prüfen, weil es
   keinen Zugbegriff hat — sie liegt bei den Nähten.

**Es gibt zwei Nähte, und sie tragen die Zug-Regel verschieden.**

* ``services/write_approval`` (S5, der Regelweg) — löst die Abnahme
  deterministisch ein, bevor der Klassifikator läuft. Er braucht keinen
  Schnappschuss: sein ``session_state`` kommt aus der Datenbank, enthält also
  ausschliesslich Vorgänge **früherer** Züge. Ein in diesem Zug entstandener
  kann dort gar nicht auftauchen.
* ``services/tool_loop`` (der Weg über das Modell) — liest den offenen Vorgang
  als **Schnappschuss beim Zug-Eintritt**. Eine Vorschau, die weiter unten im
  selben Zug entsteht, steht nicht darin und ist damit in diesem Zug nicht
  bestätigbar. Ohne diesen Schnappschuss könnte das Modell in fünf Iterationen
  beide Schritte selbst gehen.

Die Trennung ist Absicht: hier wohnt die *Identität eines Vorhabens*, dort die
*Zeit*. Wer die Zug-Regel sucht, findet sie an den Nähten und nicht hier.

**Und eine dritte Stelle muss mitspielen, ohne es zu wissen:** auf dem Weg zum
Server läuft ``services/mcp/tool_args.validate_tool_args``. Der Schlüssel steht
in keinem Argument-Modell (siehe :data:`CONFIRM_TOKEN_FIELD`) und fiel dort bis
2026-08-15 stillschweigend heraus — womit jede Ausführung wieder eine Vorschau
wurde. Wer die Argumentprüfung anfasst, fasst diesen Weg mit an.

**Welche der beiden Regeln trägt.** Regel 1 zerfällt in zwei Hälften, und sie
sind ungleich wichtig. Das Entfernen auf dem **Hinweg** ist die Zusicherung: was
das Modell nicht absetzen kann, kann es nicht auslösen — das gilt unabhängig
davon, was es gesehen hat. Das Herausschneiden auf dem **Rückweg** ist
Tiefenstaffelung: es hält den Schlüssel aus Nachrichtenkette und Protokoll
heraus. Änderte der Server seinen Vorschautext so, dass
:func:`extract_confirm_token` ihn nicht mehr fände, wäre die Folge daher **kein
Loch, sondern ein Ausfall**: es ließe sich nichts mehr bestätigen. Die Naht
protokolliert diesen Fall, damit er nicht still bleibt.

**Was hier bewusst nicht nachgebaut wird:** die eigentliche Absicherung — dass
ein Schlüssel genau eine Änderung an genau einem Knoten autorisiert — leistet
der Server über den Fingerabdruck des aufgelösten ChangeSet. Ein zweiter
Mechanismus auf unserer Seite wäre Verdopplung mit eigener Driftgefahr.
"""

from __future__ import annotations

import json
import re
from typing import Any

from boerdi.domain import abnahme_chip
from boerdi.domain.unbekanntes_werkzeug import ist_schluesselname, ist_unbekannt

# Die kuratierende Oberfläche des Servers, gemessen 2026-08-10 an ``tools/list``.
# ``wlo_health_check``/``wlo_auth_status`` gehören NICHT dazu — sie sind
# Betriebs-Sonden und ändern nichts.
CURATION_TOOLS = frozenset({
    "wlo_create_content",
    "wlo_update_content",
    "wlo_delete_content",
    "wlo_submit_content",
    "wlo_create_collection",
    "wlo_rename_collection",
    "wlo_delete_collection",
    "wlo_add_to_collection",
    "wlo_remove_from_collection",
    "wlo_update_compendium",
    "wlo_set_topic_page",
    "wlo_suggest_metadata",
    "wlo_list_suggestions",
    "wlo_decide_suggestion",
    # Paket M5 (MCP-Stand 2026-11-07): Pläne — eine Bestätigung für das Ganze.
    "wlo_create_collection_tree",
    "wlo_add_to_collections",
    # Paket K2d-3 (MCP-Stand 2026-11-08): Volltexte (W1, W2) und Metadaten vieler Datensätze (W3).
    "wlo_attach_fulltext",
    "wlo_attach_fulltexts",
    "wlo_update_contents",
    # SW-3 (MCP-Stand „Sammlungsstrukturen“ 2026-11-14): Stapel-Werkzeuge, Umhängen, Reihenfolge,
    # Vorschläge an Sammlungen. Angeboten nur, wenn der Server sie führt
    # (``services/mcp/sammlungspflege``).
    "wlo_submit_contents",
    "wlo_remove_from_collections",
    "wlo_delete_collections",
    "wlo_move_collection",
    "wlo_order_collection",
    "wlo_list_collection_proposals",
    "wlo_decide_collection_proposal",
    # Paket H (Plan 2026-11-20, MCP ab 1.6.0): eigene, unbenutzte Datensätze im persönlichen
    # Bereich löschen — nur aus einem Ablauf (:data:`NUR_IM_ABLAUF`).
    "wlo_delete_own_content",
})

#: Paket H: Kuratier-Werkzeuge, die NUR ein Ablauf-Schritt mit Freigabe ruft — nie ein freier Zug
#: der KI (Agent-Schleife, Muster): sie stehen in keinem Angebot. Für ``wlo_delete_own_content``
#: legt der Ablauf zudem nur Knoten vor, die sein eigener Upload als reine Gliederung angelegt hat
#: (``services/ablauf/gliederung_loeschen``); der MCP-Client lehnt jeden anderen Aufruf ab, ohne
#: zu senden (``services/mcp/eigene_loeschung``).
NUR_IM_ABLAUF = frozenset({"wlo_delete_own_content"})

#: Kuratier-Werkzeuge, die nur lesen: Sie brauchen eine Anmeldung, aber keinen ``confirmToken``
#: (am Eingabeschema des Servers geprüft; Annotation ``readOnlyHint``).
NUR_LESEND = frozenset({"wlo_list_suggestions", "wlo_list_collection_proposals"})
# Alle übrigen führen einen ``confirmToken`` (Stand Paket H: 25 von 27).
CONFIRMABLE_TOOLS = CURATION_TOOLS - NUR_LESEND

# Öffentlich, weil ihn zwei Seiten kennen müssen: dieses Modul (entfernen,
# einsetzen, aus dem Text schneiden) und die Argument-Prüfung auf dem Weg zum
# Server (``services/mcp/tool_args`` — sie muss ihn stehen lassen, weil er in
# keinem Argument-Modell steht). Zwei Schreibweisen desselben Namens wären die
# nächste Gelegenheit zum Auseinanderlaufen.
CONFIRM_TOKEN_FIELD = "confirmToken"
#: Paket M5: der Fortsetzungs-Schlüssel eines Plans. Fortgesetzt wird nur über die Direktaktion
#: „Plan fortsetzen“ (``services/plan_fortsetzen``) — ein Modell setzt ihn nie (Review M5,
#: Befund 5).
FORTSETZEN_FIELD = "continuationToken"
#: In ``entities``: der offene Plan (``services/plan_fortsetzen``); hier, weil auch die Anzeige
#: (``domain/write_anzeige``) seinen Schlüssel kennen muss.
OFFENER_PLAN_KEY = "_offener_plan"
#: Felder, deren Wert eine Änderung auslöst — nie in Zugakte oder Protokoll (Review 2026-11-07:
#: der Fortsetzungs-Schlüssel kann der eingelöste Bestätigungsschlüssel selbst sein).
SCHLUESSEL_FELDER = frozenset({CONFIRM_TOKEN_FIELD, FORTSETZEN_FIELD, "batchToken"})
#: Paket M5: Werkzeuge, die der Server als Plan führt. Eingelöst werden sie NUR im Vorlauf
#: (``services/write_approval`` — er merkt den Plan und bietet „Plan fortsetzen“ an); die Werkzeug-
#: Schleifen setzen für sie nie einen Schlüssel ein (Re-Review M5, Befund 1).
PLAN_TOOLS = frozenset({"wlo_create_collection_tree", "wlo_add_to_collections",
                        # Paket K2d-3: W2 und W3 laufen auf demselben Plan-Mechanismus des Servers.
                        "wlo_attach_fulltexts", "wlo_update_contents",
                        # SW-3: ebenso Einreichen, Herausnehmen und Löschen leerer Sammlungen.
                        "wlo_submit_contents", "wlo_remove_from_collections",
                        "wlo_delete_collections",
                        # Paket H: läuft beim MCP auf demselben Plan-Mechanismus (bis 10 Knoten).
                        "wlo_delete_own_content"})


def is_plan(tool_name: str) -> bool:
    return tool_name in PLAN_TOOLS


#: Paket K2d-3 (Review, Befund 2): was das Modell statt der Vorschau eines Plans liest, dessen
#: Angaben zu groß zum Merken sind — erst nach dem „ja“ zu erfahren, dass es nicht geht, wäre
#: der schlechtere Weg (``write.planTooLarge`` bleibt als Rückfall im Vorlauf).
#: Zweites Review K2d-3, Befund 1: NUR den ersten Teil vorlegen — die letzte Vorschau eines Zuges
#: ersetzt die früheren, mehrere Teile in einem Zug verfielen bis auf den letzten still.
PLAN_ZU_GROSS_TEXT = (
    "Dieser Plan ist zu gross, um ihn im Chat zu bestaetigen (die Angaben sind laenger als "
    "rund 256 000 Zeichen) — es wurde nichts vorgelegt und nichts geaendert. "
    "Teile ihn in kleinere Teile auf (weniger Eintraege oder kuerzere Texte), lege jetzt NUR den "
    "ersten Teil vor (ein Aufruf) und den naechsten erst, wenn dieser bestaetigt und fertig ist. "
    "Sag der Person, dass es in Teilen geht."
)


def plan_zu_gross(pending: dict[str, Any]) -> bool:
    """Ein Plan, dessen Angaben :func:`remember_pending` nicht gemerkt hat — im Chat nie
    bestätigbar (Pläne löst nur der Vorlauf mit den gemerkten Angaben ein)."""
    return is_plan(str(pending.get("tool") or "")) and "args" not in pending

# Wie viel eines Vorhabens wir uns merken (S4, 2026-08-14). Der Merkposten
# liegt als JSONB in ``session_state["entities"]`` und wird je Zug geschrieben;
# eine Nutzlast von Megabytes gehoerte dort nicht hinein. Bis zu dieser Grenze
# ueberwiegt der Gegenwert deutlich — ohne die Argumente ist eine Abnahme mit
# Datei ueberhaupt nicht einloesbar (siehe :func:`remember_pending`). Darueber
# wird nichts gemerkt, und es bleibt beim Weg ueber :func:`token_for`.
MAX_REMEMBERED_ARGS_BYTES = 262_144

# Der Server schreibt ``… mit confirmToken: <schlüssel> wiederholen.``
# (``previewReply`` in ``curation-shared.ts``). Der Schlüssel ist
# ``randomBytes(18).toString('base64url')``, also 24 Zeichen aus dem
# base64url-Alphabet.
_TOKEN_IN_TEXT = re.compile(rf"({CONFIRM_TOKEN_FIELD}:\s*)([A-Za-z0-9_-]{{16,}})")

TOKEN_PLACEHOLDER = "‹wird bei der Bestätigung eingesetzt›"

# Wie lange ein Schlüssel gilt — die Frist des Servers
# (``services/write/confirm.ts``), hier ein zweites Mal geprüft, damit ein
# sicher toter Schlüssel gar nicht erst abgesetzt wird (E4). Länger wäre
# nutzlos, kürzer verwürfe gültige Schlüssel.
TOKEN_TTL_SECONDS = 600


def is_curation_tool(tool_name: str) -> bool:
    """Gehört ``tool_name`` zur kuratierenden Oberfläche?"""
    return tool_name in CURATION_TOOLS


def is_confirmable(tool_name: str) -> bool:
    """Führt ``tool_name`` einen ``confirmToken``, ist also zweistufig?

    Plan 2026-12-17, Teil B: auch jedes unbekannte Werkzeug des Hauptservers
    (``wlo-mcp__…``), das nicht nachweislich lesend ist — mit Schlüssel im Schema beim Server,
    ohne über die eigene Rückfrage (``services/mcp/unbekannte_werkzeuge``). So gilt für sie
    derselbe Wall: das Modell setzt keinen Schlüssel und sieht keinen."""
    if tool_name in CONFIRMABLE_TOOLS:
        return True
    if not ist_unbekannt(tool_name):
        return False
    # zur Laufzeit: die Werkzeugliste des Servers liegt in ``services`` (dieses Modul ohne I/O)
    from boerdi.services.mcp.unbekannte_werkzeuge import bestaetigbar

    return bestaetigbar(tool_name)


def strip_confirm_token(tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
    """``args`` ohne einen vom Modell gesetzten Schlüssel.

    Ein Modell, das sich einen Schlüssel ausdenkt oder einen aus dem Verlauf
    aufsammelt, darf damit nichts auslösen. Werkzeuge außerhalb der
    Kurations-Oberfläche werden nicht angefasst — dort ist ``confirmToken`` ein
    gewöhnlicher Name ohne Bedeutung.
    """
    if ist_unbekannt(tool_name):
        # Teil B (2. Review, NIT-2): bei unbekannten Werkzeugen des Hauptservers jedes
        # Schlüsselfeld in jeder Schreibweise — auch ``batchToken`` (bei Katalog-Werkzeugen
        # reicht die Ablage ihn bewusst weiter, dort bleibt er).
        if not is_confirmable(tool_name) or not any(ist_schluesselname(k) for k in args):
            return args
        return {k: v for k, v in args.items() if not ist_schluesselname(k)}
    if not is_confirmable(tool_name) or not (CONFIRM_TOKEN_FIELD in args
                                              or FORTSETZEN_FIELD in args):
        return args
    return {k: v for k, v in args.items() if k not in (CONFIRM_TOKEN_FIELD, FORTSETZEN_FIELD)}


def extract_confirm_token(text: str) -> str | None:
    """Der Schlüssel aus dem Vorschautext des Servers, oder ``None``.

    **Der letzte Treffer zählt, nicht der erste** (2026-08-15, live gemessen).
    Der Server gibt Titel und Beschreibung des Vorhabens wörtlich in die
    Vorschau und hängt seinen eigenen Block danach an. Bringt einer dieser
    Werte den Anschlusssatz mit, stehen zwei Kandidaten im Text — und genau der
    hintere stammt vom Server. Bei ``wlo_create_collection`` schreibt die
    Person diesen Wert selbst; bei ``wlo_update_content`` zeigt die Vorschau
    die **alten** Werte des Knotens, die jemand anderes geschrieben haben kann.

    Die Folge eines Fehlgriffs wäre kein Loch, sondern eine Sackgasse: die
    Abnahme setzte einen Schlüssel ab, den der Server nie geprägt hat, er
    lehnte ab, und es passierte nichts. Fremder Text kann so aber jeden
    Schreibvorgang an einem Knoten lahmlegen.

    Das Muster bleibt bewusst weit (``confirmToken:`` plus Schlüssel, ohne den
    Satz drumherum): enger wäre es an den Wortlaut des Servers gekettet, und
    eine Umformulierung dort nähme uns die Extraktion ganz — der Ausfall, vor
    dem der Modulkopf warnt.
    """
    treffer = list(_TOKEN_IN_TEXT.finditer(text or ""))
    return treffer[-1].group(2) if treffer else None


def ohne_schluessel_tief(wert: Any) -> Any:
    """``wert`` ohne jedes :data:`SCHLUESSEL_FELDER`-Feld und ohne ``confirm.token`` — in jeder
    Tiefe (Review Teil B, MINOR-1). Für das, was als Text an das Modell geht; der strukturierte
    Teil selbst behält den Fortsetzungsschlüssel (Pläne lesen ihn dort)."""
    if isinstance(wert, list):
        return [ohne_schluessel_tief(v) for v in wert]
    if not isinstance(wert, dict):
        return wert
    sauber: dict[Any, Any] = {}
    for k, v in wert.items():
        if k in SCHLUESSEL_FELDER or ist_schluesselname(k):
            continue
        if k == "confirm" and isinstance(v, dict):
            v = {ck: cv for ck, cv in v.items() if ck != "token"}
        sauber[k] = ohne_schluessel_tief(v)
    return sauber


def redact_confirm_token(text: str) -> str:
    """``text`` mit dem Schlüssel durch :data:`TOKEN_PLACEHOLDER` ersetzt.

    Die Vorschau selbst bleibt vollständig — der Nutzer soll ja sehen, was
    passieren würde. Nur der Schlüssel geht, und der Platzhalter sagt dem
    Modell zugleich, dass es ihn nicht selbst beschaffen muss. Text ohne
    Schlüssel kommt wortgleich zurück.
    """
    return _TOKEN_IN_TEXT.sub(rf"\g<1>{TOKEN_PLACEHOLDER}", text or "")


def change_fingerprint(tool_name: str, args: dict[str, Any]) -> str:
    """Identität eines Vorhabens: Werkzeug plus Argumente, ohne Schlüssel.

    Sortiert, damit die Reihenfolge, in der das Modell die Argumente nennt,
    nicht zur Eigenschaft der Änderung wird. Der Schlüssel selbst zählt nicht
    mit — sonst passte ein Bestätigungsaufruf nie zu seiner eigenen Vorschau.

    Das ist bewusst **nicht** derselbe Fingerabdruck wie der des Servers: der
    bildet den aufgelösten ChangeSet ab (alte und neue Werte im Repositorium)
    und ist die eigentliche Absicherung. Dieser hier beantwortet nur die
    Vorfrage, ob wir überhaupt vom selben Vorhaben sprechen.
    """
    sauber = strip_confirm_token(tool_name, args)
    return json.dumps([tool_name, sauber], sort_keys=True, ensure_ascii=False, default=str)


def remember_pending(
    tool_name: str, args: dict[str, Any], token: str, *, now: float, caller: str = ""
) -> dict[str, Any]:
    """Der Merkposten für einen offenen Bestätigungsvorgang.

    ``now`` reicht der Aufrufer herein (Epochensekunden, wie
    ``services/page_context.py`` es für seinen Zwischenspeicher tut): dieses
    Modul ist rein und hat keine Uhr. Der Zeitpunkt trägt die Frist aus
    :func:`is_expired`.

    ``caller`` ist das Kennzeichen des Aufrufers (``services/mcp/auth.
    aufrufer_kennung`` — seit Paket 10 die bestätigte Person, sonst der
    Fingerabdruck des Blocks), ebenfalls hereingereicht, weil dieses Modul keine
    Zugangsdaten kennt. Der Schlüssel des MCP-Servers ist an keine Identität
    gebunden; eingelöst wird deshalb nur unter demselben Kennzeichen
    (``services/write_approval``, Paket 4 A1). Die Vorgabe ``""`` ist der
    anonyme Aufrufer — sie gibt keinem anderen etwas frei.

    Ein reines Dict, weil es als JSONB in ``session_state["entities"]`` liegt
    — der Konvention für zugübergreifenden Zustand: ``_``-präfigierter
    Schlüssel **in ``entities``**, wie ``_last_pattern`` und ``_frame``.

    Der Zusatz „in ``entities``" ist der Kern und nicht Beiwerk: von
    ``session_state`` überdauern nur die fünf Spalten aus ``update_session``
    einen Zug. Bis 2026-08-11 lag der Merkposten eine Ebene darüber, wurde nie
    gespeichert, und damit war **keine Bestätigung je einlösbar** — jedes „ja"
    erzeugte eine neue Vorschau. Der Debug-Auszug streicht ``_``-Schlüssel
    heraus, der Schlüssel bleibt also gespeichert und trotzdem unsichtbar.

    **Der Vorschautext gehört bewusst NICHT hier hinein** (S2, 2026-08-11).
    Beide beschreiben zwar dasselbe Vorhaben, haben aber verschiedene
    Lebensdauern: der Merkposten überdauert Züge, die sichtbare Vorschau gilt
    nur für den Zug, der sie erzeugt hat. Und der Bestätigungspfad *entfernt*
    den Merkposten — läge der Text darin, risse eine Bestätigung in demselben
    Zug eine frisch erzeugte Vorschau mit. Er wohnt deshalb in
    ``session_state["_write_preview"]`` — auf oberster Ebene, wo nichts
    gespeichert wird, und die Antwort verbraucht ihn dort.

    **Die abgenommenen Argumente liegen mit darin** (S4, 2026-08-14) — und das
    ist der Unterschied zwischen „bestaetigbar" und „theoretisch bestaetigbar".
    ``_ContentFields`` fuehrt die Nutzlast als gewoehnliches Argument
    (``content``, ``fileBase64``): eine hochgeladene Datei ist ein
    Werkzeug-Argument von mehreren Kilobyte. :func:`token_for` verlangt fuer die
    Bestaetigung denselben Fingerabdruck, das Modell muesste diese Bytes im
    Folgezug also zeichengleich wiederholen. Das gelingt nicht, und die Folge
    war eine Schleife: jedes „ja" erzeugte eine neue Vorschau statt der
    Ausfuehrung. Gemerkt wird deshalb, was der Mensch gesehen hat; ausgefuehrt
    wird spaeter genau das (:func:`confirmed_args`) und nie das, was das Modell
    im Bestaetigungszug neu erfindet. Das ist zugleich die staerkere Zusicherung
    — abgenommen und ausgefuehrt sind dann dasselbe.

    Ueber :data:`MAX_REMEMBERED_ARGS_BYTES` wird nichts gemerkt: dann bleibt es
    beim alten Weg, der fuer Vorhaben ohne Nutzlast (Umbenennen, Loeschen)
    ohnehin traegt.

    **Jeder Merkposten trägt eine eigene, zufällige Kennung** (S1, Plan 2026-11-20): der
    Bestätigungs-Chip nennt sie, und eingelöst wird per Chip nur die Abnahme, zu der er gezeigt
    wurde (``domain/abnahme_chip``). Sie entsteht HIER, an der einen Stelle, durch die jede
    Vorschau geht — kein Weg kann sie vergessen. Das ist die einzige Stelle dieses Moduls, die
    nicht rein ist (Zufall); eine Uhr hat es weiter nicht.
    """
    sauber = strip_confirm_token(tool_name, args)
    merkposten: dict[str, Any] = {
        abnahme_chip.FELD: abnahme_chip.neue_kennung(),
        "tool": tool_name,
        "fingerprint": change_fingerprint(tool_name, args),
        "token": token,
        "minted_at": now,
        "caller": caller,
    }
    if len(json.dumps(sauber, ensure_ascii=False, default=str)) <= MAX_REMEMBERED_ARGS_BYTES:
        merkposten["args"] = sauber
    return merkposten


def is_expired(pending: dict[str, Any] | None, *, now: float) -> bool:
    """Ist die Frist des Schlüssels verstrichen? (E4)

    Der Merkposten überdauert höchstens bis zum nächsten Zug der Person: entfernt
    wird er auf dem Bestätigungspfad, durch eine neue Vorschau desselben
    Werkzeugs und zu Beginn jedes Zugs, der ihn nicht bestätigen kann
    (``services/write_approval.discard_stale_approval`` in ``graph/nodes/setup``,
    Audit 2026-09-29). Stumme Hintergrund-Züge des Widgets zählen nicht
    (Befund 2026-10-08) — über sie hinweg begrenzt ihn allein diese Frist.
    Fragt jemand Stunden später zufällig **exakt** dasselbe erneut an, wurde
    der alte Schlüssel bis E4 eingesetzt, vom Server abgelehnt und durch eine
    neue Vorschau beantwortet: ein überflüssiger Werkzeugaufruf, keine falsche
    Änderung, kein Loch — die Frist gilt serverseitig. Sie hier ein zweites Mal
    zu prüfen spart den Aufruf; sie ist **nicht** die Absicherung.

    Ein Merkposten ohne Zeitpunkt stammt aus der Zeit vor E4 und gilt als
    abgelaufen: nicht beweisbar frisch heisst nicht absetzen. Das kostet genau
    den einen Aufruf, den E4 sonst spart, und nur für die Sitzung, die beim
    Deploy gerade lief.
    """
    if not pending:
        return True
    minted = pending.get("minted_at")
    if not isinstance(minted, int | float):
        return True
    return (now - minted) >= TOKEN_TTL_SECONDS


def token_for(
    pending: dict[str, Any] | None, tool_name: str, args: dict[str, Any], *, now: float
) -> str | None:
    """Der einzusetzende Schlüssel — nur wenn es dasselbe Vorhaben ist und die
    Frist noch läuft.

    ``pending`` ist der Schnappschuss vom Zug-Eintritt; dass er aus einem
    *früheren* Zug stammt, verantwortet der Aufrufer (siehe Modul-Docstring).
    """
    if not pending or pending.get("tool") != tool_name:
        return None
    if pending.get("fingerprint") != change_fingerprint(tool_name, args):
        return None
    if is_expired(pending, now=now):
        return None
    return pending.get("token") or None


def confirmed_args(
    pending: dict[str, Any] | None, tool_name: str, *, now: float
) -> dict[str, Any] | None:
    """Die abgenommenen Argumente samt Schluessel — oder ``None``.

    Der Aufrufer verantwortet die beiden Bedingungen, die dieses Modul nicht
    pruefen kann: dass der Mensch zugestimmt hat
    (:func:`boerdi.domain.zustimmung.is_affirmation`) und
    dass ``pending`` aus einem **frueheren** Zug stammt (der Schnappschuss vom
    Zug-Eintritt in ``services/tool_loop``). Was hier geprueft wird, ist die
    Identitaet des Vorhabens: dasselbe Werkzeug, Frist noch offen, Argumente
    gemerkt.

    Zurueck kommen die **gemerkten** Argumente, nicht die des Modells. Damit
    ist ausgefuehrt, was in der Abnahme-Box stand — Zeichen fuer Zeichen.
    """
    if not pending or pending.get("tool") != tool_name:
        return None
    if is_expired(pending, now=now):
        return None
    gemerkt = pending.get("args")
    token = pending.get("token")
    if not isinstance(gemerkt, dict) or not token:
        return None
    return {**gemerkt, CONFIRM_TOKEN_FIELD: token}
