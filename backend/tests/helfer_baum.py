"""TV-6 (Plan 2026-12-15): kleine Testhilfen für Strukturentwürfe im Format v2.

Seit TV-6 gibt es kein altes Format ``wlo.sammlungsstruktur@1`` mehr — auch nicht als Testsicht.
Tests prüfen direkt den Baum v2 (über ``themenbaum_v2.baum``: :func:`b.punkte`, :func:`b.oben`,
:func:`b.titel`, :func:`b.quelle`, :func:`b.boerdi`, :func:`b.reste` …). Hier stehen nur:

- :func:`gueltig` — der Baum ist ein Baum v2 in den Grenzen (``baum_bau.fehler``); gibt ihn zurück;
- :func:`kurzform` — Testdaten in kurzer Schreibweise (``titel``, ``quelle``, ``knoten`` mit
  ``id``/``titel``/``beschreibung``/``keywords``/``kinder``/``wlo_id``/``inhalte`` ``[{i, name,
  node_id?}]``, ``fach``/``bildungsstufe`` als Labels; an der Wurzel ``nicht_zugeordnet`` und
  ``fach``/``bildungsstufe`` als Rahmen) als Baum v2, gebaut über
  ``baum_bau`` (nicht über einen Lese-Adapter);
- :func:`roh_v2` — ein ungeprüfter Baum v2 (auch mit kaputten Punkten);
- Zugriffe, die viele Tests brauchen: :func:`punkt`, :func:`titel_oben`, :func:`gliederung`,
  :func:`inhalte_an`.
"""

from __future__ import annotations

from typing import Any

from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, vokabular
from boerdi.ui_module import strukturentwurf as se


def gueltig(daten: Any) -> dict[str, Any]:
    """Der Baum v2 (geprüft: Form und Grenzen); Merker einer Antwort dürfen daneben stehen."""
    assert b.ist_v2(daten), f"kein Baum v2: {sorted(daten) if isinstance(daten, dict) else daten}"
    assert baum_bau.fehler(daten) == [], baum_bau.fehler(daten)
    return daten


def kurzform(daten: dict[str, Any]) -> dict[str, Any]:
    """Testdaten in Kurzform als Baum v2. ``uebernommen``/``bearbeitet`` bleiben neben dem Baum,
    weitere Kopfangaben gehen unter ``boerdi``; fremde Felder eines Punkts bleiben am Knoten
    (Tests, die sie verworfen sehen wollen)."""
    zaehler = iter(range(1, 10_000))
    namen: dict[str, str] = {}

    def verweise(liste: Any) -> list[dict[str, Any]]:
        aus = []
        for i in liste or []:
            namen.setdefault(str(i["i"]), i["name"])
            aus.append({"id": str(i["i"]), **({"nodeId": i["node_id"]} if i.get("node_id")
                                               else {})})
        return aus

    def uris(ort: dict[str, Any]) -> dict[str, list[str]]:
        """``fach``/``bildungsstufe`` (Labels, auch Kurzformen wie „Sek I“) als URIs."""
        aus: dict[str, list[str]] = {}
        for feld, label_feld, form in (("fach", "fach", se.fach),
                                       ("stufe", "bildungsstufe", se.bildungsstufe)):
            if (wert := form(ort.get(label_feld))) and (uri := vokabular.uri_fuer(feld, wert)):
                aus[feld] = [uri]
        return aus

    oben = uris(daten)

    extras: list[tuple[str, str, Any]] = []

    def punkt_aus(k: dict[str, Any]) -> dict[str, Any]:
        eigene = uris(k)
        key = k.get("id") or f"k{next(zaehler)}"
        if (frei := se.fach(k.get("fach"))) and "fach" not in eigene:
            extras.append((key, "fach", frei))              # Freitext ohne Vokabular-URI
        extras.extend((key, f, k[f]) for f in ("fundstelle", "abschnitte", "ausstehend") if f in k)
        aus = baum_bau.punkt(key, k["titel"],
                             beschreibung=k.get("beschreibung", ""), schlagworte=k.get("keywords"),
                             node_id=k.get("wlo_id"), contents=verweise(k.get("inhalte")),
                             uris={**oben, **eigene},
                             kinder=[punkt_aus(c) for c in k.get("kinder") or []])
        aus.update({f: w for f, w in k.items()
                    if f not in {"id", "titel", "beschreibung", "keywords", "kinder", "inhalte",
                                 "wlo_id", "fach", "bildungsstufe", "fundstelle", "abschnitte",
                                 "ausstehend"}})
        return aus

    merker = {f: daten[f] for f in ("uebernommen", "bearbeitet") if f in daten}
    eigen = {"titel", "quelle", "knoten", "beschreibung", "uebernommen", "bearbeitet",
             "nicht_zugeordnet", "fach", "bildungsstufe"}
    angaben = {f: w for f, w in daten.items() if f not in eigen}
    if (fach := se.fach(daten.get("fach"))) and "fach" not in oben:
        angaben["fach"] = fach                                # Freitext ohne Vokabular-URI
    collection = [punkt_aus(k) for k in daten.get("knoten") or []]
    reste = [{**r, "reason": "no_matching_node"} for r in verweise(daten.get("nicht_zugeordnet"))]
    if namen:
        angaben["inhalte"] = namen
    baum = baum_bau.neuer_baum(daten.get("titel", ""), collection,
                               quelle=daten.get("quelle", "ki"), unassigned=reste or None,
                               rahmen=oben,
                               beschreibung=daten.get("beschreibung", ""), angaben=angaben or None)
    for key, feld, wert in extras:
        baum_bau.knoten_extra(baum, key, feld, wert)
    return {**baum, **merker}


