"""Den Katalog lesen und Auslöser finden (Pakete A1/A2a) — ohne Modell, ohne I/O außer dem Lader.

- :func:`laden` / :func:`katalog`: die Abläufe aus ``06-ablaeufe/<id>`` (ein Dokument je Ablauf
  seit AS-0), die zum Modell passen — in der Reihenfolge der Schlüssel.
- :func:`per_text` (Auslöser ``text``): eine **Wendung** kommt in der Nachricht vor —
  Teilzeichenkette nach :func:`pruefung.wendung` (klein, Leerraum egal), bewusst kein regulärer
  Ausdruck: Studio-Text im Zug wäre sonst ein ReDoS-Risiko.
- :func:`per_modul` (Auslöser ``modul``): eine geprüfte Antwort dieses Moduls, die den Teil
  ``wenn_teil`` bringt (``arbeitsstand.teile_aus_antwort``) → Start **nach** dem Modul-Schritt.
- :func:`vorschlaege` (Auslöser ``agent``): was die KI vorschlagen darf.
- :func:`per_knopf`: darf die Direktaktion ``ablauf_starten`` den Ablauf starten (``knopf``,
  ``agent`` — dessen Vorschlag ist ein Knopf —, seit AS-7b ``seite``: der Chip unter der Begrüßung)?
- :func:`seiten_angebote` (Auslöser ``seite``, AS-7b): was das Widget unter der Begrüßung anbietet,
  wenn die Seite passt — der Abgleich läuft im Widget (Plan 2026-11-09 §5m, F-7).
- :func:`erfuellt`: die Voraussetzungen (für jeden Auslöser).

Nur aktive Einträge. Bei Wendungen gewinnt die längste passende (TW-3), bei gleicher Länge der
erste in der Reihenfolge der Schlüssel — fest, damit dieselbe Wendung nicht je nach Ladereihenfolge
einen anderen Ablauf startet; das Studio warnt bei Überschneidungen
(``pruefung.wendungs_warnungen``). Voraussetzungen prüft der Start (``zug``).
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
from typing import Any, Final

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services import betriebsschalter
from boerdi.services.ablauf import server_luecken, startdaten
from boerdi.services.ablauf.pruefung import KNOPF_ARTEN, VORAUSSETZUNGEN, modul_start, wendung
from boerdi.services.arbeitsstand import teile_aus_antwort
from boerdi.services.config_loader._store import area, cached_keys
from boerdi.services.config_loader.upload import load_upload_config
from boerdi.services.mcp.auth import has_personal_auth

logger = logging.getLogger(__name__)

#: Der Ordner der Abläufe (``domain/config_models/ablauf.ORDNER``) samt Trenner.
PRAEFIX: Final = "06-ablaeufe/"
#: Längere Nachrichten werden nur so weit nach Wendungen durchsucht.
_TEXT_ZEICHEN: Final = 2000


_gepruefter: tuple[str, list[AblaufArea]] | None = None


def katalog() -> list[AblaufArea]:
    """Alle Einträge, die zum Modell passen (ein kaputter wird übersprungen und gemeldet). Geprüft
    wird je Speicherstand einmal (Querschnitts-Review): der Katalog wird bei jedem getippten Zug
    (Wendung) und jedem Agent-Zug gelesen."""
    global _gepruefter
    roh_liste = _roh_liste()
    schluessel = hashlib.sha256(json.dumps(roh_liste, sort_keys=True, default=str,
                                           ensure_ascii=False).encode()).hexdigest()
    if _gepruefter is not None and _gepruefter[0] == schluessel:
        return list(_gepruefter[1])
    eintraege = _pruefe(roh_liste)
    _gepruefter = (schluessel, eintraege)
    return list(eintraege)


def _roh_liste() -> list[Any]:
    """Die gespeicherten Ablauf-Dokumente, nach Schlüssel sortiert (``cached_keys`` sortiert) —
    ohne ihre Testfälle: die Laufzeit liest sie nie, und ein Testteil, der nicht mehr zum Modell
    passt, nähme sonst den echten Ablauf aus der Laufzeit (Querschnitts-Review AS-0…AS-2)."""
    return [_ohne_tests(area(key)) for key in cached_keys(PRAEFIX)]


def _ohne_tests(roh: Any) -> Any:
    return {k: v for k, v in roh.items() if k != "tests"} if isinstance(roh, dict) else roh


def _pruefe(roh_liste: list[Any]) -> list[AblaufArea]:
    eintraege: list[AblaufArea] = []
    for nummer, roh in enumerate(roh_liste, start=1):
        if not isinstance(roh, dict) or not roh:
            continue
        try:
            eintraege.append(AblaufArea.model_validate(roh))
        except ValueError:
            # nur die Stelle (nach Schlüssel sortiert): die Kennung ist Inhalt der Redaktion, und
            # Logs tragen keine Inhalte (``tests/test_log_ohne_inhalt``)
            logger.warning("Ablauf-Dokument Nr. %d passt nicht zum Modell", nummer)
    return eintraege


def fehlt(ablauf: AblaufArea, *, person: bool | None = None, server: bool = True) -> str | None:
    """Welche Voraussetzung fehlt — ``None``: alle erfüllt. ``"anmeldung"`` heißt: die Anmeldung
    würde helfen (auch bei ``dokument_lesen``, das nur Angemeldeten erlaubt ist);
    ``"dokument_lesen"``: Lesen ist im Studio aus (Paket R2-b); ``"unbekannt"``: eine Voraussetzung,
    die das Studio nicht kennt, gilt als nicht erfüllt (Review A1, 8); ``"server"``: der
    angebundene MCP-Server führt ein Werkzeug des Ablaufs nicht (Plan 2026-12-09).
    ``person``: statt der bestätigten Anmeldung (Studio-Testfälle, Review R2, Befund 7).
    ``server=False``: die Werkzeugliste des Live-Servers nicht prüfen — die Simulation stellt die
    Werkzeuge nach (Review 10.12., Befund 3)."""
    if any(v not in VORAUSSETZUNGEN for v in ablauf.voraussetzungen):
        logger.warning("Ablauf: unbekannte Voraussetzung — startet nicht")
        return "unbekannt"
    # Plan 2026-12-09 (G-5): führt der Server ein Werkzeug des Ablaufs nicht, hilft keine
    # Anmeldung.
    if server and server_luecken.fehlende_werkzeuge(ablauf):
        return "server"
    if person is None:
        person = has_personal_auth()
    if "dokument_lesen" in ablauf.voraussetzungen:
        cfg = load_upload_config()
        # Plan 2026-12-11 (W1): ohne das Werkzeug liest auch der KI-Schritt nichts
        if not cfg.dokument_im_chat or "dokument_lesen" in betriebsschalter.eingebaute_aus():
            return "dokument_lesen"
        if not (cfg.dokument_ohne_anmeldung or person):
            return "anmeldung"
    if "anmeldung" in ablauf.voraussetzungen and not person:
        return "anmeldung"
    return None


def erfuellt(ablauf: AblaufArea) -> bool:
    """Sind die Voraussetzungen erfüllt (:func:`fehlt`)?"""
    return fehlt(ablauf) is None


def nur_angemeldet(ablauf: AblaufArea) -> bool:
    """Braucht der Ablauf eine Anmeldung, die das Boot-Bündel nicht kennt? (``anmeldung``, oder
    ``dokument_lesen`` ohne Lesen für alle — Paket R2-b)."""
    if "anmeldung" in ablauf.voraussetzungen:
        return True
    if "dokument_lesen" in ablauf.voraussetzungen:
        cfg = load_upload_config()
        return not (cfg.dokument_im_chat and cfg.dokument_ohne_anmeldung)
    return False


def laden(ablauf_id: Any) -> AblaufArea | None:
    """Der Eintrag ``ablauf_id`` — ``None``, wenn es ihn nicht gibt oder er nicht passt."""
    if not isinstance(ablauf_id, str) or not ablauf_id.isidentifier():
        return None
    return next((a for a in katalog() if a.id == ablauf_id), None)


def _aktive(art: str) -> list[tuple[AblaufArea, Any]]:
    """Aktive Abläufe mit Auslösern der Art ``art``. Ein Ablauf mit Pflichtfeldern in den
    Startdaten startet nur mit Daten — von der Gastseite oder (AS-5a) durch die KI. Wendung und
    Modul bringen nie Daten und wählen ihn deshalb gar nicht erst (Review AS-4a, Befund 1: sonst
    nur eine Abweisung, beim Modul nach dem Anlegen eines Vorgangs)."""
    return [(a, aus) for a in katalog() if a.aktiv
            and (art in _MIT_DATEN or not startdaten.pflichtfelder(a))
            for aus in a.ausloeser if aus.art == art]


#: Auslöser, die Startdaten bringen: die Gastseite (AS-4a) und seit AS-5a die KI (Werkzeug
#: ``ablauf-<id>``, gestartet per Knopf).
_MIT_DATEN: Final = frozenset({"extern", "agent"})


def nimmt_daten(ablauf: AblaufArea) -> bool:
    """Darf ein Start dieses Ablaufs Startdaten bringen (Auslöser ``extern`` oder ``agent``)?"""
    return ablauf.aktiv and any(a.art in _MIT_DATEN for a in ablauf.ausloeser)


def per_text(nachricht: str | None) -> AblaufArea | None:
    """Plan 2026-11-11, TW-3: der Ablauf mit dem **längsten** passenden Treffer — der genauere
    gewinnt („themenbaum aus meinen dateien“ vor „themenbaum“); bei gleicher Länge die Reihenfolge
    der Schlüssel."""
    text = wendung((nachricht or "")[:_TEXT_ZEICHEN])
    if not text:
        return None
    bester: tuple[int, AblaufArea] | None = None
    for ablauf, aus in _aktive("text"):
        laenge = max((len(w) for roh in aus.wendungen if (w := wendung(roh)) and w in text),
                     default=0)
        if laenge and (bester is None or laenge > bester[0]):
            bester = (laenge, ablauf)
    return bester[1] if bester else None


#: Drittes Review Paket K (19.11.): an einer offenen Frage ist eine Nachricht nur dann eine Wendung,
#: wenn sie im Wesentlichen die Wendung ist (:func:`per_text_genau`). Höchstens 2 Wörter danach
#: (Entscheid 19.11.): „Themenbaum zu einem Thema für Klasse 7“ ist schon beim ersten Mal eine
#: Antwort.
NACH_WENDUNG_WOERTER: Final = 2
MEHR_ZEICHEN: Final = 15
_WORT: Final = re.compile(r"\w+")


def woerter(text: str | None) -> list[str]:
    """Die Wörter einer Nachricht bzw. Wendung, klein — ohne Satzzeichen."""
    return _WORT.findall((text or "")[:_TEXT_ZEICHEN].casefold())


def _im_wesentlichen(text: list[str], w: list[str]) -> bool:
    """Gleich; oder vorn die Wendung und danach höchstens :data:`NACH_WENDUNG_WOERTER` Wörter; oder
    die Wendung als ganze Wörter darin und höchstens :data:`MEHR_ZEICHEN` Zeichen länger. Ein
    Teilwort trifft nie („Stadtrundgang“ ist nicht „rundgang“)."""
    n = len(w)
    if text[:n] == w and len(text) - n <= NACH_WENDUNG_WOERTER:
        return True
    darin = any(text[i:i + n] == w for i in range(len(text) - n + 1))
    return darin and len(" ".join(text)) - len(" ".join(w)) <= MEHR_ZEICHEN


def per_text_genau(nachricht: str | None) -> AblaufArea | None:
    """Drittes Review Paket K: wie :func:`per_text` (die längste Wendung gewinnt), aber nur, wenn
    die Nachricht im Wesentlichen die Wendung ist (:func:`_im_wesentlichen`) — für eine Nachricht an
    einer wartenden Frage. Dort ist „Virtueller Stadtrundgang durch Rom“ eine Antwort, kein Start
    einer Führung."""
    text = woerter(nachricht)
    if not text:
        return None
    bester: tuple[int, AblaufArea] | None = None
    for ablauf, aus in _aktive("text"):
        laenge = max((len(" ".join(w)) for roh in aus.wendungen
                      if (w := woerter(roh)) and _im_wesentlichen(text, w)), default=0)
        if laenge and (bester is None or laenge > bester[0]):
            bester = (laenge, ablauf)
    return bester[1] if bester else None


def trifft_text(ablauf: AblaufArea, nachricht: str | None) -> bool:
    """Steht eine Wendung dieses Ablaufs in ``nachricht``? (Review 16.11., M1: eine Wendung des
    laufenden Ablaufs zeigt den wartenden Schritt erneut, wie die Tour.)"""
    text = wendung((nachricht or "")[:_TEXT_ZEICHEN])
    return bool(text) and any(w in text for aus in ablauf.ausloeser if aus.art == "text"
                              for roh in aus.wendungen if (w := wendung(roh)))


def per_modul(geprueft: dict[str, Any] | None) -> tuple[AblaufArea, int] | None:
    """Ablauf und Startschritt für eine geprüfte Modul-Antwort (``None``: kein Auslöser passt)."""
    if not geprueft or not isinstance(modul := geprueft.get("modul"), str):
        return None
    passend = [(a, aus) for a, aus in _aktive("modul") if aus.modul == modul]
    if not passend:
        return None
    teile = {t[0] for t in teile_aus_antwort(geprueft)}
    for ablauf, aus in passend:
        ab = modul_start(ablauf, modul)
        if ab is not None and (aus.wenn_teil is None or aus.wenn_teil in teile):
            return ablauf, ab
    return None


def per_extern(ablauf: AblaufArea) -> bool:
    """AS-4a: Start von der Gastseite (Widget-API, Attribut) — nur so mit Startdaten."""
    return ablauf.aktiv and any(a.art == "extern" for a in ablauf.ausloeser)


def per_tour_chip() -> AblaufArea | None:
    """Review G2 (MINOR 7): der aktive Ablauf mit ``tour_chip`` — der erste in der Reihenfolge der
    Schlüssel (zwei meldet die Prüfung als Warnung). Nicht einer mit Pflichtfeldern in den
    Startdaten: der Chip bringt keine Daten."""
    return next((a for a in katalog()
                 if a.aktiv and a.tour_chip and not startdaten.pflichtfelder(a)), None)


def per_knopf(ablauf: AblaufArea) -> bool:
    """Review A2a (Vorbefund aus A1): die Liste der Auslöser gilt auch für den Knopf."""
    return ablauf.aktiv and any(a.art in KNOPF_ARTEN for a in ablauf.ausloeser)


def ersetzt_tour() -> AblaufArea | None:
    """Paket A (FS-3, Plan 2026-11-20): der Ablauf, der die eingebaute Web-Tour ersetzt — der
    aktive Ablauf mit ``tour_chip`` (:func:`per_tour_chip`), wenn er startbar ist: mit Knopf und
    erfüllten Voraussetzungen. Solange es ihn gibt, tritt die Tour zurück (``graph/nodes/tour``):
    der Tour-Chip startet ihn (``zug.tour_chip``), getippte Bitten gehen an seine Wendungen — eine
    Phrase, die nur die Tour kennt, bleibt bei ihr (F0/A-Review, Befund 5). Sonst ``None`` — dann
    gilt die eingebaute Tour wie bisher."""
    ablauf = per_tour_chip()
    return ablauf if ablauf is not None and per_knopf(ablauf) and erfuellt(ablauf) else None


def tour_lage() -> tuple[str | None, str]:
    """Review F/G (F6, F8), für die Liste im Studio: die Kennung des Ablaufs, den der Tour-Chip
    startet (:func:`per_tour_chip`), und was er für die eingebaute Tour heißt — ``ersetzt`` (wie
    :func:`ersetzt_tour` für eine nicht angemeldete Person: das Studio hat keine),
    ``nur_angemeldet`` (seine Voraussetzungen erfüllt erst die Anmeldung; ohne sie gilt die Tour),
    leer: er startet über den Chip nicht. ``(None, "")`` ohne einen solchen Ablauf."""
    ablauf = per_tour_chip()
    if ablauf is None:
        return None, ""
    if not per_knopf(ablauf):
        return ablauf.id, ""
    if fehlt(ablauf, person=False) is None:
        return ablauf.id, "ersetzt"
    return ablauf.id, "nur_angemeldet" if fehlt(ablauf, person=True) is None else ""


def seiten_angebote() -> list[dict[str, Any]]:
    """AS-7b (F-7): aktive Abläufe mit Auslöser ``seite`` — Kennung, Titel je Sprache und die Muster
    (aller ``seite``-Auslöser). Öffentlich im Boot-Bündel des Widgets; nur, was die Redaktion als
    Angebot gemeint hat, keine Schritte."""
    angebote: dict[str, dict[str, Any]] = {}
    for ablauf, aus in _aktive("seite"):
        if nur_angemeldet(ablauf):
            # Querschnitts-Review AS-7, Befund 5: das Boot-Bündel kennt die Anmeldung nicht — ein
            # Chip, der anonym nur abgewiesen würde, steht gar nicht erst da
            continue
        eintrag = angebote.setdefault(ablauf.id, {"id": ablauf.id, "titel": dict(ablauf.titel),
                                                  "muster": []})
        eintrag["muster"] += [m for m in aus.muster if m not in eintrag["muster"]]
    return list(angebote.values())


def vorschlaege() -> list[AblaufArea]:
    """Aktive Abläufe mit dem Auslöser ``agent`` (je einmal), deren Voraussetzungen erfüllt sind —
    die KI schlägt nichts vor, was der Knopf dann abwiese (Review A2a, Befund 4)."""
    gesehen: dict[str, AblaufArea] = {}
    for ablauf, _aus in _aktive("agent"):
        if ablauf.id not in gesehen and erfuellt(ablauf):
            gesehen[ablauf.id] = ablauf
    return list(gesehen.values())
