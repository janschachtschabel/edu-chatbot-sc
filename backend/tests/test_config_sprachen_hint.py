"""Paket C/E (Plan 2026-11-20): ``x-sprachen`` — eine Map Sprache → Text.

Das Studio zeigt für ein solches Feld feste Zeilen „Deutsch (de)“ und „Englisch (en)“ statt einer
Tabelle Schlüssel │ Wert (``schema-form/sprach-map.ts``). Bis zu dieser Auszeichnung vermutete es:
der Hilfetext sagt „je Sprache“, oder alle vorhandenen Schlüssel sind ``de``/``en`` — eine leere
Map ohne solchen Hilfetext blieb eine Tabelle, in der „+ Eintrag“ den Schlüssel ``neuer_eintrag``
anlegt. Jetzt sagt es das Modell (``Sprachen()``, ``config_models/_shared.py``).

Der Wächter führt beide Listen: jede Map Text → Text aller Bereichsmodelle ist entweder eine
Sprach-Map oder steht hier ausdrücklich als etwas anderes (Schlüssel = Seitenart, Muster-ID …).
Ein neues ``dict[str, str]`` fällt so auf, statt still als Tabelle oder — falsch — als
Sprachzeilen zu erscheinen.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel

from boerdi.domain.config_models import AREA_MODELS, model_for
from boerdi.domain.config_models._shared import NurBei, Sprachen, Textarea
from tests.test_config_choices_annotations import _seed_dokumente

#: Modell → Felder, die ein Text je Sprache sind.
SPRACH_MAPS = {
    ("AblaufArea", "titel"),
    ("Schritt", "text"), ("Schritt", "freigabe"), ("Schritt", "kein_treffer"),
    ("Schritt", "label"), ("Schritt", "abweichung"), ("Schritt", "text_erneut"),
    ("AgentSchritt", "hinweis"), ("AgentSchritt", "vorgaben"), ("AgentSchritt", "startknopf"),
    ("Umsehen", "text"),
    ("Schnellantwort", "label"), ("TextAntwort", "label"),
    ("StartFeld", "beschreibung"),
}

#: Maps Text → Text, deren Schlüssel KEINE Sprache ist — mit dem, was er stattdessen benennt.
KEINE_SPRACHE = {
    ("DeviceConfigArea", "persona_formality"): "Persona",
    ("InlineDocumentsRules", "intro_text"): "Muster-ID",
    ("ContextActionsBlock", "greetings"): "Seitenart",
    ("ContextActionsBlock", "greetings_en"): "Seitenart",
    ("WebsiteTourBlock", "entry"): "Einstieg der Tour",
    ("CanvasTypeAliasesArea", "aliases"): "Alias",
    ("CanvasTypeAliasesArea", "lrt_to_type"): "Ressourcentyp",
    ("EntitiesArea", "accumulation_rules"): "Entität",
}


def _zweig(prop: dict[str, Any], root: dict[str, Any]) -> dict[str, Any]:
    """``$ref`` folgen und ein ``| None`` abstreifen — wie der Mapper des Studios."""
    for _ in range(10):
        if "$ref" in prop:
            prop = root["$defs"][prop["$ref"].rsplit("/", 1)[-1]]
            continue
        optionen = [o for o in prop.get("anyOf", ()) if o.get("type") != "null"]
        if len(optionen) != 1:
            break
        prop = optionen[0]
    return prop


def _felder() -> dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]:
    """(Modell, Feld) → (Eigenschaft, aufgelöster Zweig, Wurzel) über alle Bereichsmodelle."""
    aus: dict[tuple[str, str], tuple[dict[str, Any], dict[str, Any], dict[str, Any]]] = {}
    for model in set(AREA_MODELS.values()):
        schema = model.model_json_schema()
        for objekt in [schema, *(schema.get("$defs") or {}).values()]:
            for key, prop in (objekt.get("properties") or {}).items():
                aus[(objekt.get("title", "?"), key)] = (prop, _zweig(prop, schema), schema)
    return aus


def _text_map(zweig: dict[str, Any], root: dict[str, Any]) -> bool:
    extra = zweig.get("additionalProperties")
    return (zweig.get("type") == "object" and isinstance(extra, dict)
            and _zweig(extra, root).get("type") == "string")


def _traegt(prop: dict[str, Any], zweig: dict[str, Any]) -> bool:
    return bool(prop.get("x-sprachen") or zweig.get("x-sprachen"))


def test_die_auszeichnung_steht_neben_den_anderen() -> None:
    class M(BaseModel):
        text: Annotated[dict[str, Annotated[str, Textarea()]] | None, Sprachen(),
                        NurBei("typ", "a")] = None

    prop = M.model_json_schema()["properties"]["text"]
    assert prop["x-sprachen"] is True
    assert prop["x-nur-bei"] == {"feld": "typ", "werte": ["a"]}
    zweig = next(z for z in prop["anyOf"] if z.get("type") == "object")
    assert zweig["additionalProperties"]["x-widget"] == "textarea"


def test_genau_die_sprach_maps_tragen_die_auszeichnung() -> None:
    markiert = {ort for ort, (prop, zweig, _) in _felder().items() if _traegt(prop, zweig)}
    assert markiert == SPRACH_MAPS


def test_jede_text_map_ist_eine_sprach_map_oder_steht_als_etwas_anderes_da() -> None:
    """Ein neues ``dict[str, str]`` muss sich entscheiden — sonst rät das Studio."""
    text_maps = {ort for ort, (_, zweig, root) in _felder().items() if _text_map(zweig, root)}
    assert text_maps == SPRACH_MAPS | set(KEINE_SPRACHE)
    assert not SPRACH_MAPS & set(KEINE_SPRACHE)


def test_nur_text_maps_tragen_sie() -> None:
    """``feste_argumente``, ``daten``, ``argumente``, Testdaten: Objekte, aber keine Sprachen."""
    felder = _felder()
    for ort, (prop, zweig, root) in felder.items():
        if _traegt(prop, zweig):
            assert _text_map(zweig, root), ort
    for ort in (("AgentSchritt", "feste_argumente"), ("Schritt", "daten"), ("Schritt", "argumente"),
                ("TestEingabe", "antwort"), ("TestEingabe", "teile"), ("AblaufTest", "teile"),
                ("AblaufTest", "werkzeuge"), ("AblaufTest", "start")):
        prop, zweig, _ = felder[ort]
        assert not _traegt(prop, zweig), ort


def _sprach_werte(node: Any, doc: Any, root: dict[str, Any], pfad: str, aus: list) -> None:
    """Schema und Dokument im Gleichschritt; sammelt jede ausgezeichnete Map mit ihrem Wert."""
    if not isinstance(node, dict):
        return
    zweig = _zweig(node, root)
    if _traegt(node, zweig) and isinstance(doc, dict):
        aus.append((pfad, doc))
        return
    if isinstance(doc, dict):
        for key, unter in (zweig.get("properties") or {}).items():
            if key in doc:
                _sprach_werte(unter, doc[key], root, f"{pfad}.{key}", aus)
    elif isinstance(doc, list) and isinstance(zweig.get("items"), dict):
        for i, wert in enumerate(doc):
            _sprach_werte(zweig["items"], wert, root, f"{pfad}[{i}]", aus)


def test_die_auszeichnung_luegt_nicht_ueber_den_seed_bestand() -> None:
    """Jeder ausgelieferte Schlüssel einer Sprach-Map ist ein Sprachkürzel — sonst stünde im
    Studio eine Zeile „Deutsch“ über einem Feld, dessen Schlüssel etwas anderes meinen."""
    funde: list[tuple[str, dict[str, Any]]] = []
    for key, doc in _seed_dokumente():
        modell = model_for(key)
        assert modell is not None
        schema = modell.model_json_schema()
        _sprach_werte(schema, doc, schema, key, funde)
    assert len(funde) >= 50                                # die Abläufe der Seeds sind dabei
    fremd = [f"{pfad}: {sorted(wert)}" for pfad, wert in funde if not set(wert) <= {"de", "en"}]
    assert fremd == [], "Sprach-Maps mit anderen Schlüsseln:\n  " + "\n  ".join(fremd)
