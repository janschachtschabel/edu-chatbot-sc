"""Paket U3-2a: Ablage hochgeladener Dokumente — gegen das echte Postgres (Migration 0017)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from tests import pg_utils

pytestmark = [
    pytest.mark.pg,
    pytest.mark.skipif(not pg_utils.pg_available(), reason=pg_utils.SKIP_REASON),
]

_DB = "boerdi_u32_dokument_ablage"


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
                for sid in ("sitzung-eins-0001", "sitzung-zwei-0002"):
                    await s.execute(text("INSERT INTO sessions (session_id) VALUES (:s) "
                                         "ON CONFLICT DO NOTHING"), {"s": sid})
                    # Paket U1: über der Grenze wird abgewiesen statt verdrängt — jeder Test
                    # beginnt ohne die Dokumente der vorigen (die Datenbank gilt je Modul)
                    await s.execute(text("DELETE FROM dokument_uploads WHERE session_id = :s"),
                                    {"s": sid})
                await s.commit()
            return await ablauf(sitzungen)
        finally:
            await engine.dispose()
    return asyncio.run(huelle())


def _neu(s: AsyncSession, sid="sitzung-eins-0001", aufrufer=None, name="Lehrplan.pdf"):
    from boerdi.services.dokumente import ablage

    return ablage.speichern(s, session_id=sid, block_id="b0000001", aufrufer=aufrufer, name=name,
                            format="pdf", groesse=10, befund={"seiten": 1}, gliederung=[],
                            markdown="# A", ttl_h=24)


def test_speichern_lesen_nur_in_derselben_sitzung_und_fuer_denselben_aufrufer(db_url):
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            kennung = await _neu(s, aufrufer="person-a")
            await s.commit()
        async with sitzungen() as s:
            gleich = await ablage.lesen(s, "sitzung-eins-0001", kennung, "person-a")
            fremd = await ablage.lesen(s, "sitzung-zwei-0002", kennung, "person-a")
            andere = await ablage.lesen(s, "sitzung-eins-0001", kennung, "person-b")
            aktuell = await ablage.aktuelles(s, "sitzung-eins-0001", "person-a")
        return gleich, fremd, andere, aktuell

    gleich, fremd, andere, aktuell = _lauf(db_url, ablauf)
    assert gleich is not None and gleich.markdown == "# A"
    assert fremd is None and andere is None
    assert aktuell is not None and aktuell.id == gleich.id


def test_tg3e_mehrere_dokumente_je_sitzung_ueber_der_grenze_abgewiesen(db_url):
    """Plan 2026-11-16, TG-3e: mehrere Strukturdokumente je Sitzung, gelesen je Kennung oder alle
    in Lesereihenfolge. Altes Soll „ein sechstes ersetzt das älteste“ — seit Paket U1 (Plan
    2026-11-17) wird über der Grenze (``lokal_max_dateien``, Vorgabe 10) abgewiesen."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await ablage.der_sitzung_loeschen(s, "sitzung-zwei-0002")
            kennungen = []
            for n in range(ablage.max_je_sitzung()):
                kennungen.append(await _neu(s, sid="sitzung-zwei-0002", name=f"d{n}.pdf"))
                await s.commit()
            with pytest.raises(ablage.GrenzeErreicht):
                await _neu(s, sid="sitzung-zwei-0002", name="zuviel.pdf")
            await s.rollback()
            alle = await ablage.alle_lesbaren(s, "sitzung-zwei-0002", None)
            erstes = await ablage.lesen(s, "sitzung-zwei-0002", kennungen[0], None)
            juengstes = await ablage.aktuelles(s, "sitzung-zwei-0002", None)
            return kennungen, alle, erstes, juengstes

    kennungen, alle, erstes, juengstes = _lauf(db_url, ablauf)
    assert ablage_max() == 10
    assert [z.id for z in alle] == kennungen
    assert erstes is not None
    assert juengstes is not None and juengstes.id == kennungen[-1]


def ablage_max() -> int:
    from boerdi.services.dokumente import ablage

    return ablage.max_je_sitzung()


