"""Module mit Dienst (Paket U2, Plan 2026-11-04 T-4): das Backend erzeugt die Block-Daten selbst.

Anders als bei der Datenquelle (``ui_module/datenquelle``, ein MCP-Werkzeug liefert die Daten)
ruft hier ein Dienst des Backends — ``strukturentwurf`` (seit TV-4 nur über das Verfahren v2,
``services/strukturentwurf_v2``) und ``upload_angebot`` (``ui_module/dienst_upload``). Die KI
sieht nur den Auftrag (``dienst.parameter`` im Manifest); der
Aufruf wird dagegen geprüft, der Dienst gerufen und sein Ergebnis gegen ``eingabe`` (und die
Deckel des Moduls) geprüft. Ergebnis wie bei der Datenquelle: Block, Text für die KI,
``ToolOutcome``.

Plan 2026-12-15, TV-4 (NV-4…NV-8): jede Erzeugung von ``ui_strukturentwurf`` — Thema, Dokument,
Materialien, Ordner, beides, Vertiefen, Ergänzen — baut über ``themenbaum_v2.anfrage_bau`` EINE
Anfrage v2 und ruft das Verfahren (``TOPIC_TREE_DRIVER`` ``local``/``generator``). Was dabei als
Text an das Modell geht, ist vorher moderiert (``dienst_quellen``). TV-3 (NV-1): das Ergebnis ist
ein Baum v2 (``themenbaum_v2.baum``); eine Vorlage im alten Format gilt als keine (TV-6).

Ein Fehlertext nennt nie Inhalte des Modells oder Ausnahmetexte — nur die Art.
"""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Final

from jsonschema import Draft202012Validator

from boerdi.api.schemas_debug import ToolOutcome
from boerdi.domain import ui_bloecke
from boerdi.domain.ui_bloecke import neuer_block
from boerdi.services import strukturentwurf_v2 as v2_entwurf
from boerdi.services import strukturentwurf_vokabular
from boerdi.services.dokumente.stand import OhneVolltext
from boerdi.themenbaum_v2 import anfrage_bau, anfrage_quellen, baum_bau
from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import (
    dienst_aendern,
    dienst_dokument,
    dienst_ganztext,
    dienst_quellen,
    katalog,
)
from boerdi.ui_module import strukturentwurf_merken as entwurf_merken
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.datenquelle import Ergebnis

# Review N3, MINOR 8: die Fehlertexte stehen in ``dienst_fehler`` (die alten Namen bleiben); Review
# Paket A (zweites), MINOR 6: ebenso die Sätze zu fehlenden Volltexten
from boerdi.ui_module.dienst_fehler import FEHLER as _FEHLER
from boerdi.ui_module.dienst_fehler import FEHLER_ARGUMENTE as _FEHLER_ARGUMENTE
from boerdi.ui_module.dienst_fehler import FEHLER_SONST as _FEHLER_SONST
from boerdi.ui_module.dienst_fehler import ohne_volltext as _ohne_volltext
from boerdi.ui_module.dienst_fehler import volltext_fehler as _volltext_fehler
from boerdi.ui_module.dienst_fehler import volltext_satz as _volltext_satz  # noqa: F401 — Tests
from boerdi.ui_module.dienst_strukturabgleich import strukturabgleich
from boerdi.ui_module.dienst_upload import upload_angebot
from boerdi.ui_module.katalog import Manifest

if TYPE_CHECKING:
    from boerdi.ui_module.aufruf import Umgebung

#: Puffer vor dem Fristende des Laufs. Gelingt der Entwurf, endet die Runde mit ihm (Ende
#: „frage“, der Begleitsatz steht in derselben Runde); die Reserve braucht nur der Fehlerweg —
#: dann muss die nächste Runde noch ohne Entwurf antworten können (Review U2, Befund 7).
RESERVE_S: Final = 15.0
#: Höchstdauer eines Entwurfs.
GESAMT_FRIST_S: Final = 90.0
#: Platzhalter-Thema bei ``aus_inhalten`` (Durchtest r2-1): geht nicht als ``topic`` hinaus.
_INHALTE_QUELLE: Final = "ki"


def name(manifest: Manifest) -> str | None:
    quelle = manifest.get("dienst")
    return quelle.get("name") if isinstance(quelle, dict) else None


