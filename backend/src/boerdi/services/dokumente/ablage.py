"""Ablage hochgeladener Dokumente (Paket U3-2a, Plan 2026-11-04 §16.6).

Tabelle ``dokument_uploads``. Plan 2026-11-16, TG-3e (Nutzer: „aus einem oder mehreren
Strukturdokumenten“): mehrere lesbare Dokumente je Sitzung (seit Paket U bis
:func:`max_je_sitzung`, siehe unten; vorher: ein Dokument je Sitzung, ein neues ersetzte das alte).
Review TG-3d–f, MINOR 5: vorher gehen die abgelaufenen der Sitzung; dasselbe Dokument in
derselben Rolle noch einmal (erneutes Hochladen, dieselbe Datei zweimal in einer Auswahl) behält
seine Zeile und Kennung (Review 25.12.2026). Gelesen wird je Kennung oder alle zusammen
(:func:`alle_fuer_aufrufer`), nur in derselben Sitzung und — bei
angemeldeten Personen — unter demselben Kennzeichen; anonym gelesene Dokumente übernimmt die
Person, die sich in derselben Sitzung anmeldet (:func:`zuschreiben`, TB-E1). Eine abgelaufene
Zeile (``verfaellt_am`` vorbei) ist sofort unlesbar; physisch weg ist sie nach dem
Aufbewahrungslauf (:func:`verfallene_loeschen`). Kennungen uuid4.

Plan 2026-11-17, Paket U (E8/E13, „Hier im Chat“): auch **Inhalte** liegen hier (Rolle ``inhalt``,
mit Kurzangaben aus ``inhalt_angaben``). Rolle und Angaben stehen im Befund (``befund.rolle``,
``befund.angaben``; ohne Rolle = Strukturdokument, wie vor U) — keine Migration. Die Lesewege der
Strukturdokumente sehen nur Rolle ``struktur`` (Argument ``rolle``, Vorgabe); ``dokument_lesen``
sieht beide. Plan 2026-11-20, P1: ``beides`` (Gliederung und Material) sehen beide Lesewege.
Die Grenzen je Sitzung (Anzahl, Gesamtgröße) aus dem Studio (``lokal_max_dateien``,
``lokal_max_mb_gesamt``) zählen alle Rollen; darüber weist :func:`speichern` ab
(:class:`GrenzeErreicht`) — es verdrängt nichts mehr (vorher ersetzte ein sechstes das älteste).
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Final

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from boerdi.db.models import DokumentUpload
from boerdi.services import vorgaenge_dokumente
from boerdi.services.config_loader.upload import load_upload_config
from boerdi.ui_module.rollen import BEIDES, GLIEDERUNG, MATERIAL

ROLLE_STRUKTUR: Final = "struktur"
ROLLE_INHALT: Final = "inhalt"
_MIB: Final = 1024 * 1024


class GrenzeErreicht(Exception):  # noqa: N818 — fachlicher Name, wie ``VorgangKonflikt``
    """Paket U1: die Sitzung hat ihre Grenze erreicht — ``code`` ist ``grenze_anzahl`` oder
    ``grenze_gesamt`` (der Endpunkt gibt ihn als ``detail``)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def max_je_sitzung() -> int:
    """Paket U1: so viele Dokumente hält eine Sitzung höchstens (Studio ``lokal_max_dateien``;
    vorher fest 5 Strukturdokumente, TG-3e)."""
    return load_upload_config().lokal_max_dateien


def max_bytes_je_sitzung() -> int:
    """Paket U1: so viele Bytes (Rohgröße) zusammen (Studio ``lokal_max_mb_gesamt``)."""
    return load_upload_config().lokal_max_mb_gesamt * _MIB


def _gespeicherte_rolle(rolle: object) -> str:
    """P1 (Plan 2026-11-20): ``inhalt`` und ``beides`` bleiben, alles andere ist ein
    Strukturdokument (Stand vor U)."""
    return rolle if isinstance(rolle, str) and rolle in (ROLLE_INHALT, BEIDES) else ROLLE_STRUKTUR


def rolle(zeile: DokumentUpload) -> str:
    """Rolle eines gespeicherten Dokuments — ohne Angabe ein Strukturdokument (Stand vor U)."""
    return _gespeicherte_rolle((zeile.befund or {}).get("rolle"))


