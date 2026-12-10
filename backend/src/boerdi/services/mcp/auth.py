"""Zugangsblock und Betriebsart des MCP-Clients (C1–C3, C5-a).

Der WLO-MCP-Server nimmt einen **Zugangsblock** als
``Authorization: Bearer wlo2.…`` entgegen. Serverseitig gibt es davon **drei**
Betriebsarten (`docs/AUTH.md` §2: ``anonymous`` / ``service`` / ``user``) — eine
frühere Fassung dieses Kommentars behauptete „genau zwei" und lag falsch; live
gegen `wlo_auth_status` gemessen 2026-08-10.

Ein ``401`` kommt **nur bei einem vorgelegten, aber unbrauchbaren** Block —
anonym zu bleiben ist kein Fehler.

**Zwei Quellen, eine Rangfolge (C5-a).** Der Block dieses *Zuges* schlägt den
der *Anlage*:

* **Zug** — die Person hat sich beim MCP-Server angemeldet; das Widget schickt
  ihren Block je Anfrage mit. Er lebt in einem ``ContextVar``, also je
  asyncio-Task, und wird bei uns **nirgends gespeichert**.
* **Anlage** — ``MCP_AUTH_TOKEN`` aus den Einstellungen. Dort gehört ein
  *Dienstkonto* hin oder nichts: ein persönlicher Block ließe jeden anonymen
  Besucher unter einem echten Namen handeln.

Warum ein ``ContextVar`` und kein Parameter: es gibt 23 Aufrufstellen von
``call_mcp_tool`` in 9 Dateien (gemessen 2026-08-10); der Block interessiert
unterwegs niemanden. Dasselbe Mittel löst hier schon ``_query_metas``
(`mcp/client.py`) und ``_request_hints`` (`mcp/arg_resolvers.py`).

Der Block ist ein Geheimnis — aus beiden Quellen. Er wird hier nur an die
httpx-Fabrik durchgereicht und **nirgends protokolliert oder ausgegeben**;
dieses Modul loggt bewusst gar nicht, auch keine Ablehnung.
"""

from __future__ import annotations

import contextvars as _ctxvars
import hashlib
import re
from dataclasses import dataclass

from boerdi.settings import get_settings

# Der Zugangsblock DIESES Zuges. Je asyncio-Task, damit zwei gleichzeitige
# Züge sich nicht gegenseitig anmelden. Der Standard ist unveränderlich (str),
# gesetzt wird immer neu gebunden — nichts kann aus dem Standard auslaufen.
_turn_block: _ctxvars.ContextVar[str] = _ctxvars.ContextVar("_turn_block", default="")

# Was der MCP-Server zu DIESEM Block gesagt hat (Paket 10, Kurzaudit A-1/S-1):
# ``(fingerabdruck, person, kennung)``, ``None`` = noch nicht gefragt. An den
# Fingerabdruck gebunden: ein anderer Block gilt erst nach eigener Bestätigung.
# Gesetzt von ``services/mcp/anmeldung`` zu Beginn jedes Zuges. (Den Benutzernamen für
# ``X-Edu-User-Id``, TB-F1, hält er seit Paket D nicht mehr: die b-api schaffte den Kopf ab.)
# Zweites Review 10.12.: dazu die Adresse des Hauptservers, der bestätigt hat — wechselt er
# mitten im Zug (Studio), gilt die Bestätigung beim neuen nicht.
_bestaetigung: _ctxvars.ContextVar[tuple[str, bool, str, str] | None] = _ctxvars.ContextVar(
    "_bestaetigung", default=None)


def _hauptserver_adresse() -> str:
    from boerdi.services.config_loader.mcp import hauptserver_adresse

    return hauptserver_adresse()


@dataclass
class _ZugStand:
    """Was im Lauf des Zuges zu seinem Block bekannt wird — EIN Objekt je Zug.

    LangGraph lässt jeden Knoten als eigene Task laufen; ein ``ContextVar.set`` dort
    käme beim nächsten Knoten und beim Endpunkt nicht an (``graph/build``,
    ``begin_turn``). Das Objekt wird beim Übernehmen des Blocks gebunden, also vor
    dem Graphen — jeder Knoten erbt dasselbe und ändert es an Ort und Stelle.
    """

    abgewiesen: bool = False
    #: Plan 2026-11-07 (CB-4): der Server konnte die Anmeldung gerade nicht prüfen.
    unklar: bool = False
    #: R1: bis wann der Server den Block annimmt (``expiresAt`` von ``/auth/status``, ISO).
    ablauf: str | None = None
    #: B4 (Plan 2026-11-19): ``displayName`` der bestätigten Person — nur für die Antwort des Zuges.
    anzeigename: str = ""


