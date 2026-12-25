"""Review der UI-Module (25.12.2026): was KI und Sicherheitsprüfung vom Strukturentwurf lesen.

- Punkt 6: die Kopfzeile nennt je Feld höchstens 20 Werte — sonst füllten 250 Fächer die
  Kompaktfassung, und kein Punkt blieb sichtbar.
- Punkt 7: ein Entwurf aus der Bearbeitungsansicht der Redaktion wird der KI so genannt. Für die
  Sicherheitsprüfung sind seine Titel Namen (Nachprüfung, Befund 1): „Suizid-Prävention“ ist ein
  Thema — Hinweis statt Sperre, sonst ließe sich der Entwurf nie übernehmen.
"""

from __future__ import annotations

import pytest

from boerdi.api.schemas_ui import UiAntwort
from boerdi.domain.ui_bloecke import neuer_block
from boerdi.services import strukturentwurf_redaktion as redaktion
from boerdi.services.safety.service import regex_gate
from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import antwort
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.namen import STRUKTURENTWURF
from tests.helfer_baum import kurzform
from tests.test_nachpruefung_tg3def import _assess, _hinweis_ohne_sperre

_KURZ = {"titel": "Hilfe", "quelle": "ki", "knoten": [
    {"id": "k1", "titel": "Suizid-Prävention"}, {"id": "k2", "titel": "Beratung"}]}


# ── Punkt 6 ───────────────────────────────────────────────────────────────


def test_die_kopfzeile_nennt_hoechstens_20_werte_je_feld(monkeypatch):
    werte = {"fach": [f"Fach Nummer {n}" for n in range(300)], "stufe": ["Primarstufe"],
             "rolle": [f"Rolle {n}" for n in range(20)]}
    monkeypatch.setattr(b, "angaben", lambda _baum, feld: werte[feld])
    entwurf = kurzform(_KURZ)
    kopf, *punkte = st.kompakt(entwurf).splitlines()
    assert "Fach Nummer 19, … und 280 weitere, Primarstufe" in kopf
    assert "Fach Nummer 20" not in kopf
    assert "Rolle 19" in kopf and kopf.count("weitere") == 1       # genau 20: ungekürzt
    assert punkte == ["- Suizid-Prävention", "- Beratung"]
    assert st.sichtbare_ids(entwurf) == {"k1", "k2"}


# ── Punkt 7 ───────────────────────────────────────────────────────────────


def _geprueft(block_daten: dict, *, bearbeitet: bool, **mehr) -> dict:
    entities: dict = {}
    block = neuer_block(STRUKTURENTWURF, 1, "abfragen", block_daten, "text")
    antwort.merke_frage(entities, block)
    daten = {**kurzform({**_KURZ, "uebernommen": True, "bearbeitet": bearbeitet}), **mehr}
    geprueft = antwort.antwort_pruefen(entities[antwort.OFFENE_FRAGE],
                                       UiAntwort(block_id=block.block_id, daten=daten))
    assert geprueft is not None
    return geprueft


def _aus_der_redaktion() -> dict:
    return redaktion.mit_uebernahme(kurzform(_KURZ), 1, [])


def test_titel_aus_der_redaktion_sind_ein_hinweis_keine_sperre(monkeypatch):
    g = _geprueft(_aus_der_redaktion(), bearbeitet=False)
    teile = antwort.sicherheits_teile("Passt so", g)
    assert teile.frei == "Passt so" and "Suizid-Prävention" in teile.namen
    assert regex_gate(teile.frei, []).risk_level == "low"
    _hinweis_ohne_sperre(_assess(monkeypatch, "Passt so", g))     # der Zug läuft, Hilfe kommt


@pytest.mark.parametrize("bearbeitet, zusatz", [(False, "nichts mehr geändert"),
                                                (True, "weiter bearbeitet")])
def test_die_ki_erfaehrt_dass_die_fassung_aus_der_redaktion_kam(bearbeitet, zusatz):
    g = _geprueft(_aus_der_redaktion(), bearbeitet=bearbeitet)
    text = antwort.antwort_block(g)
    assert "Bearbeitungsansicht der Redaktion" in text and zusatz in text
    assert "nicht verändert" not in text


def test_ein_anderer_entwurf_bleibt_wie_er_war():
    g = _geprueft(kurzform(_KURZ), bearbeitet=False)
    teile = antwort.sicherheits_teile("Passt so", g)
    assert teile.frei == "Passt so" and "Suizid-Prävention" in teile.namen
    assert "Sie hat ihn nicht verändert." in antwort.antwort_block(g)
    assert "Redaktion" not in antwort.antwort_block(g)


def test_die_angabe_stammt_vom_server_nicht_aus_der_antwort():
    """Die Antwort des Widgets trägt ``uebernahme`` nie (TE-4) — auch das Fehlen ändert nichts, und
    eine behauptete Übernahme macht aus einem KI-Entwurf keinen der Redaktion."""
    behauptet = redaktion.mit_uebernahme(kurzform(_KURZ), 1, [])
    entities: dict = {}
    block = neuer_block(STRUKTURENTWURF, 1, "abfragen", kurzform(_KURZ), "text")
    antwort.merke_frage(entities, block)
    offen = entities[antwort.OFFENE_FRAGE]
    assert "redaktion" not in offen
    g = antwort.antwort_pruefen(offen, UiAntwort(block_id=block.block_id, daten={
        **behauptet, "uebernommen": True, "bearbeitet": False}))
    assert g is None or "redaktion" not in g


def test_eine_behauptete_herkunft_aendert_die_pruefung_nicht():
    """Bearbeitet hat die Person — dann sind Titel ihr Text, was der Client auch dazu sagt."""
    behauptet = {f: w for f, w in _aus_der_redaktion().items() if f == "boerdi"}
    g = _geprueft(kurzform(_KURZ), bearbeitet=True)
    g["daten"] = {**g["daten"], **behauptet, "redaktion": True}
    teile = antwort.sicherheits_teile("Passt so", g)
    assert "Suizid-Prävention" in teile.frei and teile.namen == ""
    assert "Redaktion" not in antwort.antwort_block(g)
