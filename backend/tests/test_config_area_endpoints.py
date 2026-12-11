"""P2-5: typed config-area endpoints + generic file CRUD + element browser.

Ported behavior from ALT config_areas.py / config_files.py / config_elements.py:
same validation status codes (400 business rules, 422 pydantic/entry), same
re-read-after-write shape. Storage is jsonb (V2) instead of YAML files —
DATA + VALIDATION preserved, the YAML-dumper machinery is intentionally dropped.

Runs against a fresh Compose-PG test DB with a real (non-listening) ConfigStore
bound to the loader facade; each test seeds only the areas it needs.
"""

from __future__ import annotations

import asyncio

import pytest
from fastapi.testclient import TestClient

from boerdi.main import create_app
from boerdi.services import config_loader
from boerdi.services.config_store import ConfigStore
from boerdi.services.mcp import transport
from boerdi.settings import Settings, get_settings
from tests import pg_utils

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON),
]

_DB = "boerdi_p2_endpoints_test"
_AUTH = {"X-Studio-Key": "k-studio-testkey"}


@pytest.fixture(scope="module")
def _module_db():
    pg_utils.create_migrated_db(_DB)
    yield
    pg_utils.drop_db(_DB)


@pytest.fixture()
def cfg(_module_db, monkeypatch):
    """(client, seed) with a real store bound; DB rows are per-test-fresh
    via a unique store cache — endpoints read only what the test seeded."""
    from sqlalchemy.pool import NullPool

    from boerdi.db.session import make_engine

    # NullPool: the fixture mixes asyncio.run() seeding with the TestClient's
    # own loop; a pooled asyncpg connection would be reused across loops.
    engine = make_engine(
        Settings(_env_file=None, database_url=pg_utils.sqlalchemy_url(_DB)),
        poolclass=NullPool,
    )
    store = ConfigStore(engine, listen_dsn=pg_utils.asyncpg_dsn(_DB))  # no start(): no listener
    config_loader.bind_store(store)
    monkeypatch.setenv("STUDIO_API_KEY", "k-studio-testkey")
    get_settings.cache_clear()
    client = TestClient(create_app())  # no context manager -> lifespan not run

    def seed(area: str, data: dict) -> None:
        asyncio.run(store.put(area, data, updated_by="seed"))

    yield client, seed
    config_loader.bind_store(None)
    asyncio.run(engine.dispose())


# ── generic file CRUD ──────────────────────────────────────────────
def test_file_list_and_read(cfg) -> None:
    client, seed = cfg
    seed("01-base/welcome-config", {"welcome": {"greeting": "Hi", "quick_replies": ["a"]}})
    listing = client.get("/api/config/files", headers=_AUTH)
    assert listing.status_code == 200
    paths = {f["path"] for f in listing.json()}
    assert "01-base/welcome-config.yaml" in paths

    r = client.get("/api/config/file",
                   params={"path": "01-base/welcome-config.yaml"}, headers=_AUTH)
    assert r.status_code == 200
    assert "greeting: Hi" in r.json()["content"]


def test_file_read_missing_404_and_traversal_400(cfg) -> None:
    client, _ = cfg
    assert client.get("/api/config/file", params={"path": "01-base/nope.yaml"},
                      headers=_AUTH).status_code == 404
    assert client.get("/api/config/file", params={"path": "../../../etc/passwd"},
                      headers=_AUTH).status_code == 400


def test_file_write_and_delete(cfg) -> None:
    client, _ = cfg
    body = {"path": "01-base/welcome-config.yaml",
            "content": "welcome:\n  greeting: Servus\n  quick_replies: [x]\n"}
    assert client.put("/api/config/file", json=body, headers=_AUTH).json()["status"] == "saved"
    # now readable
    assert "Servus" in client.get("/api/config/file",
                                  params={"path": body["path"]}, headers=_AUTH).json()["content"]
    # Paket 6, S1: ein fester Bereich der Registry bleibt stehen (vorher löschte
    # die Route jeden Bereich) — zurücksetzen geht über den Auslieferungsstand.
    d = client.request("DELETE", "/api/config/file",
                       params={"path": body["path"]}, headers=_AUTH)
    assert d.status_code == 400
    # Ein Bereich ohne Modell (etwa ein Tippfehler aus dem Rohtext) bleibt löschbar.
    junk = {"path": "01-base/eigenbau.yaml", "content": "x: 1\n"}
    assert client.put("/api/config/file", json=junk, headers=_AUTH).json()["status"] == "saved"
    d = client.request("DELETE", "/api/config/file",
                       params={"path": junk["path"]}, headers=_AUTH)
    assert d.status_code == 200 and d.json()["status"] == "deleted"
    assert client.get("/api/config/file", params={"path": junk["path"]},
                      headers=_AUTH).status_code == 404


