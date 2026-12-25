"""Der Themenbaum (Paket U1-e): Ergebnis von ``browse_collection_tree`` → Block-Daten.

Der Server schickt je Knoten ein volles ``FormattedNode`` (rund 25 Felder samt Beschreibung,
``wlo-mcp-server-sc/src/apps/outputSchemas.ts:200-228``). Der Block braucht davon fünf: Kennung,
Titel, Adresse, Anzahl, „es gibt mehr“. Alles andere bliebe nur Gewicht in Antwort und Verlauf.

**Format** (Plan 2026-12-25, EF-1/EF-2): ein Baum v2 (``wlo.themenbaum@2``) wie der Entwurf, ohne
leere Felder. Kennung und Titel stehen am Punkt (``nodeId``, ``title``); was nur der Chatbot
braucht, unter ``metadata.generation.boerdi`` — je Punkt in ``knoten[key]`` (``inhalte_anzahl``,
``url``, ``mehr``, ``nicht_lesbar``). Gelesen wird über ``themenbaum_v2.baum``.

Gedeckelt wie das Manifest (``ui-themenbaum/manifest.json``): 30 Knoten oben, 10 Kinder je Knoten,
zwei Ebenen. Ein gekürzter Zweig sagt es (``mehr``) — ein abgeschnittener Baum, der vollständig
aussieht, stellte den Bestand falsch dar (Regel des MCP-Widgets, ``browse/render.ts:248-252``).
Adressen nur http/https, Kennungen nur in der Form, die das Manifest erlaubt: die Daten kommen
aus dem Repositorium und landen in Links und Element-Kennungen des Widgets.

**Oben gekürzt** (Review U1-e, Befund 2): Der Server liefert höchstens ``maxResults`` Knoten der
ersten Ebene. ``truncated`` meint inzwischen auch sie, sagt aber nur mit ``truncatedAt``, wo gekürzt
wurde (``collection-traversal.ts``, ``level1Cut``); ältere Server nennen sie gar nicht. Die Vorgabe
holt deshalb einen Knoten mehr, als der Baum zeigt (``maxResults`` = :data:`HOECHSTENS_OBEN` + 1);
kommt er, steht ``wurzel_mehr`` in den Daten. Die Wurzel bekommt ihre Adresse in WLO
(``wurzel_url``), damit die Person dort alles sieht.

**Nicht lesbar** (N5, 2026-11-14): Der Server kennzeichnet einen Knoten, dessen Unterthemen er
nicht lesen konnte (``childrenUnread``, ein Ausfall) oder nicht lesen durfte (``childrenRefused``,
mit dieser Anmeldung). Der Knoten trägt dann ``nicht_lesbar`` (``ausfall`` / ``gesperrt``) — ohne
das Feld sähe er aus wie ein Thema ohne Unterthemen. Die Kennzeichen zum Inhaltsabruf
(``contentsUnread`` / ``contentsRefused``) entstehen nur mit Inhaltszahlen, die der Baum nicht
anfordert.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Final

from boerdi.domain.werte import UUID_MUSTER
from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module.abgeleitet import http_url, md_link

HOECHSTENS_OBEN: Final = 30
HOECHSTENS_KINDER: Final = 10
_TITEL_ZEICHEN: Final = 200
_UEBERSCHRIFT_ZEICHEN: Final = 160
#: Form einer Knoten-Kennung in den Block-Daten (was der Server schickt).
KENNUNG: Final = r"^[A-Za-z0-9-]{1,80}$"
#: Eingabe des Aufklappens (U1-h, ``api/ui_themenbaum``): nur die Form einer edu-sharing-Kennung
#: (UUID). Review U1-h, Befund 8 — die weite Form ließe Namen und Sonderkennungen des
#: Repositoriums (``-userhome-``, ``-inbox-``) über den öffentlichen Endpunkt zum MCP-Server.
#: TV-8 (Review 3, H): die eine Form einer Knotenkennung (``domain.werte``).
KNOTEN_UUID: Final = UUID_MUSTER
_KENNUNG: Final = re.compile(KENNUNG)
#: Kennzeichen des Servers → Wert von ``nicht_lesbar``. Abgelehnt geht vor: es bleibt so.
_NICHT_LESBAR: Final = (("childrenRefused", "gesperrt"), ("childrenUnread", "ausfall"))
#: Zusatz in der Textfassung, je Wert.
_TEXT_NICHT_LESBAR: Final = {"ausfall": "Unterthemen gerade nicht lesbar",
                             "gesperrt": "Unterthemen nicht zugänglich"}


def _kennung(wert: Any) -> str | None:
    return wert if isinstance(wert, str) and _KENNUNG.match(wert) else None


def _text(wert: Any) -> str:
    return " ".join(wert.split()) if isinstance(wert, str) else ""


#: SW-5 (MCP-Stand 15.11.2026): Mit ``order: "position"`` sagt der Server je Ebene, ob
#: unterscheidende Positionen gesetzt sind. ``False`` heißt „selbst sortieren“: Dann stehen bei
#: ihm erst die Sammlungen MIT (gleicher) Position nach Titel, danach die ohne — zwei Alphabete
#: hintereinander (gemessen an „Optik“: Farben … Wellenoptik, dann Kompendium_…). Ohne das
#: Merkmal (älterer Server, ``title``, gekürzte Liste) bleibt die Reihenfolge des Servers.
_MERKMAL_REIHENFOLGE: Final = "childrenPositioned"
#: Buchstaben, die sich nicht in Grundbuchstabe und Akzent zerlegen — sie stünden sonst hinter Z.
_UMLAUTE: Final = str.maketrans({"ä": "a", "ö": "o", "ü": "u", "ß": "ss", "ø": "o", "æ": "ae",
                                 "œ": "oe", "ł": "l", "đ": "d"})


def _nach_titel(roh: Any) -> tuple[str, str]:
    """Der Sortierschlüssel eines Rohknotens wie im Wörterbuch (ä wie a, ohne Akzente, ohne
    Groß/Klein). Unbrauchbares steht vorn und fällt beim Umformen ohnehin weg."""
    titel = roh.get("title") if isinstance(roh, dict) else None
    titel = titel if isinstance(titel, str) else ""
    gefaltet = unicodedata.normalize("NFKD", titel.casefold().translate(_UMLAUTE))
    return "".join(z for z in gefaltet if not unicodedata.combining(z)), titel


def geordnet(payload: Any) -> Any:
    """Der Rohbaum des Werkzeugs, je Ebene nach Titel sortiert, wo der Server „keine
    unterscheidenden Positionen“ meldet — für jeden, der ihn zeigt oder umformt (der Baum hier,
    der Entwurf in ``strukturentwurf_bestand``; Review SW-5, Befund 2). Eine neue Struktur, der
    Eingang bleibt unberührt; ohne das Merkmal dieselbe Reihenfolge."""
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        return payload

    def ebene(knoten: list[Any], merkmal: Any) -> list[Any]:
        neu = [{**k, "children": ebene(k["children"], k.get(_MERKMAL_REIHENFOLGE))}
               if isinstance(k, dict) and isinstance(k.get("children"), list) else k
               for k in knoten]
        return sorted(neu, key=_nach_titel) if merkmal is False else neu

    return {**payload, "results": ebene(payload["results"], payload.get(_MERKMAL_REIHENFOLGE))}


def inhalte_anzahl(roh: dict[str, Any]) -> int | None:
    """EF-5 (Plan 2026-12-25): die Inhalte einer Sammlung **einschließlich ihrer Unterthemen**
    (``contentsCount``) — ``None``, wenn der Server keine brauchbare Zahl nennt; ``0`` ist eine
    Angabe. ``fileCount`` zählt nur direkt Liegendes und wird nicht gelesen: zwei Bedeutungen in
    einem Feld wären falsch."""
    wert = roh.get("contentsCount")
    return wert if type(wert) is int and wert >= 0 else None


def nicht_lesbar(roh: dict[str, Any]) -> str | None:
    """``gesperrt``/``ausfall``, wenn der Server die Unterthemen nicht lesen durfte oder konnte."""
    return next((wert for feld, wert in _NICHT_LESBAR if roh.get(feld) is True), None)


def _brauchbar(roh: Any) -> bool:
    """Mit Kennung und Titel — alles andere fällt weg."""
    return (isinstance(roh, dict) and _kennung(roh.get("nodeId")) is not None
            and bool(_text(roh.get("title"))))


def _punkt(roh: dict[str, Any], eltern: str | None, vergeben: set[str],
           angaben: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Ein schlanker Punkt v2 (mit Kindern nur oben); was nur der Chatbot braucht, geht nach
    ``angaben[key]`` (EF-2). Ohne leere Felder (EF-1)."""
    key = se.neue_kennung(eltern, vergeben)
    punkt: dict[str, Any] = {"key": key, "title": _text(roh["title"])[:_TITEL_ZEICHEN],
                             "nodeId": roh["nodeId"]}
    eigene: dict[str, Any] = {}
    if (anzahl := inhalte_anzahl(roh)) is not None:
        eigene["inhalte_anzahl"] = anzahl
    # Die Themenseite vor der Sammlungs-Adresse, wie das MCP-Widget (``browse/render.ts:219``).
    if url := next((u for f in ("topicPageUrl", "url") if (u := http_url(_text(roh.get(f))))),
                   None):
        eigene["url"] = url
    if grund := nicht_lesbar(roh):
        eigene["nicht_lesbar"] = grund
    mehr = roh.get("hasMoreChildren") is True
    if eltern is None and isinstance(roh.get("children"), list):
        kinder = [k for k in roh["children"] if _brauchbar(k)]
        mehr = mehr or len(kinder) > HOECHSTENS_KINDER
        if kinder:
            punkt["subcollections"] = [_punkt(k, key, vergeben, angaben)
                                       for k in kinder[:HOECHSTENS_KINDER]]
    if mehr:
        eigene["mehr"] = True
    if eigene:
        angaben[key] = eigene
    return punkt