def test_tg3e_anmeldung_uebernimmt_alle_anonymen_dokumente_der_sitzung(db_url):
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await ablage.der_sitzung_loeschen(s, "sitzung-eins-0001")
            a = await _neu(s, name="a.pdf")
            b = await _neu(s, name="b.pdf")
            await s.commit()
        async with sitzungen() as s:
            fuer_person = await ablage.alle_fuer_aufrufer(s, "sitzung-eins-0001", "person-c")
            await s.commit()
            anonym = await ablage.alle_fuer_aufrufer(s, "sitzung-eins-0001", None)
            await ablage.der_sitzung_loeschen(s, "sitzung-eins-0001")
            await s.commit()
        return a, b, fuer_person, anonym

    a, b, fuer_person, anonym = _lauf(db_url, ablauf)
    assert [z.id for z in fuer_person] == [a, b]
    assert all(z.aufrufer == "person-c" for z in fuer_person)
    assert anonym == []


def test_abgelaufen_ist_sofort_unlesbar_und_wird_aufgeraeumt(db_url):
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            kennung = await _neu(s)
            await s.execute(text("UPDATE dokument_uploads SET verfaellt_am = now() - "
                                 "interval '1 h' WHERE id = :k"), {"k": kennung})
            await s.commit()
            lesbar = await ablage.lesen(s, "sitzung-eins-0001", kennung, None)
        geloescht = await ablage.verfallene_loeschen(sitzungen, datetime.now(UTC))
        async with sitzungen() as s:
            rest = (await s.execute(text("SELECT count(*) FROM dokument_uploads WHERE id = :k"),
                                    {"k": kennung})).scalar_one()
        return lesbar, geloescht, rest

    lesbar, geloescht, rest = _lauf(db_url, ablauf)
    assert lesbar is None and geloescht >= 1 and rest == 0


def test_beruehren_verlaengert_und_loeschen_entfernt(db_url):
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            kennung = await _neu(s)
            await s.commit()
            vorher = (await ablage.lesen(s, "sitzung-eins-0001", kennung, None)).verfaellt_am
            await ablage.beruehren(s, kennung, ttl_h=48)
            await s.commit()
            nachher = (await ablage.lesen(s, "sitzung-eins-0001", kennung, None)).verfaellt_am
            await ablage.loeschen(s, "sitzung-zwei-0002", kennung)   # fremde Sitzung: nichts
            await s.commit()
            bleibt = await ablage.lesen(s, "sitzung-eins-0001", kennung, None)
            await ablage.loeschen(s, "sitzung-eins-0001", kennung)
            await s.commit()
            weg = await ablage.lesen(s, "sitzung-eins-0001", kennung, None)
        return vorher, nachher, bleibt, weg

    vorher, nachher, bleibt, weg = _lauf(db_url, ablauf)
    assert nachher - vorher > timedelta(hours=20)
    assert bleibt is not None and weg is None


def test_mit_der_sitzung_verschwindet_das_dokument(db_url):
    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await s.execute(text("INSERT INTO sessions (session_id) VALUES ('sitzung-weg-00003')"))
            kennung = await _neu(s, sid="sitzung-weg-00003")
            await s.commit()
            await s.execute(text("DELETE FROM sessions WHERE session_id = 'sitzung-weg-00003'"))
            await s.commit()
            return (await s.execute(text("SELECT count(*) FROM dokument_uploads WHERE id = :k"),
                                    {"k": kennung})).scalar_one()

    assert _lauf(db_url, ablauf) == 0


def _vorgang_mit_dokument(s, kennung, sid="sitzung-eins-0001", gross=False):
    from boerdi.services import vorgaenge

    async def anlegen():
        v = await vorgaenge.anlegen(s, aufrufer=f"sitzung:{sid}", session_id=sid, titel="T",
                                    zweck="sammlungsstruktur", tage=3)
        wert = {"ref": f"dokument:{kennung}", "name": "Lehrplan.pdf", "format": "pdf",
                "befund": {"seiten": 1, **({"x": "y" * 9000} if gross else {})}}
        v = await vorgaenge.teil_setzen(s, v, "document", typ="wlo.dokument@1", wert=wert,
                                        zusammenfassung="Lehrplan.pdf, 3 Abschnitte", tage=3)
        return await vorgaenge.teil_setzen(s, v, "draft", typ="t", wert={"a": 1},
                                           zusammenfassung="", tage=3)
    return anlegen()


