"""Session, message and memory persistence (Postgres, SQLAlchemy-async).

pg-**REWRITE** of ALT ``app/services/db_sessions.py`` (213 Z.). The function
names and the dict shapes callers see are ALT-identical; the storage layer is
rewritten for Postgres and a request-scoped ``AsyncSession`` (spec rule 3/4: no
module-global engine, DB access stays in the service layer). The already-built
``assess`` node injects ``get_memory`` here as its ``memory_fetch`` seam.

Deviations from ALT, each forced by the SQLite→Postgres move:

* ``session: AsyncSession`` is injected as the first argument.
* ``messages.cards``/``debug`` are native ``jsonb`` — stored and read back as
  list/dict, never ``json.dumps``-ed. ALT's corrupt-JSON degrade in
  ``get_messages`` is dropped: Postgres cannot hold invalid JSON, so there is
  nothing to degrade.
* ``get_or_create_session`` returns ``entities``/``signal_history``/``tour_state``
  already parsed (dict/list) and the timestamps as ``datetime`` — ALT returned
  the raw sqlite TEXT. The R4 turn-setup consumes this parsed shape.
* ``save_memory`` upserts via ``ON CONFLICT (session_id, key, memory_type)`` —
  exactly the UNIQUE constraint ALT added in its A3 migration so its
  ``INSERT OR REPLACE`` could finally replace instead of duplicate.
* ``get_or_create_session`` idempotency via ``ON CONFLICT (session_id) DO
  NOTHING`` + re-select — ALT's ``INSERT OR IGNORE`` TOCTOU fix, same result on
  a concurrent first request.
"""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import Text, delete, func, literal, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from boerdi.db.models import (
    ChatMessage,
    ChatSession,
    MemoryItem,
    QualityLog,
    SafetyLog,
)
from boerdi.domain.history_window import KUERZUNGS_HINWEIS
from boerdi.obs import trace_id
from boerdi.services.config_loader import load_privacy_config
from boerdi.services.config_loader.safety import melde_datenschutz_unlesbar
from boerdi.services.zugakte import SCHLUESSEL as ZUGAKTE
from boerdi.services.zugakte import mit_zugakte

logger = logging.getLogger(__name__)

#: Paket 19 (Audit M-6): so viele Zeichen einer Nachricht der PERSON landen höchstens in
#: ``messages`` — der Rest wird mit :data:`KUERZUNGS_HINWEIS` markiert. Der Prompt-Weg bleibt
#: ohne Deckel (Entscheid 2026-08-18). Bot-Antworten bleiben ganz (Review, Punkt 8): der
#: Volltext eines Dokuments (M17, ``content_text_action``) wird im Folgezug gebraucht, und die
#: Angriffsfläche ist der Rumpf der Anfrage.
MAX_GESPEICHERT = 20_000

#: Paket RB-3: Merker im Debug-Block einer Nutzernachricht — der Zug kam von der Gastseite
#: (``ChatRequest.from_host``). Der öffentliche Verlauf gibt ihn als ``ui.from_host`` zurück.
VOM_GASTGEBER_KEY = "_vom_gastgeber"
#: Paket AS-Ua (U-7): Merker im Debug-Block einer Bot-Nachricht — ein fester Text des Ablaufs.
FESTER_TEXT_KEY = "_fester_text"


def nutzer_debug(from_host: bool, **mehr: Any) -> dict[str, Any] | None:
    """Der Debug-Block einer Nutzernachricht: gesetzte Einträge aus ``mehr`` und der Merker der
    Gastseite — ``None``, wenn nichts davon da ist."""
    debug = {k: v for k, v in mehr.items() if v}
    if from_host:
        debug[VOM_GASTGEBER_KEY] = True
    return debug or None


def _gekappt(inhalt: str) -> str:
    if not isinstance(inhalt, str) or len(inhalt) <= MAX_GESPEICHERT:
        return inhalt
    return inhalt[:MAX_GESPEICHERT] + KUERZUNGS_HINWEIS


def _session_to_dict(obj: ChatSession) -> dict[str, Any]:
    """All session columns as a plain dict (JSONB parsed, timestamps native)."""
    return {
        "session_id": obj.session_id,
        "persona_id": obj.persona_id,
        "state_id": obj.state_id,
        "entities": obj.entities,
        "signal_history": obj.signal_history,
        "turn_count": obj.turn_count,
        "tour_state": obj.tour_state,
        "created_at": obj.created_at,
        "updated_at": obj.updated_at,
    }


