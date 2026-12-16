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
Ergänzen (``strukturentwurf_v2_schutz.schuetzen``). Alle übrigen Texte der Anfrage (Dokument,
Materialien, Ordner) moderiert der Aufrufer vorher (``ui_module/dienst_quellen``, NV-8).

TV-8 (Review 1, MINOR 9): geteilt — Schutz und Ersatzkennungen in ``strukturentwurf_v2_schutz``,
der Rückweg (Prüfung, Status, Rückfragen) in ``strukturentwurf_v2_rueckweg``; hier Aufruf,
Ändern, Erzeugen und der Kopf eines neuen Entwurfs.

TV-1 (Plan 2026-12-15, NV-9): ein Lauf ohne Baum nennt den Grund wie der alte Dienst
(``ausgelastet``, ``frist``, ``voruebergehend``, sonst ``fehler``; ``themenbaum_v2.fehlergrund``),
und die Vorgaben des Ablaufs gehen — auch beim Ändern — an den Treiber, nicht in die Hinweise.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, Final

from boerdi.services import strukturentwurf_v2_ergebnis as ergebnis_baum
from boerdi.services import strukturentwurf_v2_rueckweg as rueckweg
from boerdi.services import strukturentwurf_v2_schutz as schutz
from boerdi.services.strukturentwurf_v2_rueckweg import Ergebnis
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau, fehlergrund
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module import strukturentwurf_text as st

__all__ = ["Ergebnis", "aendern", "erzeugen", "kopf"]

logger = logging.getLogger(__name__)

PHASE_AENDERN: Final = "strukturentwurf_aendern"
PHASE_THEMA: Final = "strukturentwurf_v2"
#: Frist eines Änderungslaufs (ein bis zwei Aufrufe).
FRIST_AENDERN_S: Final = 90.0


def _treiber() -> str:
    # TV-4 (NV-4): nur noch ``local`` und ``generator`` (``classic`` bildet ``settings`` ab)
    return "generator" if get_settings().topic_tree_driver == "generator" else "local"


def _frame(baum: dict[str, Any]) -> dict[str, list[str]]:
    return {schluessel: b.rahmen(baum)[feld] for feld, schluessel in b.FRAME.items()}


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
    vor = schutz.Vorbereitet(angeglichen=angeglichen)
    schutz.vorbereiten(baum["collection"], st.sichtbare_ids(angeglichen), vor)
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
    return rueckweg.als_entwurf(antwort, angeglichen, vor)


# --- TV-4: jede Erzeugung ---------------------------------------------------------------------

async def erzeugen(anfrage: dict[str, Any], *, basis: dict[str, Any],
                   vorlage: dict[str, Any] | None = None, usage_acc: dict[str, Any] | None = None,
                   frist_s: float, vorgaben: str = "", phase: str = PHASE_THEMA) -> Ergebnis:
    """TV-4: ein Entwurf aus einer Anfrage v2 (``anfrage_bau.anfrage_v2``).

    ``basis``: Kopf des Ergebnisses als Baum v2 (:func:`kopf` oder die Vorlage; Chatbot-Angaben
    unter ``boerdi``) mit den Inhalten der Anfrage als ``unassigned`` (``Gebaut.inhalte``) — nur
    Inhalte, die sie kennt, kommen zurück (``strukturentwurf_v2_ergebnis``). ``vorlage``: der
    Entwurf der Person bei ``mode: refine`` (wird vor dem Aufruf geschützt,
    ``strukturentwurf_v2_schutz.schuetzen``); Pflicht, sobald die Anfrage einen ``current_tree``
    trägt (sonst ``ValueError``)."""
    anfrage = copy.deepcopy(anfrage)
    vor = None
    if isinstance(anfrage.get("current_tree"), dict):
        if vorlage is None:
            # TV-7: ein ``current_tree`` ohne die Vorlage dazu ginge ungeschützt hinaus (Texte der
            # Person, nicht sichtbare Punkte) — ein Programmfehler, kein Lauf
            raise ValueError("current_tree ohne vorlage: der Schutz der Vorlage fehlt")
        vor = schutz.schuetzen(anfrage, vorlage)
    antwort, grund = await _rufen(anfrage, usage_acc=usage_acc, phase=phase, frist_s=frist_s,
                                  vorgaben=vorgaben)
    if antwort is None:
        return Ergebnis(grund=grund)
    basis = b.lesen(basis) or kopf("", None, None, "ki")
    ergebnis = rueckweg.als_entwurf(antwort, basis, vor)
    if ergebnis.daten is not None:
        ergebnis_baum.fundstellen(ergebnis.daten, antwort)
        ergebnis_baum.inhalte_deckeln(ergebnis.daten)
    return ergebnis


def kopf(thema: str, fach: Any, bildungsstufe: Any, quelle: str, *, zielgruppe: Any = None
         ) -> dict[str, Any]:
    """Der Kopf eines neuen Entwurfs (Basis von :func:`erzeugen`) — ein Baum v2 ohne Punkte.
    Fach, Stufe und Zielgruppe (je ein Text oder eine Liste, Plan 2026-12-16 MS-E3) Wert für Wert
    als URIs im Rahmen; Werte ohne Vokabular-URI bleiben als Freitext unter
    ``boerdi.fach``/``bildungsstufe``/``zielgruppe`` (ein Wert als Text, mehrere als Liste;
    ``strukturentwurf_vokabular`` gleicht ihn an oder nimmt ihn mit Hinweis weg)."""
    zeile = " ".join(thema.split())
    rahmen: dict[str, list[str]] = {}
    angaben: dict[str, Any] = {"thema": zeile[:200]}
    for argument, wert in (("fach", fach), ("bildungsstufe", bildungsstufe),
                           ("zielgruppe", zielgruppe)):
        uris, frei = se.abbilden(argument, wert)
        if uris:
            rahmen[se.RAHMEN_FELDER[argument]] = uris
        if (text := se.als_angabe(frei)) is not None:
            angaben[argument] = text
    return baum_bau.neuer_baum(zeile[:se.TITEL_ZEICHEN], [], quelle=quelle, rahmen=rahmen,
                               angaben=angaben)