def _teile(s, vid):
    return s.execute(text("SELECT akte->'teile' FROM vorgaenge WHERE id = :k"), {"k": vid})


def test_querschnitt_mit_dem_dokument_geht_sein_teil_im_vorgang(db_url):
    """Querschnitts-Review 2026-11-06 (Datenschutz): Name und Befund des Dokuments überdauerten im
    Teil ``document`` dessen 24 h und das Löschen — jetzt gehen sie mit (der Entwurf bleibt)."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            geloescht_k = await _neu(s)
            v1 = await _vorgang_mit_dokument(s, geloescht_k)
            await s.commit()
            await ablage.loeschen(s, "sitzung-eins-0001", geloescht_k)
            await s.commit()
            nach_loeschen = (await _teile(s, v1.id)).scalar_one()
        async with sitzungen() as s:
            verfallen_k = await _neu(s, sid="sitzung-zwei-0002")
            v2 = await _vorgang_mit_dokument(s, verfallen_k, sid="sitzung-zwei-0002", gross=True)
            await s.execute(text("UPDATE dokument_uploads SET verfaellt_am = now() - "
                                 "interval '1 h' WHERE id = :k"), {"k": verfallen_k})
            await s.commit()
        await ablage.verfallene_loeschen(sitzungen, datetime.now(UTC))
        async with sitzungen() as s:
            nach_verfall = (await _teile(s, v2.id)).scalar_one()
            reste = (await s.execute(text("SELECT count(*) FROM vorgang_ablage WHERE "
                                          "vorgang_id = :k AND schluessel LIKE 'document@%'"),
                                     {"k": v2.id})).scalar_one()
        return nach_loeschen, nach_verfall, reste

    nach_loeschen, nach_verfall, reste = _lauf(db_url, ablauf)
    assert "document" not in nach_loeschen and "draft" in nach_loeschen
    assert "document" not in nach_verfall and "draft" in nach_verfall and reste == 0


def test_erneutes_hochladen_laesst_den_teil_im_vorgang_gueltig(db_url):
    """Review der UI-Module 25.12.2026, Punkt 2: dasselbe Dokument noch einmal behält Zeile und
    Kennung — der Teil ``document``, der darauf zeigt, bleibt (altes Soll: ersetzt, Teil weg)."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await ablage.der_sitzung_loeschen(s, "sitzung-eins-0001")
            alt = await _neu(s)
            v = await _vorgang_mit_dokument(s, alt)
            await s.commit()
            wieder = await _neu(s)                          # dasselbe Dokument noch einmal
            await s.commit()
            return alt, wieder, (await _teile(s, v.id)).scalar_one()

    alt, wieder, teile = _lauf(db_url, ablauf)
    assert wieder == alt
    assert teile["document"]["wert"]["ref"] == f"dokument:{alt}" and "draft" in teile


def test_ein_inzwischen_neues_dokument_bleibt_beim_entfernen(db_url):
    """Nachprüfung, Befund 5: unter der Sperre geht ``document`` nur, wenn es noch auf eines der
    entfernten Dokumente zeigt."""
    from boerdi.services import vorgaenge_dokumente

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            neu = await _neu(s, name="Neu.pdf")
            v = await _vorgang_mit_dokument(s, neu)
            await s.commit()
            # gewählt für ein altes Dokument, unter der Sperre trägt der Vorgang schon das neue
            zahl = await vorgaenge_dokumente._entfernen_unter_sperre(s, v.id, {"dokument:alt-weg"})
            await s.commit()
            return zahl, (await _teile(s, v.id)).scalar_one()

    zahl, teile = _lauf(db_url, ablauf)
    assert zahl is False and "document" in teile


