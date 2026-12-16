"""Die Quellen des Dienstes ``strukturentwurf`` für die Anfrage v2 (Plan 2026-12-15, TV-4) — aus
``ui_module/dienst`` gelöst.

Gelesen wird nur aus den Teilen des Vorgangs, nie aus Argumenten der KI; was die KI steuert, ist
höchstens ``ordnung`` — und das setzt ein Ablauf über ``agent.feste_argumente``. Die Quellen gehen
als ``themenbaum_v2.anfrage_bau.Eingaben`` in EINE Anfrage v2 (NV-5):

- ``aus_inhalten``: die Materialien (Teil ``metadaten``; vom Aufrufer schon ganz moderiert), dazu
  die Ordner DERSELBEN Auswahl als Pfad-Hinweis;
- ``aus_dokument``: die Materialien derselben Auswahl zum Einsortieren (früher E3 per Einbettung,
  jetzt ``options.assign_contents``, NV-7) und die Angaben der Gliederung (``rolle: struktur``, an
  das Strukturdokument); mit ``ordnung: beides`` auch die Ordner (``folders``);
- ``vorlage`` + ``ordnung: ordner``: die Materialien derselben Auswahl, ihre Ordnerpfade und — mit
  einer gelesenen Gliederung — das Dokument zum Ergänzen (``refine`` mit Strukturdokument).

Die Ordner kommen aus dem in ``ordner_pruefen`` geprüften Ordner-Entwurf derselben Auswahl, sonst
aus dem rohen Ordnerbaum (Review-Runde 1, Befund 5).

**Moderation (NV-8):** Jeder Text, der so an das Modell geht, ist vorher geprüft — die Ordner- und
Dateinamen, die Angaben der Materialien und die Gliederungsdokumente (:func:`dokument_text`).
Ein abgewiesener Zusatz fällt allein weg (der Entwurf bleibt, mit Satz); nur das Dokument selbst
ist hart.

**TV-4b (Nutzer 15.12., Abweichung vom Generator):** Materialien gehen nur mit ihren Metadaten an
das Modell — die lokal gewandelten Texte (Volltext-Regel 22.11.) werden nicht mehr gelesen, also
auch nicht moderiert. Gliederungsdokumente gehen ganz (bis 300 000 Zeichen, bis zu drei) und
werden ganz in Stücken moderiert.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any, Final

from boerdi.services.ablauf import metadaten
from boerdi.services.ablauf.vergleich import zahl
from boerdi.services.arbeitsstand_teile import gebunden as ablage_gebunden
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.services.teil_verweise import stelle
from boerdi.themenbaum_v2 import anfrage_quellen
from boerdi.ui_module import dienst_ganztext
from boerdi.ui_module.rollen import ist_material
from boerdi.ui_module.strukturentwurf_ordner import sauberer_name

if TYPE_CHECKING:
    from boerdi.ui_module.aufruf import Umgebung

Pruefen = Callable[[str], Awaitable[str | None]]
logger = logging.getLogger(__name__)

#: TV-4: was nach der Prüfung der Überschriften bis zum Ende des Dienstes bleiben muss — der
#: Mindestrest für den Aufruf des Verfahrens (``dienst_aendern.MINDEST_REST_S``, 15 s) und 2 s
#: Spiel. Läuft die Prüfung länger, gilt der Ausfallmodus (wie ohne Urteil).
UEBERSCHRIFTEN_REST_S: Final = 17.0
#: Review-Runde 2 (NIT 16): die Gliederung kam nur mit ihrem Namen.
NUR_NAME: Final = ("Hinweis für die Person: Die Gliederung kam nur mit ihrem Namen und ging nicht "
                   "ein; lass sie hier im Chat lesen, wenn sie den Entwurf ergänzen soll.")
#: Review-Runde 1, Befund 4: die Gliederung ging beim Ergänzen nicht durch die Prüfung — der
#: Entwurf bleibt bei den Ordnern.
OHNE_ERGAENZEN: Final = ("Hinweis für die Person: Die Gliederung ging nicht in den Entwurf "
                         "ein (die Prüfung ließ sie nicht zu); er bleibt bei deinen Ordnern.")
_ZUSATZ_NAMEN: Final = {"ordner": "Deine Ordner", "materialien": "Deine Materialien",
                         "angaben": "Die Angaben zur Gliederung"}


def _gebunden(teil: Any, struktur: Any) -> bool:
    block = teil.get("block_id") if isinstance(teil, dict) else None
    return (isinstance(block, str) and bool(block) and isinstance(struktur, dict)
            and struktur.get("block_id") == block)


async def text_pruefen(text: str, pruefen: Pruefen, ganz_pruefen: Pruefen | None) -> str | None:
    """Ein Text vor dem Modell: kurz in einem Aufruf (``pruefen``), lang in Stücken mit Frist
    (``ganz_pruefen`` = ``dienst_ganztext.in_frist``). Ohne Urteil gilt der Ausfallmodus wie für
    kurze Texte (``open``: weiter, ``closed``: ``pruefung_fehlt``). TV-8 (Backend-Review 2, B7):
    nach Ablauf der Frist in BEIDEN Modi ``pruefung_fehlt`` — die restlichen Stücke sah die
    Moderation nie; vorher gingen sie im Modus ``open`` ungeprüft hinaus."""
    if len(text) <= dienst_ganztext.STUECK_ZEICHEN or ganz_pruefen is None:
        return await pruefen(text)
    grund = await ganz_pruefen(text)
    if grund == dienst_ganztext.FRIST_ABGELAUFEN:
        return "pruefung_fehlt"
    return None if grund == dienst_ganztext.OHNE_URTEIL else grund


#: Gründe im Satz zu einem weggelassenen Zusatz (Backend-Review 2, B7).
ABGEWIESEN_GRUND: Final = "die Prüfung ließ sie nicht zu"
UNGEPRUEFT_GRUND: Final = "sie ließen sich nicht rechtzeitig prüfen"


def _zusatz_satz(namen: list[str], grund: str) -> list[str]:
    if not namen:
        return []
    return [f"Hinweis für die Person: {' und '.join(namen)} gingen nicht in den Entwurf ein "
            f"({grund})."]


# --- Budget je Modell ---------------------------------------------------------------------------

#: TV-8 (Review 1, MINOR 6): grobes Kontextfenster (Token) des Modells, je Anbieter. Die
#: Anbieter-Config kennt keine Angabe — darum konservativ: die Vorgabe für OpenAI-Modelle (auch
#: hinter der b-api; gpt-6-luna hat deutlich mehr), AcademicCloud wie die kleinsten dort
#: bereitgestellten Fenster.
KONTEXT_TOKEN: Final = {"b-api-academiccloud": 32_000}
KONTEXT_TOKEN_VORGABE: Final = 128_000
#: TV-8 (Backend-Review 2, B5): konservativ gerechnet — Zeichen je Token (deutscher Text mit
#: Fachwörtern, Zahlen und Markdown liegt eher bei 3 als bei 4; Tokenizer offener Modelle eher
#: darunter), dazu was neben den Dokumenten im Fenster steht: die Gliederungsliste (Kennung,
#: Ebene, Seite, Titel je Abschnitt — als Anteil am Text), Systemteil/Kontext/Angaben
#: (``GRUND_TOKEN``) und die Antwort (``antwort_token``, wie ``map_outline`` höchstens 32 000).
ZEICHEN_JE_TOKEN: Final = {"b-api-academiccloud": 3}
ZEICHEN_JE_TOKEN_VORGABE: Final = 3
LISTE_ANTEIL: Final = 0.15
GRUND_TOKEN: Final = 6_000


def antwort_token(fenster: int) -> int:
    """Was die Antwort im Fenster braucht (``schritte.gliederung.map_outline``: bis 32 000)."""
    return min(32_000, fenster // 4)

#: Satz an die Person, wenn die Dokumente das Budget sprengten.
BUDGET_SATZ: Final = ("Die Gliederungsdokumente waren zusammen zu lang für das KI-Modell und "
                      "gingen gekürzt ein (je Dokument der Anfang, zusammen etwa {zeichen} "
                      "Zeichen).")


def dokument_budget() -> int:
    """Zeichen, die alle Gliederungsdokumente einer Anfrage zusammen haben dürfen."""
    from boerdi.services.llm_models import get_provider

    anbieter = get_provider()
    fenster = KONTEXT_TOKEN.get(anbieter, KONTEXT_TOKEN_VORGABE)
    frei = fenster - antwort_token(fenster) - GRUND_TOKEN
    zeichen = ZEICHEN_JE_TOKEN.get(anbieter, ZEICHEN_JE_TOKEN_VORGABE)
    return int(frei * zeichen / (1 + LISTE_ANTEIL))


def ins_budget(teile: list[tuple[str, str]], budget: int) -> list[tuple[str, str]] | None:
    """Die Texte gleichmäßig auf ``budget`` Zeichen gekürzt (kurze geben ihren Rest an die
    langen ab) — ``None``, wenn sie schon passen."""
    if sum(len(t) for _, t in teile) <= budget:
        return None
    laenge = [0] * len(teile)
    rest = budget
    for n, i in enumerate(sorted(range(len(teile)), key=lambda i: len(teile[i][1]))):
        laenge[i] = min(len(teile[i][1]), rest // (len(teile) - n))
        rest -= laenge[i]
    return [(name, text[:laenge[i]]) for i, (name, text) in enumerate(teile)]


# --- Dokument -----------------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class DokumentText:
    """Was vom Dokument an das Modell geht: ``markdown`` (ganz oder nur Überschriften), ``weg``
    (``ganz`` | ``gliederung``, für die Rückkontrolle ``gelesen``) — oder ``grund`` (``abgewiesen``,
    ``pruefung_fehlt``). ``einzeln`` (TV-4b): die Dokumente eines vereinten Stands je für sich —
    ``anfrage_quellen.gliederungsteile`` macht daraus dieselben Texte, die hier geprüft wurden.
    ``hinweis`` (TV-8): ein Satz an die Person (gekürzt, nur Überschriften nach Fristablauf)."""

    markdown: str = ""
    name: str = ""
    weg: str = "ganz"
    grund: str | None = None
    einzeln: tuple[tuple[str, str], ...] = ()
    hinweis: str = ""

    def als_eingabe(self) -> SimpleNamespace:
        """Für ``anfrage_bau.Eingaben.dokument`` (gelesen werden ``markdown``, ``name`` und
        ``einzeln``)."""
        return SimpleNamespace(markdown=self.markdown, name=self.name, einzeln=self.einzeln)

    def prueftext(self) -> str:
        """Genau was davon hinausgeht (``anfrage_bau``), als ein Text für die Moderation."""
        teile = anfrage_quellen.gliederungsteile(self.als_eingabe())[0]
        return anfrage_quellen.dokument_prueftext(teile)


#: TV-8 (Review 1, MINOR 6): nach Ablauf der Frist gehen auch im Modus ``closed`` die geprüften
#: Überschriften.
NUR_UEBERSCHRIFTEN: Final = ("Das Dokument ließ sich in der Zeit nicht ganz prüfen; der Entwurf "
                             "folgt nur seinen Überschriften.")
#: TV-8 (Backend-Review 2, B5): ohne Urteil der Prüfung (Modus ``open``) ebenso nur die
#: Überschriften — bisher ohne Satz an die Person.
NUR_UEBERSCHRIFTEN_OHNE_URTEIL: Final = ("Das Dokument ließ sich nicht ganz prüfen; der Entwurf "
                                         "folgt nur seinen Überschriften.")


def ueberschriften(dokument: Any) -> str:
    """Weg „gliederung“: nur die Überschriften des Dokuments als Markdown (ohne Abschnittstexte)."""
    zeilen = [f"{'#' * max(1, min(int(getattr(a, 'ebene', 1) or 1), 6))} "
              f"{' '.join(str(getattr(a, 'titel', '') or '').split())}"
              for a in getattr(dokument, "abschnitte", None) or []]
    return "\n".join(z for z in zeilen if z.strip("# "))


async def dokument_text(dokument: Any, pruefen: Pruefen, ganz_pruefen: Pruefen,
                        uebersicht: Callable[[Any], str] | None = None,
                        frist_ende: float | None = None) -> DokumentText:
    """NV-8: das Dokument vor dem Modell moderiert. TV-4b (Nutzer 15.12., Abweichung vom
    Generator): GENAU die Texte, die an das Modell gehen
    (``anfrage_quellen.gliederungsteile``: bis zu drei Dokumente, je bis 300 000 Zeichen), werden
    ganz in Stücken geprüft (``ganz_pruefen``) —
    früher nur bis 100 000 Zeichen, darüber nur die Überschriften. Läuft die Frist ab oder fehlt
    im Modus ``open`` ein Urteil (``OHNE_URTEIL``), gehen nur die Überschriften — auch sie
    geprüft, nie der ganze Text ungeprüft (wie bisher der Weg „gliederung“). Ein ``ungeprueft``-er
    Text (Volltext aus WLO, TG-3d) zeigt vorher seine Übersicht (``uebersicht``). ``frist_ende``
    (Zeit der Schleife): die Überschriften sind spätestens :data:`UEBERSCHRIFTEN_REST_S` davor
    geprüft — sonst ``pruefung_fehlt`` im Modus ``closed``, im Modus ``open`` gehen sie (wie
    jeder kurze Text ohne Urteil, ``_ebene_eins_pruefen``)."""
    name = str(getattr(dokument, "name", "") or "")
    if getattr(dokument, "ungeprueft", False) and uebersicht is not None:
        if grund := await pruefen(uebersicht(dokument)):
            return DokumentText(name=name, grund=grund)
    markdown = str(getattr(dokument, "markdown", "") or "")
    einzeln = tuple(getattr(dokument, "einzeln", None) or ())
    hinweis = ""
    teile, saetze = anfrage_quellen.gliederungsteile(dokument)
    if (gekuerzt := ins_budget(teile, dokument_budget())) is not None:
        # TV-8 (Review 1, MINOR 6): grob gegen das Kontextfenster des Modells — gekürzt VOR der
        # Moderation, damit geprüft bleibt, was hinausgeht
        einzeln = tuple(gekuerzt)
        hinweis = " ".join([*saetze, BUDGET_SATZ.format(
            zeichen=f"{sum(len(t) for _, t in gekuerzt):,}".replace(",", "."))])
    ganz = DokumentText(markdown, name, "ganz", einzeln=einzeln, hinweis=hinweis)
    grund = await ganz_pruefen(ganz.prueftext())
    if grund is None:
        return ganz
    if grund not in (dienst_ganztext.OHNE_URTEIL, dienst_ganztext.FRIST_ABGELAUFEN):
        return DokumentText(name=name, grund=grund)
    nur = ueberschriften(dokument)
    if not nur.strip():
        # ohne Überschriften gäbe es nur den ungeprüften Text — er geht nie hinaus
        return DokumentText(name=name, grund="pruefung_fehlt")
    gliederung = DokumentText(nur, name, "gliederung", hinweis=NUR_UEBERSCHRIFTEN
                              if grund == dienst_ganztext.FRIST_ABGELAUFEN
                              else NUR_UEBERSCHRIFTEN_OHNE_URTEIL)
    if grund := await in_frist(text_pruefen(gliederung.prueftext(), pruefen, None), frist_ende):
        return DokumentText(name=name, grund=grund)
    return gliederung


async def in_frist(pruefung: Awaitable[str | None], frist_ende: float | None) -> str | None:
    """Eine kurze Prüfung bis :data:`UEBERSCHRIFTEN_REST_S` vor ``frist_ende`` — danach wie ohne
    Urteil: ``closed`` → ``pruefung_fehlt``, ``open`` → weiter (``None``)."""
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
    """Die Eingänge für ``anfrage_bau.Eingaben`` (``metadaten``, ``struktur``, ``ablage``), das
    Dokument zum Ergänzen (``ergaenzen``) und ein Satz an den Text des Ergebnisses
    (``hinweis``)."""

    metadaten: Any = None
    struktur: Any = None
    ablage: Any = None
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
    return text, f"Hinweis für die Person: {text.hinweis}" if text.hinweis else ""


async def _material_gepruefte(teil: dict[str, Any], pruefen: Pruefen, ganz_pruefen: Pruefen,
                              weg: list[tuple[str, str]]) -> dict[str, Any] | None:
    """Der Teil ``metadaten`` neben einem Dokument oder einer Vorlage, geprüft — die Materialien
    und (Volltext-Regel, 22.11.) die Angaben der Gliederungsdateien (``rolle: struktur``, gehen an
    das Strukturdokument, ``anfrage_bau``) je für sich: was abgewiesen wird, fällt allein weg
    (Review-Runde 2, MINOR 6), mit seinem Namen und Grund in ``weg``."""
    from boerdi.ui_module.rollen import STRUKTUR

    eintraege = [e for e in teil.get("inhalte") or [] if isinstance(e, dict)]
    angaben = [e for e in eintraege if e.get("rolle") == STRUKTUR]
    stand = metadaten.als_dokument(teil)
    mats_grund = await text_pruefen(stand.markdown, pruefen, ganz_pruefen) if stand else None
    # TV-8 (Review 1, MAJOR 1): derselbe Text, den ``anfrage_bau`` an das Strukturdokument hängt
    text = anfrage_quellen.angaben_prueftext({"inhalte": angaben})
    angaben_grund = await text_pruefen(text, pruefen, ganz_pruefen) if text else None
    mats_ok, angaben_ok = not mats_grund, not angaben_grund
    if not mats_ok:
        weg.append((_ZUSATZ_NAMEN["materialien"], mats_grund))
    if not angaben_ok:
        weg.append((_ZUSATZ_NAMEN["angaben"], angaben_grund))
    if mats_ok and angaben_ok:
        return teil
    bleibt = [e for e in eintraege if (angaben_ok if e.get("rolle") == STRUKTUR else mats_ok)]
    return {**teil, "inhalte": bleibt} if bleibt else None


async def _gepruefter_baum(teile: Any, struktur: dict[str, Any]) -> dict[str, Any]:
    """Review-Runde 1, Befund 5 / Review-Runde 2, MINOR 12: der in ``ordner_pruefen`` geprüfte
    (und vielleicht bearbeitete) Ordner-Entwurf dieser Auswahl (``quelle: ordner``,
    ``quelle_block``) geht vor dem rohen Ordnerbaum — TV-4: als Baum in der Form von ``struktur``
    (Punkte = Ordner, ``inhalte`` = Dateien mit ihrer Nummer), damit ``anfrage_bau`` daraus
    ``folders`` bzw. Pfade macht. TV-3: der Entwurf ist ein Baum v2."""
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
    weg: list[tuple[str, str]] = []
    if ordnerbaum is not None and (text := ordner_text(ordnerbaum)) and (
            grund := await text_pruefen(text, pruefen, ganz_pruefen)):
        weg.append((_ZUSATZ_NAMEN["ordner"], grund))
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
    # Review-Runde 2 (MINOR 6): ein abgewiesener Zusatz fällt allein weg — TV-8 (Backend-Review
    # 2, B7): einer, der sich nicht (rechtzeitig) prüfen ließ, ebenso, mit eigenem Satz
    saetze.extend(_zusatz_satz([n for n, g in weg if g == "abgewiesen"], ABGEWIESEN_GRUND))
    saetze.extend(_zusatz_satz([n for n, g in weg if g != "abgewiesen"], UNGEPRUEFT_GRUND))
    # TV-4b (Nutzer 15.12., Abweichung vom Generator): Materialien nur mit Metadaten — die lokal
    # gewandelten Texte (Volltext-Regel 22.11.) werden nicht mehr gelesen
    return Quellen(metadaten=material, struktur=ordnerbaum, ablage=ablage,
                   ergaenzen=ergaenzen, hinweis="\n".join(s for s in saetze if s))
