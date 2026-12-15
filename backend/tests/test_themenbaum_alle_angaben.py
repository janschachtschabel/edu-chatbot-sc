"""Plan 2026-11-21 (Themenbaum nimmt alles, was die Person bereitstellt), E1–E5.

Rückmeldung 21.11.: „Meine Ordner“ gewählt, nur EINE Datei mit Rolle „Gliederung“ „Hier im Chat“
gelesen → ``ordner_geladen`` fand keine Regel → ``ohne_daten``. Seitdem entscheidet ein Schritt
``nach_upload`` nach dem Inhalt (E1, E2), ``zum_entwurf`` und ``nach_lesen`` ebenso (E4), der
Entwurf aus dem Dokument nimmt die Materialien derselben Auswahl mit (E3, Tests in
``test_themenbaum_alle_angaben_entwurf.py``), und „Nochmal auswählen“ verwirft auch das gelesene
Dokument (E5). Ordner mit Unterordnern UND Gliederung (bis zur Erweiterung E2: die Gliederung ging
vor) prüft ``test_themenbaum_quellen_frage.py`` (E6/E7).

Die Fälle laufen wie die Selbsttests des Seeds durch die Simulation (``simulation.testen``); der
Seed trägt höchstens 20 Selbsttests (``AblaufArea.tests``) — dort steht der gemeldete Fall.
"""

from __future__ import annotations

import asyncio
import pathlib
from typing import Any

import yaml

from boerdi.domain.config_models.ablauf import AblaufArea, AblaufTest
from boerdi.services.ablauf import simulation, typen
from boerdi.services.ablauf.pruefung import MAX_SCHRITTE, pruefe, warnungen
from tests.helfer_baum import kurzform

_SEED = pathlib.Path(__file__).parents[1] / "seeds" / "06-ablaeufe" / "themenbaum.yaml"
_A = "11111111-1111-4111-8111-111111111111"
_B = "22222222-2222-4222-8222-222222222222"
_C = "33333333-3333-4333-8333-333333333333"
_FELD = "simulationuiupload"
_ALTE_SCHRITTE = ("dokument_gelesen", "ordner_geladen", "dateien_weg")
_FRAGEN = [{"bei": "thema_frage", "option": "ableiten"}, {"bei": "wofuer",
                                                          "option": "unterricht"},
                                                              {"bei": "stufe", "option": "sek1"},
           {"bei": "umfang", "option": "mittel"}, {"bei": "hinweise", "option": "keine"}]
_ENTWURF = {"bei": "entwurf_dokument",
            "teile": {"draft": kurzform({"titel": "Physik", "quelle": "dokument",
                                        "knoten": [{"titel": "Mechanik"}]})}}


def _ablauf() -> AblaufArea:
    return AblaufArea.model_validate(yaml.safe_load(_SEED.read_text(encoding="utf-8")))


def _datei(i: int, name: str, rolle: str) -> dict[str, Any]:
    return {"i": i, "name": name, "endung": name.rsplit(".", 1)[-1], "groesse": 10, "rolle": rolle}


def _antwort(ort: str, struktur: dict[str, Any], *, ordner: int = 1,
             kennungen: dict[int, str] | None = None) -> dict[str, Any]:
    """Eine Antwort des Upload-Felds (``bereitgestellt``) mit den Zahlen aus ``struktur`` — gezählt
    wie das Widget (``upload-antwort.ts``): ``inhalte`` nur reines Material, ``beides`` bei den
    Strukturdokumenten."""
    def alle(o: dict[str, Any]) -> list[dict[str, Any]]:
        return [*o.get("dateiliste", []), *(d for k in o.get("kinder", []) for d in alle(k))]

    dateien = alle(struktur)
    gliederung = [d for d in dateien if d["rolle"] in ("struktur", "beides")]
    daten: dict[str, Any] = {
        "aktion": "bereitgestellt", "ort": ort, "struktur": struktur,
        "zahlen": {"ordner": ordner, "dateien": len(dateien),
                   "inhalte": sum(d["rolle"] == "inhalt" for d in dateien), "ignoriert": 0,
                   "strukturdokumente": len(gliederung), "bytes": 10 * len(dateien)},
        "strukturdokument": ({"name": gliederung[0]["name"], "groesse": 10, "endung": "pdf"}
                             if gliederung else None),
        "warnungen": []}
    if ort == "chat":
        kennung = kennungen or {}
        daten["dateien"] = [{"i": d["i"], "rolle": d["rolle"], "upload_id": kennung[d["i"]]}
                            for d in dateien]
    elif ort == "wlo":
        daten["dateien"] = [{"i": d["i"], "rolle": d["rolle"]} for d in dateien]
        daten["ablage"] = {"layout": "ordner" if ordner > 1 else "flach", "gesamt": len(dateien),
                           "abgelegt": len(dateien), "unklar": 0, "fehler": 0, "abgebrochen": 0,
                           "ordner_verweigert": False, "vorgang_abgelegt": False}
    return daten


