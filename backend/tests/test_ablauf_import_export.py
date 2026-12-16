"""Plan 2026-12-01 (IE-1…IE-5): Abläufe als YAML importieren und exportieren, Anleitung für die KI.

- ``POST /api/config/ablauf-import-vorbereiten`` liest eine YAML, setzt ``aktiv: false`` (und auf
  Wunsch eine neue Kennung), prüft und sagt, ob die Kennung schon vergeben ist — schreibt nichts.
  Gespeichert wird über ``PUT /api/config/file`` wie beim Bearbeiten.
- ``GET /api/config/ablauf-anleitung`` — Markdown für eine KI: fester Kern plus Kataloge aus dem
  Code. Die Tests halten den Kern vollständig (jede Schrittart, jede Auslöser-Art, jedes Feld).
"""

from __future__ import annotations

import ast
import asyncio
import pathlib
import re
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from boerdi.domain.config_models.ablauf import (
    AblaufArea,
    AgentSchritt,
    Ausloeser,
    Freitext,
    Schnellantwort,
    Schritt,
    StartFeld,
    Weiter,
)
from boerdi.main import create_app
from boerdi.services import ablauf as ablauf_paket
from boerdi.services import config_loader
from boerdi.services.ablauf import anleitung, simulation, werkzeuge
from boerdi.services.ablauf.pruefung import pruefe
from boerdi.services.ablauf.pruefung_texte import _T, BAUSTEINE, HINWEISE
from boerdi.services.ablauf.typen import DIENST_EINGABE
from boerdi.services.config_store import ConfigStore
from boerdi.settings import Settings, get_settings
from boerdi.ui_module import katalog
from tests import pg_utils

_SEEDS = pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe"
_AUTH = {"X-Studio-Key": "k-studio-import-export"}


def _ablauf_yaml(kennung: str = "probe", *, aktiv: bool = True, **mehr) -> str:
    return yaml.safe_dump({
        "id": kennung, "titel": {"de": "Probe"}, "aktiv": aktiv,
        "ausloeser": [{"art": "knopf"}],
        "schritte": [{"id": "hallo", "typ": "nachricht", "text": {"de": "Hallo."}},
                     {"id": "ende", "typ": "ende", "text": {"de": "Fertig."}}], **mehr},
        allow_unicode=True, sort_keys=False)


# ── Anleitung für die KI (ohne Datenbank) ───────────────────────────────────────────────────

def _wahl(modell, feld: str) -> list[str]:
    return modell.model_json_schema()["properties"][feld]["x-choices"]


def test_der_kern_nennt_jede_schrittart_und_jede_ausloeser_art():
    text = anleitung.text()
    for typ in _wahl(Schritt, "typ"):
        assert f"`{typ}`" in text, typ
    for art in _wahl(Ausloeser, "art"):
        assert f"`{art}`" in text, art


@pytest.mark.parametrize("modell", [AblaufArea, Schritt, Ausloeser, Weiter, Schnellantwort,
                                    Freitext, StartFeld, AgentSchritt],
                         ids=lambda m: m.__name__)
def test_der_kern_nennt_jedes_feld(modell):
    text = anleitung.kern()
    fehlen = [f for f in modell.model_fields if f"`{f}`" not in text and f != "tests"]
    assert not fehlen, f"{modell.__name__}: {fehlen}"


def test_die_kataloge_kommen_aus_dem_code():
    text = anleitung.text()
    for name in katalog.katalog():
        assert f"`{name}`" in text, name
    for name in [*werkzeuge.DIENSTE, *werkzeuge.LESENDE_MCP]:
        assert f"`{name}`" in text, name
    # alle Prüfregeln, so wie das Studio sie meldet — ohne Textbausteine, Hinweise getrennt
    befunde, hinweise = text.split("### Hinweise (sperren das Speichern nicht)")
    for schluessel, eintrag in _T.items():
        regel = eintrag["de"].replace("{{", "{").replace("}}", "}").replace("!r}", "}")
        if schluessel in BAUSTEINE:
            assert f"- {regel}\n" not in text, schluessel
        else:
            assert regel in (hinweise if schluessel in HINWEISE else befunde), schluessel
    assert "!r}" not in text


