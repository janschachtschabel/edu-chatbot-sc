"""Generic config file CRUD + JSON-schema export + MCP registry read +
public guide-mode bundle (P2). Typed area editors live in config_areas.py
and config_elements.py; snapshots/backup in config_snapshots.py.

DB areas replace files (V2): the ``path`` parameter stays the area key
(with a ``.yaml``/``.md`` suffix for compatibility). GET /schema/{area}
is new (V3, JSON schema per area for the generic formly renderer).
"""

import asyncio
import logging

import yaml
from fastapi import APIRouter, HTTPException, Request, Response, Security
from pydantic import BaseModel

from boerdi.api.config_antworten import konflikt_antwort
from boerdi.api.config_documents import pruefe_kennung
from boerdi.api.config_guards import (
    _MCP_AREA,
    _assert_area_document_safe,
    _assert_servers_public,
    _resolve_area,
    is_restorable_area_key,
    modell_fehler,
    pruefe_ohne_zugangsdaten,
    url_einwand,
)
from boerdi.api.deps import Lang, require_studio_key
from boerdi.api.schemas import ConfigFile
from boerdi.domain import mcp_vertrag, startchips
from boerdi.domain.anmelde_herkunft import anmeldung_erlaubt
from boerdi.domain.config_models.schema import area_schema
from boerdi.domain.fremdwerkzeug import NAME_UNGUELTIG, flach, verwerfgruende
from boerdi.domain.mcp_herkunft import anzeige_adresse, mcp_herkunft
from boerdi.i18n import msg
from boerdi.obs.log_format import ausnahme_text
from boerdi.obs.tasks import _spawn_background
from boerdi.obs.trace_id import fehlernummer
from boerdi.services import config_loader as cl
from boerdi.services import seed_io
from boerdi.services.ablauf import ausloeser, startchip
from boerdi.services.config_conflict import ConfigConflict
from boerdi.services.config_loader.mcp import (
    _PRIMARY_ID,
    hauptserver_adresse,
    hauptserver_vertrag,
    hauptserver_vorgabe,
)
from boerdi.services.mcp import arg_resolvers, faehigkeiten, tool_descriptions, transport
from boerdi.services.url_safety import UnsafeUrlError, assert_public_url
from boerdi.settings import get_settings

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/config", tags=["config"],
    dependencies=[Security(require_studio_key)],
)
public_router = APIRouter(prefix="/api/config", tags=["config"])


# ── generic area CRUD (ALT: file-based; NEU: DB areas, key = path sans ext) ──
@router.get("/files")
async def list_config_files() -> list[dict]:
    return cl.list_config_files()


@router.get("/file")
async def get_config_file(path: str) -> dict:
    """Raw file text plus its ``version`` — read from the database, so the
    version the raw editor saves against is the stored one (Paket 4, D5)."""
    try:
        key = cl._strip_ext(cl._validate_config_path(path))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid path") from None
    row = await cl.read_area(key)
    if row is None:
        raise HTTPException(status_code=404, detail="File not found")
    data, version = row
    return {"path": path, "content": cl.serialize_area(data), "version": version}


