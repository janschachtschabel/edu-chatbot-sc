"""Die Quellen einer Anfrage v2 (Plan 2026-12-15, TV-2) — Gliederungsdokumente, Materialien und
Ordner; aus ``anfrage_bau`` gelöst (TV-8, Review 1, MINOR 9, reine Verschiebung).

* **Dokument**: je Gliederungsdokument ein Eintrag (:func:`gliederungsteile`). Abweichung vom
  Generator (Nutzer 15.12., TV-4b): höchstens :data:`MAX_GLIEDERUNGSDOKUMENTE`, je bis
  :data:`GLIEDERUNG_MAX_ZEICHEN` Zeichen. Die Moderation genau dieser Texte läuft VORHER im
  Chatbot (``dienst_quellen.dokument_text`` über :func:`dokument_prueftext`, NV-8).
* **Angaben der Gliederung**: :func:`gliederung_angaben` — dieselbe Quelle für Anfrage und
  Prüftext (:func:`angaben_prueftext`).
* **Materialien** (Teil ``metadaten``): je Material ``{id, nodeId, properties}``; die ``id`` ist
  die feste Nummer ``i`` der Auswahl. Abweichung vom Generator (TV-4b): NUR Metadaten.
* **Ordner** (Teil ``struktur``): ``folders`` bzw. Pfade (``Item.path``).

Bewusste Ausnahme der Schichten (TV-8, Review 1, NIT 13): dieses Modul liest die Teile des
Vorgangs in ihrer Form aus ``ui_module`` (Rollen, Ordnernamen) und ``services/ablauf/metadaten``.
Es ist der Adapter Chatbot → Format v2; wie ``baum_bau``, ``pruefung`` und ``verfahren/lauf``
nutzt ``themenbaum_v2`` dafür die Formen des Chatbots. Ein Umzug nach ``ui_module`` brächte keine
saubere Schicht (die übrigen Module blieben abhängig) und ist darum unterblieben.

Rein, ohne LLM und ohne I/O.
"""

from __future__ import annotations

from typing import Any, Final

from boerdi.domain.dokument_gliederung import TITEL_ZEICHEN
from boerdi.domain.werte import nummer, zeile
from boerdi.themenbaum_v2 import schema as v2
from boerdi.themenbaum_v2 import vokabular
from boerdi.themenbaum_v2.verfahren.eingabe import GLIEDERUNG_MAX_ZEICHEN, MAX_GLIEDERUNGSDOKUMENTE
from boerdi.themenbaum_v2.verfahren.lauf import MAX_EINGABE_KNOTEN
from boerdi.themenbaum_v2.verfahren.status import ORDNER_TRENNER
from boerdi.ui_module import strukturentwurf as se
from boerdi.ui_module.rollen import ist_material
from boerdi.ui_module.strukturentwurf_ordner import knoten_ids, sauberer_name

KURZTEXT_ZEICHEN: Final = 200            # ShortText (Ordnertitel, Item-Titel)
PFAD_ZEICHEN: Final = 1000
#: Titel eines Materials — so lang, wie ihn die Moderation sieht (``metadaten.als_dokument``).
MATERIAL_TITEL_ZEICHEN: Final = TITEL_ZEICHEN
#: die id des (ersten) Strukturdokuments; weitere ``dokument-b``, ``dokument-c`` (keine Ziffern:
#: Ziffern sind die Nummern der Inhalte)
ITEM_ID: Final = "dokument"
_WEITERE_IDS: Final = "bcdefghij"


class Inhalte:
    """Die Items der Materialien, je Nummer einmal; Nummern ohne ``i`` hinten angehängt."""

    def __init__(self, metadaten: Any, ablage: Any) -> None:
        # bewusste Ausnahme der Schichten (TV-8, Review 1, NIT 13): siehe Modulkopf
        from boerdi.services.ablauf import metadaten as md

        self.je_nummer: dict[int, dict[str, Any]] = {}
        self.node_ids = knoten_ids(ablage)
        self.ohne_nummer: list[dict[str, Any]] = []
        for m in md.materialien(metadaten) or []:
            if (i := nummer(m.get("i"))) is not None:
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


