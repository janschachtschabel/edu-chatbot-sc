"""Wohin die Seiten eines Ablaufs führen — zwei Hinweise der Prüfung (F0/A-Review, Plan 2026-11-20).

Seit FS-1 trägt jeder ``seite``-Schritt die volle Adresse. Zwei Dinge sah die Redaktion danach
nicht:

- **Welcher Host** (Befund 8): die Werks-Führung zeigt auf die Testseite, weil die Tour es tut.
  :func:`warnungen` nennt die Hosts der Chips und der Links in den Texten mit der Zahl der
  Schritte („Seiten führen zu: wp-test.wirlernenonline.de (33 Schritte)“).
- **Ob das Widget hinführt** (Befund 9): ``pruefung.url_ok`` nimmt jede ``https``-Adresse, das
  Widget navigiert aber nur zu vertrauten Hosts (``resolveGuideNavUrl``) und verweigert den Rest
  still. Vertraut sind dort die Kern-Domains (:data:`KERN_DOMAINS`), die „Vertrauten Domains“ des
  Studios (Tour & Lotse) und, was die Einbettung mit ``trusted-domains`` freigibt — das Letzte
  kennt das Backend nicht, darum ein Hinweis („kann blockiert werden“), kein Befund.

Beide sperren das Speichern nicht. Eigenes Modul statt weiterer Zeilen in ``pruefung``: es liest
Konfiguration (die vertrauten Domains), die Prüfung der Form tut das nicht.
"""

from __future__ import annotations

import re
from typing import Final
from urllib.parse import urlsplit

from boerdi.domain.config_models.ablauf import AblaufArea, Schritt
from boerdi.services.ablauf.pruefung_texte import t as _t
from boerdi.services.config_loader.safety import load_guide_mode_config

#: Die Domains, die das Widget IMMER als vertraut behandelt — wortgleich mit
#: ``CORE_TRUSTED_DOMAINS`` in ``frontend/projects/ui/src/session/trusted-host.ts``. Die einzige
#: Stelle im Backend; ``tests/test_ablauf_seiten_hosts.py`` liest die TS-Datei und schlägt fehl,
#: wenn die beiden Listen auseinanderlaufen.
KERN_DOMAINS: Final = ("openeduhub.net", "wirlernenonline.de", "openeduhub.de",
                       "wissenlebtonline.de")
#: So viele Schritte nennt der Hinweis zu einem fremden Host beim Namen.
_GENANNT: Final = 3
#: Eine volle Adresse in einem Text — bis zum Leerraum bzw. zum Ende des Markdown-Links.
_ADRESSE: Final = re.compile(r"https?://[^\s<>()\[\]|\"']+", re.IGNORECASE)


def ist_vertraut(host: str, domains: list[str] | tuple[str, ...]) -> bool:
    """Wie ``isTrustedHost`` des Widgets: genau ein Eintrag oder eine Unterdomain davon; ``*.``
    vor einem Eintrag zählt wie ohne. Leere Liste oder leerer Host: nicht vertraut."""
    h = (host or "").lower()
    if not h:
        return False
    for eintrag in domains:
        e = (eintrag or "").lower().removeprefix("*.")
        if e and (h == e or h.endswith("." + e)):
            return True
    return False


def vertraute_domains() -> list[str]:
    """Was das Widget ohne Zutun der Einbettung kennt: die Kern-Domains und die „Vertrauten
    Domains“ des Studios (``guide_mode.trusted_domains`` bzw. ``GUIDE_TRUSTED_DOMAINS``)."""
    return [*KERN_DOMAINS, *(load_guide_mode_config().get("trusted_domains") or [])]


def _host(adresse: str | None) -> str:
    """Der Host einer vollen Adresse, klein — leer bei einem Pfad oder Unlesbarem."""
    try:
        return (urlsplit((adresse or "").strip()).hostname or "").lower()
    except ValueError:
        return ""


def _text_hosts(s: Schritt) -> list[str]:
    """Die Hosts der Links in den Texten eines Schritts (Text, Umschau, Hinweise)."""
    felder = (s.text, s.text_erneut, s.kein_treffer, s.abweichung,
              s.umsehen.text if s.umsehen else None)
    return [h for feld in felder for text in (feld or {}).values()
            for adresse in _ADRESSE.findall(text or "") if (h := _host(adresse))]


def je_host(ablauf: AblaufArea) -> dict[str, int]:
    """Host → in wie vielen Schritten er vorkommt (Chip oder Link im Text; je Schritt einmal).
    Die häufigsten zuerst, bei gleicher Zahl in der Reihenfolge des Ablaufs."""
    zahl: dict[str, int] = {}
    for s in ablauf.schritte:
        chip = [_host(s.url)] if s.typ == "seite" else []
        for h in dict.fromkeys(h for h in [*chip, *_text_hosts(s)] if h):
            zahl[h] = zahl.get(h, 0) + 1
    return dict(sorted(zahl.items(), key=lambda paar: -paar[1]))


def _fremde_chips(ablauf: AblaufArea) -> dict[str, list[str]]:
    """Host → Schritte, deren Chip zu einem Host führt, den das Widget nicht von sich aus kennt."""
    domains = vertraute_domains()
    fremd: dict[str, list[str]] = {}
    for s in ablauf.schritte:
        if s.typ == "seite" and (h := _host(s.url)) and not ist_vertraut(h, domains):
            fremd.setdefault(h, []).append(s.id)
    return fremd


def warnungen(ablauf: AblaufArea, lang: str = "de") -> list[str]:
    """Die Hinweise zu den Hosts eines Ablaufs — leer, wenn er nur Pfade trägt."""
    hosts = je_host(ablauf)
    if not hosts:
        return []
    hinweise = [_t(lang, "seiten_hosts", liste=", ".join(
        _t(lang, "seiten_host_eins" if n == 1 else "seiten_host_mehr", h=h, n=n)
        for h, n in hosts.items()))]
    for h, schritte in _fremde_chips(ablauf).items():
        genannt = ", ".join(schritte[:_GENANNT]) + (" …" if len(schritte) > _GENANNT else "")
        hinweise.append(_t(lang, "seite_host_fremd", h=h, s=genannt))
    return hinweise
