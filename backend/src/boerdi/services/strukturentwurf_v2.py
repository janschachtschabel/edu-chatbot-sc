"""Strukturentwurf über das Verfahren v2 (Plan 2026-12-15, TE-6, RE-11/RE-14; TV-4).

Jeder Entwurf führt über ``themenbaum_v2.treiber`` (Nachbau des Themenbaumgenerators oder der
Generator selbst, ``TOPIC_TREE_DRIVER``):

* :func:`erzeugen` (TV-4) — jede Erzeugung von ``ui_strukturentwurf``: eine Anfrage v2 aus
  ``themenbaum_v2.anfrage_bau`` (Thema, Dokument, Materialien, Ordner, Vertiefen, Ergänzen).
  TV-3: das Ergebnis IST der Baum v2 der Blockdaten (``strukturentwurf_v2_ergebnis``) — ohne
  Umweg über das alte Format. Fundstellen aus ``origin`` und die Namen der Inhalte stehen unter
  ``metadata.generation.boerdi``.
* :func:`aendern` — „füge X hinzu“, „lege A und B zusammen“: der Entwurf geht als
  ``current_tree`` mit dem Wunsch der Person als ``feedback.text`` in ``mode: refine``. Rückfragen
  des Verfahrens (``questions``) kommen mit zurück.

Invariante (``strukturentwurf_antwort.sicherheit``): an ein Modell geht von einem Entwurf der
Person nur, was die Moderation sah —
die Kompaktfassung (Titel des Entwurfs, Titel der sichtbaren Punkte). Beschreibungen, Schlagworte,
Kurztitel und Herkunft der Person fallen vor dem Aufruf aus dem Baum, Punkte jenseits der
Kompaktfassung gehen nur gesperrt und ohne Titel hinaus; danach kommt alles über den Schlüssel
zurück, und der Status wird gegen die Vorlage neu gerechnet. TV-4: das gilt auch für Vertiefen und
Ergänzen (:func:`_schuetzen`). Alle übrigen Texte der Anfrage (Dokument, Materialien, Ordner)
moderiert der Aufrufer vorher (``ui_module/dienst_quellen``, NV-8).

TV-1 (Plan 2026-12-15, NV-9): ein Lauf ohne Baum nennt den Grund wie der alte Dienst
(``ausgelastet``, ``frist``, ``voruebergehend``, sonst ``fehler``; ``themenbaum_v2.fehlergrund``),
und die Vorgaben des Ablaufs gehen — auch beim Ändern — an den Treiber, nicht in die Hinweise.
"""

from __future__ import annotations

import copy
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.services import strukturentwurf_v2_ergebnis as ergebnis_baum
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import anfrage_bau, baum_bau, fehlergrund, pruefung, vokabular
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import schema as v2
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module import strukturentwurf_text as st

logger = logging.getLogger(__name__)

PHASE_AENDERN: Final = "strukturentwurf_aendern"
PHASE_THEMA: Final = "strukturentwurf_v2"
#: Frist eines Änderungslaufs (ein bis zwei Aufrufe).
FRIST_AENDERN_S: Final = 90.0
#: So viele Rückfragen gehen höchstens an die Person.
HOECHSTENS_FRAGEN: Final = 4
_PERSONENTEXT: Final = (v2.BESCHREIBUNG, v2.SCHLAGWORTE)


@dataclass
class Ergebnis:
    daten: dict[str, Any] | None = None
    grund: str | None = None
    fragen: list[dict[str, Any]] = field(default_factory=list)
    aenderungen: list[str] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)
    nicht_umgesetzt: list[str] = field(default_factory=list)


def _treiber() -> str:
    # TV-4 (NV-4): nur noch ``local`` und ``generator`` (``classic`` bildet ``settings`` ab)
    return "generator" if get_settings().topic_tree_driver == "generator" else "local"


#: Steht im Baum an Stelle einer Beschreibung der Person: das Verfahren beschreibt den Punkt dann
#: nicht neu (es beschreibt sonst jeden Punkt ohne Text) und vergleicht ihn als unverändert
#: (Review TE, MAJOR 1). Kommt nie in den Entwurf zurück.
_PLATZHALTER: Final = "Beschreibung liegt vor."


@dataclass
class _Vorbereitet:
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


def _vorbereiten(knoten: list[dict[str, Any]], sichtbar: set[str], vor: _Vorbereitet) -> None:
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
        _vorbereiten(k.get("subcollections") or [], sichtbar, vor)