def properties(m: dict[str, Any], name: str) -> dict[str, list[str]]:
    props: dict[str, list[str]] = {v2.TITEL: [name]}
    if beschreibung := zeile(m.get("beschreibung"), se.BESCHREIBUNG_ZEICHEN):
        props[v2.BESCHREIBUNG] = [beschreibung]
    if worte := [zeile(w, se.KEYWORD_ZEICHEN) for w in m.get("schlagworte") or []
                 if isinstance(w, str) and w.strip()]:
        props[v2.SCHLAGWORTE] = worte[:se.KEYWORDS]
    for schluessel, feld, liste in ((v2.FACH, "fach", "faecher"), (v2.STUFE, "stufe", "stufen")):
        uris = [u for w in m.get(liste) or [] if isinstance(w, str)
                and (u := vokabular.uri_fuer(feld, w))]
        if uris:
            props[schluessel] = list(dict.fromkeys(uris))
    return props


def dokument_id(n: int) -> str:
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
        weg = ", ".join(zeile(n, KURZTEXT_ZEICHEN) or "ohne Namen"
                        for n, _ in einzeln[MAX_GLIEDERUNGSDOKUMENTE:])
        hinweise.append(f"Nur die ersten {MAX_GLIEDERUNGSDOKUMENTE} Gliederungsdokumente "
                        f"gingen in den Entwurf ein; nicht berücksichtigt: {weg}.")
        einzeln = einzeln[:MAX_GLIEDERUNGSDOKUMENTE]
    aus: list[tuple[str, str]] = []
    for name, text in einzeln:
        if len(text) > GLIEDERUNG_MAX_ZEICHEN:
            hinweise.append(f"Das Gliederungsdokument „{zeile(name, KURZTEXT_ZEICHEN)}“ war "
                            f"länger als {_tausend(GLIEDERUNG_MAX_ZEICHEN)} Zeichen und ging "
                            "gekürzt ein (nur bis dahin).")
            text = text[:GLIEDERUNG_MAX_ZEICHEN]
        aus.append((name, text))
    return aus, hinweise


def dokument_titel(name: Any) -> str:
    """Der Titel (``cm:title``) eines Gliederungsdokuments in der Anfrage."""
    return zeile(name, KURZTEXT_ZEICHEN) or "Dokument"


def dokument_prueftext(teile: list[tuple[str, str]]) -> str:
    """TV-8: was die Moderation zu den Gliederungsdokumenten prüft (``dienst_quellen``) — je
    Dokument sein Titel (der Dateiname der Person, :func:`dokument_titel`) und sein Text, genau
    wie sie hinausgehen (:func:`gliederungsteile`). Ohne Namen nur der Text (der Ersatztitel
    „Dokument“ ist kein Text der Person)."""
    return "\n\n".join(f"{titel}\n{t}" if (titel := zeile(n, KURZTEXT_ZEICHEN)) else t
                         for n, t in teile)


def gliederung_angaben(metadaten: Any) -> dict[str, list[str]]:
    """Volltext-Regel des Nutzers (22.11.), TV-4: zum Volltext der Gliederung ihre Metadaten,
    falls gebildet (in WLO oder hier im Chat) — die Einträge ``rolle: struktur`` des Teils
    ``metadaten`` (``beides`` geht ohnehin als Material ein). Beschreibungen und Schlagworte
    zusammen, gedeckelt wie bei einem Material.

    TV-8 (Review 1, MAJOR 1): EINE Quelle für beides — was an das Strukturdokument geht
    (:func:`gliederung_properties`) und was die Moderation vorher prüft (:func:`angaben_prueftext`,
    ``dienst_quellen``). Früher prüfte die Moderation einen anders gebauten Text (Einträge ohne
    Titel übersprungen, andere Grenzen)."""
    from boerdi.ui_module.rollen import STRUKTUR

    eintraege = [m for m in (metadaten.get("inhalte") if isinstance(metadaten, dict) else None)
                 or [] if isinstance(m, dict) and m.get("rolle") == STRUKTUR]

    def angabe(m: dict[str, Any]) -> str:
        # wie bisher die Zeile der Angaben: Titel aus den Metadaten — Beschreibung
        titel = zeile(m.get("titel"), KURZTEXT_ZEICHEN)
        text = zeile(m.get("beschreibung"), se.BESCHREIBUNG_ZEICHEN)
        return " — ".join(t for t in (titel, text) if t)

    props: dict[str, list[str]] = {}
    if beschreibung := zeile(" / ".join(z for m in eintraege if (z := angabe(m))),
                              se.BESCHREIBUNG_ZEICHEN):
        props[v2.BESCHREIBUNG] = [beschreibung]
    worte = [w for m in eintraege for w in (properties(m, "").get(v2.SCHLAGWORTE) or [])]
    if worte := list(dict.fromkeys(worte))[:se.KEYWORDS]:
        props[v2.SCHLAGWORTE] = worte
    return props