def _flach(*dateien: dict[str, Any]) -> dict[str, Any]:
    return {"name": "Auswahl", "dateien": len(dateien), "alle_dateien": len(dateien),
            "kinder": [], "dateiliste": list(dateien)}


#: Ein Ordner mit zwei Unterordnern (Material) und dem Lehrplan in der Wurzel.
_ORDNER_MIT_LEHRPLAN = {
    "name": "Physik", "dateien": 1, "alle_dateien": 3,
    "dateiliste": [_datei(0, "Rahmenlehrplan.pdf", "struktur")],
    "kinder": [{"name": "Optik", "dateien": 1, "alle_dateien": 1, "kinder": [],
                "dateiliste": [_datei(1, "Linsen.pdf", "inhalt")]},
               {"name": "Mechanik", "dateien": 1, "alle_dateien": 1, "kinder": [],
                "dateiliste": [_datei(2, "Hebel.pdf", "inhalt")]}]}


def _lauf(grundlage: str, antwort: dict[str, Any], *, weiter: list[dict[str, Any]] | None = None,
          **fall: Any) -> simulation.TestErgebnis:
    test = AblaufTest.model_validate({
        "name": "Alle Angaben", "angemeldet": False, **fall,
        "eingaben": [{"bei": "einstieg", "option": "neu"},
                     {"bei": "grundlage", "option": grundlage},
                     {"bei": f"{grundlage}_laden", "antwort": antwort},
                     *(weiter if weiter is not None else [*_FRAGEN, _ENTWURF])]})
    return asyncio.run(simulation.testen(_ablauf(), test))


def _zum_dokument(ergebnis: simulation.TestErgebnis, grundlage: str) -> None:
    """Nach dem Upload der eine Schritt ``nach_upload``, die Fragen, dann der Dokument-Entwurf."""
    assert ergebnis.ok, ergebnis.abweichungen
    assert ergebnis.weg[4:] == [f"{grundlage}_laden", "nach_upload", "fragen_da", "thema_frage",
                                   "wofuer",
                                "stufe", "umfang",
                                "hinweise", "zum_entwurf", "entwurf_dokument", "gliederung_wlo",
                                "ende"], ergebnis.weg


# ── E1: ein Schritt nach jedem Upload ───────────────────────────────────────────────────────────

def test_ein_schritt_nach_upload_statt_drei():
    ablauf = _ablauf()
    schritte = {s.id: s for s in ablauf.schritte}
    assert "nach_upload" in schritte and not set(_ALTE_SCHRITTE) & set(schritte)
    for sid in ("dokument_laden", "ordner_laden", "dateien_laden", "dokument_chat"):
        assert schritte[sid].weiter == "nach_upload", sid
    assert len(ablauf.schritte) <= MAX_SCHRITTE
    assert pruefe(ablauf) == [] and warnungen(ablauf) == []
    text = _SEED.read_text(encoding="utf-8")
    for alt in _ALTE_SCHRITTE:     # auch in ``weiter``, Zielen und Selbsttests
        assert alt not in text, alt


def test_nach_upload_bindet_an_die_auswahl():
    """Die Bindung an die Auswahl (``block_id``) bleibt, wo sie galt: Ablage und Angaben."""
    weg = next(s for s in _ablauf().schritte if s.id == "nach_upload")
    gebunden = [r.wenn_wert for r in weg.weiter if r.wenn_wert is not None
                and r.wenn_wert.quelle in ("teil.ablage.abgelegt_block", "teil.metadaten.block_id")]
    assert len(gebunden) == 2
    assert all(w.vergleich == "gleich" and w.wert == "{teil.struktur.block_id}" for w in gebunden)
    assert weg.weiter[0].wenn_wert.quelle == "teil.ablage.abgelegt_block"
    assert weg.weiter[-1].sonst == "ohne_daten"