def test_die_hinweise_sind_genau_die_texte_der_warnungen():
    """Zweites Review IE, Befund 3: ``HINWEISE`` hält, was nur Hinweis-Funktionen
    (``*warnungen``, ``seiten_hosts``) melden — ein neuer Hinweis fiele sonst unter die Befunde."""
    hinweis, befund = set(), set()
    for datei in Path(ablauf_paket.__file__).parent.glob("*.py"):
        quelle = datei.read_text(encoding="utf-8")
        for fn in ast.walk(ast.parse(quelle)):
            if isinstance(fn, ast.FunctionDef | ast.AsyncFunctionDef):
                stueck = ast.get_source_segment(quelle, fn) or ""
                namen = set(re.findall(r'_t\(\s*\w+,\s*"([a-z_0-9]+)"', stueck))
                warnt = "warn" in fn.name or datei.name == "seiten_hosts.py"
                (hinweis if warnt else befund).update(namen)
    nur_hinweis = (hinweis - befund) - BAUSTEINE
    assert nur_hinweis <= HINWEISE, nur_hinweis - HINWEISE
    assert HINWEISE <= set(_T)
    assert not HINWEISE & befund, HINWEISE & befund


def test_text_oder_liste_heisst_im_katalog_beides():
    """MS-Nachzug: ``anyOf``/``oneOf`` als Vereinigung der Typen, nicht „beliebig“."""
    schema = {"anyOf": [{"type": "string", "maxLength": 60},
                        {"type": "array", "items": {"type": "string"}}]}
    assert anleitung._typ(schema) == "string oder Liste (string)"
    assert anleitung._typ({"oneOf": [{"type": "integer"}, {"enum": ["a", "b"]}]}) == (
        "integer oder eins von `a`, `b`")


def test_der_katalog_beschreibt_verschachtelte_moduldaten():
    """Zweites Review IE, Befund 2: die Einträge von ``ui_entscheidung.optionen`` mit Form und
    Grenzen — sonst schreibt die KI ``label: {de: …}`` oder zu wenige Optionen."""
    text = anleitung.katalog_text()
    abschnitt = text.split("### `ui_entscheidung`")[1].split("### ")[0]
    optionen = "`optionen` (Pflicht): Liste (object) (mind. 2 Einträge, höchstens 8 Einträge"
    assert optionen in abschnitt
    assert "    - `id` (Pflicht): string (höchstens 40 Zeichen" not in abschnitt  # Form statt Länge
    assert "    - `id` (Pflicht): string (Form `^[a-z0-9_-]{1,40}$`)" in abschnitt
    assert "    - `label` (Pflicht): string (mind. 1 Zeichen, höchstens 120 Zeichen)" in abschnitt


def test_jeder_dienst_und_jedes_lesende_werkzeug_ist_erklaert():
    assert set(anleitung.DIENST_TEXTE) == set(werkzeuge.DIENSTE)
    assert set(anleitung.LESEND_TEXTE) == set(werkzeuge.LESENDE_MCP)


def test_die_dienste_nennen_genau_ihre_argumente():
    """Review IE, Befund 2: die Prüfung nimmt nur ``DIENST_EINGABE`` (alle Pflicht)."""
    text = anleitung.katalog_text()
    for name, argumente in DIENST_EINGABE.items():
        [zeile] = [z for z in text.splitlines() if z.startswith(f"- `{name}` —")]
        if argumente:
            namen = ", ".join(f"`{a}`" for a in argumente)
            assert zeile.endswith(f"Argumente: {namen}."), zeile
        else:
            assert zeile.endswith("Ohne Argumente."), zeile


def test_das_beispiel_ist_der_seed():
    """IE-5: das Beispiel der Anleitung liegt als ausgeschalteter Werks-Ablauf vor — dieselben
    Daten, sodass die Redaktion es im Studio ausprobieren kann."""
    [block] = re.findall(r"```yaml\n(.*?)```", anleitung.kern(), flags=re.S)
    daten = yaml.safe_load(block)
    seed = _SEEDS / f"{daten['id']}.yaml"
    assert yaml.safe_load(seed.read_text(encoding="utf-8")) == daten


def test_das_beispiel_der_anleitung_besteht_die_pruefung():
    bloecke = re.findall(r"```yaml\n(.*?)```", anleitung.kern(), flags=re.S)
    assert bloecke, "kein YAML-Beispiel im Kern"
    for block in bloecke:
        daten = yaml.safe_load(block)
        if isinstance(daten, dict) and "schritte" in daten:
            ablauf = AblaufArea.model_validate(daten)
            assert pruefe(ablauf) == [], ablauf.id
            # zweites Review IE, Befund 10: auch seine eigenen Testfälle laufen grün
            ergebnisse = asyncio.run(simulation.alle(ablauf))
            assert ergebnisse and all(e.ok for e in ergebnisse), [
                (e.name, e.abweichungen) for e in ergebnisse]


def test_ein_ki_abschnitt_des_beispiels_hat_einen_startknopf():
    """Zweites Review IE, Befund 1: ohne Startknopf wartet der Schritt auf getippten Text — „Ich
    suche …“ ohne Knopf hieße, dass nichts geschieht."""
    [block] = re.findall(r"```yaml\n(.*?)```", anleitung.kern(), flags=re.S)
    ablauf = AblaufArea.model_validate(yaml.safe_load(block))
    ki = [s for s in ablauf.schritte if s.typ == "agent"]
    assert ki and all(s.agent and s.agent.startknopf for s in ki)


