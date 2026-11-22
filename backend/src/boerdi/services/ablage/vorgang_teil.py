"""Der Teil ``ablage`` im Vorgang (Paket U3-3a) — was in WLO abgelegt wurde.

Format ``wlo.ablage@1``: Ordner, Layout, je Eintrag Index, Titel, Art, Größe, Name, Stand
(``offen`` | ``stored`` | ``dropped`` | ``unverified`` | ``failed``), nodeId und Rolle (``inhalt`` |
``struktur``, W4; ``rolle_bestaetigt``: stand sie in der Vorschau des Servers) und — Plan
2026-11-16, TG-3b — ``i``, die feste Nummer der Datei in der Auswahl (Teil ``struktur``). ``index``
bleibt die Stelle in der Freigabe (so zählt das MCP, ``wlo_store_batch_file``); ``i`` verknüpft
Ordner und Knoten und fehlt bei einem Widget vor TG-3b. Dazu das
Prüf-Kürzel des Freigabe-Schlüssels (``token_kuerzel``, nie der Schlüssel selbst — der bleibt im
Widget), der Block, der ihn vorbereitet hat, wann, und ob der Stapel abgeschlossen ist. Die KI sieht
nur den Kurztext (:func:`zusammenfassung`): Zahlen, keine Titel, keine nodeIds.

Querschnitts-Review 2026-11-06:
- ``layout`` im Wortschatz des Moduls (``ordner``/``flach``), nicht dem des MCP
  (``folder``/``flat``).
- ``ohne_antwort`` markiert ein „unklar“, das das Backend selbst setzte (keine Antwort vom MCP) —
  es ist nicht endgültig; ein vom MCP gemeldetes ``unverified`` schon.
- ``frueher``: abgelegte Einträge eines nicht abgeschlossenen Stapels, den ein neuer ersetzt hat —
  ihre nodeIds gehen so nicht verloren.

Plan 2026-11-20, P3 (UO-3): ``aufrufer`` ist eine Marke der Person, die vorbereitet hat (ein
Streuwert ihrer Kennung, nie die Kennung selbst), und ``neu`` je Eintrag sagt, dass DIESER Aufruf
den Knoten angelegt hat (``stored``, auch mit ``already`` des MCP — Review P3, Befund 5). Beides
prüft ``services/ablauf/upload_zustimmung``, bevor der Upload-Klick als Zustimmung zum Flow gilt.

Review P4 (20.11.), MAJOR 1: ``abgelegt_block`` (:data:`ABGELEGT`) setzt erst die erste abgelegte
Datei — den Teil schreibt schon ``/vorbereiten`` für die Vorschau. Abläufe erkennen eine Ablage
dieser Auswahl an der Marke, nicht an ``block_id`` (sonst gälte eine abgebrochene Vorschau, auf die
„Nur hier im Chat lesen“ folgte, als Ablage).
"""

from __future__ import annotations

import copy
import hashlib
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from boerdi.services import arbeitsstand
from boerdi.services.mcp.auth import aufrufer_kennung
from boerdi.ui_module.rollen import BEIDES, INHALT, STRUKTUR

TEIL: Final = "ablage"
TYP: Final = "wlo.ablage@1"
#: Review P4, MAJOR 1: der Block, dessen Stapel mindestens eine Datei in WLO abgelegt hat.
ABGELEGT: Final = "abgelegt_block"
#: H-Review: der Stand eines Eintrags, dessen Knoten der Ablauf aus WLO gelöscht hat.
GELOESCHT: Final = "geloescht"
#: So lange gilt eine Freigabe beim MCP (``BATCH_TTL_MS``) — so lange hält ein offener Stapel.
FREIGABE: Final = timedelta(minutes=30)
_FRUEHER_MAX: Final = 200


def aufrufer_marke() -> str:
    """P3: die Marke des Aufrufers dieses Zugs (``aufrufer_kennung``) — leer ohne Kennung. Ein
    Streuwert ohne Geheimnis: er bindet den Teil an die Person, ist aber kein Pseudonym — der
    Vorgang trägt seinen Besitzer ohnehin im Klartext (``Vorgang.aufrufer``). Zweites Review P3,
    Befund 2: ein HMAC brächte darum nichts und hinge an einer Variable, ohne die die Zustimmung
    still ausfiele (Entscheid 20.11.)."""
    kennung = aufrufer_kennung()
    return hashlib.sha256(f"ablage:{kennung}".encode()).hexdigest()[:16] if kennung else ""


def layout(roh: Any) -> str:
    return "ordner" if roh in ("folder", "ordner") else "flach"