def angaben(zeile: DokumentUpload) -> dict[str, Any] | None:
    """Die Kurzangaben eines gelesenen Inhalts (``inhalt_angaben``) — ``None`` ohne."""
    wert = (zeile.befund or {}).get("angaben")
    return wert if isinstance(wert, dict) else None


def _jetzt() -> datetime:
    return datetime.now(UTC)


async def speichern(s: AsyncSession, *, session_id: str, block_id: str, aufrufer: str | None,
                    name: str, format: str, groesse: int, befund: dict[str, Any],
                    gliederung: list[dict[str, Any]], markdown: str, ttl_h: float,
                    rolle: str = ROLLE_STRUKTUR, angaben: dict[str, Any] | None = None) -> str:
    """Speichert ein Dokument der Sitzung; gibt die Kennung zurück. Paket U1: über den Grenzen
    der Sitzung (:func:`max_je_sitzung`, :func:`max_bytes_je_sitzung`) wirft es
    :class:`GrenzeErreicht` (der Aufrufer rollt zurück). Was abgelaufen ist, geht vorher — samt
    seinem Teil in Vorgängen (Review Q3, Befund 7). Liegt dasselbe Dokument in derselben Rolle schon
    da, wird seine Zeile aufgefrischt und ihre Kennung zurückgegeben. Der Aufrufer schreibt die
    Transaktion fest."""
    # TG-3e: zwei Uploads derselben Sitzung zugleich zählen nacheinander — sonst blieben sechs
    # liegen (die Eindeutigkeit der Sitzung, die das vorher regelte, ist weg; Migration 0023).
    await s.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"dokumente:{session_id}"))))
    jetzt = _jetzt()
    # Review TG-3d–f, MINOR 5: was ohnehin weg ist, verdrängt nichts
    weg = list((await s.execute(
        delete(DokumentUpload).where(DokumentUpload.session_id == session_id,
                                     DokumentUpload.verfaellt_am <= jetzt)
        .returning(DokumentUpload.id))).scalars())
    befund = {**befund, "rolle": _gespeicherte_rolle(rolle)}
    if angaben is not None:
        befund["angaben"] = angaben
    verfaellt_am = jetzt + timedelta(hours=ttl_h)
    # Dasselbe Dokument noch einmal (erneutes Hochladen nach einem Netzfehler, dessen Antwort
    # verloren ging, oder dieselbe Datei zweimal in einer Auswahl): derselbe Aufrufer, dasselbe
    # Feld, gleicher Name, gleiche Größe, gleiche Rolle und — Nachprüfung, MINOR 3 — gleicher Text.
    # Review 25.12.2026: die Zeile bleibt. Löschen und neu Anlegen machte ihre Kennung tot, auf die
    # die Antwort des Widgets und Teile in Vorgängen schon zeigen. Gesperrt gelesen: ein
    # gleichzeitiges ``loeschen`` (ohne die Sperre der Sitzung) ist danach vorbei — dann neu.
    vorhanden = (await s.execute(
        select(DokumentUpload)
        .where(DokumentUpload.session_id == session_id, _gleicher_aufrufer(aufrufer),
               _gleiche_datei(block_id, name, groesse, rolle),
               func.md5(DokumentUpload.markdown)
               == hashlib.md5(markdown.encode(), usedforsecurity=False).hexdigest())
        .order_by(DokumentUpload.erstellt, DokumentUpload.id).limit(1)
        .with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    # Erst nach der Sperre auf der Zeile — Dokument vor Vorgang, wie ``loeschen``. (Umgekehrt geht
    # nur ``arbeitsstand``: es hält den Vorgang und schreibt nach einer Anmeldung Dokumente zu,
    # :func:`zuschreiben`. Eine Verklemmung dort löst Postgres, ein Zug bricht ab.)
    if weg:
        await vorgaenge_dokumente.dokument_teile_entfernen(s, weg)
    if vorhanden is not None:
        # Kamen diesmal keine Kurzangaben zustande, gelten die des gleichen Textes weiter
        if "angaben" not in befund and "angaben" in vorhanden.befund:
            befund["angaben"] = vorhanden.befund["angaben"]
        vorhanden.befund = befund
        vorhanden.gliederung = gliederung
        vorhanden.genutzt = jetzt
        vorhanden.verfaellt_am = verfaellt_am
        await s.flush()
        return vorhanden.id
    # Paket U1: gezählt wird die ganze Sitzung (beide Rollen, jeder Aufrufer), unter der Sperre
    anzahl, belegt = (await s.execute(
        select(func.count(), func.coalesce(func.sum(DokumentUpload.groesse), 0))
        .where(DokumentUpload.session_id == session_id))).one()
    if anzahl >= max_je_sitzung():
        raise GrenzeErreicht("grenze_anzahl")
    if int(belegt) + groesse > max_bytes_je_sitzung():
        raise GrenzeErreicht("grenze_gesamt")
    kennung = str(uuid.uuid4())
    s.add(DokumentUpload(id=kennung, session_id=session_id, block_id=block_id, aufrufer=aufrufer,
                         name=name, format=format, groesse=groesse, befund=befund,
                         gliederung=gliederung, markdown=markdown, erstellt=jetzt, genutzt=jetzt,
                         verfaellt_am=verfaellt_am))
    await s.flush()
    return kennung


async def grenze_vorab(s: AsyncSession, session_id: str, *, block_id: str, name: str,
                       groesse: int, rolle: str = ROLLE_STRUKTUR) -> str | None:
    """Paket U1: die Grenzen der Sitzung VOR Umwandlung und LLM prüfen (ohne Sperre, spart Arbeit)
    — der Code oder ``None``. Verbindlich prüft :func:`speichern` unter der Sperre. Ein Dokument
    gleichen Felds, Namens, gleicher Größe und Rolle zählt nicht (erneutes Hochladen behält seine
    Zeile)."""
    gleich = _gleiche_datei(block_id, name, groesse, rolle)
    anzahl, belegt = (await s.execute(
        select(func.count(), func.coalesce(func.sum(DokumentUpload.groesse), 0))
        .where(DokumentUpload.session_id == session_id, DokumentUpload.verfaellt_am > _jetzt(),
               ~gleich))).one()
    if anzahl >= max_je_sitzung():
        return "grenze_anzahl"
    if int(belegt) + groesse > max_bytes_je_sitzung():
        return "grenze_gesamt"
    return None


async def belegung(s: AsyncSession, session_id: str) -> tuple[int, int]:
    """Review Paket U (19.11.), MAJOR 3: was die Sitzung schon hält — Anzahl und Rohgröße der nicht
    abgelaufenen Uploads (beide Rollen, jeder Aufrufer; wie :func:`speichern` zählt). Für das
    Angebot „Hier im Chat“ (``dienst_upload``); verbindlich bleibt :func:`speichern`."""
    anzahl, belegt = (await s.execute(
        select(func.count(), func.coalesce(func.sum(DokumentUpload.groesse), 0))
        .where(DokumentUpload.session_id == session_id,
               DokumentUpload.verfaellt_am > _jetzt()))).one()
    return int(anzahl), int(belegt)


def belegung_lader(s: AsyncSession, session_id: str):  # noqa: ANN201 — Lader für ``Umgebung``
    """:func:`belegung` erst bei Bedarf (nur der Upload-Dienst fragt)."""
    async def laden() -> tuple[int, int]:
        return await belegung(s, session_id)
    return laden


def _gleicher_aufrufer(aufrufer: str | None):  # noqa: ANN202 — SQLAlchemy-Ausdruck
    if aufrufer is None:
        return DokumentUpload.aufrufer.is_(None)
    return DokumentUpload.aufrufer == aufrufer


def _rolle_der_zeile():  # noqa: ANN202 — SQLAlchemy-Ausdruck
    """Wie :func:`rolle`: ohne Rolle im Befund ein Strukturdokument (Zeilen von vor U)."""
    return func.coalesce(DokumentUpload.befund["rolle"].astext, ROLLE_STRUKTUR)


def _gleiche_datei(block_id: str, name: str, groesse: int,  # noqa: ANN202 — SQLAlchemy-Ausdruck
                   rolle: str):
    """Dasselbe Feld, gleicher Name, gleiche Größe, gleiche Rolle — als Gliederung und als Material
    gewählt sind es zwei Zeilen (Review 25.12.2026)."""
    return ((DokumentUpload.block_id == block_id) & (DokumentUpload.name == name)
            & (DokumentUpload.groesse == groesse)
            & (_rolle_der_zeile() == _gespeicherte_rolle(rolle)))


def _lesbar(session_id: str, aufrufer: str | None,  # noqa: ANN202 — SQLAlchemy-Ausdruck
            rolle: str | None = None):
    bedingung = (DokumentUpload.session_id == session_id) & (DokumentUpload.verfaellt_am > _jetzt())
    if aufrufer is not None:
        bedingung &= DokumentUpload.aufrufer == aufrufer
    else:
        bedingung &= DokumentUpload.aufrufer.is_(None)
    if rolle is not None:
        # P1: ``beides`` gehört zu beiden Lesewegen — gefragt wird nach Strukturdokumenten bzw.
        # Inhalten
        werte = {ROLLE_STRUKTUR: GLIEDERUNG, ROLLE_INHALT: MATERIAL}.get(rolle, frozenset({rolle}))
        bedingung &= _rolle_der_zeile().in_(sorted(werte))
    return bedingung


async def lesen(s: AsyncSession, session_id: str, upload_id: str, aufrufer: str | None
                ) -> DokumentUpload | None:
    stmt = select(DokumentUpload).where(_lesbar(session_id, aufrufer),
                                        DokumentUpload.id == upload_id)
    return (await s.execute(stmt)).scalar_one_or_none()


async def alle_lesbaren(s: AsyncSession, session_id: str, aufrufer: str | None,
                        rolle: str | None = ROLLE_STRUKTUR) -> list[DokumentUpload]:
    """TG-3e: die lesbaren Dokumente der Sitzung für diesen Aufrufer, das älteste zuerst (die
    Reihenfolge, in der die Person sie hat lesen lassen). Paket U: nur diese ``rolle`` (Vorgabe
    Strukturdokumente; ``None`` = beide)."""
    stmt = (select(DokumentUpload).where(_lesbar(session_id, aufrufer, rolle))
            .order_by(DokumentUpload.erstellt, DokumentUpload.id))
    return list((await s.execute(stmt)).scalars())


async def aktuelles(s: AsyncSession, session_id: str, aufrufer: str | None
                    ) -> DokumentUpload | None:
    """Das jüngste lesbare Dokument — der Leseweg „das Dokument der Sitzung“ von vor TG-3e."""
    stmt = (select(DokumentUpload).where(_lesbar(session_id, aufrufer, ROLLE_STRUKTUR))
            .order_by(DokumentUpload.erstellt.desc(), DokumentUpload.id.desc()).limit(1))
    return (await s.execute(stmt)).scalar_one_or_none()


async def zuschreiben(s: AsyncSession, session_id: str, aufrufer: str
                      ) -> DokumentUpload | None:
    """Plan 2026-11-10, TB-E1 (Nutzer-Entscheid N2): Die anonym gelesenen Dokumente dieser Sitzung
    gehören ab jetzt der angemeldeten Person, die damit arbeitet. Nur noch lesbare Dokumente
    **ohne** Besitzerin derselben Sitzung — eines, das schon einer Person gehört, bleibt bei ihr.
    Abmelden gibt es nicht wieder frei (anonym liest nur ``aufrufer IS NULL``). TG-3e: alle auf
    einmal; zurück kommt das jüngste übernommene (``None``: keins). Der Aufrufer schreibt fest."""
    ergebnis = await s.execute(
        update(DokumentUpload).where(_lesbar(session_id, None))
        .values(aufrufer=aufrufer).returning(DokumentUpload))
    zeilen = sorted(ergebnis.scalars(), key=lambda z: (z.erstellt, z.id))
    return zeilen[-1] if zeilen else None


async def alle_fuer_aufrufer(s: AsyncSession, session_id: str, aufrufer: str | None,
                             rolle: str | None = ROLLE_STRUKTUR) -> list[DokumentUpload]:
    """TG-3e: die Dokumente der Sitzung für diesen Aufrufer — der eine Leseweg für den Zug (Lader,
    Teile ``document`` und ``strukturdokument``; Review TB-E1, Befund 1). Eine angemeldete Person
    übernimmt vorher die anonym gelesenen derselben Sitzung (:func:`zuschreiben`); hat ein
    paralleler Zug sie gerade übernommen, findet das Lesen danach sie trotzdem (Befund 2). Der
    Aufrufer schreibt fest."""
    if aufrufer is not None:
        await zuschreiben(s, session_id, aufrufer)
    return await alle_lesbaren(s, session_id, aufrufer, rolle)


async def nach_kennungen(s: AsyncSession, session_id: str, aufrufer: str | None,
                         kennungen: list[str]) -> list[DokumentUpload]:
    """Plan 2026-11-21, Review-Runde 3 (MINOR 6): nur die lesbaren Dokumente dieser Sitzung und
    dieses Aufrufers mit genau diesen Kennungen (beide Rollen) — ohne das Markdown aller übrigen zu
    laden. Wie :func:`alle_fuer_aufrufer` übernimmt eine angemeldete Person vorher die anonym
    gelesenen."""
    if not kennungen:
        return []
    if aufrufer is not None:
        await zuschreiben(s, session_id, aufrufer)
    stmt = (select(DokumentUpload).where(_lesbar(session_id, aufrufer, None),
                                         DokumentUpload.id.in_(kennungen))
            .order_by(DokumentUpload.erstellt, DokumentUpload.id))
    return list((await s.execute(stmt)).scalars())


async def fuer_aufrufer(s: AsyncSession, session_id: str, aufrufer: str | None
                       ) -> DokumentUpload | None:
    """Das jüngste Dokument der Sitzung für diesen Aufrufer (:func:`alle_fuer_aufrufer`) — der
    Leseweg „das Dokument“ von vor TG-3e, für den Teil ``document``. Der Aufrufer schreibt fest."""
    zeilen = await alle_fuer_aufrufer(s, session_id, aufrufer)
    return zeilen[-1] if zeilen else None


async def beruehren(s: AsyncSession, upload_id: str, *, ttl_h: float) -> None:
    """Nutzung vermerken: die Frist beginnt neu."""
    jetzt = _jetzt()
    await s.execute(update(DokumentUpload).where(DokumentUpload.id == upload_id)
                    .values(genutzt=jetzt, verfaellt_am=jetzt + timedelta(hours=ttl_h)))


async def loeschen(s: AsyncSession, session_id: str, upload_id: str) -> None:
    """Löscht nur in der eigenen Sitzung — eine fremde Kennung bewirkt nichts (verrät nichts). Der
    Teil ``document`` in Vorgängen geht mit (Querschnitts-Review 2026-11-06), ebenso der Eintrag in
    ``strukturdokument`` (TG-3d)."""
    weg = await s.execute(delete(DokumentUpload).where(DokumentUpload.id == upload_id,
                                                       DokumentUpload.session_id == session_id)
                          .returning(DokumentUpload.id))
    if ids := list(weg.scalars()):
        await vorgaenge_dokumente.dokument_teile_entfernen(s, ids)


async def der_sitzung_loeschen(s: AsyncSession, session_id: str) -> int:
    """„Arbeitsstand löschen“: alle Dokumente der Sitzung samt ihren Teilen in Vorgängen. Der
    Aufrufer schreibt fest."""
    weg = await s.execute(delete(DokumentUpload).where(DokumentUpload.session_id == session_id)
                          .returning(DokumentUpload.id))
    if ids := list(weg.scalars()):
        await vorgaenge_dokumente.dokument_teile_entfernen(s, ids)
    return len(ids)


async def verfallene_loeschen(sitzungen: async_sessionmaker[AsyncSession], jetzt: datetime) -> int:
    """Für den Aufbewahrungslauf: alle abgelaufenen Dokumente; Zahl der gelöschten."""
    async with sitzungen() as s:
        ergebnis = await s.execute(
            delete(DokumentUpload).where(DokumentUpload.verfaellt_am <= jetzt)
            .returning(DokumentUpload.id))
        ids = list(ergebnis.scalars())
        # Mit dem Dokument geht sein Teil in Vorgängen (Querschnitts-Review 2026-11-06) — auch
        # der eines Dokuments, das auf anderem Weg ging (Review Q3, Befund 7).
        await vorgaenge_dokumente.dokument_teile_entfernen(s, ids)
        await vorgaenge_dokumente.verwaiste_dokument_teile_entfernen(s)
        await s.commit()
    return len(ids)
