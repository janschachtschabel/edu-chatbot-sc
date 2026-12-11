"""Checks a generic config write runs before anything is stored.

Split out of ``api/config.py`` (Paket 4, D3): the endpoints stay there, the
rules a document and its key must satisfy live here — shared by the Studio's
write paths (``config.py``) and the restore paths (``config_snapshots.py``).
The answers to a write that failed (400 not storable, 409 conflict) moved to
``api/config_antworten.py`` (Paket 6).
"""

import logging
from typing import Any
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from boerdi.domain import regel_regex
from boerdi.domain.config_models.patterns import ist_reservierte_kennung
from boerdi.domain.fremdwerkzeug import modellpraefix
from boerdi.i18n import Locale, msg
from boerdi.services import config_loader as cl
from boerdi.services.config_loader.mcp import _PRIMARY_ID, _VERTRAEGE, hauptserver_vorgabe
from boerdi.services.url_safety import UnsafeUrlError, assert_public_url

logger = logging.getLogger(__name__)

#: The area the MCP registry is stored in. Named here because three endpoints
#: can write it and only one of them is *about* MCP.
_MCP_AREA = "05-knowledge/mcp-servers"
#: One area per pattern below this prefix (``03-patterns/<name>``).
_PATTERN_PREFIX = "03-patterns/"
#: The guide rules: their ``message_rules`` patterns must compile (Paket 4, D6).
_GUIDE_RULES_AREA = "02-domain/guide-rules"
#: The policy rules: their ``match.message_regex`` must compile (Paket 6, B1).
_POLICY_AREA = "01-base/policy"
_ABLAEUFE_ORDNER = "06-ablaeufe/"


def _assert_servers_public(servers: object, lang: Locale, *, vorgabe_erlaubt: bool = True) -> None:
    """Reject a registry that would point the backend at an internal address.

    Stored SSRF (ALT audit T8): the backend POSTs to every enabled server on
    each chat turn, so one accepted ``http://169.254.169.254`` fires once per
    conversation.

    The primary (``wlo-mcp``): a URL set in the studio meets the same check (S10); only the env
    default (``MCP_SERVER_URL``) may point inside the network. The registry PUT echoes that
    default back and ``save_mcp_servers`` drops it; the raw area paths store the document as is,
    so there (``vorgabe_erlaubt=False``) the default must be left out (Review 10.12. (2)).

    Löst Namen auf (``getaddrinfo``, blockierend): async Aufrufer rufen diese Prüfung und
    alles, was sie enthält (``_assert_area_document_safe``, ``pruefe_bereiche``), per
    ``asyncio.to_thread`` — ein langsamer DNS hielte sonst den ganzen Prozess an (Paket 20, B1).
    """
    _assert_kennungen_getrennt(servers, lang)
    for srv in servers if isinstance(servers, list) else []:
        if not isinstance(srv, dict):
            continue
        if srv.get("id") == _PRIMARY_ID:
            _assert_hauptserver(srv, lang, vorgabe_erlaubt=vorgabe_erlaubt)
            continue
        srv_url = (srv.get("url") or "").strip()
        if not srv_url:
            continue
        pruefe_ohne_zugangsdaten(srv_url, srv.get("id") or "?", lang)
        try:
            assert_public_url(srv_url)
        except UnsafeUrlError as e:
            raise HTTPException(400, msg(lang, "mcp.serverRejected", id=srv.get("id") or "?",
                                         error=url_einwand(e, lang))) from e


def pruefe_ohne_zugangsdaten(url: str, server_id: str, lang: Locale) -> None:
    """Keine ``nutzer:geheim@`` in einer Server-Adresse (Review 10.12. (2): die Liste zeigt sie im
    Klartext). Seit dem MCP-Review 2026-12-11 (Befund 5) für JEDEN Server und die Werkzeugsuche,
    nicht nur den Hauptserver. 400 ohne die Adresse im Text."""
    teile = urlsplit(url)
    if teile.username is not None or teile.password is not None:
        raise HTTPException(400, msg(lang, "mcp.serverRejected", id=server_id,
                                     error=msg(lang, "mcp.ohneZugangsdaten")))