def _vergleich(p: b.Punkt) -> tuple[Any, ...]:
    """Was den Status ``changed`` ausmacht: Titel, Kurztitel, Texte und Vokabular."""
    return (p.titel, p.kurztitel, p.beschreibung, p.schlagworte,
            *(sorted(p.uris(f)) for f in b.PROPERTY))


def _eltern(baum: dict[str, Any]) -> dict[str, str | None]:
    return {p.key: p.eltern for p in b.punkte(baum)}


_KENNUNGEN_JE_AENDERUNG: Final = ("key", "parent", "to")


def _ohne_alias(antwort: dict[str, Any], vor: _Vorbereitet) -> None:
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


def _verloren(antwort: dict[str, Any], vorlage: dict[str, Any], daten: dict[str, Any]) -> int:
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


def _zurueck(daten: dict[str, Any], vorlage: dict[str, Any], vor: _Vorbereitet,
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


def _neu_beschrieben(antwort: dict[str, Any]) -> set[str]:
    return {str(c["key"]) for c in antwort.get("changes") or []
            if isinstance(c, dict) and c.get("op") == "describe" and c.get("key")}


def _frame(baum: dict[str, Any]) -> dict[str, list[str]]:
    return {schluessel: b.rahmen(baum)[feld] for feld, schluessel in b.FRAME.items()}


def _fragen(antwort: dict[str, Any]) -> list[dict[str, Any]]:
    aus = []
    for q in antwort.get("questions") or []:
        if not isinstance(q, dict) or not isinstance(q.get("text"), str) or not q["text"].strip():
            continue
        optionen = [o[:60] for o in q.get("options") or [] if isinstance(o, str) and o.strip()][:4]
        aus.append({"text": " ".join(q["text"].split())[:300], "optionen": optionen})
    return aus[:HOECHSTENS_FRAGEN]


#: Warnungen des Verfahrens, die heißen: nicht alles wurde umgesetzt (Review TE, MAJOR 2).
_NICHT_UMGESETZT: Final = frozenset({"CHANGE_REJECTED", "SPLIT_FAILED", "EXPAND_FAILED",
                                      "LIMIT_DEPTH", "LIMIT_NODES", "LIMIT_CHILDREN",
                                      "DEADLINE_EXCEEDED", "FEEDBACK_IGNORED"})


def _im_ergebnis(c: dict[str, Any], ids: set[str], titel: set[str]) -> bool:
    """Steht die gemeldete Änderung im Ergebnis? Der Deckel kann einen Punkt danach verwerfen."""
    if c.get("op") in ("remove", "split"):         # beide tragen die alte, nun fehlende Kennung
        return c.get("key") not in ids
    if c.get("key"):
        return str(c["key"]) in ids
    if c.get("op") == "add":
        return " ".join(str(c.get("title") or "").split()) in titel
    return True


def _aenderungen(antwort: dict[str, Any], daten: dict[str, Any]) -> list[str]:
    punkte = list(b.punkte(daten))
    ids, titel = {p.key for p in punkte}, {p.titel for p in punkte}
    aus = []
    for c in antwort.get("changes") or []:
        if isinstance(c, dict) and isinstance(c.get("op"), str) and _im_ergebnis(c, ids, titel):
            name = c.get("title") or c.get("key") or ", ".join(c.get("keys") or [])
            aus.append(f"{c['op']}: {' '.join(str(name).split())[:80]}" if name else c["op"])
    return aus[:20]


def _nicht_umgesetzt(antwort: dict[str, Any]) -> list[str]:
    """Nur die Codes, je einmal — die Meldungen tragen Titel aus dem Baum."""
    codes = [w.get("code") for w in antwort.get("warnings") or [] if isinstance(w, dict)]
    return sorted({c for c in codes if c in _NICHT_UMGESETZT})


async def _rufen(anfrage: dict[str, Any], *, usage_acc: dict[str, Any] | None, phase: str,
                 frist_s: float, vorgaben: str = "") -> tuple[dict[str, Any] | None, str | None]:
    from boerdi.themenbaum_v2 import treiber
    from boerdi.themenbaum_v2.verfahren import llm_json_dienst
    from boerdi.themenbaum_v2.verfahren.fehler import (
        AnfrageFehler,
        LlmSchrittFehler,
        VerfahrenFehler,
    )

    try:
        antwort = await treiber.erzeuge_baum(
            anfrage, treiber=_treiber(), frist_s=frist_s,
            llm=llm_json_dienst(usage_acc=usage_acc, phase=phase), vorgaben=vorgaben,
            usage_acc=usage_acc, phase=phase)
    except TimeoutError:
        return None, fehlergrund.FRIST
    except (AnfrageFehler, LlmSchrittFehler, VerfahrenFehler, treiber.TreiberFehler) as err:
        # TV-1: der Grund aus der Kette der Ursachen; ohne Text des Modells oder des Generators
        grund = fehlergrund.grund(err)
        logger.warning("Verfahren v2 ohne Ergebnis: %s (%s)",
                       getattr(err, "code", type(err).__name__), grund)
        return None, grund
    return antwort, None


async def aendern(vorlage: dict[str, Any], wunsch: str, *, usage_acc: dict[str, Any] | None = None,
                  frist_s: float = FRIST_AENDERN_S, vorgaben: str = "") -> Ergebnis:
    """Den Entwurf ``vorlage`` nach dem Wunsch der Person ändern. ``vorgaben`` (TV-1): Text der
    Redaktion aus dem Ablauf, wie beim Erzeugen."""
    angeglichen = b.lesen(vorlage)
    if angeglichen is None:
        return Ergebnis(grund="abweichung")
    baum = copy.deepcopy(angeglichen)
    vor = _Vorbereitet(angeglichen=angeglichen)
    _vorbereiten(baum["collection"], st.sichtbare_ids(angeglichen), vor)
    titel = " ".join(b.titel(angeglichen).split())[:2000]
    version = str((angeglichen.get("metadata") or {}).get("version") or "")
    anfrage: dict[str, Any] = {
        # nur der Titel als Thema: ihn sah die Moderation (``thema`` steht nicht im Rahmen)
        "mode": "refine", "use_case": "topic", "topic": titel or None,
        "current_tree": {"title": titel, "collection": baum["collection"],
                         **({"version": version[:50]} if version else {})},
        "feedback": {"text": " ".join(wunsch.split())[:8000],
                     "locked": [vor.alias[k] for k in vor.verborgen]},
        "frame": _frame(angeglichen),
        "options": {"assign_contents": False},
    }
    antwort, grund = await _rufen(anfrage, usage_acc=usage_acc, phase=PHASE_AENDERN,
                                  frist_s=frist_s, vorgaben=vorgaben)
    if antwort is None:
        return Ergebnis(grund=grund)
    return _als_entwurf(antwort, angeglichen, vor)


def _als_entwurf(antwort: dict[str, Any], basis: dict[str, Any],
                 vor: _Vorbereitet | None) -> Ergebnis:
    if vor is not None:
        _ohne_alias(antwort, vor)
    geprueft = pruefung.pruefe(antwort)
    if geprueft.baum is None:
        logger.warning("Verfahren v2: Baum passt nicht (%d Abweichungen)", len(geprueft.fehler))
        return Ergebnis(grund="abweichung")
    hinweise = list(geprueft.hinweise)
    # TV-3: das Ergebnis ist der Baum v2 der Blockdaten (kein Umweg über das alte Format)
    daten = ergebnis_baum.aus_verfahren(geprueft.baum, basis, hinweise)
    if vor is not None:
        if verloren := _verloren(antwort, vor.angeglichen, daten):
            logger.warning("Verfahren v2: %d Punkte der Vorlage ohne Änderung verloren", verloren)
            return Ergebnis(grund="abweichung")
        _zurueck(daten, vor.angeglichen, vor, _neu_beschrieben(antwort))
        if b.beschreibung(basis) and not b.beschreibung(daten):
            daten["metadata"]["description"] = b.beschreibung(basis)
    return Ergebnis(daten=baum_bau.normalisiert(daten), fragen=_fragen(antwort),
                    aenderungen=_aenderungen(antwort, daten), hinweise=hinweise,
                    nicht_umgesetzt=_nicht_umgesetzt(antwort))


# --- TV-4: jede Erzeugung ---------------------------------------------------------------------

def _schuetzen(anfrage: dict[str, Any], vorlage: dict[str, Any]) -> _Vorbereitet:
    """TV-4: die Vorlage im ``current_tree`` wie beim Ändern vorbereiten (Modulkopf, Invariante) —
    Texte der Person heraus, Punkte jenseits der Kompaktfassung gesperrt und ohne Titel, Kennungen
    ersetzt; im Feedback (Vertiefen nennt ``Kennung: Titel``) folgen die Kennungen."""
    angeglichen = b.lesen(vorlage) or {"collection": []}
    vor = _Vorbereitet(angeglichen=angeglichen)
    tree = anfrage["current_tree"]
    _vorbereiten(tree["collection"], st.sichtbare_ids(angeglichen), vor)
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


async def erzeugen(anfrage: dict[str, Any], *, basis: dict[str, Any],
                   vorlage: dict[str, Any] | None = None, usage_acc: dict[str, Any] | None = None,
                   frist_s: float, vorgaben: str = "", phase: str = PHASE_THEMA) -> Ergebnis:
    """TV-4: ein Entwurf aus einer Anfrage v2 (``anfrage_bau.anfrage_v2``).

    ``basis``: Kopf des Ergebnisses als Baum v2 (:func:`kopf` oder die Vorlage; Chatbot-Angaben
    unter ``boerdi``) mit den Inhalten der Anfrage als ``unassigned`` (``Gebaut.inhalte``) — nur
    Inhalte, die sie kennt, kommen zurück (``strukturentwurf_v2_ergebnis``). ``vorlage``: der
    Entwurf der Person bei ``mode: refine`` (wird vor dem Aufruf geschützt, :func:`_schuetzen`);
    Pflicht, sobald die Anfrage einen ``current_tree`` trägt (sonst ``ValueError``)."""
    anfrage = copy.deepcopy(anfrage)
    vor = None
    if isinstance(anfrage.get("current_tree"), dict):
        if vorlage is None:
            # TV-7: ein ``current_tree`` ohne die Vorlage dazu ginge ungeschützt hinaus (Texte der
            # Person, nicht sichtbare Punkte) — ein Programmfehler, kein Lauf
            raise ValueError("current_tree ohne vorlage: der Schutz der Vorlage fehlt")
        vor = _schuetzen(anfrage, vorlage)
    antwort, grund = await _rufen(anfrage, usage_acc=usage_acc, phase=phase, frist_s=frist_s,
                                  vorgaben=vorgaben)
    if antwort is None:
        return Ergebnis(grund=grund)
    basis = b.lesen(basis) or kopf("", None, None, "ki")
    ergebnis = _als_entwurf(antwort, basis, vor)
    if ergebnis.daten is not None:
        ergebnis_baum.fundstellen(ergebnis.daten, antwort)
        ergebnis_baum.inhalte_deckeln(ergebnis.daten)
    return ergebnis


async def erzeugen_thema(*, thema: str, fach: str | None, bildungsstufe: str | None,
                         anzahl_oben: int, tiefe: int, hinweise: str, vorgaben: str,
                         usage_acc: dict[str, Any] | None, frist_s: float) -> Ergebnis:
    """Ein neuer Entwurf nur aus einem Thema (``use_case: topic``) — über :func:`erzeugen`."""
    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(
        thema=thema, fach=fach, bildungsstufe=bildungsstufe, anzahl_oben=anzahl_oben,
        tiefe=tiefe, hinweise=hinweise))
    if gebaut.anfrage is None:
        return Ergebnis(grund=gebaut.grund or "argumente")
    return await erzeugen(gebaut.anfrage, basis=kopf(thema, fach, bildungsstufe, "ki"),
                          usage_acc=usage_acc, frist_s=frist_s, vorgaben=vorgaben)


