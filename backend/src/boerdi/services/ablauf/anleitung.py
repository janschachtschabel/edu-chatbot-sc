"""Die Anleitung für eine KI, die Abläufe schreibt (Plan 2026-12-01, IE-4).

``GET /api/config/ablauf-anleitung`` liefert sie als Markdown; das Studio bietet sie zum
Herunterladen und Kopieren an. Zwei Teile:

- der **Kern** (``anleitung_kern.md``): Aufbau, Schrittarten, Auslöser, Schnellantworten, Teile,
  KI-Abschnitt, Aufträge, Tests, Regeln und ein Beispiel — von Hand geschrieben; die Tests halten
  ihn vollständig (jede Schrittart, jede Auslöser-Art, jedes Feld) und das Beispiel prüfbar;
- der **Katalog dieser Installation**, aus dem Code erzeugt: UI-Module mit ihren Daten (Manifeste),
  Dienste, lesende und schreibende WLO-Werkzeuge, freigegebene Flows und alle Prüfregeln. So nennt
  die Anleitung nur, was die Prüfung beim Import auch annimmt.

Ohne Netz und ohne Datenbank: die freigegebenen Flows liest ``auftraege.client`` aus dem
Konfigurations-Cache wie der Katalog-Endpunkt des Studios.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any, Final

from boerdi.domain.write_confirm import CURATION_TOOLS
from boerdi.services.ablauf import pruefung, werkzeuge
from boerdi.services.ablauf.pruefung_texte import _T, BAUSTEINE, HINWEISE
from boerdi.services.ablauf.typen import DIENST_EINGABE, modul_teile
from boerdi.ui_module import katalog
from boerdi.ui_module.namen import ABGELEITETE, FORTSCHRITT

_KERN: Final = Path(__file__).with_name("anleitung_kern.md")

#: Was ein Dienst tut — für die KI geschrieben. Die Argumente hängt :func:`_dienste` aus
#: ``typen.DIENST_EINGABE`` an (Review IE, Befund 2: von Hand genannte stimmten nicht, und die
#: Prüfung meldet jedes Argument außerhalb). Ein Test verlangt einen Eintrag je Dienst.
DIENST_TEXTE: Final[dict[str, str]] = {
    "strukturentwurf_aus_ordnern": (
        "Macht aus der Ordnerstruktur eines Uploads (`{$teil: structure}`) einen "
        "Themenbaum-Entwurf, ohne Sprachmodell. Ohne Unterordner kein Ergebnis → `bei_fehler`."),
    "abdeckung_zaehlen": (
        "Zählt je Knoten eines Entwurfs (`{$teil: draft}`) die WLO-Inhalte; Ergebnis mit "
        "`gezaehlt` und `luecken`. Liefert auch bei einem Ausfall ein Ergebnis (`gezaehlt: 0`) — "
        "prüfe den Wert mit `wenn_wert`."),
    "struktur_mit_nodeids": (
        "Setzt in einen Entwurf die Kennungen der Sammlungen ein, die "
        "`wlo_create_collection_tree` angelegt hat."),
    "baum_aus_entwurf": (
        "Baut aus einem Entwurf den Baum für `wlo_create_collection_tree`. Mehr als 15 Knoten "
        "oben nimmt WLO nicht: dann sagt der Schritt es der Person und nimmt `bei_fehler`."),
    "metadaten_lesen": (
        "Liest die Metadaten der in WLO abgelegten Dateien (Fach, Stufe, Schlagworte) aus dem "
        "Teil `ablage`."),
    "bereitgestellt": (
        "Sagt, was im Vorgang schon nutzbar bereitliegt (Dokument, Ordner, Ablage) — für eine "
        "Verzweigung am Anfang („Du hast schon … – damit weiter?“)."),
    "inhalte_aus_dateien": (
        "Macht aus den Dateinamen einer Auswahl (`{$teil: struktur}`) einen Teil mit Inhalten, "
        "ohne Sprachmodell."),
    "gliederung_in_wlo": (
        "Nennt die Gliederungsdateien, die dieser Lauf frisch in WLO abgelegt hat (für die Frage "
        "„behalten oder löschen?“). Braucht die Anmeldung."),
    "gliederung_bericht": (
        "Ein Satz je Gliederungsdatei aus dem Ergebnis von `wlo_delete_own_content`; der Dienst "
        "gibt den Satz selbst aus."),
}

#: Die lesenden WLO-Werkzeuge in einem Satz. Ein Test verlangt einen Eintrag je Werkzeug.
LESEND_TEXTE: Final[dict[str, str]] = {
    "search_wlo_all": "Sucht Inhalte, Sammlungen und Themenseiten in WLO.",
    "get_node_details": "Details zu einem Inhalt oder einer Sammlung (per Kennung).",
    "browse_collection_tree": "Der Baum einer Sammlung mit ihren Untersammlungen.",
    "get_collection_contents": "Die Inhalte einer Sammlung.",
    "get_topic_page_content": "Der Inhalt einer Themenseite.",
}

#: Module, die im Modul-Schritt keinen Sinn haben: sie entstehen aus der Antwort der KI bzw. baut
#: nur der Treiber (Fortschritt eines Auftrags).
_NICHT_IM_SCHRITT: Final = frozenset({*ABGELEITETE, FORTSCHRITT})

_ART: Final = {"abfragen": "wartet auf die Antwort der Person",
               "anzeigen": "zeigt nur an, der Lauf geht weiter"}


@cache
def kern() -> str:
    """Der von Hand geschriebene Teil (einmal je Prozess gelesen)."""
    return _KERN.read_text(encoding="utf-8")


def text() -> str:
    """Die ganze Anleitung: Kern und Katalog dieser Installation."""
    return "\n".join([kern().rstrip(), "", katalog_text()]) + "\n"


def katalog_text() -> str:
    module = katalog.katalog()
    teile = [
        "# Teil 2: Katalog dieser Installation",
        "",
        "Verwende nur diese Namen. Stand: wie der Server sie gerade kennt.",
        "",
        *_module(module),
        *_dienste(),
        *_lesende(),
        *_schreibende(),
        *_ki_werkzeuge(module),
        *_flows(),
        *_regeln(),
    ]
    return "\n".join(teile)


def _module(module: dict[str, Any]) -> list[str]:
    zeilen = ["## UI-Module (`modul`)", ""]
    for name, m in sorted(module.items()):
        titel = (m.get("titel") or {}).get("de") or name
        art = _ART.get(str(m.get("art")), str(m.get("art") or ""))
        zeilen.append(f"### `{name}` — {titel}")
        zeilen.append("")
        zeilen.append(f"- Art: {art}. KI-Abschnitt: {'ja' if m.get('agent') else 'nein'}.")
        if name in _NICHT_IM_SCHRITT:
            zeilen.append("- Nicht als `modul`-Schritt verwenden: entsteht von selbst.")
        if beschreibung := str(m.get("beschreibung") or "").strip():
            zeilen.append(f"- {beschreibung}")
        if schreibt := modul_teile(module, name):
            zeilen.append("- Schreibt die Teile: " + ", ".join(f"`{t}`" for t in schreibt) + ".")
        if liest := (m.get("vorgang") or {}).get("liest"):
            zeilen.append("- Liest die Teile: " + ", ".join(f"`{t}`" for t in liest) + ".")
        dienst = m.get("dienst") or {}
        if name in werkzeuge.MODUL_DIENST_OHNE_MODELL:
            zeilen.append("- `daten` im Modul-Schritt (Parameter):")
            zeilen += _schema(dienst.get("parameter"))
        else:
            zeilen.append("- `daten` im Modul-Schritt:")
            zeilen += _schema(m.get("eingabe"))
            if dienst.get("parameter"):
                zeilen.append("- Argumente des Dienstes (für `agent.feste_argumente`):")
                zeilen += _schema(dienst.get("parameter"))
        zeilen.append("")
    return zeilen


#: So tief beschreibt der Katalog verschachtelte Felder (die Manifeste gehen kaum tiefer).
_SCHEMA_TIEFE: Final = 3


def _schema(schema: Any, tiefe: int = 1) -> list[str]:
    """Die Eigenschaften eines JSON-Schemas als Liste: Name, Pflicht, Typ bzw. Werte, Grenzen,
    Text — verschachtelte Objekte (auch die Einträge einer Liste) eingerückt darunter. Zweites
    Review IE, Befund 2: nur die oberste Ebene verleitete die KI zu falschen Einträgen."""
    if not isinstance(schema, dict):
        return ["  " * tiefe + "- (keine)"]
    pflicht = set(schema.get("required") or [])
    einzug = "  " * tiefe
    zeilen = []
    for feld, eigen in (schema.get("properties") or {}).items():
        if not isinstance(eigen, dict):
            continue
        teile = [f"{einzug}- `{feld}`" + (" (Pflicht)" if feld in pflicht else ""),
                 f": {_typ(eigen)}", _grenzen(eigen)]
        if "default" in eigen:
            teile.append(f", Vorgabe `{json.dumps(eigen['default'], ensure_ascii=False)}`")
        if beschreibung := str(eigen.get("description") or "").strip():
            teile.append(f" — {beschreibung}")
        zeilen.append("".join(teile))
        innen = eigen.get("items") if eigen.get("type") == "array" else eigen
        if (isinstance(innen, dict) and innen.get("properties") and tiefe < _SCHEMA_TIEFE):
            zeilen += _schema(innen, tiefe + 1)
    return zeilen or [f"{einzug}- (keine)"]


_GRENZEN: Final = (("minLength", "mind. {} Zeichen"), ("maxLength", "höchstens {} Zeichen"),
                   ("minItems", "mind. {} Einträge"), ("maxItems", "höchstens {} Einträge"),
                   ("minimum", "ab {}"), ("maximum", "bis {}"))


def _grenzen(eigen: dict[str, Any]) -> str:
    """Länge, Anzahl und Muster eines Feldes — das, woran die Prüfung Daten misst."""
    teile = []
    for schluessel, wort in _GRENZEN:
        if schluessel in eigen:
            teile.append(wort.format(eigen[schluessel]))
    if "pattern" in eigen:
        teile.append(f"Form `{eigen['pattern']}`")
    if eigen.get("additionalProperties") is False and eigen.get("properties"):
        teile.append("keine weiteren Felder")
    items = eigen.get("items")
    if isinstance(items, dict) and items.get("additionalProperties") is False:
        teile.append("Einträge ohne weitere Felder")
    return f" ({', '.join(teile)})" if teile else ""


def _typ(eigen: dict[str, Any]) -> str:
    if "enum" in eigen:
        return "eins von " + ", ".join(f"`{w}`" for w in eigen["enum"])
    # MS-Nachzug: Text oder Liste (anyOf/oneOf) als Vereinigung der Typen
    varianten = eigen.get("anyOf") or eigen.get("oneOf") or []
    if varianten := [v for v in varianten if isinstance(v, dict)]:
        return " oder ".join(_typ(v) for v in varianten)
    typ = eigen.get("type")
    if typ == "array":
        innen = eigen.get("items") if isinstance(eigen.get("items"), dict) else {}
        return f"Liste ({_typ(innen)})" if innen else "Liste"
    if isinstance(typ, list):
        return "/".join(str(t) for t in typ)
    return str(typ or "beliebig")


def _dienste() -> list[str]:
    zeilen = ["## Dienste (`werkzeug`, ohne Sprachmodell)", "",
              "Die genannten Argumente sind alle Pflicht, andere meldet die Prüfung.", ""]
    for n in werkzeuge.DIENSTE:
        argumente = DIENST_EINGABE.get(n, {})
        nimmt = ("Argumente: " + ", ".join(f"`{a}`" for a in argumente) if argumente
                 else "Ohne Argumente")
        zeilen.append(f"- `{n}` — {DIENST_TEXTE.get(n, '')} {nimmt}.")
    return [*zeilen, ""]


def _lesende() -> list[str]:
    zeilen = ["## Lesende WLO-Werkzeuge (`werkzeug` oder KI-Abschnitt)", "",
              "Sie bekommen keine Teile — nur feste Werte oder, beim Auslöser `extern`, ein "
              "Startfeld vom Typ `nodeid`.", ""]
    zeilen += [f"- `{n}` — {LESEND_TEXTE.get(n, '')}".rstrip(" —")
               for n in sorted(werkzeuge.LESENDE_MCP)]
    return [*zeilen, ""]


def _schreibende() -> list[str]:
    namen = sorted(n for n in CURATION_TOOLS if werkzeuge.freigebbar(n))
    zeilen = ["## Schreibende WLO-Werkzeuge (`werkzeug` nur mit `freigabe`)", "",
              "Nur mit `voraussetzungen: [anmeldung]` (Ausnahme: `wlo_delete_own_content` mit "
              "`bei_fehler`, dann gilt ohne Anmeldung der Ersatzweg). Die Argumente bestimmt der "
              "WLO-MCP; die Vorschau zeigt der Person, was geschrieben würde.", ""]
    zeilen += [f"- `{n}`" for n in namen]
    return [*zeilen, ""]


def _ki_werkzeuge(module: dict[str, Any]) -> list[str]:
    namen = sorted([*(n for n in werkzeuge.LESENDE_MCP if pruefung.agent_werkzeug(n, module)),
                    *(n for n in module if pruefung.agent_werkzeug(n, module))])
    return ["## Werkzeuge für den KI-Abschnitt (`agent.werkzeuge`)", "",
            ", ".join(f"`{n}`" for n in namen) or "(keine)", ""]


def _flows() -> list[str]:
    from boerdi.services.auftraege import client

    flows = client.freigeschaltete_flows()
    schreibende = client.schreibende_flows()
    # Review IE, Befund 12: ein ausgeschalteter Ablauf (jeder Import) wird beim Speichern nicht auf
    # die Freischaltung geprüft — erst beim Einschalten. Darum hier ausdrücklich.
    zeilen = ["## Freigegebene Kestra-Flows (`auftrag`)", "",
              "Nur diese Flows verwenden: einen anderen nimmt der Import zwar an (ausgeschaltet), "
              "einschalten lässt sich der Ablauf dann aber nur mit `bei_fehler` am Auftrag (der "
              "Ersatzweg läuft dann immer).", ""]
    if not flows:
        return [*zeilen, "Keine — in dieser Installation sind keine Aufträge freigegeben. "
                         "Verwende keinen `auftrag`-Schritt.", ""]
    zeilen += [f"- `{f}`" + (" — schreibt ins Repositorium: `repo_schreibt: true`"
                             if f in schreibende else "") for f in flows]
    return [*zeilen, ""]


def _regeln() -> list[str]:
    """Befunde und Hinweise getrennt, ohne Textbausteine (zweites Review IE, Befund 3); ``!r``
    fällt weg — die Prüfung setzt dort einen Wert in Anführungszeichen ein."""
    def zeile(eintrag: dict[str, str]) -> str:
        text = eintrag["de"].replace("{{", "{").replace("}}", "}")
        return "- " + text.replace("!r}", "}")

    befunde = [zeile(e) for k, e in _T.items() if k not in HINWEISE and k not in BAUSTEINE]
    hinweise = [zeile(e) for k, e in _T.items() if k in HINWEISE]
    return ["## Prüfregeln", "",
            "Diese Befunde meldet die Prüfung (in geschweiften Klammern steht, was sie einsetzt: "
            "Schritt, Option, Zahl). Ein Befund sperrt das Speichern.", "",
            *befunde, "",
            "### Hinweise (sperren das Speichern nicht)", "",
            *hinweise, ""]
