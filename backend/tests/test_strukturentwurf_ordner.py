"""Paket U3-1b: Ordnerbaum aus ``ui_upload`` → Strukturentwurf (``quelle: ordner``), ohne LLM."""

from __future__ import annotations

from boerdi.themenbaum_v2 import baum as b
from boerdi.ui_module import katalog
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module.namen import STRUKTURENTWURF
from boerdi.ui_module.strukturentwurf_ordner import aus_ordnern, sauberer_name
from tests.helfer_baum import gueltig, punkt, titel_oben


def _o(name: str, *kinder: dict, dateien: int = 1) -> dict:
    return {"name": name, "dateien": dateien, "alle_dateien": dateien, "kinder": list(kinder)}


def test_ordner_werden_punkte_und_der_wurzelname_der_titel():
    baum = aus_ordnern(_o("Physik 7", _o("01_Mechanik", _o("1.2 Hebel")), _o("02_Optik")))
    assert not katalog.daten_fehler(katalog.katalog()[STRUKTURENTWURF], baum)   # TV-5: v2
    daten = gueltig(baum)
    assert b.titel(daten) == "Physik 7" and b.quelle(daten) == "ordner"
    assert titel_oben(daten) == ["Mechanik", "Optik"]
    assert b.oben(daten)[0].kinder[0]["title"] == "Hebel"


def test_namen_bereinigen():
    assert sauberer_name("01_Mechanik") == "Mechanik"
    assert sauberer_name("1.2 Kräfte_und_Bewegung") == "Kräfte und Bewegung"
    assert sauberer_name("2024") == "2024"                 # nur Ziffern: bleibt
    assert sauberer_name("  A\n  B ") == "A B"
    assert len(sauberer_name("x" * 300)) == se.TITEL_ZEICHEN


def test_tiefer_als_drei_ebenen_wird_weggelassen_und_gemeldet():
    tief = _o("W", _o("a", _o("b", _o("c", _o("d")))))
    daten = gueltig(aus_ordnern(tief))
    ebene3 = [p for p in b.punkte(daten) if p.ebene == 3]
    assert [p.titel for p in ebene3] == ["c"] and ebene3[0].kinder == []
    assert b.boerdi(daten).get("gekuerzt") is True


def test_deckel_oben_und_insgesamt():
    viele = _o("W", *[_o(f"o{i:03d}", *[_o(f"k{j}") for j in range(20)]) for i in range(40)])
    daten = gueltig(aus_ordnern(viele))
    assert len(b.oben(daten)) <= se.HOECHSTENS_OBEN
    assert b.anzahl(daten) <= se.HOECHSTENS_KNOTEN
    assert all(len(p.kinder) <= se.HOECHSTENS_KINDER for p in b.oben(daten))
    assert b.boerdi(daten).get("gekuerzt") is True


def test_ohne_unterordner_kein_entwurf():
    assert aus_ordnern(_o("W")) is None
    assert aus_ordnern({"kaputt": True}) is None


def test_kuenstliche_wurzel_bekommt_den_ersatztitel():
    daten = gueltig(aus_ordnern(_o("", _o("A")), ersatz_titel="Gliederung aus Ordnern"))
    assert b.titel(daten) == "Gliederung aus Ordnern"


def test_kennungen_eindeutig_und_stabil():
    baum = _o("W", _o("A", _o("A1"), _o("A2")), _o("B"))
    eins, zwei = gueltig(aus_ordnern(baum)), gueltig(aus_ordnern(baum))
    assert eins["collection"] == zwei["collection"]
    assert b.boerdi(eins) == b.boerdi(zwei)
    ids = [p.key for p in b.punkte(eins)]
    assert len(ids) == len(set(ids)) == 4 and punkt(eins, ids[0]).titel == "A"


def test_die_textfassung_nennt_die_herkunft_ordner():
    """Review U3-1, Befund 4: nicht „Entwurf (KI)“."""
    from boerdi.ui_module import strukturentwurf_text as st

    daten = gueltig(aus_ordnern(_o("Physik", _o("A"))))
    assert st.textfassung(daten).startswith("**Entwurf (aus Ordnern)")


def test_die_textfassung_nennt_edu_sharing_wie_die_marke_im_widget():
    """Plan 2026-12-24, UE-1: dieselbe Beschriftung wie `entwurf-texte.ts`."""
    from boerdi.ui_module import strukturentwurf_text as st

    assert st._KOPF["wlo"] == "Entwurf (aus edu-sharing)"
