"""Typisierte Startchips (Plan 2026-12-11, Tour-Rückbau R1, Entscheid E1).

Ein Startchip der Begrüßung (``01-base/welcome-config`` → ``welcome.start_chips``) oder eine
Seiten-Pill (``01-base/context-actions``) sendet entweder Text (``kind: text``) oder startet einen
Ablauf (``kind: ablauf`` mit ``ablauf: <Kennung>``). Das ersetzt den Textvergleich
``tour_reply``/``tour_reply_en`` und das Ablauf-Merkmal ``tour_chip``: es gibt EINE Stelle, an der
gepflegt wird, was ein Chip tut.

Alte Dokumente tragen die zwei Listen ``quick_replies``/``quick_replies_en`` und den Tour-Chip als
Text. :func:`chips` übersetzt sie beim Lesen — je Position gepaart, ohne dass ein Eintrag verloren
geht; der Tour-Chip wird ein Ablauf-Chip auf :data:`FUEHRUNG` (die einzige Kennung, die je
``tour_chip`` trug, auch in eigenen Fassungen). Gespeichert wird die neue Form erst, wenn jemand im
Studio speichert (:func:`umschreiben` gibt dem Editor die neue Form).

Ins Widget gehen die Chips als Zeichenketten wie bisher (:func:`als_quick_replies`): Text bleibt
Text, ein Ablauf-Chip wird der Direktaktions-Chip ``__action__|Label|ablauf_starten|{…}``, den
jedes Widget-Bundle versteht — auch ein altes aus dem Cache einer fremden Seite.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from itertools import zip_longest
from typing import Any, Final

from boerdi.i18n.locale import Locale, pick_localized

#: Die Art eines Chips — ``text`` sendet die Beschriftung, ``ablauf`` startet einen Ablauf.
ARTEN: Final = ("text", "ablauf")
#: Der Ablauf, auf den ein alter Tour-Chip zeigt (Seed ``06-ablaeufe/fuehrung.yaml``).
FUEHRUNG: Final = "fuehrung"
#: = ``services/ablauf/zug.AKTION`` (Wächter ``tests/test_startchips.py``) — hier als Text, weil
#: ``domain`` nicht von ``services`` abhängt.
AKTION: Final = "ablauf_starten"
#: Der Bereich der Begrüßung (Editor-Übersetzung in ``api/config.get_area_data``).
BEREICH: Final = "01-base/welcome-config"
_ACTION_PRAEFIX: Final = "__action__|"
#: Die Felder der alten Form — :func:`umschreiben` nimmt sie aus dem Dokument.
ALTE_FELDER: Final = ("quick_replies", "quick_replies_en", "tour_reply", "tour_reply_en")


def _text(wert: Any) -> str:
    return wert.strip() if isinstance(wert, str) else ""


def _chip(roh: Any) -> dict[str, Any] | None:
    """Ein gültiger Chip oder ``None``. Ohne Beschriftung (in keiner Sprache) kein Chip; ein
    Ablauf-Chip ohne Kennung und eine unbekannte Art werden Text — der Chip bleibt sichtbar."""
    if not isinstance(roh, dict):
        return None
    label, label_en = _text(roh.get("label")), _text(roh.get("label_en"))
    if not (label or label_en):
        return None
    ablauf = _text(roh.get("ablauf")) or None
    art = "ablauf" if roh.get("kind") == "ablauf" and ablauf else "text"
    return {"label": label, "label_en": label_en, "kind": art,
            "ablauf": ablauf if art == "ablauf" else None}


def _aus_altfeldern(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    def liste(wert: Any) -> list[str]:
        return [_text(x) for x in wert] if isinstance(wert, list) else []

    def ohne(werte: list[str], tour: str) -> tuple[list[str], int | None]:
        """Die Liste ohne den Tour-Eintrag und seine Stelle (``None``: nicht darin)."""
        if tour and tour in werte:
            i = werte.index(tour)
            return werte[:i] + werte[i + 1:], i
        return werte, None

    # Review R5a-1: der alte Seed verglich den Tour-Chip per TEXT, nicht per Stelle — die beiden
    # Sprachlisten durften ihn an verschiedenen Stellen tragen. Er wird deshalb je Sprache für sich
    # herausgenommen, der Rest nach Stelle gepaart, und der Ablauf-Chip steht an der Stelle des
    # deutschen (sonst des englischen) Tour-Eintrags. Paarte man vorher, startete ein Text-Chip der
    # anderen Sprache still die Führung.
    tour, tour_en = _text(cfg.get("tour_reply")), _text(cfg.get("tour_reply_en"))
    de_liste, i_de = ohne(liste(cfg.get("quick_replies")), tour)
    en_roh = liste(cfg.get("quick_replies_en"))
    en_liste, i_en = ohne(en_roh, tour_en)
    # Zweites Review, Befund 3: ohne ``tour_reply_en`` gehört bei gleich langen Listen der englische
    # Eintrag an der Stelle der deutschen Tour dazu — er bliebe sonst ein Text-Chip und verschöbe
    # alle folgenden Paare.
    if i_en is None and i_de is not None and not tour_en and len(en_roh) == len(de_liste) + 1:
        tour_en, i_en = en_roh[i_de], i_de
        en_liste = en_roh[:i_de] + en_roh[i_de + 1:]
    out: list[dict[str, Any]] = [
        c for de, en in zip_longest(de_liste, en_liste, fillvalue="")
        if (c := _chip({"label": de, "label_en": en, "kind": "text"})) is not None]
    stelle = i_de if i_de is not None else i_en
    if stelle is not None:
        out.insert(min(stelle, len(out)), {
            "label": tour if i_de is not None else "",
            "label_en": tour_en if i_en is not None else "",
            "kind": "ablauf", "ablauf": FUEHRUNG})
    return out


def chips(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Die Startchips eines ``welcome``-Blocks: ``start_chips``, wenn gesetzt (auch leer), sonst
    aus den alten Feldern."""
    if not isinstance(cfg, dict):
        return []
    if "start_chips" in cfg:
        roh = cfg.get("start_chips")
        return [c for x in (roh if isinstance(roh, list) else []) if (c := _chip(x)) is not None]
    return _aus_altfeldern(cfg)