# ── Session helpers ─────────────────────────────────────────────

async def get_or_create_session(session: AsyncSession, session_id: str) -> dict[str, Any]:
    """Return the session row, creating it with schema defaults if absent.

    Hot path (existing session) is a single primary-key lookup. On a miss the
    insert is ``ON CONFLICT DO NOTHING`` so two concurrent first-requests for the
    same id both succeed — the loser is ignored, not an IntegrityError — and the
    re-select then returns the identical default row to both (ALT TOCTOU fix).
    """
    obj = await session.get(ChatSession, session_id)
    if obj is None:
        await session.execute(
            pg_insert(ChatSession)
            .values(session_id=session_id)
            .on_conflict_do_nothing(index_elements=["session_id"])
        )
        await session.commit()
        obj = await session.get(ChatSession, session_id)
    return _session_to_dict(obj)


async def sitzung_vorhanden(session: AsyncSession, session_id: str) -> bool:
    """Gibt es diese Sitzung? Ein Abruf über den Primärschlüssel, ohne sie anzulegen — für
    Endpunkte, die nur eine laufende Sitzung bedienen (U1-h, ``api/ui_themenbaum``)."""
    return await session.get(ChatSession, session_id) is not None


async def sitzung_entities(session: AsyncSession, session_id: str) -> dict[str, Any] | None:
    """Die ``entities`` einer laufenden Sitzung, ohne sie anzulegen — ``None``, wenn es sie nicht
    gibt (U3-2a, ``api/ui_dokumente``: die offene Frage des Auswahlfelds steht dort)."""
    obj = await session.get(ChatSession, session_id)
    if obj is None:
        return None
    return obj.entities if isinstance(obj.entities, dict) else {}


async def sitzung_entities_frisch(session: AsyncSession, session_id: str, *,
                                  sperr_frist_s: float | None = None) -> dict[str, Any] | None:
    """Wie :func:`sitzung_entities`, aber **aus der Datenbank** (``populate_existing``) und bis zum
    nächsten Commit gesperrt (``FOR UPDATE``) — für Lesen-Ändern-Schreiben neben einem Zug, der
    dieselben ``entities`` schreiben kann. Ohne beides lieferte eine noch gehaltene Instanz der
    Identity-Map den alten Stand (Review 2026-11-07, UI-Backend Befund 1).

    ``sperr_frist_s``: so lange höchstens auf die Zeilensperre warten, statt der Frist der
    Verbindung (``DB_LOCK_TIMEOUT_S``) — für nachrangiges Lesen, auf das eine Antwort wartet.
    Gilt nur für diese Transaktion (``set_config(…, true)``); danach wirft das Lesen. Mindestens
    1 ms: ``0`` hieße in Postgres „ohne Frist“."""
    if sperr_frist_s is not None:
        await session.execute(select(func.set_config(
            "lock_timeout", f"{max(1, int(sperr_frist_s * 1000))}ms", True)))
    obj = await session.get(ChatSession, session_id, populate_existing=True, with_for_update=True)
    if obj is None:
        return None
    return dict(obj.entities) if isinstance(obj.entities, dict) else {}


async def update_session(session: AsyncSession, session_id: str, **kwargs: Any) -> None:
    """Patch the given session columns and bump ``updated_at`` to now. A failure is
    rolled back before it is re-raised (:func:`_zurueckrollen`)."""
    try:
        await session.execute(
            update(ChatSession)
            .where(ChatSession.session_id == session_id)
            .values(**kwargs, updated_at=func.now())
        )
        await session.commit()
    except Exception:
        await _zurueckrollen(session)
        raise


async def vorschau_markieren(session: AsyncSession, session_id: str) -> None:
    """Plan 2026-11-10, TB-E2: die Sitzung stammt aus der Widget-Vorschau des Studios — die Spalte
    ``vorschau`` (Migration 0022) bleibt, auch wenn die Aufbewahrung ``entities`` leert."""
    await update_session(session, session_id, vorschau=True)