def test_file_write_traversal_400(cfg) -> None:
    client, _ = cfg
    r = client.put("/api/config/file",
                   json={"path": "../evil.yaml", "content": "x"}, headers=_AUTH)
    assert r.status_code == 400


def test_file_write_with_a_value_json_cannot_hold_is_400_naming_the_area(cfg) -> None:
    """Paket 4c, A2: an unquoted YAML date in an area without a model reached
    ``json.dumps`` and ended as a 500 that named no area."""
    client, _ = cfg
    body = {"path": "01-base/ohne-modell.yaml", "content": "stand: 2026-10-08\n"}
    r = client.put("/api/config/file", json=body, headers=_AUTH)
    assert r.status_code == 400, r.text
    assert "01-base/ohne-modell" in r.json()["detail"]
    assert "Datum" in r.json()["detail"]
    assert client.get("/api/config/file", params={"path": body["path"]},
                      headers=_AUTH).status_code == 404


# ── welcome ────────────────────────────────────────────────────────
def test_welcome_get_default_and_put_roundtrip(cfg) -> None:
    client, seed = cfg
    # Plan 2026-12-11 (E1): ein altes Dokument kommt als Startchips zurück, der Tour-Chip als
    # Ablauf-Chip auf die Führung
    seed("01-base/welcome-config",
         {"welcome": {"greeting": "Moin", "quick_replies": ["a", "b"], "tour_reply": "a"}})
    g = client.get("/api/config/welcome", headers=_AUTH).json()
    # Bewusst ein exakter Vergleich: er fängt ein ungewolltes Feld, ein Teilvergleich nicht.
    assert g == {
        "greeting": "Moin", "greeting_en": "",
        "start_chips": [
            {"label": "a", "label_en": "", "kind": "ablauf", "ablauf": "fuehrung"},
            {"label": "b", "label_en": "", "kind": "text", "ablauf": None},
        ],
    }

    put = client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "Servus", "start_chips": [{"label": "x"}, {"label": "y", "label_en": "Y"}]})
    assert put.status_code == 200
    assert put.json()["greeting"] == "Servus"
    # persisted -> GET reflects
    chips = client.get("/api/config/welcome", headers=_AUTH).json()["start_chips"]
    assert [c["label"] for c in chips] == ["x", "y"] and chips[1]["label_en"] == "Y"


def test_welcome_put_rejects_empty_and_unknown_flow(cfg) -> None:
    client, _ = cfg
    assert client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "  ", "start_chips": [{"label": "a"}]}).status_code == 400
    assert client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "hi", "start_chips": []}).status_code == 400
    assert client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "hi", "start_chips": [{"label": "  "}]}).status_code == 400
    r = client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "hi",
        "start_chips": [{"label": "a", "kind": "ablauf", "ablauf": "gibt_es_nicht"}]})
    assert r.status_code == 400 and "gibt_es_nicht" in r.json()["detail"]
    # Review R5a-2: Plan R1 verlangt 400 — ein Ablauf-Chip ohne Ablauf würde sonst still ein
    # Text-Chip, ein Eintrag ohne Beschriftung fiele still weg.
    assert client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "hi", "start_chips": [{"label": "a", "kind": "ablauf"}]}).status_code == 400
    assert client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "hi", "start_chips": [{"label": "a"}, {"label": " "}]}).status_code == 400


def test_welcome_put_meldet_in_der_sprache_der_anfrage(cfg) -> None:
    """C1-e: der Studio zeigt `detail` unverändert an (`async-data.ts:95`).

    Ohne Header bleibt die Meldung deutsch — die Vorgabe ändert sich nicht,
    nur weil es jetzt zwei Sprachen gibt.
    """
    client, _ = cfg
    leer = {"greeting": "  ", "start_chips": [{"label": "a"}]}

    de = client.put("/api/config/welcome", headers=_AUTH, json=leer)
    assert de.json()["detail"] == "greeting darf nicht leer sein"

    en = client.put("/api/config/welcome", json=leer,
                    headers={**_AUTH, "Accept-Language": "en-GB,en;q=0.9,de;q=0.8"})
    assert en.json()["detail"] == "greeting must not be empty"

    # Eine Sprache, die es nicht gibt, fällt auf Deutsch — nicht auf einen Fehler.
    fr = client.put("/api/config/welcome", json=leer,
                    headers={**_AUTH, "Accept-Language": "fr-FR"})
    assert fr.json()["detail"] == "greeting darf nicht leer sein"


