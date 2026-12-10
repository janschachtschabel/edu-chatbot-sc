"""Paket 19 (Audit 2026-10-31, N-10): der Zwischenspeicher der Anmeldung verdrängt, statt zu leeren.

Bis hier leerte ``_cache.clear()`` bei 1024 Einträgen alles — auch die bestätigten Personen, die
danach ihren nächsten Zug mit einem ``wlo_auth_status``-Rundlauf (bis 5 s) bezahlten. Und jeder
neue ``wlo…``-Block (beliebig fälschbar) legte einen Eintrag an. Jetzt: LRU-Verdrängung, negative
Einträge zuerst, und für negative eine eigene, kleinere Obergrenze.

Dazu :func:`anmeldung.ist_bestaetigte_person` für die Drosselung (M-4): liest nur den Speicher,
fragt nie den Server.
"""

from __future__ import annotations

import asyncio
import time

import pytest

from boerdi.services.mcp import anmeldung, auth


@pytest.fixture(autouse=True)
def _sauber(monkeypatch):
    monkeypatch.setattr(anmeldung, "HOECHSTENS", 6)
    monkeypatch.setattr(anmeldung, "HOECHSTENS_NEGATIV", 3)
    monkeypatch.setattr(anmeldung, "_fragen", _fragen)
    anmeldung._cache.clear()
    auth.set_turn_auth_block(None)
    yield
    anmeldung._cache.clear()
    auth.set_turn_auth_block(None)


_ANTWORT: dict[str, bool] = {}


async def _fragen() -> anmeldung.Befund:
    person = _ANTWORT["person"]
    return anmeldung.Befund(person=person, kennung="p:x" if person else "")


def _zug(block: str, person: bool) -> None:
    async def lauf() -> None:
        auth.set_turn_auth_block(block)
        await anmeldung.bestaetige_anmeldung()

    _ANTWORT["person"] = person
    asyncio.run(lauf())


def _fp(block: str) -> str:
    return auth.fingerabdruck(block)


def test_volle_liste_verdraengt_statt_alles_zu_leeren():
    for i in range(6):
        _zug(f"wlo2.person-{i}", person=True)
    _zug("wlo2.person-6", person=True)
    assert len(anmeldung._cache) == 6
    assert _fp("wlo2.person-0") not in anmeldung._cache  # der älteste ging
    assert _fp("wlo2.person-6") in anmeldung._cache


def test_negative_eintraege_gehen_zuerst():
    for i in range(3):
        _zug(f"wlo2.person-{i}", person=True)
    for i in range(3):
        _zug(f"wlo2.falsch-{i}", person=False)
    _zug("wlo2.person-neu", person=True)
    # voll (6): ein negativer musste gehen, keine Person
    assert all(_fp(f"wlo2.person-{i}") in anmeldung._cache for i in range(3))
    assert _fp("wlo2.falsch-0") not in anmeldung._cache


def test_negative_haben_eine_eigene_obergrenze():
    _zug("wlo2.person-a", person=True)
    for i in range(10):
        _zug(f"wlo2.falsch-{i}", person=False)
    negativ = [e for e in anmeldung._cache.values() if not e[1].person]
    assert len(negativ) == 3
    assert _fp("wlo2.person-a") in anmeldung._cache
    assert _fp("wlo2.falsch-9") in anmeldung._cache


def test_ein_treffer_frischt_die_reihenfolge_auf():
    for i in range(6):
        _zug(f"wlo2.person-{i}", person=True)
    _zug("wlo2.person-0", person=True)  # Treffer aus dem Speicher
    _zug("wlo2.person-6", person=True)
    assert _fp("wlo2.person-0") in anmeldung._cache
    assert _fp("wlo2.person-1") not in anmeldung._cache


def test_ist_bestaetigte_person_liest_nur_den_speicher():
    assert anmeldung.ist_bestaetigte_person("wlo2.person-x") is False
    _zug("wlo2.person-x", person=True)
    assert anmeldung.ist_bestaetigte_person("wlo2.person-x") is True
    assert anmeldung.ist_bestaetigte_person(" wlo2.person-x ") is True
    _zug("wlo2.falsch-x", person=False)
    assert anmeldung.ist_bestaetigte_person("wlo2.falsch-x") is False
    assert anmeldung.ist_bestaetigte_person(None) is False
    assert anmeldung.ist_bestaetigte_person("wlo-anon.irgendwas") is False


