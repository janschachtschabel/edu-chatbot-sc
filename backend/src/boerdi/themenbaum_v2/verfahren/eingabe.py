"""Was eine Anfrage je Use Case zusammen braucht (sonst :class:`AnfrageFehler` statt Raten) und
Hinweise auf Eingaben, die angenommen, aber nicht genutzt werden.

Nach ``app/pipeline/input_checks.py`` und ``app/pipeline/unused_inputs.py`` des
Themenbaumgenerators (``854ec1d``, Apache-2.0). Abweichungen: ``items_ref`` wird abgewiesen und
``fulltext.ref`` nicht geladen (das lokale Verfahren holt nichts aus dem Netz); die Breiten
prüfen gegen die Deckel des Chatbots (oben 20, je Knoten 15).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
from typing import Final

from boerdi.themenbaum_v2.schema_anfrage import (
    AnfrageV2,
    FolderNode,
    Frame,
    Item,
    ItemUse,
    MainRange,
    Mode,
    Options,
    TreeNodeIn,
    UseCase,
)
from boerdi.themenbaum_v2.verfahren import vorgaben
from boerdi.themenbaum_v2.verfahren.fehler import AnfrageFehler
from boerdi.themenbaum_v2.verfahren.lauf import (
    ITEMS_INLINE_MAX,
    MAX_EINGABE_KNOTEN,
    MAX_KINDER,
    MAX_OBEN,
    MAX_TIEFE,
    Lauf,
)


def _fehlt(text: str) -> AnfrageFehler:
    return AnfrageFehler("MISSING_INPUT", text)


def _ordner_ids(folders: list[FolderNode]) -> Iterator[str]:
    for f in folders:
        yield from f.items
        yield from _ordner_ids(f.subcollections)


def _items(req: AnfrageV2) -> None:
    if req.items_ref is not None:
        raise AnfrageFehler("INVALID_INPUT", "items_ref wird lokal nicht geladen; die Einträge "
                            "bitte direkt in 'items' senden.")
    items = req.items or []
    if len(items) > ITEMS_INLINE_MAX:
        raise AnfrageFehler("ITEMS_TOO_LARGE", f"Mehr als {ITEMS_INLINE_MAX} Einträge.")
    zahl = Counter(i.id for i in items)
    doppelt = sorted(i for i, n in zahl.items() if n > 1)
    if doppelt:
        raise AnfrageFehler("DUPLICATE_ID", "Item-ids müssen eindeutig sein.",
                            {"ids": doppelt[:20]})
    if req.folders:
        unbekannt = sorted(set(_ordner_ids(req.folders)) - set(zahl))
        if unbekannt:
            raise AnfrageFehler("UNKNOWN_ITEM", "Ordner verweisen auf unbekannte Items.",
                                {"ids": unbekannt[:20]})


def _platziert(knoten: list[TreeNodeIn], aus: dict[str, set[str]]) -> dict[str, set[str]]:
    for k in knoten:
        for r in k.contents:
            aus.setdefault(r.id, set()).update([r.node_id] if r.node_id else [])
        _platziert(k.subcollections, aus)
    return aus


def _refine_ids(req: AnfrageV2) -> None:
    """Eine schon einsortierte id muss dasselbe Material meinen (gleiche nodeId)."""
    assert req.current_tree is not None
    platziert = _platziert(req.current_tree.collection, {})
    konflikt = sorted(i.id for i in req.items or []
                      if i.node_id and platziert.get(i.id) and i.node_id not in platziert[i.id])
    if konflikt:
        raise AnfrageFehler("ID_CONFLICT", "Item-ids sind im bestehenden Baum schon für ein "
                            "anderes Material (andere nodeId) vergeben.", {"ids": konflikt[:20]})


def hat_volltext(item: Item) -> bool:
    """Nur ein mitgesendeter Text zählt (``ref`` lädt das lokale Verfahren nicht)."""
    return bool(item.fulltext and item.fulltext.text and item.fulltext.text.strip())


#: Abweichung vom Generator (Nutzer 15.12.): Gliederungsdokumente (``use: structure`` mit
#: Volltext, etwa Lehrpläne) gehen KOMPLETT in die Planung — höchstens so viele je Anfrage …
MAX_GLIEDERUNGSDOKUMENTE: Final = 3
#: … je Dokument höchstens so viele Zeichen (reine Sicherheitsgrenze fürs Kontextfenster).
GLIEDERUNG_MAX_ZEICHEN: Final = 300_000


def ist_gliederungsdokument(item: Item) -> bool:
    """Abweichung vom Generator (Nutzer 15.12.): ein Gliederungsdokument ist ein Eintrag, der
    AUSDRÜCKLICH ``use: structure`` trägt und einen Volltext hat. Ein Material (ohne ``use``, auch
    bei ``contents``) geht nur mit seinen Metadaten ein — nie mit Volltext oder Auszug."""
    return item.use is not None and ItemUse.structure in item.use and hat_volltext(item)


def gliederungsdokumente(req: AnfrageV2) -> list[Item]:
    """Die Gliederungsdokumente der Anfrage, höchstens :data:`MAX_GLIEDERUNGSDOKUMENTE` (die
    Warnung dazu: :func:`warn_unused_inputs`)."""
    return [i for i in req.items or [] if ist_gliederungsdokument(i)][:MAX_GLIEDERUNGSDOKUMENTE]


def gliederung_volltext(item: Item, lauf: Lauf | None = None) -> str:
    """Abweichung vom Generator (Nutzer 15.12.): der ganze Text eines Gliederungsdokuments, nur
    über :data:`GLIEDERUNG_MAX_ZEICHEN` gekürzt (mit Warnung ``OUTLINE_TRUNCATED``)."""
    assert item.fulltext is not None
    text = item.fulltext.text or ""
    if len(text) <= GLIEDERUNG_MAX_ZEICHEN:
        return text
    if lauf is not None:
        lauf.warn_einmal("OUTLINE_TRUNCATED", f"Gliederungsdokument {item.id}: nur die ersten "
                         f"{GLIEDERUNG_MAX_ZEICHEN} Zeichen flossen ein.", step="inputs")
    return text[:GLIEDERUNG_MAX_ZEICHEN]


def _erzeugen(req: AnfrageV2) -> None:
    if req.use_case == UseCase.topic and not req.topic:
        raise _fehlt("use_case 'topic' braucht 'topic'.")
    if req.use_case == UseCase.folders and not req.folders:
        raise _fehlt("use_case 'folders' braucht 'folders'.")
    if req.use_case == UseCase.folders and ItemUse.structure not in req.effective_folders_use():
        raise AnfrageFehler("INVALID_INPUT", "Bei use_case 'folders' bilden die Ordner das "
                            "Gerüst; folders_use braucht 'structure'.")
    if req.use_case == UseCase.contents:
        if not req.items:
            raise _fehlt("use_case 'contents' braucht mindestens einen Eintrag in 'items'.")
        if not any(ItemUse.structure in req.effective_use(i) for i in req.items):
            raise _fehlt("use_case 'contents' braucht mindestens ein Item mit use 'structure'.")
    if req.use_case == UseCase.document and not any(
            ItemUse.structure in req.effective_use(i) and hat_volltext(i) for i in req.items or []):
        raise _fehlt("use_case 'document' braucht ein Strukturdokument (use: structure) mit "
                     "Volltext.")


def _zaehle(roots: list, grenze: int) -> int:
    stapel, zahl = list(roots), 0
    while stapel and zahl <= grenze:
        zahl += 1
        stapel.extend(stapel.pop().subcollections)
    return zahl


def _breite(b: MainRange) -> int:
    return b.max if "max" in b.model_fields_set else b.min


def _form(req: AnfrageV2) -> None:
    if "shape" not in req.model_fields_set:
        return
    da = req.shape.model_fields_set
    if "depth" in da and req.shape.depth > MAX_TIEFE:
        raise AnfrageFehler("SHAPE_LIMIT_EXCEEDED", f"Höchstens {MAX_TIEFE} Ebenen.")
    if "main_topics" in da and _breite(req.shape.main_topics) > MAX_OBEN:
        raise AnfrageFehler("SHAPE_LIMIT_EXCEEDED", f"Hauptebene höchstens {MAX_OBEN} Knoten.")
    if "children" in da and _breite(req.shape.children) > MAX_KINDER:
        raise AnfrageFehler("SHAPE_LIMIT_EXCEEDED", f"Je Knoten höchstens {MAX_KINDER} Kinder.")


def check_request(req: AnfrageV2) -> None:
    if req.mode == Mode.refine and req.current_tree is None:
        raise _fehlt("mode 'refine' braucht 'current_tree'.")
    if req.preset is not None and vorgaben.preset(req.preset) is None:
        raise AnfrageFehler("PRESET_UNKNOWN", f"Unbekanntes preset '{req.preset}'.",
                            {"known": sorted(vorgaben.presets())})
    for feld, roots in (("current_tree", req.current_tree.collection if req.current_tree else []),
                        ("folders", req.folders or [])):
        if _zaehle(roots, MAX_EINGABE_KNOTEN) > MAX_EINGABE_KNOTEN:
            raise AnfrageFehler("INPUT_TOO_LARGE",
                                f"'{feld}' enthält mehr als {MAX_EINGABE_KNOTEN} Knoten.")
    if req.mode == Mode.refine:
        _refine_ids(req)
    if req.options.assign_only and req.mode != Mode.refine:
        raise AnfrageFehler("INVALID_OPTION", "options.assign_only ist nur mit mode 'refine' "
                            "möglich.")
    _form(req)
    _items(req)
    if req.mode == Mode.create:
        _erzeugen(req)


# --- Ungenutzte Eingaben ----------------------------------------------------------------------

def _gezeigt(ids: list[str]) -> str:
    return ", ".join(ids[:20]) + (" …" if len(ids) > 20 else "")


def _frame_anders(alt: Frame, neu: Frame) -> bool:
    if not neu.has_uris():
        return False
    return any(set(getattr(alt, f)) != set(getattr(neu, f)) for f in Frame.URI_FIELDS)


def _baum_ids(knoten: list) -> set[str]:
    ids: set[str] = set()
    stapel = list(knoten)
    while stapel:
        k = stapel.pop()
        ids.update(r.id for r in k.contents)
        stapel.extend(k.subcollections)
    return ids


def warn_unused_inputs(req: AnfrageV2, lauf: Lauf, options: Options) -> None:
    """``options`` sind die wirksamen (ein refine erbt sie)."""
    if req.mode == Mode.refine:
        hinweis = "Gewünschte Änderungen bitte als Rückmeldung (feedback) formulieren."
        if req.folders:
            lauf.warn("INPUT_IGNORED", "Beim Weiterentwickeln gilt der bestehende Baum "
                      "(current_tree); folders prägt die Struktur nicht, Ordnerpfade dienen nur "
                      f"als Zuordnungshinweis. {hinweis}", step="input")
        # TV-4 (Abweichung vom Generator): Strukturdokumente MIT Volltext ergänzen den Baum über
        # die Rückmeldung (``strategien/verfeinern._mit_gliederung``); nur die ohne bleiben liegen
        ids = [i.id for i in req.items or [] if i.use is not None and ItemUse.structure in i.use
               and not hat_volltext(i)]
        if ids:
            lauf.warn("INPUT_IGNORED", "Beim Weiterentwickeln prägen neue Gliederungsdokumente "
                      f"ohne Volltext den Baum nicht ({_gezeigt(ids)}); Inhalte darunter werden "
                      f"nur einsortiert. {hinweis}", step="input")
        if options.assign_only and "auto_metadata" in req.options.model_fields_set \
                and req.options.auto_metadata:
            lauf.warn("INPUT_IGNORED", "options.auto_metadata wurde ignoriert: Mit assign_only "
                      "bleiben die Knoten unverändert.", step="input")
        gen = req.current_tree.generation if req.current_tree else None
        if options.assign_only and gen and gen.frame and _frame_anders(gen.frame, req.frame):
            lauf.warn("INPUT_IGNORED", "Der geänderte frame wurde ignoriert: Mit assign_only "
                      "bleiben Knoten und Rahmen des Baums unverändert.", step="input")
    elif req.folders and req.use_case != UseCase.folders and not req.effective_folders_use():
        lauf.warn("INPUT_IGNORED", "Die Ordnerstruktur wurde mit folders_use [] angenommen, aber "
                  "weder für die Struktur noch für die Zuordnung genutzt.", step="input")
    if req.folders_use is not None and not req.folders:
        lauf.warn("INPUT_IGNORED", "folders_use wurde ohne folders gesendet und ignoriert.",
                  step="input")
    if req.mode == Mode.create and req.use_case != UseCase.topic and req.shape.extra_topics:
        lauf.warn("INPUT_IGNORED", "shape.extra_topics gilt nur bei use_case 'topic' und wurde "
                  "ignoriert.", step="input")
    gliedernd = [i.id for i in req.items or [] if ist_gliederungsdokument(i)]
    if len(gliedernd) > MAX_GLIEDERUNGSDOKUMENTE:
        # Abweichung vom Generator (Nutzer 15.12.): höchstens drei Gliederungsdokumente
        lauf.warn("INPUTS_TRUNCATED", f"Nur die ersten {MAX_GLIEDERUNGSDOKUMENTE} "
                  "Gliederungsdokumente prägen den Baum; von "
                  f"{_gezeigt(gliedernd[MAX_GLIEDERUNGSDOKUMENTE:])} nur die Metadaten.",
                  step="input")
    nur_metadaten = [i.id for i in req.items or []
                     if hat_volltext(i) and not ist_gliederungsdokument(i)]
    if nur_metadaten:
        # Abweichung vom Generator (Nutzer 15.12.): von Materialien nur die Metadaten
        lauf.warn("INPUT_IGNORED", "Volltexte von Inhalten fließen nicht ein, nur ihre Metadaten "
                  f"({_gezeigt(nur_metadaten)}).", step="input")
    ohne_text = [i.id for i in req.items or []
                 if i.fulltext and i.fulltext.ref is not None and not hat_volltext(i)]
    if ohne_text:
        lauf.warn("INPUT_IGNORED", "fulltext.ref wird lokal nicht geladen; diese Einträge zählen "
                  f"ohne Volltext ({_gezeigt(ohne_text)}).", step="input")
    if not options.assign_contents:
        behalten: set[str] = set()
        if req.use_case == UseCase.folders and ItemUse.content in req.effective_folders_use():
            behalten = set(_ordner_ids(req.folders or []))
        if req.mode == Mode.refine and req.current_tree is not None:
            behalten |= _baum_ids(req.current_tree.collection)
        ids = [i.id for i in req.items or []
               if ItemUse.content in req.effective_use(i) and i.id not in behalten]
        if ids:
            lauf.warn("INPUT_IGNORED", f"options.assign_contents ist aus: {len(ids)} Inhalte "
                      f"wurden nicht einsortiert ({_gezeigt(ids)}).", step="input")
