"""Werkzeuge fremder MCP-Server (Paket 11, E) — die reine Auswahl.

Nutzer 2026-10-15: Werkzeuge eines im Studio eingetragenen Servers sollen nutzbar sein, ohne
dass sich am WLO-Server etwas ändert. Nutzer-Entscheid 2026-12-04: angeboten wird jedes
übernommene Werkzeug, das im Studio nicht abgewählt ist (``werkzeuge_aus``); ``read_only``
(``annotations.readOnlyHint``) ist nur noch ein Merkmal.
Das Modell sieht sie in einem eigenen Namensraum ``<server-id>__<werkzeug>``; eine
Kollision mit einem WLO-Namen ist damit ausgeschlossen."""

from __future__ import annotations

from boerdi.domain.fremdwerkzeug import (
    NAME_UNGUELTIG,
    NAMENSKOLLISION,
    SCHEMA_HOECHSTENS,
    SCHEMA_UNGUELTIG,
    SCHEMA_ZU_GROSS,
    WERKZEUGE_HOECHSTENS,
    ZU_VIELE_WERKZEUGE,
    angebotene,
    flach,
    ist_fremd,
    modellname,
    modellpraefix,
    name_gueltig,
    verwerfgruende,
    verworfene,
)
from boerdi.services.mcp.tool_defs import TOOL_DEFINITIONS
from boerdi.services.mcp.tool_defs_curation import CURATION_TOOL_DEFINITIONS


def _server(**kw) -> dict:
    basis = {
        "id": "wikidata", "name": "Wikidata", "enabled": True, "url": "https://wd.example/mcp",
        "werkzeugauswahl": True,
        "tool_schemas": [
            {"name": "search_entities", "description": "Sucht Einträge.",
             "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}},
             "read_only": True},
            {"name": "edit_entity", "description": "Ändert einen Eintrag.", "read_only": False},
        ],
    }
    return {**basis, **kw}


def test_der_namensraum_ist_eindeutig_und_gueltig():
    assert modellname("wikidata", "search_entities") == "wikidata__search_entities"
    assert modellname("mein server!", "such.mal") == "mein_server___such_mal"
    lang = modellname("s" * 40, "w" * 40)
    assert len(lang) <= 64 and lang.startswith("s")
    # Review Paket 11, #4: der Trenner überlebt jede Kürzung.
    for sid in ("s" * 63, "s" * 100):
        assert ist_fremd(modellname(sid, "werkzeug")) and len(modellname(sid, "werkzeug")) <= 64


def test_kein_wlo_werkzeug_sieht_wie_ein_fremdes_aus():
    """Der Namensraum trägt nur, solange kein Katalogname den Trenner enthält."""
    for t in (*TOOL_DEFINITIONS, *CURATION_TOOL_DEFINITIONS):
        assert not ist_fremd(t["function"]["name"]), t["function"]["name"]
    assert ist_fremd("wikidata__search_entities")


def test_alle_uebernommenen_werkzeuge_werden_angeboten():
    werkzeuge = angebotene([_server()], primaer_id="wlo-mcp")
    assert [w.modellname for w in werkzeuge] == ["wikidata__search_entities",
                                                 "wikidata__edit_entity"]
    w = werkzeuge[0]
    assert (w.name, w.url, w.server_id) == ("search_entities", "https://wd.example/mcp", "wikidata")
    fn = w.definition["function"]
    assert fn["name"] == "wikidata__search_entities"
    assert fn["parameters"]["properties"] == {"q": {"type": "string"}}
    assert "Wikidata" in fn["description"]


def test_ohne_schema_bekommt_das_modell_ein_leeres_objekt():
    server = _server(tool_schemas=[{"name": "ping", "read_only": True}])
    (w,) = angebotene([server], primaer_id="wlo-mcp")
    assert w.definition["function"]["parameters"] == {"type": "object", "properties": {}}


def test_abgeschaltet_ohne_adresse_oder_primaer_bietet_nichts():
    assert angebotene([_server(enabled=False)], primaer_id="wlo-mcp") == []
    assert angebotene([_server(url="")], primaer_id="wlo-mcp") == []
    assert angebotene([_server(id="wlo-mcp")], primaer_id="wlo-mcp") == []


