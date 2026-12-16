"""Schutz der Vorlage beim Verfahren v2 (Plan 2026-12-15, TE-6, TV-4) — aus
``strukturentwurf_v2`` gelöst (TV-8, Review 1, MINOR 9, reine Verschiebung).

Invariante (``strukturentwurf_antwort.sicherheit``): an ein Modell geht von einem Entwurf der
Person nur, was die Moderation sah — die Kompaktfassung (Titel des Entwurfs, Titel der sichtbaren
Punkte). Beschreibungen, Schlagworte, Kurztitel und Herkunft der Person fallen vor dem Aufruf aus
dem Baum (:func:`vorbereiten`, :func:`schuetzen`), Punkte jenseits der Kompaktfassung gehen nur
gesperrt und ohne Titel hinaus, Kennungen werden ersetzt; danach kommt alles über den Schlüssel
zurück (:func:`ohne_alias`, :func:`zurueck`), und der Status wird gegen die Vorlage neu gerechnet.
:func:`verloren` zählt Punkte, die ohne Änderung fehlen. Rein, ohne I/O.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.themenbaum_v2 import schema as v2
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module import strukturentwurf_text as st

_PERSONENTEXT: Final = (v2.BESCHREIBUNG, v2.SCHLAGWORTE)


#: Steht im Baum an Stelle einer Beschreibung der Person: das Verfahren beschreibt den Punkt dann
#: nicht neu (es beschreibt sonst jeden Punkt ohne Text) und vergleicht ihn als unverändert
#: (Review TE, MAJOR 1). Kommt nie in den Entwurf zurück.
_PLATZHALTER: Final = "Beschreibung liegt vor."


@dataclass
class Vorbereitet:
    """Was vor dem Aufruf aus dem Baum fiel und danach über den Schlüssel zurückkommt."""

    personentext: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    #: Punkte jenseits der Kompaktfassung: nur gesperrt und ohne ihren Titel ans Verfahren —
    #: weder die KI noch die Moderation sah sie (Review TE, MAJOR 3; wie Gegenreview U2, 3)
    verborgen: dict[str, str] = field(default_factory=dict)
    #: Kennung → Ersatz ``p1…pN``: Kennungen stehen nicht in der Kompaktfassung, und die einer
    #: Gastseite tragen oft den Titel (``k-<titel>``) — Nach-Review TE, MINOR 3
    alias: dict[str, str] = field(default_factory=dict)
    #: Die Vorlage mit angeglichenem Vokabular — dagegen rechnet der Status (Nach-Review, MINOR 1)
    angeglichen: dict[str, Any] = field(default_factory=dict)


def vorbereiten(knoten: list[dict[str, Any]], sichtbar: set[str], vor: Vorbereitet) -> None:
    for k in knoten:
        props = k.get("properties") or {}
        original = k["key"]
        alt = {s: props.pop(s) for s in _PERSONENTEXT if s in props}
        if alt:
            vor.personentext[original] = alt
            if v2.BESCHREIBUNG in alt:
                props[v2.BESCHREIBUNG] = [_PLATZHALTER]
        if original not in sichtbar:
            vor.verborgen[original] = k["title"]
            k["title"] = f"Punkt {len(vor.verborgen)}"
        vor.alias[original] = k["key"] = f"p{len(vor.alias) + 1}"
        # Kurztitel und Herkunft der Person sah die Moderation nicht; die Herkunft kommt über die
        # Basis zurück (``strukturentwurf_v2_ergebnis``), der Kurztitel unten
        k["shorttitle"] = baum_bau.kurztitel(k["title"])
        for schluessel, wert in ((v2.TITEL, k["title"]), (v2.KURZTITEL, k["shorttitle"])):
            if schluessel in props:
                props[schluessel] = [wert]
        k.pop("origin", None)
        vorbereiten(k.get("subcollections") or [], sichtbar, vor)


def _vergleich(p: b.Punkt) -> tuple[Any, ...]:
    """Was den Status ``changed`` ausmacht: Titel, Kurztitel, Texte und Vokabular."""
    return (p.titel, p.kurztitel, p.beschreibung, p.schlagworte,
            *(sorted(p.uris(f)) for f in b.PROPERTY))


def _eltern(baum: dict[str, Any]) -> dict[str, str | None]:
    return {p.key: p.eltern for p in b.punkte(baum)}


_KENNUNGEN_JE_AENDERUNG: Final = ("key", "parent", "to")


def ohne_alias(antwort: dict[str, Any], vor: Vorbereitet) -> None:
    """Die Ersatzkennungen zurück — an Punkten, Änderungen, Fragen und Warnungen. Eine neue Kennung
    des Verfahrens, die zufällig einer alten gleicht, bekommt einen Zusatz."""
    rueck = {a: o for o, a in vor.alias.items()}
    belegt = set(vor.alias)

    def sammeln(liste: Any) -> None:     # alle Kennungen der Antwort, damit ein Zusatz frei ist
        for k in liste if isinstance(liste, list) else []:
            if isinstance(k, dict):
                if isinstance(k.get("key"), str) and k["key"] not in rueck:
                    belegt.add(k["key"])
                sammeln(k.get("subcollections"))

    sammeln(antwort.get("collection"))

    def neu(kennung: Any) -> Any:
        if not isinstance(kennung, str):
            return kennung
        if kennung not in rueck and kennung in vor.alias:      # gleicht einer alten Kennung
            frei = next(f"{kennung[:58]}-n{i}" for i in range(1, 10_000)
                        if f"{kennung[:58]}-n{i}" not in belegt)
            rueck[kennung] = frei
            belegt.add(frei)
        return rueck.get(kennung, kennung)

    def punkte(liste: Any) -> None:
        for k in liste if isinstance(liste, list) else []:
            if isinstance(k, dict):
                k["key"] = neu(k.get("key"))
                punkte(k.get("subcollections"))

    punkte(antwort.get("collection"))
    for c in antwort.get("changes") or []:
        if isinstance(c, dict):
            for f in _KENNUNGEN_JE_AENDERUNG:
                if f in c:
                    c[f] = neu(c[f])
            if isinstance(c.get("keys"), list):
                c["keys"] = [neu(x) for x in c["keys"]]
    for eintrag in [*(antwort.get("questions") or []), *(antwort.get("warnings") or [])]:
        if isinstance(eintrag, dict) and "key" in eintrag:
            eintrag["key"] = neu(eintrag["key"])


def verloren(antwort: dict[str, Any], vorlage: dict[str, Any], daten: dict[str, Any]) -> int:
    """Punkte der Vorlage, die fehlen, ohne dass eine Änderung sie (oder einen Vorfahren)
    entfernte — der Deckel des Verfahrens kennt gesperrte Punkte nicht (Nach-Review TE, MAJOR 1)."""
    # Nur ``remove`` nimmt den Ast mit; ``split`` und ``merge`` (ohne ``keys[0]``, der bleibt)
    # nehmen nur den Punkt selbst, seine Kinder hängen sie um (drittes Review TE, MAJOR)
    mit_ast: set[str] = set()
    nur_punkt: set[str] = set()
    for c in antwort.get("changes") or []:
        if not isinstance(c, dict):
            continue
        if c.get("op") == "remove" and c.get("key"):
            mit_ast.add(str(c["key"]))
        elif c.get("op") == "split" and c.get("key"):
            nur_punkt.add(str(c["key"]))
        elif c.get("op") == "merge":
            nur_punkt.update(str(x) for x in (c.get("keys") or [])[1:] if x)
    eltern = _eltern(vorlage)
    da = {p.key for p in b.punkte(daten)}

    def erklaerbar(kennung: str | None) -> bool:
        if kennung in nur_punkt:
            return True
        while kennung is not None:
            if kennung in mit_ast:
                return True
            kennung = eltern.get(kennung)
        return False

    return sum(1 for k in eltern if k not in da and not erklaerbar(k))


def zurueck(daten: dict[str, Any], vorlage: dict[str, Any], vor: Vorbereitet,
             neu_beschrieben: set[str]) -> None:
    """Texte der Person, verborgene Titel und Kurztitel zurück; danach den Status neu gegen die
    Vorlage — das Verfahren verglich gegen einen Baum ohne diese Texte (Review TE, MAJOR 1)."""
    alt = {p.key: p for p in b.punkte(vorlage)}
    alte_eltern, neue_eltern = _eltern(vorlage), _eltern(daten)
    for p in b.punkte(daten):
        k, kennung = p.knoten, p.key
        props = k.setdefault("properties", {})
        if kennung in vor.verborgen:
            k["title"] = vor.verborgen[kennung]
            props[v2.TITEL] = [k["title"]]
        if props.get(v2.BESCHREIBUNG) == [_PLATZHALTER]:
            props.pop(v2.BESCHREIBUNG)
        gemerkt = vor.personentext.get(kennung)
        if gemerkt and kennung not in neu_beschrieben:
            if text := gemerkt.get(v2.BESCHREIBUNG):
                props[v2.BESCHREIBUNG] = [text[0][:se.BESCHREIBUNG_ZEICHEN]]
            if worte := gemerkt.get(v2.SCHLAGWORTE):
                props[v2.SCHLAGWORTE] = list(worte)
        vorher = alt.get(kennung)
        k["shorttitle"] = baum_bau.kurztitel(k["title"])
        if vorher is not None and vorher.titel == k["title"] and vorher.kurztitel:
            k["shorttitle"] = vorher.kurztitel
        props[v2.KURZTITEL] = [k["shorttitle"]]
        jetzt = b.Punkt(k, p.ebene, p.eltern, p.extras)
        if vorher is None:
            k["status"] = "new"
        elif alte_eltern.get(kennung) != neue_eltern.get(kennung):
            k["status"] = "moved"
        elif _vergleich(jetzt) != _vergleich(vorher):
            k["status"] = "changed"
            if vorher.status == "suggested":
                k.pop("confidence", None)
        elif vorher.status == "suggested":           # ein unberührter Vorschlag bleibt einer
            k["status"] = "suggested"
            if "confidence" in vorher.knoten:
                k["confidence"] = vorher.knoten["confidence"]
        else:
            k["status"] = "unchanged"


def neu_beschrieben(antwort: dict[str, Any]) -> set[str]:
    return {str(c["key"]) for c in antwort.get("changes") or []
            if isinstance(c, dict) and c.get("op") == "describe" and c.get("key")}


def schuetzen(anfrage: dict[str, Any], vorlage: dict[str, Any]) -> Vorbereitet:
    """TV-4: die Vorlage im ``current_tree`` wie beim Ändern vorbereiten (Modulkopf, Invariante) —
    Texte der Person heraus, Punkte jenseits der Kompaktfassung gesperrt und ohne Titel, Kennungen
    ersetzt; im Feedback (Vertiefen nennt ``Kennung: Titel``) folgen die Kennungen."""
    angeglichen = b.lesen(vorlage) or {"collection": []}
    vor = Vorbereitet(angeglichen=angeglichen)
    tree = anfrage["current_tree"]
    vorbereiten(tree["collection"], st.sichtbare_ids(angeglichen), vor)
    # die Beschreibung des Entwurfs und frühere Erzeugungsangaben sind Text der Person bzw. ohne
    # Nutzen; ``_als_entwurf`` holt die Beschreibung aus der Basis zurück
    tree.pop("description", None)
    tree.pop("generation", None)
    feedback = anfrage.get("feedback")
    if isinstance(feedback, dict):
        if isinstance(feedback.get("text"), str) and vor.alias:
            muster = re.compile(r"(?<![\w-])(" + "|".join(
                re.escape(k) for k in sorted(vor.alias, key=len, reverse=True)) + r")(?=: )")
            feedback["text"] = muster.sub(lambda m: vor.alias[m.group(1)], feedback["text"])
        feedback["locked"] = [vor.alias[k] for k in vor.verborgen]
    return vor