@router.put("/file")
async def update_config_file(file: ConfigFile, lang: Lang) -> dict:
    """Persist raw file text.

    Malformed YAML is the caller's mistake, not a server fault: ``safe_load``
    raises ``yaml.YAMLError`` (a subclass of neither ``ValueError`` nor
    anything else caught here), so before 9-3 a typo in the studio's raw editor
    produced a 500 with a stack trace instead of a message the editor could
    act on. The parser's own message names the line and column.

    The text is parsed BEFORE anything is persisted, so the document checks
    (MCP egress, reserved pattern id) and the model gate see exactly what would
    be stored. Since Paket 4 (D3, external audit F07) that gate is the one the
    form tab passes too (422), and the key follows the restore rule — one leaf
    per pattern or persona, no ``.`` segment.

    ``expected_version`` / ``create`` make the write conditional (D5): 409
    instead of overwriting a save made since the editor loaded the text.
    """
    try:
        key = cl._strip_ext(cl._validate_config_path(file.path))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid path") from None
    if not is_restorable_area_key(key):
        raise HTTPException(status_code=400, detail="Invalid path")
    try:
        key, data = cl.parse_config_file(file.path, file.content)
    except (yaml.YAMLError, ValueError) as e:
        raise HTTPException(400, msg(lang, "file.unreadable", error=e)) from e
    await asyncio.to_thread(_assert_area_document_safe, key, data, lang)
    fehler = modell_fehler(key, data)
    if fehler:
        raise HTTPException(status_code=422, detail=fehler)
    await pruefe_kennung(key, data, lang)  # Paket 6, S1: eine Kennung je Ordner
    mcp_vorher = await _mcp_vor_dem_speichern(key, data, lang)
    # Parses the same text the same way again — the request body cannot change
    # in between, so the stored document is the one just checked.
    try:
        version = await cl.write_config_file(
            file.path, file.content,
            expected_version=file.expected_version, create_only=file.create)
    except ConfigConflict as e:
        raise konflikt_antwort(e, lang, anlegen=file.create) from e
    if mcp_vorher is not None and isinstance(data, dict):
        await _nach_dem_speichern(data.get("servers"), mcp_vorher)
    return {"status": "saved", "path": file.path, "version": version}


# ── MCP registry (GET list + PUT replace + POST discover). GET enriches each
# enabled server with a tool_descriptions map (5-min TTL cache, A7 "don't cache
# errors"); the fetch + cache live in services/mcp/tool_descriptions.py — spec §4
# keeps the network I/O out of the router.
@router.get("/mcp-servers")
async def get_mcp_servers(response: Response) -> list[dict]:
    """The registry. Its version rides in ``X-Config-Version`` (Paket 4, D5):
    the body is a list, and the Studio saves against that version. The fresh
    read also refreshes the cache the list is built from."""
    row = await cl.read_area(_MCP_AREA)
    if row is not None:
        response.headers["X-Config-Version"] = str(row[1])
    return await tool_descriptions.load_mcp_servers_with_descriptions()


class AreaData(BaseModel):
    data: dict
    # Paket 4, D5 — both optional; see ``ConfigFile``.
    expected_version: int | None = None
    create: bool = False


class McpServerUpdate(BaseModel):
    servers: list[dict]
    expected_version: int | None = None
    # Paket 20 (A3): wie ``AreaData`` — ohne bekannte Version schreibt das Studio nur,
    # wenn noch keine Zeile da ist, statt bedingungslos.
    create: bool = False


@router.put("/mcp-servers")
async def update_mcp_servers(data: McpServerUpdate, lang: Lang) -> dict:
    """Replace the MCP server registry.

    Every non-primary URL is SSRF-checked before anything is persisted (ALT audit
    T8, stored SSRF): the backend POSTs to each enabled server on every chat turn,
    so an internal URL accepted here would fire once per conversation.

    The primary (``wlo-mcp``): a URL entered in the studio is checked the same way (S10); only
    the env default may point inside the network, and ``save_mcp_servers`` drops it. A changed
    primary is fetched again right after the response (S11).
    """
    # MCP-Review 2026-12-11 (Befund 6): dasselbe Modell-Tor wie Formular, Rohtext und Restore —
    # ein ``tools`` als Text machte die Zuordnung sonst still zum Teilwort-Vergleich.
    fehler = modell_fehler(_MCP_AREA, {"servers": data.servers})
    if fehler:
        raise HTTPException(status_code=422, detail=fehler)
    await asyncio.to_thread(_assert_servers_public, data.servers, lang)
    vorher = (hauptserver_adresse(), hauptserver_vertrag())
    await _pruefe_neuen_hauptserver(_hauptserver_nachher(data.servers, vorher)[0], vorher[0], lang)
    try:
        version = await cl.save_mcp_servers(data.servers, expected_version=data.expected_version,
                                            create_only=data.create)
    except ConfigConflict as e:
        raise konflikt_antwort(e, lang, anlegen=data.create) from e
    await _nach_dem_speichern(data.servers, vorher)
    return {"status": "saved", "count": len(data.servers), "version": version}