# ── Der gemeldete Fall und seine Geschwister (E1, E2, E4) ───────────────────────────────────────

def test_gemeldeter_fall_ordner_mit_einer_gliederung_hier_im_chat():
    antwort = _antwort("chat", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur")),
                       kennungen={0: _A})
    _zum_dokument(_lauf("ordner", antwort), "ordner")


def test_dateien_mit_einer_gliederung_hier_im_chat():
    antwort = _antwort("chat", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur")),
                       kennungen={0: _A})
    _zum_dokument(_lauf("dateien", antwort), "dateien")


def test_gliederung_und_material_hier_im_chat_auf_dem_dateien_weg():
    antwort = _antwort("chat", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur"),
                                      _datei(1, "Linsen.pdf", "inhalt")),
                       kennungen={0: _A, 1: _B})
    ergebnis = _lauf("dateien", antwort,
                     erwartet={"teile": ["struktur", "strukturdokument", "metadaten", "draft"]})
    _zum_dokument(ergebnis, "dateien")


def test_nur_material_auf_dem_dokument_weg_wird_der_entwurf_aus_inhalten():
    """E4: nach dem Inhalt, nicht nach dem Knopf — ohne Gliederung kein Dokument-Entwurf."""
    antwort = _antwort("chat", _flach(_datei(0, "Linsen.pdf", "inhalt")), kennungen={0: _B})
    ergebnis = _lauf("dokument", antwort, weiter=[*_FRAGEN, {"bei": "soll_wenig", "option": "ist"}])
    assert ergebnis.ok, ergebnis.abweichungen
    assert ergebnis.weg[4:] == ["dokument_laden", "nach_upload", "fragen_da", "thema_frage",
                                "wofuer",
                                "stufe", "umfang",
                                "hinweise", "zum_entwurf", "inhalte_menge", "soll_wenig",
                                "entwurf_inhalte"], ergebnis.weg


def test_material_in_wlo_auf_dem_dateien_weg_bleibt_der_entwurf_aus_inhalten():
    """Gegenprobe zu E4: ohne Gliederung führt ``nach_lesen`` weiter über ``angaben_da``."""
    ablage = {"format": "wlo.ablage@1", "block_id": _FELD, "abgelegt_block": _FELD,
              "erschliessen": False, "inhalte": [
                  {"index": 0, "i": 0, "titel": "Linsen.pdf", "stand": "stored", "neu": True,
                   "node_id": _B, "rolle": "inhalt"}]}
    gelesen = {"format": "wlo.metadaten@1", "block_id": _FELD, "titel": "Metadaten zu 1 Inhalten",
               "fehlend": [], "inhalte": [{"node_id": _B, "i": 0, "rolle": "inhalt",
                                           "titel": "Linsen"}]}
    antwort = _antwort("wlo", _flach(_datei(0, "Linsen.pdf", "inhalt")))
    ergebnis = _lauf("dateien", antwort, angemeldet=True, teile={"ablage": ablage},
                     werkzeuge={"lesen": gelesen},
                     weiter=[*_FRAGEN, {"bei": "soll_wenig", "option": "ist"}])
    assert ergebnis.ok, ergebnis.abweichungen
    assert ergebnis.weg[4:] == ["dateien_laden", "nach_upload", "erschliessen_weg", "lesen",
                                "nach_lesen", "angaben_da", "fragen_da", "thema_frage",
                                    "wofuer", "stufe",
                                    "umfang",
                                "hinweise", "zum_entwurf", "inhalte_menge", "soll_wenig",
                                "entwurf_inhalte"], ergebnis.weg