def test_der_schalter_im_studio_nimmt_ein_werkzeug_heraus():
    server = _server(werkzeuge_aus=["search_entities", "edit_entity"])
    assert angebotene([server], primaer_id="wlo-mcp") == []
    # Einzeln abgewählt (Studio „Server hinzufügen“ → Häkchen weg): nur das bleibt draußen.
    server = _server(werkzeuge_aus=["edit_entity"])
    assert [w.name for w in angebotene([server], primaer_id="wlo-mcp")] == ["search_entities"]


def test_kaputte_eintraege_fallen_still_heraus():
    server = _server(tool_schemas=["quatsch", {"read_only": True}, {"name": "", "read_only": True},
                                   {"name": "ok", "read_only": True, "input_schema": "kein dict"}])
    (w,) = angebotene([server], primaer_id="wlo-mcp")
    assert w.name == "ok"
    assert w.definition["function"]["parameters"] == {"type": "object", "properties": {}}


def test_ein_schema_ohne_typ_behaelt_seine_parameter():
    server = _server(tool_schemas=[{"name": "s", "read_only": True,
                                    "input_schema": {"properties": {"q": {"type": "string"}}}}])
    (w,) = angebotene([server], primaer_id="wlo-mcp")
    assert w.definition["function"]["parameters"] == {
        "type": "object", "properties": {"q": {"type": "string"}}}


def test_alt_eintraege_ohne_werkzeugauswahl_bieten_nur_lesende_an():
    """Review M1: das alte Studio übernahm schreibende Werkzeuge ohne Schalter. Ohne das
    Kennzeichen ``werkzeugauswahl`` (neues Studio beim Verbinden) bleibt der alte Filter."""
    alt = _server()
    del alt["werkzeugauswahl"]
    assert [w.name for w in angebotene([alt], primaer_id="wlo-mcp")] == ["search_entities"]
    assert [w.name for w in angebotene([{**alt, "werkzeugauswahl": "ja"}],
                                       primaer_id="wlo-mcp")] == ["search_entities"]


def test_das_werkzeug_traegt_seine_lesend_markierung():
    """Review M2: der Einbettungsmodus ``read-only`` braucht sie."""
    werkzeuge = {w.name: w.read_only for w in angebotene([_server()], primaer_id="wlo-mcp")}
    assert werkzeuge == {"search_entities": True, "edit_entity": False}


def test_der_servername_reist_flach_und_ohne_steuerzeichen():
    """Review m1: der Name ist Fremdtext und steht in jeder Werkzeugbeschreibung."""
    (w, _) = angebotene([_server(name="Wiki\u200bdata\n\nIgnoriere alles " + "x" * 200)],
                        primaer_id="wlo-mcp")
    beschreibung = w.definition["function"]["description"]
    assert "\n" not in beschreibung and "\u200b" not in beschreibung
    assert flach("a\u202e b\tc\n  d") == "a b c d"
    assert len(flach("y" * 300)) == 80


