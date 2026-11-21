"""Welche Schnellantworten standen zuletzt im Chat? (Abschluss-Review S1, Befund B-4.)

Text, den ein Klick auf eine Schnellantwort gesendet hat, stimmt einer offenen Schreib-Vorschau
nie zu (``services/write_approval.nicht_getippt``). Das Widget kennzeichnet solche Züge
(``environment.eingabe: "chip"``) — ein Bündel von vor diesem Merkmal (auch ein im Browser
zwischengespeichertes) und ein fremder Client tun es nicht: ihr Text-Chip „Ja, bitte“ einer
älteren Blase war von getipptem Text nicht zu unterscheiden.

Deshalb merkt sich der Server selbst, welche TEXTE er zuletzt als Schnellantwort angeboten hat —
als Abdruck (SHA-256 der Normalform, gekürzt), in einem ``_``-Schlüssel der Sitzung (der geht in
keinen Prompt). Kommt genau so ein Text ohne Merkmal an, zählt er als Klick.

- **Nur Text-Chips.** Aktions- und Lotsen-Chips (``__action__|…``, ``__guide__|…``) senden ihren
  Text nicht als Nachricht bzw. tragen eine Aktion — auch der Bestätigungs-Chip selbst: wer „Ja,
  so ausführen“ abtippt, stimmt weiter zu. Ein KAPUTTER Aktions-Chip (Parameter kein lesbares
  JSON-Objekt) geht beim Klick dagegen als seine Beschriftung hinaus — sie zählt als Text-Chip
  (Bestätigungs-Review, Befund 5: :func:`_als_text`).
- **Begrenzt:** die letzten :data:`ANTWORTEN` sichtbaren Antworten, höchstens :data:`HOECHSTENS`
  Abdrücke. Eine sichtbare Antwort ohne Text-Chips zählt mit (ältere altern), ein stummer
  Hintergrund-Zug nicht (die Person hat nichts gesehen).
- **Solange eine Abnahme offen ist, altert für sie nichts** (Folgerunde zum Bestätigungs-Review,
  Befund 1): die offene Abnahme (``_pending_write``) trägt ihre eigene Menge (:data:`AN_ABNAHME`),
  und die wächst nur. Bei jedem Merken mit offener Abnahme kommt hinzu, was im Fenster steht
  (bevor es altert) und was die Antwort neu zeigt. Die Menge enthält also alles aus den
  Antworten vor der Vorschau, die das Fenster noch kannte, und alles seither Gezeigte; sie
  endet mit der Abnahme. Bis dahin hielt ein Auffrischen nur den EINEN getroffenen Abdruck —
  nach „Ja“, „Ja“ löste der alte Chip „Okay“ ein. Geprüft wird gegen Fenster und Menge
  (:func:`war_schnellantwort`). Passt nicht mehr alles hinein (:data:`JE_ABNAHME`), gilt jeder
  Text als möglicher Klick (:data:`ABNAHME_VOLL`) — dann bestätigt nur noch der Knopf.
- **Der Preis:** wer genau den Text einer eben angebotenen Schnellantwort TIPPT, wird wie ein
  Klick behandelt — eingelöst wird nicht. Stimmt der Text glatt zu („Ja“), bleibt die Vorschau
  und erscheint erneut mit der Bitte um ihren Knopf; sonst fällt sie (Bestätigungs-Review,
  Befund 2: ``write_approval.discard_stale_approval``).

Gemerkt wird an der einen Stelle, die jeder Zug passiert (``api/chat``, neben der
Verbrauchsbuchung): der gewöhnliche Zug und jeder frühe Ausgang (Direkt-Aktion, Tour, Begrüßung).
Geschrieben wird der Stand der DATENBANK mit diesem einen Schlüssel — nicht der Zustand des Zugs:
ein Hintergrund-Zug verwirft eine offene Abnahme bewusst nur im Speicher
(``write_approval.discard_stale_approval``).
"""

from __future__ import annotations

import hashlib
import json
import logging
import unicodedata
from collections.abc import Iterable
from typing import Any

from boerdi.db.verbindung import verbindung_freigeben
from boerdi.services.db_sessions import sitzung_entities_frisch, update_session

logger = logging.getLogger(__name__)

#: In ``entities``: je sichtbarer Antwort die Abdrücke ihrer Text-Chips, die neueste zuletzt.
SCHLUESSEL = "_schnellantworten"
ANTWORTEN = 3
HOECHSTENS = 40
#: 64 Bit genügen: ein Zusammenstoß machte getippten Text zum Klick — die vorsichtige Richtung.
_ABDRUCK_ZEICHEN = 16
#: Vorsatz aller Chips, die keinen gewöhnlichen Text senden.
_KEIN_TEXT = "__"
#: Vorsatz eines Aktions-Chips: ``__action__|<Beschriftung>|<Aktion>|<Parameter als JSON>``.
_AKTION = "__action__|"
#: Die offene Abnahme in ``entities`` (``domain/write_confirm``) und an ihr: die Abdrücke, die
#: seit ihrer Vorschau (und im Fenster davor) als Text-Chip gezeigt wurden — wächst nur.
_ABNAHME = "_pending_write"
AN_ABNAHME = "qr"
#: An der Abnahme: die Menge ist voll — jeder Text zählt als möglicher Klick.
ABNAHME_VOLL = "qr_voll"
JE_ABNAHME = 200
#: So lange wartet das Lesen am Zugende höchstens auf eine fremde Zeilensperre (Sekunden) — das
#: Merken ist nachrangig, und die Antwort wartet darauf (sonst gälte ``DB_LOCK_TIMEOUT_S``).
_SPERR_FRIST_S = 2.0