def _assert_hauptserver(srv: dict, lang: Locale, *, vorgabe_erlaubt: bool = True) -> None:
    """Plan 2026-12-09, S10: eine im Studio eingetragene Adresse des Hauptservers bekommt die
    Anmeldung jeder Person und das Dienst-Token — sie muss öffentlich sein wie jeder weitere
    Server. Nur die Vorgabe aus der Umgebung (``MCP_SERVER_URL``) darf intern zeigen; das
    Studio schickt sie unverändert zurück. Eine unbekannte Server-Linie: 422.
    TODO (S13): Freigabeliste erlaubter Adressen in der Umgebung."""
    vertrag = str(srv.get("vertrag") or "").strip()
    if vertrag and vertrag not in _VERTRAEGE:
        raise HTTPException(422, msg(lang, "mcp.vertragUnbekannt", value=vertrag[:40]))
    srv_url = str(srv.get("url") or "").strip().rstrip("/")
    if not srv_url:
        return
    if srv_url == hauptserver_vorgabe():
        if vorgabe_erlaubt:
            return
        # roh gespeichert gewänne die Vorgabe still, wenn MCP_SERVER_URL später wechselt
        raise HTTPException(400, msg(lang, "mcp.vorgabeNichtEintragen"))
    teile = urlsplit(srv_url)
    if teile.scheme.lower() != "https":
        # Review 10.12. (3): Zugangsblöcke, Sitzungen und Dienst-Token gingen im Klartext
        raise HTTPException(400, msg(lang, "mcp.serverRejected", id=_PRIMARY_ID,
                                     error=msg(lang, "mcp.nurHttps")))
    pruefe_ohne_zugangsdaten(srv_url, _PRIMARY_ID, lang)
    try:
        assert_public_url(srv_url)
    except UnsafeUrlError as e:
        raise HTTPException(400, msg(lang, "mcp.serverRejected", id=_PRIMARY_ID,
                                     error=url_einwand(e, lang))) from e


def _assert_kennungen_getrennt(servers: object, lang: Locale) -> None:
    """Zwei weitere Server mit demselben Modellpräfix teilten sich den Namensraum
    ``kennung__werkzeug`` — das erste Werkzeug gewänne still (Review 4, MINOR-7). 422 — auch
    bei zweimal derselben Kennung (Review 5, MINOR-1)."""
    praefixe: dict[str, str] = {}
    for srv in servers if isinstance(servers, list) else []:
        if not isinstance(srv, dict):
            continue
        sid = str(srv.get("id") or "")
        if not sid or sid == _PRIMARY_ID:
            continue
        praefix = modellpraefix(sid)
        if praefix in praefixe:
            raise HTTPException(422, msg(lang, "mcp.kennungKollision", a=praefixe[praefix],
                                         b=sid))
        praefixe[praefix] = sid


def url_einwand(fehler: UnsafeUrlError, lang: Locale) -> str:
    """Warum eine Adresse abgewiesen wurde — in der Sprache des Studios statt im
    englischen Text des Wächters (Paket 9)."""
    if fehler.grund == "unbekannt":
        return msg(lang, "url.unknownHost", detail=fehler.host)
    return msg(lang, "url.notAllowed")


