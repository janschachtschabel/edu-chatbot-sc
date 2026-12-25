"""Bestand → Entwurf (Paket U2, Plan 2026-11-04 T-13): eine WLO-Sammlung als Strukturentwurf.

Aus dem Ergebnis von ``browse_collection_tree`` (zwei Ebenen, Vorgaben des Themenbaums) wird ein
bearbeitbarer Entwurf — ohne LLM. Anders als der Themenbaum (``ui_module/themenbaum``) übernimmt
er Beschreibung und Schlagworte; wie dort trägt jeder Punkt die Kennung seiner WLO-Sammlung
(``nodeId``), damit eine spätere Übergabe weiß, was es schon gibt. Unter ``boerdi.knoten[key]``
stehen die Anzahl der Inhalte, wo der Server sie nennt (``inhalte_anzahl``, Plan 2026-12-25), und
``nicht_lesbar``, wo er die Unterthemen nicht lesen konnte oder durfte — ohne das sähe der Punkt
aus wie einer ohne Unterthemen.

Gedeckelt wie jeder Entwurf (``ui_module/strukturentwurf``); wo der Bestand mehr hat, steht
``gekuerzt``.

Dazu (Paket AS-Dd) die Brücke zum Anlegen: :func:`baum_aus_entwurf` macht aus dem Entwurf den Baum
für ``wlo_create_collection_tree``, :func:`mit_kennungen` trägt danach je Punkt die Kennung seiner
Sammlung ein — dasselbe Feld ``nodeId``.

TV-3 (Plan 2026-12-15, NV-10): Entwürfe sind Bäume v2. Die Kennung einer Sammlung steht als
``nodeId`` am Punkt, die der Wurzel unter ``boerdi.wurzel_wlo_id``. :func:`baum_aus_entwurf` liest
Titel, Beschreibung, Schlagworte und Fach/Stufe aus den ``properties`` (seit TV-8 die Labels aller
URIs). Kurztitel, Zielgruppe und ``nodeId`` nimmt ``wlo_create_collection_tree`` (noch) nicht an
(sein Argumentmodell weist fremde Felder ab).
"""

from __future__ import annotations

import copy
from typing import Any, Final

from boerdi.domain.werte import UUID
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.ui_module import strukturentwurf as se


def _wlo_id(wert: Any) -> str | None:
    # ganz, nicht nur am Anfang: ``$`` ließe ein Zeilenende durch (Review AS-Dd)
    return wert if isinstance(wert, str) and UUID.fullmatch(wert) else None


def _punkt(roh: Any, eltern: str | None, vergeben: set[str]) -> dict[str, Any] | None:
    if not isinstance(roh, dict):
        return None
    k = se.knoten_aus({"titel": roh.get("title"), "beschreibung": roh.get("description"),
                       "keywords": roh.get("keywords")}, "", wurzel={})
    if k is None:
        return None
    return baum_bau.punkt(se.neue_kennung(eltern, vergeben), k["titel"],
                          beschreibung=k.get("beschreibung") or "",
                          schlagworte=k.get("keywords"), node_id=_wlo_id(roh.get("nodeId")))