async def _zurueckrollen(session: AsyncSession) -> None:
    """Nach einem gescheiterten Schreiben zurückrollen — sonst bleibt die geteilte
    Sitzung in „needs rollback“, und jeder weitere Zugriff im selben Zug scheitert
    (Paket 10, Audit 2026-10-10 M-1: die Aufrufer schlucken den Fehler, danach gingen
    Kostenbuchung und Verlaufszeilen still verloren). Dieselbe Regel wie in
    :func:`finalize_message`."""
    try:
        await session.rollback()
    except Exception:  # noqa: BLE001 — der ursprüngliche Fehler zählt
        logger.debug("rollback after a failed write failed too", exc_info=True)


# ── Message helpers ────────────────────────────────────────────

def messages_enabled() -> bool:
    """``privacy-config.logging.messages``. A failing lookup stores nothing (Paket 18E,
    F1: fail-closed — an explicit "off" must never fail on a broken config; until then
    NEU kept ALT's "loader failure → default to logging"). Same in the memory gate
    (``api/sessions.py``) and the quality log (``turn_quality``)."""
    try:
        return load_privacy_config().get("messages", True)
    except Exception as fehler:  # noqa: BLE001 — any failure: do not store
        melde_datenschutz_unlesbar("messages", fehler)
        return False


async def save_message(
    session: AsyncSession,
    session_id: str,
    role: str,
    content: str,
    cards: list | None = None,
    debug: dict | None = None,
) -> int | None:
    """Append one chat message. ``cards``/``debug`` land as native JSONB.

    Returns the new row's id so a caller can complete the row afterwards with
    ``finalize_message`` — see the F-6 note there.

    Honors ``01-base/privacy-config``: with ``logging.messages: false`` nothing
    is stored, for every role, and the result is ``None`` (ALT
    ``chat_session_utils.save_message``). The session row, memory and the
    quality/safety logs are not affected — they have gates of their own. The
    gate sits here rather than at the callers because every message write in
    the app goes through this function; one caller that forgot it would store
    text the switch forbids.
    """
    if not messages_enabled():
        return None
    obj = ChatMessage(
        session_id=session_id,
        role=role,
        content=_gekappt(content) if role == "user" else content,  # Paket 19, M-6
        cards=cards or [],
        # Paket 18C/D: Trace-ID und Zugakte aus dem Kontext — kein Aufrufer reicht sie durch,
        # auch die früh endenden Züge und die Fehlerblase nicht.
        debug=mit_zugakte(debug) if role == "assistant" else (debug or {}),
        trace_id=trace_id.fuer_db(),
    )
    session.add(obj)
    try:
        await session.commit()
    except Exception:
        await _zurueckrollen(session)
        raise
    return obj.id


async def antwort_abgewiesen_merken(session: AsyncSession, session_id: str, block_id: str) -> None:
    """Review 25.12.2026: der Zug der jüngsten Nutzernachricht wurde abgewiesen — ihre
    Modul-Antwort auf ``block_id`` galt nie (``ui_module.antwort.ABGEWIESEN``). Ohne eine solche
    Antwort (getippt, Verlauf abgeschaltet) geschieht nichts. Der Aufrufer schreibt fest."""
    from boerdi.ui_module.antwort import ABGEWIESEN
    from boerdi.ui_module.antwort import DEBUG_KEY as UI_ANTWORT_KEY

    obj = (await session.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session_id, ChatMessage.role == "user")
        .order_by(ChatMessage.id.desc()).limit(1))).scalar_one_or_none()
    roh = (obj.debug or {}).get(UI_ANTWORT_KEY) if obj is not None else None
    if isinstance(roh, dict) and roh.get("block_id") == block_id:
        # ein neues Dict: Änderungen innerhalb von JSONB sieht SQLAlchemy nicht
        obj.debug = {**obj.debug, UI_ANTWORT_KEY: {**roh, ABGEWIESEN: True}}


