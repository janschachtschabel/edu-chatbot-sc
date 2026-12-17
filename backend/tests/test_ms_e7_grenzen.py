"""MS-E7 (Nutzer 17.12.): zwei Grenzen je Feld (Fach, Bildungsstufe, Zielgruppe).

* Generierung: höchstens :data:`se.RAHMEN_WERTE` (20) — Werkzeug-Argumente, KI-Text, die Anfrage
  an das Verfahren (gekürzt mit Hinweis).
* Gespeichert (von Hand, Rückweg der Redaktion, Prüfung des Baums): bis
  :data:`se.GESPEICHERT_WERTE` (500) — nichts geht verloren, nichts wird abgelehnt.
"""

from __future__ import annotations

import asyncio
import copy
from types import SimpleNamespace

from boerdi.services import strukturentwurf_redaktion as redaktion
from boerdi.services import strukturentwurf_vokabular as sv
from boerdi.themenbaum_v2 import anfrage_bau, baum_bau, pruefung
from boerdi.themenbaum_v2 import baum as b
from boerdi.themenbaum_v2 import vokabular as vok
from boerdi.ui_module import strukturentwurf as se

_FAECHER = [o["uri"] for o in vok.optionen("fach")][:30]


def _baum_mit_30() -> dict:
    k1 = baum_bau.punkt("k1", "Grundlagen", uris={"fach": list(_FAECHER)})
    return baum_bau.neuer_baum("Bruchrechnung", [k1], quelle="ki", rahmen={"fach": list(_FAECHER)})


def test_grenzen():
    assert se.RAHMEN_WERTE == 20
    assert se.GESPEICHERT_WERTE == 500
    assert pruefung.VOKABULAR_WERTE == se.GESPEICHERT_WERTE


def test_rueckweg_der_redaktion_behaelt_30_faecher():
    basis = _baum_mit_30()
    baum = redaktion.vorschlag(copy.deepcopy(basis))
    ergebnis = redaktion.aus_redaktion(baum, basis)
    assert ergebnis.daten is not None, ergebnis.fehler
    assert b.rahmen(ergebnis.daten)["fach"] == _FAECHER
    punkt = next(iter(b.punkte(ergebnis.daten)))
    assert punkt.uris("fach") == _FAECHER
    assert not any("20" in h for h in ergebnis.hinweise), ergebnis.hinweise


def test_gespeicherter_baum_mit_30_werten_ist_fehlerfrei():
    assert baum_bau.fehler(_baum_mit_30()) == []
    geprueft = pruefung.pruefe(_baum_mit_30())
    assert geprueft.baum is not None, geprueft.fehler
    assert not geprueft.hinweise


def test_verfahren_rahmen_behaelt_30():
    from boerdi.services import strukturentwurf_v2_ergebnis as erg

    hinweise: list[str] = []
    rahmen = erg._rahmen({"discipline_uri": list(_FAECHER)}, hinweise, "de", "T")  # noqa: SLF001
    assert rahmen["discipline_uri"] == _FAECHER
    assert hinweise == []


def test_generator_anfrage_aus_vorlage_mit_30_kuerzt_auf_20_mit_hinweis():
    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(thema="Optik", vorlage=_baum_mit_30()))
    assert gebaut.anfrage["frame"]["discipline_uri"] == _FAECHER[:20]
    assert any("20" in h and "Fach" in h for h in gebaut.hinweise), gebaut.hinweise


def test_generator_anfrage_mit_30_faechern_kuerzt_auf_20_mit_hinweis():
    labels = [o["label"] for o in vok.optionen("fach")][:30]
    gebaut = anfrage_bau.anfrage_v2(anfrage_bau.Eingaben(thema="Optik", fach=labels))
    assert len(gebaut.anfrage["frame"]["discipline_uri"]) == 20
    assert any("20" in h and "Fach" in h for h in gebaut.hinweise), gebaut.hinweise


def test_ki_angabe_haengt_an_30_vorhandene_an_ohne_sie_zu_kuerzen(monkeypatch):
    from boerdi.services.mcp import vokabular_labels

    async def geprueft(wert):
        return SimpleNamespace(label=wert, verworfen=None)

    monkeypatch.setattr(vokabular_labels, "fach_geprueft", geprueft)
    daten = _baum_mit_30()
    neu = [o["label"] for o in vok.optionen("fach")][30:32]
    b.boerdi_schreiben(daten)["fach"] = neu
    aus = asyncio.run(sv.angleichen(daten))
    rahmen = b.rahmen(aus.daten)["fach"]
    assert rahmen[:30] == _FAECHER and len(rahmen) == 32
    assert not aus.hinweise, aus.hinweise