def _fehlschlag(modul: str, text: str, art: str, latenz_ms: int = 0) -> Ergebnis:
    return Ergebnis(None, text, ToolOutcome(tool=modul, status="timeout" if art == "frist"
                                            else "error", error=art, latency_ms=latenz_ms))


def _moderation(stufe: str = "strukturentwurf_auszug"):
    """Querschnitts-Review 2026-11-06: Texte gehen erst nach der Moderation ans Modell. Zweites
    Review A, NIT 11: der ganze Text unter ``strukturentwurf_ganztext``."""
    import functools

    from boerdi.services.safety.moderation import moderate

    # Review Q4, Befund 1: unter eigener Stufe gezählt, nicht im Alarm der Chat-Züge.
    return functools.partial(moderate, stufe=stufe)


async def _ebene_eins_pruefen(text: str, stufe: str | None = None, *,
                              offen: str | None = None) -> str | None:
    """Review TB-T1, Befund 1: ein Text vor dem Modell durch die Moderation — ``abgewiesen``,
    ``pruefung_fehlt`` (ohne Urteil bei Ausfallmodus ``closed``, wie ``dokumente/aufnahme``) oder
    ``None``. ``stufe``: eine eigene Stufe der Moderation. ``offen``: das Ergebnis ohne Urteil im
    Modus ``open`` (sonst ``None`` = weiter)."""
    from boerdi.settings import get_settings

    urteil = await (_moderation(stufe) if stufe else _moderation())(text)
    if urteil.get("flagged"):
        return "abgewiesen"
    # Review Paket A, NIT 12: nur teilweise geprüft (sehr langer Text) ist kein Urteil übers Ganze
    ohne_urteil = not urteil or urteil.get("teilweise")
    if ohne_urteil:
        return "pruefung_fehlt" if get_settings().moderation_failure_mode == "closed" else offen
    return None


async def _ganztext_pruefen(text: str) -> str | None:
    """Ein Stück eines langen Texts — eigene Stufe ``strukturentwurf_ganztext`` (NIT 11). Ohne
    Urteil im Modus ``open`` :data:`~dienst_ganztext.OHNE_URTEIL` (viertes Review A, MINOR 7): ein
    ganzes Dokument geht dann nie ungeprüft ans Modell, es gelten seine Überschriften."""
    return await _ebene_eins_pruefen(text, stufe="strukturentwurf_ganztext",
                                     offen=dienst_ganztext.OHNE_URTEIL)


def _frist(umgebung: Umgebung) -> float:
    """Fristende des Dienstes: vor dem Ende des Laufs (Reserve), höchstens die Gesamtfrist."""
    spaetestens = asyncio.get_running_loop().time() + GESAMT_FRIST_S
    if umgebung.frist_ende is None:
        return spaetestens
    return min(umgebung.frist_ende - RESERVE_S, spaetestens)


def _uebersicht(dokument: Any) -> str:
    """TG-3d: Übersicht und Anfang eines ungeprüften Texts."""
    return "\n".join(dienst_dokument.uebersicht_und_anfang(dokument))


async def _mit_texten(umgebung: Umgebung) -> dict[str, Any] | None:
    """TV-8 (Review 1, MINOR 5): zu einem gekürzt gemerkten Entwurf derselbe Entwurf mit Texten aus
    dem Teil ``draft`` — nur, wenn er Punkt für Punkt (Kennung, Titel) gleich ist."""
    if umgebung.teile is None:
        return None
    entwurf = b.lesen(await umgebung.teile("draft"))
    if not b.ist_entwurf(entwurf) or entwurf_merken.ohne_texte(entwurf):
        return None

    def form(d: Any) -> list[tuple[str, str]]:
        return [(p.key, p.titel) for p in b.punkte(d)]

    return entwurf if form(entwurf) == form(umgebung.vorlage) else None


async def _angaben_pruefen(args: dict[str, Any], frist_ende: float) -> str | None:
    """TV-8 (NV-8, Invariante): Thema, Hinweise und Änderungswunsch gehen als Text an das Modell
    (``topic``, ``hints.context``, ``feedback.text``) — vorher moderiert wie jeder Text der Person
    (sie kommen von der KI oder aus den Antworten eines Ablaufs). ``abgewiesen``,
    ``pruefung_fehlt`` oder ``None``; an die Frist gebunden wie die Überschriften
    (``dienst_quellen.in_frist``)."""
    text = "\n".join(t for t in (_thema(args), " ".join(str(args.get("hinweise") or "").split()),
                                 " ".join(str(args.get("aendern") or "").split())) if t)
    if not text:
        return None
    return await dienst_quellen.in_frist(_ebene_eins_pruefen(text), frist_ende)