@pytest.fixture
def studio(monkeypatch):
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-import-export")
    monkeypatch.delenv("BOERDI_ALLOW_OPEN_ADMIN", raising=False)
    get_settings.cache_clear()
    yield TestClient(create_app(), raise_server_exceptions=False)
    get_settings.cache_clear()


def test_anleitung_braucht_den_studio_schluessel(studio):
    assert studio.get("/api/config/ablauf-anleitung").status_code == 401


def test_anleitung_kommt_als_markdown(studio):
    r = studio.get("/api/config/ablauf-anleitung", headers=_AUTH)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/markdown")
    assert "# " in r.text and "`nachricht`" in r.text


def test_vorbereiten_braucht_den_studio_schluessel(studio):
    r = studio.post("/api/config/ablauf-import-vorbereiten", json={"inhalt": _ablauf_yaml()})
    assert r.status_code == 401


@pytest.mark.parametrize("inhalt", ["a: [unklar", "- eine\n- liste\n", ""])
def test_vorbereiten_weist_unlesbares_ab(studio, inhalt):
    r = studio.post("/api/config/ablauf-import-vorbereiten", headers=_AUTH,
                    json={"inhalt": inhalt})
    assert r.status_code == 400, r.text


def test_vorbereiten_meldet_modellfehler(studio):
    r = studio.post("/api/config/ablauf-import-vorbereiten", headers=_AUTH,
                    json={"inhalt": _ablauf_yaml("Gross")})
    assert r.status_code == 422, r.text


def test_vorbereiten_weist_yaml_verweise_ab(studio):
    """Review IE, Befund 1: Aliase teilen Objekte — neun Ebenen mit je neun Verweisen wären neun
    hoch neun Einträge für Prüfung und Speichern. Die Datei kommt von außen."""
    bombe = ("a: &a [1, 1, 1, 1, 1, 1, 1, 1, 1]\n"
             "b: &b [*a, *a, *a, *a, *a, *a, *a, *a, *a]\n"
             "c: &c [*b, *b, *b, *b, *b, *b, *b, *b, *b]\n")
    r = studio.post("/api/config/ablauf-import-vorbereiten",
                    headers={**_AUTH, "Accept-Language": "de"}, json={"inhalt": bombe})
    assert r.status_code == 400, r.text
    assert "Verweise" in r.json()["detail"]


def test_vorbereiten_meldet_zu_tiefe_verschachtelung(studio):
    """Zweites Review IE, Befund 5: ein ``RecursionError`` des Parsers ist eine Meldung, kein
    500."""
    tief = "a: " + "[" * 5000 + "]" * 5000
    r = studio.post("/api/config/ablauf-import-vorbereiten",
                    headers={**_AUTH, "Accept-Language": "de"}, json={"inhalt": tief})
    assert r.status_code == 400, r.text
    assert "verschachtelt" in r.json()["detail"]


def test_vorbereiten_nimmt_hoechstens_die_grenze(studio):
    zu_gross = "a: " + "x" * 300_001
    r = studio.post("/api/config/ablauf-import-vorbereiten", headers=_AUTH,
                    json={"inhalt": zu_gross})
    assert r.status_code == 422, r.text


# ── vorbereiten mit Datenbank ───────────────────────────────────────────────────────────────

_DB = "boerdi_ablauf_import_test"


@pytest.fixture()
def cfg(monkeypatch):
    if not pg_utils.pg_available():
        pytest.skip(pg_utils.SKIP_REASON)
    from sqlalchemy.pool import NullPool

    from boerdi.db.session import make_engine

    pg_utils.create_migrated_db(_DB)
    engine = make_engine(Settings(_env_file=None, database_url=pg_utils.sqlalchemy_url(_DB)),
                         poolclass=NullPool)
    store = ConfigStore(engine, listen_dsn=pg_utils.asyncpg_dsn(_DB))
    config_loader.bind_store(store)
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-import-export")
    monkeypatch.delenv("BOERDI_ALLOW_OPEN_ADMIN", raising=False)
    get_settings.cache_clear()
    yield TestClient(create_app()), store
    config_loader.bind_store(None)
    asyncio.run(engine.dispose())
    pg_utils.drop_db(_DB)
    get_settings.cache_clear()


def _vorbereiten(client, inhalt: str, **mehr):
    return client.post("/api/config/ablauf-import-vorbereiten",
                       headers={**_AUTH, "Accept-Language": "de"},
                       json={"inhalt": inhalt, **mehr})


