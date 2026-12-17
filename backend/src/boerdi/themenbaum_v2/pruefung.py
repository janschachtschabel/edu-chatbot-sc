"""Prüfung eines Themenbaums v2 von außen (Rückweg der Redaktion, später der Generator).

Plan 2026-12-15, RE-8/RE-13a: dieselben Grenzen wie der Entwurf im Chatbot
(``ui_module/strukturentwurf``). Zwei Stufen:

* **Fehler** — die Form stimmt nicht (Schema, Tiefe, Zahl der Knoten, doppelte Schlüssel): der
  Baum wird abgewiesen. Eine Teilübernahme gäbe der Person einen Baum, den sie so nie gesehen hat.
* **Hinweise** — ein Wert passt nicht, der Rest schon: zu lange Texte werden gekürzt, unbekannte
  Vokabular-URIs und unbekannte Properties entfernt. Der Baum wird übernommen, die Hinweise zeigt
  der Chat — in der Sprache der Oberfläche (TV-8, Review 2, MINOR 7: ``bot_text``,
  ``redaktion.hinweis.*``). Die Fehler gehen an die Gastseite und bleiben deutsch.

Rein und ohne I/O.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Final

from pydantic import ValidationError

from boerdi.i18n.bot_text import bot_text
from boerdi.i18n.locale import Locale
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2 import vokabular
from boerdi.ui_module import strukturentwurf as se

#: Wie ``ui_module.strukturentwurf.KENNUNG`` — ein Schlüssel ist die Kennung des Punkts.
SCHLUESSEL: Final = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
KURZTITEL_ZEICHEN: Final = 20
#: Höchstens so viele Werte je Vokabular-Property — die Grenze des gespeicherten Entwurfs (MS-E7:
#: der Rückweg der Redaktion verliert nichts; die Generierung nimmt höchstens ``se.RAHMEN_WERTE``).
VOKABULAR_WERTE: Final = se.GESPEICHERT_WERTE


@dataclass
class Ergebnis:
    baum: v2.TopicTree | None = None
    fehler: list[str] = field(default_factory=list)
    hinweise: list[str] = field(default_factory=list)


def _alle(knoten: list[v2.NodeOut], ebene: int = 1):
    for k in knoten:
        yield k, ebene
        yield from _alle(k.subcollections, ebene + 1)


def _form(baum: v2.TopicTree) -> list[str]:
    fehler: list[str] = []
    if not baum.collection:
        fehler.append("Der Baum hat keinen Knoten.")
    if len(baum.collection) > se.HOECHSTENS_OBEN:
        fehler.append(f"{len(baum.collection)} Knoten oben, höchstens {se.HOECHSTENS_OBEN}.")
    gesehen: set[str] = set()
    zahl = 0
    for k, ebene in _alle(baum.collection):
        zahl += 1
        if ebene > se.HOECHSTE_TIEFE:
            fehler.append(f"„{k.title[:40]}“ liegt auf Ebene {ebene}, "
                          f"höchstens {se.HOECHSTE_TIEFE}.")
        if len(k.subcollections) > se.HOECHSTENS_KINDER:
            fehler.append(f"„{k.title[:40]}“ hat {len(k.subcollections)} Unterknoten, "
                          f"höchstens {se.HOECHSTENS_KINDER}.")
        if not SCHLUESSEL.fullmatch(k.key):
            fehler.append(f"Schlüssel „{k.key[:40]}“ ist ungültig.")
        elif k.key in gesehen:
            fehler.append(f"Schlüssel „{k.key}“ kommt doppelt vor.")
        gesehen.add(k.key)
    if zahl > se.HOECHSTENS_KNOTEN:
        fehler.append(f"{zahl} Knoten, höchstens {se.HOECHSTENS_KNOTEN}.")
    return fehler


class _Hinweise(list[str]):
    """Die Hinweise einer Prüfung in ``lang`` (Schlüssel ``redaktion.hinweis.<art>``)."""

    def __init__(self, lang: Locale) -> None:
        super().__init__()
        self.lang = lang

    def sagen(self, art: str, **params: object) -> None:
        self.append(bot_text(self.lang, f"redaktion.hinweis.{art}", **params))


def _kuerzen(text: str, deckel: int, hinweise: _Hinweise, art: str, **params: object) -> str:
    if len(text) <= deckel:
        return text
    hinweise.sagen(art, deckel=deckel, **params)
    return text[:deckel].rstrip()


def _werte(k: v2.NodeOut, hinweise: _Hinweise) -> None:
    """Texte kürzen, unbekannte Properties und Vokabularwerte entfernen (am Knoten selbst)."""
    titel = k.title[:40]
    k.title = _kuerzen(k.title, se.TITEL_ZEICHEN, hinweise, "titel", titel=titel)
    k.shorttitle = _kuerzen(k.shorttitle, KURZTITEL_ZEICHEN, hinweise, "kurztitel", titel=titel)
    props = k.properties.root
    for schluessel in [s for s in props if s not in v2.BEKANNTE_PROPERTIES]:
        hinweise.sagen("angabe", titel=titel, schluessel=schluessel[:60])
        del props[schluessel]
    if beschreibung := props.get(v2.BESCHREIBUNG):
        text = " ".join(" ".join(beschreibung).split())
        props[v2.BESCHREIBUNG] = [_kuerzen(text, se.BESCHREIBUNG_ZEICHEN, hinweise,
                                           "beschreibung", titel=titel)]
    if v2.SCHLAGWORTE in props:
        vorher = props[v2.SCHLAGWORTE]
        props[v2.SCHLAGWORTE] = se._keywords(vorher)  # noqa: SLF001 — dieselbe Regel wie der Entwurf
        if len(props[v2.SCHLAGWORTE]) < len([w for w in vorher if w.strip()]):
            hinweise.sagen("schlagworte", titel=titel, anzahl=se.KEYWORDS,
                           zeichen=se.KEYWORD_ZEICHEN)
    for schluessel, feld in v2.VOKABULAR_PROPERTIES.items():
        if schluessel not in props:
            continue
        bekannt = [vokabular.normalisiert(u) for u in props[schluessel] if vokabular.kennt(feld, u)]
        bekannt = list(dict.fromkeys(bekannt))[:VOKABULAR_WERTE]
        if len(bekannt) < len(props[schluessel]):
            hinweise.sagen("werte", titel=titel, schluessel=schluessel)
        props[schluessel] = bekannt


def pruefe(roh: Any, lang: Locale = "de") -> Ergebnis:
    """Ein Baum v2 (``{metadata?, collection, unassigned?}``) — geprüft und bereinigt; die
    Hinweise in ``lang``."""
    if not isinstance(roh, dict):
        return Ergebnis(fehler=["Der Baum ist kein Objekt."])
    try:
        baum = v2.TopicTree.model_validate(roh)
    except ValidationError as exc:
        orte = sorted({".".join(str(t) for t in f["loc"][:4]) for f in exc.errors()})[:5]
        return Ergebnis(fehler=[f"Der Baum entspricht nicht dem Format (bei {', '.join(orte)})."])
    if fehler := _form(baum):
        return Ergebnis(fehler=fehler)
    hinweise = _Hinweise(lang)
    baum.metadata.title = _kuerzen(" ".join(baum.metadata.title.split()), se.TITEL_ZEICHEN,
                                   hinweise, "baumtitel")
    beschreibung = " ".join(baum.metadata.description.split())
    baum.metadata.description = _kuerzen(beschreibung, se.BESCHREIBUNG_ZEICHEN, hinweise,
                                         "baumbeschreibung")
    for k, _ in _alle(baum.collection):
        _werte(k, hinweise)
    return Ergebnis(baum=baum, hinweise=list(dict.fromkeys(hinweise)))
