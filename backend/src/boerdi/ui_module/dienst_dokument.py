"""Angaben eines Dokuments für den Dienst des Strukturentwurfs (TV-6, Plan 2026-12-15).

Aus dem alten Erzeugungsverfahren (``strukturentwurf_dokument``, ``strukturentwurf_quellen``)
blieben drei Helfer, die der Weg v2 (``ui_module/dienst``, ``dienst_quellen``) weiter braucht:

- :func:`uebersicht_und_anfang` — Gliederung und Anfang eines ungeprüften Texts (Volltext aus WLO,
  TG-3d): sie gehen vor dem Entwurf durch die Moderation;
- :func:`gelesen` — die Rückkontrolle für die Person (Plan 2026-11-19, A6, E7): je Dokument Name,
  Zeichen, Weg, Anfang und Abschnittstitel. Nur Anzeige, die KI sieht sie nie;
- :func:`gliederung_angaben` — die Metadaten der Gliederungsdateien als Text für die Moderation
  (Volltext-Regel, 22.11.).

Rein und ohne I/O.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from boerdi.domain.dokument_gliederung import PRAEFIX_TRENNER, dokument_von, uebersicht
from boerdi.ui_module import strukturentwurf as se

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
#: Die Angaben der Gliederungsdateien (Moderationstext).
ANGABEN_ZEICHEN: Final = 2000
_BESCHREIBUNG_ZEICHEN: Final = 200
_SCHLAGWORTE: Final = 8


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


def _eintrag(name: str, text: str, titel: list[str], weg: str) -> dict[str, Any]:
    return {"name": " ".join(name.split())[:200] or "Dokument", "zeichen": len(text), "weg": weg,
            "anfang": text[:GELESEN_ANFANG], "abschnitte": titel[:GELESEN_ABSCHNITTE]}


def gelesen(dokument: Any, *, ganz: bool = False) -> list[dict[str, Any]]:
    """Die Rückkontrolle für die Person — je Dokument Name, Zeichen, Weg (``ganz``: der ganze Text
    ging an das Modell, sonst ``gliederung``), Anfang des gelesenen Texts und Abschnittstitel. Nur
    Anzeige: die KI sieht es nie (``x-nur-system`` im Manifest). Bei mehreren Dokumenten aus dem
    vereinten Stand zurückgewonnen (``zusammenfuehren``: je Dokument ein Abschnitt ``dN`` mit
    Kopfzeile ``# Name``). Die Materialien der Person tragen nichts."""
    if dokument is None or _aus_inhalten(dokument):
        return []
    weg = "ganz" if ganz else "gliederung"
    markdown = str(getattr(dokument, "markdown", "") or "")
    abschnitte = list(getattr(dokument, "abschnitte", None) or [])
    if not _mehrere(dokument):
        return [_eintrag(str(getattr(dokument, "name", "") or ""), markdown,
                         [a.titel for a in abschnitte], weg)]
    koepfe = [a for a in abschnitte if a.ebene == 1 and dokument_von(a.id) is None]
    aus = []
    for n, kopf in enumerate(koepfe[:GELESEN_DOKUMENTE]):
        ende = koepfe[n + 1].start - 2 if n + 1 < len(koepfe) else len(markdown)
        text = markdown[kopf.start:ende].removeprefix(f"# {kopf.titel}\n\n")
        praefix = f"{kopf.id}{PRAEFIX_TRENNER}"
        aus.append(_eintrag(kopf.titel, text, [a.titel for a in abschnitte
                                               if a.id.startswith(praefix)], weg))
    return aus


def _zeile(wert: Any, grenze: int) -> str:
    return " ".join(str(wert or "").split())[:grenze]


def gliederung_angaben(teil: Any) -> str:
    """Volltext-Regel (22.11.): die Metadaten der Gliederungsdateien (``inhalte`` des Teils) — je
    Zeile Titel, kurze Beschreibung, Schlagworte, gedeckelt auf :data:`ANGABEN_ZEICHEN`."""
    from boerdi.ui_module.rollen import ist_gliederung

    inhalte = teil.get("inhalte") if isinstance(teil, dict) else None
    zeilen: list[str] = []
    for e in inhalte or []:
        if not (isinstance(e, dict) and ist_gliederung(e.get("rolle"))):
            continue
        if not (titel := _zeile(e.get("titel"), se.TITEL_ZEICHEN)):
            continue
        zeile = f"- {titel}"
        if beschreibung := _zeile(e.get("beschreibung"), _BESCHREIBUNG_ZEICHEN):
            zeile += f" — {beschreibung}"
        worte = [_zeile(w, 40) for w in e.get("schlagworte") or [] if isinstance(w, str)]
        if worte := [w for w in worte if w][:_SCHLAGWORTE]:
            zeile += f" (Schlagworte: {', '.join(worte)})"
        zeilen.append(zeile)
    aus: list[str] = []
    for z in zeilen:
        if sum(len(x) + 1 for x in aus) + len(z) > ANGABEN_ZEICHEN:
            break
        aus.append(z)
    return "\n".join(aus)
