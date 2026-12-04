"""Paket 18C/D (3.5): Auswertung und Golden-Läufe brauchen den Debug-Block.

Ab Phase 4 bekommt ihn nur, wer intern fragt (Studio-Proxy oder Studio-Schlüssel). Ohne ihn
zählten Runner und Golden-Lauf still nichts — kein Muster, keine Werkzeuge, keine Spur (Plan
R3). Deshalb: der Golden-Lauf schickt den Schlüssel an die eigene Anlage, wie der Runner seit
Review-Runde 3; und der Runner warnt, wenn eine Antwort ohne Debug-Block kommt.
"""

from __future__ import annotations

import asyncio
import importlib.util
import logging
from pathlib import Path

import pytest

from boerdi.services.eval import runner

_EVALS = Path(__file__).resolve().parents[2] / "evals"
_spec = importlib.util.spec_from_file_location("run_golden", _EVALS / "run_golden.py")
rg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rg)


class _Antwort:
    def __init__(self, daten: dict) -> None:
        self._daten = daten

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._daten


def _client_mit(daten: dict):
    class _Client:
        def __init__(self, *_a, **_k) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_a) -> None:
            return None

        async def post(self, *_a, **_k):
            return _Antwort(daten)

    return _Client


def test_der_runner_warnt_einmal_wenn_der_debug_block_fehlt(monkeypatch, caplog):
    runner._warne_ohne_diagnose.cache_clear()
    monkeypatch.setattr(runner.httpx, "AsyncClient", _client_mit({"content": "x"}))
    url = "https://fremd.example.org/api/chat"
    with caplog.at_level(logging.WARNING, logger=runner.logger.name):
        asyncio.run(runner._post_chat(url, "a"))
        asyncio.run(runner._post_chat(url, "b"))
    warnungen = [r for r in caplog.records if "Debug-Block" in r.getMessage()]
    assert len(warnungen) == 1


def test_mit_debug_block_keine_warnung(monkeypatch, caplog):
    runner._warne_ohne_diagnose.cache_clear()
    monkeypatch.setattr(runner.httpx, "AsyncClient",
                        _client_mit({"content": "x", "debug": {"pattern": "M04"}}))
    with caplog.at_level(logging.WARNING, logger=runner.logger.name):
        asyncio.run(runner._post_chat("http://127.0.0.1:8100/api/chat", "a"))
    assert not [r for r in caplog.records if "Debug-Block" in r.getMessage()]


@pytest.mark.parametrize("url,erwartet", [
    ("http://127.0.0.1:8100/api/chat", {"X-Studio-Key": "geheim", "X-Boerdi-Automatisch": "1"}),
    ("http://localhost:8000/api/chat", {"X-Studio-Key": "geheim", "X-Boerdi-Automatisch": "1"}),
    ("https://chat.example.org/api/chat", {"X-Boerdi-Automatisch": "1"}),
])
def test_golden_schickt_den_schluessel_nur_an_die_eigene_anlage(monkeypatch, url, erwartet):
    monkeypatch.setenv("STUDIO_API_KEY", "geheim")
    assert rg.mit_studio_schluessel({}, url) == erwartet


def test_golden_laesst_einen_ausdruecklichen_schluessel_stehen(monkeypatch):
    monkeypatch.setenv("STUDIO_API_KEY", "geheim")
    koepfe = {"x-studio-key": "eigener"}
    assert rg.mit_studio_schluessel(koepfe, "http://127.0.0.1/api/chat") == {
        **koepfe, "X-Boerdi-Automatisch": "1"}


def test_golden_ohne_schluessel_bleibt_ohne(monkeypatch):
    monkeypatch.delenv("STUDIO_API_KEY", raising=False)
    assert rg.mit_studio_schluessel({}, "http://127.0.0.1/api/chat") == {
        "X-Boerdi-Automatisch": "1"}


def test_golden_schickt_keinen_platzhalter(monkeypatch):
    # Review Phase 3: wie der Runner (``settings.studio_schluessel``) — ``CHANGE_ME`` zählt
    # als nicht gesetzt.
    monkeypatch.setenv("STUDIO_API_KEY", "CHANGE_ME_long_random")
    assert rg.mit_studio_schluessel({}, "http://127.0.0.1/api/chat") == {
        "X-Boerdi-Automatisch": "1"}


# ── Review 7: die Marke „automatisiert“ ──────────────────────────────────────────
def test_r7_run_golden_bleibt_ohne_boerdi_importierbar():
    """MAJOR-1: die Datei läuft auch außerhalb des Backends."""
    import ast

    baum = ast.parse((_EVALS / "run_golden.py").read_text(encoding="utf-8"))
    module = {n.module for n in ast.walk(baum) if isinstance(n, ast.ImportFrom) and n.module}
    module |= {a.name for n in ast.walk(baum) if isinstance(n, ast.Import) for a in n.names}
    assert not any(m.split(".")[0] == "boerdi" for m in module)


def test_r8_run_golden_marke_an_jede_adresse_schluessel_nur_loopback(monkeypatch):
    """Review 8, MINOR-1 / NIT-1: die Marke auch an fremde Adressen, ein vorhandener Eintrag in
    anderer Schreibweise wird ersetzt; der Schlüssel bleibt loopback-only."""
    monkeypatch.setenv("STUDIO_API_KEY", "geheim")
    assert rg.mit_studio_schluessel({"x-boerdi-automatisch": "0", "A": "b"},
                                    "https://chat.example.org/api/chat") == {
        "A": "b", "X-Boerdi-Automatisch": "1"}


@pytest.mark.parametrize("schluessel,erwartet", [
    ("s" * 40, {"X-Boerdi-Automatisch": "1", "X-Studio-Key": "s" * 40}),
    ("", {"X-Boerdi-Automatisch": "1"}),
])
def test_r7_runner_schickt_die_marke_an_die_eigene_anlage_immer(monkeypatch, schluessel, erwartet):
    """MINOR-1: die Marke immer (Review 8: an jede Adresse), den Schlüssel nur, wenn gesetzt —
    nie an fremde Hosts."""
    monkeypatch.setattr(runner, "studio_schluessel", lambda: schluessel)
    assert runner._interne_koepfe("http://127.0.0.1:8000/api/chat") == erwartet
    assert runner._interne_koepfe("https://fremd.example/api/chat") == {"X-Boerdi-Automatisch": "1"}


def test_r7_golden_lauf_sendet_marke_und_schluessel_nur_an_die_eigene_anlage(monkeypatch):
    """MAJOR-1: der Golden-Lauf im Backend nimmt die Kopfzeilen des generativen Laufs."""
    from boerdi.services.eval import golden_run

    monkeypatch.setattr(runner, "studio_schluessel", lambda: "s" * 40)
    for url, erwartet in (
            ("http://127.0.0.1:8000/api/chat",
             {"X-Boerdi-Automatisch": "1", "X-Studio-Key": "s" * 40, "X-Boerdi-Engine": "agent"}),
            ("https://fremd.example/api/chat",
             {"X-Boerdi-Automatisch": "1", "X-Boerdi-Engine": "agent"})):
        monkeypatch.setattr(golden_run, "_chat_url", lambda u=url: u)
        koepfe = golden_run._kopfzeilen("agent")
        assert koepfe == erwartet
