"""TV-6: die Helfer aus dem alten Verfahren, die der Weg v2 weiter braucht (``dienst_dokument``,
``metadaten.metadaten_ids``) — die Prüfungen aus ``test_strukturentwurf_gelesen`` (A6, E7) und
``test_themenbaum_review3`` (MAJOR 2) an ihrem neuen Ort."""

from __future__ import annotations

from types import SimpleNamespace

from boerdi.domain.dokument_gliederung import gliederung
from boerdi.services.ablauf import metadaten
from boerdi.services.ablauf.metadaten import DOKUMENT_FORMAT
from boerdi.services.dokumente import stand
from boerdi.ui_module import dienst_dokument as dd

_MD = ("# Lehrplan Physik\nVorwort zum Plan.\n"
       "## 1 Mechanik\nKräfte wirken.\n### 1.1 Kraft\nNewton.\n### 1.2 Energie\nJoule.\n"
       "## 2 Optik\nLicht.\n### 2.1 Linsen\nBrennweite.\n"
       "## 3 Akustik\nSchall.\n")
_KNOTEN = "11111111-2222-3333-4444-555555555555"


def _dokument(md: str = _MD, name: str = "Lehrplan.pdf", **mehr):
    abschnitte, _ = gliederung(md)
    return SimpleNamespace(markdown=md, abschnitte=abschnitte, name=name, **mehr)


def _stand(name: str, md: str) -> stand.DokumentStand:
    abschnitte, _ = gliederung(md)
    return stand.DokumentStand(upload_id=name, name=name, format="md", befund={},
                               abschnitte=abschnitte, markdown=md)


# --- gelesen (A6, E7) ----------------------------------------------------------------------------

def test_ein_dokument_ganz_gelesen():
    [g] = dd.gelesen(_dokument(), ganz=True)
    assert g == {"name": "Lehrplan.pdf", "zeichen": len(_MD), "weg": "ganz", "anfang": _MD,
                 "abschnitte": [a.titel for a in gliederung(_MD)[0]]}


def test_ein_langes_dokument_ueber_die_gliederung():
    md = "# Plan\n" + "".join(f"## Kapitel {i}\n{'Wort ' * 400}\n" for i in range(1, 60))
    [g] = dd.gelesen(_dokument(md))
    # Backend-Review 2, B8: nur die Überschriften gingen hinaus — Zeichen und Anfang davon
    kopf = dd.kopfzeilen(gliederung(md)[0])
    assert g["weg"] == "gliederung" and g["zeichen"] == len(kopf) < len(md)
    assert g["anfang"] == kopf[:dd.GELESEN_ANFANG] and "Wort" not in g["anfang"]
    assert len(g["abschnitte"]) == dd.GELESEN_ABSCHNITTE and g["abschnitte"][1] == "Kapitel 1"


def test_der_weg_folgt_dem_was_hinausging():
    """TV-6: ``ganz`` heißt, der ganze Text ging an das Modell (TV-4b: bis 300 000 Zeichen je
    Dokument) — keine eigene Grenze mehr wie früher 100 000."""
    md = "# Plan\n" + "Wort " * 30_000
    [g] = dd.gelesen(_dokument(md), ganz=True)
    assert g["weg"] == "ganz" and g["zeichen"] == len(md) > 100_000


def test_mehrere_dokumente_je_ein_eintrag():
    md_b = "# Wärme\nTemperatur.\n## Energie\nJoule.\n"
    vereint = stand.vereint([_stand("A.pdf", _MD), _stand("B.pdf", md_b)])
    a, b = dd.gelesen(vereint, ganz=True)
    assert (a["name"], a["zeichen"], a["anfang"]) == ("A.pdf", len(_MD), _MD)
    assert (b["name"], b["zeichen"], b["anfang"]) == ("B.pdf", len(md_b), md_b)
    assert b["abschnitte"] == [x.titel for x in gliederung(md_b)[0]]
    assert a["abschnitte"] == [x.titel for x in gliederung(_MD)[0]]
    assert a["weg"] == b["weg"] == "ganz"


def test_die_materialien_der_person_tragen_nichts():
    assert dd.gelesen(_dokument(format=DOKUMENT_FORMAT)) == []
    assert dd.gelesen(None) == []


def test_hoechstens_zehn_dokumente():
    vereint = stand.vereint([_stand(f"{n}.pdf", f"# T{n}\nText.\n") for n in range(12)])
    assert len(dd.gelesen(vereint)) == dd.GELESEN_DOKUMENTE == 10


# --- Übersicht und Anfang -----------------------------------------------------------------------

def test_uebersicht_und_anfang_gedeckelt():
    md = "# Plan\n" + "".join(f"## Kapitel {i}\n{'Wort ' * 50}\n" for i in range(1, 400))
    gliederung_text, anfang = dd.uebersicht_und_anfang(_dokument(md))
    assert "Kapitel 1" in gliederung_text and len(gliederung_text) <= dd.DOKUMENT_GLIEDERUNG
    assert anfang == md[:dd.DOKUMENT_ANFANG]


def test_uebersicht_nimmt_den_anfang_des_stands():
    _, anfang = dd.uebersicht_und_anfang(_dokument(anfang="Nur dieser Anfang"))
    assert anfang == "Nur dieser Anfang"


# --- Angaben der Gliederungsdateien (MAJOR 2) ---------------------------------------------------

def test_gliederung_angaben_nur_gliederungen():
    """TV-8 (Review 1, MAJOR 1): EINE Quelle für Moderation und Anfrage
    (``anfrage_quellen.gliederung_angaben``) — nur ``struktur``; ``beides`` geht als Material."""
    from boerdi.themenbaum_v2 import anfrage_quellen as ab

    teil = {"inhalte": [
        {"rolle": "struktur", "titel": "Rahmenlehrplan", "beschreibung": "Lehrplan  Erdkunde",
         "schlagworte": ["Vulkane", "Plattentektonik"]},
        {"rolle": "beides", "titel": "Aufbau eines Schichtvulkans"},
        {"rolle": "inhalt", "titel": "Linsen"},
    ]}
    assert ab.angaben_prueftext(teil).splitlines() == [
        "Rahmenlehrplan — Lehrplan Erdkunde", "Vulkane", "Plattentektonik"]


def test_gliederung_angaben_gedeckelt_und_leer():
    from boerdi.themenbaum_v2 import anfrage_quellen as ab

    teil = {"inhalte": [{"rolle": "struktur", "titel": f"T{n}", "beschreibung": "x" * 300}
                        for n in range(50)] + [{"rolle": "struktur", "titel": "  "}]}
    assert 0 < len(ab.angaben_prueftext(teil)) <= 300
    assert ab.angaben_prueftext({"inhalte": [{"rolle": "struktur"}]}) == ""
    assert ab.angaben_prueftext(None) == ""


# --- node_ids aus dem Teil ``metadaten`` --------------------------------------------------------

def test_metadaten_ids_nur_gueltige():
    teil = {"format": metadaten.FORMAT, "inhalte": [
        {"i": 1, "node_id": _KNOTEN, "rolle": "inhalt"},
        {"i": 2, "node_id": "kaputt", "rolle": "inhalt"},
        {"i": True, "node_id": _KNOTEN},
        {"i": 5000, "node_id": _KNOTEN},
        {"i": 3, "node_id": _KNOTEN, "rolle": "struktur"},     # keine Material-Rolle
        {"i": 4, "rolle": "inhalt"},
    ]}
    assert metadaten.metadaten_ids(teil) == {1: _KNOTEN}
    assert metadaten.metadaten_ids({"format": "anders"}) == {}
