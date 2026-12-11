"""Der Seed der Führung (``seeds/06-ablaeufe/fuehrung.yaml``).

Bis Plan 2026-12-11 entstand er aus der eingebauten Web-Tour (``scripts/fuehrung_aus_tour.py``,
Rückmeldung 16.11.) und wurde gegen sie geprüft. Seit dem Rückbau ist er die Quelle; die Tour lebt
nur noch als Mitschrift (``tests/fixtures/fuehrung-mitschrift.json``) — Einstieg je Seite und die
getippte Gruppe hier, die Züge in ``test_fuehrung_durchspiel``.
"""

from __future__ import annotations

import importlib.util
import pathlib
import re

import pytest
import yaml

from boerdi.domain import seiten_muster, startchips
from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services.ablauf import ausloeser, fortschritt, treiber
from tests.test_fuehrung_durchspiel import MITSCHRIFT, ROH

_BACKEND = pathlib.Path(__file__).parents[1]
ABLAUF = AblaufArea.model_validate(ROH)
SCHRITT = {s.id: s for s in ABLAUF.schritte}


def test_fs1_volle_adressen_auf_einem_host():
    """FS-1 (Plan 2026-11-20, F0; Entscheid 20.11. abends): die Führung trägt volle Adressen — der
    Chip „Zur Startseite“ öffnete sonst ``/home/`` auf dem Host des Chatbots (404) statt auf der
    Zielseite. Kein Basis-Feld: jede Adresse steht ganz am Schritt, alle auf demselben Host."""
    seiten = [s for s in ABLAUF.schritte if s.typ == "seite"]
    [basis] = {re.match(r"^https://[^/]+", s.url).group(0) for s in seiten}
    texte = [t for s in ABLAUF.schritte
             for feld in (s.text, s.text_erneut, s.kein_treffer, s.abweichung,
                          s.umsehen.text if s.umsehen else None)
             for t in (feld or {}).values()]
    ziele = [z for t in texte for z in re.findall(r"\]\(([^)]+)\)", t)]
    assert ziele and all(z.startswith(basis + "/") for z in ziele)
    # … die Ankunft bleibt am Pfad: die Seite meldet das Widget ohne Host
    assert all(m.startswith("/") for s in seiten for m in s.ankunft)


@pytest.mark.parametrize("seite", sorted(MITSCHRIFT["einstiege"]))
def test_der_einstieg_wie_in_der_tour(seite):
    ziel = next(r.dann or r.sonst for r in SCHRITT["wo"].weiter
                if r.sonst or seiten_muster.passt(seite, r.wenn_seite or []))
    assert ziel == MITSCHRIFT["einstiege"][seite]


@pytest.mark.parametrize("schluessel", sorted(MITSCHRIFT["getippt"]))
def test_getippte_gruppe_trifft_wie_in_der_tour(schluessel):
    """m1: der Teilwort-Treffer sieht nur die Beschriftung der Zugsprache — wie die Tour."""
    sprache, satz = schluessel.split("|", 1)
    assert (treiber.wahl_aus_text(SCHRITT["gruppe"], satz, sprache)
            == MITSCHRIFT["getippt"][schluessel])


def test_die_leiste_springt_nach_der_gruppenwahl_nicht():
    """m5: auf „Schritt n“ der Gruppenwahl folgt „Schritt n+1“ (der Hilfetext steht seit G2a am
    Schritt selbst, ``kein_treffer``)."""
    n, m = fortschritt.position(ABLAUF, "gruppe")
    assert fortschritt.position(ABLAUF, "seite_lehrkraft") == (n + 1, m)


@pytest.mark.parametrize("satz", [
    "Führe mich systematisch durch die Webseite.",   # der Text des früheren Tour-Chips
    "Führe mich durch die Webseite", "führ mich durch die seite", "Führung starten",
    "Starte die Webseitenführung", "Kannst du eine Führung durch die Webseite machen?",
])
def test_rueckmeldung_20_11_getippte_fuehrung_startet_den_ablauf(satz):
    """Rückmeldung 20.11.: „Führung“ getippt startete den Ablauf nicht — die Wendungen kannten nur
    „fuehre mich“ (ohne Umlaut) und „Tour“."""
    assert ausloeser.trifft_text(ABLAUF, satz)


@pytest.mark.parametrize("satz", ["Führe mich zu Material über Bruchrechnung",
                                  "Wer hat die Führung im Projekt?"])
def test_rueckmeldung_20_11_kein_fehlalarm(satz):
    assert not ausloeser.trifft_text(ABLAUF, satz)


