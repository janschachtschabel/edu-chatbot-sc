"""Paket U1/U2 (Plan 2026-11-17): Grenzen je Sitzung und Rolle der Sitzungsdokumente — gegen das
echte Postgres. Inhalte (Rolle ``inhalt``) liegen in derselben Tabelle wie Strukturdokumente; ihre
Kurzangaben stehen im Befund (keine Migration). Strukturdokument-Lesewege sehen nur Rolle
``struktur``; die Grenze zählt beide."""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from tests import pg_utils

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON),
]

_DB = "boerdi_paket_u_ablage"
_SID = "sitzung-u-0001"


@pytest.fixture(scope="module")
def db_url():
    pg_utils.create_migrated_db(_DB)
    yield pg_utils.sqlalchemy_url(_DB)
    pg_utils.drop_db(_DB)


def _lauf(db_url, ablauf):
    async def huelle():
        engine = create_async_engine(db_url)
        sitzungen = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with sitzungen() as s:
                await s.execute(text("INSERT INTO sessions (session_id) VALUES (:s) "
                                     "ON CONFLICT DO NOTHING"), {"s": _SID})
                await s.commit()
            async with sitzungen() as s:
                from boerdi.services.dokumente import ablage

                await ablage.der_sitzung_loeschen(s, _SID)
                await s.commit()
            return await ablauf(sitzungen)
        finally:
            await engine.dispose()
    return asyncio.run(huelle())


def _neu(s, name, *, rolle="struktur", groesse=10, angaben=None, markdown=None):
    from boerdi.services.dokumente import ablage

    return ablage.speichern(s, session_id=_SID, block_id="b0000001", aufrufer=None, name=name,
                            format="pdf", groesse=groesse, befund={"seiten": 1}, gliederung=[],
                            markdown=markdown or f"# {name}", ttl_h=24, rolle=rolle,
                            angaben=angaben)


@pytest.fixture
def grenzen(monkeypatch):
    from boerdi.services.config_loader import upload as lader

    def setzen(dateien=10, mb=50):
        monkeypatch.setattr(lader, "area", lambda key: {
            "upload": {"lokal_max_dateien": dateien, "lokal_max_mb_gesamt": mb}})
    setzen()
    return setzen


def test_ueber_der_anzahl_wird_abgewiesen_statt_verdraengt(db_url, grenzen):
    from boerdi.services.dokumente import ablage

    grenzen(dateien=2)

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await _neu(s, "a.pdf")
            await _neu(s, "b.pdf", rolle="inhalt")
            await s.commit()
        async with sitzungen() as s:
            with pytest.raises(ablage.GrenzeErreicht) as fehler:
                await _neu(s, "c.pdf")
            await s.rollback()
            namen = [z.name for z in await ablage.alle_lesbaren(s, _SID, None, rolle=None)]
        return fehler.value.code, namen

    code, namen = _lauf(db_url, ablauf)
    assert code == "grenze_anzahl"
    assert sorted(namen) == ["a.pdf", "b.pdf"]


