"""Bestätigungs-Review, Befund 6 — das Merken der Schnellantworten gegen das ECHTE Postgres.

Was eine Attrappe nicht zeigt: hält eine andere Verbindung die Zeile der Sitzung gesperrt, wartet
``festhalten`` nur kurz (nicht die Frist der Verbindung), wirft nicht, und die Sitzung des Zugs
ist danach benutzbar — keine gescheiterte Transaktion, die kurze Sperrfrist gilt nicht weiter.
Übersprungen, wenn das Compose-Postgres nicht läuft.
"""

from __future__ import annotations

import asyncio
import time

import pytest
from sqlalchemy import text

from boerdi.api.schemas import ChatResponse
from boerdi.services import schnellantwort_merker as qr_merker
from tests import pg_utils

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON),
]

_DB = "boerdi_bestaetigung_schnellantworten_test"
_SID = "bb-0123456789abcdef0123456789abcdef"


@pytest.fixture(scope="module")
def test_db():
    pg_utils.create_migrated_db(_DB)
    yield _DB
    pg_utils.drop_db(_DB)


def _run(fn):
    from boerdi.db.session import make_engine, make_session_factory
    from boerdi.settings import Settings

    async def scenario():
        engine = make_engine(Settings(_env_file=None,
                                      database_url=pg_utils.sqlalchemy_url(_DB)))
        try:
            factory = make_session_factory(engine)
            async with factory() as session:
                await session.execute(text("TRUNCATE sessions RESTART IDENTITY CASCADE"))
                await session.commit()
                return await fn(session, factory)
        finally:
            await engine.dispose()

    return asyncio.run(scenario())


def test_f6_eine_fremde_zeilensperre_haelt_die_antwort_nur_kurz_auf(test_db):
    from boerdi.services.db_sessions import (
        get_or_create_session,
        sitzung_entities,
        update_session,
    )

    async def ablauf(session, factory):
        await get_or_create_session(session, _SID)
        await update_session(session, _SID, entities={"thema": "Optik"})
        vorgabe = (await session.execute(text("SHOW lock_timeout"))).scalar_one()
        await session.commit()
        zustand = {"response": ChatResponse(session_id=_SID, content="Soll ich suchen?",
                                            quick_replies=["Ja, bitte"]),
                   "session_state": {"entities": {"thema": "Optik"}}}
        async with factory() as andere:
            # eine andere Verbindung hält die Zeile (etwa ein Lesen-Ändern-Schreiben der UI)
            await andere.execute(text("SELECT 1 FROM sessions WHERE session_id = :sid FOR UPDATE"),
                                 {"sid": _SID})
            beginn = time.monotonic()
            await qr_merker.festhalten(session, _SID, zustand)           # wirft nicht
            dauer = time.monotonic() - beginn
            await andere.rollback()
        # die Sitzung des Zugs ist benutzbar — und wartet wieder mit der Frist der Verbindung
        danach = await sitzung_entities(session, _SID)
        frist = (await session.execute(text("SHOW lock_timeout"))).scalar_one()
        await session.commit()
        # ohne die fremde Sperre gelingt das Merken wie gewohnt
        await qr_merker.festhalten(session, _SID, zustand)
        async with factory() as dritte:
            gemerkt = await sitzung_entities(dritte, _SID)
        return dauer, danach, (vorgabe, frist), gemerkt

    dauer, danach, (vorgabe, frist), gemerkt = _run(ablauf)

    assert 1.5 < dauer < 10, f"die kurze Frist, nicht die der Verbindung ({dauer:.1f} s)"
    assert danach == {"thema": "Optik"}, "nichts gemerkt, nichts beschädigt"
    assert frist == vorgabe != "2s", "die kurze Frist galt nur für die eine Transaktion"
    assert qr_merker.war_schnellantwort(gemerkt, "Ja, bitte") is True
