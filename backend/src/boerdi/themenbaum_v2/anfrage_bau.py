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

TV-8 (Review 1, MINOR 9): geteilt — Quellen (Dokumente, Materialien, Ordner) in
:mod:`.anfrage_quellen`, die Vorlage in :mod:`.anfrage_vorlage`, Fundstellen in :mod:`.fundstellen`;
hier Rahmen, Form und der Bau. Zur Schichtung siehe ``anfrage_quellen`` (bewusste Ausnahme).

Rein, ohne LLM und ohne I/O. Die Anfrage hält die Grenzen von ``schema_anfrage`` ein; was darüber
geht, wird gekürzt, und ein Satz steht in ``hinweise``. Der ``current_tree`` trägt hier noch die
Texte der Person; Datenschutz (Texte der Person, nicht sichtbare Punkte, Ersatzkennungen) beim
Vertiefen, Ergänzen und Ändern macht ``strukturentwurf_v2.erzeugen``
(``strukturentwurf_v2_schutz.schuetzen``) vor dem Aufruf — es verweigert einen ``current_tree``
ohne Vorlage.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Final

from boerdi.domain.werte import zeile
from boerdi.themenbaum_v2 import anfrage_quellen as q
from boerdi.themenbaum_v2 import anfrage_vorlage as vl
from boerdi.themenbaum_v2 import baum
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2.schema_anfrage import KONTEXT_ZEICHEN, AnfrageV2
from boerdi.themenbaum_v2.verfahren import eingabe
from boerdi.themenbaum_v2.verfahren.lauf import ITEMS_INLINE_MAX, MAX_TIEFE
from boerdi.ui_module import strukturentwurf as se

#: Ziellänge der Beschreibungen (wie bisher beim Thema).
BESCHREIBUNG_LAENGE: Final = 40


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
    #: Plan 2026-12-16 (MS-E3): je ein Text oder eine Liste von Texten (Labels oder URIs).
    fach: str | list[str] | None = None
    bildungsstufe: str | list[str] | None = None
    zielgruppe: str | list[str] | None = None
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


# --- Rahmen und Form ----------------------------------------------------------------------------

def _frame(e: Eingaben, hinweise: list[str]) -> dict[str, list[str]]:
    """Fach/Stufe/Zielgruppe der Argumente als URIs — jeder Wert einzeln, nur Vokabularwerte
    (MS-E3, ``strukturentwurf.abbilden``); ohne Angabe der Rahmen der Vorlage. Mehr als
    ``se.RAHMEN_WERTE`` Werte werden gekürzt — mit Satz in ``hinweise`` (MS-Fix2 BE, Befund 9);
    auch der Rahmen der Vorlage, der seit MS-E7 bis ``se.GESPEICHERT_WERTE`` trägt (die
    Anfrage nimmt je Feld höchstens 20; der Entwurf selbst behält alle)."""
    oben: dict[str, list[str]] = {}
    for a, w in (("fach", e.fach), ("bildungsstufe", e.bildungsstufe),
                 ("zielgruppe", e.zielgruppe)):
        uris, _frei, gekuerzt = se.abbildung(a, w)
        oben[se.RAHMEN_FELDER[a]] = uris
        if gekuerzt:
            hinweise.append(se.gekuerzt_satz(a))
    if (vorlage := baum.lesen(e.vorlage)) is not None:
        vorher = baum.rahmen(vorlage)
        for a, f in se.RAHMEN_FELDER.items():
            if oben[f] or not vorher[f]:
                continue
            oben[f] = vorher[f][:se.RAHMEN_WERTE]
            if len(vorher[f]) > se.RAHMEN_WERTE:
                hinweise.append(se.gekuerzt_satz(a, vorlage=True))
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
    if shape.get("depth") == MAX_TIEFE and use_case == "topic" and e.vorlage is None:
        # Vier Ebenen aus einem Thema: ohne engere Breite rund 200 Knoten (gemessen 26.12.);
        # mit 6 oben (``vorbelegung``) und 2–3 je Knoten höchstens 240, der Deckel liegt bei 250.
        # Aus Eingaben (Dokument, Ordner, Material) kommt die Breite von dort.
        shape["children"] = {"min": 2, "max": 3}
    return shape or None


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
        teile, saetze = q.gliederungsteile(e.dokument)
        hinweise.extend(saetze)
        for n, (name, text) in enumerate(teile):
            name = q.dokument_titel(name)
            # die Angaben der Gliederungsdateien (``rolle: struktur``) wie bisher am ersten
            props = q.gliederung_properties(e.metadaten, name) if n == 0 else {v2.TITEL: [name]}
            items.append({"id": q.dokument_id(n), "use": ["structure"], "properties": props,
                          "fulltext": {"format": "markdown", "text": text}})
    quelle = q.Inhalte(e.metadaten, e.ablage)
    je_nummer = quelle.nummern()
    namen = q.dateinamen(wurzel) if wurzel is not None else {}
    pfade = q.pfade(wurzel) if wurzel is not None and als_pfad else {}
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
        name = zeile(m.get("titel"), q.MATERIAL_TITEL_ZEICHEN) or namen.get(i) or f"Material {i}"
        node = m.get("node_id") if isinstance(m.get("node_id"), str) else quelle.node_ids.get(i)
        # Abweichung vom Generator (Nutzer 15.12., TV-4b): nur Metadaten, kein ``fulltext``
        item: dict[str, Any] = {"id": str(i), "properties": q.properties(m, name)}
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
    wurzel = q.ordner_wurzel(e.struktur)
    hat_material = bool(q.Inhalte(e.metadaten, e.ablage).nummern())
    if e.aus_inhalten and not hat_material:
        return Gebaut(grund="keine_inhalte")
    if e.dokument is not None and not q.gliederungsteile(e.dokument)[0]:
        return Gebaut(grund="kein_dokument")
    use_case = _use_case(e, wurzel, hat_material)
    refine = isinstance(e.vorlage, dict)
    # Ordner prägen den Baum nur ohne Vorlage und ohne aus_inhalten; sonst nur Pfad-Hinweis
    als_folders = wurzel is not None and not refine and not e.aus_inhalten
    items, inhalte = _items(e, wurzel, not als_folders, hinweise)
    anfrage: dict[str, Any] = {"mode": "refine" if refine else "create", "use_case": use_case}
    if thema := zeile(e.thema, vl.THEMA_ZEICHEN):
        anfrage["topic"] = thema
    elif use_case == "topic" and not refine:
        return Gebaut(grund="argumente")
    if als_folders:
        zaehler = [0, 0]
        anfrage["folders"] = q.folders(wurzel, zaehler)
        if zaehler[1]:
            hinweise.append(f"{zaehler[1]} Ordner gingen nicht ein (Grenze des Verfahrens).")
        bekannt = {i["id"] for i in items}
        q.nur_bekannte(anfrage["folders"], bekannt)
    if items:
        anfrage["items"] = items
    anfrage["frame"] = _frame(e, hinweise)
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
        tree = vl.current_tree(e.vorlage, hinweise)
        anfrage["current_tree"] = tree
        text = vl.feedback(tree, e, hinweise)
        if text is None:
            return Gebaut(grund="nichts_zu_vertiefen", hinweise=hinweise)
        anfrage["feedback"] = {"text": text}
    eingabe.check_request(AnfrageV2.model_validate(anfrage))
    return Gebaut(anfrage=anfrage, hinweise=hinweise, inhalte=inhalte)