def test_der_aufbewahrungslauf_raeumt_verwaiste_dokument_teile(db_url):
    """Review Q3, Befund 7: ein Teil, dessen Dokument auf anderem Weg ging (Sitzung gelöscht,
    Kaskade), bleibt nicht stehen."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            klein = await _vorgang_mit_dokument(s, "00000000-0000-0000-0000-000000000000")
            gross = await _vorgang_mit_dokument(s, "00000000-0000-0000-0000-000000000001",
                                                gross=True)
            await s.commit()
        await ablage.verfallene_loeschen(sitzungen, datetime.now(UTC))
        async with sitzungen() as s:
            reste = (await s.execute(text("SELECT count(*) FROM vorgang_ablage WHERE "
                                          "vorgang_id = :k AND schluessel LIKE 'document@%'"),
                                     {"k": gross.id})).scalar_one()
            return ((await _teile(s, klein.id)).scalar_one(),
                    (await _teile(s, gross.id)).scalar_one(), reste)

    klein, gross, reste = _lauf(db_url, ablauf)
    assert "document" not in klein and "draft" in klein
    assert "document" not in gross and reste == 0


def test_tb_e1_ein_anonymes_dokument_geht_an_die_person_die_sich_anmeldet(db_url):
    """Plan 2026-11-10, TB-E1 (Nutzer-Entscheid N2): ein anonym gelesenes Dokument liegt im
    Zwischenspeicher des Chatbots und gehört der Person, die sich in DERSELBEN Sitzung anmeldet und
    damit arbeitet — nie einer anderen Person, und nach dem Abmelden nicht wieder anonym."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await ablage.der_sitzung_loeschen(s, "sitzung-eins-0001")   # Reste früherer Tests
            kennung = await _neu(s, sid="sitzung-zwei-0002", aufrufer=None)
            await s.commit()
        async with sitzungen() as s:
            fremde_sitzung = await ablage.zuschreiben(s, "sitzung-eins-0001", "person-a")
            uebernommen = await ablage.zuschreiben(s, "sitzung-zwei-0002", "person-a")
            await s.commit()
        async with sitzungen() as s:
            nochmal = await ablage.zuschreiben(s, "sitzung-zwei-0002", "person-b")
            fuer_a = await ablage.aktuelles(s, "sitzung-zwei-0002", "person-a")
            fuer_b = await ablage.aktuelles(s, "sitzung-zwei-0002", "person-b")
            anonym = await ablage.aktuelles(s, "sitzung-zwei-0002", None)
        return kennung, fremde_sitzung, uebernommen, nochmal, fuer_a, fuer_b, anonym

    kennung, fremde_sitzung, uebernommen, nochmal, fuer_a, fuer_b, anonym = _lauf(db_url, ablauf)
    assert fremde_sitzung is None
    assert uebernommen is not None and uebernommen.id == kennung
    assert uebernommen.aufrufer == "person-a"
    assert nochmal is None                       # gehört schon person-a — nie umgeschrieben
    assert fuer_a is not None and fuer_a.id == kennung
    assert fuer_b is None and anonym is None     # abmelden gibt es nicht wieder frei


def test_tb_e1_ein_abgelaufenes_anonymes_dokument_wird_nicht_uebernommen(db_url):
    from sqlalchemy import update

    from boerdi.db.models import DokumentUpload
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            kennung = await _neu(s, sid="sitzung-eins-0001", aufrufer=None)
            await s.execute(update(DokumentUpload).where(DokumentUpload.id == kennung)
                            .values(verfaellt_am=datetime.now(UTC) - timedelta(minutes=1)))
            await s.commit()
        async with sitzungen() as s:
            return await ablage.zuschreiben(s, "sitzung-eins-0001", "person-a")

    assert _lauf(db_url, ablauf) is None