# ── privacy (safety forced true) ───────────────────────────────────
def test_privacy_put_forces_safety_true(cfg) -> None:
    client, _ = cfg
    r = client.put("/api/config/privacy", headers=_AUTH, json={
        "messages": False, "memory": False, "quality": False, "safety": False})
    assert r.status_code == 200
    assert r.json() == {"messages": False, "memory": False, "quality": False, "safety": True}


def test_privacy_put_laesst_die_frist_und_den_rest_stehen(cfg) -> None:
    """Review 18E-1 (2026-10-30): der PUT schrieb den Bereich nur mit den vier
    Schaltern neu. Eine im Studio gesetzte Frist (``retention_days``, Paket 8)
    fiel still auf die Vorgabe 30 zurück — der nächste Aufbewahrungslauf hätte
    Verläufe zwischen 30 und 60 Tagen endgültig gelöscht."""
    client, seed = cfg
    seed("01-base/privacy-config", {
        "logging": {"messages": True, "memory": True, "quality": True, "safety": True,
                    "retention_days": 60},
        "hinweis": "von Hand gepflegt",
    })

    r = client.put("/api/config/privacy", headers=_AUTH, json={
        "messages": False, "memory": True, "quality": False, "safety": False})
    assert r.status_code == 200
    assert r.json() == {"messages": False, "memory": True, "quality": False, "safety": True}

    gespeichert, _version = asyncio.run(config_loader.read_area("01-base/privacy-config"))
    assert gespeichert == {
        "logging": {"messages": False, "memory": True, "quality": False, "safety": True,
                    "retention_days": 60},
        "hinweis": "von Hand gepflegt",
    }


# ── context-actions ────────────────────────────────────────────────
def _valid_context_payload() -> dict:
    pills = {k: [{"label": "Los", "kind": "text"}] for k in ("collection", "content", "topic")}
    return {
        "enabled": True, "report_url": "https://x/report",
        "greetings": {"collection": "c", "content": "i", "topic": "t"},
        "pills": pills, "curate_prompt": "kuratiere",
    }


def test_context_actions_put_roundtrip(cfg) -> None:
    client, _ = cfg
    r = client.put("/api/config/context-actions", headers=_AUTH, json=_valid_context_payload())
    assert r.status_code == 200
    assert r.json()["report_url"] == "https://x/report"
    assert r.json()["pills"]["collection"][0]["label"] == "Los"


# ── C1-g2b-Nachtrag: die Alt-Routen tragen die zweite Sprache mit ──
# Beide Endpunkte bauen ihr YAML Feld für Feld neu. Solange die `*_en` dort
# fehlten, löschte jeder Schreibzugriff über sie die englische Fassung — still,
# weil kein Fehler entstand. Das Studio benutzt diesen Weg nicht (es speichert
# über `PUT /config/data/{area}`), aber die Routen sind erreichbar.

def test_welcome_put_traegt_die_englische_fassung(cfg) -> None:
    client, _ = cfg
    r = client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "Servus", "greeting_en": "Hello there",
        "start_chips": [{"label": "a", "label_en": "A"}],
    })
    assert r.status_code == 200
    g = client.get("/api/config/welcome", headers=_AUTH).json()
    assert g["greeting_en"] == "Hello there"
    assert g["start_chips"][0]["label_en"] == "A"


def test_welcome_put_ohne_englisch_bleibt_gueltig(cfg) -> None:
    # Ein Aufrufer, der die Felder nicht kennt, bekommt keinen Fehler — die
    # Fassung ist dann eben nicht gepflegt. Ersetzungs-Semantik, wie bei den
    # deutschen Feldern auch: was der PUT nicht sendet, steht danach nicht da.
    client, _ = cfg
    r = client.put("/api/config/welcome", headers=_AUTH, json={
        "greeting": "Servus", "start_chips": [{"label": "a"}]})
    assert r.status_code == 200
    assert r.json()["greeting_en"] == ""


