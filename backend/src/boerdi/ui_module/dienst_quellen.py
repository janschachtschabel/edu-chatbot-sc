"""Die weiteren Quellen des Dienstes ``strukturentwurf`` (Plan 2026-11-21, E3 und E8) — aus
``ui_module/dienst`` gelöst, das schon ~300 Zeilen hat.

Gelesen wird nur aus den Teilen des Vorgangs, nie aus Argumenten der KI; was die KI steuert, ist
höchstens ``ordnung`` — und das setzt ein Ablauf über ``agent.feste_argumente``:

- ``aus_dokument`` + ``ordnung: beides``: der Umriss der Ordner und eine Übersicht der Materialien
  DERSELBEN Auswahl (``block_id``) gehen an Ebene 1;
- ``aus_inhalten``: trägt die Auswahl Unterordner, geht ihr Umriss als Hinweis mit;
- ``vorlage`` + ``ordnung: ordner``: trägt die Auswahl eine gelesene Gliederung, ergänzt sie die
  Vorlage; die Materialien der Auswahl gehen an die Vertiefung (Review-Runde 1, Befund 2);
- danach (E3): nach ``aus_dokument`` die Zuordnung der Materialien.

Jede neue Quelle geht vorher durch die Prüfung der Ebene 1 (``pruefen``, wie bei
``aus_inhalten``).
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from boerdi.services import strukturentwurf_quellen as quellen
from boerdi.services import strukturentwurf_zuordnung as zuordnung
from boerdi.services.ablauf import metadaten
from boerdi.services.ablauf.vergleich import zahl
from boerdi.services.dokumente import strukturdokument_teil as sd
from boerdi.services.teil_verweise import stelle

if TYPE_CHECKING:
    from boerdi.services.dokumente.stand import DokumentStand
    from boerdi.ui_module.aufruf import Umgebung

Pruefen = Callable[[str], Awaitable[str | None]]
logger = logging.getLogger(__name__)


def _gebunden(teil: Any, struktur: Any) -> bool:
    block = teil.get("block_id") if isinstance(teil, dict) else None
    return (isinstance(block, str) and bool(block) and isinstance(struktur, dict)
            and struktur.get("block_id") == block)


#: Review-Runde 2 (NIT 16): die Gliederung kam nur mit ihrem Namen.
NUR_NAME: Final = ("Hinweis für die Person: Die Gliederung kam nur mit ihrem Namen und ging nicht "
                   "ein; lass sie hier im Chat lesen, wenn sie den Entwurf ergänzen soll.")
_ZUSATZ_NAMEN: Final = {"ordner": "Deine Ordner", "materialien": "Deine Materialien",
                         "angaben": "Die Angaben deiner Gliederung"}
#: Volltext-Regel (22.11.): lokal gewandelte Texte von Inhalten zusammen höchstens so viele Zeichen
#: (ein Teil von ``strukturentwurf_dokument.GANZTEXT_ZEICHEN``), je Datei anteilig, höchstens …
INHALTE_TEXT_ZEICHEN: Final = 40_000
INHALT_TEXT_HOECHSTENS: Final = 8_000
INHALT_TEXT_MINDESTENS: Final = 1_000
#: Review-Runde 3 (Beobachtung): Ebene 1 trägt zusammen höchstens so viel Text — der ganze Text
#: der Gliederung (bis ``GANZTEXT_ZEICHEN``) geht vor, die Materialtexte nehmen den Rest.
EBENE1_ZEICHEN: Final = 120_000
#: Review 4 (MINOR 4): Materialtexte nur, wenn nach der Prüfung des ganzen Texts der Gliederung
#: noch so viel Zeit bis zum Fristende bleibt (Prüfung in Stücken und Ebene 1).
TEXTE_REST_S: Final = 35.0
TEXTE_ZEIT: Final = ("Hinweis für die Person: Für die Texte deiner Materialien reichte die Zeit "
                     "nicht; es gelten ihre Kurzangaben.")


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
#: Review-Runde 1, Befund 4: die Gliederung ging beim Ergänzen nicht durch die Prüfung — der
#: Entwurf bleibt die Vorlage.
OHNE_ERGAENZEN: Final = ("Hinweis für die Person: Die Gliederung ging nicht in den Entwurf "
                         "ein (die Prüfung ließ sie nicht zu); er bleibt bei deinen Ordnern.")


@dataclass(frozen=True, slots=True)
class Quellen:
    """``zusatz``: die Zusätze für Ebene 1 bzw. die Vertiefung; ``ergaenzen``: das Dokument zum
    Ergänzen der Vorlage; ``grund``: warum es keinen Entwurf gibt (``abgewiesen``,
    ``pruefung_fehlt``); ``hinweis``: ein Satz an den Text des Ergebnisses."""

    zusatz: dict[str, str] = field(default_factory=dict)
    ergaenzen: DokumentStand | None = None
    grund: str | None = None
    hinweis: str = ""


async def _umriss(teile: Any, struktur: Any) -> str:
    """Review-Runde 1, Befund 5: der in ``ordner_pruefen`` geprüfte Ordner-Entwurf dieser Auswahl
    (``quelle: ordner``, ``quelle_block``) vor dem rohen Ordnerbaum."""
    entwurf = await teile("draft")
    if (isinstance(entwurf, dict) and entwurf.get("quelle") == "ordner"
            and isinstance(struktur, dict) and entwurf.get("quelle_block") == struktur.get(
                "block_id") and (umriss := quellen.entwurf_umriss(entwurf))):
        return umriss
    return quellen.ordner_umriss(struktur)


async def _ergaenzen(umgebung: Umgebung, teile: Any, struktur: Any, pruefen: Pruefen
                     ) -> tuple[DokumentStand | None, str]:
    """``ordnung: ordner``: das Dokument zum Ergänzen — nur mit einer gelesenen Gliederung dieser
    Auswahl (verwirft die Person sie, „Ohne Gliederung weiter, mit meinen Ordnern“, gibt es
    keins). Ohne Text der Satz dazu (Befund 3), abgewiesen ohne Ergänzung (Befund 4); kam sie nur
    mit Namen, ein Satz dazu (Review-Runde 2, NIT 16)."""
    from boerdi.services.dokumente.stand import DokumentStand, OhneVolltext
    from boerdi.services.strukturentwurf_dokument import uebersicht_und_anfang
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
    if await pruefen("\n".join(uebersicht_und_anfang(dokument))):
        return None, OHNE_ERGAENZEN
    return dokument, ""


async def _gepruefte(zusatz: dict[str, str], pruefen: Pruefen) -> tuple[dict[str, str], str]:
    """Review-Runde 2 (MINOR 6): jeder Zusatz für sich geprüft — ein abgewiesener (oder ohne
    Urteil) fällt weg, der Entwurf bleibt (nur die Gliederung selbst ist hart)."""
    aus: dict[str, str] = {}
    weg: list[str] = []
    for name, text in zusatz.items():
        if not text:
            continue
        if await pruefen(text):
            weg.append(_ZUSATZ_NAMEN[name])
        else:
            aus[name] = text
    satz = (f"Hinweis für die Person: {' und '.join(weg)} gingen nicht in den Entwurf ein (die "
            "Prüfung ließ sie nicht zu).") if weg else ""
    return aus, satz


async def _lokale_texte(umgebung: Umgebung, teil: Any, ganz_pruefen: Pruefen, *,
                        platz: int = INHALTE_TEXT_ZEICHEN, ohne_gliederung: bool = False,
                        frist_ende: float | None = None) -> tuple[str, str]:
    """Volltext-Regel (22.11.): hier im Chat gelesene Inhalte bringen ihren lokal gewandelten Text
    — nur die Sitzungsdokumente, deren ``upload_id`` im Teil ``metadaten`` dieser Auswahl steht
    (``quelle: chatbot``; ein Inhalt aus WLO trägt keine und bekommt nie Text), zusammen
    gedeckelt, je Datei anteilig; was nicht passt, bleibt bei den Kurzangaben (mit Satz). Geprüft
    wie der ganze Text einer Gliederung (``ganz_pruefen``: in Stücken, mit Frist). ``platz``:
    was Ebene 1 neben der Gliederung noch trägt; ``ohne_gliederung``: ``beides``-Dateien gehen
    schon als Gliederung ein (MINOR 5)."""
    from boerdi.ui_module.rollen import ist_gliederung

    if umgebung.inhalt_texte is None or not isinstance(teil, dict) or teil.get("quelle") != (
            "chatbot"):
        return "", ""
    eintraege = [e for e in metadaten.materialien(teil) or []
                 if e.get("lesbar") and isinstance(e.get("upload_id"), str)
                 and not (ohne_gliederung and ist_gliederung(e.get("rolle")))]
    if not eintraege:
        return "", ""
    if frist_ende is not None:
        import asyncio

        if asyncio.get_running_loop().time() > frist_ende - TEXTE_REST_S:
            return "", TEXTE_ZEIT
    texte = await umgebung.inhalt_texte([e["upload_id"] for e in eintraege])
    budget = max(0, min(INHALTE_TEXT_ZEICHEN, platz))
    je = max(INHALT_TEXT_MINDESTENS, min(INHALT_TEXT_HOECHSTENS, budget // len(eintraege)))
    stuecke: list[str] = []
    rest, gekuerzt = budget, 0
    for e in eintraege:
        if not (text := " ".join(str(texte.get(e["upload_id"]) or "").split())):
            continue
        kopf = f"### {' '.join(str(e.get('titel') or '').split())[:200]}\n"
        # NIT 9: Überschrift und Abstand zählen mit
        frei = rest - len(kopf) - 2
        stueck = text[:min(je, frei)] if frei >= INHALT_TEXT_MINDESTENS else ""
        gekuerzt += len(stueck) < len(text)
        if stueck:
            stuecke.append(kopf + stueck)
            rest -= len(kopf) + len(stueck) + 2
    gesamt = "\n\n".join(stuecke)
    # Durchtest 22.11. (B-6): nur Zahlen, nie Inhalte
    logger.info("Strukturentwurf: %d lokale Texte, %d Zeichen an Ebene 1 (Budget %d)",
                len(stuecke), len(gesamt), budget)
    if gesamt and (grund := await ganz_pruefen(gesamt)):
        return "", texte_weg(grund)
    return gesamt, kuerzungssatz(gekuerzt) if gekuerzt else ""


async def vorbereiten(args: dict[str, Any], umgebung: Umgebung, pruefen: Pruefen,
                      ganz_pruefen: Pruefen | None = None,
                      platz: int = INHALTE_TEXT_ZEICHEN,
                      frist_ende: float | None = None) -> Quellen:
    """Die weiteren Quellen aus den Teilen derselben Auswahl, geprüft (:class:`Quellen`).
    ``ganz_pruefen``: die Prüfung langer Texte (``dienst_ganztext.in_frist``)."""
    teile = umgebung.teile
    # nur lesen, was gebraucht wird: ein Entwurf ohne diese Quellen liest keinen Teil mehr als
    # bisher (``test_ui_strukturentwurf_aufruf``)
    ordnung = args.get("ordnung")
    if teile is None or (ordnung not in ("beides", "ordner")
                         and args.get("aus_inhalten") is not True
                         and args.get("aus_dokument") is not True):
        return Quellen()
    struktur = await teile("struktur")
    zusatz: dict[str, str] = {}
    ergaenzen, hinweis = None, ""
    beides = args.get("aus_dokument") is True and ordnung == "beides"
    ordner = args.get("vorlage") is True and ordnung == "ordner"
    if beides or args.get("aus_inhalten") is True:
        # Befund 5, Review-Runde 2 (MINOR 12): der geprüfte Ordner-Entwurf vor dem rohen Baum
        zusatz["ordner"] = await _umriss(teile, struktur)
    if beides or ordner:
        # Befund 2: auch beim Übernehmen der Ordner die Materialien derselben Auswahl — nur ihre
        # Metadaten, als Daten (Ebene 1 bzw. die Vertiefung)
        if _gebunden(teil := await teile(metadaten.TEIL), struktur):
            zusatz["materialien"] = quellen.material_uebersicht(teil)
    if ordner:
        ergaenzen, hinweis = await _ergaenzen(umgebung, teile, struktur, pruefen)
    gebunden = None
    if (args.get("aus_dokument") is True or ordner) and _gebunden(
            gebunden := await teile(metadaten.TEIL), struktur):
        # Volltext-Regel (22.11.): zur Gliederung (Volltext) ihre Metadaten, falls gebildet —
        # auch beim Ergänzen (Review-Runde 3, MINOR 4); ``beides`` nicht doppelt (MAJOR 2)
        zusatz["angaben"] = quellen.gliederung_angaben(gebunden, ohne_beides=beides)
    zusatz, weg = await _gepruefte(zusatz, pruefen)
    texte_satz = ""
    if ((args.get("aus_dokument") is True or args.get("aus_inhalten") is True)
            and ganz_pruefen is not None):
        # Review-Runde 3 (Beobachtung): auch im reinen Dokument-Weg, im gemeinsamen Budget
        teil = gebunden if gebunden is not None else await teile(metadaten.TEIL)
        if _gebunden(teil, struktur):
            # Review 4 (MINOR 4): auch Umriss, Übersicht und Angaben brauchen Platz an Ebene 1
            text, texte_satz = await _lokale_texte(
                umgebung, teil, ganz_pruefen,
                platz=platz - sum(len(v) for v in zusatz.values()),
                ohne_gliederung=args.get("aus_dokument") is True, frist_ende=frist_ende)
            if text:
                zusatz["texte"] = text
    return Quellen(zusatz, ergaenzen, None,
                   "\n".join(s for s in (hinweis, weg, texte_satz) if s))


async def nachher(daten: dict[str, Any] | None, args: dict[str, Any], umgebung: Umgebung, *,
                  einbetten: Any, frist_ende: float) -> dict[str, Any] | None:
    """Die Zuordnung nach dem Entwurf (aus ``dienst._strukturentwurf`` gelöst, Review-Runde 2,
    NIT 13): nach ``aus_inhalten`` die Materialien an die Punkte (Paket N3, ``abschnitte`` des
    Modells, nachgezogen per Einbettung; die Quelle wird ``ki``), nach ``aus_dokument`` die
    Materialien derselben Auswahl (Plan 2026-11-21, E3; die Quelle bleibt ``dokument``)."""
    if daten is None:
        return None
    if args.get("aus_inhalten") is True:
        from boerdi.services.strukturentwurf_platzhalter import platzhalter_thema

        # Plan 2026-11-16, Durchtest TG-7 (NIT): die Materialien der Person sind kein Dokument mit
        # Gliederung — die Struktur ordnet die KI (das Format kennt ki, wlo, ordner, dokument)
        daten = {**daten, "quelle": "ki"}
        if platzhalter_thema(daten.get("thema")) and str(daten.get("titel") or "").strip():
            # Durchtest r2-1 (live wieder am 19.11.): die KI nennt als Thema „Themen aus den
            # bereitgestellten Dateien“ — der Titel des Entwurfs trägt das Sachgebiet
            daten["thema"] = str(daten["titel"])[:200]
        teil = await umgebung.teile(metadaten.TEIL) if umgebung.teile is not None else None
        return (await zuordnung.zuordnen(
            daten, teil, einbetten=einbetten,
            node_ids=await zuordnung.node_ids_der_auswahl(teil, umgebung.teile),
            frist_ende=frist_ende)).daten
    if args.get("aus_dokument") is not True:
        return daten
    return await zuordnung.zum_dokument(daten, umgebung.teile, einbetten=einbetten,
                                        frist_ende=frist_ende)
