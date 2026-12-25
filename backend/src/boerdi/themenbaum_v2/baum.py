"""Zugriff auf die Daten eines Strukturentwurfs im Format v2 (Plan 2026-12-15, TV-3, NV-1…NV-3).

Seit TV-3 sind die Daten eines Entwurfsblocks (und der Teil ``draft``, die Vormerkung der Sitzung,
die Antwort der Person) ein **Baum v2** des Themenbaumgenerators (``schema.TopicTree``:
``metadata``, ``collection``, ``unassigned``), Dokumenttyp :data:`TYP`. Was nur der Chatbot
braucht, steht unter ``metadata.generation.boerdi`` (:data:`BOERDI`, NV-2)::

    quelle, quelle_block, thema, wurzel_wlo_id, gekuerzt, gelesen, uebernahme,
    wurzel_url, wurzel_mehr, entwurf_moeglich, nicht_lesbar   (Anzeigebaum, EF-2)
    fach, bildungsstufe, zielgruppe
                    Freitext ohne Vokabular-URI — ein Wert als Text, mehrere als Liste (MS-E1)
    inhalte         Nummer (str) → Name des Materials (``node_id`` steht als ``nodeId`` am Verweis)
    knoten          Schlüssel → {fundstelle?, abschnitte?, fach?} und aus dem Bestand
                    {inhalte_anzahl?, url?, mehr?, nicht_lesbar?} (:data:`BESTAND_FELDER`)
    ohne_texte      gemerkt ohne Beschreibungen/Schlagworte (``strukturentwurf_merken``)

Seit EF-B (Plan 2026-12-25) hat auch der Anzeigebaum ``ui_themenbaum`` dieses Format — ohne
``properties`` und andere leere Felder.

Jeder Punkt eines Entwurfs trägt in ``properties`` die **wirksamen** Vokabularwerte (eigene oder
die des Rahmens ``generation.frame``) — wie ``finalize`` des Generators.

TV-6 (Nutzer 15.12.): Entwürfe im alten Format ``wlo.sammlungsstruktur@1`` werden nicht mehr
verarbeitet — :func:`lesen` nimmt nur einen Baum v2, alles andere ist kein Entwurf (``None``).

Alle Leser gehen über dieses Modul (:func:`lesen`, :func:`punkte`, :func:`boerdi` …) statt die
Felder selbst zu kennen. Rein und ohne I/O.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2 import vokabular

#: TV-3: der Dokumenttyp des Teils ``draft`` (und der Blockdaten).
TYP: Final = "wlo.themenbaum@2"
#: Der Schlüssel der Chatbot-Angaben unter ``metadata.generation`` (NV-2).
BOERDI: Final = "boerdi"
#: Angaben eines Punkts über seine Sammlung in edu-sharing (EF-2). Sie gelten nur, solange er
#: dieselbe ``nodeId`` trägt (EF-7).
BESTAND_FELDER: Final = ("inhalte_anzahl", "url", "mehr", "nicht_lesbar")
#: Felder der Chatbot-Angaben je Punkt (``boerdi.knoten[schluessel]``).
KNOTEN_FELDER: Final = ("fundstelle", "abschnitte", "fach", *BESTAND_FELDER)
#: Vokabularfeld → Property am Punkt bzw. Feld im Rahmen (``generation.frame``).
PROPERTY: Final = {"fach": v2.FACH, "stufe": v2.STUFE, "rolle": v2.ROLLE}
FRAME: Final = {"fach": "discipline_uri", "stufe": "educational_context_uri",
                "rolle": "intended_end_user_role_uri"}


def ist_v2(daten: Any) -> bool:
    return isinstance(daten, dict) and isinstance(daten.get("collection"), list)


def lesen(daten: Any) -> dict[str, Any] | None:
    """Ein Entwurf als Baum v2 — ``None``, wenn es keiner ist (auch ein alter Entwurf
    ``wlo.sammlungsstruktur@1``, TV-6). Ein Baum v2 kommt unverändert (dasselbe Objekt) zurück;
    Fremdfelder neben dem Baum (etwa ``uebernommen``/``bearbeitet`` einer Antwort) bleiben
    stehen."""
    return daten if ist_v2(daten) else None


def ist_entwurf(daten: Any) -> bool:
    """Ein Baum v2 mit wenigstens einem Punkt?"""
    baum = lesen(daten)
    return baum is not None and bool(baum.get("collection"))


# --- Kopf und Chatbot-Angaben ------------------------------------------------------------------

def _metadata(baum: Any) -> dict[str, Any]:
    meta = baum.get("metadata") if isinstance(baum, dict) else None
    return meta if isinstance(meta, dict) else {}


def generation(baum: Any) -> dict[str, Any]:
    gen = _metadata(baum).get("generation")
    return gen if isinstance(gen, dict) else {}


def boerdi(baum: Any) -> dict[str, Any]:
    """Die Chatbot-Angaben (nur lesen; leer ohne)."""
    angaben = generation(baum).get(BOERDI)
    return angaben if isinstance(angaben, dict) else {}


def boerdi_schreiben(baum: dict[str, Any]) -> dict[str, Any]:
    """Die Chatbot-Angaben zum Ändern (legt ``metadata.generation.boerdi`` an)."""
    meta = baum.setdefault("metadata", {})
    gen = meta.get("generation")
    if not isinstance(gen, dict):
        gen = meta["generation"] = {}
    angaben = gen.get(BOERDI)
    if not isinstance(angaben, dict):
        angaben = gen[BOERDI] = {}
    return angaben


def titel(baum: Any) -> str:
    return str(_metadata(baum).get("title") or "")


def beschreibung(baum: Any) -> str:
    return str(_metadata(baum).get("description") or "")


def quelle(baum: Any) -> str:
    return str(boerdi(baum).get("quelle") or "ki")


def extras(baum: Any, schluessel: str) -> dict[str, Any]:
    knoten = boerdi(baum).get("knoten")
    eintrag = knoten.get(schluessel) if isinstance(knoten, dict) else None
    return eintrag if isinstance(eintrag, dict) else {}


def rahmen(baum: Any) -> dict[str, list[str]]:
    """Der Rahmen (``generation.frame``): ``{fach, stufe, rolle}`` → URIs."""
    frame = generation(baum).get("frame")
    frame = frame if isinstance(frame, dict) else {}
    return {feld: [u for u in frame.get(schluessel) or [] if isinstance(u, str)]
            for feld, schluessel in FRAME.items()}


def label(feld: str, uris: list[str]) -> str | None:
    """Das Label der ersten URI (wie das Label-Feld des alten Formats)."""
    return vokabular.label(feld, uris[0]) if uris else None  # type: ignore[arg-type]


#: Vokabularfeld → Schlüssel des Freitexts unter ``boerdi``.
FREITEXT: Final = {"fach": "fach", "stufe": "bildungsstufe", "rolle": "zielgruppe"}


def labels(feld: str, uris: list[str]) -> list[str]:
    """Die Labels aller URIs (ohne Doppel; unbekannte fallen weg)."""
    return list(dict.fromkeys(
        lab for u in uris if (lab := vokabular.label(feld, u))))  # type: ignore[arg-type]


def freitext(baum: Any, feld: str) -> list[str]:
    """Der Freitext eines Felds unter ``boerdi`` als Liste (ein Text oder eine Liste, MS-E1)."""
    wert = boerdi(baum).get(FREITEXT[feld])
    roh = [wert] if isinstance(wert, str) else wert if isinstance(wert, list) else []
    return [z for w in roh if isinstance(w, str) and (z := " ".join(w.split()))]


def angaben(baum: Any, feld: str) -> list[str]:
    """MS-E1: alle Werte eines Felds als Labels — aus dem Rahmen, sonst der Freitext."""
    return labels(feld, rahmen(baum)[feld]) or freitext(baum, feld)


def fach(baum: Any) -> str | None:
    """Das (erste) Fach des Entwurfs als Label — aus dem Rahmen, sonst der Freitext alter
    Entwürfe. Alle Werte: :func:`angaben`."""
    return next(iter(angaben(baum, "fach")), None)


def bildungsstufe(baum: Any) -> str | None:
    """Die (erste) Stufe als Label — aus dem Rahmen, sonst noch nicht angeglichener Freitext
    (TV-3). Alle Werte: :func:`angaben`."""
    return next(iter(angaben(baum, "stufe")), None)


# --- Punkte -------------------------------------------------------------------------------------

def _liste(wert: Any) -> list[dict[str, Any]]:
    return [k for k in wert if isinstance(k, dict)] if isinstance(wert, list) else []


def _werte(knoten: dict[str, Any], schluessel: str) -> list[str]:
    props = knoten.get("properties")
    werte = props.get(schluessel) if isinstance(props, dict) else None
    if isinstance(werte, str):
        return [werte]
    return [w for w in werte if isinstance(w, str)] if isinstance(werte, list) else []


def _nummer(ref_id: Any) -> int | None:
    return int(ref_id) if isinstance(ref_id, str) and ref_id.isdigit() else None


@dataclass(frozen=True)
class Punkt:
    """Ein Punkt des Baums, so wie ihn Leser brauchen. ``knoten``: der Knoten v2 selbst."""

    knoten: dict[str, Any]
    ebene: int
    eltern: str | None
    extras: dict[str, Any] = field(default_factory=dict)
    #: Der Knoten des Elternpunkts (``None`` oben) — auch für Punkte ohne Schlüssel eindeutig.
    oben: dict[str, Any] | None = None

    @property
    def key(self) -> str:
        return str(self.knoten.get("key") or "")

    @property
    def titel(self) -> str:
        return str(self.knoten.get("title") or "")

    @property
    def kurztitel(self) -> str:
        return str(self.knoten.get("shorttitle") or "")

    @property
    def beschreibung(self) -> str:
        return next(iter(_werte(self.knoten, v2.BESCHREIBUNG)), "")

    @property
    def schlagworte(self) -> list[str]:
        return _werte(self.knoten, v2.SCHLAGWORTE)

    def uris(self, feld: str) -> list[str]:
        return _werte(self.knoten, PROPERTY[feld])

    @property
    def fach(self) -> str | None:
        """Fach als Label (erste URI). Ein eigener Freitext alter Entwürfe geht vor: der Punkt
        nannte ein eigenes Fach, das das Vokabular nicht kennt — nicht das des Rahmens (TV-3)."""
        frei = self.extras.get("fach")
        return frei if isinstance(frei, str) and frei else label("fach", self.uris("fach"))

    @property
    def bildungsstufe(self) -> str | None:
        return label("stufe", self.uris("stufe"))

    @property
    def node_id(self) -> str | None:
        wert = self.knoten.get("nodeId")
        return wert if isinstance(wert, str) and wert else None

    @property
    def status(self) -> str:
        return str(self.knoten.get("status") or "new")

    @property
    def kinder(self) -> list[dict[str, Any]]:
        return _liste(self.knoten.get("subcollections"))

    @property
    def verweise(self) -> list[dict[str, Any]]:
        return _liste(self.knoten.get("contents"))


def punkte(baum: Any) -> Iterator[Punkt]:
    """Jeder Punkt mit Ebene und Elternschlüssel, in Lesereihenfolge. Ohne Rekursion (eigener
    Stapel): ein unbegrenzt tiefer Baum von außen wirft nicht."""
    stapel: list[tuple[list[dict[str, Any]], int, int, dict[str, Any] | None]] = [
        (_liste(baum.get("collection") if isinstance(baum, dict) else None), 0, 1, None)]
    while stapel:
        liste, i, ebene, oben = stapel.pop()
        if i >= len(liste):
            continue
        k = liste[i]
        eltern = (str(oben.get("key") or "") or None) if oben is not None else None
        p = Punkt(k, ebene, eltern, extras(baum, str(k.get("key") or "")), oben)
        stapel.append((liste, i + 1, ebene, oben))
        stapel.append((_liste(k.get("subcollections")), 0, ebene + 1, k))
        yield p


def oben(baum: Any) -> list[Punkt]:
    return [p for p in punkte(baum) if p.ebene == 1]


def anzahl(baum: Any) -> int:
    return sum(1 for _ in punkte(baum))


# --- Inhalte (Verweise auf Materialien) ---------------------------------------------------------

def namen(baum: Any) -> dict[str, str]:
    eintraege = boerdi(baum).get("inhalte")
    return ({str(n): str(w) for n, w in eintraege.items() if isinstance(w, str)}
            if isinstance(eintraege, dict) else {})


def inhalte(baum: Any, refs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Verweise v2 (``{id, nodeId?, confidence?}``) als ``{i, name, node_id?, konfidenz?}`` —
    nur Verweise mit Nummer (so liest sie ``strukturentwurf_ordner`` und die Ablage)."""
    bekannt = namen(baum)
    aus = []
    for ref in refs:
        if (i := _nummer(ref.get("id"))) is None:
            continue
        eintrag: dict[str, Any] = {"i": i, "name": bekannt.get(str(i)) or f"Material {i}"}
        if isinstance(ref.get("nodeId"), str) and ref["nodeId"]:
            eintrag["node_id"] = ref["nodeId"]
        if isinstance(ref.get("confidence"), int | float) and ref["confidence"] < 1.0:
            eintrag["konfidenz"] = ref["confidence"]
        aus.append(eintrag)
    return aus


def reste(baum: Any) -> list[dict[str, Any]]:
    """Die Materialien ohne Punkt (``unassigned``) als Verweise."""
    return inhalte(baum, _liste(baum.get("unassigned") if isinstance(baum, dict) else None))


def alle_verweise(baum: Any) -> list[dict[str, Any]]:
    """Alle Verweise v2 des Baums — an Punkten und ohne Punkt."""
    refs = [r for p in punkte(baum) for r in p.verweise]
    return refs + _liste(baum.get("unassigned") if isinstance(baum, dict) else None)


def hat_inhalte(daten: Any) -> bool:
    baum = lesen(daten)
    return baum is not None and bool(alle_verweise(baum))


def knoten_ids(daten: Any) -> dict[int, str]:
    """``i`` → node_id der Verweise eines gespeicherten Entwurfs (dort vom Server gesetzt)."""
    baum = lesen(daten)
    if baum is None:
        return {}
    return {i: r["nodeId"] for r in alle_verweise(baum)
            if (i := _nummer(r.get("id"))) is not None and isinstance(r.get("nodeId"), str)}