def aus_bestand(payload: Any, titel: str, *, ersatz_titel: str = "Gliederung aus edu-sharing"
                ) -> dict[str, Any] | None:
    """Block-Daten von ``ui_strukturentwurf`` (Baum v2, ``quelle: wlo``) — oder ``None`` ohne
    Punkte. ``ersatz_titel`` ohne Titel, in der Sprache der Person (``action.draft.ohneTitel``)."""
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        return None
    from boerdi.ui_module import themenbaum

    # SW-5: dieselbe Reihenfolge wie im Baum, aus dem der Entwurf entsteht — gesetzte Positionen
    # bleiben, wo keine unterscheidet, nach Titel.
    payload = themenbaum.geordnet(payload)
    vergeben: set[str] = set()
    extras: dict[str, dict[str, Any]] = {}

    def merke_angaben(punkt: dict[str, Any], roh: dict[str, Any]) -> None:
        # EF-7: Zahl und Lesbarkeit gehören zur Sammlung — nur mit ``nodeId``
        if punkt.get("nodeId"):
            werte = {"inhalte_anzahl": themenbaum.inhalte_anzahl(roh),
                     "nicht_lesbar": themenbaum.nicht_lesbar(roh)}
            if eigene := {k: w for k, w in werte.items() if w is not None}:
                extras[punkt["key"]] = eigene

    zahl = 0
    gekuerzt = payload.get("truncated") is True or len(payload["results"]) > se.HOECHSTENS_OBEN
    knoten: list[dict[str, Any]] = []
    for roh in payload["results"][:se.HOECHSTENS_OBEN]:
        if zahl >= se.HOECHSTENS_KNOTEN:
            gekuerzt = True
            break
        if (k := _punkt(roh, None, vergeben)) is None:
            continue
        merke_angaben(k, roh)
        zahl += 1
        kinder_roh = roh.get("children") if isinstance(roh.get("children"), list) else []
        gekuerzt = gekuerzt or roh.get("hasMoreChildren") is True
        gekuerzt = gekuerzt or len(kinder_roh) > se.HOECHSTENS_KINDER
        for kind_roh in kinder_roh[:se.HOECHSTENS_KINDER]:
            if zahl >= se.HOECHSTENS_KNOTEN:
                gekuerzt = True
                break
            if kind := _punkt(kind_roh, k["key"], vergeben):
                k["subcollections"].append(kind)
                merke_angaben(kind, kind_roh)
                zahl += 1
        knoten.append(k)
    if not knoten:
        return None
    ueberschrift = " ".join(titel.split())[:se.TITEL_ZEICHEN] if isinstance(titel, str) else ""
    angaben: dict[str, Any] = {}
    if wurzel := _wlo_id(payload.get("parent")):
        angaben["wurzel_wlo_id"] = wurzel
    if gekuerzt:
        angaben["gekuerzt"] = True
    if extras:
        angaben["knoten"] = extras
    return baum_bau.neuer_baum(ueberschrift or ersatz_titel, knoten, quelle="wlo",
                               angaben=angaben)


#: So viele Einträge des Anlage-Ergebnisses werden gelesen (der Server legt höchstens 250 an).
_HOECHSTENS_ANGELEGT: Final = 500


def _schluessel(pfad: str) -> str:
    """Der Pfad, wie der Server Titel vergleicht (``normTitle``: Rand, Leerraum, Groß/Klein) — je
    Glied. Ein Titel mit „/“ zerfällt auf beiden Seiten gleich."""
    return "/".join(" ".join(t.split()).lower() for t in pfad.split("/"))


def _kennungen(nodes: list[Any]) -> dict[str, str | None]:
    """Pfadschlüssel → Kennung aus dem Anlage-Ergebnis; ``None``: mehrdeutig (Review AS-Dd,
    Befund 4 — der Server hält „a/B“ und „A“→„B“ getrennt, der Schlüssel nicht). Eine Kennung gilt
    unabhängig vom Status (``failed`` mit ``code: exists`` trägt die vorhandene Sammlung)."""
    kennungen: dict[str, str | None] = {}
    for n in nodes[:_HOECHSTENS_ANGELEGT]:
        if isinstance(n, dict) and isinstance(n.get("path"), str) and (
                wlo := _wlo_id(n.get("nodeId"))):
            schluessel = _schluessel(n["path"])
            kennungen[schluessel] = wlo if kennungen.get(schluessel, wlo) == wlo else None
    return kennungen