def kuerzel(batch_token: str) -> str:
    return hashlib.sha256(batch_token.encode()).hexdigest()[:16]


def _rolle(eintrag: dict[str, Any], erbeten: str | None) -> tuple[str, bool]:
    """W4: die Rolle aus der Vorschau des Servers (sie ist die Freigabe) — bestätigt; gibt ein
    Server vor W4 keine zurück, die erbetene, sonst ``inhalt`` — unbestätigt (Review W4, Befund 5:
    dann steht sie weder im Fingerabdruck noch im Manifest; ein späterer Schritt prüft das).
    P1 (Plan 2026-11-20): ``beides`` geht als ``structure`` ans MCP — bestätigt es ``structure``,
    bleibt die erbetene ``beides`` (sonst ginge „auch Inhalt“ verloren)."""
    if eintrag.get("role") in ("structure", "content"):
        if eintrag["role"] == "structure":
            return (BEIDES if erbeten == BEIDES else STRUKTUR), True
        return INHALT, True
    return (erbeten if erbeten in (STRUKTUR, INHALT, BEIDES) else INHALT), False


def _rolle_felder(e: dict[str, Any], erbeten: list[str]) -> dict[str, Any]:
    i = int(e["index"])
    rolle, bestaetigt = _rolle(e, erbeten[i] if 0 <= i < len(erbeten) else None)
    return {"rolle": rolle, "rolle_bestaetigt": bestaetigt}


def _nummer(e: dict[str, Any], nummern: list[int | None]) -> dict[str, Any]:
    """TG-3b: ``{"i": n}`` für den Eintrag an Stelle ``index`` — leer ohne Nummer."""
    i = int(e["index"])
    n = nummern[i] if 0 <= i < len(nummern) else None
    return {"i": n} if isinstance(n, int) and not isinstance(n, bool) else {}


def aus_plan(plan: dict[str, Any], batch_token: str, block_id: str,
             vorher: dict[str, Any] | None = None, *,
             rollen: list[str] | None = None,
             nummern: list[int | None] | None = None,
             erschliessen: bool = False) -> dict[str, Any]:
    """Der Teil aus der Vorschau des MCP-Servers (normalisierter Plan); ``vorher`` ist der Teil,
    den er ersetzt (dessen abgelegte Einträge bleiben als ``frueher``); ``rollen`` die erbetenen
    Rollen je Index (W4) — so weiß ein späterer Schritt, welcher Knoten das Strukturdokument ist;
    ``nummern`` die feste Nummer ``i`` der Auswahl je Index (TG-3b). ``erschliessen`` (Plan
    2026-11-20, P2): das Häkchen „Metadaten von WLO erzeugen lassen“ — nur wahr, wenn der
    Metadaten-Flow beim Vorbereiten startbar war (prüft ``api/ui_ablage``)."""
    erbeten = list(rollen or [])
    feste = list(nummern or [])
    teil: dict[str, Any] = {
        "format": TYP, "ordner": str(plan.get("folderName") or ""),
        "layout": layout(plan.get("layout")), "token_kuerzel": kuerzel(batch_token),
        "block_id": block_id, "erstellt": datetime.now(UTC).isoformat(), "abgeschlossen": False,
        "erschliessen": erschliessen, "aufrufer": aufrufer_marke(),
        "inhalte": [{"index": int(e["index"]), "titel": str(e.get("title") or ""),
                     "art": str(e.get("ext") or ""), "groesse": int(e.get("size") or 0),
                     "name": str(e.get("fileName") or ""), "stand": "offen",
                     **_rolle_felder(e, erbeten), **_nummer(e, feste)}
                    for e in plan.get("entries") or [] if isinstance(e, dict)],
    }
    if frueher := _frueher(vorher):
        teil["frueher"] = frueher
    return teil


