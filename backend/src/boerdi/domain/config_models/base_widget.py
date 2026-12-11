"""01-base widget-facing areas (spec §5.3): welcome, widget-modes, header-nav,
device-config, display-rules, context-actions, placeholder-topics. The former
``website-tour`` area is gone since Plan 2026-12-11 (the tour runs as the flow ``fuehrung``).
Shapes verified against the ALT tree inventory (2026-07-11).

**C1-g1a — die zweite Sprache als Suffix je Schlüssel.** Redaktioneller Text,
den der Nutzer im Chat liest, bekommt ein optionales ``*_en`` neben dem
deutschen Feld (Nutzer-Entscheid 2026-08-04). Leer heißt „nicht gepflegt" —
das Widget fällt dann je Schlüssel auf das deutsche zurück. Der Suffix statt
eines ``en``-Blocks, damit das generische Studio-Formular die Felder ohne
Sonderbehandlung nebeneinander rendert und ein neuer Schlüssel nur an einer
Stelle gepflegt wird.
"""

from typing import Annotated, Any

from pydantic import Field, ValidationInfo, field_validator, model_validator

from boerdi.domain.config_models._shared import (
    AreaModel,
    Catalog,
    Choices,
    NurBei,
    Primary,
    Textarea,
)
from boerdi.domain.startchips import ALTE_FELDER, ARTEN
from boerdi.domain.startchips import chips as startchips

#: Review R5b-1: der Ablauf eines Startchips oder einer Seiten-Pill — eine feste Auswahl (das Studio
#: weist eine unbekannte Kennung als fremd aus) und nur bei ``kind: ablauf`` sichtbar. Ein Wert an
#: einem Text-Chip bleibt erhalten und wirkt nicht (``startchips._chip``).
AblaufWahl = Annotated[Annotated[str, Catalog("ablaeufe", fest=True)] | None,
                       NurBei("kind", "ablauf"), Field(validate_default=True)]


def _ablauf_fuer_art(wert: str | None, info: ValidationInfo) -> str | None:
    """Review R5b-1: ``kind: ablauf`` ohne Ablauf wäre still ein Text-Chip (Begrüßung) bzw. fiele
    still weg (Seiten-Pill) — beim Speichern ein Fehler am Feld. Gelesen wird weiter tolerant."""
    if info.data.get("kind") == "ablauf" and not (wert or "").strip():
        raise ValueError("Bitte einen Ablauf wählen (Art „Ablauf starten“)")
    return wert


class StartChip(AreaModel):
    """Plan 2026-12-11 (Tour-Rückbau, E1): ein Startchip — Text senden oder einen Ablauf starten
    (``domain/startchips``). Wie eine Seiten-Pill: Beschriftung je Sprache und eine Art."""

    label: str = ""
    #: Leer = nicht gepflegt; dann zeigt das Widget die deutsche Beschriftung.
    label_en: str = ""
    kind: Annotated[str, Choices(*ARTEN)] = "text"
    #: Nur bei ``kind: ablauf`` — der Ablauf braucht einen Knopf-Auslöser und muss aktiv sein,
    #: sonst fehlt der Chip im Widget (``startchips.als_quick_replies``).
    ablauf: AblaufWahl = None

    _ablauf_pflicht = field_validator("ablauf")(_ablauf_fuer_art)

    @model_validator(mode="after")
    def _beschriftung(self) -> "StartChip":
        # Review R5b-4: ohne Beschriftung verwürfe das Lesen den Chip still (``startchips._chip``)
        if not (self.label.strip() or self.label_en.strip()):
            raise ValueError("Bitte eine Beschriftung eintragen (Deutsch oder Englisch)")
        return self


class WelcomeBlock(AreaModel):
    # ST-4: Begrüßungstext und Start-Chips sind der Inhalt — vor den Grundwerten
    greeting: Annotated[str, Textarea(), Primary()] = ""
    # Paket 15: auch die englischen Texte sind Inhalt — sonst standen sie zwischen den
    # Grundwerten, seit Textflächen keinen eigenen Abschnitt mehr bekommen.
    greeting_en: Annotated[str, Textarea(), Primary()] = ""
    #: Plan 2026-12-11 (E1): ersetzt ``quick_replies``/``quick_replies_en`` und den Tour-Chip
    #: als Text (``tour_reply``/``tour_reply_en``); alte Dokumente übersetzt der Validator.
    start_chips: Annotated[list[StartChip], Primary()] = []

    @model_validator(mode="before")
    @classmethod
    def _alte_form(cls, data: Any) -> Any:
        if isinstance(data, dict) and any(k in data for k in ALTE_FELDER):
            neu = {k: v for k, v in data.items() if k not in ALTE_FELDER}
            # Zweites Review, Befund 1: steht ``start_chips`` schon da, gilt es (wie beim
            # Lesen, ``domain/startchips.chips``) und wird geprüft — nicht durch die
            # bereinigte Liste ersetzt
            if "start_chips" not in data:
                neu["start_chips"] = startchips(data)
            data = neu
        return data


