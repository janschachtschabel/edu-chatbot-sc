"""Anfrageformat v2 des Themenbaumgenerators (``POST /v2/topic-tree``) als pydantic-Modelle.

Nach ``app/schemas/request_v2.py``, ``request_parts.py`` und ``common.py`` des Generators
``janschachtschabel/topic-tree-generator-11-2026`` (Stand ``854ec1d``, Apache-2.0). Nur die Form
wird hier geprüft; was je Use Case zusammen vorliegen muss, prüft
:mod:`.verfahren.eingabe`.

Abweichung: ``fulltext.ref`` und ``items_ref`` (Laden über HTTPS) werden angenommen, damit das
Format gleich bleibt, das lokale Verfahren lädt aber nichts nach (siehe ``eingabe``).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, ClassVar, Final, Self

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

from boerdi.themenbaum_v2.schema import ChangeOp, Properties, StructureInfo

#: ``hints.context`` hat höchstens so viele Zeichen (Anfrage-Bau und Treiber kürzen darauf).
KONTEXT_ZEICHEN: Final = 2000


class Mode(StrEnum):
    create = "create"
    refine = "refine"


class UseCase(StrEnum):
    topic = "topic"
    document = "document"
    folders = "folders"
    contents = "contents"


class ItemUse(StrEnum):
    structure = "structure"
    content = "content"


class FulltextFormat(StrEnum):
    markdown = "markdown"
    text = "text"


class ExtraTopic(StrEnum):
    general = "general"
    methodology = "methodology"


def _eine_zeile(wert: object) -> object:
    """Titel brechen nie um: ein Zeilenumbruch öffnete im Prompt eine eigene Zeile."""
    return " ".join(wert.split()) if isinstance(wert, str) else wert


PRESET_MUSTER = r"^[a-z0-9][a-z0-9_-]{0,63}$"
ShortText = Annotated[str, BeforeValidator(_eine_zeile), Field(min_length=1, max_length=200)]
ItemId = Annotated[str, Field(pattern=r"^[A-Za-z0-9._:-]{1,100}$")]


class _Anfrage(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class Frame(_Anfrage):
    discipline_uri: list[str] = Field(default_factory=list, max_length=20)
    educational_context_uri: list[str] = Field(default_factory=list, max_length=20)
    intended_end_user_role_uri: list[str] = Field(default_factory=list, max_length=20)
    labels: dict[Annotated[str, Field(min_length=1, max_length=500)], ShortText] = Field(
        default_factory=dict, max_length=100)

    URI_FIELDS: ClassVar[tuple[str, ...]] = (
        "discipline_uri", "educational_context_uri", "intended_end_user_role_uri")

    def has_uris(self) -> bool:
        return any(getattr(self, name) for name in self.URI_FIELDS)


class MainRange(_Anfrage):
    min: int = Field(6, ge=1, le=20)
    max: int = Field(12, ge=1, le=20)

    @model_validator(mode="after")
    def _geordnet(self) -> Self:
        # Eine einzelne Grenze nimmt die andere mit (``{"max": 4}`` ergibt min 4); über
        # ``__dict__``, damit die angepasste Grenze nicht als gesendet zählt.
        gesendet = self.model_fields_set
        if self.min > self.max and gesendet == {"max"}:
            self.__dict__["min"] = self.max
        elif self.min > self.max and gesendet == {"min"}:
            self.__dict__["max"] = self.min
        if self.min > self.max:
            raise ValueError("min must not exceed max")
        return self


class ChildRange(MainRange):
    # Ein Knoten hat nie genau ein Kind, daher mindestens 2.
    min: int = Field(3, ge=2, le=20)
    max: int = Field(8, ge=2, le=20)


class Shape(_Anfrage):
    depth: int = Field(3, ge=1, le=4)
    main_topics: MainRange = Field(default_factory=MainRange)
    children: ChildRange = Field(default_factory=ChildRange)
    extra_topics: list[ExtraTopic] = Field(default_factory=list)


class Hints(_Anfrage):
    context: str | None = Field(None, max_length=KONTEXT_ZEICHEN)
    include: list[ShortText] = Field(default_factory=list, max_length=50)
    exclude: list[ShortText] = Field(default_factory=list, max_length=50)
    order: str | None = Field(None, max_length=200)
    description_length: int = Field(60, ge=40, le=200)
    language: str = Field("de", pattern=r"^[a-z]{2}$")


class Options(_Anfrage):
    improve: bool = False
    assign_contents: bool = True
    assign_only: bool = False
    multi_assign: bool = True
    min_confidence: float = Field(0.6, ge=0, le=1)
    auto_metadata: bool = False


class Fulltext(_Anfrage):
    format: FulltextFormat = FulltextFormat.markdown
    text: str | None = Field(None, max_length=2_000_000)
    ref: str | None = Field(None, max_length=2000)

    @model_validator(mode="after")
    def _eine_quelle(self) -> Self:
        if (self.text is None) == (self.ref is None):
            raise ValueError("exactly one of 'text' or 'ref' is required")
        return self


class Item(_Anfrage):
    id: ItemId
    node_id: str | None = Field(None, alias="nodeId", max_length=200)
    use: list[ItemUse] | None = None
    properties: Properties = Field(default_factory=Properties)
    fulltext: Fulltext | None = None
    path: str | None = Field(None, max_length=1000)


class FolderNode(_Anfrage):
    title: ShortText
    items: list[ItemId] = Field(default_factory=list)
    subcollections: list[FolderNode] = Field(default_factory=list)


class ContentRefIn(_Anfrage):
    id: ItemId
    node_id: str | None = Field(None, alias="nodeId")
    confidence: float | None = Field(None, ge=0, le=1)


class TreeNodeIn(_Anfrage):
    """Ein Knoten einer früheren Antwort, gern von Hand bearbeitet."""

    key: str | None = Field(None, max_length=200)
    node_id: str | None = Field(None, alias="nodeId", max_length=200)
    title: ShortText
    shorttitle: str | None = Field(None, max_length=200)
    properties: Properties = Field(default_factory=Properties)
    origin: dict[str, Any] | None = None
    contents: list[ContentRefIn] = Field(default_factory=list)
    subcollections: list[TreeNodeIn] = Field(default_factory=list)


class FeedbackEntry(_Anfrage):
    version: str | None = None
    text: str | None = None


class GenerationIn(_Anfrage):
    """``metadata.generation`` einer früheren Antwort: Vorgaben für alles, was fehlt."""

    mode: Mode | None = None
    use_case: UseCase | None = None
    topic: str | None = None
    preset: str | None = Field(None, pattern=PRESET_MUSTER)
    frame: Frame | None = None
    shape: Shape | None = None
    hints: Hints | None = None
    options: Options | None = None
    structure: dict[str, Any] | None = None
    feedback: list[FeedbackEntry] = Field(default_factory=list)


class CurrentTree(_Anfrage):
    version: str | None = Field(None, max_length=50)
    title: str | None = Field(None, max_length=2000)
    description: str | None = Field(None, max_length=8000)
    collection: list[TreeNodeIn]
    generation: GenerationIn | None = None


_PFLICHT_JE_OP: dict[ChangeOp, tuple[str, ...]] = {
    ChangeOp.add: ("title",),
    ChangeOp.remove: ("key",),
    ChangeOp.rename: ("key", "title"),
    ChangeOp.edit: ("key", "properties"),
    ChangeOp.move: ("key",),          # ohne ``to``: auf die Hauptebene
    ChangeOp.merge: ("keys", "title"),
    ChangeOp.split: ("key", "hint"),
    ChangeOp.describe: ("key",),
}


class Change(_Anfrage):
    op: ChangeOp
    key: str | None = None
    keys: list[str] | None = None
    parent: str | None = None
    to: str | None = None
    title: ShortText | None = None
    properties: Properties | None = None
    hint: str | None = Field(None, max_length=1000)

    @model_validator(mode="after")
    def _pflichtfelder(self) -> Self:
        fehlt = [n for n in _PFLICHT_JE_OP[self.op] if getattr(self, n) in (None, "", [])]
        if fehlt:
            raise ValueError(f"op '{self.op}' requires {', '.join(fehlt)}")
        if self.op == ChangeOp.merge and len(self.keys or []) < 2:
            raise ValueError("op 'merge' requires at least two keys")
        return self


class Feedback(_Anfrage):
    text: str | None = Field(None, max_length=8000)
    changes: list[Change] = Field(default_factory=list, max_length=200)
    locked: list[str] = Field(default_factory=list, max_length=500)


class AnfrageV2(_Anfrage):
    mode: Mode
    use_case: UseCase
    topic: str | None = Field(None, min_length=1, max_length=2000)
    folders: list[FolderNode] | None = None
    folders_use: list[ItemUse] | None = None
    items: list[Item] | None = None
    items_ref: str | None = Field(None, max_length=2000)
    current_tree: CurrentTree | None = None
    feedback: Feedback | None = None
    preset: str | None = Field(None, pattern=PRESET_MUSTER)
    frame: Frame = Field(default_factory=Frame)
    shape: Shape = Field(default_factory=Shape)
    hints: Hints = Field(default_factory=Hints)
    options: Options = Field(default_factory=Options)

    def effective_folders_use(self) -> set[ItemUse]:
        """Ohne ``folders_use`` prägen die Ordner den Baum, und ihre Zuordnung zählt."""
        if self.folders_use is None:
            return {ItemUse.structure, ItemUse.content}
        return set(self.folders_use)

    def effective_use(self, item: Item) -> set[ItemUse]:
        """Ohne ``use``: bei ``contents`` Struktur und Inhalt, sonst nur Inhalt; ``[]`` = keines."""
        if item.use is not None:
            return set(item.use)
        if self.use_case == UseCase.contents:
            return {ItemUse.structure, ItemUse.content}
        return {ItemUse.content}


class ItemCounts(_Anfrage):
    structure: int = 0
    content: int = 0


class InputCounts(_Anfrage):
    folders: int = 0
    items: ItemCounts = Field(default_factory=ItemCounts)


class Usage(_Anfrage):
    llm_calls: int = 0
    failed_calls: int = 0
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    duration_ms: int = 0


class Generation(_Anfrage):
    """``metadata.generation`` einer Antwort — für den nächsten ``refine`` zurückgeben."""

    mode: Mode
    use_case: UseCase
    topic: str | None = None
    preset: str | None = None
    frame: Frame
    shape: Shape
    hints: Hints
    options: Options
    inputs: InputCounts = Field(default_factory=InputCounts)
    feedback: list[FeedbackEntry] = Field(default_factory=list)
    structure: StructureInfo | None = None
    usage: Usage | None = None
    generator_version: str
    model: str | None = None