def _thema(args: dict[str, Any]) -> str:
    """Das Thema für die Anfrage — ein Platzhalter („Themen aus den Dateien“, Durchtest r2-1) geht
    bei ``aus_inhalten`` nicht als ``topic`` hinaus."""
    thema = " ".join(str(args.get("thema") or "").split())
    if args.get("aus_inhalten") is True:
        from boerdi.services.strukturentwurf_platzhalter import platzhalter_thema

        if platzhalter_thema(thema):
            return ""
    return thema


def _basis(args: dict[str, Any], umgebung: Umgebung, quelle: str,
           gebaut: anfrage_bau.Gebaut, *teile: Any) -> dict[str, Any]:
    """Der Kopf des Ergebnisses (``strukturentwurf_v2.erzeugen``, ein Baum v2): neu aus den
    Argumenten, bei ``vorlage`` die Vorlage (Plan 2026-11-16, Durchtest TG-7, m2: sie bekommt ein
    Thema, wo sie keins hat). Die Materialien der Anfrage stehen als ``unassigned`` darin (Namen
    unter ``boerdi.inhalte``), damit sie zurückkommen — nur Inhalte der Basis kommen zurück."""
    if args.get("vorlage") is True:
        basis = copy.deepcopy(b.lesen(umgebung.vorlage) or {})
        angaben = b.boerdi_schreiben(basis)
        # die Rückkontrolle gilt dem Lauf, der sie las — eine Vertiefung trägt sie nicht weiter
        # (wie im alten Verfahren; TV-6)
        angaben.pop("gelesen", None)
        if not str(angaben.get("thema") or "").strip() and (thema := _thema(args)):
            angaben["thema"] = thema[:200]
    else:
        basis = v2_entwurf.kopf(_thema(args) or str(args["thema"]), args.get("fach"),
                                args.get("bildungsstufe"), quelle,
                                zielgruppe=args.get("zielgruppe"))
    bekannt = set(b.namen(basis))
    neu = [v for v in gebaut.inhalte.values() if str(v["i"]) not in bekannt]
    if neu:
        angaben = b.boerdi_schreiben(basis)
        angaben["inhalte"] = {**b.namen(basis), **{str(v["i"]): v["name"] for v in neu}}
        basis.setdefault("unassigned", []).extend(
            {"id": str(v["i"]), **({"nodeId": v["node_id"]} if v.get("node_id") else {}),
             "reason": "no_matching_node"} for v in neu)
    if (gebaut.inhalte and not b.boerdi(basis).get("quelle_block")
            and (block := _auswahl(teile))):
        # TV-4: Nachprüfung TG-3d–f, MINOR 2 — der Entwurf nennt seine Auswahl (``arbeitsstand``
        # nimmt node_ids nur aus Teilen derselben Auswahl), wie bisher die Zuordnung
        b.boerdi_schreiben(basis)["quelle_block"] = block
    return basis


def _auswahl(teile: tuple[Any, ...]) -> str | None:
    """Die ``block_id`` der Auswahl aus ``metadaten`` oder ``struktur`` (Form wie die Zuordnung
    sie prüfte)."""
    import re

    for teil in teile:
        block = teil.get("block_id") if isinstance(teil, dict) else None
        if isinstance(block, str) and re.fullmatch(r"[a-z0-9]{8,32}", block):
            return block
    return None


