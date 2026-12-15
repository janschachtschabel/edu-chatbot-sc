"""Antwortformat v2 des Themenbaumgenerators (``schema_version 2.0``) als pydantic-Modelle.

Nach ``app/schemas/response_v2.py``, ``common.py`` und ``properties.py`` des Generators
(Apache-2.0). Abweichung: ``metadata.generation`` bleibt ein freies Objekt — der Chatbot reicht es
nur durch (für einen späteren ``refine`` beim Generator) und wertet es nicht aus.

Fremdfelder fallen still weg (``extra="ignore"``); Grenzen, die das Format selbst nicht kennt
(Tiefe, Zahl der Knoten, Textlängen), prüft :mod:`.pruefung`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel, field_validator, model_validator
from pydantic_core import PydanticUndefined

SCHEMA_VERSION = "2.0"

# Die Properties, die der Chatbot an einem Knoten versteht. Andere fallen mit Hinweis weg
# (pruefung), weil ein unbekanntes Feld beim späteren Schreiben unbemerkt in WLO landen würde.
TITEL = "cm:title"
KURZTITEL = "ccm:collectionshorttitle"
BESCHREIBUNG = "cm:description"
SCHLAGWORTE = "cclom:general_keyword"
FACH = "ccm:taxonid"
STUFE = "ccm:educationalcontext"
ROLLE = "ccm:educationalintendedenduserrole"
BEKANNTE_PROPERTIES = (TITEL, KURZTITEL, BESCHREIBUNG, SCHLAGWORTE, FACH, STUFE, ROLLE)
VOKABULAR_PROPERTIES = {FACH: "fach", STUFE: "stufe", ROLLE: "rolle"}


class NodeStatus(StrEnum):
    new = "new"
    unchanged = "unchanged"
    changed = "changed"
    moved = "moved"
    suggested = "suggested"


class OriginType(StrEnum):
    topic = "topic"
    document = "document"
    folder = "folder"
    cluster = "cluster"
    feedback = "feedback"


class UnassignedReason(StrEnum):
    off_topic = "off_topic"
    low_confidence = "low_confidence"
    no_matching_node = "no_matching_node"
    excluded = "excluded"


def _doppelpunkt(schluessel: str) -> str:
    """``cm_title`` (alte Schreibweise des Generators) → ``cm:title``."""
    if ":" in schluessel:
        return schluessel
    for praefix in ("cm", "ccm", "cclom", "sys", "virtual"):
        if schluessel.startswith(f"{praefix}_"):
            return f"{praefix}:{schluessel[len(praefix) + 1:]}"
    return schluessel


class Properties(RootModel[dict[str, list[str]]]):
    """edu-sharing-Properties: jeder Wert ist eine Liste von Texten."""

    root: dict[str, list[str]] = Field(default_factory=dict)

    @model_validator(mode="before")
    @classmethod
    def _normalisiert(cls, daten: Any) -> Any:
        if daten is None or daten is PydanticUndefined:   # Properties() ohne Wert
            return {}
        if isinstance(daten, Properties):
            return daten.root
        if not isinstance(daten, dict):
            raise ValueError("properties muss ein Objekt sein")  # noqa: TRY004 — pydantic
        aus: dict[str, list[str]] = {}
        for schluessel, wert in daten.items():
            werte = wert if isinstance(wert, list) else [wert]
            if any(isinstance(w, dict | list) for w in werte):
                raise ValueError(f"property '{schluessel}' darf nur einfache Werte tragen")
            aus[_doppelpunkt(str(schluessel))] = [str(w) for w in werte if w is not None]
        return aus

    def werte(self, schluessel: str) -> list[str]:
        return list(self.root.get(schluessel, []))

    def erster(self, schluessel: str) -> str | None:
        werte = self.werte(schluessel)
        return werte[0] if werte else None


class _Aus(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")


class ContentRef(_Aus):
    id: str = Field(min_length=1, max_length=200)
    node_id: str | None = Field(None, alias="nodeId", max_length=200)
    confidence: float = Field(1.0, ge=0, le=1)


class Origin(_Aus):
    type: OriginType
    id: str | None = Field(None, max_length=200)
    section: str | None = Field(None, max_length=300)
    page: int | None = Field(None, ge=0)
    path: str | None = Field(None, max_length=500)


class NodeOut(_Aus):
    key: str = Field(min_length=1, max_length=64)
    node_id: str | None = Field(None, alias="nodeId", max_length=200)
    title: str = Field(min_length=1)
    shorttitle: str = ""
    status: NodeStatus = NodeStatus.new
    origin: Origin | None = None
    confidence: float | None = Field(None, ge=0, le=1)
    properties: Properties = Field(default_factory=Properties)
    contents: list[ContentRef] = Field(default_factory=list)
    subcollections: list[NodeOut] = Field(default_factory=list)

    @field_validator("title", "shorttitle", mode="before")
    @classmethod
    def _eine_zeile(cls, wert: Any) -> Any:
        return " ".join(wert.split()) if isinstance(wert, str) else wert


class Unassigned(_Aus):
    id: str = Field(min_length=1, max_length=200)
    node_id: str | None = Field(None, alias="nodeId", max_length=200)
    reason: UnassignedReason = UnassignedReason.no_matching_node


class Metadata(_Aus):
    #: Leer erlaubt: ein Rückweg darf ihn weglassen, dann gilt der Titel des Vorschlags.
    title: str = ""
    description: str = ""
    target_audience: str = ""
    created_at: str = ""
    author: str = "BOERDi"
    schema_version: str = SCHEMA_VERSION
    version: str = "v1"
    based_on: str | None = None
    vocab_labels: dict[str, str] = Field(default_factory=dict)
    generation: dict[str, Any] | None = None


class TopicTree(_Aus):
    """Die Antwort v2 (ohne ``changes``/``questions``/``warnings``, die je Lauf entstehen und
    nicht zum Baum gehören — sie reisen getrennt im Event-Umschlag, Plan RE-6)."""

    metadata: Metadata = Field(default_factory=Metadata)
    collection: list[NodeOut]
    unassigned: list[Unassigned] = Field(default_factory=list)

    def dump(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True, exclude_none=True)


# --- Teile eines Laufs (TE-5) ----------------------------------------------------------------
# Nach ``app/schemas/common.py`` und ``response_v2.py`` des Generators (Apache-2.0). Sie gehören
# nicht zum Baum, sondern zu EINER Antwort des Verfahrens (``changes``, ``questions``,
# ``warnings``); ``TopicTree`` bleibt deshalb unverändert.


class ChangeOp(StrEnum):
    add = "add"
    remove = "remove"
    rename = "rename"
    edit = "edit"
    move = "move"
    merge = "merge"
    split = "split"
    describe = "describe"


class ChangeSource(StrEnum):
    feedback_text = "feedback_text"
    feedback_changes = "feedback_changes"
    service = "service"


class ChangeRecord(_Aus):
    op: ChangeOp
    key: str | None = None
    keys: list[str] | None = None
    parent: str | None = None
    to: str | None = None
    title: str | None = None
    source: ChangeSource = Field(alias="from")


class Question(_Aus):
    text: str
    key: str | None = None
    options: list[str] | None = None


class ServiceWarning(_Aus):
    code: str
    message: str
    key: str | None = None
    step: str | None = None


class StructureInfo(_Aus):
    order: str
    levels: list[str] = Field(default_factory=list)
    source: str = "detected"   # hint | preset | detected | input


class AntwortV2(TopicTree):
    """Die ganze Antwort v2 eines Laufs: Baum plus ``changes``, ``questions``, ``warnings``."""

    changes: list[ChangeRecord] = Field(default_factory=list)
    questions: list[Question] = Field(default_factory=list)
    warnings: list[ServiceWarning] = Field(default_factory=list)