def _assert_area_document_safe(key: str, data: object, lang: Locale, *,
                                einzeln: bool = True) -> None:
    """Per-area document checks the GENERIC write paths must not skip.

    ``PUT /config/data/{area}`` and ``PUT /config/file`` accept any area, so
    without this the guard on ``PUT /mcp-servers`` was only a guard against
    using that one endpoint — the studio's schema form and its raw-text tab
    reach the same document and neither is about MCP. Found while building the
    9-4 "Wissen" view; pinned by the two ``*_rejects_internal_url`` tests.

    Since review 2026-10-03 also the reserved pattern id ``AGENT``: the model
    rejects it on a typed write only, and the loader drops such a pattern
    silently — a write that reports "saved" must not end there. The restore
    paths (``config_snapshots``) run this check as well.

    Since Paket 4 (D6) also the guide rules' patterns: an invalid regular
    expression was stored and then skipped only at runtime. Since Paket 6 (B1)
    the policy rules' ``message_regex`` as well, both with the engine the
    runtime uses (``domain/regel_regex``).
    """
    if key == _MCP_AREA and isinstance(data, dict):
        _assert_servers_public(data.get("servers"), lang, vorgabe_erlaubt=False)
    if key.startswith(_PATTERN_PREFIX) and isinstance(data, dict):
        frontmatter = data.get("frontmatter")
        kennung = frontmatter.get("id") if isinstance(frontmatter, dict) else None
        if ist_reservierte_kennung(kennung):
            raise HTTPException(
                400, msg(lang, "patterns.idReserved", value=repr(str(kennung).strip()))
            )
    if key == _GUIDE_RULES_AREA and isinstance(data, dict):
        _assert_guide_patterns_compile(data.get("message_rules"), lang)
    if key == _POLICY_AREA and isinstance(data, dict):
        _assert_policy_patterns_compile(data.get("rules"), lang)
    if key.startswith(_ABLAEUFE_ORDNER) and isinstance(data, dict):
        _assert_ablauf_ausfuehrbar(data, lang)
    if key == _KESTRA_AREA and isinstance(data, dict):
        _assert_flows_in_obergrenze(data, lang)
        _assert_kennzeichnung_ist_freigegeben(data, lang)
        # Review TW-6, Befund 5: nur beim Speichern dieses einen Bereichs — ein Satz Bereiche
        # (Werksabgleich, Wiederherstellen) ändert die Abläufe womöglich mit
        if einzeln:
            _assert_aktive_ablaeufe_behalten_ihre_flows(data, lang)
            _assert_schreibende_flows_tragen_den_vermerk(data, lang)


#: Paket KF: die Freigabe der Kestra-Flows (``01-base/kestra-flows``).
_KESTRA_AREA = "01-base/kestra-flows"


def _assert_flows_in_obergrenze(data: dict, lang: Locale) -> None:
    """Review KF, Befund 4: ein Flow außerhalb von ``B_API_JOBS_FLOWS`` wirkte still nicht — und
    „Prüfen“ meldete ihn als „nicht freigegeben“, obwohl er hier steht. Deshalb gleich beim
    Speichern abweisen, mit der Obergrenze im Text."""
    from boerdi.services.auftraege import client

    obergrenze = client.obergrenze()
    kestra = data.get("kestra")
    flows = kestra.get("flows") if isinstance(kestra, dict) else None
    if obergrenze is None or not isinstance(flows, list):
        return
    draussen = [f.strip() for f in flows if isinstance(f, str) and f.strip()
                and f.strip() not in obergrenze]
    if draussen:
        raise HTTPException(400, msg(lang, "kestra.ausserhalb", value=", ".join(draussen)[:300],
                                     erlaubt=", ".join(sorted(obergrenze))[:300]))


def _assert_kennzeichnung_ist_freigegeben(data: dict, lang: Locale) -> None:
    """Paket G, Review F/G (G2, G4): als „schreibt ins Repository“ lässt sich nur ein freigegebener
    Flow kennzeichnen — eine Kennzeichnung ohne Freigabe wirkte auf nichts und bliebe stehen, bis
    der Flow aus anderem Grund freigegeben wird. Freigegeben heißt: in ``flows``; ist die Liste
    leer, in der Freigabe der Umgebung (``B_API_JOBS_FLOWS``, sonst die Werksvorgabe) — eine
    Anlage, die nur dort freigibt, könnte sonst keinen Flow kennzeichnen.

    Hier und nicht im Modell: die Umgebung kennt das Modell nicht. Die Regel hängt nur am Dokument
    und an der Umgebung, gilt also auch für einen Satz Bereiche. Die Antwort ist ein Einwand am
    Feld (422 wie ein Modellfehler), in der Sprache des Studios."""
    from boerdi.domain.config_models.kestra_flows import KestraFlowsArea
    from boerdi.services.auftraege import client

    try:
        kestra = KestraFlowsArea.model_validate(data).kestra
    except ValidationError:
        return   # die Modellprüfung meldet das
    frei = frozenset(kestra.flows) or client.obergrenze() or client.WERKSVORGABE
    fremd = [f for f in kestra.schreibende_flows if f not in frei]
    if fremd:
        # ein Einwand in der Form der Modellfehler (``modell_fehler``): Bereich, Stelle, Art, Satz
        einwand = {
            "area": _KESTRA_AREA, "loc": ["kestra", "schreibende_flows"], "type": "value_error",
            "msg": msg(lang, "kestra.kennzeichnung_ohne_freigabe", value=", ".join(fremd)[:300],
                       erlaubt=", ".join(sorted(frei))[:300])}
        raise HTTPException(422, [einwand])


