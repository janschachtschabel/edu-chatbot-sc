"""Vorschau-Formen des core (edu-sharing-mcp) — Schlüssel finden, nie zeigen (Plan 2026-12-17).

Der core schickt KEIN ``structuredContent.confirm`` wie wlo-1.8, sondern
(a) den Schlüssel nur im Text (``… mit confirmToken: X wiederholen``) oder
(b) zusätzlich auf oberster Ebene des strukturierten Teils (``{confirmToken, expiresAt, …}``,
    ``update_contents``/``attach_fulltexts``/``add_to_collections``),
und „nichts zu tun“ als ``{confirm: null, unchanged: true}``.

Fixture: ``fixtures/mcp_core/vorschau_formen.json`` (nachgebaut aus dem Code, Schlüssel ersetzt).
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from boerdi.services.agent_write import WriteGate
from boerdi.services.mcp import client
from tests.test_mcp_client import (  # noqa: F401 — Fixture
    _wire_tool_url,
    _wire_transport,
    mcp_state,
)

_FORMEN = json.loads((Path(__file__).parent / "fixtures" / "mcp_core" / "vorschau_formen.json")
                     .read_text(encoding="utf-8"))


def _abnahme(monkeypatch, form: str, werkzeug: str):
    _wire_tool_url(monkeypatch)
    _wire_transport(monkeypatch, [{"result": _FORMEN[form]["result"]}])
    args = {"nodeIds": ["n1"]}

    async def szenario():
        client.reset_prepared_writes()
        antwort = await client.call_mcp_tool_antwort(werkzeug, args)
        tor = WriteGate("propose")
        text = tor.observe(werkzeug, args, antwort.text)
        return antwort, text, tor.offene_abnahme()

    return asyncio.run(szenario())


def test_nur_im_text_der_schluessel_wird_gefunden(mcp_state, monkeypatch):  # noqa: F811
    _antwort, text, offen = _abnahme(monkeypatch, "nur_text", "wlo_remove_from_collections")
    assert offen is not None and offen[0]["token"] == "TextSchluessel-0123456789ab"
    assert "TextSchluessel" not in text and "TextSchluessel" not in offen[1]


def test_oben_im_strukturierten_teil_der_schluessel_wird_gefunden(mcp_state, monkeypatch):  # noqa: F811
    """Vorher: ``confirm`` fehlte → Schlüssel ``""`` → kein Text-Rückfall → keine Abnahme."""
    antwort, text, offen = _abnahme(monkeypatch, "oben_im_strukturierten_teil",
                                    "wlo_update_contents")
    assert offen is not None and offen[0]["token"] == "ObenSchluessel-0123456789ab"
    assert "ObenSchluessel" not in text and "ObenSchluessel" not in offen[1]
    # Der strukturierte Teil reist weiter (Ablauf, Ergebnis) — ohne den Schlüssel.
    assert "ObenSchluessel" not in json.dumps(antwort.strukturiert)
    assert antwort.strukturiert["plan"] == [{"nodeId": "n1", "title": "Bruchrechnen"}]


def test_nichts_zu_tun_ergibt_keine_abnahme(mcp_state, monkeypatch):  # noqa: F811
    _antwort, _text, offen = _abnahme(monkeypatch, "nichts_zu_tun", "wlo_update_contents")
    assert offen is None
