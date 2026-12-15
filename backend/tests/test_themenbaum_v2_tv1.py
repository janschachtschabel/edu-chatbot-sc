"""Plan 2026-12-15, TV-1 (NV-9): was der alte Dienst konnte, im Nachbau v2.

Fehlergründe wie bisher, eine Wiederholung bei 503, höchstens 10 Aufrufe je Lauf zugleich
(Nutzer 15.12.), die
Vorgaben des Ablaufs im Systemteil (lokal) bzw. in ``hints.context`` (Generator), und die
Kostenbuchung beim Treiber ``generator``. Kein echtes Modell, kein Netz.
"""

from __future__ import annotations

import asyncio
import json
import time

import httpx
import openai
import pytest

from boerdi.obs import usage as _usage
from boerdi.services import llm_parallel
from boerdi.services import strukturentwurf_v2 as sv2
from boerdi.services import strukturentwurf_wiederholen as alt_wiederholen
from boerdi.services.llm_parallel import LlmAusgelastet
from boerdi.settings import get_settings
from boerdi.themenbaum_v2 import fehlergrund, treiber, verfahren, wiederholen
from boerdi.themenbaum_v2.verfahren import (
    AnfrageFehler,
    LlmSchrittFehler,
    VerfahrenFehler,
    erzeuge,
    prompts,
)
from boerdi.themenbaum_v2.verfahren.lauf import VORGABEN_KOPF, Lauf, parallel
from boerdi.ui_module import aufruf
from boerdi.ui_module.dienst_fehler import FEHLER
from boerdi.ui_module.namen import STRUKTURENTWURF
from tests.helfer_themenbaum_verfahren import Attrappe, plan, titel

PHYSIK = plan(*[(t, [f"{t} {i}" for i in range(3)]) for t in ("Optik", "Mechanik", "Wärme",
                                                                "Elektrik", "Akustik")])
ANFRAGE = {"mode": "create", "use_case": "topic", "topic": "Physik"}
_REQ = httpx.Request("POST", "http://anbieter.example/v1")


def _status(code: int) -> openai.APIStatusError:
    klasse = {429: openai.RateLimitError, 503: openai.InternalServerError,
              400: openai.BadRequestError}[code]
    return klasse(f"HTTP {code}", response=httpx.Response(code, request=_REQ), body=None)


@pytest.fixture(autouse=True)
def _ohne_pause(monkeypatch):
    monkeypatch.setattr(wiederholen, "PAUSE_S", 0.0)


@pytest.fixture
def einstellungen(monkeypatch):
    def setze(**werte: str) -> None:
        for name, wert in werte.items():
            monkeypatch.setenv(name, wert)
        get_settings.cache_clear()

    yield setze
    get_settings.cache_clear()


# ── Wiederholen (verlegt aus services/strukturentwurf_wiederholen) ───────────────────────────

def _zaehler(*ergebnisse):
    rest = list(ergebnisse)
    aufrufe = []

    async def aufruf_():
        aufrufe.append(1)
        e = rest.pop(0)
        if isinstance(e, BaseException):
            raise e
        return e

    return aufruf_, aufrufe


async def test_503_genau_einmal_wiederholt():
    a, n = _zaehler(_status(503), "ok")
    assert await wiederholen.einmal_wiederholt(a, lambda: 100.0, 1.0) == "ok" and len(n) == 2


async def test_zweimal_503_geht_weiter():
    a, n = _zaehler(_status(503), _status(503), "nie")
    with pytest.raises(openai.InternalServerError):
        await wiederholen.einmal_wiederholt(a, lambda: 100.0, 1.0)
    assert len(n) == 2


@pytest.mark.parametrize("fehler", [_status(400), TimeoutError(), ValueError("kaputt")])
async def test_bleibende_fehler_und_eigene_frist_nicht_wiederholt(fehler):
    a, n = _zaehler(fehler, "nie")
    with pytest.raises(type(fehler)):
        await wiederholen.einmal_wiederholt(a, lambda: 100.0, 1.0)
    assert len(n) == 1


async def test_ohne_zeit_fuer_die_pause_keine_wiederholung():
    a, n = _zaehler(_status(503), "nie")
    with pytest.raises(openai.InternalServerError):
        await wiederholen.einmal_wiederholt(a, lambda: 5.0, 4.0, pause_s=2.0)
    assert len(n) == 1