def test_tb_e1_review_3_fuer_aufrufer_gegen_postgres(db_url):
    """Review TB-E1, Befund 3: der eine Leseweg des Zuges gegen das echte Postgres — anonym
    gelesen, angemeldet übernommen, danach weiter ihrs; eine andere Person und anonym sehen
    nichts."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            kennung = await _neu(s, sid="sitzung-eins-0001", aufrufer=None)
            await s.commit()
        async with sitzungen() as s:
            erst = await ablage.fuer_aufrufer(s, "sitzung-eins-0001", "person-a")
            await s.commit()
        async with sitzungen() as s:
            nochmal = await ablage.fuer_aufrufer(s, "sitzung-eins-0001", "person-a")
            andere = await ablage.fuer_aufrufer(s, "sitzung-eins-0001", "person-b")
            anonym = await ablage.fuer_aufrufer(s, "sitzung-eins-0001", None)
        return kennung, erst, nochmal, andere, anonym

    kennung, erst, nochmal, andere, anonym = _lauf(db_url, ablauf)
    assert erst is not None and erst.id == kennung and erst.aufrufer == "person-a"
    assert nochmal is not None and nochmal.id == kennung
    assert andere is None and anonym is None


def _vorgang_mit_strukturdokumenten(s, refs, sid="sitzung-eins-0001"):
    from boerdi.services import vorgaenge
    from boerdi.services.dokumente import strukturdokument_teil as sd

    async def anlegen():
        v = await vorgaenge.anlegen(s, aufrufer=f"sitzung:{sid}", session_id=sid, titel="T",
                                    zweck="bereitstellen", tage=3)
        liste = [sd.chatbot(r, f"{r[:4]}.pdf") for r in refs]
        wert = sd.wert(liste)
        return await vorgaenge.teil_setzen(s, v, sd.TEIL, typ=sd.TYP, wert=wert,
                                           zusammenfassung=sd.zusammenfassung(wert["dokumente"]),
                                           tage=3)
    return anlegen()


def test_tg3d_mit_dem_dokument_geht_sein_eintrag_im_teil_strukturdokument(db_url):
    """Plan 2026-11-16, TG-3d (Datenschutz wie beim Teil ``document``): löscht die Person ein
    Dokument, verschwindet sein Eintrag; die übrigen bleiben. Geht das letzte, geht der Teil."""
    from boerdi.services.dokumente import ablage

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            await ablage.der_sitzung_loeschen(s, "sitzung-eins-0001")
            a = await _neu(s, name="a.pdf")
            b = await _neu(s, name="b.pdf")
            v = await _vorgang_mit_strukturdokumenten(s, [a, b])
            await s.commit()
            await ablage.loeschen(s, "sitzung-eins-0001", a)
            await s.commit()
            nach_einem = (await _teile(s, v.id)).scalar_one()
            await ablage.loeschen(s, "sitzung-eins-0001", b)
            await s.commit()
            nach_beiden = (await _teile(s, v.id)).scalar_one()
        return b, nach_einem, nach_beiden

    b, nach_einem, nach_beiden = _lauf(db_url, ablauf)
    eintraege = nach_einem["strukturdokument"]["wert"]["dokumente"]
    assert [e["ref"] for e in eintraege] == [f"dokument:{b}"]
    assert nach_einem["strukturdokument"]["zusammenfassung"].startswith("1 Strukturdokument")
    assert "strukturdokument" not in nach_beiden


def test_tg3d_der_aufbewahrungslauf_raeumt_verwaiste_eintraege(db_url):
    from boerdi.services.dokumente import ablage

    weg = "00000000-0000-4000-8000-0000000000aa"
    knoten = "11111111-2222-3333-4444-555555555555"

    async def ablauf(sitzungen):
        async with sitzungen() as s:
            from boerdi.services import vorgaenge
            from boerdi.services.dokumente import strukturdokument_teil as sd

            v = await _vorgang_mit_strukturdokumenten(s, [weg])
            wert = sd.wert([sd.chatbot(weg, "weg.pdf"), sd.wlo(knoten, "lehrplan.pdf")])
            v = await vorgaenge.teil_setzen(s, v, sd.TEIL, typ=sd.TYP, wert=wert,
                                            zusammenfassung="", tage=3)
            await s.commit()
        await ablage.verfallene_loeschen(sitzungen, datetime.now(UTC))
        async with sitzungen() as s:
            return (await _teile(s, v.id)).scalar_one()

    teile = _lauf(db_url, ablauf)
    assert [e["ref"] for e in teile["strukturdokument"]["wert"]["dokumente"]] == [knoten]