def _frueher(vorher: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Was ein ersetzter Stapel hinterlässt: sein geerbtes ``frueher`` immer (Review Q1, Befund 7),
    seine eigenen abgelegten Einträge nur, wenn er nicht abgeschlossen ist (sonst stehen sie in
    seinem ``vorgang.json``)."""
    if not vorher:
        return []
    alt = [e for e in vorher.get("frueher") or [] if isinstance(e, dict)]
    neu = [] if vorher.get("abgeschlossen") else [
        {"titel": e.get("titel", ""), "node_id": e["node_id"], "rolle": e.get("rolle", "inhalt")}
        for e in vorher.get("inhalte") or []
        if e.get("stand") == "stored" and isinstance(e.get("node_id"), str)]
    return (alt + neu)[-_FRUEHER_MAX:]


def mit_frueher(wert: dict[str, Any], eintrag: dict[str, Any],
                ergebnis: dict[str, Any]) -> dict[str, Any] | None:
    """Ein Ergebnis eines inzwischen ersetzten Stapels: ein Abgelegtes kommt nach ``frueher``, sonst
    wird nichts geschrieben (``None``)."""
    if str(ergebnis.get("status")) != "stored" or not isinstance(ergebnis.get("nodeId"), str):
        return None
    neu = copy.deepcopy(wert)
    neu["frueher"] = ([*neu.get("frueher", []),
                       {"titel": str(eintrag.get("titel") or ""), "node_id": ergebnis["nodeId"],
                        "rolle": str(eintrag.get("rolle") or "inhalt")}]
                      )[-_FRUEHER_MAX:]
    return neu


def haelt_noch(teil: dict[str, Any] | None, jetzt: datetime | None = None) -> bool:
    """Ein nicht abgeschlossener Stapel mit abgelegten Einträgen, dessen Freigabe noch gilt — ihn
    ersetzt kein neuer (zweiter Tab, Review Querschnitt)."""
    if not teil or teil.get("abgeschlossen"):
        return False
    if not any(e.get("stand") == "stored" for e in teil.get("inhalte") or []):
        return False
    try:
        erstellt = datetime.fromisoformat(str(teil.get("erstellt")))
    except ValueError:
        return False
    if erstellt.tzinfo is None:          # nur selbst geschriebene Zeitpunkte (mit Zone) zählen
        return False
    return (jetzt or datetime.now(UTC)) - erstellt < FREIGABE


def mit_ergebnis(wert: dict[str, Any], index: int, ergebnis: dict[str, Any]) -> dict[str, Any]:
    neu = copy.deepcopy(wert)
    for e in neu["inhalte"]:
        if e["index"] == index:
            e["stand"] = str(ergebnis.get("status") or "unverified")
            # P3: ein von diesem Upload angelegter Knoten. Review P3, Befund 5 (Entscheid 20.11.):
            # auch ``already`` — das meldet der MCP nur für denselben Index unter DEMSELBEN
            # Stapel-Schlüssel (der Knoten stammt also von diesem Upload, etwa nach einer
            # Zeitüberschreitung); ein schon vorhandener Datensatz kommt als ``failed`` ohne nodeId
            e["neu"] = e["stand"] == "stored"
            if ergebnis.get("ohne_antwort"):
                e["ohne_antwort"] = True
            else:
                e.pop("ohne_antwort", None)
            if isinstance(ergebnis.get("nodeId"), str):
                e["node_id"] = ergebnis["nodeId"]
    if ergebnis.get("folderDenied"):
        neu["layout"] = "flach"
        neu["ordner_verweigert"] = True
    if any(e.get("stand") == "stored" for e in neu["inhalte"]):
        neu[ABGELEGT] = neu.get("block_id")
    return neu


def ohne_marke(teil: Any, block_id: Any) -> dict[str, Any] | None:
    """Zweites Review P4–P6, MINOR 1: der Teil ohne die Marke :data:`ABGELEGT` des Blocks
    ``block_id`` — ``None``, wenn er sie nicht trägt. Antwortet die Person im selben Block nach der
    Ablage ohne WLO, gilt die Ablage nicht mehr als die dieser Auswahl; Einträge und Knoten
    bleiben (sie liegen ja in WLO)."""
    if (not isinstance(teil, dict) or teil.get("format") != TYP or not isinstance(block_id, str)
            or not block_id or teil.get(ABGELEGT) != block_id):
        return None
    return {k: copy.deepcopy(v) for k, v in teil.items() if k != ABGELEGT}


def ohne_geloeschte(teil: Any, kennungen: Any) -> dict[str, Any] | None:
    """Plan 2026-11-20, H-Review: der Teil, in dem die aus WLO gelöschten Knoten ``kennungen``
    nicht mehr als abgelegt gelten (``stand``: :data:`GELOESCHT`, ``neu: False``) — ``None``, wenn
    keiner davon abgelegt dasteht. Jede Stelle, die „liegt in WLO“ prüft, liest ``stand ==
    "stored"`` (Metadaten-Flow, Vorbelegung, Strukturdokument, Zustimmung, das Löschen selbst);
    ein gelöschter Knoten zählt dort damit nicht mehr."""
    weg = {k for k in kennungen or () if isinstance(k, str) and k}
    if not weg or not isinstance(teil, dict) or teil.get("format") != TYP:
        return None
    neu = copy.deepcopy(teil)
    getroffen = [e for e in neu.get("inhalte") or []
                 if isinstance(e, dict) and e.get("stand") == "stored" and e.get("node_id") in weg]
    for e in getroffen:
        e.update(stand=GELOESCHT, neu=False)
    return neu if getroffen else None


def zusammenfassung(wert: dict[str, Any]) -> str:
    inhalte = wert.get("inhalte") or []
    abgelegt = sum(1 for e in inhalte if e.get("stand") == "stored")
    fehler = sum(1 for e in inhalte if e.get("stand") in ("failed", "dropped", "unverified"))
    text = f"Ablage in WLO: {abgelegt} von {len(inhalte)} abgelegt"
    if fehler:
        text += f", {fehler} mit Problem"
    return text + (", abgeschlossen" if wert.get("abgeschlossen") else "")


async def lesen(s: Any, session_id: str, entities: dict[str, Any]) -> dict[str, Any] | None:
    wert = await arbeitsstand.teil_lader(s, session_id, entities)(TEIL)
    return wert if isinstance(wert, dict) and wert.get("format") == TYP else None


async def _mit_strukturdokument(s: Any, session_id: str, entities: dict[str, Any],
                                w: dict[str, Any]) -> list[arbeitsstand.Teil]:
    """Plan 2026-11-16, TG-3e („nach der Ablage“): der Teil ``ablage`` und — wenn sich die
    abgelegten Knoten mit der Rolle ``struktur`` ändern — der Teil ``strukturdokument`` mit ihnen
    (Quelle ``wlo``, Verweis node_id). So gehen sie mit ``BEREITSTELLUNG`` in einen neuen Vorgang,
    auch wenn ``ablage`` dort fehlt (N14)."""
    return await mit_folgeteil(w, arbeitsstand.teil_lader(s, session_id, entities))


async def mit_folgeteil(w: dict[str, Any], lader: Callable[[str], Awaitable[Any]]
                        ) -> list[arbeitsstand.Teil]:
    """Was nach einer Änderung der Ablage zu schreiben ist: ``ablage`` selbst und der abhängige
    Teil ``strukturdokument``, wenn sich seine Knoten dadurch ändern (``lader`` liest den Stand
    davor). Eine Stelle für beide Wege — das Ablegen (:func:`_mit_strukturdokument`) und das
    Löschen eigener Dateien im Ablauf (``treiber.weiter_freigabe``; Abschluss-Review H, A-1: dort
    blieb ``{quelle: wlo, ref: <gelöschter Knoten>}`` stehen, und der nächste Lauf bot eine
    gelöschte Datei als lesbares Strukturdokument an)."""
    from boerdi.services.dokumente import strukturdokument_teil as sd

    teile: list[arbeitsstand.Teil] = [(TEIL, TYP, w, zusammenfassung(w))]
    # Plan 2026-11-21, Review-Runde 1 (Befund 11): mit einer Auswahl nicht die Knoten ersetzter
    # Stapel (``frueher``) — nach „Nochmal auswählen“ und neuer Ablage läse der Entwurf sonst den
    # Lehrplan der früheren Auswahl
    ohne_auswahl = await lader("struktur") is None
    if (neu_sd := sd.mit_ablage(await lader(sd.TEIL), w, mit_frueher=ohne_auswahl)) is not None:
        teile.append((sd.TEIL, sd.TYP, neu_sd, sd.zusammenfassung(neu_sd[sd.FELD])))
    return teile


async def speichern(s: Any, session_id: str, entities: dict[str, Any], wert: dict[str, Any], *,
                    neu: Callable[[], Awaitable[dict[str, Any] | None]] | None = None,
                    nur_dieser: bool = False) -> bool:
    """``neu``: in jedem Versuch auf frischem Stand neu rechnen; ``nur_dieser``: nicht in einen
    anderen Vorgang ausweichen (beides siehe ``arbeitsstand.teile_speichern``). TG-3e: der Teil
    ``strukturdokument`` folgt den abgelegten Strukturdokumenten (:func:`_mit_strukturdokument`)."""
    async def frisch() -> list[arbeitsstand.Teil] | None:
        w = await neu() if neu is not None else None
        return None if w is None else await _mit_strukturdokument(s, session_id, entities, w)

    return await arbeitsstand.teile_speichern(
        s, session_id, entities, await _mit_strukturdokument(s, session_id, entities, wert),
        neu=frisch if neu is not None else None, nur_dieser=nur_dieser)
