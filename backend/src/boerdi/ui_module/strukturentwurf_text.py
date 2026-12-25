"""Texte des Strukturentwurfs (Paket U2, Plan 2026-11-04 T-9).

- :func:`textfassung` — eingerückte Markdown-Liste für Widgets, die das Modul nicht kennen.
- :func:`kompakt` — Titel und Einrückung, gedeckelt: so sieht die KI einen mitgeschickten
  Entwurf im Folgezug (anders als der Bestand darf der Entwurf zur KI — er stammt von ihr bzw.
  von der Person).
- :func:`quittung` — das kurze Werkzeug-Ergebnis an die KI im Zug, der den Entwurf zeigt.

Plan 2026-11-16, TG-3f: hängen an einem Punkt Inhalte (Dateien seines Ordners), nennt die
Kompaktfassung nur ihre Zahl („(3 Dateien)“) — nie Namen; die stehen im Teil ``draft``.

TV-3 (Plan 2026-12-15): die Daten sind ein Baum v2; gelesen wird über ``themenbaum_v2.baum``.

Rein und ohne I/O.
"""

from __future__ import annotations

from typing import Any, Final

from boerdi.themenbaum_v2 import baum as b

#: Zeichen der Kompaktfassung (≈ 1500 Token): reicht für ~250 kurze Titel.
KOMPAKT_ZEICHEN: Final = 6000
#: So viele Fächer, Stufen und Zielgruppen nennt die Kopfzeile je Feld — mehr nähme den Punkten den
#: Platz (bis zu 250 Werte je Feld sind erlaubt).
KOPF_WERTE: Final = 20
_KOPF: Final = {"ki": "Entwurf (KI)", "wlo": "Entwurf (aus edu-sharing)",
                 "ordner": "Entwurf (aus Ordnern)", "dokument": "Entwurf (aus Dokument)"}


def _baum(daten: Any) -> dict[str, Any]:
    return b.lesen(daten) or {"collection": []}


def kopf(daten: dict[str, Any]) -> str:
    """„Entwurf (KI): Titel“ — nie wie Bestand (T-2)."""
    baum = _baum(daten)
    return f"{_KOPF.get(b.quelle(baum), _KOPF['ki'])}: {b.titel(baum)}"


def textfassung(daten: dict[str, Any]) -> str:
    baum = _baum(daten)
    zeilen = [f"**{kopf(baum)}**", ""]
    for p in b.punkte(baum):
        beschreibung = f" — {p.beschreibung}" if p.beschreibung else ""
        zeilen.append(f"{'  ' * (p.ebene - 1)}- {p.titel}{beschreibung}")
    return "\n".join(zeilen)


def _werte(alle: list[str]) -> list[str]:
    rest = len(alle) - KOPF_WERTE
    return alle[:KOPF_WERTE] + ([f"… und {rest} weitere"] if rest > 0 else [])


def _zeilen(baum: dict[str, Any]) -> list[tuple[str | None, str]]:
    # MS-E1: Fächer, Stufen und Zielgruppen
    angaben = [a for feld in b.PROPERTY for a in _werte(b.angaben(baum, feld))]
    zeilen: list[tuple[str | None, str]] = [
        (None, f"{b.titel(baum)}{' (' + ', '.join(angaben) + ')' if angaben else ''}")]
    for p in b.punkte(baum):
        zeilen.append((p.key, f"{'  ' * (p.ebene - 1)}- {p.titel}{_dateien(p)}"))
    return zeilen


def _dateien(p: b.Punkt) -> str:
    """TG-3f: die Zahl der Inhalte am Punkt — nie ihre Namen."""
    if not (n := len(p.verweise)):
        return ""
    return f" ({n} {'Datei' if n == 1 else 'Dateien'})"


def _sichtbar(daten: dict[str, Any], deckel: int) -> tuple[list[tuple[str | None, str]], bool]:
    """Die Zeilen, die in den Deckel passen (Umbrüche und das „…“ zählen mit), und ob gekürzt."""
    zeilen = _zeilen(_baum(daten))
    if len("\n".join(z for _, z in zeilen)) <= deckel:
        return zeilen, False
    behalten: list[tuple[str | None, str]] = []
    laenge = -1
    for zeile in zeilen:
        if laenge + 1 + len(zeile[1]) > deckel - 2:
            break
        behalten.append(zeile)
        laenge += 1 + len(zeile[1])
    return behalten or zeilen[:1], True


def kompakt(daten: dict[str, Any], deckel: int = KOMPAKT_ZEICHEN) -> str:
    """Titel des Entwurfs und eine Zeile je Knoten (eingerückt); am Deckel endet sie mit „…“."""
    zeilen, gekuerzt = _sichtbar(daten, deckel)
    text = "\n".join(z for _, z in zeilen)
    return f"{text}\n…" if gekuerzt else text


def sichtbare_ids(daten: dict[str, Any], deckel: int = KOMPAKT_ZEICHEN) -> set[str]:
    """Die Punkte, die in der Kompaktfassung stehen — nur sie sah die KI (und die Prüfung)
    (Gegenreview U2, Befund 3)."""
    return {kennung for kennung, _ in _sichtbar(daten, deckel)[0] if kennung}


def quittung(daten: dict[str, Any]) -> str:
    baum = _baum(daten)
    oben = b.oben(baum)
    titel = "; ".join(p.titel for p in oben)
    # Paket N3: nur die Zahl, nie Namen (wie ``_dateien``)
    rest = len(baum.get("unassigned") or [])
    rest_satz = (f" {rest} {'Inhalt' if rest == 1 else 'Inhalte'} keinem Knoten "
                 "zugeordnet (die Person sieht sie im Entwurf)." if rest else "")
    return (f"OK: Der Entwurf „{b.titel(baum)}“ steht unter deiner Antwort als "
            f"bearbeitbare Gliederung ({len(oben)} Themen oben, {b.anzahl(baum)} Knoten). "
            f"Erste Ebene: {titel}.{rest_satz} Die Person bearbeitet ihn dort und übernimmt ihn "
            "oder schreibt dir; dann bekommst du ihren Stand. Dein Zug endet hier — rufe kein "
            "weiteres Werkzeug.")