def angaben_prueftext(metadaten: Any) -> str:
    """Der Text, den die Moderation zu :func:`gliederung_angaben` prüft — genau die Werte, die
    hinausgehen (Beschreibung, dann je Zeile ein Schlagwort); leer ohne Angaben."""
    props = gliederung_angaben(metadaten)
    return "\n".join([*props.get(v2.BESCHREIBUNG, []), *props.get(v2.SCHLAGWORTE, [])])


def gliederung_properties(metadaten: Any, name: str) -> dict[str, list[str]]:
    return {v2.TITEL: [name], **gliederung_angaben(metadaten)}


def dateien(ordner: Any) -> list[dict[str, Any]]:
    """Die Materialdateien eines Ordners (Rolle ``inhalt``/``beides``) mit Nummer und Namen."""
    return [d for d in (ordner.get("dateiliste") or [] if isinstance(ordner, dict) else [])
            if isinstance(d, dict) and ist_material(d.get("rolle"))
            and nummer(d.get("i")) is not None and zeile(d.get("name"), KURZTEXT_ZEICHEN)]


def folders(wurzel: Any, zaehler: list[int]) -> list[dict[str, Any]]:
    aus: list[dict[str, Any]] = []
    for o in wurzel.get("kinder") or [] if isinstance(wurzel, dict) else []:
        if not isinstance(o, dict) or not (titel := zeile(sauberer_name(o.get("name") or ""),
                                                           KURZTEXT_ZEICHEN)):
            continue
        if zaehler[0] >= MAX_EINGABE_KNOTEN:
            zaehler[1] += 1
            continue
        zaehler[0] += 1
        aus.append({"title": titel, "items": [str(d["i"]) for d in dateien(o)],
                    "subcollections": folders(o, zaehler)})
    return aus


def pfade(wurzel: Any, spur: tuple[str, ...] = (), aus: dict[int, str] | None = None
           ) -> dict[int, str]:
    """Nummer → Ordnerpfad (für ``Item.path``, wenn die Ordner nur Hinweis sind)."""
    aus = {} if aus is None else aus
    for o in wurzel.get("kinder") or [] if isinstance(wurzel, dict) else []:
        if isinstance(o, dict) and (titel := zeile(sauberer_name(o.get("name") or ""),
                                                    KURZTEXT_ZEICHEN)):
            hier = (*spur, titel)
            for d in dateien(o):
                aus.setdefault(d["i"], ORDNER_TRENNER.join(hier)[:PFAD_ZEICHEN])
            pfade(o, hier, aus)
    return aus


def ordner_wurzel(struktur: Any) -> dict[str, Any] | None:
    """Die Wurzel der Auswahl — nur mit Unterordnern (sonst ist sie nur ein Behälter)."""
    wurzel = struktur.get("struktur") if isinstance(struktur, dict) else None
    return wurzel if isinstance(wurzel, dict) and wurzel.get("kinder") else None


def dateinamen(wurzel: Any, aus: dict[int, str] | None = None) -> dict[int, str]:
    aus = {} if aus is None else aus
    for d in dateien(wurzel):
        aus.setdefault(d["i"], zeile(d["name"], KURZTEXT_ZEICHEN))
    for o in wurzel.get("kinder") or [] if isinstance(wurzel, dict) else []:
        dateinamen(o, aus)
    return aus


def nur_bekannte(folders: list[dict[str, Any]], bekannt: set[str]) -> None:
    """Ordner verweisen nur auf Items der Anfrage (sonst ``UNKNOWN_ITEM``) — gekürzte fallen weg."""
    for f in folders:
        f["items"] = [i for i in f["items"] if i in bekannt]
        nur_bekannte(f["subcollections"], bekannt)
