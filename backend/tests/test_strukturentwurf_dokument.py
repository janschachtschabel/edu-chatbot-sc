"""Paket U3-2b: Hilfen für Tests mit dem Dokument der Person (``aus_dokument``) und die
Unterabschnitte eines Abschnitts (``dokument_gliederung.mit_unterabschnitten``, genutzt von
``dokument_lesen``).

TV-6: die Tests des alten Verfahrens (Ebene 1 aus Gliederung und Anfang, Ebene 2 aus Auszügen,
deren Moderation) sind mit ihm entfallen; den Weg v2 mit Dokument prüft
``test_ui_strukturentwurf_tv4``.
"""

from __future__ import annotations

from types import SimpleNamespace

from boerdi.domain.dokument_gliederung import gliederung, mit_unterabschnitten

_MD = ("# Lehrplan Physik\nVorwort zum Plan.\n"
       "## 1 Mechanik\nKräfte wirken.\n### 1.1 Kraft\nNewton.\n### 1.2 Energie\nJoule.\n"
       "## 2 Optik\nLicht.\n### 2.1 Linsen\nBrennweite.\n"
       "## 3 Akustik\nSchall.\n")


def _dokument(md: str = _MD):
    abschnitte, _ = gliederung(md)
    return SimpleNamespace(markdown=md, abschnitte=abschnitte)


def test_unterabschnitte_gehoeren_zum_abschnitt():
    abschnitte, _ = gliederung(_MD)
    ids = {a.titel: a.id for a in abschnitte}
    assert mit_unterabschnitten(abschnitte, [ids["1 Mechanik"]]) == [
        ids["1 Mechanik"], ids["1.1 Kraft"], ids["1.2 Energie"]]
    assert mit_unterabschnitten(abschnitte, [ids["3 Akustik"], "a999"]) == [ids["3 Akustik"]]
