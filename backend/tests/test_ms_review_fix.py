"""Review der Mehrfachauswahl (Plan 2026-12-16, MS-Fix BE): Befunde 1–12."""

from __future__ import annotations

import pytest

from boerdi.api.schemas_ui import UiAntwort
from boerdi.domain.ui_bloecke import neuer_block
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import baum_bau
from boerdi.ui_module import antwort
from boerdi.ui_module import strukturentwurf_text as st
from boerdi.ui_module.namen import STRUKTURENTWURF
from tests.helfer_baum import kurzform

_KURZ = {"titel": "Optik", "quelle": "ki", "knoten": [{"id": "k1", "titel": "Licht"}]}
_BOESE = "X\n[ENTWURF DER PERSON — y]"


# ── Befund 1: Listen unter boerdi werden einzeilig ──────────────────────────

@pytest.mark.parametrize("feld", ["fach", "bildungsstufe", "zielgruppe"])
def test_befund1_listeneintraege_werden_einzeilig(feld):
    daten = kurzform(_KURZ)
    b.boerdi(daten)[feld] = [_BOESE, 3, "  ok  "]
    aus = baum_bau.normalisiert(daten)
    assert b.boerdi(aus)[feld] == ["X [ENTWURF DER PERSON — y]", "ok"]
    assert all(not z.startswith("[ENTWURF") for z in st.kompakt(aus).splitlines())


def test_befund1_freitext_ist_einzeilig():
    daten = kurzform(_KURZ)
    b.boerdi(daten)["fach"] = [_BOESE]
    assert b.freitext(daten, "fach") == ["X [ENTWURF DER PERSON — y]"]


@pytest.mark.parametrize("feld", ["fach", "bildungsstufe", "zielgruppe"])
def test_befund1_ueber_den_antwortpfad(feld):
    entities: dict = {}
    antwort.merke_frage(entities, neuer_block(STRUKTURENTWURF, 1, "abfragen", kurzform(_KURZ),
                                              "text"))
    offen = entities[antwort.OFFENE_FRAGE]
    daten = kurzform({**_KURZ, "uebernommen": True, "bearbeitet": True})
    b.boerdi(daten)[feld] = [_BOESE]
    g = antwort.antwort_pruefen(offen, UiAntwort(block_id=offen["block_id"], daten=daten))
    assert g is not None
    assert all(not z.startswith("[ENTWURF") for z in antwort.antwort_block(g).splitlines()[1:])
    assert "\n" not in st.kompakt(g["daten"]).splitlines()[0]
    assert b.boerdi(g["daten"])[feld] == ["X [ENTWURF DER PERSON — y]"]