def roh_v2(knoten: Any, titel: str = "Entwurf") -> dict[str, Any]:
    """Ein ungeprüfter Baum v2 aus Punkten in Kurzform (``id``, ``titel``, ``kinder``) — für Tests,
    die auch kaputte Punkte (ohne Kennung oder Titel) brauchen. Ohne ``id`` bekommt ein Punkt
    keinen Schlüssel; Nicht-Listen bleiben stehen."""
    def punkt_aus(k: Any) -> Any:
        if not isinstance(k, dict):
            return k
        aus: dict[str, Any] = {f: w for f, w in k.items() if f not in ("id", "titel", "kinder")}
        if "id" in k:
            aus["key"] = k["id"]
        if "titel" in k:
            aus["title"] = k["titel"]
        if "kinder" in k:
            aus["subcollections"] = ([punkt_aus(c) for c in k["kinder"]]
                                     if isinstance(k["kinder"], list) else k["kinder"])
        return aus

    return {"metadata": {"title": titel},
            "collection": [punkt_aus(k) for k in knoten] if isinstance(knoten, list) else knoten}


def punkt(daten: Any, key: str) -> b.Punkt:
    """Der Punkt mit diesem Schlüssel (Fehler, wenn es ihn nicht gibt)."""
    treffer = [p for p in b.punkte(daten) if p.key == key]
    assert treffer, f"kein Punkt {key!r}: {[p.key for p in b.punkte(daten)]}"
    return treffer[0]


def titel_oben(daten: Any) -> list[str]:
    """Die Titel der oberen Punkte."""
    return [p.titel for p in b.oben(daten)]


def gliederung(daten: Any) -> list[tuple[int, str]]:
    """``(Ebene, Titel)`` jedes Punkts in Lesereihenfolge."""
    return [(p.ebene, p.titel) for p in b.punkte(daten)]


def inhalte_an(daten: Any, key: str) -> list[dict[str, Any]]:
    """Die Inhalte am Punkt ``key`` als ``{i, name, node_id?, konfidenz?}``."""
    return b.inhalte(daten, punkt(daten, key).verweise)