def _assert_aktive_ablaeufe_behalten_ihre_flows(data: dict, lang: Locale) -> None:
    """Review 12.11., Befund 8: wer einen Flow aus der Freigabe nimmt, den ein **eingeschalteter**
    Ablauf nutzt, bräche ihn still (zur Laufzeit ``nicht_erlaubt``) — also beim Speichern abweisen
    und die Abläufe nennen."""
    from boerdi.domain.config_models.kestra_flows import KestraFlowsArea
    from boerdi.services.ablauf import ausloeser
    from boerdi.services.auftraege import client

    try:
        kestra = KestraFlowsArea.model_validate(data).kestra
    except ValidationError:
        return   # die Modellprüfung meldet das
    obergrenze = client.obergrenze()
    if not kestra.an:
        frei: frozenset[str] = frozenset()
    elif kestra.flows:
        frei = frozenset(kestra.flows) & obergrenze if obergrenze is not None \
            else frozenset(kestra.flows)
    else:
        frei = obergrenze or client.WERKSVORGABE
    # Review TW-6, Befund 5: nur, was heute freigegeben ist und jetzt wegfiele — ein Flow, der
    # nie freigegeben war, sperrt das Speichern nicht. Rückmeldung 16.11. (Review m4): ein Schritt
    # mit Ersatzweg (``bei_fehler``) bricht nicht — wie in der Prüfung der Abläufe
    entzogen = client.freigegebene_flows() - frei
    betroffen = sorted({f"{a.id} ({s.flow})" for a in ausloeser.katalog() if a.aktiv
                        for s in a.schritte
                        if s.typ == "auftrag" and s.flow in entzogen and not s.bei_fehler})
    if betroffen:
        raise HTTPException(400, msg(lang, "kestra.genutzt", value=", ".join(betroffen)[:400]))


def _assert_schreibende_flows_tragen_den_vermerk(data: dict, lang: Locale) -> None:
    """Paket G (Plan 2026-11-20): wer einen Flow als „schreibt ins Repository“ kennzeichnet, den
    ein **eingeschalteter** Ablauf ohne den Vermerk ``repo_schreibt`` startet, bekäme eine
    Kennzeichnung ohne Wirkung — der Ablauf liefe weiter den Direktweg ohne Rückfrage, bis ihn
    jemand öffnet und prüft. Also beim Speichern abweisen und die Abläufe nennen."""
    from boerdi.domain.config_models.kestra_flows import KestraFlowsArea
    from boerdi.services.ablauf import ausloeser

    try:
        neu = frozenset(KestraFlowsArea.model_validate(data).kestra.schreibende_flows)
    except ValidationError:
        return   # die Modellprüfung meldet das
    betroffen = sorted({f"{a.id} ({s.flow})" for a in ausloeser.katalog() if a.aktiv
                        for s in a.schritte
                        if s.typ == "auftrag" and s.flow in neu and not s.repo_schreibt})
    if betroffen:
        raise HTTPException(400, msg(lang, "kestra.ohne_vermerk",
                                     value=", ".join(betroffen)[:400]))


def _assert_ablauf_ausfuehrbar(data: dict, lang: Locale) -> None:
    """Paket A1: ein Ablauf muss den Prüfungen des Treibers genügen (``services/ablauf/pruefung``)
    — Ziele, Ende, Module, Werkzeuge, Teilnamen, Schleifen. Seit AS-0 ein Dokument je Ablauf; dass
    die Kennung zum Schlüssel passt, prüft ``config_kennungen`` (wie bei den Personas)."""
    from pydantic import ValidationError

    from boerdi.domain.config_models.ablauf import AblaufArea
    from boerdi.services.ablauf.pruefung import pruefe

    try:
        ablauf = AblaufArea.model_validate(data)
    except ValidationError:
        return   # die Modellprüfung meldet das (422 mit allen Einwänden)
    if befunde := pruefe(ablauf, lang):
        raise HTTPException(400, msg(lang, "ablaeufe.ungueltig", value="; ".join(befunde)[:900]))


