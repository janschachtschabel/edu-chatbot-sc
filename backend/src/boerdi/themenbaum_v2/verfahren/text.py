"""Text an Grenzen kürzen und einzeilig machen (für Prompt-Auszüge).

Nach ``app/domain/text.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0).
"""

from __future__ import annotations

import re

_ABKUERZUNGEN: frozenset[str] = frozenset({
    "abb", "abs", "allg", "bd", "bzw", "ca", "dr", "etc", "ggf", "hrsg", "inkl", "jh", "kap",
    "mio", "mrd", "nr", "prof", "tab", "usw", "vgl",
})
_SATZENDE = re.compile(r"([.!?])(?=\s|$)")
_WORT_DAVOR = re.compile(r"([^\W\d_]+|\d+)$")


def _satzgrenze(fenster: str, punkt: int, zeichen: str) -> bool:
    if zeichen != ".":
        return True
    treffer = _WORT_DAVOR.search(fenster[:punkt])
    if not treffer:
        return True
    wort = treffer.group(1)
    if wort.isdigit() or len(wort) == 1:
        return False
    return wort.casefold() not in _ABKUERZUNGEN


def truncate_sentences(text: str, max_chars: int) -> str:
    """Auf höchstens ``max_chars`` kürzen, lieber an Satz-, sonst an Wortgrenzen."""
    if max_chars <= 0:
        return ""
    sauber = text.strip()
    if len(sauber) <= max_chars:
        return sauber
    probe = sauber[: max_chars + 1]
    mindestens = max(1, max_chars // 2)
    bester = -1
    for treffer in _SATZENDE.finditer(probe):
        ende = treffer.end()
        if mindestens <= ende <= max_chars and _satzgrenze(probe, treffer.start(),
                                                          treffer.group(1)):
            bester = ende
    if bester != -1:
        return probe[:bester].rstrip()
    leer = next((i for i in range(len(probe) - 1, -1, -1) if probe[i].isspace()), -1)
    if leer >= mindestens:
        return probe[:leer].rstrip()
    return sauber[:max_chars].rstrip()


def one_line(text: str) -> str:
    """Leerraum samt Umbrüchen zusammenziehen: Text der Person öffnet so keinen eigenen
    Abschnitt im Prompt."""
    return " ".join(text.split())


#: TV-8 (Backend-Review 2, B4): jede Folge von drei spitzen Klammern im Text (``<<<``/``>>>``,
#: auch „daten >>>“ in anderer Schreibung) — Text aus einem Dokument schließt den Abschnitt so nie
#: und öffnet keinen neuen.
_MARKEN = re.compile(r"<{3,}|>{3,}")


def daten_block(text: str) -> str:
    """``text`` als Datenabschnitt zwischen ``<<<DATEN`` und ``DATEN>>>``; Marken im Text
    entschärft (``<<<`` → ``‹‹‹``, ``>>>`` → ``›››``)."""
    sauber = _MARKEN.sub(lambda m: ("‹" if m.group(0)[0] == "<" else "›") * len(m.group(0)), text)
    return f"<<<DATEN\n{sauber}\nDATEN>>>"
