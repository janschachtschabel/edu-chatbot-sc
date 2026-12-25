"""Die Antwort des Verfahrens v2 als Blockdaten (Plan 2026-12-15, TV-3, NV-1/NV-2).

Bis TV-3 ging das Ergebnis in das alte Format. Jetzt ist es
selbst der Baum v2 der Blockdaten — hier kommt nur dazu, was der Chatbot weiß und das Verfahren
nicht: die Chatbot-Angaben der Basis (``metadata.generation.boerdi``), die Namen und ``node_id``
der Inhalte (nie von außen), Fundstellen und Herkunft je Punkt.

``basis`` ist ein Baum v2 (der Kopf eines neuen Entwurfs, ``strukturentwurf_v2.kopf``, oder die
Vorlage). Rein und ohne I/O.
"""

from __future__ import annotations

import copy
from typing import Any, Final

from boerdi.i18n.bot_text import bot_text
from boerdi.i18n.locale import Locale
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2.baum_bau import UUID
from boerdi.themenbaum_v2.fundstellen import fundstellen as fundstellen_aus
from boerdi.ui_module import strukturentwurf as se

#: Angaben je Punkt, die über den Schlüssel aus der Basis zurückkommen (Review TE, MINOR 9).
_AUS_DER_BASIS: Final = ("fundstelle", "abschnitte")


def _verweis(ref: dict[str, Any], ids: dict[str, str], *, rest: bool) -> dict[str, Any]:
    konfidenz = ref.get("confidence", 1.0)
    neu: dict[str, Any] = {"id": ref["id"],
                           "confidence": round(konfidenz, 3) if konfidenz < 1.0 else 1.0}
    if ref["id"] in ids:
        neu["nodeId"] = ids[ref["id"]]
    if rest:
        neu = {"id": neu["id"], **({"nodeId": neu["nodeId"]} if "nodeId" in neu else {}),
               "reason": ref.get("reason") or "no_matching_node"}
    return neu