async def _mcp_vor_dem_speichern(key: str, data: object, lang: str) -> tuple[str, str] | None:
    """MCP-Review 2026-12-11 (Befund 7): Formular und Rohtext speichern das Dokument wie es ist —
    ohne ``save_mcp_servers``. Für den MCP-Bereich deshalb dieselben Schritte wie die Liste:
    der Hauptserver-Eintrag muss da sein, ein neuer Hauptserver braucht den Handschlag. Gibt den
    Stand vorher zurück (für :func:`_nach_dem_speichern`), sonst ``None``."""
    if key != _MCP_AREA:
        return None
    servers = data.get("servers") if isinstance(data, dict) else None
    servers = servers if isinstance(servers, list) else []
    if not any(isinstance(s, dict) and s.get("id") == _PRIMARY_ID for s in servers):
        raise HTTPException(400, msg(lang, "mcp.hauptserverFehlt", id=_PRIMARY_ID))
    vorher = (hauptserver_adresse(), hauptserver_vertrag())
    await _pruefe_neuen_hauptserver(_hauptserver_nachher(servers, vorher)[0], vorher[0], lang)
    return vorher


async def _nach_dem_speichern(servers: object, vorher: tuple[str, str] | None) -> None:
    """Ist der Hauptserver gewechselt, die Stände dazu neu holen (S11)."""
    if vorher is None or not isinstance(servers, list):
        return
    if _hauptserver_nachher(servers, vorher) != vorher:
        # Plan 2026-12-09, S11: dieser Prozess holt die Liste des neuen Servers sofort; die übrigen
        # verwerfen ihren Stand beim nächsten Zugriff und holen im Takt. Review 10.12. (3): vor
        # der Antwort (höchstens kurz), damit das Studio gleich den neuen Stand zeigt
        faehigkeiten.vergessen()
        tool_descriptions.cache_leeren()
        try:
            await asyncio.wait_for(faehigkeiten.nachfragen(), _NEUABRUF_FRIST_S)
        except TimeoutError:
            logger.info("MCP-Hauptserver gewechselt: Werkzeugliste kommt mit dem nächsten Takt")
        # Nutzer 10.12.: beim Einbinden einmal prüfen, ob der Server ein Vokabular führt, und es
        # dann vorladen — im Hintergrund, das Speichern wartet nicht darauf.
        _spawn_background(arg_resolvers.vokabular_einbinden())


#: Review 10.12. (3): so lange wartet das Speichern höchstens auf die neue Werkzeugliste.
_NEUABRUF_FRIST_S = 8.0
#: Review 10.12. (Befund 3): so lange darf der Handschlag am neuen Hauptserver dauern.
_HANDSCHLAG_FRIST_S = 10.0


async def _pruefe_neuen_hauptserver(neu: str, bisher: str, lang: str) -> None:
    """Vor dem Speichern: antwortet unter der neuen Adresse ein Server der edu-sharing-Familie?

    Bis hier wurde jede https-Adresse gespeichert — auch eine ohne MCP-Server, und der Chat sagte
    danach für alle „nicht erreichbar“. Die Vorgabe aus der Umgebung und eine unveränderte Adresse
    brauchen keinen Handschlag. Der Zugangsblock der Anlage geht dabei nicht mit: die Adresse
    ist noch nicht der Hauptserver (``transport.resolve_mcp_url``).
    """
    if neu in (bisher, hauptserver_vorgabe()):
        return
    try:
        async with asyncio.timeout(_HANDSCHLAG_FRIST_S):
            gefunden = await transport.discover_server(neu)
    except Exception as err:  # noqa: BLE001 — jeder Transportfehler heißt: so nicht speichern
        logger.info("Neuer MCP-Hauptserver antwortet nicht (%s)", type(err).__name__)
        raise HTTPException(400, msg(lang, "mcp.hauptserverAntwortetNicht")) from err
    namen = [str(t.get("name") or "") for t in gefunden.get("tools") or []]
    if not mcp_vertrag.zur_familie((gefunden.get("server") or {}).get("software"), namen):
        raise HTTPException(400, msg(lang, "mcp.hauptserverFremd"))