async def test_alter_name_bleibt_mit_eigener_pause(monkeypatch):
    monkeypatch.setattr(alt_wiederholen, "PAUSE_S", 30.0)      # wie die alten Tests
    a, n = _zaehler(_status(503), "nie")
    with pytest.raises(openai.InternalServerError):
        await alt_wiederholen.einmal_wiederholt(a, lambda: 20.0, 1.0)
    assert len(n) == 1 and alt_wiederholen.voruebergehend is wiederholen.voruebergehend


# ── Lauf: Wiederholung, Parallel-Deckel, Systemteil ───────────────────────────────────────────

async def test_lauf_wiederholt_einen_503_und_der_baum_entsteht():
    versuche = []

    def wackelt(_user):
        versuche.append(1)
        if len(versuche) == 1:
            raise _status(503)
        return PHYSIK

    r = await erzeuge(ANFRAGE, llm=Attrappe(plan_structure=wackelt))
    assert titel(r)[0] == "Optik" and len(versuche) == 2


async def test_lauf_ohne_zweites_glueck_wird_verfahrenfehler_mit_ursache():
    with pytest.raises(VerfahrenFehler) as e:
        await erzeuge(ANFRAGE, llm=Attrappe(plan_structure=_status(503)))
    assert fehlergrund.grund(e.value) == "voruebergehend"


@pytest.mark.parametrize(("deckel", "erwartet"),
                         [(40, 10), (20, 10), (10, 5), (4, 2), (2, 1), (1, 1)])
def test_parallel_hoechstens_zehn_und_die_haelfte_des_anbieters(monkeypatch, deckel, erwartet):
    monkeypatch.setattr(llm_parallel, "anbieter_deckel", lambda: deckel)
    assert parallel() == erwartet


async def test_hoechstens_zehn_aufrufe_zugleich(monkeypatch):
    monkeypatch.setattr(llm_parallel, "anbieter_deckel", lambda: 40)
    jetzt = {"n": 0, "max": 0}

    async def llm(schritt, system, user, modell, max_tokens):
        jetzt["n"] += 1
        jetzt["max"] = max(jetzt["max"], jetzt["n"])
        await asyncio.sleep(0.01)
        jetzt["n"] -= 1
        return modell.model_validate({"titel": "x"})

    from pydantic import BaseModel

    class M(BaseModel):
        titel: str

    lauf = Lauf(llm=llm, deadline=time.monotonic() + 30)
    await asyncio.gather(*(lauf.complete_json("s", "u", M) for _ in range(25)))
    assert jetzt["max"] == 10 and lauf.llm_calls == 25


async def test_beschreiben_in_vielen_paketen_bleibt_unter_dem_deckel(monkeypatch):
    monkeypatch.setattr(llm_parallel, "anbieter_deckel", lambda: 40)
    from tests.helfer_themenbaum_verfahren import beschreibe

    jetzt = {"n": 0, "max": 0}

    async def langsam(user):
        jetzt["n"] += 1
        jetzt["max"] = max(jetzt["max"], jetzt["n"])
        await asyncio.sleep(0.01)
        jetzt["n"] -= 1
        return beschreibe(user)

    class Langsam(Attrappe):
        async def __call__(self, schritt, system, user, modell, max_tokens):
            if schritt == "describe_nodes":
                self.aufrufe.append((schritt, system, user))
                return modell.model_validate(await langsam(user))
            return await super().__call__(schritt, system, user, modell, max_tokens)

    gross = plan(*[(f"Thema {i}", [f"Thema {i} Teil {j}" for j in range(8)]) for i in range(20)])
    a = Langsam(plan_structure=gross)
    await erzeuge({**ANFRAGE, "shape": {"depth": 2, "main_topics": {"max": 20},
                                        "children": {"max": 8}}}, llm=a)
    assert a.zahl("describe_nodes") > 10 and 1 <= jetzt["max"] <= 10


