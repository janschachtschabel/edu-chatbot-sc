"""Typed config-area editors (P2-5) — privacy, tone-modifiers, welcome,
context-actions, canvas/material-types.

Port of ALT config_areas.py. The DATA and VALIDATION are preserved 1:1;
storage is jsonb via the loader facade (write_area) instead of YAML text,
so ALT's custom yaml-dumper machinery is intentionally not carried over.
Mounted under /api/config by config.py; Studio auth is applied there.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException, Security
from pydantic import BaseModel

from boerdi.api.config_antworten import konflikt_antwort
from boerdi.api.deps import Lang, require_studio_key
from boerdi.domain import startchips
from boerdi.i18n import msg
from boerdi.services import config_loader as cl
from boerdi.services.ablauf import ausloeser
from boerdi.services.config_conflict import ConfigConflict

router = APIRouter(
    prefix="/api/config", tags=["config"],
    dependencies=[Security(require_studio_key)],
)


# ── Privacy (safety forced true on write — audit trail can't be silenced) ──
class PrivacyConfig(BaseModel):
    messages: bool = True
    memory: bool = True
    quality: bool = True
    safety: bool = True  # read-only; PUT ignores the sent value


@router.get("/privacy", response_model=PrivacyConfig)
async def get_privacy_config(lang: Lang) -> PrivacyConfig:
    # Paket 18E: ein unbrauchbarer Wert wirft (fail-closed) — hier ein Hinweis statt 500.
    try:
        return PrivacyConfig(**cl.load_privacy_config())
    except ValueError as e:
        raise HTTPException(409, msg(lang, "privacy.unreadable", error=e)) from e


@router.put("/privacy", response_model=PrivacyConfig)
async def update_privacy_config(cfg: PrivacyConfig, lang: Lang) -> PrivacyConfig:
    # Nur die vier Schalter ersetzen — der Bereich trägt auch ``retention_days``;
    # bis 2026-10-30 fiel eine im Studio gesetzte Frist hier still auf 30 zurück.
    # Aus der DB (der Cache kann hinter einer anderen Replik liegen) und ohne
    # hineinzuschreiben: ``read_area`` liefert dasselbe Objekt wie der Cache.
    gelesen = await cl.read_area("01-base/privacy-config")
    vorhanden = gelesen[0] if gelesen else {}
    bestand = vorhanden.get("logging")
    try:
        # Bedingt auf den eben gelesenen Stand (Review 2026-10-30): schrieb dazwischen jemand
        # anderes — etwa die Frist im Aufbewahrungs-Panel —, ginge seine Änderung sonst still
        # verloren.
        await cl.write_area("01-base/privacy-config", {**vorhanden, "logging": {
            **(bestand if isinstance(bestand, dict) else {}),
            "messages": bool(cfg.messages),
            "memory": bool(cfg.memory),
            "quality": bool(cfg.quality),
            "safety": True,  # hardcoded on
        }}, expected_version=gelesen[1] if gelesen else None, create_only=not gelesen)
    except ConfigConflict as e:
        raise konflikt_antwort(e, lang, anlegen=not gelesen) from e
    return PrivacyConfig(**cl.load_privacy_config())


# ── Tone modifiers (persona frontmatter + default fallback) ────────────────
class ToneModifier(BaseModel):
    tone: str = "locker"
    length_bias: float = 0.0  # [-0.3 .. +0.3]
    formality: str = "wie_user"  # duzen | siezen | wie_user
    card_text_mode: str = "minimal"  # minimal | reference | highlight (config_loader/tone.py)
    override: bool = False


class ToneModifiersPayload(BaseModel):
    modifiers: dict[str, ToneModifier]
    default_modifier: ToneModifier


@router.get("/tone-modifiers", response_model=ToneModifiersPayload)
async def get_tone_modifiers() -> ToneModifiersPayload:
    cfg = cl.load_tone_modifiers_config()
    return ToneModifiersPayload(
        modifiers={k: ToneModifier(**v) for k, v in cfg["modifiers"].items()},
        default_modifier=ToneModifier(**cfg["default"]),
    )


@router.put("/tone-modifiers", response_model=ToneModifiersPayload)
async def update_tone_modifiers(payload: ToneModifiersPayload, lang: Lang) -> ToneModifiersPayload:
    """Persona modifiers go into each persona area's frontmatter; the
    default stays in 01-base/tone-modifiers (fallback for unknown personas)."""
    failed: list[str] = []
    for pid, mod in payload.modifiers.items():
        if not await cl.update_persona_modifier_in_frontmatter(pid, mod.model_dump()):
            failed.append(pid)
    if failed:
        # ALT: partial writes stay (each persona is independent); surface the
        # failed subset so the Studio shows its error state instead of a false OK.
        raise HTTPException(
            500, msg(lang, "tone.partial", failed=", ".join(sorted(failed))),
        )
    await cl.write_area("01-base/tone-modifiers",
                        {"default_modifier": payload.default_modifier.model_dump()})
    cfg = cl.load_tone_modifiers_config()
    return ToneModifiersPayload(
        modifiers={k: ToneModifier(**v) for k, v in cfg["modifiers"].items()},
        default_modifier=ToneModifier(**cfg["default"]),
    )


# ── Welcome ────────────────────────────────────────────────────────────────
class StartChipIn(BaseModel):
    """Plan 2026-12-11 (E1): ein Startchip (``domain/startchips``)."""

    label: str = ""
    label_en: str = ""
    kind: Literal["text", "ablauf"] = "text"
    ablauf: str | None = None


class WelcomeConfig(BaseModel):
    greeting: str
    # C1-g2b-Nachtrag: ohne diese Felder löschte jeder Schreibzugriff über
    # diese Route die englische Fassung (das YAML wird hier feldweise neu
    # gebaut). Optional mit leerer Vorgabe — ein Aufrufer, der sie nicht kennt,
    # bekommt keinen Fehler.
    greeting_en: str = ""
    #: Plan 2026-12-11 (E1): ersetzt ``quick_replies``/``tour_reply`` (je Sprache).
    start_chips: list[StartChipIn] = []


@router.get("/welcome", response_model=WelcomeConfig)
async def get_welcome_config() -> WelcomeConfig:
    return WelcomeConfig(**cl.load_welcome_config())


@router.put("/welcome", response_model=WelcomeConfig)
async def update_welcome_config(cfg: WelcomeConfig, lang: Lang) -> WelcomeConfig:
    greeting = (cfg.greeting or "").strip()
    if not greeting:
        raise HTTPException(400, msg(lang, "field.empty", field="greeting"))
    # Review R5a-2: was das Lesen still verwürfe oder umdeutete, weist das Schreiben ab
    for nr, roh in enumerate(cfg.start_chips, start=1):
        if not (roh.label.strip() or roh.label_en.strip()):
            raise HTTPException(400, msg(lang, "welcome.labelEmpty", nr=nr))
        if roh.kind == "ablauf" and not (roh.ablauf or "").strip():
            raise HTTPException(400, msg(lang, "welcome.ablaufMissing", nr=nr))
    chips = startchips.chips({"start_chips": [c.model_dump() for c in cfg.start_chips]})
    if not chips:
        raise HTTPException(400, msg(lang, "welcome.noReplies"))
    # Ein Ablauf-Chip auf einen Ablauf, den es nicht gibt, ist ein Tippfehler — einer, der nur
    # gerade aus ist, nicht (das Studio sagt es am Eintrag; das Widget lässt ihn weg).
    for chip in chips:
        if chip["kind"] == "ablauf" and ausloeser.laden(chip["ablauf"]) is None:
            raise HTTPException(400, msg(lang, "welcome.ablaufUnknown", ablauf=chip["ablauf"]))
    # Die englische Fassung wird NICHT verlangt: leer heißt „nicht gepflegt", und wer nur
    # Deutsch pflegt, soll nicht an einer Prüfung scheitern, die er nicht kennt.
    await cl.write_area("01-base/welcome-config", {"welcome": {
        "greeting": greeting, "greeting_en": (cfg.greeting_en or "").strip(),
        "start_chips": chips,
    }})
    return WelcomeConfig(**cl.load_welcome_config())


# ── Context actions ────────────────────────────────────────────────────────
class ContextPill(BaseModel):
    label: str
    label_en: str = ""
    kind: str  # action | text | report | ablauf
    action: str = ""
    #: Review R5a-3 (E2): nur bei ``kind: ablauf`` — der Ablauf, den die Pill startet.
    ablauf: str | None = None


class ContextGreetings(BaseModel):
    collection: str
    content: str
    topic: str


class ContextPills(BaseModel):
    collection: list[ContextPill]
    content: list[ContextPill]
    topic: list[ContextPill]


class ContextGreetingsEn(BaseModel):
    """Wie ``ContextGreetings``, aber jedes Feld optional: eine nicht gepflegte
    Sprache ist kein Fehler (C1-g2b)."""

    collection: str = ""
    content: str = ""
    topic: str = ""


class ContextActionsConfig(BaseModel):
    enabled: bool = True
    report_url: str
    greetings: ContextGreetings
    greetings_en: ContextGreetingsEn = ContextGreetingsEn()
    pills: ContextPills
    curate_prompt: str


_PILL_KINDS = {"action", "text", "report", "ablauf"}


def _clean_pills(
    pills: list[ContextPill], kind_name: str, lang: Lang,
) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for p in pills:
        label = (p.label or "").strip()
        kind = (p.kind or "").strip().lower()
        if not label:
            raise HTTPException(400, msg(lang, "pills.labelEmpty", field=f"pills.{kind_name}"))
        if kind not in _PILL_KINDS:
            raise HTTPException(400, msg(lang, "pills.badKind", field=f"pills.{kind_name}"))
        # `label_en` wird nicht auf Leere geprüft: leer heißt „nicht gepflegt".
        entry: dict[str, str] = {
            "label": label, "label_en": (p.label_en or "").strip(), "kind": kind,
        }
        if kind == "action":
            action = (p.action or "").strip()
            if not action:
                raise HTTPException(
                    400, msg(lang, "pills.actionMissing", field=f"pills.{kind_name}"),
                )
            entry["action"] = action
        if kind == "ablauf":
            ablauf = (p.ablauf or "").strip()
            if not ablauf:
                raise HTTPException(
                    400, msg(lang, "pills.ablaufMissing", field=f"pills.{kind_name}"))
            if ausloeser.laden(ablauf) is None:
                raise HTTPException(400, msg(lang, "pills.ablaufUnknown",
                                             field=f"pills.{kind_name}", ablauf=ablauf))
            entry["ablauf"] = ablauf
        out.append(entry)
    if not out:
        raise HTTPException(400, msg(lang, "pills.none", field=f"pills.{kind_name}"))
    return out


@router.get("/context-actions", response_model=ContextActionsConfig)
async def get_context_actions_config() -> ContextActionsConfig:
    return ContextActionsConfig(**cl.load_context_actions())


@router.put("/context-actions", response_model=ContextActionsConfig)
async def update_context_actions_config(
    cfg: ContextActionsConfig, lang: Lang,
) -> ContextActionsConfig:
    report_url = (cfg.report_url or "").strip()
    if not report_url:
        raise HTTPException(400, msg(lang, "field.empty", field="report_url"))
    greetings = {
        "collection": (cfg.greetings.collection or "").strip(),
        "content": (cfg.greetings.content or "").strip(),
        "topic": (cfg.greetings.topic or "").strip(),
    }
    for kind, text in greetings.items():
        if not text:
            raise HTTPException(400, msg(lang, "field.empty", field=f"greetings.{kind}"))
    pills = {
        "collection": _clean_pills(cfg.pills.collection, "collection", lang),
        "content": _clean_pills(cfg.pills.content, "content", lang),
        "topic": _clean_pills(cfg.pills.topic, "topic", lang),
    }
    curate_prompt = (cfg.curate_prompt or "").strip()
    if not curate_prompt:
        raise HTTPException(400, msg(lang, "field.empty", field="curate_prompt"))
    greetings_en = {
        "collection": (cfg.greetings_en.collection or "").strip(),
        "content": (cfg.greetings_en.content or "").strip(),
        "topic": (cfg.greetings_en.topic or "").strip(),
    }
    # Nur ERSETZEN, was dieses Modell kennt — der Rest bleibt stehen.
    # Der Bereich ist jünger als sein Editor: er trägt inzwischen
    # ``own_hosts``, vier weitere Seitenarten (search/home/external/editorial)
    # und die Dubletten-Texte. Bis 2026-08-23 baute dieser PUT den Bereich
    # feldweise NEU zusammen und löschte alles Übrige still mit — mit
    # ``own_hosts`` verschwand dabei die Liste, an der hängt, ob der Bot eine
    # Seite als unsere erkennt (dann gilt jede als fremd). Das Studio schreibt
    # über ``/config/data/{area}`` und war nie betroffen; dieser Weg blieb
    # scharf. Den Editor stattdessen um alle elf Schlüssel zu erweitern wäre
    # eine Vertragsänderung für einen Endpunkt, den niemand dafür nutzt.
    vorhanden = cl.area("01-base/context-actions").get("context_actions") or {}

    def _ueberlagert(schluessel: str, teil: dict) -> dict:
        """Je Seitenart ersetzen; die unbekannten Arten behalten."""
        bestand = vorhanden.get(schluessel)
        return {**bestand, **teil} if isinstance(bestand, dict) else dict(teil)

    await cl.write_area("01-base/context-actions", {"context_actions": {
        **vorhanden,
        "enabled": bool(cfg.enabled), "report_url": report_url,
        "greetings": _ueberlagert("greetings", greetings),
        "greetings_en": _ueberlagert("greetings_en", greetings_en),
        "pills": _ueberlagert("pills", pills),
        "curate_prompt": curate_prompt,
    }})
    return ContextActionsConfig(**cl.load_context_actions())


# ── Canvas material types ──────────────────────────────────────────────────
class CanvasMaterialType(BaseModel):
    id: str
    label: str
    # Additiv am eingefrorenen Vertrag, wie beim C1-g2b-Nachtrag: ohne dieses
    # Feld würde ein PUT über diese schmale Route die englischen
    # Beschriftungen still löschen. Der Studio-Editor schreibt zwar über
    # `/config/data/{area}`, die Route hier bleibt aber offen (C1-g2e).
    label_en: str = ""
    emoji: str = ""
    category: str  # didaktisch | analytisch
    structure: str = ""


class CanvasMaterialTypesPayload(BaseModel):
    material_types: list[CanvasMaterialType]


@router.get("/canvas/material-types", response_model=CanvasMaterialTypesPayload)
async def get_canvas_material_types() -> CanvasMaterialTypesPayload:
    items = cl.load_canvas_material_types() or []
    return CanvasMaterialTypesPayload(material_types=[CanvasMaterialType(**i) for i in items])


@router.put("/canvas/material-types", response_model=CanvasMaterialTypesPayload)
async def update_canvas_material_types(
    payload: CanvasMaterialTypesPayload,
) -> CanvasMaterialTypesPayload:
    seen: set[str] = set()
    valid_categories = {"didaktisch", "analytisch"}
    for mt in payload.material_types:
        if mt.id in seen:
            raise HTTPException(400, f"Duplicate id: {mt.id}")
        seen.add(mt.id)
        if mt.category not in valid_categories:
            raise HTTPException(
                400, f"Invalid category '{mt.category}' for id '{mt.id}' "
                f"(must be one of {sorted(valid_categories)})",
            )
    # Materialvorlagen 2026-12-07: die Einstellungen neben der Liste (Schalter, gemeinsame
    # Regeln) kennt diese schmale Route nicht — sie bleiben stehen, statt still zu verschwinden.
    await cl.write_area(
        "05-canvas/material-types",
        {**cl.load_canvas_material_settings(),
         "material_types": [mt.model_dump() for mt in payload.material_types]},
    )
    items = cl.load_canvas_material_types() or []
    return CanvasMaterialTypesPayload(material_types=[CanvasMaterialType(**i) for i in items])