def _assert_guide_patterns_compile(rules: object, lang: Locale) -> None:
    """Every guide-rule pattern must compile — as the injector compiles it
    (stripped, case-insensitive). The 400 names the rule by position and label."""
    for nr, rule in enumerate(rules if isinstance(rules, list) else [], start=1):
        if not isinstance(rule, dict):
            continue
        pattern = str(rule.get("pattern") or "").strip()
        if not pattern:
            continue  # the loader drops a rule without a pattern
        try:
            regel_regex.uebersetze(pattern)
        except regel_regex.RegexFehler as e:
            raise HTTPException(400, msg(
                lang, "guide.patternInvalid", nr=nr, label=rule.get("label") or "?", error=e,
            )) from e


def _assert_policy_patterns_compile(rules: object, lang: Locale) -> None:
    """Every policy ``match.message_regex`` must compile — as ``assess_policy``
    compiles it (case-sensitive on the lowered message). Before, an invalid one
    was stored and the rule then silently never matched."""
    for nr, rule in enumerate(rules if isinstance(rules, list) else [], start=1):
        match = rule.get("match") if isinstance(rule, dict) else None
        pattern = match.get("message_regex") if isinstance(match, dict) else None
        if not pattern:
            continue
        # Kein Text (``2024``, eine Liste): die Laufzeit wirft daran einen
        # TypeError, nicht ``RegexFehler`` (Review Paket 6) — darum hier ab.
        if not isinstance(pattern, str):
            raise HTTPException(400, msg(
                lang, "policy.regexInvalid", nr=nr, id=rule.get("id") or "?",
                error=type(pattern).__name__,
            ))
        try:
            regel_regex.uebersetze(pattern, ignore_case=False)
        except regel_regex.RegexFehler as e:
            raise HTTPException(400, msg(
                lang, "policy.regexInvalid", nr=nr, id=rule.get("id") or "?", error=e,
            )) from e


#: The areas whose model covers a whole DIRECTORY of files. They are legal
#: as a schema target (one model describes every file) but never as a document
#: key — no row is stored under them. ``06-ablaeufe`` since AS-0 (YAML documents, the id in
#: the field ``id`` instead of the frontmatter).
_GROUPED_AREAS = ("03-patterns", "04-personas", "06-ablaeufe")


def _is_file_key(key: str) -> bool:
    """Does this key address exactly one stored document?

    ``model_for`` answers for *any* ``03-patterns/…`` key, so on its own it
    accepts ``03-patterns/``, ``03-patterns/a/b/c`` and the bare group key —
    each of which would create a junk row that then shows up in the area list
    and, for a `03-patterns/`-shaped one, in pattern classification.
    """
    from boerdi.domain.config_models import AREA_MODELS

    one_leaf = _single_group_leaf(key)
    if one_leaf is not None:
        return one_leaf
    return key in AREA_MODELS


def _single_group_leaf(key: str) -> bool | None:
    """Is ``key`` exactly one document below a grouped area? ``None`` when the
    key belongs to no group; the bare group key is no document, nor is a ``.``
    leaf (the form path took ``03-patterns/.``, the restore refused it)."""
    for group in _GROUPED_AREAS:
        if key == group:
            return False
        if key.startswith(f"{group}/"):
            leaf = key[len(group) + 1:]
            return bool(leaf) and "/" not in leaf and leaf not in (".", "..")
    return None


def _resolve_area(area: str, *, file_key: bool = False) -> tuple[str, type[BaseModel]]:
    """Area key -> (validated key, area model), or the matching HTTP error.

    ``model_for`` is an allow-list and would be guard enough on its own, except
    for the two grouped prefixes: it answers for *any* ``03-patterns/…`` key,
    so ``03-patterns/../../evil`` would pass and create a junk row.

    ``file_key=True`` additionally demands a key that addresses one document —
    required for reading and writing, not for the schema, which is per model.
    """
    from boerdi.domain.config_models import GESTRICHENE_BEREICHE, model_for

    try:
        key = cl._validate_config_path(area)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid path") from None
    model = model_for(key)
    # Review AS-0, Befund 1: ein gestrichener Bereich hat kein Modell mehr — außer er liegt in
    # einem Ordner (``06-ablaeufe/katalog``); dort sprang die Ordner-Regel ein.
    if (model is None or key in GESTRICHENE_BEREICHE
            or (file_key and not _is_file_key(key))):
        raise HTTPException(status_code=404, detail=f"unknown config area: {area}")
    return key, model


