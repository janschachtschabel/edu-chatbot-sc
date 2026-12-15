"""TV-3 (Plan 2026-12-15): Blockdaten des Strukturentwurfs in Tests lesen.

Seit TV-3 sind die Daten eines Strukturentwurfs ein Baum v2 (``wlo.themenbaum@2``). Viele ältere
Tests prüfen Felder des alten Formats (``knoten``, ``titel``, ``inhalte`` …). :func:`alt` prüft
zuerst, dass die Daten ein gültiger Baum v2 in den Grenzen sind, und liefert dann die verlustfreie
Sicht im alten Format (:func:`entwurf_aus_baum`) — so bleiben die Prüfungen voll erhalten und
gelten zusätzlich für das neue Format.

TV-5: Bis dahin stand die Rückrichtung v2 → altes Format in ``themenbaum_v2/umwandlung`` (für das
Widget-Modul, das noch das alte Format las). Seit das Modul v2 liest, ist sie nur noch diese
Testsicht — kein Code im Produkt wandelt zurück.
"""

from __future__ import annotations

import copy
from typing import Any, Final

from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2.pruefung import SCHLUESSEL
from boerdi.themenbaum_v2.umwandlung import (
    _PROPERTY,
    OHNE_TEXTE_ALT,
    PUNKT_FELDER,
    URI_FELDER,
    UUID,
    kurztitel,
    rahmen,
    vokabular_angleichen,
)
from boerdi.ui_module import strukturentwurf as se


def alt(daten: Any) -> dict[str, Any]:
    """Ein Baum v2 (geprüft) in der Sicht des alten Formats; Merker einer Antwort bleiben."""
    assert b.ist_v2(daten), f"kein Baum v2: {sorted(daten) if isinstance(daten, dict) else daten}"
    assert baum_bau.fehler(daten) == [], baum_bau.fehler(daten)
    sicht = entwurf_aus_baum(daten)
    for merker in ("uebernommen", "bearbeitet"):
        if merker in daten:
            sicht[merker] = daten[merker]
    return sicht


def roh_v2(knoten: Any, titel: str = "Entwurf") -> dict[str, Any]:
    """Ein ungeprüfter Baum v2 aus Punkten in der Kurzform des alten Formats (``id``, ``titel``,
    ``kinder``) — für Tests, die auch kaputte Punkte (ohne Kennung oder Titel) brauchen. Ohne
    ``id`` bekommt ein Punkt keinen Schlüssel; Nicht-Listen bleiben stehen."""
    def punkt(k: Any) -> Any:
        if not isinstance(k, dict):
            return k
        aus: dict[str, Any] = {f: w for f, w in k.items() if f not in ("id", "titel", "kinder")}
        if "id" in k:
            aus["key"] = k["id"]
        if "titel" in k:
            aus["title"] = k["titel"]
        if "kinder" in k:
            aus["subcollections"] = ([punkt(c) for c in k["kinder"]]
                                     if isinstance(k["kinder"], list) else k["kinder"])
        return aus

    return {"metadata": {"title": titel},
            "collection": [punkt(k) for k in knoten] if isinstance(knoten, list) else knoten}


# ---------------------------------------------------------------------------------------------
# v2 → altes Format (bis TV-5 in ``umwandlung`` für das Widget; seit TV-5 nur die Testsicht)


def _inhalte_nach_nummer(basis: dict[str, Any] | None) -> dict[int, dict[str, Any]]:
    if not isinstance(basis, dict):
        return {}
    verweise = [i for k, _ in se.alle(basis.get("knoten") or []) for i in k.get("inhalte") or []]
    verweise += basis.get(se.RESTE) or []
    return {i["i"]: i for i in verweise if isinstance(i, dict) and isinstance(i.get("i"), int)}


#: Was v2 nicht trägt und deshalb über den Schlüssel aus der Basis zurückkommt (Review TE, MINOR 9).
_NUR_IM_ENTWURF: Final = ("fundstelle", "abschnitte")


def _aus_basis(aus: dict[str, Any], alt: dict[str, Any] | None) -> None:
    if not isinstance(alt, dict):
        return
    for feld in _NUR_IM_ENTWURF:
        if feld in alt and feld not in aus:
            aus[feld] = alt[feld]
    if "herkunft" not in aus and isinstance(alt.get("herkunft"), dict):
        aus["herkunft"] = alt["herkunft"]
    if alt.get("ausstehend") is True and not aus["kinder"]:
        aus["ausstehend"] = True


