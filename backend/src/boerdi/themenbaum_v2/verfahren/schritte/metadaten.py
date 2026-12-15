"""Fach, Bildungsstufe und Zielgruppe je Knoten (``options.auto_metadata``).

Nach ``app/pipeline/steps/infer_metadata.py`` des Themenbaumgenerators (``854ec1d``,
Apache-2.0). Stufe A ohne Sprachmodell: aus den Properties der zugeordneten Inhalte. Stufe B nur
für Felder, bei denen ``frame`` leer oder mehrwertig ist: Pakete zu 20, das Modell sieht nur
Bezeichnungen (keine URIs) und muss sie exakt schreiben; zurück geht es über den Schnappschuss.
"""

from __future__ import annotations

import asyncio

from pydantic import BaseModel, Field

from boerdi.themenbaum_v2.schema import FACH, ROLLE, STUFE
from boerdi.themenbaum_v2.schema_anfrage import AnfrageV2, Frame
from boerdi.themenbaum_v2.verfahren import prompts
from boerdi.themenbaum_v2.verfahren.baum import Node, assign_missing_keys, path, walk
from boerdi.themenbaum_v2.verfahren.fehler import LlmSchrittFehler
from boerdi.themenbaum_v2.verfahren.lauf import Lauf
from boerdi.themenbaum_v2.verfahren.schluessel_abgleich import match_keys
from boerdi.themenbaum_v2.verfahren.text import one_line, truncate_sentences
from boerdi.themenbaum_v2.verfahren.vokabeln import entries, is_known, label

STEP = "infer_metadata"
NODES_MARKER = "## Knoten"
BATCH = 20
_AUSZUG = 140
_HOCHSCHULE = "http://w3id.org/openeduhub/vocabs/educationalContext/hochschule"
_HS_PRAEFIX = "http://w3id.org/openeduhub/vocabs/hochschulfaechersystematik/"
_FELDER = (
    ("discipline", FACH, "Fach (discipline)"),
    ("educational_context", STUFE, "Bildungsstufe (educational_context)"),
    ("intended_end_user_role", ROLLE, "Zielgruppe (intended_end_user_role)"),
)


class NodeMetadata(BaseModel):
    key: str
    discipline: list[str] = Field(default_factory=list)
    educational_context: list[str] = Field(default_factory=list)
    intended_end_user_role: list[str] = Field(default_factory=list)


class MetadataResult(BaseModel):
    nodes: list[NodeMetadata]


def _aus_inhalten(roots: list[Node], req: AnfrageV2) -> None:
    je_id = {i.id: i for i in req.items or []}
    if not je_id:
        return
    f = req.frame
    rahmen = {FACH: set(f.discipline_uri), STUFE: set(f.educational_context_uri),
              ROLLE: set(f.intended_end_user_role_uri)}
    for k, _, _ in walk(roots):
        if not k.contents:
            continue
        for prop, erlaubt in rahmen.items():
            if k.properties.werte(prop):
                continue
            gefunden: list[str] = []
            for r in k.contents:
                item = je_id.get(r.id)
                for uri in item.properties.werte(prop) if item else []:
                    brauchbar = uri in erlaubt if erlaubt else is_known(uri, f.labels)
                    if uri not in gefunden and brauchbar:
                        gefunden.append(uri)
            if gefunden and (not erlaubt or len(gefunden) < len(erlaubt)):
                k.properties.root[prop] = gefunden


def _aus_rahmen(uris: list[str], f: Frame) -> list[tuple[str, str]]:
    return [(u, n) for u in uris if (n := label(u, f.labels))]


