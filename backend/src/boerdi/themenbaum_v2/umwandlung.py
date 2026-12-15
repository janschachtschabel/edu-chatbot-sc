"""Entwurf (``wlo.sammlungsstruktur``) ↔ Themenbaum v2 — verlustfrei (Plan 2026-12-15, RE-10a).

Abbildung je Punkt::

    id            ↔ key                  titel        ↔ title, cm:title
    kurztitel     ↔ shorttitle, ccm:collectionshorttitle
    beschreibung  ↔ cm:description       keywords     ↔ cclom:general_keyword
    fach_uri      ↔ ccm:taxonid          stufe_uri    ↔ ccm:educationalcontext
    rolle_uri     ↔ ccm:educationalintendedenduserrole
    wlo_id        ↔ nodeId               status, herkunft, konfidenz ↔ status, origin, confidence
    inhalte[i]    ↔ contents[id = str(i)]   kinder ↔ subcollections

Der **Rahmen** (``rahmen`` an der Wurzel, = ``frame`` des Generators) gilt für jeden Punkt ohne
eigenen Wert. Nach v2 hin trägt jeder Punkt die wirksamen Werte (wie ``finalize`` des Generators);
zurück fällt ein Wert gleich dem Rahmen wieder weg („wie oben“).

Die Labels ``fach``/``bildungsstufe`` folgen immer den URIs (:func:`vokabular_angleichen`) — so
gibt es nur eine Wahrheit. ``node_id`` eines Inhalts und Namen kommen nur aus dem gespeicherten
Entwurf, nie von außen (wie ``strukturentwurf.mit_knoten_ids``).

TV-3 (Plan 2026-12-15, NV-1…NV-3): der Baum v2 ist das Format der Blockdaten. Hier bleiben nur
zwei Richtungen:

* :func:`v2_aus_entwurf` — der EINE Lese-Adapter für gespeicherte ``wlo.sammlungsstruktur@1``
  (über ``baum.lesen``). Was v2 nicht trägt, geht verlustfrei nach ``metadata.generation.boerdi``
  (:func:`boerdi_aus_entwurf`).
* :func:`entwurf_aus_baum` — ÜBERGANG BIS TV-5: das Widget-Modul ``ui_strukturentwurf`` liest noch
  das alte Format. Nur die Ausgabegrenze zum Widget (``api/publikum``, ``katalog.daten_fehler``,
  Rückweg der Redaktion) ruft sie; TV-5 entfernt sie samt :func:`entwurf_aus_v2`.

Rein und ohne I/O.
"""

from __future__ import annotations

import copy
import re
from datetime import UTC, datetime
from typing import Any, Final

from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2 import vokabular
from boerdi.themenbaum_v2.baum import BOERDI
from boerdi.themenbaum_v2.pruefung import KURZTITEL_ZEICHEN, SCHLUESSEL
from boerdi.ui_module import strukturentwurf as se

#: Entwurfsfeld der URIs je Vokabular und zugehöriges Label-Feld (nur Fach und Stufe haben eins).
URI_FELDER: Final = {"fach": "fach_uri", "stufe": "stufe_uri", "rolle": "rolle_uri"}
LABEL_FELDER: Final = {"fach": "fach", "stufe": "bildungsstufe"}
_PROPERTY: Final = {"fach": v2.FACH, "stufe": v2.STUFE, "rolle": v2.ROLLE}
UUID: Final = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def kurztitel(titel: str) -> str:
    """Der Kurztitel aus dem Titel: ganze Wörter bis 20 Zeichen, sonst hart gekürzt."""
    if len(titel) <= KURZTITEL_ZEICHEN:
        return titel
    woerter, aus = titel.split(), ""
    for wort in woerter:
        if len(f"{aus} {wort}".strip()) > KURZTITEL_ZEICHEN:
            break
        aus = f"{aus} {wort}".strip()
    return aus or titel[:KURZTITEL_ZEICHEN]


# ---------------------------------------------------------------------------------------------
# Vokabular: URIs sind die Wahrheit, Labels folgen


def _uris(ort: dict[str, Any], feld: str) -> list[str]:
    """Die URIs eines Felds; aus einem alten Entwurf (nur Label) aus dem Label erschlossen."""
    werte = ort.get(URI_FELDER[feld])
    if isinstance(werte, list):
        return [vokabular.normalisiert(u) for u in werte
                if isinstance(u, str) and vokabular.kennt(feld, u)]
    label_feld = LABEL_FELDER.get(feld)
    if label_feld and isinstance(ort.get(label_feld), str):
        uri = vokabular.uri_fuer(feld, ort[label_feld])  # type: ignore[arg-type]
        if uri is None:
            # TV-3: Kurzformen, die die Prüfer des alten Formats annahmen („Sek I“), über deren
            # Normalform — sonst verlöre der Lese-Adapter sie
            from boerdi.ui_module import strukturentwurf as se

            norm = (se.bildungsstufe if feld == "stufe" else se.fach)(ort[label_feld])
            uri = vokabular.uri_fuer(feld, norm) if norm else None  # type: ignore[arg-type]
        return [uri] if uri else []
    return []


