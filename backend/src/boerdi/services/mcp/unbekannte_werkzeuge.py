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

Der Schlüssel ist ein HMAC mit einem Geheimnis je Prozess: nach einem Neustart (oder in einem
anderen Prozess) gilt er nicht, dann legt der Vorlauf die Vorschau neu vor (``confirm_expired``) —
ein Ausfall, kein Loch. Das Modell sieht ihn nie (``write_confirm``: Hinweg entfernt, Rückweg
redigiert; er steht gar nicht erst im Text).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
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
#: Ein Wert in der eigenen Vorschau bzw. im flachen strukturierten Teil höchstens so lang.
_WERT_ZEICHEN: Final = 500
_STRUKTUR_ZEICHEN: Final = 2_000
#: Wie lange ein eigener Schlüssel gilt — wie der des Servers (``write_confirm``).
_FRIST_S: Final = 600
_GEHEIMNIS: Final = secrets.token_bytes(32)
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

def _signatur(zeit: int, modellname: str, args: Mapping[str, Any]) -> str:
    from boerdi.domain.write_confirm import change_fingerprint

    roh = f"{zeit}|{change_fingerprint(modellname, dict(args))}".encode()
    digest = hmac.new(_GEHEIMNIS, roh, hashlib.sha256).digest()[:18]
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def schluessel(modellname: str, args: Mapping[str, Any]) -> str:
    """Ein Schlüssel für genau diesen Aufruf, zehn Minuten gültig."""
    zeit = int(time.time())
    return f"{_VORSATZ}-{zeit}-{_signatur(zeit, modellname, args)}"


def schluessel_gilt(token: str, modellname: str, args: Mapping[str, Any]) -> bool:
    teile = token.split("-", 2) if isinstance(token, str) else []
    if len(teile) != 3 or teile[0] != _VORSATZ or not teile[1].isdigit():
        return False
    zeit = int(teile[1])
    if not 0 <= time.time() - zeit < _FRIST_S:
        return False
    return hmac.compare_digest(teile[2].encode(), _signatur(zeit, modellname, args).encode())


def _wert(wert: Any) -> str:
    text = wert if isinstance(wert, str) else json.dumps(wert, ensure_ascii=False, default=str)
    return f"„{flach(text, _WERT_ZEICHEN)}“"


def vorschau(werkzeug: uw.Unbekannt, args: Mapping[str, Any]) -> str:
    """Die Rückfrage vor dem einzigen Aufruf: Werkzeug, Angaben, was danach geschieht."""
    zeilen = ["Bitte prüfen — bisher wurde nichts geändert:", ""]
    if werkzeug.zerstoerend:
        zeilen += [ZERSTOEREND_HINWEIS, ""]
    zeilen.append(f"Das Werkzeug „{werkzeug.name}“ des Repository-Servers soll einmal mit diesen "
                  "Angaben laufen:")
    zeilen += [f"- {flach(k, 80)}: {_wert(v)}" for k, v in args.items()] or ["- (keine Angaben)"]
    beschreibung = ""
    if werkzeug.definition is not None:
        beschreibung = flach(werkzeug.definition["function"].get("description"), 300)
    zeilen += ["", "Es stammt nicht aus dem geprüften Katalog des Chatbots; was es genau ändert, "
               f"beschreibt nur der Server: {beschreibung}".rstrip(": "),
               "Ausgeführt wird es erst nach Ihrer Bestätigung, genau einmal."]
    return "\n".join(zeilen)


# ── Aufbereitung der Antwort (B5) ──────────────────────────────────────────────────────────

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
