"""Plan 2026-11-16, TG-5 (G-E8): feste Zuordnung der Antworten eines Laufs zum Auftrag des
Strukturentwurfs — im Code, nicht über die KI.

Bis TG-5 erreichten die Antworten auf die Leitfragen den Generator nur über die KI (Zeile
``[ABLAUFDATEN — …]``): „ausführlich“ wurde nicht in ``tiefe=3`` umgerechnet, die Stufe kam nur
an, wenn die KI sie weitergab. Jetzt belegt ein KI-Schritt mit ``agent.vorbelegen: true`` die
Argumente von ``ui_strukturentwurf`` selbst vor:

- ``umfang`` → ``tiefe`` (1/2/3/4) und ``anzahl_oben`` (6/10/12/6) — aus dem Label der Option
  (immer das deutsche, ``treiber.wahl_wert``) bzw. getipptem Text mit einem der Schlüsselwörter (ein
  verneintes zählt nicht); ein anderer Text geht als Zeile „Umfang: …“ in die Hinweise;
- ``stufe`` → ``bildungsstufe`` (die Labels des Ablaufs als WLO-Label, getippter Text wie er ist;
  „allgemein“ bzw. „für alle“ setzt nichts). MS-3 (Plan 2026-12-16): eine Mehrfachauswahl (Liste)
  oder ein Text mit mehreren Stufen („Sek I und Sek II“) wird eine Liste, eine Stufe bleibt Text;
- ``thema`` → ``thema``;
- ``zweck``, ``publikum``, ``soll_ist`` und ``hinweise`` → je eine Zeile in ``hinweise`` (Vorsatz
  in der Sprache des Zugs; die Hinweise der Person bekommen den übrigen Platz);
- Plan 2026-11-17, Paket K5 (E14): ``fach``, ``bildungsstufe`` und ``thema`` auch aus den Metadaten
  der Strukturdokumente (:func:`_aus_strukturdokumenten`) — nach den Antworten der Person. MS-3:
  alle bekannten Fächer und Stufen (WLO-Metadaten tragen oft mehrere), als Liste ab zwei.

Nur Teile, die in DIESEM Lauf beantwortet wurden (``lauf.antworten``, wie
``ki_schritt.daten_zeile``) — ein Neustart im selben Vorgang trüge sonst alte Antworten weiter.
Bestehende Abläufe ohne den Schalter ändern sich nicht.

**Vorrang (Entscheid TG-5): ein Argument der KI geht vor.** Die KI ruft ``ui_strukturentwurf`` wie
bisher mit Argumenten; die Vorbelegung füllt nur, was der Aufruf nicht setzt (:func:`vorbelegt`).
So kann die Person im Gespräch umentscheiden („doch nur eine Ebene“) — die KI gibt dann den neuen
Wert mit. ``tiefe`` und ``anzahl_oben`` gelten nur zusammen; ``""`` löscht einen vorbelegten Text
(Review TG-4–6, MINOR 5). Damit die KI die Antworten nicht aus Gewohnheit überschreibt, sagt ihr
die Zeile ``[VORBELEGT — …]`` (:func:`zeile`), welche Argumente der Ablauf setzt, und dass sie sie
nur bei einer Änderung im Gespräch nennt. Die Hinweise werden zusammengeführt: die Zeilen des
Ablaufs zuerst, dann die Wünsche aus dem Gespräch (die KI-Hinweise), gedeckelt auf die Länge des
Schemas. Rein, ohne I/O außer dem Lader der Teile.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections.abc import Awaitable, Callable, Iterable
from typing import Any, Final

from boerdi.domain.config_models.ablauf import Schritt
from boerdi.ui_module import strukturentwurf
from boerdi.ui_module.rollen import ist_gliederung

logger = logging.getLogger(__name__)

#: ``umfang`` → (``tiefe``, ``anzahl_oben``) nach Wortanfang (klein, ohne Akzente verglichen).
UMFANG: Final[dict[tuple[int, int], tuple[str, ...]]] = {
    (1, 6): ("kompakt", "compact", "knapp", "grob", "rough", "brief"),
    (2, 10): ("mittel", "medium"),
    (3, 12): ("ausfuhrlich", "ausfuehrlich", "detailliert", "detailed", "fein"),
}
#: „Sehr ausführlich“ (Nutzer 26.12.): vier Ebenen, oben weniger — mit je 2–3
#: Unterpunkten (``anfrage_bau``) höchstens 240 Knoten, der Deckel liegt bei 250.
_SEHR: Final = frozenset({"sehr", "very"})
_AUSFUEHRLICH: Final = (3, 12)
_SEHR_AUSFUEHRLICH: Final = (4, 6)
#: Eine genannte Ebenenzahl („ausführlich, 4 Ebenen“) geht vor dem Schlüsselwort.
_EBENEN: Final = {
    "1": (1, 6), "eine": (1, 6), "one": (1, 6), "2": (2, 10), "zwei": (2, 10), "two": (2, 10),
    "3": _AUSFUEHRLICH, "drei": _AUSFUEHRLICH, "three": _AUSFUEHRLICH,
    "4": _SEHR_AUSFUEHRLICH, "vier": _SEHR_AUSFUEHRLICH, "four": _SEHR_AUSFUEHRLICH}
#: Review TG-4–6, NIT 16: ein Schlüsselwort hinter einer Verneinung gilt nicht („nicht zu fein,
#: eher grob“ ist kompakt). Geprüft wird das Wort vor allen Verstärkern („zu“, „so“, „sehr“).
_VERNEINUNG: Final = frozenset({"nicht", "kein", "keine", "nie", "not", "no", "never"})
_VERSTAERKER: Final = frozenset({"zu", "so", "allzu", "too"}) | _SEHR
_WORT: Final = re.compile(r"\w+")
#: Die Stufen-Labels der Abläufe als WLO-Label (Beschreibung von ``bildungsstufe`` im Manifest).
#: ``None``: bewusst keine Stufe (für alle).
STUFEN: Final[dict[str, str | None]] = {
    "grundschule": "Primarstufe", "primarstufe": "Primarstufe",
    "sekundarstufe i": "Sekundarstufe I", "sek i": "Sekundarstufe I",
    "sekundarstufe ii": "Sekundarstufe II", "sek ii": "Sekundarstufe II",
    "berufliche bildung": "Berufliche Bildung", "beruf": "Berufliche Bildung",
    "hochschule": "Hochschule", "erwachsenenbildung": "Erwachsenenbildung",
    # Rückmeldung 20.11.: dazu Elementarbereich und Fortbildung (Labels des WLO-Vokabulars)
    "elementarbereich": "Elementarbereich", "fortbildung": "Fortbildung",
    "allgemein": None, "alle, ohne bildungsstufe": None, "für alle": None,
    # MS-Fix BE, Befund 9: auch kurz und englisch (die Optionen der Abläufe gibt es zweisprachig)
    "alle": None, "everyone": None, "all": None, "all levels": None, "for everyone": None,
}
#: Die Teile, die als Zeile in ``hinweise`` gehen, mit ihrem Vorsatz je Sprache (Review TG-4–6,
#: MINOR 11). Der Wert bleibt das deutsche Label der Wahl (``treiber.wahl_wert``) bzw. der Text der
#: Person — die englischen ``vorgaben`` nennen die deutschen Werte mit.
#: Zweites Review TG-4–6, E: ``publikum`` ohne Schritt entfällt („Für wen“ steckt in ``stufe``).
ZEILEN: Final[tuple[tuple[str, dict[str, str]], ...]] = (
    ("zweck", {"de": "Zweck", "en": "Purpose"}),
    ("soll_ist", {"de": "Soll oder Ist", "en": "Target or actual"}),
    ("hinweise", {"de": "Hinweise der Person", "en": "Notes from the person"}),
)
_UMFANG_VORSATZ: Final = {"de": "Umfang", "en": "Scope"}
#: E: eine getippte Stufe oder Zielgruppe („Klasse 7“, „Erwachsene“) ist kein WLO-Label — sie geht
#: als Zeile in die Hinweise, nicht in ``bildungsstufe``.
_STUFE_VORSATZ: Final = {"de": "Für wen/Stufe", "en": "Audience/level"}
#: E: der Teil der Grundlage — getippt (kein Label einer Option) ist er das Thema (NIT 15).
GRUNDLAGE: Final = "grundlage"
#: Plan 2026-12-01 (TK-4): das ausdrücklich genannte Thema (Frage ``thema`` bzw. ``thema_frage``) —
#: geht vor getippter Grundlage, Dokumenttitel und Ordnernamen.
THEMA: Final = "thema"
#: Review TK (MAJOR 1, zweites Review MAJOR 1): Wörter einer Absage — besteht ein genanntes Thema
#: nur aus ihnen („Nein danke“, „Mir egal“, „Nein, weiter“, „passt so“), ist es keins; dann gilt wie
#: ohne Antwort Dokumenttitel bzw. Ordnername. Zweites Review MINOR 2: auch „Thema“, „ein Thema
#: bitte“, „Ich habe ein Thema“ an der Grundlage sind kein Thema. Verglichen in der Form von
#: :func:`nur_absage` (``casefold``: „ß“ wird „ss“).
_ABSAGE: Final = frozenset({
    "nein", "danke", "nichts", "kein", "keine", "keins", "keiner", "keinen", "thema", "themen",
    "schwerpunkt", "egal", "was", "ahnung", "weiss", "nicht", "ableiten", "bitte", "ok", "okay",
    "mir", "ist", "weiter", "nö", "noe", "nee", "passt", "so", "ohne", "überspringen",
    "ueberspringen", "angabe", "leite", "es", "ab", "ein", "eins", "mein", "ich", "habe",
    "no", "none", "nothing", "thanks", "thank", "you", "topic", "focus", "idk", "derive", "please",
    "skip", "next", "fine", "a", "i", "have", "my",
})
#: I: so viel Platz bleibt in ``hinweise`` für die Wünsche aus dem Gespräch (die KI-Hinweise).
_KI_PLATZ: Final = 150
#: Wie das Manifest von ``ui_strukturentwurf`` (``dienst.parameter``).
HINWEISE_ZEICHEN: Final = 600
_THEMA_ZEICHEN: Final = 200
#: Je Zeile höchstens so viel von einer kurzen Antwort (Zweck, für wen, Soll/Ist, Umfang) — die
#: Hinweise der Person bekommen den Rest bis :data:`HINWEISE_ZEICHEN` (MINOR 6).
_ZEILE_ZEICHEN: Final = 100
#: Was die Vorbelegung setzen kann (auch für :func:`zeile`).
ARGUMENTE: Final = ("thema", "fach", "bildungsstufe", "tiefe", "anzahl_oben", "hinweise")
#: MINOR 5: diese beiden gehören zusammen — setzt die KI eines, setzt der Ablauf keines.
_PAAR: Final = ("tiefe", "anzahl_oben")
#: MINOR 5: ``""`` von der KI löscht einen vorbelegten Text (``thema`` ist Pflicht, bleibt).
_LOESCHBAR: Final = ("bildungsstufe", "hinweise")


def _flach(text: str) -> str:
    """Klein, ohne Akzente und Umlaut-Punkte, Leerraum zusammengezogen — „Ausführlich“ wie
    „ausfuhrlich“."""
    zerlegt = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(z for z in zerlegt if not unicodedata.combining(z)).split())


def _verneint(woerter: list[str], n: int) -> bool:
    """Steht vor Wort ``n`` — hinter allen Verstärkern — eine Verneinung?"""
    n -= 1
    while n >= 0 and woerter[n] in _VERSTAERKER:
        n -= 1
    return n >= 0 and woerter[n] in _VERNEINUNG


def umfang(text: str) -> tuple[int, int] | None:
    """(``tiefe``, ``anzahl_oben``) für eine Antwort auf „Wie fein?“ — ``None`` ohne Schlüsselwort.
    Bei zwei Treffern (etwa „mittel bis ausführlich“) gilt der erste im Text; ein verneinter
    („nicht zu fein“) zählt nicht (NIT 16)."""
    woerter = _WORT.findall(_flach(text))
    for n, wort in enumerate(woerter[1:], start=1):
        if (wort.startswith(("ebene", "level")) and woerter[n - 1] in _EBENEN
                and not _verneint(woerter, n - 1)):
            return _EBENEN[woerter[n - 1]]
    for n, wort in enumerate(woerter):
        if _verneint(woerter, n):
            continue
        davor = woerter[n - 1] if n else ""
        for werte, schluessel in UMFANG.items():
            if any(wort.startswith(k) for k in schluessel):
                return (_SEHR_AUSFUEHRLICH if werte == _AUSFUEHRLICH and davor in _SEHR
                        else werte)
    return None


#: MS-3: höchstens so viele Werte je Feld (wie ``frame`` des Themenbaums und der MCP).
WERTE_HOECHSTENS: Final = 20


def _ein_oder_liste(werte: list[str]) -> str | list[str] | None:
    """MS-3: ein Wert als Text, mehrere als Liste (ohne Doppel, höchstens :data:`WERTE_HOECHSTENS`)
    — das Werkzeug nimmt beides; ein Wert bleibt so wie vor der Mehrfachauswahl."""
    eindeutig = list(dict.fromkeys(werte))[:WERTE_HOECHSTENS]
    if not eindeutig:
        return None
    return eindeutig[0] if len(eindeutig) == 1 else eindeutig


def bildungsstufen(antwort: str | list[str]) -> tuple[list[str], bool, bool]:
    """MS-3: (WLO-Labels, alles bekannt, „für alle“ dabei) für die Antwort auf „Stufe“ — eine Liste
    (Mehrfachauswahl, auch mit einer eigenen Antwort) oder ein Text, der mehrere nennen darf
    („Sek I und Sek II“, getrennt wie ``treiber.TRENNER``). „Für alle“ schließt die anderen aus."""
    from boerdi.services.ablauf.treiber import TRENNER

    def zerlegt(text: str) -> list[str]:
        return [text] if bildungsstufe(text)[0] else [t for t in TRENNER.split(text) if t.strip()]

    # MS-Fix BE, Befund 3: auch ein Listeneintrag (die eigene Antwort neben Kästchen) wird zerlegt
    roh = [antwort] if isinstance(antwort, str) else antwort
    stuecke = [t for text in roh if isinstance(text, str) and text.strip() for t in zerlegt(text)]
    werte: list[str] = []
    bekannt, alle = True, False
    for stueck in stuecke:
        ist_bekannt, wert = bildungsstufe(stueck)
        bekannt = bekannt and ist_bekannt
        if ist_bekannt and wert is None:
            alle = True
        elif wert:
            werte.append(wert)
    return werte, bekannt, alle


def bildungsstufe(text: str) -> tuple[bool, str | None]:
    """(bekannt, Wert) für eine Antwort auf „Stufe“: ein bekanntes Label wird ein WLO-Label (oder
    bewusst nichts, ``None``). Zweites Review E: getippter Text ist nicht bekannt — ``(False,
    None)``, er geht als Zeile in die Hinweise."""
    flach = _flach(text)
    for k, v in STUFEN.items():
        if _flach(k) == flach:
            return True, v
    return False, None


async def _thema_aus_daten(teile: Callable[[str], Awaitable[Any]]) -> str | None:
    """Plan 2026-11-16, Durchtest TG-7 (m1): ohne getippte Grundlage das Thema aus den Daten —
    sonst machte die KI den Zweck („Unterricht planen“) oder einen Platzhalter zum Thema.

    - Ordner-Weg (``ordnerweg``): der Name des Wurzelordners;
    - Datei-Weg (``metadaten`` ohne ``ordnerweg``): keins — das Thema leitet die KI aus den
      Inhalten ab (``vorgaben`` des Schritts);
    - Dokument-Weg: der Name des ersten Strukturdokuments (``strukturdokument``, sonst
      ``document``) ohne Endung — Plan 2026-11-21 (Nachtrag zu E3/E4): auch neben Material, wenn
      die Auswahl eine Gliederung trägt (``struktur.zahlen.strukturdokumente``, wie
      ``zum_entwurf``); ``entwurf_dokument`` sagt der KI, das Thema sei vorbelegt.

    Die KI bleibt vorrangig (:func:`vorbelegt`). Ein Lesefehler heißt „kein Thema“."""
    from boerdi.services.ablauf.vergleich import zahl
    from boerdi.services.dokumente import strukturdokument_teil as sd
    from boerdi.services.teil_verweise import stelle

    try:
        if await teile("ordnerweg") not in (None, ""):
            name = stelle(await teile("structure"), "struktur.name")
        elif await teile("metadaten") is not None and not (
                zahl(stelle(await teile("struktur"), "zahlen.strukturdokumente")) or 0) > 0:
            return None
        elif eintraege := sd.eintraege(await teile(sd.TEIL)):
            # Durchtest 22.11. (B-1): ein sprechender Name (ohne Datum und Trenner)
            from boerdi.services.strukturentwurf_platzhalter import sprechend

            name = sprechend(eintraege[0].get("name"))
        else:
            dok = await teile("document")
            name = _ohne_endung(dok.get("name")) if isinstance(dok, dict) else None
    except Exception as fehler:  # noqa: BLE001 — ohne Thema entscheidet die KI wie bisher
        logger.warning("Ablauf: Thema aus den Daten nicht lesbar (%s)", type(fehler).__name__)
        return None
    thema = _sauber(name, _THEMA_ZEICHEN) if isinstance(name, str) else ""
    return thema if len(thema) >= 2 else None


async def _aus_strukturdokumenten(teile: Callable[[str], Awaitable[Any]]) -> dict[str, Any]:
    """Paket K5 (E14): ``fach``, ``bildungsstufe`` und ``thema`` aus den Metadaten der
    Strukturdokumente (Teil ``metadaten``, von ``metadaten_lesen``) — je der erste brauchbare
    Wert in der Reihenfolge der Dokumente. Ein Strukturdokument ist, was der Teil ``ablage`` mit
    Rolle ``struktur`` oder ``beides`` abgelegt führt — nie die Rolle, die ``metadaten`` selbst
    nennt (die Ablage schreibt der Endpunkt, nicht das Modell). Reine Materialien belegen nichts
    vor. Ein Lesefehler heißt „nichts“. Fach und Stufe gehen durch das WLO-Vokabular (N2,
    ``mcp/vokabular_labels``)."""
    from boerdi.services.ablauf import metadaten
    from boerdi.services.mcp import vokabular_labels

    try:
        ablage = await teile("ablage")
        teil = await teile(metadaten.TEIL)
    except Exception as fehler:  # noqa: BLE001 — ohne Vorbelegung entscheidet die KI wie bisher
        logger.warning("Ablauf: Strukturdokumente nicht lesbar (%s)", type(fehler).__name__)
        return {}
    if not isinstance(ablage, dict) or not isinstance(teil, dict):
        return {}
    strukturen = {e.get("node_id") for e in ablage.get("inhalte") or [] if isinstance(e, dict)
                  and ist_gliederung(e.get("rolle")) and e.get("stand") == "stored"}
    aus: dict[str, Any] = {}
    faecher: list[str] = []
    stufen: list[str] = []
    for e in teil.get("inhalte") or []:
        if not isinstance(e, dict) or e.get("node_id") not in strukturen:
            continue
        # N2 (Plan 2026-11-19): auf das WLO-Vokabular abgebildet; ohne Vokabular wie bisher.
        # MS-3: alle bekannten Werte, nicht nur der erste
        # MS-Fix BE, Befund 4: ohne Doppel gesammelt — Doppel zählen nicht zur Grenze
        for wert in e.get("faecher") or []:
            if (len(faecher) < WERTE_HOECHSTENS and isinstance(wert, str)
                    and (fach := await vokabular_labels.fach(
                        _sauber(wert, strukturentwurf.FACH_ZEICHEN + 1)))
                    and fach not in faecher):
                faecher.append(fach)
        for wert in e.get("stufen") or []:
            if (len(stufen) < WERTE_HOECHSTENS and isinstance(wert, str)
                    and (stufe := await vokabular_labels.stufe(wert)) and stufe not in stufen):
                stufen.append(stufe)
        titel = e.get("titel")
        if ("thema" not in aus and isinstance(titel, str)
                and len(thema := _sauber(titel, _THEMA_ZEICHEN)) >= 2):
            aus["thema"] = thema
    if (fach := _ein_oder_liste(faecher)) is not None:
        aus["fach"] = fach
    if (stufe := _ein_oder_liste(stufen)) is not None:
        aus["bildungsstufe"] = stufe
    return aus


def _ohne_endung(name: Any) -> str | None:
    if not isinstance(name, str):
        return None
    return re.sub(r"\.[A-Za-z0-9]{1,5}\Z", "", name.strip()) or None


def nur_absage(text: str) -> bool:
    """Review TK (MAJOR 1): besteht ``text`` nur aus Wörtern einer Absage (:data:`_ABSAGE`)? Zerlegt
    wie ``treiber._ganz`` (Wörter per ``\\w+``) — Gedankenstriche und Auslassungspunkte trennen
    (zweites Review, Nebenbefund zu MAJOR 1)."""
    woerter = set(re.findall(r"\w+", text.casefold()))
    return not woerter or woerter <= _ABSAGE


def _getippte_grundlage(ablauf: Any, wert: str) -> bool:
    """E: ist ``wert`` getippt — kein deutsches Label einer Option der Frage, die ``grundlage``
    schreibt? Ohne Ablauf (oder ohne solche Frage) nein."""
    labels = {(o.label.get("de") or "").strip()
              for s in (getattr(ablauf, "schritte", None) or [])
              if s.schreibt == GRUNDLAGE and s.optionen for o in s.optionen}
    return bool(labels) and wert.strip() not in labels


def _ist_label(ablauf: Any, teil: str, wert: Any) -> bool:
    """Nachtest 22.11. (MINOR 3): ist ``wert`` das deutsche Label einer Option der Frage, die
    ``teil`` schreibt? Ein getippter Zweck („Fotosynthese für Klasse 7“) ist keins — er darf ein
    Sachthema der KI nicht verdrängen."""
    labels = {(o.label.get("de") or "").strip()
              for s in (getattr(ablauf, "schritte", None) or [])
              if s.schreibt == teil and s.optionen for o in s.optionen}
    return isinstance(wert, str) and wert.strip() in labels


def _sauber(text: str, grenze: int) -> str:
    """Einzeilig, entschärft wie die Zeile ``[ABLAUFDATEN]`` (``ki_schritt._wert``) — Eingabe der
    Person, die in den Auftrag des Generators geht."""
    from boerdi.services.ablauf.ki_schritt import _wert

    return _wert(text, grenze)


def _vorsatz(texte: dict[str, str], sprache: str) -> str:
    return texte.get(sprache) or texte["de"]


async def vorbelegung(schritt: Schritt, teile: Callable[[str], Awaitable[Any]] | None,
                      in_diesem_lauf: Iterable[str], sprache: str = "de", *,
                      ablauf: Any = None) -> dict[str, Any]:
    """Die Argumente, die der Ablauf am KI-Schritt ``schritt`` vorbelegt — leer ohne
    ``agent.vorbelegen`` oder ohne beantwortete Teile. Ein Lesefehler beendet den Zug nie.
    ``ablauf`` (E): mit ihm wird eine getippte Grundlage das ``thema``."""
    if schritt.agent is None or not schritt.agent.vorbelegen or teile is None:
        return {}
    gilt = set(in_diesem_lauf)
    werte: dict[str, str] = {}
    stufe_antwort: str | list[str] | None = None
    try:
        for name in ("umfang", "stufe", THEMA, GRUNDLAGE, *(n for n, _v in ZEILEN)):
            w = await teile(name) if name in gilt else None
            if name == "stufe" and isinstance(w, list) and any(
                    isinstance(x, str) and x.strip() for x in w):
                # MS-3: die Mehrfachauswahl (Labels, dahinter ggf. die eigene Antwort)
                stufe_antwort = [x.strip() for x in w if isinstance(x, str) and x.strip()]
                werte[name] = ", ".join(stufe_antwort)
            elif isinstance(w, str) and w.strip():
                werte[name] = w.strip()
                if name == "stufe":
                    stufe_antwort = werte[name]
    except Exception as fehler:  # noqa: BLE001 — ohne Vorbelegung entscheidet die KI wie bisher
        logger.warning("Ablauf: Vorbelegung nicht lesbar (%s)", type(fehler).__name__)
        return {}
    aus: dict[str, Any] = {}
    zeilen: list[str] = []
    dokumente = await _aus_strukturdokumenten(teile)
    if fach := dokumente.get("fach"):
        aus["fach"] = fach
    if "umfang" in werte:
        if (paar := umfang(werte["umfang"])) is not None:
            aus["tiefe"], aus["anzahl_oben"] = paar
        else:
            zeilen.append(f"{_vorsatz(_UMFANG_VORSATZ, sprache)}: "
                          f"{_sauber(werte['umfang'], _ZEILE_ZEICHEN)}")
    if stufe_antwort is not None:
        stufen, bekannt, alle = bildungsstufen(stufe_antwort)
        # „Für alle“ heißt bewusst keine Einschränkung — auch neben anderen Stufen
        if not alle and (stufe := _ein_oder_liste(stufen)) is not None:
            aus["bildungsstufe"] = stufe
        if not bekannt:
            # zweites Review E: Getipptes (ganz) als Zeile in die Hinweise
            zeilen.append(f"{_vorsatz(_STUFE_VORSATZ, sprache)}: "
                          f"{_sauber(werte['stufe'], _ZEILE_ZEICHEN)}")
    elif stufe := dokumente.get("bildungsstufe"):
        # K5: nur ohne Antwort der Person — auch „Für alle“ (bewusst keine Stufe) geht vor
        aus["bildungsstufe"] = stufe
    if (THEMA in werte and not nur_absage(werte[THEMA])
            and len(thema := _sauber(werte[THEMA], _THEMA_ZEICHEN)) >= 2):
        aus["thema"] = thema
    elif (GRUNDLAGE in werte and _getippte_grundlage(ablauf, werte[GRUNDLAGE])
            and not nur_absage(werte[GRUNDLAGE])
            and len(thema := _sauber(werte[GRUNDLAGE], _THEMA_ZEICHEN)) >= 2):
        aus["thema"] = thema
    elif thema := dokumente.get("thema"):
        aus["thema"] = thema
    elif thema := await _thema_aus_daten(teile):
        aus["thema"] = thema
    for name, vorsatz in ZEILEN:
        if name not in werte:
            continue
        kopf = f"{_vorsatz(vorsatz, sprache)}: "
        # MINOR 6: die Hinweise der Person nicht auf eine kurze Zeile kürzen — sie bekommen den
        # Platz, der nach den anderen Zeilen bleibt
        bisher = sum(len(z) + 1 for z in zeilen)
        platz = (HINWEISE_ZEICHEN - bisher - len(kopf) if name == "hinweise"
                 else _ZEILE_ZEICHEN)
        if platz >= 20:
            zeilen.append(kopf + _sauber(werte[name], platz))
    if zeilen:
        aus["hinweise"] = "\n".join(zeilen)[:HINWEISE_ZEICHEN]
    if "thema" in aus and _ist_label(ablauf, "zweck", werte.get("zweck")):
        aus["_zweck"] = werte["zweck"]      # B-1: woran ``vorbelegt`` den Zweck als Thema erkennt
    return aus


def vorbelegt(args: dict[str, Any], vorbelegung: dict[str, Any] | None) -> dict[str, Any]:
    """Der Aufruf der KI mit der Vorbelegung: ein gesetztes Argument der KI geht vor (Entscheid
    TG-5), fehlende kommen aus dem Lauf; die Hinweise werden zusammengeführt (Ablauf zuerst).

    Review TG-4–6, MINOR 5: ``tiefe`` und ``anzahl_oben`` gelten nur zusammen — setzt die KI eines,
    bleibt das andere ihre Sache (sonst etwa „1 Ebene, 12 oben“). ``""`` löscht einen vorbelegten
    Text (``bildungsstufe``, ``hinweise``); eine leere Liste gilt als nicht gesetzt (MS-Fix2 BE,
    Befund 3 — sonst verdrängte ``bildungsstufe: []`` die Stufen aus dem Lauf)."""
    if not vorbelegung or not isinstance(args, dict):
        return args
    args = {k: v for k, v in args.items() if v != []}
    from boerdi.services.strukturentwurf_platzhalter import nicht_fachlich

    if "thema" in vorbelegung and nicht_fachlich(args.get("thema"), vorbelegung.get("_zweck")):
        # Durchtest 22.11. (B-1): schickt die KI den Zweck, einen Platzhalter oder nichts, gilt
        # das vom Server berechnete Thema (ein Sachthema der KI geht weiter vor, TG-5)
        args = {k: v for k, v in args.items() if k != "thema"}
    fuellen = {k: v for k, v in vorbelegung.items()
               if k != "hinweise" and not k.startswith("_") and k not in args}
    if any(k in args for k in _PAAR):
        fuellen = {k: v for k, v in fuellen.items() if k not in _PAAR}
    neu = {**fuellen, **args}
    for k in _LOESCHBAR:
        if neu.get(k) == "":
            del neu[k]
    eigene = str(vorbelegung.get("hinweise") or "").strip()
    if eigene and args.get("hinweise") != "":
        von_ki = " ".join(str(args.get("hinweise") or "").split())
        if von_ki and von_ki not in eigene:
            # zweites Review I: für die Wünsche aus dem Gespräch bleibt Platz (bis zu
            # :data:`_KI_PLATZ`) — gekürzt wird zuerst die Zeile des Ablaufs
            eigene = eigene[:HINWEISE_ZEICHEN - min(len(von_ki), _KI_PLATZ) - 1].rstrip()
            rest = HINWEISE_ZEICHEN - len(eigene) - 1
            eigene = f"{eigene}\n{von_ki[:rest]}"
        neu["hinweise"] = eigene[:HINWEISE_ZEICHEN]
    return neu


_ZEILE: Final = {
    "de": ("[VORBELEGT — Diese Argumente von ui_strukturentwurf setzt der Ablauf aus den Antworten "
           "selbst: {namen}. Gib sie nur an, wenn die Person sie in diesem Gespräch ändert — tiefe "
           "und anzahl_oben dann beide; \"\" löscht bildungsstufe oder hinweise. Deine hinweise "
           "kommen zu denen des Ablaufs dazu.]"),
    "en": ("[VORBELEGT — The workflow sets these arguments of ui_strukturentwurf from the answers "
           "itself: {namen}. Only pass them if the person changes them in this conversation — then "
           "tiefe and anzahl_oben together; \"\" clears bildungsstufe or hinweise. Your hinweise "
           "are added to the workflow's.]"),
}


def zeile(vorbelegung: dict[str, Any] | None, sprache: str = "de") -> str:
    """``[VORBELEGT — …]`` für die KI: welche Argumente der Ablauf setzt — nur Namen und die Zahlen
    für Tiefe und Breite, keine Eingaben der Person (die stehen in ``[ABLAUFDATEN]``)."""
    if not vorbelegung:
        return ""
    namen = [f"{n}={vorbelegung[n]}" if n in _PAAR else n
             for n in ARGUMENTE if n in vorbelegung]
    return _ZEILE.get(sprache, _ZEILE["de"]).format(namen=", ".join(namen))
