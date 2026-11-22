"""Ein Thema, das nur ein Platzhalter für „die Dateien der Person“ ist (Durchtest themenbaum r2-1,
Paket K, 19.11.) — aus ``strukturentwurf_dienst`` verschoben (Review Paket A, zweites Review,
MINOR 7), verhaltensgleich."""

from __future__ import annotations

from typing import Final

#: Durchtest themenbaum r2-1 bzw. Paket K (19.11.): Wörter, die bei ``aus_inhalten`` nur auf die
#: Dateien der Person zeigen — ein Thema, das ein solches Wort trägt und SONST nur Füllwörter, ist
#: ein Platzhalter („Themen aus den bereitgestellten eigenen Dateien“), kein Sachgebiet.
_PLATZHALTER_HINWEIS: Final = frozenset({
    "dateien", "datei", "bereitgestellt", "bereitgestellte", "bereitgestellten", "hochgeladen",
    "hochgeladenen", "inhalte", "inhalten", "materialien", "unterlagen", "person",
    "files", "file", "provided", "uploaded", "contents", "materials",
    # Durchtest 22.11. (B-1): „Stoff-Soll aus den bereitgestellten Materialien“,
    # „Gliederung aus dem Dokument“
    "stoff-soll", "stoff-ist", "gliederung", "dokument", "dokuments", "document", "outline"})
_PLATZHALTER_FUELLWORT: Final = frozenset({
    "themen", "thema", "aus", "den", "der", "die", "des", "dem", "von", "zu", "mit", "und",
    "meine", "meinen", "meiner", "eigene", "eigenen", "deine", "deinen", "ihre", "ihren",
    "topics", "topic", "from", "the", "my", "own", "your", "of", "and"})


def sprechend(name: str | None) -> str:
    """Durchtest 22.11. (B-1): ein Dateiname als Thema — ohne Endung, Datum und Trenner
    („Aenderungsschneider-2005-03-18.pdf“ → „Aenderungsschneider“)."""
    import re

    text = re.sub(r"\.[A-Za-z0-9]{1,5}\Z", "", str(name or "").strip())
    # erst die Trenner, dann das Datum (NIT: „Lehrplan_2005_03_18“)
    text = re.sub(r"[_\-]+", " ", text)
    text = re.sub(r"\b\d{4}[ .]\d{1,2}[ .]\d{1,2}\b|\b\d{1,2}[ .]\d{1,2}[ .]\d{2,4}\b", " ", text)
    return " ".join(text.split()).strip(" .,;:")


def nicht_fachlich(thema: str | None, zweck: str | None = None) -> bool:
    """Durchtest 22.11. (B-1): ein Thema der KI, das dem vom Server berechneten weichen muss — leer,
    der Zweck der Person („Unterricht planen“) oder ein Platzhalter."""
    def flach(t: str | None) -> str:
        return " ".join(str(t or "").split()).strip(" .,;:!?").casefold()

    return not flach(thema) or (bool(zweck) and flach(thema) == flach(zweck)) or (
        platzhalter_thema(thema))


def platzhalter_thema(thema: str | None) -> bool:
    """Ist ``thema`` nur ein Platzhalter für „die Dateien der Person“ — ein Hinweiswort
    (:data:`_PLATZHALTER_HINWEIS`) und kein Sachbegriff daneben (nur Füllwörter)?"""
    woerter = {w.strip(".,;:!?()[]„“\"'«»-").casefold() for w in str(thema or "").split()} - {""}
    return bool(woerter & _PLATZHALTER_HINWEIS) and woerter <= (
        _PLATZHALTER_HINWEIS | _PLATZHALTER_FUELLWORT)