def test_context_actions_put_traegt_die_englische_fassung(cfg) -> None:
    client, _ = cfg
    payload = _valid_context_payload()
    payload["greetings_en"] = {"collection": "c-en", "content": "i-en", "topic": "t-en"}
    payload["pills"]["collection"] = [{"label": "Los", "label_en": "Go", "kind": "text"}]
    r = client.put("/api/config/context-actions", headers=_AUTH, json=payload)
    assert r.status_code == 200
    g = client.get("/api/config/context-actions", headers=_AUTH).json()
    assert g["greetings_en"]["collection"] == "c-en"
    assert g["pills"]["collection"][0]["label_en"] == "Go"


def test_context_actions_put_loescht_nicht_was_er_nicht_kennt(cfg) -> None:
    """Prod-Befund 2026-08-23 (zweiter Fund): dieser Editor ist jünger als sein
    Bereich. Er kennt sechs Schlüssel und drei Seitenarten; im Bereich stehen
    inzwischen elf und sieben — darunter ``own_hosts``, an dem hängt, ob der
    Bot eine Seite als unsere erkennt. Weil der PUT den Bereich feldweise NEU
    zusammenbaute, löschte jedes Speichern den Rest still mit: danach galt
    jede Seite als fremd. Das Studio schreibt über ``/config/data/{area}`` und
    war nie betroffen — dieser Weg blieb aber scharf.

    Die Zusage lautet deshalb: ersetzen, was das Modell kennt; stehen lassen,
    was es nicht kennt.
    """
    client, seed = cfg
    seed("01-base/context-actions", {"context_actions": {
        "enabled": True,
        "report_url": "https://alt/report",
        "own_hosts": ["wirlernenonline.de", "*.wirlernenonline.de"],
        "greetings": {"collection": "alt-c", "content": "alt-i", "topic": "alt-t",
                      "home": "Du bist bei uns.", "external": "Fremde Seite."},
        "greetings_en": {"home": "You are on ours."},
        "pills": {"home": [{"label": "Tour starten", "kind": "text"}]},
        "curate_prompt": "alt-kuratiere",
        "duplicate_greeting": "Kennen wir schon.",
        "duplicate_pill_label": "Zeig mir den Eintrag",
    }})

    assert client.put("/api/config/context-actions", headers=_AUTH,
                      json=_valid_context_payload()).status_code == 200

    roh = config_loader.area("01-base/context-actions")["context_actions"]
    # Was der Editor NICHT kennt, steht unveraendert da.
    assert roh["own_hosts"] == ["wirlernenonline.de", "*.wirlernenonline.de"]
    assert roh["greetings"]["home"] == "Du bist bei uns."
    assert roh["greetings"]["external"] == "Fremde Seite."
    assert roh["greetings_en"]["home"] == "You are on ours."
    assert roh["pills"]["home"][0]["label"] == "Tour starten"
    assert roh["duplicate_greeting"] == "Kennen wir schon."
    assert roh["duplicate_pill_label"] == "Zeig mir den Eintrag"
    # Was er kennt, ist ersetzt — sonst wäre der Editor wirkungslos.
    assert roh["greetings"]["collection"] == "c"
    assert roh["report_url"] == "https://x/report"
    assert roh["curate_prompt"] == "kuratiere"


def test_context_actions_put_validation(cfg) -> None:
    client, _ = cfg
    bad = _valid_context_payload()
    bad["report_url"] = "  "
    assert client.put("/api/config/context-actions", headers=_AUTH, json=bad).status_code == 400
    bad2 = _valid_context_payload()
    bad2["pills"]["content"] = [{"label": "X", "kind": "action"}]  # action pill without action
    assert client.put("/api/config/context-actions", headers=_AUTH, json=bad2).status_code == 400


_FUEHRUNG = {"id": "fuehrung", "titel": {"de": "Führung"}, "aktiv": True,
             "ausloeser": [{"art": "knopf"}],
             "schritte": [{"id": "ende", "typ": "ende", "text": {"de": "Fertig."}}]}


