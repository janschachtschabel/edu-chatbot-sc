"""Unbekannte Werkzeuge des Hauptservers: Angebot, Schlüssel, Aufbereitung (Plan 2026-12-17, B).

Die Regeln stehen in ``domain/unbekanntes_werkzeug``; hier liegen Werkzeugliste
(``faehigkeiten``), Registry (Schalter am Hauptserver) und die Aufbereitung der Antwort. Gerufen
wird über ``services/mcp/client`` (``_unbekannter_aufruf``), damit Anmeldung, Fehlercodes des core,
Bestätigungsschlüssel und Zugakte dieselben sind wie beim Katalog.

**Nur Linie ``core``.** Bei ``wlo-1.8`` bleibt alles, wie es ist: seine Werkzeuge außerhalb des
Katalogs (Abläufe ``wlo_*_flow``, ``resolve_wlo_filters``) steuert der Chatbot bewusst selbst.

**Schreiben** (B4): ein schreibendes Werkzeug mit ``confirmToken`` im Schema geht den bestehenden
zweistufigen Weg (Vorschau des Servers, Schlüssel nur nach dem Chip). Eines ohne bekommt eine
eigene Rückfrage: der erste Aufruf geht NICHT hinaus, sondern liefert eine Vorschau der Angaben und
einen hier geprägten Schlüssel (:func:`schluessel`), der genau an Werkzeug und Angaben gebunden ist
und zehn Minuten gilt. Erst der Aufruf mit diesem Schlüssel — eingesetzt nur vom Vorlauf nach dem
Chip (``write_approval``) — geht hinaus, genau einmal und ohne Wiederholung.

Der Schlüssel ist ein HMAC über Zeit, Aufrufer (``auth.aufrufer_kennung``) und Fingerabdruck der
Angaben. Das Geheimnis wird aus ``STUDIO_API_KEY`` abgeleitet (HKDF-SHA256, eigener Zweck), wenn er
gesetzt ist — dann gilt der Schlüssel in jeder Replik und über einen Neustart. Ohne ihn ist es
Zufall je Prozess: nach einem Neustart (oder in einem anderen Prozess) gilt er nicht, dann legt
der Vorlauf die Vorschau neu vor (``confirm_expired``) — ein Ausfall, kein Loch. Das Modell sieht
ihn nie (``write_confirm``: Hinweg entfernt, Rückweg redigiert; er steht gar nicht erst im Text).

Die eigene Vorschau zeigt die Angaben **verlustfrei** (Review Teil B, MAJOR-2): ganze Werte,
Umbrüche als Umbrüche, unsichtbare und Steuerzeichen als ``⟦U+XXXX⟧``, alles in einem Codeblock,
den kein Wert aufbricht. Passt das nicht in :data:`VORSCHAU_HOECHSTENS`, gibt es keinen Schlüssel.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import unicodedata
from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Final

from boerdi.domain import mcp_vertrag
from boerdi.domain import unbekanntes_werkzeug as uw
from boerdi.domain.fremdwerkzeug import flach
from boerdi.services.mcp import faehigkeiten

if TYPE_CHECKING:
    from boerdi.services.mcp.client import McpAntwort

#: Mehr Text bekommt das Modell nicht (wie ``fremdwerkzeuge.HOECHSTENS_ZEICHEN``).
HOECHSTENS_ZEICHEN: Final = 30_000
#: Ein Wert im flachen strukturierten Teil höchstens so lang.
_STRUKTUR_ZEICHEN: Final = 2_000
#: Die Angaben in der eigenen Vorschau höchstens so lang (dargestellt): darüber kein Schlüssel.
#: Unter dem Deckel der gemerkten Vorschau-Kopie (``write_anzeige._KOPIE_ZEICHEN``, 4000), damit
#: auch eine erneut gezeigte Vorschau ganz ist und einen Chip bekommt.
VORSCHAU_HOECHSTENS: Final = 3_000
#: Wie lange ein eigener Schlüssel gilt — wie der des Servers (``write_confirm``).
_FRIST_S: Final = 600
#: Geheimnis je Prozess — nur ohne geteiltes (:func:`_geteiltes_geheimnis`).
_ZUFALL: bytes = secrets.token_bytes(32)
_ZWECK: Final = b"boerdi/unbekannte-werkzeuge/schluessel/v1"
_VORSATZ: Final = "lokal"

ZERSTOEREND_HINWEIS: Final = (
    "⚠ Achtung: Der Server kennzeichnet dieses Werkzeug als zerstörend (oder sagt nichts "
    "Gegenteiliges) — die Änderung lässt sich womöglich nicht rückgängig machen.")


def _registry() -> list[dict[str, Any]]:
    from boerdi.services import config_loader

    return config_loader.load_mcp_servers()


def _primaer() -> Mapping[str, Any]:
    return next((s for s in _registry() if isinstance(s, Mapping)
                 and s.get("id") == uw.PRIMAER_ID), {})


def alle() -> list[uw.Unbekannt]:
    """Jedes unbekannte Werkzeug des Hauptservers mit Schalter und Grund — leer ohne Werkzeugliste
    und bei jeder anderen Linie als ``core``."""
    if faehigkeiten.linie() != mcp_vertrag.CORE:
        return []
    angaben = faehigkeiten.angaben()
    if not angaben:
        return []
    from boerdi.services.mcp.katalog_namen import rueckweg_namen

    primaer = _primaer()
    return uw.durchsicht(angaben, bekannt=rueckweg_namen(),
                         aus=uw.liste(primaer, "werkzeuge_aus"),
                         an=uw.liste(primaer, "werkzeuge_an"),
                         server_name=flach(primaer.get("name")) or "WLO MCP")


def angeboten(modellname: str) -> uw.Unbekannt | None:
    """Das eingeschaltete, nicht verworfene Werkzeug mit diesem Modellnamen — sonst ``None``."""
    if not uw.ist_unbekannt(modellname):
        return None
    return next((w for w in alle() if w.modellname == modellname and w.an and w.grund is None),
                None)


def definitionen(*, schreiben: bool) -> list[dict[str, Any]]:
    """Die Definitionen für das Modell: lesende immer, schreibende nur mit ``schreiben`` (der
    Aufrufer setzt es nur mit persönlicher Anmeldung und Schreiberlaubnis des Laufs)."""
    return [w.definition for w in alle()
            if w.an and w.grund is None and w.definition is not None
            and (w.lesend or schreiben)]


def lesende_namen() -> frozenset[str]:
    """Modellnamen aller lesenden (auch abgeschalteter) — für Einbettungsmodus und Probe."""
    return frozenset(w.modellname for w in alle() if w.lesend)


def bestaetigbar(modellname: str) -> bool:
    """Jeder Name des Namensraums, der nicht nachweislich lesend ist — auch einer, den der Server
    nicht (mehr) nennt: ein mitgeschickter Schlüssel fällt dann trotzdem weg."""
    return uw.ist_unbekannt(modellname) and modellname not in lesende_namen()


# ── eigene Rückfrage (einstufige Schreibwerkzeuge) ─────────────────────────────────────────

def _geteiltes_geheimnis() -> str:
    """Ein Geheimnis, das alle Repliken teilen — ``STUDIO_API_KEY`` (Review Teil B, MINOR-3);
    leer, wenn er fehlt. Nie ausgeben."""
    from boerdi.settings import get_settings

    return get_settings().studio_api_key.get_secret_value().strip()


def _hkdf(eingang: bytes) -> bytes:
    """HKDF-SHA256 (RFC 5869), ein Block — der Studio-Schlüssel wird nie selbst zum
    HMAC-Schlüssel."""
    prk = hmac.new(b"\0" * 32, eingang, hashlib.sha256).digest()
    return hmac.new(prk, _ZWECK + b"\x01", hashlib.sha256).digest()


def _geheimnis() -> bytes:
    geteilt = _geteiltes_geheimnis()
    return _hkdf(geteilt.encode()) if geteilt else _ZUFALL


def _signatur(zeit: int, modellname: str, args: Mapping[str, Any]) -> str:
    from boerdi.domain.write_confirm import change_fingerprint
    from boerdi.services.mcp import auth

    roh = "|".join((str(zeit), auth.aufrufer_kennung(),
                    change_fingerprint(modellname, dict(args)))).encode()
    digest = hmac.new(_geheimnis(), roh, hashlib.sha256).digest()[:18]
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def schluessel(modellname: str, args: Mapping[str, Any]) -> str:
    """Ein Schlüssel für genau diesen Aufruf, zehn Minuten gültig."""
    zeit = int(time.time())
    return f"{_VORSATZ}-{zeit}-{_signatur(zeit, modellname, args)}"


def schluessel_gilt(token: str, modellname: str, args: Mapping[str, Any]) -> bool:
    teile = token.split("-", 2) if isinstance(token, str) else []
    if (len(teile) != 3 or teile[0] != _VORSATZ or not teile[1].isascii()
            or not teile[1].isdigit()):
        return False
    zeit = int(teile[1])
    if not 0 <= time.time() - zeit < _FRIST_S:
        return False
    return hmac.compare_digest(teile[2].encode(), _signatur(zeit, modellname, args).encode())


#: Zeichen, die in der Vorschau eine Marke bekommen: die Marken-Klammern selbst (sonst täuschte
#: ein Wert eine Kennzeichnung vor), Steuer-, Format-, private, Ersatz- und nicht vergebene
#: Zeichen, Zeilen-/Absatztrenner und jeder Leerraum außer dem Leerzeichen.
_MARKE_AUF, _MARKE_ZU = "⟦", "⟧"
_UNSICHTBAR: Final = frozenset({"Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp", "Zs"})


def _zeichen(c: str) -> str:
    if c in "\n " or (c not in (_MARKE_AUF, _MARKE_ZU)
                      and unicodedata.category(c) not in _UNSICHTBAR):
        return c
    return f"{_MARKE_AUF}U+{ord(c):04X}{_MARKE_ZU}"


def _sichtbar(text: str) -> str:
    """``text`` verlustfrei lesbar: jede Zeile mit gekennzeichneten unsichtbaren Zeichen, auch ein
    Leerzeichen am Zeilenende."""
    zeilen = []
    for zeile in "".join(_zeichen(c) for c in text).split("\n"):
        rest = zeile.rstrip(" ")
        zeilen.append(rest + "⟦U+0020⟧" * (len(zeile) - len(rest)))
    return "\n".join(zeilen)


def _angaben(args: Mapping[str, Any]) -> str:
    """Je Angabe Name und vollständiger Wert — Zeichenketten in „…“, alles andere als JSON; ein
    mehrzeiliger Wert eingerückt unter seinem Namen."""
    teile = []
    for k, v in args.items():
        roh = (f"„{v}“" if isinstance(v, str)
               else json.dumps(v, ensure_ascii=False, indent=2, default=str))
        wert = _sichtbar(roh)
        if "\n" in wert:
            # jede Folgezeile eingerückt — ein Wert kann keine weitere Angabe vortäuschen
            wert = "\n" + "\n".join(f"  │ {zeile}" for zeile in wert.split("\n"))
        else:
            wert = f" {wert}"
        teile.append(f"{_sichtbar(str(k))}:{wert}")
    return "\n".join(teile) if teile else "(keine Angaben)"


def _codeblock(text: str) -> str:
    """Ein Zaun, länger als jeder Lauf von Rückstrichen im Text — der Wert bricht ihn nie auf,
    Markdown im Wert bleibt Text."""
    laengster = max((len(lauf) for lauf in re.findall(r"`+", text)), default=0)
    zaun = "`" * max(3, laengster + 1)
    return f"{zaun}text\n{text}\n{zaun}"


def vorschau(werkzeug: uw.Unbekannt, args: Mapping[str, Any]) -> str | None:
    """Die Rückfrage vor dem einzigen Aufruf: Werkzeug, Angaben (verlustfrei), was danach
    geschieht. ``None``, wenn die Angaben dargestellt länger als :data:`VORSCHAU_HOECHSTENS`
    sind — dann gibt es keine Rückfrage und keinen Schlüssel."""
    angaben = _angaben(args)
    if len(angaben) > VORSCHAU_HOECHSTENS:
        return None
    zeilen = ["Bitte prüfen — bisher wurde nichts geändert:", ""]
    if werkzeug.zerstoerend:
        zeilen += [ZERSTOEREND_HINWEIS, ""]
    zeilen += [f"Das Werkzeug „{_sichtbar(werkzeug.name)}“ des Repository-Servers soll einmal mit "
               "genau diesen Angaben laufen:", "", _codeblock(angaben)]
    beschreibung = ""
    if werkzeug.definition is not None:
        beschreibung = flach(werkzeug.definition["function"].get("description"), 300)
    zeilen += ["", "Es stammt nicht aus dem geprüften Katalog des Chatbots; was es genau ändert, "
               f"beschreibt nur der Server: {beschreibung}".rstrip(": "),
               "Ausgeführt wird es erst nach Ihrer Bestätigung, genau einmal."]
    return "\n".join(zeilen)


# ── Aufbereitung der Antwort (B5) ──────────────────────────────────────────────────────────

ZU_GROSS: Final = (
    "Die Angaben sind zu umfangreich, um sie vollständig zur Bestätigung zu zeigen — es wurde "
    "nichts gesendet und nichts geändert. Bitte kürzer fassen oder die Änderung im Repository "
    "selbst vornehmen.")


def flach_strukturiert(strukturiert: Mapping[str, Any]) -> str:
    """B5/B6: ein strukturierter Teil ohne Text, flach — je Schlüssel eine Zeile, der Wert gekürzt.
    Karten gibt es dafür nicht: die Antwortform ist unbekannt."""
    def _zeile(k: Any, v: Any) -> str:
        wert = json.dumps(v, ensure_ascii=False, default=str)
        return f"{flach(k, 80)}: {flach(wert, _STRUKTUR_ZEICHEN)}"

    return "\n".join(_zeile(k, v) for k, v in strukturiert.items())


def gekuerzt(text: str) -> str:
    if len(text) > HOECHSTENS_ZEICHEN:
        return f"{text[:HOECHSTENS_ZEICHEN]}\n[… gekürzt: {len(text)} Zeichen insgesamt]"
    return text


def aufbereitet(antwort: McpAntwort, werkzeug: uw.Unbekannt, *, vorschau: bool) -> McpAntwort:
    """Gekürzt; die Vorschau eines zerstörenden Werkzeugs mit deutlichem Hinweis davor."""
    text = gekuerzt(antwort.text)
    if vorschau and werkzeug.zerstoerend and not antwort.art:
        text = f"{ZERSTOEREND_HINWEIS}\n\n{text}"
    return replace(antwort, text=text)