def test_ueber_der_gesamtgroesse_wird_abgewiesen(db_url, grenzen):
    from boerdi.services.dokumente import ablage

    grenzen(mb=1)
    mib = 1024 * 1024

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await _neu(s, "a.pdf", groesse=mib // 2)
            await s.commit()
        async with sitzungen() as s:
            with pytest.raises(ablage.GrenzeErreicht) as fehler:
                await _neu(s, "b.pdf", groesse=mib // 2 + 1)
            await s.rollback()
            await _neu(s, "c.pdf", groesse=mib // 2)   # genau bis zur Grenze geht
            await s.commit()
        return fehler.value.code

    assert _lauf(db_url, ablauf) == "grenze_gesamt"


def test_erneutes_hochladen_desselben_dokuments_geht_auch_an_der_grenze(db_url, grenzen):
    from boerdi.services.dokumente import ablage

    grenzen(dateien=1)

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await _neu(s, "a.pdf")
            await s.commit()
            neu = await _neu(s, "a.pdf")
            await s.commit()
            return neu, [z.id for z in await ablage.alle_lesbaren(s, _SID, None)]

    neu, ids = _lauf(db_url, ablauf)
    assert ids == [neu]


def test_inhalte_tragen_rolle_und_angaben_und_fehlen_in_strukturdokument_wegen(db_url, grenzen):
    from boerdi.services.dokumente import ablage

    angaben = {"titel": "Linsen", "beschreibung": "Sammellinsen", "schlagworte": ["Optik"]}

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            struktur = await _neu(s, "Lehrplan.pdf")
            inhalt = await _neu(s, "Linsen.pdf", rolle="inhalt", angaben=angaben)
            await s.commit()
        async with sitzungen() as s:
            nur_struktur = [z.id for z in await ablage.alle_fuer_aufrufer(s, _SID, None)]
            alle = await ablage.alle_lesbaren(s, _SID, None, rolle=None)
            inhalte = await ablage.alle_lesbaren(s, _SID, None, rolle="inhalt")
            juengstes = await ablage.aktuelles(s, _SID, None)
        return struktur, inhalt, nur_struktur, alle, inhalte, juengstes

    struktur, inhalt, nur_struktur, alle, inhalte, juengstes = _lauf(db_url, ablauf)
    assert nur_struktur == [struktur]
    assert {z.id for z in alle} == {struktur, inhalt}
    assert [z.id for z in inhalte] == [inhalt]
    assert ablage.rolle(inhalte[0]) == "inhalt" and ablage.angaben(inhalte[0]) == angaben
    assert ablage.rolle(next(z for z in alle if z.id == struktur)) == "struktur"
    assert ablage.angaben(next(z for z in alle if z.id == struktur)) is None
    # „das Dokument der Sitzung“ bleibt ein Strukturdokument, auch wenn ein Inhalt jünger ist
    assert juengstes is not None and juengstes.id == struktur


def test_p1_beides_steht_in_beiden_lesewegen(db_url, grenzen):
    """Plan 2026-11-20, P1: „Gliederung und Material“ (``beides``) ist Strukturdokument und Inhalt —
    die Rolle bleibt gespeichert, beide Lesewege sehen das Dokument."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            inhalt = await _neu(s, "Linsen.pdf", rolle="inhalt")
            beides = await _neu(s, "Lehrplan.pdf", rolle="beides", angaben={"titel": "Plan"})
            await s.commit()
        async with sitzungen() as s:
            strukturen = [z.id for z in await ablage.alle_lesbaren(s, _SID, None)]
            inhalte = [z.id for z in await ablage.alle_lesbaren(s, _SID, None, rolle="inhalt")]
            juengstes = await ablage.aktuelles(s, _SID, None)
            zeile = next(z for z in await ablage.alle_lesbaren(s, _SID, None, rolle=None)
                         if z.id == beides)
        return inhalt, beides, strukturen, inhalte, juengstes, zeile

    inhalt, beides, strukturen, inhalte, juengstes, zeile = _lauf(db_url, ablauf)
    assert strukturen == [beides]
    assert inhalte == [inhalt, beides]
    assert juengstes is not None and juengstes.id == beides
    assert ablage.rolle(zeile) == "beides" and ablage.angaben(zeile) == {"titel": "Plan"}


# ── Review der UI-Module 25.12.2026, Punkt 2: dieselbe Datei zweimal in einer Auswahl ─────────────


def test_dieselbe_datei_in_derselben_rolle_behaelt_zeile_und_kennung(db_url, grenzen):
    """Vorher löschte das zweite Hochladen die erste Zeile; die Antwort des Widgets nannte beide
    Kennungen, die erste war tot."""
    from boerdi.db.models import DokumentUpload
    from boerdi.services.dokumente import ablage

    angaben = {"titel": "Linsen", "schlagworte": ["Optik"]}

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            erst = await _neu(s, "Linsen.pdf", rolle="inhalt", angaben=angaben)
            await s.commit()
            vorher = await ablage.lesen(s, _SID, erst, None)
            frist, erstellt = vorher.verfaellt_am, vorher.erstellt
        async with sitzungen() as s:
            # diesmal ohne Kurzangaben (das LLM fiel aus): die des gleichen Textes bleiben
            zweit = await _neu(s, "Linsen.pdf", rolle="inhalt")
            await s.commit()
        async with sitzungen() as s:
            neue = {"titel": "Neu"}
            dritt = await _neu(s, "Linsen.pdf", rolle="inhalt", angaben=neue)
            zwischen = ablage.angaben(await s.get(DokumentUpload, dritt))
            await s.rollback()                       # zurückgerollt gilt der Stand davor
        async with sitzungen() as s:
            alle = await ablage.alle_lesbaren(s, _SID, None, rolle=None)
        return erst, zweit, dritt, zwischen, frist, erstellt, alle

    erst, zweit, dritt, zwischen, frist, erstellt, alle = _lauf(db_url, ablauf)
    assert erst == zweit == dritt
    assert zwischen == {"titel": "Neu"}
    assert [z.id for z in alle] == [erst]
    assert ablage.rolle(alle[0]) == "inhalt" and ablage.angaben(alle[0]) == angaben
    assert alle[0].verfaellt_am > frist and alle[0].erstellt == erstellt


def test_dieselbe_datei_in_zwei_rollen_sind_zwei_zeilen(db_url, grenzen):
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            ids = [await _neu(s, "Plan.pdf", rolle=r) for r in ("struktur", "inhalt", "beides")]
            await s.commit()
            wieder = [await _neu(s, "Plan.pdf", rolle=r) for r in ("struktur", "inhalt", "beides")]
            await s.commit()
            strukturen = [z.id for z in await ablage.alle_lesbaren(s, _SID, None)]
            inhalte = [z.id for z in await ablage.alle_lesbaren(s, _SID, None, rolle="inhalt")]
        return ids, wieder, strukturen, inhalte

    ids, wieder, strukturen, inhalte = _lauf(db_url, ablauf)
    assert len(set(ids)) == 3 and wieder == ids
    assert strukturen == [ids[0], ids[2]] and inhalte == [ids[1], ids[2]]


def test_eine_zeile_ohne_rolle_gilt_als_strukturdokument(db_url, grenzen):
    """Zeilen von vor Paket U tragen keine Rolle im Befund."""
    async def ablauf(sitzungen):
        async with sitzungen() as s:
            alt = await _neu(s, "Plan.pdf")
            await s.execute(text("UPDATE dokument_uploads SET befund = befund - 'rolle' "
                                 "WHERE id = :k"), {"k": alt})
            await s.commit()
        async with sitzungen() as s:
            als_inhalt = await _neu(s, "Plan.pdf", rolle="inhalt")
            als_struktur = await _neu(s, "Plan.pdf")
            await s.commit()
        return alt, als_inhalt, als_struktur

    alt, als_inhalt, als_struktur = _lauf(db_url, ablauf)
    assert als_struktur == alt and als_inhalt != alt


def test_die_vorab_pruefung_kennt_die_rolle(db_url, grenzen):
    from boerdi.services.dokumente import ablage

    grenzen(dateien=1)

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await _neu(s, "Plan.pdf")
            await s.commit()
            return [await ablage.grenze_vorab(s, _SID, block_id="b0000001", name="Plan.pdf",
                                              groesse=10, rolle=r) for r in ("struktur", "inhalt")]

    assert _lauf(db_url, ablauf) == [None, "grenze_anzahl"]


def test_eine_abgelaufene_zeile_geht_auch_bei_derselben_datei_vorher_weg(db_url, grenzen):
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            alt = await _neu(s, "Plan.pdf")
            await s.execute(text("UPDATE dokument_uploads SET verfaellt_am = now() - "
                                 "interval '1 h' WHERE id = :k"), {"k": alt})
            await s.commit()
            neu = await _neu(s, "Plan.pdf")
            await s.commit()
            return alt, neu, [z.id for z in await ablage.alle_lesbaren(s, _SID, None)]

    alt, neu, ids = _lauf(db_url, ablauf)
    assert neu != alt and ids == [neu]


def test_zwei_gleichzeitige_uploads_derselben_datei_ergeben_eine_zeile(db_url, grenzen):
    """Das Widget lädt mehrere Dateien zugleich hoch — die Sperre der Sitzung reiht sie auf."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async def einer():
            async with sitzungen() as s:
                kennung = await _neu(s, "Plan.pdf")
                await asyncio.sleep(0.05)            # die Sperre hält bis zum Festschreiben
                await s.commit()
                return kennung

        kennungen = await asyncio.gather(einer(), einer())
        async with sitzungen() as s:
            return kennungen, [z.id for z in await ablage.alle_lesbaren(s, _SID, None)]

    kennungen, ids = _lauf(db_url, ablauf)
    assert kennungen[0] == kennungen[1] and ids == [kennungen[0]]


@pytest.mark.parametrize("loeschen_zuerst", [True, False])
def test_loeschen_und_erneutes_hochladen_zugleich(db_url, grenzen, loeschen_zuerst):
    """``loeschen`` nimmt die Sperre der Sitzung nicht. Wer zuerst die Zeile hat, gewinnt: hält das
    Löschen sie, legt ``speichern`` danach neu an (nie eine tote Kennung); hält ``speichern`` sie,
    löscht das Löschen die aufgefrischte Zeile."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            alt = await _neu(s, "Plan.pdf")
            await s.commit()

        async def loeschen(s):
            await ablage.loeschen(s, _SID, alt)

        async def hochladen(s):
            return await _neu(s, "Plan.pdf")

        erst, dann = (loeschen, hochladen) if loeschen_zuerst else (hochladen, loeschen)
        async with sitzungen() as s1, sitzungen() as s2:
            a = await erst(s1)
            zweiter = asyncio.create_task(dann(s2))
            await asyncio.sleep(0.3)
            assert not zweiter.done()                 # wartet auf die Zeile
            await s1.commit()
            c = await asyncio.wait_for(zweiter, 10)
            await s2.commit()
        async with sitzungen() as s:
            return alt, a or c, [z.id for z in await ablage.alle_lesbaren(s, _SID, None)]

    alt, neu, ids = _lauf(db_url, ablauf)
    if loeschen_zuerst:
        assert neu != alt and ids == [neu]
    else:
        assert neu == alt and ids == []