def kopf(thema: str, fach: str | None, bildungsstufe: str | None, quelle: str
         ) -> dict[str, Any]:
    """Der Kopf eines neuen Entwurfs (Basis von :func:`erzeugen`) — ein Baum v2 ohne Punkte.
    Fach und Stufe als URIs im Rahmen; ein Wert ohne Vokabular-URI bleibt als Freitext unter
    ``boerdi.fach``/``boerdi.bildungsstufe`` (``strukturentwurf_vokabular`` gleicht ihn an oder
    nimmt ihn mit Hinweis weg)."""
    zeile = " ".join(thema.split())
    rahmen: dict[str, list[str]] = {}
    angaben: dict[str, Any] = {"thema": zeile[:200]}
    if wert := se.fach(fach):
        if uri := vokabular.uri_fuer("fach", wert):
            rahmen["fach"] = [uri]
        else:
            angaben["fach"] = wert
    if wert := se.bildungsstufe(bildungsstufe):
        if uri := vokabular.uri_fuer("stufe", wert):
            rahmen["stufe"] = [uri]
        else:
            angaben["bildungsstufe"] = wert
    return baum_bau.neuer_baum(zeile[:se.TITEL_ZEICHEN], [], quelle=quelle, rahmen=rahmen,
                               angaben=angaben)
