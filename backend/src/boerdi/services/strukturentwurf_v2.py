"""Strukturentwurf über das Verfahren v2 (Plan 2026-12-15, TE-6, RE-11/RE-14).

Zwei Wege führen über ``themenbaum_v2.treiber`` (Nachbau des Themenbaumgenerators oder der
Generator selbst):

* :func:`aendern` — „füge X hinzu“, „lege A und B zusammen“: der Entwurf geht als
  ``current_tree`` mit dem Wunsch der Person als ``feedback.text`` in ``mode: refine``. Rückfragen
  des Verfahrens (``questions``) kommen mit zurück.
* :func:`erzeugen_thema` — ein neuer Entwurf nur aus einem Thema (``use_case: topic``), wenn
  ``TOPIC_TREE_DRIVER`` nicht ``classic`` ist. Dokument, Materialien, Ordner und Vertiefen bleiben
  beim bisherigen Dienst (``strukturentwurf_dienst``): dort hängen Moderation und Volltext-Regeln,
  die das Verfahren v2 nicht kennt.

Invariante (``strukturentwurf_antwort.sicherheit``): Beschreibungen und Schlagworte der Person gehen
an kein Modell. Vor dem Aufruf fallen sie aus dem Baum; danach bekommt jeder Punkt, dem das
Verfahren keine neue Beschreibung gab, seine alte zurück (über den Schlüssel).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import pruefung, umwandlung
from boerdi.themenbaum_v2 import schema as v2
from boerdi.ui_module import strukturentwurf as se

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


def _treiber() -> str:
    wahl = get_settings().topic_tree_driver
    return "generator" if wahl == "generator" else "local"


def v2_aktiv() -> bool:
    """Erzeugt das Verfahren v2 auch neue Entwürfe aus einem Thema?"""
    return get_settings().topic_tree_driver != "classic"


def _ohne_personentext(knoten: list[dict[str, Any]], gemerkt: dict[str, dict[str, list[str]]]
                       ) -> None:
    for k in knoten:
        props = k.get("properties") or {}
        alt = {s: props.pop(s) for s in _PERSONENTEXT if s in props}
        if alt:
            gemerkt[k["key"]] = alt
        _ohne_personentext(k.get("subcollections") or [], gemerkt)


def _personentext_zurueck(knoten: list[dict[str, Any]], gemerkt: dict[str, dict[str, list[str]]],
                          neu_beschrieben: set[str]) -> None:
    """Die Texte der Person gelten wieder — das Verfahren sah sie nicht und beschreibt solche Punkte
    sonst von selbst neu. Nur ein ausdrückliches ``describe`` an genau diesem Punkt gewinnt."""
    for k in knoten:
        alt = gemerkt.get(str(k.get("id")))
        if alt and str(k.get("id")) not in neu_beschrieben:
            for feld, schluessel in (("beschreibung", v2.BESCHREIBUNG),
                                     ("keywords", v2.SCHLAGWORTE)):
                k.pop(feld, None)
                if werte := alt.get(schluessel):
                    k[feld] = (werte[0][:se.BESCHREIBUNG_ZEICHEN] if feld == "beschreibung"
                               else list(werte))
        _personentext_zurueck(k.get("kinder") or [], gemerkt, neu_beschrieben)


def _neu_beschrieben(antwort: dict[str, Any]) -> set[str]:
    return {str(c["key"]) for c in antwort.get("changes") or []
            if isinstance(c, dict) and c.get("op") == "describe" and c.get("key")}


def _frame(daten: dict[str, Any]) -> dict[str, list[str]]:
    oben = umwandlung.rahmen(daten)
    return {"discipline_uri": oben["fach"], "educational_context_uri": oben["stufe"],
            "intended_end_user_role_uri": oben["rolle"]}


def _fragen(antwort: dict[str, Any]) -> list[dict[str, Any]]:
    aus = []
    for q in antwort.get("questions") or []:
        if not isinstance(q, dict) or not isinstance(q.get("text"), str) or not q["text"].strip():
            continue
        optionen = [o[:60] for o in q.get("options") or [] if isinstance(o, str) and o.strip()][:4]
        aus.append({"text": " ".join(q["text"].split())[:300], "optionen": optionen})
    return aus[:HOECHSTENS_FRAGEN]


def _aenderungen(antwort: dict[str, Any]) -> list[str]:
    aus = []
    for c in antwort.get("changes") or []:
        if isinstance(c, dict) and isinstance(c.get("op"), str):
            titel = c.get("title") or c.get("key") or ", ".join(c.get("keys") or [])
            aus.append(f"{c['op']}: {' '.join(str(titel).split())[:80]}" if titel else c["op"])
    return aus[:20]


async def _rufen(anfrage: dict[str, Any], *, usage_acc: dict[str, Any] | None, phase: str,
                 frist_s: float) -> tuple[dict[str, Any] | None, str | None]:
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
            llm=llm_json_dienst(usage_acc=usage_acc, phase=phase))
    except TimeoutError:
        return None, "frist"
    except (AnfrageFehler, LlmSchrittFehler, VerfahrenFehler, treiber.TreiberFehler) as err:
        # ohne Text des Modells oder des Generators — nur der Code
        logger.warning("Verfahren v2 ohne Ergebnis: %s", getattr(err, "code", type(err).__name__))
        return None, "fehler"
    return antwort, None


async def aendern(vorlage: dict[str, Any], wunsch: str, *, usage_acc: dict[str, Any] | None = None,
                  frist_s: float = FRIST_AENDERN_S) -> Ergebnis:
    """Den Entwurf ``vorlage`` nach dem Wunsch der Person ändern."""
    angeglichen = umwandlung.vokabular_angleichen(vorlage)
    baum = umwandlung.v2_aus_entwurf(angeglichen)
    gemerkt: dict[str, dict[str, list[str]]] = {}
    _ohne_personentext(baum["collection"], gemerkt)
    thema = " ".join(str(vorlage.get("thema") or vorlage.get("titel") or "").split())[:2000]
    anfrage: dict[str, Any] = {
        "mode": "refine", "use_case": "topic", "topic": thema or None,
        "current_tree": {"title": str(vorlage.get("titel") or "")[:2000],
                         "collection": baum["collection"]},
        "feedback": {"text": " ".join(wunsch.split())[:8000]},
        "frame": _frame(angeglichen),
        "options": {"assign_contents": False},
    }
    antwort, grund = await _rufen(anfrage, usage_acc=usage_acc, phase=PHASE_AENDERN,
                                  frist_s=frist_s)
    if antwort is None:
        return Ergebnis(grund=grund)
    return _als_entwurf(antwort, vorlage, gemerkt)


def _als_entwurf(antwort: dict[str, Any], basis: dict[str, Any],
                 gemerkt: dict[str, dict[str, list[str]]]) -> Ergebnis:
    geprueft = pruefung.pruefe(antwort)
    if geprueft.baum is None:
        logger.warning("Verfahren v2: Baum passt nicht (%d Abweichungen)", len(geprueft.fehler))
        return Ergebnis(grund="abweichung")
    hinweise = list(geprueft.hinweise)
    daten = umwandlung.entwurf_aus_v2(geprueft.baum, basis=basis, hinweise=hinweise)
    _personentext_zurueck(daten.get("knoten") or [], gemerkt, _neu_beschrieben(antwort))
    return Ergebnis(daten=se.normalisiert(daten), fragen=_fragen(antwort),
                    aenderungen=_aenderungen(antwort), hinweise=hinweise)


async def erzeugen_thema(*, thema: str, fach: str | None, bildungsstufe: str | None,
                         anzahl_oben: int, tiefe: int, hinweise: str, vorgaben: str,
                         usage_acc: dict[str, Any] | None, frist_s: float) -> Ergebnis:
    """Ein neuer Entwurf nur aus einem Thema (``use_case: topic``)."""
    kopf: dict[str, Any] = {"titel": " ".join(thema.split())[:se.TITEL_ZEICHEN], "quelle": "ki",
                            "thema": thema[:200], "knoten": []}
    for feld, roh, form in (("fach", fach, se.fach), ("bildungsstufe", bildungsstufe,
                                                       se.bildungsstufe)):
        if wert := form(roh):
            kopf[feld] = wert
    kontext = "\n\n".join(t for t in (hinweise.strip(), vorgaben.strip()) if t)[:2000]
    anfrage: dict[str, Any] = {
        "mode": "create", "use_case": "topic", "topic": " ".join(thema.split())[:2000],
        "frame": _frame(kopf),
        "shape": {"depth": max(1, min(tiefe, 4)),
                  "main_topics": {"max": max(1, min(anzahl_oben, 20))}},
        "hints": {"context": kontext or None, "description_length": 40},
    }
    antwort, grund = await _rufen(anfrage, usage_acc=usage_acc, phase=PHASE_THEMA, frist_s=frist_s)
    if antwort is None:
        return Ergebnis(grund=grund)
    return _als_entwurf(antwort, kopf, {})