async def an_letzte_antwort_anhaengen(session: AsyncSession, session_id: str, text: str,
                                      debug: dict) -> bool:
    """Paket R2-f: ``text`` an die jüngste Assistenten-Nachricht der Sitzung hängen, ihre UI-Blöcke
    (``ui_bloecke.DEBUG_KEY``) dazu — live ist es EINE Blase (das „ja“ einer Freigabe: Einlösen
    und Fortgang des Laufs). Die Sitzungssperre hält andere Züge fern. ``False``: nichts zum
    Anhängen (oder Verlauf aus) — dann speichert der Aufrufer selbst."""
    from boerdi.domain.ui_bloecke import DEBUG_KEY

    if not messages_enabled():
        return False
    # Review R2, Befund 3: nur eine Antwort DIESES Zugs (Trace-ID) — fehlte die des Einlösens
    # (Speichern gescheitert), hinge der Text sonst an der Vorschau des vorigen Zugs
    bedingungen = [ChatMessage.session_id == session_id, ChatMessage.role == "assistant"]
    if (zug := trace_id.fuer_db()) is not None:
        bedingungen.append(ChatMessage.trace_id == zug)
    zeile = (await session.execute(
        select(ChatMessage).where(*bedingungen)
        .order_by(ChatMessage.id.desc()).limit(1))).scalar_one_or_none()
    if zeile is None:
        return False
    alt = dict(zeile.debug or {})
    bloecke = [*(alt.get(DEBUG_KEY) or []), *(debug.get(DEBUG_KEY) or [])]
    if bloecke:
        alt[DEBUG_KEY] = bloecke
    if not debug.get(FESTER_TEXT_KEY):
        # ein nicht fester Teil (KI) — dann ist es nicht mehr nur fester Text (NIT 9: zwei feste
        # Teile bleiben ohne KI-Etikett)
        alt.pop(FESTER_TEXT_KEY, None)
    zeile.content = "\n\n".join(t for t in (zeile.content, text) if t)
    # Review R2, Befund 4: die Zugakte mit allem, was der Lauf danach tat
    zeile.debug = mit_zugakte(alt)
    try:
        await session.commit()
    except Exception:
        await _zurueckrollen(session)
        raise
    return True


async def finalize_message(
    session: AsyncSession, message_id: int, *, cards: list, debug: dict
) -> bool:
    """Overwrite ``cards``/``debug`` of an already-saved message. Returns whether
    the update went through.

    Why a second write instead of saving once at the end (audit 2026-08-12, F-6):
    the assistant message is stored before the card group-trim and before the M16
    resolver runs, and that resolver is not wrapped in a ``try/except``. Saving
    only afterwards would mean an M16 failure loses the WHOLE turn, which is
    worse than the display mismatch it fixes. So the first write keeps the turn
    safe and this one aligns what ``GET /messages`` replays on restore.

    Never raises: the message is already on disk. A failed completion may cost
    the restore view, never the turn — and it leaves the shared session usable
    (F-1).
    """
    try:
        await session.execute(
            update(ChatMessage)
            .where(ChatMessage.id == message_id)
            # Ersetzt den Diagnoseteil ganz — die Zugakte also wieder dazu (mit allem, was
            # nach dem ersten Schreiben noch eingetragen wurde).
            .values(cards=cards, debug=mit_zugakte(debug))
        )
        await session.commit()
        return True
    except Exception:
        logger.warning(
            "message %s could not be finalized; the restore view keeps the "
            "pre-trim state", message_id, exc_info=True,
        )
        try:
            await session.rollback()
        except Exception:
            logger.debug("finalize: rollback failed too", exc_info=True)
        return False


#: Höchstens so viele Züge liefert die Suche nach Fehlernummer (Paket 18C/D).
MAX_ZUG_TREFFER = 20
#: Ab so vielen Zeichen sucht sie per Präfix, darunter genau.
MIN_PRAEFIX = 8


