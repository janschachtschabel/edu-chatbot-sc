"""Die offene Frage eines abfragenden UI-Moduls und die Antwort darauf (Paket U1-d1, Plan §14).

Ein abfragender Block (``ui_entscheidung``) beendet den Zug; die Sitzung merkt sich die Frage
(:func:`merke_frage`, ``entities["_offene_frage"]``). Der nächste Vordergrund-Zug schließt sie —
mit oder ohne Antwort. Kommt eine ``ui_antwort`` mit, prüft :func:`antwort_pruefen` sie gegen die
gemerkte Frage und das Antwort-Schema des Moduls. Nur die geprüfte Antwort geht weiter: als
gerahmter Block vor der Nachricht an die KI (:func:`antwort_block`), im Debug-Block der
Nutzernachricht (``_ui_antwort``) und daraus im Verlauf als Status des Blocks
(:func:`status_ableiten`). Kommt keine geprüfte Antwort, steht die geschlossene Frage selbst
gerahmt vor der Nachricht (:func:`frage_block`, Review U1-d1); den Freitext („Eigene Antwort“)
einer geprüften Antwort liest die Sicherheitsprüfung mit (:func:`sicherheits_text`).

Werkzeugaufrufe werden nicht gespeichert, der nächste Zug sieht nur Text — deshalb trägt der
Block Frage und Beschriftungen selbst, nicht nur Kennungen.

Rein und ohne I/O; das Schließen in der Sitzung macht ``services/ui_antwort``.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any, Final

from boerdi.api.schemas_ui import UiAntwort, UiBlock
from boerdi.ui_module import katalog
from boerdi.ui_module.antwort_formen import form
from boerdi.ui_module.rahmen import gerahmt as _gerahmt
from boerdi.ui_module.rahmen import zeile as _zeile

logger = logging.getLogger(__name__)

#: In ``session_state["entities"]``: die Frage, auf die der nächste Zug antworten darf.
OFFENE_FRAGE: Final = "_offene_frage"
#: Im Debug-Block der Nutzernachricht: die geprüfte Antwort.
DEBUG_KEY: Final = "_ui_antwort"
#: Merker an dieser Antwort: der Zug wurde abgewiesen, sie galt nie (Review 25.12.2026).
ABGEWIESEN: Final = "abgewiesen"

ANTWORT_FRAME_START: Final = (
    "[ANTWORT AUF DEINE FRAGE — die Person hat im Auswahlfeld geantwortet; ihre Nachricht "
    "darunter ist die lesbare Fassung derselben Antwort.]"
)
ANTWORT_FRAME_END: Final = "[ENDE ANTWORT]"
#: Review U1-d1, Befund 3: die Frage, wenn die Person NICHT im Auswahlfeld antwortet (getippt,
#: älteres Widget, POST-Rückfall) — sonst kennte der Folgezug weder Frage noch Möglichkeiten.
FRAGE_FRAME_START: Final = (
    "[DEINE LETZTE FRAGE — die Person hat nicht im Auswahlfeld geantwortet; ihre Nachricht "
    "darunter kann die Antwort sein.]"
)
FRAGE_FRAME_END: Final = "[ENDE FRAGE]"


def merke_frage(entities: dict[str, Any], block: UiBlock) -> None:
    """Die offene Frage eines abfragenden Blocks — nur, was die Prüfung der Antwort braucht.
    Module mit eigener Antwortform (``antwort_formen``) merken sich ihr Eigenes."""
    daten = block.daten
    if f := form(block.modul):
        entities[OFFENE_FRAGE] = f.merken(block.block_id, block.modul, daten)
        return
    entities[OFFENE_FRAGE] = {
        "block_id": block.block_id,
        "modul": block.modul,
        "frage": str(daten.get("frage") or ""),
        "optionen": [{"id": o["id"], "label": o["label"]}
                     for o in daten.get("optionen") or [] if isinstance(o, dict)],
        "mehrfach": daten.get("mehrfach") is True,
        "freitext": daten.get("freitext") is True,
    }


def _grund(offen: Any, antwort: UiAntwort) -> str | None:
    """Warum die Antwort nicht zur offenen Frage passt — ``None``, wenn sie passt."""
    if not isinstance(offen, dict) or offen.get("block_id") != antwort.block_id:
        return "keine offene Frage mit dieser Kennung"
    manifest = katalog.katalog().get(str(offen.get("modul")))
    if manifest is None or manifest.get("art") != "abfragen":
        return "Modul unbekannt"
    if fehler := katalog.antwort_fehler(manifest, antwort.daten):
        return "; ".join(fehler)
    if f := form(offen.get("modul")):
        return f.grund(antwort.daten) or (f.grund_mit_frage(antwort.daten, offen)
                                          if f.grund_mit_frage else None)
    gewaehlt = antwort.daten.get("gewaehlt") or []
    if not set(gewaehlt) <= {o.get("id") for o in offen.get("optionen") or []}:
        return "Kennung, die die Frage nicht anbot"
    if len(gewaehlt) > 1 and offen.get("mehrfach") is not True:
        return "mehrere gewählt bei Einzelwahl"
    if "freitext" in antwort.daten and offen.get("freitext") is not True:
        return "Freitext, den die Frage nicht anbot"
    # Rückmeldung 2026-11-09: „Eigene Antwort“ ist ein Punkt der Gruppe — ``gewaehlt`` darf leer
    # sein, dann trägt der Text die Antwort. Weder Wahl noch Text ist keine Antwort.
    if not gewaehlt and not _freitext(antwort.daten):
        return "weder Wahl noch eigene Antwort"
    return None


def antwort_pruefen(offen: Any, antwort: UiAntwort) -> dict[str, Any] | None:
    """Die geprüfte Antwort ``{block_id, modul, frage, daten, labels}`` — oder ``None``. Dazu, was
    die Form von der offenen Frage übernimmt (``aus_offener_frage``)."""
    # Plan 2026-11-16, TG-2: eine alte Antwortform aus einem offenen Verlauf erst anheben, dann
    # gegen das neue Schema prüfen — so geht alles Weitere nur mit der neuen Form um.
    vorher = form(offen.get("modul")) if isinstance(offen, dict) else None
    if vorher is not None and vorher.rueckwaerts is not None:
        antwort = antwort.model_copy(update={"daten": vorher.rueckwaerts(dict(antwort.daten))})
    if grund := _grund(offen, antwort):
        # Ohne Inhalt: Kennungen und Freitext sind Eingaben der Person.
        logger.info("UI-Antwort verworfen: %s", grund.split(":")[0])
        return None
    labels = {o["id"]: o["label"] for o in offen.get("optionen") or []}
    # U2 (Review, Befund 4): beim Entwurf jeder Text eine Zeile — gilt auch für die Vorlage.
    f = form(offen["modul"])
    daten = f.normalisiert(antwort.daten) if f else dict(antwort.daten)
    return {"block_id": antwort.block_id, "modul": offen["modul"], "frage": offen["frage"],
            "daten": daten,
            "labels": [labels[k] for k in antwort.daten.get("gewaehlt") or [] if k in labels],
            **(f.aus_offener_frage(offen) if f and f.aus_offener_frage else {})}


def _freitext(daten: dict[str, Any]) -> str:
    wert = daten.get("freitext")
    return wert.strip() if isinstance(wert, str) else ""


def antwort_block(geprueft: dict[str, Any]) -> str:
    """Der gerahmte Block für die KI, vor der Nachricht der Person."""
    if f := form(geprueft.get("modul")):
        kopf, zeilen = f.zeilen(geprueft)
        return _gerahmt(kopf, zeilen, f.ende_fuer(geprueft) if f.ende_fuer else f.ende)
    daten = geprueft.get("daten") or {}
    gewaehlt = [f"{_zeile(label)} ({_zeile(kennung, 40)})"
                for label, kennung in zip(geprueft.get("labels") or [],
                                          daten.get("gewaehlt") or [], strict=False)]
    zeilen = [f"Frage: „{_zeile(geprueft.get('frage'))}“",
              f"Gewählt: {'; '.join(gewaehlt) or 'keine der Möglichkeiten'}"]
    if ergaenzung := _freitext(daten):
        zeilen.append(f"Eigene Antwort der Person: {_zeile(ergaenzung, 1000)}")
    return _gerahmt(ANTWORT_FRAME_START, zeilen, ANTWORT_FRAME_END)


def frage_block(offen: dict[str, Any]) -> str:
    """Die übergangene Frage (``merke_frage``) gerahmt für die KI, vor der Nachricht der Person —
    nur, wenn keine geprüfte Antwort kam (Review U1-d1, Befund 3)."""
    if f := form(offen.get("modul")):
        return _gerahmt(f.frage_start, f.frage_zeilen(offen), f.ende)
    zeilen = [f"Frage: „{_zeile(offen.get('frage'))}“", "Möglichkeiten:"]
    zeilen += [f"{nr}. {_zeile(o.get('label'))}"
               for nr, o in enumerate(offen.get("optionen") or [], start=1) if isinstance(o, dict)]
    if offen.get("mehrfach") is True:
        zeilen.append("Mehrere Möglichkeiten waren erlaubt.")
    if offen.get("freitext") is True:
        zeilen.append("Eine eigene Antwort im Freitext war erlaubt.")
    return _gerahmt(FRAGE_FRAME_START, zeilen, FRAGE_FRAME_END)


def vorsatz(geprueft: dict[str, Any] | None, geschlossen: dict[str, Any] | None,
            letzter: str = "") -> str:
    """Der Block vor der Nachricht des Folgezugs: die geprüfte Antwort, sonst die geschlossene
    Frage — oder nichts. Derselbe in beiden Maschinen (Agent-Zug, Muster-Weg seit U1-d2).

    ``letzter`` (drittes Review U2, Befund 2): der Rahmen des gemerkten Entwurfs
    (``strukturentwurf_merken.rahmen``). Er ersetzt bei einem geschlossenen Entwurf das
    „Seinen Stand kennst du nicht“ und entfällt, wenn der Entwurf gerade als Antwort kam."""
    def ersetzt(teil: dict[str, Any] | None) -> bool:
        return bool((f := form((teil or {}).get("modul"))) and f.letzter_entwurf)

    if geprueft:
        haupt = antwort_block(geprueft)
        if ersetzt(geprueft):
            letzter = ""
    elif geschlossen and not (ersetzt(geschlossen) and letzter):
        haupt = frage_block(geschlossen)
    else:
        haupt = ""
    return "\n\n".join(t for t in (haupt, letzter) if t)


@dataclass(frozen=True)
class PruefText:
    """Review TG-3a–c, R3-1: was die Sicherheitsprüfung liest, getrennt nach Art.

    ``frei`` — Text der Person (Nachricht, Freitext, Titel eines Entwurfs): alle Stufen, auch die
    Krisen- und Drohungsmuster, und er darf ins Protokoll. ``namen`` — Namen aus einer Auswahl
    (Ordner, Dateien, Überschriften eines gelesenen Dokuments): nur die Moderation (und die Muster
    für Prompt-Injection, die nur warnen), nie ins Protokoll."""

    frei: str
    namen: str = ""

    @property
    def alles(self) -> str:
        """Beides, die Namen zuerst — wie vor R3-1 (sie stehen im ganz geprüften Teil)."""
        return f"{self.namen}\n{self.frei}" if self.namen else self.frei


def sicherheits_teile(message: str, geprueft: dict[str, Any] | None) -> PruefText:
    """Wie :func:`sicherheits_text`, getrennt in freien Text und Namen (R3-1)."""
    daten = (geprueft or {}).get("daten") or {}
    if ((f := form((geprueft or {}).get("modul"))) and f.sicherheit_nur_namen is not None
            and f.sicherheit_nur_namen(daten)):
        namen = f.sicherheit(daten)
        return PruefText(frei=bekannte_namen_neutral(message, namen), namen=namen)
    return PruefText(frei=sicherheits_text(message, geprueft))


def bekannte_namen_neutral(message: str, namen: str) -> str:
    """Nachprüfung TG-3d–f, MAJOR 1: die Blase eines Felds zitiert den Namen („Ordner „…“
    erfasst“, „Dokument „…“ lesen lassen“, „Entwurf „…“ übernommen“). Ein zitierter Name, der in
    ``namen`` vorkommt, wird „…“ — er gehört zu den Namen (Moderation, Hinweis ohne Sperre), nicht
    zum freien Text, den das Regex-Gate sperrt. Ein selbst getipptes Zitat, das kein bekannter Name
    ist, bleibt stehen und geprüft."""
    bekannt = " ".join(namen.split()).casefold()

    def ersetze(treffer: re.Match[str]) -> str:
        innen = " ".join(treffer.group(0)[1:-1].split()).casefold()
        if innen and innen in bekannt:
            return f"{treffer.group(0)[0]}…{treffer.group(0)[-1]}"
        return treffer.group(0)

    return _ZITAT.sub(ersetze, message) if namen else message


#: R3-1: Namen in Anführungszeichen, wie die Blasen des Upload-Felds sie setzen
#: („Ordner „Physik“ erfasst …“, „Dokument „Lehrplan.pdf“ lesen lassen“, englisch “…”).
_ZITAT: Final = re.compile(r"„[^“\n]{0,240}“|“[^”\n]{0,240}”")


def protokoll_text(teile: PruefText) -> str:
    """Review TG-3a–c, R3-1: was von einem Zug ins Sicherheitsprotokoll darf — nur der freie Text,
    und trägt der Zug Namen einer Auswahl, auch dort ohne die zitierten Namen (die Blase des Felds
    nennt Ordner bzw. Dokument). Eine getippte Nachricht bleibt sonst, wie sie ist."""
    return _ZITAT.sub("„…“", teile.frei) if teile.namen else teile.frei


def sicherheits_text(message: str, geprueft: dict[str, Any] | None) -> str:
    """Was die Sicherheitsprüfung liest: die Nachricht und den Freitext einer geprüften Antwort.

    Review U1-d1, Befund 1: Der Freitext („Eigene Antwort“, ≤ 1000 Zeichen, vom Client) steht
    gerahmt im Prompt (:func:`antwort_block`) — er muss durch dieselbe Prüfung wie die Nachricht.
    Ohne Freitext bleibt es die Nachricht, Zeichen für Zeichen.
    """
    daten = (geprueft or {}).get("daten") or {}
    if f := form((geprueft or {}).get("modul")):
        # U2: was ein Modell davon sieht, zuerst (Gegenreview, Befund 3).
        return f"{f.sicherheit(daten)}\n{message}"
    ergaenzung = _freitext(daten)
    return f"{message}\n{ergaenzung}" if ergaenzung else message


#: Werkzeug-Ergebnisse der Schleifen (Agent und Muster-Weg): nach einer Frage läuft in derselben
#: Runde kein echtes Werkzeug mehr, und je Antwort steht höchstens eine Frage (U-E4).
NACH_DER_FRAGE: Final = ("Nicht ausgeführt: In dieser Runde steht schon eine Frage an die "
                         "Person; ihre Antwort kommt im nächsten Zug.")
ZWEITE_FRAGE: Final = ("Nicht ausgeführt: Je Antwort nur eine Frage mit Auswahlfeld. Die erste "
                       "wird gezeigt.")


def frage_satz(bloecke: list[UiBlock]) -> str:
    """Der Text-Schlüssel des festen Satzes unter einer Frage ohne Begleittext: beim
    Strukturentwurf ein eigener (U2), sonst „Bitte wähle unten aus.“"""
    abfragend = next((b for b in bloecke if b.art == "abfragen"), None)
    f = form(abfragend.modul) if abfragend else None
    return f.satz if f else "agent.frage"


def frage_quittung(block: UiBlock) -> str:
    """Das Werkzeug-Ergebnis an die KI: Die Frage steht, die Person ist am Zug."""
    return (f"Die Frage wird der Person als Auswahlfeld gezeigt ({block.modul}). Dein Zug endet "
            "hier; ihre Antwort kommt im nächsten Zug vor ihrer Nachricht.")


def _freigabe_box(block: dict[str, Any]) -> bool:
    """Paket N4: die Freigabe-Box eines Auftrags (Inhaltsrahmen mit ``freigabe``)."""
    daten = block.get("daten") if isinstance(block.get("daten"), dict) else {}
    return (block.get("modul") == "ui_inhaltsrahmen" and block.get("status") == "nur_anzeige"
            and isinstance(daten.get("freigabe"), dict))


def status_ableiten(nachrichten: list[dict[str, Any]], uis: list[dict[str, Any]],
                    offene_frage: str | None = None) -> None:
    """Status der abfragenden Blöcke im Verlauf, an Ort und Stelle in ``uis`` (je Nachricht das
    ``ui``-Dict, gleiche Reihenfolge wie ``nachrichten``).

    Gespeichert ist jeder abfragende Block ``offen``. Antwortet eine spätere Nutzernachricht auf
    ihn (``_ui_antwort`` mit seiner Kennung), ist er ``beantwortet`` samt Antwort; folgt eine
    Nutzernachricht ohne diese Antwort, ist er ``veraltet`` — jeder Vordergrund-Zug schließt die
    Frage. Sonst bleibt er ``offen``.

    Nach einem abgewiesenen Zug (``services/ui_antwort.frage_wieder_oeffnen``) ist die Frage trotz
    der Nachricht offen: ``offene_frage`` — die Kennung aus der Sitzung — bleibt ``offen``. Die
    abgewiesene Antwort trägt :data:`ABGEWIESEN` und zählt nie; von mehreren gilt die letzte.
    """
    antworten: list[tuple[int, str | None, dict[str, Any] | None]] = []
    for i, n in enumerate(nachrichten):
        if n.get("role") != "user":
            continue
        debug = n.get("debug") if isinstance(n.get("debug"), dict) else {}
        roh = debug.get(DEBUG_KEY) if isinstance(debug, dict) else None
        if (isinstance(roh, dict) and isinstance(roh.get("daten"), dict)
                and roh.get(ABGEWIESEN) is not True):
            antworten.append((i, roh.get("block_id"), roh["daten"]))
        else:
            antworten.append((i, None, None))
    for i, ui in enumerate(uis):
        for block in ui.get("ui_bloecke") or []:
            if _freigabe_box(block) and any(j > i for j, _k, _d in antworten):
                # Paket N4: nach dem nächsten Zug ist die Freigabe-Box nur noch eine Quittung
                block["status"] = "veraltet"
                continue
            if block.get("art") != "abfragen" or block.get("status") != "offen":
                continue
            if offene_frage is not None and block.get("block_id") == offene_frage:
                continue
            spaeter = [(kennung, daten) for j, kennung, daten in antworten if j > i]
            treffer = next((daten for kennung, daten in reversed(spaeter)
                            if kennung == block.get("block_id")), None)
            if treffer is not None:
                block.update(status="beantwortet", antwort=treffer)
            elif spaeter:
                block["status"] = "veraltet"
