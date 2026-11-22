"""Weitere Quellen eines Strukturentwurfs (Plan 2026-11-21, Erweiterung E8) — rein bis auf die
LLM-Naht von :func:`ergaenzen`.

Liegen Ordnerstruktur, Gliederung und Material derselben Auswahl vor, geht alles ein, was die
Person bereitstellt; welche Quelle die Ordnung vorgibt, sagt ihre Antwort im Ablauf
(``ordnung``):

- :func:`ordner_umriss` — die Ordner der Auswahl (nur Namen, eingerückt), für Ebene 1;
- :func:`material_uebersicht` — Titel, Beschreibung und Schlagworte der Materialien aus dem Teil
  ``metadaten`` (nie Kennungen) — Titel, Beschreibung, Schlagworte. Volltext-Regel (Nutzer
  22.11.): Inhalt aus WLO nur diese Metadaten, nie der WLO-Volltext; Inhalt hier im Chat dazu der
  lokal gewandelte Text (``ui_module/dienst_quellen._lokale_texte``); Gliederung/beides der
  Volltext (``strukturdokument``) und ihre Metadaten, falls gebildet (:func:`gliederung_angaben`);
- :func:`ergaenzen` — ``ordnung: ordner``: die Vorlage aus den Ordnern bleibt, ein Aufruf nennt
  Themen der Gliederung, die in keinem oberen Punkt vorkommen; sie werden neue, leere Punkte
  (sichtbare Lücken, E10).

Was hier entsteht, prüft der Aufrufer vor dem Modell mit der Moderation (``ui_module/
dienst_quellen``).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Final

from boerdi.services import strukturentwurf_prompt as prompt
from boerdi.services.ablauf import metadaten
from boerdi.services.strukturentwurf_lauf import MINDEST_REST_S, Auftrag, LlmJson, _Lauf
from boerdi.ui_module import strukturentwurf as se

if TYPE_CHECKING:
    from boerdi.services.dokumente.stand import DokumentStand

logger = logging.getLogger(__name__)

UMRISS_ZEICHEN: Final = 3000
UMRISS_TIEFE: Final = 4
UEBERSICHT_ZEICHEN: Final = 6000
ANGABEN_ZEICHEN: Final = 2000
BESCHREIBUNG_ZEICHEN: Final = 200
SCHLAGWORTE: Final = 8
#: So viele Themen ergänzt :func:`ergaenzen` höchstens (dazu der Deckel des Entwurfs).
ERGAENZEN_HOECHSTENS: Final = 8
_TOKENS: Final = 1200


def _zeile(wert: Any, grenze: int) -> str:
    return " ".join(str(wert or "").split())[:grenze]


def _gedeckelt(zeilen: list[str], grenze: int) -> str:
    aus: list[str] = []
    for z in zeilen:
        if sum(len(x) + 1 for x in aus) + len(z) > grenze:
            break
        aus.append(z)
    return "\n".join(aus)


def ordner_umriss(struktur: Any) -> str:
    """Die Ordner des Teils ``struktur`` (``wlo.auswahl@1``) als eingerückte Liste — ``""`` ohne
    Unterordner (dann ist der Ordner keine Struktur, nur ein Behälter)."""
    wurzel = struktur.get("struktur") if isinstance(struktur, dict) else None
    if not isinstance(wurzel, dict) or not wurzel.get("kinder"):
        return ""
    zeilen: list[str] = []

    def gehe(ordner: Any, tiefe: int) -> None:
        if not isinstance(ordner, dict) or tiefe > UMRISS_TIEFE:
            return
        if name := _zeile(ordner.get("name"), se.TITEL_ZEICHEN):
            zeilen.append(f"{'  ' * tiefe}- {name}")
        for kind in ordner.get("kinder") or []:
            gehe(kind, tiefe + 1)

    gehe(wurzel, 0)
    return _gedeckelt(zeilen, UMRISS_ZEICHEN)


def entwurf_umriss(entwurf: Any) -> str:
    """Review-Runde 1, Befund 5: die Punkte eines Entwurfs (der von der Person in
    ``ordner_pruefen`` geprüfte Ordner-Entwurf) als eingerückte Liste, gedeckelt wie
    :func:`ordner_umriss`."""
    zeilen: list[str] = []

    def gehe(knoten: Any, tiefe: int) -> None:
        for k in knoten if isinstance(knoten, list) and tiefe < UMRISS_TIEFE else []:
            if isinstance(k, dict) and (titel := _zeile(k.get("titel"), se.TITEL_ZEICHEN)):
                zeilen.append(f"{'  ' * tiefe}- {titel}")
                gehe(k.get("kinder"), tiefe + 1)

    gehe(entwurf.get("knoten") if isinstance(entwurf, dict) else None, 0)
    return _gedeckelt(zeilen, UMRISS_ZEICHEN)


def material_uebersicht(teil: Any) -> str:
    """Die Materialien des Teils ``metadaten`` — je Zeile Titel, kurze Beschreibung, Schlagworte."""
    return _uebersicht(metadaten.materialien(teil) or [], UEBERSICHT_ZEICHEN)


def gliederung_angaben(teil: Any, *, ohne_beides: bool = False) -> str:
    """Volltext-Regel (22.11.): die Metadaten der Gliederungsdateien (``struktur`` und, Review-Runde
    3, MAJOR 2, ``beides``; aus WLO von Kestra oder hier im Chat die Kurzangaben). ``ohne_beides``:
    wo ``beides`` schon in der Übersicht der Materialien steht (``ordnung: beides``)."""
    from boerdi.ui_module.rollen import BEIDES, ist_gliederung

    inhalte = teil.get("inhalte") if isinstance(teil, dict) else None
    eintraege = [e for e in inhalte or [] if isinstance(e, dict) and ist_gliederung(e.get("rolle"))
                 and not (ohne_beides and e.get("rolle") == BEIDES)]
    return _uebersicht(eintraege, ANGABEN_ZEICHEN)


def _uebersicht(eintraege: list[dict[str, Any]], grenze: int) -> str:
    zeilen: list[str] = []
    for e in eintraege:
        if not (titel := _zeile(e.get("titel"), se.TITEL_ZEICHEN)):
            continue
        zeile = f"- {titel}"
        if beschreibung := _zeile(e.get("beschreibung"), BESCHREIBUNG_ZEICHEN):
            zeile += f" — {beschreibung}"
        worte = [_zeile(w, 40) for w in e.get("schlagworte") or [] if isinstance(w, str)]
        if worte := [w for w in worte if w][:SCHLAGWORTE]:
            zeile += f" (Schlagworte: {', '.join(worte)})"
        zeilen.append(zeile)
    return _gedeckelt(zeilen, grenze)


def _aufforderung(daten: dict[str, Any], dokument: DokumentStand, a: Auftrag
                  ) -> list[dict[str, Any]]:
    from boerdi.services.strukturentwurf_dokument import uebersicht_und_anfang

    gliederung, anfang = uebersicht_und_anfang(dokument)
    aufgabe = (
        "Aufgabe: Die Person übernimmt ihre Ordnerstruktur — \"punkte\" sind die oberen Punkte "
        "ihres Themenbaums. \"dokument\" enthält die Gliederung eines Dokuments (etwa eines "
        "Lehrplans) und seinen Anfang. Nenne die inhaltlichen Themen des Dokuments, die in keinem "
        "dieser Punkte vorkommen, als neue obere Punkte, kurz nach dem Thema benannt, höchstens "
        f"{ERGAENZEN_HOECHSTENS}. Keine Punkte werden: Vorwort, Einleitung, Kompetenzen, "
        "Leistungsbewertung, Hinweise, Stundentafel, Anhang. Fehlt nichts: {\"knoten\": []}. "
        "Antwort: {\"knoten\": [Punkte]}, je Punkt \"titel\" und \"beschreibung\".")
    return prompt.nachrichten(aufgabe, {
        "thema": a.thema, "hinweise": a.hinweise,
        "punkte": [k.get("titel") for k in daten.get("knoten") or [] if isinstance(k, dict)],
        # Review-Runde 3 (MINOR 4): die Metadaten der Gliederung; den Volltext nicht (knapp)
        "angaben": a.zusatz.get("angaben"),
        "dokument": {"gliederung": gliederung, "anfang": anfang}}, a.vorgaben)


async def ergaenzen(daten: dict[str, Any], dokument: DokumentStand, auftrag: Auftrag, *,
                    llm: LlmJson, frist_ende: float) -> int:
    """``ordnung: ordner`` — hängt an ``daten`` (die Vorlage, in place) die Themen des Dokuments,
    die in keinem oberen Punkt vorkommen; gibt ihre Zahl. Ein gescheiterter Aufruf ergänzt nichts
    (kein Fehler: die Vorlage bleibt, vertieft wird trotzdem)."""
    lauf = _Lauf(auftrag, llm, frist_ende, daten)
    if lauf.rest() < MINDEST_REST_S:
        return 0
    try:
        antwort = await lauf.rufe(_aufforderung(daten, dokument, auftrag), _TOKENS)
    except Exception as fehler:  # noqa: BLE001 — ohne Ergänzung geht es mit der Vorlage weiter
        logger.info("Strukturentwurf: Ergänzen aus dem Dokument entfiel (%s)",
                    type(fehler).__name__)
        return 0
    oben = [k for k in daten.setdefault("knoten", []) if isinstance(k, dict)]
    titel = {" ".join(str(k.get("titel") or "").split()).casefold() for k in oben}
    vergeben = {k["id"] for k, _ in se.alle(oben) if isinstance(k.get("id"), str)}
    platz = min(ERGAENZEN_HOECHSTENS, se.HOECHSTENS_OBEN - len(oben))
    neu = 0
    for p in prompt.punkte(antwort):
        if neu >= platz:
            break
        k = se.knoten_aus(p, se.neue_kennung(None, vergeben), wurzel=daten)
        if k is None or (schluessel := k["titel"].casefold()) in titel:
            continue
        titel.add(schluessel)
        daten["knoten"].append(k)
        neu += 1
    return neu