def entwurf_aus_v2(baum: v2.TopicTree, *, basis: dict[str, Any] | None = None,
                   hinweise: list[str] | None = None) -> dict[str, Any]:
    """Ein geprüfter Baum v2 (:func:`pruefung.pruefe`) als Entwurf.

    ``basis`` ist der gespeicherte Entwurf, auf den sich der Baum bezieht: aus ihm kommen
    Herkunft (``quelle``, ``quelle_block``, ``thema``, ``wurzel_wlo_id``), der Titel, wenn der
    Baum keinen nennt, sowie Namen und ``node_id`` der Inhalte. Inhalte, die die Basis nicht
    kennt, fallen mit Hinweis weg."""
    hinweise = hinweise if hinweise is not None else []
    basis = basis if isinstance(basis, dict) else {}
    inhalte = _inhalte_nach_nummer(basis)
    vorher = {k.get("id"): k for k, _ in se.alle(basis.get("knoten") or []) if isinstance(k, dict)}
    generation = baum.metadata.generation or {}
    frame = generation.get("frame") if isinstance(generation.get("frame"), dict) else {}
    oben = {"fach_uri": frame.get("discipline_uri") or [],
            "stufe_uri": frame.get("educational_context_uri") or [],
            "rolle_uri": frame.get("intended_end_user_role_uri") or []}
    # Der Hinweg schreibt den Rahmen an jeden Punkt ohne eigenen Wert. Ändert die Gastseite den
    # Rahmen, folgen ihm deshalb die Punkte, die noch genau den alten Rahmenwert tragen — sonst
    # bliebe ein neuer Rahmen für alle bestehenden Punkte wirkungslos (Doku Redaktion, 15.12.)
    alter_rahmen = rahmen(basis) if basis else {}
    gewechselt = {feld for feld in URI_FELDER
                  if sorted(alter_rahmen.get(feld) or []) != sorted(oben[URI_FELDER[feld]])}
    unbekannt = 0

    def verweise(refs: list[Any]) -> list[dict[str, Any]]:
        nonlocal unbekannt
        aus = []
        for ref in refs:
            nummer = int(ref.id) if ref.id.isdigit() else None
            if nummer is None or nummer not in inhalte:
                unbekannt += 1
                continue
            alt = inhalte[nummer]
            eintrag = {"i": nummer, "name": alt["name"]}
            if alt.get("node_id"):
                eintrag["node_id"] = alt["node_id"]
            if getattr(ref, "confidence", 1.0) < 1.0:
                eintrag["konfidenz"] = round(ref.confidence, 3)
            aus.append(eintrag)
        return aus

    def punkt(k: v2.NodeOut) -> dict[str, Any]:
        props = k.properties
        aus: dict[str, Any] = {"id": k.key, "titel": k.title}
        if k.shorttitle and k.shorttitle != kurztitel(k.title):
            aus["kurztitel"] = k.shorttitle
        if beschreibung := props.erster(v2.BESCHREIBUNG):
            aus["beschreibung"] = beschreibung
        if keywords := props.werte(v2.SCHLAGWORTE):
            aus["keywords"] = keywords
        for feld, schluessel in _PROPERTY.items():
            werte = props.werte(schluessel)
            if (werte and feld in gewechselt and alter_rahmen.get(feld)
                    and sorted(werte) == sorted(alter_rahmen[feld])):
                continue                          # folgt dem neuen Rahmen
            if werte:
                aus[URI_FELDER[feld]] = werte
        if k.node_id and UUID.fullmatch(k.node_id):
            aus["wlo_id"] = k.node_id
        if k.status is not v2.NodeStatus.new:
            aus["status"] = k.status.value
        if k.origin is not None:
            herkunft = k.origin.model_dump(mode="json", exclude_none=True)
            aus["herkunft"] = {("typ" if f == "type" else f): w for f, w in herkunft.items()}
        if k.confidence is not None:
            aus["konfidenz"] = k.confidence
        if refs := verweise(k.contents):
            aus["inhalte"] = refs
        aus["kinder"] = [punkt(c) for c in k.subcollections]
        _aus_basis(aus, vorher.get(k.key))
        return aus

    daten: dict[str, Any] = {
        "titel": baum.metadata.title or basis.get("titel") or baum.collection[0].title,
        "quelle": basis.get("quelle") or "ki",
        **{f: basis[f] for f in ("thema", "wurzel_wlo_id", "quelle_block", "gekuerzt")
           if f in basis},
        "knoten": [punkt(k) for k in baum.collection],
    }
    if baum.metadata.description:
        daten["beschreibung"] = baum.metadata.description
    if baum.metadata.version:
        daten["version"] = baum.metadata.version
    if any(oben.values()):
        daten["rahmen"] = {f: w for f, w in oben.items() if w}
    elif isinstance(basis.get("rahmen"), dict):
        daten["rahmen"] = basis["rahmen"]
    if reste := verweise(baum.unassigned):
        daten[se.RESTE] = reste
    if unbekannt:
        hinweise.append(f"{unbekannt} Inhalte sind dem Chat nicht bekannt und wurden "
                        "nicht übernommen.")
    for k, _ in se.alle(daten["knoten"]):
        if not SCHLUESSEL.fullmatch(k["id"]):    # von pruefung ausgeschlossen; nur zur Sicherheit
            raise ValueError("ungültiger Schlüssel")
    return vokabular_angleichen(daten)