def _baum(titel: str, collection: list[dict[str, Any]], **angaben: Any) -> dict[str, Any]:
    """Der Baum v2 der Anzeige: Titel (Pflichtfeld, auch leer), Punkte, Chatbot-Angaben."""
    return {"metadata": {"title": titel, "generation": {b.BOERDI: {"quelle": "wlo", **angaben}}},
            "collection": collection}


def _wurzel_url(kennung: str) -> str | None:
    """Die Sammlung in WLO, wie die Karten sie verlinken (``domain/cards/normalize``)."""
    from boerdi.domain.cards.normalize import _repo_collection_browse_url
    from boerdi.services.config_loader import get_repo_base_url

    basis = get_repo_base_url()
    return http_url(_repo_collection_browse_url(kennung, basis)) if basis else None


def daten_aus(payload: Any, titel: str = "") -> dict[str, Any] | None:
    """Block-Daten aus dem Ergebnis des Werkzeugs; ``None``, wenn es keinen Baum enthält."""
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        return None
    if "parent" in payload and not isinstance(payload["parent"], str):
        return None
    payload = geordnet(payload)                  # SW-5: sortiert wird vor dem Deckel
    vergeben: set[str] = set()
    knoten: dict[str, dict[str, Any]] = {}
    collection = [_punkt(roh, None, vergeben, knoten)
                  for roh in [r for r in payload["results"] if _brauchbar(r)][:HOECHSTENS_OBEN]]
    angaben: dict[str, Any] = {}
    if wurzel := _kennung(payload.get("parent")):
        angaben["wurzel_wlo_id"] = wurzel
        if url := _wurzel_url(wurzel):
            angaben["wurzel_url"] = url
    if payload.get("truncated") is True or any(
            knoten.get(k["key"], {}).get("mehr") for k in collection):
        angaben["gekuerzt"] = True
    # Gezählt wird, was der Server schickte: auch ein unbrauchbarer Knoten fehlt im Baum.
    if len(payload["results"]) > HOECHSTENS_OBEN:
        angaben["wurzel_mehr"] = True
    if collection and _entwurf_moeglich():           # ohne Punkte gibt es nichts zu bearbeiten
        angaben["entwurf_moeglich"] = True
    if knoten:
        angaben["knoten"] = knoten
    return _baum(_text(titel)[:_UEBERSCHRIFT_ZEICHEN], collection, **angaben)