def _hauptserver_nachher(servers: list[dict], vorher: tuple[str, str]) -> tuple[str, str]:
    """Adresse und Linie des Hauptservers, wie der gespeicherte Stand sie ergibt. Fehlt er in
    der Liste, behält ``save_mcp_servers`` den bisherigen Eintrag — dann bleibt alles wie vorher."""
    eintrag = next((s for s in servers if isinstance(s, dict) and s.get("id") == _PRIMARY_ID),
                   None)
    if eintrag is None:
        return vorher
    url = str(eintrag.get("url") or "").strip().rstrip("/") or hauptserver_vorgabe()
    vertrag = str(eintrag.get("vertrag") or "").strip() or get_settings().mcp_contract
    return url, vertrag


class McpDiscoverBody(BaseModel):
    """MCP-Review 2026-12-11 (Befund 5): die Adresse im Rumpf — in der Abfrage stand sie in
    Zugriffslogs."""

    url: str = ""


@router.post("/mcp-servers/discover")
async def discover_mcp_tools(
    lang: Lang, url: str = "", body: McpDiscoverBody | None = None,
) -> dict:
    """Handshake an MCP server once and list its tools, without registering it.

    The SSRF guard sits in *front* of the egress, not behind a stored value like
    the PUT above: this endpoint dials whatever URL it is handed, so an internal
    URL must be rejected before the handshake fires rather than before a later
    write (ALT audit T8/T9). A transport failure is a 502 — the server is
    reachable-or-not from here, it is not the caller's bad request.
    """
    url = ((body.url if body else "") or url).strip()
    if not url:
        raise HTTPException(status_code=400, detail=msg(lang, "mcp.urlRequired"))
    pruefe_ohne_zugangsdaten(url, "?", lang)
    try:
        # Im Thread (Paket 4, C5): ``getaddrinfo`` blockierte sonst den
        # Event-Loop samt allen Chat-Zügen dieses Workers.
        await asyncio.to_thread(assert_public_url, url)
    except UnsafeUrlError as e:
        raise HTTPException(status_code=400, detail=url_einwand(e, lang)) from e
    try:
        # Additiv: ``server`` (Name, Kurzbeschreibung) für „Server hinzufügen“; ``tools`` bleibt.
        gefunden = await transport.discover_server(url)
        # Review m2: was die Laufzeit verwerfen würde, trägt ``verworfen`` (Grund-Kennung).
        roh = gefunden["tools"]
        tools = [{**t, "description": transport.fremde_beschreibung(t.get("description")),
                  # Review 4, NIT-5: ein ungültiger Name nur bereinigt anzeigen — übernommen
                  # wird ein verworfenes Werkzeug nie.
                  **({"name": flach(t.get("name"), 200) or "?"} if grund == NAME_UNGUELTIG
                     else {}),
                  **({"verworfen": grund} if grund else {})}
                 for t, grund in zip(roh, verwerfgruende(roh), strict=True)]
        return {"url": url, "server": gefunden["server"], "tools": tools}
    except Exception as e:
        # Paket 18E: der Grund stand nur im Studio-Text. Der Traceback nur auf DEBUG —
        # ein gescheiterter Handschlag ist meist das Netz, kein Bug.
        logger.warning("MCP-Discovery %s fehlgeschlagen (%s)", anzeige_adresse(url),
                       type(e).__name__,
                       exc_info=logger.isEnabledFor(logging.DEBUG))
        # Paket 19 (N-12): ``error=e`` brachte den Text des Servers ins Studio (ein ``McpError``
        # wiederholt mitunter die Eingabe) — jetzt ohne Fremdtext, mit Fehlernummer.
        raise HTTPException(502, msg(lang, "mcp.connectFailed",
                                     error=ausnahme_text(e) or type(e).__name__,
                                     nummer=fehlernummer())) from e