_zug_stand: _ctxvars.ContextVar[_ZugStand | None] = _ctxvars.ContextVar(
    "_zug_stand", default=None)


def _block_des_zuges() -> str:
    """Der Block dieses Zuges — leer, wenn der Server ihn abgewiesen hat."""
    stand = _zug_stand.get()
    if stand is not None and stand.abgewiesen:
        return ""
    return _turn_block.get("")

# Prüfung am Rand: der Block kommt aus einer Kopfzeile, also aus unvertrauter
# Hand. Das Muster erzwingt beides in einem Ausdruck —
#  * Präfix ``wlo``: sonst wäre unser Backend ein beliebiger Weiterleiter für
#    fremde ``Authorization``-Werte an den MCP-Wirt, dessen Missbrauchsschranke
#    je Adresse zählt (also gegen unsere). Deckt ``wlo2.…`` und ``wlo-anon.v1``
#    ab und überlebt ein künftiges ``wlo3.``.
#  * Zeichenvorrat: base64url + Trennpunkte. Schliesst Steuerzeichen aus, die
#    sonst eine zweite Kopfzeile anhängen könnten, und das mitgereiste Wort
#    „Bearer " (AUTH.md §5a: genau das kostete dort live einen Nachmittag).
# ``\Z`` statt ``$``, weil ``$`` auch vor einem abschliessenden Zeilenumbruch passt.
_WOHLGEFORMT = re.compile(r"^wlo[A-Za-z0-9._~+/=-]*\Z")
_MAX_BLOCK_LEN = 4096

# Der ausdrücklich ANONYME Block des MCP-Servers (`auth/credential.ts:
# ANONYMOUS_ACCESS_TOKEN`, heute ``wlo-anon.v1``). Als Präfix geprüft, damit ein
# künftiges ``wlo-anon.v2`` nicht durchrutscht.
_ANONYM_PRAEFIX = "wlo-anon."


def _ist_wohlgeformt(block: str) -> bool:
    """Form und Länge — die Bedingung, unter der ein Block weitergereicht wird."""
    return bool(block) and len(block) <= _MAX_BLOCK_LEN and bool(_WOHLGEFORMT.match(block))


def _token() -> str:
    """Der Zugangsblock der ANLAGE, getrimmt — leer, wenn keiner gesetzt ist.

    Leerzeichen zählen wie „nicht gesetzt": die Compose-Falle
    ``${MCP_AUTH_TOKEN:-}`` liefert einen leeren String, und ein Block aus
    Leerzeichen ist kein Block.
    """
    return (get_settings().mcp_auth_token.get_secret_value() or "").strip()


def _effective_token() -> str:
    """Der Block, der für den laufenden Aufruf gilt — Zug vor Anlage."""
    return _block_des_zuges() or _token()


def set_turn_auth_block(raw: str | None) -> bool:
    """Übernimm den Zugangsblock dieses Zuges. Gibt zurück, ob einer nun gilt.

    Ein abgelehnter Wert **löscht** einen früher gesetzten Block, statt ihn
    stehen zu lassen — sonst hinge ein Zug an der Anmeldung des vorigen, was die
    schwerste denkbare Verwechslung wäre.

    ``None``/leer löscht ebenfalls und gibt ``False`` — das ist der Normalfall
    „keine Kopfzeile", kein Fehler. Wer eine Ablehnung *melden* will, muss die
    beiden Fälle beim Aufrufer unterscheiden (``raw`` war da, Rückgabe ist
    ``False``); dieses Modul protokolliert bewusst nicht, weil hier der Block
    liegt.
    """
    block = (raw or "").strip()
    _bestaetigung.set(None)
    _zug_stand.set(_ZugStand())
    if not _ist_wohlgeformt(block):
        _turn_block.set("")
        return False
    _turn_block.set(block)
    return True


def setze_bestaetigung(*, person: bool, kennung: str = "") -> None:
    """Das Ergebnis der Echtheitsprüfung (``services/mcp/anmeldung``) für den gerade
    gesetzten Block — ``kennung`` ist ein Streuwert der Person, nie der Block."""
    _bestaetigung.set((caller_fingerprint(), person, kennung, _hauptserver_adresse()))


def verwirf_zug_block() -> None:
    """Der Server weist den Block zurück: für den Rest des Zuges ohne ihn — wie ohne
    Kopfzeile, also anonym oder unter der Anlage (Paket 10, Kurzaudit A-3). Gilt
    über alle Knoten des Zuges (:class:`_ZugStand`)."""
    stand = _zug_stand.get()
    if stand is None:
        stand = _ZugStand()
        _zug_stand.set(stand)
    stand.abgewiesen = True
    _bestaetigung.set(None)


