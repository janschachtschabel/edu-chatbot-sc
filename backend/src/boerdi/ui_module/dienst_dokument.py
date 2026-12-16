"""Angaben eines Dokuments für den Dienst des Strukturentwurfs (TV-6, Plan 2026-12-15).

Aus dem alten Erzeugungsverfahren (``strukturentwurf_dokument``, ``strukturentwurf_quellen``)
blieben zwei Helfer, die der Weg v2 (``ui_module/dienst``, ``dienst_quellen``) weiter braucht:

- :func:`uebersicht_und_anfang` — Gliederung und Anfang eines ungeprüften Texts (Volltext aus WLO,
  TG-3d): sie gehen vor dem Entwurf durch die Moderation;
- :func:`gelesen` — die Rückkontrolle für die Person (Plan 2026-11-19, A6, E7): je Dokument Name,
  Zeichen, Weg, Anfang und Abschnittstitel. Nur Anzeige, die KI sieht sie nie.

TV-8 (Review 1, MAJOR 1): ``gliederung_angaben`` (der Moderationstext der Angaben der
Gliederungsdateien) entfiel — die Moderation prüft jetzt genau, was hinausgeht
(``themenbaum_v2.anfrage_quellen.angaben_prueftext``).

Rein und ohne I/O.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from boerdi.domain.dokument_gliederung import PRAEFIX_TRENNER, dokument_von, uebersicht

if TYPE_CHECKING:
    from boerdi.services.dokumente.stand import DokumentStand

#: Gliederung und Anfang eines ungeprüften Texts (wie früher an Ebene 1).
DOKUMENT_GLIEDERUNG: Final = 8000
DOKUMENT_ANFANG: Final = 1500
#: Die Rückkontrolle ``gelesen`` — je Dokument so viel Anfang und so viele Abschnittstitel,
#: höchstens so viele Dokumente (ein Vorgang kann bis zu 35 Strukturdokumente tragen).
GELESEN_ANFANG: Final = 2000
GELESEN_ABSCHNITTE: Final = 30
GELESEN_DOKUMENTE: Final = 10


def _mehrere(dokument: Any) -> bool:
    return int(getattr(dokument, "dokumente", 1) or 1) > 1


def _aus_inhalten(dokument: Any) -> bool:
    from boerdi.services.ablauf.metadaten import DOKUMENT_FORMAT

    return getattr(dokument, "format", None) == DOKUMENT_FORMAT


def uebersicht_und_anfang(dokument: DokumentStand) -> tuple[str, str]:
    """Gliederung (gedeckelt) und Anfang eines Dokuments. TG-3e: bei mehreren eine Ebene tiefer
    sichtbar (jedes Dokument ist eine Ebene), der Anfang je Dokument ein Stück."""
    gliederung, _ = uebersicht(dokument.abschnitte, DOKUMENT_GLIEDERUNG,
                               bis_ebene=4 if _mehrere(dokument) else 3)
    anfang = getattr(dokument, "anfang", None)
    return gliederung, (anfang if anfang is not None else dokument.markdown)[:DOKUMENT_ANFANG]


def kopfzeilen(abschnitte: Any) -> str:
    """Nur die Überschriften als Markdown (ohne Abschnittstexte) — der Weg „gliederung“."""
    zeilen = [f"{'#' * max(1, min(int(getattr(a, 'ebene', 1) or 1), 6))} "
              f"{' '.join(str(getattr(a, 'titel', '') or '').split())}"
              for a in abschnitte or []]
    return "\n".join(z for z in zeilen if z.strip("# "))


def _eintrag(name: str, text: str, abschnitte: list[Any], weg: str,
             gesendet: str | None = None) -> dict[str, Any]:
    """TV-8 (Backend-Review 2, B8): Zeichen und Anfang dessen, was hinausging — ``gesendet``
    (kürzer als der Text: Weg ``gekuerzt``), beim Weg „gliederung“ nur die Überschriften."""
    if weg == "gliederung":
        text = kopfzeilen(abschnitte)
    elif gesendet is not None and len(gesendet) < len(text):
        text, weg = gesendet, "gekuerzt"
    return {"name": " ".join(name.split())[:200] or "Dokument", "zeichen": len(text), "weg": weg,
            "anfang": text[:GELESEN_ANFANG],
            "abschnitte": [a.titel for a in abschnitte][:GELESEN_ABSCHNITTE]}


def gelesen(dokument: Any, *, ganz: bool = False,
            gesendet: list[tuple[str, str]] | None = None) -> list[dict[str, Any]]:
    """Die Rückkontrolle für die Person — je Dokument Name, Zeichen, Weg (``ganz``: der ganze Text
    ging an das Modell, sonst ``gliederung``), Anfang des gelesenen Texts und Abschnittstitel. Nur
    Anzeige: die KI sieht es nie (``x-nur-system`` im Manifest). Bei mehreren Dokumenten aus dem
    vereinten Stand zurückgewonnen (``zusammenfuehren``: je Dokument ein Abschnitt ``dN`` mit
    Kopfzeile ``# Name``). Die Materialien der Person tragen nichts. TV-8 (Backend-Review 2, B8):
    ``gesendet`` (``anfrage_quellen.gliederungsteile``, Weg ``ganz``) — nur die Dokumente, die
    hinausgingen, je mit den gesendeten Zeichen (gekürzt: Weg ``gekuerzt``)."""
    if dokument is None or _aus_inhalten(dokument):
        return []
    weg = "ganz" if ganz else "gliederung"
    markdown = str(getattr(dokument, "markdown", "") or "")
    abschnitte = list(getattr(dokument, "abschnitte", None) or [])
    texte = [t for _, t in gesendet] if ganz and gesendet is not None else None
    if not _mehrere(dokument):
        if texte == []:
            return []
        return [_eintrag(str(getattr(dokument, "name", "") or ""), markdown, abschnitte, weg,
                         texte[0] if texte else None)]
    koepfe = [a for a in abschnitte if a.ebene == 1 and dokument_von(a.id) is None]
    aus = []
    for n, kopf in enumerate(koepfe[:GELESEN_DOKUMENTE]):
        if texte is not None and n >= len(texte):
            break                         # nicht hinausgegangen (höchstens drei Dokumente)
        ende = koepfe[n + 1].start - 2 if n + 1 < len(koepfe) else len(markdown)
        text = markdown[kopf.start:ende].removeprefix(f"# {kopf.titel}\n\n")
        praefix = f"{kopf.id}{PRAEFIX_TRENNER}"
        aus.append(_eintrag(kopf.titel, text, [a for a in abschnitte if a.id.startswith(praefix)],
                            weg, texte[n] if texte is not None else None))
    return aus