# backup / restore + snapshots + factory live in config_snapshots.py (P2-7).


# ── NEW (V3): JSON schema + JSON data per area, for the generic studio form ──
# The key and document rules these endpoints apply live in config_guards.py.
@router.get("/schema/{area:path}")
async def get_area_schema(area: str) -> dict:
    """JSON schema of the area's pydantic model (P2-6) — grouped file keys
    (03-patterns/*, 04-personas/*) resolve to their group model."""
    return area_schema(_resolve_area(area)[1])


@router.get("/data/{area:path}")
async def get_area_data(area: str) -> dict:
    """The area's stored document as JSON — the counterpart /schema needs.

    ``/config/file`` returns YAML *text*, which a form cannot bind to. An area
    that has a model but no row yields ``{}`` rather than 404: the schema is
    there, so the form renders defaults and the first save creates it.

    ``type`` says which file the raw editor must ask for, served from the same
    ``seed_io.is_md_area`` predicate ``read_config_file`` uses to decide how to
    serialize. The studio therefore never guesses it from the document shape,
    and the two sides cannot disagree about a document.

    ``version`` is what a save names as ``expected_version`` (Paket 4, D5),
    ``None`` while no row exists — then the save names ``create``. Read from
    the database, not the cache: after a conflict, "reload" must show the
    stored state even while another replica's NOTIFY is still on its way.
    """
    key, _ = _resolve_area(area, file_key=True)
    row = await cl.read_area(key)
    data, version = row if row is not None else ({}, None)
    if key == startchips.BEREICH:
        # Plan 2026-12-11 (E1): ein altes Dokument (``quick_replies`` + ``tour_reply``) bekommt der
        # Editor in der neuen Form — sonst stünde im Formular eine leere Chipliste, und das
        # nächste Speichern verlöre die Chips. Gespeichert wird erst, was das Studio schickt.
        data = startchips.umschreiben(data)
    return {"area": key, "data": data, "version": version,
            "type": "md" if seed_io.is_md_area(data) else "yaml"}


@router.put("/data/{area:path}")
async def update_area_data(area: str, payload: AreaData, lang: Lang) -> dict:
    """Replace the area's document (9-3a). ``data`` is the WHOLE document.

    GET/PUT are a read-modify-write pair, and that is deliberate. The area
    models pin only part of the tree — measured against the ALT config, 357
    data paths sit below or beside a pinned key without being pinned
    themselves (``01-base/policy`` -> ``rules[*].effect.disclaimer``,
    ``01-base/classify-overrides`` -> ``pattern_disambiguators_legacy[*]``).
    A schema-driven form therefore edits a *copy of the whole document* and
    submits it whole; the unpinned parts ride along untouched.

    Merging server-side was the other candidate and is worse: a deep merge
    cannot express deletion (dropping a list entry or a whole section would be
    impossible), and a shallow one would only have protected the top level —
    which is not where the unpinned keys are. Replace also matches every typed
    area endpoint, so the store has one write semantic, not two.

    Validation is a gate, not a transform: the submitted *raw* dict is
    persisted, never the model dump — dumping would inject defaults for every
    absent optional field and rewrite the document the editor saw.
    """
    key, _ = _resolve_area(area, file_key=True)
    await asyncio.to_thread(_assert_area_document_safe, key, payload.data, lang)
    # One gate for the form, the raw text and the restore (Paket 4, D3).
    fehler = modell_fehler(key, payload.data)
    if fehler:
        raise HTTPException(status_code=422, detail=fehler)
    await pruefe_kennung(key, payload.data, lang)  # Paket 6, S1: eine Kennung je Ordner
    mcp_vorher = await _mcp_vor_dem_speichern(key, payload.data, lang)
    try:
        version = await cl.write_area(
            key, payload.data, updated_by="studio-form",
            expected_version=payload.expected_version, create_only=payload.create)
    except ConfigConflict as e:
        raise konflikt_antwort(e, lang, anlegen=payload.create) from e
    if mcp_vorher is not None and isinstance(payload.data, dict):
        await _nach_dem_speichern(payload.data.get("servers"), mcp_vorher)
    # ``type`` as in GET (Paket 4b, A2): without it the area editor fetched a
    # Markdown area's raw text as ``.yaml`` after a form save.
    return {"status": "saved", "area": key, "data": payload.data, "version": version,
            "type": "md" if seed_io.is_md_area(payload.data) else "yaml"}