class WelcomeArea(AreaModel):
    welcome: WelcomeBlock = WelcomeBlock()


class WidgetModesBlock(AreaModel):
    # ST-2c: Grenze = Kappung im Lader (config_loader/widget.py)
    cards_inline_link_limit: int = Field(default=5, ge=1, le=6)
    cards_inline_link_title_max: int = Field(default=70, ge=30, le=200)


class WidgetModesArea(AreaModel):
    widget_modes: WidgetModesBlock = WidgetModesBlock()


class NavButton(AreaModel):
    id: str
    enabled: bool = True
    label: str = ""
    label_en: str = ""
    icon: str = "explore"
    url: str = ""
    new_tab: bool = False


class HeaderNavBlock(AreaModel):
    buttons: list[NavButton] = []


class HeaderNavArea(AreaModel):
    header_nav: HeaderNavBlock = HeaderNavBlock()


class DeviceConfigArea(AreaModel):
    device_max_items: dict[str, int] = {}
    persona_formality: dict[str, str] = {}


class InlineDocumentsRules(AreaModel):
    enabled: bool = True
    # ST-2c: Grenze = Kappung im Lader (config_loader/widget.py)
    font_size_percent: int = Field(default=85, ge=70, le=100)
    per_pattern: dict[str, bool] = {}
    # Je Muster-ID eine Vorlage — so liest es der Lader (config_loader/widget.py),
    # so las es ALT. Als EIN Text bestand ein Eintrag die Prüfung beim Speichern
    # und ließ danach jede Antwort scheitern (Befund 2026-09-27).
    intro_text: dict[str, str] | None = None


class SingleContentBoxRules(AreaModel):
    enabled: bool = True
    layout: str = "card"
    # legacy alias of groups.materialien_max
    max_count: int | None = Field(default=None, ge=1, le=8)


class GroupsRules(AreaModel):
    # ST-2c: Grenzen = Kappung im Lader (config_loader/widget.py, `_grp_int`)
    themenseiten_max: int = Field(default=3, ge=1, le=20)
    sammlungen_max: int = Field(default=3, ge=1, le=20)
    materialien_max: int = Field(default=3, ge=1, le=8)
    materialien_max_lernpfad: int = Field(default=5, ge=1, le=8)
    webseiten_max: int = Field(default=3, ge=1, le=30)


class InlineCardLinksRules(AreaModel):
    # ST-2c: Grenze = Kappung im Lader (config_loader/widget.py)
    limit: int = Field(default=3, ge=1, le=6)
    title_max_chars: int = Field(default=70, ge=30, le=200)


class QuickRepliesRules(AreaModel):
    # ST-2c: Grenze = Kappung im Lader (config_loader/widget.py)
    max_count: int = Field(default=4, ge=0, le=6)
    # Wie lang eine Pille sein darf, in ZEICHEN. Der Vorgabewert 48 ist
    # gemessen, nicht geraten: die Beispiel-Vorschlaege im Generator-Prompt
    # selbst reichen bis 47 Zeichen. 0 = kein Deckel. Wirkt beim Erzeugen
    # (``services/quick_replies_llm``) — zu lange Vorschlaege werden
    # verworfen, nie gekuerzt.
    max_chars: int = 48
    inline_fallback_enabled: bool = True


class PromptAnzeigeKonsistenz(AreaModel):
    enabled: bool = True
    exclude_patterns: list[str] = []


class UiModulSchalter(AreaModel):
    """Paket U1-f: Studio-Schalter der UI-Module als Ausschalt-Listen (wie ``werkzeuge_aus``);
    fehlt ein Name, ist das Modul an. ``aus``: erscheint in neuen Antworten nicht (kein Werkzeug,
    kein abgeleiteter Block); ``agent_aus``: nur der Agent-Modus bietet es nicht an. Gelesen von
    ``config_loader/ui_module.load_ui_modul_schalter`` — NICHT von ``load_display_rules_config``,
    dessen Ergebnis in jeder Antwort mitreist. Gepflegt auf der Studio-Seite „UI-Module“."""

    aus: list[str] = []
    agent_aus: list[str] = []

    @field_validator("aus", "agent_aus")
    @classmethod
    def _namen(cls, namen: list[str]) -> list[str]:
        from boerdi.ui_module.namen import pruefe_schalter_namen

        return pruefe_schalter_namen(namen)