def test_context_actions_kennt_die_ablauf_pill(cfg) -> None:
    """Review R5a-3 (E2): auch die getippte Route nimmt Seiten-Pills der Art ``ablauf`` — sonst
    endete ein unveränderter GET→PUT-Durchlauf mit 400, sobald eine solche Pill existiert."""
    client, seed = cfg
    seed("06-ablaeufe/fuehrung", _FUEHRUNG)
    payload = _valid_context_payload()
    payload["pills"]["topic"] = [{"label": "Führung", "kind": "ablauf", "ablauf": "fuehrung"}]
    r = client.put("/api/config/context-actions", headers=_AUTH, json=payload)
    assert r.status_code == 200, r.text
    pill = client.get("/api/config/context-actions", headers=_AUTH).json()["pills"]["topic"][0]
    assert pill["kind"] == "ablauf" and pill["ablauf"] == "fuehrung"
    for falsch in ({"label": "X", "kind": "ablauf"},
                   {"label": "X", "kind": "ablauf", "ablauf": "gibt_es_nicht"}):
        payload["pills"]["topic"] = [falsch]
        assert client.put("/api/config/context-actions", headers=_AUTH,
                          json=payload).status_code == 400, falsch


# ── canvas material-types ──────────────────────────────────────────
def test_canvas_material_types_put(cfg) -> None:
    client, _ = cfg
    ok = {"material_types": [
        {"id": "ab", "label": "Arbeitsblatt", "category": "didaktisch"},
        {"id": "an", "label": "Analyse", "category": "analytisch"},
    ]}
    assert client.put("/api/config/canvas/material-types",
                      headers=_AUTH, json=ok).status_code == 200

    dup = {"material_types": [
        {"id": "x", "label": "A", "category": "didaktisch"},
        {"id": "x", "label": "B", "category": "didaktisch"},
    ]}
    assert client.put("/api/config/canvas/material-types",
                      headers=_AUTH, json=dup).status_code == 400
    badcat = {"material_types": [{"id": "y", "label": "Y", "category": "bogus"}]}
    assert client.put("/api/config/canvas/material-types",
                      headers=_AUTH, json=badcat).status_code == 400



def test_canvas_material_types_put_behaelt_schalter_und_regeln(cfg) -> None:
    """Materialvorlagen 2026-12-07: die schmale Route kennt nur die Liste — Schalter und
    gemeinsame Regeln aus dem Panel dürfen dabei nicht still verschwinden."""
    client, seed = cfg
    seed("05-canvas/material-types", {
        "agent_werkzeug": False, "global_rules": "1. Regel aus dem Studio.",
        "material_types": [{"id": "ab", "label": "Arbeitsblatt", "category": "didaktisch"}]})
    neu = {"material_types": [{"id": "an", "label": "Analyse", "category": "analytisch"}]}
    assert client.put("/api/config/canvas/material-types",
                      headers=_AUTH, json=neu).status_code == 200
    roh = config_loader.area("05-canvas/material-types")
    assert roh["agent_werkzeug"] is False
    assert roh["global_rules"] == "1. Regel aus dem Studio."
    assert [m["id"] for m in roh["material_types"]] == ["an"]


# ── intents / states / entities (single-area list editors) ─────────
def test_intents_put_and_get_roundtrip(cfg) -> None:
    client, _ = cfg
    payload = {"intents": [
        {"id": "I01", "label": "Orientierung", "trigger_verbs": ["hilf"]},
        {"id": "I02", "label": "Suche"},
    ]}
    r = client.put("/api/config/intents", headers=_AUTH, json=payload)
    assert r.status_code == 200 and r.json()["count"] == 2
    got = client.get("/api/config/intents", headers=_AUTH).json()["intents"]
    assert [i["id"] for i in got] == ["I01", "I02"]


def test_intents_put_422_on_bad_entry_and_400_on_dup(cfg) -> None:
    client, _ = cfg
    assert client.put("/api/config/intents", headers=_AUTH,
                      json={"intents": [{"label": "no id"}]}).status_code == 422
    assert client.put("/api/config/intents", headers=_AUTH, json={"intents": [
        {"id": "I01", "label": "a"}, {"id": "I01", "label": "b"}]}).status_code == 400


def test_states_put_roundtrip(cfg) -> None:
    client, _ = cfg
    r = client.put("/api/config/states", headers=_AUTH, json={"states": [
        {"id": "S1", "label": "Orientierung", "bot_directive": "line1\nline2"}]})
    assert r.status_code == 200
    got = client.get("/api/config/states", headers=_AUTH).json()["states"]
    assert got[0]["bot_directive"] == "line1\nline2"


def test_entities_put_preserves_accumulation_rules(cfg) -> None:
    client, seed = cfg
    seed("04-entities/entities", {
        "entities": [{"id": "old", "label": "Old"}],
        "accumulation_rules": {"initial": "replace"},
    })
    r = client.put("/api/config/entities", headers=_AUTH, json={
        "entities": [{"id": "fach", "label": "Fach"}]})
    assert r.status_code == 200
    got = client.get("/api/config/entities", headers=_AUTH).json()
    assert [e["id"] for e in got["entities"]] == ["fach"]
    assert got["accumulation_rules"] == {"initial": "replace"}  # untouched