def _mcp_auth_base() -> str:
    """Herkunft des MCP-Servers für die Anmeldung im Browser (C5-c2).

    Nur ``scheme://host[:port]``. Der Werkzeug-Pfad (``/mcp``) gehört nicht
    dazu: die Entdeckungs-Dokumente liegen unter ``/.well-known/…`` an der
    Wurzel. Und nur die Herkunft — der Rest der Server-Registrierung ist
    Betriebswissen und hat in einem öffentlichen Bündel nichts verloren.

    Leer bei fehlender oder unbrauchbarer Angabe; das Widget liest das als
    „diese Anlage bietet keine Anmeldung an" und bietet den Chip nicht an.
    Dieselbe Herkunft erlaubt die CSP der Studio-Seite (``domain/mcp_herkunft``).
    """
    return mcp_herkunft(hauptserver_adresse())


# ── public: widget boot bundle (trusted_domains + header_nav + welcome) ────
@public_router.get("/guide-mode")
async def get_guide_mode(request: Request) -> dict:
    """Widget boot request (P2-8) — shape identical to ALT config_areas.py:
    guide-mode config + header_nav buttons + welcome, one round-trip."""
    cfg = cl.load_guide_mode_config()
    cfg["header_nav"] = cl.load_header_nav_config().get("buttons", [])
    # Plan 2026-12-11 (E1): die Startchips als Zeichenketten wie bisher — Ablauf-Chips als
    # Direktaktion, nur startbare (jedes Widget-Bundle zeigt sie ohne Änderung)
    cfg["welcome"] = startchip.begruessung_fuers_widget(cl.load_welcome_config())
    # C5-c2: neues Feld, KEIN Vertragsbruch — die Rückgabe ist ``dict``, im
    # Dokument also ein offenes Objekt. Eine eigene Route wäre einer gewesen.
    # Nutzer-Entscheid 2026-10-15 (A-2): eine geschlossene Anlage nennt die Anmeldung nur
    # Seiten, die sie bedient — ohne Adresse bietet das Widget weder Knopf noch Ticket-Tausch an.
    s = get_settings()
    erlaubt = anmeldung_erlaubt(
        request.headers.get("origin"), allow_all=s.cors_allow_all,
        origins=s.cors_origin_list, origin_regex=s.cors_origin_regex)
    cfg["mcp_auth_base"] = _mcp_auth_base() if erlaubt else ""
    # Plan 2026-11-15: die Adresse des Sitzungs-Tauschs auf dem Host des Repositorys, nach
    # derselben Regel. Das Widget geht den Weg nur, wenn sie die Herkunft seiner Seite hat.
    cfg["mcp_session_url"] = s.mcp_session_url if erlaubt else ""
    # AS-7b (Plan 2026-11-09 §5m, F-7): Abläufe mit Auslöser ``seite`` — das Widget bietet sie unter
    # der Begrüßung an, wenn die Seite passt. Neues Feld im offenen Objekt, wie ``mcp_auth_base``.
    cfg["ablauf_seiten"] = ausloeser.seiten_angebote()
    return cfg
