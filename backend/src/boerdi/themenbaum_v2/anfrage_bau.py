"""Aus allen Quellen von ``ui_strukturentwurf`` genau EINE Anfrage v2 (Plan 2026-12-15, TV-2).

Entscheide NV-5…NV-8: Kombiniert wird über ``items`` (``use: structure/content``) und ``folders``;
der Anwendungsfall ist der führende Eingang — Dokument vor Ordner vor Inhalte vor Thema. Mit
``aus_inhalten`` sind die Materialien ausdrücklich die Hauptquelle (``use_case: contents``); ihre
Ordner gehen dann nur als Pfad-Hinweis (``Item.path``) mit, wie bisher der Ordner-Umriss.

* **Dokument** (``aus_dokument``): ``items[{use:[structure], fulltext:{markdown}}]`` — je
  Gliederungsdokument ein Eintrag (:func:`gliederungsteile`). Abweichung vom Generator (Nutzer
  15.12., TV-4b): höchstens :data:`MAX_GLIEDERUNGSDOKUMENTE`, je bis
  :data:`GLIEDERUNG_MAX_ZEICHEN` Zeichen, und der GANZE Text geht in die Planung. Die Moderation
  genau dieser Texte läuft VORHER im Chatbot (``dienst_quellen.dokument_text`` über dieselbe
  :func:`gliederungsteile`, NV-8) — hier geht nur hin, was der Aufrufer übergibt.
* **Materialien** (Teil ``metadaten``): je Material ``{id, nodeId, properties}``; die ``id`` ist
  die feste Nummer ``i`` der Auswahl (nur Ziffern gelten als Nummer).
  Abweichung vom Generator (Nutzer 15.12., TV-4b): NUR Metadaten, nie ein Volltext.
* **Ordner** (Teil ``struktur``): ``folders``, Dateien darin als Items mit ihrer Nummer.
* **Vorlage** (vertiefen, ergänzen, ändern; NV-6): ``mode: refine`` mit ``current_tree``.
  Vertiefen ist ein Feedback „Unterpunkte ergänzen zu …“ mit den Schlüsseln der Punkte.
* **Einsortieren** (NV-7): ``options.assign_contents``.

Rein, ohne LLM und ohne I/O. Die Anfrage hält die Grenzen von ``schema_anfrage`` ein; was darüber
geht, wird gekürzt, und ein Satz steht in ``hinweise``. Der ``current_tree`` trägt hier noch die
Texte der Person; Datenschutz (Texte der Person, nicht sichtbare Punkte, Ersatzkennungen) beim
Vertiefen, Ergänzen und Ändern macht ``strukturentwurf_v2.erzeugen`` (``_schuetzen``) vor dem
Aufruf — es verweigert einen ``current_tree`` ohne Vorlage.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.domain.dokument_gliederung import TITEL_ZEICHEN
from boerdi.themenbaum_v2 import baum, vokabular
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2.schema_anfrage import KONTEXT_ZEICHEN, AnfrageV2, GenerationIn
from boerdi.themenbaum_v2.verfahren import eingabe
from boerdi.themenbaum_v2.verfahren.eingabe import GLIEDERUNG_MAX_ZEICHEN, MAX_GLIEDERUNGSDOKUMENTE
from boerdi.themenbaum_v2.verfahren.lauf import ITEMS_INLINE_MAX, MAX_EINGABE_KNOTEN, MAX_TIEFE
from boerdi.themenbaum_v2.verfahren.status import ORDNER_TRENNER
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module.rollen import ist_material
from boerdi.ui_module.strukturentwurf_ordner import knoten_ids, sauberer_name

#: Grenzen aus ``schema_anfrage`` (dort Field-Grenzen) — hier gekürzt statt abgewiesen.
THEMA_ZEICHEN: Final = 2000
FEEDBACK_ZEICHEN: Final = 8000
KURZTEXT_ZEICHEN: Final = 200            # ShortText (Ordnertitel, Item-Titel)
PFAD_ZEICHEN: Final = 1000
#: Titel eines Materials — so lang, wie ihn die Moderation sieht (``metadaten.als_dokument``).
MATERIAL_TITEL_ZEICHEN: Final = TITEL_ZEICHEN
#: die id des (ersten) Strukturdokuments; weitere ``dokument-b``, ``dokument-c`` (keine Ziffern:
#: Ziffern sind die Nummern der Inhalte)
ITEM_ID: Final = "dokument"
_WEITERE_IDS: Final = "bcdefghij"
#: Ziellänge der Beschreibungen (wie bisher beim Thema).
BESCHREIBUNG_LAENGE: Final = 40
#: Wie der alte Dienst: ohne Angabe sieht ein Entwurf zwei Ebenen.
TIEFE_VORGABE: Final = 2

_VERTIEFEN: Final = "Unterpunkte ergänzen zu diesen Punkten (Schlüssel: Titel): "
_ERGAENZEN: Final = ("Ergänze aus dem Strukturdokument die Themen, die im Baum noch fehlen, als "
                     "neue Punkte. Bestehende Punkte bleiben.")


@dataclass(frozen=True)
class Eingaben:
    """Was der Aufrufer (``ui_module/dienst``, TV-4) aus Argumenten und Teilen gelesen hat.

    ``dokument``: der gelesene Dokumentstand (``DokumentStand``; gelesen werden ``markdown`` und
    ``name``), schon moderiert. ``metadaten``/``struktur``/``ablage``: die Teile des Vorgangs
    (``wlo.metadaten@1``, ``wlo.auswahl@1``, ``wlo.ablage@1``) derselben Auswahl — die Bindung
    (``block_id``) prüft der Aufrufer. ``vorlage``: der bisherige Entwurf
    (ein Baum v2).
    ``vertiefen``: Titel der Punkte (leer: alle Blätter oberhalb von ``tiefe``)."""

    thema: str = ""
    fach: str | None = None
    bildungsstufe: str | None = None
    anzahl_oben: int | None = None
    tiefe: int | None = None
    hinweise: str = ""
    dokument: Any = None
    metadaten: Any = None
    struktur: Any = None
    ablage: Any = None
    aus_inhalten: bool = False
    vorlage: dict[str, Any] | None = None
    vertiefen: tuple[str, ...] = ()
    aendern: str = ""
    einsortieren: bool = True
    #: TV-4: nur diese Punkte (Kennungen) der Vorlage werden vertieft — die der Kompaktfassung, die
    #: KI und Moderation sahen (wie der alte Dienst, Gegenreview U2, Befund 3); ``None``: alle.
    sichtbar: frozenset[str] | None = None


@dataclass
class Gebaut:
    """``anfrage`` (dict nach ``schema_anfrage``) — oder ``None`` mit ``grund`` (die Gründe von
    ``dienst_fehler.FEHLER``: ``keine_inhalte``, ``kein_dokument``, ``nichts_zu_vertiefen``,
    ``argumente``).
    ``inhalte``: id → ``{i, name, node_id?}`` je Material (NV-2 ``inhalte``; kommt
    als ``unassigned`` einer Basis, ``strukturentwurf_v2_ergebnis``)."""

    anfrage: dict[str, Any] | None = None
    grund: str | None = None
    hinweise: list[str] = field(default_factory=list)
    inhalte: dict[str, dict[str, Any]] = field(default_factory=dict)


def _zeile(wert: Any, zeichen: int) -> str:
    return " ".join(str(wert or "").split())[:zeichen]


def _nummer(wert: Any) -> int | None:
    return wert if isinstance(wert, int) and not isinstance(wert, bool) and wert >= 0 else None


# --- Rahmen und Form ----------------------------------------------------------------------------

def _frame(e: Eingaben) -> dict[str, list[str]]:
    """Fach/Stufe der Argumente als URIs (nur Vokabularwerte); ohne Angabe der Rahmen der
    Vorlage."""
    oben: dict[str, list[str]] = {"fach": [], "stufe": [], "rolle": []}
    if (wert := se.fach(e.fach)) and (uri := vokabular.uri_fuer("fach", wert)):
        oben["fach"] = [uri]
    if (wert := se.bildungsstufe(e.bildungsstufe)) and (uri := vokabular.uri_fuer("stufe", wert)):
        oben["stufe"] = [uri]
    if (vorlage := baum.lesen(e.vorlage)) is not None:
        vorher = baum.rahmen(vorlage)
        oben = {f: oben[f] or vorher[f] for f in oben}
    return {"discipline_uri": oben["fach"], "educational_context_uri": oben["stufe"],
            "intended_end_user_role_uri": oben["rolle"]}


def _shape(e: Eingaben, use_case: str) -> dict[str, Any] | None:
    """Nur was angegeben ist; aus einem Dokument je Ordnungselement ein Punkt (Review TW-1,
    Befund 1) — ``anzahl_oben`` gilt dort nicht."""
    shape: dict[str, Any] = {}
    if e.tiefe is not None:
        shape["depth"] = max(1, min(int(e.tiefe), MAX_TIEFE))
    if e.anzahl_oben is not None and use_case != "document":
        shape["main_topics"] = {"max": max(1, min(int(e.anzahl_oben), 20))}
    return shape or None


# --- Materialien und Ordner ---------------------------------------------------------------------

class _Inhalte:
    """Die Items der Materialien, je Nummer einmal; Nummern ohne ``i`` hinten angehängt."""

    def __init__(self, metadaten: Any, ablage: Any) -> None:
        from boerdi.services.ablauf import metadaten as md

        self.je_nummer: dict[int, dict[str, Any]] = {}
        self.node_ids = knoten_ids(ablage)
        self.ohne_nummer: list[dict[str, Any]] = []
        for m in md.materialien(metadaten) or []:
            if (i := _nummer(m.get("i"))) is not None:
                self.je_nummer.setdefault(i, m)
            else:
                self.ohne_nummer.append(m)

    def nummern(self) -> dict[int, dict[str, Any]]:
        """Auch Materialien ohne Nummer (alter Stapel) bekommen eine — fortlaufend hinter der
        höchsten; stabil, solange der Teil gleich bleibt."""
        aus = dict(self.je_nummer)
        naechste = max([*aus, *self.node_ids, -1]) + 1
        for m in self.ohne_nummer:
            aus[naechste] = m
            naechste += 1
        return aus


def _properties(m: dict[str, Any], name: str) -> dict[str, list[str]]:
    props: dict[str, list[str]] = {v2.TITEL: [name]}
    if beschreibung := _zeile(m.get("beschreibung"), se.BESCHREIBUNG_ZEICHEN):
        props[v2.BESCHREIBUNG] = [beschreibung]
    if worte := [_zeile(w, se.KEYWORD_ZEICHEN) for w in m.get("schlagworte") or []
                 if isinstance(w, str) and w.strip()]:
        props[v2.SCHLAGWORTE] = worte[:se.KEYWORDS]
    for schluessel, feld, liste in ((v2.FACH, "fach", "faecher"), (v2.STUFE, "stufe", "stufen")):
        uris = [u for w in m.get(liste) or [] if isinstance(w, str)
                and (u := vokabular.uri_fuer(feld, w))]
        if uris:
            props[schluessel] = list(dict.fromkeys(uris))
    return props


def _dokument_id(n: int) -> str:
    return ITEM_ID if n == 0 else f"{ITEM_ID}-{_WEITERE_IDS[n - 1]}"


def _tausend(zahl: int) -> str:
    return f"{zahl:,}".replace(",", ".")


def gliederungsteile(dokument: Any) -> tuple[list[tuple[str, str]], list[str]]:
    """Abweichung vom Generator (Nutzer 15.12., TV-4b): die Gliederungsdokumente, die an das
    Modell gehen — ``(Name, Text)`` je Dokument (``einzeln`` eines vereinten Stands, sonst das
    eine), höchstens :data:`MAX_GLIEDERUNGSDOKUMENTE`, je auf :data:`GLIEDERUNG_MAX_ZEICHEN`
    gekürzt — und die Sätze dazu für die Person. Dieselbe Funktion bestimmt, was die Moderation
    prüft (``dienst_quellen.dokument_text``): kein Text geht ungeprüft hinaus."""
    einzeln = [(str(n or ""), str(t or "")) for n, t in getattr(dokument, "einzeln", None) or ()]
    if not einzeln:
        einzeln = [(str(getattr(dokument, "name", "") or ""),
                    str(getattr(dokument, "markdown", "") or ""))]
    einzeln = [(n, t) for n, t in einzeln if t.strip()]
    hinweise: list[str] = []
    if len(einzeln) > MAX_GLIEDERUNGSDOKUMENTE:
        weg = ", ".join(_zeile(n, KURZTEXT_ZEICHEN) or "ohne Namen"
                        for n, _ in einzeln[MAX_GLIEDERUNGSDOKUMENTE:])
        hinweise.append(f"Nur die ersten {MAX_GLIEDERUNGSDOKUMENTE} Gliederungsdokumente "
                        f"gingen in den Entwurf ein; nicht berücksichtigt: {weg}.")
        einzeln = einzeln[:MAX_GLIEDERUNGSDOKUMENTE]
    aus: list[tuple[str, str]] = []
    for name, text in einzeln:
        if len(text) > GLIEDERUNG_MAX_ZEICHEN:
            hinweise.append(f"Das Gliederungsdokument „{_zeile(name, KURZTEXT_ZEICHEN)}“ war "
                            f"länger als {_tausend(GLIEDERUNG_MAX_ZEICHEN)} Zeichen und ging "
                            "gekürzt ein (nur bis dahin).")
            text = text[:GLIEDERUNG_MAX_ZEICHEN]
        aus.append((name, text))
    return aus, hinweise


def dokument_titel(name: Any) -> str:
    """Der Titel (``cm:title``) eines Gliederungsdokuments in der Anfrage."""
    return _zeile(name, KURZTEXT_ZEICHEN) or "Dokument"


def dokument_prueftext(teile: list[tuple[str, str]]) -> str:
    """TV-8: was die Moderation zu den Gliederungsdokumenten prüft (``dienst_quellen``) — je
    Dokument sein Titel (der Dateiname der Person, :func:`dokument_titel`) und sein Text, genau
    wie sie hinausgehen (:func:`gliederungsteile`). Ohne Namen nur der Text (der Ersatztitel
    „Dokument“ ist kein Text der Person)."""
    return "\n\n".join(f"{titel}\n{t}" if (titel := _zeile(n, KURZTEXT_ZEICHEN)) else t
                         for n, t in teile)


def gliederung_angaben(metadaten: Any) -> dict[str, list[str]]:
    """Volltext-Regel des Nutzers (22.11.), TV-4: zum Volltext der Gliederung ihre Metadaten,
    falls gebildet (in WLO oder hier im Chat) — die Einträge ``rolle: struktur`` des Teils
    ``metadaten`` (``beides`` geht ohnehin als Material ein). Beschreibungen und Schlagworte
    zusammen, gedeckelt wie bei einem Material.

    TV-8 (Review 1, MAJOR 1): EINE Quelle für beides — was an das Strukturdokument geht
    (:func:`_gliederung_properties`) und was die Moderation vorher prüft (:func:`angaben_prueftext`,
    ``dienst_quellen``). Früher prüfte die Moderation einen anders gebauten Text (Einträge ohne
    Titel übersprungen, andere Grenzen)."""
    from boerdi.ui_module.rollen import STRUKTUR

    eintraege = [m for m in (metadaten.get("inhalte") if isinstance(metadaten, dict) else None)
                 or [] if isinstance(m, dict) and m.get("rolle") == STRUKTUR]

    def zeile(m: dict[str, Any]) -> str:
        # wie bisher die Zeile der Angaben: Titel aus den Metadaten — Beschreibung
        titel = _zeile(m.get("titel"), KURZTEXT_ZEICHEN)
        text = _zeile(m.get("beschreibung"), se.BESCHREIBUNG_ZEICHEN)
        return " — ".join(t for t in (titel, text) if t)

    props: dict[str, list[str]] = {}
    if beschreibung := _zeile(" / ".join(z for m in eintraege if (z := zeile(m))),
                              se.BESCHREIBUNG_ZEICHEN):
        props[v2.BESCHREIBUNG] = [beschreibung]
    worte = [w for m in eintraege for w in (_properties(m, "").get(v2.SCHLAGWORTE) or [])]
    if worte := list(dict.fromkeys(worte))[:se.KEYWORDS]:
        props[v2.SCHLAGWORTE] = worte
    return props


def angaben_prueftext(metadaten: Any) -> str:
    """Der Text, den die Moderation zu :func:`gliederung_angaben` prüft — genau die Werte, die
    hinausgehen (Beschreibung, dann je Zeile ein Schlagwort); leer ohne Angaben."""
    props = gliederung_angaben(metadaten)
    return "\n".join([*props.get(v2.BESCHREIBUNG, []), *props.get(v2.SCHLAGWORTE, [])])


def _gliederung_properties(metadaten: Any, name: str) -> dict[str, list[str]]:
    return {v2.TITEL: [name], **gliederung_angaben(metadaten)}


def _dateien(ordner: Any) -> list[dict[str, Any]]:
    """Die Materialdateien eines Ordners (Rolle ``inhalt``/``beides``) mit Nummer und Namen."""
    return [d for d in (ordner.get("dateiliste") or [] if isinstance(ordner, dict) else [])
            if isinstance(d, dict) and ist_material(d.get("rolle"))
            and _nummer(d.get("i")) is not None and _zeile(d.get("name"), KURZTEXT_ZEICHEN)]


def _folders(wurzel: Any, zaehler: list[int]) -> list[dict[str, Any]]:
    aus: list[dict[str, Any]] = []
    for o in wurzel.get("kinder") or [] if isinstance(wurzel, dict) else []:
        if not isinstance(o, dict) or not (titel := _zeile(sauberer_name(o.get("name") or ""),
                                                           KURZTEXT_ZEICHEN)):
            continue
        if zaehler[0] >= MAX_EINGABE_KNOTEN:
            zaehler[1] += 1
            continue
        zaehler[0] += 1
        aus.append({"title": titel, "items": [str(d["i"]) for d in _dateien(o)],
                    "subcollections": _folders(o, zaehler)})
    return aus


def _pfade(wurzel: Any, spur: tuple[str, ...] = (), aus: dict[int, str] | None = None
           ) -> dict[int, str]:
    """Nummer → Ordnerpfad (für ``Item.path``, wenn die Ordner nur Hinweis sind)."""
    aus = {} if aus is None else aus
    for o in wurzel.get("kinder") or [] if isinstance(wurzel, dict) else []:
        if isinstance(o, dict) and (titel := _zeile(sauberer_name(o.get("name") or ""),
                                                    KURZTEXT_ZEICHEN)):
            hier = (*spur, titel)
            for d in _dateien(o):
                aus.setdefault(d["i"], ORDNER_TRENNER.join(hier)[:PFAD_ZEICHEN])
            _pfade(o, hier, aus)
    return aus


def _ordner_wurzel(struktur: Any) -> dict[str, Any] | None:
    """Die Wurzel der Auswahl — nur mit Unterordnern (sonst ist sie nur ein Behälter)."""
    wurzel = struktur.get("struktur") if isinstance(struktur, dict) else None
    return wurzel if isinstance(wurzel, dict) and wurzel.get("kinder") else None


def _dateinamen(wurzel: Any, aus: dict[int, str] | None = None) -> dict[int, str]:
    aus = {} if aus is None else aus
    for d in _dateien(wurzel):
        aus.setdefault(d["i"], _zeile(d["name"], KURZTEXT_ZEICHEN))
    for o in wurzel.get("kinder") or [] if isinstance(wurzel, dict) else []:
        _dateinamen(o, aus)
    return aus


# --- Vorlage ------------------------------------------------------------------------------------

def _current_tree(vorlage: dict[str, Any], hinweise: list[str]) -> dict[str, Any]:
    """Der bisherige Entwurf (ein Baum v2) als ``current_tree``. Die Chatbot-Angaben
    (``boerdi``) gehen nie an das Verfahren."""
    gelesen = copy.deepcopy(baum.lesen(vorlage) or {"collection": []})
    meta = gelesen.get("metadata") if isinstance(gelesen.get("metadata"), dict) else {}
    if isinstance(meta.get("generation"), dict):
        meta["generation"].pop(baum.BOERDI, None)
    tree: dict[str, Any] = {"title": _zeile(meta.get("title"), THEMA_ZEICHEN),
                            "collection": gelesen.get("collection") or []}
    if beschreibung := str(meta.get("description") or "").strip():
        tree["description"] = beschreibung[:8000]
    if version := _zeile(meta.get("version"), 50):
        tree["version"] = version
    if isinstance(gen := meta.get("generation"), dict):
        try:
            tree["generation"] = GenerationIn.model_validate(gen).model_dump(
                mode="json", by_alias=True, exclude_unset=True)
        except ValueError:               # pydantic.ValidationError: lieber ohne als abgewiesen
            hinweise.append("Die Angaben zur früheren Erzeugung des Entwurfs passten nicht und "
                            "gingen nicht mit.")
    return tree


def _knoten(collection: list[dict[str, Any]], ebene: int = 1):
    for k in collection:
        yield k, ebene
        yield from _knoten(k.get("subcollections") or [], ebene + 1)


def _vertiefen_text(tree: dict[str, Any], e: Eingaben, hinweise: list[str],
                    platz: int = FEEDBACK_ZEICHEN) -> str | None:
    """Das Feedback „Unterpunkte ergänzen zu …“ — ``None``, wenn es nichts zu vertiefen gibt.
    TV-8 (Review 1, MINOR 7): höchstens ``platz`` Zeichen, aus ganzen Einträgen — die übrigen
    Punkte fallen mit einem Satz an die Person weg (früher mitten im Eintrag abgeschnitten).
    Gerechnet mit der längsten Ersatzkennung, die ``strukturentwurf_v2._schuetzen`` einsetzt."""
    tiefe = e.tiefe or TIEFE_VORGABE
    alle = [(k, n) for k, n in _knoten(tree["collection"]) if n < MAX_TIEFE]
    if e.vertiefen:
        gesucht = {" ".join(t.split()).casefold() for t in e.vertiefen}
        ziele = [k for k, _ in alle if " ".join(str(k.get("title")).split()).casefold() in gesucht]
        gefunden = {" ".join(str(k.get("title")).split()).casefold() for k in ziele}
        if fehlt := sorted(gesucht - gefunden):
            hinweise.append(f"{len(fehlt)} der genannten Punkte stehen nicht im Entwurf.")
    else:
        ziele = [k for k, n in alle if not k.get("subcollections") and n < tiefe]
    ziele = [k for k in ziele if len(k.get("subcollections") or []) < se.HOECHSTENS_KINDER
             and k.get("key") and (e.sichtbar is None or k["key"] in e.sichtbar)]
    if not ziele:
        return None
    ersatz = len(f"p{sum(1 for _ in _knoten(tree['collection']))}")
    eintraege: list[str] = []
    laenge = len(_VERTIEFEN)
    for k in ziele:
        eintrag = f"{k['key']}: {_zeile(k.get('title'), KURZTEXT_ZEICHEN)}"
        zuwachs = len(eintrag) + max(ersatz - len(k["key"]), 0) + (2 if eintraege else 0)
        if laenge + zuwachs > platz:
            break
        eintraege.append(eintrag)
        laenge += zuwachs
    if len(eintraege) < len(ziele):
        hinweise.append(f"Nur {len(eintraege)} von {len(ziele)} Punkten wurden vertieft (Grenze "
                        "der Anfrage); die übrigen lassen sich danach vertiefen.")
    return _VERTIEFEN + "; ".join(eintraege) if eintraege else None


# --- Bau ----------------------------------------------------------------------------------------

def _use_case(e: Eingaben, wurzel: Any, materialien: bool) -> str:
    """NV-5: Dokument vor Ordner vor Inhalte vor Thema; ``aus_inhalten`` macht die Materialien zur
    Hauptquelle. Eine Vorlage aus Ordnern bleibt ``folders`` (ihre Form prüft das Verfahren dann
    nicht gegen ``shape``)."""
    if e.dokument is not None:
        return "document"
    if e.aus_inhalten:
        return "contents"
    if wurzel is not None or (isinstance(e.vorlage, dict) and baum.quelle(baum.lesen(e.vorlage))
                              == "ordner"):
        return "folders"
    return "contents" if materialien else "topic"


def _items(e: Eingaben, wurzel: Any, als_pfad: bool, hinweise: list[str]
           ) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    items: list[dict[str, Any]] = []
    if e.dokument is not None:
        teile, saetze = gliederungsteile(e.dokument)
        hinweise.extend(saetze)
        for n, (name, text) in enumerate(teile):
            name = dokument_titel(name)
            # die Angaben der Gliederungsdateien (``rolle: struktur``) wie bisher am ersten
            props = _gliederung_properties(e.metadaten, name) if n == 0 else {v2.TITEL: [name]}
            items.append({"id": _dokument_id(n), "use": ["structure"], "properties": props,
                          "fulltext": {"format": "markdown", "text": text}})
    quelle = _Inhalte(e.metadaten, e.ablage)
    je_nummer = quelle.nummern()
    namen = _dateinamen(wurzel) if wurzel is not None else {}
    pfade = _pfade(wurzel) if wurzel is not None and als_pfad else {}
    inhalte: dict[str, dict[str, Any]] = {}
    platz = ITEMS_INLINE_MAX - len(items)
    nummern = list(dict.fromkeys([*je_nummer, *namen]))
    if len(nummern) > platz:
        hinweise.append(f"Von {len(nummern)} Materialien gingen nur {platz} ein (Grenze des "
                        "Verfahrens).")
        nummern = nummern[:platz]
    for i in nummern:
        m = je_nummer.get(i, {})
        # TV-8 (Review 1, MINOR 4): höchstens so lang, wie die Moderation den Titel sah
        # (``metadaten.als_dokument``)
        name = _zeile(m.get("titel"), MATERIAL_TITEL_ZEICHEN) or namen.get(i) or f"Material {i}"
        node = m.get("node_id") if isinstance(m.get("node_id"), str) else quelle.node_ids.get(i)
        # Abweichung vom Generator (Nutzer 15.12., TV-4b): nur Metadaten, kein ``fulltext``
        item: dict[str, Any] = {"id": str(i), "properties": _properties(m, name)}
        if node:
            item["nodeId"] = node
        if e.dokument is not None or e.vorlage is not None:
            item["use"] = ["content"]        # neben einem Strukturdokument: nur einsortieren
        if pfad := pfade.get(i):
            item["path"] = pfad
        items.append(item)
        inhalte[str(i)] = {"i": i, "name": name[:se.TITEL_ZEICHEN],
                           **({"node_id": node} if node else {})}
    return items, inhalte


def anfrage_v2(e: Eingaben) -> Gebaut:
    """Eine Anfrage v2 aus allen Quellen (Modulkopf). Geprüft gegen ``schema_anfrage`` und
    ``eingabe.check_request`` — eine Verletzung ist ein Programmfehler und wirft."""
    hinweise: list[str] = []
    wurzel = _ordner_wurzel(e.struktur)
    hat_material = bool(_Inhalte(e.metadaten, e.ablage).nummern())
    if e.aus_inhalten and not hat_material:
        return Gebaut(grund="keine_inhalte")
    if e.dokument is not None and not gliederungsteile(e.dokument)[0]:
        return Gebaut(grund="kein_dokument")
    use_case = _use_case(e, wurzel, hat_material)
    refine = isinstance(e.vorlage, dict)
    # Ordner prägen den Baum nur ohne Vorlage und ohne aus_inhalten; sonst nur Pfad-Hinweis
    als_folders = wurzel is not None and not refine and not e.aus_inhalten
    items, inhalte = _items(e, wurzel, not als_folders, hinweise)
    anfrage: dict[str, Any] = {"mode": "refine" if refine else "create", "use_case": use_case}
    if thema := _zeile(e.thema, THEMA_ZEICHEN):
        anfrage["topic"] = thema
    elif use_case == "topic" and not refine:
        return Gebaut(grund="argumente")
    if als_folders:
        zaehler = [0, 0]
        anfrage["folders"] = _folders(wurzel, zaehler)
        if zaehler[1]:
            hinweise.append(f"{zaehler[1]} Ordner gingen nicht ein (Grenze des Verfahrens).")
        bekannt = {i["id"] for i in items}
        _nur_bekannte(anfrage["folders"], bekannt)
    if items:
        anfrage["items"] = items
    anfrage["frame"] = _frame(e)
    if shape := _shape(e, use_case):
        anfrage["shape"] = shape
    hint: dict[str, Any] = {"description_length": BESCHREIBUNG_LAENGE}
    if kontext := " ".join(e.hinweise.split()):
        if len(kontext) > KONTEXT_ZEICHEN:
            hinweise.append("Die Hinweise gingen gekürzt ein.")
        hint["context"] = kontext[:KONTEXT_ZEICHEN]
    anfrage["hints"] = hint
    mit_inhalten = any("content" in (i.get("use") or ["content"]) for i in items)
    anfrage["options"] = {"assign_contents": bool(e.einsortieren and mit_inhalten)}
    if refine:
        assert e.vorlage is not None
        tree = _current_tree(e.vorlage, hinweise)
        anfrage["current_tree"] = tree
        text = _feedback(tree, e, hinweise)
        if text is None:
            return Gebaut(grund="nichts_zu_vertiefen", hinweise=hinweise)
        anfrage["feedback"] = {"text": text}
    eingabe.check_request(AnfrageV2.model_validate(anfrage))
    return Gebaut(anfrage=anfrage, hinweise=hinweise, inhalte=inhalte)


def _nur_bekannte(folders: list[dict[str, Any]], bekannt: set[str]) -> None:
    """Ordner verweisen nur auf Items der Anfrage (sonst ``UNKNOWN_ITEM``) — gekürzte fallen weg."""
    for f in folders:
        f["items"] = [i for i in f["items"] if i in bekannt]
        _nur_bekannte(f["subcollections"], bekannt)


def _feedback(tree: dict[str, Any], e: Eingaben, hinweise: list[str]) -> str | None:
    """Ändern: der Wunsch der Person. Ergänzen (Vorlage + Dokument): fehlende Themen dazu, mit
    vertiefen danach. Sonst vertiefen. Höchstens :data:`FEEDBACK_ZEICHEN`."""
    if wunsch := " ".join(e.aendern.split()):
        if len(wunsch) > FEEDBACK_ZEICHEN:
            hinweise.append("Der Wunsch zur Änderung ging gekürzt ein.")
        return wunsch[:FEEDBACK_ZEICHEN]
    if e.dokument is not None:
        # TV-4: danach vertiefen wie der alte Dienst (Ablauf „entwurf_ordner“: „Vertiefe nach dem
        # Umfang“), auch ohne genannte Punkte
        vertiefen = _vertiefen_text(tree, e, hinweise, FEEDBACK_ZEICHEN - len(_ERGAENZEN) - 1)
        return _ERGAENZEN + (f"\n{vertiefen}" if vertiefen else "")
    return _vertiefen_text(tree, e, hinweise)


# --- Fundstellen (für NV-2) ---------------------------------------------------------------------

def fundstelle(origin: Any) -> str | None:
    """Die Fundstelle eines Punkts aus ``origin`` (``type: document``): Abschnitt, Seite."""
    if not isinstance(origin, dict) or origin.get("type") != "document":
        return None
    abschnitt = _zeile(origin.get("section"), se.TITEL_ZEICHEN)
    seite = _nummer(origin.get("page"))
    if abschnitt and seite is not None:
        return f"{abschnitt} (S. {seite})"[:se.TITEL_ZEICHEN]
    return abschnitt or (f"S. {seite}" if seite is not None else None)


def fundstellen(antwort: dict[str, Any]) -> dict[str, str]:
    """Schlüssel → Fundstelle je Punkt der Antwort. Zeigen alle oberen Punkte (mindestens zwei)
    dieselbe Stelle, sagt sie nichts und entfällt dort (wie ``ohne_gleiche_fundstelle``)."""
    aus: dict[str, str] = {}
    collection = antwort.get("collection") if isinstance(antwort, dict) else None
    if not isinstance(collection, list):
        return aus

    def gehe(knoten: list[Any]) -> None:
        for k in knoten:
            if not isinstance(k, dict):
                continue
            if isinstance(k.get("key"), str) and (stelle := fundstelle(k.get("origin"))):
                aus[k["key"]] = stelle
            if isinstance(k.get("subcollections"), list):
                gehe(k["subcollections"])

    gehe(collection)
    oben = [aus.get(k.get("key")) for k in collection if isinstance(k, dict)]
    if len(oben) >= 2 and oben[0] and len(set(oben)) == 1:
        for k in collection:
            if isinstance(k, dict):
                aus.pop(k.get("key"), None)
    return aus