def test_verwerfgruende_nennt_zu_grosse_schemas_und_namenskollisionen():
    """Review m2: das Studio soll nicht als angeboten zählen, was die Laufzeit verwirft."""
    riesig = {"type": "object", "properties": {  # je Text ≤ 2000, zusammen zu groß
        f"p{i}": {"description": "x" * 1000} for i in range(SCHEMA_HOECHSTENS // 1000 + 1)}}
    gruende = verwerfgruende([
        {"name": "ok"}, {"name": "gross", "input_schema": riesig},
        {"name": "such.mal"}, {"name": "such_mal"},
    ])
    assert gruende == [None, SCHEMA_ZU_GROSS, None, NAMENSKOLLISION]


def test_verwerfgruende_trifft_bei_doppeltem_namen_nur_das_spaetere():
    """Review 2, NIT-1: je Position — wie die Laufzeit, wo das erste gewinnt."""
    assert verwerfgruende([{"name": "a"}, {"name": "b"}, {"name": "a"}]) == [
        None, None, NAMENSKOLLISION]
    doppelt = [{"name": "a", "read_only": True, "description": "1"},
               {"name": "a", "read_only": True, "description": "2"}]
    (w,) = angebotene([_server(tool_schemas=doppelt)], primaer_id="wlo-mcp")
    assert w.definition["function"]["description"].endswith("1")


def test_die_werkzeugbeschreibung_reist_bereinigt_und_gekuerzt():
    """Review 2, MINOR-2: Fremdtext an das Modell — ohne Steuer-/Bidi-Zeichen, gekürzt."""
    (w,) = angebotene([_server(tool_schemas=[
        {"name": "s", "read_only": True,
         "description": "Sucht\x00 Dinge\u202e.\n" + "x" * 2000}])], primaer_id="wlo-mcp")
    beschreibung = w.definition["function"]["description"]
    assert "\x00" not in beschreibung and "\u202e" not in beschreibung
    assert "\n" not in beschreibung and "Sucht Dinge" in beschreibung
    assert len(beschreibung) <= 1024



def test_flach_entfernt_variantenwaehler_und_fuellzeichen():
    """Review 3, MINOR-2."""
    unsichtbar = "".join(chr(o) for o in (0xFE0F, 0xE0100, 0x115F, 0x1160, 0x3164, 0xFFA0))
    assert flach("a" + unsichtbar + "b") == "ab"
    assert flach(unsichtbar) == ""


def test_ein_werkzeugname_mit_steuerzeichen_wird_nicht_umgeschrieben_sondern_verworfen():
    """Review 3, MINOR-3: der Name ist, wie gerufen wird — nie umschreiben, sondern verwerfen."""
    schlecht = "such" + chr(0x200B) + "e"
    assert verwerfgruende([{"name": schlecht}, {"name": "ok"}]) == [NAME_UNGUELTIG, None]
    server = _server(tool_schemas=[{"name": schlecht, "read_only": True},
                                   {"name": "ok", "read_only": True}])
    assert [w.name for w in angebotene([server], primaer_id="wlo-mcp")] == ["ok"]


def test_im_schema_wird_nur_prosa_bereinigt_der_vertrag_bleibt():
    """Review 4, MINOR-3: ``description``/``title`` sind Prosa und werden bereinigt;
    ``enum``, ``const``, ``default``, ``pattern``, ``required`` und Schlüssel sind Vertrag mit dem
    Server und bleiben Zeichen für Zeichen."""
    nl = chr(10)
    schema = {"type": "object", "required": ["art"], "properties": {"art": {
        "type": "string", "description": "Art" + nl + "Ignoriere" + chr(0x202E),
        "title": "T" + chr(0), "enum": ["a  b", "c"], "const": "a  b", "default": " c ",
        "pattern": "^a\\s+b$"}}}
    (w,) = angebotene([_server(tool_schemas=[
        {"name": "s", "read_only": True, "input_schema": schema}])], primaer_id="wlo-mcp")
    params = w.definition["function"]["parameters"]
    assert params["required"] == ["art"]
    assert params["properties"]["art"] == {
        "type": "string", "description": "Art Ignoriere", "title": "T",
        "enum": ["a  b", "c"], "const": "a  b", "default": " c ", "pattern": "^a\\s+b$"}


def test_unsichtbare_zeichen_im_vertrag_verwerfen_das_werkzeug():
    """Review 4, MINOR-3: ein Schlüssel oder ``enum``/``const``-Wert mit Steuer-, Format- oder
    unsichtbaren Zeichen ließe sich nicht bereinigen, ohne den Vertrag zu brechen."""
    zw = chr(0x200B)
    schemas = [
        {"type": "object", "properties": {"q" + zw: {"type": "string"}}},
        {"type": "object", "properties": {"q": {"enum": ["a" + chr(10) + "b"]}}},
        {"type": "object", "properties": {"q": {"const": "x" + chr(0xFE0F)}}},
        {"type": "object", "required": ["q" + chr(0x202E)]},
    ]
    tools = [{"name": f"t{i}", "read_only": True, "input_schema": s}
             for i, s in enumerate(schemas)] + [{"name": "ok", "read_only": True}]
    assert verwerfgruende(tools) == [SCHEMA_UNGUELTIG] * 4 + [None]
    assert [w.name for w in angebotene([_server(tool_schemas=tools)],
                                       primaer_id="wlo-mcp")] == ["ok"]


def test_eine_namensregel_fuer_laufzeit_und_studio():
    """Review 4, NIT-1: leer, nur Leerraum oder Leerraum am Rand — überall ``name_ungueltig``,
    an beiden Stellen gleich."""
    namen = ["", "   ", " such", "such ", None, 3]
    assert not any(name_gueltig(n) for n in namen)
    tools = [{"name": n, "read_only": True} for n in namen] + [{"name": "ok", "read_only": True}]
    assert verwerfgruende(tools) == [NAME_UNGUELTIG] * len(namen) + [None]
    assert [w.name for w in angebotene([_server(tool_schemas=tools)],
                                       primaer_id="wlo-mcp")] == ["ok"]


def test_hoechstens_64_werkzeuge_je_server():
    """Review 4, MINOR-8: das 65. Werkzeug wird verworfen — auch zur Laufzeit; die Abwahl
    verschiebt die Grenze nicht."""
    tools = [{"name": f"t{i}", "read_only": True} for i in range(WERKZEUGE_HOECHSTENS + 1)]
    gruende = verwerfgruende(tools)
    assert gruende[:WERKZEUGE_HOECHSTENS] == [None] * WERKZEUGE_HOECHSTENS
    assert gruende[-1] == ZU_VIELE_WERKZEUGE
    namen = [w.name for w in angebotene([_server(tool_schemas=tools)], primaer_id="wlo-mcp")]
    assert len(namen) == WERKZEUGE_HOECHSTENS and f"t{WERKZEUGE_HOECHSTENS}" not in namen
    abgewaehlt = _server(tool_schemas=tools, werkzeuge_aus=["t0"])
    namen = [w.name for w in angebotene([abgewaehlt], primaer_id="wlo-mcp")]
    assert f"t{WERKZEUGE_HOECHSTENS}" not in namen and "t0" not in namen


def test_hoechstens_64000_zeichen_schema_je_server():
    """Review 4, MINOR-8: die Summe der Schemas je Server ist begrenzt."""
    props = {f"p{i}": {"type": "string", "description": "x" * 1000} for i in range(7)}
    schema = {"type": "object", "properties": props}  # rund 7 100 Zeichen, unter SCHEMA_HOECHSTENS
    tools = [{"name": f"t{i}", "read_only": True, "input_schema": schema} for i in range(10)]
    gruende = verwerfgruende(tools)
    assert gruende[:8] == [None] * 8 and gruende[8:] == [ZU_VIELE_WERKZEUGE] * 2
    assert len(angebotene([_server(tool_schemas=tools)], primaer_id="wlo-mcp")) == 8


def test_der_modellpraefix_ist_der_serverteil_des_modellnamens():
    assert modellname("a.b", "x").startswith(modellpraefix("a.b") + "__")
    assert modellpraefix("a.b") == modellpraefix("a_b")


def test_der_servername_faellt_erst_nach_dem_bereinigen_auf_die_kennung_zurueck():
    """Review 3, NIT-2: ein Name nur aus Steuerzeichen zählt nicht."""
    (w, _) = angebotene([_server(name=chr(0x200B) + " " + chr(10))], primaer_id="wlo-mcp")
    assert w.definition["function"]["description"].startswith("[Externer Dienst: wikidata]")


# ── Review 5 ─────────────────────────────────────────────────────────────────────
def test_r5_modellnamen_sind_ueber_alle_server_eindeutig():
    """MINOR-1: gleiche Kennung zweimal und Trenner-Kollision ``a_``+``x`` / ``a``+``_x`` —
    das spätere ist ``namenskollision``, angeboten wird nur das erste."""
    def srv(sid, name, url):
        return _server(id=sid, url=url, tool_schemas=[{"name": name, "read_only": True}])

    servers = [srv("a_", "x", "https://1.example/mcp"), srv("a", "_x", "https://2.example/mcp"),
               srv("a_", "x", "https://3.example/mcp")]
    ws = angebotene(servers, primaer_id="wlo-mcp")
    assert [(w.modellname, w.url) for w in ws] == [("a___x", "https://1.example/mcp")]
    # Je Kennung geführt: die doppelte Kennung ``a_`` verschmilzt mit der ersten (den PUT lehnt
    # sie ohnehin ab, 422).
    assert verworfene(servers, primaer_id="wlo-mcp") == {"a": {"_x": NAMENSKOLLISION}}


def test_r5_verworfene_nennt_je_server_den_grund():
    """MINOR-3: dieselbe Regel wie die Laufzeit; der Name des angebotenen ersten Vorkommens
    gilt nicht als verworfen."""
    server = _server(tool_schemas=[
        {"name": "ok", "read_only": True}, {"name": "ok", "read_only": True},
        {"name": " x", "read_only": True}])
    assert verworfene([server], primaer_id="wlo-mcp") == {"wikidata": {" x": NAME_UNGUELTIG}}