async def zuege_mit_nummer(session: AsyncSession, praefix: str) -> list[dict[str, Any]]:
    """Die Züge, deren Trace-ID mit ``praefix`` beginnt — die Fehlernummer führt so zum Zug
    (Paket 18C/D). Neueste zuerst, höchstens :data:`MAX_ZUG_TREFFER`.

    Ein Zug zählt einmal, obwohl Frage und Antwort dieselbe ID tragen: der Treffer zeigt auf
    seine letzte Nachricht — die Antwort, oder die Frage, wenn keine gespeichert wurde.
    ``autoescape``: ``_`` gehört zum Zeichenvorrat der Trace-ID und ist kein Platzhalter. Den
    Präfix-Vergleich trägt der Index ``ix_messages_trace_id`` (``text_pattern_ops``, 0016).
    Unter :data:`MIN_PRAEFIX` Zeichen genau: eine kurze Client-Trace-ID ist ganz die Nummer.
    """
    passt = (ChatMessage.trace_id.startswith(praefix, autoescape=True)
             if len(praefix) >= MIN_PRAEFIX else ChatMessage.trace_id == praefix)
    letzte = (
        select(ChatMessage.id)
        .where(passt)
        .distinct(ChatMessage.session_id, ChatMessage.trace_id)
        .order_by(ChatMessage.session_id, ChatMessage.trace_id, ChatMessage.id.desc())
    )
    stmt = (
        select(ChatMessage.session_id, ChatMessage.id, ChatMessage.trace_id,
               ChatMessage.created_at)
        .where(ChatMessage.id.in_(letzte))
        .order_by(ChatMessage.id.desc())
        .limit(MAX_ZUG_TREFFER)
    )
    return [
        {"session_id": r.session_id, "message_id": r.id, "trace_id": r.trace_id,
         "created_at": r.created_at}
        for r in (await session.execute(stmt)).all()
    ]


async def last_message_id(session: AsyncSession, session_id: str) -> int | None:
    """Die höchste Nachrichten-ID einer Sitzung, ``None`` ohne Nachricht — nur die
    Kennung, über den Index ``messages(session_id, id)`` (Paket 9: der Handschlag
    las dafür die ganze letzte Nachricht samt Inhalt, Karten und Debug)."""
    stmt = select(func.max(ChatMessage.id)).where(ChatMessage.session_id == session_id)
    return (await session.execute(stmt)).scalar_one()