def _entwurf_moeglich() -> bool:
    """Paket U2 (Review, Befund 9): „Als Entwurf bearbeiten“ nur, wenn der Strukturentwurf im
    Studio aktiv ist — sonst wiese die Direktaktion ab (``services/strukturentwurf_aktion``).
    Dass das Widget ihn meldet, gilt für jedes Widget, das den Knopf kennt."""
    from boerdi.ui_module import schalter
    from boerdi.ui_module.namen import STRUKTURENTWURF

    return schalter.aktiv(STRUKTURENTWURF)


def _zeile(p: b.Punkt) -> str:
    zusatz = _TEXT_NICHT_LESBAR.get(p.extras.get("nicht_lesbar") or "")
    return (f"{'  ' * (p.ebene - 1)}- {md_link(p.titel, p.extras.get('url') or '')}"
            + (f" ({zusatz})" if zusatz else ""))


def gesperrt_daten() -> dict[str, Any]:
    """Die Antwort des Aufklappens für einen Zweig, den das Repository nicht herausgibt: ein leerer
    Baum v2 mit dem Grund. Das Widget zeigt ihn am Eintrag, ohne „Erneut laden“."""
    return _baum("", [], nicht_lesbar="gesperrt")


def _nicht_lesbar_satz(daten: dict[str, Any]) -> str:
    """Wie viele Themen nicht lesbar waren, getrennt nach Grund — ohne ihre Namen."""
    gruende = [p.extras.get("nicht_lesbar") for p in b.punkte(daten)]
    saetze = []
    for grund, satz in (
        ("ausfall", " Bei {n} ließen sich die Unterthemen gerade nicht lesen; im Baum steht es "
                    "am Thema, und die Person kann sie dort erneut laden."),
        ("gesperrt", " Bei {n} sind die Unterthemen nicht zugänglich (nicht freigegeben); ob es "
                     "welche gibt, ist offen — behaupte nicht, dort gebe es nichts."),
    ):
        if n := gruende.count(grund):
            saetze.append(satz.format(n="1 Thema" if n == 1 else f"{n} Themen"))
    return "".join(saetze)