def test_nach_nochmal_auswaehlen_ein_ordner_mit_unterordnern():
    """Der zweite Upload des Selbsttests „Nichts Brauchbares hochgeladen, nochmal“ bis zum
    21.11. (der Seed zeigt dort jetzt den gemeldeten Fall): nach „Nochmal auswählen“ liest der
    Ordner-Weg den neuen Ordnerbaum."""
    ablauf = _ablauf()
    roh = yaml.safe_load(_SEED.read_text(encoding="utf-8"))
    [fall] = [t for t in roh["tests"] if t["name"] == "Ordner, anonym, so lassen"]
    je = {e["bei"]: e for e in fall["eingaben"]}
    ordner, geprueft = je["ordner_laden"]["antwort"], je["ordner_pruefen"]["antwort"]
    leer = {"aktion": "erfasst", "struktur": {"name": "Leer", "dateien": 0, "alle_dateien": 0,
                                              "kinder": [], "dateiliste": []},
            "zahlen": {"ordner": 1, "dateien": 0, "inhalte": 0, "ignoriert": 0,
                       "strukturdokumente": 0, "bytes": 0},
            "strukturdokument": None, "warnungen": []}
    test = AblaufTest.model_validate({
        "name": "Nochmal, Ordner", "angemeldet": False,
        "eingaben": [{"bei": "einstieg", "option": "neu"}, {"bei": "grundlage", "option": "ordner"},
                     {"bei": "ordner_laden", "antwort": leer},
                     {"bei": "ohne_daten", "option": "nochmal"},
                     {"bei": "ordner_laden", "antwort": ordner},
                     {"bei": "ordner_pruefen", "antwort": geprueft},
                     {"bei": "ordner_weiter", "option": "uebernehmen"}],
        "erwartet": {"status": "fertig", "weg": [
            "bereit", "vorhanden", "einstieg", "grundlage", "ordner_laden", "nach_upload",
            "ohne_daten", "daten", "ordner_laden", "nach_upload", "aus_ordnern", "ordner_pruefen",
            "ordner_frage", "ordner_weiter", "gliederung_wlo", "ende"]}})
    ergebnis = asyncio.run(simulation.testen(ablauf, test))
    assert ergebnis.ok, ergebnis.abweichungen


def test_gliederung_nur_mit_namen_bietet_das_lesen_an():
    """Eine nicht gelesene Gliederung (nur der Name) ist kein Dokument — Review-Runde 1 (Befund
    7): statt ``ohne_daten`` gleich der Ausweg „hier im Chat lesen lassen“ (besser als nichts)."""
    antwort = _antwort("namen", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur")))
    ergebnis = _lauf("ordner", antwort, weiter=[])
    assert ergebnis.weg[4:] == ["ordner_laden", "nach_upload", "ohne_dokumenttext"], ergebnis.weg


def test_gliederung_nur_mit_namen_und_material_versucht_das_dokument():
    """Entscheid (Umsetzung E4): eine Gliederung in der Auswahl, aber nur ihr Name gesendet, dazu
    Material — die Dateinamen gehen in den Vorgang (``aus_dateien``), der Entwurf versucht das
    Dokument; ohne Text bietet ``ohne_dokumenttext_material`` (Review-Runde 2, MAJOR 4) „mit meinen
    Materialien“ und „hier im Chat lesen lassen“ an. Die Gliederung der Person wird nicht still
    übergangen, das Material nicht verworfen."""
    antwort = _antwort("namen", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur"),
                                       _datei(1, "Linsen.pdf", "inhalt")))
    ergebnis = _lauf("dateien", antwort, weiter=[*_FRAGEN, {"bei": "entwurf_dokument"}])
    assert ergebnis.weg[4:] == ["dateien_laden", "nach_upload", "aus_dateien", "fragen_da",
                                "thema_frage",
                                "wofuer", "stufe",
                                "umfang", "hinweise", "zum_entwurf", "entwurf_dokument",
                                "dokument_fehlt", "ohne_dokumenttext_material"], ergebnis.weg


# ── E5: das gelesene Dokument gehört zur Auswahl ────────────────────────────────────────────────

def test_nochmal_auswaehlen_verwirft_das_gelesene_dokument():
    """Ein früher gelesenes Dokument wirkt nach „Nochmal auswählen“ nicht mehr: ein leerer Upload
    führt wieder zu ``ohne_daten``, nicht zu den Fragen."""
    frueher = {"dokumente": [{"name": "Alt.pdf", "quelle": "chatbot", "ref": f"dokument:{_A}"}]}
    leer = {"aktion": "erfasst", "struktur": {"name": "Leer", "dateien": 0, "alle_dateien": 0,
                                              "kinder": [], "dateiliste": []},
            "zahlen": {"ordner": 1, "dateien": 0, "inhalte": 0, "ignoriert": 0,
                       "strukturdokumente": 0, "bytes": 0},
            "strukturdokument": None, "warnungen": []}
    test = AblaufTest.model_validate({
        "name": "E5", "angemeldet": False, "ab": "ohne_daten",
        "teile": {"strukturdokument": frueher, "grundlage": "Meine Ordner"},
        "eingaben": [{"bei": "ohne_daten", "option": "nochmal"},
                     {"bei": "ordner_laden", "antwort": leer}]})
    ergebnis = asyncio.run(simulation.testen(_ablauf(), test))
    assert ergebnis.weg == ["ohne_daten", "daten", "ordner_laden", "nach_upload",
                            "ohne_daten"], ergebnis.weg