def test_die_begruessung_bietet_die_fuehrung_als_startchip():
    """Plan 2026-12-11 (E1): der frühere Tour-Chip ist ein Startchip der Begrüßung, der diesen
    Ablauf startet — der Ablauf ist ab Werk an und braucht keine Pflichtangaben."""
    welcome = yaml.safe_load((_BACKEND / "seeds" / "01-base" / "welcome-config.yaml")
                             .read_text(encoding="utf-8"))["welcome"]
    assert "start_chips" in welcome and not startchips.ALTE_FELDER & welcome.keys()
    assert startchips.erster_ablauf(startchips.chips(welcome)) == ABLAUF.id
    assert ABLAUF.aktiv and ausloeser.per_knopf(ABLAUF)


# ── F0/A-Review (Plan 2026-11-20), Befund 8: der Host der Zielseite ────────────────────────────
# Der Werks-Seed trägt die Adressen der Testseite. Für die Produktion stellt
# ``scripts/fuehrung_host.py --base-host`` alle Adressen auf den Host der echten Seite um.

_spec = importlib.util.spec_from_file_location("fuehrung_host",
                                               _BACKEND / "scripts" / "fuehrung_host.py")
host_skript = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(host_skript)
_TEST_HOST = host_skript.bisherige_herkunft(ROH)


@pytest.mark.parametrize(("wert", "erwartet"), [
    ("https://wirlernenonline.de", "https://wirlernenonline.de"),
    ("https://WirLernenOnline.de/", "https://wirlernenonline.de"),      # Schrägstrich am Ende
    ("https://wlo.example:8443", "https://wlo.example:8443"),
    ("https://xn--mller-kva.example", "https://xn--mller-kva.example"),   # Umlaut als Punycode
    ("https://[2001:db8::1]:8443", "https://[2001:db8::1]:8443"),
])
def test_befund_8_base_host_ist_eine_https_herkunft(wert, erwartet):
    assert host_skript.basis_host(wert) == erwartet


@pytest.mark.parametrize("wert", [
    "http://wirlernenonline.de", "wirlernenonline.de", "https://", "https://wlo.de/home/",
    "https://wlo.de?x=1", "https://wlo.de#a", "https://nutzer:geheim@wlo.de", "https://wlo .de",
    "https://wlo.de:keinport", "",
    # Zweites F0/A-Review, Befund 5: im Host-Teil nur Host-Zeichen
    "https://host\\evil.de", "https://host|x", "https://host:", "https://wlo.de:",
    "https://wlo​.de", "https://wlo.de​", "https://﻿wlo.de", "https://Kiwi.de",
    "https://müller.de", "https://wlo_x.de", "https://-wlo.de", "https://wlo.de.", "https://[::1",
])
def test_befund_8_base_host_weist_anderes_ab(wert):
    with pytest.raises(ValueError):
        host_skript.basis_host(wert)


def test_der_werks_seed_zeigt_auf_die_testseite():
    assert _TEST_HOST == "https://wp-test.wirlernenonline.de"


def test_befund_8_das_skript_stellt_jede_adresse_um_und_nennt_die_hosts(tmp_path, monkeypatch,
                                                                       capsys):
    ziel = tmp_path / "fuehrung.yaml"
    seed = (_BACKEND / "seeds" / "06-ablaeufe" / "fuehrung.yaml").read_text(encoding="utf-8")
    ziel.write_text(seed, encoding="utf-8")
    monkeypatch.setattr(host_skript, "ZIEL", ziel)

    host_skript.main(["--base-host", "https://wirlernenonline.de"])
    aus = capsys.readouterr().out
    assert "Hosts: wirlernenonline.de (" in aus and "wp-test" not in aus
    neu = ziel.read_text(encoding="utf-8")
    assert "wp-test" not in neu.split("id: fuehrung", 1)[1]
    assert neu.split("id: fuehrung", 1)[0] == seed.split("id: fuehrung", 1)[0]   # Kopf bleibt
    # sonst dieselbe Führung: nur der Host unterscheidet sie vom Seed
    assert yaml.safe_load(neu.replace("https://wirlernenonline.de", _TEST_HOST)) == ROH


def test_der_tausch_trifft_nur_die_ganze_herkunft():
    text = "a https://alt.de/x b (https://alt.de) c https://alt.de.evil/ d https://alt.dex"
    assert host_skript.host_tauschen(text, "https://alt.de", "https://neu.de") == (
        "a https://neu.de/x b (https://neu.de) c https://alt.de.evil/ d https://alt.dex")


def test_befund_8_ein_ungueltiger_host_schreibt_nichts(tmp_path, monkeypatch, capsys):
    ziel = tmp_path / "fuehrung.yaml"
    monkeypatch.setattr(host_skript, "ZIEL", ziel)
    with pytest.raises(SystemExit) as fehler:
        host_skript.main(["--base-host", "http://wirlernenonline.de"])
    assert fehler.value.code == 2 and not ziel.exists()
    assert "https" in capsys.readouterr().err