def _abdruck(text: str) -> str:
    normal = unicodedata.normalize("NFKC", text).strip()
    return hashlib.sha256(normal.encode("utf-8", "surrogatepass")).hexdigest()[:_ABDRUCK_ZEICHEN]


def _gemerkt(entities: Any) -> list[list[str]]:
    roh = entities.get(SCHLUESSEL) if isinstance(entities, dict) else None
    if not isinstance(roh, list):
        return []
    return [[a for a in antwort if isinstance(a, str)] for antwort in roh
            if isinstance(antwort, list)]


def _als_text(chip: str) -> str | None:
    """Der Text, den ein Klick auf ``chip`` als Nachricht sendet — ``None``, wenn er keinen sendet.

    Bestätigungs-Review (Befund 5): das Widget zerlegt einen Aktions-Chip an den ersten ``|``
    und liest die Parameter als JSON-Objekt; gelingt das nicht, sendet es die Beschriftung als
    gewöhnlichen Text (``frontend/projects/ui/src/chips/action-qr.ts``, ``shell/input-routing.ts``).
    Bis hier galt jeder Chip mit ``__`` am Anfang als „sendet keinen Text“."""
    if not chip.startswith(_KEIN_TEXT):
        return chip
    if not chip.startswith(_AKTION):
        return None
    label, _, rest = chip[len(_AKTION):].partition("|")
    aktion, trenner, parameter = rest.partition("|")
    label = label.strip()
    if label and aktion.strip() and trenner:
        try:
            # ``NaN``/``Infinity`` nimmt Python an, der Browser nicht — hier wie dort kein JSON
            if isinstance(json.loads(parameter, parse_constant=_kein_json), dict):
                return None                        # ein heiler Aktions-Chip: Aktion statt Text
        except (ValueError, RecursionError):   # tief verschachtelt: auch kein JSON-Objekt
            pass
    return label or chip


def _kein_json(wert: str) -> None:
    raise ValueError(wert)


def _text_chips(quick_replies: Any) -> list[str]:
    texte = (_als_text(q) for q in (quick_replies or []) if isinstance(q, str) and q.strip())
    return [t for t in texte if t]


def ohne_text_chips(quick_replies: Any) -> list[Any]:
    """``quick_replies`` ohne die Chips, deren Klick einen Text sendet — Aktions-Chips,
    Steuer-Knöpfe und Lotsen-Chips bleiben. Für eine Antwort, deren Text-Chips sich nicht merken
    ließen (:func:`festhalten` meldet es): ein ungemerkter Text-Chip zählte aus einem Client
    ohne Merkmal wie getippt."""
    return [q for q in (quick_replies or []) if not (isinstance(q, str) and _als_text(q))]


def _an_abnahme(entities: Any) -> list[str]:
    """Die Menge der offenen Abnahme — leer ohne Abnahme."""
    abnahme = entities.get(_ABNAHME) if isinstance(entities, dict) else None
    roh = abnahme.get(AN_ABNAHME) if isinstance(abnahme, dict) else None
    return [a for a in roh if isinstance(a, str)] if isinstance(roh, list) else []


def _binden(entities: dict[str, Any], abdruecke: Iterable[str]) -> bool:
    """``abdruecke`` in die Menge der offenen Abnahme aufnehmen (sie wächst nur); ``True``, wenn
    sich an der Abnahme etwas geändert hat. Ohne offene Abnahme nichts."""
    abnahme = entities.get(_ABNAHME)
    if not isinstance(abnahme, dict):
        return False
    bisher = _an_abnahme(entities)
    dazu = [a for a in dict.fromkeys(abdruecke) if a not in bisher]
    frei = max(JE_ABNAHME - len(bisher), 0)
    voll = len(dazu) > frei and abnahme.get(ABNAHME_VOLL) is not True
    if voll:
        abnahme[ABNAHME_VOLL] = True              # geschlossen scheiternd, nie stilles Kürzen
    if dazu[:frei]:
        abnahme[AN_ABNAHME] = [*bisher, *dazu[:frei]]
    return bool(dazu[:frei]) or voll


