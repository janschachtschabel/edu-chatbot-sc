"""Der Rückweg einer Antwort v2 in einen Entwurf (Plan 2026-12-15, TE-6, TV-3/TV-4) — aus
``strukturentwurf_v2`` gelöst (TV-8, Review 1, MINOR 9, reine Verschiebung): Prüfung, Blockdaten
(``strukturentwurf_v2_ergebnis``), Schutz zurück (``strukturentwurf_v2_schutz``), Status,
Rückfragen, Änderungen und was nicht umgesetzt wurde. Rein, ohne I/O.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.services import strukturentwurf_v2_ergebnis as ergebnis_baum
from boerdi.services import strukturentwurf_v2_schutz as schutz
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, pruefung

logger = logging.getLogger("boerdi.services.strukturentwurf_v2")

#: So viele Rückfragen gehen höchstens an die Person.
HOECHSTENS_FRAGEN: Final = 4


@dataclass
class Ergebnis:
    daten: dict[str, Any] | None = None
    grund: str | None = None
    fragen: list[dict[str, Any]] = field(default_factory=list)
    aenderungen: list[str] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)
    nicht_umgesetzt: list[str] = field(default_factory=list)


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


#: TV-8 (Backend-Review 2, B5): der Planungsaufruf fiel aus oder ebnete die Gliederung ein — der
#: Baum folgt den Überschriften (``strategien.dokument``). Bisher nur eine Warnung im Lauf.
NUR_UEBERSCHRIFTEN_BAUM: Final = ("Der Entwurf folgt direkt den Überschriften des Dokuments "
                                  "(die KI konnte die Gliederung nicht selbst ordnen).")


def _nur_ueberschriften(antwort: dict[str, Any]) -> bool:
    for w in antwort.get("warnings") or []:
        if isinstance(w, dict) and (w.get("code") == "OUTLINE_FALLBACK" or (
                w.get("code") == "LLM_DEGRADED" and w.get("step") == "map_outline")):
            return True
    return False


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


def als_entwurf(antwort: dict[str, Any], basis: dict[str, Any],
                 vor: schutz.Vorbereitet | None) -> Ergebnis:
    if vor is not None:
        schutz.ohne_alias(antwort, vor)
    geprueft = pruefung.pruefe(antwort)
    if geprueft.baum is None:
        logger.warning("Verfahren v2: Baum passt nicht (%d Abweichungen)", len(geprueft.fehler))
        return Ergebnis(grund="abweichung")
    hinweise = list(geprueft.hinweise)
    if _nur_ueberschriften(antwort):
        hinweise.insert(0, NUR_UEBERSCHRIFTEN_BAUM)    # vorn: der Dienst zeigt nur die ersten drei
    # TV-3: das Ergebnis ist der Baum v2 der Blockdaten (kein Umweg über das alte Format)
    daten = ergebnis_baum.aus_verfahren(geprueft.baum, basis, hinweise)
    if vor is not None:
        if verloren := schutz.verloren(antwort, vor.angeglichen, daten):
            logger.warning("Verfahren v2: %d Punkte der Vorlage ohne Änderung verloren", verloren)
            return Ergebnis(grund="abweichung")
        schutz.zurueck(daten, vor.angeglichen, vor, schutz.neu_beschrieben(antwort))
        if b.beschreibung(basis) and not b.beschreibung(daten):
            daten["metadata"]["description"] = b.beschreibung(basis)
    return Ergebnis(daten=baum_bau.normalisiert(daten), fragen=_fragen(antwort),
                    aenderungen=_aenderungen(antwort, daten), hinweise=hinweise,
                    nicht_umgesetzt=_nicht_umgesetzt(antwort))