def _stand() -> _ZugStand:
    stand = _zug_stand.get()
    if stand is None:
        stand = _ZugStand()
        _zug_stand.set(stand)
    return stand


def merke_anmeldung_unklar() -> None:
    """Die Prüfung blieb ohne Ergebnis (Frist, Netz, Auslastung) — für ``write_approval``, das
    eine Abnahme dann liegen lässt statt sie zu verwerfen."""
    _stand().unklar = True


def zug_anmeldung_unklar() -> bool:
    stand = _zug_stand.get()
    return stand is not None and stand.unklar


def merke_ablauf(ablauf: str | None) -> None:
    """``expiresAt`` des Blocks dieses Zuges (R1) — für das Widget."""
    _stand().ablauf = ablauf


def zug_ablauf() -> str | None:
    stand = _zug_stand.get()
    return stand.ablauf if stand is not None and not stand.abgewiesen else None


def merke_anzeigename(name: str) -> None:
    """Der Anzeigename der Person dieses Zuges (B4, gesäubert in ``anmeldung``) — für das Kürzel."""
    _stand().anzeigename = name


def zug_anzeigename() -> str:
    """Leer ohne bestätigte Person oder nach einer Abweisung — der Name gilt nur mit dem Block."""
    stand = _zug_stand.get()
    return stand.anzeigename if stand is not None and not stand.abgewiesen else ""


def zug_block_abgewiesen() -> bool:
    """Hat der Server in diesem Zug den Block der Person abgewiesen?"""
    stand = _zug_stand.get()
    return stand is not None and stand.abgewiesen


def zug_block_wirkt_persoenlich() -> bool:
    """Liegt diesem Zug ein Block vor, der eine Person meinen KANN (Form, nicht anonym)?"""
    return is_personal_block(_block_des_zuges())


def hat_zug_block() -> bool:
    """Gilt für diesen Zug ein eigener Block (statt dem der Anlage oder keinem)?"""
    return bool(_block_des_zuges())


def _bestaetigt() -> tuple[bool, str]:
    """``(person, kennung)`` für den aktuellen Block — ``(False, "")`` ohne Bestätigung."""
    stand = _bestaetigung.get()
    if stand is None or stand[0] != caller_fingerprint() or stand[3] != _hauptserver_adresse():
        return False, ""
    return stand[1], stand[2]


def is_personal_block(raw: str | None) -> bool:
    """Kann ``raw`` die Anmeldung einer PERSON sein — statt bloß irgendein Block?

    Zwei Fragen in einer: wohlgeformt (sonst reicht ihn ohnehin niemand weiter)
    **und** nicht der ausdrücklich anonyme Block. Ohne die zweite wäre eine
    Prüfung darauf eine Formalie — die anonyme Konstante steht in der
    öffentlichen ``AUTH.md`` des MCP-Servers, jeder könnte sie mitschicken.

    **Was das ausdrücklich NICHT ist: ein Beweis.** Ob der Block gilt und wem er
    gehört, entscheidet allein der MCP-Server. Hier steht nur, ob überhaupt
    einer vorgelegt wurde, der eine Person meinen *kann*. Wer daraus eine
    Zugangsschranke baut, braucht daneben eine Mengenbremse — siehe
    ``api/turn_auth.require_agent_caller``.

    Ohne Seiteneffekt, anders als :func:`set_turn_auth_block`: die Frage stellt
    sich vor der Übernahme, in einer FastAPI-Abhängigkeit.
    """
    block = (raw or "").strip()
    return _ist_wohlgeformt(block) and not block.lower().startswith(_ANONYM_PRAEFIX)


def has_auth_token() -> bool:
    """Gilt für den laufenden Aufruf ein Zugangsblock — aus Zug oder Anlage?"""
    return bool(_effective_token())


def handelt_mit_dem_block_der_anlage() -> bool:
    """Gilt für diesen Aufruf der Block der ANLAGE — kein eigener Zug-Block, aber einer
    gesetzt? Der Zug-Block geht vor, auch der anonyme (Paket 9: das Gastkonto schreibt
    nur hier, sonst handelte der Bot unter der anonymen Kennung)."""
    return not _block_des_zuges() and bool(_token())