async def test_ein_wartender_platz_zaehlt_zur_frist(monkeypatch):
    monkeypatch.setattr(llm_parallel, "anbieter_deckel", lambda: 2)       # ein Platz

    async def haengt(*_a):
        await asyncio.sleep(5)

    from pydantic import BaseModel

    class M(BaseModel):
        titel: str

    lauf = Lauf(llm=haengt, deadline=time.monotonic() + 1.3)
    ergebnisse = await asyncio.gather(*(lauf.complete_json("s", "u", M) for _ in range(2)),
                                      return_exceptions=True)
    assert all(isinstance(e, LlmSchrittFehler) and e.grund == "deadline" for e in ergebnisse)


async def test_vorgaben_als_eigener_systemteil_nie_bei_den_daten():
    a = Attrappe(plan_structure=PHYSIK)
    await erzeuge({**ANFRAGE, "hints": {"context": "Hinweis der Person"}}, llm=a,
                  vorgaben="  Nur Oberstufe.  ")
    systeme = {s for _, s, _ in a.aufrufe}
    assert systeme == {f"{prompts.system()}\n\n{VORGABEN_KOPF}Nur Oberstufe."}
    assert all(s.startswith(prompts.system()) for s in systeme)       # Anfang bleibt (Cache)
    assert not any("Nur Oberstufe" in u for _, _, u in a.aufrufe)
    assert any("Hinweis der Person" in u for _, _, u in a.aufrufe)


async def test_ohne_vorgaben_bleibt_der_systemteil_wie_er_ist():
    a = Attrappe(plan_structure=PHYSIK)
    await erzeuge(ANFRAGE, llm=a, vorgaben="   ")
    assert {s for _, s, _ in a.aufrufe} == {prompts.system()}


# ── Treiber: Vorgaben und Kosten ──────────────────────────────────────────────────────────────

def _antwort_v2(**generation) -> dict:
    return {"metadata": {"title": "Physik", "description": "", "target_audience": "",
                         "created_at": "2026-12-15T10:00:00Z", "version": "v1",
                         "generation": {"mode": "create", **generation}},
            "collection": [{"key": "k-optik", "title": "Optik", "shorttitle": "Optik",
                            "status": "new", "properties": {"cm:title": ["Optik"]},
                            "contents": [], "subcollections": []}],
            "unassigned": [], "changes": [], "questions": [], "warnings": []}


async def test_treiber_local_gibt_die_vorgaben_in_den_lauf(einstellungen):
    einstellungen(TOPIC_TREE_DRIVER="local")
    a = Attrappe(plan_structure=PHYSIK)
    await treiber.erzeuge_baum(ANFRAGE, llm=a, vorgaben="Regel R")
    assert all(s.endswith("Regel R") for _, s, _ in a.aufrufe)


async def test_generator_bekommt_die_vorgaben_hinter_den_hinweisen(einstellungen):
    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")
    gesehen: list[httpx.Request] = []

    def antworte(req):
        gesehen.append(req)
        return httpx.Response(200, json=_antwort_v2())

    anfrage = {**ANFRAGE, "hints": {"context": "Hinweis", "description_length": 40}}
    await treiber.erzeuge_baum(anfrage, treiber="generator", vorgaben="Regel R",
                               transport=httpx.MockTransport(antworte))
    rumpf = json.loads(gesehen[0].content)
    assert rumpf["hints"] == {"context": "Hinweis\n\nRegel R", "description_length": 40}
    assert anfrage["hints"]["context"] == "Hinweis"                       # unverändert


def test_vorgaben_an_den_generator_gekuerzt_und_ohne_hinweise():
    aus = treiber.mit_vorgaben({"mode": "create"}, "x" * 3000)
    assert aus["hints"]["context"] == "x" * treiber.KONTEXT_ZEICHEN
    ohne = {"mode": "create"}
    assert treiber.mit_vorgaben(ohne, "  ") is ohne


async def test_generator_verbrauch_wird_gebucht(einstellungen):
    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")
    acc = _usage.new_accumulator()
    roh = _antwort_v2(model="gpt-x", usage={"llm_calls": 7, "prompt_tokens": 1200,
                                            "cached_tokens": 200, "completion_tokens": 300,
                                            "duration_ms": 4000})
    await treiber.erzeuge_baum(ANFRAGE, treiber="generator", usage_acc=acc, phase="ph",
                               transport=httpx.MockTransport(
                                   lambda _r: httpx.Response(200, json=roh)))
    assert (acc["prompt_tokens"], acc["cached_tokens"], acc["completion_tokens"]) == (
        1200, 200, 300)
    assert acc["models"]["gpt-x"]["prompt"] == 1200
    assert acc["per_phase"]["ph"]["completion"] == 300 and acc["per_phase"]["ph"]["ms"] == 4000