def textfassung(daten: dict[str, Any]) -> str:
    """Eingerückte Markdown-Liste mit Links — für Widgets, die das Modul nicht kennen."""
    zeilen = [f"**{b.titel(daten)}**", ""] if b.titel(daten) else []
    offen: list[str] = []                        # „…“ des Zweigs, hinter seinen Kindern
    for p in b.punkte(daten):
        if p.ebene == 1:
            zeilen += offen
            offen = ["  - …"] if p.extras.get("mehr") else []
        zeilen.append(_zeile(p))
    zeilen += offen
    if b.boerdi(daten).get("wurzel_mehr"):
        zeilen.append("- …")
    return "\n".join(zeilen)


def quittung(daten: dict[str, Any]) -> str:
    """Das Werkzeug-Ergebnis für die KI: Umfang ja, Knoten nein (Nachweis U1-e)."""
    oben, angaben = b.oben(daten), b.boerdi(daten)
    if not oben:
        return ("OK: Der Themenbaum steht unter deiner Antwort; diese Sammlung hat keine "
                "Unterthemen. Sag das in einem Satz; die Person kann dort die Inhalte öffnen.")
    mit_kindern = sum(1 for p in oben if p.kinder)
    gekuerzt = " Einige Zweige sind gekürzt; die Person kann sie dort öffnen." if angaben.get(
        "gekuerzt") else ""
    if angaben.get("wurzel_mehr"):
        gekuerzt += (" Es gibt mehr Themen, als der Baum zeigt; alle sieht die Person in "
                     "edu-sharing (Link unter dem Baum).")
    nicht_lesbar = _nicht_lesbar_satz(daten)
    # Eine Schlussanweisung, nicht je Grund eine (Review N5, Befund 4).
    schluss = (" — darin steht, dass ein Teil der Unterthemen nicht lesbar war." if nicht_lesbar
               else ".")
    return (f"OK: Der Themenbaum steht unter deiner Antwort — {len(oben)} Themen, {mit_kindern} "
            f"davon mit Unterthemen.{gekuerzt}{nicht_lesbar} Die Themen sieht die "
            f"Person dort, du kennst sie nicht: zähle keine auf, schreibe höchstens einen kurzen "
            f"Begleitsatz{schluss}")
