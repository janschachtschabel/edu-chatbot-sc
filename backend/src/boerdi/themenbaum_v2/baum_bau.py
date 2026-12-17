"""Bauen, Prüfen und Bereinigen eines Strukturentwurfs v2 (Plan 2026-12-15, TV-3).

Gegenstück zu :mod:`.baum` (Lesen): alle Schreiber — das Verfahren (``strukturentwurf_v2``),
Ordner ohne LLM (``strukturentwurf_ordner``), der Bestand (``strukturentwurf_bestand``), der
Rückweg der Redaktion, die Vormerkung — bauen hierüber einen Baum v2 und prüfen ihn mit
:func:`fehler` gegen dieselben Grenzen wie bisher (Tiefe 4, 30 oben, 15 Kinder, 250 Knoten,
Titel 120, Kurztitel 20, Beschreibung 300, Schlagworte 8 × 40, 500 Vokabularwerte je Feld
(MS-E7), 500 Inhalte).

Rein und ohne I/O.
"""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

from boerdi.domain.werte import UUID
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2 import vokabular
from boerdi.themenbaum_v2.pruefung import KURZTITEL_ZEICHEN, SCHLUESSEL, VOKABULAR_WERTE
from boerdi.ui_module import strukturentwurf as se

#: Eine edu-sharing-Kennung (``nodeId``).


def kurztitel(titel: str) -> str:
    """Der Kurztitel aus dem Titel: ganze Wörter bis 20 Zeichen, sonst hart gekürzt."""
    if len(titel) <= KURZTITEL_ZEICHEN:
        return titel
    aus = ""
    for wort in titel.split():
        if len(f"{aus} {wort}".strip()) > KURZTITEL_ZEICHEN:
            break
        aus = f"{aus} {wort}".strip()
    return aus or titel[:KURZTITEL_ZEICHEN]


def _zeile(wert: Any) -> Any:
    return " ".join(wert.split()) if isinstance(wert, str) else wert


# --- Bauen -------------------------------------------------------------------------------------