# ── personas / patterns (per-area MD editors) ──────────────────────
def test_personas_put_writes_per_area(cfg) -> None:
    client, _ = cfg
    r = client.put("/api/config/personas", headers=_AUTH, json={"personas": [
        {"id": "P-LEH", "label": "Lehrkraft", "tone": "sachlich",
         "goals": ["helfen"], "personality_text": "Ich bin sachlich."},
        {"id": "P-LER", "label": "Lernende", "positive_markers": ["ich lerne"]},
    ]})
    assert r.status_code == 200 and r.json()["count"] == 2
    got = client.get("/api/config/personas", headers=_AUTH).json()["personas"]
    by_id = {p["id"]: p for p in got}
    assert by_id["P-LEH"]["tone"] == "sachlich"
    assert by_id["P-LEH"]["goals"] == ["helfen"]
    assert by_id["P-LER"]["positive_markers"] == ["ich lerne"]


def test_personas_put_names_only_the_area_that_was_not_saved(cfg) -> None:
    """Review Paket 4b: this route writes one transaction per persona (ALT).
    When the second holds a value Postgres cannot store, the first is already
    saved — the 400 must not claim that nothing was written."""
    client, _ = cfg
    r = client.put("/api/config/personas", headers={**_AUTH, "Accept-Language": "en"},
                   json={"personas": [{"id": "P-AAA", "label": "A"},
                                      {"id": "P-BBB", "label": "B\x00"}]})
    assert r.status_code == 400, r.text
    detail = r.json()["detail"]
    assert "04-personas/bbb" in detail
    assert "This area was not saved." in detail
    assert "nothing was written" not in detail
    ids = {p["id"] for p in client.get("/api/config/personas", headers=_AUTH).json()["personas"]}
    assert "P-AAA" in ids
    assert "P-BBB" not in ids


def test_patterns_put_validation_and_roundtrip(cfg) -> None:
    client, _ = cfg
    assert client.put("/api/config/patterns", headers=_AUTH, json={"patterns": [
        {"id": "M01", "label": "X", "quick_replies_mode": "bogus"}]}).status_code == 400
    assert client.put("/api/config/patterns", headers=_AUTH, json={"patterns": [
        {"id": "M01", "label": "A"}, {"id": "M01", "label": "B"}]}).status_code == 400
    r = client.put("/api/config/patterns", headers=_AUTH, json={"patterns": [
        {"id": "M05", "label": "Suche", "core_rule": "Immer suchen.",
         "trigger_phrases": ["such"], "body_md": "Details."}]})
    assert r.status_code == 200 and r.json()["count"] == 1
    got = client.get("/api/config/patterns", headers=_AUTH).json()["patterns"]
    m05 = next(p for p in got if p["id"] == "M05")
    assert m05["core_rule"] == "Immer suchen."
    assert "_source_file" not in m05


def test_patterns_put_haelt_keine_und_leere_wissensbereiche_auseinander(cfg) -> None:
    """Prüfer 2026-10-04 (C6): „nicht gesetzt“ erbt alle Bereiche, wenn ``rag``
    unter den Quellen steht; eine leere Liste heißt „keine“. Diese Route machte
    aus der leeren Liste „nicht gesetzt“ — ein GET→PUT kippte „kein RAG“ in
    „alles erben“."""
    client, _ = cfg
    r = client.put("/api/config/patterns", headers=_AUTH, json={"patterns": [
        {"id": "M05", "label": "Ohne", "sources": ["rag"], "rag_areas": []},
        {"id": "M06", "label": "Erbt", "sources": ["rag"]}]})
    assert r.status_code == 200
    got = {p["id"]: p for p in client.get("/api/config/patterns", headers=_AUTH).json()["patterns"]}
    assert got["M05"]["rag_areas"] == []
    assert got["M06"].get("rag_areas") is None


