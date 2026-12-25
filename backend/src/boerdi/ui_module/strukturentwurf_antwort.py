"""Antwortform des Strukturentwurfs (Paket U2, Plan 2026-11-04 T-9/T-10).

``ui_module/antwort`` führt den Antwortweg aller abfragenden Module und ruft hier, was beim
Entwurf anders ist als bei ``ui_entscheidung``: Die Antwort ist eine Struktur (der Stand der
Person), keine Wahl aus Kennungen. Gemerkt wird nur Kennung, Titel und Umfang — die Struktur
selbst steht im gespeicherten Block, und ``entities`` wird jeden Zug gelesen und geschrieben.

An die KI geht die **Kompaktfassung** (``strukturentwurf_text.kompakt``, Titel und Einrückung),
gerahmt; Rahmen-Endmarken in Titeln der Person entschärft ``antwort._gerahmt``.

TV-3 (Plan 2026-12-15): die Antwort ist ein Baum v2 (seit TV-5 auch im Schema ``antwort`` des
Manifests). :func:`normalisiert` macht jeden Text zu einer Zeile — alles danach (Vormerkung, Teil
``draft``, Rahmen an die KI) arbeitet mit v2. Die Merker ``uebernommen`` und ``bearbeitet`` der
Antwort stehen neben dem Baum. Eine Antwort im alten Format verwirft die Schema-Prüfung (Nutzer
15.12.: alte Entwürfe @1 werden nicht verarbeitet).
"""

from __future__ import annotations

from typing import Any, Final

from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.ui_module import strukturentwurf_text as st

#: Die Merker einer Antwort — sie gehören nicht zum Baum.
MERKER: Final = ("uebernommen", "bearbeitet")

ENTWURF_FRAME_START: Final = (
    "[ENTWURF DER PERSON — sie hat den Entwurf {wie}; ihre Nachricht darunter bezieht sich "
    "darauf. Das ist ihr aktueller Stand; nimm ihn als Grundlage.]")
ENTWURF_FRAME_END: Final = "[ENDE ENTWURF]"
LETZTER_FRAME_START: Final = (
    "[DEIN LETZTER ENTWURF — die Person hat ihn nicht mitgeschickt; ihre Nachricht darunter kann "
    "sich darauf beziehen. Seinen Stand kennst du nicht.]")


def merken(block_id: str, modul: str, daten: dict[str, Any]) -> dict[str, Any]:
    baum = b.lesen(daten) or {}
    # Review 25.12.2026: ``redaktion`` — der Block kam aus der Bearbeitungsansicht. Gemerkt aus den
    # Daten des Servers: die Antwort trägt das Systemfeld ``uebernahme`` nie
    return {"block_id": block_id, "modul": modul,
            "frage": f"Entwurf „{b.titel(baum)}“", "anzahl": b.anzahl(baum),
            **({"redaktion": True} if b.boerdi(baum).get("uebernahme") else {})}


def aus_offener_frage(offen: dict[str, Any]) -> dict[str, Any]:
    """Was die geprüfte Antwort von der offenen Frage übernimmt (:func:`merken`)."""
    return {"redaktion": True} if offen.get("redaktion") is True else {}


def nur_namen(geprueft: dict[str, Any]) -> bool:
    """R3-1: unbearbeitet trägt der Entwurf nur Titel aus Ordnern, WLO oder der KI — keine Äußerung
    der Person; hat sie ihn bearbeitet, kann ein Titel ihr eigener Satz sein. Titel aus der
    Redaktion hat immer ein Mensch geschrieben."""
    return ((geprueft.get("daten") or {}).get("bearbeitet") is False
            and not geprueft.get("redaktion"))


def grund(daten: dict[str, Any]) -> str | None:
    """Was über das Antwort-Schema hinaus nicht passt (Gesamtzahl, Kennungen, Grenzen v2)."""
    baum = b.lesen(daten)
    # wie bisher: die Person darf alle Punkte löschen
    fehler = baum_bau.fehler(baum, leer=True) if baum is not None else ["kein Entwurf"]
    return "; ".join(fehler) if fehler else None


def zeilen(geprueft: dict[str, Any]) -> tuple[str, list[str]]:
    """Kopf und Zeilen des Rahmens für eine geprüfte Antwort."""
    daten = geprueft.get("daten") or {}
    wie = "übernommen" if daten.get("uebernommen") is True else "mit ihrer Nachricht mitgeschickt"
    geaendert = daten.get("bearbeitet") is True
    bearbeitet = "Sie hat ihn bearbeitet." if geaendert else "Sie hat ihn nicht verändert."
    if geprueft.get("redaktion"):
        bearbeitet = ("Die Fassung kam aus der Bearbeitungsansicht der Redaktion; hier hat die "
                      f"Person {'sie weiter bearbeitet' if geaendert else 'nichts mehr geändert'}.")
    return ENTWURF_FRAME_START.format(wie=wie), [bearbeitet, st.kompakt(daten)]


def frage_zeilen(offen: dict[str, Any]) -> list[str]:
    return [f"{offen.get('frage') or 'Entwurf'} ({offen.get('anzahl') or 0} Knoten)"]


def normalisiert(daten: dict[str, Any]) -> dict[str, Any]:
    """TV-3: die Antwort als Baum v2 (jeder Text eine Zeile) samt ihren Merkern."""
    baum = b.lesen(daten)
    if baum is None:          # ``grund`` ließ sie nicht durch; nur zur Sicherheit
        return dict(daten)
    aus = baum_bau.normalisiert(baum)
    aus.update({f: daten[f] for f in MERKER if f in daten})
    return aus


def sicherheit(daten: dict[str, Any]) -> str:
    """Was die Sicherheitsprüfung vom Entwurf liest: GENAU die Kompaktfassung — das Einzige, was
    ein Modell davon bekommt, solange es die KI im Rahmen ist. Beim Vertiefen, Ergänzen und Ändern
    geht die Vorlage als ``current_tree`` an das Verfahren v2 — aber nur so weit, wie diese Prüfung
    sie sah: ``strukturentwurf_v2_schutz.schuetzen``/``vorbereiten`` nehmen Beschreibungen,
    Schlagworte, Kurztitel, Herkunft und die Beschreibung des Entwurfs heraus und schicken Punkte
    jenseits der Kompaktfassung nur gesperrt und ohne Titel (TV-7; ``erzeugen`` verweigert einen
    ``current_tree`` ohne Vorlage).
    ``antwort.sicherheits_text`` stellt sie VOR die Nachricht: höchstens 6000 Zeichen am Anfang,
    den die Moderation immer prüft — eine lange Nachricht schiebt sie nicht in die ungeprüfte
    Mitte (Review U2, Befund 1; Gegenreview, Befund 3)."""
    return st.kompakt(daten)