class DisplayRulesBlock(AreaModel):
    inline_documents: InlineDocumentsRules = InlineDocumentsRules()
    single_content_box: SingleContentBoxRules = SingleContentBoxRules()
    groups: GroupsRules = GroupsRules()
    inline_card_links: InlineCardLinksRules = InlineCardLinksRules()
    quick_replies: QuickRepliesRules = QuickRepliesRules()
    prompt_anzeige_konsistenz: PromptAnzeigeKonsistenz = PromptAnzeigeKonsistenz()
    ui_module: UiModulSchalter = UiModulSchalter()


class DisplayRulesArea(AreaModel):
    display_rules: DisplayRulesBlock = DisplayRulesBlock()


class ContextPill(AreaModel):
    label: str
    # C1-g2b: leer = nicht gepflegt. Bei `kind: text` ist die Beschriftung
    # zugleich die Nachricht, die der Klick sendet — sie muss deshalb in der
    # Sprache des Nutzers stehen, nicht nur lesbar sein.
    label_en: str = ""
    #: Plan 2026-12-11 (E2): ``ablauf`` startet den Ablauf im Feld ``ablauf`` — derselbe Chip wie
    #: ein Ablauf-Startchip der Begrüßung (``domain/startchips``). Auswahl statt Freitext: eine
    #: unbekannte Art lässt ``context_greeting`` still weg.
    kind: Annotated[str, Choices("text", "action", "report", "ablauf")] = ""
    #: Auswahl statt Freitext: ``graph/nodes/preflight`` verzweigt auf diese
    #: vier Namen und laesst alles andere still durchfallen — der Knopf
    #: taete dann nichts, und niemand sagte es. Die Liste ist mit dem Dispatch
    #: gepaart; ein Waechter prueft sie gegen den ausgelieferten Seed. Die
    #: fuenfte und sechste Aktion des Dispatch, ``show_collection_tree`` (U1-e) und
    #: ``edit_collection_as_draft`` (U2), fehlen hier mit Absicht: sie kommen nur
    #: aus dem Themenbaum, der die Kennung kennt.
    action: Annotated[str, Choices(
        "browse_collection", "curate_collection",
        "generate_learning_path", "show_content_text",
    )] | None = None
    url: str | None = None
    #: Nur bei ``kind: ablauf``.
    ablauf: AblaufWahl = None

    _ablauf_pflicht = field_validator("ablauf")(_ablauf_fuer_art)
    # Paket 15 (D3): ``params`` entfernt — gelesen hat es niemand (die Parameter einer Aktion
    # baut ``graph/nodes/context_greeting``), im Studio stand dafür je Liste ein JSON-Kasten.
    # Alte Dokumente mit ``params`` bleiben gültig (``extra="allow"``).


class ContextActionsBlock(AreaModel):
    enabled: bool = True
    report_url: str = ""
    # Unsere eigenen Seiten — exakte Hostnamen oder `*.example.com`. Entscheidet
    # bei einer Seite, die der URL-Erkenner nicht einordnen kann, zwischen
    # „eigene Startseite" und „fremde Seite" (dort bietet der Bot später die
    # Erschliessung an). Leer heisst: alles gilt als fremd.
    own_hosts: list[str] = []
    greetings: dict[str, Annotated[str, Textarea()]] = {}
    # Parallel zu `greetings`, je Seitenart. Ein eigenes Feld statt Schlüssel
    # mit Suffix, weil die Schlüssel hier Seitenarten benennen (collection /
    # content / topic) — dort gehört keine Sprache hinein.
    greetings_en: dict[str, Annotated[str, Textarea()]] = {}
    pills: dict[str, list[ContextPill]] = {}
    # Zweite Lesart von `external` — die Seite liegt schon im Bestand. Bewusst
    # KEINE eigene Seitenart in `greetings`/`pills`: sonst könnte ein Widget sie
    # als `page_kind` senden und würde begrüßt.
    duplicate_greeting: str = ""
    duplicate_greeting_en: str = ""
    duplicate_pill_label: str = ""
    duplicate_pill_label_en: str = ""
    curate_prompt: Annotated[str, Textarea()] = ""


class ContextActionsArea(AreaModel):
    context_actions: ContextActionsBlock = ContextActionsBlock()


class PlaceholderTopicsArea(AreaModel):
    placeholder_topics: list[str] = []
    min_topic_length: int = 3