async def _strukturentwurf(manifest: Manifest, args: dict[str, Any], umgebung: Umgebung
                           ) -> Ergebnis:
    modul = manifest["name"]
    if args.get("aus_inhalten") is True and (args.get("vorlage") is True
                                             or args.get("aus_dokument") is True):
        # Review TB-T1, Befund 13: vor dem Lesen der Vorlage
        return _fehlschlag(modul, _FEHLER["inhalte_ausschluss"].format(name=modul), "argumente")
    if isinstance(umgebung.vorlage, dict) and not b.ist_v2(umgebung.vorlage):
        # TV-6: eine mitgeschickte Vorlage im alten Format gilt als keine (wie im Teil ``draft``)
        umgebung = dataclasses.replace(umgebung, vorlage=None)
    if args.get("vorlage") is True and not isinstance(umgebung.vorlage, dict) and umgebung.teile:
        # Paket V1: ohne mitgeschickten oder gemerkten Entwurf den übernommenen aus dem Vorgang —
        # auch Tage später (nach „Fortsetzen“ im Gespräch des Vorgangs, Entscheid E-F).
        if b.ist_entwurf(entwurf := await umgebung.teile("draft")):
            umgebung = dataclasses.replace(umgebung, vorlage=b.lesen(entwurf))
    if args.get("vorlage") is True and not isinstance(umgebung.vorlage, dict):
        return _fehlschlag(modul, _FEHLER["vorlage"].format(name=modul), "vorlage")
    if (args.get("vorlage") is True and b.quelle(umgebung.vorlage) == "ordner"
            and ((umgebung.feste_argumente or {}).get(modul) or {}).get("aus_dokument")):
        # Review-Runde 2 (MINOR 7): ein Dokument-Schritt vertieft nie den Ordner-Entwurf — die
        # Gliederung fiele still weg (den eigenen Entwurf vertiefen bleibt, Review A, MAJOR 1)
        return _fehlschlag(modul, _FEHLER_ARGUMENTE.format(name=modul, fehler="vorlage"),
                           "argumente")
    if args.get("vorlage") is True and entwurf_merken.ohne_texte(umgebung.vorlage):
        # TV-8 (Review 1, MINOR 5): gekürzt gemerkt — derselbe Entwurf mit Texten aus dem Vorgang
        if (ganz := await _mit_texten(umgebung)) is not None:
            umgebung = dataclasses.replace(umgebung, vorlage=ganz)
    if args.get("erneut_zeigen") is True:
        # Drittes Review U2, Befund 2: den gemerkten Stand unverändert wieder bearbeitbar zeigen.
        if args.get("vorlage") is not True:
            return _fehlschlag(modul, _FEHLER["erneut"].format(name=modul), "argumente")
        if entwurf_merken.ohne_texte(umgebung.vorlage):
            return _fehlschlag(modul, _FEHLER["ohne_texte"].format(name=modul), "ohne_texte")
        return _block(manifest, copy.deepcopy(umgebung.vorlage or {}), 0)
    if args.get("vertiefen") and args.get("vorlage") is not True:
        return _fehlschlag(modul, _FEHLER["vertiefen"].format(name=modul), "argumente")
    frist_ende = _frist(umgebung)
    if wunsch := " ".join(str(args.get("aendern") or "").split()):
        # Plan 2026-12-15, TE-6 (RE-14): ändern per Text über das Verfahren v2
        if args.get("vorlage") is not True or args.get("vertiefen") or args.get("aus_dokument"):
            return _fehlschlag(modul, _FEHLER["aendern"].format(name=modul), "argumente")
        if entwurf_merken.ohne_texte(umgebung.vorlage):
            return _fehlschlag(modul, _FEHLER["ohne_texte_vorlage"].format(name=modul),
                               "ohne_texte")
        if grund := await _angaben_pruefen(args, frist_ende):
            return _fehlschlag(modul, _FEHLER[f"{grund}_angaben"].format(name=modul), grund)
        return await dienst_aendern.aendern(
            manifest, wunsch, copy.deepcopy(umgebung.vorlage or {}), usage_acc=umgebung.usage_acc,
            frist_ende=frist_ende, block=_block, fehlschlag=_fehlschlag, fehler=_FEHLER,
            fehler_sonst=_FEHLER_SONST, vorgaben=umgebung.vorgaben)
    if args.get("vorlage") is True and entwurf_merken.ohne_texte(umgebung.vorlage):
        # TV-4: Vertiefen schickt die Titel der Vorlage an das Verfahren — wie beim Ändern nie
        # einen gemerkten Stand ohne Texte (Gegenreview U2); TV-8: eigener Satz
        return _fehlschlag(modul, _FEHLER["ohne_texte_vorlage"].format(name=modul), "ohne_texte")

    def ganz_pruefen(text: str) -> Awaitable[str | None]:
        # Zweites Review A, MINOR 4: an die Frist des Dienstes gebunden
        return dienst_ganztext.in_frist(text, _ganztext_pruefen, frist_ende)

    # TV-8 (Backend-Review 2, B9): die Angaben der Person zuerst — ein abgewiesenes Thema kostet
    # keine Prüfung des ganzen Dokuments oder der Zusätze mehr
    if grund := await _angaben_pruefen(args, frist_ende):
        return _fehlschlag(modul, _FEHLER[f"{grund}_angaben"].format(name=modul), grund)
    dokument = None
    text: dienst_quellen.DokumentText | None = None
    if args.get("aus_inhalten") is True:
        # TB-T1: die Metadaten der Materialien aus dem Vorgang (Teil ``metadaten``, vom Ablauf-
        # Werkzeug ``metadaten_lesen``) — serverseitig gelesen, nie aus den Argumenten.
        from boerdi.services.ablauf import metadaten

        teil = await umgebung.teile(metadaten.TEIL) if umgebung.teile is not None else None
        stand = metadaten.als_dokument(teil)
        if stand is None:
            return _fehlschlag(modul, _FEHLER["keine_inhalte"].format(name=modul),
                               "keine_inhalte")
        # TV-4 (NV-8): ALLE Angaben der Materialien gehen in die Anfrage — ganz geprüft
        if abgewiesen := await dienst_quellen.text_pruefen(stand.markdown, _ebene_eins_pruefen,
                                                           ganz_pruefen):
            return _fehlschlag(modul, _FEHLER[abgewiesen].format(name=modul), abgewiesen)
    elif args.get("aus_dokument") is True:
        # U3-2b: das Dokument der Sitzung, serverseitig gelesen — nie aus den Argumenten.
        if args.get("vorlage") is True:
            return _fehlschlag(modul, _FEHLER["dokument_vorlage"].format(name=modul), "argumente")
        dokument = await umgebung.dokument() if umgebung.dokument is not None else None
        if isinstance(dokument, OhneVolltext):
            # Plan 2026-11-20 §8, E1: endgültig ohne Text hat einen eigenen Code
            return _fehlschlag(modul, *_volltext_fehler(modul, dokument.fehlend))
        if dokument is None:
            satz = _FEHLER["kein_dokument_ablauf" if umgebung.feste_argumente else "kein_dokument"]
            return _fehlschlag(modul, satz.format(name=modul), "kein_dokument")
        # TV-4 (NV-8): das ganze Dokument geht als ``fulltext`` — vorher ganz moderiert (in
        # Stücken, mit Frist); sonst nur seine Überschriften, nie der Text ungeprüft
        text = await dienst_quellen.dokument_text(dokument, _ebene_eins_pruefen, ganz_pruefen,
                                                  _uebersicht, frist_ende)
        if text.grund:   # Review A: eigene Sätze für ein Dokument (nicht „Materialien“)
            satz = _FEHLER[f"{text.grund}_dokument"]
            return _fehlschlag(modul, satz.format(name=modul), text.grund)
    # Plan 2026-11-21, E8: Ordner, Materialien und Ergänzen aus den Teilen derselben Auswahl
    q = await dienst_quellen.vorbereiten(args, umgebung, _ebene_eins_pruefen, ganz_pruefen,
                                         frist_ende, _uebersicht)
    vorlage = umgebung.vorlage if args.get("vorlage") is True else None
    eingabe_dokument = text or q.ergaenzen
    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(
        thema=_thema(args), fach=args.get("fach"), bildungsstufe=args.get("bildungsstufe"),
        zielgruppe=args.get("zielgruppe"),
        anzahl_oben=args.get("anzahl_oben", 10), tiefe=args.get("tiefe", 2),
        hinweise=str(args.get("hinweise") or ""),
        dokument=eingabe_dokument.als_eingabe() if eingabe_dokument is not None else None,
        metadaten=q.metadaten, struktur=q.struktur, ablage=q.ablage,
        aus_inhalten=args.get("aus_inhalten") is True, vorlage=vorlage,
        vertiefen=tuple(args.get("vertiefen") or ()),
        sichtbar=frozenset(st.sichtbare_ids(vorlage)) if vorlage is not None else None))
    if gebaut.anfrage is None:
        grund = gebaut.grund or "argumente"
        return _fehlschlag(modul, _FEHLER.get(grund, _FEHLER_SONST).format(name=modul), grund)
    rest = frist_ende - asyncio.get_running_loop().time()
    if rest < dienst_aendern.MINDEST_REST_S:
        return _fehlschlag(modul, _FEHLER["frist"].format(name=modul), "frist")
    quelle = "dokument" if dokument is not None else _INHALTE_QUELLE
    t0 = time.monotonic()
    erzeugt = await v2_entwurf.erzeugen(
        gebaut.anfrage, basis=_basis(args, umgebung, quelle, gebaut, q.metadaten, q.struktur),
        vorlage=vorlage, usage_acc=umgebung.usage_acc, frist_s=rest, vorgaben=umgebung.vorgaben)
    latenz_ms = int((time.monotonic() - t0) * 1000)
    daten = erzeugt.daten
    if daten is None:
        grund = erzeugt.grund or "fehler"
        return _fehlschlag(modul, _FEHLER.get(grund, _FEHLER_SONST).format(name=modul), grund,
                           latenz_ms)
    daten = _nacharbeit(daten, args, dokument, text)
    # Anschluss N2: Fach und Stufe des Entwurfs auf das WLO-Vokabular (kein Treffer → leer, mit
    # Hinweis an die KI — das Schema hat kein Hinweisfeld; N1/N2-Review, Befund 3)
    angeglichen = await strukturentwurf_vokabular.angleichen(daten)
    ergebnis = _block(manifest, angeglichen.daten, latenz_ms)
    if ergebnis.block is None:
        return ergebnis
    # ohne Doppel: eine Kürzung melden Anfrage und Angleichen mit demselben Satz (Befund 9)
    saetze = list(dict.fromkeys([*angeglichen.hinweise, *gebaut.hinweise, *erzeugt.hinweise[:3],
                                 *([text.hinweis] if text is not None and text.hinweis else [])]))
    if saetze:
        ergebnis = ergebnis._replace(text=f"{ergebnis.text}\nHinweis für die Person: "
                                          + " ".join(saetze))
    if q.hinweis:   # Review-Runde 1, Befunde 3/4: ohne Ergänzung aus der Gliederung
        ergebnis = ergebnis._replace(text=f"{ergebnis.text}\n{q.hinweis}")
    if fehlend := getattr(dokument, "fehlend", ()):
        # MINOR 3: gemischt — die KI erfährt, welches Dokument noch keinen Volltext hat
        ergebnis = ergebnis._replace(text=f"{ergebnis.text}\n{_ohne_volltext(fehlend)}")
    return ergebnis


