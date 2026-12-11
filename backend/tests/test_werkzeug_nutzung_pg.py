"""Plan 2026-12-11 (W4): Werkzeug-Statistik aus dem Qualitätsprotokoll, gegen echte Postgres."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

import pytest

from tests import pg_utils

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON),
]

_DB = "boerdi_w4_werkzeuge"
_VON = datetime(2026, 3, 9, tzinfo=UTC)
_BIS = datetime(2026, 3, 12, 12, tzinfo=UTC)
_WANN = datetime(2026, 3, 10, 9, tzinfo=UTC)


@pytest.fixture(scope="module")
def db():
    pg_utils.create_migrated_db(_DB)
    yield pg_utils.sqlalchemy_url(_DB)
    pg_utils.drop_db(_DB)


def _ergebnis(tool: str, status: str, ms: int) -> dict:
    return {"tool": tool, "status": status, "item_count": 1, "error": "", "latency_ms": ms}


# (Sitzung, data)
_ZEILEN = [
    # Agent mit tools_used (ab W4): zweimal gesucht, eine Box, die Antwort
    ("bb-a", {"engine": "agent",
              "tools_used": ["search_wlo_content", "search_wlo_content", "ui_inhaltsrahmen",
                             "respond_to_user"],
              "tool_outcomes": [_ergebnis("search_wlo_content", "success", 100),
                                _ergebnis("search_wlo_content", "empty", 300)]}),
    # Muster von vor W4: nur tools_called, mit Zusatz und Pseudo-Namen
    ("bb-b", {"engine": "pattern",
              "tools_called": ["search_wlo_content (prefetch)", "error", "context_greeting"],
              "tool_outcomes": [_ergebnis("search_wlo_content (prefetch)", "error", 1000)]}),
    # Ohne Werkzeug
    ("bb-c", {"engine": "pattern", "tools_called": []}),
    # Testlauf: fällt mit scope=production weg
    ("eval-1", {"engine": "agent", "tools_used": ["wissen_suchen"]}),
]


def _lauf(db, **kwargs):
    async def wrapper():
        from sqlalchemy import text

        from boerdi.db.models import QualityLog
        from boerdi.db.session import make_engine, make_session_factory
        from boerdi.services.werkzeug_nutzung import werkzeugnutzung
        from boerdi.settings import Settings

        engine = make_engine(Settings(_env_file=None, database_url=db))
        try:
            factory = make_session_factory(engine)
            async with factory() as s:
                await s.execute(text("DELETE FROM quality_logs"))
                for sitzung, data in _ZEILEN:
                    s.add(QualityLog(session_id=sitzung, data=data, created_at=_WANN))
                await s.commit()
            async with factory() as s:
                return await werkzeugnutzung(s, _VON, _BIS, **kwargs)
        finally:
            await engine.dispose()
    return asyncio.run(wrapper())


def _zeile(antwort: dict, name: str) -> dict:
    return next(w for w in antwort["werkzeuge"] if w["name"] == name)


def test_aufrufe_und_zuege_je_werkzeug_alt_und_neu(db):
    antwort = _lauf(db)
    assert antwort["zuege"] == 4
    assert antwort["zuege_mit_werkzeug"] == 3
    suche = _zeile(antwort, "search_wlo_content")
    assert (suche["aufrufe"], suche["zuege"]) == (3, 2)
    assert _zeile(antwort, "ui_inhaltsrahmen")["aufrufe"] == 1
    namen = [w["name"] for w in antwort["werkzeuge"]]
    assert "error" not in namen and "context_greeting" not in namen
    # Häufigste zuerst
    assert namen[0] == "search_wlo_content"


def test_ergebnisse_und_mittlere_dauer(db):
    suche = _zeile(_lauf(db), "search_wlo_content")
    assert suche["ergebnisse"] == {"success": 1, "empty": 1, "error": 1}
    assert suche["dauer_ms_mittel"] == pytest.approx(466.67, abs=0.01)


def test_herkunft_und_maschine_filtern(db):
    nur_echt = _lauf(db, scope="production")
    assert "wissen_suchen" not in [w["name"] for w in nur_echt["werkzeuge"]]
    agent = _lauf(db, engine="agent")
    assert agent["zuege"] == 2
    assert _zeile(agent, "search_wlo_content")["aufrufe"] == 2


def test_respond_to_user_allein_macht_keinen_zug_mit_werkzeug(db):
    """Review W1–W5, MINOR 5: fast jeder Agent-Zug antwortet über ``respond_to_user`` — er steht in
    der Liste, zählt aber nicht als „Zug mit Werkzeug“."""
    _ZEILEN.append(("bb-d", {"engine": "agent", "tools_used": ["respond_to_user"]}))
    try:
        antwort = _lauf(db)
    finally:
        _ZEILEN.pop()
    assert antwort["zuege"] == 5
    assert antwort["zuege_mit_werkzeug"] == 3
    assert _zeile(antwort, "respond_to_user")["aufrufe"] == 2