def test_ist_bestaetigte_person_achtet_auf_den_verfall():
    anmeldung._cache[_fp("wlo2.alt")] = (time.monotonic() - 1,
                                         anmeldung.Befund(person=True, kennung="p:x"))
    assert anmeldung.ist_bestaetigte_person("wlo2.alt") is False


def test_wechsel_des_hauptservers_leert_den_speicher(monkeypatch):
    """Review 10.12. (Befund 1): eine Bestätigung von Server A gilt nie bei Server B — sonst
    hielte der Speicher die Person bis zu POSITIV_S (mit Gnadenfrist bis AUTH_GRACE_S) für
    angemeldet, ohne dass B je gefragt wurde."""
    adresse = {"jetzt": "https://a.example/mcp"}
    monkeypatch.setattr(anmeldung, "hauptserver_adresse", lambda: adresse["jetzt"])
    anmeldung._server = None
    _zug("wlo2.person-w", person=True)
    assert anmeldung.ist_bestaetigte_person("wlo2.person-w") is True
    anmeldung._pause["*"] = time.monotonic() + 60

    adresse["jetzt"] = "https://b.example/mcp"
    assert anmeldung.ist_bestaetigte_person("wlo2.person-w") is False
    assert anmeldung._pause == {}

    _zug("wlo2.person-w", person=False)  # B wird gefragt und sagt: keine Person
    assert anmeldung.ist_bestaetigte_person("wlo2.person-w") is False


def test_gnadenfrist_traegt_nicht_ueber_den_wechsel(monkeypatch):
    adresse = {"jetzt": "https://a.example/mcp"}
    monkeypatch.setattr(anmeldung, "hauptserver_adresse", lambda: adresse["jetzt"])
    anmeldung._server = None
    _zug("wlo2.person-g", person=True)
    # Eintrag abgelaufen, Gnadenfrist liefe noch — aber der Server wechselt
    fp = _fp("wlo2.person-g")
    anmeldung._cache[fp] = (time.monotonic() - 1, anmeldung._cache[fp][1])
    adresse["jetzt"] = "https://b.example/mcp"

    async def unklar() -> anmeldung.Befund:
        return anmeldung.Befund(person=False, unklar=True)

    monkeypatch.setattr(anmeldung, "_fragen", unklar)

    async def lauf() -> anmeldung.Befund:
        auth.set_turn_auth_block("wlo2.person-g")
        return await anmeldung.bestaetige_anmeldung()

    assert asyncio.run(lauf()).person is False


def test_antwort_des_alten_servers_wird_nicht_gemerkt(monkeypatch):
    adresse = {"jetzt": "https://a.example/mcp"}
    monkeypatch.setattr(anmeldung, "hauptserver_adresse", lambda: adresse["jetzt"])
    anmeldung._server = None

    async def person_und_wechsel() -> anmeldung.Befund:
        adresse["jetzt"] = "https://b.example/mcp"  # Wechsel, während A antwortet
        return anmeldung.Befund(person=True, kennung="p:x")

    monkeypatch.setattr(anmeldung, "_fragen", person_und_wechsel)

    async def lauf() -> anmeldung.Befund:
        auth.set_turn_auth_block("wlo2.person-r")
        return await anmeldung.bestaetige_anmeldung()

    assert asyncio.run(lauf()).person is False
    assert anmeldung.ist_bestaetigte_person("wlo2.person-r") is False


def test_ein_wechsel_mitten_im_zug_hebt_die_bestaetigung_auf(monkeypatch):
    """Zweites Review 10.12.: die Bestätigung galt für den ganzen Zug — wechselte der Hauptserver
    während einer Agent-Schleife, gingen Schreibwerkzeuge mit „Person“ an den neuen Server."""
    adresse = {"jetzt": "https://a.example/mcp"}
    monkeypatch.setattr(anmeldung, "hauptserver_adresse", lambda: adresse["jetzt"])
    monkeypatch.setattr(auth, "_hauptserver_adresse", lambda: adresse["jetzt"])
    _ANTWORT["person"] = True

    async def lauf() -> tuple[bool, bool]:
        auth.set_turn_auth_block("wlo2.person-z")
        await anmeldung.bestaetige_anmeldung()
        vorher = auth.has_personal_auth()
        adresse["jetzt"] = "https://b.example/mcp"
        return vorher, auth.has_personal_auth()

    assert asyncio.run(lauf()) == (True, False)
