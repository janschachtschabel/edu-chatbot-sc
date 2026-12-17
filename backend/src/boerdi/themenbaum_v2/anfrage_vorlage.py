"""Die Vorlage einer Anfrage v2 (vertiefen, ergänzen, ändern; NV-6) — ``mode: refine`` mit
``current_tree`` und ``feedback``; aus ``anfrage_bau`` gelöst (TV-8, Review 1, MINOR 9, reine
Verschiebung). Vertiefen ist ein Feedback „Unterpunkte ergänzen zu …“ mit den Schlüsseln der
Punkte. Der ``current_tree`` trägt hier noch die Texte der Person; ihr Schutz folgt in
``strukturentwurf_v2_schutz.schuetzen``. Rein, ohne LLM und ohne I/O.
"""

from __future__ import annotations

import copy
from typing import TYPE_CHECKING, Any, Final

from boerdi.domain.werte import zeile
from boerdi.themenbaum_v2 import baum
from boerdi.themenbaum_v2.anfrage_quellen import KURZTEXT_ZEICHEN
from boerdi.themenbaum_v2.schema_anfrage import GenerationIn
from boerdi.themenbaum_v2.verfahren.lauf import MAX_TIEFE
from boerdi.ui_module import strukturentwurf as se

if TYPE_CHECKING:
    from boerdi.themenbaum_v2.anfrage_bau import Eingaben

THEMA_ZEICHEN: Final = 2000
FEEDBACK_ZEICHEN: Final = 8000
#: Wie der alte Dienst: ohne Angabe sieht ein Entwurf zwei Ebenen.
TIEFE_VORGABE: Final = 2
VERTIEFEN: Final = "Unterpunkte ergänzen zu diesen Punkten (Schlüssel: Titel): "
ERGAENZEN: Final = ("Ergänze aus dem Strukturdokument die Themen, die im Baum noch fehlen, als "
                    "neue Punkte. Bestehende Punkte bleiben.")


def current_tree(vorlage: dict[str, Any], hinweise: list[str]) -> dict[str, Any]:
    """Der bisherige Entwurf (ein Baum v2) als ``current_tree``. Die Chatbot-Angaben
    (``boerdi``) gehen nie an das Verfahren."""
    gelesen = copy.deepcopy(baum.lesen(vorlage) or {"collection": []})
    meta = gelesen.get("metadata") if isinstance(gelesen.get("metadata"), dict) else {}
    if isinstance(meta.get("generation"), dict):
        meta["generation"].pop(baum.BOERDI, None)
    tree: dict[str, Any] = {"title": zeile(meta.get("title"), THEMA_ZEICHEN),
                            "collection": gelesen.get("collection") or []}
    if beschreibung := str(meta.get("description") or "").strip():
        tree["description"] = beschreibung[:8000]
    if version := zeile(meta.get("version"), 50):
        tree["version"] = version
    if isinstance(gen := meta.get("generation"), dict):
        # Review-Befund 2 (MS-E7): ein gespeicherter Rahmen trägt bis ``se.GESPEICHERT_WERTE``,
        # die Anfrage je Feld höchstens ``se.RAHMEN_WERTE`` — gekürzt statt ganz verworfen (der
        # maßgebliche Rahmen der Anfrage steht ohnehin in ``frame``, ``anfrage_bau._frame``)
        if isinstance(frame := gen.get("frame"), dict):
            gen["frame"] = {s: (w[:se.RAHMEN_WERTE] if isinstance(w, list) else w)
                            for s, w in frame.items()}
        try:
            tree["generation"] = GenerationIn.model_validate(gen).model_dump(
                mode="json", by_alias=True, exclude_unset=True)
        except ValueError:               # pydantic.ValidationError: lieber ohne als abgewiesen
            hinweise.append("Die Angaben zur früheren Erzeugung des Entwurfs passten nicht und "
                            "gingen nicht mit.")
    return tree