def test_jede_wahl_die_die_auswahl_verwirft_verwirft_auch_das_dokument():
    """E5 (mit den Alias-Paaren ``structure``/``struktur`` und ``document``/``strukturdokument``,
    ``typen.mit_aliassen``); „Ja, verwenden“ verwirft keine Daten."""
    for schritt in _ablauf().schritte:
        for option in schritt.optionen or []:
            verworfen = typen.mit_aliassen(option.verwirft or [])
            if "structure" in verworfen:
                assert "strukturdokument" in verworfen, (schritt.id, option.id)
            if option.id == "verwenden":
                # Plan 2026-12-01 (Review TK, MINOR 4): nur das Thema eines früheren
                # Laufs, nie Daten
                assert set(option.verwirft or []) <= {"thema"}


# ── Nachtrag: der Rückgriff auf die Ablage gehört zur Auswahl ───────────────────────────────────

def test_ein_dokument_einer_frueheren_auswahl_wird_nicht_gelesen():
    """``strukturdokument.im_vorgang`` greift ohne Teil ``strukturdokument`` auf die Ablage zurück
    (Vorgänge vor TG-3d). Nach E4/E5 erreichbar: eine frühere WLO-Ablage mit Gliederung liegt
    noch da (``ablage`` ist nicht verwerfbar), „Anderes wählen“ verwirft das Dokument, der neue
    Upload sendet nur Namen (Gliederung + Material) — der Weg führt zu ``entwurf_dokument``, und
    der Entwurf läse sonst die Gliederung der FRÜHEREN Auswahl."""
    from boerdi.services.dokumente import strukturdokument as leser

    alte = {"format": "wlo.ablage@1", "block_id": "einfrueheresfeld01",
            "abgelegt_block": "einfrueheresfeld01", "inhalte": [
                {"index": 0, "i": 0, "titel": "Alt.pdf", "stand": "stored", "node_id": _C,
                 "rolle": "struktur"}]}
    antwort = _antwort("namen", _flach(_datei(0, "Rahmenlehrplan.pdf", "struktur"),
                                       _datei(1, "Linsen.pdf", "inhalt")))
    test = AblaufTest.model_validate({
        "name": "Frühere Ablage", "angemeldet": False, "teile": {"ablage": alte},
        "eingaben": [{"bei": "einstieg_mit", "option": "andere"},
                     {"bei": "grundlage", "option": "dateien"},
                     {"bei": "dateien_laden", "antwort": antwort}, *_FRAGEN]})
    ergebnis = asyncio.run(simulation.testen(_ablauf(), test))
    assert ergebnis.weg[-2:] == ["zum_entwurf", "entwurf_dokument"], ergebnis.weg

    async def teile(name):       # so liegt der Vorgang dort: neue Auswahl, alte Ablage, kein Teil
        return {"ablage": alte, "struktur": {"block_id": _FELD}}.get(name)

    assert asyncio.run(leser.im_vorgang(teile)) == []


def test_der_rueckgriff_bleibt_fuer_die_eigene_ablage_und_alte_vorgaenge():
    from boerdi.services.dokumente import strukturdokument as leser
    from boerdi.services.dokumente import strukturdokument_teil as sd

    ablage = {"block_id": _FELD, "inhalte": [{"index": 0, "i": 0, "titel": "LP.pdf",
                                             "stand": "stored", "node_id": _C,
                                             "rolle": "struktur"}]}
    for teile_da in ({"ablage": ablage, "struktur": {"block_id": _FELD}},   # dieselbe Auswahl
                     {"ablage": ablage}):                                   # vor TG-3a/TG-3d
        async def teile(name, da=teile_da):
            return da.get(name)

        assert asyncio.run(leser.im_vorgang(teile)) == [sd.wlo(_C, "LP.pdf")], teile_da