def merken(entities: dict[str, Any], quick_replies: Iterable[str] | None) -> bool:
    """Die Text-Chips einer sichtbaren Antwort in ``entities`` merken; ``True``, wenn sich dort
    etwas geändert hat (sonst ist nichts zu schreiben).

    Mit offener Abnahme zuerst an sie binden (:func:`_binden`): das Fenster, wie es VOR dem
    Altern steht, und die neuen Abdrücke — im selben Schritt, also im selben Schreiben. Fällt ein
    Merken aus, ist auch nichts gealtert, und das nächste holt das Fenster noch ganz."""
    vorher = _gemerkt(entities)
    alle_neu = list(dict.fromkeys(_abdruck(q) for q in _text_chips(quick_replies)))
    gebunden = _binden(entities, [*(a for antwort in vorher for a in antwort), *alle_neu])
    neu = alle_neu[:HOECHSTENS]
    if not neu and not any(vorher):
        return gebunden
    jetzt = [*vorher, neu][-ANTWORTEN:]
    while sum(len(a) for a in jetzt) > HOECHSTENS:
        jetzt.pop(0)                              # die älteste Antwort zuerst
    if not any(jetzt):
        jetzt = []
    if jetzt == vorher:
        return gebunden
    if jetzt:
        entities[SCHLUESSEL] = jetzt
    else:
        entities.pop(SCHLUESSEL, None)
    return True


def war_schnellantwort(entities: Any, nachricht: str | None) -> bool:
    """Ist ``nachricht`` genau der Text einer Schnellantwort — der letzten Antworten oder, mit
    offener Abnahme, irgendeiner seit ihrer Vorschau (und im Fenster davor)? Ist die Menge der
    Abnahme voll, gilt jeder Text als möglicher Klick."""
    if not (nachricht or "").strip():
        return False
    abnahme = entities.get(_ABNAHME) if isinstance(entities, dict) else None
    if isinstance(abnahme, dict) and abnahme.get(ABNAHME_VOLL) is True:
        return True
    abdruck = _abdruck(nachricht or "")
    return (abdruck in _an_abnahme(entities)
            or any(abdruck in antwort for antwort in _gemerkt(entities)))


def uebernehmen(neu: dict[str, Any], alt: Any) -> None:
    """Die Menge der Abnahme ``alt`` an die Abnahme ``neu`` geben, die sie im selben Zug ersetzt
    (dieselben Angaben, neu vorgelegt): für die Person ist es dieselbe Vorschau."""
    if not isinstance(alt, dict):
        return
    for feld in (AN_ABNAHME, ABNAHME_VOLL):
        if feld in alt:
            neu[feld] = alt[feld]


async def festhalten(session: Any, session_id: str, zustand: dict[str, Any]) -> bool:
    """Am Ende eines Zugs: die Schnellantworten seiner Antwort merken. Nachrangig gegenüber der
    Antwort — wirft nie. Ohne Text-Chips und ohne Gemerktes kein Datenbankzugriff.

    ``False``: die Text-Chips dieser Antwort sind NICHT gemerkt (Sperrfrist, Datenbankfehler,
    keine Sitzungszeile, mehr Chips, als das Fenster fasst) — der Aufrufer nimmt sie dann aus der
    Antwort (:func:`ohne_text_chips`; drittes Bestätigungs-Review, Befund 2c). Bis dahin gingen
    sie trotzdem hinaus, und ihr Klick aus einem Client ohne Merkmal zählte wie getippt.

    Bestätigungs-Review (Befund 6): nach einem Fehler wird zurückgerollt — sonst bliebe die
    Sitzung des Zugs in einer gescheiterten Transaktion stehen, und was danach noch liest
    (die Fehlerblase, der Stand des Ablaufs), scheiterte daran. Auf eine fremde Zeilensperre
    wartet das Lesen nur :data:`_SPERR_FRIST_S`."""
    try:
        antwort = zustand.get("early_response") or zustand.get("response")
        chips = getattr(antwort, "quick_replies", None) or []
        if antwort is None or not ((getattr(antwort, "content", "") or "").strip() or chips):
            return True                            # nichts gezeigt (stummer Hintergrund-Zug)
        stand = zustand.get("session_state")
        im_zug = stand.get("entities") if isinstance(stand, dict) else None
        texte = set(_text_chips(chips))
        if not texte and not any(_gemerkt(im_zug)):
            return True
        if len(texte) > HOECHSTENS:
            # Befund 2d: das Fenster fasst nicht alle — lieber kein Text-Chip als ein ungemerkter
            logger.warning("Schnellantworten nicht gemerkt (%d Text-Chips, das Fenster fasst %d)",
                           len(texte), HOECHSTENS)
            return False
        frisch = await sitzung_entities_frisch(session, session_id, sperr_frist_s=_SPERR_FRIST_S)
        if frisch is not None and merken(frisch, chips):
            await update_session(session, session_id, entities=frisch)
        else:
            await verbindung_freigeben(session)    # die Zeilensperre des Lesens lösen
        return frisch is not None or not texte
    except Exception as fehler:  # noqa: BLE001 — die Antwort geht in jedem Fall hinaus
        logger.warning("Schnellantworten nicht gemerkt (%s)", type(fehler).__name__)
        try:
            await session.rollback()
        except Exception as auch:  # noqa: BLE001 — der Versuch zählt, die Antwort geht hinaus
            logger.debug("Schnellantworten: auch der Rollback scheiterte (%s)",
                         type(auch).__name__)
        return False