def _nacharbeit(daten: dict[str, Any], args: dict[str, Any], dokument: Any,
               text: dienst_quellen.DokumentText | None) -> dict[str, Any]:
    """Nach dem Verfahren: die Rückkontrolle ``gelesen`` (Plan 2026-11-19, A6, E7: nur Anzeige,
    nie an die KI) und — bei ``aus_inhalten`` mit Platzhalter-Thema — der Titel als Thema
    (Durchtest r2-1). TV-3: beides unter ``boerdi``."""
    daten = copy.deepcopy(daten)
    angaben = b.boerdi_schreiben(daten)
    if dokument is not None and text is not None:
        # Backend-Review 2, B8: dieselben Texte, die hinausgingen (gekürzt, höchstens drei)
        gesendet = anfrage_quellen.gliederungsteile(text.als_eingabe())[0]
        if eintraege := dienst_dokument.gelesen(dokument, ganz=text.weg == "ganz",
                                                gesendet=gesendet):
            angaben["gelesen"] = eintraege
    if args.get("aus_inhalten") is True:
        angaben["quelle"] = _INHALTE_QUELLE
        from boerdi.services.strukturentwurf_platzhalter import platzhalter_thema

        if platzhalter_thema(angaben.get("thema")) and b.titel(daten).strip():
            angaben["thema"] = b.titel(daten)[:200]
    return daten