def _kandidaten(f: Frame) -> dict[str, list[tuple[str, str]]]:
    """Nur mehrdeutige Felder (leer oder mehrwertig im Rahmen)."""
    pools: dict[str, list[tuple[str, str]]] = {}
    hochschule = _HOCHSCHULE in f.educational_context_uri or any(
        u.startswith(_HS_PRAEFIX) for u in f.discipline_uri)
    if len(f.discipline_uri) > 1:
        pools["discipline"] = _aus_rahmen(f.discipline_uri, f)
    elif not f.discipline_uri:
        schema = "hochschulfaechersystematik" if hochschule else "discipline"
        tiefe = 2 if hochschule else None
        pools["discipline"] = [(e["uri"], e["label"]) for e in entries(schema, max_depth=tiefe)]
    for feld, attr, schema in (("educational_context", "educational_context_uri",
                                "educationalContext"),
                               ("intended_end_user_role", "intended_end_user_role_uri",
                                "intendedEndUserRole")):
        werte = getattr(f, attr)
        if len(werte) > 1:
            pools[feld] = _aus_rahmen(werte, f)
        elif not werte:
            pools[feld] = [(e["uri"], e["label"]) for e in entries(schema)]
    return {k: v for k, v in pools.items() if v}


def _kandidaten_text(pools: dict[str, list[tuple[str, str]]]) -> str:
    teile = []
    for feld, _, name in _FELDER:
        if eintraege := pools.get(feld):
            teile.append("\n".join([f"### {name}", *(f"- {n}" for _, n in eintraege)]))
    return "\n\n".join(teile)


def _braucht(k: Node, pools: dict) -> bool:
    return any(feld in pools and not k.properties.werte(prop) for feld, prop, _ in _FELDER)


def _zeile(k: Node, roots: list[Node]) -> str:
    zeile = f"- key: {k.key} | Pfad: {' > '.join(path(roots, k.key or ''))}"
    if k.description:
        zeile += f" | {one_line(truncate_sentences(k.description, _AUSZUG))}"
    return zeile


async def _paket(paket: list[Node], praefix: str, roots: list[Node],
                 je_label: dict[str, dict[str, str]], lauf: Lauf) -> int:
    zeilen = "\n".join(_zeile(k, roots) for k in paket)
    antwort = await lauf.complete_json(STEP, f"{praefix}{NODES_MARKER}\n{zeilen}", MetadataResult,
                                       max_tokens=600 + 80 * len(paket))
    je_key = {k.key: k for k in paket if k.key}
    baum = {k.key for k, _, _ in walk(roots) if k.key}
    passend = match_keys([n.key for n in antwort.nodes], list(je_key), elsewhere=baum)
    unbekannt = 0
    for i, n in enumerate(antwort.nodes):
        if i not in passend:
            continue
        k = je_key[passend[i]]
        for feld, prop, _ in _FELDER:
            karte = je_label.get(feld)
            if karte is None or k.properties.werte(prop):
                continue
            uris: list[str] = []
            for roh in getattr(n, feld):
                uri = karte.get(roh.strip().casefold())
                if uri is None:
                    unbekannt += 1
                elif uri not in uris:
                    uris.append(uri)
            if uris:
                k.properties.root[prop] = uris
    return unbekannt


async def infer_metadata(roots: list[Node], req: AnfrageV2, lauf: Lauf) -> None:
    assign_missing_keys(roots)
    _aus_inhalten(roots, req)
    pools = _kandidaten(req.frame)
    ziele = [k for k, _, _ in walk(roots) if _braucht(k, pools)] if pools else []
    if not ziele:
        return
    je_label = {f: {n.strip().casefold(): u for u, n in e} for f, e in pools.items()}
    praefix = prompts.render(STEP, context=lauf.context, candidates=_kandidaten_text(pools),
                             nodes="").rstrip() + "\n\n"
    pakete = [ziele[i: i + BATCH] for i in range(0, len(ziele), BATCH)]
    ergebnisse = await asyncio.gather(*(_paket(p, praefix, roots, je_label, lauf) for p in pakete),
                                      return_exceptions=True)
    unbekannt = gescheitert = 0
    for e in ergebnisse:
        if isinstance(e, LlmSchrittFehler):
            gescheitert += 1
        elif isinstance(e, BaseException):
            raise e
        else:
            unbekannt += e
    if unbekannt:
        lauf.warn("METADATA_LABEL_UNKNOWN", f"{unbekannt} unbekannte Vokabular-Bezeichnungen bei "
                  "der automatischen Metadaten-Zuordnung verworfen.", step=STEP)
    if gescheitert:
        lauf.warn("METADATA_FAILED", f"Automatische Metadaten-Zuordnung für {gescheitert} Gruppen "
                  "fehlgeschlagen; Frame-Vorgaben genutzt.", step=STEP)