async def test_generator_verbrauch_auch_wenn_der_baum_nicht_passt(einstellungen):
    einstellungen(TOPIC_TREE_GENERATOR_URL="http://ttg.intern")
    acc = _usage.new_accumulator()
    roh = _antwort_v2(usage={"prompt_tokens": 50, "completion_tokens": 5})
    roh["collection"] = "kaputt"
    with pytest.raises(treiber.TreiberFehler):
        await treiber.erzeuge_baum(ANFRAGE, treiber="generator", usage_acc=acc,
                                   transport=httpx.MockTransport(
                                       lambda _r: httpx.Response(200, json=roh)))
    assert acc["prompt_tokens"] == 50
    assert acc["models"][treiber.GENERATOR_MODELL]["calls"] == 1


@pytest.mark.parametrize("usage", [None, "viel", {"prompt_tokens": "1e9", "completion_tokens": -3,
                                                  "cached_tokens": True}])
def test_unlesbarer_verbrauch_bucht_keine_falschen_zahlen(usage):
    acc = _usage.new_accumulator()
    treiber.verbrauch_buchen(_antwort_v2(usage=usage), acc, "ph")
    assert acc["prompt_tokens"] == acc["completion_tokens"] == acc["cached_tokens"] == 0


def test_ohne_zaehler_oder_ohne_objekt_bucht_nichts():
    treiber.verbrauch_buchen(_antwort_v2(usage={"prompt_tokens": 5}), None, "ph")
    acc = _usage.new_accumulator()
    treiber.verbrauch_buchen(["kein", "objekt"], acc, "ph")
    treiber.verbrauch_buchen({"metadata": "x"}, acc, "ph")
    assert acc["calls"] == 0


# ── Fehlergründe ──────────────────────────────────────────────────────────────────────────────

def _gehuellt(ursache: BaseException, schritt_grund: str = "x") -> VerfahrenFehler:
    try:
        try:
            raise ursache
        except BaseException as e:
            raise LlmSchrittFehler("plan_structure", schritt_grund) from e
    except LlmSchrittFehler as s:
        try:
            raise VerfahrenFehler("LLM_UNAVAILABLE", "x") from s
        except VerfahrenFehler as v:
            return v


@pytest.mark.parametrize(("fehler", "grund"), [
    (_gehuellt(LlmAusgelastet("voll")), "ausgelastet"),
    (_gehuellt(_status(429)), "ausgelastet"),
    (_gehuellt(TimeoutError(), "deadline"), "frist"),
    (LlmSchrittFehler("s", "deadline"), "frist"),
    (_gehuellt(_status(503)), "voruebergehend"),
    (_gehuellt(_status(400)), "fehler"),
    (_gehuellt(ValueError("kaputt"), "invalid_output"), "fehler"),
    (VerfahrenFehler("LIMIT_VIOLATED", "x"), "fehler"),
    (AnfrageFehler("INVALID_INPUT", "x"), "fehler"),
    (treiber.TreiberFehler("GENERATOR_ERROR", "x", 429), "ausgelastet"),
    (treiber.TreiberFehler("GENERATOR_ERROR", "x", 503), "voruebergehend"),
    (treiber.TreiberFehler("GENERATOR_UNREACHABLE", "x"), "voruebergehend"),
    (treiber.TreiberFehler("GENERATOR_ERROR", "x", 422), "fehler"),
    (treiber.TreiberFehler("INVALID_RESPONSE", "x"), "fehler"),
])
def test_fehlergrund(fehler, grund):
    assert fehlergrund.grund(fehler) == grund


def test_jeder_grund_hat_seinen_satz_an_die_ki():
    for g in ("ausgelastet", "frist", "voruebergehend"):
        assert g in FEHLER


def test_eine_kreisende_kette_endet():
    a, b = ValueError("a"), ValueError("b")
    a.__cause__, b.__cause__ = b, a
    assert fehlergrund.grund(a) == "fehler"