def _ohne_gelesen(daten: dict[str, Any]) -> dict[str, Any]:
    aus = copy.deepcopy(daten)
    b.boerdi_schreiben(aus).pop("gelesen", None)
    return aus


def _block(manifest: Manifest, daten: dict[str, Any], latenz_ms: int) -> Ergebnis:
    """Daten prüfen (Grenzen v2 und der Vertrag des Moduls) und als offenen Block
    mit Quittung liefern."""
    modul = manifest["name"]
    if (not b.ist_entwurf(daten) or baum_bau.fehler(daten)
            or katalog.daten_fehler(manifest, daten)):
        return _fehlschlag(modul, _FEHLER_SONST.format(name=modul), "abweichung", latenz_ms)
    if "gelesen" in b.boerdi(daten) and ui_bloecke.zu_gross(modul, daten):
        # Review A, NIT 16: die Rückkontrolle ist nur Anzeige — sie hebt den Entwurf nie über den
        # Deckel der Blockdaten (der Block ginge sonst nicht in Antwort und Verlauf)
        daten = _ohne_gelesen(daten)
    if ui_bloecke.zu_gross(modul, daten):
        # TV-8 (Review 3, D): sonst verwarf ``ui_bloecke.regeln_anwenden`` den Block still
        return _fehlschlag(modul, _FEHLER["zu_gross"].format(name=modul), "zu_gross", latenz_ms)
    block = neuer_block(modul, manifest["version"], manifest["art"], daten, st.textfassung(daten))
    return Ergebnis(block, st.quittung(daten), ToolOutcome(
        tool=modul, status="success", item_count=b.anzahl(daten), latency_ms=latenz_ms))