def has_personal_auth() -> bool:
    """Steht hinter DIESEM Zug eine angemeldete Person? (A3a)

    Der Unterschied zu :func:`has_auth_token` ist die Anlage: deren Block hat
    der Betreiber einmal für alle gesetzt, er gehört einem Dienstkonto und nicht
    der Person vor dem Bildschirm. Für „darf gelesen werden" ist das egal — der
    MCP entscheidet ohnehin selbst. Für „darf **geschrieben** werden" ist es der
    ganze Unterschied: erlaubt ist das nur, wo eine echte Person mit
    WLO-Rechten dahintersteht (Nutzer-Entscheid 2026-08-12).

    Der anonyme Block zählt nicht (Review 2026-09-26): er ist wohlgeformt und
    wird für das Lesen übernommen, meint aber niemanden — dieselbe Grenze, die
    :func:`is_personal_block` am Agent-Endpunkt zieht.

    **Seit Paket 10 (Kurzaudit A-1) nur mit Bestätigung des MCP-Servers:** die Form
    allein hob mit ``WLO-Access-Block: wlo2.x`` die anonymen Deckel auf, und ein
    abgelaufener Block bot weiter Schreibwerkzeuge an. ``services/mcp/anmeldung``
    fragt zu Beginn jedes Zuges ``wlo_auth_status``; ohne diese Antwort gilt der
    Zug als anonym.
    """
    return zug_block_wirkt_persoenlich() and _bestaetigt()[0]


def caller_fingerprint() -> str:
    """Ein wiedererkennbares Kennzeichen des Aufrufers — ohne den Block (S6).

    Wozu: der MCP-Server antwortet **identitätsabhängig**. Seine eigene
    Werkzeug-Beschreibung sagt es (``wlo_auth_status``): ``anonymous`` = nur
    öffentliche Daten, ``service`` = dieselben Rechte für alle Nutzenden,
    ``user`` = die Rechte der angemeldeten Person. Live gemessen 2026-08-15
    lieferte der Server ``{"mode":"user","authenticated":true,…}`` — er handelt
    als bestimmter Mensch.

    Der Werkzeug-Zwischenspeicher ist dagegen **prozessweit** und überlebt
    Sitzungen (``services/mcp/tool_cache``). Ohne dieses Kennzeichen im
    Schlüssel bekäme die zweite Person die Treffer der ersten — auch solche,
    die sie selbst nie sehen dürfte.

    Die drei Fälle fallen dabei genau richtig:

    * **kein Block** → ``""``: alle anonymen Züge teilen einen Topf, denn sie
      sehen alle dasselbe.
    * **Block der Anlage** (Dienstkonto) → ein Kennzeichen für alle, weil alle
      unter demselben Konto handeln. Ein Topf ist hier richtig, nicht bloß
      erlaubt.
    * **persönlicher Block** → eigenes Kennzeichen, eigener Topf.

    **Warum ein Streuwert und nicht der Block selbst:** der Block verschlüsselt
    ein WLO-Passwort (``docs/AUTH.md`` §1). Als Klartext-Schlüssel läge er in
    einem prozessweiten Dict und damit in jedem Speicherauszug. SHA-256, gekürzt
    — die Kollisionswahrscheinlichkeit bei 64 Bit ist gegen die
    Speichergröße (1024 Einträge) ohne Bedeutung.
    """
    return fingerabdruck(_effective_token())


def fingerabdruck(block: str | None) -> str:
    """Der Fingerabdruck eines Blocks wie :func:`caller_fingerprint` — ohne ihn zu übernehmen.
    Für die Drosselung (Paket 19, M-4), die vor der Übernahme fragt; ``""`` ohne Block."""
    block = (block or "").strip()
    if not block:
        return ""
    return hashlib.sha256(block.encode("utf-8")).hexdigest()[:16]


def aufrufer_kennung() -> str:
    """Wem eine Abnahme gehört (Paket 10, Kurzaudit S-1): einer bestätigten Person
    ihre Kennung — der Server verschlüsselt jeden Block neu, ein Ticket-Tausch
    zwischen Vorschau und „Ja“ änderte sonst den Fingerabdruck —, sonst der
    Fingerabdruck des Blocks (:func:`caller_fingerprint`)."""
    person, kennung = _bestaetigt()
    if person and kennung and zug_block_wirkt_persoenlich():
        return kennung
    return caller_fingerprint()


def auth_mode() -> str:
    """Betriebsart der ANLAGE — ``"service"`` oder ``"anonymous"``.

    Bewusst NICHT zug-abhängig: das beantwortet ``/health``, und dort gibt es
    keinen Zug. Wäre es zug-abhängig, meldete dieselbe Anlage je nach zufällig
    mitlaufender Anfrage eine andere Betriebsart. Enthält den Block nie.
    """
    return "service" if _token() else "anonymous"
