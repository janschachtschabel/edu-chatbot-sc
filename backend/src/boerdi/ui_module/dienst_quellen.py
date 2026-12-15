"""Die Quellen des Dienstes ``strukturentwurf`` für die Anfrage v2 (Plan 2026-12-15, TV-4) — aus
``ui_module/dienst`` gelöst.

Gelesen wird nur aus den Teilen des Vorgangs, nie aus Argumenten der KI; was die KI steuert, ist
höchstens ``ordnung`` — und das setzt ein Ablauf über ``agent.feste_argumente``. Die Quellen gehen
als ``themenbaum_v2.anfrage_bau.Eingaben`` in EINE Anfrage v2 (NV-5):

- ``aus_inhalten``: die Materialien (Teil ``metadaten``; vom Aufrufer schon ganz moderiert), dazu
  die Ordner DERSELBEN Auswahl als Pfad-Hinweis und die lokal gewandelten Texte (Volltext-Regel
  22.11., gekürzt auf das, was das Verfahren liest);
- ``aus_dokument``: die Materialien derselben Auswahl zum Einsortieren (früher E3 per Einbettung,
  jetzt ``options.assign_contents``, NV-7), ihre lokal gelesenen Texte (ohne die Gliederungsdatei)
  und die Angaben der Gliederung (``rolle: struktur``, an das Strukturdokument); mit ``ordnung:
  beides`` auch die Ordner (``folders``);
- ``vorlage`` + ``ordnung: ordner``: die Materialien derselben Auswahl, ihre Ordnerpfade und — mit
  einer gelesenen Gliederung — das Dokument zum Ergänzen (``refine`` mit Strukturdokument).

Die Ordner kommen aus dem in ``ordner_pruefen`` geprüften Ordner-Entwurf derselben Auswahl, sonst
aus dem rohen Ordnerbaum (Review-Runde 1, Befund 5).

**Moderation (NV-8):** Jeder Text, der so an das Modell geht, ist vorher geprüft — die Ordner- und
Dateinamen, die Angaben der Materialien, ihre Texte und das ganze Dokument (:func:`dokument_text`).
Ein abgewiesener Zusatz fällt allein weg (der Entwurf bleibt, mit Satz); nur das Dokument selbst
ist hart.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final

from boerdi.services.ablauf import metadaten
from boerdi.services.ablauf.vergleich import zahl
from boerdi.services.arbeitsstand_teile import gebunden as ablage_gebunden
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.services.teil_verweise import stelle
from boerdi.ui_module import dienst_ganztext
from boerdi.ui_module.rollen import ist_gliederung, ist_material
from boerdi.ui_module.strukturentwurf_ordner import sauberer_name

if TYPE_CHECKING:
    from boerdi.ui_module.aufruf import Umgebung

Pruefen = Callable[[str], Awaitable[str | None]]
logger = logging.getLogger(__name__)

#: Bis zu so vielen Zeichen geht ein Dokument ganz (als ``items[].fulltext``) — vorher ganz
#: moderiert. Darüber, oder ohne Urteil, nur seine Überschriften (Weg „gliederung“). Wie bisher
#: ``strukturentwurf_dokument.GANZTEXT_ZEICHEN`` (A7, gemessen an Rahmenlehrplänen).
DOKUMENT_GANZ_ZEICHEN: Final = 100_000
#: TV-4: was nach der Prüfung der Überschriften bis zum Ende des Dienstes bleiben muss — der
#: Mindestrest für den Aufruf des Verfahrens (``dienst_aendern.MINDEST_REST_S``, 15 s) und 2 s
#: Spiel. Läuft die Prüfung länger, gilt der Ausfallmodus (wie ohne Urteil).
UEBERSCHRIFTEN_REST_S: Final = 17.0
#: Texte von Materialien: das Verfahren liest höchstens so viele (``verfahren/kontext``,
#: ``MAX_FULLTEXT``), je so viele Zeichen (``EXCERPT``) — mehr geht nicht hinaus.
TEXTE_HOECHSTENS: Final = 5
TEXT_ZEICHEN: Final = 1500
#: Review 4 (MINOR 4): Materialtexte nur, wenn bis zum Fristende noch so viel Zeit bleibt.
TEXTE_REST_S: Final = 35.0
TEXTE_ZEIT: Final = ("Hinweis für die Person: Für die Texte deiner Materialien reichte die Zeit "
                     "nicht; es gelten ihre Kurzangaben.")
#: Review-Runde 2 (NIT 16): die Gliederung kam nur mit ihrem Namen.
NUR_NAME: Final = ("Hinweis für die Person: Die Gliederung kam nur mit ihrem Namen und ging nicht "
                   "ein; lass sie hier im Chat lesen, wenn sie den Entwurf ergänzen soll.")
#: Review-Runde 1, Befund 4: die Gliederung ging beim Ergänzen nicht durch die Prüfung — der
#: Entwurf bleibt bei den Ordnern.
OHNE_ERGAENZEN: Final = ("Hinweis für die Person: Die Gliederung ging nicht in den Entwurf "
                         "ein (die Prüfung ließ sie nicht zu); er bleibt bei deinen Ordnern.")
_ZUSATZ_NAMEN: Final = {"ordner": "Deine Ordner", "materialien": "Deine Materialien",
                         "angaben": "Die Angaben zur Gliederung"}


def texte_weg(grund: str) -> str:
    """NIT 11: der Satz, wenn die Texte der Materialien nicht eingehen — nach dem Grund."""
    warum = ("die Prüfung ließ sie nicht zu" if grund == "abgewiesen"
             else "die Prüfung kam nicht rechtzeitig zu einem Urteil")
    return f"Hinweis für die Person: Die Texte deiner Materialien gingen nicht ein ({warum}); es " \
           "gelten ihre Kurzangaben."


def kuerzungssatz(n: int) -> str:
    """NIT 11: Singular und Plural; nur Dateien mit Text zählen."""
    wer = "1 Material ging" if n == 1 else f"{n} Materialien gingen"
    return (f"Hinweis für die Person: Von {wer} nur ein Teil des Texts ein (Platz im Entwurf); "
            "für den Rest gelten die Kurzangaben.")


def _gebunden(teil: Any, struktur: Any) -> bool:
    block = teil.get("block_id") if isinstance(teil, dict) else None
    return (isinstance(block, str) and bool(block) and isinstance(struktur, dict)
            and struktur.get("block_id") == block)


async def text_pruefen(text: str, pruefen: Pruefen, ganz_pruefen: Pruefen | None) -> str | None:
    """Ein Text vor dem Modell: kurz in einem Aufruf (``pruefen``), lang in Stücken mit Frist
    (``ganz_pruefen`` = ``dienst_ganztext.in_frist``). Ohne Urteil gilt der Ausfallmodus wie für
    kurze Texte (``open``: weiter, ``closed``: ``pruefung_fehlt``)."""
    if len(text) <= dienst_ganztext.STUECK_ZEICHEN or ganz_pruefen is None:
        return await pruefen(text)
    grund = await ganz_pruefen(text)
    return None if grund == dienst_ganztext.OHNE_URTEIL else grund


# --- Dokument -----------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class DokumentText:
    """Was vom Dokument an das Modell geht: ``markdown`` (ganz oder nur Überschriften), ``weg``
    (``ganz`` | ``gliederung``, für die Rückkontrolle ``gelesen``) — oder ``grund`` (``abgewiesen``,
    ``pruefung_fehlt``)."""

    markdown: str = ""
    name: str = ""
    weg: str = "ganz"
    grund: str | None = None

    def als_eingabe(self) -> SimpleNamespace:
        """Für ``anfrage_bau.Eingaben.dokument`` (gelesen werden ``markdown`` und ``name``)."""
        return SimpleNamespace(markdown=self.markdown, name=self.name)


def ueberschriften(dokument: Any) -> str:
    """Weg „gliederung“: nur die Überschriften des Dokuments als Markdown (ohne Abschnittstexte)."""
    zeilen = [f"{'#' * max(1, min(int(getattr(a, 'ebene', 1) or 1), 6))} "
              f"{' '.join(str(getattr(a, 'titel', '') or '').split())}"
              for a in getattr(dokument, "abschnitte", None) or []]
    return "\n".join(z for z in zeilen if z.strip("# "))


async def dokument_text(dokument: Any, pruefen: Pruefen, ganz_pruefen: Pruefen,
                        uebersicht: Callable[[Any], str] | None = None,
                        frist_ende: float | None = None) -> DokumentText:
    """NV-8: das Dokument vor dem Modell moderiert. Bis :data:`DOKUMENT_GANZ_ZEICHEN` der ganze
    Text in Stücken (``ganz_pruefen``); läuft die Frist ab oder fehlt im Modus ``open`` ein Urteil
    (``OHNE_URTEIL``), oder ist es länger, gehen nur die Überschriften — auch sie geprüft, nie der
    ganze Text ungeprüft (wie bisher der Weg „gliederung“). Ein ``ungeprueft``-er Text (Volltext
    aus WLO, TG-3d) zeigt vorher seine Übersicht (``uebersicht``). ``frist_ende`` (Zeit der
    Schleife): die Überschriften sind spätestens :data:`UEBERSCHRIFTEN_REST_S` davor geprüft —
    sonst ``pruefung_fehlt`` im Modus ``closed``, im Modus ``open`` gehen sie (wie jeder kurze
    Text ohne Urteil, ``_ebene_eins_pruefen``)."""
    name = str(getattr(dokument, "name", "") or "")
    if getattr(dokument, "ungeprueft", False) and uebersicht is not None:
        if grund := await pruefen(uebersicht(dokument)):
            return DokumentText(name=name, grund=grund)
    markdown = str(getattr(dokument, "markdown", "") or "")
    if len(markdown) <= DOKUMENT_GANZ_ZEICHEN:
        grund = await ganz_pruefen(markdown)
        if grund is None:
            return DokumentText(markdown, name, "ganz")
        if grund != dienst_ganztext.OHNE_URTEIL:
            return DokumentText(name=name, grund=grund)
    nur = ueberschriften(dokument)
    if not nur.strip():
        # ohne Überschriften gäbe es nur den ungeprüften Text — er geht nie hinaus
        return DokumentText(name=name, grund="pruefung_fehlt")
    if grund := await _in_frist(text_pruefen(nur, pruefen, None), frist_ende):
        return DokumentText(name=name, grund=grund)
    return DokumentText(nur, name, "gliederung")


async def _in_frist(pruefung: Awaitable[str | None], frist_ende: float | None) -> str | None:
    """Eine Prüfung bis :data:`UEBERSCHRIFTEN_REST_S` vor ``frist_ende`` — danach wie ohne Urteil:
    ``closed`` → ``pruefung_fehlt``, ``open`` → weiter (``None``)."""
    if frist_ende is None:
        return await pruefung
    from boerdi.settings import get_settings

    try:
        async with asyncio.timeout_at(frist_ende - UEBERSCHRIFTEN_REST_S):
            return await pruefung
    except TimeoutError:
        logger.info("Strukturentwurf: Prüfung der Überschriften nicht vor der Frist fertig")
        return "pruefung_fehlt" if get_settings().moderation_failure_mode == "closed" else None


# --- Zusätze ------------------------------------------------------------------------------------

def ordner_text(struktur: Any) -> str:
    """Alle Ordner- und Dateinamen der Auswahl — was davon als ``folders``, ``Item.path`` oder Titel
    eines Materials ohne Angaben hinausgeht (``anfrage_bau``)."""
    zeilen: list[str] = []

    def gehe(o: Any, tiefe: int) -> None:
        if not isinstance(o, dict):
            return
        for d in o.get("dateiliste") or []:
            if isinstance(d, dict) and ist_material(d.get("rolle")):
                zeilen.append(f"{'  ' * tiefe}- {' '.join(str(d.get('name') or '').split())}")
        for k in o.get("kinder") or []:
            if isinstance(k, dict):
                zeilen.append(f"{'  ' * tiefe}- {sauberer_name(k.get('name') or '')}")
                gehe(k, tiefe + 1)

    gehe(struktur.get("struktur") if isinstance(struktur, dict) else None, 0)
    return "\n".join(zeilen)


@dataclass(frozen=True, slots=True)
class Quellen:
    """Die Eingänge für ``anfrage_bau.Eingaben`` (``metadaten``, ``struktur``, ``ablage``,
    ``texte``), das Dokument zum Ergänzen (``ergaenzen``) und ein Satz an den Text des Ergebnisses
    (``hinweis``)."""

    metadaten: Any = None
    struktur: Any = None
    ablage: Any = None
    texte: dict[int, str] = field(default_factory=dict)
    ergaenzen: DokumentText | None = None
    hinweis: str = ""


async def _ergaenzen(umgebung: Umgebung, teile: Any, struktur: Any, pruefen: Pruefen,
                     ganz_pruefen: Pruefen, uebersicht: Callable[[Any], str] | None,
                     frist_ende: float | None = None) -> tuple[DokumentText | None, str]:
    """``ordnung: ordner``: das Dokument zum Ergänzen — nur mit einer gelesenen Gliederung dieser
    Auswahl (verwirft die Person sie, „Ohne Gliederung weiter, mit meinen Ordnern“, gibt es
    keins). Ohne Text der Satz dazu (Befund 3), abgewiesen ohne Ergänzung (Befund 4); kam sie nur
    mit Namen, ein Satz dazu (Review-Runde 2, NIT 16). TV-4: ganz moderiert wie ``aus_dokument``."""
    from boerdi.services.dokumente.stand import DokumentStand, OhneVolltext
    from boerdi.ui_module.dienst_fehler import ohne_volltext

    if not (zahl(stelle(struktur, "zahlen.strukturdokumente")) or 0) > 0 or (
            umgebung.dokument is None):
        return None, ""
    if await teile(sd.TEIL) is None:
        return None, "" if await teile("ohne_gliederung") is not None else NUR_NAME
    dokument = await umgebung.dokument()
    if isinstance(dokument, OhneVolltext):
        return None, ohne_volltext(dokument.fehlend)
    if not isinstance(dokument, DokumentStand):
        return None, ""
    text = await dokument_text(dokument, pruefen, ganz_pruefen, uebersicht, frist_ende)
    if text.grund:
        return None, OHNE_ERGAENZEN
    return text, ""


async def lokale_texte(umgebung: Umgebung, teil: Any, ganz_pruefen: Pruefen, *,
                       frist_ende: float | None = None, ohne_gliederung: bool = False
                       ) -> tuple[dict[int, str], str]:
    """Volltext-Regel (22.11.): hier im Chat gelesene Inhalte bringen ihren lokal gewandelten Text
    — nur die Sitzungsdokumente, deren ``upload_id`` im Teil ``metadaten`` dieser Auswahl steht
    (``quelle: chatbot``; ein Inhalt aus WLO trägt keine und bekommt nie Text). TV-4: je Material
    höchstens :data:`TEXT_ZEICHEN`, höchstens :data:`TEXTE_HOECHSTENS` — mehr liest das Verfahren
    nicht. Zusammen geprüft wie ein langer Text (``ganz_pruefen``); abgewiesen oder ohne Urteil
    gehen keine Texte (mit Satz). ``ohne_gliederung`` (Dokument-Weg, Review-Runde 3, MINOR 5):
    ohne die Dateien, die auch Gliederung sind — ihr Text ist das Dokument. Ergebnis: Nummer
    ``i`` → Text, Satz."""
    if umgebung.inhalt_texte is None or not isinstance(teil, dict) or teil.get("quelle") != (
            "chatbot"):
        return {}, ""
    eintraege = [e for e in metadaten.materialien(teil) or []
                 if e.get("lesbar") and isinstance(e.get("upload_id"), str)
                 and not (ohne_gliederung and ist_gliederung(e.get("rolle")))
                 and isinstance(e.get("i"), int) and not isinstance(e.get("i"), bool)]
    if not eintraege:
        return {}, ""
    if frist_ende is not None and asyncio.get_running_loop().time() > frist_ende - TEXTE_REST_S:
        return {}, TEXTE_ZEIT
    roh = await umgebung.inhalt_texte([e["upload_id"] for e in eintraege])
    texte: dict[int, str] = {}
    gekuerzt = 0
    for e in eintraege:
        if not (text := " ".join(str(roh.get(e["upload_id"]) or "").split())):
            continue
        if len(texte) >= TEXTE_HOECHSTENS:
            gekuerzt += 1
            continue
        texte[e["i"]] = text[:TEXT_ZEICHEN]
        gekuerzt += len(text) > TEXT_ZEICHEN
    # Durchtest 22.11. (B-6): nur Zahlen, nie Inhalte
    anzahl, zeichen = len(texte), sum(len(t) for t in texte.values())
    logger.info("Strukturentwurf: %d lokale Texte, %d Zeichen", anzahl, zeichen)
    if texte and (grund := await ganz_pruefen("\n\n".join(texte.values()))):
        return {}, texte_weg(grund)
    return texte, kuerzungssatz(gekuerzt) if gekuerzt else ""


async def _material_gepruefte(teil: dict[str, Any], pruefen: Pruefen, ganz_pruefen: Pruefen,
                              weg: list[str]) -> dict[str, Any] | None:
    """Der Teil ``metadaten`` neben einem Dokument oder einer Vorlage, geprüft — die Materialien
    und (Volltext-Regel, 22.11.) die Angaben der Gliederungsdateien (``rolle: struktur``, gehen an
    das Strukturdokument, ``anfrage_bau``) je für sich: was abgewiesen wird, fällt allein weg
    (Review-Runde 2, MINOR 6), mit seinem Namen in ``weg``."""
    from boerdi.services.strukturentwurf_quellen import gliederung_angaben
    from boerdi.ui_module.rollen import STRUKTUR

    eintraege = [e for e in teil.get("inhalte") or [] if isinstance(e, dict)]
    angaben = [e for e in eintraege if e.get("rolle") == STRUKTUR]
    mats_ok = not ((stand := metadaten.als_dokument(teil)) is not None
                   and await text_pruefen(stand.markdown, pruefen, ganz_pruefen))
    angaben_ok = not ((text := gliederung_angaben({"inhalte": angaben}))
                      and await text_pruefen(text, pruefen, ganz_pruefen))
    if not mats_ok:
        weg.append(_ZUSATZ_NAMEN["materialien"])
    if not angaben_ok:
        weg.append(_ZUSATZ_NAMEN["angaben"])
    if mats_ok and angaben_ok:
        return teil
    bleibt = [e for e in eintraege if (angaben_ok if e.get("rolle") == STRUKTUR else mats_ok)]
    return {**teil, "inhalte": bleibt} if bleibt else None


async def _gepruefter_baum(teile: Any, struktur: dict[str, Any]) -> dict[str, Any]:
    """Review-Runde 1, Befund 5 / Review-Runde 2, MINOR 12: der in ``ordner_pruefen`` geprüfte
    (und vielleicht bearbeitete) Ordner-Entwurf dieser Auswahl (``quelle: ordner``,
    ``quelle_block``) geht vor dem rohen Ordnerbaum — TV-4: als Baum in der Form von ``struktur``
    (Punkte = Ordner, ``inhalte`` = Dateien mit ihrer Nummer), damit ``anfrage_bau`` daraus
    ``folders`` bzw. Pfade macht. TV-3: der Entwurf ist ein Baum v2 (ein alter über den
    Lese-Adapter)."""
    from boerdi.themenbaum_v2 import baum as b

    entwurf = b.lesen(await teile("draft"))
    if not (b.ist_entwurf(entwurf) and b.quelle(entwurf) == "ordner"
            and b.boerdi(entwurf).get("quelle_block") == struktur.get("block_id")):
        return struktur

    def dateien(eintraege: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{"i": e["i"], "name": e["name"], "rolle": "inhalt"} for e in eintraege]

    def ordner(knoten: list[dict[str, Any]], ebene: int) -> list[dict[str, Any]]:
        aus = []
        for k in knoten:
            p = b.Punkt(k, ebene, None, {})
            if p.titel.strip():
                aus.append({"name": p.titel, "kinder": ordner(p.kinder, ebene + 1),
                            "dateiliste": dateien(b.inhalte(entwurf, p.verweise))})
        return aus

    return {**struktur, "struktur": {
        "name": b.titel(entwurf), "kinder": ordner(entwurf["collection"], 1),
        "dateiliste": dateien(b.reste(entwurf))}}


async def vorbereiten(args: dict[str, Any], umgebung: Umgebung, pruefen: Pruefen,
                      ganz_pruefen: Pruefen, frist_ende: float | None = None,
                      uebersicht: Callable[[Any], str] | None = None) -> Quellen:
    """Die weiteren Quellen aus den Teilen derselben Auswahl, geprüft (:class:`Quellen`).
    ``pruefen``: kurze Texte; ``ganz_pruefen``: lange in Stücken (``dienst_ganztext.in_frist``)."""
    teile = umgebung.teile
    inhalte = args.get("aus_inhalten") is True
    dokument = args.get("aus_dokument") is True
    ordner = args.get("vorlage") is True and args.get("ordnung") == "ordner"
    # nur lesen, was gebraucht wird: ein Entwurf ohne diese Quellen liest keinen Teil mehr als
    # bisher (``test_ui_strukturentwurf_aufruf``)
    if teile is None or not (inhalte or dokument or ordner):
        return Quellen()
    struktur = await teile("struktur")
    teil = await teile(metadaten.TEIL)
    bindung = _gebunden(teil, struktur)
    # aus_inhalten: die Materialien moderiert der Aufrufer ganz; sonst nur derselben Auswahl
    material = teil if inhalte or bindung else None
    # Ordner: als ``folders`` (beides), sonst nur als Pfad-Hinweis derselben Auswahl
    ordnerbaum = struktur if ((dokument and args.get("ordnung") == "beides")
                              or ((inhalte or ordner) and bindung)) else None
    if ordnerbaum is not None:
        ordnerbaum = await _gepruefter_baum(teile, ordnerbaum)
    weg: list[str] = []
    if ordnerbaum is not None and (text := ordner_text(ordnerbaum)) and (
            await text_pruefen(text, pruefen, ganz_pruefen)):
        weg.append(_ZUSATZ_NAMEN["ordner"])
        ordnerbaum = None
    if material is not None and not inhalte:
        material = await _material_gepruefte(material, pruefen, ganz_pruefen, weg)
    # node_id je Nummer nur aus derselben Auswahl (TG-3f) — für Ordner und Materialien
    ablage = await teile("ablage") if ordnerbaum is not None or material is not None else None
    if not ablage_gebunden(struktur, ablage) or (material is not None and not bindung):
        ablage = None           # … und die Nummern der Materialien gehören zu derselben Auswahl
    saetze: list[str] = []
    ergaenzen = None
    if ordner:
        ergaenzen, satz = await _ergaenzen(umgebung, teile, struktur, pruefen, ganz_pruefen,
                                           uebersicht, frist_ende)
        saetze.append(satz)
    if weg:   # Review-Runde 2 (MINOR 6): ein abgewiesener Zusatz fällt allein weg
        saetze.append(f"Hinweis für die Person: {' und '.join(weg)} gingen nicht in den Entwurf "
                      "ein (die Prüfung ließ sie nicht zu).")
    texte: dict[int, str] = {}
    if (inhalte or (dokument and material is not None)) and bindung:
        # Volltext-Regel (22.11.): gebunden an die Auswahl (``struktur`` derselben ``block_id``);
        # Review-Runde 3 (Beobachtung): auch im Dokument-Weg, dort ohne die Gliederungsdateien
        texte, satz = await lokale_texte(umgebung, material if dokument else teil, ganz_pruefen,
                                         frist_ende=frist_ende, ohne_gliederung=dokument)
        saetze.append(satz)
    return Quellen(metadaten=material, struktur=ordnerbaum, ablage=ablage, texte=texte,
                   ergaenzen=ergaenzen, hinweis="\n".join(s for s in saetze if s))
