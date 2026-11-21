"""F0/A-Review (Plan 2026-11-20), Befunde 8 und 9: wohin die Seiten eines Ablaufs führen.

- Befund 8: die Werks-Führung trägt die Adressen der Testseite (``wp-test``). Die Prüfung nennt die
  Hosts der ``seite``-Schritte und der Links in den Texten — wer prüft, sieht, wohin es geht.
- Befund 9: die Prüfung nimmt jede ``https``-Adresse, das Widget führt aber nur zu vertrauten
  Hosts (``frontend/projects/ui/src/session/trusted-host.ts``) und verweigert den Rest still. Ein
  Hinweis nennt Hosts außerhalb der vertrauten Domains. Die Kernliste steht im Backend an EINER
  Stelle; ein Test vergleicht sie mit dem Widget.

Beide Hinweise sperren das Speichern nicht.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from boerdi.domain.config_models.ablauf import AblaufArea
from boerdi.services.ablauf import seiten_hosts
from boerdi.services.ablauf.pruefung import pruefe

_WIDGET = (Path(__file__).resolve().parents[2] / "frontend" / "projects" / "ui" / "src"
           / "session" / "trusted-host.ts")
_ENDE = {"id": "ende", "typ": "ende", "text": {"de": "Angekommen."}}


def _seite(id_: str, url: str, **mehr) -> dict:
    return {"id": id_, "typ": "seite", "text": {"de": "Schau dir die Seite an."}, "url": url,
            "label": {"de": "Zur Seite"}, **mehr}


def _ablauf(*schritte: dict) -> AblaufArea:
    return AblaufArea.model_validate({"id": "fuehrung", "titel": {"de": "Führung"}, "aktiv": True,
                                      "ausloeser": [{"art": "knopf"}],
                                      "schritte": [*schritte, _ENDE]})


@pytest.fixture
def vertraut(monkeypatch):
    """Die „Vertrauten Domains“ des Studios (Tour & Lotse) — ohne gebundene Konfiguration."""
    def setzen(*domains: str) -> None:
        monkeypatch.setattr(seiten_hosts, "load_guide_mode_config",
                            lambda: {"trusted_domains": list(domains)})
    setzen()
    return setzen


# ── die Kernliste: eine Stelle im Backend, gleich dem Widget ───────────────────────────────────

def test_die_kern_domains_sind_die_des_widgets():
    """Läuft die Liste des Widgets weiter, ohne dass das Backend folgt, warnte die Prüfung vor
    Hosts, die das Widget längst kennt — oder schwiege zu solchen, die es nicht mehr kennt."""
    quelle = _WIDGET.read_text(encoding="utf-8")
    block = re.search(r"CORE_TRUSTED_DOMAINS\b[^=]*=\s*\[(.*?)\]", quelle, re.S)
    assert block, "CORE_TRUSTED_DOMAINS nicht gefunden — hat das Widget die Liste verlegt?"
    assert re.findall(r"'([^']+)'", block.group(1)) == list(seiten_hosts.KERN_DOMAINS)


@pytest.mark.parametrize(("host", "domains", "erwartet"), [
    ("wp-test.wirlernenonline.de", ["wirlernenonline.de"], True),      # Unterdomain
    ("wirlernenonline.de", ["*.wirlernenonline.de"], True),            # ``*.`` zählt wie ohne
    ("WP-Test.WirLernenOnline.de", ["wirlernenonline.de"], True),
    ("boesewirlernenonline.de", ["wirlernenonline.de"], False),        # kein Teilwort
    ("wirlernenonline.de.example.org", ["wirlernenonline.de"], False),
    ("example.org", [], False),
    ("", ["example.org"], False),
])
def test_vertraut_wie_der_abgleich_des_widgets(host, domains, erwartet):
    """Wie ``isTrustedHost``: genau der Eintrag oder eine Unterdomain davon."""
    assert seiten_hosts.ist_vertraut(host, domains) is erwartet


# ── Befund 8: die Hosts stehen in der Prüfung ──────────────────────────────────────────────────

def test_der_hinweis_nennt_jeden_host_mit_der_zahl_der_schritte(vertraut):
    ablauf = _ablauf(
        _seite("a", "https://wp-test.wirlernenonline.de/home/"),
        _seite("b", "https://wp-test.wirlernenonline.de/mitmachen/", text={
            "de": "Mehr im [Repositorium](https://repository.staging.openeduhub.net/edu-sharing/).",
            "en": "More in the [repository](https://repository.staging.openeduhub.net/edu-sharing/)."}),
        _seite("c", "/angebote/"),                                      # relativ: kein Host
        {"id": "n", "typ": "nachricht", "weiter": "ende", "text": {
            "de": "Siehe [Startseite](https://wp-test.wirlernenonline.de/home/)."}},
    )
    assert not pruefe(ablauf)
    assert seiten_hosts.je_host(ablauf) == {"wp-test.wirlernenonline.de": 3,
                                            "repository.staging.openeduhub.net": 1}
    assert seiten_hosts.warnungen(ablauf, "de") == [
        "Seiten führen zu: wp-test.wirlernenonline.de (3 Schritte), "
        "repository.staging.openeduhub.net (1 Schritt)"]
    assert seiten_hosts.warnungen(ablauf, "en") == [
        "Pages lead to: wp-test.wirlernenonline.de (3 steps), "
        "repository.staging.openeduhub.net (1 step)"]


def test_ein_schritt_zaehlt_je_host_einmal(vertraut):
    """Chip, Umschau-Text und Hinweis desselben Schritts nennen dieselbe Seite oft mehrfach."""
    ablauf = _ablauf(_seite(
        "a", "https://wirlernenonline.de/home/", ankunft=["/home"],
        abweichung={"de": "Bitte zur [Startseite](https://wirlernenonline.de/home/)."},
        umsehen={"muster": ["/angebote/*"],
                 "text": {"de": "Schau dich um: https://wirlernenonline.de/angebote/."}}))
    assert seiten_hosts.je_host(ablauf) == {"wirlernenonline.de": 1}


def test_nur_relative_pfade_ergeben_keinen_hinweis(vertraut):
    assert seiten_hosts.warnungen(_ablauf(_seite("a", "/home/")), "de") == []


def test_die_werks_fuehrung_nennt_ihren_host(vertraut):
    """Der Anlass: der Seed trägt die Adressen der Testseite — beim Prüfen steht es da."""
    import yaml

    roh = yaml.safe_load((Path(__file__).resolve().parents[1] / "seeds" / "06-ablaeufe"
                          / "fuehrung.yaml").read_text(encoding="utf-8"))
    basis = yaml.safe_load((Path(__file__).resolve().parents[1] / "seeds" / "01-base"
                            / "website-tour.yaml").read_text(encoding="utf-8"))
    host = basis["website_tour"]["base_host"].removeprefix("https://")
    [hinweis] = seiten_hosts.warnungen(AblaufArea.model_validate(roh), "de")
    assert hinweis.startswith(f"Seiten führen zu: {host} (") and "Schritte)" in hinweis


# ── Befund 9: Hosts, die das Widget nicht von sich aus kennt ───────────────────────────────────

def test_ein_fremder_host_am_chip_bekommt_einen_hinweis(vertraut):
    vertraut("*.partner.example")                # „Vertraute Domains“ im Studio
    ablauf = _ablauf(
        _seite("wlo", "https://wp-test.wirlernenonline.de/home/"),        # Kern-Domain
        _seite("partner", "https://www.partner.example/"),                # im Studio vertraut
        _seite("fremd", "https://fremd.example.org/a"),
        _seite("fremd2", "https://fremd.example.org/b", text={
            # ein Link im Text ist kein Chip: ihn öffnet der Browser, das Widget sperrt ihn nicht
            "de": "Siehe [dort](https://anders.example.net/)."}),
    )
    assert not pruefe(ablauf)                    # die Adresse selbst bleibt gültig (kein Befund)
    de = [h for h in seiten_hosts.warnungen(ablauf, "de") if "blockiert" in h]
    assert len(de) == 1
    assert "fremd.example.org" in de[0] and "fremd, fremd2" in de[0]
    assert "anders.example.net" not in de[0] and "partner.example" not in de[0]
    assert "Vertraute Domains" in de[0] and "trusted-domains" in de[0]
    en = [h for h in seiten_hosts.warnungen(ablauf, "en") if "blocked" in h]
    assert len(en) == 1 and "fremd.example.org" in en[0]


def test_kern_domains_und_relative_pfade_bleiben_ohne_hinweis(vertraut):
    ablauf = _ablauf(_seite("a", "https://wirlernenonline.de/home/"),
                     _seite("b", "https://repository.staging.openeduhub.net/edu-sharing/"),
                     _seite("c", "/mitmachen/"))
    assert not [h for h in seiten_hosts.warnungen(ablauf, "de") if "blockiert" in h]


def test_viele_schritte_an_einem_fremden_host_bleiben_ein_kurzer_hinweis(vertraut):
    ablauf = _ablauf(*(_seite(f"s{i}", f"https://fremd.example.org/{i}") for i in range(6)))
    [hinweis] = [h for h in seiten_hosts.warnungen(ablauf, "de") if "blockiert" in h]
    assert "s0, s1, s2 …" in hinweis and "s5" not in hinweis


# ── an der Prüfung im Studio ───────────────────────────────────────────────────────────────────

def test_pruefen_im_studio_zeigt_die_hinweise(monkeypatch, vertraut):
    from fastapi.testclient import TestClient

    from boerdi.main import create_app
    from boerdi.settings import get_settings

    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-hosts")
    monkeypatch.delenv("BOERDI_ALLOW_OPEN_ADMIN", raising=False)
    get_settings.cache_clear()
    try:
        ablauf = _ablauf(_seite("fremd", "https://fremd.example.org/a"))
        r = TestClient(create_app(), raise_server_exceptions=False).post(
            "/api/config/ablauf-pruefen", json=ablauf.model_dump(mode="json", exclude_none=True),
            headers={"X-Studio-Key": "k-studio-hosts"})
    finally:
        get_settings.cache_clear()
    assert r.status_code == 200, r.text
    assert r.json()["befunde"] == []
    warnungen = r.json()["warnungen"]
    assert "Seiten führen zu: fremd.example.org (1 Schritt)" in warnungen
    assert any("blockiert" in w for w in warnungen)