_Dienst = Callable[[Manifest, dict[str, Any], "Umgebung"], Awaitable[Ergebnis]]
_DIENSTE: Final[dict[str, _Dienst]] = {
    "strukturentwurf": _strukturentwurf,
    # Paket U3-1b: das Auswahlfeld von ui_upload (Grenzen und Schalter setzt das Backend).
    "upload_angebot": upload_angebot,
    # Paket U4: der Entwurf gegen eine WLO-Sammlung (ohne LLM).
    "strukturabgleich": strukturabgleich,
}


def parameter(manifest: Manifest) -> dict[str, Any] | None:
    """Die Parameter für die KI — ``None``, wenn das Backend den Dienst nicht kennt (dann kein
    Angebot)."""
    if name(manifest) not in _DIENSTE:
        return None
    return dict(manifest["dienst"]["parameter"])


async def aufruf(manifest: Manifest, args: Any, umgebung: Umgebung) -> Ergebnis:
    """Einen Auftrag prüfen und den Dienst rufen → ``Ergebnis`` (Block oder Fehlertext)."""
    modul = manifest["name"]
    dienst_name = name(manifest)
    if dienst_name not in _DIENSTE:
        return _fehlschlag(modul, f"Fehler: {modul} ist kein UI-Modul mit Dienst.", "modul")
    if dienst_name == "strukturentwurf" and umgebung.vorbelegung:
        # Plan 2026-11-16, TG-5 (G-E8): die Antworten des Laufs füllen, was die KI nicht setzt —
        # vor der Prüfung, damit auch ein vorbelegtes ``thema`` zählt und die Werte geprüft sind
        from boerdi.services.ablauf.vorbelegung import vorbelegt

        args = vorbelegt(args, umgebung.vorbelegung)
    feste = (umgebung.feste_argumente or {}).get(modul) or {}
    if isinstance(args, dict) and args.get("vorlage") is not True and feste:
        # Plan 2026-11-19, A2 (E4): die festen Argumente des Schritts zuletzt — sie überschreiben
        # die KI (ein Dokument-Schritt entwirft nie frei, wenn sie ``aus_dokument`` vergisst).
        # Review A, MAJOR 1: nur für neue Entwürfe — mit ``vorlage`` (vertiefen, erneut zeigen)
        # schlössen sie sich aus, und die Bearbeitungen der Person gingen verloren
        args = {**args, **feste}
    elif isinstance(args, dict) and "ordnung" in feste:
        # Plan 2026-11-21, E8: ``ordnung`` schließt nichts aus und gilt auch mit ``vorlage``
        args = {**args, "ordnung": feste["ordnung"]}
    pruefer = Draft202012Validator(manifest["dienst"]["parameter"])
    if not isinstance(args, dict) or (fehler := [f.message for f in pruefer.iter_errors(args)]):
        abweichung = "; ".join(fehler) if isinstance(args, dict) else "kein Objekt"
        return _fehlschlag(modul, _FEHLER_ARGUMENTE.format(name=modul, fehler=abweichung),
                           "argumente")
    return await _DIENSTE[dienst_name](manifest, args, umgebung)
