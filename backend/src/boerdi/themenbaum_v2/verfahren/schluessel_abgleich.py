"""Schlüssel, die das Sprachmodell leicht verändert zurückgibt, deterministisch zuordnen.

Nach ``app/pipeline/key_matching.py`` des Themenbaumgenerators (``854ec1d``, Apache-2.0):
erst genaue Übereinstimmung (normiert), dann hohe Ähnlichkeit, dann Ausschluss, wenn genau ein
Schlüssel und eine Antwort übrig sind. Schlüssel anderer Knoten werden nie umgedeutet.
"""

from __future__ import annotations

from difflib import SequenceMatcher

_AEHNLICH = 0.85


def norm_key(key: str | None) -> str:
    """Groß/klein, Leerraum, Satzzeichen am Ende und fehlendes ``k-`` tolerieren."""
    text = (key or "").strip().casefold().rstrip(".,;:")
    return text if text.startswith("k-") else f"k-{text}"


def _brauchbar(roh: str | None) -> bool:
    return bool((roh or "").strip(" \t\r\n.,;:"))


def match_keys(answers: list[str], batch: list[str], elsewhere: set[str] | None = None, *,
               elimination: bool = True) -> dict[int, str]:
    """Antwortposition → Schlüssel des Pakets; Unsicheres bleibt draußen. Mit
    ``elimination=False`` (Wahl im ganzen Baum) darf ein Schlüssel mehrfach gewählt werden."""
    je_norm = {norm_key(k): k for k in batch}
    fremd = {norm_key(k) for k in elsewhere or set()} - set(je_norm)
    passend: dict[int, str] = {}
    for i, antwort in enumerate(answers):
        if not _brauchbar(antwort):
            continue
        key = je_norm.get(norm_key(antwort))
        if key is not None and (not elimination or key not in passend.values()):
            passend[i] = key

    def offene_antworten() -> list[int]:
        return [i for i, a in enumerate(answers)
                if i not in passend and _brauchbar(a) and norm_key(a) not in fremd]

    def offene_schluessel() -> list[str]:
        return [k for k in batch if not elimination or k not in passend.values()]

    for i in offene_antworten():
        wertung = sorted(((SequenceMatcher(None, norm_key(answers[i]), norm_key(k)).ratio(), k)
                          for k in offene_schluessel()), reverse=True)
        if wertung and wertung[0][0] >= _AEHNLICH and (
                len(wertung) == 1 or wertung[1][0] < wertung[0][0]):
            passend[i] = wertung[0][1]
    rest_a, rest_k = offene_antworten(), offene_schluessel()
    if elimination and passend and len(rest_a) == 1 and len(rest_k) == 1:
        passend[rest_a[0]] = rest_k[0]
    return passend