def entwurf_aus_baum(baum: dict[str, Any]) -> dict[str, Any]:
    """Ein Baum v2 der Blockdaten im alten Format (Testsicht) — die Chatbot-Angaben (``boerdi``)
    liefern, was
    :func:`entwurf_aus_v2` sonst aus der Basis nahm. Umkehrung von :func:`v2_aus_entwurf`.
    Wirft ``ValueError`` bei einem Baum, der nicht dem Format entspricht."""
    from boerdi.themenbaum_v2 import baum as b

    tree = v2.TopicTree.model_validate(baum)
    angaben = b.boerdi(baum)
    knoten_ids = {str(r.get("id")): r["nodeId"] for r in b.alle_verweise(baum)
                  if isinstance(r.get("nodeId"), str)}
    oben = b.rahmen(baum)
    basis: dict[str, Any] = {
        "titel": tree.metadata.title, "quelle": angaben.get("quelle") or "ki",
        **{f: angaben[f] for f in ("thema", "wurzel_wlo_id", "quelle_block", "gekuerzt")
           if f in angaben},
        "rahmen": {URI_FELDER[f]: u for f, u in oben.items() if u},
        "knoten": [{"id": p.key, "titel": p.titel, **{f: w for f, w in p.extras.items()
                                                     if f in PUNKT_FELDER}}
                   for p in b.punkte(baum)],
        se.RESTE: [{"i": int(n), "name": name, **({"node_id": knoten_ids[n]}
                                                  if n in knoten_ids else {})}
                   for n, name in b.namen(baum).items() if n.isdigit()],
    }
    daten = entwurf_aus_v2(tree, basis=basis, hinweise=[])
    for f in ("gelesen", "uebernahme"):
        if f in angaben:
            daten[f] = copy.deepcopy(angaben[f])
    if angaben.get("ohne_texte") is True:
        daten[OHNE_TEXTE_ALT] = True
    if isinstance(angaben.get("fach"), str) and "fach" not in daten:
        daten["fach"] = angaben["fach"]
    for k, _ in se.alle(daten["knoten"]):
        if "fach" not in k and isinstance(frei := b.extras(baum, k["id"]).get("fach"), str):
            k["fach"] = frei
        if k.get("kinder") == []:               # wie die alten Erzeuger: ein Blatt ohne ``kinder``
            k.pop("kinder")
    return daten


def aus_alt(daten: dict[str, Any]) -> dict[str, Any]:
    """TV-5: Testdaten in der Kurzform des alten Formats (``titel``, ``quelle``, ``knoten`` mit
    ``id``/``titel``/``beschreibung``/``keywords``/``kinder``) als Baum v2 — gebaut über die
    Bauhilfen, nicht über den Lese-Adapter (der entfällt mit TV-6). ``uebernommen``/``bearbeitet``
    bleiben neben dem Baum, weitere Angaben gehen unter ``boerdi``."""
    zaehler = iter(range(1, 10_000))

    def punkt(k: dict[str, Any]) -> dict[str, Any]:
        aus = baum_bau.punkt(k.get("id") or f"k{next(zaehler)}", k["titel"],
                             beschreibung=k.get("beschreibung", ""), schlagworte=k.get("keywords"),
                             kinder=[punkt(c) for c in k.get("kinder") or []])
        # fremde Felder bleiben am Punkt (Tests, die sie verworfen sehen wollen)
        aus.update({f: w for f, w in k.items()
                    if f not in {"id", "titel", "beschreibung", "keywords", "kinder"}})
        return aus

    merker = {f: daten[f] for f in ("uebernommen", "bearbeitet") if f in daten}
    eigen = {"titel", "quelle", "knoten", "beschreibung", "uebernommen", "bearbeitet"}
    angaben = {f: w for f, w in daten.items() if f not in eigen}
    punkte = [punkt(k) for k in daten.get("knoten") or []]
    baum = baum_bau.neuer_baum(daten.get("titel", ""), punkte,
                               quelle=daten.get("quelle", "ki"),
                               beschreibung=daten.get("beschreibung", ""), angaben=angaben or None)
    return {**baum, **merker}
