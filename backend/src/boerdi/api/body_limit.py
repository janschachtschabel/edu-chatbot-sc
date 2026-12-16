"""Obergrenze für Anfrage-Rümpfe — bevor FastAPI sie liest (Audit 2026-09-29).

**Warum eine eigene Schicht.** FastAPI liest den Rumpf, bevor Abhängigkeiten
laufen: JSON landet ganz im Speicher, Multipart-Dateien ganz auf der Platte —
vor dem Studio-Schlüssel und vor der Drossel. Die fachlichen Deckel an den
Endpunkten (Audio 10 MB, Ingest, Konfig-ZIP) greifen erst danach. Ohne diese
Schicht legte ein einziger Multi-GB-POST an ``/api/chat`` eine Replika lahm,
und ein großer Upload füllte die Platte, auf der auch Postgres liegt. uvicorn
kennt keine Rumpf-Grenze, traefik puffert nicht.

**Zwei Wege.** Mit ``Content-Length`` wird vorab abgewiesen (413, der Rumpf
wird gar nicht erst gelesen). Ohne Längenangabe (chunked) zählt ``receive``
mit und bricht beim Überschreiten mit einer ``HTTPException(413)`` ab — FastAPI
reicht sie aus dem Rumpf-Parser unverändert durch.

**Die Grenzen folgen den fachlichen Deckeln**, jeweils mit 1 MiB Luft für die
Multipart-Hülle; eine Grenze, die einen erlaubten Upload abschnitte, wäre ein
neuer Fehler. ``BOERDI_MAX_INGEST_MB=0`` bleibt der dokumentierte Weg zu
unbegrenzten Ingest-Uploads.

**Lage im Stapel:** innerhalb von CORS (sonst fehlten der 413 die CORS-Kopf-
zeilen, und das Widget sähe einen CORS-Fehler) und innerhalb des
Studio-Proxys (der Pfad ist dann schon auf ``/api/*`` umgeschrieben).
"""

from __future__ import annotations

from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from boerdi.api.scope_pfad import route_path
from boerdi.domain.config_models.upload import UploadSettings
from boerdi.services.snapshots import MAX_CONFIG_UPLOAD_BYTES
from boerdi.services.speech_proxy import MAX_AUDIO_BYTES
from boerdi.settings import get_settings

_MIB = 1024 * 1024

#: Anonyme Züge: Nachricht, Seitenkontext, Gastgeber-Anweisung, Agent-Auftrag
#: (bis 200 000 Zeichen) passen weit hinein.
_OEFFENTLICHE_ZUEGE = ("/api/chat", "/api/agent")
_OEFFENTLICH_BYTES = 2 * _MIB
#: Unterthemen im Themenbaum (U1-h): öffentlich, drei kurze Felder.
_ZWEIG = "/api/ui/themenbaum/zweig"
_ZWEIG_BYTES = 16 * 1024
#: Plan 2026-12-15 (Review TE, MAJOR 1): Rundreise zur Bearbeitungsansicht — Entwurf und Baum v2,
#: je höchstens ``api.ui_strukturentwurf.HOECHSTENS_BYTES`` (TV-8, Review 3, D: 1 000 000 Bytes;
#: ``/redaktion`` trägt zwei davon, Basis und Baum).
_STRUKTURENTWURF = ("/api/ui/strukturentwurf/vorschlag", "/api/ui/strukturentwurf/redaktion")
_STRUKTURENTWURF_BYTES = 2 * _MIB
#: Der Stand eines Ablauf-Auftrags (K1b): öffentlich, drei kurze Felder (Review 2026-11-07).
_AUFTRAG_STAND = "/api/ui/auftrag/stand"
#: Ein Dokument aus dem Auswahlfeld (U3-2a): die harte Obergrenze des Studio-Felds ``max_mb``
#: plus Platz für die Formularteile; die eingestellte Grenze prüft der Endpunkt (413 ``zu_gross``).
_DOKUMENT = "/api/ui/dokumente"
_DOKUMENT_BYTES = (UploadSettings.OBERGRENZE_MB + 1) * _MIB
_DOKUMENT_LOESCHEN = "/api/ui/dokumente/loeschen"
#: Paket U3-3a: eine Datei der Stapel-Ablage (Grenze je Datei wie beim Dokument), die
#: JSON-Aufrufe (Vorschau mit bis zu 200 Einträgen, Abschluss) mit 256 KiB.
_ABLAGE_DATEI = "/api/ui/ablage/datei"
_ABLAGE_JSON = ("/api/ui/ablage/vorbereiten", "/api/ui/ablage/abschluss")
_ABLAGE_JSON_BYTES = 256 * 1024
#: AS-1: ein Ablauf mit seinen Testfällen — reichlich für 60 Schritte und 20 Testfälle; die
#: Simulation rechnet je Modul-Schritt über die Teile (Review AS-1, Befund 9).
_ABLAUF_TESTEN = "/api/config/ablauf-testen"
_ABLAUF_TESTEN_BYTES = 2 * _MIB
#: Alles andere (Studio-JSON, Konfig-Bereiche, Text-Ingest).
_ALLGEMEIN_BYTES = 16 * _MIB
_KONFIG_UPLOADS = ("/api/config/restore", "/api/config/factory/upload")