def punkt(key: str, titel: str, *, beschreibung: str = "", schlagworte: list[str] | None = None,
          node_id: str | None = None, uris: dict[str, list[str]] | None = None,
          kinder: list[dict[str, Any]] | None = None,
          contents: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Ein Punkt v2 mit Titel, Kurztitel und den bekannten Properties."""
    kurz = kurztitel(titel)
    props: dict[str, list[str]] = {v2.TITEL: [titel], v2.KURZTITEL: [kurz]}
    if beschreibung:
        props[v2.BESCHREIBUNG] = [beschreibung]
    if schlagworte:
        props[v2.SCHLAGWORTE] = list(schlagworte)
    for feld, werte in (uris or {}).items():
        if werte:
            props[b.PROPERTY[feld]] = list(werte)
    aus: dict[str, Any] = {"key": key, "title": titel, "shorttitle": kurz, "status": "new",
                           "properties": props, "contents": list(contents or []),
                           "subcollections": list(kinder or [])}
    if node_id:
        aus["nodeId"] = node_id
    return aus


def vocab_labels(baum: dict[str, Any]) -> dict[str, str]:
    """URI → Label für jede genutzte URI (Rahmen und Punkte)."""
    genutzt: dict[str, str] = {}
    for feld, uris in b.rahmen(baum).items():
        for uri in uris:
            genutzt[uri] = vokabular.label(feld, uri) or uri  # type: ignore[arg-type]
    for p in b.punkte(baum):
        for feld in b.PROPERTY:
            for uri in p.uris(feld):
                genutzt.setdefault(uri, vokabular.label(feld, uri) or uri)  # type: ignore[arg-type]
    return genutzt


def neuer_baum(titel: str, collection: list[dict[str, Any]], *, quelle: str,
               beschreibung: str = "", rahmen: dict[str, list[str]] | None = None,
               unassigned: list[dict[str, Any]] | None = None,
               angaben: dict[str, Any] | None = None) -> dict[str, Any]:
    """Ein neuer Baum v2 mit Kopf, Rahmen und Chatbot-Angaben (``quelle`` und ``angaben``)."""
    oben = rahmen or {}
    baum: dict[str, Any] = {
        "metadata": {
            "title": titel, "description": beschreibung,
            "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "author": "BOERDi", "schema_version": v2.SCHEMA_VERSION, "version": "v1",
            "vocab_labels": {},
            "generation": {"frame": {s: list(oben.get(f) or []) for f, s in b.FRAME.items()},
                           b.BOERDI: {"quelle": quelle, **(angaben or {})}},
        },
        "collection": collection,
        "unassigned": list(unassigned or []),
    }
    baum["metadata"]["vocab_labels"] = vocab_labels(baum)
    return baum


def knoten_extra(baum: dict[str, Any], schluessel: str, feld: str, wert: Any) -> None:
    """Eine Chatbot-Angabe an einem Punkt setzen (``None``: entfernen)."""
    knoten = b.boerdi_schreiben(baum).setdefault("knoten", {})
    eintrag = knoten.setdefault(schluessel, {})
    if wert is None:
        eintrag.pop(feld, None)
    else:
        eintrag[feld] = wert
    if not eintrag:
        knoten.pop(schluessel, None)
    if not knoten:
        b.boerdi_schreiben(baum).pop("knoten", None)


def rahmen_folgen(baum: dict[str, Any], alter: dict[str, list[str]]) -> None:
    """Punkte, die genau den alten Rahmenwert tragen, folgen einem geänderten Rahmen — wie im
    alten Format „wie oben“ (Doku Redaktion, 15.12.)."""
    neu = b.rahmen(baum)
    for feld, schluessel in b.PROPERTY.items():
        if sorted(alter.get(feld) or []) == sorted(neu[feld]) or not alter.get(feld):
            continue
        for p in b.punkte(baum):
            props = p.knoten.setdefault("properties", {})
            if sorted(p.uris(feld)) == sorted(alter[feld]):
                if neu[feld]:
                    props[schluessel] = list(neu[feld])
                else:
                    props.pop(schluessel, None)


# --- Bereinigen --------------------------------------------------------------------------------

def bekannte(feld: str, werte: list[Any]) -> list[str]:
    """Nur URIs des Vokabulars, in der Vergleichsform und ohne Doppel."""
    aus: list[str] = []
    for w in werte:
        if isinstance(w, str) and vokabular.kennt(feld, w):  # type: ignore[arg-type]
            u = vokabular.normalisiert(w)
            if u not in aus:
                aus.append(u)
    return aus


def normalisiert(baum: dict[str, Any]) -> dict[str, Any]:
    """Eine Kopie, in der jeder Text eine Zeile ist (Review U2, Befund 4 — eine Rahmen-Startzeile
    ließe sich sonst in einem Titel nachbilden): Titel, Kurztitel, Beschreibungen, Schlagworte,
    Namen der Inhalte und die Chatbot-Angaben. TV-5 (Nutzer 15.12.): in Fach, Stufe und Rolle —
    am Punkt wie im Rahmen — bleiben nur URIs des Vokabulars (nie Freitext, nie fremde URIs)."""
    aus = copy.deepcopy(baum)
    meta = aus.get("metadata")
    if isinstance(meta, dict):
        for f in ("title", "description"):
            meta[f] = _zeile(meta.get(f)) if f in meta else meta.get(f)
        rahmen = (meta.get("generation") or {}).get("frame")
        if isinstance(rahmen, dict):
            for feld, s in b.FRAME.items():
                if isinstance(rahmen.get(s), list):
                    rahmen[s] = bekannte(feld, rahmen[s])
    vokabular_props = {s: feld for feld, s in b.PROPERTY.items()}
    for p in b.punkte(aus):
        for f in ("title", "shorttitle"):
            if f in p.knoten:
                p.knoten[f] = _zeile(p.knoten[f])
        _titel_angleichen(p.knoten)
        props = p.knoten.get("properties")
        if isinstance(props, dict):
            for s, werte in list(props.items()):
                if not isinstance(werte, list):
                    continue
                if s in vokabular_props:
                    bekannt = bekannte(vokabular_props[s], werte)
                    if bekannt:
                        props[s] = bekannt
                    else:
                        del props[s]
                else:
                    props[s] = [_zeile(w) for w in werte]
    angaben = b.boerdi(aus)
    for f, w in list(angaben.items()):
        if isinstance(w, str):
            angaben[f] = _zeile(w)
        elif isinstance(w, list) and f in ("fach", "bildungsstufe", "zielgruppe"):
            # MS-Fix 1: auch die Listen von Fach/Stufe/Zielgruppe einzeilig
            angaben[f] = [z for x in w if isinstance(x, str) and (z := _zeile(x))]
    if isinstance(angaben.get("inhalte"), dict):
        angaben["inhalte"] = {n: _zeile(w) for n, w in angaben["inhalte"].items()}
    if isinstance(angaben.get("knoten"), dict):
        for eintrag in angaben["knoten"].values():
            if isinstance(eintrag, dict):
                for f in ("fundstelle", "fach"):
                    if f in eintrag:
                        eintrag[f] = _zeile(eintrag[f])
    return aus


def _titel_angleichen(k: dict[str, Any]) -> None:
    """TV-8 (Review 2, MAJOR 1): dieselbe Regel wie ``bereinigt`` im Modul — sonst wiche der
    übernommene Stand vom Stand des Moduls ab, und die Shell schickte ihn als neuen Vorschlag
    zurück. ``cm:title`` folgt ``title``; ein leerer Kurztitel kommt aus der Property
    ``ccm:collectionshorttitle``, sonst aus dem Titel; die Property folgt ``shorttitle``."""
    titel = k.get("title")
    props = k.get("properties")
    if not isinstance(titel, str) or not isinstance(props, dict):
        return
    if v2.TITEL in props:
        props[v2.TITEL] = [titel]
    alt = props.get(v2.KURZTITEL)
    aus_prop = alt[0] if isinstance(alt, list) and alt and isinstance(alt[0], str) else ""
    kurz = k.get("shorttitle") if isinstance(k.get("shorttitle"), str) else ""
    kurz = (kurz or aus_prop).strip()[:KURZTITEL_ZEICHEN]
    traegt = "shorttitle" in k or v2.KURZTITEL in props
    if not (kurz and kurz != kurztitel(titel)):
        kurz = kurztitel(titel) if kurz or traegt else ""
    if "shorttitle" in k or kurz:
        k["shorttitle"] = kurz
    if v2.KURZTITEL in props:
        if kurz:
            props[v2.KURZTITEL] = [kurz]
        else:
            del props[v2.KURZTITEL]


def mit_knoten_ids(baum: dict[str, Any], ids: dict[int, str]) -> dict[str, Any]:
    """Eine Kopie, in der jeder Verweis seine ``nodeId`` nur aus ``ids`` (``i`` → node_id der
    gebundenen Ablage) trägt — eine vom Client geschickte fällt weg (Review TG-3d–f, MINOR 8)."""
    aus = copy.deepcopy(baum)
    for ref in b.alle_verweise(aus):
        ref.pop("nodeId", None)
        i = ref.get("id")
        if isinstance(i, str) and i.isdigit() and int(i) in ids:
            ref["nodeId"] = ids[int(i)]
    return aus


def ohne_inhalte(baum: dict[str, Any]) -> dict[str, Any]:
    """Der Baum ohne Verweise und ohne Namen der Materialien (Review TG-3d–f, MINOR 7)."""
    aus = copy.deepcopy(baum)
    for p in b.punkte(aus):
        p.knoten["contents"] = []
    aus["unassigned"] = []
    b.boerdi_schreiben(aus).pop("inhalte", None)
    return aus


def ohne_texte(baum: dict[str, Any]) -> dict[str, Any]:
    """Ohne Beschreibungen, Schlagworte und Inhalte (``strukturentwurf_merken``) — mit Marke."""
    aus = ohne_inhalte(baum)
    for p in b.punkte(aus):
        props = p.knoten.get("properties")
        if isinstance(props, dict):
            props.pop(v2.BESCHREIBUNG, None)
            props.pop(v2.SCHLAGWORTE, None)
    b.boerdi_schreiben(aus)["ohne_texte"] = True
    return aus


# --- Prüfen ------------------------------------------------------------------------------------

def _text_fehler(was: str, wert: Any, deckel: int, *, pflicht: bool = False) -> list[str]:
    if not isinstance(wert, str):
        return [f"{was}: kein Text"] if pflicht or wert is not None else []
    if pflicht and not wert.strip():
        return [f"{was}: leer"]
    return [f"{was}: länger als {deckel} Zeichen"] if len(wert) > deckel else []


def _punkt_fehler(p: b.Punkt) -> list[str]:
    k, wer = p.knoten, f"„{p.key[:40]}“"
    aus = _text_fehler(f"Titel von {wer}", k.get("title"), se.TITEL_ZEICHEN, pflicht=True)
    aus += _text_fehler(f"Kurztitel von {wer}", k.get("shorttitle"), KURZTITEL_ZEICHEN)
    if len(p.kinder) > se.HOECHSTENS_KINDER:
        aus.append(f"{wer}: {len(p.kinder)} Unterknoten, höchstens {se.HOECHSTENS_KINDER}")
    if p.ebene > se.HOECHSTE_TIEFE:
        aus.append(f"{wer}: zu tief (Ebene {p.ebene}, höchstens {se.HOECHSTE_TIEFE})")
    if len(p.beschreibung) > se.BESCHREIBUNG_ZEICHEN:
        aus.append(f"Beschreibung von {wer}: länger als {se.BESCHREIBUNG_ZEICHEN} Zeichen")
    worte = p.schlagworte
    if len(worte) > se.KEYWORDS or any(not w or len(w) > se.KEYWORD_ZEICHEN for w in worte):
        aus.append(f"Schlagworte von {wer}: höchstens {se.KEYWORDS} × {se.KEYWORD_ZEICHEN}")
    for feld in b.PROPERTY:
        if len(p.uris(feld)) > VOKABULAR_WERTE:
            aus.append(f"{wer}: mehr als {VOKABULAR_WERTE} Werte bei {feld}")
    if p.node_id is not None and not UUID.fullmatch(p.node_id):
        aus.append(f"{wer}: Kennung der Sammlung ungültig")
    return aus


def fehler(baum: Any, *, leer: bool = False) -> list[str]:
    """Was am Baum nicht passt (leer = passt): Form v2, Grenzen und eindeutige Schlüssel.
    ``leer``: ein Baum ohne Punkt ist erlaubt (eine Antwort, in der die Person alles löschte)."""
    if not b.ist_v2(baum):
        return ["kein Baum im Format v2"]
    aus: list[str] = []
    collection = baum["collection"]
    if not collection and not leer:
        aus.append("Der Baum hat keinen Knoten.")
    if len(collection) > se.HOECHSTENS_OBEN:
        aus.append(f"{len(collection)} Knoten oben, höchstens {se.HOECHSTENS_OBEN}")
    aus += _text_fehler("Titel des Baums", b.titel(baum), se.TITEL_ZEICHEN, pflicht=True)
    aus += _text_fehler("Beschreibung des Baums", b.beschreibung(baum), se.BESCHREIBUNG_ZEICHEN)
    gesehen: set[str] = set()
    zahl = 0
    for p in b.punkte(baum):
        zahl += 1
        if not SCHLUESSEL.fullmatch(p.key):
            aus.append(f"Schlüssel „{p.key[:40]}“ ungültig")
        elif p.key in gesehen:
            aus.append(f"Kennung „{p.key}“ doppelt")
        gesehen.add(p.key)
        aus += _punkt_fehler(p)
    if zahl > se.HOECHSTENS_KNOTEN:
        aus.append(f"{zahl} Knoten, höchstens {se.HOECHSTENS_KNOTEN}")
    if (inhalte := len(b.alle_verweise(baum))) > se.HOECHSTENS_INHALTE:
        aus.append(f"{inhalte} Inhalte, höchstens {se.HOECHSTENS_INHALTE}")
    for feld, uris in b.rahmen(baum).items():
        if len(uris) > VOKABULAR_WERTE:
            aus.append(f"Rahmen: mehr als {VOKABULAR_WERTE} Werte bei {feld}")
    return aus