def is_restorable_area_key(key: str) -> bool:
    """May a restore write ``key``? The path rule of the raw file write
    (``PUT /config/file``), not the model allow-list of a typed write.

    Audit 2026-09-29, A-M7: ``../…`` from a crafted ZIP must not land in the
    store, ``export_tree`` would write it outside its folder. The model list is
    too narrow for a restore (review 2026-10-03): areas without a model exist —
    a hand-written one from the raw editor, say — and must come back.

    Since Paket 4 (D3, external audit F07) also no ``.`` segment — it stored
    the same document under a second name — and below ``03-patterns/`` and
    ``04-personas/`` exactly one leaf, by the rule of ``_is_file_key``. Since
    Paket 9 no retired area either: an old backup brought them back.
    """
    from boerdi.domain.config_models import GESTRICHENE_BEREICHE

    if key in GESTRICHENE_BEREICHE:
        return False
    try:
        if cl._validate_config_path(key) != key:
            return False
    except ValueError:
        return False
    segments = key.split("/")
    if not all(segments) or "." in segments:
        return False
    return _single_group_leaf(key) is not False


def pruefe_bereiche(areas: dict[str, dict], lang: Locale, *,
                    einzeln: bool = False) -> dict[str, dict]:
    """Die Prüfung vor einem Schreiben vieler Bereiche — Wiederherstellen und
    Auslieferungsstand (Paket 6, W2) — über ALLE Bereiche, bevor etwas
    geschrieben wird. Gibt die schreibbaren Bereiche zurück.

    Drei Prüfungen: Schlüssel müssen gültige Bereichspfade sein (Audit
    2026-09-29, A-M7; andere werden mit Warnung übersprungen); Dokumente
    bestehen die Ausgangsprüfungen eines Studio-Schreibens
    (``_assert_area_document_safe``, Review 2026-10-03; ein Fehler antwortet
    400); und jeder Bereich mit Modell besteht es (Paket 4, D3; eine 422 mit
    allen Einwänden, jeder mit ``area``).
    """
    gueltig: dict[str, dict] = {}
    einwaende: list[dict] = []
    for key, data in areas.items():
        if not is_restorable_area_key(key):
            logger.warning("skipping %r, not a valid config area path", key)
            continue
        _assert_area_document_safe(key, data, lang, einzeln=einzeln)
        einwaende += [{"area": key, **f} for f in modell_fehler(key, data)]
        gueltig[key] = data
    if einwaende:
        raise HTTPException(status_code=422, detail=einwaende)
    return gueltig


def modell_fehler(key: str, data: object) -> list[dict[str, Any]]:
    """What the area model objects to in ``data`` — empty when nothing does or
    the area has no model (those pass, as on a restore).

    Validation is a gate, not a transform: callers store the raw document, never
    the model dump. Hand-built entries: pydantic's own carry ``input`` and
    ``url``, and the input is the submitted config content — no need to echo it
    back. ``ctx`` (the bound, the expected values) lets the Studio say
    „Mindestens 70" at the field (ST-2e) — plain values only.
    """
    from boerdi.domain.config_models import model_for

    model = model_for(key)
    if model is None:
        return []
    try:
        model.model_validate(data)
    except ValidationError as e:
        return [
            # ein eigener ``ValueError`` des Modells ist für die Redaktion geschrieben —
            # ohne pydantics Vorsatz „Value error, “
            {"loc": list(err["loc"]), "type": err["type"],
             "msg": (err["msg"].removeprefix("Value error, ")
                     if err["type"] == "value_error" else err["msg"]),
             **_plain_ctx(err)}
            for err in e.errors()
        ]
    return []


def _plain_ctx(err: Any) -> dict[str, Any]:
    """``ctx`` of a validation error with plain values only (ST-2e).

    A ``value_error`` carries the raised exception there — neither JSON nor
    anything the Studio should show. Empty result: no ``ctx`` key at all.
    """
    ctx = {k: v for k, v in (err.get("ctx") or {}).items()
           if isinstance(v, (bool, int, float, str))}
    return {"ctx": ctx} if ctx else {}