def test_patterns_put_haelt_keine_quelle_und_nicht_gesetzt_auseinander(cfg) -> None:
    """Paket 6, B5 (Review 4c): ``sources: []`` heißt „keine Quelle“, das Fehlen
    „Vorgabe“ (``["mcp"]`` in der Engine). Die Route schrieb ``sources`` nur, wenn
    die Liste nicht leer war — ein GET→PUT machte aus „keine“ also „mcp“."""
    client, _ = cfg
    r = client.put("/api/config/patterns", headers=_AUTH, json={"patterns": [
        {"id": "M05", "label": "Ohne", "sources": []},
        {"id": "M06", "label": "Vorgabe"}]})
    assert r.status_code == 200
    got = {p["id"]: p for p in client.get("/api/config/patterns", headers=_AUTH).json()["patterns"]}
    assert got["M05"]["sources"] == []
    assert got["M06"].get("sources") is None


# ── tone-modifiers (persona frontmatter + default) ─────────────────
def test_tone_modifiers_get_and_put(cfg) -> None:
    client, seed = cfg
    seed("04-personas/leh", {"frontmatter": {"id": "P-LEH", "label": "Lehrkraft",
                                             "tone": "sachlich"}, "body": "x"})
    seed("01-base/tone-modifiers", {"default_modifier": {"tone": "locker"}})
    g = client.get("/api/config/tone-modifiers", headers=_AUTH).json()
    assert "P-LEH" in g["modifiers"]
    assert g["default_modifier"]["tone"] == "locker"

    put = client.put("/api/config/tone-modifiers", headers=_AUTH, json={
        "modifiers": {"P-LEH": {"tone": "warm", "formality": "siezen"}},
        "default_modifier": {"tone": "formell"},
    })
    assert put.status_code == 200
    assert put.json()["modifiers"]["P-LEH"]["tone"] == "warm"
    assert put.json()["default_modifier"]["tone"] == "formell"


# ── mcp-servers registry (GET here; the PUT + discover SSRF gates + the tool-
# description enrichment unit tests live in their own offline files) ──
def test_mcp_servers_get_returns_registry(cfg, monkeypatch) -> None:
    client, seed = cfg
    # GET enriches each enabled server that has a url + tools via an MCP handshake;
    # wlo-mcp qualifies (env-owned url), so spy the network boundary to keep this
    # DB test offline. The enrichment itself is unit-tested in test_mcp_tool_descriptions.
    async def _no_handshake(url):
        return []

    monkeypatch.setattr(transport, "discover_server_tools", _no_handshake)
    seed("05-knowledge/mcp-servers", {"servers": [
        {"id": "wlo-mcp", "name": "WLO", "enabled": True, "tools": ["search"]},
        {"id": "other", "name": "Other", "enabled": False, "url": "https://x/mcp"},
    ]})
    servers = client.get("/api/config/mcp-servers", headers=_AUTH).json()
    by_id = {s["id"]: s for s in servers}
    # Plan 2026-12-09, S10: the primary URL is editable in the studio; empty = env default
    assert by_id["wlo-mcp"]["url_readonly"] is False
    assert by_id["wlo-mcp"]["url_source"] == "env"
    assert by_id["other"]["url"] == "https://x/mcp"


# ── element browser ────────────────────────────────────────────────
def test_elements_browser_groups(cfg) -> None:
    client, _ = cfg
    client.put("/api/config/intents", headers=_AUTH,
               json={"intents": [{"id": "I01", "label": "Orient"}]})
    client.put("/api/config/personas", headers=_AUTH,
               json={"personas": [{"id": "P-LEH", "label": "Lehrkraft"}]})
    els = client.get("/api/config/elements", headers=_AUTH).json()
    assert set(els) >= {"patterns", "personas", "intents", "states", "signals",
                        "entities", "device", "base_files"}
    assert any(i["id"] == "I01" for i in els["intents"])
    assert any(p["id"] == "P-LEH" for p in els["personas"])
    assert els["intents"][0]["file"] == "04-intents/intents.yaml"
    assert isinstance(els["base_files"], list) and els["base_files"]


def test_elements_nennt_die_echte_datei_einer_persona(cfg) -> None:
    """ST-3: eine Persona, deren Datei nicht nach ihrer Kennung heißt — so legt
    das Studio neue an („Neue Zielgruppe" → ``04-personas/neue-zielgruppe``,
    ``id: neue``). Bis dahin bildete der Browser den Dateinamen aus der
    Kennung, und die Liste zeigte auf einen Bereich, den es nicht gibt."""
    client, seed = cfg
    seed("04-personas/neue-zielgruppe",
         {"frontmatter": {"id": "neue", "label": "Neue Zielgruppe"}, "body": ""})
    els = client.get("/api/config/elements", headers=_AUTH).json()
    eintrag = next(p for p in els["personas"] if p["id"] == "neue")
    assert eintrag["file"] == "04-personas/neue-zielgruppe.md"
    assert "_source_file" not in eintrag