async def get_messages(
    session: AsyncSession, session_id: str, limit: int = 50, *, zugakte: bool = False,
) -> list[dict]:
    """Message history for a session, newest LAST, ``cards``/``debug`` parsed.

    The frontend needs ``cards`` to re-render bot answers on session restore; the
    Studio uses ``debug`` for per-turn pattern display. Selects newest-first with
    the LIMIT, then reverses — so the newest ``limit`` messages come back in
    chronological order (ALT semantics).

    ``zugakte`` (Paket 18C/D): only then does ``debug`` keep the turn record and each
    message carry its ``trace_id`` — diagnosis for the Studio (tool arguments, error texts,
    rewritten drafts; the trace id is where it reads the error number). Without it the
    database already drops the key (``debug - '_zugakte'``): the public history never
    carries it, and ``setup`` does not haul it along on every turn.
    """
    debug = (ChatMessage.debug if zugakte else
             ChatMessage.debug.op("-", return_type=ChatMessage.debug.type)(
                 literal(ZUGAKTE, Text)).label("debug"))
    spalten = [ChatMessage.id, ChatMessage.role, ChatMessage.content, ChatMessage.cards, debug,
               ChatMessage.created_at]
    if zugakte:
        spalten.append(ChatMessage.trace_id)
    stmt = (
        select(*spalten)
        .where(ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).all()
    return [
        {
            "id": r.id,
            "role": r.role,
            "content": r.content,
            "cards": r.cards if r.cards is not None else [],
            "debug": r.debug if r.debug is not None else {},
            "created_at": r.created_at,
            **({"trace_id": r.trace_id} if zugakte else {}),
        }
        for r in reversed(rows)
    ]


async def delete_messages_for_session(session: AsyncSession, session_id: str) -> int:
    """Delete only the chat messages for a session (session row + memory +
    quality/safety logs stay). Returns the number of rows removed."""
    res = await session.execute(
        delete(ChatMessage).where(ChatMessage.session_id == session_id)
    )
    await session.commit()
    return res.rowcount or 0


async def delete_session(session: AsyncSession, session_id: str) -> dict[str, int]:
    """Fully delete a session and every dependent row, counts per table.

    ``messages``/``memory`` would cascade via their FK, but ``safety_logs`` and
    ``quality_logs`` carry only a plain ``session_id`` column (no FK) — so every
    table is deleted explicitly, both to clear the log rows and to report an
    accurate per-table count. A missing session is a safe no-op (all counts 0).
    """
    counts: dict[str, int] = {}
    for model, name in (
        (ChatMessage, "messages"),
        (MemoryItem, "memory"),
        (QualityLog, "quality_logs"),
        (SafetyLog, "safety_logs"),
    ):
        res = await session.execute(delete(model).where(model.session_id == session_id))
        counts[name] = res.rowcount or 0
    # Paket V1: Vorgänge ohne Anmeldung gehören der Sitzung; die einer Person überdauern sie.
    from boerdi.services.vorgaenge import anonyme_der_sitzung_loeschen

    counts["vorgaenge"] = await anonyme_der_sitzung_loeschen(session, session_id)
    res = await session.execute(
        delete(ChatSession).where(ChatSession.session_id == session_id)
    )
    counts["sessions"] = res.rowcount or 0
    await session.commit()
    return counts


async def purge_all(
    session: AsyncSession,
    messages: bool = True,
    memory: bool = True,
    quality_logs: bool = True,
    safety_logs: bool = False,
    sessions: bool = False,
) -> dict[str, int]:
    """Wholesale-delete chat-related tables, one opt-in flag each.

    ``safety_logs`` and ``sessions`` default to False: safety logs are
    legally/operationally sensitive, and wiping ``sessions`` disconnects active
    users mid-conversation. ``sessions=True`` forces ``messages``+``memory`` (ALT
    A5): those are the session's FK children, so their counts must be reported
    alongside — and the cascade would remove them regardless.
    """
    if sessions:
        messages = True
        memory = True
    counts: dict[str, int] = {}
    if messages:
        counts["messages"] = (await session.execute(delete(ChatMessage))).rowcount or 0
    if memory:
        counts["memory"] = (await session.execute(delete(MemoryItem))).rowcount or 0
    if quality_logs:
        counts["quality_logs"] = (await session.execute(delete(QualityLog))).rowcount or 0
    if safety_logs:
        counts["safety_logs"] = (await session.execute(delete(SafetyLog))).rowcount or 0
    if sessions:
        # Paket V1 (Review, Befund 10): ohne Sitzungen keine anonymen Vorgänge.
        from boerdi.services.vorgaenge import alle_anonymen_loeschen

        counts["vorgaenge"] = await alle_anonymen_loeschen(session)
        counts["sessions"] = (await session.execute(delete(ChatSession))).rowcount or 0
    await session.commit()
    return counts


# ── Memory helpers ─────────────────────────────────────────────

async def save_memory(
    session: AsyncSession,
    session_id: str,
    key: str,
    value: str,
    memory_type: str = "short",
) -> None:
    """Upsert one memory item, keyed on ``(session_id, key, memory_type)``.

    A repeat write of the same triple replaces the value (and refreshes the
    stamp) instead of piling up rows — the behaviour ALT's UNIQUE index gave its
    ``INSERT OR REPLACE``. A different ``memory_type`` for the same key is a
    distinct row.
    """
    stmt = pg_insert(MemoryItem).values(
        session_id=session_id, key=key, value=value, memory_type=memory_type
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["session_id", "key", "memory_type"],
        set_={"value": stmt.excluded.value, "created_at": func.now()},
    )
    await session.execute(stmt)
    await session.commit()


async def get_memory(
    session: AsyncSession, session_id: str, memory_type: str | None = None
) -> list[dict]:
    """Memory items for a session as ``{key, value, memory_type}`` dicts,
    optionally filtered to one ``memory_type``.

    The ``assess`` node deliberately swallows a failure here and carries on with
    no memories. For that to stay harmless the session must remain usable: a
    failed statement leaves the transaction aborted, and every later write of the
    SAME turn would then fail too — the turn's state and the assistant reply
    would be lost to a transient read blip (audit 2026-08-12, F-1).

    A plain ``rollback()`` is right here, unlike in ``usage_store`` where a
    SAVEPOINT is used: this read holds no pending write of its own, and the
    services that ran before it commit their own work.
    """
    stmt = select(
        MemoryItem.key, MemoryItem.value, MemoryItem.memory_type
    ).where(MemoryItem.session_id == session_id)
    if memory_type:
        stmt = stmt.where(MemoryItem.memory_type == memory_type)
    try:
        rows = (await session.execute(stmt)).all()
    except Exception:
        await session.rollback()
        raise
    return [
        {"key": r.key, "value": r.value, "memory_type": r.memory_type} for r in rows
    ]