def _unter(pfad: str, praefix: str) -> bool:
    return pfad == praefix or pfad.startswith(praefix + "/")


def body_limit_for(path: str) -> int | None:
    """Die Rumpf-Grenze für ``path`` in Bytes — ``None`` heißt unbegrenzt."""
    if path == "/api/speech/transcribe":
        return MAX_AUDIO_BYTES + _MIB
    if path in _KONFIG_UPLOADS:
        return MAX_CONFIG_UPLOAD_BYTES + _MIB
    if path == "/api/rag/ingest/file":
        max_mb = get_settings().max_ingest_mb
        return (max_mb + 1) * _MIB if max_mb > 0 else None
    if path in (_ZWEIG, _DOKUMENT_LOESCHEN, _AUFTRAG_STAND):
        return _ZWEIG_BYTES
    if path in _STRUKTURENTWURF:
        return _STRUKTURENTWURF_BYTES
    if path == _DOKUMENT:
        return _DOKUMENT_BYTES
    if path == _ABLAGE_DATEI:
        return _DOKUMENT_BYTES
    if path in _ABLAGE_JSON:
        return _ABLAGE_JSON_BYTES
    if path == _ABLAUF_TESTEN:
        return _ABLAUF_TESTEN_BYTES
    if any(_unter(path, p) for p in _OEFFENTLICHE_ZUEGE):
        return _OEFFENTLICH_BYTES
    return _ALLGEMEIN_BYTES


class BodySizeLimitMiddleware:
    """Reine ASGI-Schicht: Streams und SSE laufen ungepuffert durch."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # Ohne ``root_path``, wie der Router (Paket 10, Audit L-4).
        grenze = body_limit_for(route_path(scope))
        if grenze is None:
            await self.app(scope, receive, send)
            return

        laenge = _content_length(scope)
        if laenge is not None and laenge > grenze:
            await _zu_gross(grenze)(scope, receive, send)
            return

        gelesen = 0

        async def begrenzt() -> Message:
            nonlocal gelesen
            nachricht = await receive()
            if nachricht["type"] == "http.request":
                gelesen += len(nachricht.get("body", b""))
                if gelesen > grenze:
                    raise HTTPException(413, _text(grenze))
            return nachricht

        await self.app(scope, begrenzt, send)


def _content_length(scope: Scope) -> int | None:
    for name, wert in scope.get("headers") or []:
        if name == b"content-length":
            try:
                return int(wert)
            except ValueError:
                return None
    return None


def _text(grenze: int) -> str:
    return f"Anfrage zu groß (höchstens {grenze // _MIB} MB)."


def _zu_gross(grenze: int) -> JSONResponse:
    return JSONResponse({"detail": _text(grenze)}, status_code=413)