def aus_verfahren(tree: v2.TopicTree, basis: dict[str, Any], hinweise: list[str],
                  lang: Locale = "de", *, rest_aus_basis: bool = True,
                  rahmen_wie_geliefert: bool = False) -> dict[str, Any]:
    """Ein geprüfter Baum (``pruefung.pruefe``) als Blockdaten auf ``basis``.

    Inhalte, die die Basis nicht kennt (kein Name), fallen mit Hinweis weg; ``nodeId`` eines
    Inhalts kommt nur aus der Basis. Ein Punkt trägt ``nodeId`` nur in UUID-Form. Ändert sich der
    Rahmen, folgen ihm die Punkte, die genau den alten trugen. ``rest_aus_basis``: nicht
    einsortierte Inhalte der Basis kommen dazu (:func:`_rest`) — nur auf dem Weg des Verfahrens;
    die Redaktion sieht ``unassigned`` und darf daraus entfernen (Backend-Review 2, B1).
    ``rahmen_wie_geliefert`` (Redaktion): ein vorhandener ``frame`` gilt auch leer — ohne gilt ein
    leerer Rahmen des Verfahrens als „nicht geliefert“, dann der Rahmen der Basis."""
    daten = tree.dump()
    namen = b.namen(basis)
    ids = {r["id"]: r["nodeId"] for r in b.alle_verweise(basis)
           if isinstance(r.get("id"), str) and isinstance(r.get("nodeId"), str)}
    unbekannt = 0

    def refs(liste: list[dict[str, Any]], *, rest: bool = False) -> list[dict[str, Any]]:
        nonlocal unbekannt
        aus = []
        for ref in liste:
            if not (isinstance(ref.get("id"), str) and ref["id"] in namen):
                unbekannt += 1
                continue
            aus.append(_verweis(ref, ids, rest=rest))
        return aus

    vorher = {p.key: p for p in b.punkte(basis)}
    # EF-7 (Plan 2026-12-25): die Angaben aus dem Bestand (Anzahl, Adresse …) gehören zur
    # Sammlung, nicht zum Schlüssel — ein Punkt behält sie nur mit derselben ``nodeId``.
    bestand = {p.node_id: felder for p in vorher.values() if p.node_id
               and (felder := {f: p.extras[f] for f in b.BESTAND_FELDER if f in p.extras})}
    angaben = copy.deepcopy(b.boerdi(basis))
    angaben.setdefault("quelle", "ki")
    knoten_angaben: dict[str, dict[str, Any]] = {}
    for p in b.punkte(daten):
        k = p.knoten
        k["contents"] = refs(p.verweise)
        if k.get("nodeId") is not None and not UUID.fullmatch(str(k["nodeId"])):
            k.pop("nodeId")
        eintrag = dict(bestand.get(p.node_id, {}))
        if (alt := vorher.get(p.key)) is not None:
            if "origin" not in k and isinstance(alt.knoten.get("origin"), dict):
                k["origin"] = copy.deepcopy(alt.knoten["origin"])
            eintrag |= {f: copy.deepcopy(w) for f, w in alt.extras.items()
                        if f in (*_AUS_DER_BASIS, "fach")}
        if eintrag:
            knoten_angaben[p.key] = eintrag
    rest = refs(daten.get("unassigned") or [], rest=True)
    daten["unassigned"] = _rest(rest, daten, basis, namen, ids) if rest_aus_basis else rest
    if unbekannt:
        hinweise.append(bot_text(lang, "redaktion.hinweis.inhalte", anzahl=unbekannt))
    genutzt = {str(r["id"]) for r in b.alle_verweise(daten)}
    angaben.pop("knoten", None)
    angaben.pop("inhalte", None)
    if knoten_angaben:
        angaben["knoten"] = knoten_angaben
    if namen_genutzt := {n: w for n, w in namen.items() if n in genutzt}:
        angaben["inhalte"] = namen_genutzt
    meta = daten["metadata"]
    oben = (tree.metadata.generation or {}).get("frame")
    # MS-Fix2 BE, P: in der Redaktion gilt ein vorhandener Rahmen auch leer — sonst kämen gelöschte
    # Vorgaben aus der Basis zurück
    geliefert = isinstance(oben, dict) and (
        rahmen_wie_geliefert or any(oben.get(s) for s in b.FRAME.values()))
    frame = oben if geliefert else (b.generation(basis).get("frame") or {})
    gekuerzt: dict[str, list[str]] = {}
    if geliefert and not rahmen_wie_geliefert:
        frame, gekuerzt = _rahmen_der_anfrage(dict(frame), b.rahmen(basis))
    # TV-3: von ``generation`` bleiben nur Rahmen und Chatbot-Angaben — Verlauf, Hinweise und
    # Zählungen eines Laufs gehören nicht in den Entwurf (sie gingen sonst an die Gastseite)
    meta["generation"] = {"frame": _rahmen(frame, hinweise, lang, tree.metadata.title
                                           or b.titel(basis) or ""),
                          b.BOERDI: angaben}
    meta["title"] = (tree.metadata.title or b.titel(basis)
                     or (daten["collection"][0]["title"] if daten["collection"] else ""))
    # Punkte tragen die wirksamen Werte (v2): ohne eigenen Wert gilt der Rahmen („wie oben“)
    _rahmen_fuellen(daten)
    if b.rahmen(basis) and any(b.rahmen(basis).values()):
        baum_bau.rahmen_folgen(daten, b.rahmen(basis))
    if gekuerzt:                 # neue Punkte der KI mit dem gekürzten Rahmen → der volle
        baum_bau.rahmen_folgen(daten, gekuerzt)
    meta["vocab_labels"] = baum_bau.vocab_labels(daten)
    return daten


def _rahmen_der_anfrage(frame: dict[str, Any], basis: dict[str, list[str]]
                        ) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """Review-Befund 1 (MS-E7): die Anfrage nimmt je Feld höchstens :data:`se.RAHMEN_WERTE`
    (``anfrage_bau._frame``), das Verfahren liefert diesen gekürzten Rahmen zurück. Gleicht er
    den ersten Werten der Basis, bleibt der volle Rahmen der Basis — sonst gingen gespeicherte
    Werte verloren. Dazu je solchem Feld die gekürzte Liste (Punkte, die genau sie tragen, folgen
    danach dem vollen Rahmen). Ein anderer Rahmen des Verfahrens gilt unverändert."""
    gekuerzt: dict[str, list[str]] = {}
    for feld, s in b.FRAME.items():
        voll = basis[feld]
        geliefert = frame.get(s)
        if (len(voll) > se.RAHMEN_WERTE and isinstance(geliefert, list)
                and set(baum_bau.bekannte(feld, geliefert))
                == set(baum_bau.bekannte(feld, voll[:se.RAHMEN_WERTE]))):
            frame[s] = list(voll)
            gekuerzt[feld] = list(voll[:se.RAHMEN_WERTE])
    return frame, gekuerzt