def _punkte(baum: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """Jeder Punkt (Knoten v2) mit seinem Pfadschlüssel, in Baumreihenfolge."""
    pfade: dict[str, str] = {}
    aus: list[tuple[dict[str, Any], str]] = []
    for p in b.punkte(baum):
        eltern = pfade.get(p.eltern or "", "") if p.eltern else ""
        pfad = f"{eltern}/{_schluessel(p.titel)}" if eltern else _schluessel(p.titel)
        pfade.setdefault(p.key, pfad)
        aus.append((p.knoten, pfad))
    return aus


def mit_kennungen(entwurf: Any, angelegt: Any) -> dict[str, Any] | None:
    """Eine Kopie von ``entwurf`` (Baum v2), deren Punkte die
    Kennung ihrer angelegten Sammlung als ``nodeId`` tragen — oder ``None``, wenn Entwurf oder
    Ergebnis fehlen oder kein Punkt eine Kennung bekam (dann gilt ``bei_fehler``; Review AS-Dd,
    Befund 3).

    ``angelegt`` ist das Ergebnis von ``wlo_create_collection_tree`` (``{nodes: [{path, nodeId?,
    status}]}``) oder dessen Liste ``nodes``. Zugeordnet wird über den Titelpfad (Titel mit „/“
    verbunden, unter der Elternsammlung, ``collection-tree.ts``). Nur Kennungen in UUID-Form;
    mehrdeutige Pfade bekommen keine. Alte Kennungen (``nodeId``, ``wurzel_wlo_id``, etwa aus
    einem Entwurf aus dem Bestand) fallen weg — sie zeigten auf die Quellsammlung (Befund 2) —,
    und mit ihnen, was von dort stammt (Anzahl, Adresse, „es gibt mehr“; Plan 2026-12-25, EF-7)."""
    nodes = angelegt.get("nodes") if isinstance(angelegt, dict) else angelegt
    baum = b.lesen(entwurf)
    if baum is None or not isinstance(nodes, list):
        return None
    kennungen = _kennungen(nodes)
    neu = copy.deepcopy(baum)
    for feld in ("wurzel_wlo_id", "wurzel_url", "wurzel_mehr"):
        b.boerdi_schreiben(neu).pop(feld, None)
    for p in b.punkte(neu):
        for feld in b.BESTAND_FELDER:
            if feld in p.extras:
                baum_bau.knoten_extra(neu, p.key, feld, None)
    punkte = _punkte(neu)
    je_pfad: dict[str, int] = {}
    for _k, pfad in punkte:
        je_pfad[pfad] = je_pfad.get(pfad, 0) + 1
    verbunden = False
    for k, pfad in punkte:
        k.pop("nodeId", None)
        if je_pfad[pfad] == 1 and (wlo := kennungen.get(pfad)):
            k["nodeId"] = wlo
            verbunden = True
    return neu if verbunden else None


#: So viele Punkte nimmt ``wlo_create_collection_tree`` oben (``tree``, wie je Knoten
#: ``MAX_CHILDREN`` im MCP) — der Chatbot erlaubt oben :data:`se.HOECHSTENS_OBEN` (30).
OBEN_BEIM_ANLEGEN: Final = 15
#: So viele Werte nimmt der MCP je Feld (``discipline``/``educationalContext``: Liste bis 20).
WERTE_JE_FELD: Final = 20


def _labels(feld: str, uris: list[str]) -> list[str]:
    from boerdi.themenbaum_v2 import vokabular

    return list(dict.fromkeys(
        lab.strip() for u in uris
        if (lab := vokabular.label(feld, u)) and lab.strip()))  # type: ignore[arg-type]


def _oben(baum: dict[str, Any], feld: str) -> list[str]:
    """Die Labels des Rahmens — sonst der Freitext (ein Text oder eine Liste, MS-E1; wie
    ``baum.angaben``)."""
    return _labels(feld, b.rahmen(baum)[feld]) or b.freitext(baum, feld)


def _am_punkt(p: b.Punkt, feld: str, oben: list[str]) -> list[str]:
    """TV-8 (Review 3, C): ALLE Labels eines Punkts (früher nur das der ersten URI); ein eigener
    Freitext alter Entwürfe geht vor; ohne eigene Werte die des Rahmens."""
    frei = p.extras.get("fach") if feld == "fach" else None
    if isinstance(frei, str) and frei.strip():
        return [frei.strip()]
    return _labels(feld, p.uris(feld)) or oben


def _im_entwurf(entwurf: Any, feld: str) -> set[str]:
    baum = b.lesen(entwurf)
    if baum is None:
        return set()
    oben = _oben(baum, feld)
    return {w for w in [*oben, *(x for p in b.punkte(baum) for x in _am_punkt(p, feld, oben))]}


def faecher_im_entwurf(entwurf: Any) -> set[str]:
    """Jedes Fach (Label), das der Entwurf oder einer seiner Punkte nennt (für die
    Vokabular-Prüfung)."""
    return _im_entwurf(entwurf, "fach")


def stufen_im_entwurf(entwurf: Any) -> set[str]:
    """Jede Bildungsstufe (Label) des Entwurfs und seiner Punkte (TV-8, Review 3, C: geprüft wie
    das Fach)."""
    return _im_entwurf(entwurf, "stufe")


def _wert(labels: list[str]) -> str | list[str] | None:
    """Ein Label als Text (wie bisher), mehrere als Liste (der MCP nimmt bis zu 20)."""
    labels = labels[:WERTE_JE_FELD]
    return (labels[0] if len(labels) == 1 else labels) if labels else None


def baum_aus_entwurf(
    entwurf: Any, *, faecher: frozenset[str] | set[str] = frozenset(),
    stufen: frozenset[str] | set[str] = frozenset(),
) -> list[dict[str, Any]] | None:
    """Der Baum für ``wlo_create_collection_tree`` (``[{title, description?, discipline?,
    educationalContext?, keywords?, children?}]``) aus einem Entwurf — mit genau dessen Titeln,
    damit :func:`mit_kennungen` danach jeden Punkt findet (Review AS-Dd, Befund 5: eine Auswahl
    kann ``titel`` nicht in ``title`` umbenennen). ``None`` ohne Punkte.

    SW-2: Bildungsstufe und Schlagworte reisen mit, das Fach nur, wenn es in ``faecher`` steht —
    der Aufrufer nennt dort die Fächer des Entwurfs, die das Vokabular kennt (der Server lehnt mit
    einem unbekannten den GANZEN Baum ab; Review SW-2, Befund 2). TV-3 (NV-10): Fach und Stufe
    sind die Labels der URIs in ``properties`` (jeder Punkt trägt die wirksamen Werte,
    sonst gilt der Rahmen bzw. das Freitext-Fach alter Entwürfe). Ein Server, der die Felder nicht
    kennt, bekommt sie nicht (``services/mcp/baum_metadaten.fuer_den_server``).

    TV-8 (Review 3, C): ALLE Fächer und Stufen eines Punkts (Labels seiner URIs; der MCP nimmt
    eine Liste bis 20), und die Stufe nur, wenn sie in ``stufen`` steht — wie das Fach (eine
    unbekannte kippte sonst den ganzen Baum). Mehr als :data:`OBEN_BEIM_ANLEGEN` Punkte oben nimmt
    der MCP nicht; das prüft der Dienst (``werkzeuge._baum_aus_entwurf``) und sagt es der
    Person."""
    baum = b.lesen(entwurf)
    if baum is None:
        return None
    fach_oben, stufe_oben = _oben(baum, "fach"), _oben(baum, "stufe")

    def knoten(p: b.Punkt) -> dict[str, Any] | None:
        if not (titel := p.titel.strip()):
            return None
        punkt: dict[str, Any] = {"title": titel}
        if beschreibung := p.beschreibung.strip():
            punkt["description"] = beschreibung
        if fach := _wert([f for f in _am_punkt(p, "fach", fach_oben) if f in faecher]):
            punkt["discipline"] = fach
        if stufe := _wert([s for s in _am_punkt(p, "stufe", stufe_oben) if s in stufen]):
            punkt["educationalContext"] = stufe
        if schlagworte := [w.strip() for w in p.schlagworte if w.strip()]:
            punkt["keywords"] = schlagworte
        return punkt

    def ebene(liste: list[dict[str, Any]], tiefe: int, eltern: str | None) -> list[dict[str, Any]]:
        aus: list[dict[str, Any]] = []
        for roh in liste:
            p = b.Punkt(roh, tiefe, eltern, b.extras(baum, str(roh.get("key") or "")))
            if (punkt := knoten(p)) is None:
                continue
            # tiefer als ein Entwurf sein darf, geht nichts (der Server prüft seine Grenzen selbst)
            if tiefe < se.HOECHSTE_TIEFE and (kinder := ebene(p.kinder, tiefe + 1, p.key)):
                punkt["children"] = kinder
            aus.append(punkt)
        return aus

    return ebene([k for k in baum["collection"] if isinstance(k, dict)], 1, None) or None