def umschreiben(doc: dict[str, Any]) -> dict[str, Any]:
    """Das Dokument des Bereichs ``01-base/welcome-config`` in der neuen Form — für den Editor des
    Studios, damit ein Speichern die Chips nicht verliert. Das Original bleibt unberührt; ein
    Dokument in neuer Form kommt unverändert zurück."""
    welcome = doc.get("welcome") if isinstance(doc, dict) else None
    if not isinstance(welcome, dict) or not any(k in welcome for k in ALTE_FELDER):
        return doc
    neu = {k: v for k, v in welcome.items() if k not in ALTE_FELDER}
    neu["start_chips"] = chips(welcome)
    return {**doc, "welcome": neu}


def chip_zeichenkette(label: str, ablauf: str) -> str:
    """Der Direktaktions-Chip, der ``ablauf`` startet. ``chip`` sagt dem Zug, dass ein Startchip
    gedrückt wurde (``zug.per_startchip``: ein wartender Lauf desselben Ablaufs beginnt neu). Ein
    ``|`` in der Beschriftung bräche das Format — es wird ``/``."""
    params = json.dumps({"ablauf": ablauf, "chip": True}, ensure_ascii=False)
    return f"{_ACTION_PRAEFIX}{label.replace('|', '/')}|{AKTION}|{params}"


def als_quick_replies(liste: Iterable[dict[str, Any]], lang: Locale,
                      startbar: Callable[[str], bool]) -> list[str]:
    """Die Chips als Zeichenketten für das Widget, in ``lang``. Ein Ablauf-Chip, dessen Ablauf
    gerade nicht startbar ist (aus, ohne Knopf, gelöscht), fehlt — sonst führte er ins Leere."""
    out: list[str] = []
    for chip in liste:
        label = pick_localized(chip["label"], chip["label_en"], lang)
        if not label:
            continue
        if chip["kind"] == "ablauf":
            if startbar(chip["ablauf"]):
                out.append(chip_zeichenkette(label, chip["ablauf"]))
            continue
        out.append(label)
    return out


def hat_englisch(liste: Iterable[dict[str, Any]]) -> bool:
    """Ob die englische Fassung gepflegt ist — sonst bleibt ``quick_replies_en`` leer, und das
    Widget nimmt wie bisher die deutsche (C1-g1a: leer heißt „nicht gepflegt“)."""
    return any(chip["label_en"] for chip in liste)


def ablaeufe(liste: Iterable[dict[str, Any]]) -> set[str]:
    """Die Kennungen aller Ablauf-Chips."""
    return {c["ablauf"] for c in liste if c["kind"] == "ablauf"}
