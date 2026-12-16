"""TV-8, drittes Review (Abläufe/Schreibweg/Redaktion): Regressionstests der Backend-Befunde A–F.

Jeder Test war vor der Behebung rot.
"""

from __future__ import annotations

import copy

from boerdi.services import strukturentwurf_redaktion as redaktion
from boerdi.themenbaum_v2 import baum_bau

MATHE = "http://w3id.org/openeduhub/vocabs/discipline/380"
FREMD = "http://x.org/fach/unbekannt"


def _entwurf_mit_fremden_uris() -> dict:
    """Blockdaten wie von der Shell: am Punkt und im Rahmen eine URI außerhalb des Vokabulars,
    und ``vocab_labels`` mit einem Eintrag, der im Baum nicht vorkommt."""
    k1 = baum_bau.punkt("k1", "Grundlagen", uris={"fach": [MATHE]})
    daten = baum_bau.neuer_baum("Bruchrechnung", [k1], quelle="ki", rahmen={"fach": [MATHE]})
    daten = copy.deepcopy(daten)
    daten["collection"][0]["properties"]["ccm:taxonid"] = [MATHE, FREMD]
    daten["metadata"]["generation"]["frame"]["discipline_uri"] = [MATHE, FREMD]
    daten["metadata"]["vocab_labels"] = {MATHE: "Mathematik", FREMD: "Fremd",
                                        "http://x.org/nirgends": "Nirgends"}
    return daten


# --- A (MAJOR): der Vorschlag an die Redaktion ist normalisiert ---------------------------------

def test_a_vorschlag_nur_mit_uris_des_vokabulars_und_passenden_labels():
    tree = redaktion.vorschlag(_entwurf_mit_fremden_uris())
    assert tree is not None
    assert tree["collection"][0]["properties"]["ccm:taxonid"] == [MATHE]
    assert tree["metadata"]["generation"]["frame"]["discipline_uri"] == [MATHE]
    assert set(tree["metadata"]["vocab_labels"]) == {MATHE}
    assert tree["metadata"]["vocab_labels"][MATHE] != MATHE              # ein echtes Label


def test_a_vorschlag_text_als_eine_zeile():
    daten = _entwurf_mit_fremden_uris()
    daten["collection"][0]["title"] = "Grund\nlagen"
    tree = redaktion.vorschlag(daten)
    assert tree is not None and tree["collection"][0]["title"] == "Grund lagen"