def test_elements_browser_faerbt_den_bereich_nicht_ein(cfg) -> None:
    """Der Element-Browser hängt jedem Eintrag seine Quelldatei an — das ist
    Anzeige, kein Konfigurationswert.

    Befund 2026-08-13 (Nutzer, Bildschirmfoto): das Bereichs-Formular meldete
    ``intents[0].file`` … ``intents[10].file`` als unbekannte Schlüssel. Grund
    ist kein fehlendes Modellfeld — ``load_intents()`` reicht die Listen AUS
    DEM PROZESS-CACHE heraus, und der Browser schrieb ``file`` direkt in diese
    Objekte. Der Bereich trug den Schlüssel danach für die Lebensdauer des
    Prozesses mit, und ein Speichern über das Studio hätte ihn festgeschrieben.
    """
    client, _ = cfg
    client.put("/api/config/intents", headers=_AUTH,
               json={"intents": [{"id": "I01", "label": "Orient"}]})
    client.put("/api/config/states", headers=_AUTH,
               json={"states": [{"id": "S1", "label": "Start"}]})
    client.put("/api/config/entities", headers=_AUTH,
               json={"entities": [{"id": "fach", "label": "Fach"}]})

    assert client.get("/api/config/elements", headers=_AUTH).status_code == 200

    for pfad, schluessel in (
        ("intents", "intents"), ("states", "states"), ("entities", "entities"),
    ):
        eintraege = client.get(f"/api/config/{pfad}", headers=_AUTH).json()[schluessel]
        assert all("file" not in e for e in eintraege), (
            f"{pfad}: der Element-Browser hat `file` in den Bereich geschrieben")


# ── auth ───────────────────────────────────────────────────────────
def test_typed_endpoints_require_studio_key(cfg) -> None:
    client, _ = cfg
    assert client.get("/api/config/welcome").status_code == 401
    assert client.put("/api/config/intents", json={"intents": []}).status_code == 401
    assert client.get("/api/config/elements").status_code == 401


def test_privacy_get_mit_unbrauchbarem_wert_sagt_es(cfg) -> None:
    """Review 18E-1 (K2): bis dahin 500 — jetzt 409 mit Hinweis, wo zu korrigieren ist."""
    client, seed = cfg
    seed("01-base/privacy-config", {"logging": {"messages": "vielleicht"}})
    r = client.get("/api/config/privacy", headers=_AUTH)
    assert r.status_code == 409
    assert "privacy-config" in r.json()["detail"]



def test_privacy_put_schreibt_nicht_ueber_eine_fremde_aenderung(cfg, monkeypatch) -> None:
    """Review 2026-10-30: zwischen Lesen und Schreiben änderte jemand den Bereich (etwa die
    Frist im Aufbewahrungs-Panel) — bis dahin ging seine Änderung still verloren."""
    client, seed = cfg
    seed("01-base/privacy-config", {"logging": {"messages": True, "retention_days": 30}})
    echt = config_loader.read_area

    async def veraltet(bereich: str):
        daten, version = await echt(bereich)
        return daten, version - 1  # so stand er vor der fremden Änderung

    vorher = asyncio.run(echt("01-base/privacy-config"))
    monkeypatch.setattr(config_loader, "read_area", veraltet)
    r = client.put("/api/config/privacy", headers=_AUTH, json={
        "messages": False, "memory": True, "quality": True, "safety": True})
    assert r.status_code == 409, r.text
    assert r.json()["detail"]
    assert asyncio.run(echt("01-base/privacy-config")) == vorher  # nichts überschrieben


def test_privacy_put_legt_nicht_ueber_einen_eben_angelegten_bereich(cfg, monkeypatch) -> None:
    """Fehlte der Bereich beim Lesen, legt der PUT ihn nur an, wenn ihn niemand dazwischen
    angelegt hat (``create_only``)."""
    client, seed = cfg
    seed("01-base/privacy-config", {"logging": {"messages": True, "retention_days": 45}})

    async def fehlt(_bereich: str):
        return None

    monkeypatch.setattr(config_loader, "read_area", fehlt)
    r = client.put("/api/config/privacy", headers=_AUTH, json={
        "messages": False, "memory": True, "quality": True, "safety": True})
    assert r.status_code == 409, r.text