@pytest.mark.pg
def test_vorbereiten_schaltet_aus_und_schreibt_nichts(cfg):
    client, store = cfg
    r = _vorbereiten(client, _ablauf_yaml(aktiv=True))
    assert r.status_code == 200, r.text
    antwort = r.json()
    assert antwort["kennung"] == "probe" and antwort["titel"] == "Probe"
    assert antwort["vorhanden"] is False and antwort["version"] is None
    assert antwort["pfad"] == "06-ablaeufe/probe.yaml"
    assert antwort["pruefung"]["befunde"] == []
    assert yaml.safe_load(antwort["inhalt"])["aktiv"] is False
    assert asyncio.run(store.get("06-ablaeufe/probe")) is None


@pytest.mark.pg
def test_vorbereiten_setzt_eine_neue_kennung(cfg):
    client, _ = cfg
    r = _vorbereiten(client, _ablauf_yaml(), kennung="probe_2")
    assert r.status_code == 200, r.text
    assert r.json()["kennung"] == "probe_2"
    assert yaml.safe_load(r.json()["inhalt"])["id"] == "probe_2"


@pytest.mark.pg
def test_vorbereiten_weist_eine_falsche_neue_kennung_ab(cfg):
    client, _ = cfg
    assert _vorbereiten(client, _ablauf_yaml(), kennung="Böse Kennung").status_code == 422


@pytest.mark.pg
def test_vorbereiten_zeigt_befunde_statt_abzubrechen(cfg):
    client, _ = cfg
    inhalt = _ablauf_yaml(schritte=[{"id": "hallo", "typ": "nachricht", "text": {"de": "Hi"},
                                     "weiter": "gibt_es_nicht"}])
    r = _vorbereiten(client, inhalt)
    assert r.status_code == 200, r.text
    assert r.json()["pruefung"]["befunde"]


@pytest.mark.pg
def test_import_und_export_ueber_die_dateiwege(cfg):
    client, _ = cfg
    vorbereitet = _vorbereiten(client, _ablauf_yaml()).json()
    r = client.put("/api/config/file", headers=_AUTH,
                   json={"path": vorbereitet["pfad"], "content": vorbereitet["inhalt"],
                         "create": True})
    assert r.status_code == 200, r.text
    # die Kennung ist jetzt vergeben: mit Version, damit „Ersetzen“ bedingt schreibt
    zweit = _vorbereiten(client, _ablauf_yaml()).json()
    assert zweit["vorhanden"] is True and zweit["version"] == r.json()["version"]
    export = client.get("/api/config/file", headers=_AUTH,
                        params={"path": "06-ablaeufe/probe.yaml"})
    assert export.status_code == 200
    assert yaml.safe_load(export.json()["content"]) == yaml.safe_load(vorbereitet["inhalt"])


@pytest.mark.pg
def test_ersetzen_schaltet_aus_und_nur_gegen_die_gelesene_version(cfg):
    client, store = cfg
    an = yaml.safe_load(_ablauf_yaml(aktiv=True))
    asyncio.run(store.put("06-ablaeufe/probe", an, updated_by="seed"))
    vorbereitet = _vorbereiten(client, _ablauf_yaml(titel={"de": "Neu"})).json()
    assert vorbereitet["vorhanden"] is True
    # inzwischen speichert jemand anderes — Ersetzen gegen die alte Version scheitert (409)
    asyncio.run(store.put("06-ablaeufe/probe", {**an, "beschreibung": "x"}, updated_by="seed"))
    r = client.put("/api/config/file", headers=_AUTH,
                   json={"path": vorbereitet["pfad"], "content": vorbereitet["inhalt"],
                         "expected_version": vorbereitet["version"]})
    assert r.status_code == 409, r.text
    # mit der aktuellen Version: ersetzt und aus
    neu = _vorbereiten(client, _ablauf_yaml(titel={"de": "Neu"})).json()
    r = client.put("/api/config/file", headers=_AUTH,
                   json={"path": neu["pfad"], "content": neu["inhalt"],
                         "expected_version": neu["version"]})
    assert r.status_code == 200, r.text
    gespeichert = asyncio.run(store.get("06-ablaeufe/probe"))
    assert gespeichert["aktiv"] is False and gespeichert["titel"] == {"de": "Neu"}


@pytest.mark.pg
def test_eine_reservierte_kennung_ist_schon_in_der_vorschau_ein_befund(cfg):
    client, _ = cfg
    r = _vorbereiten(client, _ablauf_yaml("katalog"))
    assert r.status_code == 200, r.text
    [befund, *_] = r.json()["pruefung"]["befunde"]
    assert befund["schritt"] is None and "katalog" in befund["text"]
