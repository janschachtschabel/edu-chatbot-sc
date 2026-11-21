"""Abschluss-Review S1, Befund B-4 — das Merken der Schnellantworten gegen das ECHTE Postgres.

Was eine Attrappe nicht zeigt: dass ``festhalten`` den Stand der Datenbank liest (nicht den des
Zugs), nur den einen Schlüssel ergänzt und die Zeilensperre des Lesens wieder löst — auch wenn
nichts zu schreiben ist. Übersprungen, wenn das Compose-Postgres nicht läuft.
"""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import text

from boerdi.api.schemas import ChatResponse
from boerdi.services import schnellantwort_merker as qr_merker
from tests import pg_utils

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON),
]

_DB = "boerdi_abschluss_schnellantworten_test"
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


def _antwort(inhalt: str, chips: list[str]) -> ChatResponse:
    return ChatResponse(session_id=_SID, content=inhalt, quick_replies=chips)


def test_b4_festhalten_schreibt_nur_den_einen_schluessel_in_den_stand_der_datenbank(test_db):
    from boerdi.services.db_sessions import (
        get_or_create_session,
        sitzung_entities,
        update_session,
    )

    async def ablauf(session, factory):
        await get_or_create_session(session, _SID)
        await update_session(session, _SID, entities={
            "thema": "Optik", "_pending_write": {"tool": "wlo_create_content"}})
        # der Zug hat die Abnahme nur im Speicher verworfen (Hintergrund-Zug)
        zustand = {"early_response": _antwort("Hallo!", ["Ja, bitte", "__action__|x|y|{}"]),
                   "session_state": {"entities": {"thema": "Optik"}}}

        await qr_merker.festhalten(session, _SID, zustand)

        async with factory() as andere:      # eine zweite Verbindung: sieht sie es, ist es fest
            return await sitzung_entities(andere, _SID)

    entities = _run(ablauf)

    assert entities["thema"] == "Optik"
    # Folgerunde zum Bestätigungs-Review (Befund 1): an der offenen Abnahme steht jetzt, was seit
    # ihrer Vorschau als Text-Chip gezeigt wurde (ein Abdruck) — sonst ist sie unverändert
    abnahme = entities["_pending_write"]
    assert abnahme["tool"] == "wlo_create_content"
    assert set(abnahme) == {"tool", qr_merker.AN_ABNAHME}
    assert len(abnahme[qr_merker.AN_ABNAHME]) == 1
    assert qr_merker.war_schnellantwort(entities, "Ja, bitte") is True
    assert len(entities[qr_merker.SCHLUESSEL]) == 1


def test_b4_festhalten_haelt_keine_zeilensperre_wenn_nichts_zu_schreiben_ist(test_db):
    from boerdi.services.db_sessions import (
        get_or_create_session,
        sitzung_entities,
        update_session,
    )

    async def ablauf(session, factory):
        await get_or_create_session(session, _SID)
        await update_session(session, _SID, entities={"thema": "Optik"})
        # Im Zug steht noch etwas Gemerktes, in der Datenbank nicht (mehr): gelesen wird mit
        # Zeilensperre, zu schreiben ist nichts.
        zustand = {"response": _antwort("Text ohne Chips", []),
                   "session_state": {"entities": {qr_merker.SCHLUESSEL: [["abc"]]}}}
        await qr_merker.festhalten(session, _SID, zustand)
        async with factory() as andere:
            # hielte ``session`` die Zeile noch gesperrt, scheiterte dieses Schreiben an der Frist
            await andere.execute(text("SET lock_timeout = '2s'"))
            await update_session(andere, _SID, entities={"frei": True})
            return await sitzung_entities(andere, _SID)

    assert _run(ablauf) == {"frei": True}