def _knoten(tree: dict[str, Any]) -> list[tuple[dict[str, Any], int]]:
    """``(Knoten, Ebene)`` je Punkt (TV-8, Review 3, H: über ``baum.punkte``)."""
    return [(p.knoten, p.ebene) for p in baum.punkte(tree)]


def vertiefen_text(tree: dict[str, Any], e: Eingaben, hinweise: list[str],
                    platz: int = FEEDBACK_ZEICHEN) -> str | None:
    """Das Feedback „Unterpunkte ergänzen zu …“ — ``None``, wenn es nichts zu vertiefen gibt.
    TV-8 (Review 1, MINOR 7): höchstens ``platz`` Zeichen, aus ganzen Einträgen — die übrigen
    Punkte fallen mit einem Satz an die Person weg (früher mitten im Eintrag abgeschnitten).
    Gerechnet mit der längsten Ersatzkennung (``strukturentwurf_v2_schutz.schuetzen``)."""
    tiefe = e.tiefe or TIEFE_VORGABE
    alle = [(k, n) for k, n in _knoten(tree) if n < MAX_TIEFE]
    if e.vertiefen:
        gesucht = {" ".join(t.split()).casefold() for t in e.vertiefen}
        ziele = [k for k, _ in alle if " ".join(str(k.get("title")).split()).casefold() in gesucht]
        gefunden = {" ".join(str(k.get("title")).split()).casefold() for k in ziele}
        if fehlt := sorted(gesucht - gefunden):
            hinweise.append(f"{len(fehlt)} der genannten Knoten stehen nicht im Entwurf.")
    else:
        ziele = [k for k, n in alle if not k.get("subcollections") and n < tiefe]
    ziele = [k for k in ziele if len(k.get("subcollections") or []) < se.HOECHSTENS_KINDER
             and k.get("key") and (e.sichtbar is None or k["key"] in e.sichtbar)]
    if not ziele:
        return None
    ersatz = len(f"p{len(_knoten(tree))}")
    eintraege: list[str] = []
    laenge = len(VERTIEFEN)
    for k in ziele:
        eintrag = f"{k['key']}: {zeile(k.get('title'), KURZTEXT_ZEICHEN)}"
        zuwachs = len(eintrag) + max(ersatz - len(k["key"]), 0) + (2 if eintraege else 0)
        if laenge + zuwachs > platz:
            break
        eintraege.append(eintrag)
        laenge += zuwachs
    if len(eintraege) < len(ziele):
        hinweise.append(f"Nur {len(eintraege)} von {len(ziele)} Knoten wurden vertieft (Grenze "
                        "der Anfrage); die übrigen lassen sich danach vertiefen.")
    return VERTIEFEN + "; ".join(eintraege) if eintraege else None


def feedback(tree: dict[str, Any], e: Eingaben, hinweise: list[str]) -> str | None:
    """Ändern: der Wunsch der Person. Ergänzen (Vorlage + Dokument): fehlende Themen dazu, mit
    vertiefen danach. Sonst vertiefen. Höchstens :data:`FEEDBACK_ZEICHEN`."""
    if wunsch := " ".join(e.aendern.split()):
        if len(wunsch) > FEEDBACK_ZEICHEN:
            hinweise.append("Der Wunsch zur Änderung ging gekürzt ein.")
        return wunsch[:FEEDBACK_ZEICHEN]
    if e.dokument is not None:
        # TV-4: danach vertiefen wie der alte Dienst (Ablauf „entwurf_ordner“: „Vertiefe nach dem
        # Umfang“), auch ohne genannte Punkte
        vertiefen = vertiefen_text(tree, e, hinweise, FEEDBACK_ZEICHEN - len(ERGAENZEN) - 1)
        return ERGAENZEN + (f"\n{vertiefen}" if vertiefen else "")
    return vertiefen_text(tree, e, hinweise)