# ── strukturentwurf_v2: Gründe und Vorgaben bis zum Werkzeug ───────────────────────────────────

@pytest.fixture
def lokal(monkeypatch, einstellungen):
    einstellungen(TOPIC_TREE_DRIVER="local")

    def setze(attrappe):
        monkeypatch.setattr(verfahren, "llm_json_dienst", lambda **_k: attrappe)
        return attrappe

    return setze


async def _thema(**mehr):
    return await sv2.erzeugen_thema(thema="Physik", fach=None, bildungsstufe=None, anzahl_oben=5,
                                    tiefe=2, hinweise=mehr.pop("hinweise", ""),
                                    vorgaben=mehr.pop("vorgaben", ""), usage_acc=None,
                                    frist_s=mehr.pop("frist_s", 30.0))


@pytest.mark.parametrize(("ursache", "grund"), [
    (LlmAusgelastet("voll"), "ausgelastet"), (_status(429), "ausgelastet"),
    (_status(503), "voruebergehend"), (_status(400), "fehler"),
])
async def test_erzeugen_nennt_den_grund_wie_der_alte_dienst(lokal, ursache, grund):
    a = lokal(Attrappe(plan_structure=ursache))
    erg = await _thema()
    assert erg.daten is None and erg.grund == grund
    if grund in ("ausgelastet", "voruebergehend") and not isinstance(ursache, LlmAusgelastet):
        assert a.zahl("plan_structure") == 2                       # einmal wiederholt
    else:
        assert a.zahl("plan_structure") == 1


async def test_erzeugen_frist(lokal):
    class Haengt(Attrappe):
        async def __call__(self, schritt, system, user, modell, max_tokens):
            await asyncio.sleep(5)

    lokal(Haengt())
    erg = await _thema(frist_s=1.2)
    assert erg.daten is None and erg.grund == "frist"


async def test_erzeugen_vorgaben_im_systemteil_nicht_in_den_hinweisen(lokal):
    a = lokal(Attrappe(plan_structure=PHYSIK))
    erg = await _thema(hinweise="nur Grundlagen", vorgaben="Redaktionsregel")
    assert erg.daten is not None
    assert all(s.endswith("Redaktionsregel") for _, s, _ in a.aufrufe)
    assert not any("Redaktionsregel" in u for _, _, u in a.aufrufe)
    assert any("nur Grundlagen" in u for _, _, u in a.aufrufe)


VORLAGE = {"titel": "Optik", "quelle": "ki", "thema": "Optik",
           "knoten": [{"id": "k1", "titel": "Licht"}, {"id": "k2", "titel": "Farben"}]}


async def test_aendern_gibt_die_vorgaben_weiter(lokal):
    a = lokal(Attrappe(interpret_feedback={"changes": [{"op": "add", "title": "Linsen"}],
                                           "questions": []}))
    erg = await sv2.aendern(VORLAGE, "Linsen dazu", vorgaben="Redaktionsregel")
    assert erg.daten is not None, erg.grund
    assert a.aufrufe and all(s.endswith("Redaktionsregel") for _, s, _ in a.aufrufe)


async def test_aendern_nennt_den_grund(lokal):
    lokal(Attrappe(interpret_feedback=LlmAusgelastet("voll")))
    erg = await sv2.aendern(VORLAGE, "Linsen dazu")
    assert erg.daten is None and erg.grund == "ausgelastet"


async def test_werkzeug_aendern_reicht_die_vorgaben_des_ablaufs_durch(monkeypatch):
    gesehen = {}

    async def attrappe(anfrage, **k):
        gesehen.update(k)
        raise treiber.TreiberFehler("GENERATOR_ERROR", "x", 503)

    monkeypatch.setattr(treiber, "erzeuge_baum", attrappe)
    erg = await aufruf.asynchron(STRUKTURENTWURF, {"thema": "Optik", "vorlage": True,
                                                   "aendern": "Linsen dazu"},
                                 aufruf.Umgebung(vorlage=VORLAGE, vorgaben="Regel des Ablaufs"))
    assert gesehen["vorgaben"] == "Regel des Ablaufs"
    assert erg.block is None and erg.outcome.error == "voruebergehend"
    assert "nicht erreichbar" in erg.text