def _rahmen(frame: dict[str, Any], hinweise: list[str], lang: Locale,
            titel: str) -> dict[str, list[str]]:
    """MS-Fix BE, Befund 12: der Rahmen (aus der Redaktion oder der Basis) vor der Schemaprüfung —
    nur bekannte URIs des Vokabulars, ohne Doppel, höchstens :data:`se.GESPEICHERT_WERTE` je Feld
    (MS-E7; wie die Properties, ``baum_bau.normalisiert``). Sonst schlüge die Prüfung
    (``$defs/uris``) fehl, und die Person bekäme „Der Baum passt nicht zum Entwurf“ statt einer
    Kürzung mit Hinweis."""
    aus: dict[str, list[str]] = {}
    for feld, s in b.FRAME.items():
        roh = frame.get(s)
        roh = roh if isinstance(roh, list) else []
        bekannt = baum_bau.bekannte(feld, roh)
        if any(not baum_bau.bekannte(feld, [w]) for w in roh):      # fremd oder kein Text
            hinweise.append(bot_text(lang, "redaktion.hinweis.werte", titel=titel, schluessel=s))
        if len(bekannt) > se.GESPEICHERT_WERTE:
            hinweise.append(bot_text(lang, "redaktion.hinweis.rahmen", schluessel=s,
                                     anzahl=se.GESPEICHERT_WERTE))
        aus[s] = bekannt[:se.GESPEICHERT_WERTE]
    return aus


def _rest(rest: list[dict[str, Any]], daten: dict[str, Any], basis: dict[str, Any],
          namen: dict[str, str], ids: dict[str, str]) -> list[dict[str, Any]]:
    """TV-8 (Review 1, MAJOR 2): die nicht einsortierten Inhalte der Basis bleiben — das Verfahren
    kennt sie beim Ändern und Vertiefen nicht (der ``current_tree`` trägt kein ``unassigned``)
    und meldete sie nicht zurück. Was es weder platzierte noch selbst meldet, kommt aus der
    Basis dazu (mit Namen, nur bekannte)."""
    da = {str(r.get("id")) for p in b.punkte(daten) for r in p.knoten.get("contents") or []}
    da |= {str(r["id"]) for r in rest}
    for ref in basis.get("unassigned") or []:
        if isinstance(ref, dict) and isinstance(ref.get("id"), str) and ref["id"] in namen \
                and ref["id"] not in da:
            rest.append(_verweis(ref, ids, rest=True))
            da.add(ref["id"])
    return rest


def _rahmen_fuellen(daten: dict[str, Any]) -> None:
    oben = b.rahmen(daten)
    for p in b.punkte(daten):
        for feld, schluessel in b.PROPERTY.items():
            if oben[feld] and not p.uris(feld):
                p.knoten.setdefault("properties", {})[schluessel] = list(oben[feld])


def fundstellen(daten: dict[str, Any], antwort: dict[str, Any]) -> None:
    """TV-4: die Fundstelle je Punkt aus ``origin`` (NV-8) — eine aus der Basis bleibt."""
    stellen = fundstellen_aus(antwort)
    for p in b.punkte(daten):
        if (stelle := stellen.get(p.key)) and not p.extras.get("fundstelle"):
            baum_bau.knoten_extra(daten, p.key, "fundstelle", stelle)


def inhalte_deckeln(daten: dict[str, Any]) -> None:
    """Höchstens ``se.HOECHSTENS_INHALTE`` Verweise im Entwurf (ein Material kann an mehreren
    Punkten stehen) — darüber ``gekuerzt`` (wie die alte Zuordnung)."""
    platz = se.HOECHSTENS_INHALTE
    gekuerzt = False
    for p in b.punkte(daten):
        if len(p.verweise) > platz:
            gekuerzt = True
            p.knoten["contents"] = p.verweise[:max(platz, 0)]
        platz -= len(p.knoten.get("contents") or [])
    rest = daten.get("unassigned") or []
    if len(rest) > platz:
        gekuerzt = True
        daten["unassigned"] = rest[:max(platz, 0)]
    if gekuerzt:
        b.boerdi_schreiben(daten)["gekuerzt"] = True
        genutzt = {str(r.get("id")) for r in b.alle_verweise(daten)}
        angaben = b.boerdi_schreiben(daten)
        if isinstance(angaben.get("inhalte"), dict):
            angaben["inhalte"] = {n: w for n, w in angaben["inhalte"].items() if n in genutzt}
