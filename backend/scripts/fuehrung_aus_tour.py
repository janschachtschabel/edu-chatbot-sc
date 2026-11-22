"""Die Führung als Ablauf (``seeds/06-ablaeufe/fuehrung.yaml``) aus der eingebauten Web-Tour
erzeugen (``seeds/01-base/website-tour.yaml``).

Rückmeldung 16.11.: Die Führung soll dieselben Texte und Verzweigungen haben wie die eingebaute
Tour. Darum schreibt dieses Skript die Texte nicht nach, sondern lässt sie von der Tour selbst
erzeugen (``domain/tour.render`` mit ``tour_i18n.localize``). Der Einstieg je Seite folgt
``detect_entry``, die Ankunft und die Umschau-Seiten folgen ``expected``.
``tests/test_fuehrung_wie_tour.py`` hält beides gleich.

FS-1 (Plan 2026-11-20, F0; Entscheid des Nutzers 20.11. abends): mit ``base_host`` — jeder
``seite``-Schritt trägt die volle Adresse (``https://…/home/``), ebenso die Links in den Texten, wie
die Tour sie baut. Ohne Host öffnete der Chip die Seite auf dem Host des Chatbots. Kein Basis-Feld
am Ablauf: eine Handvoll Adressen pflegt die Redaktion im Studio so leicht wie Pfade, und volle
Adressen erlauben den Wechsel zwischen Domains (Webseite ↔ Repositorium). ``ankunft`` und die
Umschau-Muster bleiben Pfade — das Widget meldet die Seite ohne Host.

Aufruf aus ``backend``:  ``uv run python scripts/fuehrung_aus_tour.py [--base-host https://…]``
Ändert die Redaktion die eingebaute Tour, gilt die Führung in ihrer Fassung weiter, bis jemand das
Skript neu laufen lässt.

F0/A-Review (Befund 8): der ``base_host`` des Tour-Seeds ist die Testseite. ``--base-host`` erzeugt
dieselbe Führung für einen anderen Host (Produktion) — der Werks-Seed im Repository bleibt beim
Host der Tour (``tests/test_fuehrung_wie_tour.py`` vergleicht ihn). Am Ende nennt das Skript die
Hosts, die es geschrieben hat.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
from typing import Any
from urllib.parse import urlsplit

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from boerdi.domain import (
    seiten_muster,  # noqa: E402
    tour,  # noqa: E402
)
from boerdi.domain.tour_i18n import localize  # noqa: E402

BACKEND = pathlib.Path(__file__).resolve().parents[1]
QUELLE = BACKEND / "seeds" / "01-base" / "website-tour.yaml"
ZIEL = BACKEND / "seeds" / "06-ablaeufe" / "fuehrung.yaml"
SPRACHEN = ("de", "en")


def tour_config(base_host: str | None = None) -> dict[str, Any]:
    """Die Tour wie im Zug, mit ihrem ``base_host``: Chips und Links tragen volle Adressen.
    ``base_host`` (geprüft, :func:`basis_host`) ersetzt den des Seeds — für die Produktion."""
    cfg = yaml.safe_load(QUELLE.read_text(encoding="utf-8"))["website_tour"]
    return {**cfg, "base_host": basis_host(base_host)} if base_host is not None else cfg


#: Zweites F0/A-Review (Befund 5): der Host-Teil einer Herkunft — ein Name aus Buchstaben, Ziffern,
#: Punkt und Bindestrich (Umlaut-Domains als Punycode) oder eine IPv6-Adresse in eckigen Klammern,
#: dazu höchstens ein Port aus Ziffern. ``re.ASCII``: sonst träfe ``[a-z]`` ohne Rücksicht auf
#: Groß und Klein auch Zeichen wie das Kelvin-Zeichen.
_HOST_TEIL = re.compile(
    r"(?:[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?|\[[0-9a-f:.]+\])(?::[0-9]{1,5})?",
    re.ASCII | re.IGNORECASE)


def basis_host(wert: str) -> str:
    """Eine ``https``-Herkunft (``https://host[:port]``), klein, ohne Schrägstrich am Ende — sonst
    ``ValueError``. Kein Pfad, keine Anfrage, keine Zugangsdaten: die Tour hängt die Pfade an
    (``{base_host}{path}``), und die Prüfung nähme eine Adresse mit Zugangsdaten nicht. Im Host-Teil
    nur, was :data:`_HOST_TEIL` kennt: ``urlsplit`` ließe einen Rückstrich (für Browser ein
    Schrägstrich), ``|``, einen leeren Port oder Zeichen ohne Breite stehen — und der Wert steht
    danach in jeder Adresse der Führung."""
    fehler = ValueError("--base-host erwartet eine https-Herkunft wie https://wirlernenonline.de "
                        f"(ohne Pfad, Anfrage, Zugangsdaten): {wert!r}")
    if any(c.isspace() for c in wert):
        raise fehler
    try:
        teile = urlsplit(wert)
        _ = teile.port                      # ein Port, der keine Zahl ist, wirft hier
    except ValueError:
        raise fehler from None
    if (teile.scheme != "https" or not _HOST_TEIL.fullmatch(teile.netloc)
            or teile.path not in ("", "/") or teile.query or teile.fragment):
        raise fehler
    return f"https://{teile.netloc.lower()}"


def sid(gruppe: str) -> str:
    return gruppe.replace("-", "_")


def _je_sprache(cfg: dict[str, Any], schritt: str, gruppe: str = "", art: str = "normal"
                ) -> dict[str, dict[str, Any]]:
    return {s: tour.render(schritt, localize(cfg, s), gruppe, kind=art) for s in SPRACHEN}


def _text(gerendert: dict[str, dict[str, Any]]) -> dict[str, str]:
    return {s: r["text"] for s, r in gerendert.items()}


def _chip(gerendert: dict[str, dict[str, Any]]) -> tuple[dict[str, str], str]:
    """Der eine Weiter-Chip ``__guide__|Label|Adresse`` → (Label je Sprache, Adresse)."""
    teile = {s: r["quick_replies"][0].split("|") for s, r in gerendert.items()}
    pfade = {t[2] for t in teile.values()}
    if len(pfade) != 1:
        raise ValueError(f"Der Weiter-Chip führt je Sprache woandershin: {sorted(pfade)}")
    return {s: t[1] for s, t in teile.items()}, pfade.pop()


def einstiege(cfg: dict[str, Any]) -> dict[str, tuple[str, str]]:
    """Jede Seite, auf der ``detect_entry`` mitten einsteigt → (Schritt, Gruppe)."""
    kandidaten = [cfg["home_path"], cfg["contact_hub"]]
    for g in cfg["groups"]:
        kandidaten += [g["page"], *(a["path"] for a in g.get("angebote") or [])]
    return {tour._norm_path(p): tour.detect_entry(p, cfg) for p in kandidaten}


def _seiten_schritt(sid_: str, gerendert: dict[str, dict[str, Any]], weiter: str,
                    nudge: dict[str, str], ankunft: str,
                    umsehen: tuple[list[str], dict[str, str]] | None = None) -> dict[str, Any]:
    label, url = _chip(gerendert)
    schritt: dict[str, Any] = {"id": sid_, "typ": "seite", "text": _text(gerendert), "url": url,
                               "label": label, "ankunft": [ankunft], "abweichung": nudge}
    if umsehen:
        schritt["umsehen"] = {"muster": umsehen[0], "text": umsehen[1]}
    schritt["weiter"] = weiter
    return schritt


def erzeugen(cfg: dict[str, Any]) -> dict[str, Any]:
    gruppen = [g["id"] for g in cfg["groups"]]
    unsicher_label = {s: localize(cfg, s)["steps"]["group"]["unsure_label"] for s in SPRACHEN}
    nudge = _text(_je_sprache(cfg, "intro", art="nudge"))
    explore = _text(_je_sprache(cfg, "solutions", gruppen[0], art="explore"))
    kontakt_pfad = tour._norm_path(cfg["contact_hub"])

    # ── Einstieg je Seite (detect_entry) ──────────────────────────────────────────────────
    je_ziel: dict[str, list[str]] = {}
    for pfad, (schritt, gruppe) in einstiege(cfg).items():
        if schritt == "solutions":
            je_ziel.setdefault(f"einstieg_{sid(gruppe)}", []).append(pfad)
    einstieg_gruppen = [g for g in gruppen if f"einstieg_{sid(g)}" in je_ziel]
    wo: list[dict[str, Any]] = [{"wenn_seite": [tour._norm_path(cfg["home_path"])],
                                 "dann": "gruppe"}]
    for g in einstieg_gruppen:
        pfade = je_ziel[f"einstieg_{sid(g)}"]
        for i in range(0, len(pfade), seiten_muster.MAX_MUSTER):
            wo.append({"wenn_seite": pfade[i:i + seiten_muster.MAX_MUSTER],
                       "dann": f"einstieg_{sid(g)}"})
    wo += [{"wenn_seite": [kontakt_pfad + "/*"], "dann": "kontakt"}, {"sonst": "intro"}]
    schritte: list[dict[str, Any]] = [{"id": "wo", "typ": "verzweigung", "weiter": wo}]

    # ── Intro → Startseite ────────────────────────────────────────────────────────────────
    adv, _, _ = tour.expected("intro", "", cfg)
    schritte.append(_seiten_schritt("intro", _je_sprache(cfg, "intro"), "gruppe", nudge, adv))

    # ── Gruppenwahl; der erste Fehlversuch zeigt den Hilfetext, der zweite beendet die Führung
    # (endet_bei_text) — wie die Tour. „Bin mir nicht sicher“ ist dort ein Fehlversuch, keine
    # Wahl: ein Chip, der wie getippt zählt (G2a, ``text_antworten``).
    optionen = []
    for g in cfg["groups"]:
        optionen.append({"id": sid(g["id"]),
                         "label": {s: localize(cfg, s)["groups"][gruppen.index(g["id"])]["label"]
                                   for s in SPRACHEN},
                         "ziel": "zur_gruppenseite",
                         "synonyme": [w for w in dict.fromkeys(g.get("synonyms") or [])
                                      if len(w) >= 3]})
    schritte.append({"id": "gruppe", "typ": "nachricht", "text": _text(_je_sprache(cfg, "group")),
                     "schreibt": "gruppe", "optionen": optionen,
                     "text_antworten": [{"label": unsicher_label}],
                     "kein_treffer": _text(_je_sprache(cfg, "group", art="unsure"))})

    # ── Zielgruppenseite je Gruppe ────────────────────────────────────────────────────────
    schritte.append({"id": "zur_gruppenseite", "typ": "verzweigung", "weiter": [
        *({"wenn_gewaehlt": sid(g), "dann": f"seite_{sid(g)}"} for g in gruppen),
        {"sonst": "kontakt"}]})   # ohne Wahl (nicht erreichbar): zum Ziel, kein Rückweg
    for g in gruppen:
        adv, _, _ = tour.expected("group_page", g, cfg)
        schritte.append(_seiten_schritt(f"seite_{sid(g)}", _je_sprache(cfg, "group_page", g),
                                        "inhalte", nudge, adv))

    # ── Zwischenstopp Bildungsinhalte (ein Schritt für alle; {group} → {wahl.gruppe}) ─────
    adv, _, _ = tour.expected("content", gruppen[0], cfg)
    schritte.append(_seiten_schritt("inhalte", {
        s: tour.render("content", _mit_platzhalter(localize(cfg, s)), "__wahl__")
        for s in SPRACHEN}, "zu_loesungen", nudge, adv))
    schritte.append({"id": "zu_loesungen", "typ": "verzweigung", "weiter": [
        *({"wenn_gewaehlt": sid(g), "dann": f"loesungen_{sid(g)}"} for g in gruppen),
        {"sonst": "kontakt"}]})

    # ── Lösungen je Gruppe, und derselbe Halt beim Einstieg mitten drin ───────────────────
    def loesungen(sid_: str, g: str, art: str) -> dict[str, Any]:
        adv, umschau, _ = tour.expected("solutions", g, cfg)
        schritt = _seiten_schritt(sid_, _je_sprache(cfg, "solutions", g, art), "kontakt", nudge,
                                  adv, (list(dict.fromkeys(umschau)), explore))
        if art == "entry":
            # Review G2 (MINOR 3): auf eine Wendung hin zeigt die Tour den Schritt neu gerendert
            # (``wiederholen``: ``kind="normal"``) — die Lösungen, nicht die Einstiegsbegrüßung
            schritt["text_erneut"] = _text(_je_sprache(cfg, "solutions", g))
        return schritt

    schritte += [loesungen(f"loesungen_{sid(g)}", g, "normal") for g in gruppen]
    schritte += [loesungen(f"einstieg_{sid(g)}", g, "entry") for g in einstieg_gruppen]

    # ── Mitmach-Seite (Ziel) ──────────────────────────────────────────────────────────────
    schritte.append({"id": "kontakt", "typ": "ende", "text": _text(_je_sprache(cfg, "contact"))})

    phrasen = list(dict.fromkeys(p.lower() for p in cfg["trigger_phrases"] if len(p) >= 3))
    return {
        "id": "fuehrung",
        "titel": {"de": "Führung durch WLO", "en": "Tour of WLO"},
        "beschreibung": ("Nachbau der eingebauten Web-Tour mit denselben Texten und "
                         "Verzweigungen: Selbstzuordnung, die Seite der eigenen Gruppe, die "
                         "Bildungsinhalte, passende Angebote und am Ende die Mitmach-Seite. Steigt "
                         "wie die Tour mitten ein, wenn die Person schon auf einer Zielgruppen-, "
                         "Angebots- oder Mitmach-Seite ist."),
        "wann": ["Die Person möchte WLO kennenlernen, eine Führung über die Webseite oder sucht "
                 "den Weg zum Mitmachen"],
        "aktiv": False,
        "endet_bei_text": True,
        "tour_chip": True,        # Review G2 (MINOR 7): der Tour-Chip der Begrüßung startet ihn
        "ausloeser": [{"art": "knopf"},
                      *({"art": "text", "wendungen": phrasen[i:i + 10]}
                        for i in range(0, len(phrasen), 10))],
        "schritte": schritte,
        "tests": _tests(cfg),
    }


def _mit_platzhalter(cfg: dict[str, Any]) -> dict[str, Any]:
    """Eine Gruppe ``__wahl__`` mit dem Label ``{wahl.gruppe}`` — der Zwischenstopp ist ein
    Schritt für alle Gruppen, der Ablauf setzt die Beschriftung der Wahl in der Sprache ein."""
    erste = cfg["groups"][0]
    return {**cfg, "groups": [*cfg["groups"],
                              {**erste, "id": "__wahl__", "label": "{wahl.gruppe}"}]}


def _tests(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    gruppen = [g["id"] for g in cfg["groups"]]
    erste = sid(gruppen[0])
    return [
        {"name": "Von der Startseite mit Chip bis zur Anfrage", "seite": "/home/",
         "eingaben": [{"bei": "gruppe", "option": erste},
                      {"bei": f"seite_{erste}", "seite": "/home/redaktionen/"},
                      {"bei": "inhalte", "seite": "/bildungsinhalte/"},
                      {"bei": f"loesungen_{erste}", "seite": "/mitmachen/"}],
         "erwartet": {"weg": ["wo", "gruppe", "zur_gruppenseite", f"seite_{erste}", "inhalte",
                              "zu_loesungen", f"loesungen_{erste}", "kontakt"],
                      "status": "fertig"}},
        {"name": "Getippte Gruppe trifft wie in der Tour über Synonyme", "seite": "/home/",
         "eingaben": [{"bei": "gruppe", "text": "Ich bin Lehrer"}],
         "erwartet": {"weg": ["wo", "gruppe", "zur_gruppenseite", "seite_lehrkraft"],
                      "ende": "seite_lehrkraft"}},
        {"name": "Unbekannte Seite: erst zur Startseite", "seite": "/impressum/",
         "erwartet": {"status": "wartet_seite", "ende": "intro"}},
        {"name": "Bin mir nicht sicher: Hilfetext, die Wahl gilt weiter", "seite": "/home/",
         "eingaben": [{"bei": "gruppe", "text": "Bin mir nicht sicher"},
                      {"bei": "gruppe", "option": erste}],
         "erwartet": {"weg": ["wo", "gruppe", "zur_gruppenseite", f"seite_{erste}"],
                      "ende": f"seite_{erste}"}},
        {"name": "Auf einer Zielgruppenseite: Einstieg bei den Lösungen",
         "seite": "/home/redaktionen/",
         "erwartet": {"weg": ["wo", "einstieg_redaktionen"], "status": "wartet_seite",
                      "ende": "einstieg_redaktionen"}},
        {"name": "Auf einer Angebotsseite: Einstieg bei der Gruppe, die es zuerst nennt",
         "seite": "/angebote/bildungs-api/",
         "erwartet": {"weg": ["wo", "einstieg_abnehmer"], "ende": "einstieg_abnehmer"}},
        {"name": "Schon auf der Mitmach-Seite", "seite": "/mitmachen/",
         "erwartet": {"weg": ["wo", "kontakt"], "status": "fertig"}},
    ]


KOPF = """\
# Ablauf „Führung durch WLO“ — Nachbau der eingebauten Web-Tour mit denselben Texten und
# Verzweigungen. ERZEUGT von backend/scripts/fuehrung_aus_tour.py aus 01-base/website-tour.yaml
# (die Texte kommen aus domain/tour.render) — nicht von Hand ändern, sondern das Skript neu laufen
# lassen. tests/test_fuehrung_wie_tour.py vergleicht beide.
#
# Das Skript liest den Seed website-tour.yaml, nicht eine im Studio geänderte Tour: Ändert die
# Redaktion die Tour im Studio, bleibt die Führung, bis jemand den Seed nachzieht und das Skript
# neu laufen lässt.
#
# Adressen wie die Tour (FS-1, Entscheid 20.11. abends): jeder seite-Schritt trägt die volle Adresse
# (base_host der Tour + Pfad), ebenso die Links in den Texten — im Studio je Schritt frei änderbar
# (auch auf eine andere Domain, etwa das Repositorium). ankunft und die Umschau-Muster bleiben
# Pfade: die Seite meldet das Widget ohne Host. Ein relativer Pfad (/home/) bleibt erlaubt; er
# öffnet die Seite auf dem Host, auf dem das Widget läuft.
#
# Was eine Führung als Ablauf anders macht als die eingebaute Tour:
# - Die Ablauf-Leiste („Schritt n von m“, „Ablauf abbrechen“) steht über dem Chat.
# - Die Antworten tragen nicht das Etikett „KI-generierte Antwort“ (fester Text der Redaktion).
# Sonst Zug für Zug wie die Tour (tests/test_fuehrung_durchspiel.py): „Bin mir nicht sicher“ zählt
# wie getippt (text_antworten), ein Seitenwechsel in der Gruppenwahl zeigt die Frage erneut, der
# Tour-Chip (tour_chip) beginnt neu an der aktuellen Seite, eine Wendung zeigt den wartenden
# Schritt neu gerendert wie die Tour (text_erneut) — Plan 2026-11-20, G2a–G2d und Review G2.
#
# Aus, bis die Redaktion sie einschaltet (aktiv). Eingeschaltet ersetzt sie die eingebaute Tour
# (Paket A, FS-3): Tour-Chip der Begrüßung und getippte Bitten starten dann diesen Ablauf, auch wenn
# die Tour unter „Tour & Lotse“ noch an ist; ausgeschaltet gilt wieder die eingebaute Tour.
"""


def main(argv: list[str] | None = None) -> None:
    from boerdi.domain.config_models.ablauf import AblaufArea
    from boerdi.services.ablauf import seiten_hosts
    from boerdi.services.ablauf.pruefung import pruefe

    parser = argparse.ArgumentParser(
        description="Die Führung als Ablauf aus der eingebauten Web-Tour erzeugen.")
    parser.add_argument("--base-host", metavar="https://HOST",
                        help="Host der Zielseite statt des base_host der Tour (Produktion)")
    args = parser.parse_args(argv)
    try:
        cfg = tour_config(args.base_host)
    except ValueError as fehler:
        parser.error(str(fehler))           # endet mit Code 2, schreibt nichts
    ablauf = erzeugen(cfg)
    geprueft = AblaufArea.model_validate(ablauf)
    # Review 16.11., m6: an den Grenzen der Prüfung (seit 21.11. 60 Schritte, 12 Optionen,
    # 10 Muster) — eine weitere Gruppe in der Tour ergäbe einen ungültigen Ablauf; dann nichts
    # schreiben
    if befunde := pruefe(geprueft):
        raise SystemExit("Die erzeugte Führung besteht die Prüfung nicht:\n- "
                         + "\n- ".join(befunde))
    ZIEL.write_text(KOPF + yaml.safe_dump(ablauf, allow_unicode=True, sort_keys=False, width=100),
                    encoding="utf-8")
    print("Schritte:", len(ablauf["schritte"]))
    # Befund 8: wohin die Führung zeigt, steht nach jedem Lauf da (Testseite oder Produktion?)
    print("Hosts:", ", ".join(f"{h} ({n} Schritte)"
                              for h, n in seiten_hosts.je_host(geprueft).items()))


if __name__ == "__main__":
    main()
