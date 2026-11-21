"""Shared bases for area models (P2-1). extra='allow' everywhere — the ALT
loaders tolerate unknown keys, and editors must not 422 on additive fields.

Dazu (S2) die zwei Auszeichnungen, mit denen ein Feld dem Studio sagt, dass es
eine Auswahl verdient statt eines leeren Textfeldes. Sie reisen als
Zusatzschlüssel im JSON-Schema mit, das ``GET /api/config/schema/{area}`` ohnehin
ausliefert — das Studio braucht dafür keine eigene Tabelle. Eine solche Tabelle
wäre auch falsch: ``pattern`` heißt in ``01-base/classify-overrides`` eine
Muster-ID und in ``02-domain/guide-rules`` ein Regex. Was ein Feld bedeutet,
weiß nur das Feld.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class AreaModel(BaseModel):
    model_config = ConfigDict(extra="allow")


def Choices(*values: str) -> Any:  # noqa: N802 — wie ``Field``: an der Typangabe gelesen
    """Geschlossener Wertevorrat; das Studio zeigt ein Auswahlfeld.

    Bewusst KEIN ``Literal``: ``PUT /api/config/data/{area}`` validiert gegen das
    Modell, ein ``Literal`` würde also jeden Bestandswert außerhalb der Liste ab
    sofort mit 422 abweisen — womöglich denselben, den ein Redakteur gerade
    korrigieren will. Dies ist eine Bedienhilfe, keine Verschärfung. Damit die
    Liste trotzdem nicht lügt, prüft ein Wächter jeden ausgelieferten Seed-Wert
    gegen sie (``tests/test_config_choices_annotations.py``).

    Verwendung::

        mode: Annotated[str, Choices("off", "smart", "always")] = ""
    """
    return Field(json_schema_extra={"x-choices": list(values)})


def Catalog(name: str, *, fest: bool = False) -> Any:  # noqa: N802 — s.o.
    """Verweis auf anderswo Angelegtes; das Studio zeigt eine Vorschlagsliste.

    ``name`` ist einer der Kataloge aus ``api/config_choices.CATALOG_NAMES``.
    Offen und nicht geschlossen: ein RAG-Bereich entsteht durch Einlesen, ein
    Muster durch Anlegen — wer den neuen Namen schon kennt, soll ihn tippen
    dürfen, bevor er im Katalog steht.

    ``fest=True`` (Paket C, Plan 2026-11-20) zeichnet den Katalog als GESCHLOSSEN
    aus (``x-catalog-fest``): gewählt wird nur, was es gibt — ein UI-Modul, ein
    freigegebener Flow, ein Werkzeug. Das Studio zeigt dann eine echte Auswahl
    und weist einen gespeicherten Wert außerhalb des Katalogs aus, statt ihn zu
    verwerfen. Wie ``Choices`` keine Speichersperre: der Typ bleibt ``str``, was
    nicht geht, meldet die Prüfung des Bereichs.

    An einer Liste gehört die Auszeichnung an den EINTRAG, nicht an die Liste::

        rag_areas: list[Annotated[str, Catalog("rag_areas")]] | None = None
    """
    extra: dict[str, Any] = {"x-catalog": name}
    if fest:
        extra["x-catalog-fest"] = True
    return Field(json_schema_extra=extra)


def Sprachen() -> Any:  # noqa: N802 — s.o.
    """Eine Map Sprache → Text (``{"de": "…", "en": "…"}``): das Studio zeigt feste Zeilen
    Deutsch und Englisch statt einer Tabelle Schlüssel │ Wert (Paket C/E, Plan 2026-11-20).

    Ohne die Auszeichnung riet das Studio (Hilfetext „je Sprache“, vorhandene Schlüssel) — eine
    leere Map blieb eine Tabelle, deren „+ Eintrag“ den Schlüssel ``neuer_eintrag`` anlegte. Die
    Auszeichnung gehört an die EIGENSCHAFT (außen um ``… | None``), neben ``NurBei``::

        text: Annotated[dict[str, Annotated[str, Textarea()]] | None, Sprachen(),
                        NurBei("typ", "nachricht")] = None

    Der Wächter ``tests/test_config_sprachen_hint.py`` führt die Liste — und die der Maps
    Text → Text, deren Schlüssel etwas anderes benennt (Seitenart, Muster-ID).
    """
    return Field(json_schema_extra={"x-sprachen": True})


def NurBei(feld: str, *werte: str) -> Any:  # noqa: N802 — s.o.
    """Das Feld gilt nur, wenn das Nachbarfeld ``feld`` einen der ``werte`` trägt (Paket K2c-1).

    Das Studio blendet es sonst aus — ein Schritt zeigt nur die Felder seines Typs. Nur eine
    Bedienhilfe im Schema: Daten und Prüfung bleiben, wie sie sind (ein gesetzter Wert an einem
    ausgeblendeten Feld bleibt erhalten, und die Prüfung meldet ihn, wo er stört). Die Auszeichnung
    gehört an die Eigenschaft (außen um ``… | None``)::

        flow: Annotated[Annotated[str, Catalog("ablauf_flows")] | None,
                        NurBei("typ", "auftrag")] = None
    """
    return Field(json_schema_extra={"x-nur-bei": {"feld": feld, "werte": sorted(werte)}})


def WeiterRegeln() -> Any:  # noqa: N802 — s.o.
    """``weiter`` eines Ablaufschritts — leer, eine Schritt-Kennung oder Regeln (AS-2a): das Studio
    zeigt einen Editor (nächster Schritt, bestimmter Schritt, Regeln) statt rohem JSON. Nur eine
    Bedienhilfe im Schema; die Auszeichnung gehört an die Eigenschaft (außen um ``… | None``)."""
    return Field(json_schema_extra={"x-widget": "weiter"})


def SchrittZiel() -> Any:  # noqa: N802 — s.o.
    """Ein Schritt desselben Ablaufs als Ziel (AS-3a: Schnellantworten, Freitext) — das Studio
    zeigt eine Auswahl der Schritte statt eines Textfelds. Nur eine Bedienhilfe im Schema."""
    return Field(json_schema_extra={"x-widget": "schritt-ziel"})


def TeilWerte() -> Any:  # noqa: N802 — s.o.
    """Ein Objekt Name → Wert, dessen Werte ein fester Text, ein Teil des Vorgangs
    (``{"$teil": "<name>"}``, K2d-1 auch mit ``"pfad"``, AS-Da als Auswahl mit ``liste``/``wo``/
    ``feld``) oder JSON sind (Paket K2c-3) — das
    Studio zeigt eine Tabelle statt rohem JSON. Die Auszeichnung gehört an das OBJEKT (innen in
    ``… | None``)::

        argumente: Annotated[Annotated[dict[str, Any], TeilWerte()] | None, …] = None
    """
    return Field(json_schema_extra={"x-widget": "teil-werte"})


def Textarea() -> Any:  # noqa: N802 — s.o.
    """Fließtext: das Studio zeigt eine Textfläche statt einer Zeile (ST-2f).

    Bis ST-2f entschied eine Namensliste im Studio (``MULTILINE_KEYS``) — per
    Hand gemessen, und wo die Messung fehlte, plättete ein einzeiliges Feld
    mehrzeilige Kernregeln (SF-2). Jetzt sagt es das Modell; der Wächter
    ``tests/test_config_textarea_hints.py`` misst jeden langen Seed-Text und
    jede lange Vorgabe dagegen. An einer Liste oder Map gehört der Hinweis an
    den EINTRAG::

        core_rule: Annotated[str, Textarea()] = ""
        when_to_use: list[Annotated[str, Textarea()]] = []
    """
    return Field(json_schema_extra={"x-widget": "textarea"})


def Primary() -> Any:  # noqa: N802 — s.o.
    """Der Inhalt des Bereichs — das Studio stellt ihn vor die übrigen Felder (ST-4).

    Bis ST-4 stand „Grundwerte" bzw. „Kopfangaben" zuerst und offen, der
    Begrüßungstext und die Regeltexte dahinter und zugeklappt. Neben anderen
    Hinweisen zu schreiben, pydantic behält beide::

        greeting: Annotated[str, Textarea(), Primary()] = ""

    Bewusst sparsam: der Wächter ``tests/test_config_primary_hint.py`` führt
    die Liste — ein Hinweis an jedem Feld ordnete nichts mehr.
    """
    return Field(json_schema_extra={"x-primary": True})


def Vorgabe() -> Any:  # noqa: N802 — s.o.
    """Eine Liste, bei der „nicht gesetzt“ etwas anderes heißt als „leer“ (Paket 4c, B2).

    Fehlt der Schlüssel (oder steht ``null``), gilt die Vorgabe; ``[]`` heißt:
    keine. Das Studio zeigt, welcher Fall vorliegt, und stellt die Vorgabe wieder
    her, indem es den Schlüssel entfernt (``null`` liest die Laufzeit ebenso,
    ``pattern_engine._pattern_from_dict``). Die Auszeichnung gehört an die LISTE
    (anders als ``Catalog``)::

        rag_areas: Annotated[list[Annotated[str, Catalog("rag_areas")]] | None, Vorgabe()] = None

    Der Wächter ``tests/test_config_vorgabe_hint.py`` führt die Liste.
    """
    return Field(json_schema_extra={"x-vorgabe": True})


def Marker(target: str) -> Any:  # noqa: N802 — s.o.
    """Eine Liste, die EINEN ihrer Einträge hervorhebt; der Wert steht im
    Nachbarfeld ``target`` (ST-2i, Plan 2026-09-26 §9.3).

    ``tour_reply`` muss wörtlich einem Start-Chip gleichen — als Freitext eine
    Stolperfalle, die beim Speichern niemand prüft. Das Studio zeigt deshalb je
    Eintrag ein Radio und schreibt den gewählten Text ins Nachbarfeld. Die
    Auszeichnung gehört an die LISTE (anders als ``Catalog``); der Wächter
    ``tests/test_config_markers.py`` hält fest, dass das Nachbarfeld existiert::

        quick_replies: Annotated[list[str], Marker("tour_reply")] = []
    """
    return Field(json_schema_extra={"x-marker": target})
