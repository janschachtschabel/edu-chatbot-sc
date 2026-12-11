"""Die Führung (``seeds/06-ablaeufe/fuehrung.yaml``) auf einen anderen Host umstellen.

Bis Plan 2026-12-11 entstand die Führung aus der eingebauten Web-Tour (``fuehrung_aus_tour.py``,
mit ``--base-host`` für die Produktion). Seit dem Rückbau ist der Seed die Quelle; dieses Skript
übernimmt nur noch den Host-Wechsel (F0/A-Review, Befund 8): Der Werks-Seed zeigt auf die Testseite
(``wp-test.wirlernenonline.de``), an jedem Seitenschritt und in jedem Link.

Es tauscht die eine Herkunft der Seitenschritte gegen ``--base-host`` — in der Datei selbst, damit
Kommentare und Reihenfolge bleiben —, prüft das Ergebnis wie das Studio und nennt die Hosts.
``ankunft`` und die Umschau-Muster sind Pfade und bleiben.

Aufruf aus ``backend``:  ``uv run python scripts/fuehrung_host.py --base-host https://…``
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
from urllib.parse import urlsplit

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

BACKEND = pathlib.Path(__file__).resolve().parents[1]
ZIEL = BACKEND / "seeds" / "06-ablaeufe" / "fuehrung.yaml"

#: Zweites F0/A-Review (Befund 5): der Host-Teil einer Herkunft — ein Name aus Buchstaben, Ziffern,
#: Punkt und Bindestrich (Umlaut-Domains als Punycode) oder eine IPv6-Adresse in eckigen Klammern,
#: dazu höchstens ein Port aus Ziffern. ``re.ASCII``: sonst träfe ``[a-z]`` ohne Rücksicht auf
#: Groß und Klein auch Zeichen wie das Kelvin-Zeichen.
_HOST_TEIL = re.compile(
    r"(?:[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?|\[[0-9a-f:.]+\])(?::[0-9]{1,5})?",
    re.ASCII | re.IGNORECASE)


def basis_host(wert: str) -> str:
    """Eine ``https``-Herkunft (``https://host[:port]``), klein, ohne Schrägstrich am Ende — sonst
    ``ValueError``. Kein Pfad, keine Anfrage, keine Zugangsdaten. Im Host-Teil nur, was
    :data:`_HOST_TEIL` kennt: ``urlsplit`` ließe einen Rückstrich (für Browser ein Schrägstrich),
    ``|``, einen leeren Port oder Zeichen ohne Breite stehen — und der Wert steht danach in jeder
    Adresse der Führung."""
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


def bisherige_herkunft(roh: dict) -> str:
    """Die eine Herkunft der Seitenschritte (``https://host``) — sonst ``ValueError``: bei
    mehreren wüsste das Skript nicht, welche es tauschen soll (dann im Studio ändern)."""
    herkuenfte = {f"{t.scheme}://{t.netloc}" for s in roh["schritte"] if s.get("typ") == "seite"
                  for t in [urlsplit(s.get("url") or "")] if t.netloc}
    if len(herkuenfte) != 1:
        raise ValueError(
            f"Die Seitenschritte zeigen nicht auf genau einen Host: {sorted(herkuenfte)}")
    return herkuenfte.pop()


def host_tauschen(text: str, alt: str, neu: str) -> str:
    """``alt`` gegen ``neu`` — nur als ganze Herkunft (danach ``/``, Anführung, Klammer, Leerraum
    oder Ende), nie als Teil eines längeren Hosts."""
    return re.sub(re.escape(alt) + r"(?=[/\"')\s]|$)", neu, text, flags=re.MULTILINE)


def main(argv: list[str] | None = None) -> None:
    from boerdi.domain.config_models.ablauf import AblaufArea
    from boerdi.services.ablauf import seiten_hosts
    from boerdi.services.ablauf.pruefung import pruefe

    parser = argparse.ArgumentParser(description="Die Führung auf einen anderen Host umstellen.")
    parser.add_argument("--base-host", metavar="https://HOST", required=True,
                        help="Host der Zielseite (etwa der Produktion)")
    args = parser.parse_args(argv)
    try:
        neu = basis_host(args.base_host)
    except ValueError as fehler:
        parser.error(str(fehler))           # endet mit Code 2, schreibt nichts
    text = ZIEL.read_text(encoding="utf-8")
    try:
        alt = bisherige_herkunft(yaml.safe_load(text))
    except ValueError as fehler:
        raise SystemExit(str(fehler)) from None
    neuer_text = host_tauschen(text, alt, neu)
    geprueft = AblaufArea.model_validate(yaml.safe_load(neuer_text))
    if befunde := pruefe(geprueft):
        raise SystemExit("Die umgestellte Führung besteht die Prüfung nicht:\n- "
                         + "\n- ".join(befunde))
    ZIEL.write_text(neuer_text, encoding="utf-8")
    print("Hosts:", ", ".join(f"{h} ({n} Schritte)"
                              for h, n in seiten_hosts.je_host(geprueft).items()))


if __name__ == "__main__":
    main()