def _setze(ort: dict[str, Any], feld: str, uris: list[str]) -> None:
    """URIs setzen; das Label folgt der ersten. Ein Fach-Label ohne bekannte URI (Freitext aus
    älteren Entwürfen) bleibt stehen, damit nichts verloren geht."""
    uris = list(dict.fromkeys(uris))
    if uris:
        ort[URI_FELDER[feld]] = uris
    else:
        ort.pop(URI_FELDER[feld], None)
    if not (label_feld := LABEL_FELDER.get(feld)):
        return
    if uris and (erstes := vokabular.label(feld, uris[0])):  # type: ignore[arg-type]
        ort[label_feld] = erstes
    elif feld == "stufe":
        ort.pop(label_feld, None)


def _entfernen(ort: dict[str, Any], feld: str) -> None:
    ort.pop(URI_FELDER[feld], None)
    if label_feld := LABEL_FELDER.get(feld):
        ort.pop(label_feld, None)


def rahmen(daten: dict[str, Any]) -> dict[str, list[str]]:
    """Der Rahmen eines Entwurfs: ``{fach, stufe, rolle}`` → URIs (leer, wo keiner gesetzt ist)."""
    quelle = daten.get("rahmen") if isinstance(daten.get("rahmen"), dict) else {}
    return {feld: _uris({**daten, **quelle}, feld) for feld in URI_FELDER}


def vokabular_angleichen(daten: dict[str, Any]) -> dict[str, Any]:
    """Eine Kopie mit stimmigen Vokabularfeldern: Rahmen und Punkte tragen URIs, die Labels
    folgen; ein Punktwert gleich dem Rahmen fällt weg (er gilt ohnehin)."""
    aus = copy.deepcopy(daten)
    oben = rahmen(aus)
    if any(oben.values()):
        aus["rahmen"] = {URI_FELDER[f]: u for f, u in oben.items() if u}
    else:
        aus.pop("rahmen", None)
    for feld, uris in oben.items():
        if feld in LABEL_FELDER:
            _setze(aus, feld, uris)
            aus.pop(URI_FELDER[feld], None)          # an der Wurzel stehen URIs nur im Rahmen

    def punkt(k: dict[str, Any]) -> None:
        for feld in URI_FELDER:
            eigene = _uris(k, feld)
            if eigene and eigene == oben[feld]:
                _entfernen(k, feld)              # gleich dem Rahmen: gilt ohnehin („wie oben“)
            else:
                _setze(k, feld, eigene)
        for kind in k.get("kinder") or []:
            if isinstance(kind, dict):
                punkt(kind)

    for k in aus.get("knoten") or []:
        if isinstance(k, dict):
            punkt(k)
    return aus


# ---------------------------------------------------------------------------------------------
# Entwurf → v2


def _properties(k: dict[str, Any], oben: dict[str, list[str]]) -> dict[str, list[str]]:
    props: dict[str, list[str]] = {v2.TITEL: [k["titel"]],
                                   v2.KURZTITEL: [k.get("kurztitel") or kurztitel(k["titel"])]}
    if k.get("beschreibung"):
        props[v2.BESCHREIBUNG] = [k["beschreibung"]]
    if isinstance(k.get("keywords"), list) and k["keywords"]:  # TV-3: ein String ist keine Liste
        props[v2.SCHLAGWORTE] = [w for w in k["keywords"] if isinstance(w, str)]
    for feld, schluessel in _PROPERTY.items():
        if werte := (_uris(k, feld) or oben[feld]):
            props[schluessel] = werte
    return props


def _knoten_v2(k: dict[str, Any], oben: dict[str, list[str]]) -> dict[str, Any]:
    aus: dict[str, Any] = {
        "key": k["id"], "title": k["titel"],
        "shorttitle": k.get("kurztitel") or kurztitel(k["titel"]),
        "status": k.get("status") or "new",
        "properties": _properties(k, oben),
        "contents": [{"id": str(i["i"]), **({"nodeId": i["node_id"]} if i.get("node_id") else {}),
                      "confidence": i.get("konfidenz", 1.0)}
                     for i in k.get("inhalte") or [] if isinstance(i, dict)],
        "subcollections": [_knoten_v2(c, oben) for c in k.get("kinder") or []
                           if isinstance(c, dict)],
    }
    if k.get("wlo_id"):
        aus["nodeId"] = k["wlo_id"]
    if isinstance(k.get("herkunft"), dict):
        aus["origin"] = {("type" if f == "typ" else f): w for f, w in k["herkunft"].items()}
    if isinstance(k.get("konfidenz"), int | float):
        aus["confidence"] = k["konfidenz"]
    return aus


def v2_aus_entwurf(daten: dict[str, Any], *, version: str = "v1",
                   generation: dict[str, Any] | None = None) -> dict[str, Any]:
    """Der Entwurf als Baum v2 (``metadata``, ``collection``, ``unassigned``)."""
    oben = rahmen(daten)
    collection = [_knoten_v2(k, oben) for k in daten.get("knoten") or [] if isinstance(k, dict)]
    genutzt: dict[str, str] = {}
    for feld in URI_FELDER:
        for uri in oben[feld]:
            genutzt[uri] = vokabular.label(feld, uri) or uri  # type: ignore[arg-type]

    def labels(knoten: list[dict[str, Any]]) -> None:
        for k in knoten:
            for feld, schluessel in _PROPERTY.items():
                for uri in k["properties"].get(schluessel, []):
                    genutzt.setdefault(uri, vokabular.label(feld, uri) or uri)  # type: ignore[arg-type]
            labels(k["subcollections"])

    labels(collection)
    frame = {"discipline_uri": oben["fach"], "educational_context_uri": oben["stufe"],
             "intended_end_user_role_uri": oben["rolle"]}
    angaben = boerdi_aus_entwurf(daten)
    metadata = {
        "title": daten.get("titel") or "",
        "description": daten.get("beschreibung") or "",
        "created_at": daten.get("erstellt") or datetime.now(UTC).isoformat(timespec="seconds"),
        "author": "BOERDi", "schema_version": v2.SCHEMA_VERSION,
        "version": daten.get("version") or version,
        "vocab_labels": genutzt,
        "generation": {**(generation or {}), "frame": frame,
                       **({BOERDI: angaben} if angaben else {})},
    }
    unassigned = [{"id": str(i["i"]), **({"nodeId": i["node_id"]} if i.get("node_id") else {}),
                   "reason": "no_matching_node"}
                  for i in daten.get(se.RESTE) or [] if isinstance(i, dict)]
    return v2.TopicTree.model_validate(
        {"metadata": metadata, "collection": collection, "unassigned": unassigned}).dump()


#: TV-3 (NV-2): Kopffelder des alten Formats, die unverändert unter ``boerdi`` stehen.
KOPF_FELDER: Final = ("quelle", "quelle_block", "thema", "wurzel_wlo_id", "gekuerzt", "gelesen",
                      "uebernahme")
#: Felder eines alten Punkts, die unter ``boerdi.knoten[id]`` stehen.
PUNKT_FELDER: Final = ("fundstelle", "abschnitte", "ausstehend")
#: Die Marke eines gekürzt gemerkten Entwurfs (``strukturentwurf_merken.OHNE_TEXTE``).
OHNE_TEXTE_ALT: Final = "_ohne_texte"


def boerdi_aus_entwurf(daten: dict[str, Any]) -> dict[str, Any]:
    """TV-3: was ein alter Entwurf trägt und v2 nicht — Kopf, Freitext-Fach, Namen der Inhalte,
    Angaben je Punkt (NV-2). Erwartet einen angeglichenen Entwurf (:func:`vokabular_angleichen`)."""
    aus: dict[str, Any] = {f: copy.deepcopy(daten[f]) for f in KOPF_FELDER if f in daten}
    aus.setdefault("quelle", "ki")
    if daten.get(OHNE_TEXTE_ALT) is True:
        aus["ohne_texte"] = True
    if isinstance(daten.get("fach"), str) and daten["fach"] and not rahmen(daten)["fach"]:
        aus["fach"] = daten["fach"]                       # Freitext ohne Vokabular-URI
    namen: dict[str, str] = {}
    knoten: dict[str, dict[str, Any]] = {}
    verweise = list(daten.get(se.RESTE) or [])
    for k, _ in se.alle(daten.get("knoten") or []):
        verweise += k.get("inhalte") or []
        eintrag = {f: copy.deepcopy(k[f]) for f in PUNKT_FELDER if f in k}
        if isinstance(k.get("fach"), str) and k["fach"] and not k.get("fach_uri"):
            eintrag["fach"] = k["fach"]
        if eintrag:
            knoten[str(k["id"])] = eintrag
    for i in verweise:
        if isinstance(i, dict) and isinstance(i.get("i"), int) and isinstance(i.get("name"), str):
            namen.setdefault(str(i["i"]), i["name"])
    if namen:
        aus["inhalte"] = namen
    if knoten:
        aus["knoten"] = knoten
    return aus


# ---------------------------------------------------------------------------------------------
# v2 → Entwurf (ÜBERGANG BIS TV-5: nur für das Widget-Modul, das noch das alte Format liest)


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
    """ÜBERGANG BIS TV-5 (TV-3): ein Baum v2 der Blockdaten im alten Format, wie es das Widget-
    Modul ``ui_strukturentwurf`` heute noch liest — die Chatbot-Angaben (``boerdi``) liefern, was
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
